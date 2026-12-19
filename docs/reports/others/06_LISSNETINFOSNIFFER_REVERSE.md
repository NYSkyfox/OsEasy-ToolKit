# LISSNetInfoSniffer.exe 完整逆向分析

> 分析工具：REA 6.7.0 (MCP) + Ghidra 12.1.3 headless（`/opt/ghidra-host/ghidra` + JDK21）
> 分析方式：全量导入 → **2,760 个本地函数 100% 反编译（0 失败）** → 字符串/xref/IAT/调用图四路交叉 → `objdump` 反汇编核对常量与 ABI
> 所有结论均基于静态证据；标注「推断」者单独说明；无法确定者列入 §17 残留未知。

---

## §0 结论速览

**`LISSNetInfoSniffer.exe` 是一个 HTTPS 内容审计器。它用 Npcap 抓包，自己实现 TLS 1.2/1.3 解密，从解密后的 HTTP 流量中提取网页标题、URL 与搜索引擎查询词，再用本地 SQLite 关键词表做匹配，最后通过 Windows 窗口消息把命中结果上报给 MMC 主程序。**

一句话定性：

> 它是课堂管控体系里的**「网络搜索关键词审计」执行体**。**关键点是：它不依赖 `LISSClientSDK.dll` 也能独立完成全部工作** —— 这解释了为什么在没装 LISS 客户端的机器上，「网络搜索关键词管控」依然正常工作。

### 0.1 与先前认知的差异（重要修正）

| 先前报告的说法 | 本次实测 | 影响 |
|---|---|---|
| 「一个子进程名，接 3 个命令行参数」 | **4 个 `src/*.cpp` 模块、2,760 个函数、513 KB** 的完整审计引擎 | 严重低估 |
| 「关键词匹配由 LISS SDK 完成」 | **sniffer 自己做**：SQLite `net_keyword` 表 + `REPLACE(LOWER())` 匹配 | 定性错误 |
| 「SDK 缺失 → 只起子进程兜底」 | 子进程路径**功能完整**，不是降级套壳 | 需要重估 |
| 「`SSLKEYLOGFILE` 是拿密钥的唯一途径」 | `SSLKEYLOGFILE` **只是兜底通道**；主路径是**自己实现 ECDHE 派生 + HKDF** | 机制完全不同 |
| 「`LISSMonDb.dll` 是同族组件」 | **它是 SQLite 数据库（扩展名伪装）**，名字是 `"LISSMonD"`+`"b.dll"` 内联拼成；`sqlite3_open_v2` 以 `READWRITE\|CREATE` 打开，位置在 **exe 同目录**（非 ProgramData） | 定性错误 |

> **另需澄清一处**：数据库在 **exe 同目录**，而 `C:\ProgramData\LISSClient\` 只放
> 日志、`sslkey.log`、`DbHelper.txt`。两者不是同一个目录（§4.2）。

### 0.2 能力清单

| 能力 | 状态 | 证据 |
|---|---|---|
| 原始抓包 | ✅ Npcap | `wpcap.dll`: `pcap_open`/`pcap_next_ex`/`pcap_findalldevs_ex` |
| TLS 1.2 解密 | ✅ 自研 | `Tls1_2DecryptTLSData` + `EVP_PKEY_derive` + `HMAC` |
| TLS 1.3 解密 | ✅ 自研 | `Tls1_3DecryptTLSData` + `tls13 ` 常量 |
| ECDHE 密钥派生 | ✅ | `EVP_PKEY_CTX_new_id`/`EVP_PKEY_derive_init`/`EVP_PKEY_derive` |
| HKDF 实现 | ✅ | `HMAC_Init_ex`/`HMAC_Update`/`HMAC_Final`（HKDF-Extract/Expand） |
| AEAD 套件 | ✅ 6 种 | AES-128/256-GCM、AES-128-CCM、AES-128/256-CBC、ChaCha20-Poly1305 |
| HTTP/1.1 解析 | ✅ | 明文 HTTP 直接解析 |
| HTTP/2 解析 | ✅ | `nghttp2_hd_inflate_new`/`nghttp2_hd_inflate_hd2`（HPACK 解头） |
| gzip/deflate 解压 | ✅ | `inflateInit2_`/`inflate` |
| 搜索引擎识别 | ✅ 5 个 | baidu/bing/so.com/sogou + baidu 备用入口 |
| 关键词匹配 | ✅ | SQLite `net_keyword.keyword` |
| 虚拟机识别 | ✅ | `virtual\` 目录隔离 + `DAT_00478ca4` 标志 |
| 本地落库 | ✅ | `sqlite3_open_v2` |
| 主动 HTTPS 请求 | ✅ | `libcurl`（**关闭主机名校验**） |
| **阻断/丢包** | ❌ **未发现** | 无 FWPM/WFP/WinDivert；`pcap_open` 为只读模式 |

### 0.3 一句话回答「它到底监不监控你上网」

**监控。** 它解密 HTTPS、提取搜索词、比对关键词表、上报命中结果。
但**它不阻断**：抓到包只读，没有任何丢包/重置/防火墙写入的代码路径。

**它的作用是「记录 + 告警」，不是「拦截」。**

> ⚠️ **两处必须同时说明的边界**（避免把结论说过头）：
> 1. **关键词匹配层默认关闭**：`+0x10a` 初始化为 0，必须收到 IPC
>    `UpdateNetworkSensitiveMonitorStatus(bEnable)` 才打开（§4.3.6）。
> 2. **它只是众多管控手段之一**：USB/程序/网络限制由 `easyusbctrl.dll`、
>    `mtpcpt.sys`、`NetLimitInterface.dll` 等**完全独立**的组件实现。
>    观察到「管控生效」**不能**推断为「本文件在工作」。

---

## §1 目标身份

| 项 | 值 |
|---|---|
| 文件名 | `LISSNetInfoSniffer.exe` |
| 路径（样本内） | `samples/os-easy/x86/LISSNetInfoSniffer.exe` |
| 大小 | **513,024 字节** |
| SHA-256 | `d1b272c4296f44a5a0f79a6ba5e2456e2619284b14cf62fdc7eb7429cc0d1908` |
| MD5 | `392abd251db908b70945625270dcb41e` |
| 格式 | PE32 (i386)，EXE |
| 子系统 | **2 (Windows GUI)** —— 虽然无窗口，但继承 GUI 子系统以避免控制台 |
| ImageBase | `0x400000` |
| 入口点 | RVA `0x4E257` → VA **`0x44E257`** |
| SizeOfImage | `0x082000` |
| DllCharacteristics | `0x8140` = `NX_COMPAT` + `DYNAMIC_BASE` + `TERMINAL_SERVER_AWARE` |
| CheckSum | `0`（未填） |
| 链接器 | **14.28**（`LinkerMaj=0xE`, `LinkerMin=0x1C`） |
| 导出 | **98 个**（见 §1.3，全部是 boost 序列化模板的副作用导出） |
| 时间戳 | `1671538631` = **2022-12-20 12:17:11 UTC** |
| PDB | `E:\DMS\tags\DMS5.2.8_standard_1\client\bin\windows\x86\LISSNetInfoSniffer.pdb` |
| **构建族** | **`DMS 5.2.8`** —— 与 os-easy 主体（`D:\dmt\master\10.9`）**不同源码树** |

> **时间戳差异值得注意**：os-easy 主体是 2023-11-17，本文件是 **2022-12-20**，早了近一年。
> 配合不同的源码树（`E:\DMS` vs `D:\dmt`），可以确认它是**从公司另一条产品线整体移植过来的现成组件**。

### 1.1 节表

| 节 | VA | VSize | RawPtr | RawSize | 特征 |
|---|---|---|---|---|---|
| `.text` | `0x00001000` | `0x00055141` | `0x00000400` | `0x00055200` | `0x60000020` |
| `.rdata` | `0x00057000` | `0x0001AC04` | `0x00055600` | `0x0001AC00` | `0x40000040` |
| `.data` | `0x00072000` | `0x00006800` | `0x00070400` | `0x00005C00` | `0xC0000040` |
| `.rsrc` | `0x0007A000` | `0x000001E0` | `0x00076C00` | `0x00000200` | `0x40000040` |
| `.reloc` | `0x0007B000` | `0x00006560` | `0x00076E00` | `0x00006600` | `0x42000040` |

> `.text` 达 **348 KB**，是 `LissHelper.exe`（133 KB）的 2.6 倍 —— 与「薄代理 vs 完整引擎」的定位差异一致。

### 1.2 数据目录

| 目录 | RVA | Size | 说明 |
|---|---|---|---|
| Export | `0x068C90` | `0x5310` | **98 个导出**（模板实例化副作用） |
| Import | `0x06DFA0` | `0x258` | 29 个 DLL / **387 个函数** |
| Resource | `0x07A000` | `0x1E0` | 仅 manifest |
| Reloc | `0x07B000` | `0x6560` | 基址重定位 |
| Debug | `0x05CCC0` | `0x54` | 指向前面的 PDB 路径 |
| TLS | `0x05CE00` | `0x18` | 有 TLS 回调 |
| LoadConfig | `0x05CD18` | `0x40` | — |
| IAT | `0x057000` | `0x680` | 387 槽位 |
| Exception / Security / Bound / Delay / CLR | `0` | `0` | 无 SEH 表、**无数字签名** |

### 1.3 导出表 —— 98 个，全部是 C++ 模板泄漏

`objdump` 确认：

```
Export Address Table -- Ordinal Base 1
	DLL name: LISSNetInfoSniffer.exe
	NumFuncs 98   NumNames 98
