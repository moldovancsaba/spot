"""Report one round: progress, errors, timing, quality counters and swap. Prints no post text.

Usage: python batch_report.py ROUND_ID MEMORY_CSV [--wait-for N]
--wait-for returns as soon as N rows are done, a row fails or is retried, the round leaves
pending/running, the worker disappears, or 40 minutes pass.
"""
import collections
import csv
import json
import sqlite3
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from checker.config import Settings  # noqa: E402

round_id, memory_csv = sys.argv[1], Path(sys.argv[2])
wait_for = int(sys.argv[sys.argv.index("--wait-for") + 1]) if "--wait-for" in sys.argv else None


def connect():
    db = sqlite3.connect(f"file:{Settings().db_path}?mode=ro", uri=True, timeout=20)
    db.row_factory = sqlite3.Row
    return db


def state():
    db = connect()
    status = db.execute("select status from rounds where round_id=?", (round_id,)).fetchone()["status"]
    tasks = db.execute("select status, attempts from tasks where round_id=?", (round_id,)).fetchall()
    db.close()
    counts = collections.Counter(t["status"] for t in tasks)
    return status, counts, sum(1 for t in tasks if t["attempts"])


def worker_alive():
    return subprocess.run(["pgrep", "-f", "--", "-m checker .*run$"], capture_output=True).returncode == 0


why = "report requested"
if wait_for is not None:
    started = time.time()
    while True:
        status, counts, retried = state()
        if counts["done"] >= wait_for:
            why = f"{wait_for} rows reached"
        elif counts["failed"] or retried:
            why = "a row failed or was retried"
        elif status not in ("pending", "running"):
            why = f"round is {status}"
        elif time.time() - started > 60 and not worker_alive():
            why = "worker process is gone"
        elif time.time() - started > 2400:
            why = "40 minutes passed"
        else:
            time.sleep(15)
            continue
        break

status, counts, retried = state()
db = connect()
results = db.execute("select * from results where round_id=?", (round_id,)).fetchall()
events = db.execute("select kind, detail from events where ref=? and kind not in ('round_status','round_created') "
                    "order by id", (round_id,)).fetchall()
db.close()
print(f"why: {why}")
print(f"round {round_id}: {status}; done {counts['done']}, failed {counts['failed']}, pending {counts['pending']}, "
      f"rows needing a retry {retried}; worker alive {worker_alive()}")
for e in events:
    print("event:", e["kind"], e["detail"][:300])
if results:
    judged = [r for r in results if r["category"] is not None]
    timed = sorted(r["seconds"] for r in results if r["seconds"] is not None and not r["reused"])
    if timed:
        print(f"seconds per row (new model answers, n={len(timed)}): mean {statistics.mean(timed):.1f}, "
              f"median {statistics.median(timed):.1f}, p90 {timed[int(0.9 * (len(timed) - 1))]:.1f}, "
              f"max {timed[-1]:.1f}, over 10 s {sum(1 for t in timed if t > 10)}")
    print("reused answers:", sum(r["reused"] for r in results),
          "| not assessed:", len(results) - len(judged))
    if judged:
        print("quotes not backed:", sum(1 for r in judged if not r["quote_found"]),
              "| reasons over 600:", sum(1 for r in judged if len(r["reason"]) > 600),
              "| longest reason:", max(len(r["reason"]) for r in judged),
              "| most repeated reason:", collections.Counter(r["reason"] for r in judged).most_common(1)[0][1])
        print("verdicts:", dict(collections.Counter(r["verdict"] for r in results)))
        print("dispute types:", dict(collections.Counter(r["dispute_type"] for r in results if r["dispute_type"])))
        print("our categories:", dict(collections.Counter(r["category"] for r in judged).most_common()))
    codes = collections.Counter(c for r in results for c in json.loads(r["codes_json"]))
    print("notes on rows:", dict(codes.most_common()))
if memory_csv.exists():
    samples = list(csv.DictReader(memory_csv.open()))
    if samples:
        last = samples[-1]
        fresh_rows = sum(1 for r in results if r["seconds"] is not None and not r["reused"])
        if fresh_rows and status != "running":
            # the per-row times above cover successful attempts only; this includes retries and overhead
            print(f"clock time per new row: {int(last['seconds']) / fresh_rows:.1f} s")
        footprints = [float(s["model_footprint_gb"]) for s in samples if float(s["model_footprint_gb"])]
        print(f"memory over {int(last['seconds']) / 60:.0f} min ({len(samples)} readings): written to swap "
              f"{last['swap_written_mb']} MB, read from swap {last['swap_read_mb']} MB; swap in use "
              f"{samples[0]['swap_gb']} -> {last['swap_gb']} GB; free {min(int(s['free_pct']) for s in samples)}"
              f"-{max(int(s['free_pct']) for s in samples)}%"
              + (f"; model {min(footprints):.1f}-{max(footprints):.1f} GB" if footprints else ""))
        previous = 0.0
        bursts = []
        for s in samples:
            written = float(s["swap_written_mb"])
            if written - previous >= 1:
                bursts.append(f"{s['clock']} +{written - previous:.0f} MB")
            previous = written
        print("swap writes by minute:", ", ".join(bursts) or "none")
