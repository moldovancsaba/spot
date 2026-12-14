"""Run `checker run` and record memory once a minute, so growth over a long run can be seen.

Usage: python run_with_memory_log.py CSV [extra checker args before 'run']
"""
import csv
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from checker.guard import read_memory  # noqa: E402

out_path, extra = Path(sys.argv[1]), sys.argv[2:]
data_dir = Path(extra[extra.index("--data-dir") + 1]) if "--data-dir" in extra else REPO / "runs" / "checker"


def footprint_gb(pattern):
    total = 0.0
    for pid in subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True).stdout.split():
        text = subprocess.run(["footprint", "-p", pid], capture_output=True, text=True, timeout=120).stdout
        found = re.search(r"Footprint: ([0-9.]+) ([GMK])B", text)
        if found:
            total += float(found.group(1)) / {"G": 1, "M": 1024, "K": 1024 * 1024}[found.group(2)]
    return round(total, 2)


def swap_traffic_mb():
    """Megabytes written to and read from swap since boot: this is swapping; "swap used" is only what sits there."""
    text = subprocess.run(["/usr/bin/vm_stat"], capture_output=True, text=True, timeout=30).stdout
    page = int(re.search(r"page size of (\d+)", text).group(1))
    return [int(re.search(rf"^{name}:\s+(\d+)", text, re.M).group(1)) * page / 1e6 for name in ("Swapouts", "Swapins")]


BASELINE = swap_traffic_mb()


def sample(writer, handle, started):
    memory = read_memory()
    written, read_back = (round(now - start, 1) for now, start in zip(swap_traffic_mb(), BASELINE))
    counts = {"done": 0, "failed": 0, "pending": 0}
    try:
        db = sqlite3.connect(f"file:{data_dir / 'checker.sqlite3'}?mode=ro", uri=True, timeout=10)
        for status, n in db.execute("select status, count(*) from tasks group by status"):
            counts[status] = n
        db.close()
    except sqlite3.Error:
        pass
    writer.writerow([time.strftime("%H:%M:%S"), round(time.time() - started), counts["done"], counts["failed"],
                     counts["pending"], round(memory.swap_used_gb, 2), memory.free_pct,
                     footprint_gb("ollama runner --model"), written, read_back])
    handle.flush()


with out_path.open("w", newline="") as handle:
    writer = csv.writer(handle)
    writer.writerow(["clock", "seconds", "done", "failed", "pending", "swap_gb", "free_pct", "model_footprint_gb",
                     "swap_written_mb", "swap_read_mb"])
    started = time.time()
    sample(writer, handle, started)
    # caffeinate -i keeps the Mac awake only while this command runs
    worker = subprocess.Popen(["/usr/bin/caffeinate", "-i", sys.executable, "-B", "-m", "checker", *extra, "run"],
                              cwd=REPO)
    next_sample = started + 60
    while worker.poll() is None:
        time.sleep(2)
        if time.time() >= next_sample:
            try:
                sample(writer, handle, started)
            except Exception as exc:  # noqa: BLE001 - a failed reading must not stop the run
                print("sample failed:", type(exc).__name__)
            next_sample += 60
    sample(writer, handle, started)
sys.exit(worker.returncode)
