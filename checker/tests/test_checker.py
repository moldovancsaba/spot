"""Tests that need no model. Run: .venv/bin/python -m unittest discover -s checker/tests -t ."""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import logging
import os
import plistlib
import tempfile
from collections import Counter
import unittest
from dataclasses import replace
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from checker import checks as checks_module
from checker import export as export_module
from checker import appdata, control, jobs, sheets, taxonomy, trust, verdict
from checker.config import ModelSettings, Settings
from checker.engine import Engine, RoundMismatch, SystemFault
from checker import client as client_module
from checker import formats as formats_module
from checker.export import (DETAIL_COLUMNS, DETAIL_KEYS, REPORT_COLUMNS, checks_path, details_path, evidence_path,
                            finalize_round, internal_report_path, row_hash, verify_original_columns)
from checker.guard import Memory, MemoryGuard
from checker.intake import IntakeError, file_sha256, read_sheet
from checker.memwatch import MemoryWatch
from checker.model import ModelOutputError, ModelUnavailable, parse_answer
from checker.prompt import BASE, SCHEMA, TAIL, condense_prompt, load_language
from checker.service import Service, add_file
from checker.snapshot import snapshot, state_of, worker_running
from checker.store import Store

logging.getLogger("checker").addHandler(logging.NullHandler())
logging.getLogger("checker").propagate = False


def make_sheet(path: Path, header, rows) -> Path:
    book = Workbook()
    sheet = book.active
    sheet.append(header)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    book.save(path)
    return path


def write_register(path: Path) -> None:
    """The stand-in model under every role: version 1 with digest-a, version 2 with digest-b."""
    entries = [{"version": 1, "model": "fake:1", "digest": "digest-a", "since": "2026-12-01"},
               {"version": 2, "model": "fake:1", "digest": "digest-b", "since": "2026-12-02"}]
    path.write_text(json.dumps({"roles": {name: entries for name in
                                          ("The Judge", "The Cleaner", "The Shortener", "The Healer")}}))


class FakeModel:
    """Answers from the post text: '[Category]' in the text picks the category; every answer is distinct."""

    name = "fake:1"

    def __init__(self):
        self.calls = []
        self.script = []          # exceptions or answers to use first, in order
        self.poison = None        # posts containing this always get an unusable answer
        self.bad_quote = None     # posts containing this get a quote that is not in the post
        self.condensed = []
        self.resets = []
        self.short_reason = None
        self.first_short = None
        self.is_healthy = True
        self.digest_value = "digest-a"
        self.reason = None
        self.unloaded = 0

    def options(self):
        return {"temperature": 0, "top_k": 1}

    def digest(self):
        return self.digest_value

    def healthy(self):
        return self.is_healthy

    def other_loaded(self):
        return []

    def unload(self):
        self.unloaded += 1

    def generate(self, prompt):
        self.calls.append(prompt)
        if self.script:
            step = self.script.pop(0)
            if isinstance(step, Exception):
                raise step
        post = json.loads(prompt[prompt.rindex("POST (JSON string): ") + len("POST (JSON string): "):])
        if self.poison and self.poison in post:
            raise ModelOutputError("answer was cut off before it finished")
        category = next((c for c in taxonomy.CATEGORIES if f"[{c}]" in post), taxonomy.CLEAN)
        reason = self.reason or f"Reason about {hashlib.sha256(post.encode()).hexdigest()[:12]}."
        quote = "words the post never said at all" if self.bad_quote and self.bad_quote in post else post[:20]
        if "[long]" in post:
            reason = "Thinking aloud about this. " * 30
        return {"quote": quote, "reason": reason, "category": category, "unsure": "[?]" in post}, 0.1


    def reset(self, fixed_part):
        self.resets.append(len(self.calls))
        return 0.0

    def condense(self, post, category, notes):
        self.condensed.append((post, category, notes))
        if self.first_short and len(self.condensed) == 1:
            return self.first_short, 0.05
        return self.short_reason or f"Short: {hashlib.sha256(post.encode()).hexdigest()[:12]}.", 0.05


class SafeGuard:
    def wait_until_safe(self, *_):
        return True


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.settings = replace(Settings(), data_dir=self.dir / "data", box_dir=self.dir / "box",
                                model_register=self.dir / "model_versions.json")
        write_register(self.settings.model_register)
        self.store = Store(self.settings.db_path)
        self.model = FakeModel()
        # early stopping is switched off here so each end-of-batch check can be seen; EarlyStopTests use it
        late_only = {**checks_module.load_gates(), "early_check_min_rows": 10**9}
        self.engine = Engine(self.store, self.model, self.settings, SafeGuard(), sleep=lambda _: None,
                             gates=late_only)
        # the packs record the real tested model; here the fake model stands in for it
        real = checks_module.load_language

        def as_if_tested(code):
            language = real(code)
            tested = {"model": FakeModel.name, "digest": "digest-a",
                      "prompt_version": language.prompt_version, "options": {"top_k": 1}}
            return replace(language, tested_with=tested)

        checks_module.load_language = as_if_tested
        self.addCleanup(setattr, checks_module, "load_language", real)
        # the client file reads the same language pack: it too must see the stand-in model as the tested one
        client_module.load_language = as_if_tested
        self.addCleanup(setattr, client_module, "load_language", real)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def batch(self, rows, header=("Item number", "Post text", "Category"), name="s.xlsx", language="de"):
        path = make_sheet(self.dir / name, list(header), rows)
        batch_id, _ = add_file(self.store, self.settings, path, language)
        return batch_id

    def run_new_round(self, batch_id, **kwargs):
        round_id = self.engine.plan_round(batch_id, **kwargs)
        self.engine.run_round(round_id)
        return round_id

    def result_count(self):
        return self.store.db.execute("SELECT COUNT(*) FROM results").fetchone()[0]


class PromptTests(unittest.TestCase):
    def test_german_prompt_is_the_recorded_tested_prompt(self):
        # the prompt in use is the tested one or one the owner released (with its record in the pack)
        language = load_language("de")
        recorded = [language.tested_with["prompt_version"]] + [r["prompt_version"] for r in language.released or []]
        self.assertIn(language.prompt_version, recorded)
        self.assertEqual(language.build("Hallo"), BASE + TAIL + '"Hallo"')

    def test_quote_and_reason_are_capped(self):
        self.assertEqual(SCHEMA["properties"]["quote"]["maxLength"], 900)
        self.assertEqual(SCHEMA["properties"]["reason"]["maxLength"], 1500)
        self.assertEqual(list(SCHEMA["properties"]), ["quote", "reason", "category", "unsure"])

    def test_braces_in_a_post_stay_literal_in_the_short_explanation_prompt(self):
        text = condense_prompt("see {category} {notes}", "Anti-Israel", "n {post}")
        self.assertIn('"see {category} {notes}"', text)
        self.assertEqual(text.count("Anti-Israel"), 1)

    def test_prompt_never_contains_their_flag(self):
        self.assertNotIn("their flag", (BASE + TAIL).lower())

    def test_only_loopback_model_server(self):
        with self.assertRaises(ValueError):
            ModelSettings(url="http://example.com:11434")

    def test_repeatable_settings(self):
        options = ModelSettings().options()
        self.assertEqual((options["temperature"], options["top_k"]), (0.0, 1))


class LanguageLayerTests(unittest.TestCase):
    """Shared core + language notes + country notes, each language pinned to the core it was checked with."""

    def test_hungarian_has_its_own_layers_and_label(self):
        hu = load_language("hu")
        self.assertRegex(hu.prompt_version, r"^p8-hu\d+-[0-9a-f]{12}$")  # the notes label changes with each version
        notes = hu.prompt_notes
        self.assertLess(notes.index("Language notes (Hungarian)"), notes.index("Country notes (Hungary)"))
        self.assertEqual(hu.build("Szia"), BASE + notes + TAIL + '"Szia"')
        self.assertTrue(hu.tested)
        self.assertTrue(hu.released)
        self.assertNotEqual(hu.prompt_version, load_language("de").prompt_version)

    def test_german_has_no_notes_and_keeps_its_label(self):
        de = load_language("de")
        self.assertEqual((de.core, de.notes_label, de.prompt_notes), ("p8", "", ""))
        self.assertRegex(de.prompt_version, r"^p8-[0-9a-f]{12}$")

    def _package(self, pack: dict, core_text: str | None = None) -> Path:
        import checker.prompt as prompt_module
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "languages").mkdir()
        (root / "languages" / "xx.json").write_text(json.dumps(pack), encoding="utf-8")
        if core_text is not None:
            (root / "prompts" / "core").mkdir(parents=True)
            (root / "prompts" / "core" / "p0.txt").write_text(core_text, encoding="utf-8")
        old = prompt_module.PACKAGE
        prompt_module.PACKAGE = root
        self.addCleanup(setattr, prompt_module, "PACKAGE", old)
        return root

    def test_a_language_pinned_to_an_older_core_keeps_judging_with_it(self):
        self._package({"code": "xx", "name": "X", "tested": False, "core": "p0"}, core_text="OLD CORE\n")
        language = load_language("xx")
        self.assertTrue(language.build("a").startswith("OLD CORE\n"))
        self.assertTrue(language.prompt_version.startswith("p0-"))

    def test_notes_need_a_label(self):
        root = self._package({"code": "xx", "name": "X", "tested": False, "notes": ["n.txt"]})
        (root / "n.txt").write_text("Language notes (X).", encoding="utf-8")
        with self.assertRaises(ValueError):
            load_language("xx")


class TaxonomyTests(unittest.TestCase):
    def test_every_spelling_seen_in_the_german_sheet(self):
        seen = ["Not-Antisemitic", "Anti-Israel", "not-antisemitic", "anti-israel", "Structural Antisemitism",
                "Not- Antisemitic", "Conspiracy Theories", "Classical Antisemitism", "Holocaust Denial",
                "Anti-Judaism", "conspiracy theories", "classical antisemitism", "holocaust denial",
                "structural antisemitism", "anti-judaism", "Not-antisemitic", "Classical Antisemitic"]
        for raw in seen:
            self.assertEqual(taxonomy.read_flag(raw).status, "ok", raw)

    def test_old_name_is_marked(self):
        flag = taxonomy.read_flag("Structural Antisemitism")
        self.assertEqual((flag.category, flag.note), ("Latent Antisemitism", taxonomy.OLD_NAME_NOTE))

    def test_hungarian_names_blank_and_unknown(self):
        self.assertEqual(taxonomy.read_flag("Látens").category, "Latent Antisemitism")
        self.assertEqual(taxonomy.read_flag("Holokauszttagadás").category, "Holocaust Denial")
        self.assertEqual(taxonomy.read_flag("  ").status, "blank")
        self.assertEqual(taxonomy.read_flag("spam").status, "unrecognised")


class VerdictTests(unittest.TestCase):
    def decide(self, raw, category, unsure=False, quote="the words"):
        answer = {"category": category, "unsure": unsure, "quote": quote, "reason": "r"}
        return verdict.decide(taxonomy.read_flag(raw), answer, "Here are  The Words in a post")

    def test_matrix(self):
        self.assertEqual(self.decide("Anti-Israel", "Anti-Israel").verdict, "confirm")
        self.assertEqual(self.decide("Anti-Israel", "Not Antisemitic").dispute_type, verdict.WE_CLEAN)
        self.assertEqual(self.decide("not-antisemitic", "Anti-Israel").dispute_type, verdict.WE_ANTISEMITIC)
        self.assertEqual(self.decide("Anti-Israel", "Anti-Judaism").dispute_type, verdict.OTHER_CATEGORY)
        self.assertEqual(self.decide("", "Anti-Judaism").verdict, "no_flag")

    def test_doubt_beats_agreement_and_keeps_the_comparison(self):
        for outcome in (self.decide("Anti-Israel", "Anti-Israel", unsure=True),
                        self.decide("Anti-Israel", "Anti-Israel", quote="not there")):
            self.assertEqual((outcome.verdict, outcome.comparison), ("unsure", "same_category"))
        self.assertEqual(self.decide("spam", "Anti-Israel").verdict, "unsure")

    def test_quote_matching(self):
        self.assertTrue(verdict.quote_in_post("„the   words“", "x The Words y"))
        self.assertFalse(verdict.quote_in_post("", "anything"))
        self.assertFalse(verdict.quote_in_post("other words", "the words"))

    POST = ("Es ist ein Ruf. Als Teil einer Gewalt, verankert in System und Macht. Wir fordern kein Ende. "
            "Das Apartheidsystem muss enden! Es waren 6 Millionen. Er ist unschuldig, sagt Merz und mahnt.")

    def test_real_passages_joined_in_order_are_accepted_and_marked(self):
        got = verdict.ground_quote("Als Teil einer Gewalt... Das Apartheidsystem muss enden", self.POST)
        self.assertEqual((got[0], got[2]), (True, verdict.JOINED_NOTE))
        for bad in ("Das Apartheidsystem muss enden ... Als Teil einer Gewalt",  # wrong order
                    "Ruf ... Macht",                                              # single words
                    "Als Teil einer Gewalt ... das ist frei erfunden"):           # one part invented
            self.assertFalse(verdict.ground_quote(bad, self.POST)[0], bad)

    def test_spelling_fix_is_replaced_by_the_posts_own_words(self):
        got = verdict.ground_quote("Das Apartheidssystem muss enden!", self.POST)
        self.assertEqual(got, (True, "Das Apartheidsystem muss enden", verdict.ALIGNED_NOTE))
        got = verdict.ground_quote("Als Teil einer Gewalt verankert in System", self.POST)  # comma dropped
        self.assertEqual(got[1], "Als Teil einer Gewalt, verankert in System")

    def test_changes_of_meaning_are_not_spelling(self):
        for bad in ("Dies ist ein Ruf. Als Teil",          # another word
                    "Wir fordern keine Ende",              # negation touched
                    "Es waren 5 Millionen. Er",            # number changed
                    "Er ist schuldig, sagt Merz",          # un- removed
                    "Wir fordern ein Ende",                # negation removed
                    "Das Apartheidsystem muss sofort enden",  # word added
                    "Das System muss enden"):              # different word
            self.assertFalse(verdict.ground_quote(bad, self.POST)[0], bad)

    # text copied from LinkedIn: a label on its own line before each hashtag
    COPIED = ("Sie nannten es neu, doch es ist immer noch hashtag\n#Palaestina, sagt die Rednerin laut. "
              "Frieden in hashtag\n#Berlin und hashtag\n#Bonn jetzt.")

    def test_a_copied_hashtag_label_does_not_make_a_quote_unbacked(self):
        quote = "es ist immer noch #Palaestina, sagt die Rednerin"
        self.assertFalse(verdict.ground_quote(quote, self.COPIED)[0])
        self.assertEqual(verdict.ground_in_post(quote, self.COPIED), (True, quote, (verdict.LABEL_NOTE,)))
        joined = "es ist immer noch #Palaestina ... Frieden in #Berlin und #Bonn"
        got = verdict.ground_in_post(joined, self.COPIED)
        self.assertEqual((got[0], got[2]), (True, (verdict.JOINED_NOTE, verdict.LABEL_NOTE)))
        outcome = verdict.decide(taxonomy.read_flag("Anti-Israel"),
                                 {"category": "Anti-Israel", "unsure": False, "quote": quote, "reason": "r."},
                                 self.COPIED)
        self.assertEqual((outcome.verdict, outcome.codes), ("confirm", (verdict.LABEL_NOTE,)))

    def test_ignoring_the_label_allows_nothing_else(self):
        for bad in ("es ist immer noch #Palaestina, sagt laut",             # words dropped without marking it
                    "es ist nicht mehr #Palaestina, sagt die Rednerin",     # meaning changed
                    "Frieden in #Berlin und #Hamburg jetzt"):               # invented
            self.assertFalse(verdict.ground_in_post(bad, self.COPIED)[0], bad)
        for own_words in ("Alle posten unter dem Hashtag #Frieden heute Abend",
                          "Alle posten unter dem hashtag #Frieden heute Abend",
                          "Alle posten unter dem Hashtag\n#Frieden heute Abend"):
            got = verdict.ground_in_post("posten unter dem #Frieden heute Abend", own_words)
            self.assertFalse(got[0], own_words)

    def test_a_failed_quote_is_delivered_as_the_model_wrote_it(self):
        bad = "etwas ganz anderes hashtag\n#Bonn gesagt"
        self.assertEqual(verdict.ground_in_post(bad, self.COPIED), (False, bad, ()))

    def test_a_complete_wordy_reason_is_not_marked_as_cut(self):
        answer = {"category": "Anti-Israel", "unsure": False, "quote": "the words",
                  "reason": "A complete but wordy explanation. " * 16}  # 544 characters, delivered whole
        outcome = verdict.decide(taxonomy.read_flag("Anti-Israel"), answer, "here are the words")
        self.assertEqual((outcome.verdict, outcome.codes), ("confirm", ()))

    def test_bad_answers_are_rejected(self):
        for text in ("", "[]", '{"category":"x"}',
                     '{"category":"Anti-Israel","quote":"q","reason":" ","unsure":false}',
                     '{"category":"Anti-Israel","quote":"q","reason":"r","unsure":"no"}'):
            with self.assertRaises(ModelOutputError):
                parse_answer(text)


class IntakeTests(Base):
    def test_their_flag_is_kept_in_both_known_layouts(self):
        for header in (("Item number", "Post text", "Category"), ("ID", "text", "flag", "keywords", "link")):
            values = [1, "Hallo", "Anti-Israel", "k", "http://x"][: len(header)]
            sheet = read_sheet(make_sheet(self.dir / "a.xlsx", list(header), [values]))
            self.assertEqual((sheet.rows[0].their_raw, sheet.rows[0].flag.category),
                             ("Anti-Israel", "Anti-Israel"))

    def test_missing_flag_column_is_reported_and_missing_text_refused(self):
        sheet = read_sheet(make_sheet(self.dir / "b.xlsx", ["ID", "text"], [[1, "x"]]))
        self.assertIn("NO_FLAG_COLUMN", sheet.warnings)
        with self.assertRaises(IntakeError):
            read_sheet(make_sheet(self.dir / "c.xlsx", ["ID", "Category"], [[1, "x"]]))

    def test_same_file_is_one_batch(self):
        path = make_sheet(self.dir / "d.xlsx", ["ID", "text", "Category"], [[1, "x", ""]])
        first = add_file(self.store, self.settings, path, "de")
        second = add_file(self.store, self.settings, path, "de")
        self.assertEqual((first[0], True, False), (second[0], first[1], second[1]))


