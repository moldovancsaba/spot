"""Client packages and the deliveries register (UI review 2026-12-11, steps 4.1-4.3).

- 4.1 `build_package`: builds a client-ready folder for a job and row range (`delivery` or `experts-check`),
  containing the client `.xlsx` (sender's formatting + 24 report columns + 8 SPOT columns, role names only,
  no empty added cells, verified after writing), the `.evidence.pdf` with exact SHA-256 fingerprint, the
  blind experts' sheet (`experts-check`, ready for `feedback import` without editing), and a templated
  Word covering letter (`.docx`, plain OOXML via stdlib zipfile).
- 4.2 `deliveries` table, `list_deliveries`, `mark_sent`, and `backfill_deliveries`: {spot} remembers every
  package built, its files and fingerprints, and when the owner marked it sent.
- 4.3 Unreleased languages are refused for `delivery` packages, but allowed for `experts-check` packages and
  clearly marked "held, not released".

Nothing here writes client post text into logs, PDFs, letters or the deliveries table.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import time
import zipfile
from collections import Counter
from copy import copy
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook, load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import __version__, checks, client, evidence, export, formats, jobs
from . import verdict as verdicts
from .config import Settings
from .prompt import load_language
from .store import Store
from .taxonomy import CLEAN

KINDS = ("delivery", "experts-check")
EXPERT_CATEGORIES = (
    "Not-Antisemitic,Anti-Israel,Anti-Judaism,Holocaust Denial,Classical Antisemitism,"
    "Conspiracy Theories,Latent Antisemitism,Cannot decide"
)
IHRA_CHOICES = "1,2,3,4,5,6,7,8,9,10,11,none"
YELLOW = PatternFill("solid", fgColor="FFF2CC")
HEAD = PatternFill("solid", fgColor="DAEEF3")
WRAP = Alignment(wrap_text=True, vertical="top")


class PackageError(ValueError):
    """A package could not be built or verified; the message explains why."""


def _sha256(path: Path) -> str:
    return evidence.sha256(path)


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", text.strip().lower()).strip("-._")
    return cleaned[:48] or "package"


def _resolve_job(store: Store, settings: Settings, job_ref: str) -> dict:
    all_jobs = jobs.grouped(store, settings)
    found = next((j for j in all_jobs if j["id"] == job_ref or j["name"] == job_ref), None)
    if found is None:
        raise KeyError(f"No job '{job_ref}'")
    return found


def parse_rows_spec(spec: str, total: int) -> tuple[int, int]:
    """Parse 'all' or 'start-end' (1-based inclusive) against total available rows."""
    text = (spec or "all").strip().lower()
    if text in ("all", ""):
        if total <= 0:
            raise PackageError("This job has no received rows yet")
        return 1, total
    m = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", text)
    if not m:
        raise PackageError("Row range must be 'all' or 'START-END', for example '1-500'")
    start, end = int(m.group(1)), int(m.group(2))
    if start < 1 or end < start:
        raise PackageError(f"Invalid row range '{spec}': start must be >= 1 and <= end")
    if start > total:
        raise PackageError(f"Row range '{spec}' starts past the job's {total:,} received rows")
    return start, min(end, total)


def _language_released(language, version: str, options: dict, model: str, digest: str) -> bool:
    return language.delivery_allowed(model, digest, version, options)


def _collect_job_rows(store: Store, job: dict, start: int, end: int) -> tuple[list[dict], list[dict]]:
    """Return (selected_entries, parts_used) for 1-based job positions [start, end]."""
    entries: list[dict] = []
    parts_used: list[dict] = []
    pos = 0
    for part in job["parts"]:
        batch = part["batch"]
        if batch is None:
            continue
        batch_id = batch["batch_id"]
        rounds = store.rounds(batch_id)
        if not rounds:
            continue
        latest_round = rounds[-1]
        latest_results = store.latest_results(batch_id, up_to_round=latest_round["round_no"])
        rows = list(store.rows(batch_id))
        part_start = pos + 1
        part_end = pos + len(rows)
        if part_end >= start and part_start <= end:
            parts_used.append({
                "batch": batch, "round": latest_round, "rows": rows,
                "first_pos": part_start, "last_pos": part_end,
                "full_match": part_start >= start and part_end <= end,
            })
            columns = json.loads(batch["columns_json"])
            round_ids = {r["round_id"] for r in rounds if r["round_no"] <= latest_round["round_no"]}
            healer = {ref for (ref,) in store.db.execute(
                f"SELECT ref FROM events WHERE kind IN ({','.join('?' * len(client.HEALER_EVENTS))})",
                client.HEALER_EVENTS)} & round_ids
            for row in rows:
                pos += 1
                if start <= pos <= end:
                    res = latest_results.get(row["row_no"])
                    entries.append({
                        "pos": pos, "batch": batch, "round": latest_round, "row": row,
                        "result": res, "columns": columns,
                        "healer_ran": res is not None and res["round_id"] in healer,
                    })
        else:
            pos = part_end
    return entries, parts_used


def _import_style(src_cell, dst_ws):
    """Register a source workbook cell's visual style in dst_ws's workbook and return a valid StyleArray."""
    probe = dst_ws.cell(1, 1)
    saved_style = copy(probe._style)
    saved_value = probe.value
    probe.font = copy(src_cell.font)
    probe.fill = copy(src_cell.fill)
    probe.border = copy(src_cell.border)
    probe.alignment = copy(src_cell.alignment)
    probe.number_format = src_cell.number_format
    probe.protection = copy(src_cell.protection)
    imported = copy(probe._style)
    probe._style = saved_style
    probe.value = saved_value
    return imported


def _build_merged_client_xlsx(store: Store, settings: Settings, entries: list[dict], language, target: Path) -> dict:
    """Build a verified client workbook for a multi-batch or sliced row selection."""
    first_batch = entries[0]["batch"]
    header = json.loads(first_batch["header_json"])
    width = len(header)
    columns = json.loads(first_batch["columns_json"])
    table = client.register(settings)
    roles_by_model: dict[tuple, dict] = {}
    for e in entries:
        res = e["result"]
        if res is not None:
            key = (res["model"], res["model_digest"])
            if key not in roles_by_model:
                roles_by_model[key] = client.roles_for(table, *key)

    first_by_key = {
        r[0]: r[1]
        for r in store.db.execute(
            "SELECT answer_key, MIN(created_at) FROM results WHERE reused=0 AND answer_key IS NOT NULL GROUP BY answer_key"
        )
    }

    def _first_judged_fast(res) -> str | None:
        if res is None or res["verdict"] == verdicts.NOT_ASSESSED:
            return None
        key = res["answer_key"]
        first = (first_by_key.get(key) if key else None) or res["created_at"]
        return dt.datetime.fromtimestamp(first, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")

    # Pull header & row styles from the first batch's format source and register them in the target workbook
    first_rows = list(store.rows(first_batch["batch_id"]))
    src_path, src_kind = formats.source_for(settings, first_batch, first_rows)
    src_wb = load_workbook(src_path)
    src_ws = src_wb.worksheets[0]
    sheet_title = src_ws.title
    col_widths = {c: src_ws.column_dimensions[get_column_letter(c)].width for c in range(1, width + 1)}

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title
    header_styles = [_import_style(src_ws.cell(1, c), ws) for c in range(1, width + 1)]
    row_styles = [_import_style(src_ws.cell(first_rows[0]["row_no"], c), ws) for c in range(1, width + 1)]
    added_header_style = copy(header_styles[-1])
    plain_style = copy(row_styles[0])
    wrap_style = copy(row_styles[min(columns.get("text", 0), width - 1)])
    src_wb.close()

    for c, name in enumerate(header, start=1):
        cell = ws.cell(1, c, name)
        cell._style = copy(header_styles[c - 1])
        if col_widths.get(c):
            ws.column_dimensions[get_column_letter(c)].width = col_widths[c]
    start_col = width + 1
    for offset, name in enumerate(client.COLUMNS):
        client._put(ws, 1, start_col + offset, name, added_header_style)
        ws.column_dimensions[get_column_letter(start_col + offset)].width = client.WIDTHS[name]

    for idx, entry in enumerate(entries, start=2):
        row = entry["row"]
        res = entry["result"]
        original_cells = [export._restore(v) for v in json.loads(row["cells_json"])]
        for c in range(1, width + 1):
            val = original_cells[c - 1] if c - 1 < len(original_cells) else None
            if isinstance(val, str):
                val = ILLEGAL_CHARACTERS_RE.sub("", val)
            cell = ws.cell(idx, c, val)
            cell._style = copy(row_styles[c - 1])
        roles = roles_by_model.get((res["model"], res["model_digest"])) if res is not None else None
        row_values = client.values(
            row, res, language, roles, _first_judged_fast(res), entry["healer_ran"], entry["columns"]
        )
        for offset, name in enumerate(client.COLUMNS):
            client._put(ws, idx, start_col + offset, row_values[name],
                        wrap_style if name in client.WRAPPED else plain_style)

    ws.auto_filter.ref = f"A1:{get_column_letter(start_col + len(client.COLUMNS) - 1)}{len(entries) + 1}"
    wb.save(target)
    wb.close()
    os.chmod(target, 0o600)
    return {
        "source": str(src_path), "source_kind": f"merged ({src_kind})", "rows": len(entries),
        "first_added_column": start_col, "columns": start_col + len(client.COLUMNS) - 1,
        "roles": sorted({n for r in roles_by_model.values() for n in r.values()}),
        "header": header,
    }


def _verify_merged_client_xlsx(entries: list[dict], language, written: Path, info: dict) -> list[dict]:
    """Reopen a merged client workbook and verify every contract rule."""
    found: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        found.append({"name": name, "ok": bool(ok), "detail": detail})

    wb = load_workbook(written)
    ws = wb.worksheets[0]
    start = info["first_added_column"]
    width = start - 1
    expected_orig = info["header"]
    actual_orig = [ws.cell(1, c).value for c in range(1, width + 1)]
    check("The sender's headers match", actual_orig == expected_orig)
    actual_added = [ws.cell(1, c).value for c in range(start, start + len(client.COLUMNS))]
    check("Added columns: the 24 report columns and 8 SPOT columns, names and order as established",
          actual_added == client.COLUMNS)
    same_cells = 0
    got = []
    for idx, entry in enumerate(entries, start=2):
        orig = [export._restore(v) for v in json.loads(entry["row"]["cells_json"])]
        ok = all(export._comparable(ws.cell(idx, c).value) == export._comparable(
            ILLEGAL_CHARACTERS_RE.sub("", orig[c - 1]) if isinstance(orig[c - 1], str) else orig[c - 1]
        ) for c in range(1, min(width, len(orig)) + 1))
        same_cells += ok
        got.append({name: ws.cell(idx, start + i).value for i, name in enumerate(client.COLUMNS)})
    check("The sender's rows: same cells, in order", same_cells == len(entries), f"{same_cells} of {len(entries)}")
    empty = sum(1 for g in got for v in g.values() if v in (None, "") or (isinstance(v, str) and not v.strip()))
    total = len(entries) * len(client.COLUMNS)
    check("No empty cell in any added column", empty == 0, f"{total - empty:,} of {total:,}")
    named = sum(1 for g in got for k, v in g.items()
                if k != "SPOT Evidence Quote" and client.MODEL_NAMES.search(str(v)))
    check("No exact model name in any added column: role names only", named == 0)
    allowed_roles = re.compile(
        r"^(The Judge v\d+; The Cleaner v\d+(; The Shortener v\d+)?( \(no usable answer\))?|None: .+)$")
    check("Model Version shows the roles with their version numbers",
          all(allowed_roles.match(str(g["Model Version"])) for g in got))
    matches = 0
    own_hash = 0
    for g, entry in zip(got, entries):
        row, res = entry["row"], entry["result"]
        verdict = res["verdict"] if res is not None else verdicts.NOT_ASSESSED
        ok = g["SPOT Verdict"] == verdict and g["Judge Verdict"] == client.JUDGE_VERDICT[verdict]
        if res is not None:
            ok = ok and g["SPOT Result ID"] == res["result_id"]
            if verdict != verdicts.NOT_ASSESSED:
                ok = ok and g["Assigned Category"] == res["category"] and g["Raw Category"] == res["category"]
        matches += ok
        orig = [export._restore(v) for v in json.loads(row["cells_json"])]
        own_hash += (g["Row Hash"] == export._hash_of_cells(orig, entry["columns"]))
    check("Verdict, category and result ID equal the saved results", matches == len(entries),
          f"{matches} of {len(entries)}")
    check("Each row's added values sit on that row's own post (fingerprint recomputed)",
          own_hash == len(entries), f"{own_hash} of {len(entries)}")
    shown = [(g["SPOT Evidence Quote"], e["row"]["text"])
             for g, e in zip(got, entries) if g["SPOT Quote Found"] == "yes"]
    inside = sum(client._shown_in(str(q), t) for q, t in shown)
    check("Every evidence quotation shown is in its own post", inside == len(shown), f"{inside} of {len(shown)}")
    cells = [ws.cell(r, c) for r in range(2, len(entries) + 2) for c in range(start, start + len(client.COLUMNS))]
    check("No formulas in the added columns", not any(c.data_type == "f" for c in cells))
    check("No cell over Excel's text limit", max((len(str(c.value)) for c in cells), default=0) <= 32767)
    own_text = [str(c.value) for c in cells if c.column != start + client.COLUMNS.index("SPOT Evidence Quote")]
    used_versions = {
        e["round"]["prompt_version"] for e in entries
        if e.get("round") is not None and e["round"]["prompt_version"]
    }
    inst_languages = client._languages_for_versions(language.code, used_versions, language)
    inst_runs = client._instruction_runs(inst_languages)
    copied = sum(client._copies_instructions(v, language, runs=inst_runs) for v in own_text)
    paths = sum(bool(client.FILE_PATH.search(v)) for v in own_text)
    check("No internal instructions or file paths in the added columns", not copied and not paths,
          f"{copied} copied, {paths} file paths")
    wb.close()
    return found


def _write_merged_evidence_pdf(store: Store, settings: Settings, job: dict, entries: list[dict], language,
                               kind: str, rows_spec: str, client_file: Path, delivered_name: str,
                               verification: list[dict], held_unreleased: bool, target: Path) -> None:
    """Write a delivery evidence PDF for a multi-batch or sliced package. Contains no post text."""
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontName="Helvetica", fontSize=8.8, leading=11.6)
    small = ParagraphStyle("small", parent=body, fontSize=7.8, leading=10, textColor=colors.HexColor("#444444"))
    cell = ParagraphStyle("cell", parent=body, fontSize=8, leading=10)
    bold = ParagraphStyle("bold", parent=cell, fontName="Helvetica-Bold")
    h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=15, leading=19,
                        textColor=colors.HexColor("#006100"))
    h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=10.5, leading=14,
                        spaceBefore=9, spaceAfter=3, textColor=colors.HexColor("#006100"))
    story = []
    para = lambda text, style=body: story.append(Paragraph(text, style))

    def table(data, widths):
        t = Table([[Paragraph(escape(str(c)), bold if i == 0 else cell) for c in row] for i, row in enumerate(data)],
                  colWidths=[w * cm for w in widths], repeatRows=1)
        t.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9AA5AD")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DAEEF3")),
            ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        story.extend([t, Spacer(1, 5)])

    para("{spot} &mdash; Delivery evidence", h1)
    status_note = "HELD, NOT RELEASED (experts' check package)" if held_unreleased else "Released delivery"
    para(escape(f"{job['name']}, {language.name} · {status_note}. Written "
                f"{dt.datetime.now().astimezone().strftime('%d %B %Y %H:%M')}. This record contains no post text."), small)

    versions = Counter(e["result"]["prompt_version"] for e in entries if e["result"] is not None)
    cats = Counter(e["result"]["category"] for e in entries if e["result"] is not None and e["result"]["category"])
    assessed = sum(1 for e in entries if e["result"] is not None and e["result"]["verdict"] != verdicts.NOT_ASSESSED)
    unsure = sum(1 for e in entries if e["result"] is not None and e["result"]["unsure"])
    antisemitic = sum(n for cat, n in cats.items() if cat != CLEAN)

    para("1. What was packaged", h2)
    table([
        ["Item", "Value"],
        ["File", delivered_name],
        ["File fingerprint (SHA-256)", _sha256(client_file)],
        ["Package kind", kind + (" — held, not released" if held_unreleased else "")],
        ["Job", f"{job['name']} ({job['id']})"],
        ["Rows", f"{len(entries):,} rows (range {rows_spec})"],
        ["Assessed", f"{assessed:,} assessed · {len(entries) - assessed:,} not assessed · {unsure:,} unsure · {antisemitic:,} antisemitic"],
        ["Instruction version(s)", ", ".join(f"{v} ({n})" for v, n in versions.most_common()) or "none"],
    ], [4.8, 12.2])

    para("2. AI roles and versions", h2)
    para("Client files and evidence records name AI roles and version numbers only, never underlying model names.", small)
    reg = client.register(settings)
    used_models = {(e["result"]["model"], e["result"]["model_digest"]) for e in entries if e["result"] is not None}
    role_rows = []
    seen_roles = set()
    for model, digest in sorted(used_models):
        for role_name in client.ROLES:
            entry = next(x for x in reg[role_name] if x["model"] == model and x["digest"] == digest)
            key = (role_name, entry["version"])
            if key in seen_roles:
                continue
            seen_roles.add(key)
            role_rows.append([f"{role_name} v{entry['version']}", evidence.TASKS[role_name], entry["since"]])
    if role_rows:
        table([["Role and version", "Task", "In use since"]] + role_rows, [4.0, 10.2, 2.8])

    para("3. File verification", h2)
    v_rows = [["Check", "Result", "Detail"]] + [
        [c["name"], "PASS" if c["ok"] else "FAIL", c["detail"]] for c in verification
    ]
    table(v_rows, [8.0, 2.0, 7.0])

    para("4. Category distribution", h2)
    c_rows = [["Category", "Rows"]] + [[k, str(v)] for k, v in cats.most_common()]
    table(c_rows, [11.0, 6.0])

    doc = SimpleDocTemplate(str(target), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=1.8 * cm)
    doc.build(story)
    os.chmod(target, 0o600)


def _write_experts_sheet(client_xlsx: Path, job_name: str, language_code: str, language_name: str,
                         target: Path) -> int:
    """Build the 3-tab blind experts' review workbook directly from the written client file."""
    wb_in = load_workbook(client_xlsx, read_only=True, data_only=True)
    ws_in = wb_in.worksheets[0]
    rows = list(ws_in.iter_rows(values_only=True))
    wb_in.close()
    if len(rows) < 2:
        raise PackageError("Client file has no data rows for experts' sheet")
    head = [str(v or "").strip() for v in rows[0]]
    low = [h.lower() for h in head]
    id_col = next((i for i, h in enumerate(low) if h in ("id", "item id", "item number", "primary key", "post id")), 0)
    text_col = next((i for i, h in enumerate(low)
                     if h in ("post text", "content", "text", "message", "body", "post")), min(1, len(head) - 1))
    cat_col = head.index("Assigned Category")
    reason_col = head.index("Explanation / Reasoning")
    quote_col = head.index("SPOT Evidence Quote")
    rid_col = head.index("SPOT Result ID")
    data = [r for r in rows[1:] if r and r[id_col] is not None]

    wb = Workbook()
    how = wb.active
    how.title = "How to fill in"
    lines = [
        (f"Your experts' check of {len(data):,} {language_name} posts", True),
        ("", False),
        (f"1. Tab '1 Your categories' lists {len(data):,} posts from {job_name}. Please choose your category in the "
         "yellow column. The IHRA example and a note are optional.", False),
        ("2. Please fill in tab 1 before looking at {spot}'s answers (tab 2 and the attached {spot} file), so that "
         "your judgement is independent. Your categories are the reference we measure {spot} against.", False),
        ("3. Tab '2 SPOT's answers' shows {spot}'s category, explanation and evidence quote. A brief note where you "
         "disagree helps most.", False),
        ("'Cannot decide' is a valid answer, for example when a post is cut off or lacks needed context.", False),
    ]
    if language_code == "hu":
        lines += [
            ("", False),
            ("Kitöltési útmutató (magyarul)", True),
            (f"1. Az '1 Your categories' lap a {job_name} {len(data):,} bejegyzését tartalmazza. Kérjük, a sárga "
             "oszlopban válassza ki a kategóriát. Az IHRA-példa és a megjegyzés nem kötelező.", False),
            ("2. Kérjük, az 1. lapot töltse ki, mielőtt megnézi a {spot} válaszait (2. lap és a mellékelt {spot}-fájl), "
             "hogy az ítélet a sajátja legyen.", False),
            ("3. A '2 SPOT's answers' lap mutatja a {spot} kategóriáját, indoklását és idézetét.", False),
            ("A 'Cannot decide' (nem eldönthető) is érvényes válasz.", False),
        ]
    for text, is_bold in lines:
        how.append([text])
        how.cell(how.max_row, 1).font = Font(bold=is_bold, size=12 if is_bold else 11)
        how.cell(how.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")
    how.column_dimensions["A"].width = 120

    one = wb.create_sheet("1 Your categories")
    one.append(["ID", "Post text", "YOUR CATEGORY", "IHRA example that decides it (1-11 or none)",
                "Your note (optional)"])
    for r in data:
        one.append([r[id_col], r[text_col], None, None, None])

    two = wb.create_sheet("2 SPOT's answers")
    two.append(["ID", "SPOT category", "SPOT explanation", "SPOT evidence quote",
                "Your view of SPOT's answer (optional)", "SPOT Result ID"])
    for r in data:
        two.append([r[id_col], r[cat_col], r[reason_col], r[quote_col], None, r[rid_col]])

    for ws, widths, inputs in ((one, (10, 90, 24, 22, 40), "CDE"), (two, (10, 24, 70, 40, 40, 32), "E")):
        for i, w in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = w
        for cell in ws[1]:
            cell.font, cell.fill, cell.alignment = Font(bold=True), HEAD, WRAP
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = WRAP
                if cell.column_letter in inputs:
                    cell.fill = YELLOW
        ws.freeze_panes = "B2"

    end = len(data) + 1
    for formula, area in ((EXPERT_CATEGORIES, f"C2:C{end}"), (IHRA_CHOICES, f"D2:D{end}")):
        dv = DataValidation(type="list", formula1=f'"{formula}"', allow_blank=True)
        dv.add(area)
        one.add_data_validation(dv)

    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        wb.save(handle)
    return len(data)


def _write_letter_docx(target: Path, *, title: str, paragraphs: list[tuple[str, str]]) -> None:
    """Write a minimal valid OOXML Word (.docx) covering letter using stdlib zipfile only."""
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body_xml = []
    for style_id, text in paragraphs:
        ppr = f'<w:pPr><w:pStyle w:val="{style_id}"/></w:pPr>' if style_id != "Normal" else ""
        body_xml.append(f'<w:p>{ppr}<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>')

    def mk_style(sid, name, sz, bold=False, color=None, before=0, after=100):
        rpr = f'<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>'
        if bold:
            rpr += "<w:b/>"
        if color:
            rpr += f'<w:color w:val="{color}"/>'
        default = ' w:default="1"' if sid == "Normal" else ""
        base = "" if sid == "Normal" else '<w:basedOn w:val="Normal"/>'
        return (f'<w:style w:type="paragraph" w:styleId="{sid}"{default}><w:name w:val="{name}"/>{base}'
                f'<w:pPr><w:spacing w:before="{before}" w:after="{after}"/></w:pPr><w:rPr>{rpr}</w:rPr></w:style>')

    styles_xml = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {ns}>'
                  + mk_style("Normal", "Normal", 20, after=100)
                  + mk_style("Heading1", "heading 1", 28, True, "006100", 160, 120)
                  + mk_style("Heading2", "heading 2", 22, True, "006100", 120, 80)
                  + "</w:styles>")
    doc_xml = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {ns}><w:body>'
               + "".join(body_xml)
               + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                 '<w:pgMar w:top="1021" w:right="1134" w:bottom="1021" w:left="1134"/></w:sectPr>'
                 '</w:body></w:document>')
    word_ct = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    ct_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              f'<Override PartName="/word/document.xml" ContentType="{word_ct}.document.main+xml"/>'
              f'<Override PartName="/word/styles.xml" ContentType="{word_ct}.styles+xml"/></Types>')
    rel_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rels_root = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 f'<Relationship Id="rId1" Type="{rel_ns}/officeDocument" Target="word/document.xml"/></Relationships>')
    rels_doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rId1" Type="{rel_ns}/styles" Target="styles.xml"/></Relationships>')
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct_xml)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", rels_doc)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/styles.xml", styles_xml)
    os.chmod(target, 0o600)


