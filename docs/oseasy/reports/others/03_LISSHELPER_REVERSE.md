# LissHelper 二进制分析

> 分析工具：REA 6.7.0 (MCP) + Ghidra 12.1.3 headless（`/opt/ghidra-host/ghidra` + JDK21）
> 分析方式：全量导入 → 1,092 个本地函数 100% 反编译 → 字符串/导入表/调用点三路交叉 → 反汇编（objdump）核对常量与 ABI
> 本文所有结论均基于静态证据；标注为「推断」的条目在文中单独说明。

---

## §0 结论速览

**`LissHelper.exe` 是 LISS（课堂管控/策略）SDK 的"用户态代理服务"。它只做一件事：在 UDP 8045 上接收 JSON 请求，把请求翻译成 `LISSClientSDK.dll` 的调用，或拉起 LISS 网络嗅探子进程。**

一句话定性：

> 它是教学软件与「LISS 客户端 SDK」之间的**单进程代理 + 免授权 RPC 端点**：`MultiClient.exe` 和 `StudentLogic.dll` 通过 `127.0.0.1:8045` 的 **UDP 数据报**问它"能不能广播 / 该用哪种广播 / 是否支持设备管控 / 启停管控 / 开始 LISS 网络监控"，它替调用方持有 SDK 实例并回一个 `success`/`failed` 字符串。

### 0.1 关键特征

| 特征 | 证据 |
|---|---|
| **只有 UDP，没有 TCP** | WS2_32 导入中**完全没有** `listen`/`accept`/`connect`/`select` 的痕迹（按名与按序号都没有）；只有 `bind`、`WSARecvFrom`、`WSASendTo`、`WSASend`、`WSASocketW` |
| **端口 8045** | `0x00409be6: push 0x1f6d` → IAT `0x42229c`（WS2_32 `#9` = `htons`）→ 存入 endpoint 端口字段 → 随后 `bind` |
| **IPv6 通配绑定** | endpoint 的 family 字段被硬写为 `0x17`（=23=`AF_INET6`），地址区全 0 → `[::]:8045` |
| **协议是裸 JSON 文本** | 请求：`{"type":"..."}`；响应：**纯文本** `success` / `failed`（7 / 6 字节），不是 JSON |
| **只有 6 条命令** | `support-use-device-control` / `send-broadcast-type` / `can-broadcast` / `check-liss-sdk` / `stop-device-control` / `start-lissNet` |
| **无鉴权、无会话** | 没有 token / 签名 / `msg_id` / 源地址白名单；任何能发一分组到 8045 的进程都可驱动它 |
| **动态加载 LISS SDK** | 读 `HKLM\SOFTWARE\LISSClient\liss\InstallPath` → `+ sdk\x86\` → `LoadLibraryW("LISSClientSDK.dll")` → 取 7 个导出 |
| **有子进程兜底** | SDK 不存在时，`start-lissNet` 会杀旧 `LISSNetInfoSniffer.exe` 再 `CreateProcessA` 起新的 |
| **无 UI、无服务、无驱动** | 不导入 `USER32`；不改服务；`DeviceIoControl` 只用于**检测目录重解析点**（junction/symlink），不是驱动通信 |
| **清单 asInvoker** | 唯一的资源是 manifest，`requestedExecutionLevel level='asInvoker'` → 以调用者权限运行，不提权 |
| **日志真的会写文件** | `%APPDATA%\Mmc\LissHelper.log`，追加写，超过 2 MiB 先截断 |

### 0.2 一句话回答"它在体系中的位置"

```
MultiClient.exe ─┐                        ┌─ LISSClientSDK.dll ─→ LISS 服务端
                 ├─ UDP 127.0.0.1:8045 ─→ LissHelper.exe ─┤
StudentLogic.dll ┘                        └─ LISSNetInfoSniffer.exe（SDK 缺失时）
                                                     ↑
Student.exe（退出/停止时）── 按进程名强杀 LissHelper.exe（20 个 helper 之一）
MMPC.exe ── 防火墙放行 MMC_LissHelper.exe（add.map）；内含同一份 LISS 模块（start-lissNet）
```

---

## §1 目标身份

| 项 | 值 |
|---|---|
| 文件名 | `LissHelper.exe` |
| 大小 | 185,856 字节 |
| SHA-256 | `f8e504298629d1edb4062b862f21375f3e864fc97a75ac08ee2df4b94cbb7df2` |
| MD5 | `85cd3471e9919187970b74f687edd89e` |
| 格式 | PE32 (i386)，EXE |
| 子系统 | 3（Console）——但**从不写控制台**，实际是静默后台进程 |
| ImageBase | `0x400000` |
| 入口点 | RVA `0x000151d1` → VA **`0x4151d1`**（位于 `FUN_0041504f`，CRT 启动） |
| SizeOfImage | `0x00031000` |
| DllCharacteristics | `0x8140` = `NX_COMPAT`(0x100) + `DYNAMIC_BASE`(0x40) + `TERMINAL_SERVER_AWARE`(0x8000)。**无** `/guard:cf`、无 `FORCE_INTEGRITY` |
| CheckSum | `0`（未填） |
| 导出 | **0 个** |
| 时间戳 | `1700183704` = **2023-11-17 01:15:04 UTC** |
| PDB | `D:\dmt\master\10.9\Output\Release\LissHelper.pdb`（RSDS，GUID `cffc22df1008fc44a6849b219659906e`，age 1） |
| 构建族 | 与 `MMPC.exe` / `MultiClient.exe` / `Student.exe` / `Teacher.exe` 同源（同一 `10.9` 输出目录） |

### 1.1 节表

| 节 | VA | VSize | RawPtr | RawSize | 特征 |
|---|---|---|---|---|---|
| `.text` | `0x00001000` | `0x000206bc` | `0x00000400` | `0x00020800` | `0x60000020` |
| `.rdata` | `0x00022000` | `0x00008a52` | `0x00020c00` | `0x00008c00` | `0x40000040` |
| `.data` | `0x0002b000` | `0x000019f8` | `0x00029800` | `0x00001600` | `0xc0000040` |
| `.rsrc` | `0x0002d000` | `0x000001e0` | `0x0002ae00` | `0x00000200` | `0x40000040` |
| `.reloc` | `0x0002e000` | `0x00002430` | `0x0002b000` | `0x00002600` | `0x42000040` |

> `.data` 段只有 6.6 KB，且其中**大部分是 RTTI 类型名**（`.?AVwin_iocp_io_context@detail@asio@boost@@` 等）。业务全局变量极少（见 §3.3），这与"薄代理"的定位一致。

### 1.2 导入表（9 个 DLL / 224 个函数）

| DLL | 数量 | 说明 |
|---|---|---|
| `KERNEL32.dll` | 69 | 进程/文件/线程/IO 完成端口/时间 |
| `MSVCP140.dll` | 72 | MSVC 2015+ STL（`std::string`/`iostream`/`locale`/`codecvt`） |
| `WS2_32.dll` | 13 | 4 个按名（`WSARecvFrom`/`WSASend`/`WSASendTo`/`WSASocketW`）+ 9 个按序号 |
| `VCRUNTIME140.dll` | 13 | 异常/EH4 |
| `api-ms-win-crt-*` | 51 | UCRT（stdio/string/heap/filesystem/locale/math/runtime） |
| `ADVAPI32.dll` | 3 | `RegOpenKeyExW` / `RegQueryValueExW` / `RegCloseKey` |
| `OLEAUT32.dll` | 3 | 按序号 2/6/9 导入（BSTR：`SysAllocString`/`SysFreeString`/`SysStringLen`），与 DuiLib 传统用法一致 |

**关键缺失（用于定性）**：

- **无 `USER32` / `GDI32` / `SHELL32`** → 没有窗口、没有气泡提示、没有 `ShellExecute`。
- **无 `OLE32`** → 没有 COM，没有防火墙 COM（对比 `MMPC.exe` 有 `INetFwPolicy2`）。
- **无 `IPHLPAPI` / `WININET` / `WINHTTP` / `NSI`** → 不做 DNS/HTTP，也不枚举网卡。
- **无 `PSAPI`** → 进程枚举走 `CreateToolhelp32Snapshot`。
- **WS2_32 里没有 `listen(13)` / `accept(1)` / `connect(4)` / `select(18)` / `recv(16)` / `send(19)`** → **可以断定它不是 TCP 服务器，也不是 TCP 客户端**。

#### 1.2.1 按序号导入的函数还原

Windows 的 `ws2_32.lib` 会把一部分 BSD 风格 API 绑到序号上，因此导入表里出现 `#N` 而不是名字。**序号空间是"按 DLL 独立"的**（`WS2_32` 的 `#9` 与 `OLEAUT32` 的 `#9` 无关），所以下表用 **IAT 槽位**定位到具体 DLL，再按**调用形态**（参数个数/使用位置/返回值用途）反推语义，而不是凭序号猜名字：

| IAT 槽位 | DLL | 序号 | 判定依据（调用形态） | 语义 |
|---|---|---|---|---|
| `0x42229c` | WS2_32 | `#9` | `push 0x1f6d` → 返回值存入 `sockaddr.port`（`0x409be6`→`0x409bfb`→`0x409c07`） | **`htons`** |
| `0x4222a8` | WS2_32 | `#2` | `(sock, addr, addrlen)`，前后夹 `WSASetLastError(0)`/`WSAGetLastError()`（`FUN_0040fdd0`） | **`bind`** |
| `0x4222a4` | WS2_32 | `#3` | `(sock)` | `closesocket` |
| `0x4222a0` | WS2_32 | `#10` | `(sock, cmd, &arg)` | `ioctlsocket` |
| `0x422298` | WS2_32 | `#21` | `(sock, level, optname, buf, len)` | `setsockopt` |
| `0x4222c0` | WS2_32 | `#111` | 每次 socket 系统调用**之后**调用、**无参数**、返回值当 Winsock 错误码比较（如 `0x3e5`=`WSA_IO_PENDING`、`0x2719`、`0x274d` 等 asio 错误映射） | **`WSAGetLastError`** |
| `0x422294` | WS2_32 | `#112` | 系统调用**之前**调用、**单个参数 `0`**、返回值丢弃 | **`WSASetLastError`** |
| `0x4222b0` | WS2_32 | `#115` | 全局引用计数首次 +1 后调用，形如 `(2, &wsadata, ...)` | **`WSAStartup`** |
| `0x4222ac` | WS2_32 | `#116` | 引用计数归零后调用，无参数 | **`WSACleanup`** |
| — | OLEAUT32 | `#2`/`#6`/`#9` | 均在 BSTR/宽字符路径上（`FUN_00409800` 等） | BSTR 分配/释放/取长 |