class EngineTests(Base):
    ROWS = [[1, "post one [Anti-Israel]", "Anti-Israel"], [2, "post two", "Anti-Israel"],
            [3, "post three [Anti-Judaism]", "Not-Antisemitic"], [4, "   ", "Anti-Israel"],
            [5, "post one [Anti-Israel]", "Not-Antisemitic"]]

    def test_verdicts_reuse_and_empty_text(self):
        batch = self.batch(self.ROWS)
        self.run_new_round(batch)
        got = {n: r["verdict"] for n, r in self.store.latest_results(batch).items()}
        self.assertEqual(got, {2: "confirm", 3: "dispute", 4: "dispute", 5: "not_assessed", 6: "dispute"})
        self.assertEqual(len(self.model.calls), 3)  # empty row not sent; identical post asked once
        self.assertEqual(self.store.latest_results(batch)[6]["reused"], 1)
        self.assertTrue(all("Not-Antisemitic" not in call for call in self.model.calls))

    def test_server_down_waits_and_fails_nothing(self):
        batch = self.batch(self.ROWS[:2])
        self.model.script = [ModelUnavailable("down")] * 20
        self.model.is_healthy = False
        round_id = self.run_new_round(batch)
        self.assertEqual(self.store.task_counts(round_id), {"pending": 0, "done": 2, "failed": 0})

    def test_bad_row_fails_after_three_tries_without_a_result(self):
        batch = self.batch(self.ROWS[:2])
        self.model.script = [ModelOutputError("bad")] * 3
        round_id = self.run_new_round(batch)
        self.assertEqual(self.store.task_counts(round_id), {"pending": 0, "done": 1, "failed": 1})
        self.assertEqual(self.result_count(), 1)

    def test_many_failures_in_a_row_stop_the_batch_and_keep_rows_pending(self):
        batch = self.batch([[i, f"post {i}", ""] for i in range(10)])
        self.model.script = [ModelUnavailable("HTTP 500")] * 100  # server answers, model always breaks
        round_id = self.engine.plan_round(batch)
        with self.assertRaises(SystemFault):
            self.engine.run_round(round_id)
        self.assertEqual(self.store.task_counts(round_id), {"pending": 10, "done": 0, "failed": 0})
        self.assertEqual(self.result_count(), 0)

    def test_a_run_of_hard_rows_does_not_block_the_queue(self):
        batch = self.batch([[i, f"post {i}" + (" [poison]" if i < 7 else ""), ""] for i in range(10)])
        self.model.poison = "[poison]"
        round_id = self.run_new_round(batch)
        self.assertEqual(self.store.task_counts(round_id), {"pending": 0, "done": 3, "failed": 7})
        self.assertEqual(self.store.round(round_id)["status"], "complete")

    def test_long_reasoning_is_shortened_for_delivery_without_changing_the_category(self):
        batch = self.batch([[1, "a [long] [Anti-Judaism] post", "Anti-Israel"], [2, "b short post", ""]])
        self.run_new_round(batch)
        latest = self.store.latest_results(batch)
        self.assertEqual((latest[2]["category"], latest[2]["reason"][:6]), ("Anti-Judaism", "Short:"))
        self.assertIn("EXPLANATION_SHORTENED_FROM_LONG_REASONING", latest[2]["codes_json"])
        self.assertEqual([c[1] for c in self.model.condensed], ["Anti-Judaism"])
        saved = self.store.cached_answer(latest[2]["answer_key"])
        self.assertTrue(saved["analysis"].startswith("Thinking aloud"))

    def test_a_still_long_explanation_is_shortened_again(self):
        self.model.first_short = "z" * 471
        batch = self.batch([[1, "a [long] post", ""]])
        self.run_new_round(batch)
        self.assertEqual(len(self.model.condensed), 2)
        self.assertEqual(self.model.condensed[1][2], "z" * 471)
        self.assertLessEqual(len(self.store.latest_results(batch)[2]["reason"]), 400)

    def test_an_explanation_that_stays_long_is_never_delivered(self):
        self.model.short_reason = "y" * 401
        batch = self.batch([[1, "a [long] post", ""]])
        round_id = self.run_new_round(batch)
        self.assertEqual(self.store.task_counts(round_id)["failed"], 1)
        self.assertEqual(self.result_count(), 0)

    def test_heartbeat_does_not_stay_busy_after_a_round_of_reused_answers(self):
        beats = []
        self.engine.heartbeat = beats.append
        batch = self.batch(self.ROWS[:2])
        self.run_new_round(batch)
        self.run_new_round(batch)  # every answer reused, no model call
        self.assertEqual((beats[-1]["state"], beats[-1]["round"][-2:]), ("round_complete", "r2"))

    def test_cache_is_reset_before_every_post_sent_to_the_model(self):
        self.run_new_round(self.batch(self.ROWS))
        self.assertEqual(self.model.resets, [0, 1, 2])

    def test_a_clipped_explanation_is_never_delivered(self):
        self.model.short_reason = "A short text that stops under the IHRA"
        round_id = self.run_new_round(self.batch([[1, "a [long] post", ""]]))
        self.assertEqual((self.result_count(), self.store.task_counts(round_id)["failed"]), (0, 1))

    def test_stop_and_resume_gives_each_row_exactly_one_result(self):
        batch = self.batch([[i, f"post {i}", ""] for i in range(8)])
        round_id = self.engine.plan_round(batch)
        self.assertEqual(self.engine.run_round(round_id, limit=3), "paused")
        self.assertEqual(self.engine.run_round(round_id), "complete")
        self.assertEqual((self.result_count(), len(self.model.calls)), (8, 8))

    def test_crash_while_saving_leaves_no_half_row(self):
        batch = self.batch(self.ROWS[:2])
        round_id = self.engine.plan_round(batch)
        self.store.db.execute("CREATE TRIGGER boom BEFORE UPDATE ON tasks WHEN NEW.status='done' "
                              "BEGIN SELECT RAISE(ABORT,'boom'); END")
        with self.assertRaises(Exception):
            self.engine.run_round(round_id)
        self.assertEqual((self.result_count(), self.store.task_counts(round_id)["pending"]), (0, 2))

    def test_results_cannot_be_changed_or_removed(self):
        self.run_new_round(self.batch(self.ROWS[:1]))
        for sql in ("UPDATE results SET verdict='confirm'", "DELETE FROM results"):
            with self.assertRaises(Exception):
                self.store.db.execute(sql)

    def test_later_round_adds_history_and_newest_wins(self):
        batch = self.batch(self.ROWS)
        self.run_new_round(batch)
        before = len(self.model.calls)
        self.run_new_round(batch, selector="disputes", fresh=True)
        self.assertEqual(len(self.model.calls) - before, 3)
        latest = self.store.latest_results(batch)
        self.assertEqual({latest[n]["round_no"] for n in (3, 4, 6)}, {2})
        self.assertEqual(latest[2]["round_no"], 1)
        self.assertEqual(self.result_count(), 8)

    def test_changed_model_blocks_the_round(self):
        batch = self.batch(self.ROWS[:1])
        round_id = self.engine.plan_round(batch)
        self.model.digest_value = "digest-b"
        with self.assertRaises(RoundMismatch):
            self.engine.run_round(round_id)

    def test_too_long_post_is_reported_not_truncated(self):
        batch = self.batch([[1, "a" * 16001, "Anti-Israel"]])
        self.run_new_round(batch)
        result = self.store.latest_results(batch)[2]
        self.assertEqual((result["verdict"], json.loads(result["codes_json"])),
                         ("not_assessed", ["POST_TOO_LONG"]))
        self.assertEqual(self.model.calls, [])


class EarlyStopTests(Base):
    def setUp(self):
        super().setUp()
        self.engine = Engine(self.store, self.model, self.settings, SafeGuard(), sleep=lambda _: None)

    def test_stops_as_soon_as_errors_pile_up(self):
        self.model.bad_quote = "post"
        batch = self.batch([[i, f"post {i}", "Not-Antisemitic"] for i in range(200)])
        round_id = self.engine.plan_round(batch)
        self.assertEqual(self.engine.run_round(round_id), "stopped_early")
        self.assertEqual(self.store.task_counts(round_id)["done"], 50)
        self.assertEqual(len(self.store.unfinished_rounds()), 0)  # not resumed by itself

    def test_rambling_that_cannot_be_shortened_stops_the_run(self):
        self.model.reason = "x" * 601
        self.model.short_reason = "y" * 601  # even the shortening step rambles
        rows = [[i, f"post {i}", "Not-Antisemitic"] for i in range(60)]
        round_id = self.engine.plan_round(self.batch(rows))
        self.assertEqual(self.engine.run_round(round_id), "stopped_early")

    def test_retries_stop_the_run(self):
        batch = self.batch([[i, f"post {i}", ""] for i in range(60)])
        original, seen = self.model.generate, set()

        def flaky(prompt):
            if prompt not in seen and len(seen) % 4 == 0:
                seen.add(prompt)
                raise ModelOutputError("answer was cut off before it finished")
            seen.add(prompt)
            return original(prompt)

        self.model.generate = flaky
        round_id = self.engine.plan_round(batch)
        self.assertEqual(self.engine.run_round(round_id), "stopped_early")
        self.assertLess(self.store.task_counts(round_id)["done"], 60)  # stopped at the first check after 50 rows

    def test_copies_of_one_post_with_different_links_may_share_a_reason(self):
        # 2026-12-03: six copies of one campaign post, differing only in their links, stopped a round
        self.model.reason = "The author calls Israel a land thief, which delegitimises it."
        rows = [[i, f"Same campaign message https://t.co/x{i}", "Anti-Israel"] for i in range(60)]
        round_id = self.engine.plan_round(self.batch(rows))
        self.assertEqual(self.engine.run_round(round_id), "complete")
        report = checks_module.evaluate(self.store, round_id)
        self.assertEqual(next(c for c in report["checks"] if c["name"] == "reasons_are_not_stock_text")["status"], "pass")

    def test_one_reason_for_many_different_posts_still_stops_the_run(self):
        self.model.reason = "The author calls Israel a land thief, which delegitimises it."
        rows = [[i, f"A different message number {i} https://t.co/x{i}", "Anti-Israel"] for i in range(60)]
        round_id = self.engine.plan_round(self.batch(rows))
        self.assertEqual(self.engine.run_round(round_id), "stopped_early")
        self.assertTrue(any("the same reason used for" in p for p in checks_module.running_problems(self.store, round_id)))

    def test_one_unlucky_row_does_not_stop_a_healthy_run(self):
        self.model.bad_quote = "[bad]"
        rows = [[i, f"post {i}" + (" [bad]" if i == 3 else ""), "Not-Antisemitic"] for i in range(60)]
        round_id = self.engine.plan_round(self.batch(rows))
        self.assertEqual(self.engine.run_round(round_id), "complete")

    def test_unattended_service_leaves_a_notice(self):
        self.model.bad_quote = "post"
        self.engine.plan_round(self.batch([[i, f"post {i}", "Not-Antisemitic"] for i in range(60)]))
        service = Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None)
        service.prepare_folders()
        service.finish_rounds()
        notices = list((self.settings.box_dir / "held" / "de").glob("STOPPED_EARLY__*.json"))
        self.assertEqual(len(notices), 1)
        self.assertIn("quotes not found", notices[0].read_text())
        self.assertEqual(list((self.settings.box_dir / "out").rglob("*.xlsx")), [])


class ReportLayoutTests(Base):
    """The report keeps SPOT's established layout: other systems read it."""

    REPO = Path(export_module.__file__).resolve().parents[1]

    def old_source(self, name):
        """One value or function of the old report writer, read from its source without importing it."""
        tree = ast.parse((self.REPO / "src" / "excel_io.py").read_text(encoding="utf-8"))
        for node in tree.body:
            names = [t.id for t in getattr(node, "targets", []) if isinstance(t, ast.Name)]
            if getattr(node, "name", None) == name or name in names:
                return node
        raise AssertionError(f"{name} is not in the old report writer")

    def test_added_columns_are_the_old_ones_in_the_old_order(self):
        self.assertEqual(REPORT_COLUMNS, ast.literal_eval(self.old_source("ADDED_COLUMNS").value))

    def test_row_hash_is_the_old_one(self):
        space = {"json": json, "hashlib": hashlib}
        exec(compile(ast.Module(body=[self.old_source("stable_row_hash")], type_ignores=[]), "old", "exec"), space)
        for item, text in (("7", "Ein Beitrag \u00fcber \u201eetwas\u201c\nzweite Zeile"), ("", ""), ("a|b", '{"x": 1}')):
            self.assertEqual(row_hash(item, text), space["stable_row_hash"](item, text))

    def test_category_names_match_the_old_taxonomy(self):
        old = json.loads((self.REPO / "ssot" / "ssot.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(taxonomy.CATEGORIES), sorted(old["taxonomy"]["categories"]))
        self.assertEqual(export_module.TAXONOMY_VERSION, old["taxonomy"]["version"])
        self.assertIn(export_module.REVIEW_MODE, old["policy"]["review_modes"])

    def formatted_sheet(self):
        """A sender's own workbook: named tab, formatting, a second tab, a blank row in the middle."""
        book = Workbook()
        sheet = book.active
        sheet.title = "Minta k\u00fcldeni"
        sheet.append(["Item number", "Post text", "Category"])
        sheet["A1"].font = Font(bold=True)
        sheet.column_dimensions["B"].width = 77
        sheet.append([101, "  first post [Anti-Israel]  ", "Anti-Israel"])
        sheet.append([None, None, None])
        sheet.append([102, "second post", "Anti-Israel"])
        sheet.append([103, "third post [?]", "Anti-Israel"])
        sheet.append([104, "", "Anti-Israel"])
        book.create_sheet("Notes")["A1"] = "keep me"
        path = self.dir / "theirs.xlsx"
        book.save(path)
        return path

    def deliver_formatted(self):
        batch_id, _ = add_file(self.store, self.settings, self.formatted_sheet(), "de")
        round_id = self.run_new_round(batch_id)
        target, report = finalize_round(self.store, self.settings, round_id)
        return batch_id, round_id, target, report

    def test_their_workbook_survives_and_values_sit_on_their_rows(self):
        batch_id, round_id, target, report = self.deliver_formatted()
        self.assertEqual(next(c["status"] for c in report["checks"] if c["name"] == "original_columns_unchanged"),
                         "pass")
        book = load_workbook(internal_report_path(self.settings, "de", target))
        self.assertEqual(book.sheetnames, ["Minta k\u00fcldeni", "Notes"])
        self.assertEqual(book["Notes"]["A1"].value, "keep me")
        sheet = book.worksheets[0]
        self.assertTrue(sheet["A1"].font.bold)
        self.assertEqual(sheet.column_dimensions["B"].width, 77)
        self.assertEqual([c.value for c in sheet[1]], ["Item number", "Post text", "Category"] + REPORT_COLUMNS)
        self.assertEqual([c.value for c in sheet[3]], [None] * 27)  # their blank row stays blank

        def row(number):
            return dict(zip([c.value for c in sheet[1]], [c.value for c in sheet[number]]))

        first = row(2)
        self.assertEqual(first["Post text"], "  first post [Anti-Israel]  ")
        self.assertEqual((first["Assigned Category"], first["Raw Category"]), ("Anti-Israel", "Anti-Israel"))
        self.assertEqual(first["Model Votes"], "ollama:fake:1:Anti-Israel")
        self.assertEqual((first["Model Version"], first["Run ID"], first["Run Language"]),
                         ("ollama:fake:1", round_id, "de"))
        self.assertTrue(first["Explanation / Reasoning"])
        self.assertEqual(first["Row Hash"], row_hash("101", "first post [Anti-Israel]"))
        self.assertEqual((first["Review Required"], first["Taxonomy Version"], first["Review Mode"]),
                         ("NO", "taxonomy-v0.3", "none"))
        # nothing this system cannot honestly say is filled in
        for name in ("Consensus Tier", "Minority Report", "Fallback Events", "Judge Score", "Judge Verdict",
                     "Confidence Score", "Soft Signal Score", "Soft Signal Flags", "Soft Signal Evidence",
                     "SSOT Version"):
            self.assertIsNone(first[name], name)

        self.assertEqual(row(4)["Row Hash"], row_hash("102", "second post"))
        unsure = row(5)
        self.assertEqual(unsure["Review Required"], "YES")
        self.assertIn("MODEL_UNSURE", unsure["Flags"])
        self.assertIn("REVIEW_REQUIRED", unsure["Flags"])
        empty = row(6)  # not judged: no category is invented for it
        self.assertEqual((empty["Assigned Category"], empty["Review Required"]), (None, "YES"))
        self.assertIn("NOT_ASSESSED", empty["Flags"])

        details = list(load_workbook(details_path(self.settings, "de", target))["SPOT details"]
                       .iter_rows(values_only=True))
        by_sheet_row = {r[0]: dict(zip(details[0], r)) for r in details[1:]}
        self.assertEqual(sorted(by_sheet_row), [2, 4, 5, 6])
        for number, extra in by_sheet_row.items():
            self.assertEqual(extra["Row Hash"], row(number)["Row Hash"])
        self.assertIn(by_sheet_row[2]["SPOT Verdict"], ("confirm", "dispute", "unsure"))

    def test_the_proof_catches_values_on_the_wrong_row(self):
        batch_id, _, target, _ = self.deliver_formatted()
        book = load_workbook(internal_report_path(self.settings, "de", target))
        sheet = book.worksheets[0]
        for column in range(4, 28):
            upper, lower = sheet.cell(2, column).value, sheet.cell(4, column).value
            sheet.cell(2, column).value, sheet.cell(4, column).value = lower, upper
        wrong = self.dir / "wrong.xlsx"
        book.save(wrong)
        same, detail = verify_original_columns(self.store, batch_id, wrong)
        self.assertFalse(same)
        self.assertIn("2 rows carry the wrong row", detail)

    def test_a_second_delivery_overwrites_nothing(self):
        _, round_id, first, _ = self.deliver_formatted()
        before = first.read_bytes(), details_path(self.settings, "de", first).read_bytes()
        second, _ = finalize_round(self.store, self.settings, round_id)
        self.assertNotEqual(first.name, second.name)
        self.assertNotEqual(details_path(self.settings, "de", first), details_path(self.settings, "de", second))
        self.assertEqual((first.read_bytes(), details_path(self.settings, "de", first).read_bytes()), before)

    def test_a_changed_stored_copy_is_never_used(self):
        batch_id, round_id, _, _ = self.deliver_formatted()
        (self.settings.data_dir / "inputs" / f"{batch_id}.xlsx").write_bytes(b"something else")
        with self.assertRaises(RuntimeError):
            finalize_round(self.store, self.settings, round_id)


class GateAndExportTests(Base):
    def finish(self, rows, **kwargs):
        batch = self.batch(rows, **kwargs)
        round_id = self.run_new_round(batch)
        return finalize_round(self.store, self.settings, round_id)

    def status(self, report, name):
        return next(c["status"] for c in report["checks"] if c["name"] == name)

    def test_healthy_batch_is_delivered_with_their_columns_unchanged(self):
        when = dt.datetime(2026, 11, 30, 12, 0)
        rows = [[i, f"post {i}", "Not-Antisemitic", when, 1.5] for i in range(40)]
        rows[0][1] = '=HYPERLINK("http://x","y")'
        target, report = self.finish(rows, header=("Item number", "Post text", "Category", "When", "Score"))
        self.assertTrue(report["passed"], report["checks"])
        self.assertEqual(target.parent, self.settings.box_dir / "out" / "de")
        book = load_workbook(target)
        self.assertEqual(book.sheetnames, ["Sheet"])  # their tab, nothing added, nothing renamed
        sheet = book["Sheet"]
        header = [c.value for c in sheet[1]]
        self.assertEqual(header, ["Item number", "Post text", "Category", "When", "Score"] + client_module.COLUMNS)
        first = sheet[2]
        self.assertEqual((first[1].value, first[1].data_type), (rows[0][1], "s"))
        self.assertEqual((first[2].value, first[3].value, first[4].value), ("Not-Antisemitic", when, 1.5))
        self.assertTrue(checks_path(self.settings, "de", target).exists())
        self.assertTrue(details_path(self.settings, "de", target).exists())
        # the folder that is picked up holds the client file and its evidence record only
        self.assertEqual(sorted(p.name for p in target.parent.iterdir()), sorted([target.name, evidence_path(target).name]))
        self.assertTrue(internal_report_path(self.settings, "de", target).exists())

    def test_stock_reason_holds_the_batch(self):
        self.model.reason = "Assigned by the projected taxonomy decision procedure."
        target, report = self.finish([[i, f"post {i}", "Not-Antisemitic"] for i in range(40)])
        self.assertEqual(self.status(report, "reasons_are_not_stock_text"), "fail")
        self.assertEqual(target.parent, self.settings.box_dir / "held" / "de")

    def test_category_flood_holds_the_batch(self):
        rows = [[i, f"post {i} [{'Latent Antisemitism' if i < 20 else 'Not Antisemitic'}]", ""]
                for i in range(40)]
        _, report = self.finish(rows)
        self.assertEqual(self.status(report, "no_category_flood"), "fail")

    def test_a_new_instruction_version_is_not_compared_with_the_old_one(self):
        _, first = self.finish([[i, f"clean {i}", "Not-Antisemitic"] for i in range(40)], name="one.xlsx")
        version = first["prompt_version"]
        self.assertEqual(self.store.last_passed_report("de", "other", first["kind"], version)["prompt_version"],
                         version)
        self.assertIsNone(self.store.last_passed_report("de", "other", first["kind"], "p0-a-newer-version"))

    def test_shift_against_last_accepted_batch(self):
        self.finish([[i, f"clean {i}", "Not-Antisemitic"] for i in range(40)], name="one.xlsx")
        _, report = self.finish([[i, f"two {i} [Anti-Israel]", "Anti-Israel"] for i in range(40)],
                                name="two.xlsx")
        self.assertEqual(self.status(report, "categories_close_to_last_accepted_batch"), "fail")

    def test_missing_flag_column_and_failed_rows_hold_the_batch(self):
        _, report = self.finish([[1, "x"]], header=("ID", "text"))
        self.assertEqual(self.status(report, "their_flag_column_present"), "fail")
        self.model.script = [ModelOutputError("bad")] * 3
        _, report = self.finish([[1, "y", ""], [2, "z", ""]], name="f.xlsx")
        self.assertEqual(self.status(report, "every_row_answered"), "fail")
        self.assertFalse(report["delivered"])

    def test_updated_model_is_held(self):
        self.model.digest_value = "digest-after-an-update"
        _, report = self.finish([[1, "x", "Not-Antisemitic"]])
        self.assertEqual(self.status(report, "model_and_prompt_are_the_tested_ones"), "fail")
        self.assertFalse(report["delivered"])

    def test_owner_released_version_is_delivered_without_test_figures(self):
        # a version the owner released without the full test passes the delivery check, and its rows say
        # that no test figures exist instead of borrowing the figures of the tested version
        tested_ones = checks_module.load_language
        release = {"model": FakeModel.name, "digest": "digest-after-an-update", "options": {"top_k": 1},
                   "on": "2026-12-03", "by": "the owner", "basis": "Released for this test."}

        def with_release(code):
            language = tested_ones(code)
            return replace(language, released=[{**release, "prompt_version": language.prompt_version}])

        for module in (checks_module, client_module, export_module):
            original = module.load_language
            module.load_language = with_release
            self.addCleanup(setattr, module, "load_language", original)
        self.model.digest_value = "digest-after-an-update"
        target, report = self.finish([[i, f"post {i}", "Anti-Israel"] for i in range(3)])
        self.assertEqual(self.status(report, "model_and_prompt_are_the_tested_ones"), "pass")
        book = load_workbook(details_path(self.settings, "de", target), read_only=True)
        rows = list(book["SPOT details"].iter_rows(values_only=True))
        self.assertEqual(rows[0][-2], "SPOT Test Support")
        self.assertEqual(rows[1][-2], "not measured")  # the tested version's figures are not borrowed

    def test_german_pack_releases_only_versions_it_names(self):
        language = load_language("de")
        self.assertFalse(language.delivery_allowed(FakeModel.name, "digest-a", "p0-unknown", {"top_k": 1}))
        for record in language.released or []:
            self.assertTrue(record["basis"] and record["on"] and record["by"])
            self.assertTrue(language.delivery_allowed(record["model"], record["digest"], record["prompt_version"],
                                                      record["options"]))

    def test_untested_language_is_held(self):
        pack = Path(__file__).resolve().parents[1] / "languages" / "zz.json"
        pack.write_text(json.dumps({"code": "zz", "name": "Test", "tested": False}))
        try:
            _, report = self.finish([[1, "x", "Not-Antisemitic"]], language="zz")
        finally:
            pack.unlink()
        self.assertEqual(self.status(report, "language_tested"), "fail")
        self.assertFalse(report["delivered"])


class ServiceTests(Base):
    def service(self):
        return Service(self.engine, self.store, self.settings, stop=lambda: False,
                       sleep=lambda _: None, stable_after_s=0)

    def drop(self, language="de", name="in.xlsx", rows=None):
        folder = self.settings.box_dir / "in" / language
        folder.mkdir(parents=True, exist_ok=True)
        return make_sheet(folder / name, ["ID", "text", "Category"],
                          rows or [[i, f"post {i}", "Not-Antisemitic"] for i in range(3)])

    def test_waits_for_a_stable_file_then_processes_and_files_it(self):
        service = self.service()
        service.prepare_folders()
        path = self.drop()
        self.assertEqual(service.cycle(), 0)
        self.assertGreater(service.cycle(), 0)
        self.assertFalse(path.exists())
        self.assertTrue((self.settings.box_dir / "done" / "de" / "in.xlsx").exists())
        self.assertEqual(len(list((self.settings.box_dir / "out" / "de").glob("*.xlsx"))), 1)

    def test_bad_file_goes_to_failed_with_a_reason(self):
        service = self.service()
        service.prepare_folders()
        self.drop(language="qq")
        service.cycle()
        service.cycle()
        failed = self.settings.box_dir / "failed" / "qq"
        self.assertIn("No language pack", (failed / "in.error.txt").read_text())

    def test_finishes_work_left_by_a_stopped_process(self):
        batch = self.batch([[i, f"post {i}", ""] for i in range(4)])
        round_id = self.engine.plan_round(batch)
        self.engine.run_round(round_id, limit=2)
        service = self.service()
        service.prepare_folders()
        service.finish_rounds()
        self.assertEqual(self.result_count(), 4)
        self.assertEqual(len(self.store.rounds_awaiting_report()), 0)

    def test_model_down_when_a_file_arrives_keeps_the_file(self):
        service = self.service()
        service.prepare_folders()
        path = self.drop()
        real = self.model.digest

        def down():
            raise ModelUnavailable("down")

        self.model.digest = down
        service.cycle()
        with self.assertRaises(ModelUnavailable):
            service.cycle()
        self.assertTrue(path.exists())
        self.model.digest = real
        service.cycle()
        self.assertFalse(path.exists())
        self.assertEqual(len(self.store.batches()), 1)


class TakingTurnsTests(Base):
    """Languages share the one model: the one waiting longest goes next; a started round is finished first."""

    def plan(self, language, name):
        header = ("Item number", "Post text", "Category")
        return self.engine.plan_round(self.batch([[1, f"{name} one", "Not-Antisemitic"]], header=header,
                                                 name=f"{name}.xlsx", language=language))

    def test_languages_take_turns_in_planning_order_within_each(self):
        self.plan("de", "a"), self.plan("de", "b")
        hu1 = self.plan("hu", "c")
        # planning order as before: time planned, then round id (rounds planned in the same second)
        de1, de2 = [r["round_id"] for r in self.store.unfinished_rounds() if r["round_id"] != hu1]
        service = Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                          stable_after_s=0)
        service.finish_rounds()
        started = [e["ref"] for e in self.store.db.execute(
            "SELECT ref FROM events WHERE kind='round_status' AND detail='running' ORDER BY id")]
        self.assertEqual(started, [de1, hu1, de2])

    def test_a_started_round_is_finished_first(self):
        de1, hu1 = self.plan("de", "a"), self.plan("hu", "b")
        self.store.set_round_status(hu1, "running")
        self.store.set_round_status(hu1, "complete")
        de2 = self.plan("de", "c")
        self.store.set_round_status(de2, "paused")
        self.assertEqual(self.store.next_round()["round_id"], de2)
        self.assertEqual(self.store.next_round({de2})["round_id"], de1)

    def test_one_language_is_planning_order(self):
        self.plan("de", "a"), self.plan("de", "b")
        first, second = [r["round_id"] for r in self.store.unfinished_rounds()]
        self.assertEqual(self.store.next_round()["round_id"], first)
        self.assertEqual(self.store.next_round({first})["round_id"], second)
        self.assertIsNone(self.store.next_round({first, second}))

    def test_arabic_primary_key_column_is_the_item_id(self):
        path = make_sheet(self.dir / "ar.xlsx", ["Primary Key", "Post Text", "Keywords", "Link"],
                          [["k-7", "text", "kw", "http://x"]])
        sheet = read_sheet(path)
        self.assertEqual(sheet.columns["item_id"], 0)
        self.assertEqual(sheet.columns["text"], 1)


class LanguagePauseTests(Base):
    """One language can wait while the others go on; its started round continues where it stopped."""

    def plan(self, language, name, rows=1):
        return self.engine.plan_round(self.batch([[i, f"{name} post {i}", "Not-Antisemitic"] for i in range(rows)],
                                                 name=f"{name}.xlsx", language=language))

    def service(self):
        return Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                       stable_after_s=0)

    def test_a_paused_language_waits_and_the_others_go_on(self):
        de1, hu1 = self.plan("de", "a"), self.plan("hu", "b")
        control.pause_language(self.settings, "de", "Hungarian first")
        self.assertEqual(self.store.next_round(paused=control.paused_languages(self.settings))["round_id"], hu1)
        self.service().finish_rounds()
        self.assertEqual(self.store.round(hu1)["status"], "complete")
        self.assertEqual(self.store.round(de1)["status"], "pending")
        self.assertTrue(control.resume_language(self.settings, "de"))
        self.service().finish_rounds()
        self.assertEqual(self.store.round(de1)["status"], "complete")

    def test_a_started_round_stops_after_the_row_in_progress_and_continues_later(self):
        de1 = self.plan("de", "a", rows=4)
        calls = {"n": 0}
        real = self.model.generate

        def pause_after_two(prompt):
            calls["n"] += 1
            if calls["n"] == 2:
                control.pause_language(self.settings, "de", "Hungarian first")
            return real(prompt)

        self.model.generate = pause_after_two
        self.assertEqual(self.engine.run_round(de1), "paused")
        self.assertEqual(self.store.task_counts(de1)["done"], 2)
        control.resume_language(self.settings, "de")
        self.assertEqual(self.store.next_round()["round_id"], de1)
        self.assertEqual(self.engine.run_round(de1), "complete")
        self.assertEqual(self.store.task_counts(de1)["done"], 4)

    def test_an_unreadable_pause_file_pauses_every_language(self):
        self.plan("de", "a")
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        control.language_pause_path(self.settings).write_text("not json", encoding="utf-8")
        self.assertIn("*", control.paused_languages(self.settings))
        self.assertIsNone(self.store.next_round(paused=control.paused_languages(self.settings)))

    def test_pausing_twice_keeps_the_first_reason(self):
        control.pause_language(self.settings, "de", "first")
        self.assertEqual(control.pause_language(self.settings, "de", "second")["reason"], "first")
        self.assertFalse(control.resume_language(self.settings, "hu"))


