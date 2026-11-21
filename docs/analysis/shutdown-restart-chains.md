# 教师端「远程关机 / 远程重启」完整链路（重做）

> 样本：`Student.exe`（md5 `326a77edb4b5d03eaeeb7dafa2d9e08e`，PE32 i386，ImageBase **0x400000**）、`StudentLogic.dll`、`MmcImplBase.dll`、`systemoper.dll`、`MMPC.exe`、`Teacher.exe`、`AssistHelper.exe`
> 方法：**独立 PE 解析**（自写解析器读磁盘文件）+ GNU objdump 精确反汇编 + 字节级 xref（`FF 15` / `FF 25` / `mov reg,[IAT]+call reg` 三种形式全扫）
> 地址口径：正文以 **VA** 为主（形如 0x4A9660，ImageBase 0x400000；**RVA = VA − 0x400000**；文件偏移 = RVA − 0xC00）。补丁表同时给出 VA / RVA / 文件偏移三列口径。所有地址均已独立复核；REA 共享会话的地址空间未被采用。
> 与 `docs/analysis/noshutdown.md` 的关系：该文回答「旧补丁为何无效」，本文重做两条链并给出可落地补丁；旧文保留不覆盖。
> 声明：`TeaSide.ini` 的 `Flag` 是 MMPC 角色开关，**未作为本文任何结论的证据**。

---

## 0. 结论速览

### 0.1 两条链一句话

| 动作 | 9003 命令码（观测） | 学生端处理函数 | 最终动作 | IFEO 劫持 shutdown.exe 能否拦 |
|---|---|---|---|---|
| **远程关机** | **0x28 (40)** | `FUN_004a6a30`（关机窗 `StuShutDownWnd.xml`） | `SYS_RunCommand(0, L"shutdown -s -t 1")` → **shutdown.exe** | **能拦** ✅ 与实测一致 |
| **远程重启** | **0x27 (39)** | `FUN_004a64b0` | `FUN_004a9660(0)` → **ExitWindowsEx(0x6,0)** = EWX_REBOOT\|EWX_FORCE | **拦不住** ✅ 与实测一致（不走 shutdown.exe） |
| 远程「重启 shell/桌面」 | **0x29 (41)** | `FUN_00493a80` 内联分支（0x494E89） | `taskkill /F /FI "USERNAME eq %s" /IM explorer*` + `start explorer.exe` | 拦不住（与 shutdown.exe 无关） |
| 远程命令（可间接重启） | 0x0D (13) | `FUN_004a64f0` | 命令名 == `L"ReStart"` → `FUN_004a9660(0)`；否则执行 `Path/Para` | 视 Path 而定 |

**⇒ 用户实测被完全解释**：关机走 `shutdown.exe`（IFEO 生效），重启走 `ExitWindowsEx`（IFEO 无效）。

### 0.2 为什么「0xA9660 入口 patch」没拦住重启

**观测**：`ExitWindowsEx` 在 Student.exe 中**只有 2 个引用**（0x4A9728 / 0x4A9734，均在 `FUN_004a9660` 内，均为 `FF 15`；三种调用形式全扫，**无** `call [reg]` 变体）。
**推理**：入口改成 `31 C0 C3` 后，进程内不可能再经 `FUN_004a9660` 到 ExitWindowsEx。若重启仍发生，只能是下列之一（按可能性排序，均附判定实验）：

| # | 假设 | 支持证据 | 判定实验 |
|---|---|---|---|
| **H1** | 执行命令的不是被 patch 的那个 Student.exe 实例（多实例/多桌面） | `MMPC.exe`（SYSTEM 服务）导入 `WTSQueryUserToken`+`CreateProcessAsUserW`+`WTSGetActiveConsoleSessionId`；含 `winsta0\default` 与 **`winsta0\winlogon`**(0x46AA80→引用 0x43B635)；进程名表含 **Student.exe**(0x46B54C/0x46B5B4→引用 0x437E2C/0x437E41) | patch 后枚举**全部** Student.exe PID（含 SessionId），对每个实例 readback `base+0xA9660` 是否 `31 C0 C3` |
| **H2** | patch 被「进程重启」丢弃 | MMPC 有 `kill-student`(0x46B9F0) 与进程拉起逻辑 | patch 后记 PID；触发前再读一次，PID 变化 ⇒ H2 |
| **H3** | 教师端「远程重启」实际下发 **0x29**（explorer 重启） | 0x29 分支存在（0x494E89） | 抓 9003 帧看 cmd 字段 |
| **H4** | 补丁写到错误模块基址 | rva 本身正确，但工具若取错基址会静默写偏 | 同时校验 ImageBase+0xA9660 与该进程模块基址，x32dbg 反汇编看首字节 |

