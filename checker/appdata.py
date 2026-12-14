"""What the app's screens show, as plain data: whole jobs, every row, reports and operations.

Read only. `rows` and `row` return post text and are only for the app on this Mac; nothing here sends
anything anywhere.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from urllib.parse import urlsplit

from . import checks, control, export, jobs, sheets, sovereignty, trust
from . import verdict as verdicts
from .config import Settings
from .model import ModelOutputError, ModelUnavailable, OllamaModel
from .prompt import load_language
from .store import Store
from .taxonomy import CLEAN

# the newest result of every row: a later round replaces an earlier one in what is shown and delivered
LATEST = """
WITH ranked AS (
  SELECT r.*, o.round_no, o.model, o.model_digest, o.prompt_version, o.options_json,
         ROW_NUMBER() OVER (PARTITION BY r.batch_id, r.row_no ORDER BY o.round_no DESC) AS newest
  FROM results r JOIN rounds o USING(round_id) {where})
SELECT k.*, w.item_id, w.their_raw, w.flag_status, w.flag_category {text}
FROM ranked k JOIN rows w ON w.batch_id = k.batch_id AND w.row_no = k.row_no
WHERE k.newest = 1
"""

HISTORY_BUCKET_S = 600
HISTORY_POINTS = 36

VIEWS = {
    "all": lambda r: True,
    "disputes": lambda r: r["verdict"] == verdicts.DISPUTE,
    "they_flag_we_clean": lambda r: r["dispute_type"] == verdicts.WE_CLEAN,
    "they_clean_we_flag": lambda r: r["dispute_type"] == verdicts.WE_ANTISEMITIC,
    "other_category": lambda r: r["dispute_type"] == verdicts.OTHER_CATEGORY,
    "agree": lambda r: r["verdict"] == verdicts.CONFIRM,
    "unsure": lambda r: r["verdict"] == verdicts.UNSURE,
    "spot_unsure": lambda r: r["verdict"] == verdicts.UNSURE or trust.doubtful(r),
    "not_assessed": lambda r: r["verdict"] == verdicts.NOT_ASSESSED,
    "antisemitic": lambda r: r["category"] not in (None, CLEAN),
    "no_category": lambda r: r["flag_status"] == "blank",
    "no_category_antisemitic": lambda r: r["flag_status"] == "blank" and r["category"] not in (None, CLEAN),
    "quote_not_found": lambda r: r["quote_found"] == 0,
}


def latest_rows(store: Store, batch_ids: list[str], with_text: bool = False) -> list:
    if not batch_ids:
        return []
    marks = ",".join("?" * len(batch_ids))
    query = LATEST.format(where=f"WHERE r.batch_id IN ({marks})", text=", w.text" if with_text else "")
    return store.db.execute(query, batch_ids).fetchall()


class Support:
    """Test support per result, remembered per kind of answer so 30,000 rows stay quick."""

    def __init__(self, language_code: str) -> None:
        self.language = load_language(language_code)
        self._measured: dict[tuple, bool] = {}
        self._known: dict[tuple, tuple[str, str]] = {}

    def of(self, row) -> tuple[str, str]:
        how = (row["model"], row["model_digest"], row["prompt_version"], row["options_json"])
        if how not in self._measured:
            self._measured[how] = checks.matches_test(self.language.tested_with, how[0], how[1], how[2],
                                                      json.loads(how[3]))
        kind = (row["verdict"], row["dispute_type"], row["category"], self._measured[how], trust.doubtful(row))
        if kind not in self._known:
            self._known[kind] = trust.support(self.language.trust, verdict=kind[0], dispute_type=kind[1],
                                              category=kind[2], measured=kind[3], in_doubt=kind[4])
        return self._known[kind]


def their_label(row) -> str:
    if row["flag_status"] == "blank":
        return "(no category)"
    return row["flag_category"] or row["their_raw"] or "(not recognised)"


def counts(rows: list, support: Support) -> dict:
    judged = [r for r in rows if r["category"] is not None]
    timed = [r["seconds"] for r in rows if r["seconds"] is not None and not r["reused"]]
    without = [r for r in judged if r["verdict"] == verdicts.NO_FLAG]
    levels = Counter(support.of(r)[0] for r in rows if support.of(r)[0])
    return {
        "judged": len(judged),
        # agreement, dispute and unsure rates only make sense over rows that had their category
        "compared": len(judged) - len(without),
        "no_category": len(without),
        "no_category_antisemitic": sum(r["category"] != CLEAN for r in without),
        "verdicts": dict(Counter(r["verdict"] for r in rows)),
        "dispute_types": dict(Counter(r["dispute_type"] for r in rows if r["dispute_type"])),
        "categories": dict(Counter(r["category"] for r in judged)),
        "antisemitic": sum(r["category"] != CLEAN for r in judged),
        "support": dict(levels),
        # rows SPOT itself is not sure of: "unsure" against their category, or its own answer in doubt
        "spot_unsure": levels.get(trust.UNSURE, 0),
        "quote_not_found": sum(r["quote_found"] == 0 for r in judged),
        "model_seconds": round(sum(timed), 1),
        "timed_rows": len(timed),
        "reused": sum(bool(r["reused"]) for r in rows),
    }


def versions(rows: list, live: str) -> dict:
    """Rows by the version that gave their newest answer, the live one first."""
    tally = Counter(r["prompt_version"] for r in rows)
    return {"live_version": live, "live_rows": tally.get(live, 0), "older_rows": len(rows) - tally.get(live, 0),
            "by_version": dict(sorted(tally.items(), key=lambda kv: (kv[0] != live, -kv[1])))}


def work_left(store: Store, batch_ids: list[str]) -> int:
    """Rows still to judge in the planned rounds of these batches: the real work ahead, re-judging included."""
    if not batch_ids:
        return 0
    marks = ",".join("?" * len(batch_ids))
    return store.db.execute(
        f"SELECT COUNT(*) FROM tasks t JOIN rounds o USING(round_id) WHERE o.batch_id IN ({marks}) "
        "AND o.status IN ('pending','running','paused') AND t.status='pending'", batch_ids).fetchone()[0]


def all_answers(store: Store, batch_ids: list[str]) -> list:
    """Every saved answer of these batches in the order it was saved, earlier rounds included."""
    if not batch_ids:
        return []
    marks = ",".join("?" * len(batch_ids))
    return store.db.execute(
        f"SELECT batch_id, row_no, verdict, category, seconds, reused, created_at FROM results "
        f"WHERE batch_id IN ({marks}) ORDER BY created_at, rowid", batch_ids).fetchall()


def history(answers: list, total: int) -> dict:
    """Trend lines for the metric cards, in ten-minute steps.

    A row counts as processed when it first got an answer, so a later round that reuses saved answers does
    not look like new work. Time is the model time of every answer asked for, in any round.
    """
    buckets: dict[int, list] = {}
    for answer in answers:
        buckets.setdefault(answer["created_at"] // HISTORY_BUCKET_S, []).append(answer)
    series: dict[str, list] = {k: [] for k in ("at", "processed", "remaining", "progress", "seconds_per_row",
                                               "elapsed", "unsure_share", "dispute_share",
                                               "antisemitic_share")}
    seen: set[tuple] = set()
    spent = 0.0
    for key in sorted(buckets):
        group = buckets[key]
        timed = [r["seconds"] for r in group if r["seconds"] is not None and not r["reused"]]
        first = []
        for answer in group:
            row = (answer["batch_id"], answer["row_no"])
            if row not in seen:
                seen.add(row)
                first.append(answer)
        spent += sum(timed)
        if not timed and not first:
            continue
        judged = [r for r in first if r["category"] is not None]
        compared = [r for r in judged if r["verdict"] != verdicts.NO_FLAG]
        series["at"].append(key * HISTORY_BUCKET_S)
        series["processed"].append(len(seen))
        series["remaining"].append(max(total - len(seen), 0))
        series["progress"].append(round(100 * len(seen) / total, 3) if total else 0)
        series["seconds_per_row"].append(round(sum(timed) / len(timed), 2) if timed else 0)
        series["elapsed"].append(round(spent))
        for name, wanted, among in (("unsure_share", lambda r: r["verdict"] == verdicts.UNSURE, compared),
                                    ("dispute_share", lambda r: r["verdict"] == verdicts.DISPUTE, compared),
                                    ("antisemitic_share", lambda r: r["category"] != CLEAN, judged)):
            series[name].append(round(sum(map(wanted, among)) / len(among), 4) if among else 0)
    return {name: values[-HISTORY_POINTS:] for name, values in series.items()}


def job_summaries(store: Store, settings: Settings, batch_entries: dict[str, dict],
                  seconds_per_row: float | None) -> list[dict]:
    """Every job from its first to its last batch, including batches still waiting in the backlog."""
    result = []
    known = jobs.kinds(settings)
    for job in jobs.grouped(store, settings):
        ids = [p["batch"]["batch_id"] for p in job["parts"] if p["batch"] is not None]
        rows = latest_rows(store, ids)
        support = Support(job["language"])
        parts, states = [], Counter()
        failed = uncategorised = delivered = release_held = not_received = 0
        reasons: Counter = Counter()
        for part in job["parts"]:
            entry = batch_entries.get(part["batch"]["batch_id"]) if part["batch"] is not None else None
            outcome = entry["outcome"] if entry else "queued"
            if outcome == "held" and entry["hold"] == "release":
                outcome = "held_for_release"
                release_held += 1
            states[outcome] += 1
            delivered += bool(entry and entry["delivered_round"])
            reasons.update(entry["problems"] if entry else [])
            failed += entry["failed"] if entry else 0
            kind = part.get("kind", "with_category")
            size = entry["rows"] if entry else part["last"] - part["first"] + 1
            not_received += 0 if entry else size
            if kind == "without_category":
                uncategorised += size
                label = f"No category {part['first'] - job['flagged_rows']:,}–{part['last'] - job['flagged_rows']:,}"
            else:
                label = f"Rows {part['first']:,}–{part['last']:,}"
            parts.append({"file": part["file"], "first": part["first"], "last": part["last"],
                          "kind": kind, "label": label,
                          "batch_id": entry["batch_id"] if entry else None, "outcome": outcome,
                          "rows": (entry["rows"] if entry else part["last"] - part["first"] + 1),
                          "done": entry["done"] if entry else 0, "failed": entry["failed"] if entry else 0,
                          "verdicts": entry["verdicts"] if entry else {},
                          "path": entry["path"] if entry else None,
                          "delivered_round": entry["delivered_round"] if entry else None,
                          "delivered_path": entry["delivered_path"] if entry else None,
                          "hold": entry["hold"] if entry else None,
                          "problems": entry["problems"] if entry else []})
        total = sum(p["rows"] for p in parts)
        processed = len(rows)
        remaining = max(total - processed - failed, 0)
        answers = all_answers(store, ids)
        timed = [r["seconds"] for r in answers if r["seconds"] is not None and not r["reused"]]
        each = round(sum(timed) / len(timed), 2) if timed else seconds_per_row
        # held for a fault, or stopped: needs looking at. Held until the owner releases the language: expected.
        problem = states["held"] + states["stopped_early"] + states["blocked"]
        ahead = work_left(store, ids) + not_received
        if states["running"]:
            state = "processing"
        elif states["paused"]:
            state = "paused"
        elif states["waiting"] or states["queued"] or states["finishing"]:
            state = "queued"
        elif problem:
            state = "attention"
        elif release_held:
            state = "held_for_release"
        else:
            state = "complete"
        result.append({
            "id": job["id"], "name": job["name"], "language": job["language"], "split": job["split"],
            "kind": jobs.kind_of(store, job, known), "state": state, "sheet_rows": job["sheet_rows"], "flagged_rows": job["flagged_rows"],
            "unflagged_rows": max(job["sheet_rows"] - job["flagged_rows"], 0) if job["split"] else 0,
            "uncategorised_queued": uncategorised,
            "total_rows": total, "processed": processed, "failed": failed, "remaining": remaining,
            # a group delivered once stays delivered, even while a newer round on it waits
            "parts_total": len(parts), "parts_delivered": delivered, "parts_problem": problem,
            "parts_held_for_release": release_held,
            "held_reasons": [{"reason": text, "groups": n} for text, n in reasons.most_common()],
            "parts_running": states["running"] + states["paused"] + states["finishing"],
            "parts_queued": states["queued"] + states["waiting"],
            "work_left": ahead, **versions(rows, support.language.prompt_version),
            "parts": parts, "counts": counts(rows, support), "seconds_per_row": each,
            "model_seconds": round(sum(timed)),
            "started_at": answers[0]["created_at"] if answers else None,
            "last_result_at": answers[-1]["created_at"] if answers else None,
            "eta_seconds": round(ahead * each) if each and ahead else None,
            "history": history(answers, total),
        })
    order = {"processing": 0, "paused": 1, "queued": 2, "attention": 3, "held_for_release": 4, "complete": 5}
    result.sort(key=lambda j: (j["kind"] != "client", order[j["state"]], not j["split"], -(j["last_result_at"] or 0)))
    return result


def _job(store: Store, settings: Settings, job_id: str) -> dict:
    job = next((j for j in jobs.grouped(store, settings) if j["id"] == job_id), None)
    if job is None:
        raise KeyError(f"No job '{job_id}'")
    return job


def _matches_version(actual: str | None, wanted: str) -> bool:
    if not wanted:
        return True
    if not actual:
        return False
    return actual == wanted or actual.startswith(wanted + "-")


def _matches_category(actual: str | None, wanted: str) -> bool:
    if not wanted:
        return True
    if wanted == "(no decision)":
        return actual is None
    return actual == wanted


def rows_page(store: Store, settings: Settings, job_id: str, view: str = "all", their: str = "",
              support_level: str = "", search: str = "", offset: int = 0, limit: int = 100,
              version: str = "", category: str = "") -> dict:
    """A page of a job's checked rows, in sheet order, with filters. Includes a short piece of each post."""
    if view not in VIEWS:
        raise ValueError(f"view must be one of {sorted(VIEWS)}")
    job = _job(store, settings, job_id)
    place = {p["batch"]["batch_id"]: p["first"] for p in job["parts"] if p["batch"] is not None}
    all_rows = latest_rows(store, list(place), with_text=True)
    support = Support(job["language"])
    live_ver = support.language.prompt_version
    ver_tally = Counter(r["prompt_version"] for r in all_rows if r["prompt_version"])
    version_options = [v for v, _ in sorted(ver_tally.items(), key=lambda kv: (kv[0] != live_ver, -kv[1]))]
    cat_tally = Counter(r["category"] or "(no decision)" for r in all_rows)
    category_options = [c for c, _ in cat_tally.most_common()]
    their_options = sorted({their_label(r) for r in all_rows})

    rows = [r for r in all_rows
            if _matches_version(r["prompt_version"], version) and _matches_category(r["category"], category)]
    needle = search.strip().lower()
    everything = Counter()
    for row in rows:
        for name, test in VIEWS.items():
            everything[name] += bool(test(row))
    chosen = [r for r in rows if VIEWS[view](r)]
    if their:
        chosen = [r for r in chosen if their_label(r) == their]
    if support_level:
        chosen = [r for r in chosen if support.of(r)[0] == support_level]
    if needle:
        chosen = [r for r in chosen if needle in r["text"].lower() or needle in r["item_id"].lower()]
    chosen.sort(key=lambda r: (place[r["batch_id"]], r["row_no"]))
    offset = max(0, min(offset, max(len(chosen) - 1, 0)))
    page = chosen[offset:offset + limit]
    return {
        "job_id": job_id, "view": view, "total": len(chosen), "offset": offset, "limit": limit,
        "view_counts": dict(everything), "their_options": their_options,
        "version_options": version_options, "category_options": category_options,
        "filter_version": version, "filter_category": category,
        "rows": [{
            "batch_id": r["batch_id"], "row_no": r["row_no"],
            # data rows start at worksheet row 2, and a cut-out batch holds consecutive flagged rows
            "position": place[r["batch_id"]] + r["row_no"] - 2, "item_id": r["item_id"],
            "their_flag": their_label(r), "verdict": r["verdict"], "dispute_type": r["dispute_type"],
            "category": r["category"], "support": support.of(r)[0], "quote_found": r["quote_found"],
            "version": r["prompt_version"],
            "excerpt": " ".join(r["text"].split())[:220],
        } for r in page],
    }


