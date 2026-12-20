# reports/ — 分析报告
> **首选阅读**：[`99_CONCLUSION.md`](99_CONCLUSION.md) —— 全部报告的系统级综合结论（组件地图、6 条业务链、端口总表、安全分级、**跨报告勘误台账**、残留未知）。


只放 Markdown 报告。机器产出的原始数据在 `../outputs/`。

## multiclient/

| 文件 | 行数 | 日期 | 说明 |
|---|---|---|---|
| `01_FULL_REVERSE.md` | 1908 | 2026-10-24 | **主报告**。MultiClient.exe 完整技术规格，28 章 |
| `02_PROTOCOL_INTERIM.md` | 270 | 2026-10-24 | 早期协议推导过程，**已被 01 取代**，仅留存推导链 |
| `03_ANALYSIS_LEGACY.md` | 392 | 2026-09-06 | 早期 Ghidra 报告，信息较粗，仅作历史参考 |
| `04_OS_EASY_OVERVIEW.md` | 121 | 2026-09-06 | 整个 Os-Easy 系统概览（文件统计层面） |
| `05_PROJECT_SUMMARY.md` | 350 | 2026-09-06 | 项目级统计汇总 |
| `35_FUNCTION_CATALOG.md` | 8352 | 2026-10-24 | **全部 9710 个函数的逐条目录**（第 36 章说明方法论） |

## others/

| 文件 | 行数 | 日期 | 说明 |
|---|---|---|---|
| `01_ENCRYPTIMPLIB_REVERSE.md` | 668 | 2026-10-25 | `EncryptImpLib.dll`：**ET99 USB 加密狗授权**（非加密库），13 章 |
| `02_MMCIMPLBASE_REVERSE.md` | 750 | 2026-10-25 | `MmcImplBase.dll`：202 个 `OE_*` 工具函数全表，8 章 |
| `03_LISSHELPER_REVERSE.md` | 983 | 2026-10-25 | **`LissHelper.exe`：LISS SDK 代理 / UDP 8045 / 6 命令**，18 章 |
| `04_FT_ET99_API_REVERSE.md` | 1564 | 2026-10-26 | **`FT_ET99_API.dll`：ET99 加密狗 SDK / 19 导出 ABI / 14 条 HID 命令全表 / VID+PID+UsagePage**，19 章 |
| `05_ANTIHELPER_REVERSE.md` | 1406 | 2026-10-28 | **`AntiHelper.dll`：内核驱动安装器 / 4 导出 `__cdecl` / 双驱动 `ssdtTookit`+`mmcprotect` / IOCTL 0x22A400·0x22A404 / 8 槽位 PID 表 / `\MmcProtectPort`**，20 章 |
| `06_LISSNETINFOSNIFFER_REVERSE.md` | 1455 | 2026-10-30 | **`LISSNetInfoSniffer.exe`：HTTPS 内容审计 / Npcap 混杂抓包 / 自研 TLS1.2+1.3 解密（ECDHE+HKDF+6 AEAD）/ SQLite `net_keyword` 匹配（双层门控）/ `WM_COPYDATA` 上报 / 9 组件 LISS 套件 / 证据三级分级**，22 章 |
| `07_PORT_8045_LOOPBACK.md` | 246 | 2026-11-08 | **回环端口 8045 客户端全貌**：`DeviceControl`/`StudentLogic`/`MultiClient` 的 8 个发送包装与 6 条命令字段；UDP 同步/异步语义、只校验源端口、超时=支持；`IpProto=0`→IPv4（闭合 U2）；两条并行路径（直接 LISS SDK vs 8045 代理）；**静态可达性与缺 `LISSClientSDK.dll` 的潜伏性结论** |
| `08_OS_EASY_PATCHTOOL_AUDIT.md` | 1115 | 2026-11-05 | **`OsEasyPatchTool.py` 全 patch 点核对（旧版 + 新版增量）**：23+2 项逐条字节级验证；**⑬⑯ 实测无效（§6.5 修正方案 A/B）**；**§8 新版增量**（⑰ 定位正确；假截图 shellcode 2 致命 bug + 1 回归，已修复）；**§9 键鼠锁专项**：⑭ `kb_lock` **方向反了**（patch 了 `DisableKeyboard` 解锁函数→键盘永久锁死，应改 `EnableKeyboard` RVA `0x74A10`），`mc_keyblock` 未覆盖 StudentLogic 键盘锁 |
| `09_MULTIMEDIACONFIG_REVERSE.md` | 576 | 2026-11-28 | **`MultiMediaConfigForTradition.exe`：学生端环境配置向导 / `skin\core.conf` 整体重写 / 11 业务键 + `/MD5/` 重签（`NPQR6STU7VWX8YZ9` 字符集，与我们已知算法完全一致）/ 不碰 `/Password/`、不写注册表、不做备份 / 写 `TeaSide.ini` `Flag=0` / **UDP 127.0.0.1:9030 `{"type":"kill-student"}`** + 按名强杀 15 个学生端进程 / `WinExec` 装 KB3033929**（判据是 `dwPlatformId`，每次保存都尝试）/ **`side` = 本机 IP 个数**（不是教师/学生端）/ `Limit` 组件安装受 argv 门控；本轮 E1–E3 三条勘误，14 章 |