> **已确认的旧补丁缺陷**：上一版双点补丁第二点写的是 **RVA 0xA9775**，那是 `call FUN_004a7410`（**回执**），不是关机调用；
> 真正的关机调用在 **RVA 0xA9784**（`E8 47 DD FF FF` → `FUN_004a74d0`）。⇒ 该补丁实际只封了「重启 API」，**关机链完全没被封**。

---

## 1. 命令分派表（学生端，观测）

分派函数 = **`FUN_00493a80`**（VA 0x493A80，`mov eax,0x24ac` 栈帧，8 KB+ 槽注册函数）。形参 `[ebp+8]` = 9003 命令码，逐条 `cmp DWORD PTR [ebp+0x8], <cmd>` 后把处理函数写入 boost::signals2 槽并 connect。

| 命令码 | cmp/jne 位置（VA） | 注册的处理函数（VA） | 语义（观测/推断） |
|---|---|---|---|
| 0x0A (10) | 0x493DE9 | `0x4A92F0` (0x493DF3) | 未分析 |
| 0x51 / 0x52 | 0x493E86 / 0x493FDA | — | 未分析 |
| **0x29 (41)** | **0x494E89** | **内联分支** | **重启 shell/explorer** |
| 0x18 (24) | 0x495663 | — | 未分析 |
| 0x0B (11) | 0x495952 | `0x491DE0` (0x49595C) | 未分析 |
| **0x0D (13)** | **0x4959EF** | **`0x4A64F0`** (0x4959F9) | 远程命令（Path/Para/Tag），含 `ReStart` 重启分支 |
| **0x27 (39)** | **0x495A8C** | **`0x4A64B0`** (0x495A92) | **机器重启** |
| **0x28 (40)** | **0x495AE6** | **`0x4A6A30`** (0x495AF0) | **机器关机**（带 text/second 提示） |
| 0x17 (23) | 0x495B83 | 内联 | 未分析 |
| 0x10 (16) | 0x495BA3 | `0x4A0E50` (0x495BAD) | 文本消息 |
| 0x1C (28) | 0x495C40 | — | 未分析 |
| 0x2D (45) | 0x493ABE | 内联 | session-config |

> 旧报告 `remotecommand/00_OVERVIEW.md` 断言「FUN_00493a80 中只有 0x0d/0x10/0x17/0x27/0x28，无 0x29」——**不成立**：0x29 分支在 0x494E89。

---

## 2. 关机链（逐步 RVA + 指令，观测）

