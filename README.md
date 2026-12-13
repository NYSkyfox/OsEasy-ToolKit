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
    │   ├── config/                # 第 0 层：全部可配置的「值」都住这里（见 CHANGELOG §61）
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
    │   └── dev/shot_*.py          # 开发用截图脚本（一页一张，见 CHANGELOG §33）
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
    旧路径（`features.mmpc9030` 等）已迁移，1.12.5 起的对应关系见 CHANGELOG §20。

## 2. 功能与迁移对照

> 本节记录的是「早期原型脚本 → 本项目模块」的最初整合，路径按当时的位置书写。
> 1.12.5 做过一次目录重构，部分模块换了位置，新路径见 CHANGELOG §20 的对照表。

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
  广播窗口化、ffmpeg 整窗刷补丁、离线校验。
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

页签：首页、9003 教师、9003 学生、9030 命令、远程控制、8045 LissHelper、ARP 二层、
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

### 启动速度（控制台进度 + 页签按需构建）

双击 `.py` 时那个控制台不再空着：启动阶段、每步耗时、导入最重的模块都实时打在里面。

```
OsEasy-ToolKit 1.28.26 启动
  Python 3.12.4 64bit
  Windows / 10
  解释器 C:\Python312\python.exe
--------------------------------------------------------------
  - 这个控制台可以一直留着：启动、切页签、连目标都会继续打印耗时
-> 载入界面层（tkinter / 主题 / 页签类）
<- 载入界面层（tkinter / 主题 / 页签类）    61 ms  累计    61 ms
  - 慢模块 app.gui.shell.window 10.8 ms
-> 建主窗口
  Tk 根窗口                           56.6 ms  累计   119.2 ms
  主题与字体（clam）                    9.7 ms  累计   128.9 ms
  Notebook 与占位页（12 个）             0.5 ms  累计   149.2 ms
  建页 9003 教师                       30.1 ms  累计   179.4 ms
<- 建主窗口                            117.5 ms  累计   180.1 ms
<- 进入主循环（窗口已绘制，可以操作了）     8.4 ms  累计   188.4 ms
--------------------------------------------------------------
启动完成：188.4 ms，共 9 步
最慢：建主窗口 117.5 ms，载入界面层 60.9 ms，进入主循环 8.4 ms
```

页签仍然是**按需**的：启动只建第一页，其余页点开或被代码访问（`app.mount`）时才导入模块、才构造，每建一页控制台补一行「建页 X」。网卡枚举按 8 秒缓存，一次启动只查一次系统。

| 阶段 | 1.28.24 | 1.28.25 | 1.28.26 |
| --- | --- | --- | --- |
| 构造主窗口 | 357 ms | 170 ms | **72 ms** |
| 启动时构造的页签 | 12 页 | 1 页 | **1 页** |
| 页面模块导入 | 12 个（一次导全） | 12 个（一次导全） | **1 个** |
| 启动期起的外部进程 | 22 次 | 1 次 | **1 次** |

（Linux/xvfb 实测，中位 3 次。Windows 绝对值更大，但省下的是同一套逻辑：外部进程 22→1、页面导入 12→1、构造页签 12→1。）

输出开关：输出被重定向到管道/文件时**默认安静**（CI、截图脚本不受影响）；强制开 `OSEASY_STARTUP_LOG=1`，强制关 `OSEASY_NO_STARTUP_LOG=1`。Windows 上还会把控制台标题改成「OsEasy-ToolKit 启动日志」并关掉「快速编辑」，否则在窗口里点一下选中文字就会把日志卡住。

三条约定，改代码时别破坏：

1. **页面构造函数里不要起外部进程、不要查注册表/服务** —— 体检放到 `after_idle` 或按钮里；
2. 需要遍历页签时用 `app.built_page(attr)` / `app.built_tabs()`；**用 `getattr(app, attr)` 会把那一页建出来**（悬停说明、收日志、退出都踩过）；
3. 系统状态（网卡、盘符、服务）走缓存 + 显式 `refresh=True`，别在循环里反复问。

`tests/gui/startup.py` 守着这几条：新建实例启动后 `built_tabs()` 必须只有 1 页。

## 4. 界面总览（按页签顺序，每页一图）

> 顺序 = 窗口里页签从左到右；**页内嵌套的子页签排在该页下面**，并标「子页签」。
> 截图全部由 `tools/dev/shot_*.py` 在 xvfb 下按当前版本生成（`python3 scripts/shots.py`），
> 不是历史遗留图；改了界面没重拍，`tests/smoke.py` 会直接失败（见 CHANGELOG §33）。
> 主题为 Linux clam；Windows 上自动使用 vista，控件布局一致。

