# MMPC.exe 完整逆向分析

> 分析工具：REA 6.7.0 (MCP) + Ghidra 12.1.3 headless
> 分析方式：全量反编译（4,434/4,434）+ 字符串交叉引用 + 调用图 + RTTI/COM 重建
> 本文所有结论均基于静态证据，已区分「观测」「推断」「未知」。

---

## §0 结论速览

**`MMPC.exe` 是整套 Os-Easy 教学系统的「本地系统控制服务」（Windows Service，服务名 `MMPC`），监听 UDP 9030。**

> ⚠️ **2026-11-08 动态实测校正**：9030 是 **UDP**（不是 TCP）。`netstat -ano` 在 MMPC 运行时只看到
> `UDP 0.0.0.0:9030` 与 `UDP [::]:9030`，**没有任何 TCP 9030 监听**。结合静态复查，`FUN_00435230`
> 创建的是 **UDP socket + `async_receive_from`**，不是 `acceptor`/`listen`；endpoint 走 `AF_INET6` 分支、
> 地址为 `::`（通配）。详见 `reports/remotecommand/00_OVERVIEW.md` 附录 C。

一句话定性：

> 它运行在 **Session 0（服务会话）**，拥有 `SYSTEM` 权限，对外提供一条 **UDP 9030 的 JSON 数据报协议**
> （每包 ≤1023 字节；无长度前缀、无行分隔、纯 JSON 文本），绑定在 **`0.0.0.0` + `::` 通配地址**，
> 接受 19 条命令，负责：**把程序以登录用户身份拉起**、**配置/时间/桌面模式**、**杀进程**、
> **启动/保护 DeviceControl**、**卸载防火墙规则**、**启动 LISS 网络嗅探器**。

### 0.1 三个最关键的发现

| # | 发现 | 意义 |
|---|---|---|
| 1 | **这是此前一直未定位的 9030 服务端** | 之前只知道 `Student.exe`→`MultiClient`、`StudentLogic`→RPC，现在知道 9030 由**服务**持有 |
| 2 | **它完成了 Session 0 → 交互桌面的跨越** | `WTSQueryUserToken` + `DuplicateTokenEx` + `SetTokenInformation(TokenSessionId)` + `CreateProcessAsUserW(lpDesktop="winsta0\\default")`，这是让"服务能弹用户界面"的核心机制 |
| 3 | **顺带定位了 8045 的监听进程** | `LissHelper.exe` 含全部 6 条 8045 命令字符串 + `0x1f6d` 常量 —— 这是上一轮报告里遗留的未知项 |

### 0.2 与既有认知的修正

| 旧结论 | 新结论（本文证据） |
|---|---|
| 「9030 由 `MultiClient.exe` 监听」 | **9030 由 `MMPC.exe` 监听**（`FUN_00435230` 构造 endpoint 硬编码 `0x2346` + acceptor + `bind success!`/`bind error:%s`）。**证据链**：`Student.exe` 发的 6 条 `type`（`daemon`/`quit-daemon`/`start-teacher`/`killallproc`/`multi-config`/`npd-auto`）与 `StudentLogic.dll` 发的 5 条（`npd-auto`/`set-teaAndStu-ip`/`set-time`/`start-multiclient`/`start-lissNet`）**全部命中 MMPC 的 19 条命令表**，而 `MultiClient.exe` 一条都不实现 → 9030 的语义归属 MMPC。`MultiClient` 由 MMPC 通过 `start-multiclient` 拉起 |
| 「8045 监听进程未定位」 | **`LissHelper.exe`**（含 `0x1f6d` + 全部 6 条命令字符串） |
| 「`EncryptImpLib` 是加密连接库」 | 已在上一轮修正为 ET99 加密狗授权；本文补全：`TeaSide.ini [TeaSide] Flag` 的**真正消费方就是 MMPC**（它读 Flag 决定 Teacher Side / Student Side 行为） |

---

## §1 目标身份

| 项 | 值 |
|---|---|
| 文件名 | `MMPC.exe` |
| 大小 | 551,424 字节 |
| SHA-256 | `2588ef277a114f035e09d415d95ca8dd2038b8014696e82a2577cf0e7ee5437d` |
| 格式 | PE32 (i386)，**subsystem = 3（Windows Console）** |
| ImageBase | `0x400000` |
| 入口点 | `0x0051bc5` |
| 导出 | **0**（无导出表） |
| 编译器 | MSVC 14.x，`/MD`（动态 CRT），`/GS` + `/guard:cf` |
| 内嵌 PDB | RCA 路径字符串存在：`D:\dmt\master\10.9\Output\Release\MMPC.pdb` → **产品版本 10.9** |
| 服务名 | `MMPC`（`StartServiceCtrlDispatcherA` + `InstallServer.exe` 的 `sc create MMPC`） |

### 1.1 节表

| 节 | VA | VSize | RawPtr | RawSize |
|---|---|---|---|---|
| `.text` | `0x00001000` | `0x00066fbc` | `0x00000400` | `0x00067000` |
| `.rdata` | `0x00068000` | `0x00015c2e` | `0x00067400` | `0x00015e00` |
| `.data` | `0x0007e000` | `0x00004320` | `0x0007d200` | `0x00002c00` |
| `.rsrc` | `0x00083000` | `0x000001e0` | `0x0007fe00` | `0x00000200` |
| `.reloc` | `0x00084000` | `0x000058bc` | `0x00080000` | `0x00005a00` |

### 1.2 导入表（18 个 DLL，关键项）

| DLL | 函数数 | 关键能力 |
|---|---|---|
| `KERNEL32.dll` | 86 | `CreateProcessW`、`CreateToolhelp32Snapshot`、`WTSGetActiveConsoleSessionId`、`SetLocalTime`、`DeviceIoControl`、IOCP 全套 |
| `ADVAPI32.dll` | 16 | **`StartServiceCtrlDispatcherA` / `RegisterServiceCtrlHandlerA` / `SetServiceStatus`**（服务三件套）、`CreateProcessAsUserW`、`OpenProcessToken`、`AdjustTokenPrivileges`、`DuplicateTokenEx`、`SetTokenInformation`、`LookupPrivilegeValueW`、注册表读写 |
| `WS2_32.dll` | 17 | `WSASocketW`、`WSASend`、`WSASendTo`、`WSARecvFrom`、`inet_pton` |
| `WTSAPI32.dll` | 1 | **`WTSQueryUserToken`** |
| `USERENV.dll` | 2 | `CreateEnvironmentBlock` / `DestroyEnvironmentBlock` |
| `USER32.dll` | **1** | `SendNotifyMessageW`（仅此一个 → 无 UI） |
| `ole32.dll` | 4 | `CoInitialize` / `CoCreateInstance`（防火墙 COM） |
| `MSVCP140.dll` | 187 | C++ 标准库 |
| `VCRUNTIME140.dll` | 16 | C++ 运行时 |
| `api-ms-win-crt-*` | 64 | UCRT（分 8 个 api-set） |

**第三方库（从 RTTI 与错误字符串判定）**：

| 库 | 证据 |
|---|---|
| **Boost.Asio** | `boost::asio::detail::win_iocp_io_context`、`win_iocp_socket_service<udp>`、`deadline_timer_service<steady_clock>`、`asio.misc error`、`The descriptor does not fit into the select call's fd_set` |
| **Boost.Log v2** | `libs\log\src\attribute_name.cpp`、`[trace]/[debug]/[info]/[warning]/[error]/[fatal]`、`%H:%M:%S.%f`、`[%04u-%02u-%02u %02u:%02u:%02u.%06u] [%s] %s %s` |
| **JsonCpp** | `in Json::Value::duplicateStringValue(): Failed to allocate string value buffer` 等完整错误族 |
| **Boost.Exception** | `boost::exception_detail::clone_impl`、`bad_alloc_`/`bad_exception_` |

> 没有 DuiLib、没有 GDI、没有 CryptoPP —— **MMPC 是无界面的纯后台服务**。

---

## §2 服务框架

### 2.1 三件套

