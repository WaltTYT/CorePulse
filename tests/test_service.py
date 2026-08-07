import pytest

from models import CpuMetrics, GpuMetrics, Snapshot
from service.alert import AlertManager, Thresholds
from service.history import HistoryBuffer


def test_history_buffer_push_and_series():
    buf = HistoryBuffer(maxlen=3)
    snap = Snapshot(
        cpu=CpuMetrics(percent=10.0, temperature=50.0),
        gpus=[GpuMetrics(percent=20.0, temperature=60.0, memory_percent=30.0)],
    )
    buf.push(snap)
    s = buf.series()
    assert s["cpu_percent"] == [10.0]
    assert s["cpu_temp"] == [50.0]
    assert s["gpu_percent"] == [20.0]
    assert s["gpu_temp"] == [60.0]
    entry = buf.as_history_entry()
    assert entry.cpu_percent == 10.0
    assert entry.gpu_temp == 60.0


def test_history_buffer_ring_capacity():
    buf = HistoryBuffer(maxlen=2)
    for i in range(5):
        snap = Snapshot(cpu=CpuMetrics(percent=float(i)), gpus=[])
        buf.push(snap)
    assert len(buf.series()["cpu_percent"]) == 2


def test_alert_manager_cpu_usage_warn():
    am = AlertManager(Thresholds(cpu_util_warn=80.0))
    alerts = am.evaluate(Snapshot(cpu=CpuMetrics(percent=95.0), gpus=[]))
    assert any(a.metric == "usage" and a.source == "cpu" for a in alerts)


def test_alert_manager_cpu_temp_crit():
    am = AlertManager(Thresholds(cpu_temp_warn=80.0, cpu_temp_crit=85.0))
    alerts = am.evaluate(Snapshot(cpu=CpuMetrics(percent=10.0, temperature=90.0), gpus=[]))
    crit = [a for a in alerts if a.metric == "temperature"]
    assert crit and crit[0].level == "crit"


def test_alert_manager_no_alert_when_normal():
    am = AlertManager(Thresholds())
    alerts = am.evaluate(Snapshot(cpu=CpuMetrics(percent=5.0, temperature=40.0), gpus=[]))
    assert alerts == []


def test_alert_callback_fired():
    received = []
    am = AlertManager(Thresholds(cpu_util_warn=50.0))
    am.on_alert(received.append)
    am.evaluate(Snapshot(cpu=CpuMetrics(percent=90.0), gpus=[]))
    assert len(received) == 1