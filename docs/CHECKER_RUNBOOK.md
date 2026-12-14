# Checker runbook: running {spot} day to day

For the system described in [`ARCHITECTURE.md`](ARCHITECTURE.md). Commands run from
`/Users/Shared/Projects/spot`. Most things are also buttons in the app.

> **Never open an archived old app** (`runs/_archive/*.app-disabled`, `app/macos/dist/*-disabled`).
> Version 0.5.2 resumes the old unfinished run as soon as it opens.

## See what is happening

App: Dashboard, or Control → Run Health Check. Terminal:

```bash
.venv/bin/python -m checker status
```

```bash
.venv/bin/python -m checker doctor
```

Logs: `runs/checker/logs/checker.log` (no post text) and `runs/checker/logs/memory.log`.
`runs/checker/heartbeat.json` shows what the worker is doing.

## Pause and resume

The row in progress is finished first; the model's memory is freed. A pause survives a reboot.

```bash
.venv/bin/python -m checker pause
```

```bash
.venv/bin/python -m checker resume
```

## Add a sheet

App: Intake → Intake Workbook. Or copy the `.xlsx` into
`/Users/Shared/Projects/spot_box/check/in/de/`. It is checked after the batch in work, ahead of the backlog.
A file that cannot be read moves to `failed/` with an `.error.txt`.

To queue a large sheet in batches of 500 (it appears in the app as one job):

```bash
.venv/bin/python -m checker split path/to/sheet.xlsx --language de --size 500
```

This queues the rows that carry the other system's category. To check the rows where it is empty too, run
it again with `--rows without-category` and a `--name` that sorts later, so they come after the others. Add
`--skip N` when the first N rows of a group were already checked.

## Another round

App: Operations → Another round over … → Plan Round. Earlier answers are never changed; the newest per row
is delivered.

```bash
.venv/bin/python -m checker round <batch-id> --select disputes --fresh
```

## Delivered files

Each finished group: client file and evidence PDF in `out/<language>/`; internal report, details and checks in
`details/<language>/`. A large sheet cut with `checker split` gets a format file per group by itself. For a job cut
before 2026-12-02 15:31, or if `runs/checker/formats/` was lost, make them again from the original (about 20 s,
1.2 GB memory, once):

```bash
.venv/bin/python -m checker formats PATH/TO/ORIGINAL.xlsx --language de
```

Without a format file a group is delivered with the formatting of the sheet as received.

## When something is held or stopped

1. Open the batch in Operations and read the failed check; or read the report's `.checks.json` in
   `box/details/<language>/`, or `STOPPED_EARLY__*.json` in `box/held/<language>/`.
   **A held file must not be sent on as it is.** Files in `box/superseded/` use a replaced layout; do not
   send them on either.
2. Find the cause before doing anything else.
3. After a fix, plan a new round: `--select unfinished` for rows without a decision, or `all`.
4. If the worker paused itself, `resume` only after the cause is understood. Resuming restarts the count.

## Restart, reinstall, stop

Restart the worker (app: Restart Service). Install or reinstall the 24/7 service, also after rebuilding
`.venv`:

```bash
bash checker/ops/install-service.sh
```

Stop it for good (for a normal stop use pause):

```bash
launchctl bootout gui/$(id -u)/com.spot.checker
```

```bash
launchctl disable gui/$(id -u)/com.spot.checker
```

Build and install the app. Only the app window closes; the worker keeps running. The app being replaced is
kept in `runs/_archive/`:

```bash
cd app/macos && bash build-bundle.sh && bash install-bundle.sh
```

**While the worker runs,** do not edit `checker/prompts/`, a language pack's `prompt_notes` or the model
settings: open rounds would be blocked and new results held until a new test passes. Python edits take
effect when the worker restarts; run the tests first.

## After a reboot or power cut

Auto-login is set and FileVault is off, so the jobs load by themselves. A pause stays in force. The Mac is
set **not** to restart by itself after a power failure; only an administrator can change that
(`sudo pmset -a autorestart 1`). After the restarts of 2026-12-01 17:53 and 2026-12-02 01:00 SPOT judged its
first row 45 s and 57 s after the Mac started, with no action. After any restart, check from the repository root (reads only):

```bash
.venv/bin/python -B checker/ops/check_after_restart.py
```

## Model server setting: one request slot (since 2026-12-02 12:53)

The model server runs with `OLLAMA_NUM_PARALLEL=1`. {spot} sends one request at a time; left to itself the
server plans two slots and reserves about 1.7 GB for the second (its log: `MLX automatic parallelism parallel=2`).

`script/ollama-serve-guard.sh` (job `com.ollama.serve`, shown as `spot-ollama-guard`, run about every 30 s)
keeps it that way:

