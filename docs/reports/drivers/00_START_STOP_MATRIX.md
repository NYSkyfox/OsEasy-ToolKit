# 学生端管控组件：启动与停止全链

> 范围：Os-Easy 学生端全部**本机管控执行件**（用户态执行器 + 内核驱动），重点是「谁把它装起来 / 谁把它起起来 / 能不能停 / 停掉之后能不能再起来」。
> 配套报告：[`10_USERMODE_INSTALLERS.md`](10_USERMODE_INSTALLERS.md)、[`20_KERNEL_KB_PROCFW_FBDATS.md`](20_KERNEL_KB_PROCFW_FBDATS.md)、[`30_KERNEL_USB_NET_MISC.md`](30_KERNEL_USB_NET_MISC.md)。

## §1 组件全景

样本目录 `/opt/dockers/ghidra/ghidra/samples/os-easy/` 是 **x64 生产版**；`samples/di_flat/` 与 `samples/driverinstall/$_12_/` 是**同一套的 x86 版本**（同名不同哈希，`PE32` vs `PE32+`）。所有驱动均为 `Subsystem = 1 (NT native)`。

| # | 驱动 | 服务名 | 类型 | 用户态装/起者 | 管控对象 |
|---|---|---|---|---|---|
| 1 | `KbFilter.sys` | `KbFilter` | 键盘类过滤驱动（`DeviceType=0x0B`） | `KbDriver.exe`（`DriverInstall.exe /d1=KbFilter`） | 键鼠锁 |
| 2 | `ProcFireWall.sys` | `ProcFireWall` | 进程回调/过滤驱动 | `LoadDriver.exe`（`DriverInstall.exe /d3=ProcFireWall`） | 应用黑白名单 |
| 3 | `FbdATS.sys` | `FbdATS` | 设备过滤驱动 | `InstallFbdATS.exe` / `InstallEx.exe`（`/d1=FbdATS`） | 外设（`\\.\FbdAssets`） |
| 4 | `easyusbflt.sys` | `easyusbflt` | WDM **设备过滤器**（非 minifilter） | `easyusbinstall.exe`（`/d2=easyusbflt`） | USB 存储/打印机等 |
| 5 | `OeNetLimit.sys` | `OeNetLimit` | NDIS **LWF** + WFP callout | `OeNetLimitSetup.exe`（`/d4=OeNetLimit`） | 网络限制 |
| 6 | `mtpcpt.sys` | `ssdtTookit` | 进程/句柄保护（`ObRegisterCallbacks`） | `AntiHelper.dll` 的 `DllMain`（`MMPC.exe` 加载时） | 反杀 |
| 7 | `mtdrpt.sys` | `mmcprotect` | 文件/目录保护（minifilter，Altitude=370160） | 同上 | 反杀 |
| 8 | `npf.sys` | `npf` | NDIS 协议驱动（WinPcap/Npcap 内核） | `wpcapSetup.exe` | 抓包 |
| 9 | `tdifilter.sys` | — | TDI 过滤（x86 遗留） | `netsf_m.inf` 安装 | 抓包辅助 |

StartType 现状（安装后实际生效值）：`KbFilter`=3 demand（靠**键盘类 UpperFilters** 加载）；`ProcFireWall`=1；`FbdATS`=1（`InstallEx.exe` 路径写 0=boot）；`easyusbflt` 安装器写 3、随后被 NSIS 改写为 1；`OeNetLimit`=2 auto（`/Install`）或 1 system（`/InstallAndStart`）；`ssdtTookit`/`mmcprotect`=3 demand 但 **`AntiHelper.dll` 会显式 `StartServiceW`**，是全部组件里唯一「装上即生效」的一组。

用户态执行器（不装驱动但决定「什么时候下发到驱动」）：

| 程序 | 角色 | 端口 |
|---|---|---|
| `Student.exe` + `StudentLogic.dll` | 学生端主体，接收教师端 9003 帧 | 出 9003 |
| `DeviceControl_x64.exe` | 策略执行器：解析 `CtrlCode` 位掩码 | 收 8454 / 发 8045 |
| `MultiClient.exe` | 屏幕广播与部分管控中枢 | 8040 / WS 9030 |
| `MMPC.exe`（服务 `OE_MMPC`） | SYSTEM 服务，19 条命令 + 加载 `AntiHelper.dll` | UDP 9030 |
| `LissHelper.exe` | LISS SDK 代理 | UDP 8045 |

## §2 下发链路（教师端 → 本机各组件的实际路径）

