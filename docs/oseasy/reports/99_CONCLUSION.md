# 全报告综合结论

> **依据**：`reports/` 下全部 Markdown 报告（组件主报告 7 份、函数目录 6 份、专项 10 份、屏幕广播链 5 份，合计约 10.6 万行），
> 以及 2026-11-08 新增的 9030/8045 两轮指令级复核。
> **方法**：REA 6.8.0 + Ghidra 12.1.3，静态证据为主；实测结论单独标注 run 号。
> **本文定位**：跨报告交叉汇总与一致性校验，不引入无来源的新事实；细节一律回指专题报告。

---

## §0 一句话结论

> Os-Easy 是「**三端主程序 + 两个业务 DLL + 一个 SYSTEM 服务 + 两个内核驱动 + 一条可选的 LISS 管控链**」的教室管控系统。
> 它的根本性安全问题不在算法或加密，而在**本地控制总线一律无认证**：
> **UDP 9030（SYSTEM 服务）可被同网段任意主机直接驱动 → SYSTEM 任意命令执行（已实测）**；
> **UDP 8454 / UDP 8045 是策略与管控的无认证回环总线**（后者即使无 LISS SDK 也由 MMPC 拉起并应答；SDK 缺失时多数能力 fail-open/空转）；
> 另有 **TCP 9030**：`MultiClient` 只是它的 **WebSocket 客户端**（`ws://127.0.0.1:9030`）；**本安装包内未找到该 TCP 服务端**（见 §7-5）。它与 MMPC 的 **UDP 9030** 是“同号不同传输层”。

---

## §1 组件地图

| 组件 | 形态 / 权限 | 角色 | 关键通道 |
|---|---|---|---|
| `Teacher.exe` + `MainLogic.dll` | GUI，用户态 | 教师端主程序 + 业务核心（14,313 函数） | libcurl → 服务端 HTTP；本地 RPC |
| `Student.exe` + `StudentLogic.dll` | GUI 外壳 + 业务 DLL（20,562 函数） | 学生端；**教师消息总调度器 `FUN_10076160`** 按 `type` 分发 58 类消息 | 转发给 MultiClient；UDP 9030/8045 |
| `MultiClient.exe` | 后台，每生一个 | 本机代理 / 广播落地执行者（10,061 函数） | **TCP 9030（WebSocket/HTTP，Boost.Beast；与 MMPC 的 UDP 9030 同号不同层）**；组播 |
| `MMPC.exe` | **Windows 服务，SYSTEM** | 系统控制服务：19 条命令、跨会话拉起、反杀开关 | **UDP 9030（`[::]` 通配）** |
| `DeviceControl_x64/x86.exe` | 用户态（`asInvoker`） | 终端管控执行器：进程/网络/外设三通道 | **UDP 8454 收策略 → UDP 8045 发命令**；两个内核驱动 |
| `LissHelper.exe` | 用户态（`asInvoker`） | LISS SDK 代理（6 条命令） | **UDP 8045（`[::]` 通配）**；动态加载 `LISSClientSDK.dll` |
| `LISSNetInfoSniffer.exe` | 用户态 + Npcap 驱动 | HTTPS 内容审计（关键词） | 混杂抓包 + `WM_COPYDATA` 上报 |
| `AntiHelper.dll` | 用户态安装器（4 导出 658 B） | **装两个内核驱动**并当遥控器 | `\\.\mtpcpt_link` IOCTL |
| 驱动 `mtpcpt.sys` / `mtdrpt.sys` | 内核 | 反杀（`ObRegisterCallbacks` 剥句柄）+ 文件保护 | 服务 `ssdtTookit` / `mmcprotect` |
| `EncryptImpLib.dll` / `FT_ET99_API.dll` | 用户态 | ET99 USB 加密狗授权 | HID |
| `MmcImplBase.dll` | 用户态 | 202 个 `OE_*` 自研运行时工具 | — |

