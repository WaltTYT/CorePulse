from __future__ import annotations

import ctypes
import os
import re
import socket
import sys
import threading
import time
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


PORT = 8085


def _parse_float(text: str) -> float | None:
    """从形如 '62.0 °C' / '10.8 %' / '0.0' 的文本里取出第一个数值。"""
    if text is None:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", str(text))
    return float(m.group()) if m else None


def _port_open(timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", _PORT), timeout=timeout):
            return True
    except Exception:
        return False


def _walk(node: dict, reading: LhmReading,
          hw_cpu: bool = False, hw_gpu: bool = False,
          temp_group: bool = False, load_group: bool = False) -> None:
    """递归遍历树形 data.json。"""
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


def _bundled_lhm_exe() -> str:
    """定位随程序分发的 LibreHardwareMonitor.exe。"""
    base = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else __file__)
    for d in ("lhm", "LibreHardwareMonitor"):
        exe = os.path.join(base, d, "LibreHardwareMonitor.exe")
        if os.path.isfile(exe):
            return exe
    return ""


def _run_as_admin(exe: str) -> bool:
    """以管理员权限启动程序（弹出 UAC 确认）。"""
    try:
        return ctypes.windll.shell32.ShellExecuteW(
            None, "runas", exe, "", os.path.dirname(exe), 1
        ) > 32
    except Exception:
        return False


class LibreHardwareMonitorCollector(MetricsCollector):
    """通过 LibreHardwareMonitor 远程 Web 服务读取 CPU/GPU 温度与负载。

    LHM 没有命令行开启 Remote Web Server 的开关（需 GUI 手动点一次），
    因此程序会在监听端口未就绪时自动以管理员身份启动捆绑的 LHM，并在
    notice 中提示用户后续点击一次 Options -> Remote Web Server -> Run。
    """

    name = "lhm"

    def __init__(self, host: str = "127.0.0.1", port: int = 8085, timeout: float = 2.0) -> None:
        global _PORT
        _PORT = port
        self._url = f"http://{host}:{port}/data.json"
        self._timeout = timeout
        self._auto_started = False
        self.notice = ""

    def available(self) -> bool:
        return _port_open()

    def _try_auto_start(self) -> None:
        """检测到端口未开时，自动启动捆绑的 LHM 并给出引导提示。

        启动与等待放到后台线程，避免阻塞采集循环。
        """
        self._auto_started = True
        threading.Thread(target=self._launch_and_wait, daemon=True).start()

    def _launch_and_wait(self) -> None:
        exe = _bundled_lhm_exe()
        if not exe:
            self.notice = "未找到捆绑的 LibreHardwareMonitor，无法自动启动"
            return
        _run_as_admin(exe)
        for _ in range(24):
            time.sleep(0.5)
            if _port_open():
                self.notice = "LibreHardwareMonitor 已就绪"
                return
        self.notice = (
            "已启动 LibreHardwareMonitor，请在其中点击 "
            "Options -> Remote Web Server -> Run 以开启温度数据"
        )

    def collect(self) -> LhmReading:
        reading = LhmReading()
        if not _port_open():
            if not self._auto_started:
                self._try_auto_start()
            return reading

        try:
            resp = requests.get(self._url, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
        except Exception:
            return reading
        _walk(data, reading)
        return reading