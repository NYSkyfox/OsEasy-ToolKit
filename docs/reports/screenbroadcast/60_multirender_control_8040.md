# 8040 / 8041：MultiRender 的 UDP 消息控制通道（`UdpMessageControllerPort`）

> 目标：回答“8040 端口是干什么的”，并给出可复核的静态 + 抓包证据。
> 方法：REA 6.8.0 + Ghidra 12.1.3 静态反编译（evidence_id 见文末）+ 真机抓包解帧（`/analyze/抓包1(教师机192.168.1.200)等2个文件/`，705 s / 149,773 包）。
> 前置报告：[`00_OVERVIEW.md`](00_OVERVIEW.md)、[`20_screen_subprocesses.md`](20_screen_subprocesses.md)、[`30_student_receive.md`](30_student_receive.md)、[`40_teacher_originate.md`](40_teacher_originate.md)、[`behaviorcontrol/02_PCAP_ANALYSIS.md`](../behaviorcontrol/02_PCAP_ANALYSIS.md)。

---

## §0 结论速览

| # | 结论 | 依据 |
|---|---|---|
| 1 | **8040 = 教师端配置键 `UdpMessageControllerPort` 的出厂值**，即“UDP 消息控制端口”基址；不是广播端口，也不是 9030 的别名 | `samples/os-easy/skin/core.conf:76` `/UdpMessageControllerPort/8040/`；旧报告写的 `BROADCAST_PORT_A(0x1f68)` 是错的（§6 已订正） |
| 2 | 教师端把该值读入配置对象 `+0xC8`，并原样下发给学生：`cmd 0x2d`(45) 大配置 JSON 里是 **`"controller_port":8040`**，**不含 `controller_host`** | REA `MainLogic!FUN_1005e5e0`、`FUN_100773f0`；抓包 frame **957**，t=**30.8558637 s**，`192.168.1.200:9003 → 192.168.1.57` |
| 3 | 两端都以 `MultiRender.exe` + JSON 启动渲染进程，JSON 键表含 **`controler_port` / `controler_host`**（与 `teacher_ip/remote/port/local/decoderName/des/appType/verityPort/fullscreen` 并列） | 教师 `MainLogic!FUN_10072940`；学生 `StudentLogic!FUN_1008b4d0`（**1213 B，与教师端同尺寸同键表**，命令行前缀 `"MultiRender.exe "` @`0x1023e1ec`） |
| 4 | **8040 是 MultiRender 实例的 UDP 控制端点**：`controler_port` → 对象 `+0x904`（`+0x8ec` 另存一份），`controler_host` → `+0x908`；MultiRender 用裸 WS2_32 UDP 收发（`bind`/`recvfrom`/`sendto` 序号导入） | `MultiRender!FUN_0041b780`、`FUN_00416d70`；`inspect_pe_imports`（无 `connect/listen/accept`） |
| 5 | 该通道的报文是 **ASCII `coming in`（9 字节）**，由心跳线程**每 1000 ms 发一次** | `MultiRender` 字符串 `0x473788`（仅此一处，MainLogic 无）；线程 `FUN_0042e4a0` |
| 6 | **8041 = 8040 + 1**：教师“向全体发起远程遥控/学生演示”把 `UdpMessageControllerPort+1` 塞进 xsys 预指令串 | `MainLogic!FUN_100756d0`、`FUN_1006e9b0`（`*(int*)(obj+0xC8)+1`） |
| 7 | 本次 705 s 课堂抓包中 **8040/8041 共 0 个报文**（已过滤 + 1.4 GB 未过滤全量扫描）→ 该链路“配置在、未触发”，无法用这份抓包做线上字节对照 | tshark 过滤计数；后台全量扫描 |
| 8 | 教师端由谁 `bind` 8040：静态证据指向**教师机自己的 MultiRender 实例**（`coming in` 只在 MultiRender 中出现，且教师配置的 `controller_port=8040`），但尚未在运行期坐实 | 推断（见 §7） |

---

## §1 配置出处与语义

`samples/os-easy/skin/core.conf` 是**扁平 `/Key/Value/` 行格式**（没有 INI 节名），第 76 行即：

```text
/UdpMessageControllerPort/8040/
```