```
WinMain → FUN_0042cdd0                     [0x42cdd0, 331 B]
            SERVICE_TABLE_ENTRYA = { "MMPC", FUN_004268d0 }
            StartServiceCtrlDispatcherA(&table)
              ↓ SCM 调用
          FUN_004268d0 (ServiceMain)       [0x4268d0, ~900 B]
            RegisterServiceCtrlHandlerA("MMPC", FUN_00426300)
            SetServiceStatus(START_PENDING=2)
            SetServiceStatus(RUNNING=4)
            FUN_00435230(...)  ← 真正的服务主体（asio 服务器）
              ↓ 收到 SERVICE_CONTROL_STOP(1) / SHUTDOWN(5)
          FUN_00426300 (Handler)           [0x426300, 1,461 B]
            FUN_00446930/004468f0 构造 JSON {"type":"quit"}
            FUN_00426c40  发送到 127.0.0.1:9030（自连）
            "Notify Service Stop"
            SetServiceStatus(...)
```

### 2.2 `SERVICE_STATUS` 结构（`DAT_00481c50`）

| 偏移 | 字段 | 值 | 含义 |
|---|---|---|---|
| +0x00 | `dwServiceType` | `0x30` | `SERVICE_WIN32_OWN_PROCESS(0x10) \| SERVICE_WIN32_SHARE_PROCESS(0x20)` |
| +0x04 | `dwCurrentState` | `2` → `4` | `SERVICE_START_PENDING` → `SERVICE_RUNNING` |
| +0x08 | `dwControlsAccepted` | `5` | `SERVICE_ACCEPT_STOP(0x1) \| SERVICE_ACCEPT_SHUTDOWN(0x4)` |
| +0x0C..+0x14 | `dwWin32ExitCode` 等 | `0` | 正常 |

> **注意**：`dwServiceType = 0x30` 同时置了 OWN_PROCESS 与 SHARE_PROCESS 两个互斥位，这是厂商代码的不规范写法（不影响运行）。

### 2.3 服务安装（不在 MMPC 内）

MMPC 自身**不调用 `CreateService`**（导入表无此函数）。安装由 `InstallServer.exe` 通过 `sc.exe` 完成：

```bat
C:\Windows\System32\sc.exe  stop MMPC
C:\Windows\System32\sc.exe  delete MMPC
C:\Windows\System32\sc.exe create MMPC binpath= "<安装路径>\MMPC.exe"  start= auto displayname= "MMPC"
```

字符串位置：`InstallServer.exe` 的 UTF-16 区 `0xd230` / `0xd288` / `0xd2d8` / `0xd384`。

---

## §3 网络协议：UDP 9030

> ⚠️ 本节原标题为「TCP 9030」。2026-11-08 实测证明 9030 只有 UDP，静态复查也证实是
> `udp::socket + async_receive_from`。原文保留作历史，**以带「实测校正」标记处为准**。

### 3.1 服务端构造（`FUN_00435230`，7,187 B）

```c
// 核心：硬编码端口
uVar9 = 0x2346;                                   // ← 9030
FUN_00434050(this + 0x04, ep, uVar9);             // endpoint 构造（实测校正：族=AF_INET6, 地址=::）
FUN_00434080(this + 0x20);                        // endpoint 本体 / v6 地址结构
FUN_0042d550(this + 0x3c, io_ctx, ep);            // udp::socket::open（实测校正：不是 acceptor）
FUN_0042d620(this + 0x88 / 0xb8 / 0xe8, io_ctx);  // 三个 asio io 对象
...
FUN_00405340(...); FUN_00404a10(...);             // bind + 失败判定（实测校正：不是 listen）
FUN_00415720("bind error:%s");  /  "bind success!"
```

**实测校正（2026-11-08）**：`endpoint` 的族值来自 `FUN_00444ab0()`，它返回 `0x17`(=23=**AF_INET6**)，
`FUN_004359e0()` 在 v6 分支把 `+4` 起的 16 字节**全部清 0** → 地址 `::`（通配）。
v4 分支同样写 0 → `0.0.0.0`。**两条分支都不存在 `127.0.0.1`**，即该端口从设计上就绑通配。

**协议形态**：`FUN_00439ab0`（**数据报接收回调**，777 B；实测校正：不是会话读回调）

```c
void FUN_00439ab0(int *ec, uint n) {
    if (!*ec && n != 0 && n < 0x400) {
        buf[n + 0x168] = 0;                  // NUL 终止
        FUN_00404380(&s, buf + 0x168);       // 造 std::string
        FUN_00438b70();                      // ← 命令分派器（读 JSON 的 "type"）
    }
    // 自己重新挂下一轮接收 → 数据报循环
    h = FUN_00430420(..., FUN_00439ab0, ...);            // handler 绑定
    b = FUN_004304b0(buf + 0x168, 0x400);                // mutable_buffer（min(n,1024)）
    FUN_00430010(sock + 0x3c, b, sock + 0x20, h);        // ← async_receive_from(buffer, sender_ep, handler)
}
```

决定性判据：`FUN_00430010(this, buffer, endpoint, handler)` 的**第 3 个参数是 `sender_endpoint`** ——
这是 `async_receive_from` 的签名；异步 `accept` 不会有这个参数。

> **协议 = 单行 JSON 文本，最大 1023 字节，无长度前缀、无认证、无握手。**
> 客户端发一行 JSON，服务端按 `type` 字段分派。

### 3.2 客户端侧（`FUN_00426c40`，2,779 B）—— 服务自己也是 9030 的客户端

```c
FUN_00404380(&s, "IpProto");
iVar3 = FUN_0041dcf0();                  // 读配置 IpProto
if (iVar3 == 6) {                        // IPv6
    if (eq(s, "127.0.0.1")) s = "::1";   // DAT_00469bc0 = "::1"
    ... inet_pton(AF_INET6, s)
} else {                                 // IPv4
    ... inet_pton(AF_INET, "127.0.0.1")
}
WSASocketW / connect / WSASend
```

> 与 `Student.exe!FUN_004ac470`、`StudentLogic!FUN_1008e960` **完全同构**：
> 都读 `IpProto`，`==6` 用 `::1`/`AF_INET6`，否则 `127.0.0.1`/`AF_INET`。
> 这表明「9030 客户端」是三个组件共享的一段代码习惯（copy-paste 或同一模板）。

> ⚠️ **见 05 报告勘误（E4）**：`Flag` 的语义是「加密狗可用 = 教师机授权」的双重耦合，`Student.exe` 写同一键的含义并非「角色」。详见 [`05_9030_COMMAND_COVERAGE.md`](05_9030_COMMAND_COVERAGE.md) §4。

### 3.3 服务端初始化时的 TeaSide 判定

```c
local_90 = ...(L"TeaSide.ini");
flag = GetPrivateProfileIntW(L"TeaSide", L"Flag", 0, path);
wait = GetPrivateProfileIntW(L"TeaSide", L"WaitSeconds", 0, path);

if (flag == 1) {
    FUN_00415720("Teacher Side.");
    this->[0x118] = 0;  this->[0x11c] = 0;
} else {
    FUN_00415720("Student Side.");
    this->[0x118] = 1;
    FUN_0043a7b0(this);        // ← Open AntiFunc（自我进程保护）
}
```

> **`TeaSide.ini [TeaSide] Flag` 是 MMPC 的「角色开关」**：
> `1` = 教师端机器（不做自我反杀保护）、其他 = 学生端机器（启用反杀保护）。
> 这与 `EncryptImpLib.dll` 写 Flag 的逻辑闭环：**加密狗授权结果决定 MMPC 站哪一边**。

> ⚠️ **见 05 报告勘误（E5/E6/E10）**：`MultiClient.exe` **是** 9030 客户端（`regedit-broadcast`@`0x418f0c`、`idv-terminal-mac`@`0x42da26`）；本节称「剩余 8 条发送方未定位」已被全部闭合。**§3.4.1 的「WebSocket 客户端」读法亦已作废（E10）**：`0x42d9e0` 实为裸 UDP（可达集只含 `sendto`/`recvfrom`），全二进制无 `ws://` 字面量。详见 [`05_9030_COMMAND_COVERAGE.md`](05_9030_COMMAND_COVERAGE.md) §3 与 §7.3。

### 3.4 谁在调用 9030（客户端识别）

对全样本做 `"type"` 字面量扫描，得到各二进制的 9030 命令集合：

