from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.theme import (
    BG_CARD,
    BORDER,
    NEON_CYAN,
    NEON_GREEN,
    NEON_ORANGE,
    NEON_RED,
    TEXT,
    TEXT_DIM,
)


class MetricCard(QWidget):
    """单个指标卡片：标题 + 大号数值 + 霓虹进度条。"""

    def __init__(self, title: str, unit: str = "", maximum: float = 100.0,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._unit = unit
        self._maximum = maximum

        self._title = QLabel(title)
        self._title.setStyleSheet(
            f"font-size: 13px; color: {TEXT_DIM};"
            f"letter-spacing: 1px; font-weight: 600;")
        self._value = QLabel("--")
        self._value.setStyleSheet(
            f"font-size: 34px; font-weight: 700; color: {TEXT};"
            f"letter-spacing: 1px; font-family: 'Segoe UI';")
        self._value.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(8)

        self._bar_frame = QWidget()
        self._bar_frame.setFixedHeight(10)
        _bf = QVBoxLayout(self._bar_frame)
        _bf.setContentsMargins(0, 0, 0, 0)
        _bf.setSpacing(0)
        _bf.addWidget(self._bar)

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)
        v.addWidget(self._title, 0, Qt.AlignmentFlag.AlignLeft)
        v.addWidget(self._value)
        v.addWidget(self._bar_frame)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.setStyleSheet(
            f"MetricCard {{"
            f"  background: {BG_CARD};"
            f"  border: 1px solid {BORDER};"
            f"  border-radius: 10px;"
            f"}}"
            f"MetricCard:hover {{ border: 1px solid {NEON_CYAN}; }}"
        )
        self._accent = NEON_CYAN

    def set_colors(self, ok: str, warn: str, crit: str) -> None:
        self._ok_color = ok
        self._warn_color = warn
        self._crit_color = crit

    def set_metrics(self, value: float, percentage: float | None = None) -> None:
        percent = (value / self._maximum * 100.0) if percentage is None else percentage
        percent = max(0.0, min(100.0, percent))

        self._value.setText(f"{value:.1f}{self._unit}")

        color = self._ok_color
        if percent >= 90:
            color = self._crit_color
        elif percent >= 70:
            color = self._warn_color
        self._accent = color
        self._value.setStyleSheet(
            f"font-size: 34px; font-weight: 700; color: {color};"
            f"letter-spacing: 1px; font-family: 'Segoe UI';"
        )

        self._bar.setValue(int(percent))
        self._bar.setStyleSheet(
            f"QProgressBar {{ background: {BG_CARD}; border-radius: 4px; }}"
            f"QProgressBar::chunk {{"
            f"  background: {color};"
            f"  border-radius: 4px;"
            f"}}"
        )
        self._bar_frame.setStyleSheet(
            f"QWidget {{"
            f"  background: {BG_CARD};"
            f"  border: 1px solid {color};"
            f"  border-color: {color};"
            f"  border-radius: 5px;"
            f"  padding: 1px;"
            f"}}"
        )

    def set_text(self, text: str) -> None:
        self._value.setText(text)
        self._value.setStyleSheet(
            f"font-size: 34px; font-weight: 700; color: {TEXT_DIM};"
            f"letter-spacing: 1px; font-family: 'Segoe UI';")
        self._bar.setValue(0)

    def bind(self, getter) -> None:
        """绑定取值函数，由外部定时刷新时调用。"""
        self._getter = getter

    def refresh(self) -> None:
        if hasattr(self, "_getter") and self._getter:
            try:
                self.set_metrics(self._getter())
            except Exception:
                pass