```
教师端 Teacher.exe / MainLogic.dll
        │  TCP 9003（core.conf /ConnectPort/）
        ▼
StudentLogic.dll  FUN_10076160 分派器
        │  cmd == 0x1F4 (500)，帧体原样转发
        ▼
UDP 127.0.0.1:8454
        ▼
DeviceControl_x64.exe  FUN_140029310 策略解析
        │
        ├─ CtrlCode & 1        → Disable NetWork  → NetLimitInterface.dll → OeNetLimit.sys
        ├─ CtrlCode & 2        → Enable  NetWork  → 同上（清空规则）
        ├─ CtrlCode & 0x8/0x10/0x100 → 应用管控 → \\.\ProcFireWall (0x222000/04/08) → ProcFireWall.sys
        ├─ CtrlCode & 0x1000   → DUOC 启用 → easyusbctrl.dll!EasyUsb_StartWorking
        ├─ CtrlCode & 0x10000  → \\.\FbdAssets (0x85990010 读 / 0x8599000c 写) → FbdATS.sys
        └─ 键鼠锁                 → （见 §5，样本内无客户端引用 \\.\OeKbdFilter）
        │
        └─ LISS 能力 → UDP 127.0.0.1:8045 → LissHelper.exe → LISS SDK
```

证据要点：

- `StudentLogic.dll` **全程不解析**策略 JSON（全文件无 `CtrlCode`/`apps` 字节序列），只做透明转发：`0x1007901c: CMP [EBP-0x1518],0x1f4` → `0x10079111: PUSH "127.0.0.1"` + `0x10079101: PUSH 0x2106` → `0x10079122: CALL 0x1008e6c0`。
- `DeviceControl_x64` 的 8454 接收端由 `FUN_14000f8e0(server,"127.0.0.1",0x2106,&FUN_140029310)` 建立；该 PE 的 WS2_32 导入**无** `connect/listen/accept/send/recv`，只有 `socket/bind/sendto/recvfrom/select` ⇒ 两个端口都是 UDP。
- `CtrlCode` 掩码白名单：`(CtrlCode & 0xbc000000) == 0xbc000000`，否则整包丢弃。

## §3 启动链

### 3.1 唯一的安装编排器：`DriverInstall.exe`

`student_install_control.bat` 的实际调用：

```bat
DriverInstall.exe /S /DIR=%~dp0 /OPT=install /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit
shutdown -r -t 0
```

- `/dN` 的 N 上限是 **32**（NSIS entry 88/556 的 `IntCmp … ,32`）；**执行顺序 = N 升序**，与书写顺序无关。
- 每个 `/dN` 值映射到一个子安装器，全部经 `nsExec::Exec`（阻塞）拉起，但**返回码一律丢弃**（`Plugin Exec` 后直接 `RET`）⇒ 任何一个子安装器失败都**不会中断、不会回滚**。
- 脚本内**没有** `EW_REBOOT`(opcode 47) 也没有 `shutdown` 字符串 ⇒ **`DriverInstall.exe` 自己不重启**；`shutdown -r` 是 `.bat` 写的。

| `/dN` 值 | 子程序与参数 | 落文件 |
|---|---|---|
| `KbFilter` | `KbDriver.exe /install` | `KbFilter.sys` + `KbDriver.exe` |
| `wpcap` | `wpcapSetup.exe -InstallAndStart` | `npf.sys` + `wpcapSetup.exe` + `msvcr120.dll` |
| `ProcFireWall` | `LoadDriver.exe /install` | `ProcFireWall.sys` + `LoadDriver.exe` |
| `easyusbflt` | `easyusbinstall.exe /install`，随后 `WriteRegStr …\services\easyusbflt Start = 1` | `easyusbflt.sys` + `easyusbinstall.exe` |
| `FbdATS` | `InstallFbdATS.exe /install`，随后 `WriteRegStr …\services\FbdATS Start = 1` | `FbdATS.sys`（`$SYSDIR\drivers` 一份 + 安装目录一份）+ `InstallEx.exe` + `InstallFbdATS.exe` |
| `OeNetLimit` | `ManagerWhtProcPath.exe /Install` + 7 条 `/Register <路径>` + `OeNetLimitSetup.exe /Install` | `netsf.inf`/`netsf_m.inf`/`OeNetLimit.sys`/`tdifilter.sys`/`OeNetLimitSetup.exe`/`ManagerWhtProcPath.exe`/`OeNetLimit.inf`/两份 `.cat` |

32/64 位：stub 是 PE32，每个特性函数先 `IsWow64Process` + `Wow64EnableWow64FsRedirection(0/1)`，再决定落 x86 还是 x64 载荷——这就是每个驱动都备两份的原因。

