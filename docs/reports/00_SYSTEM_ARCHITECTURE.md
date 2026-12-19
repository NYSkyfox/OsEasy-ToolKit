# Os-Easy 多播教学系统 —— 十三份二进制交叉对比与系统架构

> 基于 `MultiClient.exe`、`Student.exe`、`Teacher.exe` **三份主程序**、
> `StudentLogic.dll`、`MainLogic.dll` **两份核心业务 DLL**、
> `EncryptImpLib.dll`、`MmcImplBase.dll` **两份支撑 DLL**、
> **`MMPC.exe`（系统控制服务）**、**`LissHelper.exe`（LISS SDK 代理）**、
> **`FT_ET99_API.dll`（ET99 加密狗 SDK）**、**`AntiHelper.dll`（内核驱动安装器）**、
> **`LISSNetInfoSniffer.exe`（HTTPS 内容审计器）**
> 的完整静态逆向报告
> 数据来源：REA 6.7.0 + Ghidra 12.1.3；**96,882 个本地函数，96,881 个反编译成功**（DeviceControl 计 x86+x64 两份）
> （唯一失败为 `Teacher.exe!0x56cc60` 43 KB 超大函数，已用 `objdump` 补齐关键调用序列）
> 日期：2026-10-30

---

## §1 十三份二进制一览

| | `MultiClient.exe` | `Student.exe` | `Teacher.exe` |
|---|---|---|---|
| 大小 | 1,189,376 B | 2,161,152 B | 3,732,480 B |
| SHA-256 | `c04f7634…c79a9` | `b97a03a0…939450` | `e55c79fd…b9e143` |
| 格式 | PE32 i386 GUI | PE32 i386 GUI | PE32 i386 GUI |
| ImageBase | `0x400000` | `0x400000` | `0x400000` |
| 入口点 | `0x004dc97a` | `0x0050de04` | `0x005f6139` |
| 函数数（本地） | 9,710 | 12,090 | **20,530** |
| 字符串数 | 1,917 | 6,742 | **11,737** |
| `.text` 大小 | 0xe9400 | 0x1725ae | 0x270d95 |
| `.rsrc` 大小 | — | 48 KB | **702 KB** |
| 命令行 | ANSI (`argv`) | ANSI (`get_narrow_…`) | **Unicode (`get_wide_…`)** |
| UI 框架 | **无**（后台/控制台） | DuiLib + MFC | DuiLib + MFC + `CWndShadow` |
| HTTP 栈 | Boost.Beast | 自研 Winsock | **libcurl** |
| 对称加密 | Boost.Beast zlib | CryptoPP 3DES-EDE2/CBC | CryptoPP 3DES-EDE2/CBC |
| 随机数 | — | — | **BCryptGenRandom** |
| 业务通道 | **自身实现**（WS/HTTP 9030） | **转发给 MultiClient** | 自身实现（libcurl → 服务端） |
| 授权 | — | **ET99 USB 加密狗**（`EncryptImpLib` §14） | **ET99 USB 加密狗 + 授权文件 + 云端** |
| 行为管控 | — | — | **USB / 网络 / 应用 / 键过滤** |
| 插件 / 核心 DLL | — | **`StudentLogic.dll`（2.89 MB，20,562 函数）** + **`EncryptImpLib.dll`（752 KB，ET99 加密狗授权）** | **`MainLogic.dll`（1.68 MB，14,313 函数）** |
| 公共基础库 | **`MmcImplBase.dll`（150 KB，202 导出）** | **`MmcImplBase.dll`** | **`MmcImplBase.dll`** |
| 授权方式 | 加密狗 | **ET99 USB 狗**（`FT_ET99_API.dll`）+ `TeaSide.ini [TeaSide] Flag` | **ET99 USB 狗**（同一 DLL） |
| 核心 DLL 的加密 | — | **CryptoPP 全套**（对称 + ElGamal/DSA 公钥 + SHA-1/256 + BaseN） | 仅 SHA-1/256 + Base64 |
| 核心 DLL 的 GDI/桌面 | — | **`BitBlt`/`GetDIBits`/`SwitchDesktop`/`SetThreadDesktop`/`SetWindowsHookEx`** | **无**（纯逻辑） |
| 核心 DLL 的 JSON 库 | — | **两套**（JsonCpp + nlohmann 风格） | JsonCpp 一套 |

### 1.1 两份支撑 DLL

| | `EncryptImpLib.dll` | `MmcImplBase.dll` |
|---|---|---|
| 大小 | 752,128 B | 150,016 B |
| SHA-256 | `ee1a1134…892596` | `1745e794…95e366` |
| ImageBase | `0x10000000` | `0x10000000` |
| 入口点 | `0x10072f1a` | `0x1000a5c0` |
| 函数数（本地） | 4,803 | 731 |
| 字符串数 | 3,346 | 514 |
| 导出数 | **1,980**（仅 4 个业务） | **202**（全工具） |
| 定位 | **ET99 USB 加密狗授权** | **自研基础运行时库** |
| 被谁依赖 | `Student.exe` / `Teacher.exe` | 全部 7 个二进制 |
| 依赖谁 | `FT_ET99_API.dll`（HID + SETUPAPI） | 仅系统 DLL |
| 业务逻辑 | 有（授权判定） | **无** |
| 报告 | [`others/01`](others/01_ENCRYPTIMPLIB_REVERSE.md) | [`others/02`](others/02_MMCIMPLBASE_REVERSE.md) |

### 1.2 系统控制服务 `MMPC.exe`

| 项 | 值 |
|---|---|
| 大小 | 551,424 B |
| SHA-256 | `2588ef27…ee5437d` |
| 格式 | PE32 i386，**subsystem=3（Console）**，无导出 |
| ImageBase | `0x400000` |
| 入口点 | `0x0051bc5` |
| 函数数（本地） | **4,434** |
| 字符串数 | 1,119 |
| **服务名** | **`MMPC`**（`StartServiceCtrlDispatcherA`；安装由 `InstallServer.exe` 的 `sc create MMPC ... start= auto` 完成） |
| 监听 | **UDP 9030**（`0x2346` 硬编码；`0.0.0.0` + `::` 通配，无 TCP 监听） |
| 命令数 | **19** 条 JSON 命令 |
| 运行身份 | Session 0 / SYSTEM |
| 定位 | **本地系统控制服务**（跨会话启动 / 进程生命周期 / 时间 / 防火墙 / DeviceControl / LISS 嗅探） |
| 报告 | [`mmpc/01`](mmpc/01_FULL_REVERSE.md) |

---

## §2 角色分工（从代码结构读出）

```
                     ┌──────────────────────────────┐
                     │  教师端 Teacher.exe          │
                     │  · DuiLib 主界面（31 功能键）│
                     │  · 授权 / 行为管控            │
                     │  · libcurl → 服务端 HTTP API  │
                     └───────────┬──────────────────┘
                                 │ 多播/单播媒体（UDP 组播 + TCP）
        ┌────────────────────────┼────────────────────────┐
        │                        │                        │
┌───────▼────────┐   ┌───────────▼──────────┐   ┌─────────▼────────┐
│ 学生端         │   │ MultiClient.exe      │   │ 子进程族         │
│ Student.exe    │──▶│ · mmc.cfg 配置加载   │   │ ScreenSender     │
│ · DuiLib UI    │RPC│ · App::onMessage     │   │ ScreenRender     │
│ · 考试子系统   │   │ · 6 个二进制命令码   │   │ AudioSender      │
│ · StudentLogic │   │ · WS/HTTP 9030       │   │ Barrage / MicrIcon│
│ · EncryptImpLib│   │ · 桌面 NetTeachingDesk│  │ SharedDesktop    │
│   (ET99狗授权) │   │                       │  │                  │
└────────────────┘   └──────────────────────┘   └──────────────────┘
```

### 2.1 关键结构发现

1. **`MultiClient.exe` 是"每学生一个"的本地代理/接收器**
   - 命令行 `MultiClient.exe <connectIp> <studentIp>`，argc 必须 == 3
   - 连出/使用 9030（并由 MMPC 服务监听）、9002/9004，以及 **UDP 8045**（发给 `LissHelper.exe`）
   - 创建专用桌面 `NetTeachingDesktop`（`CreateDesktopA`）
   - 从 `mmc.cfg` 读配置（`0x0042ad10`）

2. **`Student.exe` 把控制命令转给 `MultiClient.exe`**
   - 6 个 JSON 命令经 **UDP 127.0.0.1 / ::1 : 9030** 发出（`sendto` 单包，无 `connect`）：
     `{"type":"daemon"}`、`{"type":"quit-daemon"}`、`{"type":"start-teacher"}`、
     `{"type":"npd-auto"}`、`{"type":"multi-config","exePath":…}`、
     `{"type":"killallproc","cmd1":…,"cmd3":…}`
   - 学生端**自己不实现**多播接收，而是让 MultiClient 干
   - **业务主体在 `StudentLogic.dll`（已完整逆向，见 `student/01_FULL_REVERSE.md` §13）**：
     20 个业务导出、20,562 个函数、**62 路教师消息总调度器**（`FUN_10076160`，110 KB）、
     **13 条本地 RPC 命令**（9030 + 8045 双端口）
   - `Student.exe` 只是 DuiLib 外壳（UI + 进程启动 + 27 路连接/考试码调度）

3. **`Teacher.exe` 是纯编排者，业务在 `MainLogic.dll`**
   - 媒体功能由 `toolkits\bin\*.exe` 子进程完成
   - **`MainLogic.dll`（已完整逆向，见 `teacher/01_FULL_REVERSE.md` §13A）**：
     61 个业务导出、14,313 个函数、**`Quit` 按钮总分派器**（13 KB，20 个控件）、
     **3 个 UDP JSON 协议解析器**（含 `mouse`/`keybroad` **远程输入注入**）、
     **`SetLissSslKey` 设置系统 `SSLKEYLOGFILE`**（TLS 全量解密能力）
   - `Teacher.exe` 负责授权与行为管控 UI，`MainLogic` 负责与教室内学生机通信
   - **`MainLogic` 无 GDI / 无桌面切换 / 无加密原语** —— 教师端把重能力下推给学生端

---

## §3 端口汇总

| 端口 | 十六进制 | **监听方（本轮已全部定位）** | 客户端 | 用途 |
|---|---|---|---|---|
| **9030** | `0x2346` | **`MMPC.exe`**（`FUN_00435230` 硬编码；**UDP**，`bind 0.0.0.0`+`::`） | **`Student.exe`（6 条，UDP `sendto`）/ `StudentLogic.dll`（5 条）** / MMPC 自身 | **系统控制通道**（**单包 JSON 数据报**，`0<n<0x400`，19 条命令；无长度前缀/无行分隔） |
| **8045** | `0x1f6d` | **`LissHelper.exe`**（**UDP** 服务端，`bind [::]:8045`，无 listen/accept） | `StudentLogic.dll`（6 条）/ `DeviceControl_x64|x86`（4 条）/ `MultiClient.exe`（2 条）；均发往 `127.0.0.1` | **LISS 策略 / 设备管控通道**（`can-broadcast`、`check-liss-sdk`、`send-broadcast-type`、`start-lissNet`、`stop-device-control`、`support-use-device-control`）；请求单包 JSON，响应纯文本 `success`/`failed` |
| **8454** | `0x2106` | **`DeviceControl_x64|x86.exe`**（**UDP** 接收端，bind 仅 `127.0.0.1`/`::1`，处理器 `FUN_140029310`；单向无回包） | **`StudentLogic.dll!FUN_10076160`**（`push 0x2106` + `FUN_1008E6C0` `sendto`，REA 取证） | **管控策略入口**：单包 JSON（`CtrlCode` 位掩码 + `apps` 数组）→ 三通道执行 |
| **9003** | `0x232B` | **教师端**（`MainLogic.dll`；学生端**不监听**，唯一 `listen` 为 Asio `select_interrupter`） | **`StudentLogic.dll`**（Asio 客户端：`core.conf /ConnectPort/9003/` → 对象 `+0x60` → `async_connect`） | **教学业务主通道**（教师↔学生）：帧 `[frameLen][cmd][f1][f2][f3][payload]`（线上=4+frameLen，frameLen=16+payload）；**零认证**（[`impersonation/01`](impersonation/01_FAKE_TEACHER_9003.md)）；**行为管控 = `cmd 500`** → payload 原样转发 `127.0.0.1:8454`（[`behaviorcontrol/01`](behaviorcontrol/01_FULL_CHAIN.md)） |
| **8040 / 8041** | `0x1f68` / `0x1f69` | **教师机 `MultiRender.exe`**（UDP；`UdpMessageControllerPort` 出厂 8040，`bind` 方未运行期坐实——推断） | 学生机 `MultiRender.exe`（`controller_port` 来自 9003 `cmd 0x2d` 配置 JSON；`controler_host` 为其启动参数） | **MultiRender UDP 消息控制/心跳**：ASCII `coming in`（9 B）每 1000 ms；8041 = 8040+1 被写进 xsys 预指令；本次 705 s 抓包 **0 报文**（[`screenbroadcast/60`](screenbroadcast/60_multirender_control_8040.md)） |
| **7777** | `0x1E61` | **教师机 `MainLogic`（发送）/ 学生机 `StudentLogic`（`bind 0.0.0.0:7777` 接收）** | 教师 `bind teacher_ip:7777` → `255.255.255.255:7777`；学生通配接收 | **频道扫描 / 教师发现**：JSON `{channel, checksum, msg_id:"teacherip", teacher_ip}` 每 **3000 ms** 广播；学生按 `channel & 本地channel != 0` 过滤后 `channel_match` 上报（[`channelscan/01`](channelscan/01_FULL_REVERSE.md)） |
| 9002 | `0x232a` | MultiClient | — | 辅助通道（`FUN_00415d30()==0` 分支） |
| 9004 | `0x232c` | MultiClient | — | 辅助通道（else 分支） |
| **8081** | — | 服务端 | Teacher（HTTPS 时固定） | 服务端 API（`https://%s:8081/...`） |
| 80 / 配置端口 | — | 服务端 | Student / Teacher（HTTP 时） | 服务端 API（`http://%s:%d/...`） |

