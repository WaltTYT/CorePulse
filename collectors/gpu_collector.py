from __future__ import annotations

import re

from models import GpuMetrics
from .base import MetricsCollector
from .lhm_collector import LhmAgentClient, LhmGpu, LhmSnapshot

try:
    import pynvml
    HAS_NVML = True
except ImportError:
    HAS_NVML = False

_NAME_NOISE = ("nvidia", "amd", "intel", "corporation", "graphics", "(r)", "(tm)", "®", "™")


def normalize_gpu_name(name: str) -> str:
    text = (name or "").lower()
    for token in _NAME_NOISE:
        text = text.replace(token, "")
    return "".join(text.split())


def _name_tokens(name: str) -> set[str]:
    text = (name or "").lower()
    for token in _NAME_NOISE:
        text = text.replace(token, " ")
    return {part for part in re.split(r"[^0-9a-z]+", text) if part}


def _same_device(lhm_name: str, nvml_name: str) -> bool:
    """型号编号相同才算同一块卡，避免把不同显卡的数据合成一条。"""
    left, right = _name_tokens(lhm_name), _name_tokens(nvml_name)
    left_digits = {token for token in left if any(ch.isdigit() for ch in token)}
    right_digits = {token for token in right if any(ch.isdigit() for ch in token)}
    if left_digits or right_digits:
        return bool(left_digits & right_digits)
    return bool(left & right)


def _combine(lhm: LhmGpu | None, nvml: dict | None) -> GpuMetrics:
    """把同一块显卡的两路数据合成一条记录，逐指标优先采用 LHM 的有效读数。"""
    metric = GpuMetrics(status="no_sensor")
    metric.name = (lhm.name if lhm is not None else "") or (nvml.get("name", "") if nvml else "")

    if lhm is not None and lhm.load.value is not None:
        metric.percent = lhm.load.value
        metric.source = "lhm"
    elif nvml is not None and nvml.get("percent") is not None:
        metric.percent = nvml["percent"]
        metric.source = "nvml"

    if lhm is not None and lhm.temperature.value is not None:
        metric.temperature = lhm.temperature.value
        metric.temperature_sensor = lhm.temperature.name
    elif nvml is not None and nvml.get("temperature") is not None:
        metric.temperature = nvml["temperature"]
        metric.temperature_sensor = "GPU"

    used = lhm.memory_used_mb if lhm is not None else None
    total = lhm.memory_total_mb if lhm is not None else None
    if used is None and nvml is not None:
        used = nvml.get("memory_used_mb")
    if total is None and nvml is not None:
        total = nvml.get("memory_total_mb")
    metric.memory_used_mb = int(used) if used is not None else 0
    metric.memory_total_mb = int(total) if total is not None else 0
    if metric.memory_total_mb > 0:
        metric.memory_percent = round(metric.memory_used_mb / metric.memory_total_mb * 100.0, 1)
    elif nvml is not None and nvml.get("memory_percent") is not None:
        metric.memory_percent = nvml["memory_percent"]

    power = lhm.power_w if lhm is not None else None
    if power is None and nvml is not None:
        power = nvml.get("power_w")
    metric.power_w = power

    if metric.percent is not None or metric.temperature is not None:
        metric.status = "ok"
    return metric


def _match_indices(lhm_gpus: list[LhmGpu], nvml_devices: list[dict]) -> list[int | None]:
    pairs: list[int | None] = [None] * len(lhm_gpus)
    used: set[int] = set()

    for index, gpu in enumerate(lhm_gpus):
        key = normalize_gpu_name(gpu.name)
        if not key:
            continue
        for candidate, device in enumerate(nvml_devices):
            if candidate in used:
                continue
            if normalize_gpu_name(device.get("name", "")) == key:
                pairs[index] = candidate
                used.add(candidate)
                break

    if len(lhm_gpus) == len(nvml_devices):
        remains = [i for i, pair in enumerate(pairs) if pair is None]
        spare = [j for j in range(len(nvml_devices)) if j not in used]
        for index in remains:
            for candidate in spare:
                if candidate in used:
                    continue
                if _same_device(lhm_gpus[index].name, nvml_devices[candidate].get("name", "")):
                    pairs[index] = candidate
                    used.add(candidate)
                    break

    return pairs


def merge_gpu_sources(lhm_gpus: list[LhmGpu], nvml_devices: list[dict]) -> list[GpuMetrics]:
    """按设备名匹配 LHM 与 NVML，匹配不上的保留为独立记录，避免重复计数。"""
    pairs = _match_indices(lhm_gpus, nvml_devices)
    used = {index for index in pairs if index is not None}

    merged: list[GpuMetrics] = []
    for gpu, index in zip(lhm_gpus, pairs):
        merged.append(_combine(gpu, nvml_devices[index] if index is not None else None))
    for index, device in enumerate(nvml_devices):
        if index not in used:
            merged.append(_combine(None, device))
    return merged


class GpuCollector(MetricsCollector):
    """LHM 采集助手为主、NVML 为 NVIDIA 备用，同一设备只产生一条记录。"""

    name = "gpu"

    def __init__(self, lhm: LhmAgentClient | None = None) -> None:
        self._lhm = lhm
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
        if HAS_NVML and self._nvml_ready:
            return True
        return self._lhm is not None and self._lhm.available()

    def _nvml_devices(self) -> list[dict]:
        devices: list[dict] = []
        if not (HAS_NVML and self._nvml_ready):
            return devices

        for handle in self._handles:
            device: dict = {
                "name": "",
                "percent": None,
                "temperature": None,
                "memory_used_mb": None,
                "memory_total_mb": None,
                "memory_percent": None,
                "power_w": None,
            }

            try:
                raw_name = pynvml.nvmlDeviceGetName(handle)
                device["name"] = raw_name.decode() if isinstance(raw_name, bytes) else str(raw_name)
            except Exception:
                pass

            try:
                device["percent"] = float(pynvml.nvmlDeviceGetUtilizationRates(handle).gpu)
            except Exception:
                pass

            try:
                mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
                device["memory_used_mb"] = int(mem.used // (1024 * 1024))
                device["memory_total_mb"] = int(mem.total // (1024 * 1024))
                if device["memory_total_mb"] > 0:
                    device["memory_percent"] = round(
                        device["memory_used_mb"] / device["memory_total_mb"] * 100.0, 1
                    )
            except Exception:
                pass

            try:
                device["temperature"] = float(
                    pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
                )
            except Exception:
                pass

            try:
                device["power_w"] = float(pynvml.nvmlDeviceGetPowerUsage(handle)) / 1000.0
            except Exception:
                pass

            devices.append(device)

        return devices

    def collect(self, lhm: LhmSnapshot | None = None) -> list[GpuMetrics]:
        if lhm is None and self._lhm is not None:
            try:
                lhm = self._lhm.sample()
            except Exception:
                lhm = None
        return merge_gpu_sources(lhm.gpus if lhm is not None else [], self._nvml_devices())

    def shutdown(self) -> None:
        if HAS_NVML and self._nvml_ready:
            try:
                pynvml.nvmlShutdown()
            except Exception:
                pass
