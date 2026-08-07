from __future__ import annotations

import re
from dataclasses import dataclass

import requests

from .base import MetricsCollector


@dataclass
class LhmReading:
    cpu_name: str | None = None
    cpu_temperature: float | None = None
    cpu_load: float | None = None
    gpu_temperature: float | None = None
    gpu_load: float | None = None


def _parse_float(text: str) -> float | None:
    """从形如 '62.0 °C' / '10.8 %' / '0.0' 的文本里取出第一个数值。"""
    if text is None:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(text))
    return float(m.group()) if m else None


def _walk(node: dict, reading: LhmReading,
          hw_cpu: bool = False, hw_gpu: bool = False,
          temp_group: bool = False, load_group: bool = False) -> None:
    """递归遍历树形 data.json。

    hw_cpu/hw_gpu: 当前是否处于 CPU / GPU 硬件子树（依 HardwareId 判定）。
    temp_group/load_group: 当前是否处于 Temperatures / Load 传感器分组。
    """
    text = (node.get("Text") or "").lower()
    value = node.get("Value")
    children = node.get("Children")
    hw_id = node.get("HardwareId") or ""

    if "/intelcpu" in hw_id or "/amdcpu" in hw_id:
        hw_cpu, hw_gpu = True, False
        if reading.cpu_name is None and node.get("Text"):
            reading.cpu_name = str(node.get("Text")).strip()
    elif "/gpu" in hw_id:
        hw_cpu, hw_gpu = False, True

    if text == "temperatures":
        temp_group, load_group = True, False
    elif text == "load":
        load_group, temp_group = True, False

    num = _parse_float(value)
    if num is not None:
        if hw_cpu and temp_group and reading.cpu_temperature is None:
            reading.cpu_temperature = num
        if hw_gpu and temp_group and reading.gpu_temperature is None:
            reading.gpu_temperature = num
        if hw_cpu and load_group and reading.cpu_load is None:
            reading.cpu_load = num
        if hw_gpu and load_group and reading.gpu_load is None:
            reading.gpu_load = num

    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                _walk(child, reading, hw_cpu, hw_gpu, temp_group, load_group)


class LibreHardwareMonitorCollector(MetricsCollector):
    """通过 LibreHardwareMonitor 远程 Web 服务读取 CPU/GPU 温度与负载。

    需先用管理员运行 LibreHardwareMonitor.exe 并开启
    Options -> Remote Web Server -> Run（默认端口 8085）。
    新版 LHM 的 /data.json 为树形结构，这里递归解析叶节点 Text/Value。
    """

    name = "lhm"

    def __init__(self, host: str = "127.0.0.1", port: int = 8085, timeout: float = 2.0) -> None:
        self._url = f"http://{host}:{port}/data.json"
        self._timeout = timeout

    def available(self) -> bool:
        try:
            requests.get(self._url, timeout=self._timeout)
            return True
        except Exception:
            return False

    def collect(self) -> LhmReading:
        reading = LhmReading()
        try:
            resp = requests.get(self._url, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
        except Exception:
            return reading

        _walk(data, reading)
        return reading