"""The owner's order (UI review 2026-12-11, Phase 2): which job goes first, which job waits, and how the
languages share the one model.

Kept in <data>/ORDER.json and read by the worker before every round (a paused job also before every row):
- priority: {job: n}. Higher goes first; 0 is the default. Inside one priority the languages take turns and
  each language's oldest planned round goes first, as before.
- paused: {job: {by, reason, at}}. A paused job's round stops after the row in progress and continues where it
  stopped once the job is resumed; the other jobs go on.
- share: {language: n}. A language with share 2 gets two turns for every one of a language with share 1. A
  language without a share counts as 1, so without any share the languages take strict turns, as before.

Two fixed rules stay above the owner's order: test rounds of training go first, and a started round finishes
first. Every change is written in the training log (kind "order"). An unreadable file holds every job:
stopping by mistake is safer than running by mistake.
"""

from __future__ import annotations

import json
import os
import time

from . import jobs
from .config import Settings
from .store import Store

ORDER = "ORDER.json"
EVERY = "*"


def _path(settings: Settings):
    return settings.data_dir / ORDER


def load(settings: Settings) -> dict:
    try:
        data = json.loads(_path(settings).read_text(encoding="utf-8"))
        return {"priority": {str(k): int(v) for k, v in data.get("priority", {}).items() if int(v) != 0},
                "paused": {str(k): {"by": str(v["by"]), "reason": str(v["reason"]), "at": int(v["at"])}
                           for k, v in data.get("paused", {}).items()},
                "share": {str(k): int(v) for k, v in data.get("share", {}).items() if int(v) > 0}}
    except FileNotFoundError:
        return {"priority": {}, "paused": {}, "share": {}}
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError, AttributeError):
        return {"priority": {}, "share": {},
                "paused": {EVERY: {"by": "unknown", "reason": "the order file cannot be read", "at": 0}}}


def _save(settings: Settings, data: dict) -> None:
    if data["paused"].get(EVERY):
        raise ValueError("the order file cannot be read; fix or remove it before changing the order")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    partial = _path(settings).with_suffix(".partial")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    os.chmod(partial, 0o600)
    os.replace(partial, _path(settings))


def batch_jobs(store: Store, settings: Settings) -> dict[str, str]:
    """batch -> its job, by content as in jobs.grouped (a batch that was never cut is its own job)."""
    by_content = {(p["sha256"], j["language"]): j["id"] for j in jobs.load(settings) for p in j["parts"]}
    return {b["batch_id"]: by_content.get((b["file_sha256"], b["language"]), b["batch_id"])
            for b in store.db.execute("SELECT batch_id, file_sha256, language FROM batches")}


def held_batches(store: Store, settings: Settings, data: dict | None = None) -> set[str]:
    """Batches of paused jobs. Cheap when no job is paused: the worker asks before every row."""
    data = data if data is not None else load(settings)
    if not data["paused"]:
        return set()
    owners = batch_jobs(store, settings)
    if EVERY in data["paused"]:
        return set(owners)
    return {batch for batch, job in owners.items() if job in data["paused"]}


def rules(store: Store, settings: Settings) -> dict:
    """What Store.next_round needs: {rank: {batch: n}, held: {batch}, share: {language: n}}."""
    data = load(settings)
    rank = {}
    if data["priority"]:
        owners = batch_jobs(store, settings)
        rank = {batch: data["priority"][job] for batch, job in owners.items() if job in data["priority"]}
    return {"rank": rank, "held": held_batches(store, settings, data), "share": data["share"]}


def job_ids(store: Store, settings: Settings) -> dict[str, str]:
    """job id -> name, for every job the app shows."""
    return {j["id"]: j["name"] for j in jobs.grouped(store, settings)}


def resolve_job(store: Store, settings: Settings, given: str) -> tuple[str, str]:
    """A job by its id or its exact name."""
    known = job_ids(store, settings)
    if given in known:
        return given, known[given]
    named = [job for job, name in known.items() if name == given]
    if len(named) == 1:
        return named[0], given
    raise ValueError(f"no job {given!r}" + (" (more than one job has this name; use its id)" if named else ""))


def set_priority(store: Store, settings: Settings, given: str, priority: int, *, by: str,
                 reason: str = "") -> int:
    job, name = resolve_job(store, settings, given)
    if not -9 <= priority <= 99:
        raise ValueError("priority must be between -9 and 99 (0 is the default)")
    data = load(settings)
    before = data["priority"].get(job, 0)
    if priority:
        data["priority"][job] = priority
    else:
        data["priority"].pop(job, None)
    _save(settings, data)
    store.journal_add("order", f"{name}: priority {before} -> {priority}" + (f" ({reason})" if reason else ""),
                      by=by, details={"job": job, "priority": priority, "before": before, "reason": reason})
    return priority


def run_next(store: Store, settings: Settings, given: str, *, by: str, reason: str = "") -> int:
    """Above every other job's priority, so its rounds go after the round in work (and any test rounds)."""
    job, _ = resolve_job(store, settings, given)
    others = [n for other, n in load(settings)["priority"].items() if other != job]
    return set_priority(store, settings, job, max([0, *others]) + 1, by=by, reason=reason or "run next")


def pause_job(store: Store, settings: Settings, given: str, *, by: str, reason: str) -> dict:
    job, name = resolve_job(store, settings, given)
    data = load(settings)
    if job not in data["paused"]:
        data["paused"][job] = {"by": by, "reason": reason, "at": int(time.time())}
        _save(settings, data)
        store.journal_add("order", f"{name} paused: {reason}", by=by, details={"job": job, "paused": True})
    return data["paused"][job]


def resume_job(store: Store, settings: Settings, given: str, *, by: str) -> bool:
    job, name = resolve_job(store, settings, given)
    data = load(settings)
    if data["paused"].pop(job, None) is None:
        return False
    _save(settings, data)
    store.journal_add("order", f"{name} resumed", by=by, details={"job": job, "paused": False})
    return True


def set_share(store: Store, settings: Settings, share: dict[str, int], *, by: str) -> dict:
    """{language: turns}; an empty share means strict turns again."""
    from .prompt import load_language
    for code, turns in share.items():
        load_language(code)
        if not 1 <= turns <= 9:
            raise ValueError("a share is between 1 and 9 turns")
    data = load(settings)
    before = data["share"]
    data["share"] = dict(share)
    _save(settings, data)
    said = ", ".join(f"{code} {turns}" for code, turns in sorted(share.items())) or "strict turns"
    store.journal_add("order", f"language share: {said}", by=by, details={"share": share, "before": before})
    return data["share"]