> **重要**：Ghidra 把不同 DLL 的序号统一渲染成 `Ordinal_9()` 这类名字，因此**不能**用伪代码里的 `Ordinal_9` 去反推 WS2_32 函数名。本报告中所有 socket 语义都严格绑定到上表的具体 IAT 槽位。
>
> 上表 `#111`/`#112`/`#115`/`#116` 的编号与常见"序号表"回忆版本存在出入，但**语义由调用形态唯一确定**（无参取错/单参置错/成对初始化清理），因此以形态为准。

### 1.3 资源

唯一的资源是 **RT_MANIFEST**（`#24 / #1 / #1033`，381 字节）：

```xml
<assembly xmlns='urn:schemas-microsoft-com:asm.v1' manifestVersion='1.0'>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security>
      <requestedPrivileges>
        <requestedExecutionLevel level='asInvoker' uiAccess='false' />
      </requestedPrivileges>
    </security>
  </trustInfo>
</assembly>
```

**没有 VERSIONINFO、没有图标、没有 STRINGTABLE、没有兼容性/DPI 声明。** 这意味着：

- 它不是服务（没有 `SERVICE_*` 痕迹，也没有 `sc create` 相关字符串）；
- 它按调用者身份运行，不做 UAC 提权；
- 它是一个"被别的进程点起来的工具型 exe"。

---

## §2 分析管线、覆盖度与工具链

| 步骤 | 做法 | 结果 |
|---|---|---|
| 导入 | `rea_daemon.py` 常驻会话 + `open_binary` | 导入 + 自动分析 **139 s** |
| 函数枚举 | `enum_procs2.py`（按名字前缀递归切分 `search_procedures`） | **1,312** 个 procedure（1,092 本地 + 220 导入） |
| 反编译 | `bulk_decompile2.py` 批量 25/次 | **1,092 / 1,092 成功，0 失败**，总伪代码 **822,198 字节**，中位数 **272 字节** |
| 字符串 | 自写 ASCII(≥5) + UTF-16LE(≥4) 扫描并换算 RVA | **957** 条（943 ASCII + 14 宽字符）；Ghidra 侧报 502 个 string 对象（去重/合并差异） |
| 反汇编 | `objdump -d -M intel` 全量导出到 `/tmp/lh_dis.txt` | 用于核对 `push 0x1f6d`、SDK 调用寄存器、`push` 顺序等 ABI 细节 |
| 交叉验证 | 字符串→xref、导入→调用点、调用图可达性 | 见 §14 / §15 |

### 2.1 函数分布（按 4 KB 段）

| 段 | 函数数 | 主体内容 |
|---|---|---|
| `0x401`–`0x40b` | 276 | Boost.Asio 基础设施（io_context / win_iocp / socket_ops / handlers）+ Boost.Format + 应用工具函数 |
| `0x40c`–`0x40e` | 27 | **应用层核心**（分派器、配置、LISS、日志） |
| `0x40f`–`0x413` | 122 | asio 细节 + `io_context::run` + 应用辅助 |
| `0x414`–`0x415` | 112 | MSVC CRT / SEH / 启动（`FUN_0041504f`、`entry`、`___scrt_*`） |
| `0x416`–`0x41e` | 291 | JsonCpp（`0x4167a0`–`0x41b0xx`）+ STL（locale/iostream/codecvt）+ 文件系统 |
| `0x41f`–`0x421` | 328 | `Unwind@` / `Catch@` 异常表桩 + CRT 杂项 |

命名统计：`Unwind@`/`Catch@` 类异常桩 **363** 个；`std::` 开头的具名函数 12 个；`thunk_` 4 个；其余 713 个为 `FUN_xxxxxxxx`。

### 2.2 调用图可达性

- 从 `FUN_0041504f`（CRT 启动 → `main`）可达 **335** 个函数；
- 从分派器 `FUN_0040c000` 可达 **195** 个函数；
- 有 **645** 个函数没有静态直接调用者 —— 它们是被虚表/函数指针调用的 asio handler、STL 内联实体、CRT 注册回调、`Unwind` 桩。这是 C++/Boost 程序的正常现象，**不代表未分析**（已全部反编译并归类，见 §18）。

---

## §3 启动链与主循环

### 3.1 调用链

```
0x4151d1 (entry)
  └─ FUN_0041504f   CRT 启动：__scrt_initialize_crt / initterm / get_initial_narrow_environment
       └─ FUN_00404cf0   ← 真正的 main
            ├─ FUN_00401ad0           winsock 初始化一次性守卫（静态对象）
            ├─ Ordinal_116 = WSAStartup(2, buf)   （引用计数 DAT_0042c51c 保护）
            ├─ FUN_00414a9d(100)      new io_context（约 100 字节）
            ├─ FUN_00401e70(...)      io_context::impl 构造：VerifyVersionInfoW + CreateIoCompletionPort
            ├─ FUN_004013f0 / FUN_00402f80   service registry 初始化
            ├─ FUN_00409ba0(io_ctx)  ★ LissHelper 对象构造：建 socket、bind 8045、挂接收回调、初始化日志
            ├─ FUN_00403be0(io_ctx)  ★ io_context::run()（阻塞，直到异常/停止）
            ├─ FUN_0040af10(obj)     析构 LissHelper 对象（关 socket / 关日志）
            └─ Ordinal_116 = WSACleanup()
```

### 3.2 `FUN_00404cf0`（main）形态说明

- 它是 `winsock_init` + `io_context` + 业务对象 + `run()` 的**单线程**模型：**没有 `std::thread`、没有第二条 io_context、没有定时器**。
- 退出路径只有两类：`run()` 抛异常（`catch` 后清理），或进程被杀（无 `SetConsoleCtrlHandler`，因为根本没有控制台）。
- `FUN_00415343()` 在 `main` 之后被调用（CRT 的 `__scrt_is_...`/`is_managed_app` 判定），失败则直接 `exit()`。

### 3.3 应用层全局变量（`.data`，全部逐项核实）

| 地址 | 类型 | 语义 | 读写点 |
|---|---|---|---|
| `0x42b024` | `int` | **最近一次广播类型码**（0–12） | 只在 `FUN_0040dcd0` 写；**全程序无读者**（幽灵全局） |
| `0x42b04c` | `std::string` | LISS SDK 目录（`InstallPath + sdk\x86\`） | `FUN_004113b0` 写；`FUN_00421500`（析构）读 |
| `0x42b05c` | `size_t` | **`g_lissPath.size()`**（不是标志位；初值 0，即空串） | `FUN_004113b0` 读；`FUN_00402a30`/`FUN_0040b2a0` 写 |
| `0x42b060` | `size_t` | **`g_lissPath.capacity()`**（初值 `0xf`，SSO 内联容量） | 同上 |
| `0x42c51c` | `int` | winsock 引用计数 | `FUN_00404cf0` |
| `0x42c539` | `char` | **x64/x86 选择标志** | 只有 1 处**读**（`0x411566`），**全二进制无任何写点** → 恒为 0（见 §7.3） |
| `0x42c53c` | `HMODULE` | `LISSClientSDK.dll` 句柄 | `FUN_004113b0` |
| `0x42c540` | 函数指针 | `LISS_SDK_SendBroadcastTypeInternal` | 同上 |
| `0x42c544` | 函数指针 | `LISS_SDK_IsLoginUiGoingToShow(WORD*)` | 同上 |
| `0x42c548` | 函数指针 | `LISS_SDK_InitIntance` | 同上（取到后立即调用） |
| `0x42c54c` | 函数指针 | `LISS_SDK_FreeIntance` | 同上（**本程序从不调用**） |
| `0x42c550` | 函数指针 | `LISS_SDK_IsSupportMMCStrategy` | 同上 |
| `0x42c554` | 函数指针 | `LISS_SDK_SendMMCStopStrategy` | 同上 |
| `0x42c558` | 函数指针 | `LISS_SDK_SendMMCMonitorKeywordFilePath` | 同上 |
| `0x42c578` | 复合对象 | **配置 + 日志**合并对象（见 §10/§11） | 多处 |
| `0x42c5a0` | `std::string` | 日志/配置基名 = **`"LissHelper"`** | `FUN_00409ba0` 唯一写点 |

> `0x42c578 + 0x28` 恰好等于 `0x42c5a0`，这解释了为什么 Ghidra 把同一个 `std::string` 分别渲染成 `DAT_0042c5a0`（SSO 缓冲区地址）与「`this+0x28`」（结构体偏移）。本报告统一按 `0x42c578+0x28` 理解。
>
> **`std::string` 布局（MSVC，32 位）**：`+0x00` 内联缓冲/堆指针、`+0x10` `size()`、`+0x14` `capacity()`。
> 因此 `0x42b04c`/`0x42b05c`/`0x42b060` 是**同一个 `std::string` 的三个字段**，而不是三个独立变量：
> `0x42b04c` = 缓冲区，`0x42b05c` = 长度，`0x42b060` = 容量。

---

## §4 网络端点：UDP / 8045

### 4.1 决定性证据链

1. **端口常量**（`0x00409be6`，反汇编原文）：
   ```asm
   409bdb: be 17 00 00 00        mov    esi,0x17          ; AF_INET6 (23)
   409be0: 89 38                 mov    [eax],edi
   409be2: 0f 11 40 04           movups [eax+4],xmm0      ; 端口/地址清零
   409be6: 68 6d 1f 00 00        push   0x1f6d           ; ★ 8045
   409beb: 66 0f d6 40 14        movq   [eax+0x14],xmm0
   409bf7: 66 89 70 04           mov    [eax+4],si       ; endpoint.family = 0x17
   409bfb: ff 15 9c 22 42 00     call   ds:0x42229c      ; htons(8045)
   409c07: 66 89 42 06           mov    [edx+6],ax       ; endpoint.port = htons(8045)
   ```

2. **bind**：`FUN_00409ba0` 随后调用 `FUN_0040fdd0(socket, &endpoint, addrlen, ec)`，其内部就是
   `WSASetLastError(0)` → `bind(sock, addr, len)` → `WSAGetLastError()`。
   `addrlen` 由 family 决定：v4→`0x10`，v6→`0x1c`（本程序走 `0x1c`）。

3. **接收**：`FUN_00406ed0` 内部调用 `WSARecvFrom(sock, &wsabuf, 1, &bytes, &flags, from_addr, &overlapped)` —— 这是 asio 的 `async_receive_from`。

4. **发送**：`FUN_004070b0` 内部 `WSASendTo(sock, &wsabuf, 1, &sent, 0, to_addr, addrlen, &overlapped)`。

5. **没有服务端 TCP 原语**：导入表既无 `listen` 也无 `accept`，全程序无 `SOCK_STREAM` 常量。

**结论：`LissHelper.exe` = UDP 服务器，绑定 `[::]:8045`（IPv6 通配，地址字段全 0）。**

> 这修正了本项目早期"8045 是 TCP 服务"的假设。`MultiClient.exe`（2 处 `push 0x1f6d`）与 `StudentLogic.dll`（6 处）都是**UDP 数据报发送方**。

### 4.2 收包循环（`FUN_0040ca40`，即 `async_receive_from` 完成回调）

```c
void handler(obj, error_code *ec, size_t n) {
    if (*ec == 0 && (unsigned)(n - 1) < 0x3ff) {      // 只接受 1..1022 字节
        ((char*)obj)[0x88 + n] = 0;                    // 手工 NUL 结尾
        std::string msg(obj+0x88);                     // ← 按 strlen 复制
        FUN_0040c000(obj, msg);                        // ★ 分派
    }
    // 无论成功/失败，立即重新挂接收
    wsabuf = { obj+0x88, 0x400 };                      // 单缓冲区 1024 字节，复用
    async_receive_from(sock, wsabuf, obj+0x20 /*from*/, handler);
}
```

推论（**确定的静态事实**）：

| 事实 | 依据 |
|---|---|
| 缓冲区是**单个 1024 字节**，位于对象 `+0x88`，全生命周期复用 | 上述代码 + `0x40ca40` 重挂 |
| 数据报长度 ≥1023 字节被**静默丢弃**（既不回包也不记日志） | `n-1 < 0x3ff` 判据 |
| 载荷被当作 **C 字符串**处理（遇第一个 `\0` 截断） | 手工写 `\0` 后用 `strlen` 构造 `std::string` |
| 处理是**串行**的：先分派、后重挂 —— 分派期间新到的数据报只能由内核缓冲 | 回调顺序 |
| 源地址被保存在对象 `+0x20`，回包就是发给它 | `+0x20` 作为 `from` 输出参数、又作为 `send_to` 目标 |
| 没有并发保护：`this+0x88` 缓冲与 `this+0x20` 源地址都是单例 | 单 io_context 单线程 |

### 4.3 套接字选项

`setsockopt`（`#21`）只在 asio 的 `socket_ops::setsockopt` 包装里出现（`FUN_00410350` / `FUN_00413ae0`），应用层**没有**任何 `setsockopt` 调用点：

