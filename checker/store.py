"""SQLite storage. Results are append-only, and a result is written only together with finishing its task."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from .intake import Row, Sheet
from .taxonomy import Flag

SCHEMA = """
CREATE TABLE IF NOT EXISTS batches(
  batch_id TEXT PRIMARY KEY, source_name TEXT NOT NULL, file_sha256 TEXT NOT NULL, language TEXT NOT NULL,
  header_json TEXT NOT NULL, columns_json TEXT NOT NULL, warnings_json TEXT NOT NULL,
  row_count INTEGER NOT NULL, created_at INTEGER NOT NULL, UNIQUE(file_sha256, language));
CREATE TABLE IF NOT EXISTS rows(
  batch_id TEXT NOT NULL REFERENCES batches(batch_id), row_no INTEGER NOT NULL, item_id TEXT NOT NULL,
  text TEXT NOT NULL, their_raw TEXT NOT NULL, flag_status TEXT NOT NULL, flag_category TEXT,
  flag_note TEXT, cells_json TEXT NOT NULL, PRIMARY KEY(batch_id, row_no));
CREATE TABLE IF NOT EXISTS rounds(
  round_id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES batches(batch_id), round_no INTEGER NOT NULL,
  selector TEXT NOT NULL, model TEXT NOT NULL, model_digest TEXT NOT NULL, prompt_version TEXT NOT NULL,
  options_json TEXT NOT NULL, fresh INTEGER NOT NULL, status TEXT NOT NULL, created_at INTEGER NOT NULL,
  completed_at INTEGER, UNIQUE(batch_id, round_no));
CREATE TABLE IF NOT EXISTS tasks(
  round_id TEXT NOT NULL REFERENCES rounds(round_id), row_no INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT,
  PRIMARY KEY(round_id, row_no));
CREATE TABLE IF NOT EXISTS results(
  result_id TEXT PRIMARY KEY, round_id TEXT NOT NULL REFERENCES rounds(round_id), batch_id TEXT NOT NULL,
  row_no INTEGER NOT NULL, verdict TEXT NOT NULL, dispute_type TEXT, comparison TEXT, category TEXT,
  quote TEXT, reason TEXT, unsure INTEGER, quote_found INTEGER, codes_json TEXT NOT NULL,
  seconds REAL, reused INTEGER NOT NULL, answer_key TEXT, created_at INTEGER NOT NULL,
  UNIQUE(round_id, row_no));
