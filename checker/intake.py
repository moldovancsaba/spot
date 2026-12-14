"""Read one .xlsx sheet. Every original cell is kept so the file can be handed back unchanged."""

from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook

from . import taxonomy

MAX_FILE_BYTES = 100 * 1024 * 1024
MAX_ROWS = 200_000

ALIASES = {
    "item_id": ["item number", "item id", "id", "primary key", "azonosito", "azonosító", "sorszam", "sorszám"],
    "text": ["post text", "text", "content", "szoveg", "szöveg", "a poszt szovege", "a poszt szövege"],
    "flag": ["category", "their category", "flag", "their flag", "label", "kategoria", "kategória",
             "besorolas", "besorolás"],
    "flag_reason": ["reason", "flag reason", "indoklas", "indoklás"],
    "keywords": ["keywords", "kulcsszavak", "oda tartozo kulcsszavak", "oda tartozó kulcsszavak"],
    "link": ["link", "url", "a poszt linkje", "hivatkozas", "hivatkozás"],
}


class IntakeError(Exception):
    """The file cannot be accepted as a whole."""


@dataclass(frozen=True)
class Row:
    row_no: int  # 1-based row number in the worksheet
    item_id: str
    text: str
    their_raw: str
    flag: taxonomy.Flag
    cells: list


@dataclass(frozen=True)
class Sheet:
    name: str
    header: list[str]
    columns: dict[str, int]
    rows: list[Row]
    file_sha256: str
    warnings: list[str] = field(default_factory=list)


def _jsonable(value: object) -> object:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return {"__time__": value.isoformat(), "kind": type(value).__name__}
    return str(value)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_sheet(path: Path) -> Sheet:
    if path.suffix.lower() != ".xlsx":
        raise IntakeError("Input must be an .xlsx file")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise IntakeError(f"File is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
    try:
        book = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - any parser failure means the same thing to the sender
        raise IntakeError(f"Not a readable .xlsx workbook ({type(exc).__name__})") from None
    try:
        sheet = book[book.sheetnames[0]]
        # Some producers write a wrong sheet size; resetting makes openpyxl read every row there is.
        sheet.reset_dimensions()
        iterator = sheet.iter_rows(values_only=True)
        first = next(iterator, None)
        if not first or all(v is None for v in first):
            raise IntakeError("The first worksheet has no header row")
        header = ["" if v is None else str(v).strip() for v in first]
        while header and not header[-1]:
            header.pop()
        lowered = [h.lower() for h in header]
        columns: dict[str, int] = {}
        for name, aliases in ALIASES.items():
            hits = [i for i, h in enumerate(lowered) if h in aliases]
            if len(hits) > 1:
                raise IntakeError(f"More than one column could be '{name}': {[header[i] for i in hits]}")
            if hits:
                columns[name] = hits[0]
        if "text" not in columns:
            raise IntakeError(f"No post text column found. Headers seen: {header}")

        warnings: list[str] = []
        if "flag" not in columns:
            warnings.append("NO_FLAG_COLUMN")
        if "item_id" not in columns:
            warnings.append("NO_ID_COLUMN_ROW_NUMBER_USED")
        if len(book.sheetnames) > 1:
            warnings.append(f"ONLY_FIRST_WORKSHEET_READ (ignored {len(book.sheetnames) - 1})")

        rows: list[Row] = []
        width = len(header)
        extra_cells = 0
        for row_no, values in enumerate(iterator, start=2):
            if all(v is None or (isinstance(v, str) and not v.strip()) for v in values):
                continue
            extra_cells += any(v is not None for v in values[width:])
            cells = [_jsonable(v) for v in values[:width]] + [None] * max(0, width - len(values))

            def get(name: str) -> str:
                position = columns.get(name)
                if position is None or position >= len(values) or values[position] is None:
                    return ""
                return str(values[position])

            their_raw = get("flag")
            rows.append(Row(row_no=row_no, item_id=get("item_id").strip() or f"row-{row_no}",
                            text=get("text"), their_raw=their_raw,
                            flag=taxonomy.read_flag(their_raw), cells=cells))
            if len(rows) > MAX_ROWS:
                raise IntakeError(f"More than {MAX_ROWS} data rows")
        if not rows:
            raise IntakeError("The first worksheet has no data rows")
        if extra_cells:
            warnings.append(f"CELLS_OUTSIDE_HEADER_NOT_COPIED (rows: {extra_cells})")
        return Sheet(name=sheet.title, header=header, columns=columns, rows=rows,
                     file_sha256=file_sha256(path), warnings=warnings)
    finally:
        book.close()
