"""How much of the computer SautiNexa uses while it listens. The browser is not included."""

import time
from dataclasses import dataclass

import psutil

MEGABYTE = 1024 * 1024


@dataclass(frozen=True)
class Use:
    cpu_percent: float  # of the whole processor, on average
    memory_mb: int  # the most at any moment
    cores: int
    computer_memory_mb: int


class Meter:
    def __init__(self) -> None:
        self._process = psutil.Process()
        self._cores = psutil.cpu_count() or 1
        self._started = time.monotonic()
        self._used_before = self._used()
        self._most = 0
        self.look()

    def _used(self) -> float:
        times = self._process.cpu_times()
        return times.user + times.system

    def look(self) -> None:
        self._most = max(self._most, self._process.memory_info().rss)

    def read(self) -> Use:
        self.look()
        passed = max(0.001, time.monotonic() - self._started)
        busy = (self._used() - self._used_before) / passed / self._cores
        return Use(
            cpu_percent=round(min(100.0, 100 * busy), 1),
            memory_mb=self._most // MEGABYTE,
            cores=self._cores,
            computer_memory_mb=psutil.virtual_memory().total // MEGABYTE,
        )
