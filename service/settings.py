import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"


@dataclass
class Settings:
    interval_ms: int = 1000
    history_size: int = 120
    ignore_warnings: bool = False
    cpu_temp_warn: float = 80.0
    cpu_temp_crit: float = 85.0
    cpu_util_warn: float = 85.0
    gpu_temp_warn: float = 80.0
    gpu_temp_crit: float = 90.0
    gpu_util_warn: float = 90.0
    theme: str = "dark"


def load_settings(path: Path = CONFIG_PATH) -> Settings:
    if not path.exists():
        return Settings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        valid = {k: v for k, v in data.items() if k in Settings.__dataclass_fields__}
        return Settings(**valid)
    except Exception:
        return Settings()


def save_settings(settings: Settings, path: Path = CONFIG_PATH) -> None:
    path.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8"
    )