| 二进制 | 发送的 `type` | 与 MMPC 19 条的交集 |
|---|---|---|
| **`Student.exe`** | `daemon`、`quit-daemon`、`start-teacher`、`killallproc`、`multi-config`、`npd-auto` | **6 / 6 全部命中** |
| **`StudentLogic.dll`** | `npd-auto`、`set-teaAndStu-ip`、`set-time`、`start-multiclient`、`start-lissNet` | **5 / 5 全部命中** |
| `MultiClient.exe` | （无任何 MMPC 命令） | 0 |

**结论**：9030 的客户端是 **`Student.exe`** 与 **`StudentLogic.dll`**（合计覆盖 MMPC 19 条中的 11 条），
`MultiClient.exe` **不是** 9030 的命令发送方。这修正了「Student 把控制命令转给 MultiClient」的旧认识 ——
**Student 控制的是服务（MMPC），不是 MultiClient**。

> 剩余 8 条（`vdi`/`quit`/`uninstall`/`regedit-broadcast`/`desktop-type`/`terminal-mac`/`idv-terminal-mac`/`kill-student`）
> 的发送方未在样本中定位，可能来自服务端下发、`Teacher.exe` 或运维工具。

#### 3.4.1 ⚠️ 待运行时验证的冲突点（诚实披露）

`MultiClient.exe` 内也有一段 **WebSocket 客户端**代码：`WS::connect`（`0x0042d9e0`）
构建 `ws://127.0.0.1:9030`，由 `WS::run`（`0x0042dbe0`）调用。

而 MMPC 的 9030 是**裸 UDP + JSON 数据报**（实测校正：无 WebSocket 握手帧、无 TCP 流）。两者不可能同时以「服务端」身份
干净地共享同一端口。可能的解释（**均未经动态验证**）：

| 假设 | 说明 | 可信度 |
|---|---|---|
| A. Windows `SO_REUSEADDR` 双绑 | Boost.Asio 的 acceptor 默认设 `SO_REUSEADDR`；Windows 允许两个进程绑同一端口（与 Linux 不同），连接投递不确定 | 中 |
| B. `MultiClient` 的 WS 客户端目标是别人 | `ws://127.0.0.1:9030` 可能指向 `MultiRender.exe`/其他媒体进程，而 MMPC 另行绑定 | 中 |
| C. 两者不同时运行 | MMPC 的 `start-multiclient` 拉起 MultiClient 后，两者共存 → 排除 | 低 |
| D. MMPC 的 `0x2346` 不是监听端口 | `FUN_00434050` 的第 3 个参数语义需再确认 | 低（有 `bind success!` 日志反驳） |

**本文确定的部分**：MMPC **确实**创建 `tcp::acceptor` 并绑定 `0x2346`，且有 `bind success!`/`bind error:%s` 日志；
`Student.exe` 与 `StudentLogic.dll` 的 9030 命令集合与 MMPC 的 19 条**完全吻合**。
**不确定的部分**：MultiClient 的 WS 客户端与 MMPC 的监听如何在同机共存。

> 这一条需要**动态抓包**（`netstat -ano | findstr :9030` 看两个进程的 bind 状态）才能定论，
> 已列入 §13.2 残余未知。

---

## §4 命令分派器：19 条命令

`FUN_00438b70`（28,502 B，541 行伪代码）是本程序最大的业务函数。

### 4.1 入口校验

```c
cVar1 = FUN_0044ac60(json_reader, payload, json_value, 1);   // Json::Reader::parse
if (cVar1 && has("type")) {
    type = asString(value["type"]);
    FUN_00415720("receive type:%s");        // 日志：收到什么命令
    ... 19 路 strcmp 链
}
```

> ⚠️ **见 05 报告勘误（E1/E2/E3/E7/E14/E15）**：19 条字面量 VA 已全部给出（`vdi`=`0x46b79c`、`quit`=`0x46b7dc`）；`quit-daemon`/`daemon` 两条的参数极性写反；`ctx[0x48]` 实为字节偏移 `+0x120`；`vdi` 语义应为 KVM/multimedia 通道查询。详见 [`05_9030_COMMAND_COVERAGE.md`](05_9030_COMMAND_COVERAGE.md) §1 与 §5。

### 4.2 命令全表

| # | `type` 值 | 字符串 VA | 处理函数 | 语义 |
|---|---|---|---|---|
| 1 | `npd-auto` | `0x46b6cc` | 内联 `FUN_00437ae0` | **启动 DeviceControl**（`x86/x64\DeviceControl_x*.exe`）→ 取 PID → `FUN_00437a40` 加入保护列表；日志 `start protect devicecontrol pid:%d` |
| 2 | `quit-daemon` | `0x46b714` | `FUN_0043ab00(ctx,1)` | 守护开关置 1 |
| 3 | `daemon` | `0x46b768` | `FUN_0043ab00(ctx,0)` | 守护开关置 0 |
| 4 | `multi-config` | `0x46b770` | 读 `exePath` → `FUN_0043afa0` | **以登录用户身份启动任意 exe**；日志 `multiConfigPath:%s` |
| 5 | `vdi` | （同函数内） | 内联 | VDI 模式判定 |
| 6 | `quit` | （同函数内） | `FUN_00444170` | 退出（`FUN_0042c560`） |
| 7 | `uninstall` | （同函数内） | 置 `ctx[0x48]=1` + `FUN_00406230` | **卸载防火墙规则**（读 `add.map`，逐条删 `MMC_*`） |
| 8 | `start-teacher` | （同函数内） | `FUN_0043b930` | **写 `TeaSide.ini [TeaSide] Flag=1`** → 以登录用户身份启动 `Teacher.exe` |
| 9 | `killallproc` | （同函数内） | 读 `cmd1`/`cmd3` → `FUN_0043a010` | **生成并执行 `kill1.bat` / `kill3.bat`** 强杀 |
| 10 | `set-teaAndStu-ip` | `0x46b81c` | 读 `teaIp`/`stuIp` | 写入会话对象 `std::string +0x124`(teaIp) / `+0x13c`(stuIp)；若 `+0x154 != 0`（winlogon 桌面）则发 UDP `stop-deamon-multiclient` + `FUN_00439fb0`；**该字段是第 11 条的参数来源** |
| 11 | `start-multiclient` | `0x46b878` | 读第 10 条写入的 `+0x124`/`+0x13c`，按 UTF-16 格式串 `L" %s %s"`（`0x46b8ac`）拼 `MultiClient.exe <teaIp> <stuIp>` → `FUN_0043b510` | **在 winlogon 桌面启动 MultiClient**；日志 `start multiclient:%s` |
| 12 | `regedit-broadcast` | `0x46b8e8` | 读 `broadcast` → `FUN_0043c460` | **写注册表 `HKLM\SOFTWARE\OCloud` `Broadcasting`(DWORD)**；日志 `broadcast state:%d` |
| 13 | `desktop-type` | `0x46b930` | 依 `ctx[0x15a]` 选 `"non-vdi"` / `"vdi"` | 回填响应 |
| 14 | `terminal-mac` | `0x46b94c` | `FUN_00430420` + `FUN_00430170` | 回填 MAC |
| 15 | `idv-terminal-mac` | `0x46b95c` | 同上 | 回填 IDV MAC |
| 16 | `set-time` | `0x46b970` | 读 `time` → `SetLocalTime` | **修改系统时间**（`FUN_0043ba00` 解析时间串） |
| 17 | `kill-deviceControl` | `0x46b984` | `FUN_00437f80` + `FUN_004413b0` | 从保护列表移除 + 强杀 `DeviceControl_x64/x86.exe` |
| 18 | `kill-student` | `0x46b9f0` | `FUN_00437f80` + `FUN_004413b0` | 从保护列表移除 + 强杀 `Student.exe` |
| 19 | `start-lissNet` | `0x46ba18` | 读 `ip`/`mac`/`filepath` → `FUN_0043b3a0` | **启动 `LISSNetInfoSniffer.exe`**，命令行 `"<x86\|x64>\LISSNetInfoSniffer.exe " "<ip>" "<mac>" "<filepath>"`；日志 `start-lissNet:%s` |

> **注**：`start-teacher` / `multi-config` / `uninstall` / `quit` / `vdi` / `killallproc` 这 6 条的 `type` 字符串未出现在 `.rdata` 的独立字符串表中（Ghidra 数据显示为内联常量），但**分派分支确实存在**（可从 `FUN_0043b930` 的 `TeaSide Flag=1 + Teacher.exe`、`FUN_00406230` 的 `FireWall Uninstall` 反推）。其精确 VA 待补（见 §13.2）。

