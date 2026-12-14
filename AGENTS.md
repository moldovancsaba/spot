# Agent Guide

Read first: [`README.md`](README.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md),
[`docs/CHECKER_RUNBOOK.md`](docs/CHECKER_RUNBOOK.md), [`docs/DECISIONS_2026-12-01.md`](docs/DECISIONS_2026-12-01.md).
The guide for the retired pipeline is [`docs/retired-0.5.2/AGENTS.md`](docs/retired-0.5.2/AGENTS.md).

## Hard rules

- **The 24/7 worker is live.** Check `.venv/bin/python -m checker status` before changing anything. Do not
  edit `checker/prompts/`, a language pack's `prompt_notes` or model settings: it blocks open rounds and
  voids the test. Run the tests before any restart.
- **Do not change the delivered layout.** The client file is the sender's sheet (own formatting) plus the columns of
  `COLUMNS` in `checker/client.py`: the 24 established report columns, then 8 SPOT columns. Role names only, never
  model names; no empty cell. Other systems read it. Ask the owner first, showing the exact column difference.
- **Never open an archived old app** (`*.app-disabled`): it resumes the old run.
- **Never replace or drop what the owner has.** Change the original app; do not substitute a new one. Say what
  will be removed before removing it.
- **Every long-running process and background item has a meaningful name**, never a bare `python` or `bash`
  (see `settings/bin/README.md` and `checker/ops/install-service.sh`).
- **Documentation and evidence change together with the code**, in the same piece of work.
- Client post text stays in git-ignored `runs/` and the box folder. Never put it in docs, logs or commits.
- Act on errors as soon as they appear; test small (about 100 rows) before large.
- Do not present agreement with a reference or with incoming flags as accuracy.
- Preserve the `{spot}` branding exactly. Check `git status --short` first. Commit only when asked.

## Common commands

```bash
.venv/bin/python -m unittest discover -s checker/tests -t .
```

```bash
.venv/bin/python -m checker doctor
```

```bash
cd app/macos && bash build-bundle.sh && bash install-bundle.sh
```

The app builds with Apple's Command Line Tools only: SwiftUI's `@State` macro needs full Xcode, so view
state lives in `SpotCoreService`.