同一文件相邻行还有 `/StudentDemoPort/9201/`、`/StudentDemoVerityPort/9202/`、`/TalkbackServerPort/9001/`、`/SharedDeskTopAppBindPort/9101/`、`/VdiChannelServerPort/8002/`、`/TransferType/multicast/`、`/WaitSeconds/80/`（`/ConnectPort/9003/`、`/MultiCastPort/`、`/ScreenUdpVerityPort/` 在教师端 `general.conf`/同族配置中使用，本文件片段里未全出现）。

- 键名即语义：**UDP Message Controller Port** —— “UDP 消息控制端口”。
- 与 `ScreenUdpVerityPort`（屏幕 UDP 校验端口）、`MultiCastPort`（组播端口）是**三个不同东西**：前者走屏幕数据校验，后者走组播媒体，8040 走控制/注册消息。
- 教师端 `MainLogic!FUN_1005e5e0` 读入后存放位置（u32）：

| 配置键 | 对象偏移 |
|---|---|
| `UdpMessageControllerPort` | **`+0xC8`** |
| `ConnectPort` | `+0x58` |
| `MultiCastPort` | `+0xCC` |
| `ScreenUdpVerityPort` | `+0xCE` |
| `StudentDemoPort` / `StudentDemoVerityPort` | `+0xE0` / `+0xE4` |

`MainLogic!FUN_100773f0` 把配置序列化下发给学生时，JSON 字段名为 **`controller_port`**（不是 `controler_port`；`controler_*` 那个拼写只出现在 MultiRender 的启动参数里，见 §2）。

## §2 下发实测：cmd 0x2d 配置帧

抓包 `已过滤.pcapng` **第 957 帧**，`frame.time_relative = 30.8558637 s`，`192.168.1.200:9003 → 192.168.1.57`，`cmd = 0x2d`(45)，payload 内嵌完整 JSON（逐字节解码）：

```json
{"assist_ip":"192.168.1.200","controller_port":8040,"fileTransferPort":8555,
 "general_education":0,"home_work_server_ip":"0.0.0.0","ioControlLevel":0,
 "local_time":"/2026/9/22/2/16/54/24/849/","lockedAfterNetBroken":0,
 "screenUdpVerityPort":7788,"transferType":"multicast","waitseconds":80}
```

要点：

- **只有 `controller_port`，没有 `controller_host`** → host 由各端自行补齐（学生端取 `assist_ip` 或本机地址；教师端取本机地址）。
- 同一抓包里还可见 `cmd 0x1c`(28)（`autosign/ip`…）、`cmd 0x0b`（花名册）、`cmd 0x59`（缩略图请求，f1=64）、`cmd 0x69`、`cmd 0x2b`（缩略图应答 JPEG，回显 f1，64×64 `ffd8…`）——说明这条配置帧是会话建立时的标准配置下发，而不是某功能触发。
- 该帧汇总行已收录于 [`behaviorcontrol/02_PCAP_ANALYSIS.md`](../behaviorcontrol/02_PCAP_ANALYSIS.md) §3。

## §3 两端如何把 8040 交给 MultiRender

### 3.1 教师端 `MainLogic!FUN_10072940`

- 先拼 `"MultiRender.exe "`（字面量 `0x10154360`），随后用 JSON 对象逐键写入（`FUN_1012d050` 建键 + 对应 setter）：

| 键 | 来源 | 说明 |
|---|---|---|
| `teacher_ip` | 栈参 | 教师 IP |
| `remote` / `port` | 栈参 | 对端地址 / 数据端口 |
| `local` | 栈参 | 本地绑定串 |
| `decoderName` | 栈参 | 如 `"h264"` |
| `des` / `appType` | 栈参 | 目标/应用类型 |
| `verityPort` | `in_stack_0000006c`(short) | UDP 校验端口 |
| **`controler_port`** | `in_stack_000000b8`(short) | **8040** |
| **`controler_host`** | `stack+0xbc`(string) | 控制主机 |
| `fullscreen` | `in_stack_0000001c != 0` | 全屏标志 |