```
[9003 收包] StudentLogic.dll 解帧 → 触发槽
VA 0x495AE6: 83 7D 08 28              cmp  dword [ebp+0x8], 0x28        ← 分派到关机
VA 0x495AEA: 0F 85 93 00 00 00        jne  ...
VA 0x495AF0: C7 85 54 DE FF FF 30 6A 4A 00   mov [ebp-0x21AC], 0x4A6A30  ← 注册关机槽

VA 0x4A6A30  FUN_004a6a30（关机窗处理器，帧 0x678）
VA 0x4A6A8E: E8 7D 09 00 00           call 0x4A7410      ← 先回执教师端
VA 0x4A6B85: 83 BD C4 F9 FF FF 00     cmp  dword [ebp-0x63C], 0
VA 0x4A6B8C: 75 49                    jne  0x4A6BD7      ← 带提示则先走提示/计时
VA 0x4A6B8E: 8B 8D C0 F9 FF FF        mov  ecx, [ebp-0x640]
VA 0x4A6B94: E8 B7 2B 00 00           call 0x4A9750      ← ★ 执行关机

VA 0x4A9750  FUN_004a9750（thiscall，= 0x4A9660 + 0xF0）
VA 0x4A9775: E8 96 DC FF FF           call 0x4A7410      ← 回执（旧补丁误打在这里）
VA 0x4A977D: 6A 00                    push 0
VA 0x4A977F: 68 C8 7C 58 00           push 0x587CC8      ← L"shutdown -s -t 1"（UTF-16，文件 0x1866C8）
VA 0x4A9784: E8 47 DD FF FF           call 0x4A74D0      ← ★ 真正执行（旧补丁没打这里）
VA 0x4A978C: 32 C0                    xor  al,al
VA 0x4A9790: 5D C3                    pop ebp; ret

VA 0x4A74D0  动态解析执行器
VA 0x4A74FD: 68 C4 BB 58 00           push 0x58BBC4      ← ASCII "SYS_RunCommand"（文件 0x18A5C4）
VA 0x4A7502: E8 C9 C8 F5 FF           call 0x403DD0      ← ANSI std::string 构造
VA 0x4A7519: 68 A4 BB 58 00           push 0x58BBA4      ← UTF-16 L"systemoper.dll"（文件 0x18A5A4）
VA 0x4A751E: E8 7D 0F F6 FF           call 0x4084A0      ← 宽串构造
VA 0x4A752A: E8 C1 4C F6 FF           call 0x40C1F0      ← 取模块
VA 0x4A7538: E8 A3 42 F6 FF           call 0x40B7E0      ← GetProcAddress 语义
VA 0x4A7554: FF 55 F0                 call [ebp-0x10]    ← ★ systemoper!SYS_RunCommand(0, L"shutdown -s -t 1")

systemoper.dll!SYS_RunCommand = 导出序号 7 @VA 0x10008F80
   └─ 内部落地为 shutdown.exe（旧报告称 cmd.exe /k；本文未反编译其内部，标「未验证」）
shutdown.exe  ← IFEO 劫持此映像名 ⇒ 关机被拦（✅ 与实测一致）
```

**IFEO 为何能拦关机**：关机最终是「启动 shutdown.exe 子进程」，IFEO 按映像名劫持，与父进程无关。
**为什么「0xA9775 改 NOP×5」无效**：0xA9775 是 `call 0x4A7410`（回执），NOP 掉只是少一次回执；0x4A9784 的关机调用照常执行。

---

## 3. 重启链（独立重查，观测）

### 3.1 主链：cmd 0x27 → ExitWindowsEx(EWX_REBOOT)

```
VA 0x495A8C: 83 7D 08 27              cmp  dword [ebp+0x8], 0x27
VA 0x495A90: 75 54                    jne  0x495AE6
VA 0x495A92: C7 85 5C DE FF FF B0 64 4A 00   mov [ebp-0x21A4], 0x4A64B0  ← 注册重启槽

VA 0x4A64B0  FUN_004a64b0（重启包装，帧 0x0C）
VA 0x4A64D5: E8 36 0F 00 00           call 0x4A7410      ← 回执
VA 0x4A64DD: 6A 00                    push 0             ← 形参 0 = 重启
VA 0x4A64DF: E8 7C 31 00 00           call 0x4A9660      ← ★

VA 0x4A9660  FUN_004a9660（0x4A9660–0x4A9747，锚点 55 8B EC 81 EC 2C 01 00 00 全文件唯一）
  GetVersionExW(0x574150) → GetCurrentProcess(0x574160) → OpenProcessToken(0x574010,0x28)
  → LookupPrivilegeValueW(0x574020, L"SeShutdownPrivilege" @0x58CB38) → AdjustTokenPrivileges(0x574004)
VA 0x4A971C: 0F B6 4D 08              movzx ecx, byte [ebp+0x8]
VA 0x4A9720: 85 C9                    test  ecx, ecx
VA 0x4A9722: 74 0C                    je    0x4A9730       ← 形参==0 → 重启分支
VA 0x4A9724: 6A 00 / 6A 0D           push 0; push 0xD      ← 电源关闭分支（无调用者）
VA 0x4A9728: FF 15 F4 46 57 00        call [0x5746F4] = ExitWindowsEx
VA 0x4A9730: 6A 00 / 6A 06           push 0; push 0x6      ← ★ EWX_REBOOT(2)|EWX_FORCE(4)
VA 0x4A9734: FF 15 F4 46 57 00        call [0x5746F4] = ExitWindowsEx(0x6, 0)
```

### 3.2 副链 1：cmd 0x0D + 命令名 ReStart（同样落到 FUN_004a9660）

