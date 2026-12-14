# {spot} — Smart Platform for Observing Threats

{spot} checks **another system's antisemitism flags**. It receives flagged posts in `.xlsx` sheets, judges
each post with one model on this Mac **without seeing the flag**, compares the two, and returns the sheet
in SPOT's established report layout, with a separate details file for the verdict, a quote from the post and
how far that kind of answer held up in testing. It is not the final gate: other systems and people
investigate its output. No human step judges a row (see the status below and the open items in
[`docs/DECISIONS_2026-12-01.md`](docs/DECISIONS_2026-12-01.md) for what still waits for a person).

**Current system since 2026-12-01** (not yet committed or given a version number; `VERSION` says 0.5.2).
Model `qwen3.8:27b`, tested German version `p4-788a9ce0de66`, taxonomy of seven APL categories. The previous
three-lane pipeline is retired; see [`docs/retired-0.5.2/`](docs/retired-0.5.2/README.md).

## Status, honestly

| | |
|---|---|
| 24/7 | on, since 2026-12-01 |
| Nightly restart | 01:00 local time, installed 2026-12-01; **observed working on 2026-12-02**: the job restarted the Mac and SPOT was judging again after 57 s |
| German full sheet | all 62,024 rows, in 125 batches: first the 32,581 with the other system's category (17,283 of them "Not antisemitic"), then the 29,443 where it is empty, for which SPOT gives its own category |
| Speed | about 8 s per row on average; roughly one row in ten or more takes over 10 s |
| Memory | **the no-swap requirement is not met**; cause not established. Overnight 2026-12-02: 571 GB written to swap in 10.8 h, the memory guard paused the worker 47 times |
| Quality | tested against an **AI-labelled** reference only; one pre-set mark missed by one post, released by the owner |
| Languages | German only |

Numbers, limits and what is untested: [`docs/EVIDENCE_2026-12-01.md`](docs/EVIDENCE_2026-12-01.md).

## Use

Open the app (`/Applications/spot.app`):

| Page | What it is for |
|---|---|
| Dashboard | the whole job and the batch in work: cards with trends, segment map, jobs, queue, health, log |
| Control | pause, resume, restart, health check, folders and logs |
| Intake | add a sheet; folders; every batch waiting or received |
| Review | every checked row, filtered; the post with SPOT's quote marked, reason, test support, rounds. Read only |
| Operations | a batch's 13 automatic checks, rounds, files; plan another round |
| Reports | their flags against SPOT, dispute types, categories, test figures, result files |
| Settings | appearance; where things are |

Closing the app does not stop the 24/7 checking. Terminal equivalents:
[`docs/CHECKER_RUNBOOK.md`](docs/CHECKER_RUNBOOK.md).

## What comes back

For every finished group of 500 rows the worker writes into `/Users/Shared/Projects/spot_box/check/out/<language>/`
(or `held/` when a check fails):

- **the client file**: the sender's sheet, with the sender's own formatting and tab, strictly extended to the
  right with the 24 established report columns and 8 SPOT columns (verdict on their flag, dispute type, evidence
  quote, test support, result ID, judging time). The AI roles are named The Judge, The Cleaner, The Shortener
  and The Healer with a version number; exact models are only in [`docs/MODEL_VERSIONS.md`](docs/MODEL_VERSIONS.md).
  **No added cell is empty**: where a value does not exist, the cell says why.
- **the delivery evidence record** (`.evidence.pdf`): fingerprint of the file, the model behind each role, the
  rounds, every automatic check, the check of the written file, results and limits. No post text.

`details/<language>/` keeps the internal report in the established 27-column layout (`.report.xlsx`), the details
file and the checks. Column by column: [`checker/README.md`](checker/README.md). The old PDF threat reports are not
produced by the current system.

An answer is an AI assessment of a flag, not a decision. "Agrees" does not prove either side right.

## Documentation

| Document | Purpose |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | processes, parts, data flow, failure model |
| [`DESIGN.md`](DESIGN.md) | why it works this way |
| [`docs/CHECKER_RUNBOOK.md`](docs/CHECKER_RUNBOOK.md) | running it, recovery, what changed on this Mac and how to undo it |
| [`docs/PRODUCTION_PLAN_2026-12-02.md`](docs/PRODUCTION_PLAN_2026-12-02.md) | proposal: production environment and workflow, what is still to build, decisions open |
| [`docs/IMPROVEMENT_PLAN_2026-12-03_client-feedback.md`](docs/IMPROVEMENT_PLAN_2026-12-03_client-feedback.md) | proposal: what to change after the client's first feedback (Anti-Israel leniency, IHRA 11 examples, item 108) |
| [`docs/MODEL_VERSIONS.md`](docs/MODEL_VERSIONS.md) | the AI roles (The Judge, The Cleaner, The Shortener, The Healer) and the exact model behind each version |
| [`docs/EVIDENCE_2026-12-01.md`](docs/EVIDENCE_2026-12-01.md) | every test result and its records |
| [`docs/DECISIONS_2026-12-01.md`](docs/DECISIONS_2026-12-01.md) | owner decisions, mistakes corrected, open decisions |
| [`checker/README.md`](checker/README.md) | the checker package: commands, verdicts, checks, languages |
| [`app/macos/README.md`](app/macos/README.md) | the app: structure, build, install |
| [`CHANGELOG.md`](CHANGELOG.md) | what changed |
| [`docs/evaluation/APL_GUIDE_2026-11-19.md`](docs/evaluation/APL_GUIDE_2026-11-19.md) | APL category guide the judging prompt was built from |

Documents about the retired pipeline carry a banner saying so; they are kept as records.

## Develop and test

```bash
.venv/bin/python -m unittest discover -s checker/tests -t .
```

```bash
cd app/macos && bash build-bundle.sh
```

`bash script/verify-contracts.sh` runs the retired pipeline's contract tests and the checker tests.

## Repository

`checker/` the current system · `app/macos/` the app · `script/` operations and old measurement scripts ·
`src/`, `backend/`, `ssot/`, `models/` the retired pipeline · `docs/` documentation and evidence ·
`runs/` git-ignored state, client data and raw records. No declared open-source license; private maintainer
workspace.
