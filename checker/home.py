"""The goldfish home (UI review 2026-12-11, Phase 1): what runs next, and what only the owner can do.

`next_rounds`: the worker's own choice of round (`Store.pick_round`, with the owner's order from order.py)
played forward, with the rows left and a rough time per round, and the jobs in that order with the time each is
done. Rounds of a paused language or a paused job are listed apart: they wait until it is resumed.
`needs`: what waits for the owner, plainly worded, each with one action: a command the app may run (only resume
commands), a page to open, or a folder.

Nothing here judges a post or changes anything.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import control, loop, prompt
from . import order as owner_order
from .config import Settings
from .prompt import load_language
from .store import Store

NEXT = 5
RECENT_FAILED_S = 7 * 86400
LEVELS = {"act": 0, "decide": 1, "waiting": 2}


def _pending(store: Store, round_id: str) -> int:
    return store.db.execute("SELECT COUNT(*) FROM tasks WHERE round_id=? AND status='pending'",
                            (round_id,)).fetchone()[0]


def _job_names(jobs_list: list[dict]) -> dict[str, tuple[str, str]]:
    return {p["batch_id"]: (j["id"], j["name"]) for j in jobs_list for p in j["parts"] if p.get("batch_id")}


def _pending_by_round(store: Store, round_ids: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for start in range(0, len(round_ids), 500):
        chunk = round_ids[start:start + 500]
        found.update(store.db.execute(
            f"SELECT round_id, COUNT(*) FROM tasks WHERE status='pending' AND round_id IN ({','.join('?' * len(chunk))}) "
            "GROUP BY round_id", chunk).fetchall())
    return found


def next_rounds(store: Store, settings: Settings, seconds_per_row: float | None, jobs_list: list[dict],
                limit: int = NEXT, now_round: str | None = None) -> dict:
    """The next rounds in the worker's order, the one in work first (marked `now`), with rows left and times;
    and every job with open rounds in that order, with when it is done."""
    paused_languages = control.paused_languages(settings)
    owner = owner_order.load(settings)
    rules = owner_order.rules(store, settings)
    everything = store._open_rounds()
    order = store.upcoming_rounds(len(everything), paused=set(paused_languages), rules=rules)
    if now_round and order and order[0]["round_id"] != now_round:
        # the worker is on a round it chose before newer work arrived; it finishes that one first
        try:
            current = next(r for r in everything if r["round_id"] == now_round)
            order = [current] + [r for r in order if r["round_id"] != now_round]
        except StopIteration:
            pass
    names = _job_names(jobs_list)
    kinds = {j["id"]: j.get("kind", "client") for j in jobs_list}
    left_of = _pending_by_round(store, [r["round_id"] for r in everything])
    clock, timed = 0.0, []
    for r in order:
        took = left_of.get(r["round_id"], 0) * seconds_per_row if seconds_per_row else None
        timed.append((r, round(clock) if seconds_per_row else None,
                      round(clock + took) if took is not None else None))
        clock += took or 0
    shown = timed[:limit + 1] if any(r["round_id"] == now_round for r, _, _ in timed[:1]) else timed[:limit]
    rounds = []
    for r, starts, done in shown:
        job_id, job_name = names.get(r["batch_id"], (r["batch_id"], ""))
        rounds.append({
            "round_id": r["round_id"], "batch_id": r["batch_id"], "name": store.batch(r["batch_id"])["source_name"],
            "job": job_id, "job_name": job_name, "language": r["language"], "round": r["round_no"],
            "version": r["prompt_version"], "test": bool(r["priority"]), "selector": r["selector"],
            "status": r["status"], "rows_left": left_of.get(r["round_id"], 0), "now": r["round_id"] == now_round,
            "starts_in_s": starts, "done_in_s": done})
    # the jobs in the worker's order: when each starts and when its last open round is done
    jobs_out: dict[str, dict] = {}
    for r, starts, done in timed:
        job_id, job_name = names.get(r["batch_id"], (r["batch_id"], r["batch_id"]))
        entry = jobs_out.setdefault(job_id, {
            "job": job_id, "name": job_name, "language": r["language"], "kind": kinds.get(job_id, "client"),
            "priority": owner["priority"].get(job_id, 0), "paused": None, "language_paused": False,
            "rounds": 0, "rows_left": 0, "tests": 0, "now": False, "starts_in_s": starts, "done_in_s": done})
        entry["rounds"] += 1
        entry["tests"] += bool(r["priority"])
        entry["rows_left"] += left_of.get(r["round_id"], 0)
        entry["now"] = entry["now"] or r["round_id"] == now_round
        entry["done_in_s"] = done
    taken = {r["round_id"] for r in order}
    for r in everything:  # waiting: a paused language or a paused job
        if r["round_id"] in taken:
            continue
        job_id, job_name = names.get(r["batch_id"], (r["batch_id"], r["batch_id"]))
        entry = jobs_out.setdefault(job_id, {
            "job": job_id, "name": job_name, "language": r["language"], "kind": kinds.get(job_id, "client"),
            "priority": owner["priority"].get(job_id, 0), "paused": None, "language_paused": False,
            "rounds": 0, "rows_left": 0, "tests": 0, "now": False, "starts_in_s": None, "done_in_s": None})
        entry["rounds"] += 1
        entry["tests"] += bool(r["priority"])
        entry["rows_left"] += left_of.get(r["round_id"], 0)
        entry["done_in_s"] = None  # part of it waits, so no end time
    for job_id, entry in jobs_out.items():
        entry["paused"] = owner["paused"].get(job_id) or owner["paused"].get(owner_order.EVERY)
        entry["language_paused"] = entry["language"] in paused_languages or "*" in paused_languages
    waiting = []
    for code, held in sorted(paused_languages.items()):
        open_rounds = [r for r in everything if r["language"] == code]
        waiting.append({"language": code, "name": _language_name(code), "rounds": len(open_rounds),
                        "rows": sum(left_of.get(r["round_id"], 0) for r in open_rounds),
                        "by": held.get("by"), "reason": held.get("reason"), "at": held.get("at")})
    return {"paused": control.read_pause(settings) is not None, "seconds_per_row": seconds_per_row,
            "rounds": rounds, "waiting": waiting, "jobs": list(jobs_out.values()),
            "share": owner["share"],
            "order_error": owner["paused"].get(owner_order.EVERY, {}).get("reason")}


def _language_name(code: str) -> str:
    try:
        return load_language(code).name
    except Exception:  # noqa: BLE001 - a broken pack is shown by the health check, not here
        return code


def _date(at) -> str:
    return time.strftime("%d %b %H:%M", time.localtime(at)) if at else "an unknown time"


def needs(store: Store, settings: Settings, snap: dict) -> list[dict]:
    """What only the owner can do now, most urgent first; each item has one action."""
    items: list[dict] = []

    def need(key, level, title, detail, label, *, command=None, page=None, batch=None, folder=None, confirm=None):
        items.append({"key": key, "level": level, "title": title, "detail": detail,
                      "action": {"label": label, "command": command, "page": page, "batch": batch,
                                 "folder": folder, "confirm": confirm}})

    pause = snap.get("pause")
    if not snap.get("worker_running") and not pause:
        need("worker", "act", "The 24/7 worker is not running", "Nothing is judged until it runs again.",
             "Open Control", page="control")
    if pause:
        need("paused", "decide", "All judging is paused",
             f"Paused by {pause.get('by', 'someone')} on {_date(pause.get('at'))}: {pause.get('reason', '')}",
             "Resume Processing", command=["resume"], confirm="Judging starts again with the next row.")
    # client work only: samples and training jobs ask nothing of the owner (their holds are expected)
    client = [j for j in snap.get("jobs", []) if j.get("kind", "client") == "client"]
    for code, held in sorted(control.paused_languages(settings).items()):
        name = _language_name(code)
        waiting = sum(j["work_left"] for j in client if j["language"] == code)
        need(f"language_paused:{code}", "decide", f"{name} is paused",
             f"Paused by {held.get('by', 'someone')} on {_date(held.get('at'))}: '{held.get('reason', '')}'. "
             f"{waiting:,} rows of {name} client work wait for it.", f"Resume {name}", command=["resume", "--language", code],
             confirm=f"{name} takes turns with the other languages again from the next round.")
    owner = owner_order.load(settings)
    if owner_order.EVERY in owner["paused"]:
        need("order_file", "act", "The order file cannot be read, so every job waits",
             f"{settings.data_dir / owner_order.ORDER}: fix it, or remove it to go back to the normal order.",
             "Open Data Folder", folder="data")
    job_names = {j["id"]: j["name"] for j in snap.get("jobs", [])}
    for job_id, held in sorted(owner["paused"].items()):
        if job_id == owner_order.EVERY:
            continue
        name = job_names.get(job_id, job_id)
        need(f"job_paused:{job_id}", "decide", f"{name} is paused",
             f"Paused by {held.get('by', 'someone')} on {_date(held.get('at'))}: '{held.get('reason', '')}'. "
             "The other jobs go on.", f"Resume {name}"[:60], command=["resume", "--job", job_id],
             confirm=f"{name} goes on where it stopped, in its place in the order.")
    alerts = snap.get("alerts") or []
    if alerts:
        newest = alerts[-1]
        need("alarms", "act", f"{len(alerts)} alarm{'s' if len(alerts) > 1 else ''} in the last day",
             f"Newest, {_date(newest['at'])}: {newest['kind'].replace('_', ' ')}. {newest['detail'][:160]}",
             "Open Control", page="control")
    for job in client:
        faults = [p for p in job["parts"] if p["outcome"] in ("held", "stopped_early", "blocked")]
        if faults:
            reasons = sorted({r for p in faults for r in p["problems"]}
                             | {"a round was stopped and not planned again" for p in faults
                                if p["outcome"] == "blocked" and not p["problems"]})
            need(f"fault:{job['id']}", "act",
                 f"{job['name']}: {len(faults)} group{'s' if len(faults) > 1 else ''} held for a fault",
                 "; ".join(reasons)[:300] or "Look at the group's checks.", "Open in Operations",
                 page="operations", batch=faults[0]["batch_id"])
        failed = [p for p in job["parts"] if p["failed"] and p["outcome"] not in ("waiting", "running", "paused")]
        if failed:
            need(f"failed:{job['id']}", "act",
                 f"{job['name']}: {sum(p['failed'] for p in failed):,} rows could not be judged",
                 f"In {len(failed)} group{'s' if len(failed) > 1 else ''}. Plan another round over the unfinished rows.",
                 "Open in Operations", page="operations", batch=failed[0]["batch_id"])
    for language in snap.get("languages", []):
        code, name = language["code"], language["name"]
        held = sum(j["parts_held_for_release"] for j in client if j["language"] == code)
        if language["tested"] or not held:
            continue
        people = store.db.execute(
            "SELECT name, MAX(created_at) AS at FROM reference_labels WHERE language=? AND by<>'claude' "
            "GROUP BY name ORDER BY at DESC LIMIT 1", (code,)).fetchone()
        package = store.db.execute("SELECT id, at FROM journal WHERE kind='client_package' AND language=? "
                                   "ORDER BY id DESC LIMIT 1", (code,)).fetchone()
        # the client's newest word on this language (kind client_feedback, details: title, next, level) wins
        # over the package it answers: for example "no expert sheet; use our categorized database instead"
        word = store.db.execute("SELECT id, at, details_json FROM journal WHERE kind='client_feedback' AND language=? "
                                "ORDER BY id DESC LIMIT 1", (code,)).fetchone()
        groups = f"{held} group{'s' if held > 1 else ''}"
        said = json.loads(word["details_json"] or "{}") if word else {}
        if word and (not package or word["id"] > package["id"]) and not people and said.get("title"):
            need(f"client:{code}", said.get("level") if said.get("level") in LEVELS else "decide",
                 f"{name}: {said['title']}",
                 f"{groups} are held until {name} is released. {said.get('next', '')} (training log {word['id']}, "
                 f"{_date(word['at'])})".replace("  ", " "), "Open Training", page="training")
        elif people:
            need(f"release:{code}", "decide", f"{name}: people's answers are in",
                 f"{groups} wait until {name} is released. Compare the live version with '{people['name']}' on the "
                 f"Training page; releasing is the owner's decision (`checker --by owner release --language {code} --basis \"...\"`).",
                 "Open Training", page="training")
        elif package:
            need(f"experts:{code}", "waiting", f"{name} waits for the experts' categories",
                 f"{groups} are held until {name} is released. The pilot for the experts is in the training log "
                 f"({package['id']}, {_date(package['at'])}). When their sheet comes back, import it on the Training page.",
                 "Open Training", page="training")
        else:
            need(f"release:{code}", "decide", f"{name} is not released",
                 f"{groups} wait. Releasing needs a check against people's own judgement first (docs/TRAINING.md).",
                 "Open Training", page="training")
    for path in sorted((prompt.PACKAGE / "languages").glob("*.json")):
        try:
            candidate = load_language(path.stem, candidate=True)
        except Exception:  # noqa: BLE001 - no candidate, or a broken pack the health check reports
            continue
        if candidate.prompt_version == load_language(path.stem).prompt_version:
            continue
        rounds = store.db.execute("SELECT status FROM rounds WHERE prompt_version=?",
                                  (candidate.prompt_version,)).fetchall()
        if not rounds or any(r["status"] in ("pending", "running", "paused") for r in rounds):
            continue  # not tested yet, or still in the queue (shown under Next)
        promoted = store.db.execute("SELECT 1 FROM journal WHERE kind='promote' AND version=?",
                                    (candidate.prompt_version,)).fetchone()
        if promoted:
            continue
        structured = loop.latest_decision(store, path.stem, candidate.prompt_version)
        if structured:
            results = structured.get("results") or []
            passed_n = sum(1 for r in results if r.get("passed"))
            if structured.get("passed"):
                need(f"candidate:{path.stem}", "decide",
                     f"{candidate.name}: candidate {candidate.notes_label or candidate.prompt_version} passed all "
                     f"{len(results)} marks",
                     f"{candidate.prompt_version} passed against '{structured.get('reference', '')}'. "
                     "Open Training to review the marks and promote it.",
                     "Open Training", page="training")
            else:
                missed = len(results) - passed_n
                detail = (f"{candidate.prompt_version} missed {missed} of {len(results)} marks against "
                          f"'{structured.get('reference', '')}'." if results else structured.get("summary", ""))
                need(f"candidate:{path.stem}", "decide",
                     f"{candidate.name}: candidate {candidate.notes_label or candidate.prompt_version} failed its test",
                     detail + " Open Training to inspect the marks and errors, or drop the candidate.",
                     "Open Training", page="training")
            continue
        decided = store.db.execute("SELECT 1 FROM journal WHERE kind='decision' AND version=?",
                                   (candidate.prompt_version,)).fetchone()
        if not decided:
            need(f"candidate:{path.stem}", "decide", f"{candidate.name}: a tested candidate waits for a decision",
                 f"{candidate.prompt_version}: score its test rounds and log the decision (docs/TRAINING.md, steps 5-7).",
                 "Open Training", page="training")
    unsent = store.db.execute(
        "SELECT package_id, language, kind, row_count FROM deliveries WHERE sent_at IS NULL AND backfilled=0 "
        "ORDER BY built_at DESC").fetchall()
    if unsent:
        names_list = ", ".join(r["package_id"] for r in unsent[:3])
        need("unsent_packages", "decide",
             f"{len(unsent)} client package{'s' if len(unsent) > 1 else ''} ready to send",
             f"{names_list}. Open Outputs to inspect the folder and mark as sent once dispatched.",
             "Open Outputs", page="outputs")
    recent = [p for p in Path(settings.box_dir / "failed").glob("**/*.xlsx")
              if not p.name.startswith((".", "~$")) and time.time() - p.stat().st_mtime < RECENT_FAILED_S]
    if recent:
        need("failed_sheets", "act", f"{len(recent)} sheet{'s' if len(recent) > 1 else ''} could not be read",
             "In the last week. Each lies in the failed folder with the reason.", "Open Failed Folder", folder="failed")
    items.sort(key=lambda i: LEVELS[i["level"]])
    return items
