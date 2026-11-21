# 学生端「拦截远程关机/重启」内存 patch 无效 —— 根因与修正方案

> 目标样本：`samples/os-easy/Student.exe`（md5 `326a77edb4b5d03eaeeb7dafa2d9e08e`，sha256 `b97a03a0…39450`，PE32 i386，ImageBase **0x400000**）
> 关联模块：`StudentLogic.dll`、`MmcImplBase.dll`、`systemoper.dll`、`AntiHelper.dll`
> 取证方式：PE 结构解析（自写解析器）+ GNU objdump 精确反汇编 + 全文件字节级交叉引用扫描 + REA 无引擎工具（`inspect_native_exports` / `inspect_pe_imports`）
> **证据来源划分（重要）**
> 本报告的结论分两类，互不依赖：
> - **REA 反编译 / REA 引擎**：**未使用**。调查期间共享 REA 会话被并发任务抢占：`binary_overview` 返回的镜像基址 0x10000000 与 .text 0x149400 实为 **MainLogic.dll** 的地址空间（Student.exe 独立解析为基址 0x400000、.text 0x172540），subject 字段却仍标 Student.exe；私有 CLI 冷导入又超过 330 s 启动上限。因此**没有任何一条结论建立在 Ghidra 伪代码或被污染会话的地址空间之上**。
> - **独立字节核验（本报告全部结论的来源）**：自写 PE32 解析器读取磁盘文件（ImageBase=0x400000、节表、导入表 + IAT 名字解析）+ GNU objdump 精确反汇编 + 全文件字节级 xref 扫描。所有地址一律以 **RVA** 表述，并给出 VA / 文件偏移 / 原始字节 / 相对位移解算结果，可按 §8.1 逐行复核。
> - 仅 **两个** 事实来自 REA 的**无引擎**工具（不占用共享会话）：`inspect-native-exports`（systemoper.dll / MmcImplBase.dll 导出表）与 `inspect-pe-imports`（AntiHelper.dll 导入表）；这两处另有独立复核说明。
> ⚠ 勘误（本次复核修正）：0x58BBC4 处的 `SYS_RunCommand` 是 **ASCII** 串，不是宽串；0x58BBA4 的 `systemoper.dll` 才是 UTF-16LE。见 §2.2 与 §8.1。

---

## 0. TL;DR（结论先行）

1. **0xA9660 的地址与函数身份是对的**：RVA 0xA9660 → VA 0x4A9660，函数体确实是「提权 + 关机」：
   `OpenProcessToken` → `LookupPrivilegeValueW("SeShutdownPrivilege")` → `AdjustTokenPrivileges`
   → `ExitWindowsEx(0x0D,0)`（电源关闭）或 `ExitWindowsEx(0x06,0)`（重启）。
   全文件 `ExitWindowsEx` 只有这 2 个调用点，且都在本函数内。
2. **但 patch 打偏了目标**：Student.exe 里还有**第二条完全独立的关机实现**，不经过 ExitWindowsEx：
   `FUN_004a9750` → `SYS_RunCommand(0, L"shutdown -s -t 1")`（动态解析 `systemoper.dll` 导出后间接调用）。
   该函数被 **2 处**调用：`FUN_004a6a30`（学生端**关机窗口** StuShutDownWnd 的处理器）与 `FUN_004a49c0`（动作码 == 2 的分支）。
   **把 0xA9660 入口改成 xor eax,eax; ret 完全不影响这条路径** → 教师端远程关机照样生效。
3. **sanity 检查是形同虚设的**：patch 自带的 `sanity=[64, ff15]` 命中的 `ff 15` 位于 0x4A969A，
   是 `call ds:0x574150`，解析 IAT 得 **KERNEL32!GetVersionExW**，**不是** ExitWindowsEx。
   真正的 ExitWindowsEx 调用在 +0xC8 / +0xD4（0x4A9728 / 0x4A9734），远超 64 字节窗口。
   锚点 `558bec` 在样本中出现 **6019** 次，sanity 又几乎必过，这个「校验」等于没有校验。
4. **不是 AntiHelper 防篡改**：AntiHelper.dll 未导入 `OpenProcess`/`WriteProcessMemory`/`VirtualProtect`/
   `ReadProcessMemory` 等任何跨进程改写内存的 API，只有 FLTLIB 微过滤驱动通信 + SCM 服务控制 + 注册表写入；
   且 Student.exe 里不含 `AntiHelper.dll` 字符串。**它没有能力把被 patch 的代码改回去**。
5. **执行者就是 Student.exe 本身**，不是别的进程：Student.exe 只动态使用 `systemoper!SYS_RunProcess` /
   `SYS_RunCommand` 与 3 个 `OE_*`，**不含** `SYS_Shutdown`、`OE_SystemOff` 字符串，
   因此 `systemoper!SYS_Shutdown`(0x10008f40) 与 `MmcImplBase!OE_SystemOff`(0x10006580) 这两套库级关机能力
   都**不是**学生端关机指令的执行点（它们是给别的组件用的）。