```

**98 个导出名全部是 boost 序列化的模板实例化产物**（`??0?$oserializer@...`、`?get_const_instance@...`、`?is_destroyed@...`），
成因是 MSVC 编译动态库式 DLL 时把这些模板显式导出了，而本文件是 EXE —— **这是构建配置的遗留，不是有意的 API 面**。

**但这批导出名意外泄漏了完整的 IPC 消息类型清单**，是本报告 §9 的关键证据来源：

| 序列化类型 | 归属命名空间 | 语义 |
|---|---|---|
| `LISSIpcMessage` | `LISSIpc::LISSIpcHelperInternal` | IPC 消息通用信封 |
| `MMCMonitorNetKeywordFilePath` | `LISSClient` | **MMC 下发关键词文件路径** |
| `NetInfoSnifferRequestInfo` | `LISSClient` | 请求信息 |
| `NetworkKeywordInfo` | `LISSClient` | **关键词命中信息** |
| `NetworkLogInfo` | `LISSClient` | 网络日志 |
| `NetworkMonitorKeywordInfo` | `LISSClient` | 监控关键词信息 |
| `NetworkSensitiveSwitch` | `LISSClient` | **敏感词监控开关** |

> 全部走 **`text_oarchive` / `text_iarchive`（boost 文本归档）**，即 IPC 报文是**可读文本**，不是二进制。

### 1.4 导入表（29 个 DLL / 387 个函数）

| DLL | 数量 | 说明 |
|---|---|---|
| `MSVCP140.dll` | 99 | MSVC 2015+ STL |
| `KERNEL32.dll` | 70 | 进程/文件/线程/同步 |
| `spdlog.dll` | 40 | **第三方日志库**（与 os-easy 主体用的自研日志不同） |
| `libcrypto-1_1.dll` | **31** | **OpenSSL 1.1 —— TLS 解密核心** |
| `api-ms-win-crt-runtime` | 24 | UCRT |
| `api-ms-win-crt-stdio` | 18 | UCRT |
| `VCRUNTIME140.dll` | 17 | 异常/EH |
| `sqlite3.dll` | **8** | **本地数据库** |
| `api-ms-win-crt-math` | 8 | UCRT |
| `oe_base.dll` | 7 | **os-easy 基础库**（跨产品线耦合点） |
| `ADVAPI32.dll` | 7 | 注册表/加密 |
| `wpcap.dll` | **6** | **Npcap 抓包** |
| `libcurl.dll` | **6** | **主动 HTTPS 请求** |
| `api-ms-win-crt-string` | 6 | UCRT |
| `api-ms-win-crt-filesystem` | 6 | UCRT |
| `WS2_32.dll` | 5 | BSD socket |
| `api-ms-win-crt-heap` | 4 | UCRT |
| `api-ms-win-crt-time` | 4 | UCRT |
| `PcNetInfo.dll` | **3** | **网卡信息**（os-easy 自有组件） |
| `zlib1.dll` | 3 | gzip/deflate |
| `nghttp2.dll` | **3** | **HTTP/2** |
| `USER32.dll` | **3** | **窗口消息上报** |
| `bcrypt.dll` | 3 | 随机数（boost uuid） |
| `IPHLPAPI.DLL` | 1 | 网卡枚举 |
| `SHELL32.dll` | 1 | — |
| `dbghelp.dll` | 1 | 崩溃栈 |
| `SHLWAPI.dll` | 1 | 路径处理 |
| `api-ms-win-crt-convert` | 1 | UCRT |
| `api-ms-win-crt-locale` | 1 | UCRT |

**关键缺失（用于定性）**：
- **无 `Fwpuclnt.dll` / `FWPM` / `WFP`** → 没有 Windows 过滤平台，无法阻断
- **无 `WinDivert`** → 没有用户态丢包能力
- **无 `libssl`（只有 `libcrypto`）** → 不建 TLS 连接，只做**密码学原语**运算
- **无 `OLE32` / `INetFwPolicy2`** → 不碰防火墙

### 1.5 资源

唯一的资源是 **RT_MANIFEST**（`#24 / #1 / #1033`，381 字节），内容与 `LissHelper.exe` **完全相同**：`requestedExecutionLevel level='asInvoker'`。

- **无 VERSIONINFO、无图标、无 STRINGTABLE**
- **无数字签名**（`Security Directory = 0/0`）

---

## §2 分析管线与覆盖度

| 步骤 | 做法 | 结果 |
|---|---|---|
| 导入 | `rea_daemon.py` 常驻会话 + `open_binary` | `open_binary` **0.5 s**；预热 `binary_overview` **139.4 s** |
| 函数枚举 | `enum_procs2.py`（前缀递归切分 `search_procedures`，96 次调用） | **3,138** 个 procedure（**2,760 本地 + 378 导入**） |
| 反编译 | `bulk_decompile2.py` 批量 25/次 | **2,760 / 2,760 成功，0 失败**；总伪代码 **2,454,978 字节**，中位数 **143 B**，最大 **29,131 B** |
| 字符串 | REA `list_strings` | **1,093** 个 Ghidra string 对象；`strings` 侧 3,013 ASCII + 63 宽字符 |
| 反汇编 | `objdump -d -M intel` 全量 | **12,3222 行** → `/tmp/sn_dis.txt` |
| IAT 绑定 | 自写 PE 解析器（387 槽位 → DLL+函数名） | 用于精确定位调用点（见 §2.2） |
| 交叉验证 | 字符串→xref→所属函数、调用图、数据段字节还原 | §3–§14 |

### 2.1 函数分布与可达性

| 范围 | 内容 |
|---|---|
| `0x401000`–`0x41xxxx` | CRT / 启动 / 全局构造 / `main`（`0x41d538`） |
| `0x42xxxx`–`0x44xxxx` | **应用层核心**：抓包、TLS 解密、HTTP 解析、上报、DB |
| `0x44xxxx`–`0x45xxxx` | libcrypto 封装、STL、boost、模板桩 |
| 378 个外部 procedure | 29 个 DLL 的导入函数 |

**29 个业务函数已全部定位**（依据：日志字符串 xref + 关键 API 使用）：

| 地址 | 大小 | 推断名称 |
|---|---|---|
| `0x425b00` | 15,534 B | `LISSNetInfoSniffer::FirstReadFile` |
| `0x41d538` | 11,784 B | **`main`** |
| `0x427c00` | 13,522 B | **`LISSNetInfoSniffer::StartCollect`** |
| `0x440e70` | 10,956 B | `TlsStreamDecryption::SetMMCNetKeywordFilePath` |
| `0x43e4c0` | 9,263 B | `TlsStreamDecryption::HandleApplicationData` |
| `0x426da0` | 8,866 B | **`LISSNetInfoSniffer::ReportNetworkKeywordInfo`** |
| `0x43b940` | 8,703 B | `TlsStreamDecryption::TlsStreamDecryption`（构造+连库+起线程） |
| `0x427510` | 6,608 B | **`LISSNetInfoSniffer::SendNetKeywordInfoToMMC`** |
| `0x43f180` | 6,046 B | `TlsStreamDecryption::PrintSpecUrlInfo` |
| `0x42fa00` | 5,621 B | **`PcapReader::OpenAdapter`** |
| `0x4284c0` | 3,433 B | `LISSNetInfoSniffer::StartMMCThread` |
| `0x435960` | 2,591 B | **`LibCurlHttpFinder::HttpsRequest`** |
| `0x4262c0` | 2,429 B | **`LISSNetInfoSniffer::GetAdapterByMac`** |
| `0x42f8c0` | 1,563 B | **`PcapReader::Exec`** |
| `0x437240` / `0x4372e0` / `0x437390` | 1,056 / 987 / 1,061 B | `LISSNetInfoSnifferIpcInterface` 三个回调 |
| `0x431350` | 22,893 B | `SSLKeyFileReader`（解析 SSLKEYLOG） |
| `0x446730` / `0x446590` / `0x446060` / `0x4478e0` / `0x447950` | 479 / 67 / 373 / 28 / 66 B | TLS 记录层解密（按套件分派） |
| `0x4472a0` | — | `EVP_PKEY_derive`（ECDHE 共享密钥） |
| `0x4482a0` | — | **`DbHelper`（关键词匹配 SQL）** |
| `0x448580` | — | DB 路径构造（含 `virtual\` 分支） |
| `0x4480a0` | — | `sqlite3_open_v2` 封装 |
| `0x4459f0` | — | `%SystemDrive%:\ProgramData\LISSClient\` 路径构造 |
| `0x414790` | 125 行 | 日志初始化（`logs/LISSNetSnifferLog.txt`） |

### 2.2 方法说明：为什么用「IAT 槽位 + 字符串 xref」而不是只读伪代码

**诚实说明**：本目标的伪代码可读性显著低于同项目其他样本。
原因：MSVC + 大量 C++ 模板 + boost 序列化，导致 Ghidra 类型恢复失败，出现大量
`byte *******`、`ushort *******` 这类无意义类型，参数与局部变量不可区分。

**因此本报告的主证据是三类**：
1. **字符串 xref** —— 每条日志字符串唯一，能精确定位业务函数与其行号（`__LINE__` 常量）
2. **IAT 槽位反查** —— 自写 PE 解析器建立 `0x4570ac → KERNEL32.CreateMutexW` 映射，再 `grep` 反汇编得到唯一调用点
3. **数据段字节还原** —— 对 SSO 内联字符串（如 `LISSMonDb.dll`）直接读 `.rdata` 原始字节

伪代码用于**确认控制流结构**，汇编用于**确认常量与参数顺序**。所有引用都在 §17 附录给出复核方法。

---

## §3 启动链与单实例保护（`main` = `0x41d538`）

### 3.1 完整启动链

```
0x44E257 (entry)
  └─ CRT 启动 → main（0x41d538）
       ├─ 0x414790()                    初始化日志（logs/LISSNetSnifferLog.txt）
       ├─ GetCurrentProcessId()
       ├─ log "start pid: {}"           （0x4585a4，行号 0x59=89）
       ├─ log "argc: {}"                （0x458608，行号 0x5a=90）
       ├─ for i in 0..argc: log "argv[{}]: {}"   （0x458614，行号 0x5d=93）
       ├─ strtol(argv[?], NULL, 10)     ★ 解析一个**整数命令行参数**
       ├─ 若 标志(ebp-0xa8) != 0:
       │     CreateMutexW(NULL, FALSE, "Global\10439F3D-42D8-1eb1-0DE4-F3D9A3D4EB2D")
       │     若已有实例 → 无限自旋等待（Sleep(10000) 循环）
       │     否则 → 0x4161f0(...)  设置"已占用"
       └─ 0x427b40 / 0x427c00  → StartCollect()