> **三个无认证回环/局域网总线的监听方均已定位并完成逆向**：`MMPC.exe` = **UDP 9030**（通配）、`LissHelper.exe` = **UDP 8045**（通配）、`DeviceControl` = **UDP 8454**（仅回环），见 §17、§18、§22。
> 另有**教学业务主通道 TCP 9003**：教师端监听、学生端 Asio 客户端（`core.conf /ConnectPort/`），行为管控经 `cmd 500` 转发到 8454 —— 见 [`behaviorcontrol/01`](behaviorcontrol/01_FULL_CHAIN.md)。 该通道**零认证**，冒充教师端即可下发命令（[`impersonation/01`](impersonation/01_FAKE_TEACHER_9003.md)）。
> 9030 由**服务**持有（SYSTEM），这解释了为什么它能操作进程、桌面与防火墙；8045 / 8454 由**普通用户进程**持有（`asInvoker`），只做策略翻译与 SDK 代理。
> 另有 **UDP 8040（`UdpMessageControllerPort`）**：不是广播端口，而是 MultiRender 的 UDP 控制/心跳端点（`coming in` 9 B / 1 s），8041 = 8040+1 写入 xsys 预指令 —— 见 [`screenbroadcast/60_multirender_control_8040.md`](screenbroadcast/60_multirender_control_8040.md)。
> 另有 **UDP 7777（`ChannleScanPort`，源码拼写即 `Channle`）**：教师端每 3 s 向 `255.255.255.255:7777` 广播 `{channel, checksum, msg_id:"teacherip", teacher_ip}`，学生端 `bind 0.0.0.0:7777` 按频道位过滤 —— 见 [`channelscan/01_FULL_REVERSE.md`](channelscan/01_FULL_REVERSE.md)。
> 注：9030 与 MultiClient 的 `ws://127.0.0.1:9030` 是**同号不同传输层**（UDP 服务 vs TCP/WebSocket 客户端），不冲突。

### 3.1 命名管道

| 管道名 | 方向 | 出现位置 | 用途 |
|---|---|---|---|
| `\\.\Global\com.morningcloud.tcloud.multimedia` | 客户端（MMPC 发起） | **`MMPC.exe`** | 多媒体转发（`{"method":"multimedia","args":{"teacher_ip","student_ip"}}`） |

> `Global\` 前缀 = **跨会话可见**；`morningcloud.tcloud` 是第三方厂商域名反写。
> 协议：请求 `[u32 长度][JSON]`，响应 `≤1024 字节 文本`，一问一答。

---

## §4 服务端 HTTP API 对照

| 端 | URL 模板 | 语义 |
|---|---|---|
| Student | `http://%s:%d/client/?grade_name=%s&class_name=%s&student_name=%s` | 学生端上报身份 |
| Student | `http://www.baidu.com` | 连通性探测 |
| Teacher | `http://license.os-easy.com/api/multimedia/v1` | **云端授权** |
| Teacher | `https://%s:%d/8081/login` / `http://%s:%d/login` | 登录 |
| Teacher | `https://%s:%d/8081/thor/media/class` / `http://%s:%d/thor/media/class` | 班级媒体资源 |
| Teacher | `https://%s:%d/8081/thor/mobile` / `http://%s:%d/thor/mobile` | 移动端/投屏 |
| Teacher | `http://%s:%d/manage/?grade_name=%s&class_name=%s` | 班级管理 |
| Teacher | `http://%s:%d/api/workspace/call/` | 工作空间调用 |
| Teacher | `http://%s:%d/watch_self`（带 `mac=%s`） | 心跳/自监控 |
| Teacher | `http://%s:%d/encode` | 编码服务 |

**观察**：`/client/`（学生）与 `/manage/`（教师）使用**同一套 query 参数**
（`grade_name` / `class_name`），说明服务端用统一模型管理班级。

---

## §5 二进制协议（MultiClient 侧，供对照）

`MultiClient.exe` 的 `App::onMessage`（`0x0042b8c0`，28,355 B）处理
`[cmd][f1][f2][len][data]` 五元组：

| cmd | 语义 | f1 / f2 |
|---|---|---|
| `0x30` | 屏幕数据/传输 | f1: 0=stop / ≠0=start；f2: 0=接收槽 A（`+0x164`）/ 1=槽 B（`+0x170`） |
| `0x2C` | 全屏切换 | — |
| `0x7E` | 微图标（Mirco Icon） | — |
| `0x81` | 弹幕（BARRAGE） | 1=start / 3=stop |
| `0x82` | 截图（SHOT） | 2=start / 4=stop |
| `0x12` | 屏幕数据帧 | — |

**App 对象布局**（`MultiClient`）：

```
+0x34  fullscreen      +0x54  mircoId        +0x58  RegisterType
+0x5c  barrageState    +0x5d  shotState      +0x68  cmd 表
+0xd4  studentIp       +0xec  connectIp      +0x104 bInVdiWindowClient
+0x164 receiver slot A +0x170 receiver slot B +0x1a0 broadcastMode
```

---

## §6 加密与安全姿态

| 项 | 观察 |
|---|---|
| 对称加密 | CryptoPP **3DES-EDE2 + CBC**（Student 与 Teacher 都有） |
| 随机数 | Teacher 用 `BCryptGenRandom`（CNG） |
| 授权 | Teacher 三重：加密狗（`DogInvalid`/`NotFoundDog`）+ 授权文件（`shouquanwenjian`）+ 云端（`license.os-easy.com`） |
| **加密狗实现** | **`EncryptImpLib.dll`** = ET99 USB 狗（`FT_ET99_API.dll`，`vid_096e&pid_0303`，设备 ID `09189434`，PIN `0123456789ABCDEF`，§14）→ 写 `TeaSide.ini [TeaSide] Flag = 0/1`。**注意：它只决定"是否允许"，不参与任何消息加密** |
| 授权绑定 | `RegisterServerIp` + `RegisterServerBindingMac`（IP + MAC） |
| 应用层认证 | **未发现**——MultiClient 的 41 个 dispatcher 字符串中无认证逻辑；学生端 RPC 无 token |
| 传输安全 | 可选 HTTPS（`UsingHttps` 配置），HTTP 时明文 |
| 注入/钩子 | 三端主程序**均无** `CreateRemoteThread` / `WriteProcessMemory` / `SetWindowsHookEx`；**但 `StudentLogic.dll` 有 `SetWindowsHookExW(WH_GETMESSAGE)`**（§13.16） |
| **远程输入注入** | **`MainLogic!FUN_10064340` 解析 UDP JSON `{"id":"mouse"/"keybroad"}` → `mouse_event`/`keybd_event`**（§13A.10）；`FUN_10072100` 主动过滤 Ctrl/Alt/Win 键 |
| **TLS 解密** | **`MainLogic!SetLissSslKey` 写系统环境变量 `SSLKEYLOGFILE=C:\ProgramData\LISSClient\sslkey.log`** → 所有走 OpenSSL 的进程 TLS 主密钥落盘（§13A.13） |
| **UDP 协议认证** | **无**。唯一"校验"是 `vender_id == "oseasy.mmc.udp"` 一个固定字符串；`MainLogic` 的 3 个解析器都只查这一项 |
| 管控实现 | 靠"杀进程 + 抢前台 + 隐藏桌面 + 子进程 + 策略文件" |

> **安全结论**：这套系统假设运行在**受控的机房内网**。
> 学生端 → MultiClient 的本地 RPC（9030）**无任何认证**，任何本机进程都能发那 6 个命令。
> 这是设计上的信任边界，不是漏洞报告，但复刻时必须知道。

---

## §7 桌面接管能力对照

| 能力 | MultiClient | `Student.exe` | **`StudentLogic.dll`** | `MainLogic` | `Teacher.exe` |
|---|---|---|---|---|---|
| 创建专用桌面 | ✅ `CreateDesktopA("NetTeachingDesktop")` | ❌ | ✅ `CreateDesktop` 导入 | ❌ | ❌ |
| 切换桌面 | — | ❌ | ✅ `SwitchDesktop` + `SetThreadDesktop` + `OpenInputDesktop` + `CloseDesktop` | ❌ | ❌ |
| **黑屏锁桌面** | — | — | ✅ `NetTeachingBlackDesktop`（`FUN_1008ac40`） | ✅ `BlackSilent`(0x0c) + `hpsj` + `FreeBlackScreen ips:%s` | ✅ `link_hpsj` |
| **键盘注入** | — | — | ✅ `keybd_event` | ✅ `FUN_10072100`（UDP `keybroad`） | ❌ |
| **鼠标注入** | — | — | ✅ `mouse_event` | ✅ `FUN_10072160`（UDP `mouse`） | ❌ |
| **屏幕抓取** | — | — | ✅ `BitBlt` + `GetDIBits` | ❌ | ❌ |
| **全局消息钩子** | — | — | ✅ `SetWindowsHookExW(WH_GETMESSAGE)` | ❌ | ❌ |
| 隐藏任务栏 | — | ✅ `ShowWindow(Shell_TrayWnd, 0)` | — | — | — |
| 隐藏桌面图标 | — | ✅ `ShowWindow(ProgMan, 0)` | — | — | — |
| 隐藏开始按钮 | — | ✅ `FindWindowW("Button")` + `ShowWindow` | — | — | — |
| 改工作区 | — | ✅ `SystemParametersInfoW(0x2f)` = `SPI_SETWORKAREA` | — | — | — |
| 抢前台焦点 | — | ✅ `AttachThreadInput` + `SetForegroundWindow` | — | — | — |
| 杀进程 | — | ✅ RPC `killallproc` + `TerminateProcess` | ✅ `CreateProcessA/W`（无 `WinExec`） | ✅ `TerminateProcess` | ✅ `FUN_00456bb0` |
| 重启 shell | — | ✅ `WinExec("C:\Windows\explorer.exe", 5)` | ❌ | ❌ | — |
| 锁学生机 | — | ✅ `StuLockWnd.xml` | ✅ `LockScreen` + `lockConfig.json` | ✅ `SetKeyBoardLock`(0x70) | ✅ `LockStuDlg.cpp_*` |

---

## §8 复刻优先级建议

若目标是 Python 复刻：

| 优先级 | 组件 | 理由 |
|---|---|---|
| **P0** | `MultiClient.exe` | 唯一有明确二进制协议的组件（`[cmd][f1][f2][len][data]` + 6 命令码），且端口/对象布局已完整还原 |
| **P1** | `Student.exe` 的 RPC 层 | 只有 6 个 JSON 命令，格式已逐字段还原（§2.1），最容易复刻 |
| **P2** | `Teacher.exe` 的 HTTP API 层 | 端点已知，但请求/响应 schema 需抓包 |
| **P3** | **`StudentLogic.dll`** | ✅ **已完整逆向**（§13，20,562 函数 / 62 路调度器 / 13 条 RPC）—— 业务逻辑已可复刻 |
| **P4** | **`MainLogic.dll`** | ✅ **已完整逆向**（§13A，14,313 函数 / 61 导出 / 3 个 UDP 解析器）—— 教师端指令层已可复刻 |
| **P5** | 媒体子进程族 | 20+ 个独立 exe，需逐个逆向 |
| **P6** | **`EncryptImpLib.dll`** | ✅ **已完整逆向**（§14）—— **不是加密库，是 ET99 USB 加密狗授权模块**（4 个业务导出 / 15 个 ET99 API / 设备 ID `09189434` + PIN `0123456789ABCDEF`） |
| **P7** | **`MmcImplBase.dll`** | ✅ **已完整逆向**（§15）—— 202 个 `OE_*` 工具函数，纯基础设施库，无业务逻辑 |
| **P8** | **`MMPC.exe`** | ✅ **已完整逆向**（§17，4,434 函数 / 19 命令 / **UDP** 9030 服务端 / 跨会话启动链） |
| **P9** | **`LissHelper.exe`** | ✅ **已完整逆向**（§18，1,092 函数 / UDP 8045 / 6 命令 / LISS SDK 代理） |