- 未设置 `IPV6_V6ONLY`；
- 未设置 `SO_REUSEADDR` / `SO_RCVBUF` / 超时。

因此 IPv4 客户端（`MultiClient` / `StudentLogic` 都用 `127.0.0.1`）能否触达该 socket，取决于 Windows 对 **AF_INET6 通配绑定** 的 `IPV6_V6ONLY` 默认值（Vista 之后默认双栈，即接受 IPv4 映射流量）。**这一点属于平台行为推断，静态证据只能证明"未显式关闭/开启"**，已列入 §18 待验证项。

---

## §5 协议与分派器

### 5.1 请求格式

```json
{"type":"<命令名>", ...命令参数...}
```

解析路径（`FUN_0040c000` 开头）：

```c
Json::Value  root;   FUN_00416cc0(&root, 0);
Json::Reader reader; FUN_004187b0(&reader);
if (!FUN_0041a050(&reader, &msg, &root, 1))        goto done;   // JSON 解析失败 → 静默丢弃
if (!FUN_00417c30(&root, "type"))                  goto done;   // 缺 type      → 静默丢弃
if (!FUN_00417c70(FUN_004174b0(&root,"type")))     goto done;   // type 非字符串 → 静默丢弃
std::string type = FUN_004177a0(FUN_004174b0(&root,"type"));
log_info("[LissHelper] type:%s", type);
```

- **不校验任何其它字段**；缺失字段按 JsonCpp 默认值（`null` → `asBool()` 返回 `false`，`asString()` 返回 `""`）。
- **没有 `msg_id` / `token` / 版本号** → 无会话概念，无重放保护。
- 命令匹配用 `FUN_00406c60(buf, len, literal, litlen)`（**先比长度、再比较内容**的定长比较），因此 `{"type":"can-broadcast "}`（尾随空格）不会命中。

### 5.2 响应格式

响应是**纯文本 token**，不是 JSON：

| 命令 | 响应载荷 | 长度 |
|---|---|---|
| `can-broadcast` | `success` 或 `failed` | 7 / 6 |
| `check-liss-sdk` | `success` 或 `failed` | 7 / 6 |
| `support-use-device-control` | `success` 或 `failed` | 7 / 6 |
| `stop-device-control` | 恒为 `success` | 7 |
| `send-broadcast-type` | **不回包** | — |
| `start-lissNet` | **不回包** | — |

发送路径：`FUN_00407080(sock, resp_string, &from_addr, &bytes)` → `FUN_004070b0` → `WSASendTo`，目标正是本数据报的源地址。

> **调用方必须自己维护超时**：`can-broadcast`/`check-liss-sdk`/`support-use-device-control`/`stop-device-control` 有回包，`send-broadcast-type` 与 `start-lissNet` **没有**。`MultiClient.exe` 的发送器 `FUN_0041b200` 内含 `select`+`recvfrom` 的等回包逻辑（超时时长未逐字节确认），如果它对无回包命令也走同一路径，就会白等到超时。

---

## §6 六条命令逐一分析

### 6.0 一览

| # | `type` | 参数 | 前置 | 回复 | 核心调用 |
|---|---|---|---|---|---|
| 1 | `support-use-device-control` | `process`,`device`,`network`,`networktraffic`（bool） | 确保 SDK | **无 SDK：success（fail-open）**；有 SDK：`ret==0 && support!=0` 才 success | `LISS_SDK_IsSupportMMCStrategy` |
| 2 | `send-broadcast-type` | `broadcasttype`(str), `start`(bool) | 确保 SDK | 无 | `LISS_SDK_SendBroadcastTypeInternal(code)` |
| 3 | `can-broadcast` | 无 | 确保 SDK | success/failed | `LISS_SDK_IsLoginUiGoingToShow(&show)`（最多 10 轮） |
| 4 | `check-liss-sdk` | 无 | — | success/failed | 仅 `FUN_004113b0()`（加载/探测） |
| 5 | `stop-device-control` | `stopnetworktraffic`,`stopnetwork`,`stopdevice`,`stopprocess`（bool） | 确保 SDK | 恒 success | `LISS_SDK_SendMMCStopStrategy` |
| 6 | `start-lissNet` | `ip`(str), `mac`(str), `filepath`(str) | 确保 SDK | 无 | SDK：`SendMMCMonitorKeywordFilePath`；无 SDK：杀+起 `LISSNetInfoSniffer.exe` |

### 6.1 `support-use-device-control` → `FUN_0040df20`

```c
uint FUN_0040df20(bool process, bool device, bool network, bool traffic) {
    FUN_004113b0();                                     // 确保 SDK
    log_info("[SupportUseDeviceControl] process:%d device:%d network:%d traffic%d", ...);
    if (p_IsSupportMMCStrategy == NULL || p_SendMMCStopStrategy == NULL) {
        log_info("[SupportUseDeviceControl] No LissSDK");
        /* ⚠ 注意：此处没有 return FALSE —— 控制流落到函数末尾的 return 1 */
    } else {
        int ret = p_IsSupportMMCStrategy(process, device, network, traffic, &support);
        log_info("[SupportUseDeviceControl] ret:%d support:%d", ret, support);
        if (ret != 0 || support == 0) return FALSE;     // → "failed"
    }
    return TRUE;                                        // 无 SDK 时也在此返回 → "success"
}
```

**ABI（由 `0x40dfce`–`0x40dfe4` 的 push 顺序确定，cdecl 从右向左）**：

```c
int LISS_SDK_IsSupportMMCStrategy(BOOL process, BOOL device, BOOL network, BOOL traffic, BOOL *support);
```

- 注意判定条件需要 `ret == 0 且 support != 0`，**两个条件都满足才算成功**。
- 由于同时要求 `p_SendMMCStopStrategy != NULL`（一个本次用不到的指针），只要 SDK 里缺这一个导出，本命令就会永远 `failed`。

### 6.2 `send-broadcast-type` → `FUN_0040dcd0`

```c
void FUN_0040dcd0(std::string broadcasttype, bool start) {
    FUN_004113b0();
    log_info("[MMPCSendBroadcastType] type:%s start:%d", broadcasttype, start);
    int code;
    if      (type == "pmgb-full")   code = start ? 0  : 6;
    else if (type == "pmgb-window") code = start ? 2  : 8;
    else if (type == "pmgb-rect")   code = start ? 1  : 7;
    else if (type == "yygb")        code = start ? 3  : 9;
    else if (type == "xsys")        code = start ? 4  : 10;
    else if (type == "hpsj")        code = start ? 5  : 11;
    else if (type == "closeall")    code = 12;
    else { /* 未匹配：不改 code（沿用上一次 DAT_0042b024 的值！） */ }
    DAT_0042b024 = code;
    if (p_SendBroadcastTypeInternal) p_SendBroadcastTypeInternal(code);   // 单参数
}
```

**ABI**：`void LISS_SDK_SendBroadcastTypeInternal(int typeCode);`（`0x40dec9` 只 `push ecx` 一个参数）。

**注意**：`DAT_0042b024` 是"上一次的码"的暂存，未匹配的 `broadcasttype` 会**把上一次的码再发一遍**（`if/else if` 链未命中时不赋值，直接复用全局）。完整编码表见 §8。

`DAT_0042b024` 全程序无读者 → 这个全局只是"最近一次播过的类型"的旁路记录，不复位、不持久化。

### 6.3 `can-broadcast` → `FUN_0040db20`

反汇编（`0x40db20`–`0x40dccc`）逐条还原后的真实控制流：

```c
BOOL canBroadcast(void) {                 // 返回 TRUE = 允许广播（→ 回 "success"）
    FUN_004113b0();                       // 确保 SDK
    int  ret   = 0;                        // esi
    WORD show  = 0;                        // [ebp-0x10]（4 字节槽，按 16 位读取）
    for (int i = 0; ; ) {                  // edi = 迭代计数
        if (p_IsLoginUiGoingToShow == NULL) return TRUE;     // 0x40db5e
        if (i >= 10)                        return TRUE;     // 0x40db67 重试耗尽 → 放行
        i++;
        if (ret == 0)                                       // 只在 ret==0 时问第一次
            ret = p_IsLoginUiGoingToShow(&show);            // 0x40db72: push &show
        log_info("[CanBroadcast %d] ret:%d show:%d", i, ret, show);   // 0x40db7d
        if (ret == 0) return (show != 0);                   // 0x40dcb4: cmp word[ebp-0x10],0 / setne
        if (ret != 1) return TRUE;                          // 0x40dc7d: 其它值一律放行
        ret = p_IsLoginUiGoingToShow(&show);                // ret==1 → 立即再问一次（0x40dc83）
        if (p_IsLoginUiGoingToShow == NULL) return TRUE;    // 0x40dc93
    }
}
```

**ABI（与常见猜测不同，须知）**：

```c
int LISS_SDK_IsLoginUiGoingToShow(WORD *show);   // 带 out 参数；实现以 4 字节槽 + 16 位读取
```

