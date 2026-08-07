"""命令行验证采集层：python -m service.check 或 python -m collectors.check"""

from __future__ import annotations

import sys
import time

from collectors import CpuCollector, GpuCollector, LibreHardwareMonitorCollector


def main() -> int:
    print("== CPUCollector ==")
    cpu = CpuCollector()
    time.sleep(0.2)
    c = cpu.collect()
    print(f"  利用率   : {c.percent:.1f}%")
    print(f"  温度     : {c.temperature if c.temperature is not None else 'N/A'}")
    print(f"  频率     : {c.freq if c.freq is not None else 'N/A'}")
    print(f"  核心数   : {len(c.per_core)}")

    print("\n== LibreHardwareMonitor HTTP ==")
    lhm = LibreHardwareMonitorCollector()
    if lhm.available():
        r = lhm.collect()
        print(f"  CPU温度  : {r.cpu_temperature if r.cpu_temperature is not None else 'N/A'}")
        print(f"  GPU温度  : {r.gpu_temperature if r.gpu_temperature is not None else 'N/A'}")
    else:
        print("  服务未运行。请先启动 LibreHardwareMonitor 并开启 Remote Web Server。")

    print("\n== GPUCollector ==")
    gpu = GpuCollector()
    if not gpu.available():
        print("  未检测到 NVIDIA 设备，GPU 采集不可用 (N/A)")
    else:
        for g in gpu.collect():
            print(f"  名称     : {g.name}")
            print(f"  利用率   : {g.percent:.1f}%")
            print(f"  温度     : {g.temperature if g.temperature is not None else 'N/A'}")
            print(f"  显存     : {g.memory_used_mb} / {g.memory_total_mb} MB ({g.memory_percent}%)")
            print(f"  功耗     : {g.power_w if g.power_w is not None else 'N/A'}")
    gpu.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())