- 序列化后去掉字符串里的 `\t`，经 `FUN_1001f340` 拼成完整命令行，`FUN_1008bff0()` 拉起进程；函数首行有幂等位 `if (*(char*)(this+8) == '\0')`。
- 调用者：`FUN_1005b850`（多播/单播“音视频直播”启动路径：`udpSingle`/`multicast` 判定、`MultiCastPort(+0xCC)`、`ScreenUdpVerityPort(+0xCE)`、组播地址 `229.1.*`）与 `FUN_1005c1e0`（广播类型分派器）。也就是说：**教师端在发起音视频/屏幕类广播并需要本地显示时，自己也会启动一个 MultiRender**。

### 3.2 学生端 `StudentLogic!FUN_1008b4d0`

- 与教师端 `FUN_10072940` **同为 1213 B、同一套 JSON 键表与键顺序**：`"MultiRender.exe "`（`0x1023e1ec`）、`teacher_ip`（`0x1023e200`）、`0x1023e20c`、`0x1023e214`、`0x1023e21c`、`0x1023e224`、`0x1023e230`、`0x1023e234`、`0x1023e23c`、`0x1023e248`、`0x1023e258`、`fullscreen`（`0x1023e268`），末尾 `FUN_100426c0(auStack_16c, local_5c, local_44)` 拉起进程。
- 调用入口：学生端教师消息总调度器 `FUN_10076160` 的 **`type=0x13`(19)、`appType==1` 子分支**，紧邻 `"xueshengyanshi_teacher"`（学生演示）通道名 —— 即 8040/controler 参数在**学生演示 / 音视频**类会话中生效。
- 结论：学生端拿到的 8040（来自 §2 的 `controller_port`）会随 JSON 进入它启动的 MultiRender 实例。

## §4 MultiRender 内部：8040 到底怎么用

### 4.1 参数落点

| 函数 | 行为 |
|---|---|
| `FUN_0041b780`（0x41b780–0x41b8b7，312 B） | `controler_port`(u16) → `this+0x904`；`controler_host`(string) → `this+0x908`；`waitseconds` → `this+0x880`（默认 10）；`teacher_ip` → `this+0x894`（默认 `"0.0.0.0"`） |
| `FUN_00416d70`（0x416d70–0x416dec，125 B） | `controler_port`(u16) → `this+0x8ec`；`waitseconds` → `this+0x880` |

两个函数都没有 resolved direct caller（经对象/回调注册调用），因此“赋值点 → 使用点”的连线是静态可读的，但不是直接调用边。

### 4.2 网络实现：裸 WS2_32 UDP

`inspect_pe_imports` 显示 `MultiRender.exe` 只从 `WS2_32.dll` 导入：

```
inet_pton + 序号 2,3,9,11,17,20,21,23,111,115,116
= bind(2), closesocket(3), htons(9), inet_ntoa(11), recvfrom(17),
  sendto(20), setsockopt(21), socket(23), WSAGetLastError(111),
  WSAStartup(115), WSACleanup(116)
```

**没有 `connect`/`listen`/`accept`/`send`/`recv`** → MultiRender 是纯数据报端点，符合“消息控制/心跳”定位。

通用 UDP 帮助函数：

| 函数 | 作用 |
|---|---|
| `FUN_0041bee0`（831 B） | 新建 UDP socket 并 `bind` 到端点串：端点串含 `:` → AF_INET6 + `inet_pton` + `bind(0x1c)`；不含 `:` → AF_INET + `htons` + `inet_ntoa` + `bind(0x10)`；失败抛 `"create failed:"` / `"bind failed:"` |
| `FUN_0041c360`（277 B） | 向端点串 `sendto`（同样区分 v4/v6），无错误处理 |
| `FUN_0041c270` | 把端点串拷进对象后调 `FUN_0041bee0`（bind 包装） |
| `FUN_0042d800`（2072 B） | UDP 端点初始化：`socket()` → `bind` → `setsockopt(SO_RCVBUF, 0x500000 = **5 MB**)`；`FUN_0042e3a0(this)` 判定“非组播”则注册心跳线程 `FUN_0042e4a0`，否则 `setsockopt` 加组播（错误串 `"joined membership:"` / `"joined membership Failed"`） |
| `FUN_0042e080`（588 B） | `recvfrom` 到 **0x5c0 = 1472 B** 栈缓冲，循环后 `FUN_0042d620(buf,len)` 经虚函数分派（控制报文处理入口） |
| `FUN_0042e2e0` | 端点对象构造：3 个 `std::string`（`+4`/`+0x20`/`+0x3c`）+ 2 个 u16 端口（`+0x1c`/`+0x38`）→ 调 `FUN_0042d800`；说明 MultiRender 内有“本地/对端/控制端”多组端点串 |

