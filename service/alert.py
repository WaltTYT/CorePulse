from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from models import Snapshot


@dataclass
class Alert:
    level: str
    source: str
    metric: str
    value: float | None
    threshold: float
    message: str


AlertCallback = Callable[[Alert], None]


@dataclass
class Thresholds:
    cpu_util_warn: float = 85.0
    cpu_temp_warn: float = 80.0
    cpu_temp_crit: float = 85.0
    gpu_util_warn: float = 90.0
    gpu_temp_warn: float = 80.0
    gpu_temp_crit: float = 90.0


class AlertManager:
    """阈值报警判断。level 有 warn / crit 两级。"""

    def __init__(self, thresholds: Thresholds | None = None) -> None:
        self._thresholds = thresholds or Thresholds()
        self._callbacks: list[AlertCallback] = []

    def on_alert(self, callback: AlertCallback) -> None:
        self._callbacks.append(callback)

    def update_thresholds(self, thresholds: Thresholds) -> None:
        self._thresholds = thresholds

    def _emit(self, alert: Alert) -> None:
        for cb in self._callbacks:
            try:
                cb(alert)
            except Exception:
                pass

    def evaluate(self, snap: Snapshot) -> list[Alert]:
        alerts: list[Alert] = []
        t = self._thresholds

        if snap.cpu.percent >= t.cpu_util_warn:
            alerts.append(Alert("warn", "cpu", "usage", snap.cpu.percent, t.cpu_util_warn,
                                f"CPU 利用率 {snap.cpu.percent:.1f}% 超过 {t.cpu_util_warn:.0f}%"))

        if snap.cpu.temperature is not None:
            if snap.cpu.temperature >= t.cpu_temp_crit:
                alerts.append(Alert("crit", "cpu", "temperature", snap.cpu.temperature,
                                    t.cpu_temp_crit, f"CPU 温度 {snap.cpu.temperature:.1f}°C 超过 {t.cpu_temp_crit:.0f}°C"))
            elif snap.cpu.temperature >= t.cpu_temp_warn:
                alerts.append(Alert("warn", "cpu", "temperature", snap.cpu.temperature,
                                    t.cpu_temp_warn, f"CPU 温度 {snap.cpu.temperature:.1f}°C 超过 {t.cpu_temp_warn:.0f}°C"))

        for gpu in snap.gpus:
            if gpu.percent is not None and gpu.percent >= t.gpu_util_warn:
                alerts.append(Alert("warn", "gpu", "usage", gpu.percent, t.gpu_util_warn,
                                    f"GPU({gpu.name}) 利用率 {gpu.percent:.1f}% 超过 {t.gpu_util_warn:.0f}%"))
            if gpu.temperature is not None:
                if gpu.temperature >= t.gpu_temp_crit:
                    alerts.append(Alert("crit", "gpu", "temperature", gpu.temperature,
                                        t.gpu_temp_crit, f"GPU({gpu.name}) 温度 {gpu.temperature:.1f}°C 超过 {t.gpu_temp_crit:.0f}°C"))
                elif gpu.temperature >= t.gpu_temp_warn:
                    alerts.append(Alert("warn", "gpu", "temperature", gpu.temperature,
                                        t.gpu_temp_warn, f"GPU({gpu.name}) 温度 {gpu.temperature:.1f}°C 超过 {t.gpu_temp_warn:.0f}°C"))

        for alert in alerts:
            self._emit(alert)
        return alerts