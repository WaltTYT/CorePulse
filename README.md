# CorePulse

CPU / GPU 硬件监控桌面软件，采用赛博霓虹风格的科技界面，通过扇形仪表盘实时展示硬件运行状态。

## 功能特性

- **实时监控**：CPU / GPU 利用率与温度实时采集
- **扇形仪表盘**：汽车测速盘风格的霓虹仪表，直观展示各项指标
- **分级告警**：利用率与温度超过阈值时，仪表变色并弹出系统托盘通知
- **系统托盘**：关闭窗口最小化到托盘，双击托盘图标恢复显示
- **告警设置**：采样间隔与各项报警阈值均可自定义
- **科技主题**：深蓝黑背景 + 霓虹青 / 绿 / 红 / 黄配色

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| 语言 | Python | 3.11+ |
| GUI 框架 | PySide6 | Qt 6 桌面界面 |
| CPU 采集 | psutil | 利用率、频率 |
| GPU / 温度采集 | LibreHardwareMonitorLib | 无界面 .NET 助手提供名称、利用率、温度 |
| GPU 备用来源 | nvidia-ml-py | NVIDIA 数据对照与备用 |
| 打包 | PyInstaller | 生成独立可执行文件 |

## 架构

```
UI 层 (ui/)  →  服务层 (service/)  →  采集层 (collectors/)  →  系统 API (psutil / pynvml / LHM)
```

- **采集层**：定时轮询获取系统硬件指标
- **服务层**：调度采集、维护历史、评估告警
- **UI 层**：通过 Qt 信号 / 槽跨线程安全地推送数据到界面

## 安装与运行

```bash
# 创建虚拟环境
python -m venv .venv
.venv\Scripts\activate          # Windows

# 安装依赖
pip install -r requirements.txt

# 运行
python main.py
```

### CPU / GPU 温度与显卡信息（Windows）

Windows 下 psutil 无法直接读取 CPU 温度。CorePulse 自带一个无界面 .NET 助手（`helper/CorePulse.Agent`，引用 [LibreHardwareMonitorLib](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)），由程序按需启动，通过本机命名管道返回 CPU 名称与温度、各显卡的利用率、温度、显存与功耗。不再需要启动 LibreHardwareMonitor 图形界面，也不再占用 8085 端口。

首次运行前先构建助手：

```bash
dotnet build helper/CorePulse.Agent/CorePulse.Agent.csproj -c Release
```

- 程序启动后自动拉起助手，并在多轮采样中复用同一采集会话，退出时发送 shutdown 正常结束。
- 程序启动时会自动请求管理员权限（UAC），以便读取 CPU 温度；拒绝提权仍可运行，但 CPU 温度显示 `N/A`，仪表盘会给出原因与重试入口。
- CPU 温度依赖 [PawnIO](https://pawnio.eu/) 驱动（LibreHardwareMonitor 0.9.x 通过它访问 MSR）。驱动未安装时只有 CPU 温度不可用，仪表盘会提示并提供「安装 CPU 温度驱动」按钮，调用随包附带的官方安装程序 `tools/PawnIO_setup.exe`。
- 助手不可用、超时或读取失败时对应指标显示 `N/A`，不会被当作 0。

### 打包版

打包时把助手的自包含发布产物放到 `dist/agent/`，把 `bag/pawnio/PawnIO_setup.exe` 放到 `dist/tools/`，目标机器无需安装 .NET 8 运行时。

## 配置

程序运行时会自动读取 / 生成 `config.json`：源码运行位于项目根目录，打包后位于 exe 同级目录。

```json
{
  "interval_ms": 1200,
  "history_size": 120,
  "cpu_temp_warn": 90.0,
  "cpu_temp_crit": 95.0,
  "cpu_util_warn": 90.0,
  "gpu_temp_warn": 85.0,
  "gpu_temp_crit": 90.0,
  "gpu_util_warn": 95.0,
  "theme": "dark"
}
```

也可在界面的「设置」页中修改采样间隔与各项报警阈值。

## 打包发布

```bash
dotnet publish helper\CorePulse.Agent\CorePulse.Agent.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true
pyinstaller --onefile --windowed --name CorePulse --icon assets\corepulse.ico --add-data "assets;assets" main.py
xcopy /E /I /Y helper\CorePulse.Agent\bin\Release\net8.0\win-x64\publish\CorePulse.Agent.exe dist\agent
xcopy /E /I /Y bag\pawnio\PawnIO_setup.exe dist\tools
```

- 产物位于 `dist/CorePulse.exe`，exe 图标取自 `assets/corepulse.ico`
- 助手以自包含单文件发布，放在 exe 同级 `agent/` 目录，目标机器无需安装 .NET 运行时
- 整个 `dist` 目录约 86 MB（exe 47 MB + 助手 36 MB + PawnIO 安装程序 3 MB），分发时需整体打包
- `dist/tools/PawnIO_setup.exe` 为 PawnIO 官方签名安装程序，GPL-2.0，来源 https://github.com/namazso/PawnIO
- `bag/` 未入库（.gitignore 忽略），首次打包前先下载：
  `Invoke-WebRequest -Uri https://github.com/namazso/PawnIO.Setup/releases/latest/download/PawnIO_setup.exe -OutFile bag\pawnio\PawnIO_setup.exe`

## 测试

```bash
pytest
```

## 目录结构

```
CorePulse/
├── main.py                # 程序入口
├── collectors/            # 采集层（CPU / GPU / LHM 助手客户端）
├── helper/                # 无界面 .NET 采集助手（LibreHardwareMonitorLib）
├── models/                # 数据模型
├── service/               # 服务层（调度、告警、历史、配置）
├── ui/                    # UI 层（主窗口、仪表盘、设置、主题）
│   └── widgets/           # 可复用组件（仪表盘、卡片）
├── tests/                 # 单元测试
├── config.json            # 运行配置
├── requirements.txt       # 依赖清单
└── plan.md                # 开发计划
```

## 已知约束

- **GPU 支持**：助手可枚举 NVIDIA / AMD / Intel 显卡；nvidia-ml-py 仅用于 NVIDIA 数据对照与备用
- **目标平台**：当前面向 Windows
- **CPU 温度**：需要传感器支持与管理员权限，并依赖 PawnIO 驱动，否则显示 `N/A`