## devicecontrol/

| 文件 | 行数 | 日期 | 说明 |
|---|---|---|---|
| `01_FULL_REVERSE.md` | 649 | 2026-10-31 | **主报告**。`DeviceControl_x86/x64.exe`（同源码双架构合并）：进程冻结→白/黑名单→终止（`\\.\ProcFireWall` 0x222000/04/08 + ntdll Zw 动态解析）/ 网络限速 `NetLimitInterface.dll`（NET_LIMIT_INFO 0x3350B）/ 外设 `\\.\FbdAssets` 0x85990010·0c / 策略入口 **UDP 127.0.0.1:8454**、管控命令出口 **UDP 127.0.0.1:8045**（`LISS_SDK_*` 为死字符串）/ 单实例事件 `DeviceControlEvent`，17 章。**⚠️ 顶部已加勘误：§4/§6 的“HTTP”定性作废，实为 UDP** |
| `35_FUNCTION_CATALOG.md` | 5432 | 2026-10-31 | **全部 5,318 个函数逐条目录**（x86 2,858 + x64 2,460，100% 反编译）：地址/大小/扇入扇出/类别/关键 API 与字符串 |

## mmpc/

| 文件 | 行数 | 日期 | 说明 |
|---|---|---|---|
| `01_FULL_REVERSE.md` | 885 | 2026-10-25 | **`MMPC.exe`：Windows 服务 / UDP 9030（原写 TCP 已修正）/ 19 命令 / 跨会话启动链**，17 章 |
| `02_9030_RCE_REVERSHELL.md` | 176 | 2026-11-10 | **9030 `killallproc` → `kill3.bat` → SYSTEM 反向 TCP 回连**：REA 执行链（`CreateProcessW` 全路径、无 cmd.exe）、1023 B 约束下的 206 B 下载器载荷、Actions 实机 PASS（`nt authority\system` + marker + kill3.bat 快照） |
| `03_9030_RCE_GUI.md` | 90 | 2026-11-10 | **9030 RCE 控制台 GUI（Py3.8/tkinter+ttk）**：SYSTEM/用户会话双 Agent、远程文件浏览与上传下载、远程截图、命令执行、9030 快捷命令；`--agent-test` 在 Actions `42720198174` 取得 16 项 PASS（SHOT 在 Session 0 预期跳过），含 GUI 截图 |
| `04_9030_SINGLE_COMMAND.md` | ~170 | 2026-11-13 | **9030 单命令降噪模式**：一次 `killallproc` 只写/执行一条 cmd.exe 命令，输出经系统自带 `curl.exe` POST 回传（不启 PowerShell/不下载脚本）；GUI 新增「单命令 (9030)」页签 + `--single-cmd-test`；Actions run `43450089016` PASS（回传 `nt authority\system`，`kill3.bat`=命令+CRLF） |
| `05_9030_COMMAND_COVERAGE.md` | 846 | 2026-12-18 | **9030 命令面专项补挖（穷尽性 / 发送方 / TeaSide 正反两向）**：`FUN_00438b70` 19 级 `operator==` 链全枚举 + 每字面量唯一 xref（`0x438c5d`→`0x439826`）；补齐旧报告「内联常量」的 `vdi`=`0x46b79c`、`quit`=`0x46b7dc`；**19 条即穷尽**、无第二分派路径；**19 条发送方全部定位**（含 `MultiClient.exe`/`UnInstall.exe` 两个旧报告漏判的客户端）；**TeaSide `Flag` 唯一远程写入者只有 `start-teacher`→写 1，无「教师端→学生端」远程反向命令（判定 (b)）**、`Flag=0` 须重启 MMPC 才生效；含 10 条勘误表（E1–E10）；**§7 三项补挖全部闭合**：`MultiMediaConfig` 第三处 TeaSide 实为**读**、六条命令追到控件名/回调来源（「安全退出」`MainWnd.h_SafeExit`、狗回调 `FUN_004b1680`）、`MultiClient!0x42d9e0` 实为**裸 UDP 9030**（WS 读法作废）；**§8 最终清零**：`killallproc` 判定量为 `param_1==0x29`（不属菜单面）、菜单全表闭合（`quit`→`multi-config`）、`Limit!=0` 且「学生→教师」时发 `npd-auto`（`Limit` 与角色**有关**）、`FUN_0041f6c0` **不存在**、`MultiClient` 的 WS 线索实为 HTTP 头名注册表；**§6 已「零未决」**，含 15 条勘误（E1–E15）；**§10 multi-config 专项**：发送链/`exePath`+` 1` 参数/真实 SYSTEM(winlogon) 令牌/安全退出表现 |