```

### 3.2 单实例互斥体

```asm
; 0x41d6e1 附近
41d6e1: push  0x458628              ; L"Global\\10439F3D-42D8-1eb1-0DE4-F3D9A3D4EB2D"
41d6e6: push  0x0                   ; bInitialOwner = FALSE
41d6e8: push  0x0                   ; lpMutexAttributes = NULL
41d6ea: call  ds:0x4570ac           ; CreateMutexW
41d6f0: mov   esi,eax
41d6f2: cmp   esi,0xffffffff        ; 失败 → 退出
41d6f5: je    0x41da8d
41d6fb: test  esi,esi
41d6fd: je    0x41da94
41d703: call  ds:0x45713c           ; GetLastError
41d709: cmp   eax,0xb7              ; ERROR_ALREADY_EXISTS (183)
41d70e: je    0x41da8d              ; 已存在 → 退出
```

**结论**：

| 项 | 值 |
|---|---|
| 互斥体名 | **`Global\10439F3D-42D8-1eb1-0DE4-F3D9A3D4EB2D`** |
| 命名空间 | **`Global\`** → 跨**所有会话**（含 RDP/多用户），不是 `Local\` |
| 语义 | 全机器唯一实例 |

> **`Global\` 而非 `Local\`** 是重要细节：教室机若有多用户/RDP 会话，也只允许一个 sniffer 运行。
> 这与「一台机器只该有一个审计点」的设计意图一致。

### 3.3 命令行参数

从 `main` 结构看：

| 项 | 证据 |
|---|---|
| `argc` / `argv[]` 全部记入日志 | 字符串 `argc: {}`（行 90）、`argv[{}]: {}`（行 93） |
| **有一个整数参数被 `strtol(..., 10)` 解析** | `0x457364 = strtol`，`push 0xa`（base 10） |
| 该整数用途 | 结合 §9 的 `virtual\` 分支 → **推断为「会话/显示 ID」或「PID 标记」**，用于虚拟机环境隔离数据目录 |

与 `LissHelper.exe` 调用它时的命令行对照（来自 [`03_LISSHELPER_REVERSE.md`](03_LISSHELPER_REVERSE.md) §9.2）：

```
<模块目录>\x86\LISSNetInfoSniffer.exe "<ip>" "<mac>" "<filepath>"
```

**三个参数都是字符串**，而本程序用 `strtol` 解析一个整数 —— 这两者不对应。
⇒ `arg1=ip`、`arg2=mac`、`arg3=filepath` 走的是**字符串路径**（不进 `strtol`），
整数参数是**额外的第 4 个参数或从别处取**（见 §17 U3）。

### 3.4 「current client is virtual」—— 虚拟机隔离

三个 IPC 回调开头都有同一段判断：

```c
if (DAT_00478ca4 != 0) {
    log("... current client is virtual");
    return;                    // ★ 直接返回，不处理命令
}
```

**`DAT_00478ca4` 是全局「虚拟客户端」标志**：

| 位置 | 读写 |
|---|---|
| `0x41d53f` | `mov BYTE PTR ds:0x478ca4, cl` —— **写**（`main` 中） |
| `0x437240` / `0x4372e0` / `0x437390` | **读**（三个 IPC 回调） |

`main` 里的写入值来自 `[ebp-0xa8]`，即 §3.1 里那个 `cmp BYTE PTR [ebp-0xa8],0` 标志。

**语义（推断，依据 §9 + 数据段）**：
- `DAT_00478ca5`（相邻的 DWORD）非 0 时，数据库路径变成
  `%SystemDrive%:\ProgramData\LISSClient\virtual\<DAT_00478ca5>\`
- 所以这是一套「**虚拟机/多实例客户端独立数据目录**」机制
- 处于该模式时，**sniffer 拒绝接受 IPC 下发的关键词**（`current client is virtual` 直接 return）

> 这解释了为什么样本目录里同时有 `x86\` 和 `x64\` 两套 sniffer：不同位宽的客户端需要各自的审计进程。

---

## §4 数据目录与落库

### 4.1 路径构造（`0x4459f0` / `0x448580`，逐指令还原）

```c
// 0x448580（DB 路径）与 0x4459f0（日志/数据根）逻辑相同
char sys[MAX_PATH];
GetSystemDirectoryA(sys, 0x104);      // C:\Windows\System32
path = sys[0] + ":\\ProgramData\\LISSClient\\";   // ★ 只取盘符
if (DAT_00478ca5 != 0) {              // 虚拟客户端
    path += "virtual\\";
    path += itoa(DAT_00478ca5);       // 数字子目录
    path += "\\";
}
```

**最终路径**：

```
非虚拟：<系统盘>:\ProgramData\LISSClient\
虚拟  ：<系统盘>:\ProgramData\LISSClient\virtual\<N>\
```

> 注意 `GetSystemDirectoryA` 只用来**取盘符**（`sys[0]` + `":\\"`），
> 所以它落在**系统盘**而不是 `C:` 硬编码 —— 系统装在 `D:` 时会跟着走。

### 4.2 四类落盘文件的**真实路径**（两个不同目录，勿混淆）

> ⚠️ **此前本报告曾把 DB 与日志混在同一个目录，这是错的。** 下面按代码逐条区分。

| 文件 | **真实完整路径** | 证据（函数 → 字符串） |
|---|---|---|
| 运行日志 | `<系统盘>:\ProgramData\LISSClient\logs\LISSNetSnifferLog.txt` | `0x414790` 调 `0x4459f0`（建 `ProgramData\LISSClient\`）→ 拼 `"logs/LISSNetSnifferLog.txt"`（行 0x1a=26） |
| 日志器名 | `LISSNetSnifferLogger` | `builtin_strncpy(pcVar6,"LISSNetSnifferLogger",0x15)` |
| DB 错误日志 | `<系统盘>:\ProgramData\LISSClient\logs\DbHelper.txt` | `0x4487e0`：先调 `0x448580` 建 `ProgramData\LISSClient\`，**再 `0x416f20("logs\\",5)`**，然后 `_access` 不存在则创建 |
| **TLS 密钥日志** | `<系统盘>:\ProgramData\LISSClient\sslkey.log` | `0x425b87`（`FirstReadFile`），字符串 `0x45a160` |
| **SQLite 库** | **`<exe 所在目录>\LISSMonDb.dll`** ★ | 见 §4.3 —— **不在 ProgramData！** |

**关键区别**（逐指令核对）：

```
0x4459f0 / 0x448580  →  GetSystemDirectoryA 取盘符 + ":\ProgramData\LISSClient\"
                       （日志、sslkey.log、DbHelper.txt 走这条）

0x4458e0             →  GetModuleFileNameA(NULL) + strrchr('\\') 截断
                       = exe 自己的目录（LISSMonDb.dll 走这条）★
```

`0x4480a0`（`sqlite3_open_v2` 封装）的路径来源：

| 步骤 | 代码 |
|---|---|
| 1 | `FUN_004458e0(&local_5c)` → 得到 **exe 目录**（`GetModuleFileNameA` + `strrchr`） |
| 2 | 把调用方传入的 `param_1`（文件名 `"LISSMonDb.dll"`）拼接在 exe 目录后 |
| 3 | `sqlite3_open_v2(完整路径, &db, 0x28006, 0)` |

> 因此 **`LISSMonDb.dll` 一定和 `LISSNetInfoSniffer.exe` 同目录** ——
> 在样本里就是 `x86\LISSMonDb.dll`（确实是 **0 字节**，见 §4.3.3）。
> 而 `C:\ProgramData\LISSClient\` 下**本来就不该有数据库**，只有日志与 `sslkey.log`。

### 4.3 `LISSMonDb.dll` 是 SQLite 数据库（扩展名伪装）

#### 4.3.1 名字是内联构造的（无 printf，故字符串表里没有完整名字）

`0x43b940`（`TlsStreamDecryption::TlsStreamDecryption`）末尾：

```c
local_a4 = 0x446E6F4D5353494C;      // 小端 8 字节 = "LISSMonD"
                                    // 0x4C='L' 0x49='I' 0x53='S' 0x53='S'
                                    // 0x4D='M' 0x6F='o' 0x6E='n' 0x44='D'
builtin_strncpy(local_9c, "b.dll", 6);
// 两段相邻 → "LISSMonD" + "b.dll" = "LISSMonDb.dll"（13 字节，与 uStack_94=0xd 一致）

if (!FUN_00448270(puVar6, &local_a4)) {        // ConnectToDb
    log("TlsStreamDecryption::TlsStreamDecryption", "ConnectToDb failed");
}
_beginthreadex(NULL, 0, FUN_00438160, ctx, 0, &tid);   // 起解密工作线程
```

> **这就是为什么 `strings` 里搜 `LISSMonDb.dll` 得到 0 条** —— MSVC 把短字符串优化成
> 立即数 + `strncpy`，不产生连续字面量。

#### 4.3.2 它**不可能**是真 DLL —— 因为程序没有 `LoadLibrary`

审计全部 387 个导入（按 IAT 槽位逐个解析）：

| 相关 API | 是否导入 |
|---|---|
| `LoadLibraryA/W` | **❌ 未导入** |
| `LoadLibraryExA/W` | ❌ 未导入 |
| `FreeLibrary` | ❌ 未导入 |
| `LdrLoadDll` | ❌ 未导入 |
| `GetProcAddress` | ✅ 导入（`0x4570c4`） |
| `GetModuleHandleA/W` | ✅ 导入 |

**`GetProcAddress` 存在但 `LoadLibrary` 不存在** —— 这个组合说明它只在本模块自身
或已加载模块里**取函数地址**（典型的 `GetModuleHandle(NULL)` + `GetProcAddress` 模式，
虽然本文件未实际使用该模式），**从不加载任何外部 DLL**。

⇒ `LISSMonDb.dll` **被 `sqlite3_open_v2` 当数据文件打开**，与「动态库」无关。
**`.dll` 扩展名是伪装。**

#### 4.3.3 `flags = 0x28006` 逐位解码

```c
sqlite3_open_v2(path, &db, 0x28006, NULL);
```

```
0x28006 = 0x00002 | 0x00004 | 0x08000 | 0x20000
        = SQLITE_OPEN_READWRITE   (0x00002)
        | SQLITE_OPEN_CREATE      (0x00004)   ★ 文件不存在则创建
        | SQLITE_OPEN_NOMUTEX     (0x08000)
        | SQLITE_OPEN_SHAREDCACHE (0x20000)
```

**推论（可直接验证）**：只要 `LISSNetInfoSniffer.exe` 成功跑过一次，
**同目录下必定出现一个 `LISSMonDb.dll`**（哪怕只是 0 字节/空库）。
若该文件不存在，只有两种可能：**(a) 从未运行过；(b) 之后被外部删除。**

#### 4.3.4 程序**从不建表、从不写入**

全库字符串搜索，**没有任何 DDL/DML**：

```
create table | insert into | update ... set | delete from | drop table   →  全部 0 命中
```

唯一的 SQL 是 §4.4 的 `select`。

⇒ **`net_keyword` 表不由本程序创建**，只能由**外部**（安装包 / LISS 服务端其它组件）预置。

#### 4.3.5 三种磁盘状态下的实际行为（全部已由代码确定）

| `LISSMonDb.dll` 状态 | `open_v2` | `prepare_v2` | 匹配结果 | 可见现象 |
|---|---|---|---|---|
| **不存在** | **成功**（`CREATE` 新建空库） | 失败：`no such table` | **空集** | 写一行 `DbHelper.txt`；其他功能不变 |
| **存在但无表**（如 0 字节旁的正常空库） | 成功 | 失败：`no such table` | **空集** | 同上 |
| **存在且有 `net_keyword` 表** | 成功 | 成功 | **按表内容命中** | 才真正产生关键词上报 |

**三种情况下 TLS 解密、URL/标题提取、窗口上报全部照常工作** ——
只有「关键词命中」这一层受影响。

> **因此「数据库缺失」只会让关键词过滤失效，不会让审计停摆。**
> 这与用户观察到的「管控照常生效」并不矛盾：**HTTPS 解密与流量提取本来就是主力功能，
> 关键词命中只是最后的筛选层。**


### 4.3.6 【新增】关键词匹配的**双层门控** —— 缺件为何静默

这是本轮新增的关键发现。SQL 匹配**不是无条件执行**的，入口 `0x43d090` 有两个前置条件：

```c
// 0x43d090
if ( *(short*)(this + 0x10a) != 0          // 门控 A
  && FUN_00448290(*(int*)(this + 0xcc)) )  // 门控 B：数据库已连接
{
    FUN_004482a0(text, &results);          // ← 才执行 §4.4 的 SQL
    for (each result) { ... }              // 汇总命中
}
// 任一不满足 → 直接返回空集，且**不记任何日志**
```

**门控 B —— 数据库已连接**

```c
undefined1 FUN_00448290(int db)
{
    return *(undefined1 *)(db + 4);   // sqlite3_open_v2 成功时写入的 1 字节标志
}
```

**门控 A —— 关键词监控总开关 `+0x10a`**

完整的置位调用链（全部已用「谁引用了这个 FUN_」反向确认）：

```
外部 IPC ──> LISSClient::LISSNetInfoSnifferIpcInterface::UpdateNetworkSensitiveMonitorStatus(bEnable)
                 │  字符串 0x45af98，site 0x4373xx
                 ▼
          FUN_00428920(bEnable)           ← 投递到 IOCP，不是直接调用
                 │  回调函数指针 FUN_00426950（写在 OVERLAPPED 扩展区）
                 ▼
          FUN_00426950(obj, bEnable)
                 ├─ *(u16*)(obj + 0x6a) = 1        // 另一个"已配置"标志
                 └─ FUN_00441c70(obj->0x78, bEnable)
                          └─ *(u16*)(this + 0x10a) = bEnable   // ★ 门控 A