### 3.2 **除一个例外，没有任何用户态代码真正「启动」驱动**

| 安装器 | StartType 写入 | 调用 `StartService` | 驱动何时真正加载 |
|---|---|---|---|
| `KbDriver.exe` | 3 = demand | **否** | 注册进键盘类 `UpperFilters` ⇒ **下次启动时由类驱动栈加载** |
| `LoadDriver.exe` | 1 = system | **否** | **下次开机** |
| `InstallFbdATS.exe` | 1 = system | **否** | **下次开机** |
| `InstallEx.exe` | **0 = boot** | **否** | **下次开机（引导期）** |
| `easyusbinstall.exe` | 3 = demand，之后被 NSIS 改写成 1 | **否** | **下次开机** |
| `OeNetLimitSetup.exe` `/Install` | 2 = auto，`LoadOrderGroup="NetDDEGroup"` | **否** | **下次开机** |
| `OeNetLimitSetup.exe` `/InstallAndStart` | 1 = system | **是**（唯一的例外） | 立即；失败则「删服务→降级 auto-start 重注册」重试 **5 次**，第 5 次打 `please reboot your windows !` |

⇒ **设计上「装完必须重启」不是遗漏**：学生端安装脚本末尾的 `shutdown -r -t 0` 就是让这些 StartType 生效的必要步骤。

### 3.3 白名单文件的写方

`ManagerWhtProcPath.exe` 不碰 SCM，只写 **`%WINDIR%\WhiteProcessPath.txt`**：

- `/Install` → `CreateFileA(OPEN_ALWAYS)` 建文件
- `/Register <path>` → 读全文去重（命中打 `Path is exsit`）后追加「路径 + CRLF」
- 读方是内核：`OeNetLimit.sys` 含 `OE InitWhiteProcessList` / `ZwOpenFile` / `ZwReadFile` / `OE WhitePath:%ws`

### 3.4 计数字典 `OECounter`

`KbDriver / InstallFbdATS / easyusbinstall / OeNetLimitSetup` 共用 `Services\OECounter\<组件>\Counter` 计数键（首次安装 vs 升级重装的分支依据）。卸载时不清该键，所以「装过一次」会被记住。

## §4 停止链（可停性总表）

| 驱动 | 服务名 | 有 `DriverUnload`？ | `sc stop` | `sc delete` | 免重启重载 | 主要风险 |
|---|---|---|---|---|---|---|
| `KbFilter` | `KbFilter` | **有** `0x1400061F0` | 回到 STOPPED，但残留**悬空的键盘过滤设备** | 只删注册表项 | ❌ | 卸载后键盘 IRP 进已释放代码 → **蓝屏 0x50/0x7E** |
| `ProcFireWall` | `ProcFireWall` | **有** `0x15008` | 成功，`PsSetCreateProcessNotifyRoutine` 正确注销、设备与符号链接都删 | 只删注册表项 | ⚠️ 可以 | 无 in-flight 等待，高并发建进程时有 UAF 竞态 |
| `FbdATS` | `FbdATS` | **无**（`+0x68` 从未赋值） | **失败** `STATUS_INVALID_DEVICE_REQUEST (0xC0000010)`，服务保持 RUNNING | 只删注册表项 | ❌ | 映像与卷过滤设备**永驻内存**，只能重启 |
| `easyusbflt` | `easyusbflt` | **有** `0x16694`（真正 `DriverEntry`=`0x19008`） | **1052**（`ERROR_INVALID_SERVICE_CONTROL`，SCM 自己拒绝，未下发内核）；绕开 SCM 用 `NtUnloadDriver` → `0xC0000061` | 已加载时 **1072** | ❌ | 卸载例程只清 lookaside 与链表，**不 detach**；残留 1 个过滤设备就蓝屏 |
| `OeNetLimit` | `OeNetLimit` | **有** `0x12338`（真正 `DriverEntry`=`0x117F0`） | 成功回到 STOPPED | — | ❌ `sc start` 再起必失败 | 4 个 WFP callout 未注销（见 §4.2） |
| `mtpcpt` | `ssdtTookit` | **有** `0x140001700` | 可停（`ObUnRegisterCallbacks` + 删链接 + 删设备） | — | ✅ | 停掉后 `AntiHelper.dll` 下次 `DllMain` 会重装 |
| `mtdrpt` | `mmcprotect` | **无** `DriverUnload`，但有 `FilterUnloadCallback=0x140005000` | `sc stop` → `0xC0000010`；`fltmc unload` 能让过滤器失活 | — | 部分 | 映像与 `.sys` 释放需重启 |
| `npf` | `npf` | **有** `0x10B36` | 可停 | — | ✅ | — |
| `tdifilter` | — | **无**（`+0x34` 从未写） | 只能重启 | — | ❌ | x86 遗留 |

