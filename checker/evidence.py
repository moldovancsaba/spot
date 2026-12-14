"""The delivery evidence record (PDF) written next to every client file. It contains no post text.

It states what was delivered (with the file's fingerprint), what produced it (the role versions and the exact
model behind each, from the register), how the delivery came about (its rounds), the automatic checks on the
group, the check of the written file, the results, what the test figures rest on, and the limits.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import platform
import subprocess
import urllib.request
from collections import Counter
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

from . import __version__, client, formats, jobs
from . import verdict as verdicts
from .config import Settings
from .prompt import load_language
from .store import Store

CHECK_LABELS = {
    "round_finished": "Every row of the group was processed", "every_row_answered": "Every row has a result",
    "few_unassessable_rows": "Few rows could not be assessed", "quotes_come_from_the_post": "Quotations come from the post",
    "reasons_are_concise": "Explanations are concise", "reasons_are_not_stock_text": "No repeated stock explanations",
    "unsure_not_excessive": "Not too many unsure rows", "no_category_flood": "No flood of one category",
    "categories_close_to_last_accepted_batch": "Category mix close to the last accepted group",
    "language_tested": "The language has been tested", "model_and_prompt_are_the_tested_ones": "Model and instructions are tested or released by the owner",
    "their_flag_column_present": "The sender's category column is present", "original_columns_unchanged": "The sender's columns are unchanged",
    "model_registered": "Every result's model is in the model register", "client_file_verified": "The client file passed its own check",
}
TASKS = {"The Judge": "Assesses each post", "The Cleaner": "Clears the model before each post",
         "The Shortener": "Shortens long explanations", "The Healer": "Health test after five failures in a row"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _local(seconds: float) -> str:
    return dt.datetime.fromtimestamp(seconds).astimezone().strftime("%Y-%m-%d %H:%M")


def _computer(settings: Settings) -> str:
    try:
        memory = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5).stdout)
        chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, ValueError, subprocess.TimeoutExpired):
        memory, chip = 0, ""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(settings.model.url + "/api/version", timeout=5) as r:
            server = "local runtime " + json.loads(r.read()).get("version", "?")
    except Exception:  # noqa: BLE001 - the record says it could not be read
        server = "local runtime version not readable at the time of writing"
    return f"{chip or platform.machine()}, {memory / 2**30:.0f} GB memory, macOS {platform.mac_ver()[0]}, {server}"


def write(store: Store, settings: Settings, round_id: str, report: dict, client_file: Path, info: dict,
          verification: list[dict], target: Path, delivered_name: str) -> None:
    """client_file is the written file (its fingerprint is recorded); delivered_name is the name it is delivered under."""
    round_row = store.round(round_id)
    batch_id, round_no = round_row["batch_id"], round_row["round_no"]
    batch = store.batch(batch_id)
    language = load_language(batch["language"])
    latest = store.latest_results(batch_id, up_to_round=round_no)
    rows = list(store.rows(batch_id))
    verdict_counts = Counter(r["verdict"] for r in latest.values())
    not_assessed = len(rows) - sum(verdict_counts[v] for v in (verdicts.CONFIRM, verdicts.DISPUTE, verdicts.UNSURE, verdicts.NO_FLAG))
    disputes = Counter(r["dispute_type"] for r in latest.values() if r["verdict"] == verdicts.DISPUTE)
    times = sorted(t for t in (client._first_judged(store, r) for r in latest.values()) if t)
    codes = Counter(c for r in latest.values() for c in json.loads(r["codes_json"]))
    options = json.loads(round_row["options_json"])
    about = formats.about(settings, batch["file_sha256"])
    job = next((j for j in jobs.load(settings) if any(p["sha256"] == batch["file_sha256"] for p in j["parts"])), None)

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontName="Helvetica", fontSize=8.8, leading=11.6)
    small = ParagraphStyle("small", parent=body, fontSize=7.8, leading=10, textColor=colors.HexColor("#444444"))
    cell = ParagraphStyle("cell", parent=body, fontSize=8, leading=10)
    bold = ParagraphStyle("bold", parent=cell, fontName="Helvetica-Bold")
    h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=colors.HexColor("#006100"))
    h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=10.5, leading=14, spaceBefore=9, spaceAfter=3,
                        textColor=colors.HexColor("#006100"))
    story = []
    para = lambda text, style=body: story.append(Paragraph(text, style))

    def table(data, widths, bold_last=False):
        t = Table([[Paragraph(escape(str(c)), bold if i == 0 or (bold_last and i == len(data) - 1) else cell) for c in row]
                   for i, row in enumerate(data)], colWidths=[w * cm for w in widths], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9AA5AD")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DAEEF3")),
                               ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                               ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        story.extend([t, Spacer(1, 5)])

    para("{spot} &mdash; Delivery evidence", h1)
    para(escape(f"{batch['source_name']}, {language.name}. Written {dt.datetime.now().astimezone().strftime('%d %B %Y %H:%M')}. "
                "This record contains no post text."), small)

    para("1. What was delivered", h2)
    which = f"all {len(rows)} rows of the sheet as received"
    if about:
        kind = "that have a category" if about["kind"] == "with_category" else "that have no category"
        which = (f"rows {about['positions'][0]:,} to {about['positions'][1]:,} of the job's rows {kind}, in sheet order "
                 f"(sheet rows {about['sheet_rows'][0]:,} to {about['sheet_rows'][1]:,} of {about['original_name']})")
    data = [["Item", "Value"], ["File", delivered_name], ["File fingerprint (SHA-256)", sha256(client_file)],
            ["Rows and columns", f"{len(rows)} rows; the sender's columns, then the added columns up to column "
                                 f"{client.get_column_letter(info['columns'])}"],
            ["Which rows", which], ["Formatting taken from", info["source_kind"]]]
    if about:
        data.append(["Sender's original sheet", f"{about['original_name']}; SHA-256 {about['original_sha256']}"])
    if job:
        data.append(["Job", f"{job['name']}: {job['sheet_rows']:,} rows, {job['flagged_rows']:,} with a category"])
    data += [["Assessed", f"{len(rows) - not_assessed} rows; {not_assessed} not assessed"],
             ["Assessed by The Judge between", f"{times[0]} and {times[-1]} (UTC)" if times else "no row assessed"]]
    table(data, [4.6, 12.4])

    para("2. What produced the results", h2)
    table([["Item", "Value"],
           ["Judging instructions", f"version {round_row['prompt_version']} ({language.name})"],
           ["Category list", f"{client.TAXONOMY_VERSION} (seven categories)"],
           ["Software", f"{{spot}} checker {__version__}"],
           ["Settings", f"temperature {options.get('temperature')}, top_k {options.get('top_k')}, context {options.get('num_ctx')}, "
                        f"thinking off, seed {options.get('seed')}; one request per post; the sender's category is not shown to The Judge"],
           ["Computer", _computer(settings)]], [4.6, 12.4])
    para("The client file and this evidence record name the AI roles and their version numbers only (never underlying "
         "model names). When the engine behind a role changes, the role keeps its name and gets the next version number; "
         "the internal model register keeps the mapping.")
    register = client.register(settings)
    used_models = {(r["model"], r["model_digest"]) for r in latest.values()}
    healer_runs = store.db.execute(
        f"SELECT COUNT(*) FROM events WHERE kind IN ({','.join('?' * len(client.HEALER_EVENTS))}) AND ref IN "
        f"(SELECT round_id FROM rounds WHERE batch_id=? AND round_no<=?)", (*client.HEALER_EVENTS, batch_id, round_no)).fetchone()[0]
    used = {"The Judge": f"{len(rows) - not_assessed} rows", "The Cleaner": "before each assessment",
            "The Shortener": f"{codes[client.SHORTENED]} rows", "The Healer": f"{healer_runs} times" if healer_runs else "not needed"}
    role_rows = []
    seen_roles = set()
    for model, digest in sorted(used_models):
        for name in client.ROLES:
            entry = next(e for e in register[name] if e["model"] == model and e["digest"] == digest)
            key = (name, entry["version"])
            if key in seen_roles:
                continue
            seen_roles.add(key)
            role_rows.append([f"{name} v{entry['version']}", TASKS[name], entry["since"], used[name]])
    table([["Role and version", "Task", "In use since", "Used in this delivery"]] + role_rows, [3.4, 7.6, 2.6, 3.4])

    para("3. How this delivery came about", h2)
    history = []
    for r in store.rounds(batch_id):
        if r["round_no"] > round_no:
            continue
        made = store.db.execute("SELECT COUNT(*), MIN(created_at), MAX(created_at), SUM(reused) FROM results WHERE round_id=?",
                                (r["round_id"],)).fetchone()
        kinds = [(k, d or "") for k, d in store.db.execute(
            "SELECT kind, detail FROM events WHERE ref=? ORDER BY id", (r["round_id"],))]
        notes = [f"stopped early: {d[:160]}" for k, d in kinds if k == "stopped_early"]
        pauses = sum(1 for k, d in kinds if k == "round_status" and d.strip().endswith("paused"))
        if pauses:
            notes.append(f"paused {pauses} time{'s' if pauses > 1 else ''} and resumed (for example for a restart or for memory)")
        notes += [f"The Healer: {d[:120]}" for k, d in kinds if k in client.HEALER_EVENTS]
        if made[3]:
            notes.append(f"{made[3]} answers reused from earlier rounds")
        note = "; ".join(notes)
        span = f"{_local(made[1])} to {_local(made[2])}" if made[1] else "no results"
        history.append([r["round_no"], r["status"].replace("_", " "), made[0], span, note or "-"])
    table([["Round", "Status", "Results", "Time", "What happened"]] + history, [1.4, 2.1, 1.4, 3.4, 8.7])

    para("4. The automatic checks on the whole group", h2)
    passed = sum(c["status"] == "pass" for c in report["checks"])
    para(f"{passed} of {len(report['checks'])} checks passed." + (" The group was released." if report.get("passed") else
                                                                  " The group was held, not released."))
    def _safe_detail(c: dict) -> str:
        if c["name"] == "language_tested":
            return "tested version recorded for this language" if c["status"] == "pass" else "this language is not released for regular delivery yet"
        if c["name"] == "model_and_prompt_are_the_tested_ones":
            return ("all results come from a tested, or owner-released, role version and instructions"
                    if c["status"] == "pass" else "this instruction version is not released for regular delivery yet")
        return c["detail"]

    table([["Check", "Result", "Detail"]] + [[CHECK_LABELS.get(c["name"], c["name"]), c["status"], _safe_detail(c)] for c in report["checks"]],
          [6.0, 1.5, 9.5])

    para("5. The client file checked after it was written", h2)
    table([["Check", "Result", "Detail"]] + [[v["name"], "pass" if v["ok"] else "FAIL", v["detail"]] for v in verification],
          [11.6, 1.6, 3.8])
    para("The written file is opened again and compared with the received rows and the saved results.", small)

    para("6. Results in this file", h2)
    outcome = [["Outcome", "Rows"],
               ["Same category as the sender's (confirm)", verdict_counts[verdicts.CONFIRM]],
               ["Dispute: sender antisemitic, we not antisemitic", disputes[verdicts.WE_CLEAN]],
               ["Dispute: both antisemitic, different category", disputes[verdicts.OTHER_CATEGORY]],
               ["Dispute: sender not antisemitic, we antisemitic", disputes[verdicts.WE_ANTISEMITIC]],
               ["Unsure: no conclusion", verdict_counts[verdicts.UNSURE]]]
    if verdict_counts[verdicts.NO_FLAG]:
        outcome.append(["No category from the sender: our category only", verdict_counts[verdicts.NO_FLAG]])
    outcome += [["Not assessed", not_assessed], ["Total", len(rows)]]
    table(outcome, [11, 6], bold_last=True)

    para("7. What the test figures rest on", h2)
    if language.trust:
        if language.trust.get("human_reference"):
            para(escape(language.trust.get("basis", "")) + " Judge Score and Confidence Score are shares of test cases "
                 "in which {spot} agreed with that reference; they are not probabilities for a single post.")
        else:
            para(escape(language.trust.get("basis", "")) + " The answer key was made by AI, not by people. Judge Score and "
                 "Confidence Score are shares of test cases in which it agreed; they are not probabilities for the single post.")
    else:
        para(escape(f"{language.name} has no test figures yet; Judge Score and Confidence Score say so in every row."))
    used = {res["prompt_version"] for res in latest.values()}
    for record in language.released or []:
        if record["prompt_version"] in used:
            para(escape(f"Judging instructions {record['prompt_version']}: {record['basis']} In those rows Judge Score "
                        "and Confidence Score say that no test figures exist."))

    para("8. Limits", h2)
    for line in (
        f"{sum(1 for r in latest.values() if r['quote_found'] == 0)} quotations that could not be found in their post are "
        "replaced by a note; those rows are marked unsure.",
        "SPOT Checked At shows when The Judge assessed the post; rows with identical text show the time of the shared assessment.",
        "No cell in the added columns is empty: where a value does not exist, the cell says why.",
        f"{codes['INCOMING_USES_OLD_NAME_STRUCTURAL']} rows use the older category name Structural Antisemitism, compared as "
        "Latent Antisemitism and marked." if codes["INCOMING_USES_OLD_NAME_STRUCTURAL"] else "",
        "No person has checked the rows one by one. The file does not rank posts by danger or threat.",
    ):
        if line:
            para("&bull; " + escape(line))
    story.append(Spacer(1, 6))
    para("Generated by the {spot} checker from its saved records. Rows can be matched to the saved results by Row Hash and "
         "SPOT Result ID.", small)

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.drawString(2 * cm, 1.2 * cm, f"{{spot}} delivery evidence, {batch['source_name']}"[:110])
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {document.page}")
        canvas.restoreState()

    SimpleDocTemplate(str(target), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
                      title="{spot} delivery evidence", author="{spot}").build(story, onFirstPage=footer, onLaterPages=footer)
