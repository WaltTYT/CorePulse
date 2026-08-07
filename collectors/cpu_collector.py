import platform

import psutil

from models import CpuMetrics
from .base import MetricsCollector
from .lhm_collector import LibreHardwareMonitorCollector


class CpuCollector(MetricsCollector):
    """采集 CPU 利用率、频率与温度。

    温度来源优先级：psutil（仅 Linux 有效） -> LibreHardwareMonitor HTTP 服务
    （需用户手动开启）。两者都不可用时降级为 None（UI 显示 N/A）。
    """

    name = "cpu"

    def __init__(self, per_cpu: bool = False) -> None:
        self._per_cpu = per_cpu
        self._lhm = LibreHardwareMonitorCollector()
        self._cpu_name = self._detect_name()

    @property
    def lhm_notice(self) -> str:
        return self._lhm.notice

    def _detect_name(self) -> str:
        try:
            lhm = self._lhm.collect()
            if lhm.cpu_name:
                return lhm.cpu_name
        except Exception:
            pass
        try:
            name = platform.processor()
            if name and not name.lower().startswith("amd64"):
                return name
        except Exception:
            pass
        return ""

    def _temperature(self) -> float | None:
        try:
            temps = psutil.sensors_temperatures()
            core = temps.get("coretemp") or temps.get("k10temp") or []
            if core:
                current = float(core[0].current)
                if current > 0:
                    return current
        except Exception:
            pass

        try:
            return self._lhm.collect().cpu_temperature
        except Exception:
            return None

    def collect(self) -> CpuMetrics:
        try:
            percent = float(psutil.cpu_percent(interval=0.1))
        except Exception:
            percent = 0.0

        per_core: list[float] = []
        try:
            if self._per_cpu:
                per_core = [float(v) for v in psutil.cpu_percent(interval=0.05, percpu=True)]
        except Exception:
            per_core = []

        freq: float | None = None
        try:
            f = psutil.cpu_freq()
            if f is not None:
                freq = float(f.current)
        except Exception:
            freq = None

        return CpuMetrics(
            name=self._cpu_name,
            percent=percent,
            per_core=per_core,
            temperature=self._temperature(),
            freq=freq,
        )