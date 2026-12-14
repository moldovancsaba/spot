"""Jobs: the whole sheet that was sent, even when it is checked as many batches.

A large sheet is cut into batches (see sheets.split). The register in <data>/jobs.json remembers which
batches belong together, by the exact content of each batch file, so the app can show one job from start to
end. A sheet that was never cut is a job of its own.
"""

from __future__ import annotations

import json
import os

from .config import Settings
from .store import Store

JOBS = "jobs.json"


def load(settings: Settings) -> list[dict]:
    try:
        return json.loads((settings.data_dir / JOBS).read_text(encoding="utf-8"))["jobs"]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError):
        return []  # the app then shows each batch on its own; nothing is lost


def register(settings: Settings, *, job_id: str, name: str, language: str, sheet_rows: int,
             flagged_rows: int, parts: list[dict]) -> None:
    """Add a job, or add batches to it. A part is {file, sha256, first, last}: positions among flagged rows."""
    jobs = load(settings)
    job = next((j for j in jobs if j["id"] == job_id), None)
    if job is None:
        job = {"id": job_id, "name": name, "language": language, "sheet_rows": sheet_rows,
               "flagged_rows": flagged_rows, "parts": []}
        jobs.append(job)
    merged = {p["sha256"]: p for p in job["parts"]}
    merged.update({p["sha256"]: p for p in parts})
    job["parts"] = sorted(merged.values(), key=lambda p: (p["first"], p["last"]))
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    partial = settings.data_dir / (JOBS + ".partial")
    partial.write_text(json.dumps({"jobs": jobs}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(partial, 0o600)
    os.replace(partial, settings.data_dir / JOBS)


def grouped(store: Store, settings: Settings) -> list[dict]:
    """Every job with its parts in order; each part carries its batch row, or None while still queued."""
    batches = store.batches()
    by_content = {(b["file_sha256"], b["language"]): b for b in batches}
    claimed: set[str] = set()
    result = []
    for job in load(settings):
        parts = []
        for part in job["parts"]:
            batch = by_content.get((part["sha256"], job["language"]))
            if batch is not None:
                claimed.add(batch["batch_id"])
            parts.append({**part, "batch": batch})
        result.append({**job, "parts": parts, "split": True})
    for batch in batches:
        if batch["batch_id"] in claimed:
            continue
        flagged = store.db.execute("SELECT COUNT(*) FROM rows WHERE batch_id=? AND flag_status!='blank'",
                                   (batch["batch_id"],)).fetchone()[0]
        result.append({"id": batch["batch_id"], "name": batch["source_name"], "language": batch["language"],
                       "sheet_rows": batch["row_count"], "flagged_rows": flagged, "split": False,
                       "parts": [{"file": batch["source_name"], "sha256": batch["file_sha256"], "first": 1,
                                  "last": batch["row_count"], "batch": batch}]})
    return result


# What a job is for. Client work is what the sender asked for; training and sample jobs are {spot}'s own (test
# sets, reference sets, pilots) and stay out of the client's list. Set by `kind`, logged in the training log.
KINDS = "job_kinds.json"
KIND_NAMES = ("client", "training", "sample")


def kinds(settings: Settings) -> dict[str, str]:
    try:
        data = json.loads((settings.data_dir / KINDS).read_text(encoding="utf-8"))
        return {k: v for k, v in data.get("kinds", {}).items() if v in KIND_NAMES}
    except (OSError, ValueError, AttributeError):
        return {}


def set_kind(settings: Settings, job_id: str, kind: str) -> None:
    if kind not in KIND_NAMES:
        raise ValueError(f"kind must be one of {KIND_NAMES}")
    known = kinds(settings)
    known[job_id] = kind
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    partial = settings.data_dir / (KINDS + ".partial")
    partial.write_text(json.dumps({"kinds": known}, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    os.chmod(partial, 0o600)
    os.replace(partial, settings.data_dir / KINDS)


def kind_of(store: Store, job: dict, known: dict[str, str]) -> str:
    """The kind set for the job; else training when every round of its one batch is a test round; else client."""
    if job["id"] in known:
        return known[job["id"]]
    if not job["split"] and job["parts"] and job["parts"][0]["batch"] is not None:
        lowest = store.db.execute("SELECT MIN(priority) FROM rounds WHERE batch_id=?",
                                  (job["parts"][0]["batch"]["batch_id"],)).fetchone()[0]
        if lowest is not None and lowest > 0:
            return "training"
    return "client"
