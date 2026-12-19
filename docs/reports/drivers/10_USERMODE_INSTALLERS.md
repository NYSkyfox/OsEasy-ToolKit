# 10 · Os-Easy 学生端「驱动安装器家族」启动 / 停止链（用户态）

> 分析对象：`/opt/dockers/ghidra/samples/os-easy/` 下的生产版安装器家族（`InstallEx.exe`、`ManagerWhtProcPath.exe` 实为 x86，文中已标注）。
> 方法：纯静态分析，**未在本机执行任何 Windows PE**。反汇编/反编译使用 REA（Ghidra 12.1.4，ephemeral import）；NSIS 安装包用自写解压器 + exehead 结构还原。
> 符号约定：函数地址为 Ghidra 镜像地址（各节给出 ImageBase）；字符串地址为加载后虚拟地址；推断结论标注 `(推断)`。

---

## 0. 摘要表

| 程序 | 服务名 | StartType | 是否 StartService | 停止用什么 | 卸载用什么 | 需重启 |
|---|---|---|---|---|---|---|
| `DriverInstall.exe` | —（NSIS，仅编排） | — | 否（转交子程序） | 转交子程序 | 转交子程序 | 否（脚本内无 Reboot 指令） |
| `KbDriver.exe` | `KbFilter` | 3 = demand | **否** | 无（无 ControlService） | `DeleteService` + 删 .sys + 摘 `UpperFilters` | 是 (推断) 类过滤驱动 |
| `LoadDriver.exe` | `ProcFireWall` | 1 = system | **否** | `ControlService(h, 1)` = SERVICE_CONTROL_STOP | 同上 + `DeleteService` + 删 .sys | 是 (推断) |
| `InstallFbdATS.exe` | `FbdATS` | 1 = system | **否** | `ControlService(h, 1)` | 同上 + `DeleteService` + 删 .sys | 是 (推断) |
| `InstallEx.exe` | `FbdATS` | **0 = boot** | **否** | **无**（无 ControlService） | 仅 `DeleteService`（不删文件） | 是 (推断) 引导启动 |
| `easyusbinstall.exe` | `easyusbflt` | 3 = demand | **否** | 无（无 ControlService） | `SHDeleteKeyW` 服务键 + 删 .sys + 摘 USB 类 `UpperFilters` | 是 (推断) |
| `OeNetLimitSetup.exe` | `Oenetlimit`（历史名 `Oenetlimittmp`） | 2 = auto（`/Install`）/ 1 = system（`/InstallAndStart`） | **是**（仅 `StartServiceA`，仅 `FUN_10000422c` 路径） | `ControlService(h, 1)` | `ControlService(1)` → `DeleteService` → 删 .sys → `SHDeleteKeyA`（同时清 `Oenetlimit` 与 `Oenetlimittmp`） | 视 `StartServiceA` 重试结果，第 5 次失败才提示重启 |
| `ManagerWhtProcPath.exe` | —（不碰 SCM） | — | 否 | — | — | 否 |

**一句话结论**：整条链里只有 `OeNetLimitSetup.exe` 真正调用过 `StartServiceA`（且只在其 `/InstallAndStart` 分支）；其余 6 个程序只做「落文件 + 建/删服务 + 改类 `UpperFilters`」。驱动的实际加载完全依赖各自 `StartType`（boot/system/demand）与 PnP 类栈，**没有用户态显式启动**——所以「装完要重启（或重插设备）」是设计使然，不是遗漏。

---

## 1. `DriverInstall.exe` — NSIS 2.46 编排器

### 1.1 功能定位

静默 NSIS 2.46 安装包（PE32 stub，`Embedded Stub Size = 595456`）。本身不含任何 SCM 调用，只负责：按命令行选「装/卸」、按 `/dN` 选要处理的驱动、把载荷落到目标目录、用 `nsExec::Exec` **同步阻塞**调用子安装器。

### 1.2 脚本是怎么取回来的（可复现）

1. `7z l DriverInstall.exe` → `Type = Nsis`、`Method = Deflate`、`Solid = -`、`Headers Size = 30938`、`Embedded Stub Size = 595456`。
2. 头块是**独立 deflate 流**：从文件偏移 `595488`（= stub + 32 字节 `firstheader`）起 `zlib.decompressobj(-15)`，得 30938 字节。
3. 头块 = `int flags` + `block_header blocks[6]`（每项 `{int offset; int num}`）。实测 `flags = 0x80`（`CH_FLAGS_NO_ROOT_DIR`）、pages `0x12C/2`、sections `0x1AC/1`、**entries `0x21C4/689`**、**strings `0x6D20`**、langtables `0x77DC/1`。
   校验：`0x21C4 + 689*28 = 0x6D20` 精确等于字符串块起点 → entry 结构 28 字节（`int which; int offsets[6]`）。
4. 逐条解释 689 条 entry：`which` = 操作码；跳转参数语义为「目标索引 + 1」（exehead 里 `pos = param - 1`）；字符串参数为「字符串块内偏移」（base `0x6D20`，NUL 结尾，内联变量 token 为 `0xFD` + 2 字节）。
5. 交叉验证：`File` 指令（opcode 20）第 3 参数与 `7z` 的 `Offset` 完全吻合（`0`=System.dll、`6178`=KbFilter.sys、`23424`=KbDriver.exe、`72941`=nsExec.dll…），证明解码正确。

### 1.3 命令行解析（entry 656–674，`.onInit` 段）

| # | 指令 | 说明 |
|---|---|---|
| 657 | `CALL 52` 取 `$CMDLINE` | 进入内联 GetOptions |
| 659–661 | `GetOptions $CMDLINE "/OPT=" → $9` | 存 `/OPT=` 值 |
| 663–665 | `GetOptions $CMDLINE "/DIR=" → $10` | 存 `/DIR=` 值（安装目录变量） |
| 668 | `StrCmp $9 "install"`，不等则跳 671 | 分支点 1 |
| 669 | `CALL 50`（→ entry 49） | **安装**流程 |
| 671 | `StrCmp $9 "uninst"`，不等则跳 673 | 分支点 2 |
| 672 | `CALL 552`（→ entry 551） | **卸载**流程 |
| 673 | `QUIT` | 其它 `/OPT` 静默退出 |

字符串：`/OPT=` @`0x7591`（串块偏移 2161）、`/DIR=` @`0x7597`（2167）、`install` 偏移 647、`uninst` @`0x75A1`（2177）。
`install` 的偏移 647 落在 `0x6FA7`，那是 `"$INSTDIR\KbDriver.exe" /install` 的**尾部**——NSIS 字符串池允许后缀复用，不是解析错误。

