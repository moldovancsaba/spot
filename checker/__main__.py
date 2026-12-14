"""Command line: python -m checker <add|run|round|status|watch|pause|resume|submit|split> ...

The app also uses snapshot, rows, row, report, batch and doctor, which print JSON."""

from __future__ import annotations

import argparse
import fcntl
import json
import logging
import logging.handlers
import os
import signal
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

from . import appdata, control, feedback, home, jobs, lessons, loop, order, packages, sheets, sources, sovereignty, training
from .config import ModelSettings, Settings
from .engine import SELECTORS, Engine, SystemFault
from .guard import MemoryGuard
from .intake import IntakeError
from .memwatch import MemoryWatch
from .model import ModelUnavailable, OllamaModel
from .prompt import UnknownLanguage, load_language
from .service import Service, add_file, write_heartbeat
from .snapshot import snapshot, worker_running
from .store import Store

_STOP = False


def _ask_to_stop(_signum, _frame) -> None:
    global _STOP
    _STOP = True
    logging.getLogger("checker").warning("stop requested; finishing the current row")


def setup_logging(settings: Settings) -> None:
    folder = settings.data_dir / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("checker")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    form = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    # size-limited so unattended running cannot fill the disk; post text is never logged
    to_file = logging.handlers.RotatingFileHandler(folder / "checker.log", maxBytes=10 * 1024 * 1024,
                                                   backupCount=5)
    to_file.setFormatter(form)
    logger.addHandler(to_file)
    console = logging.StreamHandler()
    console.setFormatter(form)
    console.setLevel(logging.INFO if sys.stderr.isatty() else logging.ERROR)
    logger.addHandler(console)


