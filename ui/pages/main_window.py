from __future__ import annotations

import subprocess

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
    QTabWidget,
)

from models import Snapshot
from service.alert import Alert
from service.monitor import MonitorService
from service.settings import Settings, load_settings, save_settings
from ui.elevation import find_pawnio_installer, is_elevated, relaunch, restart_as_admin
from ui.pages import DashboardPage, SettingsPage


class MainWindow(QMainWindow):
    snapshot_ready = Signal(object)
    alert_ready = Signal(object)
    error_ready = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("CorePulse")
        self.setWindowIcon(QApplication.instance().windowIcon())
        self.resize(820, 760)
        self._last_notice = ""
        self._pawnio_proc = None

        self._settings = load_settings()
        self._service = MonitorService(
            interval_sec=self._settings.interval_ms / 1000.0,
            history_size=self._settings.history_size,
        )
        self._configure_thresholds()

        self._tabs = QTabWidget()
        self._dashboard = DashboardPage(history_size=self._settings.history_size)
        self._settings_page = SettingsPage()
        self._settings_page.load_settings(self._settings)
        self._tabs.addTab(self._dashboard, "仪表盘")
        self._tabs.addTab(self._settings_page, "设置")
        self.setCentralWidget(self._tabs)

        self._alerts: list[Alert] = []
        self._alert_count = 0
        self._last_alert_key: tuple | None = None

        self._service.on_snapshot(self._on_snapshot)
        self._service.on_error(self._on_error)
        self._service.alerts.on_alert(self._on_alert)
        self._settings_page.saved.connect(self._on_settings_saved)
        self._settings_page.ignore_changed.connect(self._on_ignore_changed)
        self._dashboard.elevate_requested.connect(self._on_elevate_requested)
        self._dashboard.install_pawnio_requested.connect(self._on_install_pawnio_requested)
        self.snapshot_ready.connect(self._update_ui)
        self.alert_ready.connect(self._on_alert_ui)
        self.error_ready.connect(self._on_error_ui)

        self._ignore_warnings = self._settings.ignore_warnings

        self._init_tray()
        self._service.start()

    def _configure_thresholds(self) -> None:
        from service.alert import Thresholds
        self._service.alerts.update_thresholds(Thresholds(
            cpu_util_warn=self._settings.cpu_util_warn,
            cpu_temp_warn=self._settings.cpu_temp_warn,
            cpu_temp_crit=self._settings.cpu_temp_crit,
            gpu_util_warn=self._settings.gpu_util_warn,
            gpu_temp_warn=self._settings.gpu_temp_warn,
            gpu_temp_crit=self._settings.gpu_temp_crit,
        ))

    def _on_snapshot(self, snap: Snapshot) -> None:
        self.snapshot_ready.emit(snap)

    def _update_ui(self, snap: Snapshot) -> None:
        self._dashboard.update_snapshot(snap)

        notice = self._service.lhm_notice
        self._dashboard.set_notice(
            notice, not is_elevated(), self._service.lhm_pawnio_missing
        )
        if snap.cpu.temperature is None and notice and notice != self._last_notice:
            self._last_notice = notice
            self._tray.showMessage(
                "CorePulse", notice, QSystemTrayIcon.MessageIcon.Information, 6000
            )
        gpu_percent = snap.gpus[0].percent if snap.gpus else None
        if gpu_percent is not None:
            self.setWindowTitle(f"CorePulse - CPU {snap.cpu.percent:.0f}%  GPU {gpu_percent:.0f}%")
        else:
            self.setWindowTitle(f"CorePulse - CPU {snap.cpu.percent:.0f}%")

    def _on_error(self, message: str) -> None:
        self.error_ready.emit(message)

    def _on_alert(self, alert: Alert) -> None:
        self.alert_ready.emit(alert)

    def _on_error_ui(self, message: str) -> None:
        self._tray.showMessage("CorePulse 采集异常", message[:200],
                               QSystemTrayIcon.MessageIcon.Warning, 3000)

    def _on_alert_ui(self, alert: Alert) -> None:
        key = (alert.source, alert.metric, alert.level)
        if key == self._last_alert_key:
            return
        self._last_alert_key = key

        self._alert_count += 1
        self._alerts.append(alert)
        if len(self._alerts) > 100:
            self._alerts.pop(0)

        if self._ignore_warnings:
            return

        self._tray.showMessage(
            f"CorePulse {alert.level.upper()}",
            alert.message,
            QSystemTrayIcon.MessageIcon.Warning,
            5000,
        )

        if alert.level == "crit":
            QMessageBox.warning(self, f"CorePulse {alert.level.upper()}", alert.message)

    def _on_ignore_changed(self, checked: bool) -> None:
        self._ignore_warnings = checked
        self._settings.ignore_warnings = checked
        self._last_alert_key = None

    def _init_tray(self) -> None:
        self._tray = QSystemTrayIcon(self)
        icon = self.windowIcon()
        if icon.isNull():
            icon = QApplication.instance().windowIcon()
        if icon.isNull():
            icon = QIcon.fromTheme("utilities-system-monitor")
        if icon.isNull():
            icon = self.style().standardIcon(self.style().StandardPixmap.SP_ComputerIcon)
        self._tray.setIcon(icon)
        self._tray.setToolTip("CorePulse")

        menu = QMenu()
        menu.addAction("显示", self.showNormal)
        menu.addAction("退出", self.quit_app)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def _on_settings_saved(self, settings: Settings) -> None:
        self._settings = settings
        save_settings(settings)
        self._service.set_interval(settings.interval_ms / 1000.0)
        self._configure_thresholds()

    def _on_elevate_requested(self) -> None:
        if restart_as_admin():
            self._quitting = True
            self._service.stop()
            self._tray.hide()
            QApplication.instance().quit()
            return
        QMessageBox.information(
            self, "CorePulse", "未能获取管理员权限，可稍后手动以管理员身份运行本程序。"
        )

    def _on_install_pawnio_requested(self) -> None:
        installer = find_pawnio_installer()
        if installer is None:
            QMessageBox.information(
                self, "CorePulse", "未找到随包附带的 PawnIO 安装程序。"
            )
            return
        self._pawnio_proc = subprocess.Popen([str(installer)])
        self._pawnio_timer = QTimer(self)
        self._pawnio_timer.setInterval(1000)
        self._pawnio_timer.timeout.connect(self._check_pawnio_install)
        self._pawnio_timer.start()

    def _check_pawnio_install(self) -> None:
        if self._pawnio_proc is None or self._pawnio_proc.poll() is None:
            return
        self._pawnio_timer.stop()
        self._pawnio_proc = None
        if relaunch():
            self.quit_app()

    def quit_app(self) -> None:
        self._quitting = True
        self._service.stop()
        self._tray.hide()
        QApplication.instance().quit()

    def closeEvent(self, event: QCloseEvent) -> None:
        if getattr(self, "_quitting", False):
            event.accept()
            return
        self._service.stop()
        if self._tray.isVisible():
            event.ignore()
            self.hide()
            self._tray.showMessage("CorePulse", "已最小化到系统托盘", QSystemTrayIcon.MessageIcon.Information, 2000)
        else:
            event.accept()