- 第一轮进入时 `ret` 已为 0，因此**每轮最多调用 SDK 两次**（`ret==1` 时立刻追问一次），`i` 上限 10 → **最多约 11 次调用**。
- `ret==0` 是唯一"有结论"的返回：此时**能否广播完全由 out 参数 `show` 决定**（`show != 0` → 允许）。
- `ret==1` 视为"状态未定"→ 重试；其它值、SDK 缺失、迭代耗尽 → **一律返回 TRUE（放行）**。
- 全程**没有 `Sleep`/`WaitForSingleObject`**，是纯忙轮询；若 SDK 连续返回 1，会在极短时间内打满 CPU 一小段。

**语义标注**：`ret` 的 0/1 语义（"有结论/请稍后再问"）由控制流唯一确定；而 `show` 的**业务含义**（登录界面是否将显示）属于对导出名的推断——`show != 0` 反而表示"允许广播"，说明它很可能表示"登录界面已经处理完毕/不再阻塞"，具体以 SDK 实现为准（见 §18 U4）。

### 6.4 `check-liss-sdk`

只有一句 `FUN_004113b0()`，按返回值给 `success`/`failed`。它等价于"**懒加载 + 探测导出是否齐全**"——用于上层在启动时确认 LISS 环境是否可用。

### 6.5 `stop-device-control` → 分派器内联 + SDK

```c
// 参数读取顺序（0x40c3cb–0x40c3e8）：
stopprocess        = json["stopprocess"].asBool();          // 存 bl
stopnetwork        = json["stopnetwork"].asBool();          // 存 bh
stopdevice         = json["stopdevice"].asBool();           // 存 [ebp-0x33e]
stopnetworktraffic = json["stopnetworktraffic"].asBool();   // 存 [ebp-0x33d]

FUN_004113b0();
if (p_SendMMCStopStrategy == NULL) {
    log_info("[StopDeviceControl] No LissSDK");
} else {
    log_info("[StopDeviceControl] %d:%d:%d:%d", stopprocess, stopdevice, stopnetwork, stopnetworktraffic);
    p_SendMMCStopStrategy(stopprocess, stopdevice, stopnetwork, stopnetworktraffic);   // 4 个 bool
}
// 无论 SDK 是否可用，一律回 "success"
```

**ABI**：`void LISS_SDK_SendMMCStopStrategy(BOOL stopprocess, BOOL stopdevice, BOOL stopnetwork, BOOL stopnetworktraffic);`

> 与 `IsSupportMMCStrategy` 的 `(process, device, network, traffic)` 顺序**一致且镜像**，这是通过两个调用点的 `movzx`/`push` 序列逐条对齐得出的（`0x40c4a6`–`0x40c4b7` 与 `0x40dfd1`–`0x40dfe4`）。
>
> **"恒回 success"是刻意的**：停止管控必须幂等，不能因为 SDK 缺失就报告失败。

### 6.6 `start-lissNet` → 双路径（详见 §9）

```json
{"type":"start-lissNet","ip":"192.168.1.10","mac":"00-11-22-33-44-55","filepath":"C:\\x\\keywords.json"}
```

- **SDK 可用** → `LISS_SDK_SendMMCMonitorKeywordFilePath(filepath, filepath_len)`，日志 `[SendKeywordFilepath] Filepath:%s`；**不拉子进程**。
- **SDK 不可用** → ① 用 Toolhelp32 遍历找 `LISSNetInfoSniffer.exe` 并 `TerminateProcess`；② 拼命令行 `"<exe目录>\x86\LISSNetInfoSniffer.exe \"<ip>\" \"<mac>\" \"<filepath>\""`；③ `CreateProcessA`（`STARTF_USESHOWWINDOW`, `wShowWindow=0`）。

---

## §7 LISS SDK 集成（`FUN_004113b0`）

### 7.1 加载流程

```c
void initLissHelper(void) {           // 每次命令前都会被无条件调用（幂等）
    if (g_lissPath.size() == 0) {     // ★ 用「路径是否为空」代替独立的初始化标志（0x42b05c 是 size 字段）
        HKEY hk; DWORD type = REG_SZ, cb = 0x200 /*512 宽字符*/;
        WCHAR path[256];
        if (RegOpenKeyExW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\LISSClient\\liss", 0, 0x101 /* KEY_QUERY_VALUE(0x1) | KEY_WOW64_64KEY(0x100) */, &hk) == 0
            && RegQueryValueExW(hk, L"InstallPath", 0, &type, (BYTE*)path, &cb) == 0) {
            utf8 = WideCharToMultiByte(CP_UTF8, ...);
            g_lissPath = utf8;         // DAT_0042b04c
        }
        RegCloseKey(hk);
        g_lissPath += (DAT_0042c539 ? "sdk\\x64\\" : "sdk\\x86\\");   // ★ 恒定走 x86 分支
        log_info("[initLissHelper] lissPath:%s", g_lissPath);
    }
    if (DAT_0042c53c == NULL) {                       // 只 LoadLibrary 一次
        GetCurrentDirectoryW(0x104, save);
        SetCurrentDirectoryA(g_lissPath);             // ★ 切 cwd，让依赖 DLL 能被找到
        DAT_0042c53c = LoadLibraryW(L"LISSClientSDK.dll");
        SetCurrentDirectoryW(save);                   // 立刻恢复
        if (!DAT_0042c53c) { log_info("[initLissHelper] hMod failed[%d]!", GetLastError()); return; }
        log_info("[initLissHelper] hMod SUCCESS");
        p_InitIntance = GetProcAddress(h, "LISS_SDK_InitIntance");
        if (p_InitIntance) p_InitIntance();           // 立即初始化 SDK
        p_FreeIntance      = GetProcAddress(h, "LISS_SDK_FreeIntance");
        p_IsLoginUiShowing = GetProcAddress(h, "LISS_SDK_IsLoginUiGoingToShow");
        p_SendBroadcast    = GetProcAddress(h, "LISS_SDK_SendBroadcastTypeInternal");
        p_IsSupportMMC     = GetProcAddress(h, "LISS_SDK_IsSupportMMCStrategy");
        p_SendMMCStop      = GetProcAddress(h, "LISS_SDK_SendMMCStopStrategy");
        p_SendKeywordPath  = GetProcAddress(h, "LISS_SDK_SendMMCMonitorKeywordFilePath");
    }
}
```

### 7.2 七个导出的使用情况

| 导出 | 取回 | 本程序是否调用 | 调用点 |
|---|---|---|---|
| `LISS_SDK_InitIntance` |  支持  |  加载后立即调用一次 | `0x4116xx` |
| `LISS_SDK_FreeIntance` |  支持  |  **从不调用**（无卸载/清理路径） | — |
| `LISS_SDK_IsLoginUiGoingToShow` |  支持  |  `can-broadcast`（带 `WORD*` out 参数） | `FUN_0040db20` |
| `LISS_SDK_SendBroadcastTypeInternal` |  支持  |  `send-broadcast-type` | `FUN_0040dcd0` |
| `LISS_SDK_IsSupportMMCStrategy` |  支持  |  `support-use-device-control` | `FUN_0040df20` |
| `LISS_SDK_SendMMCStopStrategy` |  支持  |  `stop-device-control` | `FUN_0040c000` 内联 |
| `LISS_SDK_SendMMCMonitorKeywordFilePath` |  支持  |  `start-lissNet`（SDK 可用时） | `FUN_0040e8c0` |

> `FreeIntance` 拿到却不用，说明作者预期"进程退出时让 OS 回收"，而不是优雅卸载。这会让 SDK 的内部资源（可能含内核对象/线程）在进程终止时才释放。

### 7.3 `sdk\x64\` 分支在本二进制中是死代码

路径后缀由 `0x42c539` 这个 **byte** 决定（`0x411566`）：

```asm
411566: 80 3d 39 c5 42 00 00   cmp  BYTE PTR ds:0x42c539,0x0     ; 0 → 走 x86
41156d: ba 5c 2c 42 00        mov  edx,0x422c5c                 ; "sdk\x86\"
411572: b8 50 2c 42 00        mov  eax,0x422c50                 ; "sdk\x64\"
41157c: 0f 44 c2              cmove eax,edx                     ; 条件为 0 → 取 edx = x86
411581: 50                    push eax
411582: e8 a9 14 ff ff        call 0x402a30                     ; g_lissPath += 该后缀
```

**全二进制对该字节只有 1 处读、0 处写**（字节级扫描 `.text` 中 `0x42c539` 的立即数只命中 `0x411568` 一处，且为 `cmp`）。同时：

- `.data` 中 `0x42c538..0x42c53b` 初值全 0；
- `.reloc` 中 `0x42c530`–`0x42c545` 区间**没有任何重定位项**（不是指针，确实是独立字节）。

因此它恒为 0 → **这个 32 位进程永远只找 `sdk\x86\`**。

> **对比证据（说明这不是笔误而是"同一份源码在不同位宽下编译"）**：
> `x86\DeviceControl_x86.exe` 与 `x64\DeviceControl_x64.exe` **都同时包含** `sdk\x86\` 与 `sdk\x64\` 两个字符串
> （x64 版分别在 `0x1400631f8` / `0x1400631e8`）。也就是说这份 LISS 加载代码是**位宽自适应**的：
> 32 位宿主选 `sdk\x86\`，64 位宿主选 `sdk\x64\`。`LissHelper.exe` 里那个字节本应由编译期/启动期赋值，
> 但在这个构建里**没有任何赋值点** —— 属于该模块自身的冗余（它只可能是 32 位，直接写死 x86 就够了）。
>
> **对复刻的结论**：做 32 位版只需实现 `sdk\x86\`；若要做 64 位版，把该分支按位宽写死即可。

### 7.4 目录切换风险

`SetCurrentDirectoryA(g_lissPath)` + `LoadLibraryW("LISSClientSDK.dll")` + 立刻恢复 cwd —— 这是典型的"相对路径加载依赖 DLL"手法。副作用：

- 进程 cwd 在加载期间被改变 → 任何**其它线程**同时用相对路径都会受影响（本程序单线程，风险可控）；
- `LoadLibraryW` 用**裸文件名** → 若 `sdk\x86\` 目录可写，存在 DLL 劫持面（该目录来自注册表 `InstallPath`，通常为 `Program Files` 下的受保护路径）。

---

### 7.5 【重点】`LISSClientSDK.dll` 到底从哪里加载 —— 完整定位推导

> 本节回答一个非常具体的问题：**这个 DLL 不在样本里，要在一台真实机器上找到它，应该去哪个目录？**
> 结论：**路径 100% 由注册表决定，程序内没有任何硬编码目录**。

#### 7.5.1 唯一的加载点

全二进制 `LoadLibraryW` **只有一处调用**（`0x41164a`，`call ds:0x422094`），位于 `FUN_004113b0`。
它前面只有一条 `push 0x422c88`（`L"LISSClientSDK.dll"`，**裸文件名，无路径**）：

```asm
411645: 68 88 2c 42 00     push 0x422c88        ; L"LISSClientSDK.dll"
41164a: ff 15 94 20 42 00  call ds:0x422094     ; LoadLibraryW
411650: a3 3c c5 42 00     mov  ds:0x42c53c,eax ; 缓存到 g_hLissSdk
```

**裸文件名意味着：搜索范围完全由进程的 DLL 搜索顺序决定，而 `LissHelper` 用「切当前目录」来指定它。**

#### 7.5.2 路径是怎么拼出来的（逐指令）

```asm
; ── ① 读注册表 ────────────────────────────────────────────────
411457: push 0x101                       ; KEY_QUERY_VALUE | KEY_WOW64_64KEY
41145c: push 0x0                         ; Reserved
41145e: push 0x422c04                    ; L"SOFTWARE\LISSClient\liss"
411463: push 0x80000002                  ; HKEY_LOCAL_MACHINE
411468: call ds:0x422008                 ; RegOpenKeyExW
41148d: push 0x422c38                    ; L"InstallPath"
411498: call ds:0x422000                 ; RegQueryValueExW  → 宽字符到 [ebp-0x210]
4114b1: push 0xfde9                      ; CP_UTF8
4114b6: call ds:0x422050                 ; WideCharToMultiByte → 窄字符
4114fb: call 0x402b90                    ; 存进临时 std::string
41151e: call 0x40b2a0                    ; 赋值给 g_lissPath (0x42b04c)