规模：**约 96,882 个本地函数，反编译成功率 99.999%（96,881/96,882）**（唯一失败 `Teacher.exe!0x56cc60`）。

---

## §2 六条主业务链

### 链 1：屏幕广播 / 黑屏肃静（最复杂的一条，5 份报告）
```
Teacher.exe 点按钮 → Quit 分派器 FUN_100691b0 选 pmgb-full|pmgb-rect|pmgb-window
  → MMPCSendBroadcastType(FUN_10065860) 广播码 0–12 → DAT_10180000 → 下发
  → StudentLogic!FUN_10076160 按 type 分发（0x13=广播主、0xc=黑屏肃静）
      → 登记：FUN_10088ea0 → {"type":"send-broadcast-type",...} → UDP 127.0.0.1:8045
      → 准备：键鼠锁 / 黑屏 / 切桌面 NetTeachingDesktop / 起媒体子进程
  → MultiClient!onMessage(0x0042b8c0) 或 JSON 命令表 → App::StartMulticast(0x0041a3b0)
  → CreateProcess("ScreenRender.exe", JSON{remote,port,fullscreen,desktop,...})
  → ScreenRender 建窗：fullscreen=1 无边框全屏 / 0 窗口化 / 2 固定矩形
  → 数据面：ScreenSender 采屏+编码 → 组播/单播 → ScreenRender 解码渲染
```
- **全屏 vs 窗口/区域的本质差异**：全屏走专用隐藏桌面 `NetTeachingDesktop` 并锁鼠标键盘；窗口/区域留在当前桌面。
- **Patch 结论（方案 F）**：改 `fullscreen` 启动参数 1 处 3 字节即可让全部广播类型走窗口链路。

### 链 2：远程命令 `link_ycml`（教师 → 学生执行）
- 教师端对话框 → `MainLogic!SetRemoteCommand` → 消息码 → **TCP/WebSocket** 下发（不是 UDP）。
- 学生端 `Student.exe!FUN_00493a80` 按 `type` 分发 → `FUN_004a64f0` 执行体 → `systemoper.dll`（`SYS_RunCommand`/`SYS_RunProcess`）。
- 应用层**无身份认证**；命令以当前登录用户身份执行（不自动提权），`ShellExecuteW` 无输出回传。

### 链 3：MMPC UDP 9030 —— 系统控制总线（**最严重的暴露面**）
- `MMPC.exe!FUN_00435230` 硬编码 `0x2346`，绑定 **`UDP 0.0.0.0:9030` + `[::]:9030`**，**无 TCP**。
- 报文 = 单个 UTF-8 JSON 数据报（`0 < n < 0x400`），分派键 `type`，**无鉴权、不校验来源、不回包**（3 条信息查询除外）。
- **19 条命令**：`npd-auto / quit-daemon / daemon / multi-config / vdi / quit / uninstall / start-teacher / killallproc / set-teaAndStu-ip / start-multiclient / regedit-broadcast / desktop-type / terminal-mac / idv-terminal-mac / set-time / kill-deviceControl / kill-student / start-lissNet`。
- **`killallproc` = SYSTEM 任意命令执行**：`cmd3` 原文写入 `<安装目录>\kill3.bat` → `CreateProcessW`（SW_HIDE、Session 0、SYSTEM）执行；`cmd1`→`kill1.bat` 仅非 Win10 分支。**已实测 marker 内容 `nt authority\system`（LAN 侧同样成功）**。
- 回归实测 `42443034555`：17/19 生效；`start-lissNet` 因安装包缺 `x64\LISSNetInfoSniffer.exe` **在 64 位系统必然失败**；`set-time` **实测无效**（疑似实参传错栈槽 + 无 `SeSystemtimePrivilege`）。

