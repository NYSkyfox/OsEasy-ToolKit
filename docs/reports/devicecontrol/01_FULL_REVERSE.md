# DeviceControl_x86.exe / DeviceControl_x64.exe 完整逆向分析（合并报告）

> 分析工具：REA 6.7.0 (MCP) + Ghidra 12.1.3 headless（`/opt/ghidra-host/ghidra` + JDK21）
> 分析方式：两个目标**各自全量导入 → 本地函数 100% 反编译（x86: 2,858/2,858，x64: 2,460/2,460，均 0 失败）** → 字符串/字节级引用搜索/导入表/伪代码四路交叉 → x86↔x64 逐项对照
> 所有结论均基于静态证据；标注「推断」者单独说明；无法确定者列入 §17 残留未知。
> 配套：[`35_FUNCTION_CATALOG.md`](35_FUNCTION_CATALOG.md) —— 5,318 个本地函数的逐条目录（地址/大小/扇入扇出/类别）

> ## 修订记录（2026-11-08，REA 复核后已回填正文）
>
> 本报告 2026-10-31 版曾把 8045/8454 的传输层判为 **HTTP**。2026-11-08 复核确认**两者均为 UDP**，
> 已直接改写相应正文（§0、§4、§6、主流程、图示、附录 C），不以“勘误悬挂”方式保留错误表述：
> - `WS2_32` 导入只有 `socket/bind/sendto/recvfrom/select/setsockopt/htons/ntohs/inet_addr/__WSAFDIsSet`，
>   **无 `connect`/`listen`/`accept`/`send`/`recv`**，且无任何 HTTP 库（WinHTTP/WinINet/libcurl/Beast）；
> - 8045 客户端：`socket(AF_INET6=0x17, SOCK_DGRAM=2, 0)` → `sendto` → `select` → `recvfrom`（只校验源端口）；
> - 8454 接收端：`FUN_14000F8E0` 注册端点（地址/端口/处理器），收包循环 `FUN_14000FDF0` 走 `recvfrom`。
>
> 取证细节见 **§6.5**；跨报告索引见 [`../99_CONCLUSION.md`](../99_CONCLUSION.md) §5。

---

## 导航

