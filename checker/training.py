"""Training in live: score a version against a reference set, and promote a candidate version. Both are logged.

The method (docs/TRAINING.md): someone judges posts themselves (a reference set, with practice and held-out
parts); a candidate version of the language notes is written from the practice part only; pass marks are logged
before any result; test rounds run the live and the candidate version in live, before normal work; each test
round is scored; the decision is logged; a candidate that passes is promoted.
"""

from __future__ import annotations

import json
import os
import statistics
import time

from . import feedback, jobs, loop
from . import prompt
from .prompt import layer_fingerprints, load_language
from .store import Store

CLEAN = "Not Antisemitic"


def score(store: Store, round_id: str, reference: str, by: str) -> dict:
    """Agreement of one round with a reference set, per part (practice, held_out) and in all. Logged."""
    round_row = store.round(round_id)
    labels = store.reference(reference)
    answers = {}
    for r in store.db.execute(
            "SELECT w.item_id, r.category, r.unsure, r.seconds, r.reused FROM results r "
            "JOIN rows w ON w.batch_id=r.batch_id AND w.row_no=r.row_no WHERE r.round_id=?", (round_id,)):
        answers[str(r["item_id"]).strip()] = r
    figures = {}
    for part in sorted({x["part"] for x in labels.values()}) + ["all"]:
        ids = [i for i, x in labels.items() if part in ("all", x["part"]) and i in answers and answers[i]["category"]]
        sure = [i for i in ids if not labels[i]["unsure"]]
        false_alarms = [i for i in sure if labels[i]["category"] == CLEAN and answers[i]["category"] != CLEAN]
        misses = [i for i in sure if labels[i]["category"] != CLEAN and answers[i]["category"] == CLEAN]
        both = [i for i in sure if labels[i]["category"] != CLEAN and answers[i]["category"] != CLEAN]
        wrong = [i for i in both if answers[i]["category"] != labels[i]["category"]
                 and answers[i]["category"] not in json.loads(labels[i]["also_json"])]
        seconds = [answers[i]["seconds"] for i in ids if answers[i]["seconds"] and not answers[i]["reused"]]
        figures[part] = {
            "judged": len(ids), "sure": len(sure), "agree": len(sure) - len(false_alarms) - len(misses),
            "false_alarms": false_alarms, "misses": misses, "both_antisemitic": len(both), "wrong_category": wrong,
            "reference_antisemitic": sum(labels[i]["category"] != CLEAN for i in sure),
            "mean_seconds": round(statistics.mean(seconds), 1) if seconds else None}
    a = figures["all"]
    summary = (f"{round_id} ({round_row['prompt_version']}) against '{reference}': agrees on {a['agree']} of "
               f"{a['sure']} sure posts; false alarms {len(a['false_alarms'])}, misses {len(a['misses'])}, "
               f"wrong category {len(a['wrong_category'])} of {a['both_antisemitic']}")
    seen = feedback.held_out_seen(store, reference)
    if seen and "held_out" in figures:
        # the held-out rule: once its errors were seen, a held-out part is practice and decides nothing
        figures["held_out_seen"] = figures.pop("held_out")
        summary += f"; the held-out part was already looked at ({seen['how']}), so it counts as practice"
    language = store.batch(round_row["batch_id"])["language"]
    store.journal_add("score", summary, by=by, language=language, version=round_row["prompt_version"],
                      details={"round": round_id, "reference": reference, "figures": figures})
    return figures


