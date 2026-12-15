# CorePulse 改进计划

检查日期：2026-12-15

## CPU / GPU 采集来源总览

| 设备 | 信息 | 当前来源 | 计划中的改进来源 |
|---|---|---|---|
| CPU | 名称 | LHM 的 data.json，读不到时尝试 platform.processor() | 无界面 .NET 助手调用 LibreHardwareMonitorLib，读取 CPU 硬件名称 |
| CPU | 利用率 | psutil.cpu_percent() | 继续以 psutil 为主，助手也读取 LHM 的 Load 供对照 |
| CPU | 温度 | 先尝试 psutil 温度传感器，再读取 LHM 的 data.json | 通过 LHM 采集库读取温度传感器，并按传感器名称选择封装或 Die 温度 |
| GPU | 名称 | NVML，仅支持当前采集器覆盖的 NVIDIA 显卡 | LHM 枚举可识别的 NVIDIA、AMD、Intel 显卡及设备标识，保留 NVML 作 NVIDIA 对照和备用 |
| GPU | 利用率 | NVML，仅采集 NVIDIA 显卡 | 从 LHM 读取各显卡可用的 Load 传感器，NVML 作 NVIDIA 对照和备用 |
| GPU | 温度 | NVML 的 GPU 温度传感器，LHM 解析到的 GPU 温度目前未接入监控快照 | 从 LHM 读取各显卡可用的温度传感器，保留核心、热点、显存等传感器名称，NVML 作 NVIDIA 备用 |

计划中的 LHM 采集助手不需要打开 LHM 图形界面或启用 Web 服务，但会作为后台进程运行。实际可读取的传感器仍取决于硬件和驱动。

## 项目现状

CorePulse 已有 PySide6 仪表盘、CPU 和 NVIDIA GPU 采集、LibreHardwareMonitor（LHM）温度读取、配置、告警和环形历史缓存。采集由后台线程定时执行，界面显示 CPU 和第一块 GPU。

目前的自动化测试主要覆盖历史缓存和告警逻辑。采集器、传感器数据解析、多 GPU、界面刷新和打包还缺少针对性验证。

## CPU 与 GPU 温度、利用率从哪里来

利用率通常来自操作系统或显卡驱动累计的运行时间和计数器。程序定时读取计数器，再按相邻两次读数的变化量计算百分比。Windows 的性能计数器和图形驱动会提供这类运行状态数据。NVIDIA 显卡也能通过 NVML 查询利用率、显存、温度和功耗。

温度是硬件传感器报告的值。CPU、GPU、主板监控芯片各自有传感器和驱动接口。像 LHM 这样的监控库会按硬件型号读取这些数据，再把结果提供给应用。部分主板传感器需要较低层级的驱动访问，所以不同软件可能需要管理员权限、内核驱动或专用硬件接口。是否能读到、传感器叫什么、温度代表核心还是封装，都可能因硬件、驱动和权限而异。

### CorePulse 直接使用 LHM 采集库

每次启动 LHM 图形界面并手动打开 Remote Web Server 才能读数，主要是当前 CorePulse 采用了 LHM 的 HTTP 服务接口。LHM 官方仓库同时提供独立的 LibreHardwareMonitorLib 采集库和图形应用，并给出了在自有程序中打开 Computer、更新硬件和读取传感器的示例。因此可以改成直接引用采集库，不启动 LHM 图形程序，也不启用 HTTP 服务。

建议新增一个精简的无界面 .NET 采集助手，引用 LibreHardwareMonitorLib。CorePulse 启动时在后台启动助手，Python 通过本机命名管道收发 JSON 快照。助手启动时打开 CPU 与 GPU 硬件，之后按采样间隔更新硬件树并读取名称和传感器。CorePulse 退出时通知助手关闭硬件并正常结束。这样不需要用户点击 LHM 菜单，也不需要监听 HTTP 端口。助手仍是一个后台进程，管理员权限或硬件驱动要求仍取决于具体传感器。

