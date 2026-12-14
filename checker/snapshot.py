"""One read of everything the app shows, as plain data. It holds no post text and changes nothing."""

from __future__ import annotations

import fcntl
import json
import time
from pathlib import Path

from . import appdata, checks, control, home, order, prompt, sheets
from .config import Settings
from .guard import read_memory
from .model import ModelOutputError, ModelUnavailable, OllamaModel
from .prompt import load_language
from .store import Store

ALERT_KINDS = ("safeguard_pause", "stopped_early", "breaker_open", "memory_pause", "model_unreachable")
# a gap of the model server that closed by itself (the nightly restart, for one) is not an alarm
RECOVERED_BY = {"model_unreachable": "model_back"}
ALERT_WINDOW_S = 24 * 3600
BATCH_LIMIT = 100
LOG_LINES = 80


def _tail(path: Path, lines: int = LOG_LINES) -> list[str]:
    """The last lines of a log. The checker's logs hold no post text."""
    try:
        with path.open("rb") as handle:
            handle.seek(0, 2)
            handle.seek(max(handle.tell() - 40_000, 0))
            return handle.read().decode("utf-8", "replace").splitlines()[-lines:]
    except OSError:
        return []


def worker_running(settings: Settings) -> bool:
    """True while a worker holds the processing lock."""
    try:
        handle = (settings.data_dir / "worker.lock").open("r")
    except FileNotFoundError:
        return False
    with handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(handle, fcntl.LOCK_UN)
    return False