class TrustTests(unittest.TestCase):
    TABLE = load_language("de").trust

    def support(self, verdict_name, dispute, category, measured=True):
        return trust.support(self.TABLE, verdict=verdict_name, dispute_type=dispute, category=category,
                             measured=measured)

    def test_the_strongest_dispute_type_is_marked_strong_with_its_counts(self):
        level, why = self.support("dispute", verdict.WE_CLEAN, "Not Antisemitic")
        self.assertEqual(level, "strong")
        self.assertIn("46 of 53", why)
        self.assertIn("75 of 84", why)

    def test_the_weaker_of_decision_and_category_decides(self):
        self.assertEqual(self.support("confirm", None, "Not Antisemitic")[0], "strong")
        self.assertEqual(self.support("confirm", None, "Holocaust Denial")[0], "weak")
        self.assertEqual(self.support("confirm", None, "Anti-Israel")[0], "mixed")
        self.assertEqual(self.support("dispute", verdict.OTHER_CATEGORY, "Conspiracy Theories")[0], "weak")
        self.assertEqual(self.support("dispute", verdict.WE_ANTISEMITIC, "Anti-Israel")[0], "weak")

    def test_few_cases_are_never_strong(self):
        self.assertEqual(trust.level(3, 3), "mixed")
        self.assertEqual(trust.level(19, 19), "mixed")
        self.assertEqual(trust.level(20, 20), "strong")

    def test_no_figure_is_claimed_for_untested_unsure_or_unassessed_rows(self):
        self.assertEqual(self.support("dispute", verdict.WE_CLEAN, "Not Antisemitic", False)[0], "not measured")
        self.assertEqual(self.support("unsure", None, "Not Antisemitic")[0], "SPOT unsure")
        self.assertEqual(self.support("not_assessed", None, None), ("", ""))
        self.assertEqual(trust.support(None, verdict="confirm", dispute_type=None, category="Anti-Israel",
                                       measured=True)[0], "not measured")


class OperationTests(Base):
    """What 24/7 running depends on."""

    def service(self, **kwargs):
        self.noticed = []
        service = Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                          stable_after_s=0, notify=lambda title, message: self.noticed.append(title), **kwargs)
        service.prepare_folders()
        return service

    def put(self, folder, name, rows=3, tag=""):
        target = self.settings.box_dir / folder / "de"
        target.mkdir(parents=True, exist_ok=True)
        return make_sheet(target / name, ["ID", "text", "Category"],
                          [[i, f"post {name} {tag} {i}", "Not-Antisemitic"] for i in range(rows)])

    def received(self):
        return [b["source_name"] for b in self.store.db.execute("SELECT * FROM batches ORDER BY rowid")]

    def test_a_pause_stops_the_engine_and_survives_a_new_process(self):
        self.engine.stop = lambda: control.read_pause(self.settings) is not None
        round_id = self.engine.plan_round(self.batch([[i, f"post {i}", ""] for i in range(5)]))
        control.pause(self.settings, "paused by the owner")
        self.assertEqual(self.engine.run_round(round_id), "paused")
        self.assertEqual(self.result_count(), 0)
        service = self.service()  # as after a reboot: only the file remembers
        self.put("in", "new.xlsx")
        service.cycle()
        service.cycle()
        self.assertEqual(self.result_count(), 0)
        self.assertEqual(self.received(), ["s.xlsx"])
        self.assertTrue(control.resume(self.settings, self.store))
        service.cycle()
        self.assertEqual(self.store.task_counts(round_id)["done"], 5)

    def test_a_paused_service_does_not_even_start_an_open_round(self):
        # self.engine here knows nothing about the pause, so only the service's own check can stop it
        round_id = self.engine.plan_round(self.batch([[i, f"post {i}", ""] for i in range(3)]))
        control.pause(self.settings, "paused by the owner")
        self.service().finish_rounds()
        self.assertEqual(self.result_count(), 0)
        self.assertEqual(self.store.round(round_id)["status"], "pending")

    def test_a_hand_made_pause_file_still_pauses_and_the_first_reason_is_kept(self):
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        control.pause_path(self.settings).write_text("stop please")
        self.assertEqual(control.read_pause(self.settings)["reason"], "stop please")
        self.assertEqual(control.pause(self.settings, "another")["reason"], "stop please")

    def test_one_backlog_sheet_per_cycle_in_name_order(self):
        service = self.service()
        self.put("backlog", "b_pos00004-00006.xlsx")
        self.put("backlog", "b_pos00001-00003.xlsx")
        service.cycle()
        self.assertEqual(self.received(), ["b_pos00001-00003.xlsx"])
        service.cycle()
        self.assertEqual(len(self.received()), 2)

    def test_a_new_sheet_goes_before_the_backlog_even_while_still_arriving(self):
        service = self.service()
        self.put("backlog", "backlog.xlsx")
        self.put("in", "urgent.xlsx")
        self.assertEqual(service.cycle(), 0)  # the new sheet has been seen once; the backlog waits for it
        self.assertEqual(self.received(), [])
        service.cycle()
        self.assertEqual(self.received(), ["urgent.xlsx"])
        service.cycle()
        self.assertEqual(self.received(), ["urgent.xlsx", "backlog.xlsx"])

    def test_held_batches_do_not_pause_the_worker(self):
        # a held file is kept back for review; nothing piles up, so the line goes on (2026-12-10)
        service = self.service()
        self.model.reason = "The same stock reason."
        for n in range(1, 4):
            self.put("backlog", f"part{n}.xlsx", rows=8)
            service.cycle()
        self.assertIsNone(control.read_pause(self.settings))
        self.assertEqual(len(self.received()), 3)
        self.assertEqual(control.bad_batches_in_a_row(self.store), [])

    def test_two_stopped_batches_in_a_row_pause_the_worker(self):
        self.engine.gates = None  # the real limits, with the early checks that stop a run
        service = self.service()
        self.model.bad_quote = "post"
        for n in range(1, 4):
            self.put("backlog", f"part{n}.xlsx", rows=60)
        service.cycle()
        self.assertIsNone(control.read_pause(self.settings))  # one stop alone does not stop the line
        service.cycle()
        paused = control.read_pause(self.settings)
        self.assertEqual(paused["by"], "safeguard")
        self.assertIn("{spot} paused itself", self.noticed)
        service.cycle()
        self.assertEqual(len(self.received()), 2)
        control.resume(self.settings, self.store)
        self.assertEqual(control.bad_batches_in_a_row(self.store), [])

    def test_an_accepted_batch_restarts_the_count(self):
        self.engine.gates = None
        service = self.service()
        for n, bad in enumerate(["post", None, "post"], start=1):
            self.model.bad_quote = bad
            self.put("backlog", f"part{n}.xlsx", rows=60)
            service.cycle()
        self.assertIsNone(control.read_pause(self.settings))
        self.assertEqual(len(control.bad_batches_in_a_row(self.store)), 1)

    def test_a_release_held_healthy_batch_restarts_the_bad_batches_count(self):
        # An unreleased language (tested=False) completing cleanly resets the streak so stops many batches apart
        # do not falsely trigger the 2-in-a-row safeguard pause.
        from checker import control
        b1 = self.batch([["1", "Post 1", ""]], name="p1.xlsx", language="de")
        b2 = self.batch([["1", "Post 2", ""]], name="p2.xlsx", language="de")
        b3 = self.batch([["1", "Post 3", ""]], name="p3.xlsx", language="de")
        self.store.event("stopped_early", f"{b1}-r1", "early stop 1")
        # Healthy batch held only on RELEASE_CHECKS
        r2 = self.engine.plan_round(b2)
        self.store.add_report(r2, False, "/tmp/held.xlsx", {
            "checks": [
                {"name": "round_finished", "status": "pass", "detail": ""},
                {"name": "language_tested", "status": "fail", "detail": "not tested"},
            ]
        })
        self.store.event("stopped_early", f"{b3}-r1", "early stop 2")
        self.assertEqual(control.bad_batches_in_a_row(self.store), [b3])

    def test_the_worker_says_idle_as_soon_as_its_work_is_done(self):
        from checker import service as service_module
        beats, waits = [], []
        real = service_module.write_heartbeat
        service_module.write_heartbeat = lambda _settings, payload: beats.append(payload["state"])
        self.addCleanup(setattr, service_module, "write_heartbeat", real)
        self.put("backlog", "part.xlsx")
        service = Service(self.engine, self.store, self.settings, stop=lambda: bool(waits),
                          sleep=lambda _: waits.append(1))
        service.prepare_folders()
        service.run_forever(poll_s=1)
        self.assertEqual(self.result_count(), 3)
        self.assertEqual(beats[-2:], ["idle", "stopped"])

    def test_repeated_program_errors_pause_instead_of_looping(self):
        loops = []
        service = Service(self.engine, self.store, replace(self.settings, breaker_errors=3),
                          stop=lambda: len(loops) >= 5 or control.read_pause(self.settings) is not None,
                          sleep=lambda _: None)

        def broken():
            loops.append(1)
            raise ZeroDivisionError

        service.cycle = broken
        service.run_forever(poll_s=0)
        self.assertEqual(len(loops), 3)
        self.assertIn("program errors", control.read_pause(self.settings)["reason"])

    def test_results_carry_the_test_support_columns(self):
        round_id = self.run_new_round(self.batch([[i, f"post {i}", "Anti-Israel"] for i in range(3)]))
        language = load_language("de")
        tested = {**language.tested_with, "model": FakeModel.name, "digest": "digest-a",
                  "prompt_version": language.prompt_version, "options": {"top_k": 1}}
        original = export_module.load_language
        export_module.load_language = lambda code: replace(language, tested_with=tested)
        self.addCleanup(setattr, export_module, "load_language", original)
        target, _ = finalize_round(self.store, self.settings, round_id)
        book = load_workbook(details_path(self.settings, "de", target), read_only=True)
        rows = list(book["SPOT details"].iter_rows(values_only=True))
        header = list(rows[0])
        self.assertEqual(header, DETAIL_KEYS + DETAIL_COLUMNS)
        self.assertEqual(header[-2:], ["SPOT Test Support", "SPOT Test Evidence"])
        self.assertEqual(rows[1][-2], "strong")  # their flag antisemitic, ours clean
        summary = [r[0] for r in book["Summary"].iter_rows(values_only=True) if r]
        self.assertIn("What test support means", summary)

    def test_split_queues_flagged_rows_unchanged_and_refuses_overlap(self):
        when = dt.datetime(2026, 12, 1, 9, 0)
        rows = [[i, f"=post {i}", "" if i % 3 == 0 else "Anti-Israel", when] for i in range(30)]
        source = make_sheet(self.dir / "big.xlsx", ["Item number", "Post text", "Category", "When"], rows)
        made = sheets.split(self.settings, source, "de", size=8, skip=4)
        self.assertEqual([p.name for p in made],
                         ["big_pos00005-00012.xlsx", "big_pos00013-00020.xlsx"])
        original = [r for r in read_sheet(source).rows if r.flag.status != "blank"][4:]
        queued = [r for p in made for r in read_sheet(p).rows]
        self.assertEqual([r.cells for r in queued], [r.cells for r in original])
        self.assertEqual(sheets.backlog_rows(self.settings, sheets.waiting(self.settings, "backlog")), 16)
        with self.assertRaises(ValueError):
            sheets.split(self.settings, source, "de", size=8, skip=4)
        with self.assertRaises(ValueError):  # other names, same rows: they must not be queued twice
            sheets.split(self.settings, source, "de", size=5, skip=4)
        self.assertEqual(len(sheets.waiting(self.settings, "backlog")), 2)

    def test_split_works_without_an_id_column(self):
        source = make_sheet(self.dir / "noid.xlsx", ["text", "Category"],
                            [[f"post {i}", "Anti-Israel"] for i in range(5)])
        self.assertEqual(len(sheets.split(self.settings, source, "de", size=2)), 3)

    def test_submit_checks_the_sheet_before_it_reaches_the_inbox(self):
        good = make_sheet(self.dir / "good.xlsx", ["text", "Category"], [["a post", "Anti-Israel"]])
        self.assertEqual(sheets.submit(self.settings, good, "de").name, "good.xlsx")
        self.assertEqual(sheets.submit(self.settings, good, "de").name, "good-2.xlsx")
        bad = make_sheet(self.dir / "bad.xlsx", ["nothing"], [["x"]])
        with self.assertRaises(IntakeError):
            sheets.submit(self.settings, bad, "de")
        self.assertEqual(len(sheets.waiting(self.settings, "in")), 2)

    def test_snapshot_reports_progress_without_post_text(self):
        secret = "UNIQUE-POST-WORDS"
        batch = self.batch([[i, f"{secret} {i}", "Not-Antisemitic"] for i in range(4)])
        round_id = self.engine.plan_round(batch)
        self.engine.run_round(round_id, limit=2)

        class NoServer:
            def _request(self, *_args, **_kwargs):
                raise ModelUnavailable("down")

        data = snapshot(self.store, self.settings, model=NoServer(), memory=lambda: Memory(50, 1.0))
        self.assertEqual(data["state"], "not_running")
        self.assertEqual((data["current"]["done"], data["current"]["total"]), (2, 4))
        self.assertEqual(data["queue"]["open_rows"], 2)
        self.assertFalse(data["model"]["up"])
        self.assertNotIn(secret, json.dumps(data))
        self.engine.run_round(round_id)
        finalize_round(self.store, self.settings, round_id)
        data = snapshot(self.store, self.settings, model=NoServer(), memory=lambda: Memory(50, 1.0))
        self.assertIsNone(data["current"])
        self.assertEqual(data["batches"][0]["outcome"], "delivered")
        self.assertNotIn(secret, json.dumps(data))

    def test_worker_state_for_the_app(self):
        self.assertEqual(state_of(False, None, {"state": "processing"}), "not_running")
        self.assertEqual(state_of(True, None, {"state": "stopped"}), "idle")
        self.assertEqual(state_of(True, {"by": "owner"}, {"state": "processing"}), "pausing")
        self.assertEqual(state_of(True, {"by": "owner"}, {"state": "paused"}), "paused")
        self.assertFalse(worker_running(self.settings))

    def test_memory_watch_writes_a_line_when_the_mac_writes_to_swap(self):
        readings = iter([(100.0, 0.0), (101.0, 0.0), (160.0, 5.0)])
        path = self.dir / "logs" / "memory.log"
        watch = MemoryWatch(path, state=lambda: "processing", swap=lambda: next(readings),
                            processes=lambda: "App 1G", memory=lambda: Memory(20, 1.5))
        self.assertFalse(watch.sample())
        self.assertIn("watch started", path.read_text())
        self.assertEqual([watch.sample(), watch.sample()], [False, True])
        self.assertIn("written_mb=59", path.read_text())
        self.assertIn("App 1G", path.read_text())