### 4.3 心跳报文 `coming in`

- 字符串 `0x473788` = `"coming in"`（9 字节 ASCII，后接 `0x473793` 的 `":"`），**全样本只在 `MultiRender.exe` 与 NW.js 的 `nw.exe` 出现；`MainLogic.dll` 没有**。
- 心跳线程 `FUN_0042e4a0`：`FUN_0042d420` 初始化对象 → bind 第 1 个端点 → 循环 `{ 拷贝第 2 个端点; 构造 "coming in"; FUN_0041c360 sendto; FUN_0042e7d0(1000) 睡 1 s }`。
- 语义（推断，未运行期验证）：MultiRender 渲染端每秒向“控制主机:控制端口”发一次在线/注册心跳；控制端（教师机）据此知道有哪些渲染端在线。这也解释了为什么 `controler_host` 只在 MultiRender 的启动参数里出现，而**不在 9003 配置 JSON 里**——它是渲染端的对端地址，由启动方（教师/学生）各自填入。

## §5 8041 = 8040 + 1

教师端“向全体发起远程遥控 / 学生演示”路径：

- `MainLogic!FUN_100756d0`（日志 `[MainLogic][StartRemoteControlToAll][ip:%s][id:%d][type:%d]`）构造 `/` 分段的 xsys 指令串，其中一段为 `FUN_100212e0(*(int *)((int)obj + 0xC8) + 1, ...)` → **`UdpMessageControllerPort + 1 = 8041`**；随后 `FUN_10099650` 打包、`FUN_1009e070(*(void**)(this+0x30), ...)` 发往学生。
- `MainLogic!FUN_1006e9b0`（`SendToNewStudentPreCommand`，34662 B 伪码）的 xsys 预指令分支同样出现 `*(int *)((int)local_3f0 + 200) + 1`（200 = `0xC8`），并记录 `[SendToNewStudentPreCommand][xsys0|xsys1]` 日志。
- 因此这套控制端口是**成对使用**：8040 为基址（控制端/监听），8041 为其 +1（被写进 xsys 预指令的那一个）。8041 的精确 socket 语义（学生端拿它 bind 还是 connect/发往何处）尚未逐步跟完（§7）。

## §6 抓包核对：本次未触发

| 抓包 | 过滤条件 | 结果 |
|---|---|---|
| `已过滤.pcapng`（705 s） | `udp/tcp port 8040 or 8041 or 8042` | **0 帧** |
| `未过滤.pcapng`（1.4 GB，全量扫描） | `tcp/udp port 8040 or 8041` | **0 个报文** |

结论：本次课堂**没有做学生演示 / 远程遥控 / 多播渲染（MultiRender）**，所以 8040 链路只是“配置在、未被触发”。这份抓包不能用来核对 8040 的线上字节（`coming in` 心跳、8041 报文都没出现），但可以证明 **8040 不是 9003 会话的必需路径**，也不是行为管控（9003→8454）的一部分。

## §7 旧表述订正与未决

### 7.1 已订正的旧表述

| 位置 | 原文 | 订正 |
|---|---|---|
| `reports/multiclient/01_FULL_REVERSE.md:166` | `| 0x1f68 | 8040 | 未发现 |` | 8040 在 MultiClient 中确实没有硬编码；但它是**配置项 `UdpMessageControllerPort`** 的值，由教师下发、供 MultiRender 使用（本报告） |
| 同文件 `:1602` | `BROADCAST_PORT_A = 8040   # 0x1f68 (未在代码中找到)` | 同左；`BROADCAST_PORT_A` 这个名字也是误称——它不是广播端口 |
| 同文件 `:1735` | `| 8040 | 0x1f68 | 未在代码路径中激活 |` | 改为“MultiRender 控制端点（`UdpMessageControllerPort`）”；“未激活”改为“本次抓包未触发” |
| 同文件 `:2022` | `全部端口已定位；8040/7776 未激活` | 8040 已定位（MultiRender 控制/心跳），7776 仍未定位 |
| `screenbroadcast/50_PATCH_UNIFIED_WINDOW.md` §13.2 第 5 条 | `FUN_1008b4d0` 构造的是“发给 MultiClient 启动 **ScreenRender** 的那份 JSON” | **错**：该函数自己拼 `"MultiRender.exe "` 命令行并直接拉起进程，键表含 `des/appType/controler_port/controler_host`（ScreenRender 不读这些键，见 `20_screen_subprocesses.md` §1.1）。已改为“启动 MultiRender 的 JSON”并记入 `99_CONCLUSION` 台账 #21 |

