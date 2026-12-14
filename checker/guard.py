"""Memory guard for unattended running: pause and unload the model instead of letting the Mac swap."""

from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass
from typing import Callable

from .config import Settings


@dataclass(frozen=True)
class Memory:
    free_pct: int
    swap_used_gb: float


def read_memory() -> Memory:
    pressure = subprocess.run(["/usr/bin/memory_pressure", "-Q"], capture_output=True, text=True,
                              timeout=30).stdout
    swap = subprocess.run(["/usr/sbin/sysctl", "-n", "vm.swapusage"], capture_output=True, text=True,
                          timeout=30).stdout
    free = re.search(r"free percentage:\s*(\d+)%", pressure)
    used = re.search(r"used = ([0-9.]+)M", swap)
    if not free or not used:
        raise RuntimeError("could not read memory state")
    return Memory(int(free.group(1)), float(used.group(1)) / 1024)


class MemoryGuard:
    def __init__(self, settings: Settings, reader: Callable[[], Memory] = read_memory,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.settings = settings
        self.reader = reader
        self.sleep = sleep
        # macOS does not hand old swap back quickly, so growth is measured, not the absolute amount.
        self.baseline_swap_gb: float | None = None

    def problem(self, memory: Memory) -> str | None:
        if self.baseline_swap_gb is None or memory.swap_used_gb < self.baseline_swap_gb:
            self.baseline_swap_gb = memory.swap_used_gb
        if memory.free_pct < self.settings.min_free_pct:
            return f"free memory {memory.free_pct}% is under {self.settings.min_free_pct}%"
        growth = memory.swap_used_gb - self.baseline_swap_gb
        if growth > self.settings.max_swap_growth_gb:
            return f"swap grew by {growth:.1f} GB (limit {self.settings.max_swap_growth_gb} GB)"
        return None

    def wait_until_safe(self, unload: Callable[[], None], report: Callable[[str, str], None],
                        stop: Callable[[], bool]) -> bool:
        """Return True when it is safe to call the model, False if asked to stop while waiting."""
        memory = self.reader()
        reason = self.problem(memory)
        if reason is None:
            return True
        report("memory_pause", reason)
        unload()
        while not stop():
            self.sleep(30)
            memory = self.reader()
            if memory.free_pct >= self.settings.resume_free_pct:
                self.baseline_swap_gb = memory.swap_used_gb
                report("memory_resume", f"free memory {memory.free_pct}%")
                return True
        return False