def _switch_live_rounds(store: Store, engine, code: str, old, live, reason: str,
                        rejudge_done: bool = False) -> tuple[list, list[str], list[str]]:
    """Retire unfinished normal rounds of `old` and plan them again with `live` (plus finished job groups if asked)."""
    unfinished = store.db.execute(
        "SELECT o.* FROM rounds o JOIN batches b USING(batch_id) WHERE b.language=? AND o.prompt_version=? "
        "AND o.status IN ('pending','running','paused') ORDER BY o.created_at, o.round_id",
        (code, old.prompt_version)).fetchall()
    engine.log_version(live)
    base = int(time.time())
    work = []  # (round to copy, why)
    for round_row in unfinished:
        store.set_round_status(round_row["round_id"], "blocked")
        store.event("replaced", round_row["round_id"], f"{old.prompt_version} -> {live.prompt_version}: {reason}")
        if round_row["priority"]:
            continue  # a test round tests one version; it is not carried over
        work.append((round_row, "replaced"))
    if rejudge_done:
        position = {}
        for j, job in enumerate(jobs.grouped(store, engine.settings)):
            if job["language"] != code or not job["split"]:
                continue
            for k, part in enumerate(job["parts"]):
                if part["batch"] is not None:
                    position[part["batch"]["batch_id"]] = (j, k)
        busy = {round_row["batch_id"] for round_row, _ in work}
        for batch_id in position:
            last = store.db.execute(
                "SELECT * FROM rounds WHERE batch_id=? AND priority=0 ORDER BY created_at DESC, round_id DESC "
                "LIMIT 1", (batch_id,)).fetchone()
            if (batch_id not in busy and last is not None and last["status"] in ("complete", "stopped_early")
                    and last["prompt_version"] != live.prompt_version):
                work.append((last, "rejudge"))
        last_place = (len(position) + 1, 0)
        work.sort(key=lambda w: position.get(w[0]["batch_id"], last_place))  # stable: the rest keep their order
    planned, rejudged = [], []
    for n, (round_row, why) in enumerate(work):
        rows = [r[0] for r in store.db.execute("SELECT row_no FROM tasks WHERE round_id=? ORDER BY row_no",
                                                (round_row["round_id"],))]
        new_round = store.create_round(
            round_row["batch_id"], round_row["selector"], rows, engine.model.name, engine.model.digest(),
            live.prompt_version, engine.model.options(), bool(round_row["fresh"]), created_at=base + n)
        if why == "rejudge":
            rejudged.append(new_round)
            store.event("rejudge", new_round,
                        f"{round_row['round_id']} ({round_row['prompt_version']}) judged again with "
                        f"{live.prompt_version}: {reason}")
        else:
            planned.append(new_round)
    return unfinished, planned, rejudged


def promote(store: Store, engine, code: str, reason: str, by: str, rejudge_done: bool = False,
            override: bool = False) -> dict:
    """Make the candidate version the live one. Requires a passing structured decision unless override=True.

    Unfinished normal rounds of the old version are retired (their results are kept) and planned again with the
    new version, in the same order. With rejudge_done, finished parts of the language's split jobs are judged
    again too, in file order. Logged."""
    old = load_language(code)
    new = load_language(code, candidate=True)
    decision = loop.passing_decision(store, code, new.prompt_version)
    if decision is None and not override:
        raise ValueError(
            f"{new.prompt_version} has no passing decision in the training log; "
            "run 'decide' after its test rounds pass, or pass --override with a reason"
        )
    if decision is not None and not override:
        prov = decision.get("reference_provenance")
        if not prov and decision.get("reference"):
            try:
                prov = feedback.provenance_of(next(iter(store.reference(decision["reference"]).values()))["by"])
            except KeyError:
                prov = "assistant"
        if prov != "people":
            raise ValueError(
                f"Cannot promote {new.prompt_version} without --override: its passing decision rested on an "
                f"assistant-judged reference set ('{decision.get('reference')}', judged by "
                f"{decision.get('reference_judged_by', 'assistant')}). Promotion requires a people-judged "
                "held-out set, or the owner's explicit --override with a --reason."
            )
    if override and not reason.strip():
        raise ValueError("Promoting with --override requires a non-empty --reason")

    path = prompt.PACKAGE / "languages" / f"{code}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    candidate = data.pop("candidate")
    data.setdefault("history", []).append({
        "version": old.prompt_version, "notes": list(old.note_files), "notes_label": old.notes_label,
        "core": old.core, "until": time.strftime("%Y-%m-%d %H:%M"), "replaced_by": new.prompt_version,
        "reason": reason, "by": by})
    data.update({"core": candidate.get("core", data.get("core", old.core)), "notes": candidate["notes"],
                 "notes_label": candidate["notes_label"]})
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(partial, path)
    live = load_language(code)
    if live.prompt_version != new.prompt_version:
        raise RuntimeError(f"promotion gave {live.prompt_version}, expected {new.prompt_version}")

    unfinished, planned, rejudged = _switch_live_rounds(store, engine, code, old, live, reason, rejudge_done)
    details = {"from": old.prompt_version, "to": live.prompt_version, "reason": reason,
               "decision_journal": decision["journal"] if decision else None,
               "override": bool(override and decision is None),
               "retired": [r["round_id"] for r in unfinished], "planned": planned, "rejudged": rejudged,
               "layers": layer_fingerprints(live)}
    summary = (f"{live.name}: {live.prompt_version} replaces {old.prompt_version} in live"
               + (" (owner override)" if details["override"] else "")
               + f"; {len(unfinished)} unfinished rounds retired, {len(planned)} planned again")
    if rejudge_done:
        summary += f"; {len(rejudged)} finished groups to be judged again, in file order"
    store.journal_add("promote", summary, by=by, language=code, version=live.prompt_version, details=details)
    return details