6. **修正方案**：在保留 0xA9660 的同时，**必须同时封掉 0xA9750**（=0xA9660+0xF0，两函数相邻），
   或单点封 `0x4A9784` 的 `call FUN_004a74d0`（真正执行 `shutdown -s -t 1` 的那条调用）。
   现有「文件 patch」用的锚点 `558bec81ec2c010000` 本身是**唯一**的（出现 1 次），但**覆盖缺口与内存 patch 完全相同**，所以文件 patch 同样不会生效。

---

## 1. 事实 A：0x4A9660 到底是什么（已坐实）

**地址换算**：ImageBase 0x400000，RVA 0xA9660 → VA **0x4A9660**（工具表里的「0x4A9660」描述正确；RVA 数值 693856 亦正确）。
函数范围 0x4A9660–0x4A9747（`ret` 在 0x4A9747），对齐填充至 0x4A9750。

入口字节（与 patch 锚点一致）：
```
004a9660  55 8b ec 81 ec 2c 01 00 00 a1 60 93 5e 00 33 c5 89 45 fc 68 14 01 00 00
```
即 `push ebp; mov ebp,esp; sub esp,0x12C` + 标准 /GS cookie。**锚点 `558bec81ec2c010000` 全文件出现 1 次（唯一）**。

关键指令与 IAT 解析（`IAT_RVA` 已用 `inspect-pe-imports` 解析）：

| VA | 指令 | IAT 解析 |
|---|---|---|
| 0x4A969A | `call dword ptr ds:0x574150` | KERNEL32!**GetVersionExW** ← patch 的 sanity 就是命中这一条 |
| 0x4A96BD | `call dword ptr ds:0x574160` | KERNEL32!GetCurrentProcess |
| 0x4A96C6 | `call dword ptr ds:0x574010` | ADVAPI32!OpenProcessToken（0x28 = TOKEN_ADJUST_PRIVILEGES|TOKEN_QUERY） |
| 0x4A96DF | `push 0x58CB38` | 宽字符串 `SeShutdownPrivilege` |
| 0x4A96E6 | `call dword ptr ds:0x574020` | ADVAPI32!LookupPrivilegeValueW |
| 0x4A9716 | `call dword ptr ds:0x574004` | ADVAPI32!AdjustTokenPrivileges |
| **0x4A9728** | `push 0; push 0xD; call ds:0x5746F4` | USER32!**ExitWindowsEx(0xD,0)** = EWX_SHUTDOWN|EWX_FORCE|EWX_POWEROFF → **电源关闭** |
| **0x4A9734** | `push 0; push 0x6; call ds:0x5746F4` | USER32!**ExitWindowsEx(0x6,0)** = EWX_REBOOT|EWX_FORCE → **重启** |

分支判据：`0x4A971C: movzx ecx, byte ptr [ebp+0x8]; test ecx,ecx; je 0x4A9730`
→ **形参≠0 走 0xD（关机）**，**形参==0 走 0x6（重启）**。

全文件 `ExitWindowsEx` 的 ```call [0x5746F4]```（`FF 15 F4 46 57 00`）只出现 2 次，即上表两点，无遗漏。

**返回值语义**：该函数是 `void`（`ret` 无操作数，调用方 `add esp,4` 自行清栈后直接 `mov esp,ebp; ret`）。
调用方**完全不看 EAX**（0x4A64E4 与 0x4A6548 之后均无条件执行清理即可）。
所以「改成 `xor eax,eax; ret` 因为返回值变化而失效」这一猜想**不成立**——返回值本身没人用。

**调用者（全文件仅 2 处，均为 `call rel32`）**：

| 调用点 | 所在函数 | 传入形参 | 语义 |
|---|---|---|---|
| 0x4A64DF | `FUN_004a64b0`（0x4A64B0–0x4A64EA） | `push 0` | **重启**（Thunk：先 `call 0x4A7410` 回执，再 `push 0; call 0x4A9660`） |
| 0x4A6543 | `FUN_004a64f0`（远程命令调度器） | `push 0` | 当命令字符串 `== L"ReStart"` 时**重启** |

`FUN_004a64f0` 的分支（`L"ReStart"` = 宽串 VA **0x587E1C**）：
```
4a6529  68 1c 7e 58 00      push 0x587E1C          ; L"ReStart"
4a652e  8d 45 08            lea  eax,[ebp+8]
4a6531  50                  push eax
4a6532  e8 99 19 fd ff      call 0x477ED0          ; 宽串比较
4a653a  0f b6 c8            movzx ecx,al
4a653d  85 c9               test ecx,ecx
4a653f  74 1e               je   0x4A655F
4a6541  6a 00               push 0
4a6543  e8 18 31 00 00      call 0x4A9660          ; ← 被 patch 的调用点（重启）
```
非 `ReStart` 时该函数走「远程命令」分支：按参数表取 `Path`/`Para`/`Tag`（字符串 0x587E80/0x587E90/…），
再 `call 0x4A74D0`（见 §2 的动态解析器）执行任意程序。日志串为 `[Student][StartRemoteCommand]:%s`（0x587E30）。

