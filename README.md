# OsEasy-ToolKit

Os-Easy 多媒体教学系统的协议分析与本机资产自检工具集。项目以分层、解耦的多模块结构组织，
同一套业务逻辑同时提供图形界面与命令行两种运行方式，用于在自有或已获书面授权的资产上
验证教学系统的通信行为、配置状态与补丁效果。

| 项目 | 说明 |
| --- | --- |
| 当前版本 | 1.49.23 |
| 运行环境 | Python 3.8 及以上；Windows 为主要目标平台，Linux 可运行除 Win32 原语外的功能 |
| 依赖 | 仅标准库；Windows 64 位内置 psutil（随包分发，无需安装）；伪学生端抓屏走 Windows 自带 GDI/GDI+；教师端学生缩略图、远程控制桌面预览与屏幕广播优先调用 ffmpeg（复用首页启动检测并缓存的 OsEasy 安装目录自带 `ffmpeg.exe`，其次默认安装目录 / `PATH`），不可用时回退 Tk 原生渲染；非 Windows 或内置抓屏失败时可选 Pillow/ffmpeg 后备；root 权限（二层帧、netns 实验） |
| 入口 | `python3 main.py`（图形界面）、`python3 main.py <子命令>`（命令行） |
| 许可证 | 见文末「许可」一节 |

> 使用教程见 [`docs/guide/index.md`](docs/guide/index.md)；各功能的实现原理见 [`docs/development/tools/`](docs/development/tools/)。

> **使用前提**：本工具包含 ARP 投毒、SYSTEM 权限代理、远程命令执行等具有攻击性的能力。
> 仅可在自有资产或已取得书面授权的环境中使用，并须遵守所在地法律法规与所在单位的
> 安全管理制度。作者不对使用者的用途承担责任。

## 目录

