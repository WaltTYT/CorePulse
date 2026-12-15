"""科技风主题：配色常量与应用全局样式表。"""

import sys
from pathlib import Path

# 霓虹色板
NEON_CYAN = "#00e5ff"
NEON_GREEN = "#00ffa3"
NEON_PINK = "#ff2ea6"
NEON_ORANGE = "#ff9500"
NEON_YELLOW = "#ffd600"
NEON_RED = "#ff4d6d"

BG_DARK = "#0a0e17"
BG_PANEL = "#0f1522"
BG_CARD = "#111827"
BORDER = "#1f2a44"
BORDER_GLOW = "#2a3f6e"
TEXT = "#d7e3f4"
TEXT_DIM = "#6b7ba0"
TEXT_FAINT = "#3d4a6b"

FONT_STACK = (
    "Segoe UI, Microsoft YaHei UI, 'Courier New', monospace"
)

_GLOBAL_QSS = f"""
* {{
    font-family: {FONT_STACK};
    font-size: 14px;
    color: {TEXT};
}}
QMainWindow, QWidget {{
    background-color: {BG_DARK};
}}
QLabel {{
    color: {TEXT};
}}
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 6px;
    background: {BG_DARK};
    top: -1px;
}}
QTabBar::tab {{
    background: {BG_CARD};
    color: {TEXT_DIM};
    border: 1px solid {BORDER};
    border-bottom: none;
    padding: 8px 18px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    color: {NEON_CYAN};
    background: {BG_DARK};
    border-top: 2px solid {NEON_CYAN};
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT};
}}

QPushButton {{
    background: {BG_CARD};
    color: {NEON_CYAN};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 18px;
    font-weight: 600;
}}
QPushButton:hover {{
    border: 1px solid {NEON_CYAN};
    background: #0e1a2e;
}}
QPushButton:pressed {{
    background: #0a1220;
}}

QDoubleSpinBox {{
    background: {BG_CARD};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: {NEON_CYAN};
}}
QDoubleSpinBox:focus {{
    border: 1px solid {NEON_CYAN};
}}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    background: {BG_CARD};
    width: 18px;
    border: none;
}}
QDoubleSpinBox::up-arrow {{
    image: none;
    border-left: 3px solid transparent;
    border-right: 3px solid transparent;
    border-bottom: 5px solid {TEXT_DIM};
    width: 0; height: 0;
}}
QDoubleSpinBox::down-arrow {{
    image: none;
    border-left: 3px solid transparent;
    border-right: 3px solid transparent;
    border-top: 5px solid {TEXT_DIM};
    width: 0; height: 0;
}}
"""


def icon_path() -> Path:
    """应用图标路径，源码运行与打包后都能定位到 assets/corepulse.ico。"""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets" / "corepulse.ico"


def apply_theme(app) -> None:
    """将科技风全局样式应用到 QApplication。"""
    app.setStyleSheet(_GLOBAL_QSS)