from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.theme import BG_CARD, BORDER, NEON_CYAN, TEXT, TEXT_DIM


def _fallback(color: str) -> QColor:
    c = QColor(color)
    c.setAlpha(120)
    return c


class Gauge(QWidget):
    """汽车仪表盘风格的扇形测速盘：标题 + 弧线进度 + 指针 + 数值。"""

    def __init__(self, title: str, unit: str = "", maximum: float = 100.0,
                 accent: str = NEON_CYAN, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._unit = unit
        self._maximum = maximum
        self._accent = accent
        self._value: float | None = None
        self._ok_color = accent
        self._warn_color = "#ffd600"
        self._crit_color = "#ff4d6d"

        self._title = QLabel(title)
        self._title.setStyleSheet(
            f"font-size: 13px; color: {TEXT_DIM};"
            f"letter-spacing: 1px; font-weight: 600;")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._value_label = QLabel("--")
        self._value_label.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {TEXT};"
            f"font-family: 'Segoe UI';")
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(2)
        lay.addStretch(1)
        lay.addWidget(self._value_label)
        lay.addWidget(self._title)

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(200)

        self.setStyleSheet(
            f"Gauge {{"
            f"  background: {BG_CARD};"
            f"  border: 1px solid {BORDER};"
            f"  border-radius: 10px;"
            f"}}"
        )

    def set_colors(self, ok: str, warn: str, crit: str) -> None:
        self._ok_color = ok
        self._warn_color = warn
        self._crit_color = crit

    def set_metrics(self, value: float, percentage: float | None = None) -> None:
        percent = (value / self._maximum * 100.0) if percentage is None else percentage
        percent = max(0.0, min(100.0, percent))
        self._value = percent

        color = self._ok_color
        if percent >= 90:
            color = self._crit_color
        elif percent >= 70:
            color = self._warn_color
        self._accent = color

        self._value_label.setText(f"{value:.0f}{self._unit}")
        self._value_label.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {color};"
            f"font-family: 'Segoe UI';")
        self.update()

    def set_text(self, text: str) -> None:
        self._value = None
        self._value_label.setText(text)
        self._value_label.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {TEXT_DIM};"
            f"font-family: 'Segoe UI';")
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        # 给底部文本留 50 像素空间
        gauge_height = max(80, h - 50)
        radius = min(w / 2 - 14, gauge_height - 10)
        if radius <= 0:
            p.end()
            return

        cx = w / 2
        cy = gauge_height - 10
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        dash = radius * 0.16

        # 底盘弧
        pen = QPen(_fallback(BORDER), dash)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 180 * 16, -180 * 16)

        # 进度弧
        if self._value is not None:
            sweep = 180.0 * self._value / 100.0
            pen = QPen(QColor(self._accent), dash)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, 180 * 16, int(-sweep * 16))

        # 刻度
        p.setPen(QPen(_fallback(TEXT), 1.4))
        for i in range(0, 101, 10):
            ang = math.radians(180.0 - 1.8 * i)
            r1 = radius * 0.78
            r2 = radius * 0.9
            p.drawLine(cx + r1 * math.cos(ang), cy - r1 * math.sin(ang),
                       cx + r2 * math.cos(ang), cy - r2 * math.sin(ang))

        # 指针
        if self._value is not None:
            ang = math.radians(180.0 - 1.8 * self._value)
            r = radius * 0.72
            pen = QPen(QColor(self._accent), 3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(cx, cy, cx + r * math.cos(ang), cy - r * math.sin(ang))

        # 中心点
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._accent))
        p.drawEllipse(QRectF(cx - 4, cy - 4, 8, 8))

        p.end()