**当前缺口**（复刻前必须补齐）：
1. ~~`StudentLogic.dll`~~ —— ✅ **已完成**（§13）
2. ~~`MainLogic.dll`~~ —— ✅ **已完成**（§13A）
3. ~~`EncryptImpLib.dll`~~ —— ✅ **已完成**（§14）—— 定性修正为"ET99 加密狗授权"，非传输加密
4. ~~`MmcImplBase.dll`~~ —— ✅ **已完成**（§15）—— 纯工具库
5. ~~`MMPC.exe`（9030 服务端）~~ —— ✅ **已完成**（§17）—— 系统控制服务 / 19 条命令 / 跨会话启动链
6. ~~**8045 端口的监听进程**~~ —— ✅ **已定位为 `LissHelper.exe`**（`0x1f6d` + 全部 6 条命令字符串 + PDB 10.9）
7. ~~**`LissHelper.exe`**~~ —— ✅ **已完成**（§18）—— UDP 8045 服务端 / 6 条命令 / LISS SDK 动态加载代理
8. 服务端 API 的 JSON schema
9. 多播媒体流的实际编码/封装格式
10. ~~`FT_ET99_API.dll`~~ —— ✅ **已完成**（[`others/04`](others/04_FT_ET99_API_REVERSE.md)）—— ET99 加密狗 SDK / 19 导出 / 14 条 HID 命令
11. ~~`AntiHelper.dll` 内部实现（MMPC 的反杀内核）~~ —— ✅ **已完成**（§20）—— 实为**内核驱动安装器 + 用户态遥控器**，自身无任何反杀逻辑
12. `LISSClientSDK.dll` / `LockKeyboard.dll` 内部实现（外部组件）
13. 媒体子进程族（`ScreenSender.exe` / `AudioSender.exe` 等 20+ 个）
14. 多媒体 broker 进程（管道 `Global\com.morningcloud.tcloud.multimedia` 持有者，第三方）

---

## §9 三端共同的技术基线

| 项 | 值 |
|---|---|
| 编译器 | MSVC 14.x（VS2015），`/MD` |
| CRT | UCRT（`api-ms-win-crt-*`） |
| 公共库 | `MmcImplBase.dll`（202 导出，`OE_*` + `COe*` 类） |
| 安全 | `/GS` + `/guard:cf` + SEH |
| 异常 | `__CxxFrameHandler3` + `_except_handler4_common` |
| 无 PDB | 三端均未内嵌 PDB |
| 字符串 | 大量 `element/*.png` + `*.xml` 皮肤资源（外置） |
| JSON | nlohmann 风格（头文件内联，非 DLL） |

---

## §10 报告索引

| 组件 | 主报告 | 函数目录 |
|---|---|---|
| MultiClient | [`multiclient/01_FULL_REVERSE.md`](multiclient/01_FULL_REVERSE.md)（40 章） | [`multiclient/35_FUNCTION_CATALOG.md`](multiclient/35_FUNCTION_CATALOG.md)（9,710） |
| Student | [`student/01_FULL_REVERSE.md`](student/01_FULL_REVERSE.md)（22 章 + §13 核心 DLL） | [`student/35_FUNCTION_CATALOG.md`](student/35_FUNCTION_CATALOG.md)（12,090） |
| **StudentLogic.dll** | 并入 [`student/01_FULL_REVERSE.md`](student/01_FULL_REVERSE.md) **§13**（27 小节） | [`student/36_STUDENTLOGIC_CATALOG.md`](student/36_STUDENTLOGIC_CATALOG.md)（**20,562**） |
| Teacher | [`teacher/01_FULL_REVERSE.md`](teacher/01_FULL_REVERSE.md)（22 章 + §13A 核心 DLL） | [`teacher/35_FUNCTION_CATALOG.md`](teacher/35_FUNCTION_CATALOG.md)（20,530） |
| **MainLogic.dll** | 并入 [`teacher/01_FULL_REVERSE.md`](teacher/01_FULL_REVERSE.md) **§13A**（27 小节） | [`teacher/36_MAINLOGIC_CATALOG.md`](teacher/36_MAINLOGIC_CATALOG.md)（**14,313**） |
| **EncryptImpLib.dll** | [`others/01_ENCRYPTIMPLIB_REVERSE.md`](others/01_ENCRYPTIMPLIB_REVERSE.md)（13 章） | 4,803 函数（§13 覆盖度） |
| **MmcImplBase.dll** | [`others/02_MMCIMPLBASE_REVERSE.md`](others/02_MMCIMPLBASE_REVERSE.md)（8 章 + 完整导出表） | 731 函数 / 202 导出（§3 全表） |
| **MMPC.exe**（系统控制服务） | [`mmpc/01_FULL_REVERSE.md`](mmpc/01_FULL_REVERSE.md)（17 章） | 4,434 函数（§13 覆盖度） |
| **行为管控链（专题，跨组件）** | [`behaviorcontrol/01_FULL_CHAIN.md`](behaviorcontrol/01_FULL_CHAIN.md)（教师端 9003 → 学生端 cmd 500 → 8454 → 8045） | — |

---

## §11 各二进制 × 三个协议栈（最终拓扑）

```
┌───────────────────────────────────────────────────────────────────────┐
│  Teacher.exe  (3.73 MB, 20,530 fn)   ← DuiLib 外壳 / 授权 / 行为管控 UI │
│      ↓ LoadLibrary + GetProcAddress (61 导出)                          │
│  MainLogic.dll (1.68 MB, 14,313 fn)  ← 教师端业务引擎                   │
│      ├─ UDP 组播 229.8.x.x  ──────────────┐  (语音对讲 / 遥控)          │
│      ├─ UDP JSON {"vender_id":"oseasy.mmc.udp"}  │                     │
│      │     ├─ id="mouse"    → mouse_event        │  ← 远程输入注入       │
│      │     ├─ id="keybroad" → keybd_event        │                     │
│      │     └─ 11 条业务命令 (vlc/newfolder/RequestImage/BroadCastRect…)│
│      ├─ TCP 自定义消息 [code][a0][a1][a2][payload]  │                  │
│      │     45 个消息码（0x0b…0x81）                 │                   │
│      └─ libcurl → http://%s:%d/channel_register     │                  │
└──────────────────────────────────────────────────────┼─────────────────┘
                                                       │
                              ┌────────────────────────▼────────────────┐
                              │  MultiClient.exe (1.19 MB, 9,710 fn)     │
                              │  · WS/HTTP 9030 (0x2346)  ← 硬编码       │
                              │  · 控制面 8045 (0x1f6d)                  │
                              │  · 6 命令码 [cmd][f1][f2][len][data]     │
                              │  · CreateDesktopA("NetTeachingDesktop")  │
                              └───────────────┬─────────────────────────┘
                                              │ 本地 RPC 127.0.0.1 / ::1
┌─────────────────────────────────────────────▼─────────────────────────┐
│  Student.exe  (2.16 MB, 12,090 fn)   ← DuiLib 外壳 / 进程启动           │
│      ↓ LoadLibrary + GetProcAddress (20 导出)                          │
│  StudentLogic.dll (2.89 MB, 20,562 fn)  ← 学生端业务引擎                │
│      ├─ 62 路教师消息总调度器 FUN_10076160 (110 KB)                    │
│      ├─ 13 条本地 RPC（9030 × 8 条 / 8045 × 5 条）                     │
│      ├─ 窗口消息分派 FUN_10083d20 (52 KB, 10 个定时器槽)               │
│      ├─ GDI32 屏幕抓取 + SwitchDesktop 桌面切换                        │
│      ├─ SetWindowsHookExW(WH_GETMESSAGE) 全局消息钩子                  │
│      ├─ CryptoPP 全套（3DES / ElGamal / DSA / SHA / BaseN）           │
│      └─ LISSClientSDK.dll (7 导出) + LockKeyboard.dll                  │
└───────────────────────────────────────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────────┐
│  横切依赖（与业务协议无关，被全部主程序共享）                            │
│                                                                       │
│  MmcImplBase.dll (150 KB, 731 fn, 202 导出)                           │
│      · OE_CreateLock / OE_Lock / OE_Unlock          ← 4 个主程序全用    │
│      · OE_SafeLockSet*/Get*                         ← 临界区保护        │
│      · OE_EvCreateEvent / Wait / Send / Reset       ← 事件同步          │
│      · OE_AllocMem / FreeMem / MemCpy / MemSet      ← 内存              │
│      · OE_IsFileExist / DeleteFile / DeleteFile64   ← 文件              │
│      · ?OE_PcNameStrCompare@@YAGPAD0@Z              ← 计算机名比较       │
│      · OE_RunProcessByUser (CreateProcessAsUser + winsta0\default)     │
│      · OE_SystemOff / OE_ReSetWindows (SeShutdownPrivilege)            │
│      · OE_BuildUdpPacket (手工 IPv4+UDP 报文)                          │
│      · OE_GenMd5 / OE_SetCheckSum (模 1000 自定义校验)                 │
│                                                                       │
│  EncryptImpLib.dll (752 KB, 4,803 fn, 1,980 导出 / 4 业务)             │
│      · AddStudentEncryptConnect / AddTeacherEncryptConnect            │
│      · ET99 USB 加密狗：vid_096e&pid_0303 / devId "09189434"          │
│      · → 写 TeaSide.ini [TeaSide] Flag = "0"/"1"                      │
│      · 依赖 FT_ET99_API.dll (HID + SETUPAPI)                          │
└───────────────────────────────────────────────────────────────────────┘
```

**规模汇总**：

| 二进制 | 大小 | 函数数 | 字符串数 | 导出 | 状态 |
|---|---:|---:|---:|---:|---|
| `MultiClient.exe` | 1,189,376 B | 9,710 | 1,917 | — | ✅ 已逆向 |
| `Student.exe` | 2,161,152 B | 12,090 | 6,757 | — | ✅ 已逆向 |
| **`StudentLogic.dll`** | **2,887,680 B** | **20,562** | **3,456** | **54**（20 业务） | ✅ **本轮完成** |
| `Teacher.exe` | 3,732,480 B | 20,530 | 11,752 | — | ✅ 已逆向 |
| **`MainLogic.dll`** | **1,684,480 B** | **14,313** | **2,417** | **61**（全业务） | ✅ **本轮完成** |
| **`EncryptImpLib.dll`** | **752,128 B** | **4,803** | **3,346** | **1,980**（4 业务） | ✅ **本轮完成** |
| **`MmcImplBase.dll`** | **150,016 B** | **731** | **514** | **202**（全工具） | ✅ **本轮完成** |
| **合计** | **12,557,312 B** | **82,739** | **30,159** | **2,297** | **全部反编译成功** |

---

## §12 三端消息码交叉验证（协议契约的静态证明）

> 三份二进制**独立编译**（不同 PDB 路径、不同 JSON 库、不同 SEH 密度），
> 但消息码表**一致** —— 这是协议作为稳定接口契约的静态证据。

