from __future__ import annotations

import threading
import time
from typing import Callable

from collectors import CpuCollector, GpuCollector
from collectors.lhm_collector import STATUS_OK, LhmAgentClient
from models import CpuMetrics, GpuMetrics, Snapshot
from .alert import AlertManager, Thresholds
from .history import HistoryBuffer

SnapshotCallback = Callable[[Snapshot], None]
ErrorCallback = Callable[[str], None]


class MonitorService:
    """调度 CPU/GPU 采集、维护历史缓冲并在每次采样后发出数据与报警。"""

    def __init__(
        self,
        interval_sec: float = 1.0,
        history_size: int = 120,
        thresholds: Thresholds | None = None,
    ) -> None:
        self._interval = interval_sec
        self._lhm = LhmAgentClient()
        self._cpu = CpuCollector(lhm=self._lhm)
        self._gpu = GpuCollector(lhm=self._lhm)
        self.history = HistoryBuffer(maxlen=history_size)
        self.alerts = AlertManager(thresholds)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._snapshot_cbs: list[SnapshotCallback] = []
        self._error_cbs: list[ErrorCallback] = []
        self._last: Snapshot | None = None

    def on_snapshot(self, callback: SnapshotCallback) -> None:
        self._snapshot_cbs.append(callback)

    def on_error(self, callback: ErrorCallback) -> None:
        self._error_cbs.append(callback)

    def set_interval(self, interval_sec: float) -> None:
        self._interval = max(0.2, interval_sec)

    @property
    def last_snapshot(self) -> Snapshot | None:
        return self._last

    @property
    def lhm_notice(self) -> str:
        return self._lhm.notice

    @property
    def lhm_pawnio_missing(self) -> bool:
        """助手在运行、已提权，但缺少 PawnIO 导致读不到 CPU 温度。"""
        snapshot = self._lhm.last
        if snapshot.status != STATUS_OK or snapshot.pawnio:
            return False
        return snapshot.cpu is None or snapshot.cpu.temperature.value is None

    def collect_once(self) -> Snapshot:
        lhm = self._lhm.sample()
        cpu: CpuMetrics = self._cpu.collect(lhm)
        gpus: list[GpuMetrics] = self._gpu.collect(lhm)
        snap = Snapshot(cpu=cpu, gpus=gpus)
        self._last = snap
        self.history.push(snap)
        self.alerts.evaluate(snap)
        for cb in self._snapshot_cbs:
            try:
                cb(snap)
            except Exception:
                pass
        return snap

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.collect_once()
            except Exception as exc:
                for cb in self._error_cbs:
                    try:
                        cb(str(exc))
                    except Exception:
                        pass
            self._stop.wait(self._interval)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        try:
            self._gpu.shutdown()
        except Exception:
            pass
        try:
            self._lhm.close()
        except Exception:
            pass
