from __future__ import annotations

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from ui.elevation import is_elevated, restart_as_admin
from ui.pages.main_window import MainWindow
from ui.theme import apply_theme, icon_path


def _relaunched_as_admin() -> bool:
    """未提权时请求以管理员身份重启，成功则交给新实例运行。"""
    if is_elevated():
        return False
    return restart_as_admin()


def main() -> int:
    if _relaunched_as_admin():
        return 0

    app = QApplication(sys.argv)
    app.setApplicationName("CorePulse")
    app.setQuitOnLastWindowClosed(False)
    apply_theme(app)

    icon = QIcon(str(icon_path()))
    if not icon.isNull():
        app.setWindowIcon(icon)

    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
