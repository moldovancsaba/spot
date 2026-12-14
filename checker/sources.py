"""Sources inspection, provenance register, auto-splitting intake, and languages overview (Phase 3, steps 3.1-3.4).

- 3.1 `inspect_file`: preview any `.xlsx` before intake — detected columns, rows with/without category,
  duplicate post count, zero-dependency language guess, split plan and time estimate. Never outputs post text.
- 3.2 `sources` table (`record_source`, `list_sources`): sender, received timestamp, SHA-256 fingerprint,
  kind (client / reference / training / sample), language, country, and purpose note.
- 3.3 `ingest_source`: records source metadata and queues the file; sheets over `size` rows (default 500)
  are automatically split into 500-row groups (with-category first, then without-category) as one job.
- 3.4 `languages_overview`: every language pack's live version, candidate, version history (with dates,
  actors and reasons), noise, tested/released status, and work counts.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections import Counter
from pathlib import Path

from . import control, intake, jobs, loop, prompt, sheets
from .config import Settings
from .prompt import load_language
from .store import Store

SOURCE_KINDS = ("client", "reference", "training", "sample")
DEFAULT_SPLIT_SIZE = 500
DEFAULT_SECONDS_PER_ROW = 8.0

# High-frequency stopwords & distinctive characters for zero-dependency language guessing (never emits text)
_STOPWORDS = {
    "hu": {"hogy", "nem", "egy", "azt", "vagy", "csak", "mert", "volt", "van", "lesz", "mint", "meg", "már", "még", "aki", "ami"},
    "de": {"und", "der", "die", "das", "nicht", "ist", "ein", "eine", "mit", "für", "auf", "auch", "sind", "aber", "oder", "wie"},
    "en": {"the", "and", "that", "for", "with", "this", "are", "from", "have", "not", "they", "you", "was", "about", "will", "but"},
    "fr": {"les", "des", "que", "pour", "dans", "est", "pas", "avec", "une", "sur", "plus", "qui", "par", "mais", "sont", "vous"},
    "es": {"que", "los", "las", "por", "con", "para", "una", "del", "pero", "como", "más", "este", "son", "todo", "esta", "cuando"},
    "ro": {"sunt", "care", "pentru", "este", "din", "mai", "sau", "dacă", "fost", "într", "doar", "acum", "acest", "când", "foarte"},
}
_DIACRITIC_HINTS = {
    "hu": set("őűŐŰ"),
    "de": set("ßäÄ"),
    "ro": set("ăâîșțĂÂÎȘȚşţŞŢ"),
    "es": set("ñ¿¡Ñ"),
    "fr": set("çœæÇŒÆ"),
}
_LANG_NAMES = {
    "hu": "Hungarian", "de": "German", "en": "English", "fr": "French", "es": "Spanish",
    "ro": "Romanian", "ar": "Arabic", "ru": "Russian", "el": "Greek", "hy": "Armenian",
}


def guess_language(texts: list[str], *, sample_limit: int = 200) -> dict:
    """Guess the dominant language of post texts using script + stopword counts. Returns no post text."""
    sample = [t for t in texts if t and t.strip()][:sample_limit]
    if not sample:
        return {"code": None, "name": "Unknown", "confidence": "low"}
    joined = " ".join(sample)
    scripts = Counter()
    for ch in joined:
        cp = ord(ch)
        if 0x0600 <= cp <= 0x06FF or 0x0750 <= cp <= 0x077F:
            scripts["ar"] += 1
        elif 0x0400 <= cp <= 0x04FF:
            scripts["ru"] += 1
        elif 0x0370 <= cp <= 0x03FF:
            scripts["el"] += 1
        elif 0x0530 <= cp <= 0x058F:
            scripts["hy"] += 1
        elif ch.isalpha():
            scripts["latin"] += 1
    total_alpha = sum(scripts.values())
    if total_alpha == 0:
        return {"code": None, "name": "Unknown", "confidence": "low"}
    for non_latin in ("ar", "ru", "el", "hy"):
        if scripts[non_latin] / total_alpha >= 0.35:
            return {"code": non_latin, "name": _LANG_NAMES[non_latin], "confidence": "high"}

    words = re.findall(r"[^\W\d_]{2,}", joined.lower())
    if not words:
        return {"code": None, "name": "Unknown", "confidence": "low"}
    scores: dict[str, float] = {}
    for code, sw in _STOPWORDS.items():
        sw_hits = sum(1 for w in words if w in sw)
        diac = _DIACRITIC_HINTS.get(code, set())
        diac_hits = sum(1 for ch in joined if ch in diac) if diac else 0
        # Hungarian ő/ű, German ß, Romanian ă/ș/ț are strong tiebreakers
        scores[code] = sw_hits + diac_hits * (1.5 if code in ("hu", "ro", "de") else 0.5)
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top_code, top_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0
    if top_score < 3:
        return {"code": None, "name": "Unknown", "confidence": "low"}
    ratio = top_score / max(second_score, 1.0)
    confidence = "high" if ratio >= 2.0 else "medium" if ratio >= 1.25 else "low"
    return {"code": top_code, "name": _LANG_NAMES.get(top_code, top_code), "confidence": confidence}


def inspect_file(path: Path, *, seconds_per_row: float | None = None, split_size: int = DEFAULT_SPLIT_SIZE) -> dict:
    """Inspect a workbook before intake: columns, counts, duplicates, language guess, time estimate. No post text."""
    sheet = intake.read_sheet(path)
    with_cat = sum(1 for r in sheet.rows if r.flag.status != "blank")
    without_cat = len(sheet.rows) - with_cat
    unrecognised = sum(1 for r in sheet.rows if r.flag.status == "unrecognised")
    empty_text = sum(1 for r in sheet.rows if not r.text.strip())
    norm_texts = [" ".join(r.text.split()) for r in sheet.rows if r.text.strip()]
    unique_texts = len(set(norm_texts))
    duplicates = len(norm_texts) - unique_texts

    has_flag_col = "flag" in sheet.columns
    if not has_flag_col or with_cat == 0:
        flag_summary = "No category column: {spot} gives its own category, nothing to agree or dispute."
    elif without_cat == 0:
        flag_summary = f"Every row has a category from the sender ({with_cat:,} rows)."
    else:
        flag_summary = (f"{with_cat:,} rows have the sender's category (checked first); "
                        f"{without_cat:,} rows have no category ({'{spot}'} gives its own, checked after).")

    will_split = len(sheet.rows) > split_size
    if will_split:
        groups = ((math.ceil(with_cat / split_size) if with_cat else 0)
                  + (math.ceil(without_cat / split_size) if without_cat else 0))
    else:
        groups = 1

    sec_each = seconds_per_row if seconds_per_row and seconds_per_row > 0 else DEFAULT_SECONDS_PER_ROW
    est_seconds = round(unique_texts * sec_each)
    detected_cols = {role: sheet.header[idx] for role, idx in sheet.columns.items()}
    guess = guess_language([r.text for r in sheet.rows])
    return {
        "file": str(path),
        "file_name": path.name,
        "file_bytes": path.stat().st_size,
        "file_sha256": sheet.file_sha256,
        "worksheet": sheet.name,
        "header": sheet.header,
        "columns": detected_cols,
        "warnings": sheet.warnings,
        "rows": len(sheet.rows),
        "with_category": with_cat,
        "without_category": without_cat,
        "unrecognised_flags": unrecognised,
        "empty_text": empty_text,
        "unique_texts": unique_texts,
        "duplicates": duplicates,
        "has_flag_column": has_flag_col,
        "flag_summary": flag_summary,
        "language_guess": guess,
        "will_split": will_split,
        "split_size": split_size,
        "groups": groups,
        "seconds_per_row": sec_each,
        "estimated_seconds": est_seconds,
    }


# ---- 3.2 sources register ----

def _source_row(row) -> dict:
    return {
        "source_id": row["source_id"],
        "file_name": row["file_name"],
        "file_sha256": row["file_sha256"],
        "job_id": row["job_id"],
        "kind": row["kind"],
        "language": row["language"],
        "country": row["country"],
        "sender": row["sender"],
        "purpose": row["purpose"],
        "row_count": row["row_count"],
        "with_category": row["with_category"],
        "without_category": row["without_category"],
        "batches_created": row["batches_created"],
        "received_at": row["received_at"],
        "by": row["by"],
    }


def record_source(store: Store, *, file_name: str, file_sha256: str, job_id: str | None, kind: str,
                  language: str, country: str = "", sender: str = "", purpose: str = "",
                  row_count: int = 0, with_category: int = 0, without_category: int = 0,
                  batches_created: int = 1, by: str = "owner") -> dict:
    """Record a received source file in the sources table (idempotent per sha256+language)."""
    if kind not in SOURCE_KINDS:
        raise ValueError(f"source kind must be one of {SOURCE_KINDS}")
    now = int(time.time())
    source_id = f"src-{language}-{file_sha256[:10]}"
    existing = store.db.execute("SELECT * FROM sources WHERE source_id=?", (source_id,)).fetchone()
    if existing is not None:
        with store.transaction() as db:
            db.execute(
                "UPDATE sources SET job_id=COALESCE(?, job_id), kind=?, country=CASE WHEN ?!='' THEN ? ELSE country END, "
                "sender=CASE WHEN ?!='' THEN ? ELSE sender END, purpose=CASE WHEN ?!='' THEN ? ELSE purpose END, "
                "batches_created=MAX(batches_created, ?) WHERE source_id=?",
                (job_id, kind, country.strip(), country.strip(), sender.strip(), sender.strip(),
                 purpose.strip(), purpose.strip(), batches_created, source_id),
            )
    else:
        with store.transaction() as db:
            db.execute(
                "INSERT INTO sources(source_id, file_name, file_sha256, job_id, kind, language, country, sender, "
                "purpose, row_count, with_category, without_category, batches_created, received_at, by) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (source_id, file_name, file_sha256, job_id, kind, language, country.strip(), sender.strip(),
                 purpose.strip(), row_count, with_category, without_category, batches_created, now, by),
            )
    return _source_row(store.db.execute("SELECT * FROM sources WHERE source_id=?", (source_id,)).fetchone())


def list_sources(store: Store, *, language: str | None = None, kind: str | None = None) -> list[dict]:
    clauses, params = [], []
    if language:
        clauses.append("language=?")
        params.append(language)
    if kind:
        clauses.append("kind=?")
        params.append(kind)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = store.db.execute(f"SELECT * FROM sources {where} ORDER BY received_at DESC, source_id DESC",
                            params).fetchall()
    return [_source_row(r) for r in rows]


def backfill_sources(store: Store, settings: Settings, *, by: str = "owner") -> list[dict]:
    """Register historical jobs that pre-date the sources table (idempotent; skips already-recorded jobs)."""
    known_kinds = jobs.kinds(settings)
    existing_jobs = {
        r[0] for r in store.db.execute("SELECT job_id FROM sources WHERE job_id IS NOT NULL").fetchall()
    }
    added: list[dict] = []
    for job in jobs.grouped(store, settings):
        job_id = job["id"]
        if job_id in existing_jobs:
            continue
        batches = [p["batch"] for p in job["parts"] if p.get("batch") is not None]
        if not batches:
            continue
        bids = [b["batch_id"] for b in batches]
        ph = ",".join("?" for _ in bids)
        tot, blank = store.db.execute(
            f"SELECT COUNT(*), SUM(flag_status='blank') FROM rows WHERE batch_id IN ({ph})", bids
        ).fetchone()
        row_count = int(tot or 0)
        without_cat = int(blank or 0)
        with_cat = max(0, row_count - without_cat)
        kind = jobs.kind_of(store, job, known_kinds)
        if kind not in SOURCE_KINDS:
            kind = "client"
        lang = job["language"]
        received_at = min(int(b["created_at"]) for b in batches)
        sha = batches[0]["file_sha256"] if not job["split"] else job_id.split("-", 1)[-1]
        source_id = f"src-{lang}-{sha[:10]}"
        if store.db.execute("SELECT 1 FROM sources WHERE source_id=?", (source_id,)).fetchone() is not None:
            continue
        sender = "client" if kind == "client" else ""
        purpose = "backfilled from historical job"
        with store.transaction() as db:
            db.execute(
                "INSERT INTO sources(source_id, file_name, file_sha256, job_id, kind, language, country, sender, "
                "purpose, row_count, with_category, without_category, batches_created, received_at, by) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (source_id, job["name"], sha, job_id, kind, lang, "", sender, purpose,
                 row_count, with_cat, without_cat, len(batches), received_at, by),
            )
        added.append(_source_row(store.db.execute("SELECT * FROM sources WHERE source_id=?", (source_id,)).fetchone()))
    if added:
        names = ", ".join(s["file_name"] for s in added[:6])
        if len(added) > 6:
            names += f" (+{len(added) - 6} more)"
        store.journal_add(
            "source_backfill",
            f"Backfilled {len(added)} historical job(s) into the sources register: {names}",
            by=by,
            details={"count": len(added), "sources": [s["source_id"] for s in added]},
        )
    return added


# ---- 3.3 Add Source (previewed intake with automatic 500-row splitting for large sheets) ----

def ingest_source(store: Store, settings: Settings, path: Path, *, language: str, kind: str = "client",
                  country: str = "", sender: str = "", purpose: str = "",
                  size: int = DEFAULT_SPLIT_SIZE, by: str = "owner") -> dict:
    """Validate, record provenance, and queue a source sheet (auto-splitting into groups of `size` if larger)."""
    if kind not in SOURCE_KINDS:
        raise ValueError(f"kind must be one of {SOURCE_KINDS}")
    if kind == "reference":
        raise ValueError("Expert reference sheets are imported via 'feedback import' (Training → Answers & Errors), "
                         "not queued for judging.")
    load_language(language)
    preview = inspect_file(path, split_size=size)
    sha = preview["file_sha256"]

    created_paths: list[Path] = []
    if preview["rows"] <= size:
        target = sheets.submit(settings, path, language)
        created_paths.append(target)
        job_id = f"{language}-{time.strftime('%Y%m%d')}-{sha[:10]}"
        mode = "inbox"
    else:
        stem = re.sub(r"[^\w.-]+", "_", path.stem)[:48]
        if preview["with_category"] > 0:
            created_paths.extend(sheets.split(settings, path, language, size=size,
                                              name=f"{stem}_flagged", which="with-category"))
        if preview["without_category"] > 0:
            created_paths.extend(sheets.split(settings, path, language, size=size,
                                              name=f"{stem}_nocategory", which="without-category"))
        job_id = f"{language}-{sha[:10]}"
        if kind != "client":
            jobs.set_kind(settings, job_id, kind)
        mode = "split"

    src = record_source(
        store, file_name=path.name, file_sha256=sha, job_id=job_id, kind=kind, language=language,
        country=country, sender=sender, purpose=purpose, row_count=preview["rows"],
        with_category=preview["with_category"], without_category=preview["without_category"],
        batches_created=len(created_paths), by=by,
    )
    summary = (f"Source '{path.name}' ({kind}, {language}"
               + (f"/{country.strip()}" if country.strip() else "")
               + f") received: {preview['rows']:,} rows"
               + (f" split into {len(created_paths)} groups of up to {size}" if mode == "split" else " queued in inbox")
               + (f"; sender: {sender.strip()}" if sender.strip() else "")
               + (f"; purpose: {purpose.strip()}" if purpose.strip() else ""))
    jid = store.journal_add(
        "source", summary, by=by, language=language,
        details={"source_id": src["source_id"], "job_id": job_id, "kind": kind, "mode": mode,
                 "rows": preview["rows"], "groups": len(created_paths), "sha256": sha,
                 "country": country.strip(), "sender": sender.strip(), "purpose": purpose.strip()},
    )
    return {"source": src, "mode": mode, "groups": len(created_paths), "job_id": job_id, "journal": jid}


# ---- 3.4 Languages overview ----

def languages_overview(store: Store, settings: Settings) -> dict:
    """Every language pack: live version, candidate, history (with dates & reasons), tested/released, noise, counts."""
    paused_map = control.paused_languages(settings)
    all_jobs = jobs.grouped(store, settings)
    packs = []
    for path in sorted((prompt.PACKAGE / "languages").glob("*.json")):
        code = path.stem
        data = json.loads(path.read_text(encoding="utf-8"))
        live = load_language(code)
        basis = ("tested" if (live.tested_with or {}).get("prompt_version") == live.prompt_version else
                 "released by the owner" if any(r.get("prompt_version") == live.prompt_version
                                                for r in live.released or []) else None)

        def note_meta(rel_list):
            out = []
            for rel in rel_list:
                p = prompt.PACKAGE / rel
                txt = p.read_text(encoding="utf-8") if p.is_file() else ""
                out.append({"path": rel, "lines": len(txt.splitlines()), "words": len(txt.split())})
            return out

        cand_info = None
        if data.get("candidate"):
            cand = load_language(code, candidate=True)
            cand_info = {
                "version": cand.prompt_version,
                "core": cand.core,
                "notes_label": cand.notes_label,
                "same_as_live": cand.prompt_version == live.prompt_version,
                "note_files": note_meta(cand.note_files),
            }

        history = []
        for entry in reversed(data.get("history") or []):
            files_ok = all((prompt.PACKAGE / rel).is_file() for rel in entry.get("notes", []))
            history.append({
                "version": entry.get("version", ""),
                "notes_label": entry.get("notes_label", ""),
                "core": entry.get("core", ""),
                "until": entry.get("until", ""),
                "replaced_by": entry.get("replaced_by", ""),
                "reason": entry.get("reason", ""),
                "by": entry.get("by", ""),
                "can_rollback": files_ok,
            })

        lang_jobs = [j for j in all_jobs if j["language"] == code]
        batch_ids = [p["batch"]["batch_id"] for j in lang_jobs for p in j["parts"] if p["batch"] is not None]
        if batch_ids:
            marks = ",".join("?" * len(batch_ids))
            judged_rows = store.db.execute(
                f"SELECT COUNT(DISTINCT batch_id || ':' || row_no) FROM results WHERE batch_id IN ({marks})",
                batch_ids).fetchone()[0]
            pending_rows = store.db.execute(
                f"SELECT COUNT(*) FROM tasks t JOIN rounds o USING(round_id) "
                f"WHERE o.batch_id IN ({marks}) AND o.status IN ('pending','running','paused') AND t.status='pending'",
                batch_ids).fetchone()[0]
        else:
            judged_rows, pending_rows = 0, 0
        ref_sets = store.db.execute(
            "SELECT COUNT(DISTINCT name) FROM reference_labels WHERE language=?", (code,)).fetchone()[0]
        deliv_count = store.db.execute(
            "SELECT COUNT(*) FROM deliveries WHERE language=?", (code,)).fetchone()[0]
        paused_info = paused_map.get(code)
        packs.append({
            "code": live.code,
            "name": live.name,
            "core": live.core,
            "live_version": live.prompt_version,
            "notes_label": live.notes_label,
            "note_files": note_meta(live.note_files),
            "tested": live.tested,
            "released": basis is not None,
            "release_basis": basis,
            "evidence": live.evidence,
            "tested_with": {"model": (live.tested_with or {}).get("model"),
                            "prompt_version": (live.tested_with or {}).get("prompt_version")}
                           if live.tested_with else None,
            "released_entries": [{"prompt_version": r.get("prompt_version"), "on": r.get("on"),
                                  "by": r.get("by"), "basis": r.get("basis")} for r in (live.released or [])],
            "paused": paused_info is not None,
            "pause_reason": (paused_info or {}).get("reason"),
            "pause_by": (paused_info or {}).get("by"),
            "candidate": cand_info,
            "history": history,
            "noise": loop.get_noise(store, code),
            "jobs": len(lang_jobs),
            "judged_rows": judged_rows,
            "pending_rows": pending_rows,
            "reference_sets": ref_sets,
            "deliveries": deliv_count,
        })
    return {"languages": packs}
