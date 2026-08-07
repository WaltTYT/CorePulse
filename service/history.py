from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from models import Snapshot


@dataclass
class HistoryEntry:
    cpu_percent: float
    cpu_temp: float | None
    gpu_percent: float | None
    gpu_temp: float | None
    gpu_mem_percent: float | None


class HistoryBuffer:
    """环形历史缓冲：分别维护 CPU/GPU 温度与利用率序列，供曲线展示。"""

    def __init__(self, maxlen: int = 120) -> None:
        self._maxlen = maxlen
        self._cpu_percent: deque[float] = deque(maxlen=maxlen)
        self._cpu_temp: deque[float | None] = deque(maxlen=maxlen)
        self._gpu_percent: deque[float] = deque(maxlen=maxlen)
        self._gpu_temp: deque[float | None] = deque(maxlen=maxlen)
        self._gpu_mem_percent: deque[float] = deque(maxlen=maxlen)

    def clear(self) -> None:
        self._cpu_percent.clear()
        self._cpu_temp.clear()
        self._gpu_percent.clear()
        self._gpu_temp.clear()
        self._gpu_mem_percent.clear()

    def push(self, snap: Snapshot) -> None:
        gpu = snap.gpus[0] if snap.gpus else None
        self._cpu_percent.append(snap.cpu.percent)
        self._cpu_temp.append(snap.cpu.temperature)
        self._gpu_percent.append(float(gpu.percent) if gpu else 0.0)
        self._gpu_temp.append(gpu.temperature if gpu else None)
        self._gpu_mem_percent.append(gpu.memory_percent if gpu else None)

    def as_history_entry(self) -> HistoryEntry:
        return HistoryEntry(
            cpu_percent=self._cpu_percent[-1] if self._cpu_percent else 0.0,
            cpu_temp=self._cpu_temp[-1] if self._cpu_temp else None,
            gpu_percent=self._gpu_percent[-1] if self._gpu_percent else 0.0,
            gpu_temp=self._gpu_temp[-1] if self._gpu_temp else None,
            gpu_mem_percent=self._gpu_mem_percent[-1] if self._gpu_mem_percent else None,
        )

    def series(self) -> dict[str, list]:
        return {
            "cpu_percent": list(self._cpu_percent),
            "cpu_temp": list(self._cpu_temp),
            "gpu_percent": list(self._gpu_percent),
            "gpu_temp": list(self._gpu_temp),
            "gpu_mem_percent": [v if v is not None else 0.0 for v in self._gpu_mem_percent],
        }