def row_detail(store: Store, settings: Settings, batch_id: str, row_no: int) -> dict:
    """One row with its post, their flag and every answer from every round: the evidence trail."""
    batch = store.batch(batch_id)
    source = store.db.execute("SELECT * FROM rows WHERE batch_id=? AND row_no=?", (batch_id, row_no)).fetchone()
    if source is None:
        raise KeyError(f"No row {row_no} in '{batch_id}'")
    support = Support(batch["language"])
    answers = store.db.execute(
        "SELECT r.*, o.round_no, o.model, o.model_digest, o.prompt_version, o.options_json FROM results r "
        "JOIN rounds o USING(round_id) WHERE r.batch_id=? AND r.row_no=? ORDER BY o.round_no DESC",
        (batch_id, row_no)).fetchall()
    failures = store.db.execute(
        "SELECT o.round_no, t.status, t.attempts, t.last_error FROM tasks t JOIN rounds o USING(round_id) "
        "WHERE o.batch_id=? AND t.row_no=? AND (t.status='failed' OR t.last_error IS NOT NULL) "
        "ORDER BY o.round_no DESC", (batch_id, row_no)).fetchall()
    report = store.db.execute(
        "SELECT p.output_path FROM reports p JOIN rounds o USING(round_id) WHERE o.batch_id=? "
        "ORDER BY p.id DESC LIMIT 1", (batch_id,)).fetchone()
    return {
        "batch_id": batch_id, "batch_name": batch["source_name"], "language": batch["language"],
        "row_no": row_no, "item_id": source["item_id"], "text": source["text"],
        "their_raw": source["their_raw"], "their_flag": their_label(source),
        "delivered_file": report["output_path"] if report else None,
        "test_basis": (support.language.trust or {}).get("basis", ""),
        "answers": [{
            "round": a["round_no"], "result_id": a["result_id"], "verdict": a["verdict"],
            "dispute_type": a["dispute_type"], "category": a["category"], "quote": a["quote"],
            "quote_found": a["quote_found"], "reason": a["reason"], "notes": json.loads(a["codes_json"]),
            "support": support.of(a)[0], "support_evidence": support.of(a)[1], "seconds": a["seconds"],
            "reused": bool(a["reused"]), "model": a["model"], "model_digest": a["model_digest"][:12],
            "prompt_version": a["prompt_version"], "checked_at": a["created_at"],
        } for a in answers],
        "failures": [{"round": f["round_no"], "status": f["status"], "attempts": f["attempts"],
                      "error": f["last_error"] or ""} for f in failures],
    }


