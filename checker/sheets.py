"""Put sheets into the box: a new sheet into the inbox, or a large one cut into backlog batches."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

from openpyxl import Workbook

from . import formats, jobs
from .config import Settings
from .export import _cell, _free_name, _restore
from .intake import Row, Sheet, file_sha256, read_sheet
from .prompt import load_language

MANIFEST = "manifest.json"


def submit(settings: Settings, source: Path, language: str) -> Path:
    """Check a sheet and copy it into the inbox, where the worker picks it up ahead of the backlog."""
    load_language(language)
    read_sheet(source)  # an unreadable sheet is refused now, while the sender is looking
    folder = settings.box_dir / "in" / language
    folder.mkdir(parents=True, exist_ok=True)
    target = _free_name(folder, source.stem)
    partial = folder / f".{target.name}.partial"
    shutil.copyfile(source, partial)
    os.chmod(partial, 0o600)
    os.replace(partial, target)
    return target


def _write(path: Path, sheet: Sheet, rows: list[Row]) -> None:
    book = Workbook(write_only=True)
    out = book.create_sheet(sheet.name)
    out.append([_cell(out, h) for h in sheet.header])
    for row in rows:
        out.append([_cell(out, _restore(v)) for v in row.cells])
    book.save(path)


def _same(a: Row, b: Row) -> bool:
    # not item_id: without an id column it is made from the row number, which differs in a cut-out sheet
    return (a.text, a.their_raw, a.cells) == (b.text, b.their_raw, b.cells)


SELECTIONS = ("with-category", "without-category")


def split(settings: Settings, source: Path, language: str, size: int = 500, skip: int = 0,
          name: str | None = None, which: str = "with-category") -> list[Path]:
    """Cut one group of a sheet's rows, in sheet order, into batches of `size` in box/backlog/<language>/.

    `which` is the rows that carry the other system's category, or the rows where it is empty. For the
    second group there is nothing to agree or disagree with: SPOT reports its own category. `skip` leaves
    out that many rows of the group from the start, because they were processed before. Both groups belong
    to the same job. Every written cell is read back.
    """
    load_language(language)
    if size < 1 or skip < 0:
        raise ValueError("size must be at least 1 and skip cannot be negative")
    if which not in SELECTIONS:
        raise ValueError(f"rows must be one of {SELECTIONS}")
    sheet = read_sheet(source)
    flagged = [r for r in sheet.rows if r.flag.status != "blank"]
    chosen = flagged if which == "with-category" else [r for r in sheet.rows if r.flag.status == "blank"]
    if skip >= len(chosen):
        raise ValueError(f"nothing left: the sheet has {len(chosen)} rows {which} and {skip} are skipped")
    folder = settings.box_dir / "backlog" / language
    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = folder / MANIFEST
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"splits": []}
    for earlier in manifest["splits"]:
        if earlier["sha256"] == sheet.file_sha256 and earlier.get("rows", "with-category") == which \
                and earlier["to_position"] > skip:
            raise ValueError(f"positions up to {earlier['to_position']} of this sheet were already queued")

    stem = re.sub(r"[^\w.-]+", "_", name or source.stem)[:60]
    blocks = []
    for start in range(skip, len(chosen), size):
        rows = chosen[start:start + size]
        # five digits, so that the names sort in sheet order
        blocks.append((folder / f"{stem}_pos{start + 1:05d}-{start + len(rows):05d}.xlsx", rows))
    taken = [path.name for path, _ in blocks if path.exists()]
    if taken:
        raise ValueError(f"already there: {taken[:3]}")

    drafts: list[tuple[Path, Path]] = []
    try:
        for path, rows in blocks:
            draft = folder / f".{path.stem}.draft.xlsx"
            drafts.append((draft, path))
            _write(draft, sheet, rows)
            os.chmod(draft, 0o600)
            written = read_sheet(draft)
            if written.header != sheet.header or len(written.rows) != len(rows) \
                    or not all(_same(a, b) for a, b in zip(rows, written.rows)):
                raise ValueError(f"{path.name}: the written rows differ from the original")
        manifest["splits"].append({
            "source_name": source.name, "sha256": sheet.file_sha256, "size": size, "rows": which,
            "from_position": skip + 1, "to_position": len(chosen), "flagged_total": len(flagged),
            "files": {path.name: len(rows) for path, rows in blocks}})
        partial = manifest_path.with_suffix(".partial")
        partial.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(partial, manifest_path)
        # in the job, rows without a category are numbered after all rows that have one, so they sort last
        base = 0 if which == "with-category" else len(flagged)
        parts = [{"file": path.name, "sha256": file_sha256(draft), "first": base + skip + i * size + 1,
                  "last": base + skip + i * size + len(rows), "kind": which.replace("-", "_")}
                 for i, ((draft, path), (_, rows)) in enumerate(zip(drafts, blocks))]
        for draft, path in drafts:
            os.replace(draft, path)
        job_id = f"{language}-{sheet.file_sha256[:10]}"
        jobs.register(settings, job_id=job_id, name=source.name, language=language,
                      sheet_rows=len(sheet.rows), flagged_rows=len(flagged), parts=parts)
        # the sender's formatting for each group, so that every group is delivered in the sender's own format
        formats.write_for_parts(settings, source, parts, len(flagged),
                                {part["sha256"]: path for part, (_, path) in zip(parts, drafts)}, job_id)
    finally:
        for draft, _ in drafts:
            draft.unlink(missing_ok=True)
    return [path for path, _ in blocks]


def format_existing_job(settings: Settings, original: Path, language: str) -> list[Path]:
    """Make the format files for a job that was cut before format files existed. The original must be the very
    sheet the job was cut from; every group's rows are compared with it before anything is written."""
    sha = file_sha256(original)
    job = next((j for j in jobs.load(settings) if j["id"] == f"{language}-{sha[:10]}"), None)
    if job is None:
        raise ValueError(f"no job was cut from {original.name}")
    by_sha: dict[str, Path] = {}
    for folder in (settings.box_dir / "backlog" / language, settings.box_dir / "done" / language,
                   settings.data_dir / "inputs"):
        for path in folder.glob("*.xlsx") if folder.is_dir() else []:
            by_sha.setdefault(file_sha256(path), path)
    found = {p["sha256"]: by_sha[p["sha256"]] for p in job["parts"] if p["sha256"] in by_sha}
    return formats.write_for_parts(settings, original, job["parts"], job["flagged_rows"], found, job["id"])


def waiting(settings: Settings, folder: str) -> list[Path]:
    """Sheets waiting in box/in or box/backlog, without half-written or lock files."""
    base = settings.box_dir / folder
    return [p for p in sorted(base.glob("*/*.xlsx")) if not p.name.startswith((".", "~$"))]


def backlog_rows(settings: Settings, files: list[Path]) -> int | None:
    """Rows in the waiting backlog files, from the manifests; None when a file is not listed."""
    known: dict[Path, int] = {}
    for manifest in (settings.box_dir / "backlog").glob(f"*/{MANIFEST}"):
        try:
            for one in json.loads(manifest.read_text(encoding="utf-8"))["splits"]:
                known.update({manifest.parent / name: rows for name, rows in one["files"].items()})
        except (OSError, ValueError, KeyError):
            return None
    return sum(known[f] for f in files) if all(f in known for f in files) else None