def build_package(store: Store, settings: Settings, job_ref: str, *, rows_spec: str = "all",
                  kind: str = "delivery", name: str | None = None, recipient: str = "",
                  note: str = "", out_dir: Path | None = None, by: str = "owner") -> dict:
    """Build a verified client package (delivery or experts-check), register it in deliveries, and log it."""
    if kind not in KINDS:
        raise PackageError(f"Package kind must be one of {KINDS}")
    job = _resolve_job(store, settings, job_ref)
    language = load_language(job["language"])
    total_received = sum(p["batch"]["row_count"] for p in job["parts"] if p["batch"] is not None)
    start, end = parse_rows_spec(rows_spec, total_received)
    entries, parts_used = _collect_job_rows(store, job, start, end)
    if not entries:
        raise PackageError(f"No judged rows found in range {start}-{end} of {job['name']}")

    versions = Counter(e["result"]["prompt_version"] for e in entries if e["result"] is not None)
    primary_version = versions.most_common(1)[0][0] if versions else language.prompt_version
    sample_res = next((e["result"] for e in entries if e["result"] is not None), None)
    released = False
    if sample_res is not None:
        released = _language_released(
            language, sample_res["prompt_version"], json.loads(sample_res["options_json"]),
            sample_res["model"], sample_res["model_digest"]
        )
    held_unreleased = not released
    if kind == "delivery" and held_unreleased:
        raise PackageError(
            f"{language.name} ({primary_version}) is not released yet; cannot build a 'delivery' package. "
            "Use --kind experts-check for an experts' check package (marked 'held, not released')."
        )

    date_str = time.strftime("%Y-%m-%d")
    slug = _slug(name or (f"rows-{start}-{end}" if rows_spec != "all" else f"all-{len(entries)}"))
    base_dir = out_dir or (settings.box_dir / "client")
    base_dir.mkdir(parents=True, exist_ok=True)
    folder = base_dir / f"{language.code}_{slug}_{date_str}"
    suffix = 1
    while folder.exists():
        suffix += 1
        folder = base_dir / f"{language.code}_{slug}_{date_str}-{suffix}"
    folder.mkdir(mode=0o700, parents=True)

    lang_word = _slug(language.name)
    client_name = f"spot_{lang_word}_{slug}-categorised_{date_str}.xlsx"
    evidence_name = f"spot_{lang_word}_{slug}-categorised_{date_str}.evidence.pdf"
    experts_name = f"spot_{lang_word}_{slug}_your-categories_{date_str}.xlsx"
    letter_name = f"spot_{lang_word}_{slug}_letter_{date_str}.docx"

    client_path = folder / client_name
    evidence_path = folder / evidence_name
    experts_path = folder / experts_name
    letter_path = folder / letter_name

    # Single full batch: reuse client.build + client.verify + evidence.write for byte-identical fidelity
    single_full = len(parts_used) == 1 and parts_used[0]["full_match"]
    if single_full:
        p0 = parts_used[0]
        batch_id, round_no = p0["batch"]["batch_id"], p0["round"]["round_no"]
        round_id = p0["round"]["round_id"]
        info = client.build(store, settings, batch_id, round_no, client_path)
        os.chmod(client_path, 0o600)
        verification = client.verify(store, settings, batch_id, round_no, client_path, info)
        if not all(c["ok"] for c in verification):
            failed = [c["name"] for c in verification if not c["ok"]]
            raise PackageError(f"Client file verification failed: {', '.join(failed)}")
        report_row = store.db.execute(
            "SELECT report_json FROM reports WHERE round_id=? ORDER BY id DESC LIMIT 1", (round_id,)).fetchone()
        rep_data = json.loads(report_row["report_json"]) if report_row else checks.evaluate(store, round_id)
        evidence.write(store, settings, round_id, rep_data, client_path, info, verification,
                       evidence_path, delivered_name=client_name)
        os.chmod(evidence_path, 0o600)
    else:
        info = _build_merged_client_xlsx(store, settings, entries, language, client_path)
        verification = _verify_merged_client_xlsx(entries, language, client_path, info)
        if not all(c["ok"] for c in verification):
            failed = [c["name"] for c in verification if not c["ok"]]
            raise PackageError(f"Merged client file verification failed: {', '.join(failed)}")
        _write_merged_evidence_pdf(store, settings, job, entries, language, kind, f"{start}-{end}",
                                   client_path, client_name, verification, held_unreleased, evidence_path)

    files_meta = [
        {"name": client_name, "role": "client_xlsx", "sha256": _sha256(client_path),
         "bytes": client_path.stat().st_size},
        {"name": evidence_name, "role": "evidence_pdf", "sha256": _sha256(evidence_path),
         "bytes": evidence_path.stat().st_size},
    ]

    if kind == "experts-check":
        _write_experts_sheet(client_path, job["name"], language.code, language.name, experts_path)
        files_meta.append({"name": experts_name, "role": "experts_sheet", "sha256": _sha256(experts_path),
                           "bytes": experts_path.stat().st_size})

    # Covering letter
    cats = Counter(e["result"]["category"] for e in entries if e["result"] is not None and e["result"]["category"])
    antisemitic = sum(n for c, n in cats.items() if c != CLEAN)
    unsure = sum(1 for e in entries if e["result"] is not None and e["result"]["unsure"])
    not_assessed = sum(1 for e in entries if e["result"] is None or e["result"]["verdict"] == verdicts.NOT_ASSESSED)
    ver_summary = ", ".join(f"{v} ({n})" for v, n in versions.most_common()) or primary_version
    status_line = ("Status: HELD, NOT RELEASED — for expert review and reference building only."
                   if held_unreleased else "Status: Released delivery.")
    letter_paras = [
        ("Heading1", f"{{spot}} — {language.name} {'Experts Check' if kind == 'experts-check' else 'Delivery'} ({date_str})"),
        ("Normal", status_line),
        ("Heading2", "1. Summary"),
        ("Normal", f"Source sheet: {job['name']} — rows {start:,} to {end:,} ({len(entries):,} posts)."),
        ("Normal", f"Instruction version(s): {ver_summary}."),
        ("Normal", f"Results: {antisemitic:,} antisemitic, {len(entries) - antisemitic - not_assessed:,} Not Antisemitic, "
                   f"{unsure:,} marked unsure, {not_assessed:,} not assessed."),
        ("Heading2", "2. Files included"),
        ("Normal", f"• {client_name} (SHA-256: {files_meta[0]['sha256']})"),
        ("Normal", f"• {evidence_name} (delivery evidence record, no post text)"),
    ]
    if kind == "experts-check":
        letter_paras.append(("Normal", f"• {experts_name} (tab 1 blind for your categories; tab 2 {{spot}}'s answers)"))
    if note.strip():
        letter_paras += [("Heading2", "3. Notes"), ("Normal", note.strip())]
    _write_letter_docx(letter_path, title=f"spot {language.name}", paragraphs=letter_paras)
    files_meta.append({"name": letter_name, "role": "letter_docx", "sha256": _sha256(letter_path),
                       "bytes": letter_path.stat().st_size})

    package_id = f"{language.code}-{slug}-{date_str}" + (f"-{suffix}" if suffix > 1 else "")
    now = int(time.time())
    data_sha = files_meta[0]["sha256"]
    with store.transaction() as db:
        db.execute(
            "INSERT INTO deliveries(package_id, job_id, job_name, language, kind, version, rows_spec, row_count, "
            "folder, files_json, data_sha256, held_unreleased, built_at, built_by, recipient, note, backfilled) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
            (package_id, job["id"], job["name"], language.code, kind, primary_version, f"{start}-{end}",
             len(entries), str(folder), json.dumps(files_meta, ensure_ascii=False), data_sha,
             int(held_unreleased), now, by, recipient.strip(), note.strip()),
        )
    summary = (f"Package '{package_id}' ({kind}) built for {job['name']} ({language.code}, rows {start}-{end}, "
               f"{len(entries)} posts, {primary_version}; {antisemitic} antisemitic, {unsure} unsure"
               + ("; held, not released" if held_unreleased else "") + f") in {folder.name}")
    jid = store.journal_add(
        "client_package", summary, by=by, language=language.code, version=primary_version,
        details={"package_id": package_id, "job_id": job["id"], "kind": kind, "rows": len(entries),
                 "rows_spec": f"{start}-{end}", "folder": str(folder), "sha256": data_sha,
                 "held_unreleased": held_unreleased, "files": files_meta,
                 "checks_passed": len(verification)},
    )
    return _row_to_dict(store.db.execute("SELECT * FROM deliveries WHERE package_id=?", (package_id,)).fetchone(),
                        journal=jid)