---

## 2. 事实 B：第二条独立关机通道 `shutdown -s -t 1`（patch 未覆盖 → 根因）

### 2.1 函数 `FUN_004a9750`（0x4A9750–0x4A9791，紧接在 0x4A9660 之后，偏移恰好 **+0xF0**）

```
004a9750  55 8b ec             push ebp; mov ebp,esp
004a9753  83 ec 0c             sub  esp,0x0C
004a9756  89 4d f8             mov  [ebp-8],ecx        ; this（thiscall）
004a9759  c7 45 fc 01 00 00 00 mov  dword [ebp-4],1
004a9775  e8 96 dc ff ff       call 0x4A7410           ; 回执/收尾（与 FUN_4a64b0/FUN_4a6a30 同一函数）
004a977d  6a 00                push 0                  ; arg0
004a977f  68 c8 7c 58 00       push 0x587CC8           ; arg1 = L"shutdown -s -t 1"
004a9784  e8 47 dd ff ff       call 0x4A74D0           ; ★ 真正执行关机的那条调用
004a9789  83 c4 08             add  esp,8
004a978c  32 c0                xor  al,al
004a978e  8b e5                mov  esp,ebp
004a9790  5d c3                pop ebp; ret
```

宽字符串 `L"shutdown -s -t 1"` 位于 **VA 0x587CC8**（.rdata，UTF-16LE）。
> 取证陷阱提醒：0x587CC0 处是 ASCII `"Teacher\0"`，其后紧跟宽串；用「宽串正则」扫描时极易从 ASCII 尾字符 `r`
> 起匹配成 `"rshutdown -s -t 1"`（见 §9 的坑）。真串首地址是 **0x587CC8**。

### 2.2 执行器 `FUN_004a74d0`：动态解析 `systemoper.dll` 导出后间接调用

```
4a74fd  68 c4 bb 58 00   push 0x58BBC4     ; ASCII 串 "SYS_RunCommand"（0x58BBC4，文件 0x18A5C4）
4a7519  68 a4 bb 58 00   push 0x58BBA4     ; 宽串(UTF-16LE) "systemoper.dll"（0x58BBA4，文件 0x18A5A4）
4a752a  e8 c1 4c f6 ff   call 0x40C1F0     ; 取模块/单例
4a7538  e8 a3 42 f6 ff   call 0x40B7E0     ; GetProcAddress 语义，返回函数指针
4a7546  83 7d f0 00      cmp  [ebp-0x10],0
4a754a  74 10            je   0x4A755C     ; 解析失败 → 返回 5
4a754c  8b 4d 0c         mov  ecx,[ebp+0xC]
4a754f  51               push ecx
4a7550  8b 55 08         mov  edx,[ebp+0x8]
4a7553  52               push edx
4a7554  ff 55 f0         call dword ptr [ebp-0x10]   ; ★ 间接调用 systemoper!SYS_RunCommand(arg0,arg1)
```
同一函数族里还解析 `SYS_RunProcess`（0x58BB94）。这解释了为什么 **systemoper.dll 没有任何静态导入者**：
它是运行时 `LoadLibrary` + `GetProcAddress` 拉起来的。
**符号名 `SYS_RunCommand` 的来源（回答复核疑问 #1）**：它取自 **Student.exe 自身的 ASCII 字面量 @VA 0x58BBC4 / 文件偏移 0x18A5C4**
（字节 `53 59 53 5f 52 75 6e 43 6f 6d 6d 61 6e 64 00` = `SYS_RunCommand\0`），
由 0x4A74FD 直接 `push` 后传给 `0x403DD0`（ANSI std::string 构造，同一函数亦用于 ASCII 日志键 `info`@0x587E74）。
**不是**从 systemoper.dll 导出表读来的推测名、也不是 UTF-16——这一点已用字节核对纠正。
同时，该名字与 **systemoper.dll 导出表独立吻合**：`SYS_RunCommand` = 导出序号 **7**，VA **0x10008F80**
（REA 无引擎工具 `inspect-native-exports` 输出；同一表内还有 `SYS_RunProcess` ord 8 @0x10008F60、
`SYS_Shutdown` ord 10 @0x10008F40）。因此「ASCII 名 + 宽串模块名 → GetProcAddress 语义」这条链有双向证据。

> 复核口令（可 5 秒验证）：`python3 -c "d=open('Student.exe','rb').read();o=0x18A5C4;print(d[o:o+16])"` → `b'SYS_RunCommand\x00\x00'`；
> 若按 UTF-16 解码该地址会得到乱码，这正是「UTF-16 扫描找不到它」的原因。

结论：`FUN_004a9750` 的实际动作是「以 `shutdown -s -t 1` 参数走 systemoper 的命令执行通道」，
最终由 `shutdown.exe` 关掉本机——**与 ExitWindowsEx 完全不重叠**，patch 0xA9660 对此毫无影响。

### 2.3 `FUN_004a9750` 的 2 个调用点（谁在触发关机）

