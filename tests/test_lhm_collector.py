import pytest

from collectors.gpu_collector import merge_gpu_sources, normalize_gpu_name
from collectors.lhm_collector import (
    LhmGpu,
    LhmSensor,
    STATUS_ERROR,
    STATUS_OK,
    STATUS_UNAVAILABLE,
    parse_snapshot,
)

SAMPLE_PAYLOAD = {
    "type": "snapshot",
    "timestamp": "2026-12-15T21:38:42.7733976+08:00",
    "elevated": False,
    "status": "ok",
    "message": "",
    "cpu": {
        "name": "12th Gen Intel Core i5-12450H",
        "status": "ok",
        "temperature": None,
        "load": {"value": 21.2, "name": "CPU Total"},
    },
    "gpus": [
        {
            "identifier": "/gpu-nvidia/0",
            "name": "NVIDIA GeForce RTX 3050 Laptop GPU",
            "vendor": "nvidia",
            "status": "ok",
            "load": {"value": 21.0, "name": "GPU Core"},
            "temperature": {"value": 43.0, "name": "GPU Core"},
            "temperatures": [
                {"value": 43.0, "name": "GPU Core"},
                {"value": 50.1, "name": "GPU Hot Spot"},
            ],
            "memoryUsedMb": 557,
            "memoryTotalMb": 4096,
            "powerW": 13.5,
            "fanRpm": None,
        }
    ],
}


def test_parse_snapshot_reads_cpu_and_gpu():
    snap = parse_snapshot(SAMPLE_PAYLOAD)
    assert snap.status == STATUS_OK
    assert snap.cpu is not None and snap.cpu.name == "12th Gen Intel Core i5-12450H"
    assert snap.cpu.temperature.value is None
    assert snap.cpu.load.value == pytest.approx(21.2)
    assert len(snap.gpus) == 1
    gpu = snap.gpus[0]
    assert gpu.vendor == "nvidia"
    assert gpu.load.value == pytest.approx(21.0)
    assert gpu.temperature.value == pytest.approx(43.0)
    assert gpu.temperatures[1].name == "GPU Hot Spot"
    assert gpu.memory_total_mb == 4096
    assert gpu.power_w == pytest.approx(13.5)


def test_parse_snapshot_missing_value_stays_none():
    payload = {
        "type": "snapshot",
        "status": "ok",
        "cpu": {"name": "CPU", "status": "ok", "load": {"name": "CPU Total"}},
        "gpus": [],
    }
    snap = parse_snapshot(payload)
    assert snap.cpu is not None
    assert snap.cpu.load.value is None
    assert snap.cpu.temperature.value is None


def test_parse_snapshot_error_type():
    snap = parse_snapshot({"type": "error", "status": "error", "message": "Access denied"})
    assert snap.status == STATUS_ERROR
    assert snap.message == "Access denied"
    assert snap.cpu is None and snap.gpus == []


def test_parse_snapshot_rejects_non_object():
    snap = parse_snapshot(["not", "a", "snapshot"])
    assert snap.status == STATUS_ERROR


def test_parse_snapshot_without_devices_is_unavailable():
    snap = parse_snapshot({"type": "snapshot", "status": "no_sensor"})
    assert snap.status == "no_sensor"
    assert snap.cpu is None
    assert snap.gpus == []


def _gpu(name: str, load: float | None, temperature: float | None) -> LhmGpu:
    return LhmGpu(
        name=name,
        vendor="nvidia",
        status=STATUS_OK if load is not None or temperature is not None else STATUS_UNAVAILABLE,
        load=LhmSensor(value=load, name="GPU Core" if load is not None else ""),
        temperature=LhmSensor(value=temperature, name="GPU Core" if temperature is not None else ""),
    )


def test_normalize_gpu_name_ignores_vendor_tokens():
    assert normalize_gpu_name("NVIDIA GeForce RTX 3050 Laptop GPU") == "geforcertx3050laptopgpu"
    assert normalize_gpu_name("GeForce RTX 3050 Laptop GPU") == "geforcertx3050laptopgpu"


def test_merge_prefers_lhm_and_keeps_single_record():
    lhm_gpus = [_gpu("NVIDIA GeForce RTX 3050 Laptop GPU", 21.0, 43.0)]
    nvml_devices = [{
        "name": "NVIDIA GeForce RTX 3050 Laptop GPU",
        "percent": 5.0,
        "temperature": 40.0,
        "memory_used_mb": 500,
        "memory_total_mb": 4096,
        "memory_percent": 12.2,
        "power_w": 12.0,
    }]
    merged = merge_gpu_sources(lhm_gpus, nvml_devices)
    assert len(merged) == 1
    assert merged[0].percent == pytest.approx(21.0)
    assert merged[0].temperature == pytest.approx(43.0)
    assert merged[0].source == "lhm"
    assert merged[0].status == "ok"


def test_merge_falls_back_to_nvml_when_lhm_sensor_missing():
    lhm_gpus = [_gpu("NVIDIA GeForce RTX 3050 Laptop GPU", None, None)]
    nvml_devices = [{
        "name": "NVIDIA GeForce RTX 3050 Laptop GPU",
        "percent": 0.0,
        "temperature": None,
        "memory_used_mb": None,
        "memory_total_mb": None,
        "memory_percent": None,
        "power_w": None,
    }]
    merged = merge_gpu_sources(lhm_gpus, nvml_devices)
    assert len(merged) == 1
    assert merged[0].percent == 0.0
    assert merged[0].source == "nvml"
    assert merged[0].temperature is None


def test_merge_unavailable_is_not_zero():
    lhm_gpus = [_gpu("NVIDIA GeForce RTX 3050 Laptop GPU", None, None)]
    merged = merge_gpu_sources(lhm_gpus, [])
    assert len(merged) == 1
    assert merged[0].percent is None
    assert merged[0].status == "no_sensor"


def test_merge_appends_unmatched_nvml_device():
    lhm_gpus = [_gpu("NVIDIA GeForce RTX 3050 Laptop GPU", 10.0, 40.0)]
    nvml_devices = [{
        "name": "NVIDIA GeForce RTX 4090",
        "percent": 30.0,
        "temperature": 55.0,
        "memory_used_mb": 1000,
        "memory_total_mb": 24576,
        "memory_percent": 4.1,
        "power_w": 200.0,
    }]
    merged = merge_gpu_sources(lhm_gpus, nvml_devices)
    assert len(merged) == 2
    assert merged[1].name == "NVIDIA GeForce RTX 4090"
    assert merged[1].source == "nvml"


def test_merge_pairs_by_order_when_counts_match_but_names_differ():
    lhm_gpus = [
        _gpu("NVIDIA GeForce RTX 3050 Laptop GPU", 10.0, 40.0),
        _gpu("Intel(R) UHD Graphics", 1.0, None),
    ]
    nvml_devices = [
        {"name": "RTX 3050 Laptop", "percent": 20.0},
        {"name": "UHD Graphics", "percent": 2.0},
    ]
    merged = merge_gpu_sources(lhm_gpus, nvml_devices)
    assert len(merged) == 2
    assert merged[0].percent == pytest.approx(10.0)
    assert merged[1].percent == pytest.approx(1.0)