### 链 4：行为管控 / 设备管控（LISS）
```
Teacher.exe / MainLogic.dll
   → TCP 9003（core.conf /ConnectPort/9003/；教师端监听，学生端 Asio 客户端）
   → StudentLogic!FUN_10076160（帧 [cmd:u32][f1:u32][f2:u32][len:u32][payload]）
        └ cmd 500：payload 原样 + LOG("info") → UDP 127.0.0.1:8454（仅回环，单向）
           → DeviceControl!FUN_140029310（CtrlCode 位图 → 键盘/网络/USB/应用四维）
           → UDP 127.0.0.1:8045 → LissHelper（6 条命令，[::] 通配）→（若已装）LISSClientSDK.dll
```
- **9003 通道**：`ConnectPort` 字符串全文件仅 1 处，`FUN_100740f0` 读 `core.conf` 后存入连接对象 `+0x60`（u16）；`FUN_10083d20` 用该字段构造端点并发起 Asio `async_connect`。学生端**不监听** 9003（唯一 `listen` 是 Asio `select_interrupter`）⇒ 监听方为教师端。
- **策略不落地在学生端**：`StudentLogic` 全程不解析策略（无 `CtrlCode`/`apps` 字面量），`cmd 500` 仅做**日志 + 原样转发**；因此管控内容的决定者是**教师端**。详见 [`behaviorcontrol/01_FULL_CHAIN.md`](behaviorcontrol/01_FULL_CHAIN.md)。
- **抓包实测（2026-09-22，705 s / 149,773 包）**：`9003` 建连后 **+0.14 s** 策略帧即转发到 `127.0.0.1:8454`（payload 逐字节相同）；实测策略原文 `{"CtrlCode":-1140850671,"sendState":1,"serverIp":"192.168.1.200","tipInfo":"网页已经被拦截，请不要搜索限制内容!"}`；`8045 check-liss-sdk` 回 `failed`（本环境无 LISS）；**`CtrlCode` 位 0 = 禁用外网**（`0xBC000011` 生效期间学生机非私网流量归零，`0xBC000000` 清空后恢复，LAN 教学流量不受影响）。详见 [`behaviorcontrol/02_PCAP_ANALYSIS.md`](behaviorcontrol/02_PCAP_ANALYSIS.md)。
- 四维：**键盘(KC/Keyfilter) / 网络(NetWork) / 设备(DUOC) / 应用(应用白·黑名单)**。
- `support-use-device-control` 的回包语义：**只有严格等于 `failed` 才算“不支持”**（超时=支持）；且服务端在**无 SDK 时 fail-open 也回 `success`**（CI 实测，见台账 #20）。
- `StudentLogic` 同时存在**直接调 SDK**（`DAT_102A8620/24`，SDK 为空打 `No LissSDK`）与**走 8045 代理**两条路径；后者的包装在静态层面**零入边/零指针**，且本包**不带 `LISSClientSDK.dll`**；但 **Actions 实测：MMPC 服务启动后约 10 s 会拉起 `LissHelper.exe`，8045 即有监听并应答**（`check=failed`、`can=success`、`support=success(fail-open)`、`stop=success`）。
- `LISSNetInfoSniffer.exe` **不依赖 SDK**：自己实现 Npcap 抓包 + TLS1.2/1.3 解密 + SQLite `net_keyword` 匹配 + `WM_COPYDATA` 上报。

### 链 5：授权
ET99 USB 加密狗：`FT_ET99_API.dll`（HID 驱动层，VID/PID/UsagePage 需完全匹配）+ `EncryptImpLib.dll`（业务封装，1,980 导出仅 4 业务）。教师端另有 `TeaSide.ini [TeaSide] Flag` 作为**本机角色开关**（`Flag=1` 教师端 / 否则学生端），`MMPC` 构造时读取——这也是 `start-teacher` 能改写角色并持久化的根因。