| 调用点 | 所在函数 | 证据 |
|---|---|---|
| **0x4A6B94** | `FUN_004a6a30`（0x4A6A30 起，栈帧 0x678） | 函数内 `0x4A6BF7: push 0x587D28` = 宽串 **`StuShutDownWnd.xml`（学生端关机窗口）**；先 `call 0x4A7410`（形态上为回执，**推断**），再 `cmp [ebp-0x63C],0; jne 0x4A6BD7`（该分支若成立则先走弹窗/提示，**推断**），否则**直接** `call 0x4A9750` 执行关机 |
| **0x4A4A17** | `FUN_004a49c0`（动作码分发） | `cmp [ebp+0xC],2; jne …; call 0x4A9750` → **动作码 2 = 关机**；动作码 1 → `FUN_004a61d0`，3 → `FUN_004a5ff0`，0x4E → `0x49FA90`，0x65 → `0x4A60E0` |

`FUN_004a6a30` 的结构（回执 + 关机窗口 + 执行 `shutdown -s -t 1`）与「教师端远程关机、可带提示语」的产品语义完全吻合；
`0x4A7410` 在 `FUN_004a64b0`(0x4A64D5) / `FUN_004a64f0`(0x4A6584) / `FUN_004a9750`(0x4A9775) / `FUN_004a6a30`(0x4A6A8E) 中都被调用，形态上像「向教师端回执」（**推断**，未做协议侧验证）。

> **未验证**：教师端「远程关机」报文到学生端的具体命令码（9003 `cmd` 字段值）以及它如何选中 `FUN_004a6a30`。
> 静态上已确定「学生端能关机且不经 ExitWindowsEx 的只有这条 0x4A9750 链」，且其唯一 2 个入口分别对应
> 「关机窗口处理器」与「动作码 2」，但上层命令码需要抓包或动态下断才能 100% 对号。

---

## 3. 事实 C：其他模块的关机能力为何不是执行者

全目录（173 个文件）扫描「关机语义字符串 + ExitWindowsEx 导入 + IAT 调用点」，结果：

| 模块 | 关机能力 | 调用点 | 是否为学生端远程关机执行者 |
|---|---|---|---|
| **Student.exe** | `ExitWindowsEx` 导入 | 0x4A9728 / 0x4A9734（均在 FUN_004a9660） | 是（重启路径），**但不是关机路径** |
| Student.exe | `shutdown -s -t 1` 字符串 0x587CC8 | 0x4A9784 → systemoper!SYS_RunCommand | **是（关机路径，patch 未覆盖）** |
| StudentLogic.dll | **无** `ExitWindowsEx`/`InitiateShutdown` 导入；仅 boost 的 `socket.shutdown`（0x1023836C，邻居是 `local_endpoint`/`bind`/`close`/`open`，属网络层，**假线索**） | — | 否 |
| MmcImplBase.dll | `ExitWindowsEx` @0x1000656D；`OE_SystemOff`(0x10006580) 内有 `shutdown.exe -f -s -t 0`(0x1001F06C) / `shutdown.exe -f -r -t 0`(0x1001F084) 回退 | 0x1000656D | 否：Student.exe 只导入 `OE_PcNameStrCompare`/`OE_SafeLockSetBoolValue`/`OE_CreateLock`，且**无 `OE_SystemOff` 字符串**（无 GetProcAddress 通道） |
| systemoper.dll | 导出 `SYS_Shutdown`(0x10008F40)、`SYS_RunCommand`(0x10008F80)、`SYS_RunProcess`(0x10008F60)；日志 `Shutdown--power off/reboot/logoff/lock` | 0x100072DF 附近 | 否：Student.exe **无 `SYS_Shutdown` 字符串**，只用了 SYS_RunProcess/SYS_RunCommand |
| AntiHelper.dll | 无任何关机 API | — | 否（见 §4） |
| **AssistHelper.exe** | 含 **ASCII** `shutdown -r -t 0` 两处（VA 0x422632 / 0x4226A5，文件 0x21632 / 0x216A5）；无 ExitWindowsEx 导入 | — | **进程外候选，未验证**（见 §5.1-C） |
| DriverInstall.exe / uninst.exe / vc_redist.x86.exe | 安装器/运行时自带（`InitiateShutdownA`/`InitiateSystemShutdownExW`） | — | 否（与本功能无关） |

---

## 4. 事实 D：AntiHelper.dll 不具备「恢复被 patch 代码」的能力

`AntiHelper.dll`（sha256 `4472fb7d…`，44 KB，PE32）完整导入表：

- KERNEL32：`LoadLibraryW`、`GetProcAddress`、`DeviceIoControl`、`CreateFileA`、`QueryDosDeviceW`、`GetModuleFileNameW`、`TerminateProcess`、`Sleep`、`IsDebuggerPresent`、`UnhandledExceptionFilter`…
- ADVAPI32：`OpenSCManagerW`/`CreateServiceW`/`StartServiceW`/`ControlService`/`QueryServiceStatusEx`、`RegCreateKeyExW`/`RegSetValueExW`/`RegFlushKey`
- **FLTLIB.DLL**：`FilterConnectCommunicationPort`、`FilterSendMessage`