| 码 | 十进制 | `MainLogic.dll` 发送导出 | `StudentLogic.dll` | `Student.exe` |
|---|---:|---|:---:|:---:|
| `0x0b` | 11 | `SendCallSignToNewStudent` / `SendToCallSign` | ✅ | — |
| `0x0c` | 12 | `BlackSilent` | ✅ | — |
| `0x0d` | 13 | `SetRemoteCommand` | ✅ | — |
| `0x10` | 16 | `Message` | ✅ | — |
| `0x13` | 19 | `StopRemoteControlToAll` | ✅ | — |
| `0x18` | 24 | `NotifyFile` | ✅ | — |
| `0x19` | 25 | `Assign` | ✅ | ✅ |
| `0x1c` | 28 | `SendStudentParaConfig` | ✅ | — |
| `0x27`/`0x28`/`0x29` | 39/40/41 | `SetRemoteCommand`（3 子码） | ✅ | — |
| `0x2d` | 45 | `FUN_1006c8e0`（SendKeyParams） | ✅ | — |
| `0x2f` | 47 | `ExamSendFile` | ✅ | ✅ |
| `0x32` | 50 | **`ExamTchStart`** | ✅ | ✅ |
| `0x33` | 51 | **`ExamTchPause`** | ✅ | ✅ |
| `0x34` | 52 | **`ExamTchContinue`** | ✅ | ✅ |
| `0x35` | 53 | **`ExamTchEnd`** | ✅ | ✅ |
| `0x36` | 54 | **`ExamTchStandard`** | ✅ | ✅ |
| `0x3a` | 58 | **`ExamTchDelay`** | ✅ | ✅ |
| `0x3b` | 59 | **`ExamTchResend`** | ✅ | ✅ |
| `0x43` | 67 | `TcClose` | ✅ | ✅ |
| `0x4d` | 77 | `SetTimeServerIP` | ✅ | ✅ |
| `0x4e` | 78 | `ExamFileTransferStart` | ✅ | ✅ |
| `0x4f` | 79 | `ExamFileTransferEnd` | ✅ | ✅ |
| `0x51` | 81 | `StartMusical` | ✅ | — |
| `0x56` | 86 | `FUN_1009ea90` | ✅ | — |
| `0x57` | 87 | `FUN_100678c0`/`FUN_10067a40`/`FUN_10069d40` | ✅ | — |
| `0x5f` | 95 | `SetLockAfterNetWorkBroken` | ✅ | — |
| `0x61` | 97 | `AcceptFileSubmitRequst` | ✅ | — |
| `0x65` | 101 | `Completed` | ✅ | — |
| `0x67` | 103 | `AutoSumbitFile` | ✅ | ✅ |
| `0x6a` | 106 | `ReceiveFileFailed` | ✅ | — |
| `0x6f` | 111 | `SendFixedPosition` | ✅ | ✅ |
| `0x70` | 112 | `SetKeyBoardLock` | ✅ | — |
| `0x71` | 113 | `SwitchOnWhiteboard` | ✅ | — |
| `0x72` | 114 | `SendImageFile` | ✅ | ✅ |
| `0x73` | 115 | `PublishRankingList` | ✅ | ✅ |
| `0x74` | 116 | `RewardFlower` | ✅ | ✅ |
| `0x7b` | 123 | `RemoteWatch` | ✅ | — |
| `0x80` | 128 | `FUN_100d2260` | ✅ | — |

**统计**：`MainLogic` 发 **45** 码 → `StudentLogic` 消费 **41/45（91%）**、`Student.exe` 消费 **23/45（51%）**。

**两代考试协议并存**（向后兼容的静态证据）：

| 码族 | 使用者 | 语义 |
|---|---|---|
| **新码 `0x32`–`0x3b`** | `MainLogic` → `StudentLogic` | 开始/暂停/继续/结束/标准/延长/重发 |
| **旧码 `0x77`–`0x7a`** | `Student.exe` 直连 MultiClient | exampause(119) / examend(120) / — / examextend(122) |

`StudentLogic.dll` **同时实现两套**（62 个分支里两代码都在）→ 兼容老版本 `Teacher.exe`。

---

## §13 本轮新增/修正的结论（17 条）

| # | 早期结论 | 本轮结论 | 证据 |
|---:|---|---|---|
| 1 | 学生端只有 12,090 个函数 | **32,652 个**（+ `StudentLogic.dll` 20,562） | §13.25 |
| 2 | 教师端只有 20,530 个函数 | **34,843 个**（+ `MainLogic.dll` 14,313） | §13A.25 |
| 3 | `StudentLogic.dll` 只有 7 个导出、仅记录 ABI | **20 个业务导出全部还原**，含 62 路调度器 | §13.2 / §13.16 |
| 4 | 学生端无桌面切换能力 | **`StudentLogic.dll` 有完整 `CreateDesktop`/`SwitchDesktop`/`SetThreadDesktop`** | §13.8 |
| 5 | 学生端 RPC 只有 6 条命令（9030） | **`StudentLogic` 另有 13 条**（9030 × 8 + **8045 × 5**） | §13.15 |
| 6 | 9030 是三端唯一硬编码端口 | **8045（`0x1f6d`）也是硬编码**，用于设备管控/广播控制 | §13.15 |
| 7 | `link_hpsj` 未定 | **黑屏肃静**（`MainLogic!Quit` 分支 + `blacksilent` 配置） | §13A.6 |
| 8 | `link_pmlz` 未定 | **屏幕录制**（`MainLogic!Quit` → 清空录制缓冲） | §13A.6 |
| 9 | `link_fenzjx` 未定 | **分组教学**（空分支，UI 高亮；业务由 `Assign` 0x19 完成） | §13A.6 |
| **9b** | **按钮语义靠"拼音缩写反推"** | **方法论错误**：`skin/MainInterface.xml` 内含厂商自书的 `<Button name="X">` + `<Label text="中文">` 配对，**408 个 `name → text` 对**可抽出。已按此权威表逐条替换 | §12.2 |
| **9c** | 按钮译名错 7 处 | `spjx` 视频教学→**影音广播**；`yyzb` 语音广播→**视频直播**；`wjcs` 文件传输→**下发作业**；`jgch` 结果查看→**击鼓传花**；`ksjk` 考试监考→**收取试卷**；`drst` 导入试题→**试卷查询**；`yydj` 语音对讲→**不是按钮**（过度推断） | `skin/MainInterface.xml` |
| **9d** | `link_gdwzsj` / `link_yjgfwq` 未定 | **固定位置上机** / **一键关服务器**（皮肤 XML 官方标签） | §12.2 |
| 10 | 三端均无输入注入 | **`MainLogic` 有 UDP JSON → `mouse_event`/`keybd_event`** | §13A.10 |
| 11 | 未发现 TLS 解密能力 | **`MainLogic!SetLissSslKey` 设置系统 `SSLKEYLOGFILE`** | §13A.13 |
| 12 | 三端均无 `SetWindowsHookEx` | **`StudentLogic` 有 `WH_GETMESSAGE` 全局消息钩子** | §13.11 |
| 13 | 学生端加密只有 3DES | **`StudentLogic` 含完整 ElGamal/DSA/SHA-1/256** | §13.22 |
| 14 | 教师端无 GDI 能力 | **确认无**（`MainLogic` 无 GDI/无桌面/无加密原语）—— 重能力全在学生端 | §13A.20 |

---

## §14 `EncryptImpLib.dll` —— ET99 加密狗授权模块

> 详细报告：[`reports/others/01_ENCRYPTIMPLIB_REVERSE.md`](others/01_ENCRYPTIMPLIB_REVERSE.md)

### 14.1 定性修正（重要）

此前本文 §206/§211 把本 DLL 记为"学生端加密连接（仍未逆向）"。**逆向完成后的结论与之不同**：

> **`EncryptImpLib.dll` 不是传输加密库，而是 ET99 USB 加密狗（软件保护锁）的授权模块。**

它只回答一个问题：**"当前机器上是否插着合法的加密狗？"** 不参与任何教学消息的加解密。

### 14.2 证据

| 证据 | 内容 |
|---|---|
| 导入表 | `FT_ET99_API.dll` 的 15 个函数（`et_FindToken` / `et_Verify` / `et_GetSN` / `et_HMAC_MD5` / `et_SetKey` / …） |
| 设备 ID | 硬编码 `vid_096e&pid_0303`（Feitian ET99 的 USB VID/PID） |
| 硬编码设备 ID | `09189434`（8 hex → 4 字节 `09 18 94 34`，传给 `et_FindToken`/`et_OpenToken`） |
| 硬编码用户 PIN | `0123456789ABCDEF`（16 hex → 8 字节，传给 `et_Verify`，`pinType=0`） |
| 设备通知 | `RegisterDeviceNotificationW` + `GUID_DEVINTERFACE_USB_DEVICE` |
| 窗口类 | `UIDogPnpWindow` / `UIDogPnpWindowFirst`（Dog = 加密狗） |
| RTTI | `ILCETAuthorize` / `CET99Operation` / `EncryptManager` / `CDogPnpWindow` / `IPnpNotify` |
| 构建路径 | `D:\dmt\master\10.9\Output\Release\EncryptImpLib.pdb` |

### 14.3 导出结构（1,980 个导出，仅 4 个是业务）

| 分类 | 数量 |
|---|---|
| `DuiLib::*`（静态链接的界面库） | 1,952 |
| `CWndShadow::*` | 24 |
| **业务 API** | **4**：`AddStudentEncryptConnect` / `AddTeacherEncryptConnect` / `EncryptDlg` / `UnLoadPnpWindow` |

> `EncryptDlg` 是**空壳**（反汇编只有两次 `std::function` 析构），保留原因属历史遗留。

### 14.4 授权流程

```
Student.exe / Teacher.exe
  └─ GetProcAddress / LoadLibraryW("EncryptImpLib.dll")
       └─ AddStudentEncryptConnect(hwnd) 或 AddTeacherEncryptConnect(hwnd)
            ├─ et_FindToken                    枚举令牌
            ├─ et_OpenToken                    打开令牌
            ├─ et_Verify(h, 0, "0123456789ABCDEF")   校验用户 PIN（devId 已在 Open 时用过）
            ├─ et_GetSN                       读 8 字节序列号 → 16 字符 hex
            ├─ MD5_HMAC(GUID15, SN16) → et_SetKey   生成并注入会话密钥
            ├─ et_Write(0xCC, 4, {1})         写"已激活"标志
            └─ et_CloseToken
       ↓ 失败
  WritePrivateProfileStringW(L"TeaSide", L"Flag", L"0", TeaSide.ini)
       ↓ 成功
  WritePrivateProfileStringW(L"TeaSide", L"Flag", L"1", TeaSide.ini)
```

**`TeaSide.ini` 的 `[TeaSide] Flag`**：

| 值 | 含义 |
|---|---|
| `"0"` | 加密连接禁用（无狗 / 加载失败 / 校验失败） |
| `"1"` | 加密连接启用（狗校验通过） |

### 14.5 自研编解码（复刻必须照抄，不能用现成库）

| 函数 | 作用 | 字母表 |
|---|---|---|
| `FUN_10024f00`（6,799 B） | 自定义 Base32 **编码** | `ABC1DF2GHI3JKL4MNPQR6STU7VWX8YZ9`（非字典序） |
| `FUN_100252f0`（5,543 B） | 自定义 Base32 **解码** | 同上 |

输入长度必须是 5 的倍数（编码）/ 8 的倍数（解码），输出以 `-` 每字符分隔。

### 14.6 与传输加密的关系（澄清）

- `EncryptImpLib.dll` 决定**是否允许**建立加密连接。
- `Student.exe` 内 CryptoPP 的 `3DES-EDE2/CBC` 决定**如何**加密。
- 两者**互不调用**（`EncryptImpLib` 未导入任何 CryptoPP 符号，`Student.exe` 也未把加密逻辑放进 `EncryptImpLib`）。

### 14.7 覆盖度

| 指标 | 值 |
|---|---|
| 过程总数 | 5,247（本地 4,803 + 外部 444） |
| 反编译成功 | **4,803 / 4,803（100%）** |
| 伪代码总字节 | 3,450,154 |
| 字符串 | 3,346 |
| 业务字符串 xref | 58 / 58 解析成功 |

---

## §15 `MmcImplBase.dll` —— 自研基础运行时库

> 详细报告：[`reports/others/02_MMCIMPLBASE_REVERSE.md`](others/02_MMCIMPLBASE_REVERSE.md)

### 15.1 定性

> **202 个 `OE_*` 工具函数，零业务逻辑。** 把 Win32 琐碎操作封装成稳定 C 接口。

关键判据：

- 514 条字符串中**没有任何教学业务术语**（全是 CRT 错误、Win32 API 名、格式模板、STL 类型名）
- 只导入 `USER32.dll` 的 **1 个函数**（`MessageBoxA`），无窗口类、无 DuiLib、无 GDI
- 无协议码、无端口、无 URL、无密钥

### 15.2 导出分类（202 个）

| 类别 | 数量 |
|---|---|
| 进程/应用包装类（`COeAppWrapper` / `COeFrame` / `COeProcessWrapper`） | 38 |
| IP / MAC 校验与转换 | 33 |
| 字符串处理 | 26 |
| 事件 / 锁 / 线程 | 22 |
| 进程启停 | 17 |
| 文件操作 | 14 |
| 编码转换 | 8 |
| 格式化 / 时间 | 5 |
| Socket | 12 |
| 注册表 | 4 |
| 位操作 | 4 |
| 内存 / 排序 | 10 |
| 加密 / 校验 | 4（`OE_GenMd5` 标准 MD5、`OE_SetCheckSum` 自定义模 1000、报文构造 ×2） |
| 系统控制 | 5（关机/重启/版本探测） |