### 链 6：自我保护（反杀）
`MMPC` 加载 `AntiHelper.dll` → **`DllMain` 即安装器**：建服务 `ssdtTookit`(mtpcpt.sys) + `mmcprotect`(mtdrpt.sys)、写 minifilter Altitude=370160、启动两驱动；驱动侧用 `ObRegisterCallbacks` 剥句柄权限（**不是 SSDT hook**，“ssdtTookit” 是误导性命名）。上层 4 导出经 `\\.\mtpcpt_link` IOCTL（`0x22A400` 加、`0x22A404` 删 PID）维持 8 槽位 PID 表；`killallproc` 中的 `kill1/kill3.bat` 即“绕过/清理”手段。

---

## §3 端口与本地通道总表

| 通道 | 监听/绑定点 | 绑定范围 | 权限 | 协议 | 状态 |
|---|---|---|---|---|---|
| **UDP 9030** | `MMPC.exe` | **`[::]` 通配** | **SYSTEM** | 单包 JSON，19 命令 |  实测可利用（SYSTEM RCE） |
| UDP 8045 | `LissHelper.exe` | **`[::]` 通配**（未设 `IPV6_V6ONLY`） | 用户态 | 单包 JSON，6 命令；回 `success`/`failed` | 静态完成；**实测：MMPC 拉起即监听（无需 LISS SDK）** |
| UDP 8454 | `DeviceControl` | **仅 `127.0.0.1`/`::1`** | 用户态 | 单包 JSON 策略（**单向，无 ACK**）；发送方 = **`StudentLogic!FUN_10076160` 的 `cmd 500` 分支（payload 透明转发）**（REA 取证） | 静态完成 |
| **UDP 8040 / 8041** | **教师机 `MultiRender.exe`**（`UdpMessageControllerPort`，出厂 8040） | 通配/具体 host 未运行期坐实 | 用户态 | MultiRender 控制/心跳：ASCII `coming in`（9 B）/ 1000 ms；8041=8040+1 进 xsys 预指令；**本次 705 s 抓包 0 报文** | 静态（[`screenbroadcast/60`](screenbroadcast/60_multirender_control_8040.md)） |
| **TCP 9003** | **教师端**（`MainLogic.dll`；学生端无监听） | 教师机 | 教师端用户态 | 帧 `[frameLen][cmd][f1][f2][f3][payload]`（线上=4+frameLen，frameLen=16+payload）——教学业务主通道、**零认证**；行为管控=`cmd 500` | 静态 + 抓包 343 帧逐字节解帧；**可冒充**（[`impersonation/01`](impersonation/01_FAKE_TEACHER_9003.md)） |
| TCP 9030 | `MultiClient` 仅**客户端**（`ws://127.0.0.1:9030`） | 回环 | 用户态 | WS/HTTP（Beast） | **服务端不在本包内**（§7-5） |
| UDP 组播/单播 | `ScreenSender`→`ScreenRender` | 网卡 | 用户态 | avcodec 视频流 | 端口来自配置/运行时（**`7777` 不是屏幕数据端口**，见下一行） |
| **UDP 7777** | **教师机 `MainLogic` 广播 / 学生机 `StudentLogic` bind `0.0.0.0:7777` 接收** | 教师 `bind teacher_ip:7777` → 目的 `255.255.255.255:7777`；学生通配 | 用户态 | JSON `{channel, checksum, msg_id:"teacherip", teacher_ip}`，**3000 ms** 广播；学生按 `channel & 本地channel != 0` 过滤（[`channelscan/01`](channelscan/01_FULL_REVERSE.md)） |  静态完整 + 抓包 936 帧实测 |
| 命名管道 | `\\.\Global\com.morningcloud.tcloud.multimedia` | 全局 | — | VDI/multimedia broker | 第三方组件，样本无 exe |
| 窗口消息 | `WM_COPYDATA` | 本机 | — | sniffer → MMC 主程序 | 已解 |
| 事件对象 | `DeviceControlEvent` 等 | 本机 | — | 单实例 | 已解 |
| IOCTL | `\\.\ProcFireWall`(0x222000/04/08)、`\\.\FbdAssets`(0x85990010/0c)、`\\.\mtpcpt_link`(0x22A400/04) | 内核 | — | 驱动控制 | 已解 |

