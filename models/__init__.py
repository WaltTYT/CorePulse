from dataclasses import dataclass, field


@dataclass
class CpuMetrics:
    name: str = ""
    percent: float = 0.0
    per_core: list[float] = field(default_factory=list)
    temperature: float | None = None
    freq: float | None = None
    temperature_sensor: str = ""
    lhm_load: float | None = None


@dataclass
class GpuMetrics:
    name: str = ""
    percent: float | None = None
    memory_percent: float | None = None
    memory_used_mb: int = 0
    memory_total_mb: int = 0
    temperature: float | None = None
    power_w: float | None = None
    source: str = ""
    temperature_sensor: str = ""
    status: str = "ok"


@dataclass
class Snapshot:
    cpu: CpuMetrics
    gpus: list[GpuMetrics]

    def asdict(self) -> dict:
        return {
            "cpu": {
                "name": self.cpu.name,
                "percent": self.cpu.percent,
                "per_core": self.cpu.per_core,
                "temperature": self.cpu.temperature,
                "freq": self.cpu.freq,
                "temperature_sensor": self.cpu.temperature_sensor,
                "lhm_load": self.cpu.lhm_load,
            },
            "gpus": [
                {
                    "name": g.name,
                    "percent": g.percent,
                    "memory_percent": g.memory_percent,
                    "memory_used_mb": g.memory_used_mb,
                    "memory_total_mb": g.memory_total_mb,
                    "temperature": g.temperature,
                    "power_w": g.power_w,
                    "source": g.source,
                    "temperature_sensor": g.temperature_sensor,
                    "status": g.status,
                }
                for g in self.gpus
            ],
        }