1. [项目概述](#1-项目概述)
2. [功能特性](#2-功能特性)
3. [系统要求与兼容性](#3-系统要求与兼容性)
4. [安装与运行](#4-安装与运行)
5. [图形界面](#5-图形界面)
6. [关键操作](#6-关键操作)
7. [命令行](#7-命令行)
8. [配置](#8-配置)
9. [目录结构](#9-目录结构)
10. [数据与兼容性](#10-数据与兼容性)
11. [已知限制](#11-已知限制)
12. [安全与合规](#12-安全与合规)
13. [开发与测试](#13-开发与测试)
14. [版本策略与文档](#14-版本策略与文档)
15. [参考项目](#15-参考项目)
[附录 A：端口与协议速查](#附录-a端口与协议速查)
[附录 B：常见问题](#附录-b常见问题)
[许可](#许可)

## 1. 项目概述

Os-Easy 教学系统由教师端、学生端与若干常驻服务组成，通信跨越 9003、9030、8045、7777、
7778、8040 等多个端口。本工具针对这些通信面提供三类能力：

| 类别 | 内容 |
| --- | --- |
| 协议实现 | 按抓包结果实现教师端与学生端会话，可发送、接收并逐帧记录协议交互 |
| 状态核验 | 读取安装目录、配置文件、服务与进程状态，报告与出厂状态的差异 |
| 资产自检 | 检查补丁有效性、连接数上限、关机拦截、加密狗依赖等部署约束 |

代码组织遵循单一来源、单向分层与界面逻辑分离三项约定，由自动化检查强制；
分层细节与各层职责见 [`docs/development/ARCHITECTURE.md`](docs/development/ARCHITECTURE.md)。
图形界面按需加载：启动时只构建首页，其余页签在首次打开时才导入模块并构造控件。

## 2. 功能特性

| 功能域 | 能力 | 图形界面 | 命令行 |
| --- | --- | --- | --- |
| 环境 | 自绘环境页 + 设备列表：按本机全部网段分组扫描设备，组内显示首页缓存的教师机 IP 与频道 | 环境 | — |
| 9003 伪学生端 | 自绘主题三栏布局；身份上报、缩略图、目录应答、策略/命令/日志、收发消息（0x10）、电子举手（0x11）、签到应答（0x0B）、提交作业（0x60/0x2F）、电子白板（0x71）、奖励排行榜/红花（0x73/0x74）、答题/录制/黑屏事件、8555+9100 文件接收；断线重连、零文件回传 | 伪学生端 | `student`、`zero` |
| 伪教师端 | 握手、策略下发、黑屏/键盘锁、右侧收发消息（学生互发文本）、远程命令、心跳、缩略图多学生视图、7777 广播、脚本重放、自定义帧；课堂功能区支持屏幕/区域广播（拉起 ScreenSender.exe）、学生演示、遥控监看、击鼓传花、电子抢答、音乐播放、电子点名、作业文件下发（8555/9100 完整推送）、试卷通知、电子白板、屏幕录制/回放、远程开关机与固定位置上机 | 伪教师端 | `teacher` |
| 9030 命令 | 19 条命令的单项与批量发送、回包校验、5 组预设、导出 | 9030 命令 | `mmpc`、`mmpc-regress` |
| 远程控制 | 目标端代理投放、命令终端、文件浏览、多目标并行、断线重连 | 远程控制 | `agent` |
| 8045 命令 | 6 条命令、回包契约判定、监听者与进程快照探针 | 8045 LissHelper | `liss` |
| ARP工具 | 投毒与恢复、dry-run 预演、netns 三段实验 | ARP工具 | `arp`、`arp-lab` |
| 补丁 | 3 个文件方案、9 条内存补丁、10 个扩展目标、密码读写、USB/网络解锁、广播窗口化 | 补丁 | `patch` |
| 抓包 | 实时抓取指定端口流量、逐包载荷识别、raw 模式写 pcap | 抓包 | `capture` |
| 局域网发现 | 网段识别、ICMP/TCP/协议指纹探测、ARP 补 MAC、并发扫描 | 局域网扫描对话框 | `scan` |
| 配置编辑 | 环境页的自绘配置子页；`core.conf` 键值读写、密码重签、角色写入；MMPC 服务状态检测、启动/停止/重启/停止并删除/创建服务 | 环境 → OsEasy 配置 | `osconfig` |
| 界面主题 | 全 GUI 自绘 ttk 主题（oseasy，显示名 OE）；顶栏「主题」下拉可在 OE / VISTA / CLAM 之间实时切换并记住选择 | 顶栏「主题」 | — |
| 统一日志区 | 独立 `LogArea` 组件：标题 + 日志面板 + 保存/清空按钮；支持共享日志与折叠；伪教师端保留自绘日志卡片并同样带保存/清空 | 各页日志区 | — |
| 挂载 | 以 WebDAV、SMB 或代理方式把目标机目录映射为本地盘符 | 挂载 | `mount` |
| 解锁 | 十个键盘/桌面解锁动作，按驱动行为实现 | 解锁 | — |
| VOI 还原 | 还原方式读取与修改、策略写入点补丁、重启客户端、日志查看 | VOI 还原 | — |
| 管理员提权 | 启动时检测管理员权限，非管理员可经 FodHelper 自动提权；提权后恢复临时写入的 `ms-settings` 注册表 | 左上角按钮 / 文件菜单 | — |
| 屏幕广播 / 本机 IP | 本机 IP 修改、屏幕广播直连播放与底部实时预览 | 屏幕广播 / 本机 IP | `netcfg` |

## 3. 系统要求与兼容性

| 项目 | 要求 |
| --- | --- |
| Python | 3.8 及以上（核心/CLI；CI 覆盖 3.8 与 3.11）。xenthon 0.4.4 需要 Python 3.12+ |
| 图形界面 | 默认 xenthon Fluent（Windows 10/11，`python -m pip install xenthon==0.4.4`）；旧 Tk 自绘界面保留，设置 `OSEASY_GUI_BACKEND=tk` 可启动 |
| 操作系统 | Windows 10/11（xenthon Fluent 与旧 Tk 界面）；Linux 可运行协议、抓包、扫描与旧 Tk 界面 |
| 权限 | 一般功能无需管理员；raw 抓包、二层帧发送、补丁写入、SYSTEM 代理需管理员；非管理员启动时会提示是否用 FodHelper 自动提权 |
| 内置依赖 | psutil 5.9.8（BSD-3-Clause），随包分发，位于 `oseasy_toolkit/vendor/psutil`；进程表、镜像路径、结束进程、服务状态与路径、内存总量优先用它，Windows 64 位生效，其它场合自动回落到内置 ctypes 实现 |
| 可选依赖 | ffmpeg/Pillow（伪学生端内置抓屏失败时的后备，以及非 Windows 环境）、`root` 权限（二层帧、netns 实验）、Npcap（Windows 发送二层帧） |

抓包与协议分析不需要 Wireshark、tshark 或 Npcap；raw 模式产出的 pcap 可用 Wireshark 复核。

## 4. 安装与运行

### 4.1 获取与安装

两种方式，任选其一：

1. 解压发行包（`OsEasy-ToolKit-v<版本>-<时间戳>.zip`），在解压目录直接运行；
2. 从源码安装：`python3 -m pip install .`，安装后提供 `oseasy` 与 `oseasy-gui` 两个命令。

### 4.2 图形界面

```
python3 main.py            # 无参数即启动 xenthon Fluent 图形界面
python3 main.py gui        # 显式指定（默认同样走 xenthon）
python3 main.py xgui       # 强制 xenthon
python3 main.py --version  # 打印版本
python3 main.py --selftest # 无显示环境下的结构自检
```

默认界面基于 [xenthon](https://github.com/Project-Xent/xenthon) 的 Fluent 原生窗口（`oseasy_toolkit/app/gui_xent`，15 个页面全部接入）。Windows 上未安装 xenthon 时会明确报错；非 Windows 因 Fluent 后端不可用，会回退旧 Tk 界面并提示。

```powershell
python -m pip install xenthon==0.4.4
python main.py
# 真实 xenthon 窗口逐页截图（15 页）
python tools/dev/xent_shots.py --out xent-shots
```

旧 Tk 界面仍完整保留：

```bash
OSEASY_GUI_BACKEND=tk python3 main.py
```

xenthon Fluent 界面由 Windows CI（`.github/workflows/xenthon-gui.yml`）真实运行 xenthon 0.4.4 后截图，15 个页面全部覆盖；全部原图与清单在 [`docs/assets/images/xenthon/`](docs/assets/images/xenthon/)。

| 首页 | 环境 |
| --- | --- |
| ![xenthon 首页](docs/assets/images/xenthon/xent-00-home.png) | ![xenthon 环境](docs/assets/images/xenthon/xent-01-environment.png) |
| 伪学生端 | 补丁 |
| ![xenthon 伪学生端](docs/assets/images/xenthon/xent-02-student.png) | ![xenthon 补丁](docs/assets/images/xenthon/xent-08-patch.png) |

全部 15 页：首页、环境、伪学生端、伪教师端、9030 命令、远程控制、8045 命令、ARP 工具、补丁、VOI 还原、抓包、高级、解锁、挂载、屏幕广播 / 本机 IP。

### 4.3 命令行

`python3 main.py <子命令>` 与 `python3 -m oseasy_toolkit <子命令>` 等价，完整参数见
[第 6 章](#6-命令行)。常用示例：

```
python3 -m oseasy_toolkit teacher --listen 0.0.0.0:9003 --handshake --policy clear
python3 -m oseasy_toolkit student --server 192.168.1.200:9003 --heartbeat 5
python3 -m oseasy_toolkit mmpc --type desktop-type --reply
python3 -m oseasy_toolkit liss --probe
python3 -m oseasy_toolkit capture --mode listen -t 30 -o probe.log
python3 -m oseasy_toolkit patch --dir "C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system" --verify
```

### 4.4 打包

```
python3 scripts/package.py              # 生成完整包与精简包
python3 scripts/package.py --list       # 只列出完整包文件
python3 scripts/package.py --list-core  # 只列出精简包文件
python3 scripts/package.py --no-latest  # 只生成带版本号的完整包
python3 scripts/package.py --out /tmp/x.zip
```

| 产物 | 内容 | 用途 |
| --- | --- | --- |
| `OsEasy-ToolKit-v<版本>-<时间戳>.zip` | 源码、文档、测试与工具脚本 | 归档与交付留痕 |
| `OsEasy-ToolKit-latest.zip` | 仅运行所需代码与 `BUILD-INFO.txt` | 部署到目标机直接运行 |
| `*.zip.sha256` | 校验文件 | `sha256sum -c` 验证 |

精简包不含 `docs/`、`tests/`、`tools/`、`scripts/` 与 `README.md`；包内顶层目录均为
`OsEasy-ToolKit/`，`BUILD-INFO.txt` 在打包时按当前版本生成。

### 4.5 启动性能

启动阶段、各步骤耗时与最慢的导入模块会实时输出到控制台：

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
  建页 伪教师端                        30.1 ms  累计   179.4 ms
<- 建主窗口                            117.5 ms  累计   180.1 ms
<- 进入主循环（窗口已绘制，可以操作了）     8.4 ms  累计   188.4 ms
--------------------------------------------------------------
启动完成：188.4 ms，共 9 步
最慢：建主窗口 117.5 ms，载入界面层 60.9 ms，进入主循环 8.4 ms
```

启动只构造首页，其余页签在首次打开时导入并构造；网卡枚举带 8 秒缓存，一次启动只查询一次。

| 指标 | 1.28.24 | 1.28.25 | 1.28.26 |
| --- | --- | --- | --- |
| 构造主窗口 | 357 ms | 170 ms | 72 ms |
| 启动时构造的页签 | 12 | 1 | 1 |
| 启动时导入的页面模块 | 12 | 12 | 1 |
| 启动期创建的外部进程 | 22 | 1 | 1 |

以上为 Linux + xvfb 环境的中位数；Windows 的绝对值更高，但优化的对象相同。

输出开关：输出被重定向到管道或文件时默认静默；设 `OSEASY_STARTUP_LOG=1` 强制开启，
`OSEASY_NO_STARTUP_LOG=1` 强制关闭。

维护约定：页面构造函数内不得创建外部进程或查询注册表、服务；遍历页签须使用
`app.built_page(attr)` 与 `app.built_tabs()`；系统状态经由缓存读取并在需要时显式刷新。
## 5. 图形界面

窗口顶部为执行方栏：左侧选择本机或远端执行，右侧常驻显示当前设备摘要 ——
本机地址、当前教师机地址与频道。摘要与首页读同一份缓存，不额外扫描。
本机/远端选择区（执行方）与「刷新教师机列表」前各有一条竖分隔线；远端主机下拉
实时同步「远程控制」页已连接目标，不再提供手动刷新按钮。「刷新教师机列表」清掉
教师机列表缓存后重新监听 7777 广播，结果同步到首页教师机卡片与各页的教师机输入框。
管理员提权统一收在左上角菜单「文件 → 尝试提权」，与 SYSTEM / TrustedInstaller 同级。

界面默认使用自绘 ttk 主题 `oseasy`：所有 `ttk.Button / ttk.Entry / ttk.Combobox /
ttk.Checkbutton / ttk.Radiobutton / ttk.Notebook / ttk.Treeview / ttk.Scrollbar /
ttk.Spinbox / ttk.Progressbar` 等标准控件由主题统一换肤，页面代码保持标准控件类不变。
通用页与 OsEasy 配置页/伪教师端统一为白卡片风格：白色底、浅色分组标题条与深蓝标题、
橙色勾选/单选强调、白色表格与滚动条轨道。主操作按钮统一为品牌蓝 `#2069bd` + 白字（对比度 5.5:1，禁用态浅蓝底灰蓝字），标题栏次要按钮改为同栏底描边，橙色只保留在页签下划线、分组标题竖杠与选中强调等点缀上。分页页签与伪教师端顶部导航一致：选中项不画
方块底，而是在标签下方显示橙色横条；每个 `ttk.LabelFrame` 标题左侧自动带橙色竖杠。
页签下划线采用仿 Microsoft Office 的动画细节：切换页面时横条从旧页签底部滑动到新页签，鼠标未悬浮时横条居中且两侧留白（约 68% 宽度），悬浮选中页签时展开到整格宽度，悬浮未选中页签时显示灰色下划线；全局 `ttk.Notebook`（覆盖 `oseasy` 主题下所有内嵌子页签）与伪教师端/弹窗自绘 `ThemeTabs` 均启用，动画使用 180ms 滑动与 140ms 悬停缓动，指示条画在 Canvas 上逐帧只更新图元坐标（10ms 帧间隔），切页滑动经 `after_idle` 后再延后到页面重绘完成启动，Windows 下开启 1ms 定时器精度；主 Notebook 采用自绘轻量页签条（固定宽度标签，选中加粗不改变布局）+ 常驻页面栈（`tkraise` 切换，不再整页取消/重新地图，也不再每次切页重绘 ttk 页签；内容区几何只在主题/尺寸变化时更新，切页不再重复 `place`/`lift`），`ThemeTabs`/`PageTabs` 的页面也常驻，页签几何缓存仅在尺寸/主题变化时重测；覆盖 Canvas 仅在尺寸变化时定位、Configure 事件 30ms 防抖；切到原生主题时隐藏自绘动画条；首次点击尚未构建的页签会先建页再选中，一次点击即可切换。拖动主窗口（位置变化且尺寸不变，140ms 防抖；resize/最大化不触发）期间暂停动画与后台定时器/悬停提示更新，停手后自动恢复，避免与 Windows modal move loop 抢主线程。

顶栏最右侧的「主题」下拉为「OE / VISTA / CLAM」（全大写，可用项随平台变化）：OE 是自绘 ttk 主题 oseasy，
VISTA / CLAM 为系统 ttk 原生主题（Windows 同时提供 VISTA 与 CLAM，Linux 提供 CLAM），底栏「主题」文案同步更新，
选择写入 `prefs.json`，下次启动沿用。
纯 tk 控件（Text / Listbox / Entry / Menu / Toplevel）也随主题刷新；教师端
等纯自绘卡片/页签控件与深色终端保持自身配色。

所有页面的日志区统一使用独立组件 `common/log_area.py` 的 `LogArea`：标题、日志面板与底部
「保存 / 清空」按钮由组件统一提供，补丁页多子页通过 `LogFanout` 共享同一份日志并同步清空；
首页与挂载页支持默认收起、来消息自动展开；抓包页在同一底栏追加「打开输出目录 / 清空表格」。
伪教师端继续使用自己的自绘 `SectionCard + ThemedLog + ThemeButton`，并补齐同位置的保存/清空按钮。

窗口内页签自左向右依次为：首页、环境、伪学生端、伪教师端、9030 命令、远程控制、
8045 LissHelper、ARP工具、补丁、VOI 还原、抓包、高级、解锁、挂载、屏幕广播 / 本机 IP。
页内嵌套的子页签随该页显示。
下文截图由 `python3 scripts/shots.py` 在 xvfb 下按当前版本生成，统一存放在
`docs/assets/images/`；界面改动后未重拍时 `tests/smoke.py` 会失败。

### 5.1 首页

集中展示本机与教学系统的当前状态，数据分五项逐步回填，不阻塞界面构建。

| 分组 | 内容 |
| --- | --- |
| 本机 | 计算机名、当前用户、系统与架构、CPU 型号与核数、内存、本机 IP、网卡 MAC、当前权限（普通用户 / 管理员 / SYSTEM / TrustedInstaller） |
| 安装与版本 | 安装目录（检测不到时显示「未知」）、`version` 文件版本、TeaSide.ini 角色、`skin/core.conf` 频道、实际路径、缺失文件、安装盘剩余空间 |
| 运行状态 | MMPC 服务状态、厂商进程（MMPC / Teacher / Student / ScreenRender / MultiClient）、屏幕广播流（按当前教师机地址探测 7778 组播） |
| 教师机 | 本机频道、广播窗口内发现的教师机数量与地址、报文中的频道（报文为掩码，界面显示换算后的频道号并附原值） |
| 工具箱 | 版本、Python、位数、启动耗时、页签数量 |

操作：刷新、打开安装目录、复制报告；教师机列表刷新统一在顶部栏进行。

安装目录按「服务（MMPC 等）→ 进程（Student / Teacher / MultiClient 等）→ 未知」定位：
服务与进程的落地路径比固定目录更可信，都取不到时界面直接写「未知」，不做猜测。

教师机扫描在启动后自动执行一次，与界面绘制并行：窗口先出现，扫描结果随后回填，
不阻塞启动。结果缓存 120 秒，供顶部摘要与其它需要教师机地址的功能直接读取，
不再各自绑定 7777；需要强制重扫时用顶部「刷新教师机列表」（先清缓存再扫）。
高级「崩溃教师端」页的教师机 IP 自动取自该缓存，不再提供独立的获取按钮。
文件类读取缓存 5 秒。

![首页](docs/assets/images/screenshot-home.png)

### 5.2 环境

位于首页右侧的第二个顶层页；环境页及其子页面统一使用伪教师端/伪学生端同款自绘主题
（深蓝标题栏、自绘子页签、卡片、多选下拉与设备表格）。

- **设备列表**（第一个子页）：
  - 「扫描范围」自动识别本机所有非回环 IPv4 网段，默认全部勾选；可取消不想扫描的网段，点「开始扫描」后
    在后台按网段扫描，结果按网段分组展示。
  - 呈现方式默认「卡片」，可切换「列表」；两种模式都只显示 IP 与 MAC，点击任一设备查看右侧详情。
  - 扫描结果组内默认把教师机置顶；每个网段分组标题下显示该网段缓存的教师机 IP 与频道（如
    `192.168.1.200（频道 2）`）。教师机信息只读首页 7777 探测缓存，本页不会重复探测；首页启动扫描或
    顶部「刷新教师机列表」完成后，环境页同步更新。
  - 右侧详情栏从扫描范围顶部开始向下占满内容区，内容过长可滚动。未选中设备时显示完整本机信息（主机名、用户、
    系统、架构、处理器、内存、Python、IP、MAC、权限、角色）并显示可用操作；选中设备后显示 IP、MAC、所属网段、
    角色，并列出 9030 端口是否可达与 MMPC 服务状态（9030 端口不可达判为 MMPC 服务未启动）。
  - 普通设备 / 本机显示 9030 快捷操作：退出学生端、重启学生端、停止网络管控、停止移除屏幕广播。
    后者先发 `quit-daemon`，再用 `killallproc` 循环杀 `MultiClient.exe` 并改名为 `MultiClient.exe.bak`；
    改名成功后（源文件消失）才退出循环，避免 Student.exe 在改名完成前重新拉起 MultiClient，同时杀死
    `ScreenRender.exe`。
  - 教师机快捷操作改为「崩溃连接」和「关闭教师端」：崩溃连接复用高级页崩溃教师端逻辑（9003），关闭教师端
    通过 MMPC 9030 `killallproc` 以 SYSTEM 执行 `taskkill /F /IM Teacher.exe`；MMPC 服务未启动时「关闭教师端」置灰。
  - 自定义 9030 报文：下拉列出全部 19 条报文，按目录动态显示字段；`killallproc` 等命令保留 `cmd3` / `cmd1`
    自定义输入。
  - 远程连接：复用远程控制页的 `AgentPanel` 目标与共享授权，点击后在远程控制页投放/查看同一目标，两侧状态同步。
  - 扫描复用 `features/scan` 的综合模式（ICMP / 9030 / 8045 / 9003 与 ARP 缓存）。大于 /22 的本机网段会
    收窄到本机所在 /24，避免一次展开过多地址。

![环境 · 设备列表（卡片默认视图与本机信息栏）](docs/assets/images/screenshot-environment.png)

![环境 · 列表模式与选中设备详情](docs/assets/images/screenshot-environment-device.png)

### 5.3 伪教师端

内置伪教师服务端，可同时连接多台学生端。页面仿官方教师端皮肤 `MainInterface.xml` 布局：

- **顶部功能区**：深蓝标题栏放教师机IP、频道（1–30 多选下拉，至少选一个才能启动，默认留空）、设置与启动/停止；教师机IP/频道仅启动前可改，启动后置灰、停止后恢复。端口（默认 9003，固定监听 0.0.0.0）已移入设置弹窗。连接后自动握手为官方固定行为，不提供界面开关；下方只保留官方六类功能页签
  「常用功能 / 广播教学 / 课堂互动 / 辅助教学 / 课堂纪律 / 学生考核」及每个页签下对应的图标式功能按钮，不再在页签下方显示功能子选项或内联表单。每页用图标式按钮铺开官方功能（图标运行时由 `theme/icons.py` 从已探测的 OsEasy 安装目录 `skin/` 读取，读取失败回退汉字字牌；不再叠加彩色方块，纯白剪影图标按按钮配色自动着色，自带颜色的图标如行为管控/远程重启的深蓝高光、在线考试的深色图案保留自身颜色），已接入的按钮直接执行功能或打开对应的二级配置弹窗，尚未接入的
  官方功能显示为浅灰禁用态并在悬停说明中标注。页面内的按钮、输入框、下拉框、复选框、分段选择、页签、
  卡片面板、滚动条与列表统一使用 `app/gui/theme/` 自绘主题控件，不再混用 ttk 原生灰色外观。
  - **常用功能**：发送握手、请求学生身份、开启功能、发送会话配置、行为管控入口。
  - **广播教学**：屏幕广播（全屏/窗口/区域，`0x1D` 控制帧 + `ScreenSender.exe`）、区域广播（矩形 `0x1D f1=3` + `ScreenSender.exe`）、学生演示（`0x13 f1=1 f2=0`）、遥控转播（`0x13 f1=1 f2=2`）；影音广播、视频直播仍为灰色占位。
  - **课堂互动**：遥控监看（`0x7B` 开始/停止）、击鼓传花（`0x51 f1=1 f2=1/0`）、电子抢答（`0x52` JSON）、音乐播放（`0x51` 路径帧）；分组教学、联机讨论仍为灰色占位（官方 `MainInterface.xml` 中为隐藏项）。
  - **辅助教学**：电子点名（`0x0B` 逐学生）、下发作业（`0x19` 通知 + 8555 文件清单 + 9100 文件数据完整推送）、收取作业（`0x61`）、远程命令、屏幕录制（`0x6E/0x75`）、屏幕回放、电子白板（`0x71`）、远程开机（Wake-on-LAN）、远程重启（`0x29`）、远程关机（`0x28`）；一键关服务器、课堂作业仍为灰色占位。
  - **课堂纪律**：黑屏肃静（弹窗配置）、解除黑屏、锁定/解锁键盘、行为管控弹窗入口、固定位置上机（`0x6F` JSON）；班级座位管理仍为灰色占位。
  - **学生考核**：在线考试（`0x32/0x33/0x34/0x35`）、电子抢答（`0x52`）、下发试卷通知（`0x68 f1=1`）、收取试卷（`0x35`）；试题编辑、试卷查询、试题工具下载仍为灰色占位。
- **二级弹窗**：功能的具体配置按官方 `skin/` 对话框布局由弹窗承载，点击功能按钮打开：
  - **远程命令**（`RemoteCommandDlg.xml`）：命令路径、命令重命名、命令参数、运行窗口（默认 / 最大化 / 最小化）与执行命令。
  - **黑屏肃静**（`LockStuDlg.xml`）：屏幕信息与解锁方式（手动解锁 / 按时解锁 / 锁定时长），按时与锁定时长带时/分/秒设置并在到时自动解除。
  - **会话配置**：教师机IP与控制端口，确认后发送 `cmd 0x2D`。
  - **行为管控**（`BehaviorControl.xml` / `NPDControl.xml`）：常用方案、网络/程序/USB/外设管控、程序限制列表、网页拦截提示与策略预览。
  - **设置**（标题栏「设置」按钮）：服务端参数（学生 IP/名称、控制端口、监听端口、握手/广播、启动时策略）与自定义帧。
  - **屏幕广播 / 区域广播**（`BroadCast.xml` / `BroadCastRect.xml`）：广播范围、组播组/端口/编码器/校验端口、区域矩形、实时语音/本地音频；按官方 JSON 键拉起 `ScreenSender.exe`。
  - **学生演示 / 遥控转播**（`DemoFromStu.xml` / `DemoRemoteControl.xml`）：显示/隐藏窗口、学生声音、窗口广播与开始/停止。
  - **遥控监看 / 击鼓传花 / 电子抢答 / 音乐播放**（`RemoteWatch.xml`、`RemoteSetDlg.xml`、`TeaMusicalWnd.xml`、`TeaElectronicAnswerWnd.xml`）：按官方 XML 控件名建模并发送对应 9003 帧。
  - **电子点名 / 下发作业 / 屏幕录制 / 屏幕回放 / 电子白板 / 远程开关机 / 固定位置上机 / 在线考试 / 下发试卷**（`CallSignWnd.xml`、`RemoteShutDownWnd.xml`、`FixedPosition.xml`、`ExamSendExaminationWnd.xml`、`ScreenRecordPlayback.xml` 等）：逐项对应官方窗口布局。
- **底部已连接学生机**：默认以**缩略图视图**展示，每台学生一张卡片（主机名、座位、IP、用户、在线状态与缩略图）；
  教师端 TCP 建连约 3 秒后首次发 `cmd 0x59` 请求缩略图（工作区 V10.9.1.5145 抓包 f1=64），此后每 5 秒一次；学生端只在收到请求时按请求 f1 回 `cmd 0x2B`（回显 f1，无主动上报/应用层心跳）；收到后优先用 ffmpeg 转成 PPM 交给 Tk 显示（ffmpeg 查找顺序：显式路径 / `OSEASY_FFMPEG` / 启动时缓存或默认的 OsEasy 安装目录自带 `ffmpeg.exe` / `PATH`；不可用时退回 Tk 原生 `PhotoImage`，JPEG 无法解码则显示大小与时间；不再依赖 Pillow）；
  顶部工具栏显示频道、总人数、在线人数、已连接摘要、全选/取消与缩略图/列表切换；列表视图保留表格明细。
  点击卡片或列表行选中学生，右侧「选中学生」「收发消息」与「日志」面板常驻显示。
- **右侧收发消息**：仿官方 `MainInterface.xml` 教师端右侧消息栏，上方为消息历史区，下方为「发送到」「消息内容」与「发送 / 清空消息」；「发送到」列出所有学生与每个已连接学生，可全体广播或按连接定向发送。文本互发按官方 `cmd 0x10` 与 UTF-16LE 载荷收发：教师端帧 `f3=0`，学生回发帧 `f3=载荷长度`；收到学生文本后按连接匹配学生名与 IP 追加到历史区。`Enter` 发送、`Shift+Enter` 换行。
- **右侧日志**：逐帧记录收发日志，支持清空；底部显示在线/离线/黑屏图例与已上课时间。

浅灰禁用态按钮是官方教师端界面中存在、当前伪教师端尚未接入协议的占位功能；下发操作会广播给全部已连接学生。屏幕广播/区域广播会先在 OsEasy 安装目录（或 `OSEASY_COMPONENT_DIR`）查找 `ScreenSender.exe`，找不到时仍发送 `0x1D` 控制帧并在日志中提示缺失组件。

连接后自动握手（固定启用）按官方顺序发送 `0x18/0x74/0x5C`（身份请求），等待学生回 `0x06` 登录帧后再发 `0x2D`
配置、策略与限制帧；超时仍会继续下发配置以兼容旧客户端。

**各子页面与二级弹窗截图（按外层页签与弹窗顺序）**

常用功能：

![伪教师端 · 常用功能](docs/assets/images/screenshot-teacher.png)

广播教学：

![伪教师端 · 广播教学](docs/assets/images/screenshot-teacher-broadcast.png)

课堂互动：

![伪教师端 · 课堂互动](docs/assets/images/screenshot-teacher-interact.png)

辅助教学：

![伪教师端 · 辅助教学](docs/assets/images/screenshot-teacher-assist.png)

课堂纪律：

![伪教师端 · 课堂纪律](docs/assets/images/screenshot-teacher-discipline.png)

学生考核：

![伪教师端 · 学生考核](docs/assets/images/screenshot-teacher-exam.png)

二级弹窗（按功能顺序）：

远程命令弹窗：

![伪教师端 · 远程命令弹窗](docs/assets/images/screenshot-teacher-dialog-remote-command.png)

黑屏肃静弹窗：

![伪教师端 · 黑屏肃静弹窗](docs/assets/images/screenshot-teacher-dialog-lock.png)

会话配置弹窗：

![伪教师端 · 会话配置弹窗](docs/assets/images/screenshot-teacher-dialog-session.png)

行为管控弹窗：

![伪教师端 · 行为管控弹窗](docs/assets/images/screenshot-teacher-advanced-policy.png)

设置弹窗 · 服务端参数：

![伪教师端 · 设置 · 服务端参数](docs/assets/images/screenshot-teacher-advanced-server.png)

设置弹窗 · 自定义帧：

![伪教师端 · 设置 · 自定义帧](docs/assets/images/screenshot-teacher-advanced-custom.png)

屏幕广播弹窗：

![伪教师端 · 屏幕广播弹窗](docs/assets/images/screenshot-teacher-dialog-broadcast.png)

区域广播弹窗：

![伪教师端 · 区域广播弹窗](docs/assets/images/screenshot-teacher-dialog-area.png)

学生演示弹窗：

![伪教师端 · 学生演示弹窗](docs/assets/images/screenshot-teacher-dialog-demo.png)

遥控转播弹窗：

![伪教师端 · 遥控转播弹窗](docs/assets/images/screenshot-teacher-dialog-rebroadcast.png)

遥控监看弹窗：

![伪教师端 · 遥控监看弹窗](docs/assets/images/screenshot-teacher-dialog-watch.png)

击鼓传花弹窗：

![伪教师端 · 击鼓传花弹窗](docs/assets/images/screenshot-teacher-dialog-drum.png)

电子抢答弹窗：

![伪教师端 · 电子抢答弹窗](docs/assets/images/screenshot-teacher-dialog-answer.png)

音乐播放弹窗：

![伪教师端 · 音乐播放弹窗](docs/assets/images/screenshot-teacher-dialog-music.png)

电子点名弹窗：

![伪教师端 · 电子点名弹窗](docs/assets/images/screenshot-teacher-dialog-callsign.png)

学生固定位置上机弹窗：

![伪教师端 · 学生固定位置上机弹窗](docs/assets/images/screenshot-teacher-dialog-fixed.png)

远程关机弹窗：

![伪教师端 · 远程关机弹窗](docs/assets/images/screenshot-teacher-dialog-shutdown.png)

远程重启弹窗：

![伪教师端 · 远程重启弹窗](docs/assets/images/screenshot-teacher-dialog-restart.png)

下发作业弹窗：

![伪教师端 · 下发作业弹窗](docs/assets/images/screenshot-teacher-dialog-homework.png)

在线考试弹窗：

![伪教师端 · 在线考试弹窗](docs/assets/images/screenshot-teacher-dialog-exam.png)

下发试卷弹窗：

![伪教师端 · 下发试卷弹窗](docs/assets/images/screenshot-teacher-dialog-exam-send.png)

电子白板弹窗：

![伪教师端 · 电子白板弹窗](docs/assets/images/screenshot-teacher-dialog-whiteboard.png)

屏幕录制弹窗：

![伪教师端 · 屏幕录制弹窗](docs/assets/images/screenshot-teacher-dialog-record.png)

屏幕回放弹窗：

![伪教师端 · 屏幕回放弹窗](docs/assets/images/screenshot-teacher-dialog-playback.png)

学生列表视图：

![伪教师端 · 列表视图](docs/assets/images/screenshot-teacher-list.png)

### 5.4 伪学生端

用 9003 协议伪装成学生机连接教师端，页面使用与伪教师端相同的自绘主题（深蓝 HeaderBar、白卡片、
品牌蓝主按钮、橙色点缀、自绘日志卡片）。布局对齐官方 `StudentMainDlg.xml`：

| 区域 | 内容 |
| --- | --- |
| 顶部 HeaderBar | 「伪学生端」标题、连接状态、设置 / 连接 / 断开 |
| 左列 | 连接教师机（本机频道、建议教师机、教师机下拉）；本机身份（机器名/用户/IP/MAC/座位/姓名/签到/红花）；默认收起的高级设置（座位、端口、手动教师机、固定缩略图、9100 接收目录、重连间隔、0x0D 执行、启动/停止文件接收） |
| 中列 | 学生端功能按钮：收发消息、电子举手、电子白板、提交作业、打开接收作业、打开接收目录、奖励排行榜、屏幕录制、访问因特网、签到应答、设置、关于；图标与伪教师端功能区一致，运行时从 OsEasy 安装目录 `skin/` 读取（官方 `element/func_list.png` 雪碧图及独立 PNG）；原始皮肤图标自带颜色，直接展示不再叠加彩色方块底（签到应答的白色实心图标在加载时提取轮廓并重新着色为绿色线条），读取失败才回退彩色汉字字牌；按钮文字自适应宽度，不截断；下方消息提示列表 |
| 右上 | 策略：0x1F4 策略帧数量、命令执行/缩略图计数、已收命令表（命令/名称/次数）、最近策略预览 |
| 右下 | 日志：与伪教师端同款自绘日志卡片，底部带「保存 / 清空」 |

协议功能：

- 收发消息：自绘消息窗 `StuSendMsgWnd` 风格，Enter / Ctrl+Enter 切换，双向 `cmd 0x10` UTF-16LE；
- 电子举手：`cmd 0x11`（StudentLogic!RequestHandUp，空载荷）；签到应答：`cmd 0x0B`（RespondSignIn）；
- 提交作业：选择文件发 `cmd 0x60`（RequestSubmitFile），可选附带 `cmd 0x2F` 文件内容；
- 教师事件：`0x71` 电子白板自动开/关、`0x73` 奖励排行榜、`0x74` 学生信息/红花、`0x52` 电子答题、
  `0x51` 音乐、`0x6E/0x75` 屏幕录制、`0x0C` 黑屏、`0x70` 键盘锁、`0x61/0x67` 提交作业回执；
- 文件接收：连接后自动启动 9100 接收端与 8555 控制客户端（`ready/ack` → `file-offer(3)` →
  收文件 → `response(5)`），「打开接收作业」打开最近收到的文件或目录中最新的文件；
- 屏幕录制：自绘录制窗按间隔保存桌面 JPEG 序列（本地功能）；访问因特网调用默认浏览器。

抓包/逆向依据：`docs/oseasy/reports/student/01_FULL_REVERSE.md`（StudentLogic 导出表与教师消息分派）、
`docs/oseasy/reports/chat/01_TEACHER_STUDENT_MESSAGE.md`（0x10）、`docs/oseasy/reports/teacher/04_CLASSROOM_FEATURES.md`
（0x71/0x73/0x74、8555/9100）以及现场抓包 9003 帧（0x06/0x0B/0x10/0x2B/0x58 等）。

![伪学生端](docs/assets/images/screenshot-student.png)

二级弹窗（按功能顺序；无弹窗的功能直接执行，不硬截）：

收发消息弹窗：

![伪学生端 · 收发消息弹窗](docs/assets/images/screenshot-student-dialog-chat.png)

电子白板弹窗：

![伪学生端 · 电子白板弹窗](docs/assets/images/screenshot-student-dialog-whiteboard.png)

提交作业弹窗：

![伪学生端 · 提交作业弹窗](docs/assets/images/screenshot-student-dialog-submit.png)

奖励排行榜弹窗：

![伪学生端 · 奖励排行榜弹窗](docs/assets/images/screenshot-student-dialog-ranking.png)

屏幕录制弹窗：

![伪学生端 · 屏幕录制弹窗](docs/assets/images/screenshot-student-dialog-record.png)

设置弹窗：

![伪学生端 · 设置弹窗](docs/assets/images/screenshot-student-dialog-settings.png)

关于弹窗：

![伪学生端 · 关于弹窗](docs/assets/images/screenshot-student-dialog-about.png)

### 5.5 OsEasy 配置（环境子页）

已从顶层页签迁入「环境」页，作为第二个子页；与设备列表共用环境页自绘主题（`ThemeTabs`、`SectionCard`、
`ThemeButton`、`ThemeEntry`、`ThemeSelect`、`ThemeCheckbox`、`ThemeSpinbox`、`ThemedLog`）。
编辑学生端配置 `<安装目录>/skin/core.conf`，实现与厂商配置工具 `MultiMediaConfigForTradition.exe` 对齐。
两个子页（配置 / 服务）与右侧日志区均使用自绘控件：

| 子页 | 内容 |
| --- | --- |
| 配置 | 11 个键（网络、IP 协议、场景与筛选、行为管控、学生机界面）与学生端密码 |
| 服务 | MMPC 服务状态检测与启动/停止/重新启动/停止并删除/创建服务、结束学生端进程、本机角色 |

保存时按键名 ASCII 升序重写、重算 `/MD5/`、原子落盘并保留 `core.conf.bak`。「网络」组为
两行互斥单选：自动检测（依赖 7777 频道广播获取教师机地址）与手动设置（写入
教师机地址）；保存时仅写入被选中一组，未选中一组整体置灰。`IP 协议` 与模式无关，单独成组。

生效方式：`core.conf` 中的键由各进程在启动时读取，结束学生端进程即可生效；本机角色与 `Limit`
仅在 MMPC 服务启动时读取，须重启 MMPC 服务。两项操作均需二次确认，且在非 Windows 平台置灰。

服务页按 `sc query MMPC` 的检测结果联动按钮：运行中时「停止 / 重新启动 / 停止并删除」点亮、
「启动 / 创建服务」置灰；已停止时「启动 / 重新启动 / 停止并删除」点亮、「停止 / 创建服务」置灰；
服务不存在时仅「创建服务」点亮；非 Windows 或检测失败时全部置灰。创建服务复用顶部安装目录
（学生端安装路径），在安装文件夹内查找 `MMPC.exe` 并执行
`sc create MMPC binpath= "<路径>" start= auto displayname= MMPC`；服务已存在时改为点亮
「停止并删除」。停止并删除会先停止服务再执行 `sc delete MMPC`；创建、启停与删除均需管理员权限。

服务页截图以 Windows 下「运行中」状态为例，展示按钮联动效果。

学生端密码用于退出、卸载与修改受保护设置，当前密码自动读取，新密码经
`Crypto++ Mash + DES-EDE2-CBC + HMAC-SHA1` 处理后写入。

![OsEasy 配置 · 配置](docs/assets/images/screenshot-oseasy-config.png)

![OsEasy 配置 · 服务](docs/assets/images/screenshot-oseasy-config-service.png)

### 5.6 9030 命令

三栏布局：左侧为目标与批量设置、扫描入口、19 条命令表；中间为预设组合、命令参数（含该命令的
发送方与触发条件）、报文正文；右侧为发送按钮与日志。批量发送仅适用于无状态 UDP 命令，
相关语法见 [6.1](#61-批量目标)。

![9030](docs/assets/images/screenshot-9030.png)

### 5.7 远程控制

目标端代理的投放与操作界面。投放参数包括目标、端口（自动 / 脚本 HTTP / 反连）、目标端模式
（Python 或 PowerShell）、解释器、出口与授权确认；未勾选授权时不会投放。

支持多目标并行：每个目标在左侧列表中独立成行，右侧工作区随选中目标切换，终端、文件浏览、
会话日志与传输进度各自独立。

| 工作区 | 内容 |
| --- | --- |
| 信息概览 | 默认页且不可关闭；自动读取主机名、登录身份、会话 ID、操作系统、当前目录，并显示目标地址、端口与上线时间；左列依次为设备信息与本次连接，右侧「桌面预览」按可调间隔（默认 0.5 秒）自动抓取，优先用 ffmpeg 缩放并转 PPM 渲染，ffmpeg 不可用时退回 Tk 原生 PNG 渲染；可用「保存一张截图」导出当前帧原始 PNG |
| 文件浏览 | 双击进入目录或下载，自动显示大小，支持上传至当前目录并显示进度 |
| 命令终端 | 页签栏末尾的 ＋ 新建终端或文件窗格，页签右侧的 ✕ 关闭；会话日志常驻下方 |

![远程控制 · 信息概览](docs/assets/images/screenshot-agent.png)

![远程控制 · 文件浏览](docs/assets/images/screenshot-agent-files.png)

![远程控制 · 命令终端与会话日志](docs/assets/images/screenshot-agent-log.png)

![远程控制 · 多目标](docs/assets/images/screenshot-agent-multi.png)

### 5.8 8045 LissHelper

与 9030 相同的三栏版式，命令表为 6 条 LissHelper 命令，并提供探针（监听者、进程快照、副作用）
与回包契约判定。

![8045](docs/assets/images/screenshot-8045.png)

### 5.9 ARP工具

发送二层原始帧。Linux 使用 `AF_PACKET`（需 root），Windows 通过已安装的 Npcap 驱动
（`wpcap.dll`，需管理员），两者均不依赖 Python 第三方包。页面顶部的环境检查显示当前可用性，
不可用时禁用执行按钮并说明原因。

功能效果为中断指定方向的可达性；需要中转流量的场景请在 Linux 上自行开启内核转发。
报文内容的查看使用抓包页。

| 场景 | 冒充对象 | 效果 | 恢复 |
| --- | --- | --- | --- |
| 断开外网 | 网关 | 无法访问外网，同网段互通 | 单向 |
| 断开上下行 | 网关与受害机 | 双向不通，对端仍认为网关在线 | 双向 |
| 断开教师机 | 教师机 | 广播、点名、下发中断，外网正常 | 单向 |
| 冒充任意 IP | 指定 IP | 发往该 IP 的流量进入本机后被丢弃 | 单向 |
| 中间人（仅 Linux） | 网关与受害机 | 流量经本机转发，不断网 | 双向并关闭转发 |

操作流程：环境检查 → 选择场景 → 选择网卡、受害机（可多选，支持扫描网段）、网关、教师机 IP →
试运行（只构造帧）→ 开始投毒 → 停止 → 恢复。默认启用「停止后自动恢复」，关闭窗口时也会执行一次恢复。

![ARP工具](docs/assets/images/screenshot-arp.png)

![ARP工具 · 双向](docs/assets/images/screenshot-arp-both.png)

投毒不生效的常见原因：对端已做静态 ARP 绑定；跨 VLAN 或跨网段；交换机启用 DAI 与 DHCP Snooping；
无线网络存在客户端隔离；对端使用 IPv6（需针对 NDP）；发送帧数不足（投毒需持续发送以维持）。

Windows 未安装 Npcap 时，环境检查右侧提供「运行官方安装器」与「撤销」两个按钮：前者以静默方式
运行安装目录内的 Npcap 安装器（会触发 UAC，无需重启），后者停止并删除驱动服务。早期尝试的
「解包免装」方案在 Windows 上启动服务报 error 31，已从界面移除，相关代码保留用于诊断。

### 5.10 补丁

顶部为安装目录与体检摘要（总数、可应用、已修改、文件缺失、异常），下方为七个子页签。
文件补丁与内存补丁版式一致：左侧表格，右侧详情与日志。

| 子页签 | 作用 |
| --- | --- |
| 内存 patch | 运行时修改进程内存，勾选启用、取消还原；详情列示每个写入点的 RVA 与原/新字节 |
| 文件 patch | 修改磁盘文件，写入前备份 `.bak`，可逐条或整体还原 |
| 备份管理 | 列出安装目录内的 `.bak`，可回滚或删除 |
| 假截图 | 用 shellcode 替换 `StudentLogic.dll` 的截图函数，改为上报本地 BMP；默认禁用 |
| 广播窗口化 | 对 `MultiClient.exe` 打字节补丁，使屏幕广播以普通窗口显示，输出为 `MultiClient.patched.exe`，不修改原文件 |
| ffmpeg 补丁 | 修改 `SDL_UpdateRect` 的四元组，使每帧整窗刷新；仅 16 字节变化，原地修改并保留 `.bak` |

![补丁 · 内存 patch](docs/assets/images/screenshot-patch-memory.png)

![补丁 · 文件 patch](docs/assets/images/screenshot-patch.png)

![补丁 · 备份管理](docs/assets/images/screenshot-patch-backup.png)

![补丁 · 假截图](docs/assets/images/screenshot-patch-fakescreen.png)

![补丁 · 广播窗口化](docs/assets/images/screenshot-patch-broadcast.png)

![补丁 · ffmpeg 补丁](docs/assets/images/screenshot-patch-ffmpeg.png)

### 5.11 VOI 还原

VOI 课堂的还原方式是内核驱动维护的磁盘元数据，不是 ini 或注册表。本页读取并可选修改它，同时提供策略补丁与客户端重启。页面为双栏布局：左侧四个子页，右侧常驻日志（操作记录与重启步骤都写在这里）。页面分为四个子页：

| 子页 | 内容 |
| --- | --- |
| 概览 | 客户端目录、当前权限、控制设备状态、VP_OS_INFO 读取结果、桌面模式、编辑模式、服务端策略地址、补丁状态与逐盘还原方式表；可导出 dump、退出编辑模式、重启 VOI 客户端 |
| 还原模式 | 选盘与还原方式、预览字节差异、写入驱动、备份与回滚 |
| 策略与补丁 | serveraddr（只读）、ImageManageHelper 补丁（6 个写入点）与备份还原 |
| 组件与日志 | VoiClient 服务状态、重启 VOI 客户端、日志尾读与关键词筛选 |

重启 VOI 客户端：现场 `sc stop VoiClient` 返回 1061（服务不接受停止控制）、`sc start` 返回 1058（服务被禁用），而客户端是 3 个进程的树，所以按「结束全部 VoiClient.exe 进程 → 未禁用时试 `sc start` → 失败或被禁用时按服务登记的 BINARY_PATH_NAME 直接拉起 → 回查进程」执行。勾选「服务被禁用时先改成「手动」」时，会先把启动类型改成手动再启动。失败码都会翻成中文说明。

读取链路为 `VH_GetCurOsInfo` → `VkCtrl!VK_GetOsInfoArray` → `DeviceIoControl(\.\VOiKernel, 0x222030)`，返回 0x87D6 字节的 VP_OS_INFO；第 i 条磁盘记录的还原类型位于 `+0xFD5+i*0xC91`、还原日期位于 `+0xFD6+i*0xC91`。写入走 `VH_UpdateOsInfo`（内部转 0xFE20 后下发 `0x222038`）。

写入保护：写入前必须落一份原始二进制备份（备份失败即不写），驱动返回 0 后再回读比对，逐盘不一致就自动回灌备份；非管理员直接拒绝写入，因为驱动侧的失败码会被 SDK 折叠为 1。

限制：还原类型是服务端按桌面下发的策略，联网启动会被覆盖；要留住改动需要「策略与补丁」子页的 ImageManageHelper 补丁（6 处写入点改 NOP）。该 DLL 位于受还原保护的系统盘，重启还原后补丁会消失，需重新打。

![VOI 还原 · 概览](docs/assets/images/screenshot-voi.png)

![VOI 还原 · 还原模式](docs/assets/images/screenshot-voi-mode.png)

### 5.12 抓包

实时抓取指定端口的流量并逐包识别载荷类型。端口与 IP 两个过滤维度相互独立，可叠加使用。

![抓包](docs/assets/images/screenshot-capture.png)

### 5.13 高级

包含远程崩溃实验（解析目标、发送帧、观察进程退出）与教师机 IP 发现控件。

![高级](docs/assets/images/screenshot-advanced.png)

### 5.14 解锁

十个解锁动作分为四组：输入与桌面（键盘放行、清除特殊键掩码、切回默认桌面、清理 Kbd 别名）、
网络（OeNetLimit 策略清零）、USB（关闭管控、重枚举存储）、服务与进阶（停止 ProcFireWall、
停止两个反制驱动）。每行右侧的标记表示本机当前是否可执行，顶部「刷新状态」重新体检。
本页只改变运行时状态，不修改磁盘文件。

![解锁](docs/assets/images/screenshot-unlock.png)

### 5.15 挂载

将被控机目录映射为本机网络驱动器，三种方案按对被控机的改动程度排列：

| 方案 | 条件 | 对被控机的改动 | 适用场景 |
| --- | --- | --- | --- |
| 管理员共享（C$） | 445 端口可达、具备管理员口令 | 无 | 首选 |
| 临时 SMB 共享 | 445 端口、口令、代理在线 | 新增一条共享，卸载时删除 | C$ 被策略关闭 |
| WebDAV 代理 | 代理在线、本机 WebClient 可用 | 无，且无需口令 | 前两种受凭据限制时 |

操作顺序：选择方案 → 目标机 → 盘符 → 账号与口令 → 共享目录 → 检测前置条件 → 挂载。
失败信息按「原因、下一步、`net use` 原文」三段输出，可用「诊断」一次性收集平台、权限、端口、
既有 SMB 会话、盘符占用、WebClient 配置与代理状态，并复制完整报告。

![挂载](docs/assets/images/screenshot-mount.png)

### 5.16 屏幕广播 / 本机 IP

本机 IP 修改：按座位号生成 IP、掩码、网关与 DNS 建议值，并显示将要执行的命令；另有屏幕广播
直连播放（不经过 ScreenRender）与其自身的监听间隔设置。运行状态区底部内置实时预览：收到广播流且当前页面可见时自动显示，未收到时显示提示；预览没有关闭按钮。

![其他](docs/assets/images/screenshot-other.png)

### 5.17 菜单与快捷键

| 菜单 | 菜单项 | 作用 |
| --- | --- | --- |
| 文件 | 保存全部日志 | 收集所有页面日志并打包为 zip（每页一个 `.log` 与 `index.txt`） |
| | 打开日志目录 | 创建并打开 `<程序目录>/logs` |
| | 退出 | 确认后逐页停止服务、停止后台队列与看门狗 |
| 帮助 | 快捷键一览 | 读取 `config/ui.py` 的快捷键表 |
| | 诊断信息 | 版本、Python 位数、系统、管理员权限、主题、解释器、工作目录、日志目录与解锁动作可用性，可复制或保存 |
| | 关于 | 版本、定位与授权声明 |

全局快捷键：`Ctrl+S` 保存全部日志、`Ctrl+Q` 退出、`F5` 刷新当前页状态。

### 5.18 局域网扫描对话框

由各页「扫描」按钮打开的对话框。扫描完成后手动勾选目标，支持仅显示 Os-Easy 设备；
勾选状态以 ☑ 与 ☐ 表示。

![扫描](docs/assets/images/screenshot-scan.png)
## 6. 关键操作

### 6.1 批量目标

批量仅适用于 9030 与 8045 这类无状态 UDP 命令总线；9003 为长连接会话，ARP 针对单个受害机，
均不使用批量字段。

目标写法：

| 写法 | 含义 |
| --- | --- |
| `,` `;` 空格 换行 | 分隔多个目标，可混用 |
| `10.0.0.5-20` | 末段范围 |
| `10.0.0.5-10.0.0.9` | 整段范围 |
| `10.0.0.20-18` | 倒序自动翻转 |

目标只写主机或 IP，不含端口；端口由协议默认值或 `--port` 指定。重复目标只发送一次，顺序保持不变。

```
python3 -m oseasy_toolkit mmpc --targets "192.168.1.10-20,192.168.1.30" --type desktop-type --reply
python3 -m oseasy_toolkit liss --targets "10.0.0.5-10.0.0.9" --type can-broadcast
```

批量并发默认 16，并发发生在目标之间；同一目标内的预设步骤仍按顺序执行。报文只构造一次，
逐目标各发一个数据报；等待回包的命令在收到首个回包后再等待 50 ms 即返回，超时按目标独立计算。

编程接口：

```python
from oseasy_toolkit.core.net import parse_targets
from oseasy_toolkit.features.udp.mmpc9030 import send_targets
hosts = parse_targets("10.0.0.5-7")
rows = send_targets(hosts, {"type": "desktop-type"}, want_reply=True)
```

### 6.2 局域网扫描

扫描由各页「扫描」按钮打开，结果需手动勾选后回填。工具栏提供「仅 9030 在线」与
「不显示教师机」两个过滤：前者只看 9030 有应答的机器；后者把首页扫描缓存里的教师机地址
从扫描目标中剔除，结果表里也不再显示（对已完成的扫描立即生效，取消勾选即恢复）。结果自动缓存到
`~/.oseasy_toolkit/scan_cache.json`（目录可用 `OSEASY_CACHE_DIR` 覆盖），再次打开时展示上次结果并标注时间。

| 模式 | 行为 | 适用范围 |
| --- | --- | --- |
| 9030 寻呼（默认） | 向 9030 发送查询，收到应答即判定在线 | 最快判定在线 |
| 8045 寻呼 | 向 8045 发送查询 | 仅关注 LissHelper |
| Os-Easy 三重指纹 | 9030、8045、9003 组合 | 区分组件类型 |
| 综合 | ICMP、三重指纹与 ARP 兜底 | 需要最完整信息 |
| 仅 ping | 仅发送 ICMP | 仅判断存活 |
| 仅 ARP | 只读本机 ARP 缓存 | 零流量即时查看 |

结果列包含延迟、判定、置信度（协议应答为高、ICMP 为中、仅 ARP 为低）、依据与中文详情。
9003 探测会跳过本机 IP：教师端按对端 IP 记录会话，重复连接会中断既有会话。

```
python3 -m oseasy_toolkit scan --cidr 192.168.1.0/24 --mode os-easy --print-hosts --yes
python3 -m oseasy_toolkit scan --cidr 192.168.1.0/24 --json scan.json --yes
```

`--mode` 取 `udp9030`、`udp8045`、`os-easy`、`auto`、`icmp`、`arp`；`--targets` 与 `--cidr` 互斥；
默认上限 1024 个地址，更大的网段需拆分。

### 6.3 补丁

补丁由体检表、详情与日志、工具子页三部分组成。体检表按状态（未修改、已修改、文件缺失、异常）着色，
支持筛选、搜索与全选可应用项；报告以目标文件的修改时间与大小为签名缓存，避免重复读盘。

应用流程：勾选后先显示将修改的文件与需停服务的项，再后台逐项执行并回写状态；首次应用生成
`<文件>.bak`，可逐条还原或整体回滚。内存补丁通过 `OpenProcess` 与
`ReadProcessMemory`/`WriteProcessMemory` 修改进程内存，不落盘、重启即失效。

部分条目涉及多个写入点，工具会一次写入全部站点；任一站点失败即整体放弃，不保留部分写入的状态。

加密狗相关补丁默认不启用，启用前应确认其行为影响：`dog_callback_stub` 使教师端不再依据狗状态
弹窗并禁用主窗口，`dog_no_selfkill` 阻止状态为 3 时终止进程。

排错要点：

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 仅支持 Windows | 在非 Windows 平台执行内存补丁 | 在目标机运行 |
| 未找到进程 | 目标进程未运行 | 启动对应厂商进程 |
| 锚点不匹配（磁盘正常） | 锚点含绝对地址立即数，ASLR 后变化 | 改用不含绝对地址的锚点或声明重定位 |
| 锚点不匹配（磁盘亦不同） | 客户端版本不同 | 用 `--list` 核对版本 |
| `OpenProcess` 失败 0x5 | 权限不足 | 以管理员运行 |

### 6.4 远程控制

投放后在目标机以 SYSTEM 身份建立反向 TCP 会话，用于取证与运维。投放报文沿用 9030 的
`killallproc` 命令。

| 目标端模式 | 依赖 | 启动方式 | 适用场景 |
| --- | --- | --- | --- |
| PowerShell（默认） | 系统自带 Windows PowerShell 5.1 及以上（按 `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe` 绝对路径启动） | 清代理、按 UTF-8 解码后 `DownloadString` 在内存执行 | 通用 |
| Python | 目标机具备 Python 3.8 及以上 | `-c` 内联执行下载内容 | 已预装 Python 的环境 |

Python 模式的解释器可选 `auto`、`python`、`py -3`、`python3`。`auto` 依次尝试 `py -3`、
`python3`、`python`，均不可用时回退 PowerShell 版本。

会话结束时目标端的行为取决于离开方式：

| 离开方式 | 目标端行为 |
| --- | --- |
| 主动断开或关闭目标 | 收到 `BYE` 后清理自身并退出 |
| 正常关闭工具 | 退出钩子逐个发送 `BYE` |
| 工具异常终止或网络中断 | 脚本保留并每 10 秒重连 |

脚本重连时，已记录的目标会提示恢复连接，未记录的目标会提示是否接入；拒绝即发送 `BYE` 结束。

两版目标端脚本都会取得同机同端口的单实例互斥量：重复投放时新脚本直接退出，避免两个脚本
互相顶掉连接。目标已在线时再次收到回连，先探测现有连接（2 秒）：正常则给新连接发送 `BYE`
让其退出，失败才替换；同一地址复用已有目标视图，已在线时拒绝重复投放并提示先断开。

连接健康检查只在会话空闲时进行（最近 20 秒内有过收发、或正在执行后台操作时跳过），
单次探测超时 8 秒；判为断开后会保留文件浏览的当前目录，重连回来仍停在该目录。
所有目标共用一个脚本服务与一个反连端口。

Agent 由 9030 投放到目标机后以 SYSTEM 身份运行在会话 0（服务会话），那里没有交互桌面。
收到抓屏请求时，Agent 会启用 SeTcbPrivilege 等特权，用 `WTSGetActiveConsoleSessionId` /
`WTSEnumerateSessions` 找活动用户会话（优先活动控制台会话），`WTSQueryUserToken` 取用户令牌，
`DuplicateTokenEx` 转为主令牌，再以 `CreateProcessAsUser`（`lpDesktop=winsta0\default`，隐藏窗口）
在该用户会话里启动一个同脚本的 worker 抓屏：Python 模式用同一个 `python.exe -c` 执行内嵌 worker，
PowerShell 模式用 `powershell.exe -EncodedCommand`；worker 用 GDI `BitBlt` 抓整个虚拟桌面并生成 PNG
回传。没有用户登录到桌面时截图会失败并给出原因。

```
python3 -m oseasy_toolkit agent --help
```

### 6.5 抓包

| 模式 | 权限 | 范围 | 输出 |
| --- | --- | --- | --- |
| `raw` | 管理员 | 本机进出的全部 IP 包，含本机回环 IPC | 标准 pcap（linktype 101） |
| `listen` | 普通用户 | 仅广播、组播与发往本机的 UDP | 文本日志 |
| `auto`（默认） | 自动判断 | 具备管理员权限时用 `raw`，否则 `listen` | 同上 |

端口过滤默认覆盖 `core/ports.py` 中的 Os-Easy 端口，可用 `--ports 7777,8040-8045` 覆盖。
IP 过滤支持单地址、网段、范围与 `!` 排除：排除规则优先，允许规则对报文两端判定，任一命中即抓取。
过滤同时作用于落盘与上传；被过滤的包数在汇总中显示。

`listen` 模式启动时按本机网段推导并加入组播组（`229.9.x.200`、`229.1.x.200`、`229.229.x.200`），
也可用 `--join-groups` 指定，多网卡时用 `--join-iface` 选择网卡。

```
python3 -m oseasy_toolkit capture --mode listen -t 30 -o probe.log
python3 -m oseasy_toolkit capture --mode raw -t 60 -o os-easy.pcap
python3 -m oseasy_toolkit capture --hosts "10.13.0.0/24,!10.13.0.1" -t 60
```

上传功能默认关闭，仅在显式提供接收端地址时启用（界面「地址」或 `--upload-url`）。
数据每 5 秒或满 200 条发送一批，失败批次保留重试，队列上限 5000 条。

边界：任何单机方案只能抓取到达本机网卡的流量，教师机发往其他学生机的单播在无镜像口时不可见；
TCP 会话仅 `raw` 模式可见。

### 6.6 解锁

| 分组 | 动作 |
| --- | --- |
| 输入与桌面 | 键盘放行、清除特殊键掩码、切回默认桌面、清理 Kbd 别名 |
| 网络 | 清零 OeNetLimit 策略块 |
| USB | 关闭管控、重枚举存储 |
| 服务与进阶 | 停止 ProcFireWall、停止两个反制驱动 |

仅改变运行时状态，不修改磁盘文件；状态由页面顶部的体检动作刷新。

### 6.7 挂载

三种方案见 [5.13](#513-挂载)。常见错误与处理：

| 错误 | 原因 | 处理 |
| --- | --- | --- |
| 1326 | 账号或口令错误；Windows 10/11 默认禁用内置 Administrator | 启用该账号或改用其他管理员账号 |
| 1327 | 空口令账号不允许网络登录 | 为账号设置口令或调整本地安全策略 |
| 1219 | 本机已以另一账号连接该目标 | 工具会先断开旧会话并重试一次 |
| 67 | WebDAV 服务未运行、认证级别不足或根目录不可读 | 使用「诊断」按项排除 |

### 6.8 本机 IP

按座位号生成 IP、掩码、网关与 DNS 建议值，并显示对应命令。推荐值遵循 /24 惯例，
网关取同网段 254 并避开冲突地址；异常输入（`.0`、`.255`、网关跨网段）会被指出。

### 6.9 高级

包含远程崩溃实验与教师机 IP 发现。崩溃实验按「解析目标、发送帧、观察退出」执行，
参数含轮次、时长与间隔上限；教师机 IP 发现控件供其他功能复用。

### 6.10 VOI 还原方式

1. 打开「VOI 还原」→「概览」，确认控制设备可打开、能读到 VP_OS_INFO，记下当前逐盘还原方式。
2. 切到「还原模式」，勾选要改的磁盘记录并选择还原方式；「完全开放/每次」日期填 0，每周填 1-7、每月填 1-31。
3. 点「预览改动」核对将变化的字节，再点「写入驱动」；写入前会自动备份，写完立即回读校验。
4. 重启目标机，状态窗与 `VoiClient.log` 中的 `RestoreType[n]` 应同步变化。
5. 若被服务端策略改回，在「策略与补丁」给 ImageManageHelper.dll 打补丁（6 处写入点改 NOP），让策略值落不进 OS 记录。
6. 需要重启客户端（例如让补丁生效）时，点「概览」或「组件与日志」里的「重启 VOI 客户端」。
7. 任何一步结果不符，用「备份与回滚」把写入前的 OS 信息原样写回。

## 7. 命令行



`python3 main.py <子命令>` 与 `python3 -m oseasy_toolkit <子命令>` 等价。

| 子命令 | 用途 |
| --- | --- |
| `gui`、`selftest` | 启动图形界面、执行结构自检 |
| `teacher`、`student`、`zero` | 9003 伪教师、伪学生、零文件回传 |
| `mmpc`、`mmpc-regress` | 9030 命令发送、全命令回归（仅 Windows） |
| `liss` | 8045 命令与探针 |
| `arp` | 二层体检、扫描、投毒、恢复与 netns 实验 |
| `scan` | 局域网扫描 |
| `agent` | 远程控制代理投放 |
| `patch` | 文件与内存补丁的体检、应用、还原、备份 |
| `capture` | 实时抓包 |
| `find-teacher` | 从 7777 广播获取教师机地址 |
| `netcfg` | 本机 IP 配置 |
| `osconfig` | 读写 `skin/core.conf` |
| `mount` | 挂载网络驱动器 |
| `unlock` | 运行时解锁动作 |
| `remote-run` | 在目标机执行一条本工具 CLI 任务（远端执行落地端） |

`python3 main.py --help` 列出全部参数；各子命令的 `--help` 提供完整说明。

## 8. 配置

`config/` 包集中存放可配置的值，运行期可在界面内调整的项写入 `prefs.json`：

| 文件 | 内容 |
| --- | --- |
| `config/app_info.py` | 名称、标题、作者、用途声明与免责声明 |
| `config/oseasy.py` | 厂商目录、文件名、服务名与设备路径 |
| `config/ui.py` | 窗口尺寸、配色、字号、主题优先级与快捷键 |
| `config/tooltips.py` | 控件悬停说明 |
| `config/timings.py` | 可调间隔的出厂默认值 |
| `config/limits.py` | 一次性动作的超时与截断长度 |
| `config/paths.py` | 日志、输出、缓存目录与环境变量名 |

环境变量：

| 变量 | 作用 |
| --- | --- |
| `OSEASY_CACHE_DIR` | 覆盖缓存目录（扫描结果、补丁体检结果） |
| `OSEASY_STARTUP_LOG` / `OSEASY_NO_STARTUP_LOG` | 强制开启或关闭启动耗时输出 |
| `OSEASY_NO_DPI` | 关闭 DPI 感知，用于远程桌面与旧显卡排障 |
| `OSEASY_SCREENSHOT` | 截图模式，抑制悬停提示以保证截图一致 |

## 9. 目录结构

```
OsEasy-ToolKit/
├── main.py                 # 唯一入口：无参启动图形界面，子命令进入命令行
├── pyproject.toml          # 打包与入口点定义
├── BUILD-INFO.txt          # 最近一次打包的版本与文件清单（打包时生成）
├── .github/workflows/      # Windows 侧验证工作流
├── oseasy_toolkit/
│   ├── config/             # 可配置的值（唯一来源）
│   ├── core/               # 纯函数：协议、端口、传输、路径判定
│   ├── domain/             # 业务模型：命令目录、报文构造、计划推导
│   ├── platform/win/       # Windows 原语：进程、网络配置、驱动控制
│   ├── features/           # 功能域：会话对象与流程，不引用界面
│   ├── vendor/             # 内置第三方依赖（psutil，原样保留）
│   ├── reporting/          # 日志与表格渲染
│   ├── regress/            # 回归编排与观测
│   └── app/                # 装配层：图形界面与命令行（gui/theme/ 放自绘主题控件）
├── tests/                  # 自检与界面冒烟
├── tools/                  # 分层检查、未定义名检查、CI 规格导出、截图脚本
├── scripts/                # 打包、截图调度、CI 辅助脚本
├── docs/                   # 架构说明、分析报告、变更日志
│   └── assets/images/      # 全部界面截图（README 引用，scripts/shots.py 生成）
├── dist/                   # 交付包产物（git 忽略）
├── outputs/                # 运行产物：VOI 备份、导出 dump 等（git 忽略）
├── captures/               # 抓包产物（git 忽略）
└── logs/                   # 运行日志（git 忽略）
```

分层规则由 `tools/arch_check.py` 强制：`core(0) < domain(1) < platform/reporting(2) <
features/regress(3) < app(4)`，只允许向更低层引用；`tkinter` 与 `print` 仅出现在 `app/`。
模块拆分后原路径保留转发入口，调用方不受内部结构调整影响。

## 10. 数据与兼容性

| 项目 | 说明 |
| --- | --- |
| 单包上限 | 9030 为 1023 字节，8045 为 1024 字节，定义在 `core/limits.py` |
| 字符编码 | 协议字符串为 UTF-16LE，配置文件为 ASCII 键值 |
| 配置写入 | 按键名 ASCII 升序重写，重算 `/MD5/`，原子落盘并保留 `.bak` |
| 端口 | 见[附录 A](#附录-a端口与协议速查) |
| Python | 3.8 至 3.13（CI 覆盖 3.8 与 3.11） |

平台能力差异：

| 能力 | Windows | Linux |
| --- | --- | --- |
| 9003 / 9030 / 8045 协议与会话 | 可用 | 可用 |
| 图形界面 | 可用（vista 主题） | 可用（clam 回退） |
| 实时抓包 | `raw` 需管理员，`listen` 免管理员 | 仅 `listen` |
| 文件补丁与配置读写 | 可用 | 可用 |
| 内存补丁 | 可用（需管理员） | 不可用 |
| 解锁动作 | 可用（需管理员） | 不可用 |
| 二层帧与 netns 实验 | 依赖 Npcap 与管理员 | 可用（需 root） |
| 远程控制代理 | 可用 | 可用（取决于目标端解释器） |

## 11. 已知限制

- 抓包只能覆盖到达本机网卡的流量；跨交换机、跨网段的单播需要镜像口。
- `listen` 模式看不到 TCP 会话，`raw` 模式需要管理员权限。
- 内存补丁与解锁动作依赖具体客户端版本，版本不符时锚点校验会拒绝执行。
- 假截图补丁需要按版本重写注入布局，当前默认拒绝写入。
- 局域网扫描默认上限为 1024 个地址；Windows 双网卡或双语系统下网段识别可能需要手动填写。
- 挂载与配置写入需目标机具备相应权限；WebDAV 方案要求本机 WebClient 服务与认证级别满足条件。
- 图形界面在 1180 像素宽度下，9030 与 8045 页的命令表会出现横向滚动。

## 12. 安全与合规

- 补丁操作全程校验锚点、原字节与样本哈希，任一不符即中止，写入后回读验证。
- 图形界面中的高危操作需勾选授权项或二次确认；命令行不代替使用者判断授权范围。
- 抓包上传默认关闭，仅在显式提供接收端地址时外发。
- 所有来自目标的内容（报文、字符串、日志）按数据处理，不作为指令执行。
- 使用范围限于自有或已获书面授权的设备与网络。

## 13. 开发与测试

| 命令 | 内容 |
| --- | --- |
| `python3 tests/smoke.py` | 端到端自检：协议不变量、目录与补丁表、回环会话、批量与扫描、界面与命令行接口 |
| `python3 tests/gui_smoke.py` | 界面交互冒烟，需要 `DISPLAY` 或 `xvfb-run` |
| `python3 tools/arch_check.py --strict` | 分层与循环依赖检查 |
| `python3 tools/check_undefined.py` | 未定义全局名检查 |
| `python3 main.py --selftest` | 结构自检 |
| `python3 tests/win_check.py` | Windows 侧规格检查 |
| `python3 scripts/shots.py` | 重拍界面截图；`--check` 校验截图与代码一致 |

结构约束由测试固化：单文件行数上限、测试调度文件长度、模块职责划分。

Windows 侧的补丁校验通过 GitHub Actions 工作流执行，分静态、文件与进程三层；进程层启动真实
客户端进程并按模块基址读取内存比对，可发现仅在真机上出现的重定位问题。

## 14. 版本策略与文档

版本号遵循语义化版本 2.0.0：主版本用于不兼容变更，次版本用于新增能力，修订号用于修复。

变更日志遵循 Keep a Changelog 1.1.0，每条记录按新增、变更、修复、移除、安全、验证分类，
并明确标注未在目标环境验证的项。文档写作规范见 [`docs/development/DOC-STYLE.md`](docs/development/DOC-STYLE.md)。

各功能的协议原理、逆向依据与实现取舍不在本文档展开，`docs/oseasy/analysis/` 下保留了已经完成的
分析报告；面向原理的系统性说明将另行整理。

界面截图由 `scripts/shots.py` 生成并按源码指纹校验；界面改动后未重拍时自检失败。

## 15. 参考项目

以下项目在研究噢易教学系统协议、界面与客户端行为时提供了参考；各项目适配的 OsEasy 版本、
平台与功能范围不同，具体以各自仓库说明为准。

| 项目 | 说明 | 许可证 |
| --- | --- | --- |
| [ClassFree](https://github.com/sjonh3320-bot/ClassFree) | 适用于噢易云机房的免安装学生端脱控 GUI 工具，涉及进程查杀、驱动禁用与自动提权。 | Apache-2.0 |
| [OsEasy_Cloud_ToolBox](https://github.com/kndxhz/OsEasy_Cloud_ToolBox) | 面向噢易云机房的解控软件，提供监控/网络限制解除等基础功能，已宣布进入 EOL 倒计时。 | GPL-3.0 |
| [oseasy-helper](https://github.com/lihaoze123/oseasy-helper) | 基于 10.9.0.4820 研究的 Python CLI：学生端登录、缩略图应答、广播视频输出、文件接收与本机学生端启停。 | MIT |
| [oseasy-helper-multi](https://github.com/aRay4403/oseasy-helper-multi) | 在 oseasy-helper 基础上增加多教室配置与启动器，保留原 CLI、广播窗口与真实桌面缩略图应答。 | MIT |
| [OSeasy-Tool](https://github.com/handsomedogx/OSeasy-Tool) | Windows x86 学生端修复工具：把全屏广播变为可拖动缩放的普通窗口并恢复键盘鼠标与输入桌面。 | MIT |
| [OsEasy-ToolBox](https://github.com/ZiHaoSaMa66/OsEasy-ToolBox) | 面向 V10.8.2.4411 / V10.9.0.4881 噢易学生端的 Windows 工具箱，含进程管理、键鼠/网络限制解除与广播窗口化。 | 未声明 |
| [OsEasy-ToolBox-Lite](https://github.com/ZiHaoSaMa66/OsEasy-ToolBox-Lite) | OsEasy-ToolBox 的轻量版本，支持 Windows 7，提供基础解控与屏幕广播管理功能。 | 未声明 |

## 附录 A：端口与协议速查

| 端口 | 协议 | 用途 |
| --- | --- | --- |
| 7777 | UDP | 频道广播 `teacherip`，每 3 秒一次 |
| 7771 | UDP | 频道扫描与上线通告（组播 229.9.x.x） |
| 7778 | UDP | 屏幕广播（组播 229.1.x.x，16 字节头加分片） |
| 7788 | UDP | 屏幕校验 |
| 8040 | UDP | 管控主通道（16 字节头加 JSON） |
| 8045 | UDP | DeviceControl 本机 IPC |
| 9030 | UDP | npd-auto 本机 IPC（19 条命令） |
| 8888 / 8889 / 8908 / 8898 | UDP | 宏、音频与校验通道 |
| 9001 | TCP | Talkback |
| 9002 | TCP | 学生与教师之间的第二条连接 |
| 9003 | TCP | 教师端主控制连接 |
| 10118 | TCP | 教师与学生管理通道 |
| 8002 / 8003 | TCP | 通道服务器与注册服务器 |
| 8555 / 9100 / 9101 | TCP | 文件分发控制、数据面与共享桌面绑定 |
| 9979 / 9997 | TCP | 文件上报与外部数据 |
| 9201 / 9202 | TCP | 学生示例与校验 |
| 80 / 443 | TCP | 作业服务与 DaaS |

完整列表以 `oseasy_toolkit/core/ports.py` 为准，`python3 -m oseasy_toolkit capture --list-ports` 可打印。

## 附录 B：常见问题

**图形界面无法启动，提示缺少 tkinter。** Linux 需安装发行版提供的 `python3-tk`；Windows 官方安装包已包含。

**抓包结果为空。** 先确认模式：`listen` 只收广播、组播与发往本机的 UDP；`raw` 需管理员。跨交换机流量需镜像口。

**补丁提示锚点不匹配。** 客户端版本与补丁表不一致，使用 `--list` 核对版本；若仅运行期不匹配，则为重定位所致。

**远程控制一直等待反连。** 检查目标机 9030 是否监听、防火墙是否放行反连端口，以及目标端解释器是否可用。

**挂载报 1326 或 1327。** 前者为账号或口令问题，后者为空口令账号的限制；按[6.7](#67-挂载)处理。

**扫描找不到设备。** 确认网段与授权范围，必要时改用「综合」模式以启用 ARP 兜底。

## 许可

本工具用于 Os-Easy 教学系统的运维诊断与授权测试。

请仅对自有或已获书面授权的设备与网络使用。在他人资产上使用可能造成教学中断与数据损坏，
后果由使用者自负。

仓库未附带开源许可证文件；如需再分发或用于商业场景，请先与作者确认授权范围。

内置的 psutil 遵循 BSD-3-Clause 许可证，原文见 `oseasy_toolkit/vendor/psutil/LICENSE`。

作者：NYskyfox　项目主页：https://github.com/NYskyfox/Os-Easy