def _row_to_dict(row, *, journal: int | None = None) -> dict:
    d = {
        "package_id": row["package_id"],
        "job_id": row["job_id"],
        "job_name": row["job_name"],
        "language": row["language"],
        "kind": row["kind"],
        "version": row["version"],
        "rows_spec": row["rows_spec"],
        "row_count": row["row_count"],
        "folder": row["folder"],
        "folder_exists": Path(row["folder"]).is_dir(),
        "files": json.loads(row["files_json"]),
        "data_sha256": row["data_sha256"],
        "held_unreleased": bool(row["held_unreleased"]),
        "built_at": row["built_at"],
        "built_by": row["built_by"],
        "sent_at": row["sent_at"],
        "sent_by": row["sent_by"],
        "recipient": row["recipient"],
        "note": row["note"],
        "backfilled": bool(row["backfilled"]),
    }
    if journal is not None:
        d["journal"] = journal
    return d


def list_deliveries(store: Store, *, job_id: str | None = None, language: str | None = None) -> list[dict]:
    """Every registered client package, newest first."""
    clauses, params = [], []
    if job_id:
        clauses.append("job_id=?")
        params.append(job_id)
    if language:
        clauses.append("language=?")
        params.append(language)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = store.db.execute(f"SELECT * FROM deliveries {where} ORDER BY built_at DESC, package_id DESC",
                            params).fetchall()
    return [_row_to_dict(r) for r in rows]


