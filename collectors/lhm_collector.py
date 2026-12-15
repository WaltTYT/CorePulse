from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

PIPE_NAME = "CorePulse.LhmAgent"
CREATE_NO_WINDOW = 0x08000000

PROJECT_ROOT = Path(__file__).resolve().parent.parent

STATUS_OK = "ok"
STATUS_NO_SENSOR = "no_sensor"
STATUS_ERROR = "error"
STATUS_TIMEOUT = "timeout"
STATUS_UNAVAILABLE = "unavailable"


@dataclass
class LhmSensor:
    value: float | None = None
    name: str = ""


@dataclass
class LhmCpu:
    name: str = ""
    status: str = STATUS_UNAVAILABLE
    temperature: LhmSensor = field(default_factory=LhmSensor)
    load: LhmSensor = field(default_factory=LhmSensor)


@dataclass
class LhmGpu:
    identifier: str = ""
    name: str = ""
    vendor: str = ""
    status: str = STATUS_UNAVAILABLE
    load: LhmSensor = field(default_factory=LhmSensor)
    temperature: LhmSensor = field(default_factory=LhmSensor)
    temperatures: list[LhmSensor] = field(default_factory=list)
    memory_used_mb: int | None = None
    memory_total_mb: int | None = None
    power_w: float | None = None
    fan_rpm: float | None = None


@dataclass
class LhmSnapshot:
    status: str = STATUS_UNAVAILABLE
    message: str = ""
    elevated: bool = False
    pawnio: bool = False
    timestamp: str = ""
    cpu: LhmCpu | None = None
    gpus: list[LhmGpu] = field(default_factory=list)


def _to_float(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: object) -> int | None:
    number = _to_float(value)
    return int(round(number)) if number is not None else None


def _parse_sensor(node: object) -> LhmSensor:
    if not isinstance(node, dict):
        return LhmSensor()
    name = node.get("name")
    return LhmSensor(
        value=_to_float(node.get("value")),
        name=name if isinstance(name, str) else "",
    )


def parse_snapshot(data: object) -> LhmSnapshot:
    """把助手返回的 JSON 转成快照，缺失字段保持 None 而不是 0。"""
    if not isinstance(data, dict):
        return LhmSnapshot(status=STATUS_ERROR, message="助手返回的数据格式不正确")

    snapshot_type = data.get("type")
    if snapshot_type == "error":
        message = data.get("message")
        return LhmSnapshot(
            status=str(data.get("status") or STATUS_ERROR),
            message=message if isinstance(message, str) and message else "LHM 采集助手读取失败",
        )

    snapshot = LhmSnapshot(
        status=str(data.get("status") or STATUS_OK),
        message=str(data.get("message") or ""),
        elevated=bool(data.get("elevated")),
        pawnio=bool(data.get("pawnIo")),
        timestamp=str(data.get("timestamp") or ""),
    )

    cpu_node = data.get("cpu")
    if isinstance(cpu_node, dict):
        name = cpu_node.get("name")
        snapshot.cpu = LhmCpu(
            name=name if isinstance(name, str) else "",
            status=str(cpu_node.get("status") or STATUS_UNAVAILABLE),
            temperature=_parse_sensor(cpu_node.get("temperature")),
            load=_parse_sensor(cpu_node.get("load")),
        )

    gpus_node = data.get("gpus")
    if isinstance(gpus_node, list):
        for node in gpus_node:
            if not isinstance(node, dict):
                continue
            temperatures = [
                _parse_sensor(item) for item in node.get("temperatures") or []
                if isinstance(item, dict)
            ]
            snapshot.gpus.append(LhmGpu(
                identifier=str(node.get("identifier") or ""),
                name=str(node.get("name") or ""),
                vendor=str(node.get("vendor") or ""),
                status=str(node.get("status") or STATUS_UNAVAILABLE),
                load=_parse_sensor(node.get("load")),
                temperature=_parse_sensor(node.get("temperature")),
                temperatures=temperatures,
                memory_used_mb=_to_int(node.get("memoryUsedMb")),
                memory_total_mb=_to_int(node.get("memoryTotalMb")),
                power_w=_to_float(node.get("powerW")),
                fan_rpm=_to_float(node.get("fanRpm")),
            ))

    return snapshot


def _candidate_dirs() -> list[Path]:
    roots = [PROJECT_ROOT]
    if getattr(sys, "frozen", False):
        roots.insert(0, Path(sys.executable).resolve().parent)

    dirs: list[Path] = []
    for root in roots:
        dirs.append(root)
        dirs.append(root / "agent")
        for config in ("Release", "Debug"):
            base = root / "helper" / "CorePulse.Agent" / "bin" / config / "net8.0"
            dirs.append(base)
            dirs.append(base / "win-x64" / "publish")
    return dirs


def find_agent() -> tuple[str, Path] | None:
    """返回（启动方式, 助手路径）：exe 优先，其次需要 dotnet 运行的 dll。"""
    dirs = _candidate_dirs()
    for directory in dirs:
        exe = directory / "CorePulse.Agent.exe"
        if exe.is_file():
            return "exe", exe
    for directory in dirs:
        dll = directory / "CorePulse.Agent.dll"
        if dll.is_file():
            return "dll", dll
    return None


def _find_dotnet() -> str | None:
    found = shutil.which("dotnet")
    if found:
        return found
    fallback = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "dotnet" / "dotnet.exe"
    return str(fallback) if fallback.is_file() else None


