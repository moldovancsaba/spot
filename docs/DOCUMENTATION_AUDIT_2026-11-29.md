# Documentation Audit — 2026-11-29

Triggered by the owner's review: the docs and code comments did not reflect the shipped system. This
audit measures that gap, and the remediation that follows is tracked against it.

## Findings

1. **The anchor docs described a two-lane "second-pass" pipeline (v0.5.2 era).** The shipped system is a
   three-lane trinity with a JEV judge, guard, calibration, resident lanes, parallel segment workers,
   startup auto-resume, an 8-hourly reboot cadence, a swap watchdog, and taxonomy v0.3. `README.md`
   contained 5 incidental mentions; `docs/ARCHITECTURE.md` one.
2. **JEV's README said "planning and repository scaffold only. No trained model."** In reality JEV v1 has
   been the production judge lane since 2026-11-17 (judge accuracy 0.881 on the held-out split,
   order-averaged scoring, calibrated, launchd-supervised).
3. **Code comments were absent at module level** in the SPOT runtime (`classifier.py`, `pipeline.py`,
   `backend/main.py`, `backend/segment_worker.py`, `models.py` all lacked module docstrings; 62 of 74
   public functions lacked docstrings). JEV modules had docstrings but 13 of 17 public functions lacked
   them.

## Document status map (SPOT)

| Document | Status after audit |
|---|---|
| `README.md` | rewritten - the shipped system (trinity + JEV judge + ops automation) |
| `docs/ARCHITECTURE.md` | rewritten - full component/data-flow/failure model |
| `docs/RESTART_RUNBOOK.md` | current (recovery + reboot + memory ceiling) |
| `ssot/SSOT.md` | current (taxonomy-v0.3, Latent Antisemitism) |
| `docs/evaluation/APL_GUIDE_2026-11-19.md` | current (canonical taxonomy authority) |
| `docs/TEV_GO_LIVE_TASKS.md`, `docs/GO_LIVE_CHECKLIST.md`, `docs/IMPLEMENTATION_PLAN_TEV_2026-11-16.md` | historical plans - superseded by shipped reality; retained as records |
| `docs/JEV_INTEGRATION_2026-11-17.md` | historical - superseded; the live integration is in ARCHITECTURE.md + RESTART_RUNBOOK.md |
| `docs/OPS_RUNBOOK.md`, `docs/LOCAL_APPLIANCE_RUNBOOK.md` | partial - RESTART_RUNBOOK.md is the authoritative ops doc now |
| `docs/PROJECT_MANAGEMENT.md`, movement logs, release notes, acceptance evidence | historical records - unchanged by design |

## Document status map (JEV)

| Document | Status after audit |
|---|---|
| `README.md` | rewritten - production judge reality, decide API, gate loop |
| `docs/ARCHITECTURE.md` | rewritten - order-averaged scoring, calibration, launchd, SPOT integration |
| `docs/DECISIONS.md`, `docs/DELIVERY.md`, `docs/ENGINEERING_BACKLOG.md`, `docs/DATA.md` | historical - retained; deltas noted in README |
| `reports/*.md` | current evidence records (baseline, environment, training log) |

## Code comment remediation (this audit)

- Module docstrings added: `src/classifier.py`, `src/pipeline.py`, `backend/main.py`,
  `backend/segment_worker.py` (SPOT); `src/local_decision/server.py`, `calibration.py` (JEV).
- Function docstrings added on every public entry point of the classification and judging path
  (`classify_row`, `_adjudicate_trinity`, `run_judge`, `_jev_judge`, `_ollama_judge`,
  `_ollama_keep_alive`, `run_classification`, `_heal_run_internal`,
  `startup_auto_resume_interrupted_runs`, `_write_processing_stats`, JEV `decide`, `raw_scores`,
  `fit_temperature`, `fit_abstention_threshold`).
- Remaining: 40+ FastAPI endpoint helpers in `backend/main.py` are thin route handlers; their contract
  is documented once in the module docstring rather than repeated per route. Recorded as a deliberate
  trade-off.