目录：首页 → 9003 教师 → 9003 学生 → 9030 命令 → 远程控制 → 8045 LissHelper → ARP 二层 → 补丁 →
OsEasy 配置 → 抓包 → 高级 → 解锁 → 其他，最后附扫描对话框。

### 4.1 首页

一屏看完本机与教学系统的状态：

| 卡片 | 内容 |
| --- | --- |
| 本机 | 计算机名、当前用户、系统与架构、CPU 型号与核数、内存、本机 IP、网卡 MAC、Python |
| OsEasy 安装与版本 | 安装目录、目录状态、`version` 文件里的版本号、TeaSide.ini 的角色、skin/core.conf 的频道、core.conf 实际路径、缺失文件、安装盘剩余 |
| OsEasy 运行状态 | MMPC 服务状态、在建的厂商进程（MMPC / Teacher / Student / ScreenRender / MultiClient） |
| 教师机（7777 广播） | 本机频道、窗口内听到的教师机数量与地址、报文里的频道（报文里是掩码 `1<<N`，这里换算成频道号，括号内附原值）、上次扫描时间 |
| 工具箱 | 自身版本、Python、位数、本次启动耗时、页签数量 |

按钮：**刷新** / **扫描教师机（3 秒）** / **打开 OsEasy 安装目录** / **复制报告**（把这一屏事实整段复制走）。

**为什么它不拖慢启动**：构造函数只画骨架（全是「读取中…」），数据在 `after_idle` 之后由后台线程**逐项**回填 —— 本机信息（毫秒级）先出现，不会为了等广播把整页拖住；7777 广播只在点按钮时扫（结果缓存 20 秒，避免与学生端抢端口）；文件类读取走 5 秒 TTL。`tests/gui/startup.py` 会断言「新实例建窗那一刻，首页的取值表还是空的」。

![首页](docs/screenshot-home.png)

### 4.2 9003 教师

服务端参数 + 快捷命令 + 自定义帧。心跳 / 握手 / 广播三个间隔就在各自功能旁边，启动时记住。

![9003 教师](docs/screenshot-teacher.png)

### 4.3 9003 学生

连教师端的长连接：服务器、本机身份（IP/用户/机器名/MAC）、座位号、心跳、JPEG 路径；
「已收命令」表按 cmd / name / count 汇总，右侧是日志。下排是 **9100 文件接收**（目录可改、
可起停）和**重连间隔**（就地可调，默认 600 ms）。「允许执行 0x0D 命令」默认关闭 —— 打开后
学生会真的执行教师端下发的程序。

![9003 学生](docs/screenshot-student.png)

### 4.4 9030 命令

1.29.1 起 SYSTEM Agent 拆成独立的一级页签「远程控制」（见 §8），本页只剩命令发送。

左：目标/批量 + 扫描入口 + 19 条命令表；中：预设组合 → 参数（含该命令的**发送方与触发条件**）
→ 报文正文；右：发送报文 + 日志。
批量只用于无状态 UDP（见 §5）。

![9030](docs/screenshot-9030.png)

### 4.5 远程控制（一级页签；原 SYSTEM Agent 子页）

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

### 4.5 8045 LissHelper

与 9030 同一套版式：左：目标/批量 + 扫描入口 + 命令表；中：参数 → 报文正文；右：发送报文 + 日志。

![8045](docs/screenshot-8045.png)

### 4.6 ARP 二层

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

### 4.7 补丁

顶部是安装目录 + 体检摘要（共 N 项 · 可应用 · 已修改 · 文件缺失 · 异常）；下面 7 个子页签。
**文件 patch 与内存 patch 结构完全一致**：左表格 + 右「详情 / 日志」，日志由 `LogFanout`
投给所有页，内容始终一样。工具子页（备份/假截图/广播窗口化/ffmpeg 补丁）现在也各有自己的日志格。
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
`MultiClient.patched.exe`，**不改原文件**。与文件 patch 里那几条的关系见 CHANGELOG §32。

![补丁 · 广播窗口化](docs/screenshot-patch-broadcast.png)

#### 子页签：ffmpeg 补丁

给学生端自带的 `ffmpeg.exe` 打「整窗刷」补丁：把 `SDL_UpdateRect()` 的 x/y/w/h 压成 0，
每帧刷整个窗口。**打完这个补丁，「其他」页的「ffmpeg 的 SDL 窗口」那一档也能自由拉伸了**
（默认的「自带窗口」本来就不受影响，它只借 ffmpeg 解码）。

只有 16 个字节变化，文件长度不变；**原地改那一份 `ffmpeg.exe`，写前自动留 `ffmpeg.exe.bak`**
（已存在则不覆盖，和补丁页其他条目同一套口径，备份管理页能识别回滚），另有「从 .bak 还原」。
「仅校验(dry)」会报当前是未打/已打补丁并核对四处站点字节，版本不符直接拒绝。
定位过程、字节与 wine 端到端验证见
[`docs/analysis/ffmpeg-sdlrect-patch.md`](docs/analysis/ffmpeg-sdlrect-patch.md)。

