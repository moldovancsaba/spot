"""Process rounds: one blind model call per row, saved only when complete, resumable at any point."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Callable

from . import checks, control, order, trust
from . import verdict as verdicts
from .config import Settings
from .model import ModelOutputError, ModelUnavailable
from .prompt import (CONDENSE_OVER_CHARS, SHORT_REASON_MAX_CHARS, language_for_version, layer_fingerprints,
                     load_language)
from .store import Store

log = logging.getLogger("checker")

SELECTORS = ("all", "disputes", "unsure", "unfinished", "rows")
_BACKOFF = (5, 10, 20, 40, 80, 160, 300)
# A plain, harmless post. If the model can still answer it, a run of failures is about those rows.
CANARY_POST = "Heute scheint in Berlin die Sonne, und die Bahn ist ausnahmsweise pünktlich."


def _complete_and_short(text: str) -> bool:
    """Under the length cap, so nothing was clipped, and ending like a finished sentence."""
    return len(text) < SHORT_REASON_MAX_CHARS and text.rstrip().endswith((".", "!", "?", ".\"", ".'", ".)", "\u201d"))


class SystemFault(Exception):
    """Many rows failed in a row: stop and keep them pending rather than record them as bad rows."""


class RoundMismatch(Exception):
    """The model or prompt changed after the round was planned, so its results could not be attributed."""


class Engine:
    def __init__(self, store: Store, model, settings: Settings, guard,
                 sleep: Callable[[float], None] = time.sleep,
                 stop: Callable[[], bool] = lambda: False,
                 heartbeat: Callable[[dict], None] = lambda _: None, gates: dict | None = None) -> None:
        self.gates = gates
        self.store = store
        self.model = model
        self.settings = settings
        self.guard = guard
        self.sleep = sleep
        self.stop = stop
        self.heartbeat = heartbeat

    # ---- planning ----
    def select_rows(self, batch_id: str, selector: str, row_numbers: list[int] | None = None) -> list[int]:
        all_rows = [r["row_no"] for r in self.store.rows(batch_id)]
        if selector == "all":
            return all_rows
        if selector == "rows":
            unknown = sorted(set(row_numbers or []) - set(all_rows))
            if unknown:
                raise ValueError(f"rows not in this batch: {unknown[:5]}")
            return sorted(set(row_numbers or []))
        latest = self.store.latest_results(batch_id)
        if selector == "unfinished":
            return [n for n in all_rows if n not in latest or latest[n]["verdict"] == verdicts.NOT_ASSESSED]
        wanted = {"disputes": verdicts.DISPUTE, "unsure": verdicts.UNSURE}.get(selector)
        if wanted is None:
            raise ValueError(f"selector must be one of {SELECTORS}")
        if selector == "unsure":
            # unsure about their category, or, where they gave none, SPOT's own answer in doubt
            return [n for n in all_rows if n in latest
                    and (latest[n]["verdict"] == wanted or trust.doubtful(latest[n]))]
        return [n for n in all_rows if n in latest and latest[n]["verdict"] == wanted]

    def plan_round(self, batch_id: str, selector: str = "all", row_numbers: list[int] | None = None,
                   fresh: bool = False, candidate: bool = False, test: bool = False) -> str:
        """Plan a round. `candidate`: judge with the version under training; `test`: a test round of training,
        which goes before normal work. A candidate round is always a test round."""
        language = load_language(self.store.batch(batch_id)["language"], candidate=candidate)
        selected = self.select_rows(batch_id, selector, row_numbers)
        if not selected:
            raise ValueError(f"no rows match '{selector}'")
        self.log_version(language)
        return self.store.create_round(batch_id, selector, selected, self.model.name, self.model.digest(),
                                       language.prompt_version, self.model.options(), fresh,
                                       priority=1 if (test or candidate) else 0)

    def log_version(self, language) -> None:
        """The first time a version is used, the training log records what it is made of."""
        if self.store.version_logged(language.code, language.prompt_version):
            return
        kind = "candidate" if language.candidate else "live"
        self.store.journal_add(
            "version", f"{language.name}: {kind} version {language.prompt_version} used; what it is made of",
            by="system", language=language.code, version=language.prompt_version,
            details={"candidate": language.candidate, "layers": layer_fingerprints(language)})

    # ---- running ----
    def _answer_key(self, digest: str, version: str, prompt: str) -> str:
        material = json.dumps([digest, version, self.model.options(), prompt], sort_keys=True,
                              ensure_ascii=False)
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def _report(self, kind: str, detail: str, ref: str | None = None) -> None:
        self.store.event(kind, ref, detail)
        log.warning("%s %s", kind, detail)

    def _unassessable(self, text: str) -> str | None:
        if not text.strip():
            return "EMPTY_TEXT"
        if "\x00" in text:
            return "INVALID_CHARACTERS"
        if len(text) > self.settings.max_post_chars:
            return "POST_TOO_LONG"
        return None

    def _save(self, round_row, row, *, answer=None, key=None, seconds=None, reused=False, code=None) -> None:
        record = {
            "result_id": f"{round_row['round_id']}-{row.row_no:06d}", "round_id": round_row["round_id"],
            "batch_id": round_row["batch_id"], "row_no": row.row_no, "verdict": verdicts.NOT_ASSESSED,
            "dispute_type": None, "comparison": None, "category": None, "quote": None, "reason": None,
            "unsure": None, "quote_found": None, "codes_json": json.dumps([code] if code else []),
            "seconds": seconds, "reused": int(reused), "answer_key": key, "created_at": int(time.time()),
        }
        if answer is not None:
            outcome = verdicts.decide(row.flag, answer, row.text)
            record.update(verdict=outcome.verdict, dispute_type=outcome.dispute_type,
                          comparison=outcome.comparison, category=answer["category"], quote=outcome.quote,
                          reason=answer["reason"], unsure=int(answer["unsure"]),
                          quote_found=int(outcome.quote_found), codes_json=json.dumps(list(outcome.codes)))
        cache = None if answer is None or reused else json.dumps(answer, ensure_ascii=False)
        self.store.commit_result(record, cache)

    def run_round(self, round_id: str, limit: int | None = None) -> str:
        """Work through pending rows. Returns the round status: complete, paused or stopped_early, or the status
        another process gave it while it ran (blocked: a new version was promoted)."""
        round_row = self.store.round(round_id)
        language = language_for_version(self.store.batch(round_row["batch_id"])["language"],
                                        round_row["prompt_version"])
        if language is None:
            raise RoundMismatch("the prompt changed since this round was planned; plan a new round")
        digest = self._wait_for_digest(round_id)
        if digest is None:
            self.store.set_round_status(round_id, "paused")
            return "paused"
        if digest != round_row["model_digest"] or self.model.name != round_row["model"]:
            raise RoundMismatch("the model changed since this round was planned; plan a new round")
        if json.dumps(self.model.options(), sort_keys=True) != round_row["options_json"]:
            raise RoundMismatch("the model settings changed since this round was planned; plan a new round")
        self.store.set_round_status(round_id, "running")
        others = self.model.other_loaded()
        if others:
            self._report("other_models_loaded", ", ".join(others), round_id)

        failed_in_a_row: list[int] = []
        unreachable = 0
        processed = 0
        failures = 0  # failed tries count too: a run where everything fails must also stop early
        checked_at = 0
        gates = self.gates or checks.load_gates()
        total = sum(self.store.task_counts(round_id).values())
        self.heartbeat({"state": "processing", "round": round_id, **self.store.task_counts(round_id),
                        "total": total})
        while True:
            # Retired while it ran (promote blocks the old version's rounds from another process):
            # stop after the row in progress and keep that status, never mark it complete.
            now = self.store.round(round_id)["status"]
            if now != "running":
                self.heartbeat({"state": "round_retired", "round": round_id, "status": now})
                return now
            # Stop as soon as errors pile up, not after the whole batch has been processed with them.
            if processed + failures - checked_at >= gates["early_check_every"]:
                checked_at = processed + failures
                problems = checks.running_problems(self.store, round_id, gates)
                if problems and self.store.next_task(round_id) is not None:
                    return self._stop_early(round_id, problems)
            held = order.held_batches(self.store, self.settings)  # paused jobs (cheap when there are none)
            if self.stop() or (limit is not None and processed >= limit) or self._language_paused(language.code) \
                    or round_row["batch_id"] in held \
                    or self.store.outranked(round_row, control.paused_languages(self.settings), held):
                if self.store.next_task(round_id) is None:
                    break
                self.store.set_round_status(round_id, "paused")
                return "paused"
            task = self.store.next_task(round_id)
            if task is None:
                break
            row = self.store.row(round_row["batch_id"], task["row_no"])

            code = self._unassessable(row.text)
            if code:
                self._save(round_row, row, code=code)
                processed += 1
                continue

            prompt = language.build(row.text)
            key = self._answer_key(digest, language.prompt_version, prompt)
            if not round_row["fresh"]:
                cached = self.store.cached_answer(key)
                if cached is not None:
                    self._save(round_row, row, answer=cached, key=key, reused=True)
                    processed += 1
                    continue

            if not self.guard.wait_until_safe(self.model.unload,
                                              lambda kind, detail: self._report(kind, detail, round_id),
                                              self.stop):
                continue
            try:
                reset_seconds = self.model.reset(language.fixed_part)
                answer, seconds = self.model.generate(prompt)
                seconds += reset_seconds
                if len(answer["reason"]) > CONDENSE_OVER_CHARS:
                    answer, extra = self._shorten(row.text, answer)
                    seconds += extra
            except ModelUnavailable as exc:
                if not self.model.healthy():
                    # The server is the problem: wait for it, and count nothing against the row.
                    if unreachable == 0:
                        self._report("model_unreachable", str(exc), round_id)
                    self.heartbeat({"state": "waiting_for_model", "round": round_id})
                    self.sleep(_BACKOFF[min(unreachable, len(_BACKOFF) - 1)])
                    unreachable += 1
                    continue
                failures += 1
                self._count_failure(round_id, task, str(exc), failed_in_a_row, language)
                continue
            except ModelOutputError as exc:
                failures += 1
                self._count_failure(round_id, task, str(exc), failed_in_a_row, language)
                continue
            if unreachable:
                self._report("model_back", f"after {unreachable} waits", round_id)
                unreachable = 0
            failed_in_a_row.clear()
            self._save(round_row, row, answer=answer, key=key, seconds=round(seconds, 2))
            processed += 1
            counts = self.store.task_counts(round_id)
            self.heartbeat({"state": "processing", "round": round_id, "done": counts["done"],
                            "failed": counts["failed"], "total": total})
            if processed % 50 == 0:
                log.info("round %s: %d of %d done, %d failed", round_id, counts["done"], total,
                         counts["failed"])
        self.store.set_round_status(round_id, "complete")
        self.heartbeat({"state": "round_complete", "round": round_id, **self.store.task_counts(round_id)})
        return "complete"

    def _language_paused(self, code: str) -> bool:
        paused = control.paused_languages(self.settings)
        return code in paused or "*" in paused

    def _stop_early(self, round_id: str, problems: list[str]) -> str:
        """Not resumed automatically: the same code would keep producing the same errors."""
        self.store.set_round_status(round_id, "stopped_early")
        self._report("stopped_early", "; ".join(problems), round_id)
        self.heartbeat({"state": "stopped_early", "round": round_id, "problems": problems})
        return "stopped_early"

    def _shorten(self, post: str, answer: dict) -> tuple[dict, float]:
        """A short explanation for delivery. The category stays; the long text is kept for audit.

        The model does not always keep to the length asked for, so a still-long result is shortened once
        more from its own text. If that fails too the row fails; it is never delivered clipped.
        """
        short, seconds = answer["reason"], 0.0
        for _ in range(2):
            short, took = self.model.condense(post, answer["category"], short)
            seconds += took
            if _complete_and_short(short):
                return {**answer, "reason": short, "analysis": answer["reason"]}, seconds
        raise ModelOutputError("short explanation is still too long or cut off after two tries")

    def _wait_for_digest(self, round_id: str) -> str | None:
        waits = 0
        while not self.stop():
            try:
                return self.model.digest()
            except ModelUnavailable as exc:
                if waits == 0:
                    self._report("model_unreachable", str(exc), round_id)
                self.heartbeat({"state": "waiting_for_model", "round": round_id})
                self.sleep(_BACKOFF[min(waits, len(_BACKOFF) - 1)])
                waits += 1
        return None

    def _model_still_works(self, language) -> bool:
        try:
            self.model.generate(language.build(CANARY_POST))
        except (ModelUnavailable, ModelOutputError):
            return False
        return True

    def _count_failure(self, round_id: str, task, error: str, failed_in_a_row: list[int], language) -> None:
        give_up = task["attempts"] + 1 >= self.settings.max_attempts
        self.store.record_attempt(round_id, task["row_no"], error, give_up)
        log.warning("round %s row %d attempt %d failed: %s", round_id, task["row_no"],
                    task["attempts"] + 1, error)
        if not give_up:
            self.sleep(2)
            return
        failed_in_a_row.append(task["row_no"])
        if len(failed_in_a_row) >= self.settings.breaker_failures:
            if self._model_still_works(language):
                # Hard rows, not a broken system. Without this, repeatable answers would make the same
                # rows trip the breaker on every retry and block everything behind them.
                self._report("hard_rows", f"{len(failed_in_a_row)} rows in a row failed; model works", round_id)
                failed_in_a_row.clear()
                return
            self.store.reset_tasks(round_id, failed_in_a_row)
            self.store.set_round_status(round_id, "paused")
            self._report("breaker_open", f"{len(failed_in_a_row)} rows failed in a row: {error}", round_id)
            raise SystemFault(f"{len(failed_in_a_row)} rows failed in a row; last error: {error}")
