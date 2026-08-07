from __future__ import annotations

from models import GpuMetrics
from .base import MetricsCollector

try:
    import pynvml
    HAS_NVML = True
except ImportError:
    HAS_NVML = False


class GpuCollector(MetricsCollector):
    """基于 pynvml 采集 NVIDIA GPU 利用率 / 温度 / 显存 / 功耗。

    无 NVIDIA 显卡或驱动不可用时 available() 返回 False，UI 显示 N/A。
    """

    name = "gpu"

    def __init__(self) -> None:
        self._handles: list = []
        self._nvml_ready = False
        if HAS_NVML:
            try:
                pynvml.nvmlInit()
                count = pynvml.nvmlDeviceGetCount()
                self._handles = [pynvml.nvmlDeviceGetHandleByIndex(i) for i in range(count)]
                self._nvml_ready = True
            except Exception:
                self._nvml_ready = False
                try:
                    pynvml.nvmlShutdown()
                except Exception:
                    pass

    def available(self) -> bool:
        return HAS_NVML and self._nvml_ready and len(self._handles) > 0

    def collect(self) -> list[GpuMetrics]:
        if not self.available():
            return []

        result: list[GpuMetrics] = []
        try:
            for handle in self._handles:
                m = GpuMetrics()

                try:
                    m.name = pynvml.nvmlDeviceGetName(handle).decode() if isinstance(
                        pynvml.nvmlDeviceGetName(handle), bytes
                    ) else str(pynvml.nvmlDeviceGetName(handle))
                except Exception:
                    pass

                try:
                    util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                    m.percent = float(util.gpu)
                except Exception:
                    m.percent = 0.0

                try:
                    mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
                    m.memory_used_mb = int(mem.used // (1024 * 1024))
                    m.memory_total_mb = int(mem.total // (1024 * 1024))
                    if m.memory_total_mb > 0:
                        m.memory_percent = round(m.memory_used_mb / m.memory_total_mb * 100.0, 1)
                except Exception:
                    pass

                try:
                    temp = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                    m.temperature = float(temp)
                except Exception:
                    m.temperature = None

                try:
                    p = pynvml.nvmlDeviceGetPowerUsage(handle)
                    m.power_w = float(p) / 1000.0
                except Exception:
                    m.power_w = None

                result.append(m)
        except Exception:
            pass

        return result

    def shutdown(self) -> None:
        if HAS_NVML and self._nvml_ready:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass