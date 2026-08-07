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


class _DialPanel(QWidget):
    """只负责绘制扇形仪表盘的独立面板，与文本区由布局分离。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._value: float | None = None
        self._accent = NEON_CYAN
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_value(self, percent: float | None, accent: str) -> None:
        self._value = percent
        self._accent = accent
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        radius = min(w / 2 - 16, h - 16)
        if radius <= 0:
            p.end()
            return

        cx = w / 2
        cy = h - 14
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        # 绘制严格限制在本面板内，防止任何越界
        p.setClipRect(0, 0, w, h)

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


class Gauge(QWidget):
    """汽车仪表盘风格扇形测速盘。

    结构：仪表盘绘制区(_dial) + 数值 + 型号(subtitle) + 标题，
    全部由 QVBoxLayout 布局，绘制区与文本区互不重叠。
    """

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

        self._dial = _DialPanel()
        self._dial.set_value(None, accent)

        self._value_label = QLabel("--")
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._value_label.setStyleSheet(
            f"font-size: 26px; font-weight: 700; color: {TEXT};"
            f"font-family: 'Segoe UI';")

        self._subtitle = QLabel("")
        self._subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._subtitle.setWordWrap(True)
        self._subtitle.setStyleSheet(
            f"font-size: 17px; color: {TEXT_DIM};")

        self._title = QLabel(title)
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setStyleSheet(
            f"font-size: 15px; color: {TEXT_DIM};"
            f"letter-spacing: 1px; font-weight: 600;")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(4)
        lay.addWidget(self._dial, 1)
        lay.addWidget(self._value_label, 0)
        lay.addWidget(self._subtitle, 0)
        lay.addWidget(self._title, 0)

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(260)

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
            f"font-size: 26px; font-weight: 700; color: {color};"
            f"font-family: 'Segoe UI';")
        self._dial.set_value(percent, color)

    def set_text(self, text: str) -> None:
        self._value = None
        self._value_label.setText(text)
        self._value_label.setStyleSheet(
            f"font-size: 26px; font-weight: 700; color: {TEXT_DIM};"
            f"font-family: 'Segoe UI';")
        self._dial.set_value(None, self._accent)

    def set_subtitle(self, text: str, color: str | None = None) -> None:
        c = color or TEXT_DIM
        self._subtitle.setText(text)
        self._subtitle.setStyleSheet(
            f"font-size: 17px; color: {c};")