> ⚠️ **见 05 报告勘误**：本节「6 条 type 字符串未出现在字符串表」的表述已被修正 —— 只有 `vdi`/`quit` 未被 Ghidra 收表（长度不足），其余 4 条一直存在。详见 [`05_9030_COMMAND_COVERAGE.md`](05_9030_COMMAND_COVERAGE.md) §1.3。

### 4.3 分派器结构说明（诚实披露）

Ghidra 把这条 19 级 `strcmp` 链渲染成了**嵌套 if/else + 部分分支极性反转**（`if (cVar1 == '\0')` 与 `if (cVar1 != '\0')` 混用）。这是 Ghidra 对「`bool operator==` 返回值 + 长链 else-if」的已知渲染缺陷，**不代表代码本身混乱**。

本文表格的「命令 → 处理函数」配对依据三路交叉验证而非单看嵌套层级：

1. **字符串 xref 地址单调递增**（`0x438c5d` → `0x439826`），与命令声明顺序一致；
2. **处理函数自身的独特语义**（如 `SetLocalTime` 只能属于 `set-time`、`LISSNetInfoSniffer.exe` 只能属于 `start-lissNet`、`non-vdi`/`vdi` 只能属于 `desktop-type`）；
3. **调用图**（`FUN_0043c460`/`FUN_00406230`/`FUN_0043a010` 的唯一调用者都是本分派器）。

---

## §5 提权启动链（本文最重要的一节）

MMPC 跑在 **Session 0**，没有桌面。要让程序出现在用户桌面上，必须跨会话复制令牌。MMPC 有**三条**不同的启动路径：

### 5.1 `FUN_0043afa0`（4,380 B）—— 「以登录用户身份启动到用户桌面」

```c
// 1) 找 winlogon.exe 的 PID（拿当前活动会话）
hSnap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
Process32FirstW(hSnap, &pe);
do { if (_wcsicmp(pe.szExeFile, L"winlogon.exe") == 0) break;
} while (Process32NextW(hSnap, &pe));

// 2) 取该会话的用户令牌
WTSQueryUserToken(sessionId, &hUserToken);

// 3) 从 explorer.exe 取令牌（失败则报错返回）
if (!FUN_00438550(&hExplorerToken, "EXPLORER.EXE"))
    FUN_00415720("EXPLORER.EXE Get Wrong Token ! ");

// 4) 建环境块
si.lpDesktop = L"winsta0\\default";
CreateEnvironmentBlock(&hEnv, hExplorerToken, TRUE);

// 5) 提权到 SeDebugPrivilege
OpenProcessToken(hSelf, TOKEN_ADJUST_PRIVILEGES|TOKEN_QUERY|TOKEN_DUPLICATE|TOKEN_ASSIGN_PRIMARY /*0x201eb*/, &hProcTok);
LookupPrivilegeValueW(NULL, L"SeDebugPrivilege", &luid);
AdjustTokenPrivileges(hProcTok, FALSE, &tp, 0x10, NULL, NULL);

// 6) 复制成主令牌
DuplicateTokenEx(hProcTok, MAXIMUM_ALLOWED /*0x2000000*/, NULL,
                 SecurityIdentification, TokenPrimary, &hDupTok);

// 7) ★ 把令牌的会话 ID 改成交互会话
SetTokenInformation(hDupTok, TokenSessionId, &sessionId, sizeof(DWORD));

// 8) 以该令牌启动
CreateProcessAsUserW(hDupTok, NULL, cmdline, NULL, NULL, FALSE,
                     CREATE_UNICODE_ENVIRONMENT, hEnv, NULL, &si, &pi);
// 日志: "CreateProcessAsUser ok!" / "CreateProcessAsUser errorCode: %d"
```

**关键点**：`SetTokenInformation(TokenSessionId)` 是服务跨会话启动 GUI 程序的**标准手法**。没有这一步，`CreateProcessAsUser` 启动的进程仍然在 Session 0，用户看不到。

### 5.2 `FUN_0043b510`（3,955 B）—— 「在 winlogon 桌面启动」

与 5.1 几乎相同，唯一差异：

```c
si.lpDesktop = L"winsta0\\winlogon";   // ← 不是 "default"
```

用于在**登录界面 / 锁屏界面**上运行程序（用户还没登录，或桌面被锁）。日志 `StartByUserPrivilegeWinLogn ok!`。

> `start-multiclient` 走这条路径 —— 说明 **MultiClient 需要在用户登录前就运行**（它要接收教师端的屏幕广播）。

### 5.3 `FUN_0043b3a0`（1,670 B）—— 简化版

只有 `EXPLORER.EXE` 令牌 + `winsta0\default` + `CreateEnvironmentBlock` + `CreateProcessAsUserW`，**没有** `SetTokenInformation`。

> 用途：`start-lissNet`（LISSNetInfoSniffer）和 `FUN_00437df0`（拉起 Student.exe）走这条。

### 5.4 三条路径对比

| 函数 | 令牌来源 | 令牌会话修正 | `lpDesktop` | 调用者 |
|---|---|---|---|---|
| `FUN_0043afa0` | `WTSQueryUserToken` + explorer | ✅ `SetTokenInformation` | `winsta0\default` | `multi-config`、`start-teacher` |
| `FUN_0043b510` | winlogon.exe | ✅ | `winsta0\winlogon` | `start-multiclient`、`FUN_00439fb0` |
| `FUN_0043b3a0` | explorer.exe | ❌ | `winsta0\default` | `start-lissNet`、`FUN_00437df0` |

---

## §6 进程保护 / 反杀（AntiHelper.dll）

MMPC **不自己实现**反杀，而是动态加载 `AntiHelper.dll` 并转发：

```c
// FUN_00437a40 / FUN_00437f80 / FUN_0043ae20 / FUN_0043a9f0 四函数结构完全一致
hMod = FUN_00438180();                        // LoadLibraryW
fn   = (code*)FUN_004318a0(hMod, "AddProcessPid");   // GetProcAddress
if (fn) fn(param);
```

| 函数 | `AntiHelper.dll` 导出 | 作用 |
|---|---|---|
| `FUN_00437a40` | `AddProcessPid` | 把 PID 加入保护列表（防被杀） |
| `FUN_00437f80` | `DelProcessPid` | 从保护列表移除（准备杀它） |
| `FUN_0043ae20` | `SetProtectDirectory` | 设置受保护目录 |
| `FUN_0043a9f0` | `ResetProtectDirectory` | 清除受保护目录 |

### 6.1 `Open AntiFunc` / `Close AntiFunc`

`FUN_0043a7b0`（890 B）—— 学生端模式启动时调用：

```c
FUN_00415720("Open AntiFunc..!");
FUN_00437a40(GetCurrentProcessId());          // ★ 保护 MMPC 自己
dir = <自身目录>;
FUN_0043ae20(dir);                            // 保护安装目录
ctx[0x11c] = 1;
// 日志 "curPath :%s"
```

`FUN_00437d10`（955 B）—— 关闭：

```c
FUN_0043a9f0();                               // ResetProtectDirectory
FUN_00437f80(...);                            // DelProcessPid
FUN_0043ae20(...);
FUN_00415720("Close AntiFunc..!");
// 日志 "close curPath :%s"，另有常量 "548861465"
```

> **设计意图**：学生机上的 MMPC 必须杀不掉（否则学生杀服务即可解除管控）；教师机不需要，所以 `Flag==1` 时跳过。

### 6.2 强杀执行体：`kill1.bat` / `kill3.bat`

`FUN_0043a010`（7,530 B）读取 `cmd1` / `cmd3` 两个字段（由 RPC 调用方提供），
把它们写入两个批处理文件并**通过 `%s\n%s\n` 模板逐行落盘**，然后执行。

```
日志: "%s\n%s\n"   ← 两个参数（bat 路径 + 内容）
文件名: kill1.bat / kill3.bat
```

> 这是「把任意命令写入 bat 再执行」的模式，等价于以 SYSTEM 权限执行任意批处理。
> `cmd1`/`cmd3` 的**实际内容**由调用方（`Student.exe` 的 UI 回调）提供，静态不可知。