### 4.1 `easyusbflt` 为什么是 1052 而不是「卸载失败」

驱动**是有卸载例程的**（`[DriverObject+0x68]=0x16694`，`0x1928E`/`0x1929C` 两条指令为证），所以 1052 不是「没有卸载能力」。

- 1052 = `ERROR_INVALID_SERVICE_CONTROL`，由 **SCM 自己**产生，请求根本没有下发到内核。
- 绕开 SCM 直接 `NtUnloadDriver`（SYSTEM + 已启用 `SeLoadDriverPrivilege`）得到 `0xC0000061`，同样没进 `0x16694`。
- **2026-11-29 实测推翻了「StartType 导致」的推断**：在 windows-latest 上用 `sc create ... start= demand` 现建服务再 `sc start`（驱动确认 RUNNING），`sc stop easyusbflt` **仍然是 1052**；同一台机上同等条件建的 `OeNetLimit` 却可以 `sc stop`（rc=0，回到 STOPPED）。
- 所以判据不在 StartType，也不在「有没有卸载例程」（静态确认 `[DriverObject+0x68]=0x16694` 已赋值）。**真实判据仍未定**：可能是 SCM 依据驱动加载时上报的可停止能力、或该驱动在 `DriverEntry` 里改写过什么。
- 复现：`win-unlock-ioctl` 工作流的 USB 段（日志里 `sc stop / delete easyusbflt` 一行）。

### 4.2 `OeNetLimit` 二次加载失败 —— 决策树

> 本节修正了早前文档里的两个错：`DriverEntry` 不是 `0x19008`（那是 `easyusbflt` 的），`DriverUnload` 不是 `0x16694`；以及它**不是 NDIS LWF**（无 `NdisFRegisterFilterDriver`，只有 2 个 NBL helper）。

```
第一次加载  DriverEntry 0x117F0
   ├─ FwpmEngineOpen0                    成功
   ├─ FwpsCalloutRegister1 × 4           GUID …AD40/41/42/43（先前只记了 3 个，漏 43）
   ├─ FwpmSubLayerAdd0                   成功
   ├─ FwpmCalloutAdd0 / FwpmFilterAdd0    显式容忍 0xC0220009（ALREADY_EXISTS）
   ├─ PsSetCreateProcessNotifyRoutine    成功 ← 只有这一步成功，DriverUnload 才会被写
   └─ 控制设备 0x122048 等 IOCTL 就绪

sc stop → DriverUnload 0x12338
   ├─ 注销循环 11 个槽位**全部失效**：0x1211A CMP [0x17128],EBX + JNZ(跳过) + XOR EDX,EDX(传 id=0)
   │                                     ——源码级反向判断，不是反编译假象（同函数 filter 循环是 JZ skip + 传真实 id）
   └─ 结果：4 个 callout 全部留在 WFP 引擎里（WFP 计数 4→2，sublayer 3→0）

sc start（第二次）
   └─ 失败点不在 DriverEntry：驱动内部**没有任何路径会返回 0xC0000034**
      ⇒ 错误 2 来自 DriverEntry **之前**的加载器 / ImagePath 解析；
        31 才是驱动自己折叠后的 0xC0000001（与「改名映像→31」完全吻合）。
      真正的自锁是 FwpsCalloutRegister1 撞上自己上次没注销的 GUID。
      sublayer 与 callout 是两套命名空间，所以「sublayer 已清 0」不解决任何问题。
```

### 4.3 网络管控的免重启开关（现场唯一可行点）

**不要卸驱动**，用驱动自己的 IOCTL 把限速/断网开关置 0：

