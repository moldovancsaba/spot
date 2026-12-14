"""Sovereignty, database backups, and knowledge export/restore (UI review 2026-12-11, step 6.2).

- `backup_database`: safe online SQLite backup via `sqlite3.Connection.backup` into `data_dir/backups/`,
  pruning older copies beyond `keep` (default 14). Safe while the 24/7 worker runs in WAL mode.
- `latest_backup`: inspects backup age for `doctor` (step 6.3).
- `export_knowledge`: bundles language packs, prompts, notes, reference sets, training log, lessons,
  deliveries/sources metadata, and model register into one dated `.zip` archive with a SHA-256 manifest.
  Contains ZERO client post text.
- `restore_knowledge`: verifies every SHA-256 in the manifest and restores packs/prompts/references/lessons
  into a target staging package and store.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
import zipfile
from pathlib import Path

from . import __version__, prompt
from .config import Settings
from .store import Store

BACKUPS_DIR = "backups"
EXPORTS_DIR = "knowledge_exports"
DEFAULT_KEEP = 14


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_database(store: Store, settings: Settings, *, keep: int = DEFAULT_KEEP, by: str = "owner") -> dict:
    """Create a consistent online SQLite backup while the 24/7 worker runs, keeping the latest `keep` copies."""
    folder = settings.data_dir / BACKUPS_DIR
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = folder / f"checker-{stamp}.sqlite3"
    n = 1
    while target.exists():
        n += 1
        target = folder / f"checker-{stamp}-{n}.sqlite3"
    partial = target.with_suffix(".partial")
    dst = sqlite3.connect(partial)
    try:
        store.db.backup(dst)
    finally:
        dst.close()
    os.chmod(partial, 0o600)
    os.replace(partial, target)

    # Prune backups older than `keep`
    existing = sorted(folder.glob("checker-*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    pruned = []
    for old in existing[max(1, keep):]:
        old.unlink(missing_ok=True)
        pruned.append(old.name)

    sha = _sha256_file(target)
    size = target.stat().st_size
    details = {"path": str(target), "sha256": sha, "bytes": size, "kept": min(len(existing), max(1, keep)),
               "pruned": pruned}
    jid = store.journal_add(
        "backup", f"Database backup saved: {target.name} ({size / (1024 * 1024):.1f} MB, sha256:{sha[:12]})",
        by=by, details=details,
    )
    return {"journal": jid, **details}


def latest_backup(settings: Settings) -> dict | None:
    """Return metadata for the newest database backup, or None if no backup exists."""
    folder = settings.data_dir / BACKUPS_DIR
    if not folder.is_dir():
        return None
    files = sorted(folder.glob("checker-*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return None
    newest = files[0]
    stat = newest.stat()
    age_h = round(max(time.time() - stat.st_mtime, 0.0) / 3600.0, 1)
    return {"path": str(newest), "name": newest.name, "mtime": int(stat.st_mtime),
            "age_hours": age_h, "bytes": stat.st_size, "count": len(files)}


def export_knowledge(store: Store, settings: Settings, *, out_dir: Path | None = None, by: str = "owner") -> dict:
    """Export all sovereign knowledge (packs, prompts, notes, references, journal, lessons, register) into one dated zip.

    Strictly contains ZERO client post text.
    """
    folder = out_dir or (settings.data_dir / EXPORTS_DIR)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = folder / f"spot-knowledge-{stamp}.zip"
    n = 1
    while target.exists():
        n += 1
        target = folder / f"spot-knowledge-{stamp}-{n}.zip"

    entries: list[tuple[str, bytes]] = []
    pkg = prompt.PACKAGE

    def add_tree(sub: str) -> None:
        base = pkg / sub
        if not base.is_dir():
            return
        for p in sorted(base.rglob("*")):
            if p.is_file() and not p.name.startswith(".") and "__pycache__" not in p.parts:
                rel = p.relative_to(pkg).as_posix()
                entries.append((f"package/{rel}", p.read_bytes()))

    for sub in ("prompts", "languages", "cultures"):
        add_tree(sub)

    if settings.model_register.is_file():
        entries.append(("model_versions.json", settings.model_register.read_bytes()))

    # Pure knowledge tables from SQLite — zero post text
    ref_rows = [dict(r) for r in store.db.execute(
        "SELECT name, language, item_id, part, category, unsure, also_json, note, by, created_at "
        "FROM reference_labels ORDER BY name, item_id")]
    journal_rows = [dict(r) for r in store.db.execute("SELECT * FROM journal ORDER BY id")]
    lesson_rows = [dict(r) for r in store.db.execute("SELECT * FROM lessons ORDER BY created_at, lesson_id")]
    delivery_rows = [dict(r) for r in store.db.execute("SELECT * FROM deliveries ORDER BY built_at, package_id")]
    source_rows = [dict(r) for r in store.db.execute("SELECT * FROM sources ORDER BY received_at, source_id")]

    for arc_name, payload in (
        ("data/reference_labels.json", ref_rows),
        ("data/journal.json", journal_rows),
        ("data/lessons.json", lesson_rows),
        ("data/deliveries.json", delivery_rows),
        ("data/sources.json", source_rows),
    ):
        entries.append((arc_name, (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")))

    manifest = {
        "spot_version": __version__,
        "exported_at": int(time.time()),
        "exported_by": by,
        "contains_post_text": False,
        "counts": {
            "reference_labels": len(ref_rows),
            "journal": len(journal_rows),
            "lessons": len(lesson_rows),
            "deliveries": len(delivery_rows),
            "sources": len(source_rows),
            "files": len(entries),
        },
        "files": {name: {"sha256": _sha256_bytes(blob), "bytes": len(blob)} for name, blob in entries},
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    partial = target.with_suffix(".partial")
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, blob in entries:
            zf.writestr(name, blob)
        zf.writestr("MANIFEST.json", manifest_bytes)
    os.chmod(partial, 0o600)
    os.replace(partial, target)

    sha = _sha256_file(target)
    size = target.stat().st_size
    details = {"path": str(target), "sha256": sha, "bytes": size, "counts": manifest["counts"]}
    jid = store.journal_add(
        "knowledge_export",
        f"Knowledge archive exported: {target.name} ({len(entries)} files, {len(ref_rows)} reference labels, "
        f"{len(journal_rows)} log entries, {len(lesson_rows)} lessons; sha256:{sha[:12]})",
        by=by, details=details,
    )
    return {"journal": jid, **details}


def restore_knowledge(archive: Path, target_package: Path, target_store: Store) -> dict:
    """Verify every SHA-256 in a knowledge archive and restore packs, prompts, notes, references and lessons."""
    with zipfile.ZipFile(archive, "r") as zf:
        manifest = json.loads(zf.read("MANIFEST.json").decode("utf-8"))
        for name, meta in manifest["files"].items():
            blob = zf.read(name)
            actual = _sha256_bytes(blob)
            if actual != meta["sha256"]:
                raise ValueError(f"Corrupt archive member '{name}': expected {meta['sha256']}, got {actual}")
        restored_files = 0
        for name in manifest["files"]:
            if not name.startswith("package/"):
                continue
            rel = name.removeprefix("package/")
            dest = target_package / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(name))
            restored_files += 1

        refs = json.loads(zf.read("data/reference_labels.json").decode("utf-8"))
        by_set: dict[str, list[dict]] = {}
        for r in refs:
            by_set.setdefault(r["name"], []).append(r)
        restored_sets = 0
        for set_name, rows in by_set.items():
            if target_store.db.execute("SELECT 1 FROM reference_labels WHERE name=?", (set_name,)).fetchone():
                continue
            formatted = [{
                "item_id": r["item_id"], "part": r["part"], "category": r["category"],
                "unsure": bool(r["unsure"]), "also": json.loads(r["also_json"]), "note": r["note"],
            } for r in rows]
            target_store.reference_add(set_name, rows[0]["language"], formatted, by=rows[0]["by"])
            restored_sets += 1

        lessons_data = json.loads(zf.read("data/lessons.json").decode("utf-8"))
        restored_lessons = 0
        with target_store.transaction() as db:
            for item in lessons_data:
                cur = db.execute(
                    "INSERT OR IGNORE INTO lessons(lesson_id, language, reference, from_version, to_version, "
                    "added_lines_json, removed_lines_json, fixed_ids_json, regressed_ids_json, unchanged_count, "
                    "net_delta, verdict, summary, created_at, by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (item["lesson_id"], item["language"], item["reference"], item["from_version"], item["to_version"],
                     item["added_lines_json"], item["removed_lines_json"], item["fixed_ids_json"],
                     item["regressed_ids_json"], item["unchanged_count"], item["net_delta"], item["verdict"],
                     item["summary"], item["created_at"], item["by"]),
                )
                restored_lessons += cur.rowcount

    return {"verified_files": len(manifest["files"]), "restored_package_files": restored_files,
            "restored_reference_sets": restored_sets, "restored_lessons": restored_lessons}
