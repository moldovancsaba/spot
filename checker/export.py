"""Write the report to hand back, in SPOT's established layout, and our extra details apart from it.

The report is the sender's own sheet (same tab name and formatting) with the 24 columns SPOT has always
added: same names, same order. Other systems read it, so the layout is a contract; do not change it.
A column that the old multi-model pipeline filled, and for which today's single blind call has no honest
value, stays empty. Everything else SPOT knows goes into a separate details file, never into the report.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from . import __version__, checks, trust
from . import verdict as verdicts
from .config import Settings
from .intake import file_sha256
from .prompt import Language, load_language
from .store import Store

REPORT_COLUMNS = [
    "Raw Category", "Assigned Category", "Consensus Tier", "Minority Report", "Model Votes", "Fallback Events",
    "Judge Score", "Judge Verdict", "Confidence Score", "Soft Signal Score", "Soft Signal Flags",
    "Soft Signal Evidence", "Explanation / Reasoning", "Flags", "Model Version", "Prompt Version",
    "Taxonomy Version", "SSOT Version", "Pipeline Version", "Run ID", "Run Language", "Review Mode",
    "Review Required", "Row Hash",
]
# The category names are those of this taxonomy (a test compares them with ssot/ssot.json).
TAXONOMY_VERSION = "taxonomy-v0.3"
# The old policy's name for "no sampled review": only rows without a usable answer are marked.
REVIEW_MODE = "none"

DETAIL_KEYS = ["Sheet Row", "Item number", "Row Hash"]
DETAIL_COLUMNS = ["SPOT Result ID", "SPOT Verdict", "SPOT Dispute Type", "SPOT Category", "SPOT Evidence Quote",
                  "SPOT Quote Found", "SPOT Reason", "SPOT Notes", "SPOT Round", "SPOT Model",
                  "SPOT Prompt Version", "SPOT Checked At", "SPOT Test Support", "SPOT Test Evidence"]

DISCLAIMER = ("Automated AI assessment of another system's flags; not a final decision. 'confirm' means our "
              "assessment, made without seeing their flag, matched it. It does not prove either is right.")


def _restore(value):
    if isinstance(value, dict) and "__time__" in value:
        kind = {"datetime": dt.datetime, "date": dt.date, "time": dt.time}[value["kind"]]
        return kind.fromisoformat(value["__time__"])
    return value


def _cell(sheet, value):
    if isinstance(value, str):
        cell = WriteOnlyCell(sheet, value=ILLEGAL_CHARACTERS_RE.sub("", value))
        cell.data_type = "s"  # text that starts with "=" must stay text, never become a formula
        return cell
    return value


def _set(sheet, row: int, column: int, value) -> None:
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub("", value) or None
    cell = sheet.cell(row=row, column=column)
    cell.value = value
    if isinstance(value, str):
        cell.data_type = "s"  # the same rule as above


def row_hash(item_number: str, post_text: str) -> str:
    """The old pipeline's row fingerprint, unchanged, so reports can still be joined on it."""
    payload = json.dumps({"item_number": item_number, "post_text": post_text}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _hash_of_cells(cells: list, columns: dict) -> str:
    def text(name: str) -> str:
        position = columns.get(name)
        value = None if position is None or position >= len(cells) else cells[position]
        return "" if value is None else str(value).strip()

    return row_hash(text("item_id"), text("text"))


def _report_values(row_result, run_language: str, fingerprint: str) -> list:
    """The 24 report values of one row. An empty value means: SPOT has no such value."""
    values = dict.fromkeys(REPORT_COLUMNS, "")
    values.update({"Taxonomy Version": TAXONOMY_VERSION, "Pipeline Version": f"checker-{__version__}",
                   "Run Language": run_language, "Review Mode": REVIEW_MODE, "Row Hash": fingerprint})
    if row_result is None:
        flags = {"NOT_ASSESSED", "NO_RESULT_THIS_ROW_FAILED_OR_PENDING"}
        needs_review = True
    else:
        category = row_result["category"] or ""
        model = f"ollama:{row_result['model']}"
        flags = set(json.loads(row_result["codes_json"]))
        if row_result["verdict"] == verdicts.NOT_ASSESSED:
            flags.add("NOT_ASSESSED")
        needs_review = (row_result["verdict"] in (verdicts.UNSURE, verdicts.NOT_ASSESSED)
                        or trust.doubtful(row_result))
        values.update({
            "Raw Category": category, "Assigned Category": category,
            "Model Votes": f"{model}:{category}" if category else "",
            "Explanation / Reasoning": row_result["reason"] or "", "Model Version": model,
            "Prompt Version": row_result["prompt_version"], "Run ID": row_result["round_id"],
        })
    if needs_review:
        flags.add("REVIEW_REQUIRED")
    values["Flags"] = ";".join(sorted(flags))
    values["Review Required"] = "YES" if needs_review else "NO"
    return [values[name] for name in REPORT_COLUMNS]


def _test_support(row_result, language: Language) -> tuple[str, str]:
    measured = checks.matches_test(language.tested_with, row_result["model"], row_result["model_digest"],
                                   row_result["prompt_version"], json.loads(row_result["options_json"]))
    return trust.support(language.trust, verdict=row_result["verdict"], dispute_type=row_result["dispute_type"],
                         category=row_result["category"], measured=measured, in_doubt=trust.doubtful(row_result))


def _detail_values(row_result, language: Language) -> list:
    if row_result is None:
        return ["", verdicts.NOT_ASSESSED, "", "", "", "", "", "NO_RESULT_THIS_ROW_FAILED_OR_PENDING",
                "", "", "", "", "", ""]
    found = row_result["quote_found"]
    return [row_result["result_id"], row_result["verdict"], row_result["dispute_type"] or "",
            row_result["category"] or "", row_result["quote"] or "",
            "" if found is None else ("yes" if found else "no"), row_result["reason"] or "",
            "; ".join(json.loads(row_result["codes_json"])), row_result["round_no"], row_result["model"],
            row_result["prompt_version"],
            dt.datetime.fromtimestamp(row_result["created_at"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
            *_test_support(row_result, language)]


def received_sheet(settings: Settings, batch) -> Path:
    """The exact copy of the sheet as it arrived. The report is built on it."""
    path = settings.data_dir / "inputs" / f"{batch['batch_id']}.xlsx"
    if not path.is_file() or file_sha256(path) != batch["file_sha256"]:
        raise RuntimeError(f"the stored copy of the received sheet is missing or changed: {path.name}")
    return path


def write_report(store: Store, settings: Settings, batch_id: str, round_no: int, target: Path) -> None:
    """Their workbook as received, with the established columns added to its first sheet."""
    batch = store.batch(batch_id)
    columns = json.loads(batch["columns_json"])
    width = len(json.loads(batch["header_json"]))
    latest = store.latest_results(batch_id, up_to_round=round_no)
    book = load_workbook(received_sheet(settings, batch))
    sheet = book[book.sheetnames[0]]
    start = max(sheet.max_column, width) + 1
    for offset, name in enumerate(REPORT_COLUMNS):
        _set(sheet, 1, start + offset, name)
    for row in store.rows(batch_id):
        original = [_restore(v) for v in json.loads(row["cells_json"])]
        # A formula would lose its shown value when saved again, so it gets the value SPOT read and judged.
        for index in range(width):
            if sheet.cell(row=row["row_no"], column=index + 1).data_type == "f":
                _set(sheet, row["row_no"], index + 1, original[index])
        values = _report_values(latest.get(row["row_no"]), batch["language"], _hash_of_cells(original, columns))
        for offset, value in enumerate(values):
            _set(sheet, row["row_no"], start + offset, value)
    book.save(target)


def write_details(store: Store, batch_id: str, round_no: int, report: dict, target: Path) -> None:
    """What SPOT knows beyond the report columns: its verdict on their flag, the quote, test figures."""
    batch = store.batch(batch_id)
    columns = json.loads(batch["columns_json"])
    latest = store.latest_results(batch_id, up_to_round=round_no)
    language = load_language(batch["language"])
    supports = Counter()
    book = Workbook(write_only=True)
    sheet = book.create_sheet("SPOT details")
    sheet.freeze_panes = "A2"
    sheet.append([_cell(sheet, h) for h in DETAIL_KEYS + DETAIL_COLUMNS])
    for row in store.rows(batch_id):
        original = [_restore(v) for v in json.loads(row["cells_json"])]
        values = _detail_values(latest.get(row["row_no"]), language)
        supports[values[DETAIL_COLUMNS.index("SPOT Test Support")] or "no decision"] += 1
        keys = [row["row_no"], row["item_id"], _hash_of_cells(original, columns)]
        sheet.append([_cell(sheet, v) for v in keys + values])

    summary = book.create_sheet("Summary")
    lines = [["Note", DISCLAIMER], ["Source file", report["source_name"]], ["Batch", batch_id],
             ["Round", report["round_no"]], ["Language", report["language"]], ["Rows", report["rows"]],
             ["Model", f"{report['model']} ({report['model_digest'][:12]})"],
             ["Prompt version", report["prompt_version"]], [], ["Verdict", "Rows"]]
    lines += [[k, v] for k, v in sorted(report["verdicts"].items())]
    lines += [[], ["Dispute type", "Rows"]] + [[k, v] for k, v in sorted(report["dispute_types"].items())]
    lines += [[], ["SPOT Test Support", "Rows"]] + [[k, v] for k, v in sorted(supports.items())]
    if language.trust:
        lines += [["What test support means", language.trust["basis"]]]
    lines += [[], ["Our category", "Share of assessed rows"]]
    lines += [[k, round(v, 4)] for k, v in report["category_shares"].items()]
    lines += [[], ["Automatic check", "Result", "Detail"]]
    lines += [[c["name"], c["status"], c["detail"]] for c in report["checks"]]
    for line in lines:
        summary.append([_cell(summary, v) for v in line])
    book.save(target)


def _comparable(value):
    if value is None or value == "":
        return ""
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, str):
        return ILLEGAL_CHARACTERS_RE.sub("", value).replace("\r\n", "\n").replace("\r", "\n")
    return value


def verify_original_columns(store: Store, batch_id: str, written: Path) -> tuple[bool, str]:
    """Reopen the report we wrote. Every received cell, their flag included, must be where and what it was,
    the added columns must be the established ones, and each row's values must sit on that row."""
    batch = store.batch(batch_id)
    header = json.loads(batch["header_json"])
    columns = json.loads(batch["columns_json"])
    width = len(header)
    book = load_workbook(written, read_only=True, data_only=False)
    try:
        sheet = book[book.sheetnames[0]]
        sheet.reset_dimensions()
        iterator = sheet.iter_rows(values_only=True)
        got_header = list(next(iterator))
        if [str(_comparable(v)).strip() for v in got_header[:width]] != [str(v).strip() for v in header]:
            return False, "original headers changed"
        if got_header[-len(REPORT_COLUMNS):] != REPORT_COLUMNS:
            return False, "the added columns are not the established ones, in order"
        added_at = len(got_header) - len(REPORT_COLUMNS)
        hash_at = len(got_header) - 1
        expected_rows = {row["row_no"]: json.loads(row["cells_json"]) for row in store.rows(batch_id)}
        different = misplaced = unexpected = checked = 0
        for row_no, values in enumerate(iterator, start=2):
            got = (list(values) + [None] * len(got_header))[:len(got_header)]
            stored = expected_rows.pop(row_no, None)
            if stored is None:
                unexpected += any(_comparable(v) != "" for v in got[:width] + got[added_at:])
                continue
            expected = [_restore(v) for v in stored]
            # a date written without a time reads back as a datetime at midnight
            pairs = [(_comparable(e), _comparable(g)) for e, g in zip(expected, got[:width])]
            different += any(e != g and f"{e}T00:00:00" != g for e, g in pairs)
            misplaced += got[hash_at] != _hash_of_cells(expected, columns)
            checked += 1
        if different or misplaced or unexpected or expected_rows:
            return False, (f"{different} rows differ from the original; {misplaced} rows carry the wrong row "
                           f"fingerprint; {unexpected} unexpected rows; {len(expected_rows)} rows missing")
        return True, f"all original columns identical on {checked} rows; added values on their own rows"
    finally:
        book.close()


def _free_name(folder: Path, stem: str) -> Path:
    target, n = folder / f"{stem}.xlsx", 1
    while target.exists():
        n += 1
        target = folder / f"{stem}-{n}.xlsx"
    return target


def _free_report_name(folder: Path, side: Path, stem: str) -> Path:
    """A name that overwrites no earlier client file, evidence record, internal report or details file."""
    name, n = stem, 1
    while any(p.exists() for p in (folder / f"{name}.xlsx", folder / f"{name}.evidence.pdf",
                                    side / f"{name}.spot-details.xlsx", side / f"{name}.report.xlsx")):
        n += 1
        name = f"{stem}-{n}"
    return folder / f"{name}.xlsx"


def details_path(settings: Settings, language: str, report_path: Path) -> Path:
    return settings.box_dir / "details" / language / f"{report_path.stem}.spot-details.xlsx"


def checks_path(settings: Settings, language: str, report_path: Path) -> Path:
    return settings.box_dir / "details" / language / f"{report_path.stem}.checks.json"


def internal_report_path(settings: Settings, language: str, report_path: Path) -> Path:
    """The report in the established 27-column layout, kept with the details since the client file replaced it."""
    return settings.box_dir / "details" / language / f"{report_path.stem}.report.xlsx"


def evidence_path(report_path: Path) -> Path:
    return report_path.with_name(f"{report_path.stem}.evidence.pdf")


def _client_file(store: Store, settings: Settings, batch_id: str, round_no: int, report: dict, draft: Path):
    """Build the client file and check it; once more if the check fails. Returns (info, verification) or (None, [])."""
    from . import client, formats  # client imports this module
    try:
        info = client.build(store, settings, batch_id, round_no, draft)
    except client.UnregisteredModel as exc:
        checks.add_check(report, "model_registered", False, str(exc))
        return None, []
    except (formats.FormatError, ValueError) as exc:
        checks.add_check(report, "client_file_verified", False, f"could not be built: {exc}")
        return None, []
    checks.add_check(report, "model_registered", True, "every result's model is in the model register")
    verification = client.verify(store, settings, batch_id, round_no, draft, info)
    if not all(v["ok"] for v in verification):
        info = client.build(store, settings, batch_id, round_no, draft)
        verification = client.verify(store, settings, batch_id, round_no, draft, info)
    failed = [v["name"] for v in verification if not v["ok"]]
    checks.add_check(report, "client_file_verified", not failed,
                     f"{len(verification)} checks on the written file passed" if not failed else "failed: " + "; ".join(failed))
    return info, verification


def finalize_round(store: Store, settings: Settings, round_id: str) -> tuple[Path, dict]:
    """Check a completed round and deliver it.

    out/ (or held/ when a check fails): the client file (the sender's sheet strictly extended) and its evidence
    record. details/: the internal report in the established layout, the details file and the checks.
    """
    from . import evidence  # evidence imports this module through client
    report = checks.evaluate(store, round_id)
    batch_id, round_no, language = report["batch_id"], report["round_no"], report["language"]
    stem = re.sub(r"[^\w.-]+", "_", Path(report["source_name"]).stem)[:80]
    stem = f"{stem}__spot_{batch_id}_r{round_no}"
    work = settings.data_dir / "work"
    work.mkdir(parents=True, exist_ok=True)
    tag = f"{stem}.{os.getpid()}"
    internal_draft, details_draft = work / f"{tag}.report.xlsx", work / f"{tag}.spot-details.xlsx"
    client_draft, evidence_draft = work / f"{tag}.client.xlsx", work / f"{tag}.evidence.pdf"

    write_report(store, settings, batch_id, round_no, internal_draft)
    same, detail = verify_original_columns(store, batch_id, internal_draft)
    checks.add_check(report, "original_columns_unchanged", same, detail)
    info, verification = _client_file(store, settings, batch_id, round_no, report, client_draft)
    write_details(store, batch_id, round_no, report, details_draft)

    test_round = bool(store.round(f"{batch_id}-r{round_no}")["priority"])
    if test_round:  # normal rounds keep exactly the checks they always had (the report layout is a contract)
        checks.add_check(report, "not_a_training_test", False, "a test round of training is never delivered")
    deliver = (report["passed"] or settings.deliver_when_checks_fail) and not test_round
    folder = settings.box_dir / ("out" if deliver else "held") / language
    side = settings.box_dir / "details" / language
    folder.mkdir(parents=True, exist_ok=True)
    side.mkdir(parents=True, exist_ok=True)
    target = _free_report_name(folder, side, stem)
    report["delivered"] = deliver
    report["written_at"] = int(time.time())
    if info is not None:
        evidence.write(store, settings, round_id, report, client_draft, info, verification, evidence_draft, target.name)
        report["client_file"] = {"source": info["source_kind"], "checks": verification}
    report_path = checks_path(settings, language, target)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(report_path, 0o600)
    # the details go first and the client file last: whoever picks up a client file finds the rest already there
    internal = internal_report_path(settings, language, target)
    for source, destination in ((details_draft, details_path(settings, language, target)), (internal_draft, internal)):
        _move_into_place(source, destination)
        os.chmod(destination, 0o600)
    if info is not None:
        for source, destination in ((evidence_draft, evidence_path(target)), (client_draft, target)):
            _move_into_place(source, destination)
            os.chmod(destination, 0o600)
    else:
        # no client file could be made, so the check failed and this goes to held/: show the internal report there
        target.write_bytes(internal.read_bytes())
        os.chmod(target, 0o600)
    store.add_report(round_id, report["passed"], str(target), report)
    return target, report


def _move_into_place(source: Path, target: Path) -> None:
    """The finished file appears in the folder all at once, also when the folder is on another disk."""
    if source.stat().st_dev == target.parent.stat().st_dev:
        os.replace(source, target)
        return
    partial = target.with_name("." + target.name + ".partial")
    partial.write_bytes(source.read_bytes())
    os.replace(partial, target)
    source.unlink()