| 项 | 值 |
|---|---|
| IOCTL | `IOCTL_SET_SpeedControl = 0x122048` |
| 输入长度 | `0xF534` 字节 = `0x533` 头部 + 表 B(`+0x533`，120 槽 × 0x100) + 表 A(`+0x7D33`，120 槽 × 0x100) |
| 访问位 | `DeviceType=0x22`、`Fn=0x812`、`Method=0`、**`Access=0`(FILE_ANY_ACCESS)** |
| 路径 | `\\.\OeNetLimit`（无 SDDL，默认 DACL，管理员可写） |
| 字段 | `+0x02`=isDownLimit、`+0x3F`=disableInternet、`+0x40`=disableNet |
| ⚠️ 语义（本节三修，2026-11-29 实测） | 二修说「二者为 0 会走表 A 并 DROP」——**实测不成立**：整块全 0 时外网**正常**；只置 `+0x3F=1` 时外网**立即断**。所以 `+0x3F` 就是「断网」标志位，`+0x40` 是「限速/禁用」标志位。 |
| 原厂对照 | `OeNetlimit.dll!DisableInternet()` 写进去的也是 `0x3F=1`，另外多写 `0x41=1` + `0x45..0x48=0xFF×4`（一条「全 IP」黑名单）；`!EnableNet()` 只把 `0x3F` 归 0，**不清** `0x41` 与掩码。详见 [`50_UNLOCK_COMPARE.md`](50_UNLOCK_COMPARE.md)。 |
| ✅ 正确做法 | **整块 0xF534 全填 0**（switches=0 且表 A 首字节 0 ⇒ `0x12BE8` 立即返回 0，等于无规则）。等价于 `memset(buf,0,0xF534)` 后下发。 |
| 回读 | `IOCTL_GET_SpeedControl = 0x122044`（同样 0xF534 字节） |
| 验证 | `DbgPrint("OE_NET IOCTL_SET_SpeedControl disableInternet:%d disableNet:%d isDownLimit:%d")` |
| 前提 | 句柄能打开控制设备（管理员/SYSTEM） |
| 副作用 | `sc stop` 本身会丢掉策略态（`0x171E0` 的 0xF534 字节 + `0x26720` 的 0x324 字节），所以「停掉再起」不划算；用 IOCTL 只是清规则，驱动继续在跑 |

`invoke 卸载例程里的清 callout 代码` 这条走不通：那是内部函数，而且分支本身是坏的。

### 4.3b USB 管控的免重启停用点（新）

`easyusbflt` 虽然 `sc stop` 固定 1052，但**控制设备本身有停用开关**：

| 项 | 值 |
|---|---|
| 设备 | `\Device\EasyUsbflt` / 链接 `\DosDevices\EasyUsbflt` |
| ACL | `D:P(A;;GA;;;SY)(A;;GA;;;BA)` ⇒ **Administrators 有 GA，可打开** |
| 控制桩 | `IRP_MJ_DEVICE_CONTROL = 0x167FC`；控制设备进 `0x169CC` |
| 码族 | DeviceType `0x9C41`、`Function 0x901–0x907`、Method 0、Access 0 |

| IOCTL | 语义 |
|---|---|
| `0x9C412404` | 加白名单 |
| `0x9C412408` | 读白名单 |
| `0x9C41240C` | 清空白名单 |
| **`0x9C412410`** | **置 `DAT_00014420 = 0` ⇒ 关闭管控、放行全部设备** |
| `0x9C412414` | 开启管控（置 1） |
| `0x9C412418` | 产品查询 |
| `0x9C41241C` | 回读当前状态 |

语义证据：`0x1136C`（`IRP_MJ_INTERNAL_DEVICE_CONTROL`）尾部
`if (!放行 && DAT_00014420) { DbgPrint("URB: ... Forbid!!!!!!!"); return 0xC0000001; }` ⇒ **1=管控，0=放行**；安全模式下系统强制置 1 也印证这一点。

注意两点：

1. **设备是按需创建的**（只有一次 `START_DEVICE` 才触发 `0x166C0` 建设备）。当机器上没有任何受管 USB 设备时，`\\.\EasyUsbflt` 打不开 ⇒ 那时也谈不上「被管控」，无需处理。
2. `0x125C0` 的 `OEDRV_IsPassProcess` **函数体只有 `return 1`**，是一具空壳校验，不构成访问限制。

### 4.4 反杀组（`ssdtTookit` / `mmcprotect`）的可停性

- `mtpcpt`：有 `DriverUnload`，`sc stop ssdtTookit` 能停。

  自愈性判据（本轮新增，结论是**没有定时器、只有按需重装**）：

  | 检查项 | 结果 |
  |---|---|
  | `AntiHelper.dll` 导入面是否有线程/定时器 API | **无** |
  | `DllMain`(`0x100066D0`) → `0x10004280` | 只在**进程加载时**装 `ssdtTookit`/`mmcprotect` 并 `0x100071C0` 启动 |
  | `MMPC.exe` 的 4 个包装（`0x437A40`/`0x437F80`/`0x43A9F0`/`0x43AE20`） | 内**无 `FreeLibrary`**；调用者全是命令路径 |
  | 是否存在指向 `DllMain` 的周期调用 | **无** |

  ⇒ 停掉后能维持 **≈ MMPC 进程剩余寿命**；`MMPC.exe` 一重启就会被重装。现场用 `sc query ssdtTookit` 观察回弹速度即可判定实际行为。