def single_worker_lock(settings: Settings):
    """One GPU, one worker: a second processing command is refused instead of competing for memory."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    handle = (settings.data_dir / "worker.lock").open("w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("Another checker process is already processing. Stop it first, or wait.")
    return handle


def _worker_state(settings: Settings) -> str:
    try:
        return str(json.loads((settings.data_dir / "heartbeat.json").read_text(encoding="utf-8"))["state"])
    except (OSError, ValueError, KeyError):
        return "unknown"


def build(settings: Settings):
    store = Store(settings.db_path)
    engine = Engine(store, OllamaModel(settings.model), settings, MemoryGuard(settings),
                    stop=lambda: _STOP or control.read_pause(settings) is not None,
                    heartbeat=lambda p: write_heartbeat(settings, p))
    service = Service(engine, store, settings, stop=lambda: _STOP, notify=control.notify)
    return store, engine, service


def print_status(store: Store, settings: Settings) -> None:
    beat = settings.data_dir / "heartbeat.json"
    if beat.exists():
        print("heartbeat:", beat.read_text())
    batches = store.batches()
    print(f"{len(batches)} batches")
    for batch in batches:
        print(f"- {batch['batch_id']}  {batch['source_name']}  rows {batch['row_count']}"
              f"  warnings {json.loads(batch['warnings_json'])}")
        for r in store.rounds(batch["batch_id"]):
            c = store.task_counts(r["round_id"])
            report = store.db.execute("SELECT passed, output_path FROM reports WHERE round_id=? "
                                      "ORDER BY id DESC LIMIT 1", (r["round_id"],)).fetchone()
            outcome = "" if report is None else (
                f"  checks {'passed' if report['passed'] else 'FAILED'} -> {report['output_path']}")
            print(f"    round {r['round_no']} [{r['selector']}] {r['status']}: done {c['done']},"
                  f" failed {c['failed']}, pending {c['pending']}{outcome}")


def _log_queue(store, args, round_id: str, what: str) -> None:
    round_row = store.round(round_id)
    kind = "test round" if round_row["priority"] else "round"
    language = store.batch(round_row["batch_id"])["language"]
    store.journal_add("queue", f"{what}: {kind} {round_id} planned ({sum(store.task_counts(round_id).values())} rows)",
                      by=args.by, language=language, version=round_row["prompt_version"],
                      details={"round": round_id, "test": bool(round_row["priority"]),
                               "candidate": bool(getattr(args, "candidate", False))})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m checker", description=__doc__)
    parser.add_argument("--data-dir", type=Path, help="database, logs and received copies")
    parser.add_argument("--box-dir", type=Path, help="folder holding in/ out/ held/ done/ failed/")
    parser.add_argument("--model", help="Ollama model name; changing it voids the measured results")
    parser.add_argument("--by", default="owner", help="who does this, for the training log (owner, claude, ...)")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="receive a sheet and plan its first round")
    add.add_argument("file", type=Path)
    add.add_argument("--language", required=True)
    add.add_argument("--test", action="store_true", help="training: a test round, run before normal work, never delivered")
    add.add_argument("--candidate", action="store_true", help="training: judge with the candidate version (a test round)")
    run = sub.add_parser("run", help="process unfinished rounds, then check and export them")
    run.add_argument("--limit", type=int, help="stop each round after this many rows")
    again = sub.add_parser("round", help="plan another round over selected rows")
    again.add_argument("batch")
    again.add_argument("--select", choices=SELECTORS, required=True)
    again.add_argument("--rows", help="comma-separated worksheet row numbers, with --select rows")
    again.add_argument("--fresh", action="store_true", help="ask the model again instead of reusing answers")
    again.add_argument("--test", action="store_true", help="training: a test round, run before normal work, never delivered")
    again.add_argument("--candidate", action="store_true", help="training: judge with the candidate version (a test round)")
    sub.add_parser("status", help="batches, rounds and outputs")
    watch = sub.add_parser("watch", help="run unattended on the in/ folders")
    watch.add_argument("--poll", type=float, default=15)
    hold = sub.add_parser("pause", help="pause after the row in progress; a reboot does not lift it")
    hold.add_argument("--reason", default="paused by the owner")
    hold.add_argument("--language", help="pause only this language's rounds; others go on")
    hold.add_argument("--job", help="pause only this job (id or exact name); other jobs go on")
    lift = sub.add_parser("resume", help="lift a pause")
    lift.add_argument("--language", help="resume only this language")
    lift.add_argument("--job", help="resume only this job")
    rank = sub.add_parser("priority", help="a job's priority: higher goes first, 0 is normal (logged)")
    rank.add_argument("job", help="job id or exact name")
    rank.add_argument("priority", type=int)
    rank.add_argument("--reason", default="")
    first = sub.add_parser("run-next", help="put a job before all others, after the round in work (logged)")
    first.add_argument("job", help="job id or exact name")
    first.add_argument("--reason", default="")
    turns = sub.add_parser("share", help="how many turns each language gets, e.g. de=2 hu=1 (logged)")
    turns.add_argument("shares", nargs="*", help="LANGUAGE=TURNS; none with --clear")
    turns.add_argument("--clear", action="store_true", help="strict turns again")
    send = sub.add_parser("submit", help="check a sheet and put it in the inbox for the worker")
    send.add_argument("file", type=Path)
    send.add_argument("--language", required=True)
    send.add_argument("--kind", choices=list(sources.SOURCE_KINDS), default="client")
    send.add_argument("--country", default="")
    send.add_argument("--sender", default="")
    send.add_argument("--purpose", default="")
    cut = sub.add_parser("split", help="cut a large sheet's rows into backlog batches")
    cut.add_argument("file", type=Path)
    cut.add_argument("--language", required=True)
    cut.add_argument("--size", type=int, default=500)
    cut.add_argument("--skip", type=int, default=0, help="rows of this group already processed")
    cut.add_argument("--rows", choices=sheets.SELECTIONS, default="with-category",
                     help="rows with the other system's category (default) or rows where it is empty")
    cut.add_argument("--name", help="start of the batch file names")
    cut.add_argument("--kind", choices=list(sources.SOURCE_KINDS), default="client")
    cut.add_argument("--country", default="")
    cut.add_argument("--sender", default="")
    cut.add_argument("--purpose", default="")
    insp = sub.add_parser("inspect", help="preview a sheet before intake: columns, counts, language guess, ETA (no post text)")
    insp.add_argument("file", type=Path)
    insp.add_argument("--split-size", type=int, default=sources.DEFAULT_SPLIT_SIZE)
    insp.add_argument("--json", action="store_true")
    ing = sub.add_parser("ingest", help="add a source with metadata; splits sheets over 500 rows automatically into one job")
    ing.add_argument("file", type=Path)
    ing.add_argument("--language", required=True)
    ing.add_argument("--kind", choices=list(sources.SOURCE_KINDS), default="client")
    ing.add_argument("--country", default="")
    ing.add_argument("--sender", default="")
    ing.add_argument("--purpose", default="")
    ing.add_argument("--size", type=int, default=sources.DEFAULT_SPLIT_SIZE)
    ing.add_argument("--json", action="store_true")
    srcs = sub.add_parser("sources", help="list recorded source files with provenance and links to jobs")
    srcs.add_argument("--language")
    srcs.add_argument("--kind", choices=list(sources.SOURCE_KINDS))
    srcs.add_argument("--backfill", action="store_true", help="backfill historical jobs into the sources register")
    srcs.add_argument("--json", action="store_true")
    langs = sub.add_parser("languages", help="every language pack: live version, candidate, history, tested/released, noise")
    langs.add_argument("--json", action="store_true")
    bkp = sub.add_parser("backup", help="save a consistent online backup of the SQLite database (keeps latest 14)")
    bkp.add_argument("--keep", type=int, default=sovereignty.DEFAULT_KEEP)
    bkp.add_argument("--json", action="store_true")
    expk = sub.add_parser("export-knowledge", help="export packs, prompts, notes, references, journal, lessons and model register as one zip (no post text)")
    expk.add_argument("--out-dir", type=Path, help="optional output folder (default data_dir/knowledge_exports)")
    expk.add_argument("--json", action="store_true")
    shape = sub.add_parser("formats", help="make the sender's formatting for each group of a job cut earlier")
    shape.add_argument("file", type=Path, help="the original sheet the job was cut from")
    shape.add_argument("--language", required=True)
    sub.add_parser("snapshot", help="everything the app shows, as JSON")
    page = sub.add_parser("rows", help="app: a page of a job's checked rows (includes post text)")
    page.add_argument("job")
    page.add_argument("--view", choices=sorted(appdata.VIEWS), default="all")
    page.add_argument("--their", default="")
    page.add_argument("--support", default="")
    page.add_argument("--version", default="")
    page.add_argument("--category", default="")
    page.add_argument("--search", default="")
    page.add_argument("--offset", type=int, default=0)
    page.add_argument("--limit", type=int, default=100)
    one = sub.add_parser("row", help="app: one row with its post and every answer")
    one.add_argument("batch")
    one.add_argument("number", type=int)
    rep = sub.add_parser("report", help="app: a job's totals, flag table, test figures and files")
    rep.add_argument("job")
    rep.add_argument("--version", default="")
    rep.add_argument("--category", default="")
    pkg = sub.add_parser("package", help="build a verified client package (delivery or experts-check)")
    pkg.add_argument("job", help="job id or exact name")
    pkg.add_argument("--rows", default="all", help="row range, e.g. '1-500' or 'all'")
    pkg.add_argument("--kind", choices=list(packages.KINDS), default="delivery")
    pkg.add_argument("--name", help="short package label for folder and file names")
    pkg.add_argument("--recipient", default="")
    pkg.add_argument("--note", default="")
    pkg.add_argument("--out-dir", type=Path, help="optional output root (default box/client)")
    pkg.add_argument("--json", action="store_true")
    deliv = sub.add_parser("deliveries", help="list registered client packages (and optionally backfill)")
    deliv.add_argument("--job")
    deliv.add_argument("--language")
    deliv.add_argument("--backfill", action="store_true", help="register existing folders in box/client/")
    deliv.add_argument("--json", action="store_true")
    sent_cmd = sub.add_parser("sent", help="mark a client package as sent by the owner (logged)")
    sent_cmd.add_argument("package")
    sent_cmd.add_argument("--recipient", default="")
    sent_cmd.add_argument("--note", default="")
    sent_cmd.add_argument("--json", action="store_true")
    sub.add_parser("batch", help="app: a batch's rounds, checks and files").add_argument("batch")
    sub.add_parser("doctor", help="health checks")
    log_list = sub.add_parser("journal", help="the training log: everything done with the system, newest first")
    log_list.add_argument("--kind")
    log_list.add_argument("--language")
    log_list.add_argument("--version")
    log_list.add_argument("--by-actor", dest="by_actor", help="filter by who acted (owner, claude, antigravity, system)")
    log_list.add_argument("--search", help="substring search in summary")
    log_list.add_argument("--limit", type=int, default=50)
    log_list.add_argument("--with-facets", action="store_true", help="include distinct filter values (with --json)")
    log_list.add_argument("--json", action="store_true")
    log_add = sub.add_parser("note", help="add to the training log (a decision, pass marks set before a test, ...)")
    log_add.add_argument("--kind", required=True, help="e.g. decision, pass_marks, method, release, note")
    log_add.add_argument("--summary", required=True)
    log_add.add_argument("--language")
    log_add.add_argument("--version")
    log_add.add_argument("--details", help="JSON object, or @file with one")
    ref = sub.add_parser("reference", help="store a reference set: someone's own judgement of posts")
    ref.add_argument("name")
    ref.add_argument("file", type=Path, help="JSON list of {item_id, part, category, unsure, also, note}")
    ref.add_argument("--language", required=True)
    grade = sub.add_parser("score", help="training: score a round against a reference set (logged)")
    grade.add_argument("round")
    grade.add_argument("--reference", required=True)
    lift_up = sub.add_parser("promote", help="training: make the candidate version the live one (logged)")
    lift_up.add_argument("language")
    lift_up.add_argument("--reason", required=True)
    lift_up.add_argument("--rejudge-done", action="store_true",
                         help="also judge the finished groups of the language's jobs again, in file order")
    lift_up.add_argument("--override", action="store_true",
                         help="owner override: promote without a passing structured decision")
    lift_up.add_argument("--json", action="store_true")
    roll = sub.add_parser("rollback", help="training: restore a previous live version from history (logged)")
    roll.add_argument("language")
    roll.add_argument("--reason", required=True)
    roll.add_argument("--to", dest="to_version", help="specific version or label from history (default previous)")
    roll.add_argument("--rejudge-done", action="store_true",
                      help="also judge the finished groups of the language's jobs again, in file order")
    roll.add_argument("--json", action="store_true")
    rel = sub.add_parser("release", help="owner: release a language's live version for delivery (logged)")
    rel.add_argument("language_pos", nargs="?", help="language code (e.g. hu, de)")
    rel.add_argument("--language", dest="language_opt", help="language code (e.g. hu, de)")
    rel.add_argument("--basis", required=True, help="written owner basis/evidence for releasing this version")
    rel.add_argument("--json", action="store_true")
    noise_cmd = sub.add_parser("noise", help="training: record run-to-run noise for a language (logged)")
    noise_cmd.add_argument("language")
    noise_cmd.add_argument("changed", type=int, help="number of posts that changed between repeat runs")
    noise_cmd.add_argument("total", type=int, help="total posts checked")
    noise_cmd.add_argument("--note", default="")
    noise_cmd.add_argument("--json", action="store_true")
    marks_cmd = sub.add_parser("marks", help="training: log structured pass marks before results")
    marks_cmd.add_argument("--language", required=True)
    marks_cmd.add_argument("--candidate", required=True, help="candidate prompt version (or 'candidate' for active)")
    marks_cmd.add_argument("--reference", required=True)
    marks_cmd.add_argument("--baseline", action="append", default=[], help="baseline round id (repeatable)")
    marks_cmd.add_argument("--rules", required=True, help="JSON list of rules, or @file")
    marks_cmd.add_argument("--note", default="")
    marks_cmd.add_argument("--json", action="store_true")
    decide_cmd = sub.add_parser("decide", help="training: compute pass/fail per mark from scores (logged)")
    decide_cmd.add_argument("--marks", type=int, help="pass_marks journal id (default latest structured)")
    decide_cmd.add_argument("--candidate-round", action="append", default=[], help="candidate round id (repeatable)")
    decide_cmd.add_argument("--baseline-round", action="append", default=None, help="baseline round id (repeatable)")
    decide_cmd.add_argument("--reference", help="reference set name")
    decide_cmd.add_argument("--rules", help="JSON list of rules, or @file (for ad-hoc or dry-run evaluation)")
    decide_cmd.add_argument("--dry-run", action="store_true", help="compute without writing to the training log")
    decide_cmd.add_argument("--allow-seen", action="store_true", help="evaluate even if held-out was looked at")
    decide_cmd.add_argument("--json", action="store_true")
    cand_cmd = sub.add_parser("candidate", help="training: create, inspect, edit or drop a candidate version")
    cand_sub = cand_cmd.add_subparsers(dest="candidate_command", required=True)
    cand_show = cand_sub.add_parser("show", help="show live, candidate, diff, marks, test plan, decision, history")
    cand_show.add_argument("language")
    cand_show.add_argument("--settle", action="store_true", help="auto-score/decide any finished test plans first")
    cand_show.add_argument("--json", action="store_true")
    cand_new = cand_sub.add_parser("new", help="branch a new candidate with its own versioned note files")
    cand_new.add_argument("language")
    cand_new.add_argument("--from", dest="from_version", help="source version or label (default live)")
    cand_new.add_argument("--label", help="notes label (default next unused, e.g. hu11)")
    cand_new.add_argument("--replace", action="store_true", help="replace an existing idle candidate")
    cand_new.add_argument("--json", action="store_true")
    cand_edit = cand_sub.add_parser("edit", help="save edited text into one of the candidate's own note files")
    cand_edit.add_argument("language")
    cand_edit.add_argument("--file", required=True, help="relative note path (e.g. languages/hu.language.hu11.txt)")
    cand_edit.add_argument("--content-file", type=Path, help="file holding the new note text (else read stdin)")
    cand_edit.add_argument("--json", action="store_true")
    cand_drop = cand_sub.add_parser("drop", help="remove the active candidate from the pack (files kept on disk)")
    cand_drop.add_argument("language")
    cand_drop.add_argument("--reason", required=True)
    cand_drop.add_argument("--json", action="store_true")
    cand_draft = cand_sub.add_parser("draft", help="ask the local model for candidate note-line suggestions (never auto-applied)")
    cand_draft.add_argument("language")
    cand_draft.add_argument("--reference", required=True)
    cand_draft.add_argument("--version", default="live", help="version whose practice errors to analyze (default live)")
    cand_draft.add_argument("--file", dest="target_file", help="optional target note file")
    cand_draft.add_argument("--max-errors", type=int, default=12)
    cand_draft.add_argument("--json", action="store_true")
    les_cmd = sub.add_parser("lessons", help="training: lessons learned (note-line diffs vs errors fixed/regressed)")
    les_cmd.add_argument("--language")
    les_cmd.add_argument("--record", action="store_true", help="record a new lesson comparing --from and --to on practice errors")
    les_cmd.add_argument("--reference")
    les_cmd.add_argument("--from", dest="from_version")
    les_cmd.add_argument("--to", dest="to_version")
    les_cmd.add_argument("--limit", type=int, default=50)
    les_cmd.add_argument("--json", action="store_true")
    test_cmd = sub.add_parser("test", help="training: one-click test of candidate against a reference set")
    test_cmd.add_argument("language")
    test_cmd.add_argument("--reference", required=True)
    test_cmd.add_argument("--part", choices=list(loop.PARTS), default="all")
    test_cmd.add_argument("--max-practice", type=int, default=0,
                          help="optional cap on practice posts (0 = all); held-out posts are always kept whole")
    test_cmd.add_argument("--rules", help="optional custom JSON rules, or @file (default noise-aware rules)")
    test_cmd.add_argument("--no-baseline", action="store_true", help="do not queue a fresh live baseline round")
    test_cmd.add_argument("--json", action="store_true")
    back = sub.add_parser("feedback", help="training: expert answers in (logged)")
    back_sub = back.add_subparsers(dest="feedback_command", required=True)
    take = back_sub.add_parser("import", help="store a returned experts' sheet as a reference set, checked "
                                              "against the job; never changed; logged")
    take.add_argument("file", type=Path)
    take.add_argument("--job", required=True, help="the job the posts belong to; every ID must be one of its rows")
    take.add_argument("--name", help="reference set name (default experts-LANGUAGE-DATE)")
    take.add_argument("--judged-by", default=feedback.JUDGED_BY, help="who judged the posts (default client-experts)")
    take.add_argument("--held-out-share", type=float, default=feedback.HELD_OUT_SHARE,
                      help="share of each category kept out of training to decide a candidate (default 0.2)")
    take.add_argument("--check", action="store_true", help="read and check only; store nothing")
    take.add_argument("--json", action="store_true")
    wrong = sub.add_parser("errors", help="training: where a version and a reference set differ")
    wrong.add_argument("version", nargs="?", help="version, short name (p8-hu6) or 'live' (default)")
    wrong.add_argument("--reference", required=True)
    wrong.add_argument("--part", choices=["practice", "held_out", "all"], default="practice",
                       help="held_out or all opens the held-out part: logged, and it is practice from then on")
    wrong.add_argument("--json", action="store_true", help="for the app: includes the posts")
    ahead = sub.add_parser("queue", help="the order the worker takes the open rounds in, with rows left and times")
    ahead.add_argument("--limit", type=int, default=10)
    ahead.add_argument("--json", action="store_true")
    asks = sub.add_parser("needs", help="what only the owner can do now, each with one action")
    asks.add_argument("--json", action="store_true")
    sets = sub.add_parser("references", help="the reference sets, their parts and whether the held-out part was seen")
    sets.add_argument("--json", action="store_true")
    sort = sub.add_parser("kind", help="say what a job is for: client work, training or a sample (logged)")
    sort.add_argument("job")
    sort.add_argument("kind", choices=jobs.KIND_NAMES)
    sort.add_argument("--reason", required=True)
    args = parser.parse_args(argv)

    settings = Settings()
    if args.data_dir:
        settings = replace(settings, data_dir=args.data_dir.resolve())
    if args.box_dir:
        settings = replace(settings, box_dir=args.box_dir.resolve())
    if args.model:
        settings = replace(settings, model=ModelSettings(name=args.model))
    os.umask(0o077)  # sheets and results are client data
    setup_logging(settings)
    signal.signal(signal.SIGTERM, _ask_to_stop)
    signal.signal(signal.SIGINT, _ask_to_stop)
    store, engine, service = build(settings)
    try:
        if args.command == "status":
            pause = control.read_pause(settings)
            if pause:
                print(f"PAUSED by {pause['by']}: {pause['reason']}")
            for code, held in control.paused_languages(settings).items():
                print(f"LANGUAGE PAUSED {code} by {held['by']}: {held['reason']}")
            print_status(store, settings)
            return 0
        if args.command == "snapshot":
            print(json.dumps(snapshot(store, settings), ensure_ascii=False))
            return 0
        if args.command in ("rows", "row", "report", "batch", "doctor"):
            if args.command == "rows":
                data = appdata.rows_page(store, settings, args.job, args.view, args.their, args.support,
                                         args.search, args.offset, max(1, min(args.limit, 500)),
                                         version=args.version, category=args.category)
            elif args.command == "row":
                data = appdata.row_detail(store, settings, args.batch, args.number)
            elif args.command == "report":
                data = appdata.job_report(store, settings, args.job, version=args.version, category=args.category)
            elif args.command == "batch":
                data = appdata.batch_detail(store, settings, args.batch)
            else:
                data = appdata.doctor(settings, worker_running=worker_running(settings))
            print(json.dumps(data, ensure_ascii=False))
            return 0
        if args.command == "package":
            done = packages.build_package(
                store, settings, args.job, rows_spec=args.rows, kind=args.kind, name=args.name,
                recipient=args.recipient, note=args.note, out_dir=args.out_dir, by=args.by)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"package '{done['package_id']}' ({done['kind']}) built: {done['row_count']} rows -> {done['folder']}")
            for f in done["files"]:
                print(f"  {f['role']:<14} {f['name']}  sha256:{f['sha256'][:12]}")
            return 0
        if args.command == "deliveries":
            if args.backfill:
                packages.backfill_deliveries(store, settings, by=args.by)
            items = packages.list_deliveries(store, job_id=args.job, language=args.language)
            if args.json:
                print(json.dumps({"deliveries": items}, ensure_ascii=False))
                return 0
            if not items:
                print("no deliveries registered yet")
                return 0
            for d in items:
                status = (f"sent {time.strftime('%Y-%m-%d', time.localtime(d['sent_at']))}"
                          if d["sent_at"] else "NOT SENT")
                tag = " [backfilled]" if d["backfilled"] else ""
                print(f"{d['package_id']:<34} {d['language']} {d['kind']:<13} {d['row_count']:>5} rows  {status}{tag}")
            return 0
        if args.command == "sent":
            done = packages.mark_sent(store, args.package, recipient=args.recipient, note=args.note, by=args.by)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"marked sent: {done['package_id']}")
            return 0
        if args.command in ("pause", "resume") and args.job:
            if args.language:
                raise ValueError("give --job or --language, not both")
            if args.command == "pause":
                held = order.pause_job(store, settings, args.job, by=args.by, reason=args.reason)
                print(f"paused {args.job}: {held['reason']}")
            else:
                print(f"resumed {args.job}" if order.resume_job(store, settings, args.job, by=args.by)
                      else f"{args.job} was not paused")
            return 0
        if args.command == "priority":
            order.set_priority(store, settings, args.job, args.priority, by=args.by, reason=args.reason)
            print(f"{args.job}: priority {args.priority}")
            return 0
        if args.command == "run-next":
            print(f"{args.job}: priority {order.run_next(store, settings, args.job, by=args.by, reason=args.reason)}"
                  " (after the round in work)")
            return 0
        if args.command == "share":
            if args.clear == bool(args.shares):
                raise ValueError("give LANGUAGE=TURNS pairs, or --clear for strict turns")
            share = {}
            for pair in args.shares:
                code, _, turns = pair.partition("=")
                if not turns.isdigit():
                    raise ValueError(f"{pair!r}: write it as LANGUAGE=TURNS, for example de=2")
                share[code] = int(turns)
            order.set_share(store, settings, share, by=args.by)
            print("language share: " + (", ".join(f"{c} {t}" for c, t in sorted(share.items())) or "strict turns"))
            return 0
        if args.command == "pause" and args.language:
            load_language(args.language)
            held = control.pause_language(settings, args.language, args.reason)
            store.event("language_paused", args.language, held["reason"])
            store.journal_add("pause", f"{args.language} paused: {held['reason']}", by=args.by, language=args.language)
            print(f"paused {args.language}: {held['reason']}")
            return 0
        if args.command == "resume" and args.language:
            lifted = control.resume_language(settings, args.language)
            store.event("language_resumed", args.language)
            if lifted:
                store.journal_add("resume", f"{args.language} resumed", by=args.by, language=args.language)
            print(f"resumed {args.language}" if lifted else f"{args.language} was not paused")
            return 0
        if args.command == "pause":
            held = control.pause(settings, args.reason)
            store.event("paused", None, held["reason"])
            store.journal_add("pause", f"everything paused: {held['reason']}", by=args.by)
            print(f"paused: {held['reason']}")
            return 0
        if args.command == "resume":
            lifted = control.resume(settings, store)
            store.journal_add("resume", "everything resumed" if lifted else "count of bad batches restarted",
                              by=args.by)
            print("resumed" if lifted else "it was not paused")
            return 0
        if args.command == "inspect":
            from .snapshot import _seconds_per_row
            info = sources.inspect_file(args.file.resolve(), seconds_per_row=_seconds_per_row(store),
                                        split_size=args.split_size)
            if args.json:
                print(json.dumps(info, ensure_ascii=False))
                return 0
            print(f"{info['file_name']} ({info['rows']:,} rows, {info['unique_texts']:,} unique, "
                  f"{info['duplicates']:,} duplicates)")
            print(f"  columns: {info['columns']}")
            print(f"  {info['flag_summary']}")
            g = info["language_guess"]
            print(f"  language guess: {g['name']} ({g['code'] or '?'}; {g['confidence']} confidence)")
            print(f"  split: {'yes, ' + str(info['groups']) + ' groups of ' + str(info['split_size']) if info['will_split'] else 'no (1 batch)'}; "
                  f"estimated ~{info['estimated_seconds'] / 3600:.1f} h at {info['seconds_per_row']:.1f} s/row")
            return 0
        if args.command == "ingest":
            done = sources.ingest_source(
                store, settings, args.file.resolve(), language=args.language, kind=args.kind,
                country=args.country, sender=args.sender, purpose=args.purpose, size=args.size, by=args.by)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"received {done['source']['file_name']} ({done['mode']}, {done['groups']} group(s), job {done['job_id']})")
            return 0
        if args.command == "sources":
            if args.backfill:
                sources.backfill_sources(store, settings, by=args.by)
            items = sources.list_sources(store, language=args.language, kind=args.kind)
            if args.json:
                print(json.dumps({"sources": items}, ensure_ascii=False))
                return 0
            if not items:
                print("no sources recorded yet")
                return 0
            for s in items:
                when = time.strftime("%Y-%m-%d %H:%M", time.localtime(s["received_at"]))
                print(f"{when}  {s['language']} {s['kind']:<9} {s['row_count']:>6} rows  {s['file_name']}"
                      + (f"  [{s['job_id']}]" if s["job_id"] else "")
                      + (f"  sender={s['sender']}" if s["sender"] else ""))
            return 0
        if args.command == "languages":
            data = sources.languages_overview(store, settings)
            if args.json:
                print(json.dumps(data, ensure_ascii=False))
                return 0
            for p in data["languages"]:
                rel = f"released ({p['release_basis']})" if p["released"] else "not released"
                paus = " [PAUSED]" if p["paused"] else ""
                print(f"{p['name']} ({p['code']}): live {p['live_version']} · {rel}{paus}")
                if p["candidate"]:
                    print(f"  candidate: {p['candidate']['version']} ({p['candidate']['notes_label']})")
                for h in p["history"]:
                    print(f"  history: {h['version']} until {h['until']} ({h['by']}): {h['reason']}")
            return 0
        if args.command == "backup":
            done = sovereignty.backup_database(store, settings, keep=args.keep, by=args.by)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"backup saved: {done['path']} ({done['bytes'] / (1024 * 1024):.1f} MB, kept {done['kept']})")
            return 0
        if args.command == "export-knowledge":
            done = sovereignty.export_knowledge(store, settings, out_dir=args.out_dir, by=args.by)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"knowledge exported: {done['path']} (sha256:{done['sha256'][:12]}, "
                  f"{done['counts']['files']} files, {done['counts']['reference_labels']} reference labels)")
            return 0
        if args.command == "submit":
            path = args.file.resolve()
            preview = sources.inspect_file(path)
            target = sheets.submit(settings, path, args.language)
            sources.record_source(
                store, file_name=path.name, file_sha256=preview["file_sha256"],
                job_id=f"{args.language}-{time.strftime('%Y%m%d')}-{preview['file_sha256'][:10]}",
                kind=args.kind, language=args.language, country=args.country, sender=args.sender,
                purpose=args.purpose, row_count=preview["rows"], with_category=preview["with_category"],
                without_category=preview["without_category"], batches_created=1, by=args.by)
            print(f"received: {target}")
            return 0
        if args.command == "split":
            path = args.file.resolve()
            preview = sources.inspect_file(path, split_size=args.size)
            made = sheets.split(settings, path, args.language, args.size, args.skip, args.name, args.rows)
            sources.record_source(
                store, file_name=path.name, file_sha256=preview["file_sha256"],
                job_id=f"{args.language}-{preview['file_sha256'][:10]}",
                kind=args.kind, language=args.language, country=args.country, sender=args.sender,
                purpose=args.purpose, row_count=preview["rows"], with_category=preview["with_category"],
                without_category=preview["without_category"], batches_created=len(made), by=args.by)
            print(f"{len(made)} batches queued in {made[0].parent}")
            store.journal_add("queue", f"{args.file.name} cut into {len(made)} groups of up to {args.size} "
                              f"({args.rows}) in the {args.language} backlog", by=args.by, language=args.language,
                              details={"file": args.file.name, "groups": [p.name for p in made]})
            print(f"first {made[0].name}, last {made[-1].name}")
            return 0
        if args.command == "formats":
            made = sheets.format_existing_job(settings, args.file.resolve(), args.language)
            print(f"{len(made)} format files written to {settings.data_dir / 'formats'}")
            return 0
        if args.command == "add":
            path = args.file.resolve()
            batch_id, new = add_file(store, settings, path, args.language)
            if new:
                batch_row = store.batch(batch_id)
                with_cat = store.db.execute("SELECT COUNT(*) FROM rows WHERE batch_id=? AND flag_status<>'blank'",
                                            (batch_id,)).fetchone()[0]
                sources.record_source(
                    store, file_name=path.name, file_sha256=batch_row["file_sha256"], job_id=batch_id,
                    kind="training" if (args.test or args.candidate) else "client", language=args.language,
                    row_count=batch_row["row_count"], with_category=with_cat,
                    without_category=batch_row["row_count"] - with_cat, batches_created=1, by=args.by)
            if not store.rounds(batch_id):
                planned = engine.plan_round(batch_id, candidate=args.candidate, test=args.test)
                _log_queue(store, args, planned, f"{args.file.name} received as batch {batch_id}")
                print(f"batch {batch_id}: planned {planned}")
            else:
                print(f"batch {batch_id}: already received" if not new else f"batch {batch_id}")
            return 0
        if args.command == "round":
            numbers = [int(x) for x in args.rows.split(",")] if args.rows else None
            planned = engine.plan_round(args.batch, args.select, numbers, args.fresh, candidate=args.candidate,
                                        test=args.test)
            _log_queue(store, args, planned, f"new round over {args.select} rows of {args.batch}")
            print("planned", planned)
            return 0
        if args.command == "journal":
            entries = [dict(e) for e in store.journal(
                args.kind, args.language, args.limit,
                version=args.version, by=args.by_actor, search=args.search)]
            if args.json:
                if args.with_facets:
                    print(json.dumps({"entries": entries, "facets": store.journal_facets()}, ensure_ascii=False))
                else:
                    print(json.dumps(entries, ensure_ascii=False))
                return 0
            for e in entries:
                when = time.strftime("%Y-%m-%d %H:%M", time.localtime(e["at"]))
                print(f"{when}  {e['kind']:<14} {e['by']:<11} {e['language'] or '':<3} {e['summary']}")
            return 0
        if args.command == "note":
            raw = args.details or "{}"
            details = json.loads(Path(raw[1:]).read_text(encoding="utf-8") if raw.startswith("@") else raw)
            print("logged", store.journal_add(args.kind, args.summary, by=args.by, language=args.language,
                                              version=args.version, details=details))
            return 0
        if args.command == "reference":
            load_language(args.language)
            labels = json.loads(args.file.read_text(encoding="utf-8"))
            count = store.reference_add(args.name, args.language, labels, args.by)
            parts = sorted({x["part"] for x in labels})
            store.journal_add("reference", f"reference set '{args.name}' stored: {count} posts judged by {args.by} "
                              f"({', '.join(parts)})", by=args.by, language=args.language,
                              details={"name": args.name, "file": str(args.file), "posts": count, "parts": parts})
            print(f"stored {count} labels as '{args.name}'")
            return 0
        if args.command == "score":
            figures = training.score(store, args.round, args.reference, args.by)
            for part, f in figures.items():
                print(f"{part}: agree {f['agree']}/{f['sure']} | false alarms {len(f['false_alarms'])} | misses "
                      f"{len(f['misses'])} | wrong category {len(f['wrong_category'])}/{f['both_antisemitic']} | "
                      f"{f['mean_seconds']} s")
            return 0
        if args.command == "feedback":
            result = feedback.import_answers(store, settings, args.file, args.job, by=args.by, name=args.name,
                                             judged_by=args.judged_by, held_out_share=args.held_out_share,
                                             check=args.check)
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
                return 0
            print(f"{'stored' if result['stored'] else 'checked, not stored'}: '{result['name']}' from worksheet "
                  f"'{result['worksheet']}', {result['posts']} posts judged by {result['judged_by']} "
                  f"(practice {result['parts']['practice']}, held out {result['parts']['held_out']}); "
                  f"{result['left_blank']} left blank, {result['cannot_decide']} cannot decide; "
                  f"{result['already_practice']} were practice in earlier sets and stay practice")
            print("categories: " + ", ".join(f"{k} {v}" for k, v in result["categories"].items()))
            if result["stored"]:
                print(f"copy kept at {result['copy']} (journal {result['journal']})")
            return 0
        if args.command == "errors":
            result = feedback.errors(store, settings, args.reference, args.version, args.part, by=args.by,
                                     with_text=args.json)
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
                return 0
            c = result["counts"]
            print(f"{result['version']} against '{result['reference']}' ({result['part']}): agrees on {c['agree']} "
                  f"of {c['sure']} sure posts (antisemitic or not); false alarms {c['false_alarm']}, misses {c['miss']}, wrong category "
                  f"{c['wrong_category']} of {c['wrong_category'] + c['same_category']}; reference cannot decide {c['reference_unsure']}, not answered "
                  f"{c['not_answered']}")
            if result["held_out_seen"]:
                print(f"held-out part looked at: {result['held_out_seen']['how']}; it is practice now")
            for e in result["errors"]:  # no post text here: open the row in the app
                print(f"  {e['kind']:<14} ID {e['item_id']:<8} {e['part']:<8} SPOT {e['spot']['category']} | "
                      f"reference {e['reference']['category']}")
            return 0
        if args.command in ("queue", "needs"):
            snap = snapshot(store, settings)
            if args.command == "needs":
                if args.json:
                    print(json.dumps(snap["needs"], ensure_ascii=False))
                    return 0
                for item in snap["needs"] or [{"level": "", "title": "Nothing needs the owner now.", "detail": "",
                                               "action": {"label": ""}}]:
                    command = " ".join(item["action"].get("command") or [])
                    print(f"[{item['level']}] {item['title']}" if item["level"] else item["title"])
                    if item["detail"]:
                        print(f"    {item['detail']}")
                    if item["action"]["label"]:
                        print(f"    -> {item['action']['label']}" + (f" (`{command}`)" if command else ""))
                return 0
            plan = home.next_rounds(store, settings, snap["seconds_per_row"], snap["jobs"], limit=args.limit,
                                    now_round=(snap["current"] or {}).get("round_id"))
            if args.json:
                print(json.dumps(plan, ensure_ascii=False))
                return 0
            if plan["paused"]:
                print("All judging is paused; this is the order once it resumes.")
            for r in plan["rounds"]:
                when = (f"done in ~{r['done_in_s'] / 3600:.1f} h" if r["done_in_s"] is not None else "time unknown")
                print(f"{'now ' if r['now'] else '    '}{r['name']} round {r['round']} ({r['language']}"
                      f"{', test' if r['test'] else ''}): {r['rows_left']} rows left, {when}")
            for w in plan["waiting"]:
                print(f"paused: {w['name']}, {w['rounds']} rounds with {w['rows']} rows wait")
            if plan["order_error"]:
                print(f"every job waits: {plan['order_error']}")
            if plan["share"]:
                print("language share: " + ", ".join(f"{c} {t}" for c, t in sorted(plan["share"].items())))
            print("jobs in this order:")
            for j in plan["jobs"]:
                state = ("paused" if j["paused"] else "language paused" if j["language_paused"] else
                         f"done in ~{j['done_in_s'] / 3600:.1f} h" if j["done_in_s"] is not None else "time unknown")
                print(f"    {j['name']} ({j['language']}, {j['kind']}"
                      f"{', priority ' + str(j['priority']) if j['priority'] else ''}): {j['rounds']} rounds, "
                      f"{j['rows_left']} rows left, {state}  [{j['job']}]")
            return 0
        if args.command == "references":
            result = feedback.reference_sets(store)
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
                return 0
            for s in result["sets"]:
                seen = f"; held out seen ({s['held_out_seen']['how']})" if s["held_out_seen"] else ""
                print(f"{s['name']} {s['language']} by {s['judged_by']}: {s['posts']} posts, practice "
                      f"{s['parts']['practice']}, held out {s['parts']['held_out']}{seen}")
            return 0
        if args.command == "kind":
            job = next((j for j in jobs.grouped(store, settings) if j["id"] == args.job), None)
            if job is None:
                raise KeyError(f"No job '{args.job}'")
            jobs.set_kind(settings, args.job, args.kind)
            store.journal_add("job_kind", f"{job['name']} is {args.kind} work: {args.reason}", by=args.by,
                              language=job["language"], details={"job": args.job, "kind": args.kind})
            print(f"{job['name']}: {args.kind}")
            return 0
        if args.command == "promote":
            done = training.promote(store, engine, args.language, args.reason, args.by,
                                    rejudge_done=args.rejudge_done, override=args.override)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"{done['to']} replaces {done['from']}: {len(done['retired'])} rounds retired, "
                  f"{len(done['planned'])} planned again, {len(done['rejudged'])} finished groups to judge again")
            return 0
        if args.command == "rollback":
            done = training.rollback(store, engine, args.language, args.reason, args.by,
                                     to_version=args.to_version, rejudge_done=args.rejudge_done)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"rolled back {done['from']} -> {done['to']}: {len(done['retired'])} rounds retired, "
                  f"{len(done['planned'])} planned again, {len(done['rejudged'])} finished groups to judge again")
            return 0
        if args.command == "release":
            code = args.language_opt or args.language_pos
            if not code:
                raise ValueError("Provide a language code (positional or --language CODE)")
            done = training.release(store, engine, code, args.basis, args.by)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"released {done['name']} ({done['language']}) {done['version']} "
                  f"(num_ctx={done['record']['options']['num_ctx']}, journal {done['journal']})")
            return 0
        if args.command == "noise":
            done = loop.set_noise(store, args.language, args.changed, args.total, by=args.by, note=args.note)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"{args.language} noise: {done['changed']}/{done['total']} ({done['rate'] * 100:.1f}%) "
                  f"(journal {done['journal']})")
            return 0
        if args.command == "marks":
            raw = args.rules
            rules = json.loads(Path(raw[1:]).read_text(encoding="utf-8") if raw.startswith("@") else raw)
            cand_ver = (load_language(args.language, candidate=True).prompt_version
                        if args.candidate == "candidate" else args.candidate)
            done = loop.log_marks(store, language=args.language, candidate_version=cand_ver,
                                  reference=args.reference, rules=rules, by=args.by,
                                  baseline_rounds=args.baseline, note=args.note)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"marks logged (journal {done['journal']}): {len(done['rules'])} rules for {cand_ver}")
            return 0
        if args.command == "decide":
            rules = None
            if args.rules:
                raw = args.rules
                rules = json.loads(Path(raw[1:]).read_text(encoding="utf-8") if raw.startswith("@") else raw)
            done = loop.decide(store, marks_journal=args.marks, candidate_rounds=args.candidate_round,
                               baseline_rounds=args.baseline_round, reference=args.reference, rules=rules,
                               by=args.by, dry_run=args.dry_run, allow_seen=args.allow_seen)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(done["summary"])
            for r in done["results"]:
                print(f"  [{'PASS' if r['passed'] else 'FAIL'}] {r['id']}. {r['label']}: {r['detail']}")
            return 0
        if args.command == "candidate":
            if args.candidate_command == "show":
                if args.settle:
                    loop.settle_test_plans(store, settings)
                done = loop.candidate_state(store, settings, args.language)
                if args.json:
                    print(json.dumps(done, ensure_ascii=False))
                    return 0
                print(f"{done['name']} ({done['language']}): live {done['live']['version']}")
                if done["candidate"]:
                    print(f"  candidate {done['candidate']['version']} ({done['candidate']['notes_label']})"
                          f"{' [same as live]' if done['candidate']['same_as_live'] else ''}")
                else:
                    print("  no active candidate")
                if done["noise"]:
                    n = done["noise"]
                    print(f"  noise: {n['changed']}/{n['total']} ({n['rate'] * 100:.1f}%)")
                if done["decision"]:
                    print(f"  decision: {done['decision']['summary']}")
                print(f"  history: {len(done['history'])} previous version(s)")
                return 0
            if args.candidate_command == "new":
                done = loop.candidate_new(store, args.language, from_version=args.from_version, label=args.label,
                                          replace=args.replace, by=args.by)
                if args.json:
                    print(json.dumps(done, ensure_ascii=False))
                    return 0
                print(f"created candidate {done['version']} ({done['label']}): {', '.join(done['notes'])}")
                return 0
            if args.candidate_command == "edit":
                text = (args.content_file.read_text(encoding="utf-8") if args.content_file
                        else sys.stdin.read())
                done = loop.candidate_edit(store, args.language, args.file, text, by=args.by)
                if args.json:
                    print(json.dumps(done, ensure_ascii=False))
                    return 0
                print(f"saved {done['file']}: {done['old_version']} -> {done['new_version']}")
                return 0
            if args.candidate_command == "drop":
                done = loop.candidate_drop(store, args.language, reason=args.reason, by=args.by)
                if args.json:
                    print(json.dumps(done, ensure_ascii=False))
                    return 0
                print(f"dropped {done['dropped']} ({len(done['retired'])} pending rounds retired)")
                return 0
            if args.candidate_command == "draft":
                done = lessons.draft_suggestions(
                    store, settings, engine.model, args.language, args.reference,
                    version=args.version, target_file=args.target_file,
                    max_errors=args.max_errors, by=args.by)
                if args.json:
                    print(json.dumps(done, ensure_ascii=False))
                    return 0
                print(f"local draft ({done['model']}, {done['seconds']} s; suggestions only — not applied):")
                if done["summary"]:
                    print(f"  {done['summary']}")
                for i, s in enumerate(done["suggestions"], start=1):
                    print(f"  {i}. [{s['action']}] {s['file']}: {s['proposed_line']}")
                    print(f"     why: {s['why']} (targets: {', '.join(s['targets_errors']) or 'general'})")
                return 0
        if args.command == "lessons":
            if args.record:
                if not (args.language and args.reference and args.from_version and args.to_version):
                    raise ValueError("--record requires --language, --reference, --from and --to")
                done = lessons.record_lesson(store, settings, args.language, args.reference,
                                             args.from_version, args.to_version, by=args.by)
                if args.json:
                    print(json.dumps(done, ensure_ascii=False))
                    return 0
                print(done["summary"])
                return 0
            items = lessons.list_lessons(store, language=args.language, limit=args.limit)
            if args.json:
                print(json.dumps({"lessons": items}, ensure_ascii=False))
                return 0
            if not items:
                print("no lessons recorded yet")
                return 0
            for item in items:
                print(f"[{item['verdict']:<7} {item['net_delta']:+d}] {item['summary']}")
            return 0
        if args.command == "test":
            rules = None
            if args.rules:
                raw = args.rules
                rules = json.loads(Path(raw[1:]).read_text(encoding="utf-8") if raw.startswith("@") else raw)
            done = loop.start_test(store, engine, settings, args.language, args.reference, part=args.part,
                                   max_practice=args.max_practice, rules=rules,
                                   with_baseline=not args.no_baseline, by=args.by)
            if args.json:
                print(json.dumps(done, ensure_ascii=False))
                return 0
            print(f"test {done['plan_id']} queued ({done['rows']} rows): candidate {done['candidate_round']}"
                  + (f", baseline {done['live_test_round']}" if done["live_test_round"] else "")
                  + f", marks journal {done['marks_journal']}")
            return 0
        lock = single_worker_lock(settings)
        try:
            if args.command == "watch":
                # keep the Mac awake for as long as the worker lives
                subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])
                memory = MemoryWatch(settings.data_dir / "logs" / "memory.log",
                                     state=lambda: _worker_state(settings))
                memory.start()
                service.run_forever(args.poll)
                memory.stop()
                return 0
            pause = control.read_pause(settings)
            if pause:
                print(f"error: paused ({pause['reason']}); use 'resume' first", file=sys.stderr)
                return 1
            service.prepare_folders()
            if args.limit is None:
                service.finish_rounds()
            else:
                for round_row in store.unfinished_rounds():
                    print(round_row["round_id"], engine.run_round(round_row["round_id"], limit=args.limit))
            write_heartbeat(settings, {"state": "stopped"})  # so monitoring never shows a finished run as busy
            print_status(store, settings)
            return 0
        finally:
            lock.close()
    except (IntakeError, UnknownLanguage, ModelUnavailable, SystemFault, ValueError, KeyError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