---

## §4 安全结论（分级，含验证状态）

| 级 | 结论 | 验证状态 |
|---|---|---|
| **严重** | **UDP 9030 `killallproc`：同网段任意主机 → SYSTEM 任意命令执行**；且可一条命令落地 `kill3.bat` 中的 PowerShell 下载器，换取**持久的 SYSTEM 双向 TCP 通道**（无需 9030 回包；实测 `whoami=nt authority\system`、`SeDebugPrivilege Enabled`；含 LAN 侧成功）。另有**单命令降噪模式**：每次只写/执行一条 cmd.exe 命令，输出经 `curl.exe` 回传 |  实测（run `42436930369` / `42443034555`；反向连接 run `42661869182` PASS；单命令 run `43450089016` PASS，见 [`mmpc/02`](mmpc/02_9030_RCE_REVERSHELL.md)、[9030 命令页实现](../../development/tools/mmpc9030.md)） |
| **严重** | **UDP 9030 `start-teacher`：把学生机持久化为教师端**（写 `TeaSide.ini Flag=1` + 拉起 `Teacher.exe`） |  实测 |
| **高** | **UDP 9030 `quit` / `quit-daemon`**：DoS 9030 全部命令 + 关掉 AntiFunc 保护 |  实测 |
| **高** | **本机无认证控制总线**：9030/8454/8045 均无 token/签名/来源校验，本机任意进程可驱动 | 静态（9030 已实测可控） |
| **高** | **9003 教学主通道零认证，可冒充教师端**：学生端只按 `cmd/f1/f2` 分派，无 token/证书/TLS；攻击者占据学生配置的教师 IP（同网段 ARP 欺骗/改配置）即可下发管控、黑屏、键盘锁等命令 | 静态+抓包逐帧复刻+本地端到端+Actions 实机 PASS（[`impersonation/01`](impersonation/01_FAKE_TEACHER_9003.md)）；ARP 前提已在实验室 netns+veth 复现（§5.5 PASS），真实校园网条件未实测 |
| **高** | **9003 `cmd 0x0D` 零文件命令执行（研究，未采用）**：冒充教师端即可让目标以登录用户身份执行任意命令（`cmd.exe /k`），结果可经 `curl.exe` POST 或 SMB 回传；不落盘、不起脚本解释器 |  实机（run `43262710796` PASS）；因需占据学生配置的教师 IP，该方案未作为默认交付路径，单命令模式验证见 [9030 命令页实现](../../development/tools/mmpc9030.md)（run `43450089016`）；工具实现见 [远程 Agent 与命令通道](../../development/tools/remote-agent.md) |
| **高** | **驱动级自我保护**：`ObRegisterCallbacks` 剥句柄 + 8 槽 PID 表，普通管理员也难以强杀 | 静态 |
| **中** | **8045 可被冒充降级**：客户端只校验回包源端口，且“超时=支持”⇒ 本地进程可令管控“看起来不支持”；`stop` 类无回执 ⇒ 管控可静默失效 | 静态 |
| **中** | **8045 通配绑定**：虽被本机回环使用，但 `[::]` 绑定意味着同网段也能发（LissHelper 为普通权限，非 RCE） | 静态 |
| **中** | **网络审计隐私面**：`LISSNetInfoSniffer` 自解密 TLS 并检索关键词，`SSLKEYLOGFILE` 只是兜底；关键词表由服务端下发（不在二进制） | 静态 |
| **低** | 9030 `set-time`/`start-lissNet` 失效、`terminal-mac` 回 `Null` 等 |  实测 |
| **低** | `multi-config` 可在用户桌面拉起任意程序（需 9030 已可控） | 静态 + 实测现象 |

---

## §5 跨报告一致性结论