; ── ② 追加位宽子目录 ─────────────────────────────────────────
411566: cmp  BYTE PTR ds:0x42c539,0x0    ; 见 §7.3：恒为 0
411577: mov  ecx,0x42b04c                ; &g_lissPath
411581: push 0x8                         ; 长度 8
411582: call 0x402a30                    ; g_lissPath += "sdk\x86\"   ← 定长 8 字节，无分隔符判断

; ── ③ 切当前目录 → 加载 → 立刻恢复 ────────────────────────────
411620: push 0x104 ; call ds:0x422060    ; GetCurrentDirectoryW(260, save)
41163e: push g_lissPath                  ; ← 上面拼好的完整目录
41163f: call ds:0x422058                 ; SetCurrentDirectoryA
411645: push L"LISSClientSDK.dll"
41164a: call ds:0x422094                 ; LoadLibraryW  ← 相对路径解析
41165c: call ds:0x42205c                 ; SetCurrentDirectoryW(save)  恢复
```

#### 7.5.3 因此，最终路径的公式是

```
<HKLM\SOFTWARE\LISSClient\liss 的 InstallPath 值>  +  "sdk\x86\"  +  "LISSClientSDK.dll"
```

即完整文件名：

```
<InstallPath>\sdk\x86\LISSClientSDK.dll
```

**关键细节（影响 SDK 文件定位）**：

| # | 细节 | 影响 |
|---|---|---|
| 1 | 后缀是**定长 8 字节**直接追加，**不检查前一个字符是否为 `\`** | 若注册表里 `InstallPath` 以 `\` 结尾 → 路径会出现 `\\`（Windows 容忍）；若**不以 `\` 结尾也不影响**（因为后缀自带结尾 `\`） |
| 2 | 走的是 **`sdk\x86\`**，不是 `sdk\x64\` | 32 位进程；64 位目录里的同名 DLL **不会被加载** |
| 3 | 注册表访问带 **`KEY_WOW64_64KEY` (0x100)** | 从 32 位进程**显式读 64 位视图**，即 **`HKLM\SOFTWARE\LISSClient\liss`**，**不是** `HKLM\SOFTWARE\WOW6432Node\LISSClient\liss`。查注册表时**不要**去 `WOW6432Node` 下找 |
| 4 | `RegQueryValueExW` 的 `cbData` 预置为 **`0x200`**（512 字节 = 256 个宽字符） | `InstallPath` 超过 255 字符会被截断 |
| 5 | 只认 `REG_SZ` 语义（`type` 预置 1 但**未校验返回值**） | 用 `REG_EXPAND_SZ` 写的值**不会被展开**，`%ProgramFiles%` 之类会原样拼进路径 |
| 6 | 加载前 `SetCurrentDirectoryA(该目录)`，加载后立刻恢复 | 即使 DLL 有同目录依赖也能找到；副作用是加载期间进程 cwd 被临时改变 |
| 7 | 目录不存在 / DLL 缺失 → `LoadLibraryW` 失败 | 记日志 `[initLissHelper] hMod failed[%d]!`（`%d` = `GetLastError()`，**不是** `GetLastError` 之外的任何东西），随后**所有需要 SDK 的命令退化为失败或走子进程兜底** |

#### 7.5.4 想找到它，按这个顺序做

**第一步：读注册表（唯一权威来源）**

```bat
reg query "HKLM\SOFTWARE\LISSClient\liss" /v InstallPath
```

注意：

- 用 **64 位 `reg.exe`**（`C:\Windows\System32\reg.exe`）读，因为程序用的是 `KEY_WOW64_64KEY`；
  若在 32 位 shell 里，等价写法是 `reg query "HKLM\SOFTWARE\LISSClient\liss" /v InstallPath /reg:64`。
- 如果这条查不到，说明 **LISS 客户端根本没装**（或装在别的键下），`LissHelper` 的 LISS 功能全程不可用。

**第二步：拼出完整路径并验证**

```bat
set IP=<上一步读到的值>
dir "%IP%\sdk\x86\LISSClientSDK.dll"
dir "%IP%\sdk\x64\LISSClientSDK.dll"
```

**第三步：如果注册表查不到，用这些旁证反推安装根目录**

| 旁证 | 位置 | 说明 |
|---|---|---|
| `LISSNetInfoSniffer.exe` | **本样本的 `x86\` 子目录** | 它是 `start-lissNet` 在 SDK 缺失时的兜底子进程，**与 `sdk\x86\` 是同级兄弟目录**（都挂在 `InstallPath` 下）。找到它 → 上一层就是 `InstallPath` |
| `SSLKEYLOGFILE` | `C:\ProgramData\LISSClient\sslkey.log` | LISS 的**数据目录**（不是安装目录），但能证明 LISS 客户端装过；`ProgramData\LISSClient` 常与安装根目录同名 |
| `LISSMonDb.dll` | 本样本 `x86\` | 同族组件 |
| 正在运行的进程 | `tasklist /fi "imagename eq LissHelper.exe"` | 用 Process Explorer / `wmic process get ExecutablePath` 看 `LissHelper.exe` 的**实际安装根**，`sdk\x86\` 就在它下面 |
| DLL 已加载列表 | Process Explorer → `LissHelper.exe` → Lower Pane → DLLs | **最直接**：若已成功加载，会直接显示 `LISSClientSDK.dll` 的完整路径 |

> 最后一条最可靠：**只要 `LissHelper.exe` 成功加载过 SDK，Process Explorer 就能直接告诉你完整路径**，无需推断。

#### 7.5.5 反向确认：这个程序**不会**从这些地方加载

为了避免白跑，明确排除：

| 排除项 | 依据 |
|---|---|
|  不是从 `LissHelper.exe` 所在目录 | 加载前把 cwd 切到了 `InstallPath + sdk\x86\`；裸文件名优先按 cwd 解析 |
|  不是从 `System32` / `SysWOW64` | 同上，cwd 优先级高于系统目录 |
|  不是从 `PATH` 里找 | cwd 优先于 `PATH`；且 `InstallPath` 若有效，cwd 里必然先命中 |
|  不走 `WOW6432Node` | `KEY_WOW64_64KEY` 显式指定 64 位视图 |
|  不是静态导入 | 导入表里**没有** `LISSClientSDK.dll`（全部 9 个 DLL 已在 §1.2 列全），是纯 `LoadLibrary` 动态加载 |
|  没有 `SetDllDirectory` / `AddDllDirectory` / manifest 重定向 | 导入表与资源里均无相关 API 与节点 |

> 唯一的理论风险：若 `InstallPath` 指向的 `sdk\x86\` **不存在**，`SetCurrentDirectoryA` 会失败（cwd 保持原值），
> 此时 `LoadLibraryW("LISSClientSDK.dll")` 会退回**默认搜索顺序**（exe 目录 → 系统目录 → `PATH`）。
> 也就是说：**如果注册表键存在但目录不对，它有可能从 exe 同目录误加载一个同名 DLL。** 这是唯一的非注册表路径。

---

## §8 广播类型编码表（`DAT_0042b024`）

| `broadcasttype` 字符串 | `start=true` | `start=false`（或缺失） | RVA |
|---|---|---|---|
| `pmgb-full` | **0** | **6** | `0x22e1c` |
| `pmgb-window` | **2** | **8** | `0x22e28` |
| `pmgb-rect` | **1** | **7** | `0x22e34` |
| `yygb` | **3** | **9** | `0x22e40` |
| `xsys` | **4** | **10** | `0x22e48` |
| `hpsj` | **5** | **11** | `0x22e50` |
| `closeall` | **12** | **12**（忽略 `start`） | `0x22e58` |
| 其它 | 沿用上一次的值 | 同上 | — |

> 与 `MMPC.exe` 的广播类型字符串集合完全一致（同一份业务定义）。编码的语义（0–5 为"开"，6–11 为"关"的偏移 6 对应）与 `MultiClient` 侧的广播实现相呼应，但**具体数字到画面的映射由 LISS SDK 内部决定**，本二进制只是搬运。

**降级细节**：由于 `if/else if` 链命中失败时不赋值，非法 `broadcasttype` 会把**上一次成功的码**再发一次。若进程刚启动、`DAT_0042b024` 为 0，则等于发送"`pmgb-full` 开始"。这是一个可观察的行为怪癖（对复刻需要注意）。

---

## §9 `start-lissNet` 的双路径与子进程命令行

### 9.1 路径 A：SDK 可用

```c
FUN_0040e8c0(filepath_data, filepath_len) {
    FUN_004113b0();
    log_info("[SendKeywordFilepath]");
    if (p_SendKeywordPath) {
        log_info("[SendKeywordFilepath] Filepath:%s", filepath);
        p_SendKeywordPath(filepath_data, filepath_len);      // (const char*, size_t)
    } else {
        log_info("[SendKeywordFilepath] No LissSDK");
    }
}
```

**ABI**：`void LISS_SDK_SendMMCMonitorKeywordFilePath(const char *path, size_t len);`（`0x40e99b`/`0x40e99e` 两次 `push`）。

> 关键词文件（`keywords.json`）用于 LISS 的**屏幕文字监控**，由 SDK 侧解析；`LissHelper` 只负责"递路径"。

### 9.2 路径 B：SDK 不可用 → 拉起嗅探进程

```c
// ① 杀掉已有实例
HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS /*2*/, 0);
if (snap != INVALID) {
    PROCESSENTRY32W pe = { .dwSize = 0x22c };
    if (Process32FirstW(snap, &pe)) {
        while (_wcsicmp(pe.szExeFile, L"LISSNetInfoSniffer.exe") != 0) {
            if (!Process32NextW(snap, &pe)) goto close;
        }
        CloseHandle(snap);
        TerminateProcess(OpenProcess(PROCESS_TERMINATE /*1*/, FALSE, pe.th32ProcessID), 0);
        goto done;
    }
    close: CloseHandle(snap);
}

