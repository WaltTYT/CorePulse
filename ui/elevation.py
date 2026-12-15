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


def restart_as_admin() -> bool:
    """以管理员权限重新启动当前程序，返回是否成功拉起进程。"""
    if os.name != "nt":
        return False
    try:
        params = "" if getattr(sys, "frozen", False) else f'"{Path(sys.argv[0]).resolve()}"'
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, os.getcwd(), 1
        )
        return result > 32
    except Exception:
        return False