- `mtdrpt`：无 `DriverUnload`，`sc stop` 直接 `0xC0000010`；但它注册了 `FilterUnloadCallback`，`fltmc unload mmcprotect` 能让过滤器**失活**（保护停止生效），映像与 `.sys` 文件的释放仍要等重启。

## §5 键鼠锁的特殊性

样本内 `strings` 全量扫描：`os-easy/*.{exe,dll,sys}` 中**只有 `KbFilter.sys` 自身**含 `\DosDevices\OeKbdFilter` / `\Device\DevOeKbdFilter`，`Student.exe`、`StudentLogic.dll`、`MultiClient.exe`、`DeviceControl_x64.exe` **无一引用**。
⇒ 键盘锁的打开者不在本安装包内（候选：`easyusbctrl.dll` 所在 LISS 套件、或教师端直接远程调用该设备）。待内核组给出 IOCTL 分发后定性。
### 5.1 用户态触发端 = `LockKeyboard.dll`

`samples/os-easy/LockKeyboard.dll`（91,648 B，PE32，PDB `e:\MyProject\LockKeyboard\Release\LockKeyboard.pdb`，源 `Lock.cpp`）：

| 项 | 值 |
|---|---|
| 导出 | 仅 2 个：`DisableKeyboard`(RVA `0x1000`)、`EnableKeyboard`(RVA `0x1010`) |
| 导入 | **仅 `KERNEL32.dll`**（`DefineDosDeviceW`/`CreateFileW`/`DeviceIoControl`/`GetLastError`） |
| 设备目标 | `\Device\KeyboardClass0`、`\Device\KeyboardClass1`，经 `DefineDosDeviceW` 临时映射成 `\\.\Kbd` |
| 日志 | 写 `<宿主进程名>.txt`，格式 `[时间][ERROR][.\Lock.cpp,行号]消息` |

**真机日志实证**：安装包里就带了一份 `MultiClient.txt`（2024-10-09 ~ 2025-02-13，80 行），每次锁/解锁固定三行：

```
[2024-12-09 17:39:11][ERROR][.\Lock.cpp,52]DisableKeyboard_CreateFile1 Failed! Error:2
[2024-12-09 17:39:11][ERROR][.\Lock.cpp,58]DisableKeyboard_DeviceIoControl1 Failed! Error:6
[2024-12-09 17:39:11][ERROR][.\Lock.cpp,60]Lock keyboard success
```

⇒ 第 1 条通道（`KeyboardClass0`）成功，第 2 条（`KeyboardClass1`，单键盘机器不存在）失败并打日志；末行 `Lock keyboard success` 是**无条件**打印的，所以有 error 行不代表没锁上。

### 5.2 内核执行端 = `KbFilter.sys`（键盘类 UpperFilters）

设备 `\Device\DevOeKbdFilter`(DeviceType `0x0B`) + 链接 `\DosDevices\OeKbdFilter`，以 Ctrl2cap 为蓝本；IOCTL 全表见 [`20_KERNEL_KB_PROCFW_FBDATS.md`](20_KERNEL_KB_PROCFW_FBDATS.md)。它的控制设备**在整包内无任何调用方**（对 `os-easy` 全目录 `.exe/.dll/.sys` 做 ASCII+UTF-16 双向扫描，只有 `KbFilter.sys` 自身命中），且安装后 StartType=3、靠类 `UpperFilters` 在**下次开机**才加载。

### 5.2b 两者是**同一条链**，不是两条路径（本轮最重要的纠正）

`LockKeyboard.dll` 下发的私有用码是 **`0x0B2004`（禁用）与 `0x0B2008`（放行）**——与 `KbFilter.sys` 的 IOCTL **完全同一组号**：

```
0xB2004 = CTL_CODE(FILE_DEVICE_KEYBOARD=0x0B, 0x901, METHOD_BUFFERED, FILE_ANY_ACCESS)
0xB2008 = CTL_CODE(FILE_DEVICE_KEYBOARD=0x0B, 0x902, METHOD_BUFFERED, FILE_ANY_ACCESS)
```

`ntddkbd.h` 的公开码只到 `0x0..0x20` 与 `0x100`，**不存在 0x901/0x902** ⇒ 这是私有码。

链路真相：

```
LockKeyboard.dll
   DefineDosDeviceW(DDD_RAW_TARGET_PATH, "Kbd", "\Device\KeyboardClass0")
   CreateFileW("\\.\Kbd", GENERIC_WRITE)      ← 打开的是键盘类设备，不是过滤器的设备
   DeviceIoControl(0xB2004)                     ← 私有码顺设备栈下发
        ▼
   kbdclass 栈上的 KbFilter（UpperFilters）拦下 → 状态置 2（全禁）
   DriveClass1 再试一次（单键盘机器必失败：CreateFile=2 → DeviceIoControl=6）
```