def mark_sent(store: Store, package_id: str, *, recipient: str = "", note: str = "", by: str = "owner") -> dict:
    """Record that the owner sent a package to the client. Logged in the training log."""
    row = store.db.execute("SELECT * FROM deliveries WHERE package_id=?", (package_id,)).fetchone()
    if row is None:
        raise KeyError(f"No package '{package_id}'")
    now = int(time.time())
    final_recipient = recipient.strip() or row["recipient"]
    final_note = note.strip() or row["note"]
    with store.transaction() as db:
        db.execute("UPDATE deliveries SET sent_at=?, sent_by=?, recipient=?, note=? WHERE package_id=?",
                   (now, by, final_recipient, final_note, package_id))
    summary = (f"Package '{package_id}' marked as sent"
               + (f" to {final_recipient}" if final_recipient else "")
               + (f" ({final_note})" if final_note else ""))
    jid = store.journal_add(
        "delivery_sent", summary, by=by, language=row["language"], version=row["version"],
        details={"package_id": package_id, "folder": row["folder"], "data_sha256": row["data_sha256"],
                 "recipient": final_recipient, "note": final_note},
    )
    return _row_to_dict(store.db.execute("SELECT * FROM deliveries WHERE package_id=?", (package_id,)).fetchone(),
                        journal=jid)