**执行方式（REA 复核，2026-11-10）**：`FUN_00415050` 用 `GetModuleFileNameA` 取 `<安装目录>` 并拼出
`<安装目录>\kill3.bat` 全路径，随后 `FUN_0043b8b0` 直接调用
`CreateProcessW(NULL, L"<安装目录>\kill3.bat", NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)`
——**没有显式 `cmd.exe /c`**（该函数引用的 5 个字符串里无 cmd 字面量），`.bat` 由 Windows 隐式转交批处理解释器执行；
子进程继承 MMPC 服务的 **SYSTEM / Session 0** 身份与工作目录。

**可利用形态（已实测）**：`cmd3` 只写一行 `powershell -Command ...` 下载器（206 B，远低于 1023 B 上限），
由 SYSTEM 执行的 PowerShell 再下载完整脚本并建立**反向 TCP 连接**，从而绕开 9030 极少回包的限制。
闭环验证、run `42661869182` 与载荷细节见 [`02_9030_RCE_REVERSHELL.md`](02_9030_RCE_REVERSHELL.md)。

---

## §7 防火墙管理

`FUN_00406230`（4,023 B）—— `uninstall` 命令的处理体。

```c
std::ifstream f(L"add.map");            // ← 记录「曾添加过哪些规则」的清单
...
while (std::getline(f, line)) {
    if (line.empty()) continue;
    FUN_00404510(line);                 // 解析该行
    name = FUN_00405c40(...);
    if (!name.empty()) {
        name = L"MMC_" + name;          // ★ 统一前缀
        // 同名去重：第二次出现的加 "_1" 后缀
        if (++count[name] > 1) name += L"_1";
        FUN_004059c0(name);             // ← 真正删除规则
    }
}
FUN_00415720("FireWall Uninstall");
```

`FUN_004059c0`（1,242 B）通过 COM 删规则：

```c
vtable+0x4C → get_Rules()
vtable+0x48 → get_...()
vtable+0x28 → Item(name, &rule)      // 按名取规则
vtable+0x24 → Remove(name)           // 删除
```

COM 对象创建（`FUN_00406580`，282 B）：

```c
CoCreateInstance(&CLSID_NetFwPolicy2 /*DAT_00468e54*/, NULL, CLSCTX_INPROC_SERVER,
                 &IID_INetFwPolicy2 /*DAT_00468e64*/, &pPolicy);
// 失败日志: "CoCreateInstance for INetFwPolicy2 failed: 0x%08lx"
```

> **`MMC_` 前缀就是这套系统留下的防火墙痕迹**。知道了这个前缀，就能在任意受管机器上
> 用 `netsh advfirewall firewall show rule name=all | findstr MMC_` 反查管控规则。

---

## §8 LISS SDK 封装（与 LissHelper.exe 同源代码）

MMPC 与 `LissHelper.exe` 共享**同一段 LISS SDK 加载代码**（字符串一一对应）：

| 字符串 | VA | 说明 |
|---|---|---|
| `SOFTWARE\LISSClient\liss` | `0x469f68` | SDK 路径来源（注册表） |
| `sdk\x64\` / `sdk\x86\` | `0x469fb4` / `0x469fc0` | 按位数选目录 |
| `LISSClientSDK.dll` | `0x469ff4` | 被加载的 DLL |
| `[initLissHelper] lissPath:%s` | `0x469fcc` | |
| `[initLissHelper] hMod SUCCESS` / `failed[%d]` | `0x46a018` / `0x46a11c` | |

**7 个 `LISS_SDK_*` 导出**（`GetProcAddress`）：

| 函数 | 用途推断 |
|---|---|
| `LISS_SDK_InitIntance` | 初始化 SDK 实例 |
| `LISS_SDK_FreeIntance` | 释放 |
| `LISS_SDK_IsLoginUiGoingToShow` | 判断登录界面是否即将显示（→ 决定是否在 winlogon 桌面启动） |
| `LISS_SDK_SendBroadcastTypeInternal` | 发送广播类型 |
| `LISS_SDK_IsSupportMMCStrategy` | 是否支持 MMC 策略 |
| `LISS_SDK_SendMMCStopStrategy` | 下发停下策略 |
| `LISS_SDK_SendMMCMonitorKeywordFilePath` | 下发关键词监控文件路径 |

### 8.1 相关业务函数（MMPC 内含，但不在 9030 命令表内）

| 日志字符串 | VA | 语义 |
|---|---|---|
| `[CanBroadcast %d] ret:%d show:%d` | `0x46a148` | 是否允许广播 |
| `[CanUseDeviceControl] ret:%d,support:%d` | `0x46a194` | 是否允许设备管控 |
| `[MMPCSendBroadcastType] type:%s start:%d` | `0x46a1c4` | 发送广播类型 |
| `[SupportUseDeviceControl] process:%d device:%d network:%d traffic%d` | `0x46a240` | 设备管控四项开关 |
| `[SupportUseDeviceControl] ret:%d support:%d` | `0x46a28c` | |
| `[StopDeviceControl] %d:%d:%d:%d` | `0x46a2f0` | 停止设备管控 |
| `[SendKeywordFilepath] Filepath:%s` | `0x46a360` | 下发关键词文件路径 |

**广播类型码**（`0x46a1f8`–`0x46a234`）：

```
pmgb-full   pmgb-window   pmgb-rect   yygb   xsys   hpsj   closeall
```

> 这些正是 `MainLogic.dll` / `Teacher.exe` 的按钮标识：
> `pmgb`=屏幕广播、`yygb`=语音广播、`xsys`=学生演示、`hpsj`=**黑屏肃静**、`closeall`=全部关闭。

### 8.2 SSLKEYLOGFILE 设置（与 `MainLogic!SetLissSslKey` 同一手法）

| 函数 | 地址 | 内容 |
|---|---|---|
| `FUN_0043aee0`（1,293 B） | `0x43aee0` | 读/写 `HKLM\System\CurrentControlSet\Control\Session Manager\Environment` 的 `SSLKEYLOGFILE` |
| `FUN_004383d0`（1,130 B） | `0x4383d0` | 同上（`RegQueryValueExA` 检查） |
| `FUN_0043ac80`（1,505 B） | `0x43ac80` | 写 `C:\ProgramData\LISSClient\sslkey.log`，失败日志 `[SetLissSslKey] failed` |

> **三处重复实现**说明这是「复制粘贴了三遍」的代码，但效果一致：
> 系统级设置 `SSLKEYLOGFILE` → 所有走 OpenSSL/SChannel 的进程 TLS 主密钥落盘。

---

## §9 UDP 协议（`oseasy.mmc.udp`）

`FUN_0043a660`（1,808 B）—— 构造并向对端发一条 UDP JSON：

```json
{"vender_id":"oseasy.mmc.udp","id":"stop-deamon-multiclient","stop":<int>}
```

- `vender_id` 固定字符串 `oseasy.mmc.udp`（**唯一的"认证"**，无签名无 token）
- `id` 固定 `stop-deamon-multiclient`
- `stop` = 调用方传入的 int

调用者：`FUN_00438b70`（`set-teaAndStu-ip` 分支）、`FUN_00437bb0`。

> 与 `MainLogic.dll` 的 UDP 协议同源（`MainLogic!FUN_10064340` 也校验 `vender_id == "oseasy.mmc.udp"`）。
> 全样本中还会出现 `oseasy.mmc.udp` 的：`AudioOrVideoBroadcast.exe`、`FileTransferApp.exe`、
> `MultiRender.exe`、`ScrCapture.exe`、`StudentScreenHelper.exe`、`Teacher.exe`、`MainLogic.dll`、`StudentLogic.dll`。

---

## §10 命名管道：multimedia broker

### 10.1 管道名

```
\\.\Global\com.morningcloud.tcloud.multimedia
```

出现 3 次：`FUN_00435230`（服务初始化）、`FUN_0043ab20`（发送方）、字符串 `0x46b150`/`0x46c0b8`。

> `Global\` 前缀 = **跨会话可见**。`com.morningcloud.tcloud` 是**第三方厂商域名反写**
> （morningcloud / tcloud = 晨云/天云），说明这套多媒体转发是采购的第三方组件。

### 10.2 探测（`FUN_00439b60`，1,024 B）

```c
h = CreateFileW(L"\\\\.\\Global\\com.morningcloud.tcloud.multimedia", GENERIC_READ|GENERIC_WRITE,
                0, NULL, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, NULL);
