import platform

import psutil

from models import CpuMetrics
from .base import MetricsCollector
from .lhm_collector import LhmAgentClient, LhmSnapshot


class CpuCollector(MetricsCollector):
    """采集 CPU 利用率、频率与温度。

    利用率仍由 psutil 采集；名称与温度优先取 LHM 采集助手，psutil 温度传感器
    仅在 Linux 等平台有效。两路都读不到时温度保持 None，不当作 0 处理。
    """

    name = "cpu"

    def __init__(self, per_cpu: bool = False, lhm: LhmAgentClient | None = None) -> None:
        self._per_cpu = per_cpu
        self._lhm = lhm
        self._cpu_name = ""

    @property
    def lhm_notice(self) -> str:
        return self._lhm.notice if self._lhm is not None else ""

    def _detect_name(self) -> str:
        try:
            name = platform.processor()
            if name and not name.lower().startswith("amd64"):
                return name
        except Exception:
            pass
        return ""

    def _psutil_temperature(self) -> float | None:
        try:
            temps = psutil.sensors_temperatures()
        except Exception:
            return None
        for key in ("coretemp", "k10temp", "cpu_thermal"):
            for entry in temps.get(key) or []:
                try:
                    current = float(entry.current)
                except Exception:
                    continue
                if current > 0:
                    return current
        return None

    def collect(self, lhm: LhmSnapshot | None = None) -> CpuMetrics:
        if lhm is None and self._lhm is not None:
            try:
                lhm = self._lhm.sample()
            except Exception:
                lhm = None

        if not self._cpu_name and lhm is not None and lhm.cpu is not None:
            self._cpu_name = lhm.cpu.name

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

        temperature = self._psutil_temperature()
        temperature_sensor = ""
        lhm_load: float | None = None
        if lhm is not None and lhm.cpu is not None:
            lhm_load = lhm.cpu.load.value
            if temperature is None:
                temperature = lhm.cpu.temperature.value
                temperature_sensor = lhm.cpu.temperature.name

        return CpuMetrics(
            name=self._cpu_name or self._detect_name(),
            percent=percent,
            per_core=per_core,
            temperature=temperature,
            freq=freq,
            temperature_sensor=temperature_sensor,
            lhm_load=lhm_load,
        )