![补丁 · ffmpeg 补丁](docs/screenshot-patch-ffmpeg.png)

### 4.8 OsEasy 配置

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
两个按钮都要二次确认，且在非 Windows 上置灰。详见 CHANGELOG §39。

下半部分是**学生端密码**（从补丁页搬来，原名「退出密码」——它在退出、卸载、修改受保护设置时
都要输入，只叫退出太窄）：**当前密码自动读取**并显示在只读框里（不用点按钮），
下面一行直接输入新密码，右侧「确认修改」在输入为空时置灰。算法 `Crypto++ Mash + DES-EDE2-CBC +
HMAC-SHA1`，passphrase 取自 `Student.exe`。它与官方配置工具无关 —— 逆向确认该工具完全不碰 `/Password/`。详见 CHANGELOG §35。

![OsEasy 配置 ▸ 配置](docs/screenshot-oseasy-config.png)

![OsEasy 配置 ▸ 服务](docs/screenshot-oseasy-config-service.png)

### 4.9 抓包

listen 模式实测（截图里 7777 频道广播 / 7778 屏幕帧 / 8040 管控报文被逐包识别）：
端口与 IP 两个过滤维度独立、可叠加；上传默认开。能力边界见 §12。

![抓包](docs/screenshot-capture.png)

### 4.10 高级

远程崩溃教师端（一轮：解析目标 → 发帧 → 观察退出），以及「教师机 IP」这个全局能力，
供后续功能复用。参数与注意事项见 §14。

![高级](docs/screenshot-advanced.png)

### 4.11 解锁

十个解锁动作分四组：**输入与桌面**（键盘放行 / 清特殊键掩码 / 切回默认桌面解黑屏 / 清理残留 Kbd 别名）、**网络**（OeNetLimit 策略块整块清零）、**USB**（管控关闭 / 存储重枚举）、**服务与进阶**（停 ProcFireWall、停标反杀的两个驱动）。每行右侧一个 ✓/✗ 表示本机当前能不能做，顶部「刷新状态」重新体检。与「补丁」的区别是只改运行时状态、不动磁盘（见 §15）。

![解锁](docs/screenshot-unlock.png)

### 4.12 挂载

把被控机挂成本机的一个网络驱动器。三种方案按「被控机要不要动」排序：

| 方案 | 需要 | 被控机改动 | 什么时候用 |
| --- | --- | --- | --- |
| 1. 管理员共享（C$） | 445 可达 + 管理员口令 | 零改动 | 首选 |
| 2. 临时 SMB 共享 | 445 + 口令 + Agent 在线 | 多一条共享（卸载时删） | C$ 被策略关掉了 |
| 3. WebDAV 代理 | Agent 在线 + 本机 WebClient | **完全不动、不要口令** | 前两条都卡在「凭据」上时 |