### 1.4 `/dN` 机制：值 → 子程序 → 参数 → 顺序

* 循环（安装侧 entry 88 区、卸载侧 entry 551–583）：计数器从 1 起，`IntCmp 计数器, 32` 决定结束（**上限 /d32**），每轮 `StrCpy` 拼 `"/d<N>="`（entry 90 / 558）后从 `$CMDLINE` 取值，值为空则跳过。
* 取值后进入**分派链**：安装侧 entry 197–202、卸载侧 entry 575–580，均为 `StrCmp <值> <特性名> <eq 目标>`。

**安装分派表**

| `/dN` 值 | 比较指令 → 目标 | 实际调用 | 该函数首个动作 |
|---|---|---|---|
| `KbFilter` | entry 197 → 184 | `CALL 207` → entry 206 | `SetOutPath <安装目录>`，落 `KbFilter.sys`/`KbDriver.exe`，`nsExec::Exec '@"<dir>\KbDriver.exe" /install'` |
| `wpcap` | entry 202 → 194 | `CALL 243` → entry 242 | 落 `npf.sys`/`wpcapSetup.exe`/`msvcr120.dll`，`nsExec::Exec '"<dir>\wpcapSetup.exe" -InstallAndStart'` |
| `ProcFireWall` | entry 200 → 190 | `CALL 281` → entry 280 | 落 `ProcFireWall.sys`/`LoadDriver.exe`，`nsExec::Exec '"<dir>\LoadDriver.exe" /install'` |
| `easyusbflt` | entry 199 → 188 | `CALL 317` → entry 316 | 落 `easyusbflt.sys`/`easyusbinstall.exe`，`nsExec::Exec '… /install'`，再 `WriteRegStr HKLM\System\…\services\easyusbflt Start = 0x00000001` |
| `FbdATS` | entry 198 → 186 | `CALL 354` → entry 353 | 先 `SetOutPath "$SYSDIR\drivers"` 落一份 `FbdATS.sys`；再回落安装目录落 `FbdATS.sys`+`InstallEx.exe`+`InstallFbdATS.exe`，`nsExec::Exec '"<dir>\InstallFbdATS.exe" /install'`，再 `WriteRegStr … \services\FbdATS Start = 0x00000001` |
| `OeNetLimit` | entry 201 → 192 | `CALL 421` → entry 420 | 落 `netsf.inf`/`netsf_m.inf`/`OeNetLimit.sys`/`tdifilter.sys`/`OeNetLimitSetup.exe`/`ManagerWhtProcPath.exe`/`OeNetLimit.inf`/`oenetlimitx64.cat`|`oenetlimitx86.cat`；然后 `ManagerWhtProcPath.exe /Install /TIMEOUT=5000`、7 条 `ManagerWhtProcPath.exe /Register <路径> /TIMEOUT=5000`、最后 `OeNetLimitSetup.exe /Install` |
| 其它 | entry 203/204 `GOTO 88` | — | 忽略该 `/dN`，继续下一轮 |

**卸载分派表**

| `/dN` 值 | 比较指令 → 目标 | 实际调用 | 执行的命令 |
|---|---|---|---|
| `KbFilter` | entry 575 → 562 | `CALL 585` → entry 584 | `nsExec::Exec '"<dir>\KbDriver.exe" /Uninstall'` + `ExecCmd.dll::wait` |
| `wpcap` | entry 580 → 573 | `CALL 597` → entry 596 | `…wpcapSetup.exe -Uninstall` + `ExecCmd::wait` |
| `ProcFireWall` | entry 578 → 569 | `CALL 609` → entry 608 | `…LoadDriver.exe /Uninstall` + `ExecCmd::wait` |
| `easyusbflt` | entry 577 → 567 | `CALL 621` → entry 620 | `…easyusbinstall.exe /uninstall` + `ExecCmd::wait` |
| `FbdATS` | entry 576 → 565 | `CALL 633` → entry 632 | `…InstallFbdATS.exe /uninstall` + `ExecCmd::wait` |
| `OeNetLimit` | entry 579 → 571 | `CALL 645` → entry 644 | `…OeNetLimitSetup.exe /Remove` + `ExecCmd::wait` |

**顺序结论**：执行顺序 = **`/dN` 的 N 升序**（循环变量驱动），与命令行书写顺序无关，也无硬编码顺序。因此题面那条
`/S /DIR=<dir> /OPT=install /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit`
实际执行序为：`FbdATS(→InstallFbdATS.exe /install)` → `easyusbflt(→easyusbinstall.exe /install)` → `ProcFireWall(→LoadDriver.exe /install)` → `OeNetLimit(→ManagerWhtProcPath … → OeNetLimitSetup.exe /Install)`。卸载 `/d1=KbFilter` 只动 `KbFilter`。

### 1.5 32/64 位与文件系统重定向

stub 是 PE32，故每个特性函数先 `System::Call 'kernel32::IsWow64Process(is,*i.s)'`（entry 215/251/289/325/362/390/432/470 等），再 `Wow64EnableWow64FsRedirection(i0)` 关重定向落文件、`(i1)` 打开重定向，最后才 `Exec` 子安装器——这就是每个驱动都备了 x86/x64 两份载荷的原因。

### 1.6 返回值与重启

* 子进程全部 `nsExec::Exec`（阻塞）拉起，但脚本**未对返回码做任何判断**（`Plugin Exec` 之后直接 `RET`/下一句），因此子安装器失败**不会**中断安装、也不回滚。
* 689 条 entry 只出现 24 种操作码（`1` RET、`2` GOTO、`4` QUIT、`5` CALL、`11` CreateDir、`13`/`14` SetFlag/IfFlag、`19`、`20` File、`21` Delete、`22` MsgBox、`24` StrLen、`25` StrCpy、`26` StrCmp、`28` IntCmp、`29` IntOp、`31` Push/Pop、`33`、`35`/`36`/`38`、`44` 插件调用、`51`/`52` 读写注册表），其中**没有** `EW_REBOOT`（opcode 47），也没有 `shutdown`/`ExitWindows` 字符串 → **`DriverInstall.exe` 不重启、不关机**。

---

## 2. `KbDriver.exe` — `KbFilter` 键盘类过滤驱动安装器

