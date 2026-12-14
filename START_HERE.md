# {spot} — Start Here

**{spot}** (Smart Platform for Observing Threats) is a sovereign, local-first, 24/7 `.xlsx` antisemitism-flag checker running on this Mac. One local model (`qwen3.8:27b` via loopback Ollama) judges each post blind to the sender's flag; deterministic code compares, verifies quotations, runs 13+ automatic quality checks, and delivers client files with SHA-256 evidence records.

## Essential reading (current system)

| Document | Purpose |
|---|---|
| [`README.md`](README.md) | Product overview, live status, delivered files |
| [`AGENTS.md`](AGENTS.md) | Hard operational rules and common commands |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Processes, parts, data flow, failure model |
| [`docs/CHECKER_RUNBOOK.md`](docs/CHECKER_RUNBOOK.md) | Day-to-day running, pause/resume, recovery, 01:00 nightly restart |
| [`docs/TRAINING.md`](docs/TRAINING.md) | Live training method, pass marks, held-out rule, promotion & rollback |
| [`docs/MODEL_VERSIONS.md`](docs/MODEL_VERSIONS.md) | Role-to-model register (`The Judge`, `The Cleaner`, `The Shortener`, `The Healer`) |
| [`docs/LANGUAGES.md`](docs/LANGUAGES.md) | Status board across all 2025/2026 languages |
| [`checker/README.md`](checker/README.md) | Full CLI command reference and column contract |
| [`app/macos/README.md`](app/macos/README.md) | Native SwiftUI macOS app (`/Applications/spot.app`) |
| [`CHANGELOG.md`](CHANGELOG.md) | Chronological record of all changes |

## Native macOS app (`/Applications/spot.app`)

| Page | Purpose |
|---|---|
| **Dashboard** | Goldfish home: **Now / Next / Needs you**, per-language controls, metric cards & segment map |
| **Queue** | Real worker order with ETAs, job priority, Run Next, per-job pause, language turns |
| **Control** | Global pause/resume, worker restart, health check (`doctor`), folders & logs |
| **Intake** | **Add Source** preview (zero post text, language guess, auto-split >500 rows), watch folders & queue |
| **Review** | Read-only row browser with evidence quotes, filters by view, flag, support, version & SPOT category |
| **Operations** | Per-batch rounds, 13 automatic checks, files, plan another round |
| **Reports** | Job totals, flag matrix, categories, evaluation basis — filterable by version & SPOT category |
| **Outputs** | One-click verified client packages (`delivery` / `experts-check`), deliveries register & *Mark as Sent* |
| **Training** | **Candidate & Loop** (note editor + live diff, local AI *Suggest Lines*, one-click test, marks/decision, owner-only Promote/Rollback, Lessons), **Answers & Errors**, and filterable **Training Log** |
| **Languages** | Every language pack's live version, candidate, release basis, noise & full version history |

## Quick commands (from `/Users/Shared/Projects/spot`)

```bash
.venv/bin/python -m checker status
.venv/bin/python -m checker doctor
.venv/bin/python -m checker backup
.venv/bin/python -m checker export-knowledge
.venv/bin/python -m unittest discover -s checker/tests -t .
```

Historical documents for the retired 0.5.2 three-lane pipeline live in [`docs/retired-0.5.2/`](docs/retired-0.5.2/).