## behaviorcontrol/

| 文件 | 行数 | 日期 | 说明 |
|---|---|---|---|
| `01_FULL_CHAIN.md` | ~330 | 2026-11-08 | **「行为管控」专题主报告（跨组件业务链）**：教师端 ↔ 学生端 **TCP 9003**（`core.conf /ConnectPort/` → 对象 `+0x60` → Asio `async_connect`）、帧 `[cmd][f1][f2][len][payload]`、分派器 `FUN_10076160`、**`cmd 500` 把策略 payload 原样转发 `127.0.0.1:8454`**、`DeviceControl` 的 `CtrlCode` 位掩码（键盘/网络/USB/应用）、`8045`→`LissHelper`→LISS SDK 的二次代理；含 REA 逐指令证据与证据 ID 索引 |
| `02_PCAP_ANALYSIS.md` | ~260 | 2026-11-08 | **真机抓包实测（705 s / 149,773 包，学生机以太网+Loopback）**：9003 TCP 建连与帧格式实测、`cmd 500` 策略 JSON 原文（`CtrlCode 0xBC000011` + `tipInfo` GBK）、`8454` 回环逐字节一致、`8045` 实测 `failed`、**禁用外网对照实验**（策略生效→外网归零→清空→恢复）、`DeviceControl` `&1 = Disable NetWork` 位映射勘误 |
| `03_8045_PROTOCOL_SPEC.md` | ~190 | 2026-11-08 | **UDP 8045 完整报文规范（可发送/可解析全集）**：分派器全量枚举恰好 6 条命令、JSON 解析/静默丢弃条件、1024 B 缓冲上限、逐命令请求模板+字段类型/默认+回包（`success`/`failed`/无回包）+副作用、`broadcasttype` 编码表、抓包逐包核对与攻击面 |
| `04_ACTION_LIVE_VALIDATION.md` | ~150 | 2026-11-08 | **Actions 真机实测**：Windows runner 安装并启动 `OE_MMPC` 服务 → 2 s 监听 9030、8 s 起 `Student`、**10 s 起 `LissHelper` 并监听 8045**；6 条命令全 PASS；`start-lissNet` 实锤拉起 `LISSNetInfoSniffer.exe`；**`support` 无 SDK 仍 success（fail-open 勘误，台账 #20）** |

## screenbroadcast/

| 文件 | 说明 |
|---|---|
| `00_OVERVIEW.md` | **屏幕广播链总览**：控制面（广播码）→ 学生端分发 → MultiClient 拉起 → ScreenRender 数据面 |
| `10_multiclient_receive.md` / `20_screen_subprocesses.md` | MultiClient 指令中枢 / ScreenSender·ScreenRender 数据面 |
| `30_student_receive.md` / `40_teacher_originate.md` | 学生端接收 / 教师端产生并下发 |
| `50_PATCH_UNIFIED_WINDOW.md` | 统一窗口 Patch 方案（含勘误） |
| `60_multirender_control_8040.md` | **MultiRender 的 UDP 控制通道**：`UdpMessageControllerPort`=8040、`coming in` 心跳（9 B / 1 s）、8041=8040+1 进 xsys 预指令 |