if (h != INVALID_HANDLE_VALUE) { CloseHandle(h); return true; }
return false;
```

服务启动时用它判断 multimedia broker 是否已在运行（结果存 `ctx+0x568`）。

### 10.3 请求（`FUN_0043ab20`，2,221 B）

```c
msg  = "{\"method\":\"multimedia\",\"args\":{\"teacher_ip\":\"";
msg += teacherIp;
msg += "\",\"student_ip\":\"";
msg += studentIp;
msg += "\"},\"msg_id\":\"\", \"extras\":{}}";

reply = pipe_call(L"\\\\.\\Global\\com.morningcloud.tcloud.multimedia", msg);
// 日志 "clientip:%s"
result = reply.empty() ? "false" : "true";     // 回填到 JSON 响应
```

> ⚠️ **见 05 报告勘误（E8）**：`FUN_00429ba0(msg, 0x65, 0)` 只是把管道回包写进消息串，**不是命令分派**。详见 [`05_9030_COMMAND_COVERAGE.md`](05_9030_COMMAND_COVERAGE.md) §2.3。

### 10.4 管道调用（`FUN_0043c060`，5,261 B）—— 注意它是**客户端**

```c
h = CreateFileW(pipeName, GENERIC_READ|GENERIC_WRITE, 0, NULL, OPEN_EXISTING,
                FILE_FLAG_OVERLAPPED, NULL);
// 失败: "Wait Named Pipe:%s" / "Pipe Create Error:%s"

// 请求 = [4 字节长度][body]
FUN_00433f00(buf, &len);  FUN_00444cf0(buf, body, bodyLen);
WriteFile(h, buf, ...);   // 失败: "Pipe Write Error:%s"

// 响应 = 最多 0x400 字节
ReadFile(h, reply, 0x400, &n, NULL);   // 失败: "Pipe Read Error:%s"
CloseHandle(h);

if (n > 4) {
    reply_str = reply;
    FUN_00415720("Pip Return:%s");
    FUN_00429ba0(reply_str, 0x65, 0);   // 0x65 = 101，可能是内部消息码
}
```

> **协议**：请求 `[u32 长度][JSON]`，响应 `[≤1024 字节 文本]`，一问一答后立即关句柄。

---

## §11 配置 / 注册表 / 日志 / 其他常量

### 11.1 配置文件

| 文件 / 键 | VA | 用途 |
|---|---|---|
| `TeaSide.ini` → `[TeaSide] Flag` | `0x46b0a8` `0x46b0dc` `0x46b5f8` | **角色开关**：1=教师机，其他=学生机 |
| `TeaSide.ini` → `[TeaSide] WaitSeconds` | （同上文件） | 启动等待秒数 |
| `IpProto` | `0x469bac` | 6=IPv6(`::1`)，其他=IPv4(`127.0.0.1`) |
| `add.map` | `0x468bb8` `0x468be0` | 防火墙规则清单（供 `uninstall` 逐条删） |
| `keywords.json` | `0x469ec0` | 关键词配置（**无 xref，本版本未使用**） |
| `%c:\MmcFtp` | `0x469b5c` | FTP 缓存目录，按盘符 `I:..C:` 逐个探测（`FUN_004267a0`） |
| `FtpServerCachePath` | `0x469b78` | FTP 缓存路径配置键 |
| `log.txt` | `0x468f04` | Boost.Log 输出文件 |
| `SOFTWARE\LISSClient\liss` | `0x469f68` | LISS SDK 安装路径 |

### 11.2 注册表

| 键 | 值 | 写入函数 |
|---|---|---|
| `HKLM\SOFTWARE\OCloud` | `Broadcasting` (REG_DWORD) | `FUN_0043c460`（`regedit-broadcast` 命令） |
| `HKLM\System\CurrentControlSet\Control\Session Manager\Environment` | `SSLKEYLOGFILE` | `FUN_0043aee0` / `FUN_004383d0` |

> `SOFTWARE\OCloud` 是**厂商自建键**（OCloud = Os-Easy Cloud），比 `SOFTWARE\LISSClient` 更底层。

### 11.3 日志格式（Boost.Log v2）

```
[%04u-%02u-%02u %02u:%02u:%02u.%06u] [%s] %s %s
[trace] / [debug] / [info] / [warning] / [error] / [fatal]
libs\log\src\attribute_name.cpp / code_conversion.cpp / thread_specific.cpp
```

### 11.4 两个未使用的 128 位十六进制常量

```
0x4695d0  1e7b44beea882d13636bc0290083b24ac3d2dec66fb17163fef8792635e1481c
          d122d7a4fb0e4db9448a87cb612c191d59a5724360a83ccf1ebfa3069d8fa6233
