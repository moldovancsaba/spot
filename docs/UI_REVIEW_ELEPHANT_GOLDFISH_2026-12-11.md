# {spot} UI review — the Elephant-Goldfish model (2026-12-11)

Review of the {spot} app (native macOS app 0.6.1) and the core behind it, for usability and benefit: how to
choose what runs, in what order, how to add a source, how to get outputs, and what to train back. It ends with
an implementation plan. Owner's aim: {spot} must be sovereign, so the plan starts in the core and the app follows.

What was looked at, on 2026-12-11 between 10:00 and 10:30:
- all six pages of the running app;
- the app's source (`app/macos/`, about 3,000 lines) and the core's 21 commands (`checker/`);
- the live database and the training log (73 entries);
- the past two days of training and client work, which ran mostly in the terminal.

Nothing was changed while looking.

## 1. The model

Two tests are applied to every journey.

- **Goldfish test: the person remembers nothing.** Someone opens a screen cold. Within about ten seconds, the
  screen alone must answer five questions:
  - What is running now?
  - Is anything wrong?
  - What happens next?
  - Is there something I must do?
  - Where are my files?

  Recognition, not recall: the screen shows it, the person does not have to remember it ([NN/g on short-term
  memory](https://www.nngroup.com/articles/short-term-memory-and-web-usability/); [working memory and external
  memory](https://www.nngroup.com/articles/working-memory-external-memory/)).
- **Elephant test: {spot} remembers everything that matters, and uses it.** {spot} should keep and show:
  - who did what, when, with which version, and why;
  - what was delivered to whom;
  - which reference sets were already looked at;
  - what helped and what did not.

  It never forgets a past delivery, never repeats a known mistake, and carries feedback into the next version.
  Memory that sits only in a person's head, in an assistant's notes or in a terminal history fails this test.

The **benefit view** weighs each journey's value against its cost today: clicks, terminal commands, or work by
hand.

Marks used below:

| Mark | Meaning |
|---|---|
| ✅ | works in the app and is right |
| ⚠ | in the app but wrong, unclear or misleading |
| ⌨ | terminal only |
| ✋ | done by hand outside {spot} (scripts in `runs/dev/`, or the assistant) |
| ❌ | missing |

## 2. Summary

| Journey | Goldfish | Elephant | Where it happens today | Biggest gap |
|---|---|---|---|---|
| J1 Choose what runs | ⚠ | ⚠ | app (global pause, round over a batch); terminal for the rest | the app names the wrong batch as "in work" |
| J2 Order | ❌ | ⚠ | rules inside the worker; nobody can see or change them | no queue view, no priority |
| J3 Add a source | ⚠ | ⚠ | app (one sheet, one language); terminal for large sheets | no preview, no record of who sent what and why |
| J4 Get outputs | ⚠ | ❌ | app for batch files; client packages built by hand | past deliveries are forgotten; packages are not in {spot} |
| J5 Train back | ❌ | ⚠ | terminal and the assistant only | no way to bring the experts' answers in, nor to test, decide, promote or roll back from the app |
| J6 Sovereignty | — | ⚠ | — | all 550 reference judgements and 50 of 73 training-log entries are by the assistant |

**The ten bottlenecks, worst first:**
1. **Train-back runs only through the terminal and the assistant (J5).** The experts' categories for the
   first 500 Hungarian posts are on their way. {spot} cannot read them in, score against them, or show the
   errors. The whole learning loop depends on someone who knows about 15 commands.
2. **The training judgement is not sovereign (J6).** Every reference post so far was judged by the AI
   assistant. Promotion decisions rest on it.
3. **The app says the wrong thing about the work in progress (J1).**
   - The Run State card and Control say "Batch in work: de_flagged_batch001…, 332/500". That German batch is
     paused; Hungarian is the one being judged. Cause: `snapshot.py` takes the oldest unfinished round, not
     the worker's round.
   - "Open batch rows 68,557 — left in the batch in work" counts every open round of every job.
4. **Past deliveries are forgotten (J4).** The German job shows "0 delivered", yet 123 of its groups were
   completed and two client packages were built from them (12-01, 12-03). A new round on a group hides the
   older delivered one. {spot} does not record whether or when those packages were sent.
5. **Order is invisible and fixed (J2).** Test rounds go first, a started round finishes first, languages
   take turns, oldest first. Nobody can see this order in the app or change it (for example "client file
   first", or "Hungarian before German").
6. **Client packages live outside {spot} (J4).** The 500-row pilot (renamed file, evidence, experts' sheet,
   letter) was built by scripts in `runs/dev/`. {spot} has no record of what was sent, when, from which
   version.
7. **Noise drowns the signal (J1, J3, J4).** All of these look like problems but are expected:
   - five training files sit among the client's jobs marked "ATTENTION";
   - every Hungarian group shows the same held reason in raw check codes, with the model's name;
   - expected holds are logged as `ERROR`;
   - the nightly 01:00 restart leaves two brown "model unreachable" alarms.
8. **The defaults point the wrong way.**
   - Intake offers German, which is paused.
   - Operations opens on the last group, not the one in work.
   - "Another round over" offers "disputed rows" for a job with no categories, where there are no disputes.
9. **Screens that look empty or contradict themselves.**
   - Review shows "No rows to show" until Refresh is pressed, with half the page empty.
   - Reports stays on "Reading the report" until Refresh is pressed.
   - Reports shows "Version ." with no version, and "Unsure 0" beside "SPOT unsure 538".
10. **What {spot} learned is kept outside {spot} (J5).** Which kinds of note lines help, the noise level
    (6 of 250 posts change between two runs), and the rule "a held-out set is used for one decision only"
    sit in the assistant's notes and in the changelog. The code does not enforce or show them.

## 3. Findings by journey

### J1 — Choose what runs

**Today**
- ✅ Pause and resume of everything, with the reason shown.
- ✅ Start and restart the service. The health check works.
- ✅ "Another round over" a group: all, disputed, unfinished or unsure rows, asking the model again or not.
- ⌨ These are terminal only:
  - pause or resume one language (German has been paused this way since 12-10);
  - test rounds and candidate rounds;
  - rounds over chosen rows.

**Goldfish**
- ⚠ "In work" names the paused German group, on the Dashboard and in Control (bottleneck 3). A cold reader
  thinks German is running.
- ⚠ The top badge says "PROCESSING · Hungarian… 46%". The 46% mixes rows judged by the old version (hu2) and
  by the live one (hu6), so it does not say how far the live version has got.
- ⚠ "Disputed 0 / Unsure 0" cards are always 0 for jobs without the sender's categories. They count only rows
  with a category. The 538 unsure answers of the Hungarian job never show.
- ❌ No per-language line showing live version, running or paused, tested, released.

**Elephant**
- ⚠ After a promotion, the app cannot show which rows each version judged, nor how many are left for the live
  version.

**Missing**
- ❌ Per-language pause and resume in the app.
- ❌ Starting a test of a candidate.
- ❌ A "Now / Next / Needs you" view.

### J2 — Order

**Today**
- The worker decides the order by rules in `store.next_round`:
  - test rounds go first;
  - a started round finishes first;
  - languages take turns;
  - otherwise the oldest planned round goes next;
  - `submit` puts a sheet ahead of the backlog;
  - `promote --rejudge-done` puts the job in file order.
- None of this is visible in the app. "Segment queue 14" shows a count, not an order.

**Goldfish**
- ❌ "What runs after this, and when will my file be done?" has no answer. The ETA covers one job.

**Elephant**
- ⚠ Order changes are not logged as decisions. The `queue` entries say what was planned, not why it went
  ahead.

**Missing**
- ❌ A queue list across all jobs, in the worker's real order, with an ETA for each.
- ❌ Job priority: run next, move up or down, hold one job.
- ❌ A per-language share when two languages run (for example 2:1).

### J3 — Add a source

**Today**
- ✅ "Add Sheet…" (one `.xlsx`, choose the language) and the watched inbox folders.
- ⌨ These are terminal only:
  - `split`, which cuts a 62,024-row or 12,739-row sheet into groups of 500 as one job;
  - `formats`;
  - the ID column alias ("Primary Key").

**Goldfish**
- ⚠ The language picker starts on German, which is paused.
- ⚠ "Their flag column is what gets checked." A sheet without one, like the Hungarian file, is accepted, and
  then every group is held with "the sheet has no recognised flag column". The person learns this after
  hours, not at intake.
- ⚠ Training files (`hu_train*_*.xlsx`, `hu_sample_150`) appear as client jobs marked "ATTENTION".

**Elephant**
- ⚠ {spot} keeps the file's fingerprint and columns, but not who sent it, for which client, for what purpose,
  or which country it comes from. The letter to the client still asks about country.

**Missing**
- ❌ A preview before accepting a file. It should show:
  - the columns found (ID, text, flag or category);
  - rows with and without a category, and duplicates;
  - a guess of the language;
  - how long it will take at today's speed.
- ❌ The kind of source: client job, expert reference, training test, sample.
- ❌ A sources list: who sent what, when, and what became of it.
- ❌ A languages page: what each language pack is, its versions, tested or released.

### J4 — Get outputs

**Today**
- ✅ Each finished group writes a result file and an evidence record. "Show Result File" and the Results and
  Held folders work.
- ✅ The Reports page gives the whole job's totals.
- The client never gets these files directly. What is made for the client is built outside the groups:
  - German first-500 and next-500 (12-01, 12-03): file renamed, letter;
  - the Hungarian pilot (sent by the owner on 12-11): file, evidence, experts' sheet, letter.

  All three were built by hand scripts and renamed by hand.

**Goldfish**
- ⚠ The German job shows "0 delivered". The Hungarian job shows "0 delivered · 11 held or stopped" in orange.
  Both are true by the rules and both mislead: Hungarian is held because nobody has released the language
  yet, which is expected.
- ⚠ Held reasons appear as codes with the model's name, repeated under every group.
- ⚠ Reports needs a manual refresh, shows "Version .", and gives two different unsure counts.

**Elephant**
- ❌ No register of deliveries: what was sent, when, to whom, from which version, with which files and
  fingerprints. Only the training log's `client_package` notes, typed by hand.
- ❌ After a new round on a group, the app forgets the earlier delivered result (bottleneck 4).

**Missing**
- ❌ "Build package" from a job and a row range:
  - a delivery, or a file for the experts' check;
  - the client's file names;
  - the evidence;
  - the experts' sheet;
  - a letter from a template with the figures filled in.
- ❌ "Mark as sent".
- ❌ A filter by version in Reports and Review.

### J5 — Train back

**Today:** everything happens in the terminal or by hand.

| Step | Where | Who |
|---|---|---|
| judge practice and held-out posts | ✋ JSON files in `runs/dev/` | the assistant |
| store a reference set | ⌨ `reference` | the assistant |
| write a candidate (notes and pack entry) | ✋ text files and `hu.json` edited by hand | the assistant |
| set pass marks before results | ⌨ `note --kind pass_marks`, free text | the assistant |
| queue test rounds | ⌨ `add --candidate`, `round --test --fresh` | the assistant |
| score | ⌨ `score` | the assistant |
| decide by the marks | ✋ arithmetic by hand, then `note --kind decision` | the assistant |
| promote, re-judge finished groups | ⌨ `promote --rejudge-done` | the assistant, on the owner's rule |
| roll back | ❌ (the old version is kept in the pack's history, with no command) | — |
| read the experts' answers | ❌ | — |
| read what happened | ✅ Training log panel, latest 30, unfiltered; ⌨ `journal` | anyone |

**Goldfish**
- ❌ The app cannot answer these:
  - Which version is live?
  - Is a candidate being tested?
  - Did it pass?
  - What does it still get wrong?

  The Training log panel holds long paragraphs, newest first, with no filter.

**Elephant**
- ⚠ The training log is good memory: append-only, everyone named, versions fingerprinted.
- ⚠ Two rules are kept only by discipline:
  - "A held-out set is used for one decision only, and becomes practice once its errors were seen." Nothing
    in the code records that a set was looked at, so nothing stops it being used again.
  - Pass marks are free text, so {spot} cannot check them itself.
- ⚠ What was learned is outside {spot}, in the changelog and the assistant's notes:
  - meaning lines (an insult name, a word's meaning) change the model;
  - general stance lines barely do;
  - removing a working line loses its fixes;
  - noise is 6 posts in 250.

  The next candidate starts from memory, not from {spot}.
- ❌ The experts' sheet sent today comes back in a known shape (tab 1: ID, YOUR CATEGORY, IHRA example, note).
  No command reads it.

**Benefit:** this is where the value is. Each Hungarian training cycle took about three hours: one hour to
judge 100 posts, one and a half hours of model time, and the rest in commands. The model time is fixed; the
rest should become a few clicks for the owner. Expert feedback is the only judgement that can make {spot}
trustworthy for a new language.

### J6 — Sovereignty and the core

**Already sovereign**
- The model runs on this Mac only. The address must be loopback.
- Client text stays local. Logs hold no post text.
- {spot}'s own checks hold bad groups. The evidence records and the append-only results and training log are
  its own.
- Client files name roles, not models. Language notes are plain local text.

**Not yet sovereign**
- **Judgement for training.**
  - The 4 reference sets, 550 posts in all, were judged by the AI assistant.
  - 50 of 73 training-log entries are by the assistant.
  - Promotion decisions rest on these.

  Sovereign means: the judgement comes from people the owner trusts (the client's experts, the owner), and
  {spot} itself runs the loop.
- **Authorship of the notes.** Candidate notes were written by the assistant. {spot} could draft them itself
  from its error list, with its own local model, for the owner to approve.
- **Knowledge of its own process.** The rules of the loop (held-out once, noise, how marks are set) should be
  in code and data, not in documents.
- **Leftovers that confuse a goldfish.**
  - `FOUNDATION.md` and `MONITORING_UI.md` at the top of the project describe the retired pipeline.
  - `docs/` holds about 65 files, many retired.
  - A retired launch agent (`com.spot.primary-service`, the old Apertus model) is still installed, though not
    loaded.
- **The app itself.**
  - It runs from the folder written into it at build time.
  - Its screens have no automated tests: they were checked by hand on 12-01.

**Design rule kept:** {spot} stays humanless in the delivery path. No person signs off a row, and the
automatic checks hold bad groups. People's judgement enters only one way: as a reference set, through the
training loop, with pass marks set first.

## 4. Implementation plan

**How every step is done**
- Core first. Every new app button is a `checker` command first. The terminal, the app and later automation
  then share one path, each action is logged with `--by`, and tests cover it.
- Refactor, never replace. Changes are tried in the staging copy, then installed in live between rows, with a
  backup in `runs/_archive/`.
- The client's file layout and the report layout do not change. The package builder reproduces today's files
  exactly.
- The live system is never left paused. The worker picks up core changes at the 01:00 restart, or at a
  restart the owner agrees to.
- Each step ends with tests, a changelog and handover entry, and a training-log `install` note.

Sizes are rough working days: S = under 1, M = 1–2, L = 3–5.

### Phase 0 — Make the screens tell the truth (S–M, first)

**Done 2026-12-11** (core and app 0.6.2; see CHANGELOG). All seven steps installed and checked on screen.

| Step | Core | App | Done when |
|---|---|---|---|
| 0.1 | `snapshot`: the round in work comes from the worker (heartbeat), else the round `next_round` would pick; "open rows" is split into "this round" and "all jobs" | Run State, Control and the badge show the right group | with German paused and Hungarian running, every screen names the Hungarian group |
| 0.2 | job progress per version: rows judged by the live version, rows left for it | badge and job card: "hu6: N of 12,739 rows · M rows still have an older version's answer" | after a promotion, progress starts from the live version |
| 0.3 | unsure counted for jobs without the sender's category; report carries the version | Reports: one unsure figure, version shown | no "Version ."; Reports and Dashboard agree |
| 0.4 | delivered = the job's groups with any delivered round, not only the newest | "delivered" stays true after a new round | German shows 123 completed groups, with its deliveries |
| 0.5 | held reasons in plain words, once per job; expected holds logged as INFO; the nightly restart's model gap marked as expected | reasons shown once, no model names; the 01:00 alarms clear themselves | no orange code text under each Hungarian group |
| 0.6 | jobs carry a kind (client, training test, sample) | Jobs shows client work; training files sit under a "Training" filter | the five `hu_train*`/sample files leave the client list |
| 0.7 | — | Review and Reports load on opening and on job change; Review layout fixed; Intake language starts on the last used running language; Operations opens on the group in work; round choices fit the job (no "disputed" without the sender's categories) | a goldfish sees rows and a report without pressing Refresh |

### Phase 1 — The goldfish home: Now / Next / Needs you (M)

**Done 2026-12-11** (core and app 0.6.4; see CHANGELOG). The two deferred 1.2 items were completed later: "send a package" landed in Phase 4 (`v0.6.7`), and `checker --by owner release --language CODE --basis "..."` landed on 2026-12-14 (`v0.6.10`) by owner decision.

| Step | Core | App | Done when |
|---|---|---|---|
| 1.1 | `queue`: the worker's real order as data, from the same function the worker uses, with an ETA per round | — | a test shows `queue` and the worker agree on the next three rounds |
| 1.2 | `needs`: what only the owner can do, each with the command that does it. Examples: release a language, send a package, expert feedback waiting, a group stopped early, a candidate waiting for a decision | — | each item has one action |
| 1.3 | — | the Dashboard top becomes three panels: **Now** (job, language, live version, group, rows, ETA), **Next** (the next 5 rounds across jobs), **Needs you** (from 1.2); metric cards stay below | the five goldfish questions are answered above the fold |
| 1.4 | — | a line per language: live version, running or paused, tested, released, with Pause/Resume for that language (`pause --language`) | German can be paused or resumed from the app |

### Phase 2 — Order the owner controls (M)

**Done 2026-12-11** (core journal 84, app 0.6.5 journal 85; see CHANGELOG). Changed from the plan: `pause --job` / `resume --job` instead of `hold JOB`, because "held" already means a group kept back; Up / Down change the priority by one. The worker started before the install follows the order from its 01:00 restart.

| Step | Core | App | Done when |
|---|---|---|---|
| 2.1 | job priority (`priority JOB N`, `hold JOB`, `run-next JOB`); `next_round` honours it inside the fixed rules (test rounds first, a started round finishes first); every change logged | — | tests: a higher-priority job goes next; a started round still finishes; a held job waits |
| 2.2 | optional share per language (for example de:hu = 2:1) instead of strict turns | — | a test with two languages follows the share |
| 2.3 | — | Queue page: the list from 1.1 with Run next / Up / Down / Hold, and the ETA updating | the owner can put a client file first without the terminal |

### Phase 3 — Sources (M–L)

**Done 2026-12-14** (core `checker/sources.py` + `sources` table and app 0.6.8; see CHANGELOG). Verified `inspect` on the Hungarian 2025 file (zero post text, high-confidence Hungarian guess, 26 groups) and `languages` showing `hu2 -> hu6 -> hu8 -> hu10`; 207 checker tests pass.

| Step | Core | App | Done when |
|---|---|---|---|
| 3.1 | `inspect FILE`: columns found (ID, text, flag/category), rows with and without category, duplicates, language guess, time estimate; no post text in the output | — | the Hungarian file is reported as "no category column: {spot} gives its own category, nothing to agree or dispute" before intake |
| 3.2 | sources table: sender label, received, file fingerprint, kind (client job / expert reference / training test / sample), language, country, purpose note; `add`/`submit`/`split` write it | — | every job links to its source |
| 3.3 | — | "Add source" sheet: choose file → preview (3.1) → kind, language, country, purpose → confirm. Large sheets are split by themselves into groups of 500 | the 62,024-row German sheet can be added from the app as one job |
| 3.4 | `languages`: each pack's live version, candidate, history, tested, released | Languages page | the owner sees hu2 → hu6 with dates and reasons |

### Phase 4 — Outputs and deliveries (L)

**Done 2026-12-14** (core `checker/packages.py` + `deliveries` table + `appdata.py` filters and app 0.6.7; see CHANGELOG). All 5 existing `box/client/` packages backfilled; 203 checker tests pass.

| Step | Core | App | Done when |
|---|---|---|---|
| 4.1 | `package JOB --rows 1-500 --kind delivery\|experts-check`: merged file with the client's file names, evidence, experts' sheet (for experts-check), letter from a template with figures filled in. Generalises the `runs/dev/hu-pilot-500-20261210/` builders; same checks as today (original rows unchanged, no empty added cells, fingerprint = evidence, no model names) | — | it rebuilds today's Hungarian package byte-for-byte equal in the data file and evidence |
| 4.2 | deliveries table: package, files, fingerprints, version, rows, built, sent (the owner marks it), recipient label; `sent PACKAGE` | Outputs page: per job, delivered / held / packages; "Build package", "Mark as sent", "Open folder" | the packages built so far are registered (backfilled, marked as such; the owner confirms which were sent) |
| 4.3 | held language: an "experts-check" package is allowed and says "held, not released" | — | a pilot for a new language needs no scripts |
| 4.4 | — | Reports and Review: filter by version and by {spot}'s category; Review shows the version on each row | a goldfish can list "hu6's Classical Antisemitism answers" |

### Phase 5 — Train back, owned by {spot} (L, start with 5.1–5.2 before the experts' answers arrive)

**5.1 and 5.2 done 2026-12-11** (core and app 0.6.3; see CHANGELOG). Change from the plan: an imported set is not all held out; 20% of each category is, so its practice errors can be trained on without spending the held-out part.
**5.3–5.6 done 2026-12-14** (core `checker/loop.py` + `training.py` and app 0.6.6; see CHANGELOG). `decide --dry-run` recomputed `hu6` matching journal 69 exactly; `rollback` and auto-decide verified in unit tests.
**5.7–5.8 done 2026-12-14** (core `checker/lessons.py` + filterable `Store.journal` and app 0.6.9; see CHANGELOG). Phase 5 is complete; 210 checker tests pass.

| Step | Core | App | Done when |
|---|---|---|---|
| 5.1 | `feedback import FILE`: reads the returned experts' sheet (tab 1: ID, YOUR CATEGORY, IHRA example, note; or ID + category from their own files); checks IDs against the job; stores it as a reference set by `client-experts`, held out, never changed; logs it | "Import expert answers" on the Training page | the sheet sent on 12-11 imports without editing |
| 5.2 | `errors VERSION --reference NAME`: false alarms, misses and wrong categories, with {spot}'s reason and the reference note; opening a held-out set's errors marks it **looked at**, and a looked-at set cannot be the held-out part of a decision again | error browser: post, {spot}'s answer, the reference answer, side by side | the held-out-once rule is enforced by code |
| 5.3 | pass marks as data (`marks --candidate --baseline ROUNDS --rules …`), logged before any result; `decide` computes pass/fail per mark from the scores; the noise level per language is stored and used | Training page: marks, results, pass/fail per mark | the hu6 decision can be recomputed by `decide` and matches journal 69 |
| 5.4 | `candidate new LANG --from VERSION` makes the files; the pack holds them; edits are versioned | editor for the candidate's note lines, with a diff to the live version | no hand edits of `hu.json` |
| 5.5 | `test CANDIDATE --reference NAME`: queues the candidate on practice + held out, and the live version fresh on the held-out rows; scores and `decide` run by themselves when the rounds finish | "Test candidate" button; the result appears in Needs you | one click from candidate to decision |
| 5.6 | `promote` needs a passing `decide` (or the owner's override, with reason); `rollback LANG` makes the previous version live again, with re-judging | Promote / Roll back buttons, owner only | rollback tested in staging |
| 5.7 | lessons as data: each training cycle records which note lines changed which errors (from 5.2 before and after); `candidate draft` asks {spot}'s own local model for line proposals from the error list and the lessons, for the owner to approve, never promoted by itself | "Suggest lines" in the editor, marked as suggestions | a draft is made with no outside service |
| 5.8 | — | Training log page: filters (kind, language, version, by), short summaries, details on demand | the log reads like a history, not a wall |

### Phase 6 — Sovereignty and housekeeping (M)

**Done 2026-12-14** (core `checker/sovereignty.py` + provenance policy + extended `doctor` + `START_HERE.md` + `checker/tests/test_contracts.py` and app 0.6.10; see CHANGELOG). Every milestone of this plan (Phases 0–6) is now implemented and installed live.

| Step | Core | App | Done when |
|---|---|---|---|
| 6.1 | reference provenance: each set carries who judged it (client experts / owner / assistant); policy: promotion decisions need a held-out part judged by people, or the owner's explicit override | the Training page shows who judged each set | an assistant-only held-out set cannot promote without override |
| 6.2 | `export-knowledge`: language packs, reference sets, training log, lessons and model register in one dated archive with fingerprints; nightly backup of the database | — | a restore in staging gives the same versions and scores |
| 6.3 | `doctor` adds: no remote model address, no retired service installed, backup age | health check shows them | the retired `com.spot.primary-service` is reported (removed only with the owner's yes) |
| 6.4 | docs: one "Start here" page; the retired top-level files (`FOUNDATION.md`, `MONITORING_UI.md`) move under `docs/retired-0.5.2/` with a pointer | — | the top of the project shows only current documents |
| 6.5 | app: read the project folder from a settings file, not only from the build; contract tests: each screen's JSON from the core has a test fixture | — | moving the checkout does not need a rebuild; screens' data is tested |

### Order and milestones

1. **Phase 0** (truth) and **5.1–5.2** (expert answers in, errors out). Do these first, because the experts'
   categories may arrive any day, and a goldfish must be able to trust the screens.
2. **Phase 1** (Now / Next / Needs you) and **Phase 2** (order).
3. **5.3–5.6** (the loop as buttons), then **Phase 4** (packages and deliveries).
4. **Phase 3** (sources), then **5.7–5.8** and **Phase 6**.

Each milestone is installed live on its own and reported before the next starts.

## 5. Decisions for the owner (resolved 2026-12-14)

1. **Promotion:** **Decided (2026-12-14): owner-only Promote.** `{spot}` auto-scores and auto-decides test rounds, but never promotes automatically; only the owner runs `promote` (or clicks Promote).
2. **Assistant-judged references:** **Decided (2026-12-14): practice-only once expert sets arrive.** Enforced in `checker/loop.py::start_test` (blocks `part="held_out"` and strips held-out rows from `part="all"` on assistant sets once any people-judged reference exists for that language) and in `checker/training.py::promote` (blocks promotion without explicit `--override --reason`).
3. **Training files in the jobs list:** **Decided & shipped (Phase 0.6):** hidden under the "Training" filter.
4. **German:** **Decided (2026-12-14): keep German paused until Hungarian `hu10` finishes (~16.9 h).** All 125 open German rounds are now aligned to `p8-9d82fdda60fd` @ `num_ctx=12288` (journal `171`) and ready to resume cleanly when Hungarian completes.
5. **Releasing a language (from Phase 1.2):** **Decided (2026-12-14): add explicit `checker release --language CODE --basis "..."` command.** Implemented in `checker/training.py` and `checker/__main__.py` (`v0.6.10`).