**没有** `OpenProcess` / `WriteProcessMemory` / `VirtualProtectEx` / `ReadProcessMemory` / `CreateToolhelp32Snapshot` / `EnumProcesses`。
它的实际定位是**微过滤驱动的用户态代理 + 服务安装器**（拉起/停止内核 minifilter、写注册表）。
并且 Student.exe 里**没有 `AntiHelper.dll` 字符串**（无静态导入、无 LoadLibrary 名）。
⇒ **「patch 被防篡改恢复」这一假设不成立**（至少不是 AntiHelper 干的）。

---

## 5. 根因判定

| # | 结论 | 证据强度 | 依据 |
|---|---|---|---|
| R1 | 0xA9660 = 提权 + `ExitWindowsEx(0xD/0x6)`，**只覆盖重启与「API 关机」** | **已证实** | §1 反汇编 + IAT 解析 + 全文件仅 2 处 ExitWindowsEx 引用 |
| R2 | 存在**第二条**关机实现：`FUN_004a9750` → `systemoper!SYS_RunCommand(0, L"shutdown -s -t 1")`，从「学生端关机窗口」`FUN_004a6a30` 与「动作码 2」`FUN_004a49c0` 触发 | **已证实**（代码/字符串/调用点齐全） | §2 |
| R3 | patch 只改 0xA9660 入口，对 R2 无任何影响 → **远程关机仍生效** | **已证实（推论严格）** | R2 与 ExitWindowsEx 无交集；`shutdown.exe` 由 systemoper 通道拉起 |
| R4 | sanity `[64, ff15]` 命中的是 `GetVersionExW`，**不是** ExitWindowsEx；锚点 `558bec` 出现 6019 次 | **已证实** | §1 表格；计数见 §6 |
| R5 | 不是返回值语义问题：`FUN_004a9660` 是 void，两个调用方都不看 EAX | **已证实** | §1 |
| R6 | 不是 AntiHelper 防篡改 | **已证实（能力层面）** | §4 |
| R7 | 教师端「远程重启」若确实仍生效，则说明该 patch 在**运行中的目标进程里没有真正生效**，或重启另有触发路径 | **未验证** | 静态上重启只能经 `FUN_004a9660`（`ReStart` 分支 / `FUN_004a64b0`），patch 入口本应拦住。需动态下断 `0x4A9660` 确认是否命中、或确认 patch 真的落在处理 9003 的那个 Student.exe 实例上（是否多实例/被服务重新拉起，未验证）。另见 §5.1 的进程外候选（AssistHelper.exe 含 `shutdown -r -t 0`） |

> R7 的处理建议：先在学生机上用调试器对 `Student.exe+0xA9660` 下断（或核对内存字节是否仍为 `31 C0 C3`）
> 再下发远程重启。若断点不命中而机器重启，则重启也走 R2 链或另一条未发现的路径。

---

## 5.1 第三条路径覆盖判定（同时 patch 0xA9660 与 0xA9750 之后）

**判定：Student.exe 进程内「已覆盖」；进程外与通用远程命令功能「未覆盖」。**

### A. 进程内 —— 已覆盖（有穷举依据）

补丁后 Student.exe 自身不再有任何可执行关机/重启的原语，依据是两条**穷举式**证据：

| 原语 | 全文件出现次数 | 位置 | patch 后状态 |
|---|---|---|---|
| `ExitWindowsEx` 的间接调用 `FF 15 F4 46 57 00` | **2**（全文件无其它） | 0xA9728 / 0xA9734，均在 FUN_004a9660 体内 | ✅ 被封（入口改写后不可达） |
| `shutdown -s -t 1` 宽串的执行调用 | **1**（该串全文件仅 1 处引用） | 0x4A9784 → 0x4A74D0 | ✅ 被封（入口改写后不可达） |
| Student.exe 能否触达 `systemoper!SYS_Shutdown` | **不能** | Student.exe 无 `SYS_Shutdown` 字符串（ASCII/UTF-16 都没有），只有 `SYS_RunProcess`/`SYS_RunCommand` | 无需封 |
| Student.exe 能否触达 `MmcImplBase!OE_SystemOff` | **不能** | 静态只导入 `OE_PcNameStrCompare`/`OE_SafeLockSetBoolValue`/`OE_CreateLock`；无 `OE_SystemOff` 字符串 | 无需封 |
| StudentLogic.dll 能否关机 | **不能** | 无 `ExitWindowsEx`/`InitiateShutdown` 导入；未导入 `OE_SystemOff`（其 MmcImplBase 导入共 11 个 OE_*，已逐条核对） | 无需封 |

⇒ 只要教师端关机/重启命令最终落在 Student.exe 的这两条链上，**双点 patch 即完全封死**。

### B. 未覆盖（1）：通用「远程命令」功能可自行执行任意程序

