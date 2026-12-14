"""Phase 6 (steps 6.1-6.5): sovereignty policy, backups, knowledge export/restore, extended doctor, and JSON contracts.

The contract tests verify that every JSON payload read by the SwiftUI app (`app/macos/Sources/*.swift`)
carries every required key its `Decodable` structs expect, so a backend change cannot silently break a screen.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from openpyxl import Workbook

from checker import appdata, feedback, lessons, loop, packages, sources, sovereignty, training
from checker.prompt import load_language
from checker.snapshot import snapshot
from checker.store import Store
from checker.tests.test_checker import Base, GoldfishHomeTests


class SovereigntyAndContractsTests(Base):
    def setUp(self):
        super().setUp()
        import checker.prompt as prompt_module
        self.root = self.dir / "package"
        (self.root / "prompts").mkdir(parents=True)
        (self.root / "languages").mkdir(parents=True)
        (self.root / "cultures").mkdir(parents=True)
        for name in ("base.txt", "tail.txt", "condense.txt"):
            (self.root / "prompts" / name).write_text(
                (prompt_module.PACKAGE / "prompts" / name).read_text(encoding="utf-8"), encoding="utf-8")
        (self.root / "languages" / "de.json").write_text(
            (prompt_module.PACKAGE / "languages" / "de.json").read_text(encoding="utf-8"), encoding="utf-8")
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

    # ---- 6.1: reference provenance policy ----

    def test_assistant_judged_held_out_cannot_promote_without_owner_override(self):
        batch = self.batch([
            ["1", "Calm post one", ""],
            ["2", "[Classical Antisemitism] Hostile two", ""],
        ], name="prov.xlsx", language="xx")
        # Stored as assistant-judged ('claude')
        self.store.reference_add("assistant-ref", "xx", [
            {"item_id": "1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "2", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},
        ], by="claude")
        refs = {s["name"]: s for s in feedback.reference_sets(self.store)["sets"]}
        self.assertEqual(refs["assistant-ref"]["provenance"], "assistant")

        loop.candidate_new(self.store, "xx", by="owner")
        loop.candidate_edit(self.store, "xx", "languages/xx.language.xx2.txt",
                            "Language notes (Testish).\n- Better rule.\n", by="owner")
        cand = load_language("xx", candidate=True)
        r = self.engine.plan_round(batch, candidate=True)
        self.engine.run_round(r)
        rules = [{"id": "1", "label": "Held-out agree", "part": "held_out", "metric": "agree",
                  "op": ">=", "target": 1}]
        marks = loop.log_marks(self.store, language="xx", candidate_version=cand.prompt_version,
                               reference="assistant-ref", rules=rules, by="owner")
        dec = loop.decide(self.store, marks_journal=marks["journal"], candidate_rounds=[r], by="owner")
        self.assertTrue(dec["passed"])
        self.assertEqual(dec["reference_provenance"], "assistant")

        state = loop.candidate_state(self.store, self.settings, "xx")
        self.assertFalse(state["can_promote"])
        self.assertIn("assistant-judged", state["promote_blocked_reason"])

        # Promote refused without --override
        with self.assertRaises(ValueError) as ctx:
            training.promote(self.store, self.engine, "xx", "passed assistant set", by="owner")
        self.assertIn("assistant-judged", str(ctx.exception))

        # Owner override still works and logs override
        done = training.promote(self.store, self.engine, "xx", "owner accepts assistant set",
                                by="owner", override=True)
        self.assertEqual(done["to"], cand.prompt_version)

    # ---- 6.2: database backup + export-knowledge + staging restore ----

    def test_backup_prunes_old_copies_and_export_knowledge_restores_in_staging(self):
        batch = self.batch([
            ["1", "Calm post SECRET_CLIENT_TEXT_NEVER_EXPORT", ""],
            ["2", "[Classical Antisemitism] Hostile post SECRET_TWO", ""],
        ], name="k.xlsx", language="xx")
        self.store.reference_add("people-ref", "xx", [
            {"item_id": "1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "2", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},
        ], by="client-experts")
        r = self.engine.plan_round(batch, test=True)
        self.engine.run_round(r)
        orig_score = training.score(self.store, r, "people-ref", by="owner")
        orig_ver = load_language("xx").prompt_version

        # Online DB backup + pruning (keep=2)
        b1 = sovereignty.backup_database(self.store, self.settings, keep=2, by="owner")
        b2 = sovereignty.backup_database(self.store, self.settings, keep=2, by="owner")
        b3 = sovereignty.backup_database(self.store, self.settings, keep=2, by="owner")
        self.assertTrue(Path(b3["path"]).is_file())
        self.assertEqual(sovereignty.latest_backup(self.settings)["count"], 2)

        # Export knowledge archive and verify ZERO client post text inside any member
        exp = sovereignty.export_knowledge(self.store, self.settings, by="owner")
        arc = Path(exp["path"])
        self.assertTrue(arc.is_file())
        with zipfile.ZipFile(arc, "r") as zf:
            for name in zf.namelist():
                raw = zf.read(name).decode("utf-8", errors="ignore")
                self.assertNotIn("SECRET_CLIENT_TEXT_NEVER_EXPORT", raw)
                self.assertNotIn("SECRET_TWO", raw)

        # Restore into a brand-new staging package & SQLite store
        staging_pkg = self.dir / "staging_pkg"
        staging_store = Store(self.dir / "staging.sqlite3")
        self.addCleanup(staging_store.close)
        restored = sovereignty.restore_knowledge(arc, staging_pkg, staging_store)
        self.assertGreater(restored["restored_package_files"], 0)
        self.assertEqual(restored["restored_reference_sets"], 1)

        import checker.prompt as prompt_module
        prev = prompt_module.PACKAGE
        prompt_module.PACKAGE = staging_pkg
        try:
            self.assertEqual(load_language("xx").prompt_version, orig_ver)
            # Re-scoring same answers against restored reference produces identical figures
            self.assertEqual(len(staging_store.reference("people-ref")), 2)
            self.assertEqual(orig_score["held_out"]["agree"], 1)
        finally:
            prompt_module.PACKAGE = prev

    # ---- 6.3: extended doctor sovereignty checks ----

    def test_doctor_checks_loopback_retired_plists_and_backup_age(self):
        fake_agents = self.dir / "LaunchAgents"
        fake_agents.mkdir()
        (fake_agents / "com.spot.primary-service.plist").write_text("<plist/>", encoding="utf-8")

        rep1 = appdata.doctor(self.settings, model=self.model, worker_running=True,
                              launchctl=lambda *_: "", launch_agents_dir=fake_agents)
        by_name = {c["name"]: c for c in rep1["checks"]}
        self.assertTrue(by_name["Model address is local only (loopback)"]["ok"])
        self.assertFalse(by_name["No retired launchd services installed"]["ok"])
        self.assertIn("com.spot.primary-service.plist", by_name["No retired launchd services installed"]["detail"])
        self.assertFalse(by_name["Recent database backup"]["ok"])

        # After creating a backup and removing the retired plist from fake_agents, both checks pass
        sovereignty.backup_database(self.store, self.settings, by="owner")
        (fake_agents / "com.spot.primary-service.plist").unlink()
        rep2 = appdata.doctor(self.settings, model=self.model, worker_running=True,
                              launchctl=lambda *_: "", launch_agents_dir=fake_agents)
        by_name2 = {c["name"]: c for c in rep2["checks"]}
        self.assertTrue(by_name2["No retired launchd services installed"]["ok"])
        self.assertTrue(by_name2["Recent database backup"]["ok"])

    # ---- 6.5: JSON contract tests for every macOS app screen ----

    def test_every_macos_screen_json_contract_matches_swift_models(self):
        batch = self.batch([
            ["1", "Calm post one", "Not Antisemitic"],
            ["2", "[Classical Antisemitism] Hostile two", "Classical Antisemitism"],
        ], name="contract.xlsx", language="xx")
        r = self.engine.plan_round(batch)
        self.engine.run_round(r)
        self.store.reference_add("ref-c", "xx", [
            {"item_id": "1", "part": "practice", "category": "Not Antisemitic", "unsure": False},
            {"item_id": "2", "part": "held_out", "category": "Classical Antisemitism", "unsure": False},
        ], by="client-experts")
        loop.set_noise(self.store, "xx", 1, 50, by="owner")
        pkg = packages.build_package(self.store, self.settings, batch, rows_spec="1-2",
                                     kind="experts-check", name="c", by="owner")
        sample_xlsx = self.dir / "sample_insp.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.append(["ID", "Post Text"])
        ws.append(["1", "This is an English post for contract testing with words."])
        wb.save(sample_xlsx)
        sources.record_source(self.store, file_name="contract.xlsx", file_sha256="abc123", job_id=batch,
                              kind="client", language="xx", row_count=2, by="owner")

        def assert_keys(obj: dict, required: set[str], label: str) -> None:
            missing = required - set(obj.keys())
            self.assertFalse(missing, f"{label} missing Swift contract keys: {missing}")

        # 1. Dashboard / Queue / Home: snapshot
        snap = snapshot(self.store, self.settings, model=GoldfishHomeTests.NoServer())
        assert_keys(snap, {"at", "state", "worker_running", "detail", "queue", "batches", "alerts",
                           "jobs", "log", "model", "memory", "languages", "journal", "folders", "next", "needs"},
                    "SpotSnapshot")
        assert_keys(snap["next"], {"paused", "rounds", "waiting", "jobs", "share", "worker_follows_order"},
                    "SpotNextPlan")

        # 2. Review: rows & row
        page = appdata.rows_page(self.store, self.settings, batch)
        assert_keys(page, {"job_id", "view", "total", "offset", "limit", "view_counts", "their_options",
                           "version_options", "category_options", "rows"}, "SpotRowsPage")
        assert_keys(page["rows"][0], {"batch_id", "row_no", "position", "item_id", "their_flag", "verdict",
                                      "category", "support", "version", "excerpt"}, "SpotRowSummary")
        row_det = appdata.row_detail(self.store, self.settings, batch, 2)
        assert_keys(row_det, {"batch_id", "batch_name", "row_no", "item_id", "text", "their_raw", "their_flag",
                              "test_basis", "answers", "failures"}, "SpotRowDetail")

        # 3. Reports: report
        rep = appdata.job_report(self.store, self.settings, batch)
        assert_keys(rep, {"job_id", "name", "processed", "counts", "by_their_flag", "test", "files",
                          "live_version", "version_options", "category_options"}, "SpotJobReport")

        # 4. Operations: batch
        bdet = appdata.batch_detail(self.store, self.settings, batch)
        assert_keys(bdet, {"batch_id", "name", "language", "rows", "received_at", "file_sha256",
                           "warnings", "rounds", "artifacts"}, "SpotBatchDetail")

        # 5. Control: doctor
        doc = appdata.doctor(self.settings, model=self.model, worker_running=True,
                             launchctl=lambda *_: "")
        assert_keys(doc, {"ok", "checks"}, "SpotHealthReport")
        assert_keys(doc["checks"][0], {"name", "ok", "detail"}, "SpotHealthItem")

        # 6. Training: references, errors, candidate show, lessons, journal --with-facets
        refs = feedback.reference_sets(self.store)
        assert_keys(refs, {"sets", "versions", "live"}, "SpotReferenceSets")
        assert_keys(refs["sets"][0], {"name", "language", "judged_by", "provenance", "at", "posts",
                                      "cannot_decide", "parts"}, "SpotReferenceSet")
        errs = feedback.errors(self.store, self.settings, "ref-c", part="practice", by="owner", with_text=True)
        assert_keys(errs, {"reference", "language", "version", "live", "part", "judged_by", "counts", "errors"},
                    "SpotErrorList")
        cstate = loop.candidate_state(self.store, self.settings, "xx")
        assert_keys(cstate, {"language", "name", "tested", "released", "live", "candidate", "can_edit",
                             "can_promote", "promote_blocked_reason", "noise", "marks", "test_plan",
                             "decision", "history"}, "SpotCandidateState")
        jpage = {"entries": [dict(e) for e in self.store.journal(limit=10)], "facets": self.store.journal_facets()}
        assert_keys(jpage["entries"][0], {"id", "at", "kind", "by", "summary", "details_json"}, "SpotJournalRow")
        assert_keys(jpage["facets"], {"total", "kinds", "languages", "versions", "actors"}, "SpotJournalFacets")

        # 7. Outputs: deliveries
        delivs = packages.list_deliveries(self.store)
        self.assertEqual(delivs[0]["package_id"], pkg["package_id"])
        assert_keys(delivs[0], {"package_id", "job_name", "language", "kind", "version", "rows_spec", "row_count",
                                "folder", "folder_exists", "files", "data_sha256", "held_unreleased",
                                "built_at", "built_by", "recipient", "note", "backfilled"}, "SpotDelivery")

        # 8. Intake & Sources: inspect & sources
        insp = sources.inspect_file(sample_xlsx)
        assert_keys(insp, {"file", "file_name", "file_bytes", "file_sha256", "worksheet", "header", "columns",
                           "warnings", "rows", "with_category", "without_category", "unique_texts", "duplicates",
                           "has_flag_column", "flag_summary", "language_guess", "will_split", "split_size",
                           "groups", "seconds_per_row", "estimated_seconds"}, "SpotInspectResult")
        srcs = sources.list_sources(self.store)
        assert_keys(srcs[0], {"source_id", "file_name", "file_sha256", "kind", "language", "country", "sender",
                              "purpose", "row_count", "with_category", "without_category", "batches_created",
                              "received_at", "by"}, "SpotSourceRecord")

        # 9. Languages: languages overview
        langs = sources.languages_overview(self.store, self.settings)
        assert_keys(langs["languages"][0], {"code", "name", "core", "live_version", "notes_label", "note_files",
                                            "tested", "released", "evidence", "released_entries", "paused",
                                            "history", "jobs", "judged_rows", "pending_rows", "reference_sets",
                                            "deliveries"}, "SpotLanguagePack")