### 15.3 值得注意的能力

| 函数 | 能力 |
|---|---|
| `OE_RunProcessByUser`（`0x100062b0`） | `CreateProcessAsUserA` + `lpDesktop = "winsta0\\default"` —— **从服务会话启动用户可见进程** |
| `OE_StopProcess`（`0x10005dc0`） | `cmd.exe /c taskkill /F /IM %s` |
| `OE_SystemOff`（`0x10006580`） | `SeShutdownPrivilege` + `ExitWindowsEx` + `shutdown.exe` 回退 |
| `OE_ReSetWindows`（`0x10006470`） | 同上，带 `_wprintf` 诊断输出 |
| `OE_BuildUdpPacket`（`0x10004750`） | 手工构造 IPv4+UDP 报文（含 IP 头校验和） |
| `OE_DeleteFile64`（`0x10005550`） | 含 `Wow64DisableWow64FsRedirection` 处理 |
| `OE_SetRegValue`（`0x10005890`） | 唯一能写注册表的函数，含 WOW64 视图切换 |

### 15.4 实际被使用的导出（仅 ~30 个）

| 调用方 | 导入数 | 用途 |
|---|---|---|
| `Student.exe` | **3** | 锁 + 计算机名比较 |
| `Teacher.exe` | 8 | 锁 + 计算机名比较 |
| `StudentLogic.dll` | 11 | 锁 + 事件 + 文件 |
| `MainLogic.dll` | 16 | 锁 + 事件 + 文件 + 内存 + `OE_MemCpy`/`OE_MemSet` |
| `AudioPlayRender.exe` / `AudioRecordSender.exe` / `AudioRepeater.exe` | — | 引用 DLL 名 |

> **没有任何调用方使用关机/重启或原始报文构造** —— 这些是"备而不用"的能力。

### 15.5 覆盖度

| 指标 | 值 |
|---|---|
| 过程总数 | 874（本地 731 + 外部 143） |
| 反编译成功 | **731 / 731（100%）** |
| 导出映射 | **202 / 202** |
| 伪代码总字节 | 816,920 |
| 字符串 | 514 |

### 15.6 两个 thunk 型导出（"空函数体"不是缺陷）

| 导出 | 目标 | 性质 |
|---|---|---|
| `OE_FreeMem`（序号 83） | `0x10008bd5` `_free` | 5 字节 `JMP rel32` |
| `OE_Realloc`（序号 135） | `0x10008e2d` `_realloc` | 同上 |

Ghidra 对纯 thunk 返回空伪代码属正常行为，已用 `read_bytes` 解析 `E9 <rel32>` 确认目标。

### 15.7 导出别名（实现一份即可）

| 地址 | 别名 1 | 别名 2 |
|---|---|---|
| `0x10003810` | `OE_SafeLockGetUshortValue` | `OE_SafeLockIsBoolValueTrue` |
| `0x100037e0` | `OE_SafeLockSetBoolValue` | `OE_SafeLockSetUshortValue` |
| `0x10005500` | `OE_IsNeedDisable64RD` | `OE_IsWow64` |
| `0x10006ee0` | `~COeAppWrapper` | `~COeProcessWrapper` |

---

## §16 全部十三份二进制覆盖度总表（最终）

| 二进制 | 大小 | 本地函数 | 反编译成功 | 字符串 | 调用边 | 状态 |
|---|---|---|---|---|---|---|
| `MultiClient.exe` | 1.19 MB | 9,710 | 9,710（100%） | — | — | ✅ |
| `Student.exe` | 2.16 MB | 12,090 | 12,090（100%） | 6,757 | 14,105 | ✅ |
| `Teacher.exe` | 3.73 MB | 20,530 | 20,529（1 个超大函数体） | 11,752 | 27,624 | ✅ |
| `StudentLogic.dll` | 2.89 MB | 20,562 | 20,562（100%） | 3,456 | 36,340 | ✅ |
| `MainLogic.dll` | 1.68 MB | 14,313 | 14,313（100%） | 2,417 | 27,032 | ✅ |
| `EncryptImpLib.dll` | 0.75 MB | 4,803 | 4,803（100%） | 3,346 | 5,814 | ✅ |
| `MmcImplBase.dll` | 0.15 MB | 731 | 731（100%） | 514 | 347 | ✅ |
| **`MMPC.exe`** | **0.55 MB** | **4,434** | **4,434（100%）** | **1,119** | **9,340** | ✅ |
| **`LissHelper.exe`** | **0.19 MB** | **1,092** | **1,092（100%）** | **957** | **3,905** | ✅ |
| **`FT_ET99_API.dll`** | **0.05 MB** | **155** | **155（100%）** | **162** | — | ✅ |
| **`AntiHelper.dll`** | **0.04 MB** | **384** | **384（100%）** | **129** | — | ✅ |
| **`LISSNetInfoSniffer.exe`** | **0.49 MB** | **2,760** | **2,760（100%）** | **1,093** | — | ✅ |
| **`DeviceControl_x86.exe`** | **0.40 MB** | **2,858** | **2,858（100%）** | **817** | — | ✅ |
| **`DeviceControl_x64.exe`** | **0.51 MB** | **2,460** | **2,460（100%）** | **817** | — | ✅ |
| **合计** | **14.79 MB** | **96,882** | **96,881（99.999%）** | **33,336** | **124,507**（未含最后四行） | |

> `Teacher.exe!0x56cc60`（43 KB）的伪代码超时，已用 `objdump` 直接反汇编补齐关键调用序列
> （见 [`others/01`](others/01_ENCRYPTIMPLIB_REVERSE.md) §9.4）。

---

## §17 `MMPC.exe` —— 系统控制服务（UDP 9030 监听方）

> 详细报告：[`reports/mmpc/01_FULL_REVERSE.md`](mmpc/01_FULL_REVERSE.md)

### 17.1 定性

> **`MMPC.exe` 是整套系统的「本地系统控制服务」**：以 Windows Service（服务名 `MMPC`）身份
> 运行在 **Session 0 / SYSTEM**，监听 **UDP 9030**（`0.0.0.0` + `::` 通配），接受 **19 条单包 JSON 命令**，
> 核心职责是把程序**跨会话启动到用户桌面**。

### 17.2 服务三件套

| 环节 | 函数 | 内容 |
|---|---|---|
| 入口 | `FUN_0042cdd0`（331 B） | `StartServiceCtrlDispatcherA({ "MMPC", FUN_004268d0 })` |
| ServiceMain | `FUN_004268d0` | `RegisterServiceCtrlHandlerA("MMPC", FUN_00426300)` → `START_PENDING` → `RUNNING` → `FUN_00435230` |
| Handler | `FUN_00426300`（1,461 B） | `STOP(1)`/`SHUTDOWN(5)` → 向 `127.0.0.1:9030` 发 `{"type":"quit"}` |

服务安装不在 MMPC 内，由 `InstallServer.exe` 调 `sc.exe`：

```
sc create MMPC binpath= "<path>\MMPC.exe"  start= auto displayname= "MMPC"
```

### 17.3 19 条 9030 命令

| # | `type` | 作用 |
|---|---|---|
| 1 | `npd-auto` | 启动 `DeviceControl_x86/x64.exe` + 加入保护列表 |
| 2 | `quit-daemon` | 守护开关置 1 |
| 3 | `daemon` | 守护开关置 0 |
| 4 | `multi-config` | 读 `exePath` → **以登录用户身份启动任意程序** |
| 5 | `vdi` | VDI 模式判定 |
| 6 | `quit` | 退出 |
| 7 | `uninstall` | **删除 `MMC_*` 防火墙规则**（读 `add.map`） |
| 8 | `start-teacher` | 写 `TeaSide.ini Flag=1` → 启动 `Teacher.exe` |
| 9 | `killallproc` | 读 `cmd1`/`cmd3` → 写并执行 `kill1.bat`/`kill3.bat` |
| 10 | `set-teaAndStu-ip` | 写会话对象 `teaIp`/`stuIp`（供 `start-multiclient` 使用） |
| 11 | `start-multiclient` | 在 **winlogon 桌面**启动 `MultiClient.exe <teaIp> <stuIp>` |
| 12 | `regedit-broadcast` | 写 `HKLM\SOFTWARE\OCloud\Broadcasting` |
| 13 | `desktop-type` | 回填 `non-vdi` / `vdi` |
| 14 | `terminal-mac` | 回填 MAC |
| 15 | `idv-terminal-mac` | 回填 IDV MAC |
| 16 | `set-time` | **`SetLocalTime` 改系统时间** |
| 17 | `kill-deviceControl` | 移除保护 + 强杀 DeviceControl |
| 18 | `kill-student` | 移除保护 + 强杀 `Student.exe` |
| 19 | `start-lissNet` | 启动 `LISSNetInfoSniffer.exe "ip" "mac" "filepath"` |

### 17.4 跨会话启动链（最关键机制）

`FUN_0043afa0`（4,380 B）—— Session 0 → 用户桌面：

```
CreateToolhelp32Snapshot → 找 winlogon.exe 拿 sessionId
WTSQueryUserToken(sessionId)            ← 取该会话用户令牌
FUN_00438550("EXPLORER.EXE")            ← 或从 explorer.exe 取令牌
CreateEnvironmentBlock
OpenProcessToken(0x201eb) + LookupPrivilegeValueW(SeDebugPrivilege) + AdjustTokenPrivileges
DuplicateTokenEx(..., SecurityIdentification, TokenPrimary)
SetTokenInformation(hTok, TokenSessionId, &sessionId, 4)   ← ★ 关键一步
CreateProcessAsUserW(..., lpDesktop = L"winsta0\\default", ...)
```

三条变体：

| 函数 | `lpDesktop` | 额外处理 | 调用者 |
|---|---|---|---|
| `FUN_0043afa0` | `winsta0\default` | ✅ `SetTokenInformation` | `multi-config` / `start-teacher` |
| `FUN_0043b510` | `winsta0\winlogon` | ✅ `SetTokenInformation` | `start-multiclient` |
| `FUN_0043b3a0` | `winsta0\default` | ❌ | `start-lissNet` / `FUN_00437df0`（拉起 Student.exe） |

### 17.5 其他能力

| 能力 | 实现 |
|---|---|
| **进程反杀保护** | 动态加载 `AntiHelper.dll`，转发 `AddProcessPid` / `DelProcessPid` / `SetProtectDirectory` / `ResetProtectDirectory`。学生机模式启动时保护 MMPC 自身 + 安装目录 |
| **防火墙管理** | `CoCreateInstance(INetFwPolicy2)` → `get_Rules()` → `Item(name)` → `Remove(name)`；规则名前缀 **`MMC_`** |
| **UDP 协议** | `{"vender_id":"oseasy.mmc.udp","id":"stop-deamon-multiclient","stop":N}` |
| **命名管道** | `\\.\Global\com.morningcloud.tcloud.multimedia`，请求 `[u32 len][JSON]`，响应 ≤1 KB |
| **LISS SDK** | `LISSClientSDK.dll` 7 个导出（与 `LissHelper.exe` 同源代码） |
| **TLS 密钥导出** | 三处重复设置 `SSLKEYLOGFILE=C:\ProgramData\LISSClient\sslkey.log` |
| **广播类型** | `pmgb-full` / `pmgb-window` / `pmgb-rect` / `yygb` / `xsys` / `hpsj` / `closeall` |
| **角色开关** | 读 `TeaSide.ini [TeaSide] Flag`：`1`=Teacher Side（不启用反杀），其他=Student Side（启用反杀） |

### 17.6 本轮顺带解决的既有未知

| 原未知项 | 本轮结论 |
|---|---|
| **8045 端口的监听进程** | ✅ **`LissHelper.exe`**（185,856 B；唯一含 `0x1f6d` 常量 + 全部 6 条 8045 命令字符串 + PDB `...\Release\LissHelper.pdb`） |
| **9030 端口的监听进程** | ✅ **`MMPC.exe`** |
| **`TeaSide.ini [TeaSide] Flag` 的消费方** | ✅ **`MMPC.exe!FUN_00435230`** |
| **谁把 `Teacher.exe` / `Student.exe` 拉起到用户桌面** | ✅ **`MMPC.exe`** |
| **`MMC_` 防火墙规则前缀的来历** | ✅ **`MMPC.exe!FUN_00406230`**（`add.map` + `MMC_` 前缀） |

### 17.7 覆盖度

| 指标 | 值 |
|---|---|
| 过程总数 | 4,824（本地 **4,434** + 外部 390） |
| 反编译成功 | **4,434 / 4,434（100%）** |
| 伪代码总字节 | 2,711,885 |
| 字符串 | 1,119 |
| 业务字符串 xref | 112 个中 80 个有 xref |

