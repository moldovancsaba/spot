"""The file handed to the client: the sender's sheet, strictly extended.

The sender's columns and formatting stay as they were. To the right come the 24 report columns of {spot}'s
established layout and 8 columns with the comparison and its evidence. The owner's rules (2026-12-02):

- the AI roles are named The Judge, The Cleaner, The Shortener and The Healer, each with a version number
  from the register (docs/model_versions.json); exact model names never appear in the file;
- no added cell is empty: where a value does not exist, the cell says so and why;
- Judge Score and Confidence Score are the shares of test cases in which the answer key agreed with this kind
  of verdict and with this category, with their counts. They are not a probability for the single post.

`verify` reopens a written file and checks it against the received rows and the saved results.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import unicodedata
from collections import Counter
from copy import copy
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils import get_column_letter

from . import __version__, checks, formats, trust
from . import verdict as verdicts
from .config import Settings
from .export import REPORT_COLUMNS, TAXONOMY_VERSION, _comparable, _hash_of_cells, _restore
from .prompt import Language, language_for_version, load_language
from .store import Store

SPOT_COLUMNS = ["SPOT Verdict", "SPOT Dispute Type", "SPOT Evidence Quote", "SPOT Quote Found",
                "SPOT Test Support", "SPOT Test Evidence", "SPOT Result ID", "SPOT Checked At"]
COLUMNS = REPORT_COLUMNS + SPOT_COLUMNS
ROLES = ["The Judge", "The Cleaner", "The Shortener", "The Healer"]
FEW = 20  # fewer test cases than this are called "very few"
# A cell copies The Judge's instructions when it repeats this many words in a row from them. A reason may use a
# rule's words ("criticism of Israel like any other country"); a run this long means instructions leaked out.
INSTRUCTION_RUN = 25
FILE_PATH = re.compile(r"/users/|/private/|/volumes/|\b[a-z]:\\", re.IGNORECASE)
SHORTENED = "EXPLANATION_SHORTENED_FROM_LONG_REASONING"
WIDTHS = {"Raw Category": 22, "Assigned Category": 22, "Consensus Tier": 30, "Minority Report": 32, "Model Votes": 34,
          "Fallback Events": 32, "Judge Score": 36, "Judge Verdict": 16, "Confidence Score": 36, "Soft Signal Score": 36,
          "Soft Signal Flags": 36, "Soft Signal Evidence": 34, "Explanation / Reasoning": 70, "Flags": 44,
          "Model Version": 30, "Prompt Version": 18, "Taxonomy Version": 16, "SSOT Version": 36, "Pipeline Version": 16,
          "Run ID": 28, "Run Language": 14, "Review Mode": 30, "Review Required": 12, "Row Hash": 22,
          "SPOT Verdict": 14, "SPOT Dispute Type": 38, "SPOT Evidence Quote": 60, "SPOT Quote Found": 20,
          "SPOT Test Support": 20, "SPOT Test Evidence": 60, "SPOT Result ID": 36, "SPOT Checked At": 24}
WRAPPED = {"Consensus Tier", "Minority Report", "Model Votes", "Fallback Events", "Judge Score", "Confidence Score",
           "Soft Signal Score", "Soft Signal Flags", "Soft Signal Evidence", "Explanation / Reasoning", "Flags",
           "Model Version", "SSOT Version", "Review Mode", "SPOT Dispute Type", "SPOT Evidence Quote",
           "SPOT Quote Found", "SPOT Test Evidence"}
# Real model names only: a model family with its version or size tag (qwen3.8:27b, gemma3, llama3.1), a size tag
# after a name (name:27b), the model servers, or a digest. A bare "Gemma", "granite", "6b" or "§ 261b" in an
# explanation is an ordinary word or number, not a model name (2026-12-10: four groups were held for that).
_FAMILIES = r"(?:qwen|gemma|llama|mistral|deepseek|granite|apertus|phi|gpt-oss)"
MODEL_NAMES = re.compile(rf"\b{_FAMILIES}[-_]?\d[\w.]*(?::[\w.]+)?|\b{_FAMILIES}[\w.-]*:[\w.]+"
                         r"|\b[a-z][\w.-]*:\d+(?:\.\d+)?b\b|\b(?:ollama|huggingface|mlx)\b"
                         r"|\bdigest\b\W{0,3}[0-9a-f]{8,}", re.I)
JUDGE_VERDICT = {verdicts.CONFIRM: "Confirm", verdicts.DISPUTE: "Dispute", verdicts.UNSURE: "Unsure",
                 verdicts.NO_FLAG: "No category from the sender", verdicts.NOT_ASSESSED: "Not assessed"}
HEALER_EVENTS = ("hard_rows", "breaker_open")


class UnregisteredModel(Exception):
    """A result comes from a model that is not in the register, so its role version cannot be named."""


def register(settings: Settings) -> dict:
    try:
        return json.loads(Path(settings.model_register).read_text(encoding="utf-8"))["roles"]
    except (OSError, ValueError, KeyError) as exc:
        raise UnregisteredModel(f"the model register cannot be read ({type(exc).__name__})") from None


def roles_for(table: dict, model: str, digest: str) -> dict[str, str]:
    """{"The Judge": "The Judge v1", ...} for the model and digest that produced a result."""
    named = {}
    for name in ROLES:
        entry = next((e for e in table.get(name, []) if e["model"] == model and e["digest"] == digest), None)
        if entry is None:
            raise UnregisteredModel(f"{name}: {model} ({digest[:12]}) is not in the model register")
        named[name] = f"{name} v{entry['version']}"
    return named


def _reliability(figures: list) -> str:
    agreed, cases = figures
    return f"{agreed / cases:.2f} ({agreed} of {cases} test cases{'; very few cases' if cases < FEW else ''})"


def _why_not(codes: list[str], result) -> str:
    if result is None:
        return "no result for this row yet"
    if "EMPTY_TEXT" in codes:
        return "the post has no text"
    if "POST_TOO_LONG" in codes:
        return "the post is too long to assess"
    return "no usable answer for this row"


def values(row, result, language: Language, roles: dict | None, checked_at: str | None, healer_ran: bool,
           columns: dict) -> dict:
    """Every added column of one row, with a written value in each."""
    original = [_restore(v) for v in json.loads(row["cells_json"])]
    codes = json.loads(result["codes_json"]) if result is not None else []
    verdict = result["verdict"] if result is not None else verdicts.NOT_ASSESSED
    assessed = verdict in (verdicts.CONFIRM, verdicts.DISPUTE, verdicts.UNSURE, verdicts.NO_FLAG)
    why = _why_not(codes, result)
    category = (result["category"] or "") if result is not None else ""
    in_doubt = result is not None and (verdict == verdicts.UNSURE or trust.doubtful(result))
    measured_spec = (language.trust or {}).get("measured_with") or language.tested_with
    measured = result is not None and bool(language.trust) and checks.matches_test(
        measured_spec, result["model"], result["model_digest"], result["prompt_version"],
        json.loads(result["options_json"]))
    v = {}
    v["Raw Category"] = v["Assigned Category"] = category if assessed else f"Not assessed: {why}"
    v["Consensus Tier"] = "Not applicable: one judge, no vote"
    v["Minority Report"] = "None: one judge, so no minority view"
    model_asked = result is not None and "EMPTY_TEXT" not in codes and "POST_TOO_LONG" not in codes
    v["Model Votes"] = (f"The Judge: {category}" if assessed else "None: no usable answer from The Judge" if model_asked
                        else f"None: {why}, so The Judge was not asked")
    v["Fallback Events"] = ("The Healer ran during this round; see the evidence record" if healer_ran
                            else "None: The Healer was not needed")
    if model_asked and roles:
        named = [roles["The Judge"], roles["The Cleaner"]] + ([roles["The Shortener"]] if SHORTENED in codes else [])
        v["Model Version"] = "; ".join(named) + ("" if assessed else " (no usable answer)")
    else:
        v["Model Version"] = f"None: {why}, so no model was asked"
    v["Judge Verdict"] = JUDGE_VERDICT.get(verdict, "Not assessed")
    if not assessed:
        v["Judge Score"] = v["Confidence Score"] = "Not applicable: not assessed"
    elif in_doubt:
        v["Judge Score"] = v["Confidence Score"] = "Not available: no conclusion was reached on this row"
    elif not measured:
        v["Judge Score"] = v["Confidence Score"] = "Not available: this language, model or instruction version has no test figures"
    else:
        kind = verdicts.CONFIRM if verdict == verdicts.CONFIRM else result["dispute_type"]
        decision = language.trust.get("decisions", {}).get(kind) if kind else None
        v["Judge Score"] = (_reliability(decision) if decision else
                            "Not applicable: the sender gave no category" if verdict == verdicts.NO_FLAG else
                            "Not available: the test had no case of this kind")
        figures = language.trust.get("categories", {}).get(category)
        v["Confidence Score"] = _reliability(figures) if figures else "Not available: the test had no case of this category"
    v["Soft Signal Score"] = "Not applicable: no separate soft-signal step in this version"
    v["Soft Signal Flags"] = "None: no separate soft-signal step in this version"
    v["Soft Signal Evidence"] = "Not applicable: see SPOT Evidence Quote"
    v["Explanation / Reasoning"] = ((result["reason"] or "None: The Judge gave no explanation") if assessed
                                    else f"Not assessed: {why}")
    flags = set(codes)
    if verdict == verdicts.NOT_ASSESSED:
        flags.add("NOT_ASSESSED")
    if result is None:
        flags.add("NO_RESULT_THIS_ROW_FAILED_OR_PENDING")
    review = verdict in (verdicts.UNSURE, verdicts.NOT_ASSESSED) or (result is not None and trust.doubtful(result))
    if review:
        flags.add("REVIEW_REQUIRED")
    v["Flags"] = ";".join(sorted(flags)) or "None"
    v["Prompt Version"] = result["prompt_version"] if result is not None else "Not applicable: not assessed yet"
    v["Taxonomy Version"] = TAXONOMY_VERSION
    v["SSOT Version"] = "Not applicable: no separate policy file in this version"
    v["Pipeline Version"] = f"checker-{__version__}"
    v["Run ID"] = result["round_id"] if result is not None else "Not applicable: not assessed yet"
    v["Run Language"] = f"{language.code} ({language.name})"
    v["Review Mode"] = "None: no sample set aside for extra review"
    v["Review Required"] = "YES" if review else "NO"
    v["Row Hash"] = _hash_of_cells(original, columns)
    v["SPOT Verdict"] = verdict
    v["SPOT Dispute Type"] = (result["dispute_type"] if verdict == verdicts.DISPUTE else
                              "Not applicable: the categories match (confirm)" if verdict == verdicts.CONFIRM else
                              "Not applicable: the sender gave no category" if verdict == verdicts.NO_FLAG else
                              "Not applicable: unsure" if verdict == verdicts.UNSURE else "Not applicable: not assessed")
    if not assessed:
        v["SPOT Evidence Quote"] = v["SPOT Quote Found"] = "Not applicable: not assessed"
    elif result["quote_found"]:
        v["SPOT Quote Found"] = "yes"
        v["SPOT Evidence Quote"] = result["quote"] or "No quotation shown: The Judge gave none"
    else:
        v["SPOT Quote Found"] = "no"
        v["SPOT Evidence Quote"] = "No quotation shown: the model's quotation was not found in the post"
    support, evidence = ("", "")
    if result is not None and assessed:
        measured_spec = (language.trust or {}).get("measured_with") or language.tested_with
        measured_figures = checks.matches_test(measured_spec, result["model"], result["model_digest"],
                                               result["prompt_version"], json.loads(result["options_json"]))
        support, evidence = trust.support(language.trust, verdict=verdict, dispute_type=result["dispute_type"],
                                          category=result["category"], measured=measured_figures,
                                          in_doubt=trust.doubtful(result))
    v["SPOT Test Support"] = support or "Not applicable: not assessed"
    v["SPOT Test Evidence"] = evidence or "Not applicable: not assessed"
    v["SPOT Result ID"] = result["result_id"] if result is not None else "Not applicable: not assessed yet"
    v["SPOT Checked At"] = checked_at or "Not applicable: not assessed"
    return v


def _first_judged(store: Store, result) -> str | None:
    """When The Judge assessed this post: for a reused answer, the time of the first assessment."""
    if result is None or result["verdict"] == verdicts.NOT_ASSESSED:
        return None
    first = None
    if result["answer_key"]:
        first = store.db.execute("SELECT MIN(created_at) FROM results WHERE answer_key=? AND reused=0",
                                 (result["answer_key"],)).fetchone()[0]
    first = first or result["created_at"]
    return dt.datetime.fromtimestamp(first, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def _put(sheet, row: int, column: int, value, style) -> None:
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub("", value)
    if value in (None, ""):
        raise ValueError(f"an empty value for row {row}, column {column}")
    cell = sheet.cell(row, column)
    cell._style = copy(style)
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"  # text that starts with "=" stays text, never becomes a formula


def build(store: Store, settings: Settings, batch_id: str, round_no: int, target: Path) -> dict:
    """Write the client file for one batch and round. Returns what it was built from."""
    batch = store.batch(batch_id)
    rows = list(store.rows(batch_id))
    columns = json.loads(batch["columns_json"])
    width = len(json.loads(batch["header_json"]))
    language = load_language(batch["language"])
    latest = store.latest_results(batch_id, up_to_round=round_no)
    table = register(settings)
    roles_by_model: dict[tuple, dict] = {}
    for result in latest.values():
        key = (result["model"], result["model_digest"])
        if key not in roles_by_model:
            roles_by_model[key] = roles_for(table, *key)
    round_ids = {r["round_id"] for r in store.rounds(batch_id) if r["round_no"] <= round_no}
    healer = {ref for (ref,) in store.db.execute(
        f"SELECT ref FROM events WHERE kind IN ({','.join('?' * len(HEALER_EVENTS))})", HEALER_EVENTS)} & round_ids

    source, source_kind = formats.source_for(settings, batch, rows)
    book = load_workbook(source)
    sheet = book.worksheets[0]
    first_row = rows[0]["row_no"]
    header_style = copy(sheet.cell(1, width)._style)
    plain_style = copy(sheet.cell(first_row, 1)._style)
    wrap_style = copy(sheet.cell(first_row, columns.get("text", 0) + 1)._style)
    start = max(sheet.max_column, width) + 1
    for offset, name in enumerate(COLUMNS):
        _put(sheet, 1, start + offset, name, header_style)
        sheet.column_dimensions[get_column_letter(start + offset)].width = WIDTHS[name]
    for row in rows:
        result = latest.get(row["row_no"])
        roles = roles_by_model.get((result["model"], result["model_digest"])) if result is not None else None
        healer_ran = result is not None and result["round_id"] in healer
        row_values = values(row, result, language, roles, _first_judged(store, result), healer_ran, columns)
        for offset, name in enumerate(COLUMNS):
            _put(sheet, row["row_no"], start + offset, row_values[name], wrap_style if name in WRAPPED else plain_style)
    last_row = max(r["row_no"] for r in rows)
    if sheet.auto_filter.ref:
        sheet.auto_filter.ref = f"A1:{get_column_letter(start + len(COLUMNS) - 1)}{last_row}"
    book.save(target)
    book.close()
    return {"source": str(source), "source_kind": source_kind, "rows": len(rows), "first_added_column": start,
            "columns": start + len(COLUMNS) - 1, "roles": sorted({n for r in roles_by_model.values() for n in r.values()})}


# ---------------------------------------------------------------- the check of a written file
def _look(cell):
    return (cell.font.name, cell.font.sz, bool(cell.font.b), cell.fill.fill_type, str(cell.fill.fgColor.index),
            cell.alignment.wrap_text, cell.alignment.vertical, cell.number_format,
            cell.border.left.style, cell.border.bottom.style)


def _loose(text: str, drop_labels: bool = False) -> str:
    text = unicodedata.normalize("NFC", text)
    if drop_labels:  # text copied from LinkedIn has a "hashtag" line before each hashtag
        text = re.sub(r"\bhashtag[ \t]*\r?\n\s*(?=#)", "", text)
    return " ".join(text.split()).lower()


def _shown_in(quote: str, post: str) -> bool:
    for drop in (False, True):
        hay, need = _loose(post, drop), _loose(quote, drop)
        if need.strip(" \"'„“”«»‘’‚") in hay:
            return True
        parts = [p.strip(" \"'„“”«»‘’‚.,;:!?[]()") for p in re.split(r"\.{3,}|…", need)]
        if all(p in hay for p in parts if p):
            return True
    return False


def _instruction_runs(languages: list[Language], run: int = INSTRUCTION_RUN) -> set[tuple[str, ...]]:
    """Precompute all `run`-word n-grams from one or more Language fixed instruction texts."""
    runs: set[tuple[str, ...]] = set()
    for language in languages:
        source = re.findall(r"\w+", language.fixed_part.lower())
        for i in range(len(source) - run + 1):
            runs.add(tuple(source[i:i + run]))
    return runs


def _languages_for_versions(code: str, versions: set[str], fallback: Language) -> list[Language]:
    """Resolve each prompt_version to its own Language instructions, falling back to live if none match."""
    resolved: dict[str, Language] = {}
    for pv in sorted(v for v in versions if v):
        lang = language_for_version(code, pv)
        if lang is not None:
            resolved[lang.prompt_version] = lang
    return list(resolved.values()) if resolved else [fallback]


def _copies_instructions(value: str, language: Language, run: int = INSTRUCTION_RUN,
                         *, runs: set[tuple[str, ...]] | None = None) -> bool:
    """True when the text repeats `run` or more words in a row from The Judge's fixed instructions."""
    words = re.findall(r"\w+", value.lower())
    if len(words) < run:
        return False
    if runs is None:
        runs = _instruction_runs([language], run)
    return any(tuple(words[i:i + run]) in runs for i in range(len(words) - run + 1))