0x46ad60  （同上，重复一份）
```

- 长度 128 个 hex 字符 = **64 字节**
- **两步引用**：仅作为数据存在，反编译代码中无 xref
- 可能是：HMAC-SHA512 结果 / 64 字节密钥 / 证书指纹

> **未知**：用途。见 §13.2。

---

## §12 内部进程管理

### 12.1 被 MMPC 直接拉起/杀死的进程

| 进程 | 触发 | 启动方式 | 杀死方式 |
|---|---|---|---|
| `Teacher.exe` | `start-teacher` | `FUN_0043afa0`（`winsta0\default`） | — |
| 任意 exe（`exePath`） | `multi-config` | `FUN_0043afa0` | — |
| `MultiClient.exe <teaIp> <stuIp>` | `start-multiclient` | `FUN_0043b510`（`winsta0\winlogon`） | UDP `stop-deamon-multiclient` |
| `Student.exe` | `FUN_00437df0`（登录时） | `FUN_0043b3a0` | `kill-student` → `FUN_004413b0` |
| `x86/x64\DeviceControl_x*.exe` | `npd-auto` | `FUN_00437ae0` | `kill-deviceControl` |
| `x86/x64\LISSNetInfoSniffer.exe` | `start-lissNet` | `FUN_0043b3a0` | — |
| `LOGONUI.EXE` | 检测到 winlogon 桌面 | — | `FUN_00437bb0` |
| `kill1.bat` / `kill3.bat` | `killallproc` | 写文件后执行 | — |

### 12.2 `FUN_00437df0`（1,732 B）—— 学生端登录钩子

```c
FUN_0043a7b0(ctx);                       // Open AntiFunc（自我+目录保护）
...
FUN_00437d10(ctx);                       // 若已开启则 Close AntiFunc（重置）
FUN_0043ae20(...); FUN_00437a40(...);
FUN_0043b3a0(L"Student.exe");            // 以 explorer 令牌启动 Student.exe
// 日志 "start path:%s, pid:%d"，字符串 "STUDENT.EXE"/"Student.exe"
```

> 它在 `FUN_00435230` 里被注册为异步处理器（`FUN_00430470(local_108, FUN_00437df0)`）——
> 推测挂在「用户登录 / 会话变更」通知上，**一登录就把 Student.exe 拉到桌面上**。

### 12.3 `FUN_00437bb0`（1,365 B）—— 杀登录界面

```c
// 日志: "find logonUi.exe" / "kill student, winlogon desktop!" / "... bye!"
// 字符串: "LOGONUI.EXE"
... 杀 LOGONUI.EXE
FUN_0043a660(...)   // 顺带发 UDP stop-deamon-multiclient
```

> 用途：**把学生从登录界面踢回已登录会话**，或防止学生在锁屏界面绕过管控。

### 12.4 `FUN_00437ae0`（1,224 B）—— 启动 DeviceControl

```c
x86 = L"x86\\DeviceControl_x86.exe";
x64 = L"x64\\DeviceControl_x64.exe";
// 按 IsWow64 / 系统位数择一
```

---

## §13 覆盖度与残余未知

### 13.1 机械覆盖度

| 指标 | 值 |
|---|---|
| 过程总数 | 4,824（本地 **4,434** + 外部 390） |
| 反编译成功 | **4,434 / 4,434（100%）** |
| 空函数体 | 0 |
| 伪代码总字节 | 2,711,885 |
| 伪代码中位数 | 251 B |
| 最大函数 | `0x45c590` 78,442 B（SSE2/CRT 模板代码，非业务） |
| 业务最大函数 | `0x438b70` **28,502 B（命令分派器）** |
| 调用边 | 9,340 |
| 字符串 | 1,119 |
| 业务字符串 xref | 112 个中 80 个有 xref（32 个为数据/未引用） |

### 13.2 残余未知（诚实清单）

| # | 未知项 | 原因 | 影响 |
|---|---|---|---|
| 1 | **6 条命令的 `type` 字面量 VA** —— `start-teacher` / `multi-config` / `uninstall` / `quit` / `vdi` / `killallproc` | 这 6 个字符串未作为独立项出现在 `.rdata` 字符串表中（Ghidra 数据显示为内联/std::string 临时构造），分派分支存在但精确字面量地址待补 | 低（语义已由处理函数确定） |
| 2 | **128 hex 常量的用途** | 64 字节，无 xref，静态不可判 | 中（可能是密钥/指纹） |
| 3 | **`keywords.json` 的消费方** | 字符串存在但无 xref，本版本可能未启用 | 低 |
| 4 | ~~**`cmd1` / `cmd3` 的实际内容**~~ | ✅ **已闭合**：发送方是 `Student.exe!FUN_004a3770`（`0x4A37F8`/`0x4A382C` 两处 `PUSH cmd1/cmd3`），内容由 `FUN_00493a80` 用 `GetUserNameW` 拼出——`cmd1`=`taskkill /F /FI "USERNAME eq <U>" /IM explorer.exe`，`cmd3`=排除 explorer/dwm/`protectPaths` 的批量 `taskkill`。详见 `reports/remotecommand/00_OVERVIEW.md` §C.10 | ~~中~~ 已解释 |
| 5 | **`FUN_00429ba0(msg, 0x65, 0)` 的 `0x65` 含义** | 管道响应后的内部分派，未追 | 低 |
| 6 | **multimedia broker 进程身份** | 管道名 `com.morningcloud.tcloud.multimedia` 属第三方组件，样本中无对应可执行文件 | 中 |
| 7 | ~~**`AntiHelper.dll` 内部实现**~~ | ✅ **已闭合**：见 [`../others/05_ANTIHELPER_REVERSE.md`](../others/05_ANTIHELPER_REVERSE.md)（4 个导出均为 `\\.\mtpcpt_link` IOCTL；驱动侧用 `ObRegisterCallbacks`） | ~~中~~ 已解释 |
| 8 | **`MultiClient.exe` 与 MMPC 的 9030 客户端/服务端关系细节** | 两者都含 9030 客户端代码（`IpProto`/`:: 1`/`127.0.0.1`），需要动态验证谁先 bind | 低 |
| 9 | **`WaitSeconds` 的语义** | 读了但未见明显使用点 | 低 |
| 10 | **MMPC 与 MultiClient 的 9030 共存方式** | ✅ **已闭合**：MMPC 的 9030 是 **UDP**（无 TCP 监听），MultiClient 的 `ws://127.0.0.1:9030` 是 **TCP/WebSocket 客户端**。同一端口号被两种传输层各自使用，**不存在双绑冲突**，也不需要 `SO_REUSEADDR` | ~~中~~ 已解释 |
| 11 | ~~MMPC 的 9030 监听地址是 `0.0.0.0` 还是 `127.0.0.1`~~ | ✅ **已闭合（2026-11-08 实测）**：`UDP 0.0.0.0:9030` + `UDP [::]:9030`，**通配**；且从 LAN 网卡 IP 发出的数据报被接受并执行（`start-teacher` → 拉起 `Teacher.exe`）。静态侧：`FUN_00444ab0()` 返回 `0x17`(AF_INET6)，`FUN_004359e0()` v6 分支地址字段全 0 → `::`。**内网可直连该 SYSTEM 命令总线** | ~~高~~ **已证实（严重）** |

### 13.3 本轮顺带解决的既有未知

| 原未知项（出自 `00_SYSTEM_ARCHITECTURE.md` 与 student/teacher 报告） | 本轮结论 |
|---|---|
| **8045 端口的监听进程** | ✅ **`LissHelper.exe`**（185,856 B，含 `0x1f6d` + 全部 6 条命令字符串）—— 本体已于后续轮次完整逆向，见 [`../others/03_LISSHELPER_REVERSE.md`](../others/03_LISSHELPER_REVERSE.md) |
| **9030 端口的监听进程** | ✅ **`MMPC.exe`**（`FUN_00435230` 硬编码 `0x2346`） |
| **`TeaSide.ini [TeaSide] Flag` 的消费方** | ✅ **`MMPC.exe!FUN_00435230`**（读 Flag 决定 Teacher Side / Student Side） |
| **谁把 `Teacher.exe` / `Student.exe` 拉起到用户桌面** | ✅ **`MMPC.exe`**（`FUN_0043afa0` / `FUN_0043b3a0`） |
| **关机/重启能力（`MmcImplBase!OE_SystemOff`）的实际调用方** | ⚠️ 仍未定位（MMPC 无此调用；`OE_SystemOff` 在样本内无调用方） |

---

## §14 关键函数索引

| VA | 大小 | 名称 | 作用 |
|---|---|---|---|
| `0x42cdd0` | 331 B | `FUN_0042cdd0` | **服务入口**（`StartServiceCtrlDispatcherA`） |
| `0x4268d0` | ~900 B | `FUN_004268d0` | **ServiceMain**（`RegisterServiceCtrlHandlerA`） |
| `0x426300` | 1,461 B | `FUN_00426300` | **Service Handler**（STOP/SHUTDOWN → 发 quit） |
| `0x435230` | 7,187 B | `FUN_00435230` | **服务主体 / UDP 9030 服务端（实测校正）** |
| `0x439ab0` | 777 B | `FUN_00439ab0` | **9030 数据报接收回调（实测校正）** → 分派 |
| `0x438b70` | **28,502 B** | `FUN_00438b70` | **19 条命令分派器** |
| `0x426c40` | 2,779 B | `FUN_00426c40` | 9030 **客户端**（`IpProto` 选 v4/v6） |
| `0x43afa0` | 4,380 B | `FUN_0043afa0` | **启动到用户桌面**（`winsta0\default`） |
| `0x43b510` | 3,955 B | `FUN_0043b510` | **启动到 winlogon 桌面** |
| `0x43b3a0` | 1,670 B | `FUN_0043b3a0` | 简化版启动（explorer 令牌） |
| `0x43a7b0` | 890 B | `FUN_0043a7b0` | **Open AntiFunc**（自我保护） |
| `0x437d10` | 955 B | `FUN_00437d10` | Close AntiFunc |
| `0x437a40` | 1,114 B | `FUN_00437a40` | `AntiHelper!AddProcessPid` |
| `0x437f80` | 1,114 B | `FUN_00437f80` | `AntiHelper!DelProcessPid` |
| `0x43ae20` | 1,120 B | `FUN_0043ae20` | `AntiHelper!SetProtectDirectory` |
| `0x43a9f0` | 1,093 B | `FUN_0043a9f0` | `AntiHelper!ResetProtectDirectory` |
| `0x43a010` | 7,530 B | `FUN_0043a010` | **写并执行 `kill1.bat`/`kill3.bat`** |
| `0x406230` | 4,023 B | `FUN_00406230` | **防火墙规则删除**（读 `add.map`，`MMC_` 前缀） |
| `0x4059c0` | 1,242 B | `FUN_004059c0` | COM `INetFwPolicy2` 删单条规则 |
| `0x406580` | 282 B | `FUN_00406580` | `CoCreateInstance(INetFwPolicy2)` |
| `0x43c460` | 704 B | `FUN_0043c460` | 写 `HKLM\SOFTWARE\OCloud\Broadcasting` |
| `0x43a660` | 1,808 B | `FUN_0043a660` | **发 UDP `oseasy.mmc.udp`** |
| `0x43c060` | 5,261 B | `FUN_0043c060` | **命名管道客户端**（multimedia broker） |
| `0x43ab20` | 2,221 B | `FUN_0043ab20` | 构造 multimedia JSON 并调用管道 |
| `0x439b60` | 1,024 B | `FUN_00439b60` | 探测 multimedia 管道是否可用 |
| `0x4383d0` | 1,130 B | `FUN_004383d0` | 设置 `SSLKEYLOGFILE`（注册表检查） |
| `0x43aee0` | 1,293 B | `FUN_0043aee0` | 设置 `SSLKEYLOGFILE` |
| `0x43ac80` | 1,505 B | `FUN_0043ac80` | `SetLissSslKey` 写 `sslkey.log` |
| `0x437df0` | 1,732 B | `FUN_00437df0` | 学生端登录钩子（拉起 `Student.exe`） |
| `0x437bb0` | 1,365 B | `FUN_00437bb0` | 杀 `LOGONUI.EXE` |
| `0x437ae0` | 1,224 B | `FUN_00437ae0` | 启动 `DeviceControl_x86/x64.exe` |
| `0x43b930` | 1,052 B | `FUN_0043b930` | `start-teacher`：Flag=1 + 启动 `Teacher.exe` |
| `0x4267a0` | 2,776 B | `FUN_004267a0` | 探测 `%c:\MmcFtp`（盘符 `I..C`） |
| `0x415190` | 4,500 B | `FUN_00415190` | Boost.Log 初始化（`log.txt`） |

