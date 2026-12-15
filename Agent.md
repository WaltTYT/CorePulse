# CorePulse Agent 配置文件

## 1. 项目概述

### 1.1 项目名称
CorePulse - CPU / GPU 硬件监控桌面软件

### 1.2 技术栈

> 依据 `plan.md` 推荐方案，具体版本以实际安装为准 `[待确认]`。

| 层级 | 技术 | 说明 |
|------|------|------|
| 语言 | Python | 3.11+ |
| GUI 框架 | PySide6 | Qt 6，桌面界面 |
| 图表 | pyqtgraph | 实时曲线 |
| CPU 采集 | psutil | 利用率、频率 |
| CPU / GPU 采集 | LibreHardwareMonitorLib + .NET 8 助手 | 无界面助手经命名管道提供名称、利用率、温度 |
| GPU 备用来源 | pynvml | NVIDIA 数据对照与备用 |
| 打包 | PyInstaller + .NET 助手产物 | 生成独立可执行文件 |

### 1.3 架构
- **模式**: 单体桌面应用 + 本机无界面采集助手进程
- **分层**: UI 层 → 服务层 → 采集层 → 系统 API（psutil / pynvml）与 LHM 助手（命名管道 JSON）
- **通信**: 采集层定时轮询；CPU/GPU 指标由 LHM 助手提供，服务层经 Qt 信号/槽（Signal-Slot）推送到 UI
- **目标平台**: Windows 优先，预留跨平台扩展

---

## 2. Agent 规则

### 2.1 基本原则
- **每一次执行任务时，都必须先检查用户配置和项目记忆中的偏好设置**
- **按要求执行，不多不少**
- **除非绝对必要，否则绝不创建文件**
- **优先编辑现有文件，而非创建新文件**
- **除非明确要求，否则绝不主动创建文档文件（*.md 或 README）**
- **提交或推送代码变更前需要明确获得用户许可**
- **没有用户明确允许，绝不推送项目到 GitHub**
- **没有用户明确允许，绝不删除项目中的任何文件**

### 2.2 任务开始前
1. **检查可用技能** - 检查 `<available_skills>` 中是否有相关技能
2. **查看记忆上下文** - 查看用户配置和项目记忆中的偏好设置
3. **先规划后执行** - 使用任务清单工具处理复杂的多步骤任务
4. **提出澄清问题** - 如果需求不明确，先向用户确认（如技术栈选择）

### 2.3 任务执行规则

#### 2.3.1 探索阶段
- 使用目录浏览、文件搜索、内容检索工具了解代码库
- 阅读关键文件以理解代码模式和约定
- 先阅读 `plan.md`，确保实现与开发计划一致

#### 2.3.2 规划阶段
- 对于需要 3 个以上工具调用的任务，先创建详细的任务计划
- 所有任务按 `pending → in_progress → completed` 推进
- 同一时间只能有一个任务处于 `in_progress` 状态

#### 2.3.3 实现阶段
- 遵循现有的代码约定和模式
- 模仿代码风格、命名约定和类型定义
- 尽可能使用现有的库（psutil、pynvml、PySide6、LibreHardwareMonitorLib），避免重复造轮子
- 绝不引入暴露或记录机密信息的代码

#### 2.3.4 验证阶段
- 运行项目特定命令检查语法和类型错误
- 运行测试（`pytest`）确认改动正常
- 验证硬件采集在真实环境下可用，缺失传感器时必须优雅降级

### 2.4 代码风格规则
- **除非用户明确要求，否则不添加任何注释**
- 遵循 PEP 8，使用 4 空格缩进
- 使用一致的命名约定：函数/变量 `snake_case`，类 `PascalCase`
- 保持代码整洁和可维护

### 2.5 安全指南
- **绝不将机密或密钥提交到仓库**
- 验证和清理所有外部输入（配置文件、命令行参数）
- 采集代码不得执行用户提供的任意命令
- 打包发布前确认无敏感信息泄漏

---

## 3. 项目结构

```
CorePulse/
├── main.py                # 程序入口
├── collectors/            # 硬件采集层
│   ├── base.py            # 统一采集接口
│   ├── cpu_collector.py   # CPU 采集（psutil + LHM 温度）
│   ├── gpu_collector.py   # GPU 采集（LHM 为主，pynvml 备用）
│   ├── lhm_collector.py   # LHM 助手客户端（命名管道、状态与超时）
│   └── check.py           # 命令行采集自检
├── helper/
│   └── CorePulse.Agent/   # 无界面 .NET 采集助手（LibreHardwareMonitorLib）
├── models/                # 数据模型
├── service/               # 服务层（调度、报警、历史、配置）
├── ui/                    # UI 层（主窗口、仪表盘、设置）
│   └── widgets/           # 可复用组件
├── tests/                 # 单元测试
├── config.json            # 运行配置
├── requirements.txt       # 依赖清单
├── Agent.md               # Agent 规范
└── .doc/plan.md           # 开发计划
```

---

## 4. 关键配置文件

| 文件 | 用途 |
|------|------|
| `requirements.txt` | Python 依赖清单 |
| `config.json` | 采样间隔、报警阈值、主题等配置 |
| `main.py` | 应用入口与初始化 |
| `helper/CorePulse.Agent/CorePulse.Agent.csproj` | LHM 采集助手工程 |
| `.doc/plan.md` | 开发计划与里程碑 |