// ② 拼命令行（模块目录 + 固定相对路径 + 引号包裹的参数）
cmd  = GetModuleDir() + "x86\\LISSNetInfoSniffer.exe ";   // ★ 字面量自带尾随空格
cmd += "\"" + ip       + "\"" + " ";
cmd += "\"" + mac      + "\"" + " ";
cmd += "\"" + filepath + "\"";
log_info("start-lissnet:%s", cmd);

// ③ CreateProcessA
STARTUPINFOA si = { .cb = 0x44, .dwFlags = STARTF_USESHOWWINDOW /*1*/, .wShowWindow = 0 /*SW_HIDE*/ };
CreateProcessA(NULL, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi);
CloseHandle(pi.hProcess);
```

最终命令行形如：

```
C:\Program Files\...\x86\LISSNetInfoSniffer.exe "192.168.1.10" "00-11-22-33-44-55" "C:\tmp\keywords.json"
```

细节（均已核对）：

- 起始串 `"x86\\LISSNetInfoSniffer.exe "` **本身带一个尾随空格**（RVA `0x23000`，长度 0x15）；
- 分隔符 `DAT_00422c00` = `"`（1 字节）、`DAT_00422bec` = `' '`（1 字节）；
- `CreateProcessA` 的 `lpDesktop` 为 `NULL` → 继承父进程的窗口站/桌面；
- `wShowWindow = 0` + `STARTF_USESHOWWINDOW` → 隐藏窗口；
- 进程句柄立即 `CloseHandle`（不等待、不监控存活、不注入）。

**引用注入面**：`filepath`/`ip`/`mac` 被**原样**放进双引号中，未做任何转义。若 `filepath` 含 `"`，即可闭合引号并注入额外参数（例如 `" -x" ...`）。不过注入目标只能是 `LISSNetInfoSniffer.exe` 的参数，且调用者已能在本机发 UDP 包（等价权限），因此实际风险等级取决于"谁能访问 8045"（见 §16）。

---

## §10 配置子系统

### 10.1 五份 INI，全部由 Boost.PropertyTree 解析

| 顺序 | 文件 | 路径来源 | 载入函数 | 写入对象偏移 |
|---|---|---|---|---|
| 1 | `skin\core.conf`（或 `..\skin\core.conf`） | 模块目录相对 | `FUN_0040cb00(obj, flag=1)` | `obj+0x18` |
| 2 | `general.conf` | `%APPDATA%\general.conf` | `FUN_0040cd30(obj)` | `obj+0x00` |
| 3 | `user.conf` | 模块目录相对 | `FUN_0040d640(obj)` | `obj+0x10` |
| 4 | `LissHelper.conf` | `%APPDATA%\Mmc\LissHelper.conf` | `FUN_0040d400(obj)` | `obj+0x08` |
| 5 | `skin\res.config` | 模块目录相对 | `FUN_0040cf00(obj)` | `obj+0x20` |

- 解析器为 boost `read_ini`（`FUN_0040e470`），`std::ifstream` 打开（`FUN_00408d10`），并有 `std::locale::global` 切换（异常安全）。
- 第 1 份当 `flag != 0` 时**优先用 `..\skin\core.conf`**（即支持"exe 在 bin 子目录"的部署形态），否则用 `skin\core.conf`。
- 第 4 份仅在 `obj+0x28` 的基名字符串非空时尝试（见 §11）。
- 每份文件在读取前都用 `FUN_0040d830` 做"存在性/可访问性"检查，不存在就静默跳过（不报错、不日志）。

### 10.2 取值接口与搜索顺序

`FUN_0040bb00(configObj, out, key)` = 依次在 4 棵树（`+0x00`、`+0x08`、`+0x10`、`+0x18`）中做**有序 map 查找**，命中即返回；全不命中时：

- 若 `key == "FtpServerCachePath"` → **特殊分支**：现场计算默认值（§12）；
- 否则返回空串。

`FUN_00405420(key)` 是它的薄封装（唯一被调用的取配置入口）。

### 10.3 本程序实际读取的配置键（全量）

| 键 | 用途 | 读取点 |
|---|---|---|
| `LogLevel` | 日志级别（§11） | `FUN_00409ba0` → `FUN_00405420` |
| `FtpServerCachePath` | FTP 缓存目录（§12） | `FUN_0040bb00` 内部特判 |

> **除这两个键外，本程序不读任何业务配置**。它的行为几乎完全由"有没有 SDK"和"收到什么命令"决定 —— 这也是为什么它的字符串表里业务词条只有 60 条左右。

---

## §11 日志子系统

### 11.1 输出目标