def job_report(store: Store, settings: Settings, job_id: str, version: str = "", category: str = "") -> dict:
    """The job's totals, their flags against SPOT's answers, the test figures and the delivered files."""
    job = _job(store, settings, job_id)
    ids = [p["batch"]["batch_id"] for p in job["parts"] if p["batch"] is not None]
    all_rows = latest_rows(store, ids)
    support = Support(job["language"])
    language = support.language
    ver_tally = Counter(r["prompt_version"] for r in all_rows if r["prompt_version"])
    version_options = [v for v, _ in sorted(ver_tally.items(), key=lambda kv: (kv[0] != language.prompt_version, -kv[1]))]
    cat_tally = Counter(r["category"] or "(no decision)" for r in all_rows)
    category_options = [c for c, _ in cat_tally.most_common()]
    rows = [r for r in all_rows
            if _matches_version(r["prompt_version"], version) and _matches_category(r["category"], category)]
    matrix: dict[str, Counter] = {}
    ours: dict[str, Counter] = {}
    for row in rows:
        flag = their_label(row)
        matrix.setdefault(flag, Counter())[row["verdict"]] += 1
        ours.setdefault(flag, Counter())[row["category"] or "(no decision)"] += 1
    files = []
    for part in job["parts"]:
        if part["batch"] is None:
            continue
        for report in store.db.execute(
                "SELECT p.*, o.round_no FROM reports p JOIN rounds o USING(round_id) WHERE o.batch_id=? "
                "ORDER BY o.round_no DESC, p.id DESC LIMIT 1", (part["batch"]["batch_id"],)):
            data = json.loads(report["report_json"])
            reasons, hold = checks.held_reasons(data["checks"])
            files.append({"batch_id": part["batch"]["batch_id"], "name": part["file"], "reasons": reasons, "hold": hold,
                          "first": part["first"], "round": report["round_no"], "path": report["output_path"],
                          "delivered": data.get("delivered", bool(report["passed"])),
                          "checks_failed": [c["name"] for c in data["checks"] if c["status"] == "fail"],
                          "at": report["created_at"]})
    table = language.trust or {}
    figures = [{"group": "kind of decision", "name": name, "agreed": agreed, "cases": cases,
                "level": trust.level(agreed, cases)} for name, (agreed, cases) in table.get("decisions", {}).items()]
    figures += [{"group": "category SPOT chose", "name": name, "agreed": agreed, "cases": cases,
                 "level": trust.level(agreed, cases)} for name, (agreed, cases) in table.get("categories", {}).items()]
    return {
        "job_id": job_id, "name": job["name"], "processed": len(rows), "counts": counts(rows, support),
        "filter_version": version, "filter_category": category,
        "version_options": version_options, "category_options": category_options,
        **versions(all_rows, language.prompt_version),
        "by_their_flag": [{"their_flag": flag, "rows": sum(matrix[flag].values()), "verdicts": dict(matrix[flag]),
                           "spot_categories": dict(ours[flag])}
                          for flag in sorted(matrix, key=lambda f: -sum(matrix[f].values()))],
        "test": {"basis": table.get("basis", ""), "evidence": language.evidence, "figures": figures,
                 "tested": language.tested,
                 "prompt_version": (language.tested_with or {}).get("prompt_version", "")},
        "files": sorted(files, key=lambda f: f["first"]),
    }