因此：**`KbFilter` 是真正拦键的执行者，`LockKeyboard.dll` 只是遥控它的用户态外壳。**
`KbFilter` 不在栈上时，`0xB2004` 会被 kbdclass 当未知码拒绝，而 `LockKeyboard.dll` 忽略返回值并无条件打印 `Lock keyboard success` ⇒ **静默假成功**（这解释了真机日志里 error 行与 success 行并存）。

⇒ 现场结论修正：

| 情况 | 锁是谁干的 | 怎么解 |
|---|---|---|
| `KbFilter` 已安装且在栈上 | KbFilter（由 LockKeyboard 遥控） | 调 `EnableKeyboard()` = 向 `\\.\Kbd` 发 `0xB2008`；也可直接打开 `\\.\OeKbdFilter` 发同码 |
| `KbFilter` 未安装 | 谁也锁不住键盘，只是日志写 success | 无需处理；若屏幕黑则是 §5.3 的桌面切换 |

两种解法都**不需要停驱动、不需要重启**。

### 5.3 整机锁屏 = `systemoper.dll!SYS_LockScreen`（与键鼠锁是两个层次）

`systemoper.dll` 导出 11 个 `SYS_*`（含 `SYS_LockScreen` / `SYS_RunCommand` / `SYS_Shutdown` / `SYS_Login`）。锁屏那条的实现痕迹（字符串全在 `systemoper.dll` 内）：

```
CreateDesktopA("MCLOCK Desktop")  →  SwitchDesktop  →  DisableKeyboard  →  LockWorkStation
"this pc has been locked,desktopName %s"   "SwitchDesktop Faill!   Error:%u"
```

⇒ 机房看到的「屏幕黑掉 + 键鼠全无反应」= **切到空桌面 `MCLOCK Desktop`**，桌面里没有任何窗口，再叠加 `DisableKeyboard`；键盘锁本身仍由 `LockKeyboard.dll` 承担。**没有独立的鼠标驱动**：全包内 `BlockInput` 只出现在 Qt5Gui，说明鼠标是靠「切桌面」间接失效的。

因此解锁顺序是：`SwitchDesktop(OpenInputDesktop())` 回默认桌面 → `EnableKeyboard()`。不涉及任何服务或驱动。

### 5.4 `easyusbctrl.dll` 勘误

上一版正文曾说它缺失——**错**。x64/x86 各有一份（`x64/easyusbctrl.dll`、`x86/easyusbctrl.dll`），打开 `\\.\EasyUsbflt`，由 `DeviceControl_x64.exe` 动态加载（`load libray easyusbctrl.dll failed!error:%d`）。缺的是 **`LISSClientSDK.dll`**，不是它。

## §6 现场决策表（按「想干什么」查）

| 目标 | 做法 | 需要什么 | 可逆 |
|---|---|---|---|
| 解除键盘锁 | 向 `\\.\Kbd` 发 `0xB2008`，或直接调 `LockKeyboard.dll!EnableKeyboard` | 管理员 | ✅ 再发 `0xB2004` 即锁回 |
| 解除黑屏/整机锁死 | `SwitchDesktop(OpenInputDesktop())` 切回默认桌面 + 上面的解锁 | 管理员 | ✅ 再调 `SYS_LockScreen(1, ...)` 即锁回 |
| 临时放开网络 | 开 `\\.\OeNetLimit`，`DeviceIoControl(0x122048, 全 0 的 0xF534)` | 管理员 | ✅ 重新下发原策略即恢复 |
| 临时放开 USB | 开 `\\.\EasyUsbflt`，`DeviceIoControl(0x9C412410)` | 管理员；且设备已创建 | ✅ `0x9C412414` 重新开启 |
| 停应用管控 | `sc stop ProcFireWall` | 管理员 | ⚠️ 可 `sc start`，有小概率竞态崩溃 |
| 停反杀 | `sc stop ssdtTookit` / `fltmc unload mmcprotect` | SYSTEM | ⚠️ MMPC 重启后会被重装 |
| 停外设管控（FbdATS） | ❌ 无解，需重启 | — | — |
| 卸载网络/外设驱动 | ❌ `OeNetLimit` 停了起不来、`FbdATS` 停不了 | — | — |

## §7 残余未知