class AppDataTests(Base):
    """What the app's screens are built from."""

    def split_job(self):
        flags = ["Anti-Israel", "Not-Antisemitic"]
        rows = [[i, f"post {i}" + (" [Anti-Israel]" if i % 4 == 0 else "") + (" needle" if i == 7 else ""),
                 flags[i % 2]] for i in range(10)] + [[99, "no flag here", ""]]
        source = make_sheet(self.dir / "whole.xlsx", ["Item number", "Post text", "Category"], rows)
        made = sheets.split(self.settings, source, "de", size=4)
        service = Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None)
        service.prepare_folders()
        return made, service

    def summary(self):
        entries = {}
        data = snapshot(self.store, self.settings, model=self.NoServer(), memory=lambda: Memory(50, 1.0))
        entries.update({b["batch_id"]: b for b in data["batches"]})
        return data

    class NoServer:
        def _request(self, *_args, **_kwargs):
            raise ModelUnavailable("down")

        def digest(self):
            raise ModelUnavailable("down")

    def test_the_whole_job_is_shown_from_the_first_batch_to_the_last_waiting_one(self):
        _, service = self.split_job()
        job = self.summary()["jobs"][0]
        self.assertEqual((job["sheet_rows"], job["flagged_rows"], job["unflagged_rows"]), (11, 10, 1))
        self.assertEqual((job["parts_total"], job["parts_queued"], job["processed"], job["remaining"]), (3, 3, 0, 10))
        self.assertEqual(job["state"], "queued")
        service.cycle()
        job = self.summary()["jobs"][0]
        self.assertEqual(len(self.summary()["jobs"]), 1)
        self.assertEqual((job["parts_delivered"], job["parts_queued"], job["processed"], job["remaining"]),
                         (1, 2, 4, 6))
        self.assertEqual([p["outcome"] for p in job["parts"]], ["delivered", "queued", "queued"])
        service.cycle()
        service.cycle()
        job = self.summary()["jobs"][0]
        self.assertEqual((job["state"], job["processed"], job["remaining"]), ("complete", 10, 0))
        self.assertEqual(sum(job["counts"]["verdicts"].values()), 10)

    def test_a_second_round_does_not_count_rows_twice(self):
        _, service = self.split_job()
        service.cycle()
        batch = self.store.batches()[0]["batch_id"]
        before = self.summary()["jobs"][0]
        self.engine.plan_round(batch, "all", fresh=True)
        service.finish_rounds()
        after = self.summary()["jobs"][0]
        self.assertEqual(after["processed"], before["processed"])
        self.assertEqual(after["history"]["processed"][-1], 4)
        self.assertGreater(after["model_seconds"], 0)
        self.assertEqual(len(appdata.row_detail(self.store, self.settings, batch, 2)["answers"]), 2)
        detail = appdata.batch_detail(self.store, self.settings, batch)
        self.assertEqual([r["round"] for r in detail["rounds"]], [2, 1])
        self.assertTrue(all(r["checks"] for r in detail["rounds"]))
        self.assertTrue(any(a["name"].endswith(".checks.json") for a in detail["artifacts"]))
        self.assertTrue(any(a["name"].endswith(".spot-details.xlsx") for a in detail["artifacts"]))

    def test_every_row_can_be_browsed_filtered_and_opened(self):
        _, service = self.split_job()
        for _ in range(3):
            service.cycle()
        job = jobs.grouped(self.store, self.settings)[0]["id"]
        everything = appdata.rows_page(self.store, self.settings, job, limit=4, offset=4)
        self.assertEqual(everything["total"], 10)
        self.assertEqual([r["position"] for r in everything["rows"]], [5, 6, 7, 8])
        disputed = appdata.rows_page(self.store, self.settings, job, view="disputes")
        self.assertEqual(disputed["total"], everything["view_counts"]["disputes"])
        self.assertTrue(all(r["verdict"] == "dispute" for r in disputed["rows"]))
        flagged = appdata.rows_page(self.store, self.settings, job, their="Anti-Israel")
        self.assertEqual(flagged["total"], 5)
        found = appdata.rows_page(self.store, self.settings, job, search="NEEDLE")
        self.assertEqual(found["total"], 1)
        one = appdata.row_detail(self.store, self.settings, found["rows"][0]["batch_id"],
                                 found["rows"][0]["row_no"])
        self.assertIn("needle", one["text"])
        self.assertEqual(one["answers"][0]["round"], 1)
        report = appdata.job_report(self.store, self.settings, job)
        self.assertEqual(sum(t["rows"] for t in report["by_their_flag"]), 10)
        self.assertEqual(len(report["files"]), 3)
        self.assertEqual(len(report["test"]["figures"]), 11)
        with self.assertRaises(ValueError):
            appdata.rows_page(self.store, self.settings, job, view="nonsense")

    def test_a_sheet_that_was_never_cut_is_its_own_job(self):
        batch = self.batch([[i, f"post {i}", "Not-Antisemitic"] for i in range(3)])
        self.run_new_round(batch)
        job = self.summary()["jobs"][0]
        self.assertEqual((job["id"], job["split"], job["unflagged_rows"], job["processed"]), (batch, False, 0, 3))

    def test_the_summary_still_holds_no_post_text(self):
        _, service = self.split_job()
        service.cycle()
        self.assertNotIn("post 1", json.dumps(self.summary()))

    def test_health_check_reports_a_missing_model_server_and_running_old_services(self):
        report = appdata.doctor(self.settings, model=self.NoServer(), worker_running=True,
                                launchctl=lambda *_: '"com.jev.decision-service" => disabled\n')
        failed = {c["name"] for c in report["checks"] if not c["ok"]}
        self.assertFalse(report["ok"])
        self.assertIn("Model server answers on this Mac", failed)
        self.assertIn("Old model service com.spot.primary-service is off", failed)
        self.assertNotIn("Old model service com.jev.decision-service is off", failed)


class RowsWithoutCategoryTests(Base):
    """Rows where the other system's category is empty: checked too, with nothing to agree or disagree with."""

    def whole_sheet(self, with_category=6, without=5):
        rows = [[i, f"post {i}", "Anti-Israel"] for i in range(with_category)]
        rows += [[100 + i, f"plain {i} [Anti-Israel]" if i == 0 else f"plain {i}", ""] for i in range(without)]
        return make_sheet(self.dir / "de_whole.xlsx", ["Item number", "Post text", "Category"], rows)

    def queue_both(self, source, size=4):
        first = sheets.split(self.settings, source, "de", size=size, name="de_flagged")
        second = sheets.split(self.settings, source, "de", size=size, name="de_nocategory", which="without-category")
        return first, second

    def service(self):
        service = Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None)
        service.prepare_folders()
        return service

    def job(self):
        class NoServer:
            def _request(self, *_args, **_kwargs):
                raise ModelUnavailable("down")

        return snapshot(self.store, self.settings, model=NoServer(), memory=lambda: Memory(50, 1.0))["jobs"][0]

    def test_they_are_queued_after_the_others_in_the_same_job(self):
        first, second = self.queue_both(self.whole_sheet())
        self.assertEqual([p.name for p in sheets.waiting(self.settings, "backlog")],
                         [p.name for p in first + second])
        self.assertEqual([r.flag.status for p in second for r in read_sheet(p).rows], ["blank"] * 5)
        job = self.job()
        self.assertEqual((job["total_rows"], job["flagged_rows"], job["unflagged_rows"], job["uncategorised_queued"]),
                         (11, 6, 5, 5))
        self.assertEqual([p["label"] for p in job["parts"]],
                         ["Rows 1–4", "Rows 5–6", "No category 1–4", "No category 5–5"])
        service = self.service()
        for _ in range(2):
            service.cycle()
        self.assertEqual([p["outcome"] for p in self.job()["parts"]],
                         ["delivered", "delivered", "queued", "queued"])

    def test_each_group_refuses_to_be_queued_twice_but_not_because_of_the_other(self):
        source = self.whole_sheet()
        self.queue_both(source)
        for which in sheets.SELECTIONS:
            with self.assertRaises(ValueError):
                sheets.split(self.settings, source, "de", size=3, name="again", which=which)

    def test_their_rows_are_counted_apart_from_agreement_and_disputes(self):
        self.queue_both(self.whole_sheet())
        service = self.service()
        for _ in range(4):
            service.cycle()
        job = self.job()
        counts = job["counts"]
        self.assertEqual((job["processed"], counts["judged"], counts["compared"], counts["no_category"]), (11, 11, 6, 5))
        self.assertEqual(counts["no_category_antisemitic"], 1)
        self.assertEqual(counts["verdicts"]["no_flag"], 5)
        self.assertEqual(job["history"]["dispute_share"][-1], 1.0)  # all 6 compared rows are disputed, not 6 of 11
        found = appdata.rows_page(self.store, self.settings, job["id"], view="no_category_antisemitic")
        self.assertEqual((found["total"], found["rows"][0]["their_flag"]), (1, "(no category)"))
        self.assertEqual(found["rows"][0]["position"], 7)

    def check_of(self, report, name):
        return next(c for c in report["checks"] if c["name"] == name)

    def deliver(self, name, count, flag, tag=""):
        rows = [[i, f"{name} {i} {tag}", flag] for i in range(count)]
        batch = self.batch(rows, name=f"{name}.xlsx")
        _, report = finalize_round(self.store, self.settings, self.run_new_round(batch))
        return report

    def test_a_different_mix_is_not_held_just_for_having_no_category(self):
        shift = "categories_close_to_last_accepted_batch"
        self.assertTrue(self.deliver("with-a", 40, "Anti-Israel")["passed"])
        first = self.deliver("without-a", 40, "", tag="[Anti-Israel]")  # a completely different mix
        self.assertEqual((first["kind"], self.check_of(first, shift)["status"]), ("without_category", "skipped"))
        self.assertTrue(first["passed"])
        second = self.deliver("without-b", 40, "")  # compared with the first of its own kind, and far from it
        self.assertEqual(self.check_of(second, shift)["status"], "fail")
        again = self.deliver("with-b", 40, "Anti-Israel")  # still compared with the earlier sheet with categories
        self.assertEqual((again["kind"], self.check_of(again, shift)["status"]), ("with_category", "pass"))

    def test_too_many_unsure_answers_still_stop_a_run_without_categories(self):
        engine = Engine(self.store, self.model, self.settings, SafeGuard(), sleep=lambda _: None)
        batch = self.batch([[i, f"post {i} [?]", ""] for i in range(60)])
        round_id = engine.plan_round(batch)
        self.assertEqual(engine.run_round(round_id), "stopped_early")
        self.assertTrue(any(p.startswith("unsure") for p in checks_module.running_problems(self.store, round_id)))
        # and the check at the end of a batch, here with early stopping off
        whole = self.batch([[i, f"other {i} [?]", ""] for i in range(40)], name="whole.xlsx")
        report = checks_module.evaluate(self.store, self.run_new_round(whole))
        self.assertEqual(self.check_of(report, "unsure_not_excessive")["status"], "fail")

    def test_test_support_is_not_claimed_for_a_doubtful_answer_and_says_where_it_came_from(self):
        table = load_language("de").trust
        level, why = trust.support(table, verdict="no_flag", dispute_type=None, category="Not Antisemitic",
                                   measured=True)
        self.assertEqual(level, "strong")
        self.assertIn("this row has none", why)
        row = {"verdict": "no_flag", "unsure": 0, "quote_found": 0}
        self.assertTrue(trust.doubtful(row))
        self.assertEqual(trust.support(table, verdict="no_flag", dispute_type=None, category="Not Antisemitic",
                                       measured=True, in_doubt=True)[0], "SPOT unsure")
        self.assertFalse(trust.doubtful({"verdict": "dispute", "unsure": 1, "quote_found": 0}))


class ServiceFileTests(unittest.TestCase):
    def test_the_24_7_service_never_runs_as_a_bare_python(self):
        template = (Path(__file__).resolve().parents[1] / "ops" / "com.spot.checker.plist.template").read_text()
        service = plistlib.loads(template.replace("__REPO__", "/repo").encode())
        self.assertEqual(Path(service["ProgramArguments"][0]).name, "spot-checker")
        self.assertEqual(service["ProgramArguments"][1:], ["-m", "checker", "watch"])
        self.assertTrue(service["KeepAlive"] and service["RunAtLoad"])


class ModelNameRuleTests(unittest.TestCase):
    def test_real_model_names_are_caught_and_ordinary_words_are_not(self):
        for text in ("qwen3.8:27b", "Qwen3.8", "gemma3:27b", "llama3.1 said", "granite3.3:8b", "mistral-7b",
                     "served by ollama", "model:27b", "digest 47951e4a666180bc"):
            self.assertTrue(client_module.MODEL_NAMES.search(text), text)
        for text in ("§ 6b StGB", "§ 261b", "a 35B plan", "GRANITE", "Gemma wrote", "a llama", "hard to digest",
                     "Joh 3:16", "Item 2397", "Mistral wind"):
            self.assertFalse(client_module.MODEL_NAMES.search(text), text)


class ClientDeliveryTests(ReportLayoutTests):
    """What goes to the client: their sheet strictly extended, role names, no empty cell, an evidence record."""

    def added(self, target, number):
        sheet = load_workbook(target).worksheets[0]
        header = [c.value for c in sheet[1]]
        return dict(zip(header, [c.value for c in sheet[number]]))

    def check(self, report, name):
        return next(c for c in report["checks"] if c["name"] == name)

    def test_their_sheet_is_extended_with_role_names_and_no_empty_cell(self):
        _, round_id, target, report = self.deliver_formatted()  # held: one of its four rows is empty
        self.assertEqual(self.check(report, "client_file_verified")["status"], "pass")
        self.assertEqual(self.check(report, "model_registered")["status"], "pass")
        book = load_workbook(target)
        self.assertEqual(book.sheetnames, ["Minta k\u00fcldeni", "Notes"])
        sheet = book.worksheets[0]
        self.assertTrue(sheet["A1"].font.bold)
        self.assertEqual(sheet.column_dimensions["B"].width, 77)
        self.assertEqual([c.value for c in sheet[1]], ["Item number", "Post text", "Category"] + client_module.COLUMNS)
        self.assertEqual([c.value for c in sheet[3]], [None] * 35)  # their blank row stays blank
        for number in (2, 4, 5, 6):
            values = self.added(target, number)
            self.assertFalse([k for k in client_module.COLUMNS if values[k] in (None, "")], number)
            self.assertFalse([k for k in client_module.COLUMNS if "fake" in str(values[k])], number)
        first = self.added(target, 2)
        self.assertEqual((first["Model Votes"], first["Model Version"]), ("The Judge: Anti-Israel", "The Judge v1; The Cleaner v1"))
        self.assertEqual((first["Fallback Events"], first["Run ID"], first["Run Language"]),
                         ("None: The Healer was not needed", round_id, "de (German)"))
        self.assertRegex(first["Judge Score"], r"^\d\.\d\d \(\d+ of \d+ test cases")
        self.assertRegex(first["Confidence Score"], r"^\d\.\d\d \(\d+ of \d+ test cases")
        empty = self.added(target, 6)
        self.assertEqual((empty["Assigned Category"], empty["Judge Verdict"], empty["Model Version"]),
                         ("Not assessed: the post has no text", "Not assessed",
                          "None: the post has no text, so no model was asked"))
        pdf = evidence_path(target)
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        self.assertTrue(internal_report_path(self.settings, "de", target).exists())

    def test_a_reason_that_uses_a_rule_s_own_words_passes_the_client_file_check(self):
        # 2026-12-03: "criticism of Israel like any other country" in one reason held a whole group
        self.model.reason = "This is criticism of Israel like any other country, not an antisemitic position."
        _, _, target, report = self.deliver_formatted()
        self.assertEqual(self.check(report, "client_file_verified")["status"], "pass")

    def test_copied_instructions_and_file_paths_are_still_found(self):
        language = load_language("de")
        own_words = "This is criticism of Israel like any other country, so it is Not Antisemitic."
        self.assertFalse(client_module._copies_instructions(own_words, language))
        words = language.fixed_part.split()
        self.assertTrue(client_module._copies_instructions("Answer: " + " ".join(words[40:70]), language))
        self.assertFalse(client_module._copies_instructions("Answer: " + " ".join(words[40:60]), language))
        self.assertTrue(client_module.FILE_PATH.search("written to /Users/someone/report.xlsx"))
        self.assertIsNone(client_module.FILE_PATH.search("The author blames the users of a forum."))

    def test_a_model_not_in_the_register_is_held(self):
        self.model.digest_value = "digest-c"
        batch_id, _ = add_file(self.store, self.settings, self.formatted_sheet(), "de")
        _, report = finalize_round(self.store, self.settings, self.run_new_round(batch_id))
        self.assertEqual(self.check(report, "model_registered")["status"], "fail")
        self.assertFalse(report["delivered"])
        self.assertEqual(list((self.settings.box_dir / "out").rglob("*")), [p for p in (self.settings.box_dir / "out").rglob("*") if p.is_dir()])

    def test_the_check_finds_a_changed_value(self):
        batch_id, _, target, _ = self.deliver_formatted()
        round_no = self.store.round(self.store.rounds(batch_id)[-1]["round_id"])["round_no"]
        book = load_workbook(target)
        sheet = book.worksheets[0]
        header = [c.value for c in sheet[1]]
        sheet.cell(2, header.index("SPOT Verdict") + 1).value = "confirm" if sheet.cell(2, header.index("SPOT Verdict") + 1).value != "confirm" else "dispute"
        sheet.cell(4, header.index("Flags") + 1).value = None
        tampered = self.dir / "tampered.xlsx"
        book.save(tampered)
        source, kind = formats_module.source_for(self.settings, self.store.batch(batch_id), list(self.store.rows(batch_id)))
        found = {c["name"]: c["ok"] for c in client_module.verify(
            self.store, self.settings, batch_id, round_no, tampered, {"source": source, "source_kind": kind, "first_added_column": 4})}
        self.assertFalse(found["Verdict, category, explanation and result ID equal the saved results"])
        self.assertFalse(found["No empty cell in any added column"])

    def big_sheet(self):
        """Items 1-8 on sheet rows 2-9; items 3 and 6 have no category. Item 4 (row 5) has a yellow post cell."""
        book = Workbook()
        sheet = book.active
        sheet.title = "Original"
        sheet.append(["Item number", "Post text", "Category"])
        sheet["A1"].font = Font(bold=True)
        sheet.column_dimensions["B"].width = 61
        for i in range(1, 9):
            sheet.append([i, f"post number {i} [Anti-Israel]" if i % 2 else f"post number {i}", "Anti-Israel" if i % 3 else None])
        sheet["B5"].fill = PatternFill("solid", fgColor="FFFF00")
        path = self.dir / "big.xlsx"
        book.save(path)
        return path

    def test_groups_cut_from_a_large_sheet_keep_its_formatting(self):
        made = sheets.split(self.settings, self.big_sheet(), "de", size=2)
        self.assertEqual(len(made), 3)  # items 1-2, 4-5, 7-8: the ones with a category
        for group in made:
            self.assertTrue(formats_module.path_for(self.settings, file_sha256(group)).exists())
        about = formats_module.about(self.settings, file_sha256(made[1]))
        self.assertEqual((about["kind"], about["positions"], about["sheet_rows"]), ("with_category", [3, 4], [5, 6]))
        batch_id, _ = add_file(self.store, self.settings, made[1], "de")
        target, report = finalize_round(self.store, self.settings, self.run_new_round(batch_id))
        self.assertTrue(report["passed"], report["checks"])
        sheet = load_workbook(target).worksheets[0]
        self.assertEqual(sheet.title, "Original")
        self.assertTrue(sheet["A1"].font.bold)
        self.assertEqual(sheet.column_dimensions["B"].width, 61)
        self.assertEqual([sheet.cell(r, 1).value for r in (2, 3)], [4, 5])
        self.assertEqual(sheet.cell(2, 2).fill.fgColor.rgb, "00FFFF00")  # item 4 keeps its yellow cell
        self.assertNotEqual(sheet.cell(3, 2).fill.fgColor.rgb, "00FFFF00")
        self.assertEqual(sheet.max_row, 3)

    def test_a_format_file_that_does_not_fit_is_refused(self):
        made = sheets.split(self.settings, self.big_sheet(), "de", size=2)
        wrong = formats_module.path_for(self.settings, file_sha256(made[1]))
        formats_module.path_for(self.settings, file_sha256(made[0])).replace(wrong)
        batch_id, _ = add_file(self.store, self.settings, made[1], "de")
        _, report = finalize_round(self.store, self.settings, self.run_new_round(batch_id))
        self.assertEqual(self.check(report, "client_file_verified")["status"], "fail")
        self.assertFalse(report["delivered"])


class GuardTests(unittest.TestCase):
    def test_pauses_unloads_and_resumes(self):
        high = 1.0 + Settings().max_swap_growth_gb + 2
        readings = iter([Memory(30, 1.0), Memory(5, 1.0), Memory(5, 1.0), Memory(80, 1.0),
                         Memory(30, high), Memory(80, high), Memory(30, high + 0.5)])
        unloaded, events = [], []
        guard = MemoryGuard(Settings(), reader=lambda: next(readings), sleep=lambda _: None)

        def wait():
            return guard.wait_until_safe(lambda: unloaded.append(1), lambda k, d: events.append(k),
                                         lambda: False)

        self.assertTrue(wait())                      # healthy
        self.assertTrue(wait())                      # low free memory: pause, then resume
        self.assertTrue(wait())                      # swap grew past the limit: pause, then resume
        self.assertTrue(wait())                      # old swap alone is not a problem any more
        self.assertEqual(len(unloaded), 2)
        self.assertEqual(events, ["memory_pause", "memory_resume"] * 2)

    def test_the_model_servers_normal_overshoot_does_not_reload_the_model(self):
        # after a load the server's cache pushed swap up by as much as 8.5 GB, then cleared itself; reloading
        # the model at that point only starts the next overshoot
        readings = iter([Memory(30, 1.0), Memory(16, 5.4), Memory(13, 9.5), Memory(29, 1.8)])
        unloaded, events = [], []
        guard = MemoryGuard(Settings(), reader=lambda: next(readings), sleep=lambda _: None)
        for _ in range(4):
            self.assertTrue(guard.wait_until_safe(lambda: unloaded.append(1), lambda k, d: events.append(k),
                                                  lambda: False))
        self.assertEqual((unloaded, events), ([], []))


if __name__ == "__main__":
    unittest.main()