def batch_detail(store: Store, settings: Settings, batch_id: str) -> dict:
    """A batch's rounds with every automatic check, and the files that belong to it."""
    from .evidence import CHECK_LABELS  # only here: it loads the PDF library
    batch = store.batch(batch_id)
    rounds = []
    artifacts = []
    seen: set[str] = set()

    def artifact(path: Path, purpose: str) -> None:
        if str(path) not in seen and path.is_file():
            seen.add(str(path))
            artifacts.append({"name": path.name, "path": str(path), "purpose": purpose,
                              "bytes": path.stat().st_size})

    for item in store.rounds(batch_id):
        report = store.db.execute("SELECT * FROM reports WHERE round_id=? ORDER BY id DESC LIMIT 1",
                                  (item["round_id"],)).fetchone()
        data = json.loads(report["report_json"]) if report else {}
        tally = store.task_counts(item["round_id"])
        rounds.append({"round": item["round_no"], "round_id": item["round_id"], "selector": item["selector"],
                       "status": item["status"], "fresh": bool(item["fresh"]), "done": tally["done"],
                       "failed": tally["failed"], "pending": tally["pending"], "created_at": item["created_at"],
                       "delivered": data.get("delivered"),
                       "checks": [{**c, "label": CHECK_LABELS.get(c["name"], c["name"].replace("_", " "))}
                                  for c in data.get("checks", [])],
                       "events": [{"at": e["at"], "kind": e["kind"], "detail": (e["detail"] or "")[:300]}
                                  for e in store.db.execute(
                                      "SELECT * FROM events WHERE ref=? ORDER BY id", (item["round_id"],))]})
        if report:
            target = Path(report["output_path"])
            delivered = data.get("delivered", bool(report["passed"]))
            artifact(target, f"Round {item['round_no']} result sheet"
                             + ("" if delivered else " (held: not to be sent on)"))
            language = batch["language"]
            artifact(export.evidence_path(target), f"Round {item['round_no']} delivery evidence (PDF)")
            artifact(export.internal_report_path(settings, language, target),
                     f"Round {item['round_no']} internal report (established 27-column layout)")
            artifact(export.details_path(settings, language, target),
                     f"Round {item['round_no']} SPOT details (verdict on their flag, evidence quote)")
            artifact(export.checks_path(settings, language, target), f"Round {item['round_no']} automatic checks")
            # reports written before the details folder existed keep their checks beside them
            artifact(target.with_suffix(".checks.json"), f"Round {item['round_no']} automatic checks")
        artifact(settings.box_dir / "held" / batch["language"] / f"STOPPED_EARLY__{item['round_id']}.json",
                 f"Round {item['round_no']} stopped early: reason")
    artifact(settings.data_dir / "inputs" / f"{batch_id}.xlsx", "Exact copy of the sheet as received")
    rounds.reverse()
    return {"batch_id": batch_id, "name": batch["source_name"], "language": batch["language"],
            "rows": batch["row_count"], "received_at": batch["created_at"], "file_sha256": batch["file_sha256"],
            "warnings": json.loads(batch["warnings_json"]), "rounds": rounds, "artifacts": artifacts}


