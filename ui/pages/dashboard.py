from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QWidget

from models import Snapshot
from ui.theme import NEON_CYAN, NEON_GREEN, NEON_RED, NEON_YELLOW
from ..widgets.gauge import Gauge

CPU_NAME_COLOR = "#1e5aa8"
GPU_NAME_COLOR = "#1e7a4d"


class DashboardPage(QWidget):
    """仪表盘页：CPU/GPU 利用率与温度扇形仪表。"""

    def __init__(self, history_size: int = 120, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._gpu_name = "GPU"
        self._cpu_name = "CPU"

        self._cpu_util = Gauge("CPU 利用率", "%", 100.0)
        self._cpu_temp = Gauge("CPU 温度", "°C", 100.0)
        self._gpu_util = Gauge("GPU 利用率", "%", 100.0)
        self._gpu_temp = Gauge("GPU 温度", "°C", 100.0)

        self._cpu_util.set_colors(NEON_CYAN, NEON_YELLOW, NEON_RED)
        self._cpu_temp.set_colors(NEON_CYAN, NEON_YELLOW, NEON_RED)
        self._gpu_util.set_colors(NEON_GREEN, NEON_YELLOW, NEON_RED)
        self._gpu_temp.set_colors(NEON_GREEN, NEON_YELLOW, NEON_RED)

        grid = QGridLayout(self)
        grid.setSpacing(12)
        grid.addWidget(self._cpu_util, 0, 0)
        grid.addWidget(self._cpu_temp, 0, 1)
        grid.addWidget(self._gpu_util, 1, 0)
        grid.addWidget(self._gpu_temp, 1, 1)

    def set_gpu_name(self, name: str) -> None:
        self._gpu_name = name or ""
        self._gpu_util.set_subtitle(self._gpu_name, GPU_NAME_COLOR)
        self._gpu_temp.set_subtitle(self._gpu_name, GPU_NAME_COLOR)

    def set_cpu_name(self, name: str) -> None:
        self._cpu_name = name or ""
        self._cpu_util.set_subtitle(self._cpu_name, CPU_NAME_COLOR)
        self._cpu_temp.set_subtitle(self._cpu_name, CPU_NAME_COLOR)

    def update_snapshot(self, snap: Snapshot) -> None:
        cpu = snap.cpu

        if self._cpu_name == "CPU" and cpu.name:
            self.set_cpu_name(cpu.name)

        self._cpu_util.set_metrics(cpu.percent)
        if cpu.temperature is not None:
            self._cpu_temp.set_metrics(cpu.temperature)
        else:
            self._cpu_temp.set_text("N/A")

        if snap.gpus:
            gpu = snap.gpus[0]
            if self._gpu_name == "GPU" and gpu.name:
                self.set_gpu_name(gpu.name)
            if gpu.percent is not None:
                self._gpu_util.set_metrics(gpu.percent)
            else:
                self._gpu_util.set_text("N/A")
            if gpu.temperature is not None:
                self._gpu_temp.set_metrics(gpu.temperature)
            else:
                self._gpu_temp.set_text("N/A")
        else:
            self._gpu_util.set_text("N/A")
            self._gpu_temp.set_text("N/A")