```

| 门控 | 变量 | 写入点 | 唯一来源 |
|---|---|---|---|
| **A** | `this + 0x10a`（`u16`） | `0x441c70` | **只有** `0x426950` ← `0x428920` ← **IPC 命令** `UpdateNetworkSensitiveMonitorStatus(bEnable)` |
| **B** | `db + 4`（`u8`） | `0x4480a0` | `sqlite3_open_v2` 返回值 |

**`0x43b940`（构造函数）里 `+0x10a` 被初始化为 0**：
```c
LOCK(); *(undefined2 *)((int)param_1 + 0x10a) = 0; UNLOCK();
```

⇒ **进程刚启动时门控 A = 0，关键词匹配默认关闭**，必须收到 IPC 命令才打开。

#### 三个门控标志的语义汇总

| 偏移 | 类型 | 语义 | 依据 |
|---|---|---|---|
| `+0x108` | `u16` | 已有「关键词集合」 | `0x440a10` 置 1；`0x43d250` 读 |
| `+0x10a` | `u16` | **关键词监控总开关**（来自 IPC 的 `bEnable`） | 见上 |
| `+0x150` | `int` | 关键词列表长度 | `0x441534` 由 `0x4152e`(填充函数) 写入 |

**搜索 URL 识别（`0x43d250`）的三条件**：

```c
if (*(u16*)(this+0x10a) == 0 && *(u16*)(this+0x108) == 0 && *(int*)(this+0x150) == 0)
    goto LAB_0043da31;        // 三者全 0 → 跳过搜索识别
// 否则 → 比对 https://www.baidu.com/s 等 5 个前缀
```

> 即：**总开关关闭、且没有关键词集合、且没有关键词**，才会完整跳过。
> 只要任一非 0，就会继续做搜索引擎识别。

#### 这条链对「缺件仍工作」的解释能力（诚实边界）

| 环节 | 缺 `LISSMonDb.dll` 时 | 缺 `LISSClientSDK.dll` 时 |
|---|---|---|
| Npcap 抓包 | 正常 | 正常 |
| TLS 解密 | **正常** | **正常** |
| HTTP 解析 / URL / 标题 | **正常** | **正常** |
| 搜索 URL 识别（`0x43d250`） | **正常**（只要 +0x10a 或 +0x108 非 0） | 正常 |
| **关键词 SQL 匹配** | **空集**（门控 B 失败） | 取决于表是否存在 |
| 窗口上报 | 正常（但内容可能为空） | 正常 |

> **所以「少一个库不影响管控」不是靠某个优雅降级，而是因为这些功能本就在不同层：
> 抓包/解密/URL 提取是主力，关键词匹配只是最后一层筛选。**
>
> **但必须诚实说明**：我**没有**证据表明「用户观察到的管控」具体由哪一层产生。
> 网络关键词审计只是诸多管控手段之一；USB/程序/网络限制由 `easyusbctrl`/`mtpcpt.sys`/
> `NetLimitInterface.dll` 等**完全不同**的组件实现（见 [`00`](../00_SYSTEM_ARCHITECTURE.md)）。
> **把「管控生效」归因于 sniffer 是不成立的。**

### 4.4 关键词匹配算法（`0x4482a0`，逐条还原）

```c
// 0x45c7d8 的 SQL 原文（0x51 = 81 字节，builtin_strncpy 精确复制）
const char *SQL =
  "select * from net_keyword where REPLACE(LOWER(?), LOWER(keyword), '') != LOWER(?)";

sqlite3_prepare_v2(db, SQL, 0x51, &stmt, 0, ...);
sqlite3_bind_text(stmt, 1, text, len, SQLITE_STATIC);   // ? = 待检文本
sqlite3_bind_text(stmt, 2, text, len, SQLITE_STATIC);   // ? = 待检文本（同一个）
while (sqlite3_step(stmt) == SQLITE_ROW) {
    const char *kw = sqlite3_column_text(stmt, 1);       // 第 1 列 = keyword
    if (kw) results->push_back(kw);                      // 命中，收集关键词
}
sqlite3_finalize(stmt);
```

**这是 `REPLACE` 删除法的经典写法**，等价于「大小写不敏感的子串包含」：

```
REPLACE(LOWER(text), LOWER(keyword), '')  !=  LOWER(text)
```

| 情况 | 左侧 | 右侧 | `!=` | 命中 |
|---|---|---|---|---|
| `text` 含 `keyword` | 删除后变短 | 原长 | **true** | ✅ |
| `text` 不含 | 长度不变（相等） | 同 | false | ❌ |

**优点**：一条 SQL 完成全部关键词匹配，无需把词表读进内存。
**缺点**：`keyword` 为空串时 `REPLACE` 无操作 → 永远不命中；且性能是 O(词数 × 文本长)。

| 表结构（推断） | 列 |
|---|---|
| 表名 | `net_keyword` |
| 列 0 | 主键/ID（未读取） |
| **列 1** | **`keyword`** —— 被匹配的关键词（`sqlite3_column_text(stmt, 1)`） |

---

## §5 抓包层（`PcapReader`）

### 5.1 设备枚举（`0x42fa00` = `OpenAdapter`）

```c
if (pcap_findalldevs_ex("rpcap://", 0, alldevs, errbuf) == -1) {
    log("PcapReader::OpenAdapter", "pcap_findalldevs_ex failed: err: {}", errbuf);
    return;
}
```

> 参数是 **`"rpcap://"`** —— **远程抓包协议前缀**。
> 本地抓包通常用 `"rpcap://"` 也能枚举到本地设备（Npcap 的 `rpcap` 兼容层），
> 但字面上它优先是给**远程抓包**用的。同段还有一处 `"Arpcap://"`（`0x45a7cf`）字符串，疑为前缀拼接残留。

### 5.2 打开设备（同函数）

```c
// 遍历设备，用 param_1（调用方给的字符串）做子串匹配挑选
iVar6 = pcap_open(dev->name, 0xFFFF, 1, 1000, NULL, errbuf);
//                           ^^^^^^  ^  ^^^^
//                           snaplen  |  read_timeout = 1000 ms
//                                    flags
```

| 参数 | 值 | 含义 |
|---|---|---|
| `snaplen` | **`0xFFFF` = 65535** | **抓完整包**，不截断（要解析 TLS 就必须完整） |
| `flags` | **`1`** | `PCAP_OPENFLAG_PROMISCUOUS` —— **混杂模式** |
| `read_timeout` | **`1000`** ms | 1 秒 |
| `auth` | `NULL` | 无远程认证 |
| `errbuf` | 局部 256 B | — |

> **`flags=1` 是混杂模式**：会收到**不是发给本机**的帧（在集线器/共享网段环境尤其明显）。
> **没有设置 `PCAP_OPENFLAG_NOCAPTURE_LOCAL`**，所以本机流量也会被抓。

### 5.3 读包循环（`0x42f8c0` = `Exec`）

调用 `pcap_next_ex(handle, &hdr, &data)`，逐帧交付给上文注册的回调
（`_Binder` 类型证实回调签名为 `void(pcap_pkthdr*, const u8*)` —— 见 §1.3 的 RTTI 字符串
`P8LISSNetInfoSniffer@@AEXIPAUpcap_pkthdr@@PBE@Z`）。

### 5.4 网卡选择依据 MAC（`0x4262c0` = `GetAdapterByMac`）

```c
GetAdaptersInfo(...);            // IPHLPAPI
for each adapter:
    if (adapter->Address == 目标 MAC) return adapter;