## channelscan/

| 文件 | 说明 |
|---|---|
| `01_FULL_REVERSE.md` | **UDP 7777 频道扫描 / 教师发现专题**：`ChannleScanPort` 是配置键（非立即数，旧“已排除”结论作废）；教师 `MainLogic` 每 3000 ms 广播 `{channel, checksum, msg_id:"teacherip", teacher_ip}` 到 `255.255.255.255:7777`；学生 `StudentLogic` `bind 0.0.0.0:7777` 按 `channel & 本地channel` 位过滤后 `channel_match` 上报；`checksum` 为 6 位奇偶交替随机数；705 s 抓包 936 帧实测（4 台教师 channel=2/4/8/16=2<<n） |


## chat/

| 文件 | 说明 |
|---|---|
| `01_TEACHER_STUDENT_MESSAGE.md` | **教师端 / 学生端「收发消息」专题（跨组件）**：官方 `MainInterface.xml` 右侧 309px 面板与「收发消息」页（`Send`/`MesCombo`/`chatEdit`/`sendmessage`/`clear`/`chatsetmenu`）、`StuSendMsgWnd.xml` / `StuChatSetMenu.xml`；教师端 `FUN_0056cc60` `sendmessage` 分支 → `FUN_005813b0` → `FUN_00567080` → `MainLogic!Message`（`cmd 0x10`，`message` 通道，UTF-16LE）；学生端 `FUN_004a24c0` → `FUN_004a0f50` → `StudentLogic!Message`（上行 `cmd 0x10`，`f3=载荷长度`）；教师端入站 `FUN_1005ed80` 0x10 分支（0x5000 缓冲）与学生端 `FUN_10076160` 的 0x0A/0x10 分支；2026-11-10 双点抓包逐字节解码（教师 30B / 学生 20B）；含残余未知 |

## pcap/

| 文件 | 说明 |
|---|---|
| `01_FIELD_CAPTURE_ANALYSIS.md` | **现场双点抓包（教师机 192.168.1.57 + 学生机 192.168.1.58，2026-11-10）实测报告**：9003 全命令表与时间线 / 7778 屏幕 H.264 包头 / 7777 教师频道 / 7771 新信道 / 8555+9100 文件分发（实测推送 OsEasyPatchTool.py）/ 8040 控制 JSON / 组播泛洪 / ARP 风暴；配套脚本 `tools/pcap_oseasy.py` |

## impersonation/

| 文件 | 说明 |
|---|---|
| `01_FAKE_TEACHER_9003.md` | **冒充教师端专题**：9003 帧格式（`[frameLen][cmd][f1][f2][f3][payload]`，抓包 343 帧逐字节验证）、零认证证据、教师握手时序、命令面与危害分级、`tools/fake_teacher_9003.py`（监听/握手/策略/脚本/回放/自测）、**`cmd 0x0D` 零文件命令通道 `tools/zero_file_cmd_9003.py`（§4.6）**、GUI 伪教师端、本地与 Actions 验证、ARP/改配置前提与缓解建议 |
| `02_FAKE_STUDENT_9003.md` | **冒充学生端专题**：现场抓包（V10.9.1.5145）核对 `cmd 0x5C→0x06` 身份、`cmd 0x59→0x2B` 缩略图（f1=边长、回显）、`cmd 0x57→0x58` 目录体、`cmd 0x0D` UTF-16LE JSON 与回执、`0x56` 重连与无应用层心跳；同类项目（oseasy-helper-multi）版本差异与伪学生最小行为清单 |

## student/