功能定位：把 `KbFilter.sys` 落到 `%WINDIR%\system32\drivers\`，注册内核服务 `KbFilter`，并把 `KbFilter` 追加进**键盘类** `UpperFilters`。ImageBase `0x100000000`。

| 项 | 值 |
|---|---|
| argv | `argv[1]` 与 `/install`、`/uninstall` 做 `_stricmp`；其余打印 `no action` 并返回 0（`FUN_10000196c`） |
| 服务名 / DisplayName | `KbFilter` / `KbFilter` |
| dwServiceType | 1 = SERVICE_KERNEL_DRIVER |
| dwStartType | **3 = SERVICE_DEMAND_START** |
| dwErrorControl | 1 = SERVICE_ERROR_NORMAL |
| ImagePath | `system32\drivers\KbFilter.sys`（相对路径，`StringCchPrintfA`） |
| LoadOrderGroup | `Extended Base` |
| 文件复制 | `<exe目录>\KbFilter.sys` → `%WINDIR%\system32\drivers\KbFilter.sys` |

### 2.1 `/install` 的 SCM 序列（`FUN_100001c10`）

| 步 | API | 参数 | 判据 / 分支 |
|---|---|---|---|
| 0 | `OutputDebugStringA` | `enter easyusb_install` | 仅日志 |
| 1 | `OpenSCManagerA(NULL,NULL,0xF003F)` | SC_MANAGER_ALL_ACCESS | 失败仍继续（跳步 4） |
| 2 | `OpenServiceA(scm, KbFilter, 0xF01FF)` | SERVICE_ALL_ACCESS | **服务已存在 → 打印 ` EasyUsb_IsIntall failed ` 并直接返回**（幂等短路） |
| 3 | `CloseServiceHandle` ×2 | | |
| 4 | `FUN_100001ef0()` | 见 2.2 | 装前先清残留 |
| 5 | `FUN_100001a7c()` 复制 .sys | `CreateFileA(src,0x100080,…,OPEN_EXISTING(3),0x80)` 探存在 → `CopyFileA(src,dst,0)` | 失败 → ` CopyDriverFile failed ` |
| 6 | `FUN_100002104(KbFilter, system32\drivers\KbFilter.sys, 1)` | `CreateServiceA(…,0xF01FF,1,3,1,path,Extended Base,…)` | `GetLastError()==0x431`（ERROR_SERVICE_EXISTS）视为成功；其它错误 → ` ManageDriver failed `，再 action 2 回滚 + `error.remove driver` |
| 7 | `SHGetValueA(HKLM, SYSTEM\CurrentControlSet\Control\Class\{4D36E96B-E325-11CE-BFC1-08002BE10318}, UpperFilters)` → 追加 `KbFilter` → `SHSetValueA(REG_MULTI_SZ=7)` | 原值为空则新建单元素 multi-sz | 失败仅打日志 |

### 2.2 `/uninstall`（`FUN_100001ef0`）

| 步 | API | 说明 |
|---|---|---|
| 1 | `SHDeleteKeyA(HKLM, SYSTEM\CurrentControlSet\Services\KbFilter)` | **直接删服务键，不经 SCM**（无 `ControlService`/`DeleteService`） |
| 2 | `GetWindowsDirectoryA` + `\system32\drivers\%s.sys` → `DeleteFileA` | 删驱动文件 |
| 3 | `SHGetValueA`/`SHSetValueA` 键盘类 `UpperFilters` | 摘掉 `KbFilter`；摘空则 `SHDeleteValueA` |

### 2.3 USB 管控联动（题面的 `enter easyusb_install` / `EasyUsb_IsIntall failed`）

两条字符串都在 `FUN_100001c10`（安装函数）内，语义是**安装前置检查**，不是去调用 `easyusbinstall.exe`：
* `enter easyusb_install` 是进入安装函数的第一句日志（步 0）。
* ` EasyUsb_IsIntall failed ` 是**「服务已存在」分支的日志文案**（步 2 短路时打印）——即当 `KbFilter` 服务已注册，本程序认为 USB 管控侧已占用，跳过重复注册，并用这条文案作为拒绝理由。
* 全局字符串已核对：代码里**没有**对 `easyusbflt` 服务、`easyusbinstall.exe`、`WhiteProcessPath.txt` 的任何引用，故它与 USB 管控之间只是共用同一套 OECounter 计数与同一套模板代码（见第 9 节），不存在进程/服务级调用。

---

## 3. `LoadDriver.exe` — `ProcFireWall` 专用加载器

PDB `procfirewall\loaddriver\objfre_win7_amd64`。ImageBase `0x100000000`，`main = FUN_100002008`。

| 项 | 值 |
|---|---|
| argv | `/Install` / `/Uninstall`（`_stricmp`）；argc<2 → `Parameter is null`；其它 → `Invalid comamdline parameter!` |
| 服务名 | `ProcFireWall` |
| dwServiceType / StartType / ErrorControl | 1 / **1 = SERVICE_SYSTEM_START** / 0 |
| ImagePath | `C:\Windows\System32\drivers\ProcFireWall.sys`（绝对路径） |
| LoadOrderGroup | 无（NULL） |
| 文件复制 | `<exe目录>\ProcFireWall.sys`（自身路径里把 `LoadDriver.exe` 清零后接 `.sys`）→ `C:\Windows\System32\drivers\ProcFireWall.sys` |

| 分支 | 序列 |
|---|---|
| `/Install` | `FUN_100001d14()`（OECounter CanInstall，必须 == 1）→ `FUN_10000180c`：`CopyFileA` → `OpenSCManagerA(0xF003F)` → `CreateServiceA(name,name,0xF01FF,1,1,0,ImagePath,NULL,…)`；`0x3E5`→`service is pending`，`0x431`→`service has existed` 后 `OpenServiceA`，其它→`Createservice()faild %d` → `CloseServiceHandle` |
| `/Uninstall` | `FUN_100001e8c()`（CanUninstall 必须 == 0）→ `FUN_100001b60`：`OpenSCManagerA` → `OpenServiceA(ProcFireWall,0xF01FF)` → **`ControlService(h, 1, &status)`**（1 = SERVICE_CONTROL_STOP）→ `DeleteService(h)` → `DeleteFileA(C:\windows\system32\drivers\ProcFireWall.sys)` |
| 退出码 | 成功 0；安装失败 `0xFFFFFFFF`；卸载失败同样 -1；参数错误 0 |

`ControlService` 仅用于卸载前停机（`dwControl = 1`）；程序**没有** `StartService` 导入。

---

## 4. `InstallFbdATS.exe` — `FbdATS` 安装器（install / install2 两遍）

ImageBase `0x100000000`；`main = FUN_100002030`；安装体 `FUN_10000180c(name, doCreate)`；卸载体 `FUN_100001b88`。

| 项 | 值 |
|---|---|
| argv | `/Install` / `/Uninstall`；argc<2 → `Parameter is null` |
| 服务名 | `FbdATS` |
| dwServiceType / StartType / ErrorControl | 1 / **1（system）** / 0 |
| ImagePath | `C:\Windows\System32\drivers\FbdATS.sys` |
| LoadOrderGroup | 无 |
| 文件复制 | `<exe目录>\FbdATS.sys` → `C:\Windows\System32\drivers\FbdATS.sys` |

### 4.1 为什么 install 出现两遍 / 第二遍做什么

`main` 的实际分支：

```
if (CanInstall() == 1) { r = install(FbdATS, 1); print(r ? FbdATS install Ok!      : FbdATS Install error!);  }
else                   { r = install(FbdATS, 0); print(r ? FbdATS install2 Ok!     : FbdATS Install2 error!); }
```

`install(name, doCreate)` 的实体里只有**一个** `if (param_2 != 0)` 把 `CreateServiceA` 整段包住：
* 复制 .sys 的动作**两遍都做**（无条件，在 if 之前）；
* `doCreate = 1`（第一遍：`OECounter\FbdATS\Counter` 首次由 0 变 1）→ 复制 **+** `CreateServiceA(…,1,1,0,…)`；
* `doCreate = 0`（第二遍：计数器已 ≥1，服务早已注册）→ **只覆盖驱动文件，完全不碰 SCM**。

所以 install2 = 幂等刷新：重复执行安装包时不再尝试建服务（避免 `ERROR_SERVICE_EXISTS` / `ERROR_SERVICE_MARKED_FOR_DELETE`），只把新 `FbdATS.sys` 覆盖到位。`FbdATS install2 Ok!` 就是该分支的标记。

### 4.2 卸载（`FUN_100001b88`）

`ControlService(h, 1, &status)`（失败打 `ControlService() failed` 但不中断）→ `DeleteService(h)` → `DeleteFileA(C:\windows\system32\drivers\FbdATS.sys)`。与 `LoadDriver.exe` 卸载体逐句同构。

---

## 5. `InstallEx.exe` — 极简 `FbdATS` 注册器（x86）

不落文件、不复制、不启动，只用 `GetSystemDirectoryA()` 拼出的路径把 `FbdATS` 登记成**引导启动**。ImageBase `0x400000`；`main = FUN_00401170`（`argc` 必须 == 2 且 `argv[1]` ∈ {`/install`,`/uninstall`}，否则打印 `usage: %s [/install | /uninstall]`）。

| 分支 | 序列 |
|---|---|
| `/install` | `GetSystemDirectoryA(buf,0x104)` + `\drivers\FbdATS.sys` → `FUN_00401000(path)`：`OpenSCManagerA(0xF003F)` → `CreateServiceA(FbdATS,FbdATS,0xF01FF, 1, **0**, 1, ImagePath, NULL, …)` → 成功返回 0，失败返回 `GetLastError()`；`main` 打印 `install / Return Code = %d` |
| `/uninstall` | `FUN_00401070()`：`OpenSCManagerA` → `OpenServiceA(FbdATS,0xF01FF)` → `DeleteService` → 关闭；失败把 `Error Code = %d` `sprintf` 进局部缓冲（**该缓冲没有再输出**，死代码） |

### 5.1 与 `InstallFbdATS.exe` 的分工与差异

| 维度 | `InstallFbdATS.exe` | `InstallEx.exe` |
|---|---|---|
| 位数 / ImageBase | PE32+ (x64) / `0x100000000` | PE32 (x86) / `0x400000` |
| 是否复制 .sys | **是**（自身目录 → `C:\Windows\System32\drivers`） | **否**（假定已被放好） |
| ImagePath 来源 | 固定 `C:\Windows\System32\drivers\FbdATS.sys` | `GetSystemDirectoryA()` + `\drivers\FbdATS.sys`（x64 OS 上 32 位进程得 `SysWOW64`）(推断，受 WOW64 重定向影响) |
| StartType | 1（system） | **0（boot）** |
| ErrorControl | 0 | 1 |
| 卸载 | `ControlService(1)` + `DeleteService` + 删文件 | **仅 `DeleteService`**（不停机、不删文件） |
| 幂等/计数 | 有 `OECounter` 两遍逻辑 | 无，纯 `CreateServiceA` + 返回码 |
| **能否 StartService** | **不能** | **不能** |

两者都**没有** `StartService`；`InstallEx` 连 `ControlService` 都没有。故题面「谁能 StartService」的答案是：**这一族里只有 `OeNetLimitSetup.exe` 有 `StartServiceA` 导入**，`FbdATS` 的加载依靠 `StartType` 在启动时由 SCM 完成。

---

## 6. `easyusbinstall.exe` — `easyusbflt` 安装器（x64，GUI 子系统）

ImageBase `0x140000000`；`main = FUN_140001300`；`CanInstall 0x140001000`、`CanUninstall 0x140001180`、`install 0x1400017e0`、`uninstall 0x140001b10`、`copy 0x140001640`、`删服务 0x140001e60`。

| 项 | 值 |
|---|---|
| argv | 宽字符 `L"/install"` / `L"/uninstall"`；`argv[1] == NULL` 直接返回 0 |
| 服务名 / DisplayName | `easyusbflt` / `easyusbflt` |
| dwServiceType / StartType / ErrorControl | 1 / **3（demand）** / **1** |
| ImagePath | `system32\drivers\easyusbflt.sys`（相对路径） |
| LoadOrderGroup | **`Extended Base`** |
| 文件复制 | `<exe目录>\easyusbflt.sys` → `%WINDIR%\system32\drivers\easyusbflt.sys`（`FUN_140001640`，失败返回 `0xB3`） |

| 分支 | 序列与判据 |
|---|---|
| `/install` | `CanInstall()==1` 才继续 → `OpenSCManagerW(0xF003F)` → `OpenServiceW(easyusbflt,0xF01FF)`：**已存在则直接返回 0**（幂等）→ 否则先 `FUN_140001b10()` 清残留 → 复制文件（失败 `0xB3`=179）→ `CreateServiceW(…,0xF01FF,1,3,1,ImagePath,Extended Base,…)`，`0x431` 容忍 → 追加 `UpperFilters`（**USB 设备类 GUID `{36FC9E60-C465-11CF-8056-444553540000}`**，`SHSetValueW` REG_MULTI_SZ）→ 返回 0；注册失败则 `FUN_140001e60(easyusbflt,NULL,2)`（`OpenServiceW`+`DeleteService`）并返回 `0xC2`=194 |
| `/uninstall` | `CanUninstall()==0` 才继续 → `SHDeleteKeyW(HKLM, SYSTEM\CurrentControlSet\Services\easyusbflt)` → `GetWindowsDirectoryW` + `\system32\drivers\easyusbflt.sys` → `DeleteFileW` → 从 USB 类 `UpperFilters` 摘掉 `easyusbflt`（摘空则 `SHDeleteValueW`）；错误码 `0x10B`=267（取 Windows 目录失败）、`0x118`=280（路径格式化失败） |
| 报错输出 | `main` 里 `if (rc != 0)` → 组 `setup usb error = %d` 后 `OutputDebugStringW`（GUI 子系统，无控制台） |

**无 `StartService` / `ControlService`**：靠 USB 类 `UpperFilters` 在设备枚举时由 PnP 栈加载。

---

## 7. `OeNetLimitSetup.exe` — 唯一具备 StartService 的安装器（重点）

ImageBase `0x100000000`；`main = FUN_1000050dc`；日志 `FUN_100006218`（`printf` + `OutputDebugStringA`）；错误码格式化 `FUN_100004978`（`FormatMessageA`）。

| 项 | 值 |
|---|---|
| argv | 依次 `_stricmp`：`/Install`、`/Remove`、`/RemoveNdis5`、`/InstallAndStart`；`argc<2` → `Parameter is invalid` |
| 服务名 | `Oenetlimit`；另有历史兼容键名 `Oenetlimittmp`（见 7.5） |
| 注册表键 | `SYSTEM\CurrentControlSet\services\Oenetlimit` @`0x1000035B8`、`SYSTEM\CurrentControlSet\services\Oenetlimittmp` @`0x100003600` |
| ImagePath | `C:\Windows\System32\drivers\<NAME>.sys` |
| LoadOrderGroup | `NetDDEGroup`（仅 `/Install` 路径）/ NULL（`/InstallAndStart`） |

`GetVersion()` 低字节 `5` = XP（走 `tdifilter` + `netsf.inf`/`netsf_m.inf` 的 NDIS5 路径），`6`/`10` = Vista/10（走 `OeNetLimit` WFP 驱动）。

### 7.1 `/Install` — 只注册，不启动（`FUN_100003ed0`）

| 步 | API | 参数 / 判据 |
|---|---|---|
| 1 | `GetModuleFileNameA` → `StrStrIA(oenetlimitsetup.exe)` 清零 → 拼 `<自身路径>\<NAME>.sys` | 源文件 |
| 2 | `CopyFileA(src, C:\Windows\System32\drivers\<NAME>.sys, 0)` | `GetLastError()==2` → `copyfile error...with file is not found`；`==5` → `copyfile error.. with access is denied`；其它 → `FUN_100004978(err)` |
| 3 | `OpenSCManagerA(NULL,NULL,0xF003F)` | 失败 → `OpenSCManger() faild %d` |
| 4 | `CreateServiceA(name,name,0xF01FF, **1**, **2**, **0**, ImagePath, **NetDDEGroup**, …)` | type=1 kernel driver、StartType=**2 auto**、ErrorControl=0 |
| 5 | 错误分支 | `0x3E5`(995) → `service is pending`；`0x431`(1073) → `service has existed` 后 `OpenServiceA(name,0xF01FF)`；其它 → `Createservice()faild %d` |
| 6 | `CloseServiceHandle` | 结束（**无 StartService**） |

### 7.2 `/InstallAndStart` — 注册 + 启动 + 最多 5 次重试（`FUN_10000422c`）

| 步 | API | 参数 / 判据 |
|---|---|---|
| 1 | 复制 .sys（同 7.1） | |
| 2 | `OpenSCManagerA(NULL,NULL,0xF003F)` | |
| 3 | `CreateServiceA(name,name,0xF01FF, 1, **1**, 0, ImagePath, **NULL**, …)` | StartType=**1 system**，无 LoadOrderGroup |
| 4 | `0x431` → `OpenServiceA` 后**继续启动**（与 `/Install` 不同：已存在也要 start） | |
| 5 | **`StartServiceA(hService, 0, NULL)`** | 唯一的启动点 |
| 6 | 失败分流 | `0x41F`(1055) → `The database is locked.`；`2`(ERROR_FILE_NOT_FOUND) → `startService() ERROR_FILE_NOT_FOUND` + `DeleteService` + 关闭 + `DAT_10001554C++`；**计数 < 5** → 递归 `FUN_100003ed0(name,1)`（降级成 auto-start 重新注册再试）；**计数 == 5** → `please reboot your windows !`；`3` → `PATH NOT FOUND`；`5` → `The handle does not have the SERVICE_START access right.`；`6` → `The handle is invalid.`；`0x3E5` → `StartService()faild ERROR_IO_PENDING` |
| 7 | 其余错误码由 `FUN_100004978` 用 `FormatMessageA` 落成可读文本 | 这就是题面所说「完整 StartService 全错误码文案」的实现方式 |

即：**启动失败 → 删服务 → 以 auto-start 重新注册 → 再试，最多 5 轮；第 5 轮仍失败才提示用户重启。**

### 7.3 `/Remove` — 停 + 删 + 删文件（`FUN_1000047d0`）

| 步 | API | 说明 |
|---|---|---|
| 0 | `FUN_100004f00()` | `OECounter` 计数减 1；仅当减到 0（最后一个使用者）才真正卸载 |
| 1 | `wsprintfA(C:\windows\system32\drivers\%s.sys, name)` | 待删文件 |
| 2 | `OpenSCManagerA(NULL,NULL,0xF003F)` | 失败 → `OpenSCManager() faild %d` |
| 3 | `OpenServiceA(name,0xF01FF)` | 失败 → `OpenService() faild %d` |
| 4 | **`ControlService(hService, 1, &status)`** | `1 = SERVICE_CONTROL_STOP`；失败仅记 `ControlService() failed`，**不中断**（继续删） |
| 5 | `DeleteService(hService)` | 失败 → `DeleteService() faild %d` |
| 6 | `CloseServiceHandle` ×2 | |
| 7 | `DeleteFileA(<drivers>\<NAME>.sys)` | `file delete success` / `file delete error` |
| 8 | 回 `main`：`FUN_100005078()` → `SHDeleteKeyA(HKLM, …\services\Oenetlimit)` **和** `SHDeleteKeyA(HKLM, …\services\Oenetlimittmp)` | 双键清理，见 7.5 |
| 9 | XP 分支额外 `FUN_100003c28()`（NDIS 卸载）+ `DeleteFileA(c:\WINDOWS\inf\netsf_m.inf)` / `…netsf_m.pnf` | |
| 10 | `/RemoveNdis5` 分支 | 只做 NDIS5 相关清理 |

### 7.4 XP 路径（`GetVersion()&0xFF == 5`）

* 安装：`FUN_1000049cc()`（把 `<自身路径>` 登记进 `%WINDIR%\WhiteProcessPath.txt`，见第 8 节）→ `FUN_100003ed0(tdifilter, …)` 注册 `tdifilter` → 复制 `netsf_m.inf` → `FUN_100003b50(<netsf.inf 全路径>)`（NDIS5 协议安装，内含 `NETCFG_S_REBOOT` @`0x100003A00` / `NETCFG_E_NEED_REBOOT` @`0x100003A18`）。
* 卸载：`FUN_1000047d0(tdifilter)` → `FUN_100003c28()` → 删 `netsf_m.inf`。

### 7.5 `Oenetlimittmp`：改名重装路径的真实情况

可核验事实：
1. `SYSTEM\CurrentControlSet\services\Oenetlimittmp` 在整个 exe 里**只有 1 个引用**：`0x10000507C`，位于 `FUN_100005078`——即 7.3 第 8 步的**删除**助手（两条 `SHDeleteKeyA`，一条删 `Oenetlimit`、一条删 `Oenetlimittmp`）。
2. 该 exe **没有** `ChangeServiceConfigA`/`ChangeServiceConfig2A` 导入，也**没有**任何以 `Oenetlimittmp` 作 `lpServiceName` 的 `CreateServiceA`；两处 `CreateServiceA` 的服务名都是传入的 `param_1`（`OeNetLimit` 或 `tdifilter`）。
3. `OpenServiceA` 的调用点同样只用 `param_1`。

结论：**本版（2023-08-24 构建）里 `Oenetlimittmp` 只是历史遗留的清理对象**，没有「建 tmp 服务再换名」的活代码。当前真正承担改名重装职责的降级实现是 7.2 的 *删服务 → 降级 auto-start 重注册 → 重试 5 次*，外加 7.3 的双键清理兜住旧版残键。旧版本里 tmp 命名应当用于规避「服务被标记删除 / 文件被占用」，但**当前样本证据只支持「存在 tmp 键的清理，没有 tmp 键的创建」**——此条按残余未知记录（见第 10 节）。

### 7.6 退出码与重启

* `main` 为 void，全部信息经 `FUN_100006218` 的 `printf`/`OutputDebugStringA` 输出；NSIS 侧也不检查返回码。
* 重启：`StartServiceA` 连续 5 次失败后打印 `please reboot your windows !` @`0x100002EE8`——**仅提示**；导入表无 `ExitWindowsEx`/`InitiateSystemShutdown`，不会自动重启。

---

## 8. `ManagerWhtProcPath.exe` — `WhiteProcessPath.txt` 写手（x86，仅 KERNEL32）

ImageBase `0x400000`；`main = FUN_004010e0`；去重查找 `FUN_00401000`；`strstr` 助手 `FUN_004014e0`。

| 项 | 值 |
|---|---|
| 目标路径 | **`%WINDIR%\WhiteProcessPath.txt`**（`GetWindowsDirectoryA` + `\WhiteProcessPath.txt`，@`0x40D44C`）；启动即 `printf(FilePath is %s)` 回显 |
| argv | `/Install` / `/Register`；argc<2 → `Parameter Count is error`；其它 → `Parameter is error` |

| 分支 | 行为 |
|---|---|
| `/Install` | `CreateFileA(path, GENERIC_READ|GENERIC_WRITE(0xC0000000), FILE_SHARE_READ|WRITE(3), NULL, **OPEN_ALWAYS(4)**, FILE_ATTRIBUTE_NORMAL(0x80), NULL)` → 成功即 `CloseHandle` 返回（**只保证文件存在，不写内容**）；失败 → `[Install] InstallPath is error,error is %d` + `_system(pause)` |
| `/Register <路径>` | 用 `GetCommandLineA` 找 `/Register`，跳过空格后把**整段剩余命令行**当路径（因此路径可含空格且不加引号，但也意味着后面不能再跟别的开关）；`CreateFileA(…, OPEN_EXISTING(3), …)`；`GetFileSize`：为 0 直接追加，否则 `ReadFile` 全文 → `FUN_00401000(内容, 新路径)` 做**整行包含匹配**（命中置 `DAT_00410964`，打印 `Path is exsit` 后不写）→ 未命中则 `SetFilePointer(h, size, NULL, FILE_BEGIN)` 移到末尾再 `WriteFile` |
| 写入格式 | `<路径>` + **`0x0D` `0x0A`**（代码显式写 0x0D、0x0A 两个字节）→ 每行一个路径的 ANSI 文本，追加式、去重、无 BOM |
| 失败文案 | `[Register] Path is NULL`、`[Register] Open File is failed`、`ReadFile is failed,Error is %d`、`[Register] Write File failed`、`RegisterPath is %s` |
| `cmd.exe` 的来源 | 只来自 `_system(pause)`（各出错分支），不是业务逻辑 |

### 8.1 谁写、谁读

* **写**：
  - `ManagerWhtProcPath.exe /Register <dir>`：由 `DriverInstall.exe` 的 `OeNetLimit` 分支连续调用 7 次，登记 `C:\Program Files\Os-Easy\multimedia network teaching System`、`C:\Program Files\OsEasy\BOSS`、`C:\PROGRA~1\OsEasy\BOSS`、`C:\PROGRA~2\OSEasy\BOSS`、`C:\Program Files\OsEasy\Platform\client`、`C:\Program Files (x86)\Os-Easy\multimedia network teaching System`、`C:\Program Files\vdi\win-client`。
  - `OeNetLimitSetup.exe` 的 XP 安装分支 `FUN_1000049cc` 里**内联了完全相同的追加逻辑**（同样的 `OPEN_EXISTING`、同样的 `\r\n`、同样的 `Path is exsit`），登记的是 `<OeNetLimitSetup.exe 所在路径>`。
* **读**：驱动侧。`OeNetLimit.sys` 存在 `OE InitWhiteProcessList ZwOpenFile failed:%x`、`ZwQueryInformationFile`、`ZwReadFile`、`OE WhitePath:%ws`、`OE InitWhiteProcessList invalid param`，说明内核在 `DriverEntry` 的 `InitWhiteProcessList` 里用 `ZwOpenFile`+`ZwReadFile` 读该白名单（路径由驱动内部构造，用户态只负责写出来）。
* 同族 `easyusbflt.sys` 另有自己的白名单机制（`ReadWhiteListParameters whitelist=%s`、`Add white Entry %ws`、`Get White list, outlen=%d`），与 `WhiteProcessPath.txt` **不是**同一条通路 (推断：走注册表或 `DeviceIoControl`，未逐条追)。

---

## 9. 跨程序共性：`OECounter` 引用计数

`KbDriver.exe`(`0x100001230`)、`LoadDriver.exe`(`0x100001490`)、`InstallFbdATS.exe`(`0x1000014B0`)、`easyusbinstall.exe`(`0x14000EF70`)、`OeNetLimitSetup.exe` 五个程序实现了同一套模板：

| 项 | 内容 |
|---|---|
| 键 | `HKLM\SYSTEM\CurrentControlSet\Services\OECounter\<驱动名>\Counter`（`REG_DWORD`=4） |
| 安装前 `CanInstall` | `SHGetValueW` 读（缺失按 0）→ `Counter++` 写回 → `Counter == 1` 才打印 `yes you can install!` 并返回 1（→ 走真正建服务分支） |
| 卸载前 `CanUnInstall` | 读值 → `Counter--`（下限 0）写回 → `Counter == 0` 才打印 `Ok! you can uninstall` 并返回 0（→ 走真正删除分支） |
| 目的 | 多个 Os-Easy 组件共用同一驱动时，避免第一个卸载者把驱动拆掉 |

---

## 10. 残余未知

1. **`Oenetlimittmp` 的创建方不在本样本集内**：本 exe 只删不建，全家族亦无 `ChangeServiceConfig`。需旧版本样本或驱动侧证据才能确认历史实现。当前结论限定为「本版只做清理」。
2. **`/dN` 上限**：由 entry 88/556 的 `IntCmp 计数器, 32` 判断为 `/d1`…`/d32`，但未逐值验证 `/d0`、`/d33` 的行为；内联 `GetOptions`（entry 88–180 区）对引号/等号边界的处理未逐指令复核。
3. **卸载分支多压的那个字符串参数**：卸载函数里 `nsExec::Exec` 之前有两个 `Push`，其后的 `ExecCmd.dll::wait` 也带一个参数；`ExecCmd.dll` 未反编译，故「谁等谁」只能确定到「`Exec` 之后调用了 `ExecCmd::wait`」。
4. **`easyusbflt.sys` 白名单来源**：`ReadWhiteListParameters whitelist=%s` 的输入是注册表还是 `DeviceIoControl`，本次只做字符串级确认。
5. **`WhiteProcessPath.txt` 的驱动侧完整路径构造**：`OeNetLimit.sys` 只有 `ZwOpenFile failed`/`OE WhitePath:%ws` 文案，未反编译内核函数确认是否同样以 `%WINDIR%` 拼（用户态两侧都写 `%WINDIR%\WhiteProcessPath.txt`，一致性高，仍属推断）。
6. **`InstallEx.exe` 在 WOW64 下的落地路径**：`GetSystemDirectoryA` 在 32 位进程返回 `SysWOW64`，而 `DriverInstall.exe` 用 `$SYSDIR\drivers` 落的文件在 `System32`；两者是否真错位、还是被重定向屏蔽，需动态验证（本次纯静态）。
7. **`FUN_100003B50`（NDIS5 安装）/`FUN_100003C28`（NDIS5 卸载）** 只确认入参与 `NETCFG_*_REBOOT` 文案，内部 `SetupCopyOEMInfW` 与 netcfg 类调用未逐句展开。
8. **错误码文案一致性**：`FUN_100004978`/`FUN_1000017B8` 确认使用 `FormatMessageA`（`InstallEx` 侧是 `sprintf` 且结果未输出），未逐条核对系统消息表。

---

## 11. 证据索引

### 11.1 `DriverInstall.exe`（NSIS）

| 证据 | 位置 |
|---|---|
| deflate 头块起点 / 解压长度 | 文件偏移 `595488` / `30938` 字节 |
| 头块 blocks | pages `0x12C/2`、sections `0x1AC/1`、entries `0x21C4/689`、strings `0x6D20`、langtables `0x77DC/1` |
| `/OPT=` / `/DIR=` | `0x7591` / `0x7597` |
| `install` / `uninst` | 串块偏移 647 / `0x75A1` |
| 安装分派链 | entry 197–202；case 入口 184/186/188/190/192/194 |
| 卸载分派链 | entry 575–580；case 入口 562/564/566/568/570/572 |
| 安装实现函数入口 | 206（KbFilter）、242（wpcap）、280（ProcFireWall）、316（easyusbflt）、353（FbdATS）、420（OeNetLimit） |
| 卸载实现函数入口 | 584、596、608、620、632、644 |
| 子程序命令行 | `0x6F97`(KbDriver /install)、`0x6FDC`(wpcap -InstallAndStart)、`0x7022`(LoadDriver /install)、`0x7062`(easyusbinstall /install)、`0x70F3`(InstallFbdATS /install)、`0x7496`(OeNetLimitSetup /Install) |
| 卸载命令行 | `0x74B9`、`0x74EC`、`0x750C`、`0x752C`、`0x7550`、`0x7573` |
| ManagerWhtProcPath 调用 | `0x71CE`(/Install)、`0x71FE`(/TIMEOUT=5000)、`0x7210`/`0x7281`/`0x72D3`/`0x7320`/`0x736D`/`0x73CA`/`0x7441`（7 条 /Register） |
| WOW64 | `0x6EE7`(IsWow64Process)、`0x6F12`(FsRedirection i0)、`0x6F58`(i1) |

### 11.2 各子程序函数与字符串

| 程序 | 函数 | 关键字符串 |
|---|---|---|
| `KbDriver.exe` | `main 0x10000196C`、`CanInstall 0x100001678`、`CanUninstall 0x1000017F0`、`install 0x100001C10`、`copy 0x100001A7C`、`ManageDriver 0x100002104`、`uninstall 0x100001EF0` | `/install 0x100001388`、`kbFilter 0x1000013A8`、`KbFilter 0x1000013F8`、`\system32\drivers\%s.sys 0x100001410`、`enter easyusb_install 0x100001430`、`EasyUsb_IsIntall failed 0x100001448`、`UpperFilters 0x1000014E8`、键盘类 GUID `{4D36E96B-…} 0x100001500`、`SYSTEM\…\Services\KbFilter 0x1000015B0` |
| `LoadDriver.exe` | `main 0x100002008`、`CanInstall 0x100001D14`、`CanUninstall 0x100001E8C`、`install 0x10000180C`、`uninstall 0x100001B60` | `/Install 0x1000015E8`、`ProcFireWall 0x100001618/0x100001638`、`/Uninstall 0x100001688`、`ControlService() failed 0x100001420`、`service is pending 0x100001328`、`service has existed 0x100001340` |
| `InstallFbdATS.exe` | `main 0x100002030`、`install 0x10000180C`、`CanInstall 0x100001D3C`、`CanUninstall 0x100001EB4`、`uninstall 0x100001B88` | `/Install 0x100001608`、`FbdATS install Ok! 0x100001650`、`FbdATS Install error! 0x100001668`、`FbdATS install2 Ok! 0x100001680`、`FbdATS Install2 error! 0x100001698` |
| `InstallEx.exe` | `main 0x401170`、`install 0x401000`、`uninstall 0x401070` | `/install 0x40B354`、`/uninstall 0x40B360`、`usage 0x40B36C`、`\drivers\FbdATS.sys 0x40B390`、`FbdATS 0x40B3A4`、`install\n Return Code = %d 0x40B3AC`、`Error Code = %d 0x40B344` |
| `easyusbinstall.exe` | `main 0x140001300`、`CanInstall 0x140001000`、`CanUninstall 0x140001180`、`install 0x1400017E0`、`copy 0x140001640`、`uninstall 0x140001B10`、`delete 0x140001E60` | `/install 0x14000F0C8`、`/uninstall 0x14000F0F8`、`setup usb error 0x14000F110`、`UpperFilters 0x14000F1B8`、`SYSTEM\…\Services\easyusbflt 0x14000F280`；USB 类 GUID `{36FC9E60-C465-11CF-8056-444553540000}` 为代码内宽字面量 |
| `OeNetLimitSetup.exe` | `main 0x1000050DC`、`install 0x100003ED0`、`install+start 0x10000422C`、`uninstall 0x1000047D0`、`双键清理 0x100005078`、`CanInstall 0x100004D8C`、`CanUninstall 0x100004F00`、`ndis5 装 0x100003B50`、`ndis 卸 0x100003C28`、`白名单登记 0x1000049CC` | `Oenetlimit 0x1000035B8`、`Oenetlimittmp 0x100003600`、`\WhiteProcessPath.txt 0x100003350`、`service is pending 0x100002DC8`、`service has existed 0x100002DE0`、`please reboot your windows ! 0x100002EE8`、`NETCFG_S_REBOOT 0x100003A00`、`NETCFG_E_NEED_REBOOT 0x100003A18` |
| `ManagerWhtProcPath.exe` | `main 0x4010E0`、`去重查找 0x401000`、`strstr 助手 0x4014E0` | `\WhiteProcessPath.txt 0x40D44C`、`/Install 0x40D474`、`/Register 0x40D4AC`、`RegisterPath is %s 0x40D578`、`[Register] Write File failed 0x40D58C`、`Parameter Count is error 0x40D5C0`、`cmd.exe 0x40C19C` |

### 11.3 导入表层面的「能力」证据

| 程序 | StartService | ControlService | ChangeServiceConfig | QueryServiceStatus |
|---|---|---|---|---|
| `KbDriver.exe` | 否 | 否 | 否 | 否 |
| `LoadDriver.exe` | 否 | 是 | 否 | 否 |
| `InstallFbdATS.exe` | 否 | 是 | 否 | 否 |
| `InstallEx.exe` | 否 | 否 | 否 | 否 |
| `easyusbinstall.exe` | 否 | 否 | 否 | 否 |
| `OeNetLimitSetup.exe` | **是** | 是 | 否 | 否 |
| `ManagerWhtProcPath.exe` | 否 | 否 | 否 | 否 |

全家族**都没有** `QueryServiceStatus` / `ChangeServiceConfig`：既无「等状态机平稳再继续」的逻辑，也无改服务配置的调用（这直接否掉了「用 ChangeServiceConfig 改名重装」的实现方式）。

---

## 12. 附：题面那条命令行的完整调用树

```
DriverInstall.exe /S /DIR=<dir> /OPT=install /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit
├─ .onInit: GetOptions /OPT=install, /DIR=<dir>
├─ /d1=FbdATS      → nsExec::Exec '<dir>\InstallFbdATS.exe /install'
│   ├─ CopyFile <dir>\FbdATS.sys → C:\Windows\System32\drivers\FbdATS.sys
│   ├─ [OECounter 首次] CreateServiceA(FbdATS, type=1, StartType=1, ErrCtrl=0)
│   ├─ [非首次] 仅覆盖 .sys（install2）
│   └─ DriverInstall 追加 WriteRegStr HKLM\…\services\FbdATS\Start = 0x00000001
├─ /d2=easyusbflt  → nsExec::Exec '<dir>\easyusbinstall.exe /install'
│   ├─ CopyFile → %WINDIR%\system32\drivers\easyusbflt.sys
│   ├─ CreateServiceW(easyusbflt, type=1, StartType=3, ErrCtrl=1, Extended Base)
│   └─ USB 类 {36FC9E60-…}\UpperFilters += easyusbflt
├─ /d3=ProcFireWall → nsExec::Exec '<dir>\LoadDriver.exe /install'
│   ├─ CopyFile → C:\Windows\System32\drivers\ProcFireWall.sys
│   └─ CreateServiceA(ProcFireWall, type=1, StartType=1, ErrCtrl=0)
└─ /d4=OeNetLimit  → 落 netsf*.inf / OeNetLimit.sys / tdifilter.sys / OeNetLimitSetup.exe / ManagerWhtProcPath.exe / *.cat / *.inf
    ├─ nsExec::Exec '<dir>\client\driver\ManagerWhtProcPath.exe /Install /TIMEOUT=5000'
    ├─ nsExec::Exec '… ManagerWhtProcPath.exe /Register <7 个已知安装路径> /TIMEOUT=5000' ×7
    └─ nsExec::Exec '<dir>\OeNetLimitSetup.exe /Install'
        ├─ CopyFile <dir>\OeNetLimit.sys → C:\Windows\System32\drivers\OeNetLimit.sys
        └─ CreateServiceA(Oenetlimit, type=1, StartType=2, ErrCtrl=0, LoadOrderGroup=NetDDEGroup)   ← 不启动

卸载 /OPT=uninst /d1=KbFilter:
└─ nsExec::Exec '<dir>\KbDriver.exe /Uninstall'  →  ExecCmd::wait
    ├─ SHDeleteKeyA HKLM\…\Services\KbFilter
    ├─ DeleteFile %WINDIR%\system32\drivers\KbFilter.sys
    └─ 键盘类 UpperFilters 摘除 KbFilter
```

驱动加载全部留给 SCM/PnP：`FbdATS`(system/boot)、`ProcFireWall`(system)、`OeNetLimit`(auto)、`KbFilter`/`easyusbflt`(demand + 类过滤)。「装完重启」是本家族的既定设计；唯一的运行时启动能力 `StartServiceA` 只出现在 `OeNetLimitSetup.exe /InstallAndStart`，而该参数**不在** `DriverInstall.exe` 的调用序列里。