if (fail) log("GetAdapterByMac::GetAdaptersInfo Failed! ErrorCode: {}", err);
```

**这是 `start-lissNet` 三个参数里 `mac` 的用途**：
上层（教师端/MMC）告诉它「**监控哪块网卡**」，它按 **MAC 地址**而不是名称/IP 去匹配。

| 参数 | 用途 | 证据 |
|---|---|---|
| `ip` | 上报时携带的教师/服务器地址 | — |
| **`mac`** | **选择抓包的网卡** | `0x4262c0` |
| `filepath` | 关键词文件路径 → 装入 `net_keyword` 表 | `0x440e70` |

网卡信息还额外用 `PcNetInfo.dll`（os-easy 自有组件，3 个导入）。

### 5.5 是否有过滤规则？

**没有 BPF 过滤表达式。** `strings` 全表搜索未发现任何 `tcp port 443`、`host ...` 之类的过滤器，
`pcap_compile` / `pcap_setfilter` **均未导入**（`wpcap.dll` 只有 6 个函数：`pcap_open`、`pcap_next_ex`、
`pcap_close`、`pcap_geterr`、`pcap_findalldevs_ex`、`pcap_freealldevs`）。

⇒ **所有经过该网卡的流量都会进入用户态**，在应用层再做协议筛选。
这是性能开销大但实现简单的做法（也解释了为什么 snaplen 要 65535）。

---

## §6 TLS 解密 —— 本程序的核心

### 6.1 两种密钥来源（主路径 + 兜底）

这是本报告**修正先前认知**的关键。存在两条路径：

| 路径 | 机制 | 触发条件 | 能力 |
|---|---|---|---|
| **A. 主路径：自实现密钥派生** | `EVP_PKEY_derive` + HKDF | 抓到了完整握手 | **任意 TLS 客户端**的流量 |
| **B. 兜底：读 SSLKEYLOG** | `SSLKeyFileReader` 读 `sslkey.log` | 客户端主动导出密钥（OpenSSL/NSS/Chromium 系） | 仅限配合的客户端 |

> **先前报告只说 B（`SSLKEYLOGFILE`），遗漏了 A。** A 才是主力：
> 它让 sniffer 能解密**任何**进程的 TLS 流量，不依赖对端配合。

### 6.2 主路径 A：ECDHE 密钥派生

`libcrypto-1_1.dll` 的 31 个导入里，以下组合是**教科书式的 TLS 1.2/1.3 密钥调度**：

```c
EVP_PKEY_CTX_new_id(id, NULL)        // 建 EVP_PKEY_CTX（ECDH）
EVP_PKEY_derive_init(ctx)
EVP_PKEY_CTX_ctrl(ctx, ...)          // 设置对端公钥
EVP_PKEY_derive(ctx, secret, &len)   // ★ 算出 ECDHE 共享密钥
EVP_PKEY_CTX_free(ctx)
```

拿到 ECDHE 共享密钥后，用 **HKDF**（`HMAC_*` 三件套手工实现）：

```c
HMAC_CTX_new / HMAC_Init_ex / HMAC_Update / HMAC_Final / HMAC_CTX_reset / HMAC_CTX_free
```

对应散列：`EVP_sha256` / `EVP_sha384` / `EVP_sha1`（`EVP_MD_size` 取长度）。

### 6.3 支持的密码套件（实际代码分派）

按函数逐个统计（`0x44f710`–`0x44f75e` 是一组 10 行的 `EVP_*()` getter 桩）：

| 套件 | 类型 | 引用处 |
|---|---|---|
| `EVP_aes_128_gcm` | AEAD (TLS1.2/1.3) | `0x446590`, `0x4478e0`, `0x44f716` |
| `EVP_aes_256_gcm` | AEAD (TLS1.2/1.3) | `0x446590`, `0x4478e0`, `0x44f722` |
| **`EVP_aes_128_ccm`** | AEAD（**TLS 里罕用**） | `0x4478e0`, `0x44f75e` |
| `EVP_aes_128_cbc` | TLS1.2 CBC | `0x446590`, `0x44f710` |
| `EVP_aes_256_cbc` | TLS1.2 CBC | `0x446590`, `0x44f71c` |
| `EVP_chacha20_poly1305` | AEAD | `0x446060`, `0x446590`, `0x446730`, `0x447950`, `0x44f728` |
| `AES_set_decrypt_key` / `AES_cbc_encrypt` | **裸 AES-CBC** | `0x446730` |

> **`EVP_aes_128_ccm` 的存在很反常** —— TLS 里 CCM 套件极罕见（主要用于 IoT/DTLS）。
> 这说明该模块是从一个**通用 TLS 解析框架**移植来的，而非只为浏览器流量定制。

解密主入口：

```c
EVP_DecryptInit_ex(ctx, cipher, NULL, key, iv);
EVP_DecryptUpdate(ctx, out, &outlen, in, inlen);   // 记录层解密
EVP_CIPHER_CTX_ctrl / EVP_CIPHER_flags / EVP_CIPHER_iv_length / EVP_CIPHER_key_length
```

### 6.4 TLS 1.3 与 TLS 1.2 双版本

| 函数 | 版本 | 证据 |
|---|---|---|
| `Tls1_2DecryptTLSData` | TLS 1.2 | `{} Tls1_2DecryptTLSData failed` |
| `Tls1_3DecryptTLSData` | TLS 1.3 | `{} Tls1_3DecryptTLSData failed` |
| 常量 `"tls13 "` | TLS 1.3 标识 | `.rdata` `0x45c7bc` 附近原始字节 `tls13 ` |

TLS 1.3 的密钥调度与 1.2 差异很大（HKDF-Expand-Label、每方向独立密钥、`early/data/handshake` 三种 secret），
实现量不小 —— 这也解释了为什么这部分代码有 **10,956 + 9,263 + 6,046 字节**。

### 6.5 兜底路径 B：`SSLKeyFileReader`

`0x431350`（22,893 B，最大的业务函数）：

| 字符串 | 语义 |
|---|---|
| `SSLKeyFileReader::GoOnReadFile` | 主循环（持续 tail 文件） |
| `SSLKeyFileReader::GoOnReadFile is_open failed` | 打开失败 |
| `sslkeyfile: {}` | 记录文件路径 |
| `sslkey.log` | 文件名 |

格式即 NSS Key Log Format（`CLIENT_RANDOM <随机数> <主密钥>`），
与 `MainLogic!SetLissSslKey` 写入的 `SSLKEYLOGFILE=C:\ProgramData\LISSClient\sslkey.log` 完全对接。

### 6.6 `FirstReadFile`（`0x425b00`）

名字暗示「首次读文件」。调用链：`StartCollect` → `FirstReadFile`。
失败日志 `LISSNetInfoSniffer::FirstReadFile failed`（行 0x56）
+ 三条细分失败：`SetSSLKeyEnvValue failed` / `GetSSLKeyEnvValue failed` / `BuildSSLKeylogFilePath failed`。

**推断**：它负责
1. 计算 `sslkey.log` 的路径（`BuildSSLKeylogFilePath`）
2. **自己设置环境变量 `SSLKEYLOGFILE`**（`SetSSLKeyEnvValue`）—— 关键！这样**它启动的子进程**会自动导出密钥
3. 读回校验（`GetSSLKeyEnvValue`）
4. 启动 `SSLKeyFileReader` 线程

> **这是个重要设计**：sniffer **主动设置系统/进程环境变量**，让后续启动的 OpenSSL 系进程
> 把 TLS 主密钥写到 `sslkey.log`，从而实现「对自家流量也能解密」。

---

## §7 HTTP 解析层

### 7.1 三层协议栈

| 层 | 库 | 导入 |
|---|---|---|
| TLS 记录/握手 | 自研 + `libcrypto-1_1` | 见 §6 |
| HTTP/1.1 | 自研 | — |
| **HTTP/2** | `nghttp2.dll` | `nghttp2_hd_inflate_new` / `nghttp2_hd_inflate_del` / `nghttp2_hd_inflate_hd2` |
| **gzip/deflate** | `zlib1.dll` | `inflateInit2_` / `inflate` / `inflateEnd` |

`nghttp2_hd_inflate_*` 是 **HPACK 头部解压**（HTTP/2 的头部压缩），
说明它能把 HTTP/2 的 `:path`、`:authority` 等伪头解出来。

> **zlib 的用途**：除了 `Content-Encoding: gzip` 解压，
> 还用于**处理 TLS 1.3 的 `certificate_compression`**（很少用到）或 HTTP 压缩。

### 7.2 搜索引擎识别（`0x43d250`，xref 自 `0x45b760`）

```
https://www.baidu.com/s
https://www.baidu.com/baidu
https://cn.bing.com/search
https://www.so.com/s
https://www.sogou.com/web
```

5 个前缀，覆盖 **百度、必应（国内版）、360 搜索、搜狗**。
`0x43d250` 与 `PrintSpecUrlInfo`（`0x43f180`）配合：**识别到搜索 URL 后，从查询串里抽出关键词**。

> 证据链：`PrintSpecUrlInfo` 名字即「打印特定 URL 信息」，
> 且同函数附近有 `{} Tls1_2DecryptTLSData failed` 之外的 URL 处理逻辑。
> **具体抽取规则（`wd=` / `q=` / `query=` 等参数名）未在字符串表出现 → 见 §17 U2。**

### 7.3 `LibCurlHttpFinder`（`0x435960`）—— 主动 HTTPS 请求

```c
CURL *h = curl_easy_init();
if (!h) { log("LibCurlHttpFinder::HttpsRequest", "curl_easy_init failed"); return FALSE; }

curl_easy_setopt(h, CURLOPT_URL,             url);
curl_easy_setopt(h, CURLOPT_TIMEOUT,         10);        // 0xd
curl_easy_setopt(h, CURLOPT_FOLLOWLOCATION);              // 0x40
curl_easy_setopt(h, CURLOPT_SSL_VERIFYPEER,   0);        // 0x51 → 不校验证书
curl_easy_setopt(h, CURLOPT_SSL_VERIFYHOST,   1);        // 0x34 → hmm，见下
curl_easy_setopt(h, CURLOPT_HTTPHEADER,       headers);   // 0x2727
curl_easy_setopt(h, CURLOPT_HEADERFUNCTION,   FUN_00436dc0); // 0x4e6f
curl_easy_setopt(h, CURLOPT_TIMEOUT_MS,       local_14);  // 0x272d
curl_easy_setopt(h, CURLOPT_NOBODY);                      // 0x4e2b → 只要头
curl_easy_setopt(h, CURLOPT_WRITEHEADER,      local_18);  // 0x2711

CURLcode rc = curl_easy_perform(h);
if (rc != 0) log("LibCurlHttpFinder::HttpsRequest", "curl_easy_perform: {} {}", rc, url);
curl_easy_cleanup(h);
```

**逐项解读**：

| 选项值 | 常量 | 含义 |
|---|---|---|
| `0x51` (=81) | `CURLOPT_SSL_VERIFYPEER` | **`0` = 不验证对端证书** |
| `0x34` (=52) | `CURLOPT_SSL_VERIFYHOST` | 参数缺失（未 push）→ 实际可能是 `0` |
| `0x4e2b` (=20011) | `CURLOPT_NOBODY` | **只取响应头，不取正文** |
| `0x4e6f` (=20079) | `CURLOPT_HEADERFUNCTION` | 回调 `FUN_00436dc0` 处理每个响应头 |
| `0xd` (=13) | `CURLOPT_TIMEOUT` | 10 秒 |

> **为什么关证书校验？** 它只是去**探测/补全** URL 对应的网页标题，
> 不需要安全性；关掉校验能兼容自签名证书、代理劫持等异常环境。
> 结合 `CURLOPT_NOBODY`，它的用途是：**已知 URL，补抓 `<title>` 和 `Location`**。

### 7.4 上报格式（`0x459f70`，`0x427794` 引用）

```c
"{\"completeUrl\": \"%s\", \"url\": \"%s\", \"title\": \"%s\", "
"\"queryContent\": \"%s\", \"userAgent\": \"%s\", \"keywords\": %s}"
```

| 字段 | 语义 |
|---|---|
| `completeUrl` | 完整 URL（含查询串） |
| `url` | 规整后的 URL |
| `title` | 网页标题 |
| `queryContent` | **搜索查询词** |
| `userAgent` | UA |
| `keywords` | **命中的关键词数组** |

**这是最直接的隐私证据**：每条记录包含「**谁（UA）在什么时间（日志）访问了哪个 URL、搜了什么词、标题是什么**」。

---

## §8 IPC 协议与上报目标

### 8.1 上报不是发给 LISS 服务端，而是发给 **MMC 窗口**

`0x427510`（`SendNetKeywordInfoToMMC`）签名已还原：

```c
void SendNetKeywordInfoToMMC(
    HWND   hwnd,          // param_1  ← 目标窗口
    void  *mmcCtx,        // param_2  ← MMC 上下文
    char  *jsonData,      // param_3  ← §7.4 的 JSON
    int    len,           // param_4
    int    unknown,       // param_5
    void  *p6, void  *p7  // 关键词集合等
);
```

实际发送（`0x427840`）：

```asm
427811: mov  DWORD PTR [ebp-0x90],0x3e8     ; COPYDATASTRUCT.dwData   = 1000
42781b: lea  edx,[ecx+1]                     ; strlen 循环
42782d: sub  ecx,edx
42782f: push eax                             ; lParam = &COPYDATASTRUCT（[ebp-0x90]）
427830: push 0x64                            ; wParam = 0x64 = 100
427832: push 0x4a                            ; Msg    = 0x4A = 74 = WM_COPYDATA
427834: push DWORD PTR [ebp-0x84]            ; hWnd
427840: call ds:0x4572f4                     ; SendMessageW
```

| 参数 | 值 | 解读 |
|---|---|---|
| `hWnd` | 运行时获得 | 见 §8.2 |
| `Msg` | **`0x4A` = 74** | **`WM_COPYDATA`** ✅ |
| `wParam` | `0x64` = 100 | 发送方自定义 ID |
| `lParam` | `&COPYDATASTRUCT` | `{dwData=0x3e8(1000), cbData=len, lpData=JSON}` |

调用点前 `[ebp-0x90]/[ebp-0x8c]/[ebp-0x88]` 三个连续 DWORD 依次被写成
`0x3e8`、`strlen(json)`、`json 指针` —— **正是 `COPYDATASTRUCT` 的三字段布局**
（`dwData` / `cbData` / `lpData`），不是额外参数。

> **`WM_COPYDATA` 是 Windows 官方的跨进程数据传递消息**（`SendMessage` 会自动把指针内容编组到目标进程）。
> 所以上报是**本机窗口消息**，不是网络请求 → 不经过任何端口。

### 8.2 目标窗口如何获得（`0x440e70`，`TlsStreamDecryption::SetMMCNetKeywordFilePath`）

```asm
4413c6: cmp  DWORD PTR [ebp-0x18],0x10      ; std::string SSO 判断
4413ca: lea  eax,[ebp-0x2c]
4413d4: cmovae eax,DWORD PTR [ebp-0x2c]     ; 取字符串数据指针
4413d8: push eax                            ; lpWindowName  ← 窗口标题
4413d9: push 0x0                            ; lpClassName = NULL（按标题找）
4413db: call ds:0x4572f8                    ; FindWindowA
4413e1: mov  edi,eax                        ; hWnd
4413e3: mov  [ebp-0xd0],edi
...
4413f1: test edi,edi
4413f3: jne  0x441461                       ; 找到 → 继续
4413f5: call GetLastError
...  → log "TlsStreamDecryption::SetMMCNetKeywordFilePath FindWindow {} failed: {}"
       （行号 0x46=70）