class LhmAgentClient:
    """与无界面 LHM 采集助手通信的客户端。

    助手由本进程按需启动，通过命名管道收发 JSON；每次采样复用同一会话，
    助手退出时发送 shutdown。读取失败、超时、未启动都返回明确状态，不用 0 冒充读数。
    """

    def __init__(
        self,
        pipe_name: str | None = None,
        request_timeout: float = 3.0,
        connect_timeout: float = 10.0,
        retry_interval: float = 5.0,
    ) -> None:
        self._pipe_name = pipe_name or f"{PIPE_NAME}.{os.getpid()}"
        self._pipe_path = rf"\\.\pipe\{self._pipe_name}"
        self._request_timeout = request_timeout
        self._connect_timeout = connect_timeout
        self._retry_interval = retry_interval
        self._lock = threading.RLock()
        self._proc: subprocess.Popen | None = None
        self._pipe: io.FileIO | None = None
        self._stream: io.BufferedReader | None = None
        self._next_retry = 0.0
        self._last = LhmSnapshot(status=STATUS_UNAVAILABLE, message="LHM 采集助手尚未启动")
        self.notice = ""

    @property
    def last(self) -> LhmSnapshot:
        return self._last

    def available(self) -> bool:
        return self._pipe is not None and self._alive()

    def sample(self) -> LhmSnapshot:
        with self._lock:
            if not self._ensure_running():
                return self._record(LhmSnapshot(
                    status=STATUS_UNAVAILABLE,
                    message=self.notice or "LHM 采集助手不可用",
                ))

            try:
                self._pipe.write(b'{"cmd":"sample"}\n')
            except Exception:
                self._drop(kill=True)
                return self._record(LhmSnapshot(
                    status=STATUS_UNAVAILABLE,
                    message="与 LHM 采集助手的连接已断开",
                ))

            line = self._read_line(self._request_timeout)
            if line is None:
                self._drop(kill=True)
                return self._record(LhmSnapshot(
                    status=STATUS_TIMEOUT,
                    message=f"LHM 采集助手 {self._request_timeout:.0f} 秒内没有返回数据",
                ))

            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                return self._record(LhmSnapshot(
                    status=STATUS_ERROR,
                    message="LHM 采集助手返回了无法解析的数据",
                ))

            snapshot = parse_snapshot(data)
            cpu_temperature_missing = snapshot.cpu is None or snapshot.cpu.temperature.value is None
            if snapshot.status == STATUS_OK and not snapshot.elevated and cpu_temperature_missing:
                self.notice = (
                    "未以管理员权限启动，CPU 温度等传感器可能不可用；"
                    "需要时请用管理员权限运行 CorePulse"
                )
            elif snapshot.status == STATUS_OK and not snapshot.pawnio and cpu_temperature_missing:
                self.notice = (
                    "未检测到 PawnIO 驱动，CPU 温度不可用；"
                    "请先安装 PawnIO（https://pawnio.eu/）后重启 CorePulse"
                )
            elif snapshot.message:
                self.notice = snapshot.message
            else:
                self.notice = ""
            return self._record(snapshot)

    def close(self) -> None:
        with self._lock:
            if self._pipe is not None:
                try:
                    self._pipe.write(b'{"cmd":"shutdown"}\n')
                except Exception:
                    pass
                self._read_line(1.0)
            self._drop()
            self._terminate()

    def _record(self, snapshot: LhmSnapshot) -> LhmSnapshot:
        self._last = snapshot
        return snapshot

    def _alive(self) -> bool:
        return (
            self._proc is not None
            and self._proc.poll() is None
            and self._pipe is not None
            and not self._pipe.closed
        )

    def _ensure_running(self) -> bool:
        if self._pipe is not None:
            if self._alive():
                return True
            self._drop()

        now = time.monotonic()
        if now < self._next_retry:
            return False
        self._next_retry = now + self._retry_interval
        return self._launch()

    def _launch(self) -> bool:
        agent = find_agent()
        if agent is None:
            self.notice = "未找到 LHM 采集助手，请先执行 dotnet publish helper/CorePulse.Agent"
            return False

        kind, path = agent
        if kind == "exe":
            command = [str(path), self._pipe_name]
        else:
            dotnet = _find_dotnet()
            if dotnet is None:
                self.notice = "未找到 .NET 运行时（dotnet），无法启动 LHM 采集助手"
                return False
            command = [dotnet, str(path), self._pipe_name]

        try:
            self._proc = subprocess.Popen(
                command,
                cwd=str(path.parent),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except OSError as exc:
            self.notice = f"无法启动 LHM 采集助手：{exc}"
            self._proc = None
            return False

        deadline = time.monotonic() + self._connect_timeout
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                self.notice = f"LHM 采集助手启动后立即退出（代码 {self._proc.returncode}）"
                self._proc = None
                return False
            try:
                self._pipe = open(self._pipe_path, "r+b", buffering=0)
            except OSError:
                time.sleep(0.1)
                continue

            self._stream = io.BufferedReader(self._pipe)
            self.notice = ""
            return True

        self.notice = "连接 LHM 采集助手超时"
        self._terminate()
        return False

    def _read_line(self, timeout: float) -> str | None:
        stream = self._stream
        if stream is None:
            return None

        holder: dict[str, bytes | None] = {"line": None}

        def _worker() -> None:
            try:
                holder["line"] = stream.readline()
            except Exception:
                holder["line"] = None

        worker = threading.Thread(target=_worker, daemon=True)
        worker.start()
        worker.join(timeout)
        if worker.is_alive():
            return None

        line = holder["line"]
        if not line:
            return None
        return line.decode("utf-8", errors="replace").strip()

    def _drop(self, kill: bool = False) -> None:
        if kill:
            self._terminate()

        stream, self._stream = self._stream, None
        pipe, self._pipe = self._pipe, None

        for handle in (stream, pipe):
            if handle is not None:
                try:
                    handle.close()
                except Exception:
                    pass

    def _terminate(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        try:
            proc.wait(timeout=2.0)
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=2.0)
            except Exception:
                pass
