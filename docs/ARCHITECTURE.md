# {spot} Architecture

Local, deterministic, auditable antisemitism classification with three-lane verification, a trained
judge, and continuous gated learning. Workspace `0.5.3`, taxonomy `taxonomy-v0.3`.

## Components and supervision

| Component | What it is | Supervisor |
|---|---|---|
| `spot.app` (SwiftUI) | operator workspace; owns the backend process | macOS login item + `com.spot.app` LaunchAgent |
| Backend (`backend.main`) | FastAPI on 127.0.0.1:8765: intake, runs, review queue, healing, learning API | spot.app watchdog |
| Segment workers (`segment_worker.py`) | parallel row processing; atomic segment claims; per-row canonical commits | backend `heal` + startup auto-resume |
| Primary lane | Apertus-8B 4-bit + trained adapter via MLX, in-process per worker (~8 GB each) | worker process |
| Verifier lane | qwen2.5:7b via Ollama (5-minute residency) | Ollama server |
| Tertiary lane | gemma2:2b via Ollama (permanent residency) | Ollama server |
| Ollama server | serves the two Ollama lanes + judge corroborator | `com.ollama.serve` (launchd, port guard) |
| JEV decision service | local 0.6B judge adapter, `/v1/decide` on 127.0.0.1:8770 | `com.jev.decision-service` (launchd KeepAlive) |
| Judge corroborator | llama3.1:8b reference judge (5-minute residency) | Ollama server |
| Retrainer | 6-hourly feedback collection + LoRA training + gated promotion | `com.jev.retrain` (launchd) |
| Swap watchdog | 15-minute memory-pressure log with process leaders | `com.spot.swapwatch` (launchd) |
| Reboot cadence | 8-hourly windows 01:00/09:00/17:00 GMT | `com.spot.nightly-reboot` (LaunchDaemon) |

## Data flow (one row)

```mermaid
flowchart TD
    A[Intake .xlsx, any header format] --> B[Canonical row: item_number + post_text + keywords + link]
    B --> C[Primary lane: MLX 8B + adapter]
    B --> D[Verifier: qwen2.5:7b]
    B --> E[Tertiary: gemma2:2b]
    C & D & E --> F{All three agree?}
    F -- no --> G[Justification round; all lanes re-vote]
    G --> H{Unanimous after re-vote?}
    F -- yes --> H
    H -- yes --> I[Closed: category fixed]
    H -- no --> R1[REVIEW_REQUIRED]
    I --> J[JEV judge: PASS / REVIEW / FAIL]
    J -- unanimous and JEV>=0.95 --> K[JEV_SOLO_HIGH_CONFIDENCE]
    J -- otherwise --> L[llama3.1 corroboration]
    L -- opposite PASS/FAIL --> R2[JEV_JUDGE_DISAGREEMENT -> REVIEW_REQUIRED]
    L -- agreement --> K
    R1 & R2 --> M[Human review queue]
    I & K --> N[QA audit sampling by strata]
    N --> O[Ops SQLite: canonical row + trace + flags]
    O --> P[JEV feedback builder -> 6h retrain -> gate]
```

## The verification design

- **Trinity lanes are deliberately diverse** (one fine-tuned MLX model, two distinct Ollama families).
  Unanimity closes a row; disagreement forces a justification round and then human review. The lanes
  never agree "because they are the same model".
- **The judge validates, it does not re-classify.** JEV answers one bounded question - "is the proposed
  category supported?" - with a calibrated probability distribution over PASS/REVIEW/FAIL. The llama3.1
  reference judge corroborates; an opposite PASS/FAIL split is always human review. On unanimous rows
  with JEV >= 0.95 the corroboration is skipped (measured guard loss 0.164%); low-confidence and
  disagreement rows always keep the full guard (measured catch 12.65%).
- **Calibration** (`models/calibration/calibration-v1.json`): per-lane per-category measured precision
  replaces the fixed 0.9 prior; `CALIBRATED_CONFIDENCE` marks rows whose confidence comes from the table.
- **QA strata**: `AUDIT_STRATUM_UNANIMOUS` (rows closed by unanimity, sampled) and
  `AUDIT_STRATUM_CLEARED`; the sampling rate keeps the miss rate measurable without queueing the corpus.

## Learning loop (aggressive, gated)

Every unanimous row emits trinity-derived labels (PASS for the confirmed category, FAIL for a rotated
synthetic proposal); every judge-disagreement row emits REVIEW. The 6-hourly retrainer caps machine
records per class, trains a judge-only LoRA resumed from the active adapter, and gates it on a fixed
human test split. Promotion requires judge gain with a category tolerance (-0.10); the swap is an atomic
symlink + service restart, and the seconds of downtime fall back to the llama judge. History: 1
promotion, 38 rejections. Training on the judge's own verdicts is forbidden (it collapsed the model once;
the gate caught it).

## Failure model

- **Rows are committed per row** to the ops SQLite; a crash loses at most the row in flight.
- **Segment failure is isolated**; heal requeues only failed segments.
- **Any judge failure falls back** to the llama judge; opposite verdicts become review.
- **Memory ceiling is physical**: 2 workers max with an 8B primary (measured thrash at 3). The swap
  watchdog records pressure; the 8-hourly reboot bounds the refill. More parallelism requires a smaller
  primary - four small-model experiments measured below the bar and were rejected by the gate.
- **Everything restarts after a reboot** (see [`RESTART_RUNBOOK.md`](RESTART_RUNBOOK.md)); the backend
  heals INTERRUPTED runs at startup, the app auto-resumes, and stale classify children are purged on
  heal.

## Directory map

- `ssot/` - governed contract (SSOT.md + ssot.json)
- `backend/` - FastAPI app, segment workers, ops DB service, run-state service, learning-cycle service
- `src/` - classification (trinity + judge + guard), lanes, intake adapters, excel IO, models
- `script/` - measurements (lanes, calibration, routing), training-set builders, ops automation
  (reboot, swap watchdog, guards), contract suite
- `models/` - calibration tables, adapter registry (`promotions.jsonl`)
- `runs/` - run state, segments, evidence, logs
- `app/macos/` - native shell, launcher, bundle scripts