```
VA 0x4A6529: 68 1C 7E 58 00           push 0x587E1C      ← L"ReStart"（文件 0x18681C）
VA 0x4A6532: E8 99 19 FD FF           call 0x477ED0      ← 宽串比较
VA 0x4A653F: 74 1E                    je   0x4A655F
VA 0x4A6541: 6A 00 / E8 18 31 00 00   push 0; call 0x4A9660   ← ★ 同一重启原语
```
⇒ 封掉 0x4A9660 入口可同时封住 3.1 与 3.2。

### 3.3 副链 2：cmd 0x29 = 重启 shell（不经 ExitWindowsEx）

```
VA 0x494E89: 83 7D 08 29              cmp  dword [ebp+0x8], 0x29
VA 0x494E8D: 0F 85 D0 07 00 00        jne  0x495663      ← 唯一（count=1）
分支内直接引用的字符串（观测）：
  0x58965C ASCII  "protectPaths"
  0x5896B0 ASCII  "taskkill /F /FI \"USERNAME eq "
  0x5896E8 UTF-16 "taskkill /F /FI \"USERNAME eq %s\" /IM explorer..."
  0x58974C UTF-16 "start explorer.exe"
  0x58977C ASCII  "check explorer"
  0x589794 UTF-16 "explorer.exe"
  0x589808 ASCII  "C:\\Windows\\explorer.exe"
```
⇒ 该命令重启的是 **explorer 桌面 shell**，与整机重启无关；patch 0x4A9660 对它零影响。

### 3.4 其它进程的关机/重启能力（穷举）

| 模块 | ExitWindowsEx 引用（三形式全扫） | 能否被本软件关机/重启命令触达 |
|---|---|---|
| Student.exe | **2 处**：0x4A9728、0x4A9734（FF15） | 是（0x27 / 0x0D-ReStart） |
| MmcImplBase.dll | 2 处：0x1000656D（FF15）、0x1000664A（`mov esi,[0x1001D21C]; call esi`），均在 `OE_SystemOff`(0x10006580) 一带 | **否**：全样本无模块导入 `OE_SystemOff`；Student.exe 无该字符串 |
| systemoper.dll | 1 处：0x100072DF（FF15），在 `SYS_Shutdown`(0x10008F40) 内 | **否**：无导入；Student.exe 只解析 `SYS_RunProcess`/`SYS_RunCommand`，**无 `SYS_Shutdown` 字符串** |
| MMPC.exe | **无**（未导入 ExitWindowsEx，无 shutdown 字符串） | 否（只能拉起/杀进程、跑任意命令） |
| AssistHelper.exe | **无**（有 ASCII `shutdown -r -t 0` @0x422632/0x4226A5） | 若它重启则经 shutdown.exe ⇒ IFEO 也能拦，与实测矛盾 ⇒ **不是重启执行者** |
| MultiClient.exe 等 | 无 | 否 |

**观测结论**：样本内能在「不经 shutdown.exe」情况下重启整机的，只有 Student.exe 的 `FUN_004a9660`，以及无人导入的 `OE_SystemOff` / `SYS_Shutdown` 两处库函数。

---

## 4. 进程归属

### 4.1 静态可判定（观测）

1. **命令执行者是 Student.exe**：分派表与两条链都在 Student.exe；`StudentLogic.dll` **无任何关机 API 导入**（穷举确认），只解帧/触发。
2. **关机的最终动作在子进程 shutdown.exe**（ProcMon 应可见 Process Start，父进程为 Student.exe）。
3. **重启的最终动作在 Student.exe 内部**（ExitWindowsEx），无子进程。
4. **MMPC.exe 是「拉起/杀死 Student.exe」的 SYSTEM 服务**：导入 `WTSQueryUserToken`/`CreateProcessAsUserW`/`WTSGetActiveConsoleSessionId`；字符串含 `winsta0\default`、**`winsta0\winlogon`**(0x46AA80)、`winlogon.exe`、进程名表 `Student.exe`(0x46B54C/0x46B5B4)、9030 命令 `kill-student`(0x46B9F0)。⇒ 「同一 exe 多实例/多桌面」机制成立（**推断**，未运行时验证）。

### 4.2 需运行时确认（方法）

| 问题 | 方法 |
|---|---|
| 重启动作在哪个实例？ | 枚举全部 Student.exe PID+SessionId；x32dbg 逐实例在 `Student.exe+0xA9660` 下断 |
| 是否有未 patch 的实例？ | patch 后逐实例 readback `base+0xA9660` 三字节；对比工具日志 PID 与真实 PID |
| 是否被服务重启（patch 丢失）？ | ProcMon 过滤 `Process Start: Student.exe`，或记录 patch 前后 PID |
| 教师端发 0x27 还是 0x29？ | Wireshark `tcp.port==9003`，读帧头第 2 个 u32 |
| 重启是否其实由 shutdown.exe 完成？ | ProcMon 过滤 Process Start，看重启瞬间有无 shutdown.exe |