### 17.8 MMPC 的残余未知

| # | 未知项 | 影响 |
|---|---|---|
| 1 | 6 条命令的 `type` 字面量精确 VA（`start-teacher`/`multi-config`/`uninstall`/`quit`/`vdi`/`killallproc`） | 低（语义已由处理函数确定） |
| 2 | 2 个 128-hex 常量（64 字节）的用途，无反编译 xref | 中 |
| 3 | `cmd1`/`cmd3` 的实际内容（由 RPC 调用方提供） | 中 |
| 4 | 多媒体 broker 进程身份（第三方 `com.morningcloud.tcloud`） | 中 |
| 5 | ~~`AntiHelper.dll` 内部实现~~ | ✅ 已解决（§20）；残留见 §20.6 |
| 6 | `keywords.json` 无引用（本版本未启用） | 低 |

### 17.9 下一步缺口（更新版）

| 优先级 | 组件 | 状态 |
|---|---|---|
| ~~P8~~ | ~~`LissHelper.exe`~~ | ✅ **已完成**（见 §18 与 [`others/03`](others/03_LISSHELPER_REVERSE.md)） |
| ~~P9~~ | ~~`FT_ET99_API.dll`~~ | ✅ **已完成**（见 [`others/04`](others/04_FT_ET99_API_REVERSE.md)）—— 19 导出 ABI / 14 条 HID 命令 / VID `0x096E` PID `0x0303` UsagePage `0x41` |
| ~~P10~~ | ~~`AntiHelper.dll`（反杀实现）~~ | ✅ **已完成**（见 §20 与 [`others/05`](others/05_ANTIHELPER_REVERSE.md)）—— 4 导出 / 双驱动（`ssdtTookit`+`mmcprotect`）/ 8 槽位 PID 表 |
| **P11** | 媒体子进程族（`ScreenSender.exe` / `AudioSender.exe` 等 20+ 个） | ⬜ 未逆向 |
| **P12** | `LISSClientSDK.dll` / `LockKeyboard.dll` | ⬜ 未逆向 |
| — | 服务端 API JSON schema | ⬜ 需抓包 |
| — | 多播媒体流编码/封装格式 | ⬜ 需抓包 |

> **至此，两个硬编码端口（9030 / 8045）的监听进程全部定位，且协议与实现全部还原（§17 / §18）。**
> 8 个二进制 + MMPC + LissHelper + FT_ET99_API + AntiHelper + LISSNetInfoSniffer + DeviceControl(x86+x64 合计一份) = **13 份二进制**，96,882 个本地函数中 96,881 个已反编译。

---

## §18 `LissHelper.exe` —— LISS SDK 代理（UDP 8045 监听方）

> 完整报告：[`others/03_LISSHELPER_REVERSE.md`](others/03_LISSHELPER_REVERSE.md)（18 章 / 983 行）
> 1,092 个本地函数 **100% 反编译**（0 失败），822 KB 伪代码 |

### 18.1 定位

**它不是服务，而是"用户态 SDK 代理"**：替 GUI 进程持有 `LISSClientSDK.dll` 实例，并通过 **UDP 8045** 暴露 6 条免鉴权命令。

| 项 | 值 |
|---|---|
| 大小 / SHA-256 | 185,856 B / `f8e50429…4cbb7df2` |
| 格式 | PE32 i386，subsystem=3（Console），ImageBase `0x400000`，入口 `0x4151d1`，0 导出 |
| 清单 | 唯一资源 = manifest，`requestedExecutionLevel level='asInvoker'` |
| PDB | `D:\dmt\master\10.9\Output\Release\LissHelper.pdb`（同 10.9 构建族） |
| 依赖面 | 9 个 DLL / 224 函数；**无 USER32、无 OLE32、无 IPHLPAPI、无 WININET** |

### 18.2 端点与协议

- **UDP**：`bind [::]:8045`（endpoint family 硬写 `0x17`=`AF_INET6`，地址区全 0）。
  证据：`0x409be6 push 0x1f6d` → IAT `0x42229c`（WS2_32 `#9` = `htons`）→ `bind`。
  **导入表中没有任何 `listen`/`accept`/`connect`** → 绝非 TCP 服务。
- 请求：`{"type":"……"}`（JsonCpp）；响应：**纯文本** `success` / `failed`（7/6 字节，`WSASendTo` 回源地址）。
- 单缓冲区 1024 B（对象 `+0x88`），只接受 **1–1022 字节**；`≥1023` 静默丢弃；载荷按 C 字符串处理。
- 单线程 io_context，串行处理；**无鉴权、无会话、无 `msg_id`**。

| # | `type` | 关键参数 | 行为 | 回复 |
|---|---|---|---|---|
| 1 | `support-use-device-control` | `process/device/network/networktraffic` | `IsSupportMMCStrategy(...)`，有 SDK 时需 `ret==0 && support!=0`；**无 SDK 时 fail-open 也回 success（CI 实测）** | success/failed（fail-open） |
| 2 | `send-broadcast-type` | `broadcasttype`,`start` | 映射为码 0–12 → `SendBroadcastTypeInternal(code)` | **无** |
| 3 | `can-broadcast` | — | `IsLoginUiGoingToShow(&show)`，`ret==1` 时忙轮询（≤10 轮） | success/failed |
| 4 | `check-liss-sdk` | — | 仅触发 SDK 加载/探测 | success/failed |
| 5 | `stop-device-control` | `stop*.` ×4 | `SendMMCStopStrategy(process,device,network,traffic)` | **恒 success** |
| 6 | `start-lissNet` | `ip`,`mac`,`filepath` | SDK 可用→`SendMMCMonitorKeywordFilePath`；否则杀+起 `LISSNetInfoSniffer.exe` | **无** |

**广播码表**：`pmgb-full`→0/6、`pmgb-window`→2/8、`pmgb-rect`→1/7、`yygb`→3/9、`xsys`→4/10、`hpsj`→5/11、`closeall`→12（`/`前为 `start=true`）。未匹配时**复用上一次的码**。

### 18.3 LISS SDK 接入

`HKLM\SOFTWARE\LISSClient\liss` → `InstallPath`（REG_SZ，`0x101` = `KEY_QUERY_VALUE|KEY_WOW64_64KEY`）
→ `+ "sdk\x86\"` → `SetCurrentDirectoryA` 切换 cwd → `LoadLibraryW("LISSClientSDK.dll")` → 取 7 个导出 → 立即 `InitIntance()`。

**DLL 实际路径公式（用于在真实机器上定位该 DLL）**：

```
<HKLM\SOFTWARE\LISSClient\liss\InstallPath>\sdk\x86\LISSClientSDK.dll
```

- 读的是 **64 位注册表视图**（`KEY_WOW64_64KEY`）→ **不在 `WOW6432Node` 下**
- 只认 `sdk\x86\`（`0x42c539` 恒 0，见完整报告 §7.3）
- `InstallPath` 超 255 宽字符会被 `cbData=0x200` 截断；`REG_EXPAND_SZ` 不会被展开
- 推导全过程与排查命令见完整报告 §7.5

- **`sdk\x64\` 是死代码**：选择标志 `0x42c539` 全二进制**只有 1 处读、0 处写** → 恒为 0。
- 取到 `LISS_SDK_FreeIntance` 但**从不调用**（依赖进程退出回收）。
- 同一份 `initLissHelper` 代码被静态链接进 **7 个二进制**：`LissHelper.exe`、`MMPC.exe`、`MultiClient.exe`、`StudentLogic.dll`、`MainLogic.dll`、`Teacher.exe`、`x86\DeviceControl_x86.exe`。
  区别只在"谁把它暴露成 RPC"：`LissHelper` 暴露 6 条到 UDP 8045；`MMPC` 只在服务侧实现 `start-lissNet`。

### 18.4 配置 / 日志 / 子进程

| 子系统 | 事实 |
|---|---|
| 配置 | 5 份 INI（boost property_tree）：`general.conf` → `%APPDATA%\Mmc\LissHelper.conf` → `user.conf` → `skin\core.conf` → `skin\res.config`；实际只用 **`LogLevel`** 与 **`FtpServerCachePath`** 两个键 |
| 日志 | `%APPDATA%\Mmc\LissHelper.log`，追加写，>2 MiB 先截断；行格式 `"%02d-%02d %02d:%02d:%02d %s\r\n"`；级别仅 `info` |
| 子进程 | `x86\LISSNetInfoSniffer.exe "<ip>" "<mac>" "<filepath>"`，`CreateProcessA` + `SW_HIDE`；启动前按名 `_wcsicmp` 杀旧实例 |
| 路径安全 | 唯一 `DeviceIoControl` 用途 = `FSCTL_GET_REPARSE_POINT` 检测 junction/symlink（不是驱动通信） |
| FTP 缓存 | `I:`→`C:` 倒序找 `DRIVE_FIXED`，建 `<盘>:\MmcFtp`（与 MMPC 同源代码） |

### 18.5 生命周期与安全

- **客户端**：`MultiClient.exe`（`can-broadcast`、`send-broadcast-type`，2 处 `push 0x1f6d`）；`StudentLogic.dll`（6 条全覆盖）。
- **防火墙**：安装目录 `add.map` 第 24 行即 `LissHelper.exe`，由 MMPC 生成 `MMC_LissHelper.exe` 放行规则。
- **被杀**：`Student.exe` 的 20 项 helper 终止表包含 `LissHelper.exe`（`FUN_004a0050` → `FUN_0049ff70` → `TerminateProcess`），在停止/退出流程（`FUN_00493280`）触发。
- **启动方未知**：本批样本中**没有任何二进制包含启动它的调用**（→ 主要残留未知 U1）。
- **安全影响**：UDP 8045 无鉴权，任何能发包的实体可 ①关闭设备/网络管控 ②打断广播 ③反复杀嗅探进程阻断监控 ④探测 LISS 部署；`start-lissNet` 的 `ip/mac/filepath` 原样进命令行（仅双引号包裹、无转义）。

### 18.6 残留未知（摘要）

| # | 未知 | 严重度 |
|---|---|---|
| U1 | 谁启动 `LissHelper.exe`（无任何二进制含启动调用） | 中（影响部署复刻） |
| U2 | `IPV6_V6ONLY` 实际取值（决定 8045 是否对局域网开放） | 中（安全定级） |
| U3 | `LISSClientSDK.dll` 的真实 ABI（7 导出） | 中（对接必需，样本未提供该 DLL） |
| U4 | `Teacher.exe` / `UnInstall.exe` 中宽字符 `LissHelper.exe` 的用途 | 低 |
| U5 | 广播码 0–12 在 SDK 侧的画面含义 | 低（文档性） |

---

## §19 `FT_ET99_API.dll` —— ET99 加密狗 SDK（HID 驱动层）

> 完整报告：[`reports/others/04_FT_ET99_API_REVERSE.md`](others/04_FT_ET99_API_REVERSE.md)（19 章，1,564 行）

**定位**：飞天诚信（Feitian）为 ePass/ET99 系列 USB 加密锁提供的**官方 SDK**，版本 `1.0.12.1112`，2012-11-12 编译。它是 §14 `EncryptImpLib.dll` 的唯一底层依赖，本身**不含任何业务逻辑**。

### 19.1 一句话链路

```
Student.exe / Teacher.exe
   └─ EncryptImpLib.dll        （授权 UI + 状态机，§14）
        └─ FT_ET99_API.dll     ← 本节（加密狗 SDK）
             └─ HID.DLL / SETUPAPI.dll
                  └─ usbhid.sys → 实体 ET99 狗（USB HID 设备）
