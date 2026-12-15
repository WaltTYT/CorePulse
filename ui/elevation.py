from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path


def is_elevated() -> bool:
    """当前进程是否具有管理员权限。"""
    if os.name != "nt":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _gui_launcher() -> tuple[str, int]:
    """挑选不带控制台窗口的启动方式，返回（可执行文件，窗口显示方式）。"""
    if getattr(sys, "frozen", False):
        return sys.executable, 1

    console_exe = Path(sys.executable)
    windowless_exe = console_exe.with_name("pythonw.exe")
    if windowless_exe.is_file():
        return str(windowless_exe), 1
    return str(console_exe), 0


def restart_as_admin() -> bool:
    """以管理员权限重新启动当前程序，返回是否成功拉起进程。"""
    if os.name != "nt":
        return False
    try:
        exe, show = _gui_launcher()
        params = "" if getattr(sys, "frozen", False) else f'"{Path(sys.argv[0]).resolve()}"'
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", exe, params, os.getcwd(), show
        )
        return result > 32
    except Exception:
        return False


def relaunch() -> bool:
    """以当前权限重新启动程序（已提权时不会再次弹 UAC）。"""
    if os.name != "nt":
        return False
    try:
        exe, show = _gui_launcher()
        params = "" if getattr(sys, "frozen", False) else f'"{Path(sys.argv[0]).resolve()}"'
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "open", exe, params, os.getcwd(), show
        )
        return result > 32
    except Exception:
        return False


def find_pawnio_installer() -> Path | None:
    """查找随包附带的 PawnIO 安装程序。"""
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent.parent
    for candidate in (
        base / "tools" / "PawnIO_setup.exe",
        base / "bag" / "pawnio" / "PawnIO_setup.exe",
    ):
        if candidate.is_file():
            return candidate
    return None