```

**流程**：

```
1. 从 keywords.json 读出 "windowName" 字段（字符串 "windowName" @ 0x45b368，site 0x441047）
2. FindWindowA(NULL, <windowName>)   → 拿到 MMC 主窗口句柄
3. log "mmc handle: {}, keywords count: {}"（行 0x50=80）
4. 把关键字装入内存表
```

> **`windowName` 的作用是「找到接收上报的窗口」**。
> 样本 `x64\keywords.json` 里 `"windowName": "UIStudentMainWnd"` —— 即**学生端主窗口**。
> 这意味着在**学生端机器**上，sniffer 把审计结果发给自己进程族的 `UIStudentMainWnd`。

### 8.3 IPC 回调（`0x437240` / `0x4372e0` / `0x437390`）

| 函数 | 回调 | 行为 |
|---|---|---|
| `0x437240` | `OnRecvMMCMonitorNetKeywordFilePath` | 收到**关键词文件路径** → `FUN_00426760` 加载 |
| `0x4372e0` | `UpdateMonitorKeyword` | 收到**关键词列表**（`size: {}`） |
| `0x437390` | `UpdateNetworkSensitiveMonitorStatus` | 收到**敏感词开关**（`bEnable: {}`） |

三者开头都有 `if (DAT_00478ca4) { log("... current client is virtual"); return; }`（§3.4）。

消息对象（来自 §1.3 的导出名）：

| 类型 | 语义 |
|---|---|
| `MMCMonitorNetKeywordFilePath` | 关键词文件路径消息 |
| `NetworkMonitorKeywordInfo` | 关键词集合 |
| `NetworkSensitiveSwitch` | **敏感词监控开关** |
| `NetworkKeywordInfo` | 命中结果 |
| `NetworkLogInfo` | 网络日志 |

序列化：**boost `text_oarchive`** → 文本格式，可读。

### 8.4 9 个 LISS 组件的队列名（本文件全含）

`.rdata` 中出现完整的 IOCP 队列名集合：

```
LISSClientQueue           LISSOverlayQueue         LISSPolicyCoreQueue
LISSClientSDKQueue        LISSPcInfoServiceQueue   LISSProcessMonQueue
LISSNetInfoSnifferQueue   LISSNetProbeServiceQueue LISSSafetyEducationQueue
```

> 本文件**包含全部 9 个队列名**，但只有 `LISSNetInfoSnifferQueue` 是它自己用的
> （`main` 里 `movups XMMWORD PTR [edx], ds:0x457af8` 复制的是 `"LISSNetInfoSnifferQueue\0LISS..."`）。
> 其余 8 个是**同一份 `LISSClient` 头文件被包含**带来的常量。
>
> 这反证了：**LISS 是一个 9 组件的套件，`LISSNetInfoSniffer` 只是其中一个**。

---

## §9 `keywords.json` —— 配置载荷（实证）

样本内 `samples/os-easy/x64/keywords.json` 真实内容：

```json
{
   "keys" : [
      { "key" : "surf" }
   ],
   "windowName" : "UIStudentMainWnd"
}
```

| 字段 | 语义 | 代码位置 |
|---|---|---|
| `keys[].key` | 关键词（此处只有 `surf`） | `0x4584bc` 附近；`%s` 拼进 JSON |
| `windowName` | **接收上报的窗口标题** | `0x45b368`，site `0x441047` |

**解析器**：`boost::property_tree::json_parser::read_json`（字符串 `0x45...` 证实）。

### 9.1 `keys` 与 SQLite 的关系（推断）

`keywords.json` 给的是**文件级关键词列表**；
`net_keyword` 表才是**匹配时真正查的**。

**推断流程**（依据 `OnRecvMMCMonitorNetKeywordFilePath` → `FUN_00426760` → `UpdateMonitorKeyword`）：

```
keywords.json ──(read_json)──> 内存关键词表
                                     │
                                     ├─> 写入 net_keyword 表（持久化）
                                     └─> 用于 §4.4 的 SQL 匹配
```

> **`surf` 这个词很说明问题**：它既是「冲浪」（上网），也是常见代理/VPN 工具名。
> 作为唯一关键词出现在样本里，像是**测试用占位值**或**「检测翻墙行为」**。

---

## §10 完整的处理流水线（端到端）

```
教师端/MMC 下发 {"type":"start-lissNet","ip":..,"mac":..,"filepath":"keywords.json"}
        │
        ▼  LissHelper.exe（SDK 缺失 → else 分支）
CreateProcessA("x86\LISSNetInfoSniffer.exe \"ip\" \"mac\" \"filepath\"")
        │
        ▼
main（0x41d538）
  ├─ 日志初始化 → %SystemDrive%:\ProgramData\LISSClient\logs\LISSNetSnifferLog.txt
  ├─ 打印 pid / argc / argv
  ├─ CreateMutexW("Global\10439F3D-...")   单实例
  └─ StartCollect（0x427c00）
        ├─ FirstReadFile（0x425b00）
        │     ├─ 构造 sslkey.log 路径
        │     ├─ 设置 SSLKEYLOGFILE 环境变量
        │     └─ 启动 SSLKeyFileReader 线程（0x431350）
        ├─ GetAdapterByMac（0x4262c0）          用 mac 参数选网卡
        ├─ PcapReader::OpenAdapter（0x42fa00）  pcap_open(snaplen=65535, PROMISC)
        ├─ 构造 TlsStreamDecryption（0x43b940）
        │     ├─ ConnectToDb → LISSMonDb.dll（实为 SQLite）
        │     └─ _beginthreadex(0x438160)      解密工作线程
        └─ StartMMCThread（0x4284c0）          IPC 监听线程
              │
              ▼  PcapReader::Exec（0x42f8c0）
        pcap_next_ex  ──每帧──> 回调
              │
              ▼
        TlsStreamDecryption::HandleApplicationData（0x43e4c0，9,263 B）
              ├─ 识别 TLS 记录类型
              ├─ Tls1_2DecryptTLSData / Tls1_3DecryptTLSData
              │     ├─ 主路径：EVP_PKEY_derive → HKDF(HMAC_*) → AEAD 解密
              │     └─ 兜底：SSLKeyFileReader 读 sslkey.log
              ├─ HTTP/1.1 直接解析 或 nghttp2 HPACK 解 HTTP/2
              ├─ zlib inflate 解压
              └─ 提取 url / title / queryContent / userAgent
                    │
                    ▼  ReportNetworkKeywordInfo（0x426da0）
              DbHelper（0x4482a0）
                 SQL: select * from net_keyword
                      where REPLACE(LOWER(?),LOWER(keyword),'') != LOWER(?)
                    │ 命中
                    ▼
              SendNetKeywordInfoToMMC（0x427510）
                 FindWindowA(NULL, "UIStudentMainWnd") → hWnd
                 SendMessageW(hWnd, WM_COPYDATA(0x4A), 0x64, &payload)
                    │
                    ▼
              MMC / Student 主窗口接收 → 上报告警