```

### 19.2 硬性识别三元组（虚拟狗必须完全匹配）

| 项 | 值 | 证据 |
|---|---|---|
| **VID** | `0x096E` | `0x10002c72: cmp word ptr [esp+0x28], 0x96e` |
| **PID** | `0x0303` | `0x10002c7f: cmp word ptr [esp+0x2a], 0x303` |
| **UsagePage** | `0x41` | `0x10001e51: sub si, 0x41`（`HidP_GetCaps` 后校验） |
| **Feature Report 长度** | `65`（`0x41`） | `HidD_SetFeature`/`HidD_GetFeature` 的第 3 参恒为 `0x41` |
| **必须响应** | `HidD_GetProductString`（否则枚举跳过该设备） | `0x10002cce: test al,al / jz` |

### 19.3 规模与产物

| 项 | 值 |
|---|---|
| 大小 / SHA-256 | 55,264 B / `5a3f71a4…ae26e19b2` |
| 本地函数 | **155**（**100% 反编译，0 失败**） |
| 导出 | **19**（`__stdcall`，全部具名） |
| 导入 | **66**（`HID.DLL` 9 + `KERNEL32` 53 + `SETUPAPI` 4） |
| 命令码 | **14**（`0x3A`–`0x47`，全部实测） |
| 安全加固 | **全无**（`DllCharacteristics = 0x0000`，无 GS / CFG / SafeSEH） |
| 产物 | [`outputs/et99/`](../outputs/et99/)：`decompiled.jsonl` / `procs.json` / `strings.jsonl` |

### 19.4 与 §14 的接口（15 个函数）

`EncryptImpLib.dll` 静态导入 15 个（19 个导出中未用 `et_GenRandom` / `et_ResetSecurityState` / `et_TurnOnLED` / `et_TurnOffLED`）。

**授权流程（已完全闭合）**：

```
1. et_FindToken(devIdHex="09189434", &count)     ← 只探测，不保留句柄
2. et_OpenToken(&h, "09189434", 1)               ← 真正 CreateFileA
3. et_Verify(h, 0, "0123456789ABCDEF")           ← 用户 PIN
4. 6× et_Read(h, addr, 48, buf)  → 216 字节授权数据
5. et_HMAC_MD5(h, keySlot=1, ...)                ← 校验授权数据
6. et_GetSN(h, sn8) → 16 个 hex 字符             ← 机器码
7. et_CloseToken(h)
```

> **⚠️ 勘误（本节新增，修正 §14 与 `others/01`）**：
> 早期版本把 `09189434` 称作"硬编码 PIN"。**实为设备 ID**（8 hex → 4 字节 `09 18 94 34`）；
> 真正的**用户 PIN 是 `0123456789ABCDEF`**（16 hex → 8 字节，`pinType=0`）。
> 依据：`FT_ET99_API.dll` 的导出 ABI —— `et_FindToken`/`et_OpenToken` 收 **8** 个 hex 字符（设备 ID），
> `et_Verify` 收 **16** 个 hex 字符（PIN）。字符串长度与参数位置精确吻合。
>
> **安全含义**：出厂默认 PIN 从未被修改 ⇒ 任何拿到软件的人都能打开狗、读授权数据、甚至用 `et_SetKey` 覆写密钥槽。

### 19.5 无狗时的行为

`EncryptImpLib!FUN_100220D0` 在 `IsPresent()` 返回 false 时走降级分支：

```c
FUN_100265c0(&err, 0x37, 0x3C);   // 0x37=55, 0x3C=60
info.valid = 0;                    // 标记未授权
```

⇒ **没插狗不是"完全不能用"，而是"受限/试用模式"**（55/60 很可能是警告/到期天数）。

### 19.6 关键安全属性

| 项 | 结论 |
|---|---|
| **密钥在哪** | **在狗硬件里**，不在 DLL。`et_SetKey` 写入，`et_HMAC_MD5` 只传槽号 |
| **能从 DLL 提取产品密钥吗** | **不能**（119 条非业务字符串全部核对，无密钥常量） |
| **HMAC 算法** | 标准 RFC 2104 HMAC-MD5；MD5 是 RFC 1321 教科书实现（常量逐项核对） |
| **互斥量** | **句柄恒为 NULL**（无 `CreateMutex` 导入，槽位 `+0x118` 只 memset 为 0）⇒ 加锁/解锁都是空操作 ⇒ **SDK 非线程安全** |
| **栈溢出风险** | `strcpy(slot->path[0x100], DevicePath[≤0x1000])` —— 恶意设备可构造超长路径 |
| **`et_CloseToken` 失败语义** | 句柄无效时**返回 0（成功）**，是唯一"失败也返回成功"的导出 |

### 19.7 残留未知（摘要）

| # | 未知 | 严重度 |
|---|---|---|
| E1 | `CMD 0x3F`（`et_ChangeUserPIN` 第二步）的确切语义 | 中（复刻需固件文档） |
| E2 | `CMD 0x44`（`SetupToken`）第 3 字节 `0x80`/`0x00` 的含义 | 低 |
| E3 | `0xF2` 响应 `resp[5]` 是否真是"PIN 剩余次数"（上层按 `& 0xf` 用） | 低 |
| E4 | `et_OpenToken(...,1)` 与 `EnumDevices` 从 `slot[0]` 填充之间的 off-by-one | 中（静态无法解释） |
| E5 | 狗内 64 KB 存储的实际分区（哪段存授权数据/密钥/计数器） | 中（需动态 dump） |
| E6 | 代码签名字节级验证（本环境验证器在 12 个已签名文件上均失败） | 低 |

---

## §20 `AntiHelper.dll` —— 内核驱动安装器（MMPC 的"反杀"实为驱动侧）

> 完整报告：[`others/05_ANTIHELPER_REVERSE.md`](others/05_ANTIHELPER_REVERSE.md)（20 章 / 1,406 行）
> 44,032 B，384 个本地函数 **100% 反编译**（0 失败），129 条字符串，**4 个导出**

### 20.1 定性修正：它不是"反杀实现"，而是"装驱动的"

MMPC 报告 §6 曾把 `AntiHelper.dll` 描述为"反杀内核"。本轮逆向证明这个描述**不准确**：

| 旧认识 | 实际情况 |
|---|---|
| `AntiHelper.dll` 自己实现反杀 | ❌ 它**没有任何反杀代码**。4 个导出合计约 880 B，全是 IOCTL/消息转发 |
| 反杀逻辑在用户态 | ❌ 反杀在**两个内核驱动**里：`mtpcpt.sys`（进程保护）、`mtdrpt.sys`（目录保护） |
| 需要显式调用才生效 | ❌ **`LoadLibrary` 即装驱动** —— `DllMain(DLL_PROCESS_ATTACH)` 直接建服务 + 启动 |

### 20.2 四个导出（全部 `__cdecl`、全部返回 `void`）

| 序 | 导出 | 大小 | 通道 | 语义 |
|---|---|---|---|---|
| 1 | `AddProcessPid(DWORD pid)` | 89 B | `\\.\mtpcpt_link` + IOCTL **`0x22A400`** | 加入受保护 PID 表 |
| 2 | `DelProcessPid(DWORD pid)` | 89 B | `\\.\mtpcpt_link` + IOCTL **`0x22A404`** | 移出受保护 PID 表 |
| 3 | `ResetProtectDirectory(void)` | 80 B | `\MmcProtectPort` + 0 字节消息 | 清空受保护目录 |
| 4 | `SetProtectDirectory(const wchar_t*)` | 400 B | `\MmcProtectPort` + 裸宽字符串 | 设置受保护目录（NT 设备路径） |

> ⚠️ **调用约定是 `__cdecl`（裸 `ret`），不是 `__stdcall`** ——
> 与同产品 `FT_ET99_API.dll` 的 19 个 `__stdcall` 导出**不同**，复刻时勿混淆。

### 20.3 `DllMain` 就是安装器

```
dllmain_dispatch(0x10007F4F)
 └─ FUN_100066D0(0x100066D0)  ★ 用户 DllMain，恒 return 1
     ├─ reason==1 (ATTACH) → FUN_10004280()
     │    ├─ CreateServiceW("ssdtTookit",  <宿主目录>\x86|x64\mtpcpt.sys)  [SERVICE_KERNEL_DRIVER, DEMAND_START]
     │    ├─ StartServiceW ("ssdtTookit")
     │    ├─ CreateServiceW("mmcprotect",  <宿主目录>\x86|x64\mtdrpt.sys)
     │    │     group="FSFilter Activity Monitor", depend="FltMgr", error=IGNORE
     │    ├─ RegCreateKeyExW HKLM\SYSTEM\CurrentControlSet\Services\mmcprotect\Instances
     │    │     DefaultInstance = "mmcprotect Instance"
     │    ├─ RegCreateKeyExW ...\Instances\mmcprotect Instance
     │    │     Altitude = REG_SZ "370160";  Flags = REG_DWORD 0
     │    └─ StartServiceW ("mmcprotect")
     └─ reason==0 (DETACH) → FUN_10004440()  → ControlService(STOP) ×2（无 DeleteService）
```

**关键缺陷**：`FUN_100066D0` 恒 `return 1` ⇒ `dllmain_dispatch` 的失败回滚分支**永远不可达**
⇒ **即使驱动完全没装上，`LoadLibrary` 也返回成功，上层毫无感知**。

**驱动路径基目录 = 宿主 EXE 目录**（`GetModuleFileNameW(NULL, ...)` 后 `wcsrchr` 截断），
**不是 DLL 所在目录**。

### 20.4 驱动侧交叉验证（本轮同时核对了两个 `.sys`）

| 项 | `mtpcpt.sys`（服务名 `ssdtTookit`） | `mtdrpt.sys`（服务名 `mmcprotect`） |
|---|---|---|
| 大小 / SHA-256(x86) | 28,184 B / `d1306d01…f3d8b4` | 28,696 B / `d5d9ebf8…8978c2` |
| PDB | `E:\yzj\master\10.9\Source\Teacher\Release\mtpcpt.pdb` | 同左 `mtdrpt.pdb` |
| 用户态入口 | `\\.\mtpcpt_link`（`\Device\mtpcpt` 的符号链接 `\??\mtpcpt_link`） | `\MmcProtectPort`（`FltCreateCommunicationPort`） |
| 机制 | **`ObRegisterCallbacks` / `ObUnRegisterCallbacks`** —— 摘 `PROCESS_TERMINATE` | minifilter，含 connect/disconnect/message + post-operation 回调 |
| 内部名 | 日志 `[SSDTTookit] DriverEntry`（**名不副实**） | 日志 `MMCProtect!DriverEntry` |
| 数据结构 | **全局定长 8 项 PID 表 @ `0x40304C`** | 保护路径（形态未定，见 E3） |

> **"SSDT Tookit" 是误导性遗留命名** —— 驱动导入表里只有 `ObRegisterCallbacks`，
> 没有任何 SSDT patch。逆向时**不能信字符串**。

**`mtpcpt.sys` IOCTL 分发的 10 条已确认事实**（`0x4015A0`，逐指令）：
设备名/符号链接、只接受 2 个 IOCTL、输入长度必须严格 == 4、`*(DWORD*)SystemBuffer`、
**PID 表定长 8**、ADD 幂等、**表满静默丢弃仍返回 SUCCESS**、DEL 按值线性查找清 0、
其它 IOCTL → `STATUS_INVALID_PARAMETER (0xC000000D)`、`IoStatus.Information` 恒 0。

> **表满静默丢弃**是最重要的驱动侧发现：`add.map` 列了 24 个可执行文件，
> 若真逐个 `AddProcessPid`，**只有前 8 个能进去，后 16 个静默丢失**。

### 20.5 安全姿态

| 项 | 结论 |
|---|---|
| ASLR / DEP / GS | ✅ 全开（`DllCharacteristics=0x0140`，`__security_cookie` @ `0x1000B020`，7/15 产品函数有检查） |
| CFG / SafeSEH | ❌ 无 CFG；无 `.sxdata`（但有 SEH4，功能上替代） |
| **Authenticode** | ❌ **未签名**（`DataDir[4] = 0/0`）；CheckSum = 0 |
| 版本信息 | ❌ **无 `RT_VERSION`**（只有 `RT_MANIFEST`，`asInvoker`） |
| 网络 / 加密 / 读注册表 | ❌ 全无（只写不读） |
| **最大风险** | 任何能写 MMPC 安装目录的进程，替换 `x86\mtpcpt.sys` 即可让 **SYSTEM 服务加载任意内核驱动** —— 路径无签名/哈希校验 |

### 20.6 残留未知（摘要）

| # | 未知 | 严重度 |
|---|---|---|
| E1 | 两个 `.sys` 的**完整内部逻辑**（本轮只做交叉验证，未全量反编译） | 高 |
| E2 | `mtdrpt.sys` 的受保护操作集合（只挡删除？还是也挡写/改名？） | 中 |
| E3 | `Path:%ws,%d` 的 `%d` 是什么（DLL 只发 `2*wcslen` 字节，驱动期望多 4 字节整数） | 中 |
| E4 | `add.map` / `protect.map` 的真实读者与语义（本 DLL 零引用，应在 MMPC.exe） | 中 |
| E5 | UNC 路径（`\\server\share`）经 `QueryDosDeviceW` 失败后的实际驱动行为 | 低 |
| E6 | `0x100081F8`（28 B）Ghidra 未枚举的 CRT 辅助函数 | 低 |
| E7 | 两个 `.sys` 的签名状态（未解析 `WIN_CERTIFICATE`） | 中 |
| E8 | MMPC 为何只用 8 槽中的 1–2 个（若 `add.map` 生效则必然溢出） | 中 |

### 20.7 下一步

**`mtpcpt.sys` / `mtdrpt.sys` 才是真正的"反杀"实现体**（各约 28 KB）。
本报告已给出两者的设备名、IOCTL、端口、关键常量与 PDB 路径，可直接作为全量逆向的起点。
`projects/mtpcpt-analysis.*` 与 `projects/mtdrpt-analysis.*` 已存在（早前导入）。

---

## §21 `LISSNetInfoSniffer.exe` —— HTTPS 内容审计器（真正在跑的监控执行体）

> 完整报告：[`others/06_LISSNETINFOSNIFFER_REVERSE.md`](others/06_LISSNETINFOSNIFFER_REVERSE.md)（22 章 / 1,455 行）
> 2,760 个本地函数 **100% 反编译**（0 失败），2.45 MB 伪代码 |

### 21.1 定性修正（推翻两处旧认知）

| 旧认知 | 实际 | 影响 |
|---|---|---|
| 「`LissHelper.exe` 的 `start-lissNet` 只是起个子进程、关键词匹配交给 LISS SDK」 | **sniffer 自己就是完整审计引擎**：Npcap 抓包 + 自研 TLS 解密 + SQLite 关键词匹配 + 上报 | 严重低估 |
| 「没装 `LISSClientSDK.dll` → 网络关键词监控失效」 | **完全不依赖该 DLL**，所以**照常工作** | 定性错误 |

> **这解释了用户在真实机器上观察到的现象**：全盘搜不到 `LISSClientSDK.dll`、注册表也没有，但网络搜索关键词监控依然生效。

### 21.2 身份

| 项 | 值 |
|---|---|
| 大小 / SHA-256 | **513,024 B** / `d1b272c4…cc0d1908` |
| 格式 | PE32 i386，subsystem **2 (GUI)**，ImageBase `0x400000`，入口 `0x44E257` |
| 时间戳 | `1671538631` = **2022-12-20 12:17:11 UTC** |
| **PDB / 构建族** | **`E:\DMS\tags\DMS5.2.8_standard_1\…\LISSNetInfoSniffer.pdb`** —— **`DMS 5.2.8`，与 os-easy 主体（`D:\dmt\master\10.9`）不同源码树** |
| 第三方 | **Boost 1.71 + spdlog 1.9.2 + OpenSSL 1.1 (`libcrypto-1_1`) + Npcap (`wpcap`) + SQLite3 + nghttp2 + zlib + libcurl** |
| 导入 | **387 函数 / 29 DLL** |
| 导出 | **98 个**（全是 boost 序列化模板副作用，但**泄漏了完整 IPC 消息类型清单**） |
| 签名 | ❌ 无（`Security Directory = 0/0`），manifest `asInvoker` |

### 21.3 完整数据流

```
start-lissNet(ip, mac, "keywords.json")
   └─> CreateProcessA("x86\LISSNetInfoSniffer.exe \"ip\" \"mac\" \"filepath\"")  [SW_HIDE]
         │
         ├─ CreateMutexW("Global\10439F3D-42D8-1eb1-0DE4-F3D9A3D4EB2D")   全机器单实例
         ├─ FirstReadFile  → 构造 sslkey.log 路径 + **设置 SSLKEYLOGFILE 环境变量**
         ├─ GetAdapterByMac → 用 mac 参数选网卡
         ├─ PcapReader::OpenAdapter → pcap_open(snaplen=0xFFFF, flags=1 PROMISCUOUS, to=1000)
         ├─ TlsStreamDecryption ctor → ConnectToDb(LISSMonDb.dll) + _beginthreadex
         └─ StartMMCThread → boost text_iarchive IPC 回调
                │
                ▼  pcap_next_ex 逐帧
         HandleApplicationData
                ├─ TLS1.2/1.3 解密（主路径：EVP_PKEY_derive → HMAC/HKDF → 6 种 AEAD）
                │                 （兜底：SSLKeyFileReader 读 sslkey.log）
                ├─ HTTP/1.1 直解｜HTTP/2 用 nghttp2 HPACK｜zlib inflate
                └─ 抽出 url / title / queryContent / userAgent
                       │
                       ▼  DbHelper
                 SQL: select * from net_keyword
                      where REPLACE(LOWER(?), LOWER(keyword), '') != LOWER(?)
                       │ 命中
                       ▼  SendNetKeywordInfoToMMC
                 FindWindowA(NULL, "UIStudentMainWnd") → hWnd
                 SendMessageW(hWnd, WM_COPYDATA, 0x64, &{dwData=1000, cbData, lpData=JSON})
