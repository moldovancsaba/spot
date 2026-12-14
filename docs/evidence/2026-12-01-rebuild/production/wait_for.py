"""Wait until the batch whose sheet name starts with PREFIX has N rows done, or something needs attention.

Usage: python -B wait_for.py PREFIX N [minutes]. Prints no post text. N=0 means: until it is finished.
"""
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from checker.config import Settings  # noqa: E402
from checker.snapshot import snapshot  # noqa: E402
from checker.store import Store  # noqa: E402

prefix, wanted = sys.argv[1], int(sys.argv[2])
limit_s = 60 * (int(sys.argv[3]) if len(sys.argv) > 3 else 40)
settings, started, missing_worker = Settings(), time.time(), 0
store = Store(settings.db_path)
while True:
    data = snapshot(store, settings)
    batch = next((b for b in data["batches"] if b["name"].startswith(prefix)), None)
    retried = 0
    if batch:
        retried = store.db.execute(
            "SELECT COUNT(*) FROM tasks t JOIN rounds o USING(round_id) WHERE o.batch_id=? AND o.round_no=? "
            "AND t.attempts>0", (batch["batch_id"], batch["round"])).fetchone()[0]
    missing_worker = 0 if data["worker_running"] else missing_worker + 1
    why = None
    if data["pause"]:
        why = "paused: " + data["pause"]["reason"]
    elif missing_worker >= 3:
        why = "no worker is running"
    elif data["state"] in ("error", "system_fault"):
        why = f"worker state {data['state']}: {data['detail']}"
    elif batch and batch["outcome"] in ("delivered", "held", "stopped_early", "blocked"):
        why = f"batch is {batch['outcome']}"
    elif batch and wanted and batch["done"] >= wanted:
        why = f"{wanted} rows done"
    elif batch and wanted and (batch["failed"] or retried):
        why = "a row failed or was retried"
    elif time.time() - started > limit_s:
        why = "time limit reached"
    if why:
        break
    time.sleep(15)

print("why:", why)
print(f"state {data['state']} | worker {data['worker_running']} | pause {data['pause']} | model {data['model']}")
print(f"memory {data['memory']} | seconds per row (recent) {data['seconds_per_row']} | queue {data['queue']}")
if batch:
    print(f"batch {batch['name']}: {batch['outcome']}, done {batch['done']}/{batch['total']}, failed "
          f"{batch['failed']}, rows retried {retried}, verdicts {batch['verdicts']}")
    print("failed checks:", batch["problems"] or "none", "| file:", batch["path"])
    rows = store.db.execute(
        "SELECT r.* FROM results r JOIN rounds o USING(round_id) WHERE o.batch_id=? AND o.round_no=?",
        (batch["batch_id"], batch["round"])).fetchall()
    judged = [r for r in rows if r["category"] is not None]
    timed = sorted(r["seconds"] for r in rows if r["seconds"] is not None and not r["reused"])
    if timed:
        print(f"new answers {len(timed)}: median {timed[len(timed) // 2]:.1f} s, p90 {timed[int(.9 * (len(timed) - 1))]:.1f} s, "
              f"max {timed[-1]:.1f} s, over 10 s {sum(t > 10 for t in timed)}")
    if judged:
        print(f"quotes not backed {sum(not r['quote_found'] for r in judged)} of {len(judged)}")
for alert in data["alerts"][:4]:
    print("alert:", time.strftime("%H:%M", time.localtime(alert["at"])), alert["kind"], alert["ref"][-18:],
          alert["detail"][:160])
log = settings.data_dir / "logs" / "memory.log"
if log.exists():
    print("memory log (last 4 lines):")
    for line in log.read_text().splitlines()[-4:]:
        print("  ", line[:420])