---

## 5. 补丁方案

> 内存 patch 需 `VirtualProtectEx(PAGE_EXECUTE_READWRITE)` → 写 → `FlushInstructionCache`。
> **成对性**：关机点与重启点**互不依赖**，可单独用；要两个动作都失效则必须都打。

### 5.1 关机（cmd 0x28 → shutdown.exe）

| # | 方式 | 目标文件 | RVA | 原始字节 | 补丁字节 | 锚点唯一性 | 预期效果 | 风险 |
|---|---|---|---|---|---|---|---|---|
| **S1（推荐）** | 文件/内存同点 | Student.exe | **0xA9784**（文件 0xA8B84） | `E8 47 DD FF FF` | `90 90 90 90 90` | **唯一 count=1** | 跳过 `SYS_RunCommand(0,"shutdown -s -t 1")`；回执照发 | 低（提示窗流程保留） |
| S2 | 文件/内存 | Student.exe | 0xA9750（文件 0xA8B50） | `55 8B EC` | `31 C0 C3` | 头 15 字节 **count=2**（与 0x4A64B0 孪生）→ 建议用「0xA9660+0xF0」偏移法或追加校验 `68 C8 7C 58 00`@0xA977F（唯一） | 整函数废（含回执） | 不回执 → 教师端可能重试 |

### 5.2 重启（cmd 0x27 / 0x0D-ReStart → ExitWindowsEx(6)）

| # | 方式 | 目标文件 | RVA | 原始字节 | 补丁字节 | 锚点唯一性 | 预期效果 | 风险 |
|---|---|---|---|---|---|---|---|---|
| **R1（推荐）** | 文件/内存同点 | Student.exe | **0xA9660**（文件 0xA8A60） | `55 8B EC 81 EC 2C 01 00 00` | 前 3 字节 → `31 C0 C3` | **唯一 count=1** | 同时封 0x27 与 0x0D+`ReStart` | 极低（0xD 分支本无调用者） |
| R2 | 内存（可选加固） | Student.exe | 0xA64DF（`call 0x4A9660`） | `E8 7C 31 00 00` | `90 90 90 90 90` | 需另验 | 只封 0x27，不封 0x0D | 不建议单用 |

**覆盖范围（关键）**：R1 只对「写入那一刻、被成功打开的进程实例」有效。若 H1/H2 成立，必须写入命令真正落地的实例，或做守护（实例启动后再写）。建议工具按 PID 打印覆盖列表，并在触发前 readback；打不开的实例（SYSTEM/其它 Session）应显式报错。

### 5.3 可选：若实测「重启」其实是 0x29（explorer 重启）

| # | 方式 | 目标文件 | RVA | 原始字节 | 补丁字节 | 锚点唯一性 | 预期效果 |
|---|---|---|---|---|---|---|---|
| X1 | 文件/内存 | Student.exe | VA 0x494E8D（**RVA 0x94E8D**，文件 0x9428D） | `0F 85 D0 07 00 00` | `E9 D0 07 00 00 90` | **唯一 count=1** | 恒跳过 0x29 分支（explorer 不再被杀） |

> X1 不影响整机重启，R1 不影响 explorer 重启；两者不可互相替代。

### 5.4 组合

| 目标 | 需要的补丁 |
|---|---|
| 只拦远程关机 | S1 |
| 只拦远程（整机）重启 | R1 |
| 两个都拦 | **S1 + R1**（互不依赖，需对每个实例生效） |
| 连「重启桌面」也拦 | S1 + R1 + X1 |

---

## 6. 验证方法（按序执行可一次性区分 H1–H4）

