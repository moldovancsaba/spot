"""While the worker runs, note which apps hold memory whenever the Mac writes to swap.

A diagnostic only: it never pauses or stops anything. It records app names and sizes, never post text.
"""

from __future__ import annotations

import logging
import logging.handlers
import re
import subprocess
import threading
from pathlib import Path
from typing import Callable

from .guard import read_memory

WRITE_THRESHOLD_MB = 10
# A line every this many samples even without swap writes, so quiet periods can be compared.
BASELINE_EVERY = 60


def read_swap_mb() -> tuple[float, float]:
    """(written to swap, read from swap) in MB since the Mac started."""
    text = subprocess.run(["/usr/bin/vm_stat"], capture_output=True, text=True, timeout=30).stdout
    page = int(re.search(r"page size of (\d+) bytes", text).group(1))

    def pages(name: str) -> int:
        return int(re.search(rf"{name}:\s+(\d+)", text).group(1))

    return pages("Swapouts") * page / 1e6, pages("Swapins") * page / 1e6


def top_processes(count: int = 10) -> str:
    """The apps holding most memory: name, total, and the compressed part."""
    text = subprocess.run(["/usr/bin/top", "-l", "1", "-o", "mem", "-n", str(count),
                           "-stats", "command,mem,cmprs"], capture_output=True, text=True, timeout=60).stdout
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("COMMAND")), None)
    if start is None:
        return "unavailable"
    return " | ".join(" ".join(line.split()) for line in lines[start + 1:] if line.strip())


class MemoryWatch:
    def __init__(self, path: Path, state: Callable[[], str], interval_s: float = 60,
                 swap: Callable[[], tuple[float, float]] = read_swap_mb,
                 processes: Callable[[], str] = top_processes, memory=read_memory) -> None:
        self.state, self.interval_s = state, interval_s
        self.swap, self.processes, self.memory = swap, processes, memory
        self._last: tuple[float, float] | None = None
        self._samples = 0
        self._stop = threading.Event()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.log = logging.getLogger("checker.memory")
        self.log.propagate = False
        self.log.setLevel(logging.INFO)
        self.log.handlers.clear()
        handler = logging.handlers.RotatingFileHandler(path, maxBytes=5 * 1024 * 1024, backupCount=3)
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        self.log.addHandler(handler)

    def sample(self) -> bool:
        """Take one reading. True when a line was written."""
        written, read = self.swap()
        previous, self._last = self._last, (written, read)
        if previous is None:
            memory = self.memory()
            self.log.info("watch started free=%d%% swap_used_gb=%.2f | %s", memory.free_pct,
                          memory.swap_used_gb, self.processes())
            return False
        self._samples += 1
        new_written, new_read = written - previous[0], read - previous[1]
        if new_written < WRITE_THRESHOLD_MB and self._samples % BASELINE_EVERY:
            return False
        memory = self.memory()
        self.log.info("state=%s written_mb=%.0f read_mb=%.0f free=%d%% swap_used_gb=%.2f | %s", self.state(),
                      new_written, new_read, memory.free_pct, memory.swap_used_gb, self.processes())
        return True

    def _run(self) -> None:
        while True:
            try:
                self.sample()
            except Exception as exc:  # noqa: BLE001 - a diagnostic must never disturb the worker
                self.log.info("reading failed: %s", type(exc).__name__)
            if self._stop.wait(self.interval_s):
                return

    def start(self) -> None:
        threading.Thread(target=self._run, name="memory-watch", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