def rollback(store: Store, engine, code: str, reason: str, by: str, *, to_version: str | None = None,
             rejudge_done: bool = False) -> dict:
    """Restore a previous version from the language pack's history as the live version. Append-only history; logged."""
    if not reason.strip():
        raise ValueError("Rollback requires a non-empty --reason")
    old = load_language(code)
    path = prompt.PACKAGE / "languages" / f"{code}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    history = data.get("history") or []
    if not history:
        raise ValueError(f"'{code}' has no previous version in its history to roll back to")

    if to_version:
        target = next((h for h in reversed(history)
                       if to_version in (h.get("version"), h.get("notes_label"))), None)
        if target is None:
            raise KeyError(f"No history version '{to_version}' in '{code}'")
    else:
        target = next((h for h in reversed(history) if h.get("version") != old.prompt_version), None)
        if target is None:
            raise ValueError(f"'{code}' has no distinct previous version to roll back to")

    target_notes = list(target.get("notes", []))
    missing = [rel for rel in target_notes if not (prompt.PACKAGE / rel).is_file()]
    if missing:
        raise FileNotFoundError(f"Cannot roll back to {target.get('version')}: missing note files {missing}")

    data.setdefault("history", []).append({
        "version": old.prompt_version, "notes": list(old.note_files), "notes_label": old.notes_label,
        "core": old.core, "until": time.strftime("%Y-%m-%d %H:%M"), "replaced_by": target["version"],
        "reason": f"rollback: {reason}", "by": by})
    data.update({
        "core": target.get("core", data.get("core", old.core)),
        "notes": target_notes,
        "notes_label": target.get("notes_label", ""),
    })
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(partial, path)
    live = load_language(code)
    if target.get("version") and live.prompt_version != target["version"]:
        raise RuntimeError(f"rollback gave {live.prompt_version}, expected {target['version']}")

    unfinished, planned, rejudged = _switch_live_rounds(store, engine, code, old, live, f"rollback: {reason}",
                                                        rejudge_done)
    details = {"from": old.prompt_version, "to": live.prompt_version, "reason": reason,
               "retired": [r["round_id"] for r in unfinished], "planned": planned, "rejudged": rejudged,
               "layers": layer_fingerprints(live)}
    summary = (f"{live.name}: rolled back from {old.prompt_version} to {live.prompt_version}: {reason}; "
               f"{len(unfinished)} unfinished rounds retired, {len(planned)} planned again")
    if rejudge_done:
        summary += f"; {len(rejudged)} finished groups to be judged again, in file order"
    store.journal_add("rollback", summary, by=by, language=code, version=live.prompt_version, details=details)
    return details


def release(store: Store, engine, code: str, basis: str, by: str) -> dict:
    """Owner decision: release a language's live prompt version for delivery on the live model and settings.

    Appends a dated release record to the language pack, marks the pack tested=true so automatic delivery checks
    allow client delivery, and records an immutable 'release' entry in the training log. Does not modify prompts.
    """
    basis_clean = (basis or "").strip()
    if not basis_clean:
        raise ValueError("Releasing a language requires a non-empty --basis explaining the owner's decision")
    live = load_language(code)
    opts = engine.model.options()
    digest = engine.model.digest()
    if live.tested and live.delivery_allowed(engine.model.name, digest, live.prompt_version, opts):
        raise ValueError(
            f"{live.name} {live.prompt_version} is already released for {engine.model.name} "
            f"(num_ctx={opts.get('num_ctx')})"
        )

    path = prompt.PACKAGE / "languages" / f"{code}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    pinned_opts = {k: opts[k] for k in ("temperature", "top_k", "num_ctx", "think") if k in opts}
    if not pinned_opts:
        pinned_opts = dict(opts)
    record = {
        "model": engine.model.name,
        "digest": digest,
        "prompt_version": live.prompt_version,
        "options": pinned_opts,
        "on": time.strftime("%Y-%m-%d"),
        "by": by,
        "basis": basis_clean,
    }
    data["tested"] = True
    existing_evidence = (data.get("evidence") or "").strip()
    if not existing_evidence or existing_evidence.lower().startswith("not tested yet"):
        data["evidence"] = f"Released by {by} on {record['on']}: {basis_clean}"
    data.setdefault("released", []).append(record)

    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(partial, path)

    updated = load_language(code)
    if not updated.tested or not updated.delivery_allowed(engine.model.name, digest, updated.prompt_version, opts):
        raise RuntimeError(f"release record for {code} failed delivery_allowed verification")

    details = {
        "language": code,
        "name": updated.name,
        "version": updated.prompt_version,
        "record": record,
        "layers": layer_fingerprints(updated),
    }
    summary = (f"{updated.name}: released {updated.prompt_version} for delivery "
               f"(num_ctx={opts.get('num_ctx')}): {basis_clean}")
    jid = store.journal_add("release", summary, by=by, language=code, version=updated.prompt_version, details=details)
    return {"journal": jid, **details}
