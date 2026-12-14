"""After a restart: did {spot} come back by itself? Reads only. No post text is read or printed.

Run from the repository root: .venv/bin/python -B checker/ops/check_after_restart.py
"""

import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/Users/Shared/Projects/spot")


def run(*command):
    return subprocess.run(command, capture_output=True, text=True, cwd=ROOT, timeout=120).stdout


def clock(seconds):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(seconds))


booted = int(run("sysctl", "-n", "kern.boottime").split("sec = ")[1].split(",")[0])
print(f"this Mac started          {clock(booted)}  ({(time.time() - booted) / 60:.0f} minutes ago)")

job = subprocess.run(["launchctl", "print", "system/com.spot.nightly-restart"], capture_output=True).returncode == 0
print(f"nightly restart loaded    {'yes' if job else 'NO'}")
log = Path("/Library/Logs/spot-nightly-restart.log")
for line in (log.read_text().splitlines()[-3:] if log.exists() else ["(no restart log yet)"]):
    print(f"  restart log             {line}")

database = sqlite3.connect(f"file:{ROOT / 'runs/checker/checker.sqlite3'}?mode=ro", uri=True, timeout=30)
first, count = database.execute("SELECT MIN(created_at), COUNT(*) FROM results WHERE created_at>?", (booted,)).fetchone()
if first:
    print(f"first row judged          {clock(first)}  ({(first - booted) / 60:.1f} minutes after the start)")
    print(f"rows saved since then     {count}")
else:
    print("first row judged          NONE since this start")

worker = [line.split() for line in run("ps", "-axo", "pid=,ppid=,comm=").splitlines()]
names = {fields[0]: " ".join(fields[2:]) for fields in worker}
for fields in worker:
    path = " ".join(fields[2:])
    if path.endswith("/spot-checker"):
        print(f"worker                    spot-checker, pid {fields[0]}")
listener = [line.split()[1] for line in run("lsof", "-nP", "-iTCP:11434", "-sTCP:LISTEN").splitlines()[1:]]
for pid in sorted(set(listener)):
    parent = next((f[1] for f in worker if f[0] == pid), "")
    started_by = Path(names.get(parent, "?")).name
    print(f"model server started by   {'the Ollama app' if started_by == 'Ollama' else started_by}")

heartbeat = json.loads((ROOT / "runs/checker/heartbeat.json").read_text())
print(f"worker state              {heartbeat.get('state')} {heartbeat.get('done', '')}/{heartbeat.get('total', '')} "
      f"failed {heartbeat.get('failed', '-')}, {time.time() - heartbeat.get('updated_at', 0):.0f} s old")
print(f"paused                    {'YES' if (ROOT / 'runs/checker/PAUSE').exists() else 'no'}")
doctor = json.loads(run(sys.executable, "-B", "-m", "checker", "doctor"))
bad = [check["name"] for check in doctor["checks"] if not check["ok"]]
print(f"health check              {len(doctor['checks']) - len(bad)} of {len(doctor['checks'])} ok"
      + (f"; failing: {bad}" if bad else ""))
sys.exit(0 if job and first and not bad else 1)