| 文件 | 说明 |
|---|---|
| `01_FULL_REVERSE.md` | Student.exe 主逆向报告（12,090 函数全量 + StudentLogic.dll 20,562 函数） |
| `02_PASSWORD_CHAIN.md` | **学生端退出密码链路专题**：托盘 `quit` → `CSafeQuitDlg`（`StuSafePassWord.xml`）→ `FUN_004b5460` 校验 → 错误弹 `Tip`/`WrongPassword`、正确 `Close(1)` → `FUN_00493280` → `TerminateProcess`；存储 `core.conf` `/Password/`（Crypto++ `DefaultEncryptorWithMAC`，825 字符硬编码密钥 0x576b48）与 `/MD5/` 签名，**实测明文 `OSeasy`**；含 patchtool 对应点核对与残余未知 |
| `03_FAKE_STUDENT_GUI_FEATURES.md` | **伪学生端功能对照与实现**：官方 StudentMainDlg 按钮 → 9003 命令（0x10/0x11/0x60/0x2F/0x0B/0x71/0x73/0x74 等）+ 8555/9100 文件接收 + 自绘主题布局与未验证项 |
| `35_FUNCTION_CATALOG.md` | Student.exe 全部函数逐条目录 |
| `36_STUDENTLOGIC_CATALOG.md` | StudentLogic.dll 全部函数逐条目录 |

## teacher/

| 文件 | 说明 |
|---|---|
| `01_FULL_REVERSE.md` | Teacher.exe 主逆向报告 |
| `02_STUDENT_PASSWORD_DISTRIBUTION.md` | **教师端「学生端密码」设置与下发专题**：`SetMenu.xml` 的 `StudentPas1/2`（掩码）+「安全码快捷键查看」`CPassWordTipDlg`；本地写 `StuPassword`/`Password`；`FUN_00581250` 动态调用 `MainLogic.dll!SendStudentParaConfig`（导出 43）→ JSON `StuSet` + `/*//` → 学生端 `FUN_00493a80` 消息 `0x1C` 取 `StuPassword`→`0x499a40` 解密→写 `Password`；含 9003 抓包判据与残余未知 |
| `03_9003_SESSION_MANAGEMENT.md` | **9003 会话与节点管理专题（服务端在 `MainLogic.dll`）**：`core.conf /ConnectPort/` → WORD 存 `Logic+0x58` → 监听器 `FUN_1009cbd0` → `AcceptEx`(`0x10136880`) → 完成回调 `FUN_1009f230`；**`AcceptEx` 接收缓冲=0 ⇒ TCP 握手完成即登记节点，不要求应用层握手**；节点表键=**对端 IP（`sin_port` 强制清零，`0x1008A3F0`）**⇒ 同一 IP 二次接入会**终止该 IP 上已有会话**（`0x1009F3C9` → `FUN_1009c1d0`，发 `0x56/f1=0` + `shutdown`）；新增帧 `0x56` 语义（`f1=1` 上线 / `f1=0` 下线）；keepalive 15 s/5 s、应用层无超时；连接计数泵缺陷（`cur++` 先于比较、拒绝分支不减回）；学生端两条断连路径（`0x56`→`Sleep(3000)`≈3 s；EOF/RST→立即≈1 s）且**无应用层心跳** |
| `04_CLASSROOM_FEATURES.md` | **教师端课堂功能区：命令码、官方 XML 与外部组件调用**（2026-12-20）：`0x1D` 屏幕/区域广播与 `ScreenSender.exe` 17 键启动 JSON、`0x13` 演示、`0x51` 击鼓/音乐、`0x52` 电子抢答、`0x28/0x29` 电源、`0x71/0x61/0x67/0x19/0x68/0x32-0x35/0x6F/0x7B/0x0B` 简单帧；官方 `skin/*.xml` 二级弹窗对照、抓包未覆盖项与未接入功能清单 |
| `35_FUNCTION_CATALOG.md` | Teacher.exe 全部函数逐条目录 |
| `36_MAINLOGIC_CATALOG.md` | MainLogic.dll 全部函数逐条目录 |

## drivers/

