"""The unattended loop: resume what is unfinished, then take new sheets, then work through the backlog.

One sheet is taken at a time. Sheets in box/in/<language>/ always go before box/backlog/<language>/.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from pathlib import Path
from typing import Callable

from . import checks, control, loop, order, sheets
from .config import Settings
from .engine import Engine, RoundMismatch, SystemFault
from .export import finalize_round
from .intake import IntakeError, read_sheet
from .model import ModelUnavailable
from .prompt import UnknownLanguage, load_language
from .store import Store

log = logging.getLogger("checker")

FAULT_WAIT_S = 600


def write_heartbeat(settings: Settings, payload: dict) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    target = settings.data_dir / "heartbeat.json"
    partial = target.with_suffix(".tmp")
    # follows_order: this worker's code knows the owner's order (order.py); an older worker ignores it
    partial.write_text(json.dumps({"pid": os.getpid(), "updated_at": int(time.time()), "follows_order": True,
                                   **payload}), encoding="utf-8")
    os.replace(partial, target)


def add_file(store: Store, settings: Settings, path: Path, language: str) -> tuple[str, bool]:
    """Validate and store one sheet, keeping a copy of exactly what was received."""
    load_language(language)
    sheet = read_sheet(path)
    batch_id, new = store.add_batch(sheet, path.name, language)
    if new:
        inputs = settings.data_dir / "inputs"
        inputs.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, inputs / f"{batch_id}.xlsx")
        os.chmod(inputs / f"{batch_id}.xlsx", 0o600)
    return batch_id, new


class Service:
    def __init__(self, engine: Engine, store: Store, settings: Settings,
                 stop: Callable[[], bool], sleep: Callable[[float], None] = time.sleep,
                 stable_after_s: float = 10,
                 notify: Callable[[str, str], None] = lambda _title, _message: None) -> None:
        self.engine = engine
        self.store = store
        self.settings = settings
        self.stop = stop
        self.sleep = sleep
        self.stable_after_s = stable_after_s
        self.notify = notify
        self._seen: dict[Path, tuple[int, float]] = {}

    def paused(self) -> bool:
        return control.read_pause(self.settings) is not None

    def prepare_folders(self) -> None:
        for name in ("in", "backlog", "out", "held", "done", "failed"):
            (self.settings.box_dir / name).mkdir(parents=True, exist_ok=True)

    # ---- one pass ----
    def finish_rounds(self) -> int:
        """Run unfinished rounds, then check and export every completed round that has no report yet."""
        worked = self._export_completed()
        tried: set[str] = set()
        while not (self.stop() or self.paused()):
            # languages take turns: see Store.next_round; each round at most once per pass, as before
            # the owner's order (job priority, paused jobs, language share): see order.py
            round_row = self.store.next_round(tried, control.paused_languages(self.settings),
                                              order.rules(self.store, self.settings))
            if round_row is None:
                break
            tried.add(round_row["round_id"])
            try:
                outcome = self.engine.run_round(round_row["round_id"])
                if outcome == "paused" and self.store.outranked(self.store.round(round_row["round_id"]),
                                                                 control.paused_languages(self.settings),
                                                                 order.held_batches(self.store, self.settings)):
                    # it made way for a test round: it goes on after it, in this pass, before newer rounds
                    tried.discard(round_row["round_id"])
                if outcome == "stopped_early":
                    self._write_stop_notice(round_row["round_id"])
                    if round_row["priority"]:
                        loop.on_test_round_done(self.store, self.settings, round_row["round_id"])
                    self._safeguard()
                worked += 1
            except RoundMismatch as exc:
                # it can never continue as planned; keep its saved results and say so
                self.store.set_round_status(round_row["round_id"], "blocked")
                if round_row["priority"]:
                    loop.on_test_round_done(self.store, self.settings, round_row["round_id"])
                log.error("round %s blocked: %s", round_row["round_id"], exc)
                self._safeguard()
            worked += self._export_completed()
        return worked

    def _export_completed(self) -> int:
        exported = 0
        for round_row in self.store.rounds_awaiting_report():
            target, report = finalize_round(self.store, self.settings, round_row["round_id"])
            failing = [c["name"] for c in report["checks"] if c["status"] == "fail"]
            if round_row["priority"]:
                self._log_test_round(round_row, target)
                loop.on_test_round_done(self.store, self.settings, round_row["round_id"])
                exported += 1
                continue
            if report["delivered"]:
                log.info("delivered %s (failed checks: %s)", target, failing or "none")
            elif checks.held_reasons(report["checks"])[1] == "release":
                # expected: the language or version waits for the owner's release; not an alarm
                log.info("held until released %s (%s)", target, "; ".join(checks.held_reasons(report["checks"])[0]))
            else:
                log.error("HELD %s because these checks failed: %s", target, failing)
                self.notify("{spot} held a batch", f"{report['source_name']}: {', '.join(failing)}")
            exported += 1
            self._safeguard()
        return exported

    def _log_test_round(self, round_row, target) -> None:
        """A finished test round of training: what it judged, how fast. Its file is held, never delivered."""
        rows = self.store.db.execute("SELECT category, unsure, seconds, reused FROM results WHERE round_id=?",
                                     (round_row["round_id"],)).fetchall()
        categories: dict[str, int] = {}
        for r in rows:
            categories[r["category"] or "not judged"] = categories.get(r["category"] or "not judged", 0) + 1
        timed = [r["seconds"] for r in rows if r["seconds"] and not r["reused"]]
        language = self.store.batch(round_row["batch_id"])["language"]
        mean = round(sum(timed) / len(timed), 1) if timed else None
        self.store.journal_add(
            "test_round", f"test round {round_row['round_id']} done: {len(rows)} posts, {mean} s per post",
            by="system", language=language, version=round_row["prompt_version"],
            details={"round": round_row["round_id"], "categories": categories,
                     "unsure": sum(bool(r["unsure"]) for r in rows), "mean_seconds": mean, "file": str(target)})

    def _safeguard(self) -> None:
        """Errors must not stack up: pause when batch after batch goes wrong."""
        if self.paused():
            return
        bad = control.bad_batches_in_a_row(self.store)
        if len(bad) >= self.settings.breaker_bad_batches:
            self._pause_itself(f"{len(bad)} batches in a row stopped early or were blocked "
                               f"(latest {bad[0]})", bad[0])

    def _pause_itself(self, reason: str, ref: str | None = None) -> None:
        control.pause(self.settings, reason, by="safeguard")
        self.store.event("safeguard_pause", ref, reason)
        self.store.journal_add("pause", f"the safeguard paused everything: {reason}", by="safeguard")
        log.error("paused itself: %s", reason)
        self.notify("{spot} paused itself", reason)

    def _write_stop_notice(self, round_id: str) -> None:
        """Put the reason where a held result would go, so a stopped batch is impossible to miss."""
        batch = self.store.batch(self.store.round(round_id)["batch_id"])
        event = self.store.db.execute(
            "SELECT detail FROM events WHERE kind='stopped_early' AND ref=? ORDER BY id DESC LIMIT 1",
            (round_id,)).fetchone()
        folder = self.settings.box_dir / "held" / batch["language"]
        folder.mkdir(parents=True, exist_ok=True)
        notice = {"round_id": round_id, "source_name": batch["source_name"], "stopped_early": True,
                  "problems": event["detail"] if event else "", "done": self.store.task_counts(round_id)}
        (folder / f"STOPPED_EARLY__{round_id}.json").write_text(json.dumps(notice, indent=2), encoding="utf-8")
        log.error("round %s stopped early: %s", round_id, notice["problems"])

    def stable_files(self) -> list[tuple[Path, str]]:
        """Files whose size and time have not changed since the last look, so half-copied files wait."""
        found, current = [], {}
        inbox = self.settings.box_dir / "in"
        for path in sorted(inbox.glob("*/*.xlsx")) + sorted(inbox.glob("*.xlsx")):
            if path.name.startswith((".", "~$")):
                continue
            stat = path.stat()
            mark = (stat.st_size, stat.st_mtime)
            current[path] = mark
            if self._seen.get(path) == mark and time.time() - stat.st_mtime >= self.stable_after_s:
                language = path.parent.name if path.parent != inbox else ""
                found.append((path, language))
        self._seen = current
        return found

    def _move(self, path: Path, bucket: str, language: str) -> Path:
        folder = self.settings.box_dir / bucket / (language or "unknown")
        folder.mkdir(parents=True, exist_ok=True)
        target, n = folder / path.name, 1
        while target.exists():
            n += 1
            target = folder / f"{path.stem}-{n}{path.suffix}"
        shutil.move(str(path), str(target))
        return target

    def take_in(self, path: Path, language: str) -> str | None:
        try:
            if not language:
                raise IntakeError("Put the file in a language folder, for example in/de/")
            batch_id, new = add_file(self.store, self.settings, path, language)
        except (IntakeError, UnknownLanguage) as exc:
            moved = self._move(path, "failed", language)
            moved.with_suffix(".error.txt").write_text(str(exc) + "\n", encoding="utf-8")
            log.error("refused %s: %s", moved.name, exc)
            return None
        # A batch can exist without a round if the process stopped between the two steps.
        if not self.store.rounds(batch_id):
            self.engine.plan_round(batch_id)
        elif not new:
            log.warning("%s was already received as batch %s; not processed again", path.name, batch_id)
        self._move(path, "done", language)
        return batch_id

    def next_sheet(self) -> tuple[Path, str] | None:
        """The oldest settled new sheet; otherwise the next backlog sheet. A new sheet still arriving waits."""
        arrived = self.stable_files()
        if arrived:
            return min(arrived, key=lambda item: (item[0].stat().st_mtime, item[0].name))
        if self._seen:
            return None
        backlog = sheets.waiting(self.settings, "backlog")
        return (backlog[0], backlog[0].parent.name) if backlog else None

    def cycle(self) -> int:
        worked = self.finish_rounds()
        if self.stop() or self.paused() or \
                self.store.next_round(paused=control.paused_languages(self.settings),
                                      rules=order.rules(self.store, self.settings)) is not None:
            return worked
        item = self.next_sheet()
        if item and self.take_in(*item):
            worked += 1 + self.finish_rounds()
        return worked

    def run_forever(self, poll_s: float = 15) -> None:
        self.prepare_folders()
        log.info("watching %s", self.settings.box_dir / "in")
        was_paused = False
        errors = 0
        while not self.stop():
            wait = poll_s
            try:
                self.cycle()
                errors = 0
                pause = control.read_pause(self.settings)
                if pause:
                    if not was_paused:
                        self.engine.model.unload()  # a paused worker gives the memory back
                    write_heartbeat(self.settings, {"state": "paused", "detail": pause["reason"]})
                else:  # the cycle has returned, so nothing is being judged now
                    write_heartbeat(self.settings, {"state": "idle"})
                was_paused = pause is not None
            except ModelUnavailable as exc:
                log.warning("model server not available, will retry: %s", exc)
                write_heartbeat(self.settings, {"state": "waiting_for_model", "detail": str(exc)[:300]})
                wait = 60
            except SystemFault as exc:
                log.error("system fault, will retry in %ds: %s", FAULT_WAIT_S, exc)
                write_heartbeat(self.settings, {"state": "system_fault", "detail": str(exc)[:300]})
                wait = FAULT_WAIT_S
            except Exception as exc:  # noqa: BLE001 - unattended: log, wait, try again
                log.exception("unexpected error, will retry")
                write_heartbeat(self.settings, {"state": "error", "detail": type(exc).__name__})
                wait = 60
                errors += 1
                if errors >= self.settings.breaker_errors and not self.paused():
                    self._pause_itself(f"{errors} program errors in a row ({type(exc).__name__})")
            waited = 0.0
            while waited < wait and not self.stop():
                self.sleep(min(1.0, wait - waited))
                waited += 1.0
        write_heartbeat(self.settings, {"state": "stopped"})