def _launchctl(*args: str) -> str:
    try:
        return subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


RETIRED_PLISTS = ("com.spot.primary-service.plist", "com.jev.decision-service.plist", "com.jev.retrain.plist")
BACKUP_MAX_AGE_H = 48.0


def doctor(settings: Settings, model=None, worker_running: bool = False, launchctl=_launchctl,
           launch_agents_dir: Path | None = None) -> dict:
    """The health checks behind the app's "Run check" button."""
    model = model or OllamaModel(settings.model)
    results: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        results.append({"name": name, "ok": ok, "detail": detail})

    host = urlsplit(settings.model.url).hostname
    add("Model address is local only (loopback)", host in {"127.0.0.1", "localhost", "::1"},
        settings.model.url)
    german = load_language("de")
    tested = german.tested_with or {}
    try:
        digest = model.digest()
        add("Model server answers on this Mac", True, settings.model.url)
        add("Model is the tested one", digest == tested.get("digest"),
            f"{settings.model.name} {digest[:12]} (tested: {str(tested.get('digest', ''))[:12]})")
    except (ModelUnavailable, ModelOutputError) as exc:
        add("Model server answers on this Mac", False, str(exc))
    released = [r.get("prompt_version") for r in german.released or []]
    add("German judging prompt is tested or released by the owner",
        german.prompt_version == tested.get("prompt_version") or german.prompt_version in released,
        f"{german.prompt_version} (tested: {tested.get('prompt_version')}; released: {', '.join(released) or 'none'})")
    add("24/7 worker is running", worker_running, "com.spot.checker" if worker_running else "not running")
    pause = control.read_pause(settings)
    add("Not paused", pause is None, "running normally" if pause is None else f"{pause['by']}: {pause['reason']}")
    languages = control.paused_languages(settings)
    add("No language paused", not languages, "none" if not languages else "; ".join(
        f"{code} by {held['by']}: {held['reason']}" for code, held in languages.items()))
    disabled = launchctl("print-disabled", f"gui/{__import__('os').getuid()}")
    for label in ("com.jev.decision-service", "com.spot.primary-service"):
        off = f'"{label}" => disabled' in disabled
        add(f"Old model service {label} is off", off, "disabled" if off else "it would compete for memory")
    agents_dir = launch_agents_dir if launch_agents_dir is not None else (Path.home() / "Library" / "LaunchAgents")
    installed_retired = [name for name in RETIRED_PLISTS if (agents_dir / name).exists()]
    add("No retired launchd services installed", not installed_retired,
        "none installed" if not installed_retired else
        f"still installed (remove only with the owner's yes): {', '.join(installed_retired)}")
    bkp = sovereignty.latest_backup(settings)
    add("Recent database backup", bkp is not None and bkp["age_hours"] <= BACKUP_MAX_AGE_H,
        f"{bkp['name']} ({bkp['age_hours']} h old, {bkp['count']} kept)" if bkp is not None
        else "no backup yet (run `python -m checker backup`)")
    free_gb = shutil.disk_usage(settings.data_dir if settings.data_dir.exists() else Path("/")).free / 1e9
    add("Disk space", free_gb > 10, f"{free_gb:.0f} GB free")
    add("Backlog list is readable", sheets.backlog_rows(settings, sheets.waiting(settings, "backlog")) is not None,
        f"{len(sheets.waiting(settings, 'backlog'))} batches waiting")
    return {"ok": all(r["ok"] for r in results), "checks": results}