| 文件 | 说明 |
|---|---|
| `00_START_STOP_MATRIX.md` | **学生端管控组件启动/停止总表**：9 个驱动 + 用户态执行器的组件全景、9003→8454→8045→驱动的下发链路、启动链（`DriverInstall.exe /dN` 编排、只有 `OeNetLimitSetup /InstallAndStart` 会 `StartService`）、停止链（可停性总表 + `easyusbflt` 1052 成因 + `OeNetLimit` 二次加载失败的决策树）、**免重启停用点**（网络 `0x122048` 全 0、USB `0x9C412410`）、现场决策表 |
| `10_USERMODE_INSTALLERS.md` | 8 个安装器的 argv / SCM 调用序列 / 服务属性 / 失败分支；含 **NSIS 脚本完整还原**（689 条 entry、`/dN` 上限 32、返回码丢弃） |
| `20_KERNEL_KB_PROCFW_FBDATS.md` | `KbFilter`（Ctrl2cap 衍生，Unload 残留悬空过滤设备）/ `ProcFireWall`（可停，有 UAF 竞态）/ `FbdATS`（**无 DriverUnload，只能重启**） |
| `30_KERNEL_USB_NET_MISC.md` | `easyusbflt`（1052）+ `OeNetLimit`（**不是 LWF，是 WFP callout；二次加载必失败**）+ `mtpcpt`/`mtdrpt` + `npf`/`tdifilter`；§E 免重启停用点 |
| `40_INPUT_LOCK_CHAIN.md` | 键鼠锁与锁屏全链：`LockKeyboard.dll`（`0xB2004/0xB2008` 私有码）+ `systemoper.dll!SYS_LockScreen`（`MCLOCK Desktop` 切桌面）+ `MultiClient` 调用点 + **解锁手册** |
| `50_UNLOCK_COMPARE.md` | **真机实测对比（2026-11-29，windows-latest）**：我方直连 IOCTL vs 原厂 `OeNetlimit.dll` 的关网/开网/USB 效果、驱动内写入字节、返回值可用性；含三条旧结论的勘误 |

> 勘误速记（相对更早的 `devicecontrol/` 与 `docs/analysis/`）：`OeNetLimit` 的 `DriverEntry` 是 `0x117F0`、`DriverUnload` 是 `0x12338`（旧文写的 `0x19008/0x16694` 实为 `easyusbflt` 的）；`FbdATS` 的 `0x85990010` 是 **SET**、`0x8599000C` 是 **GET**（旧文相反）；`OeKbdFilter` 在整包内无调用方——键盘锁走的是 `\\.\Kbd` 私有码由 `KbFilter` 在键盘类栈上拦截。

## 组件目录约定

`multiclient/`、`teacher/`、`student/`、`mmpc/`、`devicecontrol/` 各自是一个**独立组件**的专属目录，内部命名一致：

`screenbroadcast/` 是**屏幕广播链专题**（控制面 → 学生端 → MultiClient → ScreenRender/MultiRender），`behaviorcontrol/` 是**行为管控链专题**，均跨组件，故单列目录、不套用下面的 `01/35` 命名，`channelscan/` 是**频道扫描/教师发现专题**，`impersonation/` 是**冒充教师端/协议伪造专题**。

| 文件名 | 作用 |
|---|---|
| `01_FULL_REVERSE.md` | 该组件的主逆向报告（唯一权威版本） |
| `35_FUNCTION_CATALOG.md` | 该组件全部函数的逐条目录（可达数十万行） |
| `02_`/`03_`/`04_`/`05_` | 仅在确实存在中间产物或补充材料时出现（如 `multiclient/`） |

`others/` 只放**不成体系的一次性组件**（加密狗 DLL、辅助 DLL、嗅探器等），按数字序号递增。

`behaviorcontrol/` 是**跨组件业务链专题**（教师端 → 学生端 → 本机管控执行），不绑定单一 PE，故单列目录。

## 阅读顺序

1. `04_OS_EASY_OVERVIEW.md` —— 先了解这个系统是什么
2. 按组件进对应目录读 `01_FULL_REVERSE.md` —— 核心，直接查需要的章节
3. 需要定位具体函数时查同目录 `35_FUNCTION_CATALOG.md`
4. 其余按需

## 报告里标注的含义

- ✅ —— 有静态证据支撑，可直接用于复刻
- 标注「推断」—— 逻辑成立但未经动态验证
- §27「剩余 12%」—— 静态分析无法覆盖，必须抓包/断点

## 约定

- 报告内引用数据时使用相对路径 `../../outputs/...`，不要写 `/root/ghidra/...` 绝对路径
- 新增报告按 `NN_描述.md` 编号，避免出现第二个「主报告」