CREATE TABLE IF NOT EXISTS answers(
  answer_key TEXT PRIMARY KEY, answer_json TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS reports(
  id INTEGER PRIMARY KEY AUTOINCREMENT, round_id TEXT NOT NULL REFERENCES rounds(round_id),
  passed INTEGER NOT NULL, output_path TEXT NOT NULL, report_json TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, kind TEXT NOT NULL, ref TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS journal(
  id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, kind TEXT NOT NULL, language TEXT, version TEXT,
  by TEXT NOT NULL, summary TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS journal_no_update BEFORE UPDATE ON journal
  BEGIN SELECT RAISE(ABORT, 'the training log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS journal_no_delete BEFORE DELETE ON journal
  BEGIN SELECT RAISE(ABORT, 'the training log is append-only'); END;
CREATE TABLE IF NOT EXISTS reference_labels(
  name TEXT NOT NULL, language TEXT NOT NULL, item_id TEXT NOT NULL, part TEXT NOT NULL, category TEXT NOT NULL,
  unsure INTEGER NOT NULL, also_json TEXT NOT NULL, note TEXT NOT NULL, by TEXT NOT NULL, created_at INTEGER NOT NULL,
  PRIMARY KEY(name, item_id));
CREATE TRIGGER IF NOT EXISTS reference_no_update BEFORE UPDATE ON reference_labels
  BEGIN SELECT RAISE(ABORT, 'a reference set is never changed; add a new one'); END;
CREATE TRIGGER IF NOT EXISTS reference_no_delete BEFORE DELETE ON reference_labels
  BEGIN SELECT RAISE(ABORT, 'a reference set is never changed; add a new one'); END;
CREATE TRIGGER IF NOT EXISTS results_no_update BEFORE UPDATE ON results
  BEGIN SELECT RAISE(ABORT, 'results are append-only'); END;
CREATE TRIGGER IF NOT EXISTS results_no_delete BEFORE DELETE ON results
  BEGIN SELECT RAISE(ABORT, 'results are append-only'); END;
CREATE TABLE IF NOT EXISTS deliveries(
  package_id TEXT PRIMARY KEY, job_id TEXT, job_name TEXT NOT NULL, language TEXT NOT NULL,
  kind TEXT NOT NULL, version TEXT NOT NULL, rows_spec TEXT NOT NULL, row_count INTEGER NOT NULL,
  folder TEXT NOT NULL, files_json TEXT NOT NULL, data_sha256 TEXT NOT NULL,
  held_unreleased INTEGER NOT NULL DEFAULT 0, built_at INTEGER NOT NULL, built_by TEXT NOT NULL,
  sent_at INTEGER, sent_by TEXT, recipient TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
  backfilled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sources(
  source_id TEXT PRIMARY KEY, file_name TEXT NOT NULL, file_sha256 TEXT NOT NULL, job_id TEXT,
  kind TEXT NOT NULL, language TEXT NOT NULL, country TEXT NOT NULL DEFAULT '',
  sender TEXT NOT NULL DEFAULT '', purpose TEXT NOT NULL DEFAULT '',
  row_count INTEGER NOT NULL DEFAULT 0, with_category INTEGER NOT NULL DEFAULT 0,
  without_category INTEGER NOT NULL DEFAULT 0, batches_created INTEGER NOT NULL DEFAULT 0,
  received_at INTEGER NOT NULL, by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lessons(
  lesson_id TEXT PRIMARY KEY, language TEXT NOT NULL, reference TEXT NOT NULL,
  from_version TEXT NOT NULL, to_version TEXT NOT NULL,
  added_lines_json TEXT NOT NULL, removed_lines_json TEXT NOT NULL,
  fixed_ids_json TEXT NOT NULL, regressed_ids_json TEXT NOT NULL,
  unchanged_count INTEGER NOT NULL DEFAULT 0, net_delta INTEGER NOT NULL DEFAULT 0,
  verdict TEXT NOT NULL, summary TEXT NOT NULL, created_at INTEGER NOT NULL, by TEXT NOT NULL);
"""


class Store:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(path.parent, 0o700)
        self.path = path
        self.db = sqlite3.connect(path, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        # 2026-12-10: test rounds of training go before normal work
        if "priority" not in [c[1] for c in self.db.execute("PRAGMA table_info(rounds)")]:
            self.db.execute("ALTER TABLE rounds ADD COLUMN priority INTEGER NOT NULL DEFAULT 0")
        os.chmod(path, 0o600)

    def close(self) -> None:
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield self.db
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def event(self, kind: str, ref: str | None = None, detail: str | None = None) -> None:
        self.db.execute("INSERT INTO events(at,kind,ref,detail) VALUES(?,?,?,?)",
                        (int(time.time()), kind, ref, detail))

    # ---- batches ----
    def find_batch(self, file_sha256: str, language: str):
        return self.db.execute("SELECT * FROM batches WHERE file_sha256=? AND language=?",
                               (file_sha256, language)).fetchone()

    def add_batch(self, sheet: Sheet, source_name: str, language: str) -> tuple[str, bool]:
        """Store a sheet. The same file in the same language is the same batch: returns (id, is_new)."""
        existing = self.find_batch(sheet.file_sha256, language)
        if existing:
            return existing["batch_id"], False
        batch_id = f"{language}-{time.strftime('%Y%m%d')}-{sheet.file_sha256[:10]}"
        with self.transaction() as db:
            db.execute("INSERT INTO batches VALUES(?,?,?,?,?,?,?,?,?)",
                       (batch_id, source_name, sheet.file_sha256, language,
                        json.dumps(sheet.header, ensure_ascii=False), json.dumps(sheet.columns),
                        json.dumps(sheet.warnings), len(sheet.rows), int(time.time())))
            db.executemany(
                "INSERT INTO rows VALUES(?,?,?,?,?,?,?,?,?)",
                ((batch_id, r.row_no, r.item_id, r.text, r.their_raw, r.flag.status, r.flag.category,
                  r.flag.note, json.dumps(r.cells, ensure_ascii=False)) for r in sheet.rows))
        self.event("batch_added", batch_id, f"rows={len(sheet.rows)}")
        return batch_id, True

    def batch(self, batch_id: str):
        row = self.db.execute("SELECT * FROM batches WHERE batch_id=?", (batch_id,)).fetchone()
        if row is None:
            raise KeyError(f"No batch '{batch_id}'")
        return row

    def batches(self):
        return self.db.execute("SELECT * FROM batches ORDER BY created_at, batch_id").fetchall()

    def rows(self, batch_id: str):
        return self.db.execute("SELECT * FROM rows WHERE batch_id=? ORDER BY row_no", (batch_id,))

    def row(self, batch_id: str, row_no: int) -> Row:
        r = self.db.execute("SELECT * FROM rows WHERE batch_id=? AND row_no=?", (batch_id, row_no)).fetchone()
        return Row(row_no=r["row_no"], item_id=r["item_id"], text=r["text"], their_raw=r["their_raw"],
                   flag=Flag(r["flag_status"], r["flag_category"], r["flag_note"]),
                   cells=json.loads(r["cells_json"]))

    # ---- rounds and tasks ----
    def create_round(self, batch_id: str, selector: str, row_numbers: list[int], model: str,
                     model_digest: str, prompt_version: str, options: dict, fresh: bool, priority: int = 0,
                     created_at: int | None = None) -> str:
        with self.transaction() as db:
            number = db.execute("SELECT COALESCE(MAX(round_no),0)+1 FROM rounds WHERE batch_id=?",
                                (batch_id,)).fetchone()[0]
            round_id = f"{batch_id}-r{number}"
            db.execute("INSERT INTO rounds(round_id,batch_id,round_no,selector,model,model_digest,prompt_version,"
                       "options_json,fresh,status,created_at,completed_at,priority) VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL,?)",
                       (round_id, batch_id, number, selector, model, model_digest, prompt_version,
                        json.dumps(options, sort_keys=True), int(fresh), "pending", created_at or int(time.time()),
                        priority))
            db.executemany("INSERT INTO tasks(round_id,row_no) VALUES(?,?)",
                           ((round_id, n) for n in row_numbers))
        self.event("round_created", round_id, f"selector={selector} rows={len(row_numbers)}")
        return round_id

    def round(self, round_id: str):
        row = self.db.execute("SELECT * FROM rounds WHERE round_id=?", (round_id,)).fetchone()
        if row is None:
            raise KeyError(f"No round '{round_id}'")
        return row

    def rounds(self, batch_id: str):
        return self.db.execute("SELECT * FROM rounds WHERE batch_id=? ORDER BY round_no", (batch_id,)).fetchall()

    def unfinished_rounds(self):
        return self.db.execute(
            "SELECT * FROM rounds WHERE status IN ('pending','running','paused') ORDER BY created_at, round_id"
        ).fetchall()

    def next_round(self, skip: set[str] = frozenset(), paused=(), rules: dict | None = None):
        """The round to work on next, so languages take turns on the one model.

        Fixed rules first: test rounds of training (priority above 0) go before all others, and a round already
        started (running or paused) is finished first; a started normal round waits for the test rounds and then
        continues where it stopped. Then the owner's order (`rules`, see order.rules): rounds of the jobs with the
        highest priority go first, and rounds of paused jobs wait. Among those, the language that has waited
        longest since one of its rounds last started goes next, with its oldest planned round; a language with a
        share of n counts from its n-th latest start, so it gets n turns for one of a language with share 1. With
        one language this is simply planning order, as before. Rounds in `skip` were already tried in this pass;
        rounds of a language in `paused` wait ("*": every language).
        """
        rows = [r for r in self._open_rounds(paused, rules) if r["round_id"] not in skip]
        return self.pick_round(rows, self._last_started(), rules) if rows else None

    def _open_rounds(self, paused=(), rules: dict | None = None) -> list:
        held = (rules or {}).get("held") or ()
        return [r for r in self.db.execute(
            "SELECT o.*, b.language FROM rounds o JOIN batches b USING(batch_id) "
            "WHERE o.status IN ('pending','running','paused') ORDER BY o.created_at, o.round_id")
            if r["language"] not in paused and "*" not in paused and r["batch_id"] not in held]

    def _last_started(self) -> dict:
        """language -> {round: when it last started}."""
        last: dict = {}
        for language, round_id, at in self.db.execute(
                "SELECT b.language, o.round_id, MAX(e.at) FROM events e JOIN rounds o ON o.round_id=e.ref "
                "JOIN batches b USING(batch_id) WHERE e.kind='round_status' AND e.detail='running' "
                "GROUP BY o.round_id"):
            last.setdefault(language, {})[round_id] = at
        return last

    @staticmethod
    def pick_round(rows: list, last: dict, rules: dict | None = None):
        """The worker's choice among open rounds (see next_round); `last` is when each language's rounds started."""
        top = max(r["priority"] for r in rows)
        rows = [r for r in rows if r["priority"] == top]
        started = [r for r in rows if r["status"] in ("running", "paused")]
        if started:
            return started[0]
        rank = (rules or {}).get("rank") or {}
        if rank:
            best = max(rank.get(r["batch_id"], 0) for r in rows)
            rows = [r for r in rows if rank.get(r["batch_id"], 0) == best]
        share = (rules or {}).get("share") or {}
        first_of = {}
        for r in rows:
            first_of.setdefault(r["language"], r)

        def waited(r):
            starts = sorted((last.get(r["language"]) or {}).values(), reverse=True)
            turns = max(1, share.get(r["language"], 1))
            return starts[turns - 1] if len(starts) >= turns else 0  # never started counts as longest waiting

        # equal waits keep planning order
        return min(first_of.values(), key=lambda r: (waited(r), r["created_at"], r["round_id"]))

    def upcoming_rounds(self, limit: int = 5, paused=(), rules: dict | None = None) -> list:
        """The order the worker will take the open rounds in, if nothing new arrives: its own choice, played forward
        (each round taken counts as started now)."""
        rows, last, order = self._open_rounds(paused, rules), self._last_started(), []
        clock = max([int(time.time()), *(at for starts in last.values() for at in starts.values())])
        while rows and len(order) < limit:
            chosen = self.pick_round(rows, last, rules)
            order.append(chosen)
            rows = [r for r in rows if r["round_id"] != chosen["round_id"]]
            clock += 1
            last.setdefault(chosen["language"], {})[chosen["round_id"]] = clock
        return order

    def outranked(self, round_row, paused=(), held=()) -> bool:
        """A test round of higher priority is waiting, so this round should stop after the row in progress."""
        if "*" in paused:
            return False
        return any(r["language"] not in paused and r["batch_id"] not in held for r in self.db.execute(
            "SELECT b.language, o.batch_id FROM rounds o JOIN batches b USING(batch_id) WHERE o.priority>? "
            "AND o.status IN ('pending','running','paused') AND o.round_id<>?",
            (round_row["priority"], round_row["round_id"])))

    # ---- training log ----
    def journal_add(self, kind: str, summary: str, *, by: str, language: str | None = None,
                    version: str | None = None, details: dict | None = None, at: int | None = None) -> int:
        cursor = self.db.execute(
            "INSERT INTO journal(at,kind,language,version,by,summary,details_json) VALUES(?,?,?,?,?,?,?)",
            (at or int(time.time()), kind, language, version, by, summary,
             json.dumps(details or {}, ensure_ascii=False, sort_keys=True)))
        return cursor.lastrowid

    def journal(self, kind: str | None = None, language: str | None = None, limit: int = 100,
                *, version: str | None = None, by: str | None = None, search: str | None = None) -> list:
        query, params = "SELECT * FROM journal WHERE 1=1", []
        if kind:
            query += " AND kind=?"; params.append(kind)
        if language:
            query += " AND language=?"; params.append(language)
        if version:
            query += " AND (version=? OR version LIKE ?)"; params.extend([version, f"{version}-%"])
        if by:
            query += " AND by=?"; params.append(by)
        if search and search.strip():
            query += " AND LOWER(summary) LIKE ?"; params.append(f"%{search.strip().lower()}%")
        return self.db.execute(query + " ORDER BY at DESC, id DESC LIMIT ?", (*params, limit)).fetchall()

    def journal_facets(self) -> dict:
        """Distinct filter values for the Training Log UI."""
        col = lambda name: [r[0] for r in self.db.execute(
            f"SELECT DISTINCT {name} FROM journal WHERE {name} IS NOT NULL AND {name}!='' ORDER BY {name}")]
        total = self.db.execute("SELECT COUNT(*) FROM journal").fetchone()[0]
        return {"total": total, "kinds": col("kind"), "languages": col("language"),
                "versions": col("version"), "actors": col("by")}

    def version_logged(self, language: str, version: str) -> bool:
        return self.db.execute("SELECT 1 FROM journal WHERE kind='version' AND language=? AND version=?",
                               (language, version)).fetchone() is not None

    # ---- reference sets: someone's own judgement of posts, used to score a version ----
    def reference_add(self, name: str, language: str, labels: list[dict], by: str) -> int:
        now = int(time.time())
        with self.transaction() as db:
            if db.execute("SELECT 1 FROM reference_labels WHERE name=?", (name,)).fetchone():
                raise ValueError(f"reference set '{name}' exists; a reference set is never changed")
            db.executemany(
                "INSERT INTO reference_labels VALUES(?,?,?,?,?,?,?,?,?,?)",
                ((name, language, str(x["item_id"]), x["part"], x["category"], int(bool(x["unsure"])),
                  json.dumps(x.get("also", []), ensure_ascii=False), x.get("note", ""), by, now) for x in labels))
        return len(labels)

    def reference(self, name: str) -> dict:
        rows = self.db.execute("SELECT * FROM reference_labels WHERE name=?", (name,)).fetchall()
        if not rows:
            raise KeyError(f"No reference set '{name}'")
        return {r["item_id"]: r for r in rows}

    def set_round_status(self, round_id: str, status: str) -> None:
        completed = int(time.time()) if status == "complete" else None
        self.db.execute("UPDATE rounds SET status=?, completed_at=COALESCE(?,completed_at) WHERE round_id=?",
                        (status, completed, round_id))
        self.event("round_status", round_id, status)

    def next_task(self, round_id: str):
        return self.db.execute(
            "SELECT * FROM tasks WHERE round_id=? AND status='pending' ORDER BY row_no LIMIT 1",
            (round_id,)).fetchone()

    def task_counts(self, round_id: str) -> dict[str, int]:
        counts = {"pending": 0, "done": 0, "failed": 0}
        for row in self.db.execute("SELECT status, COUNT(*) n FROM tasks WHERE round_id=? GROUP BY status",
                                   (round_id,)):
            counts[row["status"]] = row["n"]
        return counts

    def record_attempt(self, round_id: str, row_no: int, error: str, give_up: bool) -> int:
        self.db.execute(
            "UPDATE tasks SET attempts=attempts+1, last_error=?, status=? WHERE round_id=? AND row_no=?",
            (error[:500], "failed" if give_up else "pending", round_id, row_no))
        return self.db.execute("SELECT attempts FROM tasks WHERE round_id=? AND row_no=?",
                               (round_id, row_no)).fetchone()[0]

    def reset_tasks(self, round_id: str, row_numbers: list[int]) -> None:
        self.db.executemany(
            "UPDATE tasks SET status='pending', attempts=0 WHERE round_id=? AND row_no=? AND status!='done'",
            ((round_id, n) for n in row_numbers))

    def commit_result(self, record: dict, answer_json: str | None) -> None:
        """One transaction: the result, its cached answer, and the task becoming done."""
        with self.transaction() as db:
            columns = ",".join(record)
            marks = ",".join("?" * len(record))
            db.execute(f"INSERT INTO results({columns}) VALUES({marks})", tuple(record.values()))
            if answer_json is not None and record.get("answer_key"):
                # latest wins, so a later reuse always matches what was most recently delivered
                db.execute("INSERT OR REPLACE INTO answers VALUES(?,?,?)",
                           (record["answer_key"], answer_json, int(time.time())))
            changed = db.execute(
                "UPDATE tasks SET status='done', last_error=NULL WHERE round_id=? AND row_no=? AND status='pending'",
                (record["round_id"], record["row_no"])).rowcount
            if changed != 1:
                raise RuntimeError("task was not pending; result not saved")

    def cached_answer(self, key: str) -> dict | None:
        row = self.db.execute("SELECT answer_json FROM answers WHERE answer_key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    # ---- reports ----
    def add_report(self, round_id: str, passed: bool, output_path: str, report: dict) -> None:
        self.db.execute("INSERT INTO reports(round_id,passed,output_path,report_json,created_at) VALUES(?,?,?,?,?)",
                        (round_id, int(passed), output_path, json.dumps(report, ensure_ascii=False),
                         int(time.time())))
        self.event("report", round_id, f"passed={passed}")

    def rounds_awaiting_report(self):
        return self.db.execute(
            "SELECT * FROM rounds o WHERE status='complete' AND NOT EXISTS "
            "(SELECT 1 FROM reports p WHERE p.round_id=o.round_id) ORDER BY created_at, round_id").fetchall()

    def last_passed_report(self, language: str, excluding_batch: str, kind: str,
                           prompt_version: str | None = None) -> dict | None:
        """The newest passed report of another batch of this language and kind: the drift baseline.

        With prompt_version, only a batch judged with those instructions counts: a new version of the instructions
        is meant to change the categories, so the first batches after a release have no baseline yet."""
        rows = self.db.execute(
            "SELECT p.report_json FROM reports p JOIN rounds o USING(round_id) JOIN batches b USING(batch_id) "
            "WHERE p.passed=1 AND b.language=? AND b.batch_id!=? ORDER BY p.id DESC",
            (language, excluding_batch))
        for row in rows:
            report = json.loads(row[0])
            # reports written before kinds existed were all of sheets with the other system's category
            if report.get("kind", "with_category") == kind and (
                    prompt_version is None or report.get("prompt_version") == prompt_version):
                return report
        return None

    # ---- reading results ----
    def results_for_round(self, round_id: str):
        return self.db.execute("SELECT * FROM results WHERE round_id=? ORDER BY row_no", (round_id,)).fetchall()

    def latest_results(self, batch_id: str, up_to_round: int | None = None) -> dict:
        """row_no -> newest result (with its round number), optionally ignoring later rounds."""
        query = ("SELECT r.*, o.round_no, o.model, o.model_digest, o.prompt_version, o.options_json FROM results r "
                 "JOIN rounds o USING(round_id) WHERE r.batch_id=? ")
        params: list = [batch_id]
        if up_to_round is not None:
            query += "AND o.round_no<=? "
            params.append(up_to_round)
        query += "ORDER BY o.round_no"
        latest = {}
        for row in self.db.execute(query, params):
            latest[row["row_no"]] = row
        return latest