`FUN_004a64f0` 的非 `ReStart` 分支按参数表取 `Path`/`Para`/`Tag`（ASCII 键 0x587E80 / 0x587E90）
并交 `FUN_004a74d0` 执行 → `systemoper!SYS_RunProcess`/`SYS_RunCommand`。
若教师端（或被伪造的教师端）下发 `Path=C:\Windows\System32\shutdown.exe`，则两个补丁都不拦截。
**这是功能本身的设计，不是 patch 缺陷**；补丁表若要覆盖，只能对 `FUN_004a74d0` 做「命令行白名单」级的改动（会连带废掉远程命令功能，不建议）。

### C. 未覆盖（2）：其它进程的关机能力不受本补丁影响

| 候选 | 能力证据 | 与教师端关机命令的关系 |
|---|---|---|
| `AssistHelper.exe` | 含 **ASCII** `shutdown -r -t 0` 两处（VA 0x422632 / 0x4226A5，文件 0x21632 / 0x216A5） | **未验证**。若该进程参与远程重启，则补丁必然无效——这是与 R7 并列的第一嫌疑。建议优先抓包/进程核对 |
| `MMPC.exe`（SYSTEM 服务，UDP 9030 命令总线） | 服务权限运行，具任意命令执行能力（前序报告实测） | **未验证** 是否被 9003 关机命令驱动 |
| `systemoper.dll!SYS_Shutdown`(0x10008F40) / `MmcImplBase!OE_SystemOff`(0x10006580) | 两套库级关机实现（后者含 `shutdown.exe -f -s/-r -t 0` 回退） | 不在 Student.exe 可达范围内（见 A 表），但可被**其它**调用方使用；调用方未穷举 |

> 结论表述：**「Student.exe 内已覆盖」是已证实的；「整机再无第三条关机路径」不成立且未验证**。
> 若要断言"远程关机彻底失效"，必须补充一次动态验证：patch 后下发关机命令，确认 0xA9660/0xA9750 是否被命中、
> 以及 `shutdown.exe` 的父进程是谁（Student.exe / AssistHelper.exe / MMPC.exe）。

---

## 6. 锚点与 sanity 的量化问题（工具表设计缺陷）

| 模式 | 全文件（.text）出现次数 |
|---|---|
| `558bec`（现用 memory patch 锚点） | **6019** |
| `558bec81ec2c010000`（现用 file patch 锚点 = 0x4A9660 头） | **1**（唯一，安全） |
| `558bec83ec0c894df8`（0x4A9750 头 8 字节） | 35 |
| `558bec83ec0c894df8c745fc01`（0x4A9750 头 15 字节） | 2 |
| `558bec81ec2c010000a160935e0033c5` | 1 |

- 内存 patch 以 `558bec` 在「目标 RVA 处」定位并只做 `orig==558bec` 校验 + `64 字节内出现 ff15`，
  这等价于「该地址看起来像一个函数」；**任何**函数都会通过，无法证明身份。
- 建议把 sanity 换成**语义锚点**：入口后 0xD4 字节内必须出现 `FF 15 F4 46 57 00`（`ExitWindowsEx` 的 IAT 槽），
  或直接改用 `558bec81ec2c010000` 全 7 字节（已唯一）。

---

## 7. 修正后的补丁方案

### 方案 A（推荐：两条链一起封，最小改动）

| 目标 | rva | 锚点（建议） | 原字节 | 新字节 | 说明 |
|---|---|---|---|---|---|
| Student.exe `FUN_004a9660` | **0xA9660** | `558bec81ec2c010000`（唯一） | `558bec` | `31C0C3` | 封 `ExitWindowsEx`（重启 + API 关机） |
| Student.exe `FUN_004a9750` | **0xA9750** | `558bec83ec0c894df8c745fc01`（2 次，建议同时校验 `+0x30` 处 `68 C8 7C 58 00`） | `558bec` | `31C0C3` | 封 `shutdown -s -t 1` 通道（**关键新增**） |

> 更稳的定位方式：**`0xA9750 = 0xA9660 + 0xF0`**。先用唯一锚点确认 0x4A9660，再按固定偏移 +0xF0 计算第二个点，
> 无需再赌第二个锚点的唯一性（两函数之间只有 `CC` 填充：0x4A9748–0x4A974F）。

### 方案 B（单点根治「关机」，但会连带影响提示流程）

把 0x4A9784 的 5 字节调用 `E8 47 DD FF FF`（`call FUN_004a74d0`）改成 `90 90 90 90 90`。
效果：`FUN_004a9750` 变成「回执 + 空转」，`shutdown -s -t 1` 永不执行；对 `FUN_004a64f0` 的远程命令无影响（那是另一处调用）。
注意该函数落尾会 `xor al,al`，无栈不平衡问题。

### 方案 C（数据面：废掉命令行，需要可写 .rdata）

把 `0x587CC8` 的宽串 `L"shutdown -s -t 1"` 首字符改成 `\0`（或改成不存在的命令名），
使 systemoper 执行空命令。**内存 patch 需先 `VirtualProtect(.rdata, PAGE_READWRITE)`**，
否则写只读页会失败（现有工具若只处理可执行页，此方案不可用）。

### 关于「文件 patch」