### 7.2 残余未决

1. **教师端 8040 的实际 `bind` 方**：静态指向教师自己的 MultiRender（`controller_port=8040` + `coming in` 只在 MultiRender），但尚未在教师机运行期抓包/句柄层面坐实；Alternative：MainLogic 内部另一个 UDP 接收器（未找到 `coming in` 解析代码，故不倾向）。
2. **8041 的 socket 语义**：已知它被写进 xsys 预指令，尚未跟到学生端消费点。
3. **`coming in` 发送方**：按心跳线程结构应为“渲染端 → 控制端”，方向未运行期验证。
4. **Controler 端点与组播的关系**：`FUN_0042d800` 在非组播时才启动心跳；组播模式下控制/心跳是否停用未确认。

## §8 证据表

| 事实 | 证据 |
|---|---|
| `MainLogic!FUN_1005e5e0` 配置读取（`UdpMessageControllerPort → +0xC8`） | `analyze_function` `ev_7e1b3d0cba3b85056aa270a3193362cf99191f615241a59973c6bf17f70d6ec4` |
| `MainLogic!FUN_100773f0` 序列化 `controller_port` | `analyze_function` `ev_fcc30b846ab66887b961601e874ea1c5f951c8a9cf24036486104f8e3aa0953c` |
| `MainLogic!FUN_10072940` 拼 `MultiRender.exe ` + 11 键 JSON | `ev_59170225…`（`procedure_pseudo_code`） |
| `MainLogic!FUN_1005b850`（udpSingle/multicast 路径） | `ev_5319ee61…`（`procedure_pseudo_code`） |
| `MainLogic!FUN_100756d0`（`StartRemoteControlToAll`，`+0xC8+1` 进 xsys） | `analyze_function` `ev_8bb5bea53331735ea77f152219577784f6cbdb9875f756126ab66bfaa428181d` |
| `MainLogic!FUN_1006e9b0`（`SendToNewStudentPreCommand` 大分发器） | `analyze_function` `ev_b95b0e5d83811be8b35db2cf2b80997ea32ef1d72d5f057621a21016d6da23ed`（value-flow 截断） |
| `StudentLogic!FUN_1008b4d0`（同键表 + `MultiRender.exe `） | `ev_9b2912a9f053dbe039e297b353d27edd18d29d611754570ea92c9cad8942c43b` |
| 学生端键串顺序 `read_bytes(0x1023e1ec,160)` | `ev_ccaf887e…` |
| MultiRender `controler_port→+0x904`、`controler_host→+0x908` | `ev_45598592…`（`FUN_0041b780`） |
| MultiRender `controler_port→+0x8ec` | `ev_c1e26a3e…`（`FUN_00416d70`） |
| WS2_32 序号导入（bind/recvfrom/sendto，无 connect/listen） | `ev_4f968fcb…`（`inspect_pe_imports`） |
| `FUN_0041bee0` UDP socket + bind | `ev_9d5cbd56…` |
| `FUN_0041c360` UDP sendto | `ev_7e1c2570…` |
| `FUN_0042d800` socket/bind/5 MB 收缓冲/心跳或组播 | `ev_02dc713e…` |
| `FUN_0042e080` recvfrom 1472 B + 分派 | `ev_3c64e4fe…` |
| `FUN_0042e4a0` 1000 ms 心跳 + `coming in` | `ev_13421fbd…` |
| `coming in` 字符串（9 字节，唯一） | `ev_4494f9b7…` + `ev_9e949312160982c5b1ba39d7b62b107a15666ea53d29facf55f3de11e9baf0aa` |
| 抓包 frame 957 配置 JSON、8040/8041 = 0 帧 | tshark 现场解帧（`已过滤.pcapng` / `未过滤.pcapng`） |