class TrainingInLiveTests(Base):
    """One live system: training runs in it as test rounds, before normal work, never delivered, all logged."""

    def setUp(self):
        super().setUp()
        import checker.prompt as prompt_module
        root = self.dir / "package"
        (root / "languages").mkdir(parents=True)
        (root / "n1.txt").write_text("Language notes (Testish), version 1.", encoding="utf-8")
        (root / "n2.txt").write_text("Language notes (Testish), version 2.", encoding="utf-8")
        self.pack = root / "languages" / "xx.json"
        (root / "languages" / "de.json").write_text(
            (prompt_module.PACKAGE / "languages" / "de.json").read_text(encoding="utf-8"), encoding="utf-8")
        self.pack.write_text(json.dumps({
            "code": "xx", "name": "Testish", "tested": False, "notes": ["n1.txt"], "notes_label": "xx1",
            "candidate": {"notes": ["n2.txt"], "notes_label": "xx2"}}), encoding="utf-8")
        old = prompt_module.PACKAGE
        prompt_module.PACKAGE = root
        self.addCleanup(setattr, prompt_module, "PACKAGE", old)

    def sheet(self, name, rows):
        return self.batch([[f"id{i}", text, "Not-Antisemitic"] for i, text in enumerate(rows)],
                          name=f"{name}.xlsx", language="xx")

    def service(self):
        return Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                       stable_after_s=0)

    def test_the_candidate_is_a_different_version_and_both_are_logged_once(self):
        live, candidate = load_language("xx"), load_language("xx", candidate=True)
        self.assertTrue(live.prompt_version.startswith("p8-xx1-"))
        self.assertTrue(candidate.prompt_version.startswith("p8-xx2-"))
        batch = self.sheet("a", ["one", "two"])
        self.engine.plan_round(batch)
        self.engine.plan_round(batch, candidate=True)
        self.engine.plan_round(batch, candidate=True)
        versions = self.store.journal(kind="version")
        self.assertEqual(sorted(e["version"] for e in versions),
                         sorted([live.prompt_version, candidate.prompt_version]))
        self.assertIn("n2.txt", json.loads([e for e in versions if "xx2" in e["version"]][0]["details_json"])["layers"])

    def test_a_test_round_goes_first_and_a_started_round_continues_after_it(self):
        normal = self.engine.plan_round(self.sheet("a", ["a1", "a2", "a3", "a4"]))
        self.assertEqual(self.engine.run_round(normal, limit=2), "paused")
        test = self.engine.plan_round(self.sheet("t", ["t1", "t2"]), candidate=True)
        self.assertEqual(self.store.next_round()["round_id"], test)
        self.service().finish_rounds()
        self.assertEqual(self.store.round(test)["status"], "complete")
        self.assertEqual(self.store.round(normal)["status"], "complete")
        self.assertEqual(self.store.task_counts(normal)["done"], 4)

    def test_a_round_that_made_way_continues_before_newer_rounds_in_the_same_pass(self):
        normal = self.engine.plan_round(self.sheet("a", ["a1", "a2", "a3", "a4"]))
        newer = self.engine.plan_round(self.sheet("b", ["b1"]))
        self.store.db.execute("UPDATE rounds SET created_at=created_at+5 WHERE round_id=?", (newer,))  # planned later
        test_batch = self.sheet("t", ["t1"])
        calls = {"n": 0}
        real = self.model.generate

        def plan_test_after_two(prompt):
            calls["n"] += 1
            if calls["n"] == 2:
                self.engine.plan_round(test_batch, test=True)
            return real(prompt)

        self.model.generate = plan_test_after_two
        self.service().finish_rounds()
        started = [e["ref"] for e in self.store.db.execute(
            "SELECT ref FROM events WHERE kind='round_status' AND detail='running' ORDER BY id")]
        test = self.store.rounds(test_batch)[0]["round_id"]
        self.assertEqual(started, [normal, test, normal, newer])
        self.assertEqual(self.store.round(normal)["status"], "complete")

    def test_a_running_round_yields_to_a_new_test_round_after_the_row_in_progress(self):
        normal = self.engine.plan_round(self.sheet("a", ["a1", "a2", "a3", "a4"]))
        test_batch = self.sheet("t", ["t1"])
        calls = {"n": 0}
        real = self.model.generate

        def plan_test_after_two(prompt):
            calls["n"] += 1
            if calls["n"] == 2:
                self.engine.plan_round(test_batch, test=True)
            return real(prompt)

        self.model.generate = plan_test_after_two
        self.assertEqual(self.engine.run_round(normal), "paused")
        self.assertEqual(self.store.task_counts(normal)["done"], 2)

    def test_a_round_retired_by_promote_while_it_runs_stops_and_stays_retired(self):
        from checker import training
        normal = self.engine.plan_round(self.sheet("a", ["a1", "a2", "a3", "a4"]))
        calls = {"n": 0}
        real = self.model.generate

        def promote_after_two(prompt):
            calls["n"] += 1
            if calls["n"] == 2:
                training.promote(self.store, self.engine, "xx", "better", "claude", override=True)
            return real(prompt)

        self.model.generate = promote_after_two
        self.assertEqual(self.engine.run_round(normal), "blocked")
        self.assertEqual(self.store.round(normal)["status"], "blocked")
        self.assertEqual(self.store.task_counts(normal)["done"], 2)
        again = [r for r in self.store.unfinished_rounds() if r["round_id"] != normal]
        self.assertEqual(len(again), 1)
        self.assertTrue(again[0]["prompt_version"].startswith("p8-xx2-"))

    def test_a_paused_language_does_not_block_others_by_its_test_round(self):
        self.engine.plan_round(self.sheet("t", ["t1"]), test=True)
        normal = self.engine.plan_round(self.batch([[1, "German post", "Not-Antisemitic"]], name="d.xlsx"))
        self.assertEqual(self.store.next_round(paused={"xx": {}})["round_id"], normal)
        self.assertFalse(self.store.outranked(self.store.round(normal), paused={"xx": {}}))

    def test_a_test_round_is_held_never_delivered_and_logged(self):
        test = self.engine.plan_round(self.sheet("t", ["t1", "t2 [Classical Antisemitism]"]), candidate=True)
        self.service().finish_rounds()
        report = self.store.db.execute("SELECT * FROM reports WHERE round_id=?", (test,)).fetchone()
        self.assertIsNotNone(report)
        self.assertFalse(list((self.settings.box_dir / "out").rglob("*.xlsx")))
        self.assertTrue(list((self.settings.box_dir / "held" / "xx").glob("*.xlsx")))
        logged = self.store.journal(kind="test_round")
        self.assertEqual(len(logged), 1)
        self.assertEqual(json.loads(logged[0]["details_json"])["round"], test)

    def test_a_normal_round_keeps_exactly_its_checks(self):
        normal = self.engine.plan_round(self.sheet("a", ["a1"]))
        self.service().finish_rounds()
        names = [c["name"] for c in checks_module.evaluate(self.store, normal)["checks"]]
        self.assertNotIn("not_a_training_test", names)

    def test_score_against_a_reference_set(self):
        from checker import training
        test = self.engine.plan_round(self.sheet("t", [
            "calm", "calm too", "[Classical Antisemitism] hostile", "[Anti-Israel] hostile", "also calm"]), test=True)
        self.engine.run_round(test)
        labels = [
            {"item_id": "id0", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "id1", "part": "practice", "category": "Classical Antisemitism", "unsure": False},  # miss
            {"item_id": "id2", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},
            {"item_id": "id3", "part": "held_out", "category": "Conspiracy Theories", "unsure": False,
             "also": ["Anti-Israel"]},  # right through the alternative
            {"item_id": "id4", "part": "held_out", "category": "Classical Antisemitism", "unsure": True}]  # not scored
        self.store.reference_add("ref1", "xx", labels, by="claude")
        figures = training.score(self.store, test, "ref1", by="claude")
        self.assertEqual((figures["all"]["sure"], figures["all"]["agree"]), (4, 3))
        self.assertEqual(figures["practice"]["misses"], ["id1"])
        self.assertEqual(figures["held_out"]["wrong_category"], [])
        self.assertEqual(figures["held_out"]["both_antisemitic"], 2)
        self.assertEqual(len(self.store.journal(kind="score")), 1)
        with self.assertRaises(ValueError):
            self.store.reference_add("ref1", "xx", labels, by="claude")

    def test_promote_retires_unfinished_rounds_and_plans_them_again_in_order(self):
        from checker import training
        old = load_language("xx").prompt_version
        first = self.engine.plan_round(self.sheet("a", ["a1", "a2"]))
        second = self.engine.plan_round(self.sheet("b", ["b1"]))
        self.engine.run_round(first, limit=1)
        test = self.engine.plan_round(self.sheet("t", ["t1"]), candidate=True)
        baseline = self.engine.plan_round(self.sheet("u", ["u1"]), test=True)
        # planning order: time planned, then round id (these were planned in the same second)
        queue = [r["batch_id"] for r in self.store.unfinished_rounds() if r["round_id"] in (first, second)]
        done = training.promote(self.store, self.engine, "xx", "passed the marks", by="owner", override=True)
        new = load_language("xx")
        self.assertTrue(new.prompt_version.startswith("p8-xx2-"))
        self.assertEqual(done["from"], old)
        self.assertEqual(sorted(done["retired"]), sorted([first, second, baseline]))
        self.assertEqual(len(done["planned"]), 2)  # a test round of the old version is not carried over
        self.assertEqual(done["rejudged"], [])  # finished work is judged again only when asked
        self.assertEqual(self.store.round(test)["status"], "pending")  # it tested the new version: it stays
        self.assertEqual(self.store.next_round()["round_id"], test)
        self.engine.run_round(test)
        self.assertEqual([self.store.round(r)["batch_id"] for r in done["planned"]], queue)
        self.assertEqual(self.store.next_round()["batch_id"], queue[0])
        self.assertEqual(control.bad_batches_in_a_row(self.store), [])
        pack = json.loads(self.pack.read_text(encoding="utf-8"))
        self.assertNotIn("candidate", pack)
        self.assertEqual(pack["history"][0]["version"], old)
        with self.assertRaises(Exception):
            load_language("xx", candidate=True)
        self.assertEqual(len(self.store.journal(kind="promote")), 1)
        self.service().finish_rounds()
        self.assertTrue(all(self.store.round(r)["status"] == "complete" for r in done["planned"]))

    def test_promote_can_judge_the_finished_groups_of_a_job_again_in_file_order(self):
        from checker import jobs, training
        names = ["p1", "p2", "p3", "p4"]
        parts = [self.sheet(n, [f"{n}a", f"{n}b"]) for n in names]
        sample = self.sheet("sample", ["s1"])  # a lone sheet, not part of the job
        rounds = [self.engine.plan_round(b) for b in parts]
        sample_round = self.engine.plan_round(sample)
        for r in rounds[:2] + [sample_round]:
            self.engine.run_round(r)  # parts 1 and 2 finished
        self.engine.run_round(rounds[2], limit=1)  # part 3 half done, part 4 waiting
        for n, r in enumerate(reversed(rounds)):  # planned out of file order: file order must still win
            self.store.db.execute("UPDATE rounds SET created_at=created_at+? WHERE round_id=?", (n, r))
        sha = {b["batch_id"]: b["file_sha256"] for b in self.store.batches()}
        jobs.register(self.settings, job_id="xx-job", name="whole.xlsx", language="xx", sheet_rows=8,
                      flagged_rows=0, parts=[{"file": f"{n}.xlsx", "sha256": sha[b], "first": 2 * i + 1,
                                              "last": 2 * i + 2} for i, (n, b) in enumerate(zip(names, parts))])
        test = self.engine.plan_round(self.sheet("t", ["t1"]), candidate=True)
        done = training.promote(self.store, self.engine, "xx", "passed the marks", by="claude",
                                rejudge_done=True, override=True)
        new = load_language("xx").prompt_version
        self.assertEqual([self.store.round(r)["batch_id"] for r in done["rejudged"]], parts[:2])
        self.assertEqual([self.store.round(r)["batch_id"] for r in done["planned"]], parts[2:])
        self.assertEqual(self.store.round(sample_round)["status"], "complete")
        self.assertEqual(self.store.next_round()["round_id"], test)
        self.engine.run_round(test)
        order = []
        while (r := self.store.next_round()) is not None:
            order.append(r["batch_id"])
            self.engine.run_round(r["round_id"])
        self.assertEqual(order, parts)
        for r in done["rejudged"] + done["planned"]:
            self.assertEqual(self.store.round(r)["prompt_version"], new)
            self.assertEqual(self.store.round(r)["status"], "complete")
            self.assertEqual(self.store.task_counts(r)["done"], 2)
        self.assertEqual(len(list(self.store.db.execute("SELECT 1 FROM events WHERE kind='rejudge'"))), 2)
        self.assertIn("2 finished groups to be judged again", self.store.journal(kind="promote")[0]["summary"])
        self.assertEqual(control.bad_batches_in_a_row(self.store), [])

    def test_the_training_log_is_append_only(self):
        entry = self.store.journal_add("note", "a decision", by="owner")
        import sqlite3
        with self.assertRaises(sqlite3.DatabaseError):
            self.store.db.execute("UPDATE journal SET summary='changed' WHERE id=?", (entry,))
        with self.assertRaises(sqlite3.DatabaseError):
            self.store.db.execute("DELETE FROM journal")


class TrainingLogSnapshotTests(Base):
    def test_the_snapshot_shows_the_latest_log_entries(self):
        self.store.journal_add("note", "first", by="owner")
        self.store.journal_add("note", "second", by="claude")
        class NoServer:
            def _request(self, *_args, **_kwargs):
                raise ModelUnavailable("down")

            def digest(self):
                raise ModelUnavailable("down")

        shown = snapshot(self.store, self.settings, model=NoServer(), memory=lambda: Memory(50, 1.0))["journal"]
        self.assertEqual([e["summary"] for e in shown[:2]], ["second", "first"])


class ScreensTellTheTruthTests(Base):
    """Phase 0 of the 2026-12-11 UI review: what the app's screens say must be true."""

    split_job = AppDataTests.split_job
    summary = AppDataTests.summary
    NoServer = AppDataTests.NoServer

    def test_the_round_in_work_is_the_workers_own_and_a_paused_language_is_not_named(self):
        from checker.snapshot import current_round
        first = self.batch([[i, f"post {i}", "Anti-Israel"] for i in range(4)], name="a.xlsx")
        second = self.batch([[i, f"other {i}", "Anti-Israel"] for i in range(4)], name="b.xlsx")
        self.engine.plan_round(first)
        newer = self.engine.plan_round(second)
        self.engine.run_round(newer, limit=1)
        self.assertEqual(current_round(self.store, self.settings, {"round": newer}, True)["round_id"], newer)
        # not running: the round the worker takes next, the started one first
        self.assertEqual(current_round(self.store, self.settings, {}, False)["round_id"], newer)
        data = self.summary()
        self.assertEqual((data["current"]["batch_id"], data["current"]["done"]), (second, 1))
        self.assertEqual((data["queue"]["current_rows_left"], data["queue"]["open_rows"]), (3, 7))
        control.pause_language(self.settings, "de", "test")
        self.assertIsNone(current_round(self.store, self.settings, {"round": "gone"}, False))
        self.assertIsNone(self.summary()["current"])
        self.assertTrue(next(l for l in self.summary()["languages"] if l["code"] == "de")["paused"])

    def test_a_delivered_group_stays_delivered_while_a_new_round_on_it_waits(self):
        _, service = self.split_job()
        service.cycle()
        batch = self.store.batches()[0]["batch_id"]
        self.engine.plan_round(batch, "all", fresh=True)
        job = self.summary()["jobs"][0]
        part = job["parts"][0]
        self.assertEqual((part["outcome"], part["delivered_round"]), ("waiting", 1))
        self.assertEqual(job["parts_delivered"], 1)
        # the new round's rows and the rows of the groups not received yet
        self.assertEqual(job["work_left"], 4 + 6)
        self.assertEqual((job["live_rows"], job["older_rows"]), (4, 0))
        self.assertEqual(job["live_version"], load_language("de").prompt_version)
        self.store.db.execute("UPDATE rounds SET prompt_version='p-old' WHERE batch_id=?", (batch,))
        job = self.summary()["jobs"][0]
        self.assertEqual((job["live_rows"], job["older_rows"], job["by_version"]), (0, 4, {"p-old": 4}))
        detail = appdata.batch_detail(self.store, self.settings, batch)
        self.assertTrue(all(c["label"] for r in detail["rounds"] for c in r["checks"]))

    def test_held_reasons_are_plain_and_say_whether_the_hold_waits_for_the_owner(self):
        release = [{"name": "language_tested", "status": "fail", "detail": "'hu' has not been tested yet"},
                   {"name": "model_and_prompt_are_the_tested_ones", "status": "fail",
                    "detail": "untested: some-model abc p8-hu6"},
                   {"name": "round_finished", "status": "pass", "detail": ""}]
        reasons, hold = checks_module.held_reasons(release)
        self.assertEqual(hold, "release")
        self.assertNotIn("some-model", " ".join(reasons))
        fault = release + [{"name": "quotes_come_from_the_post", "status": "fail", "detail": "5 of 20"}]
        reasons, hold = checks_module.held_reasons(fault)
        self.assertEqual(hold, "fault")
        self.assertIn("too many quotations are not in the post (5 of 20)", reasons)
        self.assertEqual(checks_module.held_reasons(release[2:]), ([], None))

    def test_an_alarm_that_closed_by_itself_is_not_shown(self):
        self.store.event("model_unreachable", "r1", "gone")
        self.store.event("stopped_early", "r2", "quotes")
        self.assertEqual(sorted(a["kind"] for a in self.summary()["alerts"]), ["model_unreachable", "stopped_early"])
        self.store.event("model_back", "r1", "after 1 waits")
        self.assertEqual([a["kind"] for a in self.summary()["alerts"]], ["stopped_early"])

    def test_training_jobs_are_marked_and_listed_after_client_work(self):
        trainer = self.batch([[i, f"test {i}", "Anti-Israel"] for i in range(3)], name="train.xlsx")
        self.run_new_round(trainer, test=True)
        client = self.batch([[i, f"post {i}", "Anti-Israel"] for i in range(3)], name="client.xlsx")
        self.run_new_round(client)
        shown = self.summary()["jobs"]
        self.assertEqual([(j["name"], j["kind"]) for j in shown], [("client.xlsx", "client"), ("train.xlsx", "training")])
        jobs.set_kind(self.settings, client, "sample")
        self.assertEqual({j["name"]: j["kind"] for j in self.summary()["jobs"]}["client.xlsx"], "sample")
        with self.assertRaises(ValueError):
            jobs.set_kind(self.settings, client, "other")

    def test_one_unsure_figure_for_jobs_with_and_without_their_category(self):
        _, service = self.split_job()
        for _ in range(3):
            service.cycle()
        job = self.summary()["jobs"][0]
        page = appdata.rows_page(self.store, self.settings, job["id"], view="spot_unsure")
        self.assertEqual(job["counts"]["spot_unsure"], page["total"])
        self.assertEqual(job["counts"]["spot_unsure"], job["counts"]["support"].get(trust.UNSURE, 0))
        self.assertTrue(all(r["version"] for r in appdata.rows_page(self.store, self.settings, job["id"])["rows"]))
        report = appdata.job_report(self.store, self.settings, job["id"])
        self.assertEqual(report["live_version"], load_language("de").prompt_version)
        self.assertEqual(report["live_rows"], report["processed"])
        self.assertTrue(all("reasons" in f and "hold" in f for f in report["files"]))

    def test_another_round_over_unsure_rows_includes_rows_spot_doubts_without_their_category(self):
        batch = self.batch([[1, "first post", ""], [2, "second post", ""], [3, "third post [?]", ""]])
        self.run_new_round(batch)
        self.assertEqual(self.engine.select_rows(batch, "unsure"), [4])  # worksheet row of the third post
        self.assertEqual(self.engine.select_rows(batch, "disputes"), [])