现有 `EXTRA_TARGETS['noshutdown']` 的锚点 `558bec81ec2c010000` 唯一且正确，**但覆盖缺口与内存 patch 相同**：
只封 0x4A9660。请按方案 A 给它补上 0xA9750 这个点，否则文件 patch 同样「写了不生效」。

### 不建议

- 改 `FUN_004a74d0` 让它恒返回 5：会同时废掉「远程命令 / 教师端下发程序」功能（该解析器被 `FUN_004a64f0` 共用）。
- 只改返回值：无效（void 函数，见 R5）。

---

## 8. 复核清单（可直接照做）

```bash
# 1) 确认镜像基址与 RVA→VA
python3 - <<'PY'
import struct
d=open('/opt/dockers/ghidra/ghidra/samples/os-easy/Student.exe','rb').read()
pe=struct.unpack_from('<I',d,0x3c)[0]; oh=pe+24
print('ImageBase', hex(struct.unpack_from('<I',d,oh+28)[0]), '=> RVA 0xA9660 -> VA', hex(struct.unpack_from('<I',d,oh+28)[0]+0xA9660))
PY

# 2) 取两个函数入口原始字节
objdump -d -M intel --start-address=0x4a9660 --stop-address=0x4a9760 \
  /opt/dockers/ghidra/ghidra/samples/os-easy/Student.exe
objdump -d -M intel --start-address=0x4a9750 --stop-address=0x4a9795 \
  /opt/dockers/ghidra/ghidra/samples/os-easy/Student.exe

# 3) 确认 ExitWindowsEx 的 IAT 槽（0x5746F4）与两个调用点
objdump -d -M intel /opt/dockers/ghidra/ghidra/samples/os-easy/Student.exe | grep -n '0x5746f4'

# 4) 确认 shutdown -s -t 1 宽串与其引用
python3 -c "
import re
d=open('/opt/dockers/ghidra/ghidra/samples/os-easy/Student.exe','rb').read()
i=d.find('s\x00h\x00u\x00t\x00d\x00o\x00w\x00n\x00 \x00-\x00s\x00')
print('wide shutdown string at', hex(i))"
```

**§8.1 逐地址复核结果（独立 PE 解析口径：ImageBase 0x400000，RVA → VA → 文件偏移 → 字节 → 解算目标）**

| RVA | VA | 文件偏移 | 原始字节 | 解算 / 说明 |
|---|---|---|---|---|
| 0xA9660 | 0x4A9660 | 0xA8A60 | `55 8b ec 81 ec 2c 01 00 00 a1` | patch 目标 1 入口 |
| 0xA969A | 0x4A969A | 0xA8A9A | `ff 15 50 41 57 00` | → IAT 0x574150 = GetVersionExW（sanity 误命中） |
| 0xA96C6 | 0x4A96C6 | 0xA8AC6 | `ff 15 10 40 57 00` | → IAT 0x574010 = OpenProcessToken |
| 0xA96E6 | 0x4A96E6 | 0xA8AE6 | `ff 15 20 40 57 00` | → IAT 0x574020 = LookupPrivilegeValueW |
| 0xA9716 | 0x4A9716 | 0xA8B16 | `ff 15 04 40 57 00` | → IAT 0x574004 = AdjustTokenPrivileges |
| 0xA9728 | 0x4A9728 | 0xA8B28 | `ff 15 f4 46 57 00` | → IAT 0x5746F4 = **ExitWindowsEx(0xD)** |
| 0xA9734 | 0x4A9734 | 0xA8B34 | `ff 15 f4 46 57 00` | → IAT 0x5746F4 = **ExitWindowsEx(0x6)** |
| 0xA9747 | 0x4A9747 | 0xA8B47 | `c3` | ret（函数结束，其后 CC 填充至 0x4A9750） |
| 0xA9750 | 0x4A9750 | 0xA8B50 | `55 8b ec 83 ec 0c 89 4d f8 c7` | patch 目标 2 入口（= 0xA9660 + 0xF0） |
| 0xA977F | 0x4A977F | 0xA8B7F | `68 c8 7c 58 00` | push 宽串 0x587CC8 = `L"shutdown -s -t 1"` |
| 0xA9784 | 0x4A9784 | 0xA8B84 | `e8 47 dd ff ff` | E8 rel32 → **0x4A74D0**（解算已复核） |
| 0xA74D0 | 0x4A74D0 | 0xA68D0 | `55 8b ec 6a ff` | 动态解析执行器入口 |
| 0xA64DF | 0x4A64DF | 0xA58DF | `e8 7c 31 00 00` | → **0x4A9660**（FUN_004a64b0） |
| 0xA6543 | 0x4A6543 | 0xA5943 | `e8 18 31 00 00` | → **0x4A9660**（FUN_004a64f0，ReStart 分支） |
| 0xA6B94 | 0x4A6B94 | 0xA5F94 | `e8 b7 2b 00 00` | → **0x4A9750**（FUN_004a6a30 关机窗口） |
| 0xA4A17 | 0x4A4A17 | 0xA3E17 | `e8 34 4d 00 00` | → **0x4A9750**（FUN_004a49c0，动作码 2） |
| 0xA6A30 | 0x4A6A30 | 0xA5E30 | `55 8b ec 6a ff` | 关机窗口处理器入口 |
| 0xA49C0 | 0x4A49C0 | 0xA3DC0 | `55 8b ec 6a ff` | 动作码分发入口 |