以下结论已统一回填到对应专题报告，正文以各报告的最新描述为准：

- 设备控制相关端口均为 UDP：8045 为 LISS 策略/设备管控通道，8454 为 `DeviceControl` 策略入口，9030 为 MMPC 控制总线。
- 9030 使用单包 JSON 数据报，无鉴权与来源校验，共 19 条命令；9003 使用 `[frameLen][cmd][f1][f2][f3][payload]` 帧格式。
- 8040/8041 为 MultiRender 的 UDP 控制与心跳端口，由 `UdpMessageControllerPort` 配置下发。
- `DeviceControl` 的 `CtrlCode` 位 0 表示禁用外网，位 1 表示启用外网；其余位动作以 `devicecontrol/01` §7.2 和 `behaviorcontrol/02` 为准。
- `set-teaAndStu-ip` 把 `teaIp`/`stuIp` 写入 MMPC 会话对象，是 `start-multiclient` 生成参数的数据来源。
- 9003 零认证，教师端按 `cmd/f1/f2` 分派；学生端默认不监听 9003。
- `support-use-device-control` 在缺少 `LISSClientSDK.dll` 时返回 `success`；`start-lissNet` 由 `LissHelper` 启动嗅探器。
- `LISSNetInfoSniffer` 自带采集、解密和 SQLite 关键词匹配实现，不依赖 SDK。
- `student/01` 中 Student 到 MMPC 的 9030 通信为 UDP `sendto`；`student/02` 中 `/Password/` 与 `/MD5/` 的算法和样本核对结果见对应报告。
- 9030 `killallproc`、`multi-config` 等命令的发送链与执行方式见 `mmpc/` 和 `remotecommand/` 报告。

## §6 可复刻性评估

| 组件 | 复刻可行性 | 缺什么 |
|---|---|---|
| `MultiClient` | 高（1908 行规格 + 28 章 + 协议表） | TCP 9030 服务端身份（包内缺失） |
| `Student/StudentLogic` | 高（32,652 函数全反编译 + 6,757 字符串 xref） | 加密报文的具体密钥来源 |
| `Teacher/MainLogic` | 高（34,842 函数） | 服务端 HTTP API 契约（需抓包） |
| `MMPC` | **很高**（19 命令 + 报文全集 + 实测矩阵，可直接照抄） | `ctx+0x55` 来源等台账项 |
| `DeviceControl` | 高 | 策略 JSON 的完整字段表（LISS 侧未提供） |
| `LissHelper` | 高 | `LISSClientSDK.dll` 的真实 ABI（样本未提供） |
| 驱动/授权 | 中 | 驱动需内核调试；ET99 需真实狗或虚拟狗匹配三元组 |

---

## §7 残留未知（按影响排序）