| 项 | 值 | 证据 |
|---|---|---|
| 基名 | `LissHelper` | `0x409ba0` 中把 `"LissHelper"` 赋给 `0x42c578+0x28`（= `0x42c5a0`） |
| 文件名 | `LissHelper.log` | `FUN_0040d0b0`：`FUN_00405360(&s, obj+0x28, ".log")` |
| 目录 | `%APPDATA%\Mmc\` | `FUN_0040bdc0`：`GetEnvironmentVariableA("APPDATA")` + `"\\"` + `"Mmc"` + `"\\"`，目录不存在则 `_mkdir` |
| 完整路径 | `C:\Users\<user>\AppData\Roaming\Mmc\LissHelper.log` | 上述拼接 |
| 打开方式 | `CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ|WRITE, NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL)` | `FUN_0040d0b0` |
| 写入位置 | 尾部追加 | `SetFilePointer(h, 0, NULL, FILE_END)` |
| 轮转 | 若已有文件 > **2 MiB (0x200000)** → 先截断为 0 | `FUN_0041d3f0` 取 size + `FUN_0041d8a0` 置长度 |
| 关闭 | 进程析构时 `CloseHandle` | `FUN_0040ab80`（析构器，`0x421450` 调用） |

### 11.2 行格式

```c
// FUN_0040eb00
if (obj[0x40] /*enabled*/ && level_of(msg) <= obj[0x4c] /*threshold*/) {
    GetLocalTime(&st);
    line = boost::format("%02d-%02d %02d:%02d:%02d %s\r\n")
         % st.wMonth % st.wDay % st.wHour % st.wMinute % st.wSecond % msg;
    WriteFile(obj->hFile /*+0x50*/, line.data(), line.size(), &written, NULL);
}
```

示例行：

```
10-25 23:01:42 [LissHelper] type:can-broadcast
```

- **没有年份、没有 PID/TID**。
- 严重级只有 **`info`**（`0x22780`）：应用层 8 个日志点全部使用它（`debug`=`0x22788` 仅被 Boost/asio 库内部使用）。
- 级别名通过 `map<string,int>` 转数值（`FUN_0040b480`，`std::map` 自动插入，缺省值 0）；阈值由 `LogLevel` 配置项决定。

### 11.3 日志点清单（全量 8 处）

| 位置 | 文案 |
|---|---|
| `FUN_00409ba0` | `[LissHelper] type:%s`（其实是分派器）→ 见 `FUN_0040c000` |
| `FUN_0040c000` | `[LissHelper] type:%s`、`[StopDeviceControl] %d:%d:%d:%d`、`[StopDeviceControl] No LissSDK`、`start-lissnet:%s` |
| `FUN_0040db20` | `[CanBroadcast %d] ret:%d show:%d` |
| `FUN_0040dcd0` | `[MMPCSendBroadcastType] type:%s start:%d` |
| `FUN_0040df20` | `[SupportUseDeviceControl] process:%d device:%d network:%d traffic%d`、`... ret:%d support:%d`、`... No LissSDK` |
| `FUN_0040e8c0` | `[SendKeywordFilepath]`、`... Filepath:%s`、`... No LissSDK` |
| `FUN_004113b0` | `[initLissHelper] lissPath:%s`、`hMod SUCCESS`、`hMod failed[%d]!` |
| `Catch@00405580`（异常处理） | 通用异常文本 |

> 全部为 `info` 级；**没有 error/warn 分级**，也没有崩溃/异常栈落盘。

---

## §12 FTP 缓存目录探测（`FUN_0040e0c0`）

```c
std::string defaultFtpServerCachePath(void) {
    for (char d = 'I'; ; d--) {                      // ★ 从 I: 开始，递减到 C:
        if (GetDriveTypeA("%c:\\" % d) == DRIVE_FIXED /*3*/) {
            path = "%c:\\MmcFtp" % d;
            if (exists(path) || (_mkdir(path) == 0)) return path;
        }
        if (d <= 'C') break;
    }
    return "";                                       // 一个可用固定盘都没有
}
```

- **探测顺序是 `I:` → `C:`（倒序）**，不是常见的 `C:` 起。这解释了为什么很多教室机的 FTP 缓存落在 `I:\MmcFtp`（若存在多个固定盘）。
- 只接受 `DRIVE_FIXED`（排除光驱 `DRIVE_CDROM=5`、可移动盘 `DRIVE_REMOVABLE=2`、网络盘 `DRIVE_REMOTE=4`）。
- 目录名固定 `MmcFtp`；已存在则直接用，不存在则 `_mkdir`（仅一级）。
- 该函数仅在配置键 `FtpServerCachePath` 被查询且未配置时触发（§10.2），结果**不写回配置**。

> 交叉印证：`MMPC.exe` 中有完全同型的逻辑（`FUN_004267a0` 同样探测 `%c:\MmcFtp`），说明这是同一份源码编译进多个模块。

---

## §13 路径与重解析点辅助

| 函数 | 作用 | 实现要点 |
|---|---|---|
| `FUN_0040bcf0(&out, name)` | 「模块目录 + name」 | `GetModuleFileNameA(hInst=NULL)` → 找最后一个 `\` → 截断 → 拼接（`strrchr`） |
| `FUN_0040bdc0(&out, rel)` | 「`%APPDATA%\Mmc\` + rel」 | `GetEnvironmentVariableA("APPDATA")` → 追加 `"\\"`、`"Mmc"`、`"\\"` → 目录不存在则 `_mkdir` |
| `FUN_0040d830(mode, path)` | 路径存在性/可访问性检查 | `FUN_0041d9f0`：`CreateFileW(path, 0, share=7, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS(0x2000000), NULL)`，可打开即视为存在 |
| `FUN_0041d4c0(path)` | **重解析点检测** | `CreateFileW(path, FILE_READ_EA(8), 7, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS\|FILE_FLAG_OPEN_REPARSE_POINT(0x2200000))` + `DeviceIoControl(h, FSCTL_GET_REPARSE_POINT=0x900a8, NULL,0, buf, 0x4000, &n)`，判定 tag ∈ &#123;`IO_REPARSE_TAG_MOUNT_POINT`=0xA0000003, `IO_REPARSE_TAG_SYMLINK`=0xA000000C&#125; |
| `FUN_0041d8a0` | 截断文件到指定长度（日志轮转） | 通过 `FUN_0041d800` → `FUN_0041d4c0` 的同一套句柄封装 |

**这是本程序里唯一使用 `DeviceIoControl` 的地方**，用途是**防止配置文件/日志路径穿越到 junction/symlink 指向的其它卷**，与"设备管控驱动"无关。

---

## §14 API 面（导入函数 → 调用点全映射）

> 下表只列 `KERNEL32/ADVAPI32/WS2_32` 中"有业务含义"的函数；CRT/STL/asio 内部使用的（`CreateIoCompletionPort`、`GetQueuedCompletionStatus`、`SetWaitableTimer`、`QueueUserAPC`、`TerminateThread` 等）已在 §2 归类为运行期基础设施。

| API | 调用点 | 用途 |
|---|---|---|
| `GetModuleFileNameA` | `FUN_0040bcf0` | 取 exe 目录 |
| `GetEnvironmentVariableA` | `FUN_0040bdc0` | 展开 `%APPDATA%` |
| `GetDriveTypeA` | `FUN_0040e0c0` | 找固定盘（§12） |
| `_mkdir` | `FUN_0040bdc0`, `FUN_0040e0c0` | 建 `Mmc` / `MmcFtp` |
| `CreateFileA` | `FUN_0040d0b0` | 打开日志（追加） |
| `CreateFileW` | `FUN_0041d4c0`, `FUN_0041d9f0` | 打开目录/文件句柄（存在性、重解析点） |
| `DeviceIoControl` | `FUN_0041d4c0` | `FSCTL_GET_REPARSE_POINT` |
| `WriteFile` | `FUN_0040eb00` | 写日志行 |
| `GetLocalTime` | `FUN_0040eb00` | 日志时间戳 |
| `RegOpenKeyExW`/`RegQueryValueExW`/`RegCloseKey` | `FUN_004113b0` | 读 `SOFTWARE\LISSClient\liss\InstallPath` |
| `LoadLibraryW` | `FUN_004113b0` | 加载 `LISSClientSDK.dll` |
| `GetProcAddress` | `FUN_004113b0` | 7 个 SDK 导出 |
| `SetCurrentDirectoryA`/`W`, `GetCurrentDirectoryW` | `FUN_004113b0` | 临时切 cwd 以便加载依赖 |
| `CreateToolhelp32Snapshot`/`Process32FirstW`/`Process32NextW` | `FUN_0040c000` | 找 `LISSNetInfoSniffer.exe` |
| `OpenProcess` | `FUN_0040c000` | `PROCESS_TERMINATE` 打开目标 |
| `TerminateProcess` | `FUN_0040c000` | 杀旧嗅探进程 |
| `CreateProcessA` | `FUN_0040c000` | 起新嗅探进程 |
| `WSASocketW` / `WSARecvFrom` / `WSASendTo` / `WSASend` | `0x413ae0` / `0x406ed0` / `0x4070b0` / `0x40fe60` | asio 底层收发 |
| `bind`(#2) / `closesocket`(#3) / `htons`(#9) / `ioctlsocket`(#10) / `setsockopt`(#21) / `WSAGetLastError`(#111) / `WSASetLastError`(#112) / `WSAStartup`(#115) / `WSACleanup`(#116) | 见 §1.2.1（按 IAT 槽位定位） | 套接字管理 |

**能力清点结论**：本程序的能力面可完全枚举为 7 项 ——
① UDP/8045 JSON 服务；② LISS SDK 动态加载与 6 类调用；③ 子进程启停（`LISSNetInfoSniffer.exe`）；④ INI 配置读取；⑤ 文件日志写入；⑥ 注册表读取；⑦ 磁盘探测与目录创建。
**没有**：提权、服务注册、驱动通信、防火墙、UI、网络扫描、数据持久化数据库、加密。

---

## §15 跨组件关系（谁与它通信、谁启停它）

### 15.1 客户端：谁给 8045 发包

| 二进制 | 端口常量位置 | 发送的命令 |
|---|---|---|
| `MultiClient.exe` | `0x415ac3`、`0x418e76`（`push 0x1f6d`） | `can-broadcast`、`send-broadcast-type`。`FUN_00415a30` 构造 `{"type":"can-broadcast"}` → JsonCpp 序列化 → 调用 `FUN_0041b200`；后者是一段**完整的 UDP 往返**（`WSASocketW`(#23) → `bind`(#2) → `htons`(#9)/`inet_addr`(#11) → `sendto`(#20) → `select`(#18) + `recvfrom`(#17) → `closesocket`(#3)），即**会等待回包** |
| `StudentLogic.dll` | 6 处（`0x100732c0`、`0x10082ba0`、`0x10083060`、`0x10083430`、`0x100836a0`、`0x100838a0`） | 6 条命令全覆盖：`0x10083060`=`send-broadcast-type`、`0x10083430`=`start-lissNet`、`0x100836a0`=`stop-device-control`、`0x100838a0`=`support-use-device-control`，`0x100732c0`/`0x10082ba0` 为 `can-broadcast` 与 `check-liss-sdk`（命令字符串在 `0x1023edxx` 字符串表中，函数内用 `FUN_101fcc80`/`FUN_101fd440` 组装 JSON）；发送统一走 `FUN_1008e960`（`0x1f6d` + `127.0.0.1`）→ `FUN_1008f940` |
| `Teacher.exe` / `MainLogic.dll` / `Student.exe` | 无 | **不直接访问 8045**（它们自身静态链接了 LISS 模块，见 15.2） |

> 这解释了"为什么 8045 必须存在"：GUI 组件（`MultiClient`、`StudentLogic`）与 SDK **不在同一进程**，需要一个持有 SDK 实例的代理进程；`LissHelper.exe` 就是这个代理。

### 15.2 同源模块：`initLissHelper` 被静态链接进 7 个二进制

以下二进制都含有**完全相同**的字符串与逻辑（`SOFTWARE\LISSClient\liss` / `InstallPath` / `sdk\x86\` / `sdk\x64\` / `[initLissHelper] lissPath:%s` / `LISSClientSDK.dll`）：

`LissHelper.exe`、`MMPC.exe`、`MultiClient.exe`、`StudentLogic.dll`、`MainLogic.dll`、`Teacher.exe`、`x86\DeviceControl_x86.exe`

因此这不是"LissHelper 独有功能"，而是**一份共享源码（估计为 `LissHelper.cpp`/`LissSdk.cpp`）被各模块静态包含**。区别只在"谁把它暴露成 RPC"：

- `LissHelper.exe`：暴露 6 条命令到 UDP 8045；
- `MMPC.exe`：**不**开 8045，但内部同样实现 `start-lissNet`（服务侧命令），因此服务侧也能独立驱动 LISS 监控。

### 15.3 生命周期：谁杀它

`Student.exe` 中有一张 **20 项的 helper 进程终止表**（`FUN_004a0050` / `FUN_004bb820`，两份相同副本）：

```
AudioPlayRender.exe, AudioRecordSender.exe, AudioRender.exe, AudioSender.exe,
Barrage.exe, client_console.exe, CSimulateMouse.exe, DiffSharedDesktop.exe,
ExameditingTool.exe, ★ LissHelper.exe, LISSNetInfoSniffer.exe, MacRender.exe,
MicrIcon.exe, MultiClient.exe, MultiRender.exe, OePainter.exe, ScreenRender.exe,
ScreenSender.exe, ScreenShot.exe, SharedDesktop.exe
```

执行方式：`FUN_0049ff70(name)` → 若进程存在 → 依次 `Toolhelp32` 枚举 + `_wcsicmp` + `OpenProcess/ TerminateProcess`（实现在 `FUN_004b1e90`/`FUN_004b1f90`）。

触发点：`FUN_00493280`（停止/退出流程：`KillTimer` → 状态复位 → **杀全部 helper** → 收尾），由 `FUN_004bcc60`（学生端主窗口的退出/关闭处理）调用。

### 15.4 防火墙与部署

- 安装目录下的 **`add.map`** 是 MMPC 生成防火墙规则用的进程清单（24 行），最后一行就是 **`LissHelper.exe`**。
- `MMPC.exe` 会把每条清单项转成 `MMC_<进程名>` 的入站放行规则（并在 `uninstall` 命令里逐条删除）。也就是说：**LissHelper 的网络访问是被服务端主动放行的**，与它"需要被局域网/本机访问"的定位一致。
- `UnInstall.exe` 与 `Teacher.exe` 的 `.rdata` 中也存在宽字符 `LissHelper.exe`（推测同样属于进程清单/终止表），**尚未做进一步确认**（列入 §18）。

### 15.5 谁启动它 —— 未解决

在这批样本中，**没有任何二进制包含"启动 LissHelper.exe"的调用**：

- `Student.exe` 只出现在**终止**表里；
- `MultiClient.exe` / `StudentLogic.dll` 只发 UDP；
- `installer` 侧（`InstallServer.exe`）未在本仓库样本中检索到该文件名。

可能来源（均为推断，未验证）：LISS 客户端安装包/组策略登录脚本、`LISSClientSDK.dll` 自身按需拉起、或教师端/服务器端下发指令后由其它宿主启动。**这是本报告最主要的残留未知**。

---

## §16 安全影响评估

### 16.1 攻击面

| 事实 | 影响 |
|---|---|
| 绑定 `[::]:8045`（通配） | 若 `IPV6_V6ONLY` 默认关闭（Windows 常见默认），**同网段 IPv4 主机也能直接发包**；即便仅本机，任何本地用户进程均可驱动它 |
| 无鉴权、无源校验 | 不需要任何凭据；不校验源 IP/端口；不看 `msg_id` |
| 以调用者权限运行（`asInvoker`） | 不提权；影响面限于该用户/会话 |
| 命令可触发**子进程创建** | `start-lissNet` 的 `ip`/`mac`/`filepath` 原样进命令行（仅双引号包裹，无转义）→ 含 `"` 时可注入额外参数 |
| 命令可**杀进程** | `start-lissNet` 会按名杀 `LISSNetInfoSniffer.exe`（任何用户进程） |
| 命令可**调用 SDK** | `SendMMCMonitorKeywordFilePath(任意路径)`；`SendBroadcastTypeInternal`/`SendMMCStopStrategy` 会改变课堂广播与管控状态 |
| 单缓冲区 + 无长度校验分支 | 长度 ≥1023 的数据报被丢弃，不构成溢出；但**未校验 `n<=1022` 之外的边界**（有 `n-1 < 0x3ff` 检查，安全） |
| JSON 解析 | JsonCpp 默认编辑器/深度限制，未见自定义 `stackLimit`；超大/深嵌套 JSON 只能造成单次 CPU 消耗 |

### 16.2 典型滥用场景（基于已证实的命令语义）