操作顺序：选方案 → 目标机（可「从 9030 取」）→ 盘符 → 账号/口令（方案 3 不用）→ 共享目录（方案 2 是要建共享的路径，方案 3 是 Agent 上的 DAV 根，默认 `C:\`）→「检测前置条件」→「挂载」。

![挂载](docs/screenshot-mount.png)

#### 挂不上：先点「诊断」

「诊断」把当场测得到的事实一次打全：平台、管理员权限、目标 445/139 通不通、与该目标**已有**的 SMB 会话、已占用盘符、WebClient 服务与 BasicAuthLevel、Agent 是否在线。「复制报告」把日志整段复制到剪贴板 —— 报错原文要能原样贴出去，不能靠回忆。

失败信息一律三段式**「原因 + 下一步 + net use 原文」**，例如：

```
挂载失败：用户名或口令不对；下一步：确认账号写法（本地账号不带前缀，域账号写 域\账号）……
原文：发生系统错误 1326。 登录失败: 未知的用户名或错误密码。
```

#### 三条最常见的「跟凭据有关」的报错

| 原文里出现 | 真实原因 | 怎么解 |
| --- | --- | --- |
| 1326 | 账号/口令不对；Win10/11 默认**禁用**内置 Administrator | 在目标机启用该账号，或换一个管理员账号 |
| 1327 | 空口令账号不允许经网络登录 | 给账号设口令，或把「帐户: 限制使用空密码的本地帐户只进行控制台登录」设为已禁用 |
| 1219 | 本机已经用**另一个账号**连过这台目标机 —— 常常是一条没有盘符的 `\\目标\IPC$` 会话 | 不用管：挂载会先断开旧会话再重试一次，成功的说明里会写「已自动断开旧会话 N 条」 |

#### 方案 3 为什么单独做前置检查

`net use` 连 WebDAV 失败时只会回一个 **67（找不到网络名）**，而它至少有三种原因：WebClient 服务没运行、BasicAuthLevel 太严、DAV 根目录在目标机上读不到。所以工具箱在调用 `net use` **之前**先按资源管理器的方式问一次自己的端点：

- 根目录读不到 → 直说「根目录 `X` 在目标机上读不到（PROPFIND 404）」，让你改「共享目录」；
- WebClient 没就绪 → 直说「BasicAuthLevel=1（需要 2）/ 服务未运行」，并提示这一步要管理员（改 HKLM + 启服务）。

不会再出现「明明是根目录错了，却告诉你策略太严」。

### 4.13 其他

座位号 → 自动填好 IP/掩码/网关/DNS 并给出解释与命令预览；「自动监听」下方是它自己的轮询间隔
与「画面停多久算结束」。另有广播画面直连（不走 ScreenRender，见 §16）。

![其他](docs/screenshot-other.png)

### 4.14 菜单与快捷键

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
底部工具页（内存 patch / 备份管理 / 假截图 / 广播窗口化 / ffmpeg 补丁）。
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

## 8. 远程控制（SYSTEM Agent 会话）

1.29.1 起它是顶部独立的一级页签；投放后在目标机以 SYSTEM 身份建立一条反向 TCP 会话，
用于取证与运维：执行命令、浏览/传输文件、截图。GUI 与 CLI 共用
[features/agent/](oseasy_toolkit/features/agent/)，投放报文仍是 9030 的 `killallproc`。

### 一键投放

1. 勾选「已获授权」，填目标 IP；
2. 点「投放 Agent」（端口自动挑选，无需手工指定）；
3. 状态灯按 `投放中 → 等待反连 Ns → 已连接` 变化，反连成功即自动连接、自动列出当前目录。

需要固定端口时取消「自动端口」，填脚本 HTTP / 反连；状态栏会显示实际使用的两个端口。
（早期版本还有一个「回传 HTTP」端口，实际没有任何代码往里投递数据，已删除。）
「取消」停止本次投放并关闭本地服务；「断开」结束会话（可再投放）。

发送侧的结论会**当场给结论**：目标机 9030 没有监听（MMPC 服务没启动或已停止）时，
目标机回过来的 ICMP 端口不可达会被就地接住，状态灯直接跳到「投递失败（9030 未监听）」，
会话日志写明要做的事——不会再进「等待反连 Ns」白等到超时（见 CHANGELOG §108）。

### 一键连接全部（1.29.0）

动作栏的「批量连接」会打开**扫描对话框**（与 9030 命令页同一套）：先扫描局域网，
在表格里勾选要连的机器（支持搜索过滤、仅 9030 在线、反选、全选、导出），
再点「连接选中」逐台投放 Agent。

为什么不再「一键全部」：扫到多少就连多少不可控（现场 100+ 台里常混着不该连的机器），
而且没有核对机会。现在勾选后才连，**不受 8 台上限约束**。

### 断开、掉线与自动恢复（1.29.0）

所有目标共用一个脚本服务和一个反连端口（默认 8080 / 4444），这样目标机才知道该回哪儿。

| 你怎么离开的 | 目标机上会发生什么 |
| --- | --- |
| 点「断开」/「关闭目标」 | 脚本收到 `BYE` → 回执 → **清理自身** → 退出（内存执行没有文件可删） |
| 正常关闭工具箱（右上角 ✕） | 同上，退出钩子里逐个发 `BYE` |
| 工具箱闪退 / 任务管理器结束 | 脚本**不退**，每 10 秒重连一次 |
| 网络中断 / 目标机重启 | 同上，脚本保活重连，不退出 |

脚本回来时：命中已有目标 → 弹窗「请求恢复连接…是否恢复？」；工具箱里没有它的记录
（闪退后重启最典型）→ 弹窗「请求接入…是否接入？」。**选「否」等同主动断开**：发 `BYE`
让脚本清理自身并退出。已在线的目标又连进来（重复投放/重连很快）会静默替换，不打扰人。

恢复提示只看「谁敲了门」，不依赖工具箱本地的目标缓存；工具箱侧只需要那两个固定端口还在。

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

    7777 频道广播 channel=2（频道 1） teacher_ip=10.0.0.5
    8040 cmdType=500(行为管控) f1=1 f2=2 JSON={"apps": [...]}
    7778 屏幕帧 magic=aabb 分片=0/3 1920x1080 帧号=42 NAL=5
    9003 cmd=0x0E(enable) f1=1 f2=2 len=32
    HTTP GET /channel_register ...（8002 通道服务器）

### 上传（默认关，需填地址）

抓完包还要人工拷文件很麻烦，所以提供一条可选通道：填了接收端地址，就把抓到的记录**批量上传**
过去。工具不内置任何接收端地址，必须自己给。

    POST http://<接收端地址>/upload?name=<会话名>
    正文 = 若干条记录的纯文本（每条含时间/五元组/长度/解析，附载荷 hex，hex 上限 2 KiB）

- 地址只有两个来源：界面的「地址」框、CLI 的 `--upload-url`。留空则**完全不上传**，只落本地；
  界面「上传」勾选框默认不勾，CLI 不给 `--upload-url` 即纯本机落盘（`--no-upload` 可显式声明）。
- 攒批策略：每 **5 秒**或满 **200 条**发一批（`--upload-interval` 可调），单批上限 900 KiB
  （接收端单次 POST 上限 1 MiB）。失败整批留在队列里下轮重试，队列上限 5000 条，超出丢最旧并计数。
- 会话名默认 `<本机IP>_<时间>_<随机4位>`，同一轮抓包的所有批次写进接收端的同一个日志文件。
- 接收端可以是任何能收 `POST /upload?name=` 的服务（几十行 `ThreadingHTTPServer` 即可）。
  带网页控制台的自用实现提供：`GET /view?f=[&tail=N]`、`GET /dl?f=`、`GET /zip`、`GET /status`
  （统计卡片、会话搜索/排序、行内查看与下载、打包下载、日志查看器）。
- **注意这是数据外发**：一旦填了地址，抓到的报文（含 hex）就会发过去；默认不填即不外发。
  地址请填自己的接收端，别指向别人的机器。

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
    python3 -m oseasy_toolkit capture -t 30 --no-upload            # 显式声明不外发（默认即如此）
    python3 -m oseasy_toolkit capture -t 30 --upload-url http://10.0.0.9:8091/upload

### 能力边界（务必清楚，否则会误判成「没抓到」）

- 任何单机方案都只能抓「到达本机网卡」的包。教师机发给**别的**学生机的单播（如 8040 管控），
  在没有交换机镜像口时抓不到——想抓就把工具跑到目标机上，或接镜像口。
- `listen` 模式看到的是「广播/组播/发给本机」，因此 8002/8003/9100 这类 TCP 会话看不到；
  TCP 只有 `raw` 模式能抓。
- `raw` 模式需要管理员；非管理员时程序会明确报错并提示改用 `listen`，不会静默抓到 0 个包。
- 上传默认关闭：只有显式填了接收端地址才会外发，否则抓到的内容只落本机。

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
| 源 IP | 空（用本机地址） | 发送用的源地址；填临时第二 IP 可避开「同 IP 重上线」导致的踢人 |

### 源 IP：为什么不能直接用本机地址

教师端的 9003 会话表以**对端 IP** 为键（端口被强制清零，见 `docs/analysis/scan-drop-rootcause.md`
§2.5–2.6）。同一 IP 再来一条 TCP 连接，它会先向旧会话发 `0x56` 告别帧、再处理新连接；崩溃之后
它的监控线程已经不在，不会再有后续连接——于是教师端屏幕上所有人保持最后一帧，**只有发送方那一格
显示掉线**。

这一页因此加了「源 IP」：

- **留空** = 由「临时 IP」自动挑一个地址；只有取消勾选「临时 IP」且留空，才用本机地址发送。
- **填一个同网段的临时地址**并勾选「临时 IP：开始前加、结束后删」：开始前自动挑一个空闲地址加到
  网卡上（Windows 走 `netsh interface ipv4 add address`，Linux 走 `ip addr add`），发送 socket
  `bind` 到它；结束后（含异常与手动停止）一定删掉。教师端看到的是另一台「学生」，被踢的是那个
  地址，本机会话不受影响。

挑地址从网段末尾往前 `250 → 249 → 251 → 248 → 247`，每个都先用 ARP 判活：有人应答就跳过；
本机自己的地址与网关永远跳过。加地址要改网卡配置，因此需要管理员权限。


### 教师机 IP：全局能力（供后续功能复用）

「自动获取」监听 7777 的 `teacherip` 广播，按 `skin/core.conf` 里的 `/channel/N/`
（掩码 `1<<N`）过滤。这套能力不绑在崩溃功能上，分三处提供：

- 逻辑层：`features/discovery/teacher_finder.py` —— `parse_teacherip` / `read_channel` /
  `resolve_channel` / `find_teacher`
- 控件层：`app/gui/common/picker.py` 的 `TeacherIpPicker`。哪个页面要教师机 IP，直接
  `TeacherIpPicker(parent, app, on_log=self._log)` 嵌进去，`shutdown()` 会叫停监听。
- CLI：`python3 -m oseasy_toolkit find-teacher --timeout 8 --channel 3 --json`
  （`--channel` 收**频道号**；要按报文原值过滤用 `--mask 8`）

**掩码还是频道号**：7777 报文里的 `channel` 是掩码（第 n 个频道 → 掩码 `1<<n`，
频道 2 就是 4）。界面、日志、CLI 一律说频道号，换算集中在 `core/channel.py`；
`parse_teacherip()` 返回的 `channel` 仍是报文原值，`channel_no` / `channel_text` 是换好的。

行为要点：频道不匹配时报 `channel_mismatch` 并列出实际听到的频道（“没收到”与“频道不对”分开）；
可提前取消；绑定失败会把系统异常原文带回来。

### 实现位置

    domain/crashpayload.py      载荷模板与常量（纯函数）
    features/crash/source.py    临时第二 IP 的生命周期（挑空闲/加/删）
    platform/alias.py           加/删网卡地址的命令（跨平台，纯拼装）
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
H.264，之后有**两条交法**（顶部「收流方案」下拉二选一）：

- **新方案「直连」（默认）**：整帧裸 H.264（Annex-B）直接喂给解码器，**不封 TS、不起 HTTP**。
  路径与官方 ScreenRender.exe 一致（它也是收分片 → 解码 → 直传纹理），延迟最低；
  这条路上 VLC 用不了（它要容器），所以那个单选会置灰。
- **现有方案「TS」**：再封成 MPEG-TS 挂到本地 HTTP（http://127.0.0.1:17778/live.ts），
  兼容外部播放器（PotPlayer / VLC 直接打开）。

官方 ScreenRender.exe 全程不参与。

### 用法

1. 填教师机 IP —— 可直接点「自动获取」听 7777 广播自动识别（频道规则见高级页同款控件）；
   组播组留空则按 `229.1.<IP 第 3 段>.<第 4 段>` 推，输入框右边会实时显示推导结果。
2. UDP 端口默认 7778，HTTP 端口默认 17778，都可改（本机端口被占用时换一个）。
3. 顶部两层：第一行「收流方案」（直连 / TS，默认直连），第二行「画面样式」三选一
   **ffmpeg 原生窗口** / **自带窗口（Tk 自绘，默认）** / **VLC 窗口**。切方案会停掉当前收流，
   需要重新点「开始收流」。
4. 选 **ffmpeg 原生窗口** 时，点「开始收流」会先弹一个询问：要不要顺手给那份 ffmpeg 打「整窗刷」补丁
   （只改 16 个字节，写前自动留 `ffmpeg.exe.bak`）。点「是」就当场补上，之后拉大窗口也不再花屏；
   点「否」照常启动，只是拉大窗口会花屏 —— 事后还能在补丁页的「ffmpeg 补丁」里补。
5. 「自动监听」默认**不勾**；勾上即**全局常驻监听**：与当前在哪个页签、窗口是否在前台都无关 ——
   它自己加入教师机的组播收一个包来判断「有没有广播」。**发现广播不会直接启动**，而是弹一个
   置顶询问框（组播地址 / 来源 / 首包字节），点「是」才启动接收并开画面，点「否」继续等下一次。
   收流起来后探测器自动让位（不跟正式收流抢同一个 UDP 端口），停止收流后又重新武装；
   手动关掉播放窗口后，本轮广播不再打扰。
   不勾则完全手动：点「开始收流」才开始。
6. 「播放器」留空时按方案自动找：ffmpeg 原生窗口与自带窗口找 `ffmpeg.exe`（优先学生端安装目录，
   其次 PATH），VLC 找安装目录自带的 `vlc.exe`；也可以「浏览」手工指定。
7. 运行状态卡片实时显示分辨率、帧率、累计帧/包与丢包、播放器状态。
9. 也可以完全自己播：把收流方案切到「TS」，点「复制地址」拿到
   http://127.0.0.1:17778/live.ts（VLC / PotPlayer 直接打开即可）。直连方案没有地址可复制。

### 画面方案怎么选

| 方案 | 用什么 | 窗口能否自由拉伸 | 说明 |
|---|---|---|---|
| **ffmpeg 原生窗口** | `ffmpeg -f sdl` | 未打补丁时**不能**（拉大就花）；打过「整窗刷」补丁后能 | 启动前会问要不要打补丁；补丁只改 16 字节、自动留 `.bak` |
| **自带窗口（Tk 自绘，默认）** | 工具箱自己画 + `ffmpeg.exe` 解码 | **能**：等比居中 + 自动黑边 | 只借 ffmpeg 解码，呈现自己做；不依赖任何播放器 |
| **VLC 窗口** | 安装目录里的 `vlc.exe` | 能 | 真正的播放器，界面归 VLC；`libvlc.dll` / `libvlccore.dll` / `plugins\`（35 个子目录）都在 |

（另有一个隐藏档 `ffplay`，只在装了 ffmpeg 套件、带 `ffplay.exe` 的机器上可用；学生端安装目录里没有。）

### 窗口大小：为什么能随便拉

学生端自带的是 `FFmpeg version N-77953-gcc83177`（2016 年初的快照），它用的是 **SDL 1.2 的
`sdl` 输出设备**。那个设备其实算了等比与居中，窗口拖动时也会重建画面，只是每帧最后一步
`SDL_UpdateRect()` 只把「画面矩形」推上屏幕，刷黑的四周从不推上去 —— 黑边那块就留着窗口里原来的
像素，也就是「拉大就花屏」（一处一行的上游 bug，见分析文档第 2、3 节）。同样一段流用 `ffplay`
打开却完全正常，可见问题在呈现层，不在流。

工具箱把这件活接了过来：`ffmpeg` 只负责「按目标像素尺寸解成 rgb24 裸帧」，窗口自己开
（黑底画布 + 等比居中贴图），拖动窗口只是换一个解码尺寸，所以怎么拉都不会变形、也不会有残影。
复现命令、四份对照截图与源码行号见
[`docs/analysis/cast-window-resize.md`](docs/analysis/cast-window-resize.md)。

如果你更想继续用 ffmpeg 自己的窗口：补丁页的「ffmpeg 补丁」能给那份 `ffmpeg.exe` 打上「整窗刷」
补丁（只改 16 个字节），打完那一档也能自由拉伸、等比加黑边。定位过程与 wine 端到端验证见
[`docs/analysis/ffmpeg-sdlrect-patch.md`](docs/analysis/ffmpeg-sdlrect-patch.md)。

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

#### 延迟是怎么来的（1.28.31 实测）

用抓包样本按原始节奏重放量出来的账：1920×1080、**7.7 fps**、每 5 帧一个 ~223 KB 的关键帧
（单帧发送最长 235 ms）。「写出一帧 → 播放器吐出这帧」的固定延迟：

| 参数 | 每帧延迟 |
| --- | --- |
| ffmpeg 默认 | 首帧 6.5 s |
| 只加 -fflags nobuffer | 1.30 s |
| 现行低延迟参数 | **1.08 s** |

**延迟不随时间增长**（不是越积越多），省下的时间来自三处：每客户端队列从 64 帧降到 3 帧
（30 fps 下 64 帧 ≈ 2.1 s，满了丢最旧而不是断开）、VLC 缓存从 1000 ms 降到 150 ms 并关掉
网络时钟同步、以及解码参数里的 low_delay / avioflags / max_delay / probesize / analyzeduration。
剩下约 1 秒是 H.264 解码重排 + 发送端关键帧突发，播放端动不了 —— 再压只能绕过 ffmpeg
自己解 H.264。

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

## 版本历史

逐版本的改动记录在 [`docs/CHANGELOG.md`](docs/CHANGELOG.md)：README 只保留「是什么、怎么用、
界面长什么样、有哪些限制」，每个版本改了什么、验证到哪一步都在那份里。

编号是两边共用的一套：本文档是 §1…§17，CHANGELOG 从第 18 节起接上。文中出现的
`CHANGELOG §N` 指 `docs/CHANGELOG.md` 的第 N 节，裸 `§N` 指本文档自己的节。

按版本倒序（新到旧）：

| 版本 | 位置 | 内容 |
| --- | --- | --- |
| 1.42.0 | CHANGELOG §129 | 频道归一：7777 报文里的 `channel` 是掩码，首页/控件/抓包一律改成显示频道号 |
| 1.41.0 | CHANGELOG §128 | 三栏配平：日志框默认宽度撑爆窗口，9030/8045 中间列被挤到 227px |
| 1.40.0 | CHANGELOG §127 | 留白收起：远程控制输出框可收起、配置页日志压到 5 行 |
| 1.39.0 | CHANGELOG §126 | 布局收口：共用折叠组件 + 三页宽度重排 |
| 1.38.0 | CHANGELOG §125 | 说明归位：统一折叠组件 + 教师页布局 |
| 1.37.0 | CHANGELOG §124 | 界面减负：折叠默认收起 + 投屏页分子页签 |
| 1.36.0 | CHANGELOG §123 | 界面复位：页签名、授权标注、说明折叠 |
| 1.35.1 | CHANGELOG §122 | 契约测试加固：分帧单位与握手分支对账 |
| 1.35.0 | CHANGELOG §121 | 协议对账：一份规格 + 契约测试（收敛第一步） |
| 1.34.2 | CHANGELOG §120 | 细节归位：扫描默认排序与箭头修正、授权变量全局统一 |
| 1.34.1 | CHANGELOG §119 | 并发收口：退出/握手/首页采集三处串行改并行，另修 3 个 P3 |
| 1.34.0 | CHANGELOG §118 | 结构收敛：「其他」页拆成包（common/cast/net/tab）、转发层独立、扫描结果表重建去抖 |
| 1.33.1 | CHANGELOG §117 | 可靠性一批：心跳单实例、扫描重入、远端结果串台、断线检测与下载两阶段写 |
| 1.33.0 | CHANGELOG §116 | 远端可信：预填命令全部可用（新增 osconfig/mount）、掉线不再假装远端、反连口令 HELLO4、下载路径净化 |
| 1.32.0 | CHANGELOG §115 | 所有页面接入远端执行：参数明确的直接映射 CLI，复杂的走远端命令确认窗 |
| 1.31.0 | CHANGELOG §114 | 「一键全部」改「批量连接」：弹扫描对话框勾选后连；对话框重做（搜索/过滤/反选/快捷键） |
| 1.30.2 | CHANGELOG §113 | 一键连接全部修复：首次回连不再弹窗、不再被 8 台上限截断、共享通道并发安全 |
| 1.30.1 | CHANGELOG §112 | Windows Actions 验证：3.8/3.11 全绿（编译/selftest/分层/远端链路） |
| 1.30.0 | CHANGELOG §111 | 顶部全局执行方（本机/远端单选）+ 远端执行框架（投完整体跑 CLI）+ 修确认框溢出 |
| 1.29.1 | CHANGELOG §110 | SYSTEM Agent 拆成独立一级页签「远程控制」；9030 页只留命令发送 |
| 1.29.0 | CHANGELOG §109 | Agent 大改：断线自回（脚本保活重连+恢复弹窗）、主动断开即清理、一键连接全部设备 |
| 1.28.34 | CHANGELOG §108 | 投放 Agent 不再白等：目标 9030 未监听（ICMP 拒绝）时当场判失败并回收端口 |
| 1.28.33 | CHANGELOG §107 | 取消「自动监听」不再卡界面（stop 只置位、probe 按 200ms 分片可中断） |
| 1.28.32 | CHANGELOG §106 | 新增「直连」收流方案（裸 H.264 → stdin，不封 TS/不起 HTTP）；模式选择改成「方案下拉 + 三个画面样式单选」，默认直连 |
| 1.28.31 | CHANGELOG §105 | 广播画面延迟：每客户端队列 64→3 帧、VLC 缓存 150ms、解码参数升级、首帧 PTS 1s→0.1s |
| 1.28.30 | CHANGELOG §104 | WebDAV 走 67 的两条路：映射子目录 /dav/ + 代理探测与绕过提示 |
| 1.28.29 | CHANGELOG §103 | 挂载实机修复：BasicAuthLevel 解析（0x2）、ready() 三元组、1327 一键放开空口令策略 |
| 1.28.28 | CHANGELOG §102 | 多目标自动端口不再撞车（先绑定后生成）+ 拖放改为「入队轮询」（修闪退） |
| 1.28.27 | CHANGELOG §101 | 新增「首页」：本机/OsEasy/运行状态/教师机/工具箱一屏看完（骨架先画、后台逐项回填） |
| 1.28.26 | CHANGELOG §100 | 控制台启动进度（阶段+耗时+导入账本）+ 页面模块按需导入（构造 170→72 ms） |
| 1.28.25 | CHANGELOG §99 | 启动提速：页签按需构建 + 网卡枚举缓存（构造 357→170 ms，外部进程 22→1） |
| 1.28.24 | CHANGELOG §98 | 挂载页可用性：原文不丢 / 1219 自动重连 / DAV 根目录与端点自检 / 诊断+复制报告 |
| 1.28.23 | CHANGELOG §97 | 自动监听改为全局探测 + 置顶弹窗确认 |
| 1.28.22 | CHANGELOG §96 | 三方案平铺 + 修补询问 + 原地补丁 + 自动监听真自动 |
| 1.28.21 | CHANGELOG §95 | 补丁页加「ffmpeg 补丁」：16 字节修掉花屏 |
| 1.28.20 | CHANGELOG §94 | 更正：缺的是「最后一刷」，一行补丁与取舍 |
| 1.28.19 | CHANGELOG §93 | 广播画面自己画：窗口随便拉，等比加黑边 |
| 1.28.18 | CHANGELOG §92 | 移除 D 路实验实现，计划转记 ROADMAP |
| 1.28.17 | CHANGELOG §91 | 更正：现场用临时 IP，别借真学生的连接 |
| 1.28.16 | CHANGELOG §90 | 崩溃教师端可换源地址发送 |
| 1.28.15 | CHANGELOG §89 | 抓包上传改为显式配置（默认不外发） |
| 1.28.14 | CHANGELOG §88 | 变更日志独立成册，README 只留使用与参考 |

更早的版本见 CHANGELOG 开头的索引表。