**A. 影响部署/复刻**
1. ~~谁启动 `LissHelper.exe`~~  **部分闭合（Actions 实测）**：`OE_MMPC` 服务启动后约 10 s `LissHelper.exe` 出现并监听 8045（无需 LISS SDK）；但父进程链未取证（→ [`behaviorcontrol/04`](behaviorcontrol/04_ACTION_LIVE_VALIDATION.md) §8）；
2. `LISSClientSDK.dll` 的 7 导出 ABI（样本未提供）；
3. `net_keyword` 词表内容（服务端下发，不在二进制）；
4. ~~`Student.exe` 的 `UDP 7777` 归属~~  **已闭合**：`7777`=`ChannleScanPort` 配置键（教师广播、学生 `StudentLogic!FUN_1001bac0` bind `0.0.0.0:7777` 接收，[`channelscan/01`](channelscan/01_FULL_REVERSE.md)）；屏幕广播数据面**端口号**仍未从常量层闭合（来自配置/运行时）；
5. **TCP 9030 服务端身份**：`MultiClient` 是 `ws://127.0.0.1:9030` 客户端，本包内未找到对应服务端（唯一 `listen` 为 Asio `select_interrupter`）——需真机 `netstat` 观察谁监听 TCP 9030；
6. ~~8454 策略的上游发送方~~  已闭合：**`StudentLogic.dll`**（§2 链 4 / §5 台账 13）；
7. `multimedia` broker 进程身份（管道名指向的第三方组件未在样本中）。
8. **9003 链路的教师端现场与业务鉴权**：学生端侧已闭合（`core.conf`→`+0x60`→Asio `connect`→帧分派→`cmd 500` 转发 8454）；~~教师端 `MainLogic.dll` 的 `listen 9003` 现场未逐函数取证~~  **已闭合（静态）**：监听器 `FUN_1009cbd0` → `AcceptEx`(`0x10136880`，`dwReceiveDataLength=0`) → 完成回调 `FUN_1009f230`；**节点表键=对端 IP（`sin_port` 强制清零）⇒ 同一 IP 二次接入终止旧会话**，并补齐 `cmd 0x56` 的 `f1` 语义（1 上线 / 0 下线）（[`teacher/03_9003_SESSION_MANAGEMENT.md`](teacher/03_9003_SESSION_MANAGEMENT.md)）；**业务层是否校验 `context`/`callSign` 仍未验证**，需真机抓包（详见 `behaviorcontrol/01` §9）。
9. **8040 的 bind 方与 8041 语义**：静态证据指向教师机自己的 `MultiRender.exe`（`UdpMessageControllerPort=8040` + `coming in` 只在 MultiRender 中），但未在运行期坐实；8041 被写进 xsys 预指令，其 socket 语义未逐步跟完（[`screenbroadcast/60`](screenbroadcast/60_multirender_control_8040.md) §7.2）。
10. **抓包侧新增未决**（`behaviorcontrol/02` §8）：① 帧头第 5 个 u32（`f3`）语义；② `CtrlCode` 位 `0x10/0x100/0x1000/0x10000` 的精确动作；③ “网页已经被拦截”提示页面的渲染方式（`tipInfo` 字面量在 `Student.exe`）；④ 回环 `127.0.0.1:567 ↔ 49732` 与大量相邻端口对的进程归属。

**B. 影响安全定级**
7. 真实机房防火墙是否放行 UDP 9030 入站（决定 LAN 伪造是否成立）；
8. `LissHelper` 的 `IPV6_V6ONLY` 运行时取值（静态已闭合为“默认接受 IPv4”）；
9. 真实 AV/EDR 对“SYSTEM 写 `.bat` 到安装目录并执行”的行为；
10. Win7/8 上 `kill1.bat` 的运行时效果（托管 runner 为 Win10）。

**D. 新增线索（待核实）**
1. `MultiMediaConfig.exe` 内有 4 处 `push 0x2346`(9030)、`UnInstall.exe` 有 5 处——二者可能是额外的 **9030 客户端**
   （配置工具/卸载器向 MMPC 发命令？），但均未逐函数核实，先记为线索；
2. `nw.exe`（NW.js 运行时，46 MB）里有 1 处 `push 0x1F6D`(8045)，高度疑似大文件中的字节巧合，未采信。

**C. 文档性**
11. 「DUOC」全称；`ctx+0x55`（winlogon 桌面模式标志）来源；128 位十六进制常量用途；`WaitSeconds` 语义；TLS1.3 密钥调度完整性。

---

## §8 证据与产物索引

