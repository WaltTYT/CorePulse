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
| GPU 采集 | nvidia-ml-py | NVIDIA 利用率 / 温度 |
| CPU 温度 | LibreHardwareMonitor | Windows 温度读取（HTTP 服务） |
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

### CPU 温度（Windows）

Windows 下 psutil 无法直接读取 CPU 温度，需借助 [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)：

### 源码运行

1. **以管理员身份运行** LibreHardwareMonitor
2. 开启 **Options → Remote Web Server → Run**（默认端口 8085）
3. 之后 CorePulse 即可自动读取 CPU 温度（无温度时显示 `N/A`）

### 打包版（`bag/` 目录）

打包目录内已随附 `lhm/` 文件夹（含 `LibreHardwareMonitor.exe`）。首次运行时：
1. 程序检测到温度服务（8085 端口）未开启时，会自动以管理员身份启动捆绑的 LHM
2. 此时请在 LHM 窗口中点击一次 **Options → Remote Web Server → Run**
3. LHM 会记住状态，后续启动自动生效，即可读取 CPU 温度

## 配置

程序运行时会自动读取 / 生成根目录下的 `config.json`：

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
pyinstaller --onefile --windowed --name CorePulse main.py
```

产物位于 `dist/CorePulse.exe`。为让 exe 自动带温度能力，将 LibreHardwareMonitor 整套目录复制为 `dist/lhm/`，与 exe 放在同一目录发布。

## 测试

```bash
pytest
```

## 目录结构

```
CorePulse/
├── main.py                # 程序入口
├── collectors/            # 采集层（CPU / GPU / LHM 温度）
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

- **GPU 支持**：nvidia-ml-py 仅支持 NVIDIA 显卡
- **目标平台**：当前面向 Windows
- **CPU 温度**：依赖 LibreHardwareMonitor，无传感器环境显示 `N/A`