1. **SCM 对 boot/system-start 驱动不受理 STOP（1052）** —— 目前是从「`OeNetLimit`(Start=2) 能停 / `easyusbflt`(Start=1) 1052」这一组差分推出来的，需实机把 `Start` 临时改成 3 并重启复核。
2. **`OeNetLimit` 错误 2 的确切成因** —— 已排除 DriverEntry（驱动内无任何路径返回 `0xC0000034`），定位在加载器的 `ImagePath`/服务键解析；现场用 `sc qc OeNetLimit` + `dir` 该路径、或看 DriverEntry 首行 `DbgPrint` 是否出现即可二分。
3. **`easyusbflt` 1052 时驱动究竟有没有被要求停止** —— `NtUnloadDriver` 得 `0xC0000061`（拒绝访问）说明请求止步于对象管理器，具体是哪一层拦的未取到证据。
4. **`AntiHelper.dll` 每个进程只跑一次 `DllMain`** 已证；但「`FreeLibrary` 归零后按命令重装」这条路径未穷尽。
5. **键鼠锁的报文号** —— `MultiClient!FUN_00418c90`（`MouseAndKeyBoardLock`）的触发点是配置整型键 `lock`（`FUN_0041ae10`，日志 `Lock:%d`），三个调用点 `0x419100/0x419430/0x42db00`；对应 9003/8040/8045/9030 的哪个命令号尚未定名。
6. **`SYS_LockScreen` 的远程调用方不在样本内** —— `Student.exe` 只解析 `SYS_RunCommand`/`SYS_RunProcess`。
7. **`systemoper.dll` 里 `LockWorkStation` 的 IAT 引用只在 `FUN_10006fb0`**（Shutdown 族），锁屏路径并未调用它 ⇒ 锁屏与「锁定工作站」是两件事（已定性，但现场易混淆，故列此）。
8. **`DriverInstall.exe` 的 NSIS 脚本虽已还原**（689 条 entry），但 `/dN` 边界（>32）与「卸载分支多压参数的 `ExecCmd::wait` 语义」仍属推断。
9. **`OeNetLimit` 的 `0x111AC` 二级判定**（整块清 0 之后仍可能被这一步拦）未完全展开，属推断。

---

## §7b 真机实测对照（2026-11-29，windows-latest）

| 项 | 我方（直连 IOCTL） | 原厂（`OeNetlimit.dll`） |
|---|---|---|
| 关网 | `SET 0x122048` 置 `+0x3F=1` → **断网** | `DisableInternet()` → **断网** |
| 开网 | 整块 0xF534 全 0 → **恢复**（回读全 0） | `EnableNet()` → **恢复**（残留 `0x41=1`、`0x45..48=FF`） |
| 驱动内写入 | 断网：仅 `0x3F=1`；放开：全 0 | 断网：`0x3F=1` + `0x41=1` + IP 掩码全 FF |
| 返回值可用性 | `DeviceIoControl` TRUE/FALSE + errno | `0x1_80055901`，`GetLastError()=0` —— **不可用** |
| 装驱动 | `sc create`+`sc start` 即 RUNNING，无需 INF | 同左 |
| USB | `\\.\EasyUsbflt` err=2（无受管设备） | `EasyUsb_StopWorking()` RC 576（同样打不开） |
| `sc stop easyusbflt` | **1052**（即使 demand-start） | 同左 |

> 完整数据与日志摘录见 [`50_UNLOCK_COMPARE.md`](50_UNLOCK_COMPARE.md)。

## §8 报告索引

| 文件 | 内容 |
|---|---|
| 本文 | 全链总表、下发链路、启动链、停止链、现场决策表 |
| [`10_USERMODE_INSTALLERS.md`](10_USERMODE_INSTALLERS.md) | 8 个安装器的 argv/SCM 序列/服务属性（含 NSIS 脚本还原） |
| [`20_KERNEL_KB_PROCFW_FBDATS.md`](20_KERNEL_KB_PROCFW_FBDATS.md) | KbFilter / ProcFireWall / FbdATS 的 DriverEntry、IRP 表、可停性 |
| [`30_KERNEL_USB_NET_MISC.md`](30_KERNEL_USB_NET_MISC.md) | easyusbflt / OeNetLimit / mtpcpt / mtdrpt / npf / tdifilter + 免重启停用点 |
| [`40_INPUT_LOCK_CHAIN.md`](40_INPUT_LOCK_CHAIN.md) | LockKeyboard / SYS_LockScreen / MultiClient 调用点与解锁手册 |
| [`50_UNLOCK_COMPARE.md`](50_UNLOCK_COMPARE.md) | **真机实测对比**：直连 IOCTL vs 原厂 DLL（关网/开网/USB），含三条旧结论的勘误 |
