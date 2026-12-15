"""命令行验证采集层：python -m collectors.check"""

from __future__ import annotations

import sys
import time

from collectors import CpuCollector, GpuCollector, LhmAgentClient


def _fmt(value: object) -> str:
    return "N/A" if value is None else str(value)


def main() -> int:
    lhm = LhmAgentClient()
    try:
        print("== LHM 采集助手 ==")
        snapshot = lhm.sample()
        print(f"  状态     : {snapshot.status} {snapshot.message}".rstrip())
        print(f"  管理员   : {'是' if snapshot.elevated else '否'}")
        if snapshot.cpu is not None:
            print(f"  CPU 名称 : {snapshot.cpu.name or 'N/A'}")
            print(f"  CPU 温度 : {_fmt(snapshot.cpu.temperature.value)}"
                  f"（{snapshot.cpu.temperature.name or '无传感器'}）")
            print(f"  CPU 负载 : {_fmt(snapshot.cpu.load.value)}"
                  f"（{snapshot.cpu.load.name or '无传感器'}）")
        for gpu in snapshot.gpus:
            print(f"  GPU      : {gpu.name} [{gpu.vendor}] {gpu.status}")
            print(f"    利用率 : {_fmt(gpu.load.value)}（{gpu.load.name or '无传感器'}）")
            print(f"    温度   : {_fmt(gpu.temperature.value)}"
                  f"（{gpu.temperature.name or '无传感器'}）")
            print(f"    显存   : {_fmt(gpu.memory_used_mb)} / {_fmt(gpu.memory_total_mb)} MB")
            print(f"    功耗   : {_fmt(gpu.power_w)} W")

        print("\n== CPUCollector ==")
        cpu = CpuCollector(lhm=lhm)
        time.sleep(0.2)
        c = cpu.collect()
        print(f"  名称     : {c.name or 'N/A'}")
        print(f"  利用率   : {c.percent:.1f}%")
        print(f"  温度     : {_fmt(c.temperature)}（{c.temperature_sensor or '无传感器'}）")
        print(f"  频率     : {_fmt(c.freq)}")
        print(f"  LHM 负载 : {_fmt(c.lhm_load)}")
        print(f"  核心数   : {len(c.per_core)}")

        print("\n== GPUCollector ==")
        gpu = GpuCollector(lhm=lhm)
        gpus = gpu.collect()
        if not gpus:
            print("  未检测到 GPU，采集不可用 (N/A)")
        for g in gpus:
            print(f"  名称     : {g.name}")
            print(f"  利用率   : {_fmt(g.percent)}  来源 {g.source or 'N/A'}")
            print(f"  温度     : {_fmt(g.temperature)}（{g.temperature_sensor or '无传感器'}）")
            print(f"  显存     : {g.memory_used_mb} / {g.memory_total_mb} MB"
                  f" ({_fmt(g.memory_percent)}%)")
            print(f"  功耗     : {_fmt(g.power_w)} W")
            print(f"  状态     : {g.status}")
        gpu.shutdown()
    finally:
        lhm.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