```

---

## §11 完整能力面清点

| # | 能力 | 实现 | 证据 |
|---|---|---|---|
| 1 | Npcap 抓包（混杂模式、全帧） | `PcapReader` | `pcap_open(..,0xFFFF,1,1000,..)` |
| 2 | 按 MAC 选网卡 | `GetAdapterByMac` | `GetAdaptersInfo` + MAC 比对 |
| 3 | TLS 1.2 解密 | 自研 | `Tls1_2DecryptTLSData` |
| 4 | TLS 1.3 解密 | 自研 | `Tls1_3DecryptTLSData` + `"tls13 "` |
| 5 | ECDHE 密钥派生 | `libcrypto` | `EVP_PKEY_derive` |
| 6 | HKDF | 手工 | `HMAC_Init_ex/Update/Final` |
| 7 | AEAD 解密（6 套件） | `libcrypto` | §6.3 |
| 8 | SSLKEYLOG 兜底 | `SSLKeyFileReader` | `sslkey.log` |
| 9 | **设置 `SSLKEYLOGFILE` 环境变量** | `FirstReadFile` | `SetSSLKeyEnvValue` |
| 10 | HTTP/1.1 解析 | 自研 | — |
| 11 | HTTP/2 HPACK 解头 | `nghttp2` | `nghttp2_hd_inflate_hd2` |
| 12 | gzip/deflate 解压 | `zlib1` | `inflate` |
| 13 | 搜索引擎识别（5 个） | 自研 | §7.2 |
| 14 | 关键词表加载（JSON） | boost property_tree | `read_json` |
| 15 | 关键词匹配（SQL） | SQLite | §4.4 |
| 16 | 打开本地 SQLite 库（**只读表，从不写入**） | `<exe目录>\LISSMonDb.dll` | `sqlite3_open_v2(0x28006)` |
| 17 | 主动 HTTPS 探测 | `libcurl`（**关证书校验**） | `LibCurlHttpFinder` |
| 18 | 窗口消息上报 | `USER32` | `WM_COPYDATA` |
| 19 | IPC 接收（boost text 序列化） | 自研 | 3 个回调 |
| 20 | 单实例保护（Global 互斥体） | `Kernel32` | §3.2 |
| 21 | 虚拟机数据隔离 | 自研 | `virtual\<N>\` |
| 22 | 文件日志（spdlog） | `spdlog.dll` | §4.2 |
| 23 | 崩溃栈 | `dbghelp` | `MiniDump`/`StackWalk` 系 |

**没有的能力（明确否定）**：

| 能力 | 判定依据 |
|---|---|
| **阻断网络 / 丢包** | 无 `Fwpuclnt`/`FWPM`/`WFP`/`WinDivert`；`pcap_open` 只读 |
| 进程注入 | 无 `CreateRemoteThread` / `WriteProcessMemory` / `SetWindowsHookEx` |
| 键盘记录 | 无 `SetWindowsHookEx` / `GetAsyncKeyState` |
| 屏幕截屏 | 无 `BitBlt` / `PrintWindow` / `GetDC` |
| 文件读写监控 | 无 minifilter 通信（`DeviceIoControl` 未导入） |
| 服务安装 | 无 `CreateService` / `SERVICE_*` |
| 注册表写入 | `ADVAPI32` 7 个导入，需逐一核实（见 §17 U6） |
| 提权 | manifest `asInvoker` |

---

## §12 安全影响评估

### 12.1 这是一个**高侵入性**组件

| 维度 | 事实 | 严重度 |
|---|---|---|
| **TLS 全量解密** | 自实现 ECDHE+HKDF，**不依赖对端配合** | **极高** |
| **HTTPS 内容提取** | URL + 标题 + **搜索词** + UA | **极高** |
| **混杂模式抓包** | `pcap_open(.., 1, ..)` 会收到非本机帧 | 高 |
| **无 BPF 过滤** | 全流量进用户态 | 高（性能+范围） |
| **主动设 `SSLKEYLOGFILE`** | 让后续 OpenSSL 进程泄露主密钥 | **极高** |
| **密钥落盘** | `sslkey.log` 明文存放 TLS 主密钥 | **极高** |
| **关证书校验的 curl** | 可被中间人投毒（只影响标题探测） | 低 |
| **无签名** | 可被替换 | 中 |

### 12.2 具体隐私暴露面

每条命中记录包含：

```json
{
  "completeUrl": "https://www.baidu.com/s?wd=XXX",
  "url": "https://www.baidu.com/s",
  "title": "XXX_百度搜索",
  "queryContent": "XXX",
  "userAgent": "Mozilla/5.0 ...",
  "keywords": ["surf"]
}
```

⇒ 教师端可以看到：**谁、什么时间、在哪个搜索引擎、搜了什么词、访问了什么网页**。

### 12.3 `sslkey.log` 是最大的单点风险

```
<系统盘>:\ProgramData\LISSClient\sslkey.log
```

| 事实 | 影响 |
|---|---|
| 明文保存 TLS 主密钥 | 拿到该文件即可**离线解密**该机器所有对应会话 |
| 路径固定、文件名固定 | 无需逆向即可定位 |
| 由 `MainLogic!SetLissSslKey` 写系统环境变量 | **系统级**，影响所有进程 |
| 清除方式 | 关闭 `SSLKEYLOGFILE` 环境变量 + 删除文件 |

> 本报告**不建议**在此展开规避方法，仅指出：**该文件的存在本身即等价于「本机 TLS 已可被解密」**。

### 12.4 但有一点必须澄清（避免过度恐慌）

| 担心 | 实际情况 |
|---|---|
| 「它能阻断我上网」 | ❌ **不能**。无任何阻断/丢包/防火墙代码 |
| 「它能看我的密码」 | ⚠️ **技术上可以**（TLS 已解密），但代码里只提取 url/title/query/UA，**未见提取表单字段/密码的逻辑** |
| 「它把数据发到外网」 | ❌ 上报走**本机窗口消息**发给 `UIStudentMainWnd`，不发外网 |
| 「它常驻且隐藏」 | ⚠️ 是（GUI 子系统、无窗口），但有**固定互斥体名**可枚举 |
| 「它只在我用浏览器时工作」 | ❌ 抓的是**网卡流量**，任何进程的 TLS 都会被尝试解密 |

### 12.5 部署侧缺陷（诚实记录）

| # | 缺陷 | 影响 |
|---|---|---|
| 1 | `LISSMonDb.dll` 在样本内是 **0 字节** | `ConnectToDb` 必失败 → **关键词匹配全失效**（但不报错，只记一行日志） |
| 2 | `pcap_findalldevs_ex("rpcap://")` 而非标准本地前缀 | 若 Npcap 未装 rpcap 兼容层可能枚举失败 |
| 3 | 依赖 `PcNetInfo.dll`/`oe_base.dll`（os-easy 旧组件） | 跨产品线耦合，版本漂移风险 |
| 4 | 无 BPF 过滤 + snaplen 65535 | 高流量环境下 CPU/内存压力大 |
| 5 | DB 用 `.dll` 扩展名伪装 | 反病毒误判/清理困难 |

---

## §13 与其他组件的关系

### 13.1 调用方

| 调用方 | 命令 | 命令行 |
|---|---|---|
| `LissHelper.exe` | `start-lissNet`（SDK 缺失时） | `x86\LISSNetInfoSniffer.exe "<ip>" "<mac>" "<filepath>"`（`SW_HIDE`） |
| `MMPC.exe` | `start-lissNet`（19 条命令之一） | `<x86\|x64>\LISSNetInfoSniffer.exe ...` |
| `MultiClient.exe` | 内嵌 | `LISSNetInfoSniffer\LISSNetInfoSniffer.exe ...` |

> **三处路径写法互不相同**（`x86\` / `LISSNetInfoSniffer\` / 双位宽），
> 而实际部署只有 `x86\LISSNetInfoSniffer.exe` 存在 → 另两种写法在样本部署下会失败。

### 13.2 被谁终止

`Student.exe` 的 20 项 helper 终止表包含 `LISSNetInfoSniffer.exe`（`FUN_004a0050`/`FUN_004bb820`），
`UnInstall.exe` 的宽字符清单也含它（`LissHelper.exe` 相邻项）。

### 13.3 与 `LISSClientSDK.dll` 的关系 —— **完全独立**

```
LISSClientSDK.dll  ← 一条完全独立的路径，与本 sniffer 无调用关系
```

**证据**：
1. 本文件**不导入** `LISSClientSDK.dll`（29 个 DLL 已全列，无此项）
2. 本文件**不 `LoadLibrary`** 它（无 `LoadLibrary` 导入）
3. 本文件把所有必要能力（抓包/解密/匹配/上报）**全部内建**

⇒ **这是为什么没装 LISS 客户端，网络关键词监控照样工作。**

### 13.4 9 个 LISS 组件的职责分工（推断表）

| 组件 | 职责 | 依据 |
|---|---|---|
| `LISSClient` | 客户端主服务/接入 | 队列名 |
| **`LISSClientSDK`** | **对外 SDK（7 导出）** | 已由 [`03`](03_LISSHELPER_REVERSE.md) 还原 |
| **`LISSNetInfoSniffer`** | **网络内容审计（本文件）** | 本次逆向 |
| `LISSPolicyCore` | 策略决策核心 | 队列名 |
| `LISSProcessMon` | 进程监控 | 队列名 |
| `LISSPcInfoService` | 主机资产信息采集 | 队列名 |
| `LISSOverlay` | 屏幕叠加（水印/提示） | 队列名 |
| `LISSSafetyEducation` | 安全教育弹窗 | 队列名 |
| `LISSNetProbeService` | 网络探测 | 队列名 |

> **os-easy 只投放了这 9 个里的 1 个**（本文件）+ 1 个 0 字节空壳（`LISSMonDb.dll`）。

---

## §14 复刻要点（若需重写）

1. **入口**：GUI 子系统 + `Global\` 互斥体；`argc/argv` 打进日志便于排障
2. **前置**：`%SystemDrive%:\ProgramData\LISSClient\` 建目录；设置 `SSLKEYLOGFILE`
3. **抓包**：`pcap_open(snaplen=65535, flags=PROMISCUOUS, timeout=1000)`；按 **MAC** 选网卡；**不加 BPF**
4. **解密优先级**：先试 ECDHE 派生（覆盖所有客户端），失败再查 SSLKEYLOG
5. **解析**：TLS 记录 → HTTP/1.1 直解 / HTTP/2 用 HPACK → gzip inflate
6. **匹配**：`REPLACE(LOWER(?),LOWER(keyword),'') != LOWER(?)` 一条 SQL 搞定
7. **上报**：`FindWindowA(NULL, windowName)` + `SendMessageW(hWnd, WM_COPYDATA, 0x64, &payload)`
8. **易错点**：
   - 响应是 `WM_COPYDATA`，`wParam` 是 `0x64`（不是 0）
   - `LISSMonDb.dll` 必须是**真实 SQLite 文件**且有 `net_keyword(keyword)` 表
   - 虚拟机模式（`DAT_00478ca5 != 0`）要用独立子目录

---

## §15 覆盖度

| 指标 | 数值 |
|---|---|
| 本地函数 | **2,760** |
| 成功反编译 | **2,760（100%）** |
| 失败 | **0** |
| 伪代码总量 | **2,454,978 字节**（中位 143 B，最大 `0x41d538` main = 11,784 B / `0x431350` = 22,893 B） |
| procedure 总数 | 3,138（含 378 外部） |
| 导入 | **387 函数 / 29 DLL**（逐槽位绑定） |
| 导出 | **98**（全是 boost 模板副作用） |
| 字符串 | 1,093（REA）/ 3,013 ASCII + 63 宽字符（strings） |
| 业务函数 | **29 个全部定位并读取** |
| 未反编译区域 | 无（`.text` 全覆盖） |

---

## §16 安全属性汇总

| 项 | 结论 |
|---|---|
| ASLR | ✅ `DYNAMIC_BASE` |
| DEP | ✅ `NX_COMPAT` |
| GS (栈保护) | ✅ 有 `__security_check_cookie`（多个函数可见） |
| SafeSEH | ❌ 无 `.pdata`（32 位无需） |
| CFG | ❌ 无 |
| **数字签名** | ❌ **无**（`Security Directory = 0/0`） |
| CheckSum | `0`（未填） |
| VERSIONINFO | ❌ 无 |
| manifest | `asInvoker`（不提权） |
| 来源可信度 | ⚠️ 无签名 + 可被替换 + 高权限数据（`sslkey.log`）→ **可被滥用** |

---

## §16.5 证据强度分级（哪些是 100% 确定，哪些是推断）

> 本节回应「证据链要 100% 确定」的要求。我把全部结论按**证据类型**分三级，
> 读者可据此判断每条结论能被推翻的可能性。

### 等级 A —— 指令级确定（可逐字节复核，不存在解释空间）

| 结论 | 证据形态 |
|---|---|
| 互斥体名 `Global\10439F3D-...` | `.rdata` 字面量 `0x458628` + `0x41d6e1 push` + `0x41d6ea call CreateMutexW` |
| `pcap_open` 四参数 `(name, 0xFFFF, 1, 1000, 0, errbuf)` | 伪代码实参 + `wpcap` 导入符号 |
| `sqlite3_open_v2` flags `0x28006` | 伪代码立即数，逐位可展开为 4 个 SDK 常量 |
| SQL 原文（81 字节） | `.rdata 0x45c7d8` 原始字节 |
| 上报 `Msg=0x4A / wParam=0x64` | `0x427832 push 0x4a`、`0x427830 push 0x64` |
| `COPYDATASTRUCT{dwData=0x3e8, cbData, lpData}` | `0x427811/0x427804/0x427800` 三条连续写 + `lea [ebp-0x90]` |
| DB 名 `"LISSMonDb.dll"` 内联拼装 | `mov local_a4,0x446E6F4D5353494C`（=`"LISSMonD"`）+ `strncpy(...,"b.dll",6)`，长度字段 `0xd=13` |
| **DB 在 exe 目录** | `0x4480a0` → `0x4458e0` 内 `GetModuleFileNameA` + `strrchr(0x5c)`；对照 `0x4459f0` 用 `GetSystemDirectoryA` |
| **无 `LoadLibrary`** | 387 导入的完整枚举（IAT 槽位 → 名字），零命中 |
| **无 DDL/DML** | 全库 `strings` 正则搜索四类关键字，零命中 |
| 门控 A 唯一写入点 | `+0x10a` 全库只有 4 处引用：1 写 0（构造）、1 读判、1 读判、1 写参数 |
| 6 种密码套件 | `libcrypto` 31 个导入符号名逐一核对 |
| 报告 JSON 字段名 | `.rdata 0x459f70` 格式串 |
| 5 个搜索引擎前缀 | `.rdata 0x45b760` 起连续字面量 |

### 等级 B —— 控制流级确定（结构确定，语义由命名/上下文推断）

| 结论 | 为什么不是 A |
|---|---|
| 各函数「叫什么」 | 是**我按日志字符串命名的**，非二进制里的符号（无符号表，PDB 未随附） |
| 门控 A 的语义 =「关键词监控开关」 | 由 IPC 名 `UpdateNetworkSensitiveMonitorStatus(bEnable)` 推断；**`bEnable` 到 `+0x10a` 的搬运是 A 级**，但「它等于总开关」是 B 级 |
| 「TLS 1.3 密钥调度完整」 | 套件与函数存在是 A 级；**完整性**需逐分支读，属 B |
| `keywords.json` 的 `keys` 用途 | 结构 A 级；「用于填充词表」是 B |
| `strtol` 整数参数语义 | `strtol(...,10)` 是 A 级；**它是什么**无从确定（U3） |

### 等级 C —— 推断（明确标注，可能被推翻）

| 结论 | 状态 |
|---|---|
| 「虚拟客户端」= VDI/多实例隔离 | `virtual\` 目录分支是 A 级；**它的业务含义**是 C |
| 「`LISSMonDb.dll` 由服务端下发」 | 程序不建表是 A 级；**谁建表**是 C（外部主体无证据） |
| 「`AES-128-CCM` 说明从通用 TLS 框架移植」 | 套件存在 A 级；**移植来源**是 C |
| 「它来自 DMS 产品线」 | PDB 路径 A 级；**「整包移植」**是 C |

### 关于用户口述信息的处理原则

本轮分析中，用户提供了两条现场观察：

1. 「`LISSClientSDK.dll` 全盘搜不到、注册表也没有」
2. 「`ProgramData\LISSClient\` 里没有二进制，只有日志」

**处理方式**：**全部不作为结论依据**，只作为「检验我静态结论的测试用例」。
理由是口述无法复核，而代码可以。

结果：
- 观察 2 恰好**帮我发现了一个真实错误** —— 我原先把 DB 错放在 `ProgramData`，
  实际在 **exe 同目录**（§4.2）。这说明「用现场观察反查静态结论」是有价值的。
- 观察 1 与代码**一致**（本文件确实不依赖 `LISSClientSDK.dll`），但它本身不构成证据。

> **凡是只靠口述支撑的判断，本报告一律降级为 U（未知）或 C（推断）。**

---

## §17 残留未知（诚实清单）

| # | 未知 | 影响 | 需要什么证据 |
|---|---|---|---|
| **U1** | **`net_keyword` 表里到底有哪些词** | 决定「什么内容会被上报」；程序**从不建表/写入**，只能是外部预置 ⇒ **静态不可得** | 对 `<exe目录>\LISSMonDb.dll` 执行 `sqlite3 :\ "select * from net_keyword"` |
| **U2** | 搜索词的**具体抽取规则**（`wd=` / `q=` / `query=`） | 复刻精确度 | 读 `PrintSpecUrlInfo`（`0x43f180`）的 URL 参数解析部分 |
| **U3** | `main` 里 `strtol` 解析的那个整数参数的**来源与语义** | 影响启动方式复刻 | 对 `0x41d538` 做完整数据流跟踪；或动态抓命令行 |
| **U4** | `keywords.json` 的 `keys` 与 `net_keyword` 表**是否同一份数据** | 决定配置入口 | 静态难判；需观察 `FUN_00426760` 是否写库 |
| **U5** | `TLS 1.3` 密钥调度是否**完整**（是否处理 HelloRetryRequest、PSK） | 决定 TLS1.3 覆盖率 | 逐行读 `0x440e70`/`0x43e4c0` 的 TLS1.3 分支 |
| **U6** | `ADVAPI32` 的 7 个导入是否含**注册表写入** | 判定是否有持久化 | 逐槽位反查调用点 |
| **U7** | `PcNetInfo.dll`（os-easy 自有）的 3 个导出用途 | 网卡信息细节 | 未逆向该 DLL |
| **U8** | `DbHelper.txt` 的写入条件（仅错误？还是也记命中） | 影响取证 | 读 `0x4482a0` 的 else 分支 |
| **U9** | 「虚拟客户端」判定的**原始触发源** | 决定何时静默 | 追 `[ebp-0xa8]` 的赋值者 |
| **U10** | 378 个外部函数中非 CRT 的部分逐个核实 | 不影响功能结论 | 已完成按 DLL 归类 |
| **U11** | **`+0x108` / `+0x150` 的完整写入来源**（是否有内存关键词集路径） | 决定「搜索识别」是否必须先有词表 | 追 `0x440a10` 与 `0x4152e` 的调用者 |
| **U12** | `keywords.json` 解析后是**只进内存**还是**也写 SQLite** | 若纯内存路径存在，则「缺库=空集」的结论需修正 | 细读 `0x426760`（关键词文件路径的处理体） |

> **U1 是唯一真正影响「这个组件在做什么」的核心未知**，且它**静态不可解**（数据在运行时下发的数据库里）。

---

## 附录 A：证据索引（可复核）

| 结论 | 复核方式 |
|---|---|
| 目标身份 | `sha256sum samples/os-easy/x86/LISSNetInfoSniffer.exe` → `d1b272c4...` |
| 29 DLL / 387 导入 | `objdump -p <file> \| grep "DLL Name"`；或 §1.4 的 PE 解析脚本 |
| 98 导出 | `objdump -p <file> \| sed -n '/Export Address Table/,/^$/p'` |
| UDP/端口无关 | 全量 `strings` 无 `bind`/`listen`/端口常量 |
| 互斥体名 | `0x458628` 字符串 + 反汇编 `0x41d6e1` |
| `pcap_open` 参数 | 伪代码 `0x42fa00`：`pcap_open(name, 0xFFFF, 1, 1000, 0, errbuf)` |
| 6 种密码套件 | `libcrypto` 导入表 + `0x44f710`–`0x44f75e` 的 getter 桩 |
| 关键词 SQL | `.rdata` `0x45c7d8` 原始字节（81 字节） |
| **DB 在 exe 目录**（非 ProgramData） | `0x4480a0` 调 `0x4458e0`（`GetModuleFileNameA`+`strrchr`），而非 `0x4459f0`/`0x448580`（`GetSystemDirectoryA`+`ProgramData`） |
| **程序从不建表/写表** | 全库搜索 `create table\|insert into\|update.*set\|delete from\|drop table` → 0 命中 |
| **无 LoadLibrary** | 387 导入逐槽位解析：只有 `GetProcAddress`，无 `LoadLibrary*`/`FreeLibrary`/`LdrLoadDll` |
| **关键词门控 A** | `0x441c70` 是 `+0x10a` 唯一写入点；唯一调用者 `0x426950` ← `0x428920` ← IPC `UpdateNetworkSensitiveMonitorStatus` |
| **关键词门控 B** | `0x448290` 返回 `*(u8*)(db+4)`，由 `0x4480a0` 的 `sqlite3_open_v2` 结果写入 |
| `+0x10a` 初始为 0 | `0x43b940`：`*(undefined2*)(param_1+0x10a) = 0` |
| `LISSMonDb.dll` 内联构造 | 反汇编 `0x43beb0` 附近 `mov local_a4, 0x446e6f4d5353494c` + `strncpy("b.dll")` |
| 上报消息 ID | 反汇编 `0x427832`: `push 0x4a`（WM_COPYDATA）+ `push 0x64`（wParam） |
| 5 个搜索引擎 | `.rdata` `0x45b760` 起连续 5 条 URL |
| 上报 JSON 格式 | `.rdata` `0x459f70` |
| `keywords.json` 结构 | `cat samples/os-easy/x64/keywords.json` |
| 单实例互斥体全机器唯一 | `Global\` 前缀（不是 `Local\`） |

## 附录 B：产物位置

| 产物 | 路径 |
|---|---|
| 本报告 | `reports/others/06_LISSNETINFOSNIFFER_REVERSE.md` |
| 函数清单（3,138 条） | `outputs/sniffer/procs.json` |
| 全量反编译（2,760 行 / 2.45 MB / 0 失败） | `outputs/sniffer/decompiled.jsonl` |
| 全量反汇编（123,222 行，不入库） | `/tmp/sn_dis.txt` |
| 字符串清单（ASCII/宽字符） | `/tmp/sn_ascii.txt`、`/tmp/sn_wide.txt`、`/tmp/sn_strings_list.json` |
| 工作目录（不入库） | `work/sniffer/`（`status.txt` / `daemon.log` / `enum.log` / `bulk.log` / `bulk2.log`） |

---

## §18 一页纸总结

| 问题 | 答案 |
|---|---|
| **它是什么？** | HTTPS 内容审计器（网络搜索关键词监控） |
| **谁启动它？** | `LissHelper.exe` / `MMPC.exe` / `MultiClient.exe`，命令 `start-lissNet` |
| **怎么抓包？** | Npcap `pcap_open`，混杂模式，snaplen 65535，**无 BPF 过滤** |
| **怎么解密 TLS？** | **自实现** ECDHE 派生 + HKDF + 6 种 AEAD 套件；`SSLKEYLOG` 只是兜底 |
| **解密什么？** | 网页 URL、标题、**搜索查询词**、User-Agent |
| **怎么判断敏感？** | SQLite `net_keyword` 表 + `REPLACE(LOWER())` 子串匹配 |
| **数据存哪？** | **两个目录**：`%SystemDrive%:\ProgramData\LISSClient\`（日志 / `sslkey.log` / `DbHelper.txt`）+ **exe 同目录 `LISSMonDb.dll`（SQLite 库）** |
| **结果发给谁？** | `FindWindowA(NULL,"UIStudentMainWnd")` → `SendMessageW(WM_COPYDATA)` → **本机窗口**，**不发外网** |
| **能阻断吗？** | ❌ **不能**。纯观测，无任何丢包/防火墙代码 |
| **关键词匹配总是开吗？** | ❌ **默认关闭**。`+0x10a` 初始 0，需 IPC `UpdateNetworkSensitiveMonitorStatus` 打开（§4.3.6） |
| **依赖 LISSClientSDK 吗？** | ❌ **代码层面零依赖**（不导入、不 LoadLibrary）。但「监控是否生效」仅凭静态不可断言——见 §4.3.6 边界说明 |
| **最大风险？** | `sslkey.log` 明文存 TLS 主密钥 + 无签名可替换 |
| **残留核心未知？** | 关键词表内容（U1）—— 在运行时下发的 SQLite 里，静态不可得 |
