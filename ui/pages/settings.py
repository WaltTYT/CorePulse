from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from service.settings import Settings


class SettingsPage(QWidget):
    """设置页：采样间隔与各阈值，保存后发信号。"""

    saved = Signal(object)
    ignore_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._interval = QDoubleSpinBox()
        self._interval.setRange(0.2, 60.0)
        self._interval.setSingleStep(0.2)
        self._interval.setSuffix(" s")

        self._cpu_util_warn = QDoubleSpinBox()
        self._cpu_temp_warn = QDoubleSpinBox()
        self._cpu_temp_crit = QDoubleSpinBox()
        self._gpu_util_warn = QDoubleSpinBox()
        self._gpu_temp_warn = QDoubleSpinBox()
        self._gpu_temp_crit = QDoubleSpinBox()

        for box in (self._cpu_util_warn, self._cpu_temp_warn, self._cpu_temp_crit,
                    self._gpu_util_warn, self._gpu_temp_warn, self._gpu_temp_crit):
            box.setRange(0.0, 150.0)
            box.setSuffix("")
            box.setDecimals(0)

        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("采样间隔", self._interval)
        form.addRow("CPU 利用率告警 (%)", self._cpu_util_warn)
        form.addRow("CPU 温度告警 (°C)", self._cpu_temp_warn)
        form.addRow("CPU 温度严重 (°C)", self._cpu_temp_crit)
        form.addRow("GPU 利用率告警 (%)", self._gpu_util_warn)
        form.addRow("GPU 温度告警 (°C)", self._gpu_temp_warn)
        form.addRow("GPU 温度严重 (°C)", self._gpu_temp_crit)

        self._save = QPushButton("保存设置")
        self._save.clicked.connect(self._on_save)

        self._ignore = QPushButton("忽略警告")
        self._ignore.setCheckable(True)
        self._ignore.setStyleSheet(
            "QPushButton { color: #ffd600; }"
            "QPushButton:checked { background: #2a3f6e; color: #00e5ff; border: 1px solid #00e5ff; }"
        )
        self._ignore.toggled.connect(self._on_ignore_toggled)

        self._status = QLabel("")
        self._status.setStyleSheet("color: #00e676;")

        row = QHBoxLayout()
        row.addWidget(self._save)
        row.addWidget(self._ignore)
        row.addWidget(self._status)
        row.addStretch(1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(15)
        lay.addLayout(form)
        lay.addLayout(row)
        lay.addStretch(1)

    def load_settings(self, settings: Settings) -> None:
        self._interval.setValue(settings.interval_ms / 1000.0)
        self._cpu_util_warn.setValue(settings.cpu_util_warn)
        self._cpu_temp_warn.setValue(settings.cpu_temp_warn)
        self._cpu_temp_crit.setValue(settings.cpu_temp_crit)
        self._gpu_util_warn.setValue(settings.gpu_util_warn)
        self._gpu_temp_warn.setValue(settings.gpu_temp_warn)
        self._gpu_temp_crit.setValue(settings.gpu_temp_crit)
        self._ignore.setChecked(settings.ignore_warnings)
        self._ignore.setText("忽略警告(已开启)" if settings.ignore_warnings else "忽略警告")

    def _on_ignore_toggled(self, checked: bool) -> None:
        self._ignore.setText("忽略警告(已开启)" if checked else "忽略警告")
        self.ignore_changed.emit(checked)

    def _on_save(self) -> None:
        s = Settings(
            interval_ms=int(self._interval.value() * 1000),
            ignore_warnings=self._ignore.isChecked(),
            cpu_util_warn=self._cpu_util_warn.value(),
            cpu_temp_warn=self._cpu_temp_warn.value(),
            cpu_temp_crit=self._cpu_temp_crit.value(),
            gpu_util_warn=self._gpu_util_warn.value(),
            gpu_temp_warn=self._gpu_temp_warn.value(),
            gpu_temp_crit=self._gpu_temp_crit.value(),
        )
        self.saved.emit(s)
        self._status.setText("已保存")
        self._status_timer_ = None

    def clear_status(self) -> None:
        self._status.setText("")