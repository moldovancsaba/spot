# {spot} Architecture

Current system since 2026-12-01. The previous three-lane pipeline is described in
[`retired-0.5.2/ARCHITECTURE.md`](retired-0.5.2/ARCHITECTURE.md); its code is still in `src/` and `backend/`
but nothing runs it.

{spot} receives another system's antisemitism flags and checks them. One local model judges each post
**without seeing the flag**; code compares the two, and the sheet goes back in the established report layout:
the sender's sheet plus the 24 columns SPOT has always added. The comparison itself is in a separate details file.

## Processes on this Mac

| Process (name shown by macOS) | Job | What it does | Supervisor |
|---|---|---|---|
| `spot-checker` | `com.spot.checker` | the only worker: intake, judging, checks, export | launchd, starts at login, restarted if it ends |
| `Ollama` | the Ollama app's login item | serves `qwen3.8:27b` on 127.0.0.1:11434 | Ollama app |
| `spot-ollama-guard` | `com.ollama.serve` | keeper of the model server, run every 30 s: keeps its one-request-slot setting (restarts the Ollama app once per start of the Mac if the server lacks it) and starts `ollama serve` if nothing serves port 11434 | launchd |
| `spot` | `com.spot.app` | the app; reads state and sends commands | opens at login |
| `spot-swapwatch` | `com.spot.swapwatch` | old 15-minute swap log; diagnostic only | launchd timer |
| `caffeinate` | child of the worker | keeps the Mac awake while the worker lives | worker |
| `spot-nightly-restart` | `com.spot.nightly-restart` (root) | restarts the Mac once a night at 01:00 local time; see the runbook | launchd calendar trigger |

Off: `com.jev.decision-service`, `com.spot.primary-service` (Apertus) and `com.jev.retrain`. The root job
`com.spot.nightly-reboot` was removed on 2026-12-01 and replaced the same day by `com.spot.nightly-restart`.

## Parts

| Part | Where | Role |
|---|---|---|
| Intake | `checker/intake.py`, `sheets.py` | reads a sheet, keeps every cell; cuts a large sheet's flagged rows into batches |
| Jobs | `checker/jobs.py`, `runs/checker/jobs.json` | which batches make up one whole sheet (matched by file content); rows with their category come first, rows without one after them |
| Judging | `checker/engine.py`, `model.py`, `prompts/`, `languages/` | one blind call per row; a second short call only for a long reason |
| Comparison | `checker/verdict.py` | verdict and dispute type; quote must come from the post |
| Test support | `checker/trust.py` | how that kind of answer held up in the language's test |
| Checks | `checker/checks.py`, `gates.json` | during a round (early stop) and after it (deliver or hold) |
| Export | `checker/export.py`, `client.py`, `evidence.py`, `formats.py` | client file (the sender's sheet with its own formatting, 24 report columns and 8 SPOT columns, role names, no empty cell) and evidence PDF in `out/` or `held/`; internal 27-column report, details and checks in `details/` |
| Storage | `checker/store.py` | SQLite `runs/checker/checker.sqlite3`; results are append-only |
| Unattended running | `checker/service.py`, `control.py`, `guard.py`, `memwatch.py` | queue order, pause, safeguards, memory |
| App data | `checker/snapshot.py`, `appdata.py` | whole jobs, rows, reports, batch operations, health check, as JSON |
| App | `app/macos/` | SwiftUI: Dashboard, Control, Intake, Review, Operations, Reports, Settings |

## Data flow

```mermaid
flowchart TD
    A[Sheet in box/in or box/backlog] --> B[Intake: every cell kept, flag read]
    B --> C[One blind call per row: quote, reason, category, unsure]
    C --> D{Reason over 600 characters?}
    D -- yes --> E[Second short call; category cannot change]
    D -- no --> F[Code compares with their flag; quote must be in the post]
    E --> F
    F --> G[Saved in one transaction, append-only. No category from them: verdict no_flag]
    G --> H{Errors piling up in this round?}
    H -- yes --> I[Round stops early; notice in box/held]
    H -- no --> J[Round complete: 13 automatic checks]
    J -- all pass --> K[box/out]
    J -- any fails --> L[box/held]
    I & L --> M{Two bad batches in a row?}
    M -- yes --> N[Worker pauses itself]
```

## Order of work

1. Unfinished rounds (including a new round planned from the app).
2. The oldest settled sheet in `box/in/<language>/`. While one is still arriving, the backlog waits.
3. The next backlog batch, in name order. One sheet at a time.

## Storage

Tables: `batches`, `rows`, `rounds`, `tasks` (pending, done, failed, with attempts), `results` (no update or
delete: a trigger refuses it), `answers` (saved model answers keyed by model digest, prompt version,
settings and prompt), `reports`, `events`. A result and its task becoming done are one transaction. Each
received file is copied to `runs/checker/inputs/`.

## The app and the worker

The app never loads the model and never judges. Every 5 s it runs `python -m checker snapshot` (state, whole
jobs, batches, queue, memory, log tail; **no post text**). Pages that show posts use `rows` and `row`, which
return post text to the app on this Mac only. Buttons run the same commands a terminal would (`pause`,
`resume`, `submit`, `round`) or ask launchd to start or restart the worker. Closing the app changes nothing.

## Failure model

| What goes wrong | What happens |
|---|---|
| Model server down | rows wait; none is marked failed |
| A row's answer unusable 3 times | the row is failed, never delivered clipped; 5 in a row with a working model are recorded as hard rows |
| 5 rows fail and the model fails a harmless test post | the round pauses, rows stay pending, retried after 10 minutes |
| Errors pile up in a round | it stops early and is not resumed by itself |
| Two batches in a row held, stopped early or blocked; or 5 program errors in a row | the worker pauses itself and shows a notification |
| Model, prompt or settings changed | open rounds are blocked; results from an untested set-up are held |
| Free memory under 8% or swap grows 16 GB | the worker unloads the model and waits for 40% free. The swap limit was 6 GB until 2026-12-02 13:20; it sat at the peak of the model server's normal overshoot after each load and caused 47 reloads in one night |
| Crash or restart | launchd restarts it; saved rows are never repeated |
| Reboot, including the 01:00 restart | the user logs in automatically; the jobs load; a pause stays in force. Observed: after the restart of 2026-12-01 17:53 the first row was judged 45 s after the start; the 01:00 restart of 2026-12-02 worked, 57 s (a pause across a restart is not yet observed) |

## Local only

The model server must be on this machine (a non-loopback address is refused). Logs hold no post text. Client
data stays in the git-ignored `runs/` and the box folder `/Users/Shared/Projects/spot_box/check/`.
