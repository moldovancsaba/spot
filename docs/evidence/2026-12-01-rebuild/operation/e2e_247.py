"""Real-model test of 24/7 running in a separate test folder: backlog, pause, restart, resume, new sheet first.

Prints no post text. Usage: .venv/bin/python -B runs/checker-validation/e2e_247.py
"""
import collections
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from openpyxl import load_workbook

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "runs" / "checker-validation" / "e2e-247"
if ROOT.exists():
    sys.exit(f"{ROOT} already exists; move it away first")
os.umask(0o077)
ROOT.mkdir(parents=True)
PY = str(REPO / ".venv" / "bin" / "python")
BASE = [PY, "-B", "-m", "checker", "--data-dir", str(ROOT / "data"), "--box-dir", str(ROOT / "box")]
SOURCE = REPO / "runs" / "checker-validation" / "pilot_100_flagged_seed20261201.xlsx"
results = []


def say(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


def check(name, ok, detail=""):
    results.append(ok)
    say(f"{'PASS' if ok else 'FAIL'} {name} {detail}")


def cli(*args):
    done = subprocess.run(BASE + list(args), cwd=REPO, capture_output=True, text=True, timeout=120)
    if done.returncode:
        say(f"command {args[0]} failed: {done.stderr[-300:]}")
    return done.stdout


def snap():
    return json.loads(cli("snapshot"))


def total_results():
    path = ROOT / "data" / "checker.sqlite3"
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=20)
    count = db.execute("select count(*) from results").fetchone()[0]
    db.close()
    return count


def model_loaded():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open("http://127.0.0.1:11434/api/ps", timeout=10) as response:
        return any(m["name"] == "qwen3.8:27b" for m in json.loads(response.read()).get("models", []))


def start_worker():
    return subprocess.Popen(BASE + ["watch", "--poll", "5"], cwd=REPO, stdout=subprocess.DEVNULL,
                            stderr=open(ROOT / "worker.err", "a"))


def wait_for(what, condition, limit_s=400, every=3):
    started = time.time()
    while time.time() - started < limit_s:
        if condition():
            return True
        time.sleep(every)
    say(f"gave up waiting for {what}")
    return False


worker = None
try:
    say(cli("split", str(SOURCE), "--language", "de", "--size", "14", "--skip", "72",
            "--name", "test_backlog").strip().replace("\n", " | "))
    worker = start_worker()
    check("worker starts on the backlog", wait_for("first rows", lambda: total_results() >= 4))
    caffeinated = subprocess.run(["pgrep", "-f", f"caffeinate -i -w {worker.pid}"], capture_output=True).returncode == 0
    check("Mac is kept awake while the worker lives", caffeinated)

    cli("pause")
    check("pause is reached", wait_for("paused", lambda: snap()["state"] == "paused", 120))
    at_pause = total_results()
    time.sleep(25)
    check("no row is judged while paused", total_results() == at_pause, f"({at_pause} rows)")
    check("paused worker gives the model's memory back", wait_for("unload", lambda: not model_loaded(), 60))

    worker.send_signal(signal.SIGTERM)
    check("worker stops cleanly", worker.wait(timeout=180) == 0)
    check("shown as paused while no worker runs", snap()["state"] == "paused")
    worker = start_worker()
    time.sleep(30)
    s = snap()
    check("pause survives a restart", s["state"] == "paused" and s["worker_running"] and total_results() == at_pause,
          f"(state {s['state']}, {total_results()} rows)")

    # a new sheet arrives while paused: three rows, not part of the backlog
    new = ROOT / "new_sheet.xlsx"
    from openpyxl import Workbook
    original = list(load_workbook(SOURCE, read_only=True).worksheets[0].iter_rows(values_only=True))
    book = Workbook()
    for row in [original[0], *original[1:4]]:
        book.active.append(list(row))
        for cell in book.active[book.active.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    book.save(new)
    cli("submit", str(new), "--language", "de")

    cli("resume")
    check("everything finishes after resume",
          wait_for("all batches", lambda: (lambda d: len(d["batches"]) == 3 and d["current"] is None
                   and all(b["outcome"] in ("delivered", "held") for b in d["batches"]))(snap()), 480, 8))

    db = sqlite3.connect(f"file:{ROOT / 'data' / 'checker.sqlite3'}?mode=ro", uri=True)
    order = [r[0] for r in db.execute("select source_name from batches order by rowid")]
    check("new sheet goes ahead of the waiting backlog batch", len(order) == 3 and order[1] == "new_sheet.xlsx",
          str(order))
    rows = db.execute("select count(*), count(distinct round_id || '-' || row_no) from results").fetchone()
    check("each row has exactly one result", rows == (31, 31), str(rows))
    seconds = [r[0] for r in db.execute("select seconds from results where reused=0 and seconds is not null")]
    say(f"seconds per new row: mean {sum(seconds) / len(seconds):.1f}, max {max(seconds):.1f}, n={len(seconds)}")
    db.close()

    files = sorted((ROOT / "box").glob("*/de/*.xlsx"))
    delivered = [f for f in files if f.parts[-3] == "out"]
    check("all three results are delivered", len(delivered) == 3,
          str([f"{f.parts[-3]}/{f.name[:40]}" for f in files if f.parts[-3] in ("out", "held")]))
    support = collections.Counter()
    pairs_ok = True
    for f in delivered:
        sheet = list(load_workbook(f, read_only=True)["Results"].iter_rows(values_only=True))
        header = list(sheet[0])
        pairs_ok &= header[-2:] == ["SPOT Test Support", "SPOT Test Evidence"]
        for row in sheet[1:]:
            support[(row[header.index("SPOT Verdict")], row[-2])] += 1
    check("result sheets carry the test support columns", pairs_ok and sum(support.values()) == 31)
    say(f"verdict x test support: { {f'{k[0]}/{k[1]}': v for k, v in sorted(support.items())} }")
    final = snap()
    check("app data: idle, nothing queued",
          final["state"] == "idle" and final["queue"]["backlog_files"] == 0 and final["queue"]["inbox_files"] == 0,
          f"(state {final['state']})")
    log = (ROOT / "data" / "logs" / "checker.log").read_text()
    say("warnings and errors in the log: " + str([line.split(" ", 2)[2][:120] for line in log.splitlines()
                                                  if " ERROR " in line or " WARNING " in line][:8]))
    memory = ROOT / "data" / "logs" / "memory.log"
    say(f"memory log lines: {len(memory.read_text().splitlines()) if memory.exists() else 0}")
finally:
    if worker and worker.poll() is None:
        worker.send_signal(signal.SIGTERM)
        worker.wait(timeout=180)
    err = (ROOT / "worker.err").read_text() if (ROOT / "worker.err").exists() else ""
    say(f"worker stderr bytes: {len(err)}" + (f" | {err[-400:]}" if err else ""))
    say(f"RESULT: {sum(results)} of {len(results)} checks passed")