- CPU 名称从 CPU 硬件对象的 Name 获取。CPU 温度按传感器类型和名称识别，优先使用当前设备实际提供的封装或 Die 温度，并显示传感器名称。型号间名称不同，不能只按固定索引选传感器。
- CorePulse 当前已用 psutil 采集 CPU 利用率。首版保留该路径，避免重复采集。助手也返回 LHM 的 CPU Load 传感器，供后续统一数据源或实机对照使用。
- GPU 遍历 LHM 的 NVIDIA、AMD 和 Intel 设备类型，逐卡读取 Name、Identifier，以及可用的 Load 和 Temperature 传感器。温度按传感器名称保留核心、热点或显存等区别。能读到时可一并提供显存用量、功耗和风扇转速。
- 保留现有 NVML 作为 NVIDIA 数据的对照与备用来源。一个 GPU 只产生一条设备记录，按硬件标识匹配来源，并逐指标选择有效且较新的值。匹配失败时不把两路数据误合成两块显卡。
- 助手通过命名管道返回时间戳、设备标识、名称、厂商类型、各指标值、传感器名称和状态。CPU 与每块 GPU 都有独立状态。超时、权限不足、无传感器和助手退出都使用明确错误状态，不能用 0 代替读取失败。
- 采集会话保持打开，并在每轮刷新硬件和传感器。不要每个采样点重复创建、打开和关闭 Computer。
- 打包时一并处理 .NET 运行时和 LHM 依赖。发布前检查 MPL 2.0 许可、第三方声明及源码提供要求。部分传感器需要管理员权限，先在目标机器验证是否需要提权，再设计清晰的启动提示。

若未来需要把 CPU 利用率也完全切换为 LHM 来源，先并行记录 LHM Load 与 psutil 数值，在多种负载下对照后再决定切换。GPU 多卡列表、设备选择和历史曲线需要同步使用设备标识，不能继续只显示第一块卡。

本机文件检查能确认以下事项。

- 小黑盒的硬件监控扩展包含原生 Windows 硬件助手，以及 PawnIO 状态检查和安装脚本。扩展说明其功能包含实时温度和占用率。PawnIO 官方说明它为采用对应模块的软件提供硬件访问能力。
- 这些已安装文件能说明小黑盒具备原生硬件监控和低层硬件访问组件，但不能单凭文件清单确认每项温度或利用率究竟由哪条 API 读出，也不能确认全部指标都经过 PawnIO。
- 图吧工具箱目录里同时有 HWiNFO、HWMonitor、AIDA64、GPU-Z 等独立硬件工具。工具箱提供这些工具，不代表工具箱本身用单一采集器读取所有传感器。
- 因此，CorePulse 可以借鉴它们的指标和兼容性测试思路。直接复制某个软件的驱动或猜测其内部实现，不能保证准确或适合本项目。

## 优先改进事项

### P0：保证数据可信

1. 为每个指标记录数值、采集时间、数据来源和状态。区分正常读数、硬件不支持、权限不足、服务未启动和读取失败。
2. 修正 GPU 利用率读取异常时返回 0 的行为。0% 表示确实空闲，读取失败应显示为不可用，不能让界面和告警把失败当成正常数据。
3. 梳理 LHM 解析规则。当前解析器按硬件类别和传感器分组取第一个数值，后续应保留传感器名称、类别和单位，并明确 CPU 封装温度、核心温度等指标的选择规则。
4. 把采样源和错误状态展示到界面或诊断信息中，减少只有 N/A、无法判断原因的情况。

验收时模拟服务未运行、传感器缺失、权限不足、超时和无 NVIDIA 显卡。应用应持续运行，缺失数据不能被当作 0，也不能触发基于虚假读数的告警。

### P1：补齐硬件覆盖和历史准确性

