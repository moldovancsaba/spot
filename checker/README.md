# {spot} checker

Checks another system's antisemitism flags. For each post one local model makes one call **without seeing
their flag**; code then compares the two and writes the sheet back with their columns unchanged.
No human step runs inside it. Its output is an assessment for further investigation, not a decision.

This is the rebuild, beside the old pipeline (`src/`, `backend/`, `app/`), which it does not import and
which it replaces. A 24/7 launchd service runs the worker; the app in `macos/` shows what it is doing.

## Use

All commands run from the repository root with `.venv/bin/python -m checker`.

```bash
.venv/bin/python -m checker add path/to/sheet.xlsx --language de
```

```bash
.venv/bin/python -m checker run
```

```bash
.venv/bin/python -m checker status
```

`watch` runs unattended (this is what the 24/7 service does). Other commands:

| Command | What it does |
|---|---|
| `submit FILE --language de` | checks a sheet and puts it in the inbox (the app's "Add sheet") |
| `split FILE --language de --size 500 --skip N --rows with-category` | cuts one group of a large sheet's rows (`with-category`, the default, or `without-category`), in sheet order, into backlog batches; reads every written cell back; refuses rows of that group already queued |
| `pause` / `resume` | pause after the row in progress; the pause is a file, so a reboot does not lift it |
| `pause --language de` / `resume --language de` | only that language's rounds wait; the others go on. Its started round stops after the row in progress and continues where it stopped when resumed. A file (`PAUSED_LANGUAGES.json`), so a reboot does not lift it; `status` and `doctor` show it |
| `snapshot` | everything the app shows, as JSON, without post text |
| `journal [--kind K] [--language hu] [--json]` | the training log, newest first: every version, pause, queue, test round, score, decision and promotion, with who did it. Append-only; the app shows the latest entries |
| `--by claude note --kind decision --summary "..." [--details @file.json]` | adds to the training log (pass marks before a test, a decision, the method). `--by` names who acts, for every command (default `owner`) |
| `reference NAME FILE --language hu` | stores someone's own judgement of posts (JSON list of `item_id, part, category, unsure, also, note`) as a reference set; never changed afterwards |
| `add FILE --language hu --test` / `--candidate` | training: a test round, run before normal work and never delivered; `--candidate` judges with the version under training (the language pack's `candidate`). Also for `round` |
| `score ROUND --reference NAME` | training: agreement of a round with a reference set, per part (practice, held_out); logged |
| `promote hu --reason "..." [--rejudge-done] [--override]` | training: the candidate becomes the live version (requires a passing structured `decide` unless `--override` with reason); unfinished rounds of the old version are retired (results kept) and planned again in the same order; logged. Training itself: `docs/TRAINING.md` |
| `rollback hu --reason "..." [--to VER] [--rejudge-done]` | training: restores a previous version from the pack's append-only `history`, retiring/re-planning unfinished rounds (and optionally re-judging finished split-job groups in file order); logged |
| `release --language CODE --basis "..." [--json]` | owner: appends a release record for the live prompt version, model, digest and options to the language pack, sets `tested: true`, and logs a `release` entry in the training log |
| `noise hu 6 250 [--note "..."]` | training: records measured repeat-run noise for a language (used when building default pass marks); logged |
| `marks --language hu --candidate VER --reference NAME --rules ...` | training: logs structured pass-mark rules before test results (`--baseline ROUND` repeatable) |
| `decide [--marks ID] --candidate-round R [--baseline-round R] [--dry-run]` | training: computes pass/fail per rule against scores, enforces the held-out-seen rule, and logs a structured `decision` |
| `candidate show\|new\|edit\|drop\|draft hu ...` | training: inspect live/candidate/diff/marks/decision/history, branch a versioned candidate without editing `hu.json`, save candidate note edits (live files & open tests protected), drop an idle candidate, or ask the local model (`draft`) for note-line suggestions (never auto-applied) |
| `lessons [--language hu] [--record --reference R --from V1 --to V2]` | training: records and lists lessons learned (note-line diffs paired with practice errors fixed vs regressed) |
| `test hu --reference NAME [--part all\|practice\|held_out]` | training: one-click test — builds a test sheet from stored rows, logs noise-aware pass marks first, queues candidate + fresh live held-out rounds, and auto-scores + runs `decide` when done |
| `package JOB [--rows 1-500\|all] [--kind delivery\|experts-check]` | outputs: builds a verified client package (`.xlsx`, `.evidence.pdf`, `.docx` letter, plus blind 3-tab experts' sheet for `experts-check`) in `box/client/` and registers it in `deliveries`; unreleased languages are refused for `delivery` and marked "held, not released" for `experts-check` |
| `deliveries [--job JOB] [--language LANG] [--backfill] [--json]` | outputs: lists registered client packages with files, SHA-256 fingerprints and sent status; `--backfill` registers existing folders in `box/client/` |
| `sent PACKAGE [--recipient "..."] [--note "..."]` | outputs: marks a client package as sent by the owner (logged) |
| `inspect FILE [--split-size 500] [--json]` | sources: previews columns, with/without category counts, duplicates, language guess, split plan and ETA before intake (zero post text) |
| `ingest FILE --language LANG [--kind ...] [--country ...] [--sender ...] [--purpose ...]` | sources: records provenance in `sources` and queues the file, automatically splitting sheets over 500 rows into 500-row groups as one job |
| `sources [--language LANG] [--kind KIND] [--backfill] [--json]` | sources: lists recorded source files with provenance and linked jobs (`--backfill` registers historical jobs once) |
| `languages [--json]` | languages: every pack's live version, candidate, history, tested/released status, noise, and counts |
| `backup [--keep 14] [--json]` | sovereignty: saves a consistent online backup of `checker.sqlite3` to `runs/checker/backups/` (keeping latest 14) |
| `export-knowledge [--out-dir DIR] [--json]` | sovereignty: exports packs, prompts, notes, reference sets, training log, lessons, deliveries/sources metadata and model register into one dated `.zip` archive with SHA-256 manifest (zero post text) |
| `kind JOB client\|training\|sample --reason "..."` | say what a job is for; training and sample jobs are listed apart from client work in the app; logged |
| `feedback import FILE --job JOB [--name N] [--check]` | training: the experts' returned sheet (tab "1 Your categories", or any sheet with an ID and a category column) becomes a reference set by `client-experts`. Every ID is checked against the job; a copy of the file is kept in `runs/checker/feedback/` with its fingerprint; split into practice and held out (20% per category; posts earlier sets used as practice stay practice). `--check` stores nothing; logged |
| `errors [VERSION] --reference NAME [--part practice\|held_out\|all]` | training: false alarms, misses and wrong categories of a version (default the live one) against a set. `held_out` or `all` opens the held-out part: logged as `looked_at`, and from then on `score` reports it as `held_out_seen`. Text output has IDs and categories only; `--json` (for the app) has the posts |
| `references` | the reference sets, their parts, and whether each held-out part was already looked at |
| `queue [--limit N] [--json]` | the order the worker takes the open rounds in (its own choice, `Store.pick_round`, played forward), the one in work first, with rows left and rough times; a paused language's work is listed apart |
| `needs [--json]` | what only the owner can do now, most urgent first (act, decide, waiting), each with one action: a resume command, a page, a group or a folder. Group needs cover client work only |
| `priority JOB N [--reason]` | a job's priority (logged): higher goes first, 0 is normal (-9 to 99). Inside one priority the languages take turns. Test rounds and a started round still go first |
| `run-next JOB [--reason]` | the job goes before all others, after the round in work (priority above every other job's) |
| `pause --job JOB` / `resume --job JOB` | pause one job (id or exact name): its round stops after the row in progress and goes on where it stopped; other jobs go on (logged) |
| `share de=2 hu=1` / `share --clear` | turns per language: a language with 2 gets two groups for each one of a language with 1; `--clear` is strict turns again (logged) |

| Folder under the box (default `/Users/Shared/Projects/spot_box/check/`) | Meaning |
|---|---|
| `in/de/` | drop new sheets here; they go ahead of the backlog |
| `backlog/de/` | large jobs cut into batches, taken one at a time in name order when `in/` is empty |
| `out/de/` | what is delivered: for each group the client file (`.xlsx`) and its evidence record (`.evidence.pdf`) |
| `held/de/` | groups that failed a check; not to be sent on as they are |
| `details/de/` | for each group: internal report (`.report.xlsx`, 27 columns), `.spot-details.xlsx`, `.checks.json` |
| `superseded/de/` | earlier versions of delivered files; never deleted, not to be sent on |
| `done/de/` | received input files |
| `failed/de/` | files that could not be accepted, each with an `.error.txt` |

State, logs (size-limited, no post text), a copy of every received file and the format files
(`runs/checker/formats/`, the sender's formatting for each group of a cut sheet) live in `runs/checker/`
(git-ignored). `runs/checker/heartbeat.json` shows what the worker is doing.

## What a sheet needs

The first worksheet, a header row, and a post text column. Recognised headers are in `intake.py`:
text, their flag (`Category`, `flag`, `label`, ...), item id, keywords, link, flag reason. Every original
column is copied back unchanged. Keywords, links and their reason are **not** shown to the model.

## What comes back

### The client file (`out/<language>/<name>.xlsx`)

The sender's sheet, strictly extended (`checker/client.py`). The sender's columns, cells, formatting, column
widths and tab stay as they were; for a group cut from a large sheet the formatting comes from the group's
format file, made from the original (`checker/formats.py`; `checker split` makes them, `checker formats FILE
--language de` makes them for a job cut earlier). To the right come the 24 report columns of the established
layout, in their order (a test compares them with the old writer `src/excel_io.py`), then 8 SPOT columns.

**Rules (owner, 2026-12-02):** the AI roles are named The Judge, The Cleaner, The Shortener and The Healer with
the version number from the register `docs/model_versions.json`; exact model names never appear. **No added cell is
empty.** A result from a model that is not in the register is not delivered (check `model_registered`).

| Column | What it holds |
|---|---|
| `Raw Category`, `Assigned Category` | The Judge's category (the same in both); "Not assessed: ..." with the reason otherwise |
| `Consensus Tier`, `Minority Report` | "Not applicable: one judge, no vote", "None: one judge, so no minority view" |
| `Model Votes` | "The Judge: <category>" |
| `Fallback Events` | "None: The Healer was not needed", or that The Healer ran during the round |
| `Judge Score` | share of test cases in which the answer key agreed with this kind of verdict, with the counts, e.g. "0.81 (50 of 62 test cases)"; "very few cases" under 20; "Not available" or "Not applicable" with the reason. Not a probability for the post |
| `Judge Verdict` | Confirm, Dispute, Unsure, No category from the sender, Not assessed |
| `Confidence Score` | the same kind of figure for the chosen category |
| `Soft Signal Score`, `Soft Signal Flags`, `Soft Signal Evidence` | no separate soft-signal step: says so; evidence is in `SPOT Evidence Quote` |
| `Explanation / Reasoning` | The Judge's reason |
| `Flags` | note codes joined with `;`, or "None" |
| `Model Version` | "The Judge v1; The Cleaner v1", plus "The Shortener v1" where the reason was shortened |
| `Prompt Version`, `Taxonomy Version`, `Pipeline Version`, `Run ID` | what judged the row |
| `SSOT Version` | "Not applicable: no separate policy file in this version" |
| `Run Language`, `Review Mode` | e.g. "de (German)"; "None: no sample set aside for extra review" |
| `Review Required` | YES when SPOT reached no conclusion; NO does not mean proven right |
| `Row Hash` | fingerprint of item number and post text, unchanged from the old system |
| `SPOT Verdict`, `SPOT Dispute Type` | see below; non-disputes say why there is no dispute type |
| `SPOT Evidence Quote`, `SPOT Quote Found` | the quote, or a note when it was not found in the post |
| `SPOT Test Support`, `SPOT Test Evidence` | see "Test support" below |
| `SPOT Result ID` | use it to match returned analysis |
| `SPOT Checked At` | when The Judge assessed the post (UTC) |

After writing, the file is opened again and checked (19 checks: the sender's cells and formatting, column order,
no empty cell, no model name, values equal to the saved results, fingerprints, scores recomputed, quotes in their
posts ...). A file that fails is built once more; if it fails again the group goes to `held/`.

### The delivery evidence record (`out/<language>/<name>.evidence.pdf`)

`checker/evidence.py`. What was delivered (fingerprint, which rows of which sheet), what produced it (role
versions and the model behind each), the rounds, the automatic checks, the file check, results, what the test
figures rest on, limits. No post text.

### Internal files (`details/<language>/`)

`.report.xlsx`: the established 27-column layout as before (exact model names, ten empty columns), kept for
reference. `.spot-details.xlsx`: one row per post with SPOT's own columns and a `Summary` tab. `.checks.json`.

| Verdict | Meaning |
|---|---|
| `confirm` | same category as their flag |
| `dispute` | differs: antisemitic or not (either direction), or a different antisemitic category |
| `unsure` | the model said so, its quote is not in the post, or their flag was not recognised |
| `no_flag` | their category is empty: nothing to agree or disagree with; our category is still reported |
| `not_assessed` | empty, too long or failed; no category is claimed |

### Test support: where to look first

In the details file, `SPOT Test Support` says how that kind of answer held up in the language's test: `strong`, `mixed`,
`weak`, `not measured` or `SPOT unsure`. `SPOT Test Evidence` gives the counts. Two figures are looked up
in the language pack (`trust`): one for the kind of decision (agreement, or the dispute type) and one for the
category SPOT chose. The weaker one decides. `strong` needs at least 75% agreement on 20 or more cases;
under 60% is `weak`. A result from an untested model, prompt or setting gets `not measured`.

A row without their category has only the second figure, and its evidence says that every test post had a
category. If SPOT itself was unsure of such a row, or its quote is not in the post, it gets `SPOT unsure`.

For German the figures come from one run on 197 posts against an **AI-labelled** reference, on a set that
leans to hard cases. **They are not the accuracy of any delivered file.** Replace them when returned analysis
arrives.

## Rounds

Results are never changed or deleted. A new round adds results, and the newest one per row is delivered.

```bash
.venv/bin/python -m checker round <batch> --select disputes --fresh
```

Selectors: `all`, `disputes`, `unsure`, `unfinished`, `rows` (with `--rows 5,9`). Without `--fresh`, an
identical post with the same model, prompt and settings **reuses the saved answer**. A second look by the
same model showed no measurable gain in the 2026-11-30 test, so no second round runs by itself.

## How a post is judged

1. The fixed instructions are sent alone (about 0.3 s), so the post does not start from the previous post's
   cache. This reduces, but does not remove, run-to-run differences on borderline posts.
2. One judging call, without their flag.
3. Only if the model's reason is over 600 characters (about 3% of posts), a second short call rewrites it
   for delivery. It is given the category and cannot change it. A result that is too long or stops
   mid-sentence is not delivered.

## Safeguards

- **Errors do not stack up.** Two batches in a row stopped early or blocked, or five program errors in
  a row, pause the worker. It shows a macOS notification and waits for `resume`. An accepted batch restarts
  the count. A **held** batch does not count: its file waits in `held/` for review and the worker goes on with
  the next batch (since 2026-12-10; before, a stop plus one held batch paused {spot} from 4 to 7 December).
- **A pause survives a reboot.** It is the file `runs/checker/PAUSE`. A paused worker unloads the model.
- One sheet is taken at a time, so a pause or a new sheet waits at most one row or one batch.
- While the worker runs it keeps the Mac awake, and it writes `runs/checker/logs/memory.log`: whenever the
  Mac writes to swap, the apps holding most memory (names and sizes only). It is a diagnostic and never
  stops anything.

- A row is saved only as one complete result, in the same transaction that finishes its task.
- Model server down: rows wait; none is marked failed. Five rows failing in a row while the server is up:
  the model is tried on a harmless test post. If that works, the rows are recorded as failed and work goes
  on; if not, the batch pauses and its rows stay pending.
- A result from an untested model, prompt or setting (see `tested_with` in the language pack) is held,
  for example after a model update. Exception: a version the owner released without the full test is listed
  under `released` in the language pack, with the date and the basis of the release; its results are
  delivered, its rows show "not measured" / "no test figures" (the tested version's figures are never
  borrowed), and the evidence record quotes the release basis. German p7 (`p7-e1b05efc8b6f`) was released
  this way on 2026-12-03, and p8 (`p8-9d82fdda60fd`) on 2026-12-10.
- One worker at a time. The memory guard pauses and unloads the model when free memory runs low.
- Languages take turns: a started round is finished first; then the language that has waited longest since
  one of its rounds last started goes next, with its oldest planned round (since 2026-12-10).
- A model, prompt or settings change blocks half-done rounds, so every result is traceable.
- Batch checks (limits in `gates.json`): every row answered; quotes found in the post; no stock reason;
  not too many `unsure`; no `Latent` flood; categories close to the last accepted batch **of the same kind
  and the same instruction version** (sheets with their category and sheets without one hold different mixes,
  so each is compared with its own kind; a new instruction version is meant to change categories, so it is
  compared only with batches judged by itself; the first of a kind or version has nothing to compare with, and
  the check is skipped); language tested;
  model and prompt are the tested ones; flag column present; original columns identical in the written
  file. Any failure sends the file to `held/`.
- "No stock reason" counts distinct posts: copies of one message that differ only in their links, spacing or
  capital letters are one post (`checks.same_post`), so a campaign posted many times may share one reason.
- The client file's check for leaked instructions flags a cell only when it repeats 25 or more words in a row
  from The Judge's instructions, or holds a file path. A reason may use a rule's own words.
- The client file's check for model names looks for real model names only: a model family with its version or
  size tag (`qwen3.8:27b`), a size tag after a name, the model servers, or a digest. Ordinary words and numbers
  in an explanation ("Gemma", "granite", "§ 261b", "35B") do not count (since 2026-12-10).
- The early checks while a round runs start after 50 rows and need at least 8 cases (since 2026-12-10; before:
  20 rows and 3 cases, and five copies of one campaign post stopped a group). The end-of-round limits are
  unchanged.

For a row without their category the verdict is `no_flag` even when SPOT is unsure, so the `unsure` limit
looks at the answer itself (the model said unsure, or its quote is not in the post).

### Stopping early

The same limits are watched **while a round runs** (every 5 rows once 20 are done; settings in
`gates.json`): quotes not backed by the post, rambling reasons, `unsure`, failed rows, rows needing a retry,
a category flood and stock reasons. At least 3 cases are needed. A breach stops the round
(`stopped_early`), keeps what was saved, and writes `held/<language>/STOPPED_EARLY__<round>.json`. It is not
resumed by itself: fix the cause, then plan a new round (`--select unfinished`).

### Quotes

A quote must come from the post. Besides an exact copy, two cases count, and both are marked in
`SPOT Notes`: real passages of two or more words joined in their original order, and a quote that differs only
in punctuation or slight spelling, which is then **replaced by the post's own words**. Changed, added or
removed words, numbers and negations do not count.

Text copied from LinkedIn has a screen-reader label on its own line before each hashtag (`hashtag`, line
break, `#Name`), and the model leaves it out when quoting. If a quote is not backed by the post as stored, it
is checked once more with only these labels removed, under the same rules, and marked
`QUOTE_IGNORES_COPIED_HASHTAG_LABEL`; the delivered quote then does not contain the labels. A "hashtag" in
the author's own wording still counts. The model is always shown the post exactly as stored.

The checks catch broken behaviour. They cannot tell whether a judgement is right.

## Adding a language

The Judge's instructions for a language are put together from three layers (plan:
`docs/LANGUAGES_PLAN_2026-12-10.md`):

- **Shared core** `prompts/base.txt`: rules for every language. `CORE` in `prompt.py` names its version (`p8`).
  When it changes, the old text is kept as `prompts/core/<name>.txt`.
- **Language notes** `languages/<code>.language.txt` and **country notes** `cultures/<locale>.txt`: what that
  language's words and that country's history mean, and when they are antisemitic and when not. Never word
  lists; each file at most about 300 words.
- The pack `languages/<code>.json` pins the core it was checked with (`"core"`), lists its notes files
  (`"notes"`) and names their version (`"notes_label"`, e.g. `hu1`). The version label shows the layers:
  `p8-hu1-<check sum>`. German has no notes and keeps `p8-9d82fdda60fd`.

Steps:

1. Add the pack with `"tested": false`, its notes files, and a line in `docs/LANGUAGES.md`.
2. Run a sample (`add`): languages take turns on the model, so it does not wait behind another language's
   job. Its output is held, because the language is untested.
3. Check it against a reference with pass marks set beforehand, then the owner releases it (`released`) or it
   is marked tested with the evidence.

Only German is marked tested, and only against an AI-labelled reference
(`runs/checker-validation/FINAL_CHECK_RESULTS.md`). The current version passed seven of eight pre-set marks
and missed exact category by one post (70.6% against 71.0%); the owner released it on 2026-12-01 despite
that miss. Any change to `prompts/` voids that measurement; a test fails if the German prompt differs from
the released one.

## Not built yet

- Importing returned analysis, holding part of it back, training and release gating. The format of what
  comes back is not known yet. `SPOT Result ID` is already stable, so returns can be matched later.
- Using reply context, keywords or links in the judgement.

## 24/7

`ops/com.spot.checker.plist.template` is the launchd service. It starts at login and is restarted if it
ends. The model needs about 21 GB of the 32 GB, so the old pipeline's model services must stay off:

```bash
launchctl disable gui/$(id -u)/com.jev.decision-service
```

```bash
launchctl disable gui/$(id -u)/com.spot.primary-service
```

Install or reinstall the service. It runs under the name `spot-checker`, which is what macOS shows in its
background-activity notices. Run this again after rebuilding `.venv`, which removes that copy:

```bash
bash checker/ops/install-service.sh
```

Stop it for good with `launchctl bootout gui/$(id -u)/com.spot.checker`. For a normal stop use `pause`.
It runs only while the user is logged in. `runs/_archive/REBUILD_PAUSE_2026-11-30.md` records the old
pipeline's state; **do not restore its nightly reboot job as it is.**

## The app

The app is [`../app/macos/`](../app/macos/README.md): the original `{spot}` app refactored onto this package.
It reads `snapshot` every 5 s (whole jobs, batches, queue, memory, log tail; no post text) and uses these
read-only commands, which print JSON:

| Command | Returns |
|---|---|
| `rows <job> [--view disputes] [--their ..] [--support ..] [--search=..] [--offset N]` | a page of checked rows, with a short piece of each post |
| `row <batch> <sheet-row>` | one row: post, their flag, every round's answer and failures |
| `report <job>` | totals, their flags against SPOT, test figures, result files |
| `batch <batch>` | rounds with every automatic check, and the files |
| `doctor` | health checks |

A **job** is a whole sheet. `split` registers its batches in `runs/checker/jobs.json`, matched by file
content, so the app shows the whole sheet from the first batch to the last waiting one.

## Tests

```bash
.venv/bin/python -m unittest discover -s checker/tests -t .
```