```text
① 基线：不打补丁触发一次「远程重启」，ProcMon 过滤 Process Start。
   出现 shutdown.exe → 你的「远程重启」实际是 0x28/命令行路径 → 回到 §2；否则继续 ②
② 记录全部 Student.exe 的 PID / SessionId / SessionName。
③ 打 R1，对 ②中每个 PID 读 base+0xA9660 三字节。
   有实例读不到或仍是 55 8B EC → H1（打漏实例）
④ 再触发远程重启：
   全部为 31 C0 C3 且 PID 未变却仍重启 → 不是 0x4A9660 → 抓包看 cmd（0x27? 0x29?）
   PID 变了 → H2（patch 被丢弃）
⑤ 抓包：Wireshark tcp.port==9003，帧头 [u32 frameLen][u32 cmd]：
   0x27 → 机器重启链；0x28 → 关机链；0x29 → explorer 重启链；0x0D → 远程命令（看 Path 是否 shutdown.exe）
⑥ 断点：x32dbg 在 Student.exe+0xA9660 / +0xA9750 / +0x494E89 下断，分别点关机/重启，看命中。
```

```bash
# 分派表：命令码 → 处理函数
objdump -d -M intel --start-address=0x493a80 --stop-address=0x496400 Student.exe | grep -E "cmp +DWORD PTR ..ebp.0x8"
# 关机链 / 重启链 / 0x29 分支
objdump -d -M intel --start-address=0x4a9750 --stop-address=0x4a97a0 Student.exe
objdump -d -M intel --start-address=0x4a64b0 --stop-address=0x4a64f0 Student.exe
objdump -d -M intel --start-address=0x4a9660 --stop-address=0x4a9760 Student.exe
objdump -d -M intel --start-address=0x494e89 --stop-address=0x495100 Student.exe
```

---

## 7. 残留未知

| # | 未知项 | 现状 | 消除方法 |
|---|---|---|---|
| U1 | 教师端「远程重启」发 0x27 还是 0x29 | **未验证**。教师端 switch（0x437240，按 DuiLib 控件 ID 分派到 `0x435410(handle,cmd)`）同时含 `push 0x27`(0x4375A1/0x4375B7)、`push 0x28`(0x43755F)、`push 0x29`(0x4374AF)，控件 ID↔菜单名需 skin XML 或抓包 | 抓 9003 帧 |
| U2 | 0x27 是「注销」还是「重启」 | 代码上 0x27 → `ExitWindowsEx(0x6,0)` = **REBOOT\|FORCE**；旧报告标「远程注销」与代码不符（EWX_LOGOFF=0） | 抓包 + 真机观察 |
| U3 | MMPC 是否真在 `winsta0\winlogon` 桌面拉起 Student.exe | 有导入与字符串，**调用路径未验证** | Process Explorer 看 Desktop；MMPC 下断 |
| U4 | `SYS_RunCommand` 内部如何拼命令行 | 未反编译（旧报告称 cmd.exe /k） | 反编译 0x10008F80 |
| U5 | 0x29 分支是否只有 explorer 动作 | 部分观测（分支内字符串全指向 taskkill/start explorer） | 完整反编译 0x494E89–0x495663 |
| U6 | 9010 端口语义 | 常量 0x2332 见于 StudentLogic.dll(0x1021E965)、Teacher.exe(2 处)、MainLogic.dll，未分析 | 抓包/反编译 |
| U7 | 样本外组件是否也重启 | 未穷举 | 现场 ProcMon（§6①） |

---

## 8. 一页速查

| 项目 | 值 |
|---|---|
| 分派函数 | `FUN_00493a80` @ VA 0x493A80 |
| 关机命令 | cmd **0x28** → 槽 `0x4A6A30` → `0x4A9750` → `0x4A74D0` → `systemoper!SYS_RunCommand` → shutdown.exe |
| 关机补丁点 | **RVA 0xA9784**：`E8 47 DD FF FF` → `90 90 90 90 90`（唯一） |
| 重启命令 | cmd **0x27** → 槽 `0x4A64B0` → `0x4A9660(0)` → `ExitWindowsEx(0x6,0)` |
| 重启补丁点 | **RVA 0xA9660**：`55 8B EC` → `31 C0 C3`（7 字节锚点唯一） |
| 重启副链 | cmd 0x0D 且命令名 == `L"ReStart"`(0x587E1C) → 同一 `0x4A9660` |
| explorer 重启 | cmd **0x29** @ VA 0x494E89（RVA 0x94E89）；可选补丁点 VA 0x494E8D / **RVA 0x94E8D**（唯一） |
| 旧补丁错点 | 0xA9775 是 `call 0x4A7410`（回执）；真调用在 **0xA9784** |
| IFEO | 只能拦 `shutdown.exe`（=关机链），对 `ExitWindowsEx`（=重启链）无效 |