class ExpertAnswersTests(Base):
    """UI review 5.1-5.2: the experts' sheet comes back in, errors go out, a held-out part decides once."""

    def experts_sheet(self, answers, views=None, name="experts.xlsx"):
        """The layout {spot} sends (runs/dev/hu-pilot-500-20261210/build_review.py), filled in by the experts."""
        book = Workbook()
        book.active.title = "How to fill in"
        book.active.append(["Please choose your category in the yellow column."])
        one = book.create_sheet("1 Your categories")
        one.append(["ID", "Post text", "YOUR CATEGORY", "IHRA example that decides it (1-11 or none)",
                    "Your note (optional)"])
        for item, category, ihra, note in answers:
            one.append([item, "post", category, ihra, note])
        two = book.create_sheet("2 SPOT's answers")
        two.append(["ID", "SPOT category", "SPOT explanation", "SPOT evidence quote",
                    "Your view of SPOT's answer (optional)", "SPOT Result ID"])
        for item, view in (views or {}).items():
            two.append([item, "Not Antisemitic", "reason", "quote", view, "r1"])
        path = self.dir / name
        book.save(path)
        return path

    def job(self, posts):
        return self.batch([[i + 1, text, ""] for i, text in enumerate(posts)])

    def test_the_sent_sheet_imports_without_editing(self):
        from checker import feedback
        job = self.job(["a", "b", "c", "d", "e", "f"])
        path = self.experts_sheet([(1, "Not-Antisemitic", "none", ""), (2, "Classical Antisemitism", 3, "an old trope"),
                                   (3, "Cannot decide", None, None), (4, None, None, "unsure, left blank"),
                                   (5, "Conspiracy Theories", None, None), (6, "Not-Antisemitic", None, None)],
                                  views={2: "SPOT missed the trope"})
        checked = feedback.import_answers(self.store, self.settings, path, job, by="claude", name="ex1", check=True)
        self.assertFalse(checked["stored"])
        self.assertEqual((checked["posts"], checked["left_blank"], checked["blank_with_note"],
                          checked["cannot_decide"]), (5, 1, 1, 1))
        self.assertEqual(checked["worksheet"], "1 Your categories")
        self.assertFalse(self.store.db.execute("SELECT 1 FROM reference_labels").fetchone())
        stored = feedback.import_answers(self.store, self.settings, path, job, by="claude", name="ex1")
        self.assertTrue(stored["stored"])
        labels = self.store.reference("ex1")
        self.assertEqual(labels["1"]["category"], "Not Antisemitic")
        self.assertEqual(labels["2"]["note"], "IHRA 3 · an old trope · on SPOT's answer: SPOT missed the trope")
        self.assertTrue(labels["3"]["unsure"])
        self.assertEqual(labels["2"]["by"], "client-experts")
        copy = Path(stored["copy"])
        self.assertEqual(copy.read_bytes(), path.read_bytes())
        self.assertEqual(copy.stat().st_mode & 0o777, 0o600)
        entry = self.store.journal(kind="reference")[0]
        self.assertEqual((entry["by"], json.loads(entry["details_json"])["job"]), ("claude", job))
        with self.assertRaises(feedback.FeedbackError):
            feedback.import_answers(self.store, self.settings, path, job, by="claude", name="ex1")

    def test_unknown_ids_unknown_categories_and_repeats_are_refused_by_id(self):
        from checker import feedback
        job = self.job(["a", "b"])
        for answers, needle in (([(1, "Not-Antisemitic", None, None), (9, "Not-Antisemitic", None, None)], "9"),
                                ([(1, "Very bad", None, None)], "1 ('Very bad')"),
                                ([(1, "Not-Antisemitic", None, None), (1, "Anti-Israel", None, None)], "1"),
                                ([(1, None, None, None)], "No category")):
            with self.subTest(needle=needle):
                with self.assertRaises(feedback.FeedbackError) as caught:
                    feedback.import_answers(self.store, self.settings, self.experts_sheet(answers), job, by="claude",
                                            name="bad")
                self.assertIn(needle, str(caught.exception))
        self.assertFalse(self.store.db.execute("SELECT 1 FROM reference_labels").fetchone())
        self.assertFalse((self.settings.data_dir / "feedback" / "bad.xlsx").exists())

    def test_the_split_is_fixed_and_holds_out_each_category(self):
        from checker import feedback
        labels = [{"item_id": str(i), "category": "Not Antisemitic" if i < 10 else "Anti-Israel", "unsure": False}
                  for i in range(15)]
        first = [dict(x) for x in labels]
        again = [dict(x) for x in labels]
        feedback._split("set", first, 0.2)
        feedback._split("set", again, 0.2)
        self.assertEqual([x["part"] for x in first], [x["part"] for x in again])
        held = Counter(x["category"] for x in first if x["part"] == "held_out")
        self.assertEqual(held, Counter({"Not Antisemitic": 2, "Anti-Israel": 1}))

    def test_errors_and_the_held_out_rule(self):
        from checker import feedback, training
        job = self.job(["calm", "[Classical Antisemitism] x", "[Anti-Israel] y", "quiet", "[Holocaust Denial] z"])
        round_id = self.run_new_round(job)
        self.store.reference_add("ref", "de", [
            {"item_id": "1", "part": "practice", "category": "Classical Antisemitism", "unsure": False},  # miss
            {"item_id": "2", "part": "practice", "category": "Not Antisemitic", "unsure": False},  # false alarm
            {"item_id": "3", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},  # wrong
            {"item_id": "4", "part": "held_out", "category": "Not Antisemitic", "unsure": False},  # agrees
            {"item_id": "5", "part": "practice", "category": "Holocaust Denial", "unsure": True}], by="client-experts")
        practice = feedback.errors(self.store, self.settings, "ref", by="claude")
        self.assertEqual([(e["kind"], e["item_id"]) for e in practice["errors"]], [("false_alarm", "2"), ("miss", "1")])
        self.assertEqual(practice["counts"]["reference_unsure"], 1)
        self.assertNotIn("text", practice["errors"][0])
        self.assertTrue(practice["errors"][0]["spot"]["reason"])
        self.assertIsNone(practice["held_out_seen"])
        self.assertFalse(self.store.journal(kind="looked_at"))
        self.assertIn("held_out", training.score(self.store, round_id, "ref", by="claude"))

        held = feedback.errors(self.store, self.settings, "ref", "live", "held_out", by="claude", with_text=True)
        self.assertEqual([(e["kind"], e["item_id"]) for e in held["errors"]], [("wrong_category", "3")])
        self.assertEqual(held["errors"][0]["text"], "[Anti-Israel] y")
        self.assertEqual((held["counts"]["agree"], held["counts"]["same_category"]), (2, 0))
        self.assertEqual(held["held_out_seen"]["how"], "its errors were opened")
        feedback.errors(self.store, self.settings, "ref", part="all", by="claude")
        self.assertEqual(len(self.store.journal(kind="looked_at")), 1)  # logged once
        figures = training.score(self.store, round_id, "ref", by="claude")
        self.assertNotIn("held_out", figures)  # it can no longer decide a candidate
        self.assertEqual(figures["held_out_seen"]["agree"], held["counts"]["agree"])
        self.assertIn("counts as practice", self.store.journal(kind="score")[0]["summary"])

    def test_a_held_out_part_that_a_later_set_trains_on_counts_as_seen(self):
        from checker import feedback
        self.job(["a", "b"])
        self.store.reference_add("first", "de", [
            {"item_id": "1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "2", "part": "held_out", "category": "Not Antisemitic", "unsure": False}], by="claude")
        self.assertIsNone(feedback.held_out_seen(self.store, "first"))
        self.store.reference_add("second", "de", [
            {"item_id": "2", "part": "practice", "category": "Not Antisemitic", "unsure": False}], by="claude")
        self.assertIn("second", feedback.held_out_seen(self.store, "first")["how"])
        listed = {s["name"]: s for s in feedback.reference_sets(self.store)["sets"]}
        self.assertIsNotNone(listed["first"]["held_out_seen"])
        self.assertIsNone(listed["second"]["held_out_seen"])
        self.assertEqual(listed["first"]["parts"], {"practice": 1, "held_out": 1})
        self.store.reference_add("third", "de", [
            {"item_id": "5", "part": "held_out", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "6", "part": "held_out", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "7", "part": "held_out", "category": "Not Antisemitic", "unsure": False}], by="claude")
        self.store.reference_add("fourth", "de", [
            {"item_id": "5", "part": "practice", "category": "Not Antisemitic", "unsure": False}], by="experts")
        self.assertIsNone(feedback.held_out_seen(self.store, "third"))  # one shared post of three: not mostly

    def test_posts_trained_on_before_are_never_held_out(self):
        from checker import feedback
        labels = [{"item_id": str(i), "category": "Not Antisemitic", "unsure": False} for i in range(10)]
        feedback._split("set", labels, 1.0, trained={"3", "4"})
        self.assertEqual(sorted(x["item_id"] for x in labels if x["part"] == "practice"), ["3", "4"])

    def test_a_short_version_name_is_found(self):
        from checker import feedback
        self.run_new_round(self.job(["a"]))
        live = load_language("de").prompt_version
        short = live.rsplit("-", 1)[0]
        self.assertEqual(feedback.resolve_version(self.store, "de", short), live)
        self.assertEqual(feedback.resolve_version(self.store, "de", None), live)
        with self.assertRaises(KeyError):
            feedback.resolve_version(self.store, "de", "p0-nothing")


class GoldfishHomeTests(Base):
    """UI review Phase 1: Now / Next / Needs you, from the worker's own rules."""

    class NoServer:
        def _request(self, *_, **__):
            raise ModelUnavailable("no model in tests")

    def plan(self, language, name, at, category=""):
        round_id = self.engine.plan_round(self.batch([[1, f"{name} one", category]], name=f"{name}.xlsx",
                                                     language=language))
        self.store.db.execute("UPDATE rounds SET created_at=? WHERE round_id=?", (at, round_id))
        return round_id

    def service(self):
        return Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                       stable_after_s=0)

    def test_queue_and_the_worker_agree_on_the_next_rounds(self):
        from unittest import mock
        import itertools
        for language, name, at in (("de", "a", 100), ("de", "b", 101), ("hu", "c", 102), ("hu", "d", 103),
                                   ("de", "e", 104)):
            self.plan(language, name, at)
        ticks = itertools.count(1_900_000_000)
        with mock.patch("checker.store.time.time", lambda: next(ticks)):
            preview = [r["round_id"] for r in self.store.upcoming_rounds(5)]
            self.service().finish_rounds()
        started = [e["ref"] for e in self.store.db.execute(
            "SELECT ref FROM events WHERE kind='round_status' AND detail='running' ORDER BY id")]
        self.assertEqual(preview[:3], started[:3])
        self.assertEqual(preview, started)

    def test_next_puts_the_round_in_work_first_and_a_paused_language_apart(self):
        from checker import home
        first = self.plan("de", "a", 100)
        self.plan("de", "b", 101)
        self.plan("hu", "c", 102)
        control.pause_language(self.settings, "hu", "German first")
        plan = home.next_rounds(self.store, self.settings, 2.0, [], now_round=first)
        self.assertEqual([r["now"] for r in plan["rounds"]], [True, False])
        self.assertEqual([r["language"] for r in plan["rounds"]], ["de", "de"])
        self.assertEqual((plan["rounds"][1]["starts_in_s"], plan["rounds"][1]["done_in_s"]), (2, 4))
        self.assertEqual([(w["language"], w["rounds"], w["rows"]) for w in plan["waiting"]], [("hu", 1, 1)])
        idle = home.next_rounds(self.store, self.settings, None, [], limit=1)
        self.assertEqual(len(idle["rounds"]), 1)
        self.assertIsNone(idle["rounds"][0]["done_in_s"])

    def needs(self):
        return {n["key"]: n for n in snapshot(self.store, self.settings, model=self.NoServer())["needs"]}

    def test_each_need_has_one_action_and_resume_is_offered_for_a_pause(self):
        self.plan("de", "a", 100)
        control.pause_language(self.settings, "de", "Hungarian first")
        control.pause(self.settings, "lunch")
        found = self.needs()
        self.assertEqual(found["language_paused:de"]["action"]["command"], ["resume", "--language", "de"])
        self.assertEqual(found["paused"]["action"]["command"], ["resume"])
        for item in found.values():
            action = item["action"]
            self.assertTrue(action["label"])
            self.assertEqual(sum(bool(action[k]) for k in ("command", "page", "folder")), 1, item["key"])
            self.assertIn(item["level"], ("act", "decide", "waiting"))
        levels = [n["level"] for n in snapshot(self.store, self.settings, model=self.NoServer())["needs"]]
        self.assertEqual(levels, sorted(levels, key=["act", "decide", "waiting"].index))

    def test_an_unreleased_language_says_what_it_waits_for(self):
        self.plan("es", "a", 100, category="Not-Antisemitic")
        self.service().finish_rounds()
        self.assertIn("not released", self.needs()["release:es"]["title"])
        self.store.journal_add("client_package", "pilot sent to the client", by="owner", language="es")
        waiting = self.needs()["experts:es"]
        self.assertEqual((waiting["level"], waiting["action"]["page"]), ("waiting", "training"))
        self.store.reference_add("experts-es", "es", [{"item_id": "1", "part": "held_out",
                                                       "category": "Not Antisemitic", "unsure": False}],
                                 by="client-experts")
        self.assertIn("answers are in", self.needs()["release:es"]["title"])

    def test_samples_and_training_jobs_ask_nothing(self):
        from checker import jobs as jobs_module
        round_id = self.plan("de", "a", 100, category="Not-Antisemitic")
        self.store.set_round_status(round_id, "blocked")
        self.assertIn(f"fault:{self.store.round(round_id)['batch_id']}", self.needs())
        jobs_module.set_kind(self.settings, self.store.round(round_id)["batch_id"], "sample")
        self.assertNotIn(f"fault:{self.store.round(round_id)['batch_id']}", self.needs())

    def test_a_fault_in_the_panels_is_shown_not_fatal(self):
        from unittest import mock
        with mock.patch("checker.home.needs", side_effect=RuntimeError("boom")):
            snap = snapshot(self.store, self.settings, model=self.NoServer())
        self.assertEqual(snap["needs"][0]["key"], "home_error")
        self.assertIn("boom", snap["needs"][0]["detail"])

    def test_the_clients_newest_word_replaces_the_wait_for_the_experts(self):
        self.plan("es", "a", 100, category="Not-Antisemitic")
        self.service().finish_rounds()
        self.store.journal_add("client_package", "pilot sent to the client", by="owner", language="es")
        self.assertIn("experts:es", self.needs())
        self.store.journal_add("client_feedback", "client: no expert sheet", by="claude", language="es",
                               details={"title": "the client sends a categorized database instead",
                                        "next": "Import it on the Training page.", "level": "waiting"})
        after = self.needs()
        self.assertNotIn("experts:es", after)
        self.assertEqual((after["client:es"]["level"], after["client:es"]["action"]["page"]), ("waiting", "training"))
        self.assertIn("categorized database", after["client:es"]["title"])
        self.store.reference_add("client-db-es", "es", [{"item_id": "1", "part": "held_out",
                                                         "category": "Not Antisemitic", "unsure": False}],
                                 by="client")
        self.assertIn("answers are in", self.needs()["release:es"]["title"])  # once their answers are stored

    def test_nothing_needs_the_owner_when_all_is_well(self):
        self.plan("de", "a", 100, category="Not-Antisemitic")
        self.service().finish_rounds()
        snap = snapshot(self.store, self.settings, model=self.NoServer())
        self.assertEqual([n["key"] for n in snap["needs"]], ["worker"])  # tests run no 24/7 worker
        self.assertEqual(snap["next"]["rounds"], [])
        by_code = {x["code"]: x for x in snap["languages"]}
        self.assertTrue(by_code["hu"]["released"])
        self.assertFalse(by_code["es"]["released"])
        german = load_language("de")
        released = [r.get("prompt_version") for r in german.released or []]
        self.assertEqual(by_code["de"]["released"], german.prompt_version in released
                         or (german.tested_with or {}).get("prompt_version") == german.prompt_version)


class OwnerOrderTests(Base):
    """UI review Phase 2: the owner's order (job priority, paused jobs, language share) inside the fixed rules."""

    def plan(self, language, name, at, rows=1, test=False):
        round_id = self.engine.plan_round(self.batch([[i + 1, f"{name} {i}", ""] for i in range(rows)],
                                                     name=f"{name}.xlsx", language=language), test=test)
        self.store.db.execute("UPDATE rounds SET created_at=? WHERE round_id=?", (at, round_id))
        return round_id

    def job(self, round_id):
        return self.store.round(round_id)["batch_id"]  # a sheet that was never cut is its own job

    def rules(self):
        from checker import order
        return order.rules(self.store, self.settings)

    def next(self, skip=frozenset()):
        return self.store.next_round(skip, control.paused_languages(self.settings), self.rules())["round_id"]

    def service(self):
        return Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                       stable_after_s=0)

    def worker_order(self):
        """Run the worker and return the rounds in the order it started them; and the preview made before."""
        from unittest import mock
        import itertools
        ticks = itertools.count(1_900_000_000)
        with mock.patch("checker.store.time.time", lambda: next(ticks)):
            preview = [r["round_id"] for r in self.store.upcoming_rounds(20, rules=self.rules())]
            self.service().finish_rounds()
        started = [e["ref"] for e in self.store.db.execute(
            "SELECT ref FROM events WHERE kind='round_status' AND detail='running' ORDER BY id")]
        return preview, started

    def test_a_higher_priority_job_goes_next_and_the_change_is_logged(self):
        from checker import order
        a, b, c = self.plan("de", "a", 100), self.plan("de", "b", 101), self.plan("hu", "c", 102)
        self.assertEqual(self.next(), a)
        order.set_priority(self.store, self.settings, self.job(b), 2, by="owner", reason="client asked")
        self.assertEqual(self.next(), b)
        self.assertEqual(order.run_next(self.store, self.settings, "c.xlsx", by="owner"), 3)  # by its name
        self.assertEqual(self.next(), c)
        preview, started = self.worker_order()
        self.assertEqual(started, [c, b, a])
        self.assertEqual(preview, started)
        logged = [e["summary"] for e in self.store.journal(kind="order")]
        self.assertEqual(len(logged), 2)
        self.assertIn("priority 0 -> 2 (client asked)", logged[1])
        order.set_priority(self.store, self.settings, self.job(b), 0, by="owner")
        self.assertNotIn(self.job(b), order.load(self.settings)["priority"])

    def test_a_started_round_finishes_and_test_rounds_go_first_whatever_the_priority(self):
        from checker import order
        a = self.plan("de", "a", 100, rows=4)
        self.assertEqual(self.engine.run_round(a, limit=2), "paused")
        b = self.plan("de", "b", 101)
        order.run_next(self.store, self.settings, self.job(b), by="owner")
        self.assertEqual(self.next(), a)  # started first
        test = self.plan("hu", "t", 102, test=True)
        self.assertEqual(self.next(), test)  # test rounds before everything
        self.assertEqual(self.worker_order()[1], [a, test, a, b])  # a made way for the test, then went on

    def test_a_paused_job_waits_stops_after_the_row_in_progress_and_goes_on_later(self):
        from checker import order
        a, b = self.plan("de", "a", 100, rows=3), self.plan("de", "b", 101)
        order.pause_job(self.store, self.settings, self.job(a), by="owner", reason="client asked to wait")
        self.assertEqual(self.next(), b)
        self.assertEqual(self.engine.run_round(a), "paused")  # stops before its next row
        self.assertEqual(self.store.task_counts(a)["done"], 0)
        self.service().finish_rounds()
        self.assertEqual(self.store.round(b)["status"], "complete")
        self.assertEqual(self.store.round(a)["status"], "paused")
        self.assertTrue(order.resume_job(self.store, self.settings, self.job(a), by="owner"))
        self.assertFalse(order.resume_job(self.store, self.settings, self.job(a), by="owner"))
        self.service().finish_rounds()
        self.assertEqual(self.store.task_counts(a)["done"], 3)
        self.assertEqual([e["summary"].split(":")[0] for e in self.store.journal(kind="order")][::-1],
                         ["a.xlsx paused", "a.xlsx resumed"])

    def test_two_languages_follow_the_share(self):
        from checker import order
        de = [self.plan("de", f"d{i}", 100 + i) for i in range(6)]
        hu = [self.plan("hu", f"h{i}", 200 + i) for i in range(3)]
        order.set_share(self.store, self.settings, {"de": 2}, by="owner")
        preview, started = self.worker_order()
        languages = ["de" if r in de else "hu" for r in started]
        self.assertEqual(languages, ["de", "de", "hu"] * 3)  # two German turns for each Hungarian one
        self.assertEqual(preview, started)
        self.assertIn("language share: de 2", self.store.journal(kind="order")[0]["summary"])

    def test_without_a_share_or_priority_the_order_is_as_before(self):
        de = [self.plan("de", f"d{i}", 100 + i) for i in range(2)]
        hu = [self.plan("hu", f"h{i}", 200 + i) for i in range(2)]
        self.assertEqual(self.worker_order()[1], [de[0], hu[0], de[1], hu[1]])

    def test_an_unreadable_order_file_holds_every_job_and_says_so(self):
        from checker import order
        self.plan("de", "a", 100)
        (self.settings.data_dir / order.ORDER).write_text("{broken", encoding="utf-8")
        self.assertIsNone(self.store.next_round(rules=self.rules()))
        with self.assertRaises(ValueError):
            order.run_next(self.store, self.settings, "a.xlsx", by="owner")
        snap = snapshot(self.store, self.settings, model=GoldfishHomeTests.NoServer())
        self.assertIn("order_file", [n["key"] for n in snap["needs"] if n["level"] == "act"])
        self.assertTrue(snap["next"]["order_error"])

    def test_next_lists_the_jobs_in_order_with_a_paused_job_apart(self):
        from checker import home, order
        a, b, c = self.plan("de", "a", 100), self.plan("de", "b", 101), self.plan("hu", "c", 102)
        order.run_next(self.store, self.settings, self.job(c), by="owner")
        order.pause_job(self.store, self.settings, self.job(a), by="owner", reason="later")
        plan = home.next_rounds(self.store, self.settings, 2.0, [])
        self.assertEqual([(j["job"], j["priority"], bool(j["paused"])) for j in plan["jobs"]],
                         [(self.job(c), 1, False), (self.job(b), 0, False), (self.job(a), 0, True)])
        self.assertEqual((plan["jobs"][1]["starts_in_s"], plan["jobs"][1]["done_in_s"]), (2, 4))
        self.assertIsNone(plan["jobs"][2]["done_in_s"])
        needs = {n["key"]: n for n in snapshot(self.store, self.settings, model=GoldfishHomeTests.NoServer())["needs"]}
        self.assertEqual(needs[f"job_paused:{self.job(a)}"]["action"]["command"], ["resume", "--job", self.job(a)])

    def test_the_heartbeat_says_the_worker_follows_the_order(self):
        from checker.service import write_heartbeat
        write_heartbeat(self.settings, {"state": "idle"})
        beat = json.loads((self.settings.data_dir / "heartbeat.json").read_text(encoding="utf-8"))
        self.assertTrue(beat["follows_order"])
        self.assertTrue(snapshot(self.store, self.settings, model=GoldfishHomeTests.NoServer())["next"]
                        ["worker_follows_order"])

    def test_unknown_jobs_and_bad_values_are_refused_and_nothing_is_written(self):
        from checker import order
        self.plan("de", "a", 100)
        for bad in (lambda: order.set_priority(self.store, self.settings, "no-such-job", 1, by="owner"),
                    lambda: order.set_priority(self.store, self.settings, "a.xlsx", 500, by="owner"),
                    lambda: order.set_share(self.store, self.settings, {"de": 0}, by="owner"),
                    lambda: order.pause_job(self.store, self.settings, "no-such-job", by="owner", reason="x")):
            with self.assertRaises(ValueError):
                bad()
        self.assertFalse((self.settings.data_dir / order.ORDER).exists())
        self.assertEqual(self.store.journal(kind="order"), [])


class TrainingLoopTests(Base):
    """Steps 5.3-5.6: pass marks as data, decide, candidate authoring, one-click test, promote gate and rollback."""

    def setUp(self):
        super().setUp()
        import checker.prompt as prompt_module
        self.root = self.dir / "package"
        (self.root / "languages").mkdir(parents=True)
        (self.root / "cultures").mkdir(parents=True)
        (self.root / "languages" / "xx.language.xx1.txt").write_text(
            "Language notes (Testish).\n- Baseline rule one.\n", encoding="utf-8")
        (self.root / "cultures" / "xx-XX.xx1.txt").write_text(
            "Country notes (Testland).\n- Context rule one.\n", encoding="utf-8")
        self.pack = self.root / "languages" / "xx.json"
        self.pack.write_text(json.dumps({
            "code": "xx", "name": "Testish", "tested": False,
            "core": "p8",
            "notes": ["languages/xx.language.xx1.txt", "cultures/xx-XX.xx1.txt"],
            "notes_label": "xx1",
            "countries": {"main": "XX", "others": []},
            "history": [],
        }), encoding="utf-8")
        old = prompt_module.PACKAGE
        prompt_module.PACKAGE = self.root
        self.addCleanup(setattr, prompt_module, "PACKAGE", old)

    def sheet(self, name, rows):
        return self.batch([[f"id{i}", text, "Not-Antisemitic"] for i, text in enumerate(rows)],
                          name=f"{name}.xlsx", language="xx")

    def service(self):
        return Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                       stable_after_s=0)

    def test_noise_is_logged_and_shapes_default_pass_marks(self):
        from checker import loop
        self.assertIsNone(loop.get_noise(self.store, "xx"))
        rec = loop.set_noise(self.store, "xx", 6, 250, by="owner", note="repeat run")
        self.assertAlmostEqual(rec["rate"], 0.024)
        loaded = loop.get_noise(self.store, "xx")
        self.assertEqual((loaded["changed"], loaded["total"]), (6, 250))
        rules = loop.default_rules(loaded, has_held_out=True, has_practice=True,
                                   has_held_out_baseline=True, has_practice_baseline=True,
                                   held_out_sure=100, practice_sure=300)
        by_key = {(r["part"], r["metric"]): r for r in rules}
        self.assertEqual(by_key[("held_out", "agree")]["delta"], -2)  # round(100 * 0.024) = 2
        self.assertLessEqual(by_key[("practice", "errors")]["delta"], -8)  # ceil(300 * 0.024) + 1 = 9

    def test_marks_and_decide_compute_pass_fail_and_block_seen_held_out(self):
        from checker import feedback, loop
        batch = self.sheet("ref", [
            "calm zero", "calm one", "[Classical Antisemitism] bad two", "[Anti-Israel] bad three"])
        labels = [
            {"item_id": "id0", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "id1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "id2", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},
            {"item_id": "id3", "part": "held_out", "category": "Anti-Israel", "unsure": False},
        ]
        self.store.reference_add("ref1", "xx", labels, by="client-experts")
        base_r = self.engine.plan_round(batch, test=True)
        self.engine.run_round(base_r)

        loop.candidate_new(self.store, "xx", by="owner")
        loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt",
                            "Language notes (Testish).\n- Improved rule.\n", by="owner")
        cand = load_language("xx", candidate=True)

        rules = [
            {"id": "1", "label": "Held-out agree vs baseline", "part": "held_out", "metric": "agree",
             "op": ">=", "compare": "baseline", "delta": 0},
            {"id": "2", "label": "Practice errors", "part": "practice", "metric": "errors", "op": "<=", "target": 0},
            {"id": "3", "label": "Speed", "part": "all", "metric": "mean_seconds", "op": "<=", "target": 10.0},
            {"id": "4", "label": "No failed rows", "part": "all", "metric": "failed", "op": "<=", "target": 0},
        ]
        marks = loop.log_marks(self.store, language="xx", candidate_version=cand.prompt_version,
                               reference="ref1", rules=rules, by="owner", baseline_rounds=[base_r])
        self.assertTrue(marks["before_results"])

        cand_r = self.engine.plan_round(batch, candidate=True)
        self.engine.run_round(cand_r)
        decision = loop.decide(self.store, marks_journal=marks["journal"], candidate_rounds=[cand_r], by="owner")
        self.assertTrue(decision["passed"])
        self.assertEqual(len(decision["results"]), 4)
        self.assertTrue(all(r["passed"] for r in decision["results"]))
        self.assertIsNotNone(loop.passing_decision(self.store, "xx", cand.prompt_version))

        # Opening held-out errors blocks any subsequent held-out decision on the same reference
        feedback.errors(self.store, self.settings, "ref1", part="held_out", by="owner")
        blocked = loop.decide(self.store, marks_journal=marks["journal"], candidate_rounds=[cand_r],
                              by="owner", dry_run=True)
        self.assertFalse(blocked["passed"])
        self.assertTrue(blocked["held_out_blocked"])

    def test_candidate_new_edit_drop_protects_live_and_open_tests(self):
        from checker import loop
        live = load_language("xx")
        created = loop.candidate_new(self.store, "xx", by="owner")
        self.assertEqual(created["label"], "xx2")
        self.assertEqual(created["notes"], ["languages/xx.language.xx2.txt", "cultures/xx-XX.xx2.txt"])
        # Cannot create a second candidate while one exists
        with self.assertRaises(ValueError):
            loop.candidate_new(self.store, "xx", by="owner")
        # Live file cannot be edited via candidate_edit
        with self.assertRaises(ValueError):
            loop.candidate_edit(self.store, "xx", "languages/xx.language.xx1.txt", "hacked", by="owner")
        # Editing candidate changes candidate prompt_version and shows a diff against live
        edited = loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt",
                                     "Language notes (Testish).\n- Baseline rule one.\n- New rule two.\n", by="owner")
        self.assertNotEqual(edited["old_version"], edited["new_version"])
        state = loop.candidate_state(self.store, self.settings, "xx")
        self.assertEqual(state["live"]["version"], live.prompt_version)
        self.assertFalse(state["candidate"]["same_as_live"])
        self.assertTrue(any(line.startswith("+- New rule two.") for line in state["candidate"]["files"][0]["diff"]))
        # Planning a candidate test round locks editing until the round completes
        r = self.engine.plan_round(self.sheet("t", ["a"]), candidate=True)
        with self.assertRaises(ValueError):
            loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt", "changed mid-test", by="owner")
        # Dropping retires pending rounds and removes candidate from pack while keeping files on disk
        dropped = loop.candidate_drop(self.store, "xx", reason="start over", by="owner")
        self.assertEqual(dropped["retired"], [r])
        self.assertEqual(self.store.round(r)["status"], "blocked")
        self.assertTrue((self.root / "languages" / "xx.language.xx2.txt").is_file())
        self.assertIsNone(loop.candidate_state(self.store, self.settings, "xx")["candidate"])

    def test_one_click_test_auto_scores_decides_surfaces_in_needs_and_unlocks_promote(self):
        from checker import home, loop, training
        self.sheet("src", [
            "calm zero", "calm one", "[Classical Antisemitism] bad two", "[Anti-Israel] bad three"])
        labels = [
            {"item_id": "id0", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "id1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "id2", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},
            {"item_id": "id3", "part": "held_out", "category": "Anti-Israel", "unsure": False},
        ]
        self.store.reference_add("experts-xx", "xx", labels, by="client-experts")
        loop.candidate_new(self.store, "xx", by="owner")
        loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt",
                            "Language notes (Testish).\n- Better rule.\n", by="owner")
        cand = load_language("xx", candidate=True)

        # Promote is refused before a passing decision exists
        with self.assertRaises(ValueError):
            training.promote(self.store, self.engine, "xx", "trying early", by="owner")

        plan = loop.start_test(self.store, self.engine, self.settings, "xx", "experts-xx", by="owner")
        self.assertEqual(plan["status"], "running")
        self.assertEqual((plan["practice_rows"], plan["held_out_rows"]), (2, 2))
        self.assertIsNotNone(plan["live_test_round"])

        # Running the worker finishes both test rounds and auto-scores + auto-decides
        self.service().finish_rounds()
        state = loop.candidate_state(self.store, self.settings, "xx")
        self.assertEqual(state["test_plan"]["status"], "decided")
        self.assertIsNotNone(state["decision"])
        self.assertTrue(state["decision"]["passed"])
        self.assertTrue(state["can_promote"])

        # Needs you surfaces the passed candidate with one action to Open Training
        snap = snapshot(self.store, self.settings, model=GoldfishHomeTests.NoServer())
        cand_need = next(n for n in snap["needs"] if n["key"] == "candidate:xx")
        self.assertIn("passed all", cand_need["title"])
        self.assertEqual(cand_need["action"]["page"], "training")

        # Promote now succeeds WITHOUT --override
        done = training.promote(self.store, self.engine, "xx", "all marks passed", by="owner")
        self.assertEqual(done["to"], cand.prompt_version)
        self.assertFalse(done["override"])
        self.assertIsNotNone(done["decision_journal"])

    def test_rollback_restores_previous_version_and_rejudges_job_in_file_order(self):
        from checker import jobs, loop, training
        v1 = load_language("xx").prompt_version
        loop.candidate_new(self.store, "xx", by="owner")
        loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt",
                            "Language notes (Testish).\n- Experimental rule.\n", by="owner")
        training.promote(self.store, self.engine, "xx", "owner override test", by="owner", override=True)
        v2 = load_language("xx").prompt_version
        self.assertNotEqual(v1, v2)

        # Register a 3-part split job: part 1 finished with v2, part 2 half-done, part 3 pending
        names = ["g1", "g2", "g3"]
        parts = [self.sheet(n, [f"{n}a", f"{n}b"]) for n in names]
        rounds = [self.engine.plan_round(b) for b in parts]
        self.engine.run_round(rounds[0])
        self.engine.run_round(rounds[1], limit=1)
        sha = {b["batch_id"]: b["file_sha256"] for b in self.store.batches()}
        jobs.register(self.settings, job_id="xx-job", name="whole.xlsx", language="xx", sheet_rows=6,
                      flagged_rows=0, parts=[{"file": f"{n}.xlsx", "sha256": sha[b], "first": 2 * i + 1,
                                              "last": 2 * i + 2} for i, (n, b) in enumerate(zip(names, parts))])

        rolled = training.rollback(self.store, self.engine, "xx", "too many false alarms", by="owner",
                                   rejudge_done=True)
        self.assertEqual(rolled["from"], v2)
        self.assertEqual(rolled["to"], v1)
        self.assertEqual(load_language("xx").prompt_version, v1)
        self.assertEqual(len(rolled["rejudged"]), 1)
        self.assertEqual(len(rolled["planned"]), 2)
        # History is append-only (now has both v1->v2 and v2->v1)
        pack = json.loads(self.pack.read_text(encoding="utf-8"))
        self.assertEqual(len(pack["history"]), 2)
        self.assertEqual(len(self.store.journal(kind="rollback")), 1)
        # Running the worker re-judges in file order g1, g2, g3 with v1
        order_batches = []
        while (r := self.store.next_round()) is not None:
            order_batches.append(r["batch_id"])
            self.engine.run_round(r["round_id"])
        self.assertEqual(order_batches, parts)
        for r in rolled["rejudged"] + rolled["planned"]:
            self.assertEqual(self.store.round(r)["prompt_version"], v1)