字符串（**编码已逐一核对**，全部为「VA / 文件偏移 / 编码」）：

| 字符串 | VA | 文件偏移 | 编码 |
|---|---|---|---|
| `shutdown -s -t 1` | 0x587CC8 | **0x1866C8** | UTF-16LE |
| `ReStart` | 0x587E1C | **0x18681C** | UTF-16LE |
| `StuShutDownWnd.xml` | 0x587D28 | **0x186728** | UTF-16LE |
| `[Student][StartRemoteCommand]:%s` | 0x587E30 | 0x186830 | UTF-16LE |
| `SYS_RunProcess` | 0x58BB94 | 0x18A594 | **ASCII** |
| `systemoper.dll` | 0x58BBA4 | **0x18A5A4** | UTF-16LE |
| `SYS_RunCommand` | 0x58BBC4 | **0x18A5C4** | **ASCII** ← 勘误点 |
| `SeShutdownPrivilege` | 0x58CB38 | **0x18B538** | UTF-16LE |

> 与复核方给出的文件偏移全部一致：`shutdown -s -t 1`=0x1866C8、`ReStart`=0x18681C、`StuShutDownWnd.xml`=0x186728、
> `systemoper.dll`=0x18A5A4、`SeShutdownPrivilege`=0x18B538；`SYS_RunCommand` 之所以在 UTF-16 扫描中"消失"，
> 就是因为它是 ASCII（0x18A5C4）。

**关键地址速查**

| 项 | VA | 说明 |
|---|---|---|
| Student.exe ImageBase | 0x400000 | RVA + 0x400000 |
| patch 目标 1 | 0x4A9660（RVA 0xA9660） | `ExitWindowsEx` 提权关机/重启 |
| patch 目标 2 | 0x4A9750（RVA 0xA9750）= 目标1 + 0xF0 | `shutdown -s -t 1` |
| `ExitWindowsEx` 调用 | 0x4A9728(0xD) / 0x4A9734(0x6) | 全文件仅此 2 处 |
| `GetVersionExW`（sanity 误命中） | 0x4A969A → IAT 0x574150 | 不是关机 API |
| `SeShutdownPrivilege` | 宽串 0x58CB38 | LookupPrivilegeValueW 参数 |
| `L"ReStart"` | 宽串 0x587E1C | 远程命令里的重启关键字 |
| `L"shutdown -s -t 1"` | 宽串 0x587CC8 | 第二条通道的命令行 |
| `SYS_RunCommand`（**ASCII**）/ `systemoper.dll`（**UTF-16**） | 0x58BBC4（文件 0x18A5C4）/ 0x58BBA4（文件 0x18A5A4） | 动态解析器用的名字 |
| `StuShutDownWnd.xml` | 宽串 0x587D28 | 关机窗口配置（FUN_004a6a30） |

---

## 9. 取证过程中遇到的坑（供后续复用）

1. **REA 会话被并发抢占**：`binary_overview` 返回的 segments（base 0x10000000、.text 0x149400）实际是 **MainLogic.dll**，
   而 subject 却写着 Student.exe。判断依据：本地 PE 解析 Student.exe 得到 base **0x400000**、.text 0x172540。
   ⇒ 多 agent 共享一个 REA MCP 进程时，**地址空间事实必须用独立手段复核**。
2. **宽串扫描的错位匹配**：ASCII `"Teacher\0"` 紧邻 UTF-16 串时，正则 `([\x20-\x7e]\x00){n,}` 会从 ASCII 尾字符起匹配，
   得到 `"rshutdown -s -t 1"` 这种假串。定位字符串请以「偶数偏移 + 前一个 word 为 0x0000」为准。
3. **FF15 的 IAT 操作数是 VA，不是 RVA**：`call ds:[0x5746F4]` 里是 VA；用 RVA 去搜索会得到 0 个结果。
4. **动态解析（LoadLibrary+GetProcAddress）绕过导入表**：`systemoper.dll` 没有任何静态导入者，
   只能靠 `SYS_RunCommand`/`SYS_RunProcess` 字符串反查调用链。

---

## 10. 结论一句话

> 0xA9660 确实是关机函数，但它只是「`ExitWindowsEx` 那一半」；学生端另有一条
> `FUN_004a9750 → systemoper!SYS_RunCommand(0, "shutdown -s -t 1")` 的独立关机链，
> 由「学生端关机窗口」`FUN_004a6a30` 与「动作码 2」`FUN_004a49c0` 触发。
> 只改 0xA9660 入口，等于只封了重启/API 关机，远程关机照样走 `shutdown.exe` ——
> 必须同时封 **0xA9750（= 0xA9660 + 0xF0）**（或封 `0x4A9784` 的 `call FUN_004a74d0`）。