---

## §15 在整体架构中的位置（更新版）

```
┌──────────────────────────────────────────────────────────────────────┐
│  SCM (Service Control Manager)                                        │
│     sc create MMPC binpath=MMPC.exe start=auto   ← InstallServer.exe  │
└───────────────────────────┬──────────────────────────────────────────┘
                            │ StartServiceCtrlDispatcherA("MMPC")
┌───────────────────────────▼──────────────────────────────────────────┐
│  MMPC.exe  (551 KB, 4,434 fn)   Session 0 / SYSTEM                    │
│  ├─ TeaSide.ini: Flag → Teacher Side / Student Side                   │
│  ├─ UDP 9030  ← 19 条 JSON 命令（数据报, FUN_00438b70）               │
│  │    npd-auto / quit-daemon / daemon / multi-config / vdi / quit /    │
│  │    uninstall / start-teacher / killallproc / set-teaAndStu-ip /     │
│  │    start-multiclient / regedit-broadcast / desktop-type /           │
│  │    terminal-mac / idv-terminal-mac / set-time /                     │
│  │    kill-deviceControl / kill-student / start-lissNet                │
│  ├─ 跨会话启动: WTSQueryUserToken → SetTokenInformation(TokenSessionId)│
│  │    → CreateProcessAsUserW(winsta0\default | winsta0\winlogon)       │
│  ├─ AntiHelper.dll: Add/DelProcessPid, Set/ResetProtectDirectory       │
│  ├─ INetFwPolicy2: 删 MMC_* 防火墙规则 (add.map)                       │
│  ├─ HKLM\SOFTWARE\OCloud\Broadcasting                                  │
│  ├─ UDP {"vender_id":"oseasy.mmc.udp", ...}                            │
│  ├─ 管道 \\.\Global\com.morningcloud.tcloud.multimedia (multimedia)    │
│  └─ LISSClientSDK.dll (7 导出) + LISSNetInfoSniffer.exe               │
└──────────────────────────────────────────────────────────────────────┘
                            │ 拉起
        ┌───────────────────┼────────────────────┬─────────────────┐
        ▼                   ▼                    ▼                 ▼
  Teacher.exe        MultiClient.exe       Student.exe      DeviceControl_x*.exe
  (winsta0\default)  (winsta0\winlogon)   (explorer token)  LISSNetInfoSniffer.exe
```

### 15.1 三个 RPC 端点（已全部定位）

| 端口 | 进程 | 命令数 | 用途 |
|---|---|---|---|
| **9030 (UDP)** | **`MMPC.exe`** | **19** | 系统级：桌面启动 / 进程生命周期 / 时间 / 防火墙 / DeviceControl / LISS 嗅探 |
| **8045**（**UDP**） | **`LissHelper.exe`**（`bind [::]:8045`，无 listen/accept） | 6 | LISS 策略：`can-broadcast` / `check-liss-sdk` / `send-broadcast-type` / `start-lissNet` / `stop-device-control` / `support-use-device-control` |
| （本地 RPC） | `MultiClient.exe` | 6 | `Student.exe`→`MultiClient` 的二进制命令（`[cmd][f1][f2][len][data]`） |

> **注意**：`start-lissNet` **同时存在于 9030（MMPC，UDP）与 8045（LissHelper，UDP）**，
> 且 payload 都是 `{ip, mac, filepath}`，两者都会在 SDK 缺失时启动 `LISSNetInfoSniffer.exe`。
> 原因是 `initLissHelper` 这段 LISS 封装代码被**静态链接进 7 个二进制**（MMPC / LissHelper /
> MultiClient / StudentLogic / MainLogic / Teacher / DeviceControl_x86），区别只在谁把它暴露成 RPC。
>
> **后续修订（LissHelper 已完整逆向）**：8045 是 **UDP**（此前按 TCP 理解有误），协议为
> 裸 JSON 请求 + 纯文本 `success`/`failed` 响应，且 `send-broadcast-type`、`start-lissNet` **不回包**。
> 详见 [`../others/03_LISSHELPER_REVERSE.md`](../others/03_LISSHELPER_REVERSE.md)。

### 15.2 安全边界总结

| 项 | 观察 |
|---|---|
| 9030 认证 | **无**。**UDP 数据报**，`type` 字段即命令，**不校验来源地址**、不校验 `vender_id`（`vender_id` 只是 MMPC 自己发包时填的标记）。任何本机/内网主机都能发 |
| 9030 绑定地址 | ✅ **已实测**：`UDP 0.0.0.0:9030` + `UDP [::]:9030`（通配），**内网可直连**；实测从 LAN IP 发包即执行 |
| 提权面 | 服务为 `SYSTEM`；`multi-config` 命令的 `exePath` 字段 → **任意路径以登录用户身份执行** |
| 反杀面 | `AntiHelper.dll` 保护 MMPC 自身与安装目录；`kill1/3.bat` 可执行任意批处理 |
| 防火墙面 | `add.map` + `MMC_` 前缀可枚举/删除管控规则 |
| TLS 面 | 三处重复设置 `SSLKEYLOGFILE` → 全系统 TLS 主密钥落盘到 `C:\ProgramData\LISSClient\sslkey.log` |
| 管道面 | `Global\` 命名管道跨会话可见，无 ACL 描述符（`lpSecurityAttributes=NULL`） |

> **这是设计上的信任边界**：整套系统假设运行在受控机房内网。
> 9030 无认证这一点，意味着**任何能连到该端口的进程都能让 SYSTEM 服务替它启动任意程序**。

---

## §16 方法论备注

### 16.1 Ghidra 对长 strcmp 链的渲染缺陷

19 级 `else if (strcmp(type, "..."))` 链被渲染成嵌套 if，且分支极性混用（`=='\0'` 与 `!='\0'`）。本次采用**三路交叉验证**规避：

1. 字符串 xref 地址单调性
2. 处理函数独有语义（`SetLocalTime`、`LISSNetInfoSniffer.exe`、`non-vdi`）
3. 全局调用图（每个处理函数的唯一调用者）

### 16.2 函数指针注册导致「零调用者」

`FUN_00437df0` / `FUN_00437bb0` / `FUN_0043c060` 等在首次搜索时显示**零调用者**，原因是它们通过
`FUN_00430470(handler_slot, FUN_xxxxxxxx)`（Boost.Asio 异步处理器绑定）注册，不是直接 `call`。
**必须同时搜索「作为参数出现的函数地址」，不能只搜 `FUN_xxx(` 形式。**

### 16.3 复用工具

本轮新增/复用的工具：

| 工具 | 用途 |
|---|---|
| `tools/rea/enum_procs2.py` | 递归前缀切分枚举过程（4,824 个，768 次调用） |
| `tools/rea/bulk_decompile2.py` | 容错批量反编译（4,434/4,434，0 失败，141.6 s） |
| `tools/rea/bulk_xrefs.py` | 批量解析字符串 xref（112 个，0 失败，34.6 s） |
| `tools/rea/pc2.py` | 伪代码查询（show/grep/stats/calls） |
| `tools/rea/peinfo.py` | PE 解析（导出序号基址 bug 已修） |