```

### 21.4 关键机制

| 机制 | 细节 |
|---|---|
| **TLS 解密** | **自实现 ECDHE 派生 + HKDF**，支持 AES-128/256-GCM、**AES-128-CCM**、AES-128/256-CBC、ChaCha20-Poly1305；TLS 1.2 与 1.3 双版本 |
| **密钥兜底** | 读 `%SystemDrive%:\ProgramData\LISSClient\sslkey.log`（NSS Key Log 格式） |
| **主动设环境变量** | `FirstReadFile` 自己设置 `SSLKEYLOGFILE`，让后续 OpenSSL 系进程泄露主密钥 |
| **抓包** | `pcap_open(snaplen=65535, flags=1, timeout=1000)`；**混杂模式**、**无 BPF 过滤** |
| **选网卡** | 按 **MAC 地址**匹配（`GetAdaptersInfo`），这就是 `start-lissNet` 的 `mac` 参数用途 |
| **搜索引擎** | 百度 `/s` `/baidu`、必应 `cn.bing.com/search`、360 `so.com/s`、搜狗 `sogou.com/web` |
| **关键词匹配** | SQL `REPLACE` 删除法 → 大小写不敏感子串包含，一条 SQL 完成 |
| **关键词来源** | `keywords.json`（`{"keys":[{"key":...}],"windowName":...}`）+ 服务端下发写入 SQLite |
| **落库文件** | **`LISSMonDb.dll` 实为 SQLite 数据库**（扩展名伪装），位于 **exe 同目录**（非 ProgramData）；`sqlite3_open_v2` 带 `CREATE`，程序**从不建表/写入** |
| **数据目录** | 两个：`%SystemDrive%:\ProgramData\LISSClient\`（日志/`sslkey.log`/`DbHelper.txt`）+ **exe 同目录 `LISSMonDb.dll`**；虚拟机模式后者加 `virtual\<N>\` |
| **关键词匹配门控** | **默认关闭**：`+0x10a` 初始 0，需 IPC `UpdateNetworkSensitiveMonitorStatus(bEnable)` 打开；另一门控是「数据库已连接」 |
| **上报** | `WM_COPYDATA` 窗口消息发给**本机** `UIStudentMainWnd`，**不发外网** |
| **虚拟机静默** | `DAT_00478ca4 != 0` 时三个 IPC 回调直接 return（`current client is virtual`） |

### 21.5 上报载荷（最直接的隐私证据）

```json
{"completeUrl":"...", "url":"...", "title":"...",
 "queryContent":"...", "userAgent":"...", "keywords":["..."]}
```

⇒ 教师端可见：**谁、何时、在哪个搜索引擎、搜了什么词、访问了什么网页**。

### 21.6 能阻断吗？—— **不能**

| 能力 | 判定 |
|---|---|
| 阻断 / 丢包 / 重置 | ❌ 无 `Fwpuclnt`/`FWPM`/`WFP`/`WinDivert`；`pcap_open` 只读 |
| 防火墙写入 | ❌ 无 `OLE32`/`INetFwPolicy2` |
| 进程注入 / 键盘钩子 / 截屏 | ❌ 均无对应 API |
| **作用** | **纯观测 + 告警** |

### 21.7 LISS 是 9 组件套件（本文件泄漏全部队列名）

```
LISSClientQueue           LISSOverlayQueue         LISSPolicyCoreQueue
LISSClientSDKQueue        LISSPcInfoServiceQueue   LISSProcessMonQueue
LISSNetInfoSnifferQueue   LISSNetProbeServiceQueue LISSSafetyEducationQueue
```

`LISSClientSDK.dll` 只是其中**第 2 个**。os-easy 只投放了 1 个（本文件）+ 1 个 0 字节空壳。
⇒ **「少了 `LISSClientSDK.dll` 不影响管控」是架构必然而非异常。**

### 21.8 与 `LISSClientSDK.dll` 的关系：**完全独立**

1. 不导入它（29 个 DLL 已全列，无此项）
2. 不 `LoadLibrary` 它（无该导入）
3. 抓包/解密/匹配/上报能力**全部内建**

### 21.9 最大残留未知

| # | 未知 | 为何静态不可解 |
|---|---|---|
| **U1** | **`net_keyword` 表里有哪些词** | 词表由服务端运行时下发写入 SQLite，**不在二进制里** |
| U2 | 搜索词抽取规则（`wd=`/`q=`） | 需逐行读 `0x43f180` 的 URL 参数处理 |
| U3 | `main` 中 `strtol` 解析的整数参数来源 | 与 `LissHelper` 传的 3 个字符串参数不对应 |
| U5 | TLS 1.3 密钥调度是否完整（HRR / PSK） | 需细读 TLS1.3 分支 |
| U6 | `ADVAPI32` 7 个导入是否含注册表写入 | 需逐槽位反查 |

---

## §22 `DeviceControl_x86.exe` / `DeviceControl_x64.exe` —— 终端管控执行器（进程/网络/外设三通道）

> 详细报告：[`reports/devicecontrol/01_FULL_REVERSE.md`](devicecontrol/01_FULL_REVERSE.md)（x86+x64 合并，双架构 100% 反编译）

### 22.1 定性

> **DeviceControl 是管控策略的「落地执行层」**：策略经 **UDP `127.0.0.1:8454`** 进来（推送方 = **`StudentLogic.dll!FUN_10076160`**，REA 取证）；
> 本地动作向两个内核驱动（`\\.\ProcFireWall`、`\\.\FbdAssets`）和一个限速 DLL（`NetLimitInterface.dll`）出去；
> 需要 LISS 同意的能力（`check-liss-sdk`/`support-use-device-control`/`stop-device-control`/`start-lissNet`）经 **UDP `127.0.0.1:8045`** 交给 `LissHelper.exe`。
> 它自己不发现违规、不联网（仅回环）、不持久化。

### 22.2 三条执行通道（全部静态证据）

| 通道 | 机制 | 关键证据 |
|---|---|---|
| **进程** | `ProcFireWall` 驱动推 PID → `ZwSuspendProcess` 冻结 → 12 项路径白名单判定 → `ZwResumeProcess` 放行 / `TerminateProcess(h,0)` 终止 | IOCTL `0x222000`（注册事件，x86 8B/x64 16B）/`0x222004`（拉 30×DWORD PID）/`0x222008`（停止）；ntdll `Zw*` 经 `LoadLibraryW+GetProcAddress` |
| **网络限速** | 静态导入 `NetLimitInterface.dll`，`CNetLimitInstance::SetWhiteRule(NET_LIMIT_INFO*)` | 结构 0x3350 B：mode(2=黑名单/3=清空)+IP 数组(+0x1c)+256B 城市槽(+0x150) |
| **外设/USB** | `\\.\FbdAssets` 读 `0x85990010`/写 `0x8599000c` 4 字节标志（bit1/bit5 两独立开关）；另有用户态 `easyusbctrl.dll`（EasyUsb_Start/StopWorking，DUOC 通道） | LISS 缺席时两个开关主动归零 |

### 22.3 重要修正

1. **`LISSClientSDK.dll`、`initLissHelper`、`LISS_SDK_*` 等 13 个字符串在两个二进制中零引用**（字节级指针搜索+Ghidra xref 双验证）——套件与 SDK 的真实接口是 **UDP 回环 8045（→ `LissHelper`）/ 8454（收策略）**，不是 LoadLibrary 直调；
2. **进程发现不在用户态**：导入表无 `CreateToolhelp32Snapshot`/`EnumProcesses`，新进程由驱动推送；
3. **`0x900a8` 是 boost::filesystem 的 reparse-point 探测**（FSCTL_GET_REPARSE_POINT），不是本组件功能 IOCTL；
4. **白名单永不终止集**：`\windows\`、`\oseasy\`、`\os-easy\`、`\hpi\`、`\tfclass\`、`\windows defender\`、`\VNCRemoteDesktop\`、`dismhost.exe`、`setuphost.exe`、`localbridge.exe`、`hxtsr.exe`；
5. **双架构同一源码树同时刻编译**（PDB 路径逐字符相同，链接相差 19 秒），运行期按自身位数互拉对位版本。

### 22.4 覆盖度

| 样本 | 本地函数 | 反编译 | 字符串 |
|---|---|---|---|
| x86 | 2,858 | 2,858（100%，0 失败） | 817 |
| x64 | 2,460 | 2,460（100%，0 失败） | 817 |