1. **绕过课堂管控**：连续发 `{"type":"stop-device-control","stopprocess":1,"stopdevice":1,"stopnetwork":1,"stopnetworktraffic":1}` → 关闭 LISS 的设备/网络管控（无需任何凭据）。
2. **阻断广播**：发 `can-broadcast` 观察响应即可探测 LISS 登录界面状态；或反复 `send-broadcast-type` `closeall`(12) 打断广播。
3. **阻断开课**：在教师开始网络监控时反复 `start-lissNet` → 每次都杀掉 `LISSNetInfoSniffer.exe`，使关键词监控无法稳定运行。
4. **探测 LISS 部署**：`check-liss-sdk` 的 `success/failed` 直接暴露目标机是否安装了 LISS 客户端。

### 16.3 不成立的担心（澄清）

- **不是 SYSTEM 服务**：无服务安装代码、无 `SERVICE_STATUS`、manifest 为 `asInvoker`。
- **不写注册表**：只有 3 个 `Reg*` 导入，全部为**只读**（`RegOpenKeyEx`+`RegQueryValueEx`）。
- **不装驱动、不碰设备**：`DeviceIoControl` 只用于 `FSCTL_GET_REPARSE_POINT`。
- **不联网外发**：没有 HTTP/DNS 客户端；`WSASendTo` 的目标永远是本数据报的源地址。

---

## §17 复刻要点（若需重写）

1. **一个 UDP socket 足够**：`AF_INET6` + `bind([::]:8045)`；若要 IPv4-only 兼容，显式 `IPV6_V6ONLY=0` 或另开 v4 socket。
2. **协议**：请求 JSON 对象，仅识别 `type`；响应为 `success`/`failed` 明文；两条命令无响应。**不要**给响应加 JSON 包装，否则调用方（`MultiClient`/`StudentLogic`）按字符串比较会失败。
3. **SDK 加载必须按"注册表 → `sdk\x86\` → 切 cwd → `LoadLibraryW` → 取 7 个导出 → 立即 `InitIntance`"**，且**只加载一次**（`0x42c53c` 缓存）。
4. **命令语义要点**（易错）：
   - `stop-device-control` **恒回 success**；
   - `support-use-device-control`：**无 SDK 时 fail-open 直接回 `success`**（`FUN_0040df20` 的无 SDK 分支不 return，落到末尾 `return 1`）；有 SDK 时需 `ret==0 && support!=0` 才 success；
   - `can-broadcast` 最多 10 轮、`ret==1` 时忙轮询；
   - 广播码表 §8，未匹配时**复用上次码**；
   - `start-lissNet` 在 SDK 可用时**不**起子进程。
5. **日志**：`%APPDATA%\Mmc\LissHelper.log`，`MM-dd HH:mm:ss <msg>\r\n`，>2 MiB 截断；级别 `info`。
6. **配置**：5 份 INI，搜索顺序 `general.conf → %APPDATA%\Mmc\LissHelper.conf → user.conf → skin\core.conf`（注意 `+0x00/+0x08/+0x10/+0x18` 的顺序与"文件加载顺序"不同），键 `LogLevel` / `FtpServerCachePath`。
7. **FTP 缓存**：`I:`→`C:` 倒序找 `DRIVE_FIXED`，`<盘>:\MmcFtp`。
8. **子进程**：命令行引号原样拼接（如要更安全，应做 `CommandLineToArgvW` 反解式转义）。

---

## §18 覆盖度与残留未知

### 18.1 覆盖度

| 指标 | 数值 |
|---|---|
| 本地函数 | **1,092** |
| 成功反编译 | **1,092（100%）** |
| 失败 | **0** |
| 伪代码总量 | 822,198 字节（中位 272 B，最大 `FUN_0040c000` 15,264 B） |
| 导入函数 | 220（9 DLL） |
| 字符串 | 957（943 ASCII + 14 UTF-16），其中业务窗口 `0x422a68`–`0x423030` 约 60 条 |
| 未反编译区域 | 无（`.text` 全段覆盖） |
| 人工逐行阅读 | 应用层 27 个函数（`0x40c000`–`0x40e8c0` + `FUN_00409ba0`/`FUN_00404cf0`/`FUN_004113b0` 等）100% 通读；库层按族归类抽样 |

**应用层函数清单（全部已核实角色）**：

| 函数 | 角色 |
|---|---|
| `FUN_0041504f` | CRT 启动 → main |
| `FUN_00404cf0` | main：winsock + io_context + 建服务 + run |
| `FUN_00409ba0` | LissHelper 对象构造（建 socket / bind 8045 / 挂 recv / 初始化日志与配置） |
| `FUN_0040ca40` | `async_receive_from` 完成回调（截断→分派→重挂） |
| `FUN_0040c000` | **命令分派器**（6 条命令 + 响应） |
| `FUN_0040db20` | `can-broadcast` |
| `FUN_0040dcd0` | `send-broadcast-type`（广播码映射 + SDK 调用） |
| `FUN_0040df20` | `support-use-device-control` |
| `FUN_0040e8c0` | `SendKeywordFilepath`（SDK 路径） |
| `FUN_004113b0` | `initLissHelper`（注册表 + LoadLibrary + 7 导出） |
| `FUN_0040cb00` / `FUN_0040cd30` / `FUN_0040d640` / `FUN_0040d400` / `FUN_0040cf00` | 5 份配置加载 |
| `FUN_0040bb00` / `FUN_00405420` | 配置取值（含 `FtpServerCachePath` 特判） |
| `FUN_0040d0b0` | 日志初始化（级别 + 打开文件 + 轮转） |
| `FUN_0040d9c0` / `FUN_0040ea10` / `FUN_0040eb00` | 格式化 / 提交 / 落盘 |
| `FUN_0040b480` | 级别名 → 数值（`std::map`） |
| `FUN_0040bcf0` / `FUN_0040bdc0` / `FUN_0040d830` / `FUN_0041d4c0` | 路径拼接 / APPDATA 展开 / 存在性 / 重解析点 |
| `FUN_0040e0c0` | FTP 缓存目录探测 |
| `FUN_00406c60` | 定长字符串比较 |
| `FUN_00409800` | 宽字符版本「模块目录」（**无静态调用者**，疑似遗留/由函数指针调用） |
| `FUN_0040aca0` | 子进程句柄终止 + 关闭（仅由 EH unwind 引用） |

### 18.2 残留未知（诚实清单）

| # | 未知 | 影响 | 需要什么证据 |
|---|---|---|---|
| U1 | **谁启动 `LissHelper.exe`** | 复刻部署方式 | 安装包/脚本；或 `netstat`+父进程动态观测 |
| U2 | ~~UDP 8045 是否接受 IPv4（`IPV6_V6ONLY` 实际值）~~ |  **已闭合（静态+配置）**：厂商自身生产路径就走 IPv4 —— 客户端 `DeviceControl`/`StudentLogic` 向 `127.0.0.1:8045` 发 UDP，而服务端绑 `[::]:8045`；`skin\core.conf` 的 `IpProto=0` 使 `FUN_140002190` 恒走 IPv4 分支。详见 [`07_PORT_8045_LOOPBACK.md`](07_PORT_8045_LOOPBACK.md) §5 | 仅剩真机 `netstat` + 一发 IPv4 包做最终实测 |
| U3 | `Teacher.exe` / `UnInstall.exe` 中宽字符 `LissHelper.exe` 的用途 | 判定教师端是否有独立启停逻辑 | 对这两个二进制做同级别分析 |
| U4 | `LISSClientSDK.dll` 的真实 ABI（7 个导出的参数类型/返回语义） | 复刻代理时的对接 | 分析该 DLL（本仓库未提供）。**加载路径已确定**（见 §7.5），可先按该路径取得文件 |
| U5 | `LogLevel` 合法取值的完整集合 | 复刻日志阈值 | 运行期配置探测（字符串表里仅有 `debug`/`info`） |
| U6 | 广播码 0–12 在 SDK 侧的画面含义 | 只是文档性 | 结合 SDK/录像行为 |
| U7 | 为何拿到 `LISS_SDK_FreeIntance` 却从不调用 | 可能是有意的"进程退出即回收" | 代码注释/其它版本对比 |
| U8 | 645 个无静态调用者函数的逐个体检 | 不影响功能结论（已反编译+归类） | 如需 100% 行级审计 |

> ~~U1、U2 是**唯一**会影响"这个组件在体系中的完整画像"的两项；其余均为文档性/复刻对接性质。~~
> **U2 已闭合（见上）**；U1（谁启动 `LissHelper.exe`）仍未定 —— 已知 `MMPC!/StudentLogic!/MultiClient/Teacher/DeviceControl` 都含 `LissHelper` 字符串，但启动动作未定位。客户端全貌见 [`07_PORT_8045_LOOPBACK.md`](07_PORT_8045_LOOPBACK.md)。

---

## 附录 A：证据索引（可复核）

| 结论 | 复核方式 |
|---|---|
| 端口 8045 | `objdump -d --start-address=0x409be6 -M intel` → `push 0x1f6d`；紧跟 `call ds:0x42229c`（htons） |
| 无 TCP | 解析导入表：WS2_32 无 `listen`/`accept`/`connect`/`select`/`recv`/`send` |
| UDP 接收 | `FUN_00406ed0` 内 `WSARecvFrom(...)`；`FUN_004070b0` 内 `WSASendTo(...)` |
| 6 条命令 | `strings` 于 `0x422aec`–`0x422bc8`：`send-broadcast-type`/`can-broadcast`/`check-liss-sdk`/`support-use-device-control`/`stop-device-control`/`start-lissNet` |
| 广播码表 | `FUN_0040dcd0` 反编译（`DAT_0042b024` 赋值树） |
| SDK 路径 | `0x411566` 读 `0x42c539`；`DATA` 中该地址仅 1 处 xref → 无写点 |
| 日志路径 | `FUN_0040bdc0`（APPDATA + `"\\"`+`"Mmc"`+`"\\"`）+ `FUN_0040d0b0`（`+".log"`） |
| 嗅探命令行 | `FUN_0040c000` 中 `0x422c00`=`"`、`0x422bec`=`' '`、`0x423000`=`"x86\\LISSNetInfoSniffer.exe "` |
| `Student.exe` 杀 helper | `FUN_004a0050`/`FUN_004bb820` 的 20 次 `FUN_0049ff70(L"...")`；`FUN_004b1f90` 含 `TerminateProcess` |

## 附录 B：产物位置

| 产物 | 路径 |
|---|---|
| 本次报告 | `reports/others/03_LISSHELPER_REVERSE.md` |
| 函数清单（1,312 条：1,092 本地 + 220 导入） | `outputs/lisshelper/procs.json` |
| 全量反编译（1,092 行，0 失败，974 KB） | `outputs/lisshelper/decompiled.jsonl` |
| 字符串清单（957 条，含 RVA 与编码） | `outputs/lisshelper/strings.jsonl` |
| 工作目录（不入库） | `work/lisshelper/`（`addrs.txt` / `status.txt` / `daemon.log` / `bulk.log`） |
| 反汇编全量（48,774 行，不入库） | `/tmp/lh_dis.txt` |