class OutputsAndFiltersTests(Base):
    """Phase 4 (steps 4.1-4.4): package builder, deliveries register, held experts-check, and version/category filters."""

    def setUp(self):
        super().setUp()
        import checker.prompt as prompt_module
        self.root = self.dir / "package"
        (self.root / "languages").mkdir(parents=True)
        (self.root / "languages" / "xx.language.xx1.txt").write_text("Language notes (Testish) v1.\n", encoding="utf-8")
        (self.root / "languages" / "xx.language.xx2.txt").write_text("Language notes (Testish) v2.\n", encoding="utf-8")
        # Copy real de.json for released-language testing, plus an unreleased xx.json
        (self.root / "languages" / "de.json").write_text(
            (prompt_module.PACKAGE / "languages" / "de.json").read_text(encoding="utf-8"), encoding="utf-8")
        self.pack = self.root / "languages" / "xx.json"
        self.pack.write_text(json.dumps({
            "code": "xx", "name": "Testish", "tested": False, "core": "p8",
            "notes": ["languages/xx.language.xx1.txt"], "notes_label": "xx1",
            "candidate": {"notes": ["languages/xx.language.xx2.txt"], "notes_label": "xx2"},
            "history": [],
        }), encoding="utf-8")
        old = prompt_module.PACKAGE
        prompt_module.PACKAGE = self.root
        self.addCleanup(setattr, prompt_module, "PACKAGE", old)

    def service(self):
        return Service(self.engine, self.store, self.settings, stop=lambda: False, sleep=lambda _: None,
                       stable_after_s=0)

    def test_experts_check_package_allowed_for_unreleased_language_and_reimports_cleanly(self):
        from openpyxl import load_workbook
        from checker import feedback, packages
        batch = self.batch([
            ["101", "Calm post one", ""],
            ["102", "[Classical Antisemitism] Hostile post two", ""],
            ["103", "[Anti-Israel] Hostile post three", ""],
        ], name="xx_sample.xlsx", language="xx")
        r = self.engine.plan_round(batch)
        self.engine.run_round(r)
        self.service()._export_completed()

        # Unreleased language refused for 'delivery'
        with self.assertRaises(packages.PackageError):
            packages.build_package(self.store, self.settings, batch, kind="delivery", by="owner")

        # Allowed for 'experts-check', marked held_unreleased=True
        pkg = packages.build_package(self.store, self.settings, batch, rows_spec="1-3",
                                     kind="experts-check", name="pilot-3", by="owner")
        self.assertTrue(pkg["held_unreleased"])
        self.assertEqual(pkg["row_count"], 3)
        roles = {f["role"]: f for f in pkg["files"]}
        self.assertEqual(set(roles), {"client_xlsx", "evidence_pdf", "experts_sheet", "letter_docx"})
        folder = Path(pkg["folder"])
        for f in pkg["files"]:
            self.assertTrue((folder / f["name"]).is_file())
            self.assertEqual(packages._sha256(folder / f["name"]), f["sha256"])

        # Experts' sheet has 3 tabs and can be filled and imported straight into feedback.import_answers
        exp_path = folder / roles["experts_sheet"]["name"]
        wb = load_workbook(exp_path)
        self.assertEqual(wb.sheetnames, ["How to fill in", "1 Your categories", "2 SPOT's answers"])
        ws1 = wb["1 Your categories"]
        ws1["C2"] = "Not Antisemitic"
        ws1["C3"] = "Classical Antisemitism"
        ws1["C4"] = "Anti-Israel"
        filled = self.dir / "returned.xlsx"
        wb.save(filled)
        wb.close()
        imported = feedback.import_answers(self.store, self.settings, filled, batch, by="owner", check=True)
        self.assertEqual(imported["posts"], 3)

        # Unsent package surfaces in Needs you, and clears once marked sent
        snap = snapshot(self.store, self.settings, model=GoldfishHomeTests.NoServer())
        self.assertIn("unsent_packages", [n["key"] for n in snap["needs"]])
        sent = packages.mark_sent(self.store, pkg["package_id"], recipient="Client Team", note="emailed", by="owner")
        self.assertIsNotNone(sent["sent_at"])
        self.assertEqual(sent["recipient"], "Client Team")
        snap2 = snapshot(self.store, self.settings, model=GoldfishHomeTests.NoServer())
        self.assertNotIn("unsent_packages", [n["key"] for n in snap2["needs"]])
        self.assertEqual(len(self.store.journal(kind="delivery_sent")), 1)

    def test_merged_multi_batch_package_and_backfill(self):
        from checker import jobs, packages
        b1 = self.batch([["1", "Calm one", "Not-Antisemitic"],
                         ["2", "[Classical Antisemitism] Bad two", "Classical Antisemitism"]],
                        name="p1.xlsx", language="xx")
        b2 = self.batch([["3", "Calm three", "Not-Antisemitic"],
                         ["4", "[Anti-Israel] Bad four", "Anti-Israel"]],
                        name="p2.xlsx", language="xx")
        for b in (b1, b2):
            r = self.engine.plan_round(b)
            self.engine.run_round(r)
        sha = {b["batch_id"]: b["file_sha256"] for b in self.store.batches()}
        jobs.register(self.settings, job_id="xx-whole", name="whole.xlsx", language="xx", sheet_rows=4,
                      flagged_rows=4, parts=[
                          {"file": "p1.xlsx", "sha256": sha[b1], "first": 1, "last": 2},
                          {"file": "p2.xlsx", "sha256": sha[b2], "first": 3, "last": 4}])
        pkg = packages.build_package(self.store, self.settings, "xx-whole", rows_spec="1-4",
                                     kind="experts-check", name="merged-4", by="owner")
        self.assertEqual(pkg["row_count"], 4)
        self.assertEqual(pkg["rows_spec"], "1-4")
        self.assertEqual(len(packages.list_deliveries(self.store, job_id="xx-whole")), 1)

        # Backfill picks up a pre-existing client folder once and does not duplicate
        hist = self.settings.box_dir / "client" / "xx_old-100_2026-12-01"
        hist.mkdir(parents=True)
        (hist / "spot_testish_old-100-categorised_2026-12-01.xlsx").write_bytes(b"fake-xlsx")
        (hist / "spot_testish_old-100-categorised_2026-12-01.evidence.pdf").write_bytes(b"fake-pdf")
        added = packages.backfill_deliveries(self.store, self.settings, by="owner")
        self.assertEqual([p["package_id"] for p in added], ["xx_old-100_2026-12-01"])
        self.assertTrue(added[0]["backfilled"])
        self.assertEqual(packages.backfill_deliveries(self.store, self.settings, by="owner"), [])

    def test_merged_package_preserves_rich_source_styles(self):
        from openpyxl import Workbook, load_workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from checker import jobs, packages

        def styled_sheet(name: str, rows: list[list[str]]) -> Path:
            src = self.dir / name
            wb = Workbook()
            ws = wb.active
            ws.append(["ID", "Text", "Category"])
            for r in rows:
                ws.append(r)
            thin = Side(style="thin", color="CCCCCC")
            for c, align in enumerate([Alignment(horizontal="center"), Alignment(wrap_text=True, vertical="top"),
                                       Alignment(horizontal="right")], start=1):
                ws.cell(1, c).font = Font(bold=True, color="FFFFFF")
                ws.cell(1, c).fill = PatternFill("solid", fgColor="1F4E78")
                ws.cell(1, c).alignment = align
                ws.cell(1, c).border = Border(left=thin, right=thin, top=thin, bottom=thin)
            ws.cell(2, 1).alignment = Alignment(horizontal="left", vertical="center")
            ws.cell(2, 2).alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(2, 3).alignment = Alignment(horizontal="center", vertical="bottom")
            wb.save(src)
            wb.close()
            return src

        b1, _ = add_file(self.store, self.settings, styled_sheet("styled1.xlsx", [["1", "Calm styled post", "Not-Antisemitic"]]), "xx")
        b2, _ = add_file(self.store, self.settings, styled_sheet("styled2.xlsx", [["2", "[Classical Antisemitism] Hostile styled post", "Classical Antisemitism"]]), "xx")
        for b in (b1, b2):
            r = self.engine.plan_round(b)
            self.engine.run_round(r)
        sha = {b["batch_id"]: b["file_sha256"] for b in self.store.batches()}
        jobs.register(self.settings, job_id="xx-styled", name="styled_whole.xlsx", language="xx", sheet_rows=2,
                      flagged_rows=2, parts=[
                          {"file": "styled1.xlsx", "sha256": sha[b1], "first": 1, "last": 1},
                          {"file": "styled2.xlsx", "sha256": sha[b2], "first": 2, "last": 2}])
        pkg = packages.build_package(self.store, self.settings, "xx-styled", rows_spec="1-2",
                                     kind="experts-check", name="styled-2", by="owner")
        out_xlsx = Path(pkg["folder"]) / next(f["name"] for f in pkg["files"] if f["role"] == "client_xlsx")
        reopened = load_workbook(out_xlsx)
        self.assertTrue(reopened.worksheets[0].cell(1, 1).font.bold)
        self.assertTrue(reopened.worksheets[0].cell(2, 2).alignment.wrap_text)
        reopened.close()

    def test_review_and_reports_filter_by_version_and_spot_category(self):
        from checker import appdata, training
        b1 = self.batch([
            ["1", "Calm one", ""],
            ["2", "[Classical Antisemitism] Classic two", ""],
            ["3", "[Anti-Israel] Israel three", ""],
        ], name="part1.xlsx", language="xx")
        b2 = self.batch([
            ["4", "[Classical Antisemitism] Classic four", ""],
        ], name="part2.xlsx", language="xx")
        v1 = load_language("xx").prompt_version
        r1 = self.engine.plan_round(b1)
        self.engine.run_round(r1)
        training.promote(self.store, self.engine, "xx", "test v2", by="owner", override=True)
        v2 = load_language("xx").prompt_version
        r2 = self.engine.plan_round(b2)
        self.engine.run_round(r2)
        sha = {b["batch_id"]: b["file_sha256"] for b in self.store.batches()}
        from checker import jobs
        jobs.register(self.settings, job_id="xx-filt", name="filt.xlsx", language="xx", sheet_rows=4,
                      flagged_rows=0, parts=[
                          {"file": "part1.xlsx", "sha256": sha[b1], "first": 1, "last": 3},
                          {"file": "part2.xlsx", "sha256": sha[b2], "first": 4, "last": 4}])

        # Filter rows by short version prefix + SPOT category: e.g. "p8-xx1"'s Classical Antisemitism
        page = appdata.rows_page(self.store, self.settings, "xx-filt",
                                 version="p8-xx1", category="Classical Antisemitism")
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["rows"][0]["item_id"], "2")
        self.assertEqual(page["rows"][0]["version"], v1)
        self.assertEqual(set(page["version_options"]), {v1, v2})
        self.assertIn("Classical Antisemitism", page["category_options"])

        # Filter report by v2 only
        rep = appdata.job_report(self.store, self.settings, "xx-filt", version=v2)
        self.assertEqual(rep["processed"], 1)
        self.assertEqual(rep["counts"]["categories"], {"Classical Antisemitism": 1})
        self.assertEqual(set(rep["version_options"]), {v1, v2})