def _file_role(name: str) -> str:
    low = name.lower()
    if low.endswith(".evidence.pdf") or "delivery-evidence" in low:
        return "evidence_pdf"
    if "your-categories" in low or "your-decisions" in low:
        return "experts_sheet"
    if low.endswith(".docx"):
        return "letter_docx"
    if low.endswith(".xlsx"):
        return "client_xlsx"
    if low.endswith(".zip"):
        return "archive_zip"
    return "other"


def backfill_deliveries(store: Store, settings: Settings, *, by: str = "owner") -> list[dict]:
    """Scan box/client/ and register any existing packages not yet in deliveries (marked backfilled)."""
    client_dir = settings.box_dir / "client"
    if not client_dir.is_dir():
        return []
    existing_folders = {r["folder"] for r in store.db.execute("SELECT folder FROM deliveries")}
    existing_ids = {r["package_id"] for r in store.db.execute("SELECT package_id FROM deliveries")}

    # Discover known sent markers & metadata from historical journal entries
    journal_meta: dict[str, dict] = {}
    sent_folders: dict[str, tuple[int, str]] = {}
    for e in store.db.execute("SELECT id, at, by, version, summary, details_json FROM journal WHERE kind='client_package' ORDER BY id"):
        details = json.loads(e["details_json"] or "{}")
        fld = str(details.get("folder") or "").rstrip("/")
        if not fld:
            continue
        if details.get("sent_by"):
            sent_folders[Path(fld).name] = (e["at"], details["sent_by"])
        else:
            journal_meta[Path(fld).name] = {
                "version": e["version"] or "", "rows": details.get("rows") or 0,
                "at": e["at"], "by": e["by"],
            }

    all_jobs = jobs.grouped(store, settings)
    added: list[dict] = []
    for folder in sorted(client_dir.iterdir()):
        if not folder.is_dir() or folder.name.startswith(".") or folder.name == "superseded":
            continue
        if str(folder) in existing_folders or folder.name in existing_ids:
            continue
        files = [p for p in sorted(folder.iterdir()) if p.is_file() and not p.name.startswith((".", "~$"))]
        # Only register outbound SPOT packages (must have a SPOT client xlsx or evidence pdf)
        roles = [_file_role(p.name) for p in files]
        if "client_xlsx" not in roles or "evidence_pdf" not in roles:
            continue
        m = re.match(r"^([a-z]{2})_(.+)$", folder.name)
        lang = m.group(1) if m else "unknown"
        files_meta = [{"name": p.name, "role": _file_role(p.name), "sha256": _sha256(p),
                       "bytes": p.stat().st_size} for p in files]
        primary_file = next(f for f in files_meta if f["role"] == "client_xlsx")
        kind = "experts-check" if "experts_sheet" in roles else "delivery"
        jmeta = journal_meta.get(folder.name, {})
        matched_job = next((j for j in all_jobs if j["language"] == lang and j["split"]), None)
        version = jmeta.get("version") or "historical"
        row_count = int(jmeta.get("rows") or 0)
        if not row_count:
            # Quick infer from folder name (e.g. first-500, next-500, test-200)
            rm = re.search(r"(\d{2,5})", folder.name)
            row_count = int(rm.group(1)) if rm else 0
        built_at = int(jmeta.get("at") or folder.stat().st_mtime)
        sent_at, sent_by = sent_folders.get(folder.name, (None, None))
        held = int(lang == "hu")
        with store.transaction() as db:
            db.execute(
                "INSERT INTO deliveries(package_id, job_id, job_name, language, kind, version, rows_spec, "
                "row_count, folder, files_json, data_sha256, held_unreleased, built_at, built_by, "
                "sent_at, sent_by, recipient, note, backfilled) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
                (folder.name, matched_job["id"] if matched_job else None,
                 matched_job["name"] if matched_job else folder.name, lang, kind, version,
                 f"{row_count} rows" if row_count else "unknown", row_count, str(folder),
                 json.dumps(files_meta, ensure_ascii=False), primary_file["sha256"], held,
                 built_at, jmeta.get("by") or "historical", sent_at, sent_by, "",
                 "Backfilled from existing box/client folder; owner confirms sent status", ),
            )
        added.append(_row_to_dict(store.db.execute("SELECT * FROM deliveries WHERE package_id=?",
                                                   (folder.name,)).fetchone()))
    if added:
        store.journal_add(
            "delivery_backfill",
            f"Backfilled {len(added)} existing client package(s) into the deliveries register: "
            + ", ".join(p["package_id"] for p in added),
            by=by, details={"packages": [p["package_id"] for p in added]},
        )
    return added