| 主题 | 报告 |
|---|---|
| 系统架构 / 13 份二进制对照 | [`00_SYSTEM_ARCHITECTURE.md`](00_SYSTEM_ARCHITECTURE.md) |
| 教师端 | [`teacher/01_FULL_REVERSE.md`](teacher/01_FULL_REVERSE.md) |
| **9003 会话/节点管理（服务端）** | [`teacher/03_9003_SESSION_MANAGEMENT.md`](teacher/03_9003_SESSION_MANAGEMENT.md) |
| 学生端 | [`student/01_FULL_REVERSE.md`](student/01_FULL_REVERSE.md) |
| MultiClient | [`multiclient/01_FULL_REVERSE.md`](multiclient/01_FULL_REVERSE.md) |
| MMPC / 9030 | [`mmpc/01_FULL_REVERSE.md`](mmpc/01_FULL_REVERSE.md)；**RCE 反向连接** [`02_9030_RCE_REVERSHELL.md`](mmpc/02_9030_RCE_REVERSHELL.md)；**GUI 控制台** [远程 Agent 实现](../../development/tools/remote-agent.md)；**单命令降噪** [9030 命令页实现](../../development/tools/mmpc9030.md) |
| 远程命令链 | [`remotecommand/00_OVERVIEW.md`](remotecommand/00_OVERVIEW.md)、[`mmpc/20_MMPC_9030_COMMANDS.md`](mmpc/20_MMPC_9030_COMMANDS.md) |
| 行为管控链（9003→8454→8045） | [`behaviorcontrol/01_FULL_CHAIN.md`](behaviorcontrol/01_FULL_CHAIN.md)；抓包 [`02_PCAP_ANALYSIS.md`](behaviorcontrol/02_PCAP_ANALYSIS.md)；8045 报文规范 [`03_8045_PROTOCOL_SPEC.md`](behaviorcontrol/03_8045_PROTOCOL_SPEC.md)；Actions 实测 [`04_ACTION_LIVE_VALIDATION.md`](behaviorcontrol/04_ACTION_LIVE_VALIDATION.md) |
| 屏幕广播链 | [`screenbroadcast/30`](screenbroadcast/30_student_receive.md) → [`40`](screenbroadcast/40_teacher_originate.md) → [`10`](screenbroadcast/10_multiclient_receive.md) → [`20`](screenbroadcast/20_screen_subprocesses.md)、Patch 方案 [`50`](screenbroadcast/50_PATCH_UNIFIED_WINDOW.md) |
| **8040/8041（MultiRender 控制通道）** | [`screenbroadcast/60_multirender_control_8040.md`](screenbroadcast/60_multirender_control_8040.md) |
| **UDP 7777（频道扫描 / 教师发现）** | [`channelscan/01_FULL_REVERSE.md`](channelscan/01_FULL_REVERSE.md) |
| **冒充教师端（9003 零认证 + fake_teacher 工具 + 实机验证）** | [`impersonation/01_FAKE_TEACHER_9003.md`](impersonation/01_FAKE_TEACHER_9003.md) |
| **冒充学生端（9003 登录/缩略图/目录/远程命令与同类项目版本对照）** | [`impersonation/02_FAKE_STUDENT_9003.md`](impersonation/02_FAKE_STUDENT_9003.md) |
| DeviceControl | [`devicecontrol/01_FULL_REVERSE.md`](devicecontrol/01_FULL_REVERSE.md)（§4/§6 端口定性已由本文 §5 修正） |
| 8045 | [`others/07_PORT_8045_LOOPBACK.md`](others/07_PORT_8045_LOOPBACK.md) |
| LissHelper | [`others/03_LISSHELPER_REVERSE.md`](others/03_LISSHELPER_REVERSE.md) |
| 网络审计 | [`others/06_LISSNETINFOSNIFFER_REVERSE.md`](others/06_LISSNETINFOSNIFFER_REVERSE.md) |
| 反杀/驱动 | [`others/05_ANTIHELPER_REVERSE.md`](others/05_ANTIHELPER_REVERSE.md) |
| 授权 | [`others/01_ENCRYPTIMPLIB_REVERSE.md`](others/01_ENCRYPTIMPLIB_REVERSE.md)、[`04_FT_ET99_API_REVERSE.md`](others/04_FT_ET99_API_REVERSE.md) |
| 基础库 | [`others/02_MMCIMPLBASE_REVERSE.md`](others/02_MMCIMPLBASE_REVERSE.md) |
