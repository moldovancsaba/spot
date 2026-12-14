"""Format files: the sender's own formatting for each group of a large sheet.

A large sheet is cut into groups of 500 rows (sheets.split). The group files hold the values only. To deliver
each group in the sender's own format, a small format file per group keeps the header and that group's rows
with the formatting they had in the original sheet: fonts, fills, borders, alignment, number formats, column
widths, row heights and the tab name. The original is opened once, when the format files are made, because
opening it takes about 1 GB of memory and several seconds.

A format file is named after the group file's fingerprint, and its rows are compared with the group's rows
before every use, so it can never be applied to other rows.
"""

from __future__ import annotations

import json
import os
from copy import copy
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter

from .config import Settings
from .intake import Sheet, file_sha256, read_sheet

FOLDER = "formats"


class FormatError(Exception):
    """A format file could not be made or does not fit its group."""


def path_for(settings: Settings, part_sha256: str) -> Path:
    return settings.data_dir / FOLDER / f"{part_sha256}.xlsx"


def chosen_rows(sheet: Sheet, kind: str) -> list:
    """The rows of one group, in sheet order, chosen exactly as sheets.split chooses them."""
    if kind == "with_category":
        return [r for r in sheet.rows if r.flag.status != "blank"]
    if kind == "without_category":
        return [r for r in sheet.rows if r.flag.status == "blank"]
    raise FormatError(f"unknown kind of rows: {kind}")


def _copy_look(source, target) -> None:
    if source.has_style:
        target.font = copy(source.font)
        target.fill = copy(source.fill)
        target.border = copy(source.border)
        target.alignment = copy(source.alignment)
        target.number_format = source.number_format
        target.protection = copy(source.protection)


def _cells_equal(a: list, b: list) -> bool:
    norm = lambda v: "" if v is None else (v.isoformat() if hasattr(v, "isoformat") else str(v))
    return [norm(v) for v in a] == [norm(v) for v in b]


def about(settings: Settings, part_sha256: str) -> dict | None:
    """What a format file was made from: the original sheet, and which of its rows."""
    try:
        return json.loads(path_for(settings, part_sha256).with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_for_parts(settings: Settings, original: Path, parts: list[dict], flagged_total: int,
                    part_files: dict[str, Path], job_id: str = "") -> list[Path]:
    """Write a format file for each part {sha256, first, last, kind} whose group file is in part_files.

    Each part's rows are taken from the original by position and compared cell by cell with the group file
    before anything is written.
    """
    sheet = read_sheet(original)
    book = load_workbook(original)  # with formatting; opened once for all parts
    source = book.worksheets[0]
    width = len(sheet.header)
    folder = settings.data_dir / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for part in parts:
        group_file = part_files.get(part["sha256"])
        target = path_for(settings, part["sha256"])
        if group_file is None or target.exists():
            continue
        if file_sha256(group_file) != part["sha256"]:
            raise FormatError(f"{group_file.name} is not the group file that was registered")
        kind = part.get("kind", "with_category")
        base = 0 if kind == "with_category" else flagged_total
        rows = chosen_rows(sheet, kind)[part["first"] - 1 - base:part["last"] - base]
        group = read_sheet(group_file)
        if len(rows) != len(group.rows) or not all(_cells_equal(a.cells, b.cells) for a, b in zip(rows, group.rows)):
            raise FormatError(f"{group_file.name}: its rows are not the rows at these positions of the original")

        out = Workbook()
        target_sheet = out.active
        target_sheet.title = source.title
        for column in range(1, width + 1):
            letter = get_column_letter(column)
            if letter in source.column_dimensions and source.column_dimensions[letter].width:
                target_sheet.column_dimensions[letter].width = source.column_dimensions[letter].width
        for column in range(1, width + 1):
            cell = target_sheet.cell(1, column, source.cell(1, column).value)
            _copy_look(source.cell(1, column), cell)
        if source.row_dimensions[1].height:
            target_sheet.row_dimensions[1].height = source.row_dimensions[1].height
        if source.auto_filter.ref:
            target_sheet.auto_filter.ref = f"A1:{get_column_letter(width)}{len(rows) + 1}"
        if source.freeze_panes:
            target_sheet.freeze_panes = source.freeze_panes
        for new_row, row in enumerate(rows, start=2):
            for column in range(1, width + 1):
                original_cell = source.cell(row.row_no, column)
                cell = target_sheet.cell(new_row, column, original_cell.value)
                if original_cell.data_type == "s" and original_cell.value is not None:
                    cell.data_type = "s"  # text that starts with "=" stays text
                _copy_look(original_cell, cell)
            height = source.row_dimensions[row.row_no].height if row.row_no in source.row_dimensions else None
            if height:
                target_sheet.row_dimensions[new_row].height = height
        partial = target.with_name(f".{target.stem}.partial.xlsx")
        out.save(partial)
        os.chmod(partial, 0o600)
        made = read_sheet(partial)
        if made.header != group.header or not all(_cells_equal(a.cells, b.cells) for a, b in zip(made.rows, group.rows)) \
                or len(made.rows) != len(group.rows):
            partial.unlink()
            raise FormatError(f"{group_file.name}: the format file read back differs from the group")
        os.replace(partial, target)
        record = {"job_id": job_id, "original_name": original.name, "original_sha256": sheet.file_sha256,
                  "kind": kind, "positions": [part["first"], part["last"]],
                  "sheet_rows": [rows[0].row_no, rows[-1].row_no], "rows": len(rows)}
        side = target.with_suffix(".json")
        side.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        os.chmod(side, 0o600)
        written.append(target)
    book.close()
    return written


def source_for(settings: Settings, batch, stored_rows: list) -> tuple[Path, str]:
    """The workbook a delivery is built on, and what it is: the group's format file when there is one that
    fits these rows exactly, otherwise the sheet as received."""
    received = settings.data_dir / "inputs" / f"{batch['batch_id']}.xlsx"
    candidate = path_for(settings, batch["file_sha256"])
    if candidate.exists():
        made = read_sheet(candidate)
        from .export import _restore  # late import: export uses this module
        import json
        expected = [[_restore(v) for v in json.loads(r["cells_json"])] for r in stored_rows]
        if len(made.rows) == len(expected) and all(_cells_equal(a.cells, b) for a, b in zip(made.rows, expected)):
            return candidate, "the sender's original formatting (format file of this group)"
        raise FormatError(f"the format file for {batch['source_name']} does not fit its rows")
    if not received.is_file() or file_sha256(received) != batch["file_sha256"]:
        raise FormatError(f"the stored copy of the received sheet is missing or changed: {received.name}")
    return received, "the sheet as received"