def verify(store: Store, settings: Settings, batch_id: str, round_no: int, written: Path, info: dict) -> list[dict]:
    """Reopen the written client file; one entry per check: {"name", "ok", "detail"}."""
    found: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        found.append({"name": name, "ok": bool(ok), "detail": detail})

    batch = store.batch(batch_id)
    rows = list(store.rows(batch_id))
    columns = json.loads(batch["columns_json"])
    width = len(json.loads(batch["header_json"]))
    language = load_language(batch["language"])
    latest = store.latest_results(batch_id, up_to_round=round_no)
    ours, theirs = load_workbook(written), load_workbook(info["source"])
    a, b = theirs.worksheets[0], ours.worksheets[0]
    start = info["first_added_column"]
    check("One tab or more, with the sender's tab names", ours.sheetnames == theirs.sheetnames)
    check("The sender's headers: values and formatting", all(
        a.cell(1, c).value == b.cell(1, c).value and _look(a.cell(1, c)) == _look(b.cell(1, c)) for c in range(1, width + 1)))
    check("The sender's column widths", all(
        a.column_dimensions[get_column_letter(c)].width == b.column_dimensions[get_column_letter(c)].width
        for c in range(1, width + 1)))
    same_cells = sum(all(_comparable(a.cell(r["row_no"], c).value) == _comparable(b.cell(r["row_no"], c).value)
                         for c in range(1, width + 1)) for r in rows)
    same_look = sum(all(_look(a.cell(r["row_no"], c)) == _look(b.cell(r["row_no"], c)) for c in range(1, width + 1))
                    for r in rows)
    check("The sender's rows: same cells, in order", same_cells == len(rows), f"{same_cells} of {len(rows)}")
    check("The sender's rows: same cell formatting", same_look == len(rows), f"{same_look} of {len(rows)}")
    header = [b.cell(1, c).value for c in range(start, start + len(COLUMNS))]
    check("Added columns: the 24 report columns and 8 SPOT columns, names and order as established", header == COLUMNS)
    stored = {r["row_no"] for r in rows}
    stray = sum(1 for (r, c), cell in b._cells.items() if r > 1 and r not in stored and c >= start and cell.value not in (None, ""))
    check("No added values on rows that are not the sender's", stray == 0)
    got = {r["row_no"]: {name: b.cell(r["row_no"], start + i).value for i, name in enumerate(COLUMNS)} for r in rows}
    empty = sum(1 for g in got.values() for v in g.values() if v in (None, "") or (isinstance(v, str) and not v.strip()))
    total = len(rows) * len(COLUMNS)
    check("No empty cell in any added column", empty == 0, f"{total - empty:,} of {total:,}")
    named = sum(1 for g in got.values() for k, v in g.items() if k != "SPOT Evidence Quote" and MODEL_NAMES.search(str(v)))
    check("No exact model name in any added column: role names only", named == 0)
    allowed_roles = re.compile(r"^(The Judge v\d+; The Cleaner v\d+(; The Shortener v\d+)?( \(no usable answer\))?|None: .+)$")
    check("Model Version shows the roles with their version numbers", all(allowed_roles.match(str(g["Model Version"])) for g in got.values()))
    matches = 0
    for r in rows:
        g, res = got[r["row_no"]], latest.get(r["row_no"])
        verdict = res["verdict"] if res is not None else verdicts.NOT_ASSESSED
        ok = g["SPOT Verdict"] == verdict and g["Judge Verdict"] == JUDGE_VERDICT[verdict]
        if res is not None:
            ok = ok and g["SPOT Result ID"] == res["result_id"]
            if verdict != verdicts.NOT_ASSESSED:
                ok = ok and g["Assigned Category"] == res["category"] and g["Raw Category"] == res["category"]
                ok = ok and g["Explanation / Reasoning"] == ILLEGAL_CHARACTERS_RE.sub("", res["reason"] or "")
        matches += ok
    check("Verdict, category, explanation and result ID equal the saved results", matches == len(rows), f"{matches} of {len(rows)}")
    own = sum(got[r["row_no"]]["Row Hash"] == _hash_of_cells([_restore(v) for v in json.loads(r["cells_json"])], columns)
              for r in rows)
    check("Each row's added values sit on that row's own post (fingerprint recomputed)", own == len(rows), f"{own} of {len(rows)}")
    scored = 0
    for r in rows:
        g, res = got[r["row_no"]], latest.get(r["row_no"])
        js, cs = str(g["Judge Score"]), str(g["Confidence Score"])
        m = re.match(r"^(\d\.\d\d) \((\d+) of (\d+) test cases", js), re.match(r"^(\d\.\d\d) \((\d+) of (\d+) test cases", cs)
        ok = True
        for match in (m[0], m[1]):
            if match:
                agreed, cases = int(match.group(2)), int(match.group(3))
                ok = ok and f"{agreed / cases:.2f}" == match.group(1)
        if m[1] and res is not None:
            figures = (language.trust or {}).get("categories", {}).get(res["category"])
            ok = ok and figures is not None and [int(m[1].group(2)), int(m[1].group(3))] == list(figures)
        if not m[0]:
            ok = ok and js.startswith(("Not applicable", "Not available"))
        if not m[1]:
            ok = ok and cs.startswith(("Not applicable", "Not available"))
        scored += ok
    check("Judge Score and Confidence Score equal a fresh calculation from the test counts", scored == len(rows), f"{scored} of {len(rows)}")
    shown = [(got[r["row_no"]]["SPOT Evidence Quote"], r["text"]) for r in rows if got[r["row_no"]]["SPOT Quote Found"] == "yes"]
    inside = sum(_shown_in(str(q), t) for q, t in shown)
    check("Every evidence quotation shown is in its own post", inside == len(shown), f"{inside} of {len(shown)}")
    notes = [g for g in got.values() if g["SPOT Quote Found"] == "no"]
    check("Rows without a found quotation say so", all(str(g["SPOT Evidence Quote"]).startswith("No quotation shown") for g in notes),
          f"{len(notes)} rows")
    timed = [g for g in got.values() if g["SPOT Verdict"] not in (verdicts.NOT_ASSESSED,)]
    check("Every assessed row has its judging time", all(re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\dZ", str(g["SPOT Checked At"]))
                                                         for g in timed))
    cells = [b.cell(r, c) for r in sorted(stored) for c in range(start, start + len(COLUMNS))]
    check("No formulas in the added columns", not any(c.data_type == "f" for c in cells))
    check("No cell over Excel's text limit", max((len(str(c.value)) for c in cells), default=0) <= 32767)
    own_text = [str(c.value) for c in cells if c.column != start + COLUMNS.index("SPOT Evidence Quote")]
    round_versions = {
        r[0] for r in store.db.execute(
            "SELECT DISTINCT prompt_version FROM rounds WHERE batch_id=? AND round_no=?",
            (batch_id, round_no),
        )
    }
    used_round_ids = {res["round_id"] for res in latest.values() if res is not None and res["round_id"]}
    for rid in used_round_ids:
        rr = store.db.execute("SELECT prompt_version FROM rounds WHERE round_id=?", (rid,)).fetchone()
        if rr:
            round_versions.add(rr["prompt_version"])
    inst_languages = _languages_for_versions(batch["language"], round_versions, language)
    inst_runs = _instruction_runs(inst_languages)
    copied = sum(_copies_instructions(v, language, runs=inst_runs) for v in own_text)
    paths = sum(bool(FILE_PATH.search(v)) for v in own_text)
    check("No internal instructions or file paths in the added columns", not copied and not paths,
          f"{copied} cells copy {INSTRUCTION_RUN} or more words in a row from The Judge's instructions; "
          f"{paths} cells hold a file path")
    ours.close()
    theirs.close()
    return found


def counts(store: Store, batch_id: str, round_no: int) -> dict:
    latest = store.latest_results(batch_id, up_to_round=round_no)
    return {"verdicts": Counter(r["verdict"] for r in latest.values()),
            "disputes": Counter(r["dispute_type"] for r in latest.values() if r["dispute_type"])}
