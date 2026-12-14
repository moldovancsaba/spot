# Owner decisions, 2026-11-30 to 2026-12-01

What the owner decided while the checker was rebuilt. These are the requirements the design answers to.

| Decision | Effect |
|---|---|
| Results should take under 10 s per row, without swapping | speed target; the swap part is not met (see evidence §12) |
| SPOT is not the final gate: it checks other systems' flags and explains, so others can check their system | blind judgement, code comparison, evidence on every row |
| More languages later; add sheets, process, return, several rounds | language packs, intake, append-only rounds |
| SPOT is fully humanless; it never gets direct human feedback and is retrained from time to time | no review queue, no human decision buttons, no sign-off; automatic checks hold bad batches |
| In normal operation SPOT runs 24/7 | launchd service, pause that survives a reboot, safeguards |
| The `Category` column of the German sheet is the other system's flag | it is what gets checked |
| Act on errors early; never let them stack up; test small first | early stop inside a round, pause after two bad batches, 100-row pilot |
| Release version `p4-788a9ce0de66` despite missing one of eight pre-set marks by one post | German marked tested |
| Batches of 500 | backlog cut into batches of 500 rows |
| Implement the new checker in SPOT, fix the app and start normal operation | 24/7 switched on; old model services disabled |
| Refactoring the app is acceptable, but nothing may be ruined | the original app was refactored: same pages, layout, cards, charts and settings |
| Also check the rows without a category, after the others (2026-12-01) | queued as 59 further batches of the same job; SPOT reports its own category; kept apart from agreement and dispute rates |
| The old root reboot job was switched off and removed **on Claude's advice**; the owner ran the commands | its settings file moved to `runs/_archive/`; no installed background job restarts the Mac; **nothing replaced it** |
| Long-running processes need meaningful names, never a bare `python` or `bash` | `spot-checker`, `spot-swapwatch`, `spot-ollama-guard`, `dsh-harness-web`, `jev-retrain` |
| The reports must not change (stated 2026-12-01); install the restored layout (approved 2026-12-01) | sender's sheet plus the 24 established columns; SPOT's other details in a separate file |
| SPOT runs 24/7 **and restarts every morning at 1 AM** (restated 2026-12-01) | job installed 2026-12-01 17:47. **It restarted the Mac at 01:00 on 2026-12-02 and SPOT came back by itself within a minute.** More nights are not yet observed |
| Every delivery to the client includes an evidence file (decided 2026-12-02); from now on, continuous delivery rather than test campaigns, with training from time to time | first one made by hand for the first 500 rows; **automatic production with every delivered group is to be built and belongs in the production plan** |
| Reports name the AI roles, **The Judge, The Cleaner, The Shortener, The Healer**, never the exact models, because the models will be updated from time to time (decided 2026-12-02) | role name plus version number in reports (`The Judge v1`); exact models only in [`MODEL_VERSIONS.md`](MODEL_VERSIONS.md), `model_versions.json` and each delivery's evidence record |
| No empty cell in a delivered report: where a value does not exist the cell says so and why (decided 2026-12-02) | done by hand for the first 500 rows (client file, 35 columns). Judge Score and Confidence Score carry test-based figures with their counts, not a per-post probability. **The live checker's own reports still show the exact model name and leave ten columns empty; changing them needs the owner's yes** |
| Set the model server to one request slot (approved 2026-12-02) | done 12:53: `OLLAMA_NUM_PARALLEL=1`, kept across restarts by `spot-ollama-guard`. A first step against swapping, not yet shown to be enough |
| Stop the memory guard reloading the model at the model server's normal overshoot (approved 2026-12-02) | done 13:20: swap-growth limit 6 GB to 16 GB; free memory under 8% still pauses. First 25 minutes: no reload, 13.2 GB per hour written to swap (night before: about 53). A whole night not yet watched |
| The worker delivers every group in the client format with an evidence file (plan package 5.1, approved 2026-12-02) | installed 15:31; 26 earlier groups written again; the next three groups arrived by themselves with every check passed; the combined file for a whole job and the draft letter are still to build |
| Install the two check fixes and release the waiting rows (approved 2026-12-03) | done 11:32: leaks are 25+ copied instruction words or a file path; copies differing only in links are one post. The held group 21001–21500 was delivered; a second round queued the 231 unjudged rows of 22501–23000 |
| Pause live {spot} for about an hour so the new instructions judge the next 500 rows for the client's quality check (approved 2026-12-03) | paused 11:40:49, resumed 13:03:57 (83 minutes; p5 needs about 10 s per row). The file is a quality-check file, marked held because p5 is untested |
| Pause live {spot} about 80 minutes so p7 judges the next 500 rows again and replaces the p5 file in the unsent client package (approved 2026-12-03) | paused 15:04:33, resumed 16:20:33 (76 minutes; about 9.1 s per row, median 7.7 s). Held because p7 is untested; 19/19 client-file checks; package rebuilt, p5 files kept in `superseded-p5-20261203/`, not sent |
| Update live {spot} with the new Judge instructions and give the client an xlsx of the next 500 from real work (owner, 2026-12-03 16:30: "make sure that spot updated and give me an xls from s real work results"; the first 500 are closed) | p7 (`p7-e1b05efc8b6f`) released into live at 16:38 between groups (live paused 16:37:22–16:38:20, the group in progress finished first with p4). Recorded under `released` in `languages/de.json` with its basis; it passes the delivery check, but its rows say "no test figures" because it was not run on the 197-post test set (p4's figures are not borrowed). Backup `runs/_archive/before-p7-release-20261203/` (code and database). 136/136 tests. The next 500 judged again in live as round 2 (`de-20261201-1452d75e53-r2`); all new groups use p7 (about 9 s per row against 6.6 s) |
| Languages to support (client, 2026-12-03): 2025 Hungarian, English, German, French, Spanish, Russian, Arabic, Romanian; 2026 also Polish, Greek, Swedish, Italian, Dutch, Portuguese, Armenian | only German has a language pack today; each language needs its own pack, test and answer key (`GOLD_SET_PROTOCOL_HU.md`). The German `Category` column was made by the client's AI, so German disputes are not proof of {spot} errors; the Hungarian categories (human) will be the stronger reference |
| No reliance on human input: a sovereign 24/7 judgement engine that keeps learning (restated 2026-12-01) | **not met**: no learning loop; the worker still pauses, holds or blocks work until a person acts |

## Mistakes made and corrected during this work

- The new service was first installed under the name `python`, against the project's process-name rule.
- The app was first replaced by a new one-screen app that dropped the original screens and showed only the
  batch in work. It was replaced by the refactored original app. Neither the simple app (in
  `runs/_archive/checker-simple-app-20261201/`) nor its screens are in use.
- Documentation and test evidence were not updated together with the code.
- The 29,443 rows with an empty category were left out of the queue without the owner's approval, and all rows
  with a category were called "flagged", although the other system marks 17,283 of them "Not antisemitic".
- The rebuild replaced the report layout (all 24 added columns, the tab name, an extra tab) and dropped the
  PDF reports. The layout was restored the same day; the PDF reports were not.
- The live worker was paused from 14:43 to 15:00 to test new features, without asking.
- 2026-12-03: a download into `spot_box/IHRA/` overwrote the owner's own copy of the IHRA working definition
  PDF with the site's 403 error page, because the folder was not looked at first. The owner downloaded it again.

## Decisions still open

- Commit and version number for this work (nothing is committed; `VERSION` still says 0.5.2).
- What an empty category means in the other system (not yet checked, passed, or something else). Until known,
  an antisemitic post SPOT finds among those rows cannot be called one their system missed.
- What to do about swapping. Overnight 2026-12-02 it wrote 571 GB (about 1.3 TB a day at that rate); the cause is not known (evidence §12).
- The format of the analysis that will come back for retraining.
- Whether macOS may install updates by itself (on now): an update can change what SPOT runs on.
- Continuous learning without a person (required, see above).
- The production environment and workflow plan was written on 2026-12-02 as a proposal: [`PRODUCTION_PLAN_2026-12-02.md`](PRODUCTION_PLAN_2026-12-02.md). Its section 7 lists the decisions it needs.
- Whether the Mac should switch itself on after a power cut (`pmset autorestart`, now off).
- The PDF reports of the old system.
- Whether receiving systems can work with the report columns that are now empty and with the new `Flags` codes.