---

## 5. 安全基线

- 无网络服务，仅本机硬件数据采集与展示
- 不记录、不上传任何用户数据
- 配置文件中不允许出现明文凭证类字段（如无必要则不引入）
- 采集失败信息不得包含系统内部细节（如堆栈路径），UI 层统一友好提示

---

## 6. 测试指南

### 6.1 单元测试
- 使用 `pytest`（或 `unittest`）框架
- 测试目录: `tests/`
- 运行测试: `pytest` 或 `python -m pytest`

### 6.2 硬件验证
- 在真实 Windows 机器上手动核对 CPU/GPU 数值与任务管理器 / 厂商工具（如 NVIDIA Control Panel）的一致性
- 无传感器（虚拟机/老硬件）场景需验证 UI 显示 "N/A" 且不崩溃

### 6.3 UI 测试
- 初步采用手动测试；UI 完成后评估是否引入 `pytest-qt`

---

## 7. 部署

### 7.1 开发运行
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

# 构建 LHM 采集助手（首次运行前执行一次）
dotnet build helper/CorePulse.Agent/CorePulse.Agent.csproj -c Release

python main.py
```

### 7.2 打包发布
```bash
dotnet publish helper\CorePulse.Agent\CorePulse.Agent.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true
pyinstaller --onefile --windowed --name CorePulse --icon assets\corepulse.ico --add-data "assets;assets" main.py
xcopy /E /I /Y helper\CorePulse.Agent\bin\Release\net8.0\win-x64\publish\CorePulse.Agent.exe dist\agent
xcopy /E /I /Y bag\pawnio\PawnIO_setup.exe dist\tools
```
- 产物位于 `dist/CorePulse.exe`，exe 图标取自 `assets/corepulse.ico`
- 助手为自包含单文件，随程序放在 `dist/agent/`，客户端优先用 exe 启动，其次才回退到 dll + dotnet
- `dist/tools/PawnIO_setup.exe` 为 PawnIO 官方签名安装程序（GPL-2.0，https://github.com/namazso/PawnIO），驱动缺失时由界面按钮调用
- `bag/` 未入库，打包前需把官方安装程序下载到 `bag/pawnio/PawnIO_setup.exe`
- 目标机器无需安装 .NET 8 运行时
- 需在无 Python 环境的 Windows 机器上验证

---

## 8. 版本控制

- **远程仓库**: 未配置
- **分支**: 未初始化（git 仓库尚未建立）
- **推送**: 需要明确获得用户许可才能推送

### 8.1 提交格式规范

| 类型 | 格式 | 说明 | 示例 |
|------|------|------|------|
| 初始化项目 | `init(模块 : 初始化描述)` | 初始化项目结构、配置文件 | `init(all : 初始化项目结构与开发计划)` |
| 增加功能 | `add(模块 : 功能描述)` | 添加新功能、新依赖、新文件 | `add(采集层 : 添加CPU利用率采集)` |
| 修复bug | `fix(模块 : 修复描述)` | 修复问题、修正错误 | `fix(采集层 : 修复GPU温度读取失败)` |
| 删除内容 | `delete(模块 : 删除描述)` | 删除文件、移除无用代码 | `delete(ui : 删除废弃的仪表盘组件)` |
| 重构 | `refactor(模块 : 重构描述)` | 代码重构，不改变功能 | `refactor(服务层 : 优化报警判断逻辑)` |
| 文档 | `docs(模块 : 文档描述)` | 更新文档 | `docs(README : 更新安装说明)` |

### 8.2 提交格式规则

1. **模块标识**: 使用 `采集层`、`服务层`、`ui`、`all` 或具体模块名（如 `collectors`、`config`）
2. **分隔符**: 使用 `:` 分隔模块和描述，两侧各有一个空格
3. **多提交**: 使用 `&&` 连接多个提交类型，前后各有一个空格
4. **示例**:
   - 单个提交: `add(采集层 : 添加GPU利用率采集)`
   - 多个提交: `add(采集层 : 添加CPU温度采集) && fix(ui : 修复曲线刷新卡顿)`

---

## 9. 已知约束

1. **CPU 温度**: 由 LHM 助手读取，需要管理员权限与对应传感器，并依赖 PawnIO 驱动；程序启动时自动请求提权，拒绝后仍可运行，界面显示 "N/A"、给出原因并提供重试/安装驱动入口
2. **GPU 支持**: LHM 助手可枚举 NVIDIA / AMD / Intel 显卡；pynvml 仅用于 NVIDIA 数据对照与备用
3. **目标平台**: 当前面向 Windows，Linux/macOS 兼容性待后续评估

---

## 10. Agent 自检清单

完成任务前，请验证：
- [ ] 代码遵循项目约定（PEP 8、命名规范、无多余注释）
- [ ] 未暴露任何机密或凭证
- [ ] 所有输入均已验证
- [ ] 测试通过（如适用）
- [ ] 变更最小化且聚焦
- [ ] 采集失败场景已优雅降级，UI 不崩溃
- [ ] 已获得用户提交/推送权限