| 节 | 内容 |
|---|---|
| [§0](#0-结论速览) | 结论速览、双架构对照、与先前认知的差异 |
| [§1](#1-身份与文件属性) | 哈希、PE 头、PDB、manifest |
| [§2](#2-导入面与第三方库) | 导入表（无进程枚举 API 等关键缺席项）、静态链接库 |
| [§3](#3-启动链main--分支) | main 流程、单实例、x86/x64 互拉 |
| [§4](#4-策略入口udp-接收端8454) / [§6](#6-udp-客户端-1270018045lisshelper-服务端) | UDP 策略接收端 8454 / UDP 客户端 8045（四端点） |
| [§7](#7-策略解析与分发核心函数) | 策略 JSON 解析、CtrlCode 位掩码→动作映射、NET_LIMIT_INFO 结构 |
| [§8](#8-进程管控procfirewall-驱动客户端) | 进程挂起→判定→终止（核心章节） |
| [§9](#9-网络限速netlimitinterfacedll) / [§10](#10-usb外设管控fbdassets-驱动客户端) | 网络限速 / 外设管控 |
| [§11](#11-关键字管控kc-通道) ~ [§13](#13-提权与自我保护) | 关键字、日志转储、提权 |
| [§14](#14-与套件其他组件的关系) ~ [§16](#16-覆盖度统计) | 组件关系、安全评估、覆盖度 |
| [§17](#17-残留未知) | 残留未知 |
| [附录A](#附录-a复核方式全部可独立复现) / [B](#附录-b产物位置) / [C](#附录-c本报告新增修正的套件级事实) | 复核方式 / 产物 / 套件级修正 |

---

## §0 结论速览

**DeviceControl 是 LISS 课堂管控体系的「终端管控执行器」。它不自己发现违规——它在 UDP `127.0.0.1:8454` 上接收 **`StudentLogic.dll`** 推送的策略（JSON；`FUN_10076160` 内 `push 0x2106` + `FUN_1008E6C0` `sendto`），把策略翻译成三种底层执行动作，并通过 UDP `127.0.0.1:8045` 把需要 LISS 同意的动作交给 `LissHelper.exe`（SDK 代理）：**

1. **进程管控**：打开内核驱动 `\\.\ProcFireWall`，由驱动推送新进程 PID，DeviceControl 对进程执行「先 `ZwSuspendProcess` 冻结 → 按白/黑名单判定 → `ZwResumeProcess` 放行或 `TerminateProcess` 终止」；
2. **网络限速**：通过静态导入的 `NetLimitInterface.dll`（`CNetLimitInstance::SetWhiteRule`）下发 `NET_LIMIT_INFO`（0x3350 字节结构：IP 黑名单 + 域名/城市名单 + 模式）；
3. **USB/外设管控**：打开内核驱动 `\\.\FbdAssets`，用 `0x85990010`/`0x8599000c` 两个 IOCTL 读写一个 4 字节标志位（bit1/bit5 各对应一个开关）。

一句话定性：

> 它是管控策略的**「落地执行层」**——策略经 **UDP 8454** 进来；执行动作分两路：本地三通道（两个内核驱动 `ProcFireWall`/`FbdAssets` + 限速 DLL `NetLimitInterface`），以及需要 LISS 授权的四类请求（`check-liss-sdk`/`support-use-device-control`/`stop-device-control`/`start-lissNet`）经 **UDP 8045** 交给 `LissHelper.exe`。它本身不解析策略文件、不联网、不持久化，是一个**策略翻译器 + 设备驱动客户端**。

### 0.1 双架构结论（x86 vs x64）

两个样本是**同一份源码（`D:\dmt\master\10.9\Source\DeviceControl`）、同一时刻（2023-11-09 08:45）编译的两个架构产物**，功能面完全一致：

| 维度 | x86 (`DeviceControl_x86.exe`) | x64 (`DeviceControl_x64.exe`) | 是否一致 |
|---|---|---|---|
| 大小 | 420,864 B | 535,040 B | —（指令宽度差） |
| SHA-256 | `9432cbc3…a51bf` | `f602617b…f4587` | — |
| MD5 | `89176b2a…1e8` | `fff190ae…986` | — |
| PE 格式 | PE32 (i386)，ImageBase `0x400000` | PE32+ (x86-64)，ImageBase `0x140000000` | 架构差 |
| Subsystem | 3 (CUI 控制台) | 3 (CUI) | ✅ |
| 链接器 / 编译时刻 | 14.20 / 2023-11-09 08:45:51 | 14.20 / 2023-11-09 08:45:32 | ✅（19 秒内先后链接） |
| PDB 路径 | `D:\dmt\master\10.9\Source\DeviceControl\bin\DeviceControl.pdb` | **同左（逐字符相同）** | ✅ |
| 签名 | 无 | 无 | ✅ |
| manifest | `asInvoker`（不要求提权） | 同左 | ✅ |
| 导入函数数 | 175（18 DLL） | 169（19 DLL，多 `VCRUNTIME140_1.dll`） | ≈ |
| 本地函数 | 2,858 | 2,460 | — |
| 关键字符串 | 817 条 | 817 条 | ✅（条数与内容一致） |
| IOCTL 协议 | `0x222000`(8B)/`0x222004`(0x78)/`0x222008`；`0x85990010`/`0x8599000c` | 同左，唯 `0x222000` 输入 16B（HANDLE 宽度） | ✅ |
| 回环 UDP 端口 | 请求 8045（×4 处）/ 策略接收 8454（×2 处） | 同左 | ✅（传输层 2026-11-08 修正为 UDP，见 §6.5） |
| 第三方库 | boost(regex/filesystem/exception)、jsoncpp、EasyUSB 封装 | 同左 | ✅ |

**架构适配机制（代码内建）**：x64 样本在运行时检测自身进程位数后，命令行里写死的是**对位架构的 exe 名**——
`FUN_0041e3d0`（x86 地址）按 `FUN_00425040()`（`LoadLibraryW("kernel32.dll")` + `GetProcAddress`，即 `IsWow64Process` 链）返回 0/1 分别拼 `"DeviceControl_x86.exe "` 或 `"DeviceControl_x64.exe "`（**尾带空格**）再经 `FUN_00425140`（`CreateProcessA`，STARTUPINFO 里带 lpDesktop）拉起；x64 侧对应函数 `0x14002d6f0`。两个 exe 名字在两个二进制里**都存在**（x86 与 x64 各自都嵌了 `sdk\x86\`、`sdk\x64\` 与两个 exe 名），确认是同一份宽度自适应源码。

### 0.2 能力清单（证据均见后文对应章节）

| 能力 | 实现 | 证据位置 |
|---|---|---|
| 单实例守卫 | 命名事件 `DeviceControlEvent`（`OpenEventW` 已存在→退出） | §5 |
| LISS 存在性检查 | 向 `127.0.0.1:8045` 发 UDP `{"type":"check-liss-sdk"}`，回包 `success` 才继续 | §6 |
| 能力协商 | UDP 客户端 → `support-use-device-control` / `stop-device-control`（JSON，network/networktraffic/device/process 四布尔） | §6 |
| 策略解析 | JSON `CtrlCode` 位掩码（`& 0xbc000000` 判定）+ `apps` 数组（`app`/`act`） | §7 |
| 进程挂起/恢复/终止 | ntdll `ZwSuspendProcess`/`ZwResumeProcess`（`LoadLibraryW+GetProcAddress`）+ `TerminateProcess(h,0)` | §8 |
| 进程监控 | `\\.\ProcFireWall` 驱动推 PID（`0x222004`，120 字节=30×DWORD） | §8 |
| 进程白名单 | 路径前缀白名单 12 项（`\windows\`、`\oseasy\`、`\hpi\`…） | §8.3 |
| 网络限速 | `NetLimitInterface.dll` `CNetLimitInstance::SetWhiteRule(NET_LIMIT_INFO*)`，结构 0x3350 B | §9 |
| 城市/IP 黑名单 | NET_LIMIT_INFO 内嵌 0x100 字节城市名槽 ×N + IP 数组（`"1"`/`"0"` 区分） | §9 |
| USB/外设开关 | `\\.\FbdAssets` `0x85990010` 读 / `0x8599000c` 写 4 字节标志（bit1/bit5） | §10 |
| 关键字上报 | 窗口 `UIStudentMainWnd` + `keys` 数组 + `keywords.json` 路径 | §11 |
| 崩溃转储 | `MiniDumpWriteDump` → `%s\%s-%04d%02d%02d-%02d%02d%02d-%ld-%ld.dmp` | §12 |
| 日志 | spdlog 风格 `"info"` 级别标签，`LogLevel` 配置 | §12 |
| 自身保护 | `SeDebugPrivilege` 提权（`LookupPrivilegeValueW+AdjustTokenPrivileges`） | §13 |

### 0.3 与先前认知的差异（重要修正）

| 先前认知（来自套件其他组件的报告） | 本次实测 | 影响 |
|---|---|---|
| 「DeviceControl 通过 `LISSClientSDK.dll` 通信」 | `LISSClientSDK.dll`、`initLissHelper`、`LISS_SDK_*` 等 13 个字符串**在两个二进制中均无任何引用点**（字节级 4 字节指针搜索 + Ghidra xref 双重验证，§6.3）；实际通信是 **UDP 127.0.0.1:8045**（发往 `LissHelper.exe`，见 §6.5） | 机制定性修正 |
| 「`LISS_SDK_InitIntance` 等由 DeviceControl 调用」 | 这 7 个导出名只是**死字符串**（可能来自旧版直连实现，被链接器留下但无代码引用） | 澄清 |
| 「进程枚举靠 CreateToolhelp32Snapshot」 | 导入表中**没有**任何进程枚举 API（§2.2）；新进程由**内核驱动推送** | 机制修正 |
| 「FbdAssets 是 USB 设备过滤驱动」 | 是。但 IOCTL 协议本次首次确认：读 `0x85990010`、写 `0x8599000c`，4 字节标志位 | 新增协议事实 |
| 「DeviceControl 是 GUI 程序」 | **Subsystem=3（CUI 控制台）**，无窗口资源（.rsrc 仅 0x1e0 字节版本信息） | 属性修正 |

---

## §1 身份与文件属性

### 1.1 两个样本

| 属性 | x86 | x64 |
|---|---|---|
| 路径（样例包内） | `samples/os-easy/x86/DeviceControl_x86.exe` | `samples/os-easy/x64/DeviceControl_x64.exe` |
| 大小 | 420,864 B | 535,040 B |
| SHA-256 | `9432cbc3a6ab1695bb44d8378cdb6f632b6d098fdf0e0e147d082baca33a51bf` | `f602617b02ed4d8604a548abe85e04047bf0cc0cf0906d442fc0e522a28f4587` |
| MD5 | `89176b2a345c1291885afdf2df0aa37d` | `fff190ae29ef3bdc581d163a637ee986` |
| 编译时间戳 | 2023-11-09 08:45:51 UTC | 2023-11-09 08:45:32 UTC |
| 链接器 | MSVC 14.20 | MSVC 14.20 |
| 入口 | `0x44cae9` | `0x1400506fc` |
| 节 | `.text .rdata .data .rsrc .reloc`（5 节） | `.text .rdata .data .pdata .rsrc .reloc`（6 节，多 x64 异常表） |
| SizeOfImage | `0x6a000` | `0x87000` |
| DllCharacteristics | `0x8140`（ASLR+DEP+TS） | `0x8160`（+HIGH_ENTROPY_VA） |
| CheckSum | 0（未校验） | 0 |
| TLS 目录 | 有（`0x57fdc`，0x18 B） | 有（`0x699b8`，0x28 B） |
| 代码签名 | **无**（Security Directory 为空） | **无** |
| 资源 | 仅 `0x18` 类型 1 项（版本信息壳，无图标/对话框） | 同左 |

### 1.2 PDB 与构建树

两个样本的 CodeView 路径**逐字符相同**：

```
D:\dmt\master\10.9\Source\DeviceControl\bin\DeviceControl.pdb
```

x86 PDB GUID `3a9a1bc6-ed00-4da6-87ac-6684f598b4bf`（age 1）；x64 PDB GUID `5bfe8b8c-5ef5-4766-bf87-eb6c37efd936`（age 1）。同一次构建（19 秒内）产出两个架构，x64 略先链接（08:45:32 < 08:45:51）。`master/10.9` 说明这是 10.9 版本主干。依赖头文件树：`D:\dmt\master\dependency\include\boost\...`（异常字符串中可见）。

### 1.3 manifest

两者完全相同（文件偏移 x86 `0x62c99` / x64 `0x82099`）：

```xml
<requestedExecutionLevel level='asInvoker' uiAccess='false' />
```

**不要求管理员权限**。但它要做的事（开驱动设备、`SeDebugPrivilege`、终止他人进程）通常需要管理员——推断：由父进程（Teacher/ProcessProtect 家族）以提权上下文启动它，或套件安装器给它配置了兼容性标记；静态范围内无法证实，列 §17。

---

## §2 导入面与第三方库

### 2.1 导入的第三方（非系统）DLL

| DLL | 导入符号 | 用途 |
|---|---|---|
| `NetLimitInterface.dll` | `CNetLimitInstance::CNetLimitInstance` / `~CNetLimitInstance` / `SetWhiteRule(NET_LIMIT_INFO*)` | 网络限速策略下发（§9） |

（其余 17/18 个 DLL 全为系统库。**注意 `LISSClientSDK.dll` 不在导入表中**——与 §6.3 的死字符串发现一致。）

### 2.2 关键系统导入（按能力分组）

| 组 | API | 备注 |
|---|---|---|
| 进程 | `OpenProcess`(0x1fffff/0x410)、`TerminateProcess`、`K32GetProcessImageFileNameW`、`CreateProcessA` | **无** `CreateToolhelp32Snapshot`/`Process32First`/`EnumProcesses`——进程发现完全交给驱动 |
| 动态加载 | `LoadLibraryA/W`、`GetProcAddress`、`FreeLibrary`、`GetModuleHandleW/ExW` | 用于 ntdll 的 `Zw*` 与 easyusbctrl |
| 注册表 | `RegOpenKeyExW`、`RegQueryValueExW`、`RegCloseKey`（仅 4 个，**只读**） | 读 `SOFTWARE\LISSClient\liss` 的 `InstallPath` |
| 驱动 | `CreateFileW`、`DeviceIoControl`、`CloseHandle` | ProcFireWall + FbdAssets |
| 同步 | `CreateEventW/A`、`OpenEventW/A`、`SetEvent`、`ResetEvent`、`WaitForSingleObject(Ex)` | **无** `CreateMutex`——单实例用事件不用互斥体 |
| 网络 | `WS2_32`（`inet_ntop`/`inet_pton` 等 15 项按序号导入）、`IPHLPAPI`（`GetAdaptersAddresses`/`GetAdaptersInfo`） | 取本机 IP/MAC |
| 诊断 | `dbghelp!MiniDumpWriteDump`、`IsDebuggerPresent`、`SetUnhandledExceptionFilter` | 崩溃转储 |
| 版本 | `VERSION.dll` 三件套（`GetFileVersionInfoW` 等） | 读其他模块版本 |
| CRT | api-ms-win-crt-* 全套、`MSVCP140`（119 项，含 `_Thrd_*` 线程）、`VCRUNTIME140` | 标准运行时 |

### 2.3 静态链接的第三方库（从字符串/符号证据）

| 库 | 证据 |
|---|---|
| **boost 1.x** | `regex`（100+ 条错误消息，含 POSIX/Perl 语法错误全表）、`filesystem`（`boost::filesystem::remove/status/file_size/path codecvt` + FSCTL `0x900a8` reparse-point 探测，§9.4 修正框）、`exception_ptr`、`format`、`function` |
| **jsoncpp** | `Json::Value` 全套断言/错误字符串（`duplicateStringValue` 等 30+ 条） |
| **spdlog**（推断） | 日志封装模式 `"info"` 级别标签 + 套件同款 `spdlog.dll` 存在于同目录（x86 包） |
| **EasyUsb 封装** | `easyusbctrl.dll` 动态加载（x86/x64 包内都有此 DLL），`EasyUsb_StartWorking`/`EasyUsb_StopWorking` |

---

## §3 启动链（main → 分支）

### 3.1 入口与 main

- x64 入口 `entry(0x1400506fc)` → `__security_init_cookie` → CRT 启动器 `FUN_140050580`（`__scrt_*` 全套）→ **main = `FUN_14002f9c0(argc, argv, envp)`**
- x86 对应链：入口 `0x44cae9` → main = `FUN_0042f7c0` 附近（同构，函数名不同）

### 3.2 main 的完整流程（以 x64 `FUN_14002f9c0` 为准，x86 同构）

```
main(argc, argv, environ)
 ├─ 1. OpenEventW(0x1f0003, FALSE, L"DeviceControlEvent")   ← 单实例守卫
 │      已存在 → 直接 return 0（前实例还活着，本实例退出）
 ├─ 2. 创建日志器("DeviceControl")，读配置 LogLevel
 ├─ 3. 初始化策略容器（_DAT_14007cdd0 = 0xbc000000 ← 默认 CtrlCode 掩码！）
 ├─ 4. 读配置 IpProto（GetEnvironmentVariableA 链）
 ├─ 5. 初始化网络限速默认值 FUN_1400283b0/0x140028390
 ├─ 6. 创建全局事件 DeviceControlEvent 存入 DAT_14007ce88
 ├─ 7. 调 FUN_140021610() = 向 127.0.0.1:8045 发 UDP {"type":"check-liss-sdk"}（同步请求，等回包）
 │      回复 ≠ "success" → 日志 "Liss is not exist!"
 │        → FUN_1400283c0('\0','\0')  ← 外设管控两个开关全部关闭
 │        → 进入主循环（空转，等待 SDK 出现）
 └─ 8. IpProto == 6 → UDP 端点绑定 [::1]:8454，处理器 = FUN_140029310（收包循环 FUN_14000FDF0）
        否则       → UDP 端点绑定 127.0.0.1:8454，处理器 = FUN_140029310
```

**关键点**：
- **`0xbc000000` 是策略掩码默认值**——与 §7 策略解析中 `(Ctrl & 0xbc000000) == 0xbc000000` 的判定完全对应，说明这 6 个高位 bit 是「策略类型标识符」。
- **`IpProto` 配置决定 IPv4/IPv6 绑定**—— classrooms 纯 IPv6 环境时监听 `::1`。
- **LISS 不存在时程序不退出**，只关外设管控、继续空转——这是「先装管控端、后装 LISS」顺序的容错。

### 3.3 x86/x64 互拉（宽度自适应启动）

`FUN_0041e3d0`（x86 `0x41e3d0`；x64 对应 `0x14002d6f0` 链）：

```
if (FUN_00425040() == 0)      ← IsWow64Process 链：0 = 32 位进程
    cmd = "DeviceControl_x86.exe "
else
    cmd = "DeviceControl_x64.exe "
FUN_00425140()                 ← CreateProcessA(NULL, cmd, ..., lpDesktop, ...)
```

**注意**：两个 exe 名字符串**在两个二进制中都存在**（x86 内嵌 `DeviceControl_x64.exe ` 于 `0x454f6c`、x64 内嵌 `DeviceControl_x86.exe ` 于 `0x1400654c8` 附近），证明这是**同一份源码的同一分支**，运行期按自身位数选择对位兄弟。`UnInstall.exe` 进程清单里出现的 `DeviceControl_x64.exe`（先前 Teacher.exe 报告引用）与此一致。

---

## §4 策略入口：UDP 接收端（8454）

main 通过 `FUN_14000F8E0(端点对象, "127.0.0.1"|"::1", 0x2106(8454), &FUN_140029310)` 注册**唯一处理器 `FUN_140029310`（策略分发器，见 §7）**；收包循环为 `FUN_14000FDF0`（socket 句柄取自端点对象 `+8`，`recvfrom` 按 `IpProto` 选择 28/16 字节 `sockaddr`）。
**传输层为 UDP，不是 HTTP**（取证见 §6.5），且该端点绑定在**回环地址**（`127.0.0.1` 或 `::1`）。策略由 **`StudentLogic.dll`** 推送（REA 取证：`FUN_10076160` @ `0x10079101` `PUSH 0x2106` → 构造 `"127.0.0.1"` → `FUN_1008E6C0` `sendto`，见 §6.4）。

**该端点单向接收、不回包**：收包循环 `FUN_14000FDF0` 在 `select` + `FD_ISSET` 后仅 `recvfrom` 到一个 32 KiB 缓冲区，
再把该缓冲区作为字符串交给处理器 `FUN_140029310`，**全函数无 `sendto`**（证据 `ev_8ad60b8b323127a2c571f35d4aef055f378ec43475d1b72246414322ab88fef8`）。

已确认的服务端路径/请求类型（从处理器内字符串与 JSON 构造推断）：

| 证据 | 位置 |
|---|---|
| 处理器含全部策略动作字符串（`Enable/Disable NetWork`、`Enable/Disbale DUOC`、`Enable/Disable Application Limit`、`Enable Application White/Black Mode`、`Enable/Disable  Keyfilter`、`Enable/Disable KC`） | `0x140029310`（x64）/`0x421b30`（x86） |
| 处理器内调 `FUN_1400283c0(FbdAssets bit5, bit1)` | 同上 |
| 处理器内调 `FUN_1400326e0`（ProcFireWall 事件）| 同上 |

---

## §5 单实例与事件

| 对象 | 类型 | 名称 | 证据 |
|---|---|---|---|
| 单实例守卫 | Event | `DeviceControlEvent` | main 首步 `OpenEventW(EVENT_ALL_ACCESS\|0x1f0003)` 存在即退；随后 `CreateEventW` 存入全局 `DAT_14007ce88`（x64）/对应全局（x86 `0x426c30` 附近） |
| 监控线程停止 | Event | （匿名，句柄存对象 +8） | 监控循环 `WaitForSingleObject(h, INFINITE)`，`0x429720`/`0x1400312c0` 模式 3 时 `SetEvent` 唤醒退出 |
| 日志目录 | 目录 | `C:\ProgramData\LISSClient\`（x86 宽字符串） | `\\.\FbdAssets` 前的路径准备 |

---

## §6 UDP 客户端（→ 127.0.0.1:8045，LissHelper 服务端）

### 6.1 四个端点（全部已恢复）

| 端点（type 字段） | 请求 JSON 字段 | 方向 | 触发函数（x86 / x64） |
|---|---|---|---|
| `check-liss-sdk` | （无额外字段） | DC → LissHelper（UDP） | `0x41e780` / `0x140025500` |
| `start-lissNet` | `type`, `ip`, `mac`, `filepath` | DC → LissHelper（UDP） | `0x41e8a0` / `0x140025650` |
| `support-use-device-control` | `type`, `networktraffic`, `network`, `device`, `process` | DC → LissHelper（UDP，查询） | `0x41ea40` / `0x140025aa0`；封装 `0x427440`/`0x140027440` 回非 "failed" 即支持 |
| `stop-device-control` | `type`, `stopnetworktraffic`, `stopnetwork`, `stopdevice`, `stopprocess` | DC → LissHelper（UDP，停用） | `0x41ec40` / `0x140025830`；封装 `0x4273d0`/`0x1400273d0` |

端口 **8045**（`0x1f6d`）在 x86 出现 4 次（四个端点函数各一次）、x64 相同（`0x140025500/650/830/aa0`），逐字节核对一致。
四个请求均为 **UDP 单包 JSON**（`sendto`），其中 `check-liss-sdk`/`support-use-device-control` 同步等回包，`start-lissNet`/`stop-device-control` 为 fire-and-forget；传输层取证见 §6.5。

### 6.2 `start-lissNet` 的完整语义（请求 LISS 侧拉起嗅探器）

`FUN_140022e30`（x64）/`FUN_0041c750`（x86）：

1. `GetAdaptersAddresses` 取本机网卡 → `ip`、`mac`（x64 `0x1400230d0`，含 `inet_ntop`）；
2. 定位 `LISSNetInfoSniffer\LISSNetInfoSniffer.exe`（相对 InstallPath，字符串 `0x45443c`）；
3. UDP 发送 `{"type":"start-lissNet","ip":...,"mac":...,"filepath":<exe 路径>}` → `127.0.0.1:8045`（`sendto`，不等回包；见 §6.5）；
4. 把 `<exe> "<filepath>"`（引号包裹）拼成字符串，**仅用于写日志** `[GetHttpsData] filepath :%s!`；**本组件不启动该进程**；
5. `FUN_140020600` 清理对象。

> **勘误（2026-11-08，REA 复核）**：2026-10-31 版第 4 步写「成功后…再经 `CreateProcessA` 启动嗅探器」，**不成立**：
> ① 该请求是 fire-and-forget（`FUN_140027850` = `sendto` → `Sleep(10)`），不存在“成功”判定；
> ② `CreateProcessA` 在全二进制的**唯一代码调用点**是 `0x14002D7B7`（函数 `FUN_14002D6F0`，即 §0.1 的 x86/x64 对位自拉），与本路径无关；
> ③ 嗅探器实际由 `LissHelper.exe` 的 `start-lissNet` 分支拉起（[`../others/03_LISSHELPER_REVERSE.md`](../others/03_LISSHELPER_REVERSE.md)）。
> 证据：`FUN_140022E30` `ev_44d3f73c6cc8503d76a05cecd3f08dee698c670c852d27cd195b8330c1b2c981`、
> `FUN_140021BD0` `ev_a44ee08d47a5c871f600bcff8e21eab1658e5cd866c6f2951302ed841a5aeebe`、
> `CreateProcessA` 引用点 `ev_d4b5c618601731197736bb8d6473897afc95a583dd7b10d3e733031b49f9e59a`、
> 8454 收包循环 `ev_8ad60b8b323127a2c571f35d4aef055f378ec43475d1b72246414322ab88fef8`。

**这纠正了先前对 LISSNetInfoSniffer 报告的一个盲点**：嗅探器除被 MMC 直接拉起外，还有 **DeviceControl 这条备选拉起路径**（经 `LissHelper` 的 `start-lissNet`，UDP 8045）。

### 6.3 死字符串区（`LISS_SDK_*` 等零引用的成因）

以下字符串在**两个二进制**中都存在，但**全文件 4 字节指针搜索 + Ghidra xref 双重验证均为零引用**：

| 字符串 | x86 地址 | x64 地址 |
|---|---|---|
| `LISSClientSDK.dll`（宽） | `0x45452c` | `0x140063230` |
| `[initLissHelper] lissPath:%s` / `hMod SUCCESS` / `hMod failed[%d]!` | `0x454504/550/654` | `0x140063208/254/356` |
| `LISS_SDK_InitIntance` / `FreeIntance` / `IsLoginUiGoingToShow` / `SendBroadcastTypeInternal` / `IsSupportMMCStrategy` / `SendMMCStopStrategy` / `SendMMCMonitorKeywordFilePath` | `0x454578–0x45462c` 连续 | `0x140063280–0x14006332c` 连续 |
| `SSLKEYLOGFILE` ×3 | `0x454930/940/990` | `0x1400635d8/5e8/638` |
| `C:\ProgramData\LISSClient\sslkey.log` | `0x4549a0` | `0x1400636d8` |
| `InstallPath` / `SOFTWARE\LISSClient\liss`（宽） | `0x4544d4/4a0` | `0x1400631d4/168` |
| `[CanUseDeviceControl]` ×2 / `[SupportUseDeviceControl]` ×3 / `[StopDeviceControl]` ×2 / `[SendKeywordFilepath]` ×3 / `[CanBroadcast %d]` / `[MMPCSendBroadcastType]` | `0x454680–0x4548c4` | `0x1400633c0–0x140063570` |
| `LissApp` | `0x453e2c` | 对应 |

**结论（证据级：A）**：这些是**前代「直接 LoadLibrary 调 SDK」实现的残留**——SDK 导出名表、加载日志、能力查询日志。当前版本改走 UDP 桥（§6.1）后，这批字符串失去代码引用但仍被链接进来（MSVC 不剔除 .rdata 中未被引用的字符串常量属于常见现象，此处以「零引用」为实测事实，是否为死代码列 §17 待运行时验证）。

### 6.4 方向澄清

- **8045 的服务端是 `LissHelper.exe`**（UDP 监听方，已由 [`../others/03_LISSHELPER_REVERSE.md`](../others/03_LISSHELPER_REVERSE.md) 与 [`../others/07_PORT_8045_LOOPBACK.md`](../others/07_PORT_8045_LOOPBACK.md) 双向证实：LissHelper 绑 `[::]:8045`，其分派表恰含这 6 条 `type`）。
- **请求的构造方是 DeviceControl**（客户端），`support/stop` 等 JSON 由 DeviceControl 生成后发出。
- **8454 的上游 = `StudentLogic.dll`**（2026-11-08 REA 取证，**推翻此前“LISSClientSDK 侧”推断**）：
  `FUN_10076160` @ `0x10079101` `PUSH 0x2106`(8454) → `FUN_100133F0("127.0.0.1")`（字面量 `0x1023B5D4`）→
  `FUN_1008E6C0`（UDP：`htons→inet_addr/inet_pton→socket→sendto→Sleep(10)→closesocket`，无回包）。
  证据：`ev_60920814eae787bba022e17f658104a660cb3c1b588caf3596d43de7fb8ef390`、`ev_e220a8548bdc0e98db6313371def00a3aae8eef1e56a275502006399dd697e51`、`ev_2b3087992dedbd127b58f8e7278befd4cdf36e8b6f9b86ae442c9f511dc4d8b8`。
- `LissHelper` 再通过 `HKLM\SOFTWARE\LISSClient\liss\InstallPath + sdk\x86\LISSClientSDK.dll` 动态加载 SDK 完成实际能力调用。

### 6.5 传输层取证（2026-11-08 REA 复核）

**结论：8045 请求与 8454 接收都是 UDP，不是 HTTP。** 依据：

| 取证项 | 观测事实 |
|---|---|
| 导入面 | `WS2_32` 仅 `socket(23)/bind(2)/closesocket(3)/sendto(20)/recvfrom(17)/select(18)/setsockopt(21)/htons(9)/ntohs(15)/inet_addr(11)/__WSAFDIsSet(151)` + `inet_pton`/`inet_ntop`；**无 `connect`/`listen`/`accept`/`send`/`recv`**，且不含任何 HTTP 库（WinHTTP/WinINet/libcurl/Boost.Beast） |
| 8045 客户端 | `FUN_140027BB0`：`socket(AF_INET6=0x17, SOCK_DGRAM=2, 0)` → `bind`（本地端口从 `8045+10` 起递增）→ `sendto` → `select`（100×100 ms，上限约 10 s）→ `recvfrom`，**仅比较回包源端口是否等于 8045** |
| 8454 接收端 | `FUN_14000F8E0` 只写入端点地址、端口（`0x2106`）、处理器，并把 socket 句柄字段置 `-1`；`FUN_14000FDF0` 用该句柄 `recvfrom`，按 `IpProto==6` 选 28/16 字节 `sockaddr` |
| 协议形态旁证 | 请求无 HTTP 方法/头/状态行；`LissHelper` 的应答是纯文本 `success`/`failed`（6/7 字节） |

⇒ 本报告正文已按此改写（§0、§4、§6、主流程、图示、附录 C）；原“HTTP 服务端/客户端”“POST”“URI 端点”表述不再使用。**端点（`type` 值）、JSON 字段、动作映射等内容结论不受影响**。

---

## §7 策略解析与分发（核心函数）

### 7.1 分发器

- x86：`FUN_00421b30`（18,551 字节伪代码，x64 对应 `FUN_140029310` 26,943 字节）
- 输入：UDP 数据报体（JSON，单包，来自回环 8454 端点）
- 流程：
  1. `FUN_0041efd0`（x86）/`0x1400230d0` 链——解析 JSON：
     - 顶层 `CtrlCode`（数值），要求 `(CtrlCode & 0xbc000000) == 0xbc000000`，否则丢弃；
     - `apps` 数组，元素含 `app`（进程路径）、`act`（"1"/"0"）等字段；
  2. 按 `CtrlCode` 位掩码分发（默认值 `0xbc000000` 来自 main）。

### 7.2 位掩码 → 动作映射（从分发器反推）

| 位 | 动作（日志字符串即动作名） | 执行函数（x86 / x64） |
|---|---|---|
| `& 1` | **禁用外网（`Disable NetWork`）** | `NET_LIMIT_INFO{mode=2}`（黑白名单/重设规则）；x64 实测：`0x140029575 AND 1` → `[RSP+0x21]` → `0x140029c23` 判 `[0x21]` → `0x140029c50` 日志 `Disable NetWork`（2026-09-22 抓包复现，见 `behaviorcontrol/02_PCAP_ANALYSIS.md` §6） |
| `& 2` | **启用网络规则（`Enable NetWork`）** | `NET_LIMIT_INFO{mode=3}` → `SetWhiteRule`（§9）|
| `& 4` | DUOC 停用 | `Disbale DUOC` → `EasyUsb_StopWorking`（`0x42a0f0`/`0x140033730`）|
| `& 8` | 应用管控停用 | `Disable Application Limit` → 进程监控模式 3（§8）|
| `& 0x10` | **应用黑名单模式** | `Enable Application Black Mode` → 加黑名单进程 → 模式 1 |
| `& 0x100` | （应用管控启用，进入白/黑分支前提） | `Enable Application Limit` → 模式 3 预置 |
| `& 0x1000` | DUOC 启用 | `Enable DUOC` → `EasyUsb_StartWorking`（`0x42a000`/`0x140033650`）|
| `& 0x10000` | FbdAssets 开关 1 | `FUN_0041fe60(bit5_source, bit1_source)`（§10）|
| `& 0x100000` | 白/黑模式选择 | `0x100000==0` → 黑名单分支；`!=0` → 白名单分支 |
| （组合）| `Disable NetWork` | `NET_LIMIT_INFO{mode=2}` + IP/城市名单填充 |

**注意**：上表是从**日志字符串与执行函数的因果对**反推的语义；位值的含义无法 100% 从静态确定（例如 `&1` 是否确为 Keyfilter 依赖日志分支嵌套），已按最强证据归位，残余不确定列 §17。

> **2026-11-08 勘误（抓包 + REA 复核）**：`& 1` **不是**键盘过滤，而是 **`Disable NetWork`（禁用外网）**。证据：`DeviceControl_x64` 分派器 `FUN_140029310` 内 `0x140029575 AND EAX,0x1` → `[RSP+0x21]=1`；随后 `0x140029c23` 测试 `[0x21]`，成立即执行 `0x140029c50`（日志字符串 `Disable NetWork`）并按 `NET_LIMIT_INFO{mode=2}` 处理。真实机房抓包中 `CtrlCode=0xBC000011`（位 0 置位）期间，学生机**非私网流量归零**、LAN 教学流量不受影响，与 `Disable NetWork` 完全吻合；`0xBC000000` 清空后立即恢复。详见 [`behaviorcontrol/02_PCAP_ANALYSIS.md`](../behaviorcontrol/02_PCAP_ANALYSIS.md) §5/§6。键盘过滤对应位仍需单独复核（`Enable KC` / `Disable  Keyfilter` 分支尚未与本表对齐）。

### 7.3 `NET_LIMIT_INFO` 结构（0x3350 字节，两次实例化均 memset 0x3350 后填充）

| 偏移 | 类型 | 语义（证据） |
|---|---|---|
| `+0x00` | DWORD | 模式：`2`=Disable NetWork（下黑名单）、`3`=Enable NetWork（清空）——两次调用分别写 3 和 2 |
| `+0x18` | DWORD | IP 数量（`*(int*)(buf+0x18)=count`） |
| `+0x1c` | DWORD[n] | IP 数组（`Ordinal_11()` 解析后逐个填入，步长 4） |
| `+0x14c` | DWORD | 城市/域名数量（`*(int*)(buf+0x14c)=count`） |
| `+0x150` | 0x100 B × m | 城市名槽（`memcpy(buf+0x150+i*0x100, str, len)`，即每项 256 字节） |

（`mode=3` 时结构被 memset 清零后仅写首 DWORD=3——即「清空规则」；`mode=2` 时先从全局 `DAT_004646c0`（x86）拷贝 4 字节基线再逐项填 IP/城市。）

---

## §8 进程管控（ProcFireWall 驱动客户端）

### 8.1 驱动协议

| IOCTL | 输入 | 输出 | 语义 | 函数（x86 / x64） |
|---|---|---|---|---|
| `0x222000` | **x86: 8 B / x64: 16 B**（= `this+4, this+8` 两指针宽字段，即事件句柄对） | 无 | 注册事件句柄，驱动用它通知新进程 | `0x429300` / `0x1400326e0` |
| `0x222004` | 120 B 缓冲（in=out） | 同缓冲被驱动填充 | **拉取新进程 PID 数组**（30 × DWORD） | `0x4282a0` / `0x140031620` |
| `0x222008` | 无 | 无 | 停止通知/反注册 | `0x429460` / `0x1400328e0` |

设备打开：`CreateFileW(L"\\\\.\\ProcFireWall", 0xc0000000 /*GENERIC_READ|WRITE*/, 0, NULL, 3 /*OPEN_EXISTING*/, 4, NULL)`。
`0x222000/04/08` 属于 `FILE_DEVICE_UNKNOWN`(0x22) 的用户自定义码族（`CTL_CODE(0x22, 0x800+i, ...)` 形式），方法/访问位与 `0x222004` 的 in=out 缓冲一致（METHOD_BUFFERED）。

### 8.2 监控线程主循环（`0x4282a0` / `0x140031620`）

```
初始化白名单（12 项，见 §8.3）
loop:
  if (stop_flag || hDriver == INVALID_HANDLE) break
  WaitForSingleObject(hEvent, INFINITE)          ← 驱动通知
  DeviceIoControl(h, 0x222004, buf, 120, buf, 120, &n, NULL)
  for pid in buf[0..30) while pid != 0:
      if pid == GetCurrentProcessId() continue
      if !FUN_…(pid)  continue                    ← ZwSuspendProcess 探活+冻结
      if mode == 2 (黑名单驱动的放行模式):
          img = K32GetProcessImageFileNameW(pid)  → 取 \Device\... 尾段文件名
          if img ∈ 白名单(路径前缀)  → ZwResumeProcess(pid)   （放行）
          else:
              再经 FUN_1400320a0（QueryDosDeviceW 链）二次确认
              if 仍不在白名单 → TerminateProcess(h,0) 终止
      elif mode == 1 (严格白名单):
          if 取名失败或不在白名单 → TerminateProcess
          else → 日志 "Need DisableProcess %s, pid:%d" → TerminateProcess
```

**模式语义**（`+0x38` 字段，由 `FUN_00429720(mode)` 写入）：
- `1` = 黑名单：名单内**禁用**（日志 Need DisableProcess 后终止），名单外放行；
- `2` = 白名单：**仅名单内放行**，其余终止（对已冻结进程做路径前缀豁免再判）；
- `3` = 停止：关设备句柄、`SetEvent`、销毁线程、清列表。

（`FUN_140032510` 逻辑：mode==1 时 `FUN_140032580(名单内)→放行=1`；mode==2 时 `名单内→0`（即名单外才返回 1=杀）。两模式方向相反，与 8.2 伪代码一致。）

### 8.3 路径白名单（12 项，硬编码）

```
\windows\   \oseasy\   \os-easy\   \hpi\   \tfclass\
dismhost.exe   setuphost.exe   \windows defender\
localbridge.exe   hxtsr.exe   \VNCRemoteDesktop\
```

匹配方式：进程镜像全路径 `\Device\HarddiskVolumeN\...` 转小写后做**子串/前缀匹配**（`FUN_140031130(tolower)` + 迭代器查找）。
语义：这 12 个前缀命中的进程**永不终止**——系统组件（windows、setuphost、dismhost、defender）、教学软件自家路径（oseasy/os-easy/hpi/tfclass）、远教工具（VNCRemoteDesktop）、以及两个被误杀过的大型系统进程（localbridge/hxtsr 是 Windows 10 的输入法/遥测组件，加进来推测是踩坑后的豁免——标「推断」）。

### 8.4 Zw 系列动态解析

```
HMODULE ntdll = LoadLibraryW(L"ntdll.dll");
ZwSuspendProcess = GetProcAddress(ntdll, "ZwSuspendProcess");
ZwResumeProcess  = GetProcAddress(ntdll, "ZwResumeProcess");
```

x86 对应 `0x428cb0`（挂起探测）/`0x429110`（恢复）；x64 `0x140032e30`/`0x140032aa0`。`OpenProcess(0x1fffff=PROCESS_ALL_ACCESS)`。

---

## §9 网络限速（NetLimitInterface.dll）

### 9.1 调用方式（静态导入，非 LoadLibrary）

```cpp
CNetLimitInstance inst;              // 导入符号 ??0CNetLimitInstance@@QAE@XZ
inst.SetWhiteRule(pNetLimitInfo);    // ?SetWhiteRule@CNetLimitInstance@@QAEXPAUNET_LIMIT_INFO@@@Z
// 析构 → 卸载规则? 不，析构仅清理实例
```

x86 封装 `FUN_0041e720`；x64 `FUN_1400254c0`。**NET_LIMIT_INFO 类型名直接出现在反编译输出**（Ghidra 从导入签名恢复了类型名）。

### 9.2 Enable NetWork（模式 3，清空）

```cpp
p = new(malloc(0x3350)) BYTE[0x3350]; memset(p,0,0x3350);
*(DWORD*)p = 3;                      // mode=3
SetWhiteRule(p);                     // → NetLimitInterface → 底层（wfp? 驱动? 未在本样本内）
```

### 9.3 Disable NetWork（模式 2，下发黑名单）

```
p = malloc(0x3350); memset 0
从全局基线 (DAT_004646c0, 4 字节) 拷贝
*(DWORD*)(p+0) = 2
for each city in 名单: if act=="0": memcpy(p+0x150+i*0x100, city)
for each ip   in 名单: if act=="0"（解析失败→"1" 跳过）: p[0x1c+4*n] = inet_addr(ip)
*(DWORD*)(p+0x18)  = ip_count
*(DWORD*)(p+0x14c) = city_count
SetWhiteRule(p)
日志 "Cites:%s" / "Ip:%s"
```

**结构含 0x3350 = 13,136 字节**（IP 槽 + 0x150 起的 256B×N 城市槽），远大于常见需求——推断上限为 48 个 IP × 4 B + 48 个城市 × 256 B 量级（精确上限静态不可判，§17）。

### 9.4 修正框：`0x900a8` 不是驱动协议

`FUN_1400359b0`（x64）中的 `DeviceIoControl(h, 0x900a8, NULL, 0, buf, 0x4000, ...)` **不是**本组件的功能 IOCTL——同函数群内嵌 `boost::filesystem::remove` 字符串、`GetFileAttributesW`+`FILE_ATTRIBUTE_REPARSE_POINT` 判定与 `RemoveDirectoryW/DeleteFileW` 包装，这是 **boost::filesystem 的内部 reparse-point 探测**（`FSCTL_GET_REPARSE_POINT`，`CTL_CODE(FILE_DEVICE_FILE_SYSTEM, 42, ...)` = `0x900a8`）。已从驱动协议表中剔除，避免误报。

---

## §10 USB/外设管控（FbdAssets 驱动客户端）

### 10.1 设备与协议

设备：`CreateFileW(L"\\\\.\\FbdAssets", 0xc0000000, 0, NULL, 3, 0x80, NULL)`（x86 `0x41ee40` / x64 `0x140025d10`，句柄缓存于对象 +0）。

| IOCTL | 输入 | 输出 | 语义 | x86 函数 | x64 函数 |
|---|---|---|---|---|---|
| `0x85990010` | 4 B | 同 4 B（in=out 回读） | **读**当前标志位 | `0x41c620` | `0x140022ce0` |
| `0x8599000c` | 4 B | 同 4 B | **写**标志位 | `0x41fed0` | `0x140027100` |

（`0x85990010`/`0x8599000c` = `CTL_CODE(0x8599, …)` 自定义设备码族，in=out 长度 4、METHOD_BUFFERED。）

### 10.2 标志位语义

组合函数 `FUN_0041fe60(param_1, param_2)`（x86）/`FUN_1400283c0`（x64）：

```cpp
u = read_flag();
if (param_1 == 2)      u |= 2;         // bit1 = 开
else if (param_1 == 1) u &= ~2;        // bit1 = 关
if (param_2 == 2)      u |= 0x20;      // bit5 = 开
else if (param_2 == 1) u &= ~0x20;     // bit5 = 关
write_flag(u);
```

来源（两层调用链均已核实）：
- **策略分发器**（`0x421b30`/`0x140029310`）：`FUN_1400283c0((Ctrl&0x100)!=0, (Ctrl&0x10000)!=0)` —— 策略位直接映射两个开关；
- **main**（`0x14002f9c0`）：`check-liss-sdk` 失败时 `FUN_1400283c0('\0','\0')` —— **LISS 不在 → 双双关闭**（外设管控解除）。

**bit1/bit5 的具体设备语义**（USB 存储块用/打印机禁用/端口禁用等）无法从本样本确定——`FbdAssets` 驱动不在样本内（`mtdrpt.sys`/`mtpcpt.sys` 是 ProcFireWall 的候选驱动，§17）。仅能确认：两位是**独立开关**、由策略位驱动、LISS 缺席时归零。

### 10.3 easyusbctrl.dll（DUOC 通道）

`FUN_00429f40`（x86）`LoadLibraryA("easyusbctrl.dll")` → `GetProcAddress("EasyUsb_StartWorking")` / `("EasyUsb_StopWorking")`，日志：
- `load libray easyusbctrl.dll failed!error:%d`
- `Call EasyUsb_StartWorking` / `PStart GetProcAddress faild, error is %d`
- `Call EasyUsb_StopWorking` / `PStop GetProcAddress faild, error is %d`

由策略位 `&4`（Disbale DUOC）/`&0x1000`（Enable DUOC）触发。这是 FbdAssets 之外的**第二条 USB 通道**（用户态 DLL vs 内核设备），二者并行存在。

---

## §11 关键字管控（KC 通道）

策略位 `&1`（`Enable KC` 分支）：

1. 构造 JSON `{"windowName":"UIStudentMainWnd","keys":[...]}` —— `keys` 来自策略里的关键字列表（x86 `0x421b30` 中 `FUN_00426040`/`FUN_0041ada0` 迭代）；
2. 若 `FUN_00420fb0()` 为真，附加 `keywords.json` 路径字段；
3. 整体并入 `start-lissNet` 请求（`0x41e8a0` 前置调用，同一 JSON 的 `filepath` 等字段）。

`UIStudentMainWnd` 是**学生端主窗口类名**——即关键字审计结果最终要送到学生端 UI 显示。这与 LISSNetInfoSniffer 报告 §8（WM_COPYDATA 上报）互补：**DeviceControl 侧也有独立的关键字下发通道**（windowName+keys），嗅探器侧的 `keywords.json` 与此处的 `keywords.json` 路径字符串（`0x454e74` 区）指向同一文件。

---

## §12 日志、崩溃转储与版本读取

| 功能 | 证据 |
|---|---|
| 日志 | spdlog 风格封装：`FUN_0041e560(buf, fmt, ...)` + `FUN_00407f60(buf, "info")` 两段式（message+level）；配置键 `LogLevel`（x64 `0x62280` 文件偏移）；字符串 `Build: %s %s`（`0x453eec`，启动横幅） |
| 崩溃转储 | `MiniDumpWriteDump` → `%s\%s-%04d%02d%02d-%02d%02d%02d-%ld-%ld.dmp`（宽字符串，`%s` 目录 + 时间戳 + pid + tid）；`SetUnhandledExceptionFilter` ×4（含 CRT 内部 3 处） |
| 版本读取 | `GetFileVersionInfoSizeW/GetFileVersionInfoW/VerQueryValueW` + `\VarFileInfo\Translation`、`\StringFileInfo\%08lx\%s` 模板，查询键 `FileDescription/FileVersion/InternalName/CompanyName/LegalCopyright/OriginalFilename/ProductName/ProductVersion` —— 用于**校验同目录其他模块版本**（推断：确认 NetLimitInterface/easyusbctrl 与主程序匹配） |

---

## §13 提权与自我保护

| 能力 | 实现 | 证据 |
|---|---|---|
| `SeDebugPrivilege` | `OpenProcessToken` → `LookupPrivilegeValueW(NULL,"SeDebugPrivilege")` → `AdjustTokenPrivileges` | x86 `0x4289a0` / x64 `0x140031d70`（唯一一处） |
| 反调试 | 仅 `IsDebuggerPresent`（CRT 内置，非主动反调试） | 导入表 |
| 自我保护 | **无**（无句柄复制保护、无 DACL 修改、无 watchdog 自拉起） | 导入表+字符串 |

`SeDebugPrivilege` 的唯一用途是让 `OpenProcess(PROCESS_ALL_ACCESS)` 对高权限进程成功——即**为了能杀/挂起系统级进程**，不是为了自我保护。

---

## §14 与套件其他组件的关系

```
Teacher.exe（教师端）
   │ 策略下发（既有报告 §管控）
   ▼
StudentLogic.dll（FUN_10076160 教师消息调度器）
   │ 策略推送：UDP 127.0.0.1:8454（push 0x2106 + FUN_1008E6C0 sendto）
   ▼
DeviceControl（本组件）
   ├─ 解析 CtrlCode / apps → 三通道执行
   │    ├─ \.\ProcFireWall   (0x222000/04/08，驱动推 PID → ZwSuspend/Resume/Terminate)
   │    ├─ NetLimitInterface.dll (SetWhiteRule，NET_LIMIT_INFO 0x3350 B)
   │    └─ \.\FbdAssets       (0x85990010 读 / 0x8599000c 写，4 字节 USB 标志)
   └─ 能力请求：UDP 127.0.0.1:8045 → LissHelper.exe
                                        │ LoadLibrary(sdk\x86\LISSClientSDK.dll)
                                        ▼
                                    LISSClientSDK（实际能力调用）
   （另：easyusbctrl.dll 为用户态 USB 通道；LISSNetInfoSniffer.exe 可由 start-lissNet 附带拉起）
```

| 关系 | 方向 | 证据 |
|---|---|---|
| ← `StudentLogic.dll`（UDP 8454） | 接收策略（策略进，REA 取证） | §4、§6.4 |
| → `LissHelper.exe`（UDP 8045） | 请求 SDK 能力（`check-liss-sdk`/`support`/`stop`/`start-lissNet`） | §6.1 |
| → `\\.\ProcFireWall` | 主控 | §8 |
| → `\\.\FbdAssets` | 主控 | §10 |
| → `NetLimitInterface.dll` | 主控（静态导入） | §9 |
| → `easyusbctrl.dll` | 主控（动态加载） | §10.3 |
| → `LISSNetInfoSniffer.exe` | **请求**拉起（UDP 8045 `start-lissNet` → `LissHelper` 实际执行 `CreateProcessA`）；本组件不启动 | §6.2 |
| ← `keywords.json` | 读（路径下发） | §11 |
| 姊妹宽度 | x86/x64 互拉 | §3.3 |

**与 LISSNetInfoSniffer 报告的交叉修正**：sniffer 报告 §3 记录的启动来源应补充 DeviceControl→SDK→start-lissNet→CreateProcessA 这条链（sniffer 自身无法区分启动者，本报告补上）。

---

## §15 安全评估

| 维度 | 评估 | 依据 |
|---|---|---|
| 进程终止范围 | **任意用户/系统进程**（`OpenProcess(PROCESS_ALL_ACCESS)` + `SeDebugPrivilege` + `TerminateProcess(h,0)`），仅受 12 项硬编码路径白名单约束 | §8、§13 |
| 误杀风险 | 白名单是**前缀匹配**，`\windows\` 等宽前缀 + 10 个具体 exe 名；非名单内的合法软件（如用户自装软件）在白名单模式下会被**无差别终止** | §8.2-8.3 |
| 权限要求 | manifest `asInvoker`，但功能需要 admin；启动上下文决定实际权限（推断由套件提权链提供） | §1.3 |
| 数据外发 | **无**（无外联 C2、无上传；网络仅回环 UDP 8454/8045） | §6 |
| 持久化 | **无**（无注册表写、无文件写、无服务创建） | §2.2 |
| 驱动依赖 | 强依赖 `\\.\ProcFireWall` 与 `\\.\FbdAssets` 两个设备——驱动缺失时进程管控直接失效（`CreateFileW` 失败→日志→函数返回 0） | §8.1、§10.1 |
| 输入校验 | UDP 报文 JSON 解析有 jsoncpp 完整错误处理；`CtrlCode` 有掩码白名单（`0xbc000000`）；无明显注入面（无 SQL、无命令拼接——`CreateProcessA` 的命令行来自自身拼接的 exe 路径+引号包裹参数） | §7、§6.2 |
| 缓解措施 | ASLR+DEP（x86）/ASLR+DEP+HEVA（x64）；**无签名**（加载时信任链取决于套件安装器） | §1 |

**定性**：这是一个**合法教学管控工具的执行端**，但其能力（任意进程冻结+终止）在恶意场景下同样致命。判定依据（合法面）：安装于教室镜像、与教学端组件同目录、白名单针对教学场景、无数据外发、无持久化、无隐藏行为。

---

## §16 覆盖度统计

| 指标 | x86 | x64 |
|---|---|---|
| Ghidra 过程总数 | 3,151（2,858 本地 + 293 外部） | 2,755（2,460 本地 + 295 外部） |
| 反编译覆盖 | **2,858/2,858 = 100%** | **2,460/2,460 = 100%** |
| 反编译失败 | 0 | 0 |
| 字符串（Ghidra 定义） | 817 | 817 |
| 枚举调用次数 | 96（搜索前缀分割） | 96 |
| 反编译耗时 | 90 s（31.6 fn/s） | 79 s（31.0 fn/s） |
| 伪代码总量 | 2.4 MB | ~2.3 MB |

**证据等级说明**（同 sniffer 报告 §16.5 约定）：
- **A 级（直接代码证据）**：IOCTL 码、设备路径、JSON 字段名、端口常量、白名单 12 项、Zw 函数名、NET_LIMIT_INFO 偏移、CreateProcessA 命令行格式——均出自反编译正文；
- **B 级（强推断）**：位掩码→动作的完整语义表（§7.2，部分位依赖日志分支嵌套）、8045 服务端是 LISSClientSDK（套件关系）、bit1/bit5 的具体设备含义；
- **C 级（待运行时验证）**：`LISS_SDK_*` 死字符串区是否真的从不执行（静态无引用≠运行时不可达，但无间接调用迹象）。

---

## §17 残留未知

1. **`ProcFireWall`/`FbdAssets` 两个驱动的内核侧实现**不在样本内（`mtpcpt.sys`/`mtdrpt.sys` 是候选但未分析）。`0x222000` 注册的 8/16 字节输入里两个字段的确切含义（事件句柄对？进程黑名单指针？）只有看驱动才能定。
2. **`NET_LIMIT_INFO` 的精确容量上限**（IP 槽数、城市槽数）静态不可判——只知道总大小 0x3350 与两个计数字段偏移。
3. **FbdAssets bit1/bit5 的设备语义**（USB 存储？打印机？端口？）需要驱动分析或运行时观察。
4. **`LISS_SDK_*` 死字符串区**是否有运行时路径（例如间接调用、TLS 回调）——静态看没有，但 C 级证据。
5. **`asInvoker` 与实际提权的矛盾**：由谁提权启动？需要运行时观察父进程。
6. **`IpProto` 配置的取值来源**（`g.ini`？环境变量？注册表？）——字符串 `Environment` 与 `GetEnvironmentVariableA` 存在但读取路径未完全闭环；`g.ini` 在两个二进制中**均不存在**（字节级验证 0 次），先前猜测的「g.ini 配置文件」不成立（§0.3 未列，因非先前正式结论）。
7. **`CanUseDeviceControl`/`SupportUseDeviceControl` 死字符串区**对应的功能（能力查询）在 UDP 桥里是否有对等实现——`support-use-device-control` 端点存在（§6.1），但 `[CanUseDeviceControl]` 日志格式串无引用，说明日志埋点被移除而功能保留（推断）。
8. **x86 `0x41b960`/`0x421b30` 中 `& DAT_00454158` 等的字符串传参**——Ghidra 把字符串字面量地址当数据指针呈现，实际语义是传 `&"%s"` 格式串（字节级已验证 `0x454158` 处内容为 `"%s\0"`），不影响结论。

---

## 附录 A：复核方式（全部可独立复现）

| # | 结论 | 复现命令/方法 |
|---|---|---|
| 1 | 文件哈希/PE 头 | `sha256sum samples/os-easy/x*/DeviceControl_*.exe`；`objdump -f/-h/-p samples/os-easy/x86/DeviceControl_x86.exe` |
| 2 | 导入表（18/19 DLL、无 Toolhelp、NetLimitInterface 静态导入） | `objdump -p <exe> \| grep "DLL Name"`；`work/devctl/imports_*.txt` |
| 3 | PDB 路径相同 | `objdump -p <exe> \| grep -A12 "debug directory"` |
| 4 | 全量过程枚举 | `tools/rea/enum_procs2.py work/devctl outputs/devctl/procs_x86.json`（3151 条）|
| 5 | 100% 反编译 | `outputs/devctl/decompiled_x86.jsonl`（2858 行）/`decompiled_x64.jsonl`（2460 行），全 `status:"ok"` |
| 6 | IOCTL 协议 | 在 jsonl 中 grep `DeviceIoControl`，读 `0x429300`/`0x429460`/`0x4282a0`/`0x41e330`/`0x41c620`/`0x41fed0` 及 x64 对应 |
| 7 | 端口 8045/8454 | x64 伪代码 `0x1f6d`/`0x2106` 直接可见；x86 用字节搜索 `struct.pack('<H',0x1f6d)` 于 .text，命中 4/2 处 |
| 8 | 死字符串区零引用 | 全文件 `struct.pack('<I', va)` 搜索（.text/.rdata/.data）+ REA `xrefs` 工具双验证 |
| 9 | Zw 动态解析 | jsonl grep `ZwSuspendProcess`/`ZwResumeProcess` |
| 10 | 白名单 12 项 | jsonl 读 `0x140031620`（`FUN_14001eff0` 链 12 连） |
| 11 | 字符串全清单 | `outputs/devctl/strings_x86_raw.json` / `strings_x64_raw.json`（含地址与编码） |
| 12 | 关键函数定位 | `outputs/devctl/api_map_x86.json` / `api_map_x64.json`（API→函数映射） |

## 附录 B：产物位置

| 产物 | 路径 |
|---|---|
| 本报告 | `reports/devicecontrol/01_FULL_REVERSE.md` |
| 全函数逐条目录 | `reports/devicecontrol/35_FUNCTION_CATALOG.md`（5,318 函数） |
| x86 反编译（2858 函数） | `outputs/devctl/decompiled_x86.jsonl` |
| x64 反编译（2460 函数） | `outputs/devctl/decompiled_x64.jsonl` |
| 过程枚举 | `outputs/devctl/procs_x86.json` / `procs_x64.json` |
| 字符串清单（含地址） | `outputs/devctl/strings_x86_raw.json` / `strings_x64_raw.json` |
| API→函数映射 | `outputs/devctl/api_map_x86.json` / `api_map_x64.json` |
| 导入表 | `work/devctl/imports_DeviceControl_x86.txt` / `imports_DeviceControl_x64.txt` |
| 原始字符串（objdump 侧） | `/tmp/dc_DeviceControl_x86_ascii.txt` 等（会话临时） |

## 附录 C：本报告新增/修正的套件级事实

1. **嗅探器的第三条启动链（经 `LissHelper` 中继）**：DeviceControl → UDP 8045 `{"type":"start-lissNet","ip","mac","filepath"}` → `LissHelper` → `CreateProcessA("LISSNetInfoSniffer\LISSNetInfoSniffer.exe \"path\"")`。**注意：DeviceControl 本体内无此 CreateProcessA**（唯一调用点是对位自拉），2026-10-31 版此处描述已按 REA 复核更正（[`../others/03_LISSHELPER_REVERSE.md`](../others/03_LISSHELPER_REVERSE.md)、[`../others/07_PORT_8045_LOOPBACK.md`](../others/07_PORT_8045_LOOPBACK.md)）。
2. **DeviceControl 与 LISS 的交互面是 UDP 回环：策略入 8454、能力请求出 8045（发往 `LissHelper.exe`）**，不是 LoadLibrary 直连；`LISSClientSDK.dll` 由 `LissHelper` 侧加载。套件内「DeviceControl 直调 SDK 导出」的旧描述按此口径修正。
3. **进程防火墙驱动协议三码**（0x222000/04/08）与**外设驱动协议两码**（0x85990010/0c）首次完整记录。
4. **`FbdAssets` 在 LISS 缺席时被主动关闭**——「不装 LISS 外设管控也生效」的猜测**不成立**。