class SourcesAndLanguagesTests(Base):
    """Phase 3 (steps 3.1-3.4): inspect, sources register, auto-splitting ingest, and languages overview."""

    def test_inspect_reports_no_category_column_duplicates_language_guess_and_no_post_text(self):
        from openpyxl import Workbook
        from checker import sources
        path = self.dir / "hu_nocat.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.append(["ID", "Post Text"])
        secret_post = "Ez egy nagyon fontos magyar poszt hogy nem csak egy pelda őű SECRET_TOKEN_XYZ"
        ws.append(["1", secret_post])
        ws.append(["2", secret_post])  # exact duplicate
        ws.append(["3", "Még egy magyar mondat, mert az idő szép volt és nem esett az eső."])
        wb.save(path)

        info = sources.inspect_file(path, seconds_per_row=8.0, split_size=2)
        self.assertEqual(info["rows"], 3)
        self.assertEqual((info["with_category"], info["without_category"]), (0, 3))
        self.assertEqual((info["unique_texts"], info["duplicates"]), (2, 1))
        self.assertIn("No category column: {spot} gives its own category", info["flag_summary"])
        self.assertEqual(info["language_guess"]["code"], "hu")
        self.assertTrue(info["will_split"])
        self.assertEqual(info["groups"], 2)
        self.assertEqual(info["estimated_seconds"], 16)  # 2 unique texts * 8 s
        # No post text may ever leak into inspect output
        self.assertNotIn("SECRET_TOKEN_XYZ", json.dumps(info))

    def test_guess_language_handles_multiple_scripts_and_latin_languages(self):
        from checker.sources import guess_language
        self.assertEqual(guess_language(["Das ist ein deutscher Text und nicht einfach für die Leute."])["code"], "de")
        self.assertEqual(guess_language(["This is an English post that has words for the test with you."])["code"], "en")
        self.assertEqual(guess_language(["Ceci est un message pour les gens dans la rue avec des mots."])["code"], "fr")
        self.assertEqual(guess_language(["هذا نص عربي للاختبار والتأكد من التعرف على اللغة العربية"])["code"], "ar")
        self.assertEqual(guess_language(["Это русский текст для проверки определения языка в системе"])["code"], "ru")

    def test_ingest_auto_splits_large_mixed_sheet_into_one_job_and_records_source(self):
        from openpyxl import Workbook
        from checker import jobs, sources
        path = self.dir / "large_de.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.append(["Item Number", "Post Text", "Category"])
        for i in range(1, 6):
            ws.append([i, f"Deutscher Text Nummer {i} und nicht anders.", "Not Antisemitic" if i <= 3 else ""])
        wb.save(path)

        # split_size=2 -> 3 with-category (2 groups) + 2 without-category (1 group) = 3 backlog groups, 1 job
        res = sources.ingest_source(
            self.store, self.settings, path, language="de", kind="client",
            country="DE", sender="TEV", purpose="2025 full batch", size=2, by="owner"
        )
        self.assertEqual(res["mode"], "split")
        self.assertEqual(res["groups"], 3)
        registered = jobs.load(self.settings)
        self.assertEqual(len(registered), 1)
        self.assertEqual(len(registered[0]["parts"]), 3)
        self.assertEqual(registered[0]["flagged_rows"], 3)

        listed = sources.list_sources(self.store, language="de")
        self.assertEqual(len(listed), 1)
        self.assertEqual((listed[0]["sender"], listed[0]["country"], listed[0]["purpose"]),
                         ("TEV", "DE", "2025 full batch"))
        self.assertEqual(listed[0]["batches_created"], 3)
        self.assertEqual(listed[0]["job_id"], res["job_id"])
        self.assertEqual(len(self.store.journal(kind="source")), 1)

    def test_languages_overview_returns_live_candidate_history_and_noise(self):
        from checker import loop, sources
        loop.set_noise(self.store, "hu", 6, 250, by="owner")
        data = sources.languages_overview(self.store, self.settings)
        by_code = {p["code"]: p for p in data["languages"]}
        self.assertIn("de", by_code)
        self.assertIn("hu", by_code)
        self.assertEqual((by_code["hu"]["noise"]["changed"], by_code["hu"]["noise"]["total"]), (6, 250))
        self.assertTrue(len(by_code["hu"]["history"]) >= 3)
        self.assertTrue(by_code["de"]["released"])


class LessonsAndJournalTests(Base):
    """Steps 5.7-5.8: lessons as data, local candidate draft suggestions, and filterable training log."""

    def setUp(self):
        super().setUp()
        import checker.prompt as prompt_module
        self.root = self.dir / "package"
        (self.root / "languages").mkdir(parents=True)
        (self.root / "languages" / "xx.language.xx1.txt").write_text(
            "Language notes (Testish).\n- Baseline rule.\n", encoding="utf-8")
        self.pack = self.root / "languages" / "xx.json"
        self.pack.write_text(json.dumps({
            "code": "xx", "name": "Testish", "tested": False, "core": "p8",
            "notes": ["languages/xx.language.xx1.txt"], "notes_label": "xx1", "history": [],
        }), encoding="utf-8")
        old = prompt_module.PACKAGE
        prompt_module.PACKAGE = self.root
        self.addCleanup(setattr, prompt_module, "PACKAGE", old)

    def test_lessons_record_note_diff_and_fixed_vs_regressed_practice_errors(self):
        from checker import lessons, loop
        batch = self.batch([
            ["1", "Calm post SECRET_RAW_BODY_1", ""],
            ["2", "Ambiguous post two", ""],
        ], name="prac.xlsx", language="xx")
        labels = [
            {"item_id": "1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "2", "part": "practice", "category": "Classical Antisemitism", "unsure": False},
        ]
        self.store.reference_add("ref-prac", "xx", labels, by="client-experts")
        v1 = load_language("xx").prompt_version
        # v1 misses item 2 (fake model calls plain text Not Antisemitic)
        r1 = self.engine.plan_round(batch, test=True)
        self.engine.run_round(r1)

        loop.candidate_new(self.store, "xx", by="owner")
        loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt",
                            "Language notes (Testish).\n- Baseline rule.\n- Explain ambiguous slur.\n", by="owner")
        v2 = load_language("xx", candidate=True).prompt_version

        # Simulate v2 fixing item 2
        real = self.model.generate

        def better(p):
            if "Ambiguous post two" in p:
                return {"quote": "Ambiguous post two", "reason": "Uses slur.",
                        "category": "Classical Antisemitism", "unsure": False}, 0.2
            return real(p)

        self.model.generate = better
        r2 = self.engine.plan_round(batch, candidate=True)
        self.engine.run_round(r2)

        # Held-out lessons are refused
        with self.assertRaises(ValueError):
            lessons.record_lesson(self.store, self.settings, "xx", "ref-prac", v1, v2, part="held_out", by="owner")

        les = lessons.record_lesson(self.store, self.settings, "xx", "ref-prac", v1, v2, by="owner")
        self.assertEqual(les["verdict"], "helped")
        self.assertEqual(les["fixed_ids"], ["2"])
        self.assertEqual(les["regressed_ids"], [])
        self.assertEqual(les["net_delta"], 1)
        self.assertIn("- Explain ambiguous slur.", les["added_lines"])
        self.assertEqual(len(lessons.list_lessons(self.store, language="xx")), 1)

    def test_local_candidate_draft_suggests_lines_without_modifying_files_or_leaking_posts(self):
        from checker import lessons, loop
        batch = self.batch([["10", "Hostile text SECRET_NEVER_IN_DRAFT", ""]], name="p.xlsx", language="xx")
        self.store.reference_add("ref-d", "xx", [
            {"item_id": "10", "part": "practice", "category": "Classical Antisemitism", "unsure": False,
             "note": "coded slur"}], by="client-experts")
        r1 = self.engine.plan_round(batch, test=True)
        self.engine.run_round(r1)
        loop.candidate_new(self.store, "xx", by="owner")
        before_text = (self.root / "languages" / "xx.language.xx2.txt").read_text(encoding="utf-8")

        seen_prompts = []

        class FakeLocalModel:
            name = "qwen3.8:27b"

            def suggest_json(self, prompt_text, schema):
                seen_prompts.append(prompt_text)
                return {
                    "summary": "Clarify coded slur context.",
                    "suggestions": [{
                        "action": "add",
                        "file": "languages/xx.language.xx2.txt",
                        "proposed_line": "- Explain coded slur in context.",
                        "why": "Fixes practice miss ID 10.",
                        "targets_errors": ["10"],
                    }],
                }, 1.4

        draft = lessons.draft_suggestions(self.store, self.settings, FakeLocalModel(), "xx", "ref-d", by="owner")
        self.assertTrue(draft["local_only"])
        self.assertTrue(draft["requires_owner_approval"])
        self.assertEqual(len(draft["suggestions"]), 1)
        self.assertTrue(draft["suggestions"][0]["suggestion"])
        # Raw post text never sent in draft prompt; candidate note file left untouched on disk
        self.assertNotIn("SECRET_NEVER_IN_DRAFT", seen_prompts[0])
        self.assertEqual((self.root / "languages" / "xx.language.xx2.txt").read_text(encoding="utf-8"), before_text)
        self.assertEqual(len(self.store.journal(kind="candidate_draft")), 1)

    def test_journal_filters_and_facets(self):
        self.store.journal_add("note", "Alpha entry for Hungarian", by="owner", language="hu", version="p8-hu10-aaaaaaaaaaaa")
        self.store.journal_add("decision", "Beta passed all marks", by="claude", language="hu", version="p8-hu8-bbbbbbbbbbbb")
        self.store.journal_add("pause", "German paused by owner", by="owner", language="de")

        self.assertEqual(len(self.store.journal(version="p8-hu10")), 1)
        self.assertEqual(len(self.store.journal(by="claude")), 1)
        self.assertEqual(len(self.store.journal(search="alpha")), 1)
        self.assertEqual(len(self.store.journal(kind="pause", language="de", by="owner")), 1)
        facets = self.store.journal_facets()
        self.assertEqual(set(facets["actors"]), {"owner", "claude"})
        self.assertEqual(set(facets["languages"]), {"de", "hu"})
        self.assertIn("decision", facets["kinds"])

    def test_release_command_marks_language_tested_and_delivery_allowed_and_rejects_duplicates(self):
        from checker import training
        before = load_language("xx")
        self.assertFalse(before.tested)
        self.assertFalse(before.delivery_allowed(self.model.name, self.model.digest(),
                                                 before.prompt_version, self.model.options()))
        with self.assertRaises(ValueError):
            training.release(self.store, self.engine, "xx", "   ", by="owner")

        done = training.release(self.store, self.engine, "xx", "Owner approved after expert review", by="owner")
        after = load_language("xx")
        self.assertTrue(after.tested)
        self.assertTrue(after.delivery_allowed(self.model.name, self.model.digest(),
                                               after.prompt_version, self.model.options()))
        self.assertEqual(done["version"], after.prompt_version)
        self.assertEqual(len(self.store.journal(kind="release", language="xx")), 1)
        # Releasing the exact same live version + model + options a second time is rejected
        with self.assertRaises(ValueError):
            training.release(self.store, self.engine, "xx", "duplicate", by="owner")

    def test_assistant_reference_becomes_practice_only_once_people_reference_exists(self):
        from checker import loop
        self.batch([["1", "Post one", ""], ["2", "Post two", ""]], name="p.xlsx", language="xx")
        # Both an assistant-judged set and a people-judged set exist for 'xx'
        self.store.reference_add("ref-ai", "xx", [
            {"item_id": "1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "2", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},
        ], by="claude")
        self.store.reference_add("ref-experts", "xx", [
            {"item_id": "1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
        ], by="client-experts")
        loop.candidate_new(self.store, "xx", by="owner")
        loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt",
                            "Language notes (Testish).\n- Baseline rule.\n- New line.\n", by="owner")
        # Requesting held_out explicitly on the assistant set is refused once people sets exist
        with self.assertRaises(ValueError):
            loop.start_test(self.store, self.engine, self.settings, "xx", "ref-ai", part="held_out", by="owner")
        # Requesting part="all" automatically restricts the assistant set to practice-only
        plan = loop.start_test(self.store, self.engine, self.settings, "xx", "ref-ai", part="all", by="owner")
        self.assertEqual(plan["held_out_rows"], 0)
        self.assertEqual(plan["practice_rows"], 1)

    def test_linux_proc_meminfo_parser(self):
        from checker.guard import _parse_proc_meminfo
        sample = (
            "MemTotal:       16384000 kB\n"
            "MemFree:         2000000 kB\n"
            "MemAvailable:    8192000 kB\n"
            "SwapTotal:       4194304 kB\n"
            "SwapFree:        3145728 kB\n"
        )
        mem = _parse_proc_meminfo(sample)
        self.assertEqual(mem.free_pct, 50)
        self.assertAlmostEqual(mem.swap_used_gb, 1.0, places=3)

    def test_client_verify_checks_copied_instructions_against_candidate_round_version(self):
        from checker import client, loop
        unique_phrase = (
            "crimson lantern whispers across ancient mountain ridges while silver rivers wind "
            "through quiet cedar valleys beneath autumn stars and distant thunder echoes softly "
            "beyond marble towers near harbor lights"
        )
        loop.candidate_new(self.store, "xx", by="owner")
        loop.candidate_edit(
            self.store, "xx", "languages/xx.language.xx2.txt",
            f"Language notes (Testish).\n- Baseline rule.\n- Rule note: {unique_phrase}.\n",
            by="owner",
        )
        batch = self.batch([["1", "Simple neutral post text here", "Not Antisemitic"]], name="cand.xlsx", language="xx")
        # Candidate model echoes the candidate-only note line word-for-word in its reason
        self.model.generate = lambda p: (
            {"quote": "Simple neutral post text here",
             "reason": f"Matched note: {unique_phrase}.",
             "category": "Not Antisemitic", "unsure": False}, 0.2
        )
        rid = self.engine.plan_round(batch, candidate=True)
        self.engine.run_round(rid)
        rno = self.store.round(rid)["round_no"]
        out_path = self.settings.box_dir / "held" / "xx" / "cand_out.xlsx"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        info = client.build(self.store, self.settings, batch, rno, out_path)
        checks = {c["name"]: c for c in client.verify(self.store, self.settings, batch, rno, out_path, info)}
        self.assertFalse(checks["No internal instructions or file paths in the added columns"]["ok"],
                         "Expected candidate-only copied instruction line to be caught against candidate prompt")

    def test_sources_backfill_populates_historical_jobs_idempotently(self):
        from checker import sources
        self.batch([["1", "Post A", "Not Antisemitic"], ["2", "Post B", ""]], name="legacy_client.xlsx", language="xx")
        self.assertEqual(sources.list_sources(self.store), [])
        added = sources.backfill_sources(self.store, self.settings, by="owner")
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0]["file_name"], "legacy_client.xlsx")
        self.assertEqual(added[0]["with_category"], 1)
        self.assertEqual(added[0]["without_category"], 1)
        # Second call is idempotent
        self.assertEqual(sources.backfill_sources(self.store, self.settings, by="owner"), [])

    def test_daily_backup_launchd_template_and_installer(self):
        import plistlib
        import subprocess
        ops_dir = Path(__file__).resolve().parents[1] / "ops"
        template = (ops_dir / "com.spot.daily-backup.plist.template").read_text(encoding="utf-8")
        rendered = template.replace("__REPO__", "/tmp/spot").encode("utf-8")
        job = plistlib.loads(rendered)
        self.assertEqual(job["Label"], "com.spot.daily-backup")
        self.assertEqual(job["StartCalendarInterval"], {"Hour": 0, "Minute": 45})
        for dangerous in ("RunAtLoad", "KeepAlive"):
            self.assertNotIn(dangerous, job)
        installer = ops_dir / "install-daily-backup.sh"
        self.assertEqual(subprocess.run(["/bin/sh", "-n", str(installer)]).returncode, 0)

    def test_evidence_pdf_never_contains_actual_model_names_and_hu_trust_measured_without_releasing(self):
        from pypdf import PdfReader
        from checker import checks, client, evidence
        hu_data = json.loads((Path(__file__).resolve().parents[1] / "languages" / "hu.json").read_text(encoding="utf-8"))
        self.assertTrue(hu_data["tested"])
        self.assertTrue(hu_data["released"])
        self.assertIsNotNone(hu_data["trust"])
        mw = hu_data["trust"]["measured_with"]
        self.assertTrue(checks.matches_test(mw, mw["model"], mw["digest"], mw["prompt_version"],
                                            {**mw["options"], "num_ctx": 12288}))
        # Evidence PDF must never contain 'Model behind it' or actual model names
        batch = self.batch([["1", "Simple post text here", "Not Antisemitic"]], name="ev.xlsx", language="xx")
        rid = self.engine.plan_round(batch)
        self.engine.run_round(rid)
        rno = self.store.round(rid)["round_no"]
        out_xlsx = self.settings.box_dir / "held" / "xx" / "ev.xlsx"
        out_pdf = self.settings.box_dir / "held" / "xx" / "ev.evidence.pdf"
        out_xlsx.parent.mkdir(parents=True, exist_ok=True)
        info = client.build(self.store, self.settings, batch, rno, out_xlsx)
        ver = client.verify(self.store, self.settings, batch, rno, out_xlsx, info)
        rep = checks.evaluate(self.store, rid)
        evidence.write(self.store, self.settings, rid, rep, out_xlsx, info, ver, out_pdf, out_xlsx.name)
        pdf_text = "\n".join(p.extract_text() or "" for p in PdfReader(str(out_pdf)).pages)
        self.assertNotIn("Model behind it", pdf_text)
        self.assertNotIn(self.model.name, pdf_text)
        self.assertNotIn("Ollama", pdf_text)
        self.assertIn("The Judge v1", pdf_text)

    def test_english_language_pack_en1_is_valid_unreleased_and_notes_exist(self):
        pkg = Path(__file__).resolve().parents[1]
        expected = {
            "en": ("en2", ["languages/en.language.en2.txt", "cultures/en-INTL.en2.txt"]),
            "ru": ("ru2", ["languages/ru.language.ru2.txt", "cultures/ru-RU.ru2.txt"]),
            "ro": ("ro2", ["languages/ro.language.ro2.txt", "cultures/ro-RO.ro2.txt"]),
            "es": ("es2", ["languages/es.language.es2.txt", "cultures/es-INTL.es2.txt"]),
            "ar": ("ar2", ["languages/ar.language.ar2.txt", "cultures/ar-MENA.ar2.txt"]),
            "fr": ("fr2", ["languages/fr.language.fr2.txt", "cultures/fr-FR.fr2.txt"]),
        }
        for code, (label, notes) in expected.items():
            data = json.loads((pkg / "languages" / f"{code}.json").read_text(encoding="utf-8"))
            self.assertEqual(data["code"], code)
            self.assertEqual(data["core"], "p8")
            self.assertEqual(data["notes_label"], label)
            self.assertFalse(data["tested"], f"{code} must stay untested until evaluated")
            self.assertIsNone(data["tested_with"])
            self.assertEqual(data["released"], [])
            self.assertEqual(data["notes"], notes)
            for rel in notes:
                p = pkg / rel
                self.assertTrue(p.is_file(), f"Missing note file {rel}")
                self.assertGreater(len(p.read_text(encoding="utf-8").split()), 100)

    def test_ground_quote_handles_ellipsis_with_short_fragment_and_per_part_alignment(self):
        from checker import verdict
        post = "Wait... the writer explicitly claims that Jews control all global banks and media today."
        # Leading 1-word fragment before post's own '...' plus exact continuation
        ok, delivered, note = verdict.ground_quote("Wait ... the writer explicitly claims that Jews control all global banks", post)
        self.assertTrue(ok)
        self.assertEqual(note, verdict.JOINED_NOTE)
        # Per-part minor spelling alignment inside a joined quote
        ok2, delivered2, note2 = verdict.ground_quote(
            "the writer explicitly claims ... control all global bankz and media today", post)
        self.assertTrue(ok2)
        self.assertEqual(note2, verdict.JOINED_NOTE)
        self.assertIn("banks", delivered2)
        # Anti-spoofing: trivial two 1-word fragments must still fail
        ok3, _, _ = verdict.ground_quote("the ... and", post)
        self.assertFalse(ok3)

    def test_quotes_check_counts_distinct_posts_so_campaign_copies_do_not_false_stop(self):
        from checker import checks
        # 50 rows where 1 duplicated post (5 copies) has bad quotes -> 1 of 46 distinct posts (~2.2% <= 8%)
        rows = [[str(i), f"Unique clean post number {i} with normal text", "Not Antisemitic"] for i in range(1, 46)]
        for i in range(46, 51):
            rows.append([str(i), "Repeated long campaign post with identical body", "Not Antisemitic"])
        batch = self.batch(rows, name="dup_quotes.xlsx", language="xx")
        real_gen = self.model.generate

        def gen(p):
            if "Repeated long campaign post" in p:
                return {"quote": "completely invented quote never in post", "reason": "Neutral.",
                        "category": "Not Antisemitic", "unsure": False}, 0.1
            return real_gen(p)

        self.model.generate = gen
        rid = self.engine.plan_round(batch)
        self.engine.run_round(rid)
        self.assertEqual(checks.running_problems(self.store, rid), [])

    def test_ground_quote_folds_arabic_orthography_and_hashtag_underscores_preserving_verbatim_text(self):
        from checker import verdict
        # Arabic alef-hamza (أ vs ا) and taa marbuta (ة vs ه) match and return the post's exact verbatim text
        ar_post = "نعزي المداخلة في اخوانهم احفاد القردة والخنازير اليوم"
        ok, delivered, note = verdict.ground_quote("أحفاد القرده والخنازير", ar_post)
        self.assertTrue(ok)
        self.assertEqual(delivered, "احفاد القردة والخنازير")
        self.assertEqual(note, verdict.ALIGNED_NOTE)
        # Hashtag underscores match space-separated words in the model quote
        hash_post = "شرح النظام وكيف #تخدمهم_الماسونية_تلقائيا في العالم"
        ok2, delivered2, note2 = verdict.ground_quote("شرح النظام وكيف #تخدمهم_الماسونية تلقائيا", hash_post)
        self.assertTrue(ok2)
        self.assertIn("تخدمهم_الماسونية_تلقائيا", delivered2)
        self.assertEqual(note2, verdict.ALIGNED_NOTE)
        # Fabricated Arabic phrase must still be rejected
        ok3, _, _ = verdict.ground_quote("اللعنة على اليهود", ar_post)
        self.assertFalse(ok3)