1. 让仪表盘支持多块 GPU，或在设置中明确选择显示哪一块。当前页面和历史缓存都只使用第一块 GPU。
2. 统一 NVIDIA NVML 和 LHM 的设备识别及指标来源，避免同一设备显示的名称、温度和利用率来自不同设备。
3. 历史序列保留不可用值。当前缺少 GPU 时部分历史逻辑会用 0 代替，曲线可能把“没有数据”画成“利用率为零”。
4. 将指标阈值用于仪表颜色，明确告警的重复提醒、恢复条件和冷却时间。当前仪表颜色按固定百分比变化，与设置的告警阈值可能不一致。
5. 保存设置时保留已有的历史长度。设置页目前重新构造设置对象，可能将 history_size 恢复为默认值。

验收时用两块 GPU、无温度传感器和间歇性采集失败测试显示、曲线、告警及设置保存。

### P2：改善稳定性和交付体验

1. 补充输入范围校验和损坏配置文件处理，界面提示哪些设置被重置。
2. 为长时间采样增加可诊断日志，记录采样时间、耗时、来源和错误类型，并提供清理或日志大小限制。
3. 用无界面 .NET 助手引用 LibreHardwareMonitorLib，替换依赖 LHM 图形界面及 Remote Web Server 的 CPU / GPU 采集。验证后台进程生命周期、命名管道、传感器权限、多显卡去重与打包运行时。
4. 整理 PyInstaller 打包配置和第三方许可证，验证全新 Windows 环境、无管理员权限、无独立 LHM 安装时的行为。
5. 优化仪表盘的窗口缩放、高 DPI 和无 GPU 布局，并补上截图式人工验收步骤。

## 建议实施顺序

1. 修正采集失败时的 0 值问题，并统一指标状态和数据来源。
2. 增加 LHM 解析与 CPU、GPU 采集器测试。
3. 修正历史缺失值、设置保存和告警阈值颜色。
4. 扩展多 GPU 展示并实机核对传感器名称和读数。
5. 最后完善安装、打包、日志和 Windows 兼容性验证。

## 后续测试清单

- 单元测试覆盖 LHM JSON 解析、空值、格式错误、超时和多传感器选择。
- GPU 测试覆盖 NVIDIA、AMD、Intel 设备、无设备、驱动不可用、单卡、多卡、单项指标读取失败，以及 LHM / NVML 设备匹配和去重。
- 服务测试验证采样耗时、停止行为、回调异常和运行一小时以上的稳定性。
- 配置测试验证默认值、错误 JSON、边界值及修改后重启仍保留设置。
- 实机对照任务管理器、NVIDIA 工具或 HWiNFO，逐项记录指标名称、来源和差异。
- 打包验收在干净 Windows 环境运行，并验证缺少驱动或硬件时能正常显示不可用状态。

## 参考资料

- [LibreHardwareMonitor 项目说明](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)
- [LHM Computer 采集接口](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/master/LibreHardwareMonitorLib/Hardware/Computer.cs)
- [LHM CPU 与 GPU 类型](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/master/LibreHardwareMonitorLib/Hardware/HardwareType.cs)
- [LHM 硬件名称和传感器接口](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/master/LibreHardwareMonitorLib/Hardware/IHardware.cs)
- [LHM 传感器类型](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/master/LibreHardwareMonitorLib/Hardware/ISensor.cs)
- [LHM NVIDIA GPU 传感器实现](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/master/LibreHardwareMonitorLib/Hardware/Gpu/NvidiaGpu.cs)
- [LHM CPU 传感器实现](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/master/LibreHardwareMonitorLib/Hardware/Cpu)
- [LHM MPL 2.0 许可证](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/blob/master/LICENSE)
- [Windows 性能计数器说明](https://learn.microsoft.com/en-us/windows/desktop/perfctrs/about-performance-counters)
- [Microsoft PIX 中按 GPU 引擎展示利用率](https://learn.microsoft.com/en-us/windows/win32/direct3dtools/pix/articles/timing-captures/pix-timing-captures)
- [NVIDIA NVML API](https://docs.nvidia.com/deploy/nvml-api/latest/index.html)
- [PawnIO 官方说明](https://pawnio.eu/)