1. it sets the value for the login session (`launchctl setenv`), so the Ollama app hands it to its server;
2. if a server runs without it, as after every start of the Mac, it restarts the Ollama app, **at most once per
   start of the Mac** (recorded in `runs/checker/ollama-guard.restarted-for-boot`); the worker waits about half
   a minute and goes on;
3. if nothing serves port 11434 it starts the server itself with the same setting.

Check without changing anything: `bash script/ollama-serve-guard.sh --check`. The server's choice is in its log:
`grep 'MLX request scheduler' ~/.ollama/logs/server.log | tail -1` should say `parallel=1`. Its actions are in
`~/Library/Logs/ollama-serve.log` (lines with `spot-ollama-guard:`).

Undo: copy `runs/_archive/before-one-slot-20261202/ollama-serve-guard.sh` back to `script/`, run
`launchctl unsetenv OLLAMA_NUM_PARALLEL`, and restart the Ollama app.

## Nightly restart at 01:00 (installed 2026-12-01 17:47)

The system job `com.spot.nightly-restart` restarts the Mac every night at 01:00, the Mac's local time (zone
on 2026-12-01: Europe/Budapest). It runs `/Library/Application Support/spot/spot-nightly-restart`, a copy of
`checker/ops/spot-nightly-restart` owned by root. It restarts only between 01:00 and 01:14, once a day
(recorded in `/var/db/spot-nightly-restart.last` before restarting), and never within 30 minutes of a start.
Log: `/Library/Logs/spot-nightly-restart.log`.

- **Whatever is open and unsaved on this Mac at 01:00 is lost.** The row being judged is judged again.
- macOS is set to install updates automatically, so a restart may apply one.
- A change to `checker/ops/spot-nightly-restart` or the launchd file takes effect only after installing
  again. Install or reinstall (type the password in the terminal):

```bash
sudo sh /Users/Shared/Projects/spot/checker/ops/install-nightly-restart.sh
```

To remove it, run the same command with `--remove` added. Say what it would do now, without restarting:
run the installed program with `--check` under `sudo`.

## Background item names (System Settings → General → Login Items & Extensions)

| Name | What it is |
|---|---|
| `spot-checker` | the 24/7 checker |
| `spot-nightly-restart` | the 01:00 restart (system job) |
| `spot` | the app opening at login |
| `spot-ollama-guard` | keeper of the model server: its one-slot setting, and backup starter |
| `spot-swapwatch` | swap log |
| `spot-python` | old Apertus service, disabled |
| `jev-python`, `jev-retrain` | old JEV service and retraining, disabled |
| `dsh-harness-web` | DeepSeek Harness web page (not part of {spot}); the new name applies from the next login |
| `zsh` | planetbrain cockpit (not part of {spot}) |

**The old reboot job `com.spot.nightly-reboot` was removed on 2026-12-01** (on Claude's advice; the owner ran
the commands). It could restart several times within one hour, and it ran as root a script the normal user can
edit. Its settings file is now `runs/_archive/com.spot.nightly-reboot.plist.disabled`; **do not restore it.**
The script `script/nightly_reboot.sh` is still in the repository, but nothing runs it. macOS may keep showing
a `bash` entry for the job until it refreshes its list.

## What changed on this Mac, and how to undo it

| Change (2026-11-30 and 12-01) | Undo |
|---|---|
| `com.spot.checker` installed | bootout and disable, as above |
| `com.spot.nightly-restart` installed (the owner typed the password) | the install command with `--remove` |
| Model server set to one request slot; `script/ollama-serve-guard.sh` rewritten to keep it (2026-12-02) | see "Model server setting" above |
| `com.jev.decision-service`, `com.spot.primary-service`, `com.jev.retrain` disabled | `launchctl enable gui/$(id -u)/<label>`, then bootstrap its plist |
| `com.spot.nightly-reboot` disabled and unloaded, later its file moved to `runs/_archive/` (both by the owner) | not recommended; see the restore notes |
| Login item `spot` removed; `com.spot.app` disabled, then enabled again | `launchctl disable gui/$(id -u)/com.spot.app` |
| `com.spot.swapwatch` renamed to `spot-swapwatch` | old plist in `runs/_archive/` |
| `com.ollama.serve`, `com.jev.retrain`, `com.dsh.web` now start through named launcher files | old plists in `runs/_archive/launchagents-before-20261201/` |
| Old app and old build output renamed `*.app-disabled` | rename back, only with the new service stopped |

Going back to the old pipeline: `runs/_archive/REBUILD_PAUSE_2026-11-30.md` records its state (run
`full-62024-tev-20261117` interrupted at 42,000 of 62,024 rows; database backup beside the file). Stop the
new service first: both cannot fit in memory.