def _heartbeat(settings: Settings) -> dict:
    try:
        return json.loads((settings.data_dir / "heartbeat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def state_of(running: bool, pause: dict | None, beat: dict) -> str:
    if pause:
        # the row in progress is finished first
        return "pausing" if running and beat.get("state") == "processing" else "paused"
    if not running:
        return "not_running"
    return {"round_complete": "processing", "stopped": "idle"}.get(beat.get("state"), beat.get("state", "idle"))


def _seconds_per_row(store: Store) -> float | None:
    row = store.db.execute(
        "SELECT AVG(seconds) FROM (SELECT seconds FROM results WHERE reused=0 AND seconds IS NOT NULL "
        "ORDER BY created_at DESC, rowid DESC LIMIT 300)").fetchone()
    return round(row[0], 1) if row[0] else None


def _batch_entry(store: Store, batch) -> dict | None:
    rounds = store.rounds(batch["batch_id"])
    if not rounds:
        return None
    latest = rounds[-1]
    counts = store.task_counts(latest["round_id"])
    report = store.db.execute(
        "SELECT * FROM reports WHERE round_id=? ORDER BY id DESC LIMIT 1", (latest["round_id"],)).fetchone()
    entry = {"batch_id": batch["batch_id"], "name": batch["source_name"], "language": batch["language"],
             "rows": batch["row_count"], "round": latest["round_no"], "done": counts["done"],
             "failed": counts["failed"], "total": sum(counts.values()), "at": latest["created_at"],
             "outcome": {"pending": "waiting", "complete": "finishing"}.get(latest["status"], latest["status"]),
             "path": None, "verdicts": {}, "problems": [], "hold": None,
             "delivered_round": None, "delivered_path": None}
    # a group delivered once stays delivered: a newer round on it does not make the app forget that
    for done in store.db.execute(
            "SELECT o.round_no, p.passed, p.report_json, p.output_path FROM reports p JOIN rounds o USING(round_id) "
            "WHERE o.batch_id=? AND o.priority=0 ORDER BY o.round_no DESC, p.id DESC", (batch["batch_id"],)):
        if json.loads(done["report_json"]).get("delivered", bool(done["passed"])):
            entry.update(delivered_round=done["round_no"], delivered_path=done["output_path"])
            break
    if report:
        data = json.loads(report["report_json"])
        delivered = data.get("delivered", bool(report["passed"]))
        reasons, hold = checks.held_reasons(data.get("checks", []))
        entry.update(outcome="delivered" if delivered else "held", path=report["output_path"],
                     at=report["created_at"], verdicts=data.get("verdicts", {}),
                     problems=[] if delivered else reasons, hold=None if delivered else hold)
    elif latest["status"] == "stopped_early":
        event = store.db.execute("SELECT at, detail FROM events WHERE kind='stopped_early' AND ref=? "
                                 "ORDER BY id DESC LIMIT 1", (latest["round_id"],)).fetchone()
        if event:
            entry.update(at=event["at"], problems=[f"stopped early: {event['detail']}"], hold="fault")
    return entry


def current_round(store: Store, settings: Settings, beat: dict, running: bool):
    """The round in work: the worker's own while it runs one; else the round it takes next (a paused language
    waits, so its round is not named)."""
    if running and beat.get("round"):
        try:
            row = store.round(beat["round"])
        except KeyError:
            row = None
        if row is not None and row["status"] in ("pending", "running", "paused"):
            return row
    return store.next_round(paused=set(control.paused_languages(settings)), rules=order.rules(store, settings))


def _alerts(store: Store, now: int) -> list[dict]:
    """Alarms of the last day, newest first, without those that closed by themselves."""
    kinds = (*ALERT_KINDS, *RECOVERED_BY.values())
    events = store.db.execute(
        f"SELECT * FROM events WHERE kind IN ({','.join('?' * len(kinds))}) AND at>=? ORDER BY id",
        (*kinds, now - ALERT_WINDOW_S)).fetchall()
    open_alarms: list = []
    for event in events:
        if event["kind"] in RECOVERED_BY.values():
            open_alarms = [e for e in open_alarms
                           if not (RECOVERED_BY.get(e["kind"]) == event["kind"] and e["ref"] == event["ref"])]
        else:
            open_alarms.append(event)
    return [{"at": e["at"], "kind": e["kind"], "ref": e["ref"] or "", "detail": (e["detail"] or "")[:300]}
            for e in reversed(open_alarms[-8:])]


def snapshot(store: Store, settings: Settings, model=None, memory=read_memory) -> dict:
    now = int(time.time())
    running, pause, beat = worker_running(settings), control.read_pause(settings), _heartbeat(settings)
    batches = [e for e in (_batch_entry(store, b) for b in store.batches()) if e]
    by_id = {e["batch_id"]: e for e in batches}
    batches.sort(key=lambda e: (e["at"], e["batch_id"]), reverse=True)

    current = None
    in_work = current_round(store, settings, beat, running)
    current_left = 0
    if in_work is not None:
        tally = store.task_counts(in_work["round_id"])
        current_left = tally["pending"]
        found = next((e for e in batches if e["batch_id"] == in_work["batch_id"]), None)
        if found is not None:
            # the round in work, which may not be the batch's newest
            current = {**found, "round": in_work["round_no"], "done": tally["done"], "failed": tally["failed"],
                       "total": sum(tally.values()), "round_id": in_work["round_id"],
                       "version": in_work["prompt_version"], "test": bool(in_work["priority"])}
    open_rounds = store.unfinished_rounds()

    per_row = _seconds_per_row(store)
    backlog = sheets.waiting(settings, "backlog")
    queued = sheets.backlog_rows(settings, backlog)
    left_now = sum(store.task_counts(r["round_id"])["pending"] for r in open_rounds)

    model = model or OllamaModel(settings.model)
    server = {"up": False, "loaded": False, "name": settings.model.name}
    try:
        listed = model._request("/api/ps", timeout=3).get("models", [])
        server.update(up=True, loaded=any(m.get("name") == settings.model.name for m in listed))
    except (ModelUnavailable, ModelOutputError):
        pass
    reading = memory()

    alerts = _alerts(store, now)
    job_list = appdata.job_summaries(store, settings, by_id, per_row)
    paused_languages = control.paused_languages(settings)
    languages = []
    for path in sorted((prompt.PACKAGE / "languages").glob("*.json")):
        language = load_language(path.stem)
        # released: the live version's results may be delivered (tested, or released by the owner)
        basis = ("tested" if (language.tested_with or {}).get("prompt_version") == language.prompt_version else
                 "released by the owner" if any(r.get("prompt_version") == language.prompt_version
                                                for r in language.released or []) else None)
        languages.append({"code": language.code, "name": language.name, "tested": language.tested,
                          "paused": language.code in paused_languages, "live_version": language.prompt_version,
                          "released": basis is not None, "release_basis": basis})
    result = {
        "at": now, "state": state_of(running, pause, beat), "worker_running": running, "pause": pause,
        "detail": str(beat.get("detail", ""))[:300], "current": current,
        "seconds_per_row": per_row,
        "queue": {"inbox_files": len(sheets.waiting(settings, "in")), "backlog_files": len(backlog),
                  "backlog_rows": queued, "open_rows": left_now, "current_rows_left": current_left},
        "batches": batches[:BATCH_LIMIT], "alerts": alerts,
        "jobs": job_list,
        "log": _tail(settings.data_dir / "logs" / "checker.log"),
        "model": server, "memory": {"free_pct": reading.free_pct, "swap_used_gb": round(reading.swap_used_gb, 2)},
        "languages": languages,
        # the training log: everything done with the system, newest first
        "journal": [{k: e[k] for k in ("id", "at", "kind", "language", "version", "by", "summary")}
                    for e in store.journal(limit=30)],
        "folders": {"box": str(settings.box_dir),
                    **{name: str(settings.box_dir / name)
                       for name in ("in", "backlog", "out", "held", "done", "failed")},
                    "data": str(settings.data_dir), "logs": str(settings.data_dir / "logs"),
                    "log": str(settings.data_dir / "logs" / "checker.log"),
                    "memory_log": str(settings.data_dir / "logs" / "memory.log")},
    }
    # the home panels never take the whole snapshot down: a fault in them is shown as something to look at
    problems = []
    try:
        result["next"] = home.next_rounds(store, settings, per_row, job_list,
                                          now_round=in_work["round_id"] if in_work is not None else None)
    except Exception as exc:  # noqa: BLE001
        result["next"] = {"paused": False, "seconds_per_row": per_row, "rounds": [], "waiting": []}
        problems.append(f"Next: {type(exc).__name__}: {exc}")
    # a worker started before the owner's order was installed ignores it until its next restart
    result["next"]["worker_follows_order"] = not running or bool(beat.get("follows_order"))
    try:
        result["needs"] = home.needs(store, settings, result)
    except Exception as exc:  # noqa: BLE001
        result["needs"] = []
        problems.append(f"Needs: {type(exc).__name__}: {exc}")
    result["needs"] = [{"key": "home_error", "level": "act", "title": "A Dashboard panel could not be made",
                        "detail": problem[:300], "action": {"label": "Open Control", "command": None,
                                                            "page": "control", "batch": None, "folder": None,
                                                            "confirm": None}} for problem in problems] + result["needs"]
    return result
