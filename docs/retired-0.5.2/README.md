# {spot} — Smart Platform for Observing Threats

AI-assisted antisemitism classification: a local, deterministic, auditable system that classifies social
media posts into a seven-category APL taxonomy, verifies each classification with three independent model
lanes and a trained judge, and routes everything uncertain to human review.

**Workspace implementation:** `0.5.3` · **Taxonomy:** `taxonomy-v0.3` (APL, incl. *Latent Antisemitism*)
**Production run:** `full-62024-tev-20261117` · **Judge:** JEV v1 (local, launchd-supervised)

---

## What the system is today

```
intake (any .xlsx format, header-alias mapping incl. APL's ID/text/keywords/link)
  → per-row classification by THREE independent lanes:
       primary:  Apertus-8B 4-bit + trained adapter (MLX, per-worker resident)
       verifier: qwen2.5:7b (Ollama, 5-minute residency)
       tertiary: gemma2:2b (Ollama, permanent resident)
  → disagreement → justification round, all lanes re-vote
  → unanimity (first pass or re-vote) closes the row; disagreement → human review
  → judge: JEV v1 decides PASS/REVIEW/FAIL (calibrated, order-averaged)
           llama3.1:8b corroborates; opposite PASS/FAIL → review (the guard)
           unanimous + JEV ≥ 0.95 → solo verdict (JEV_SOLO_HIGH_CONFIDENCE)
  → per-lane per-category calibration replaces the fixed confidence prior
  → QA strata: unanimous rows audited at a measured sample rate
```

- **Parallel segment workers** (2; memory ceiling enforced in code - `SPOT_MAX_PARALLEL_WORKERS`),
  atomic segment claims, per-row canonical commits, failure isolation.
- **Continuous learning:** every unanimous row and every guard row becomes JEV training data; the
  launchd retrainer runs every 6 hours, trains, and the gate promotes or rejects on the held-out human
  split (1 promotion, 38 rejections — all correct).
- **Failure-proof operations:** every component has exactly one supervisor (see
  [`docs/RESTART_RUNBOOK.md`](docs/RESTART_RUNBOOK.md)): spot.app watchdog for the backend, launchd for
  JEV/Ollama/retrainer/watchdog, startup auto-resume for interrupted runs, an 8-hourly reboot cadence
  (01:00/09:00/17:00 GMT) that bounds swap, and a swap watchdog that logs memory pressure with the
  process leaders.

## Documentation map

| Document | Purpose |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | full architecture: components, data flow, failure model |
| [`docs/RESTART_RUNBOOK.md`](docs/RESTART_RUNBOOK.md) | supervisor map, crash recovery, reboot cadence, memory ceiling |
| [`ssot/SSOT.md`](ssot/SSOT.md) | the governed contract (taxonomy v0.3, policies) |
| [`docs/evaluation/APL_GUIDE_2026-11-19.md`](docs/evaluation/APL_GUIDE_2026-11-19.md) | canonical APL category guide (IHRA, 3D test, Hungarian patterns) |
| [`docs/DOCUMENTATION_AUDIT_2026-11-29.md`](docs/DOCUMENTATION_AUDIT_2026-11-29.md) | documentation audit + status map |
| [`docs/TEV_GO_LIVE_TASKS.md`](docs/TEV_GO_LIVE_TASKS.md) | TEV delivery plan (historical record) |
| [`docs/PROJECT_MANAGEMENT.md`](docs/PROJECT_MANAGEMENT.md) | delivery process + board rules |

Historical plans and evidence (acceptance, release notes, model decisions) live under `docs/` and are
retained as records; where a plan was superseded by shipped reality, the audit above says so.

## Local run

```bash
# native app (production)
open -a /Applications/spot.app          # starts backend + run supervision

# backend alone
SPOT_RUNS_DIR=runs SPOT_SSOT_PATH=ssot/ssot.json \
  .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765

# contract suite
bash script/verify-contracts.sh
```

## Repository

- Native app source: [`app/macos/`](app/macos) (builds `spot.app`; generated output is not committed)
- `ssot/` - the governed single source of truth · `backend/` - FastAPI + segment workers ·
  `src/` - classification, lanes, judge, intake · `script/` - measurement, training, ops automation ·
  `models/` - calibration tables, adapter registries · `runs/` - processing state and evidence
- No declared open-source license; private maintainer workspace.
