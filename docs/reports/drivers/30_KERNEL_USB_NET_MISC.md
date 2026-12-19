# 第二组内核驱动：加载与可停性（easyusbflt / OeNetLimit / mtpcpt / mtdrpt / npf / tdifilter）

> 纯静态分析（Ghidra 12.1.4；PE 映像基址：Os-Easy x64 组 `0x10000`、mt 组 `0x140000000`、di_flat x86 组 `0x10000`）。未执行任何 Windows 二进制。
> 所有结论均给可追溯地址；标「推断」者依赖 Windows 语义而非样本内证据。

## §0 可停性速查表

| 驱动 | 服务名 | 有 DriverUnload | `sc stop` | `sc delete`（已加载时） | 免重启重载 | 风险 |
|---|---|---|---|---|---|---|
| `easyusbflt.sys` | `easyusbflt`（推断） | **有**，`0x16694`（`0x1929C: MOV [RBX+0x68],RAX`） | **1052**（SCM 层拒绝，见 §A.2） | 仅登记 delete-pending（实测再删 1072），映像驻留 | ❌ 不可能 | 卸载例程不拆除过滤设备；强停会在 USB 栈留下悬空 DO → 蓝屏 |
| `OeNetLimit.sys` | `OeNetLimit` | **有条件**：`0x12338`，仅 `PsSetCreateProcessNotifyRoutine` 成功后才写 | **首次成功** | 同上，且 WFP 状态不清 | ❌ 二次加载必失败（callout 泄漏，见 §B.2） | 2~4 个 WFP callout 永久残留，重载被自身残留阻塞 |
| `mtpcpt.sys` | `ssdtTookit` | **有**，`0x140001700`（完整拆解） | ✅ 预期成功 | 需先 stop（独占设备） | ✅ 可 | 8 槽 PID 表无锁（推断）→ 竞态 |
| `mtdrpt.sys` | `mmcprotect` | **无**（+0x68 从未写）；但有 `FLT_REGISTRATION.FilterUnloadCallback=0x140005000` | **失败**（NtUnloadDriver → `0xC0000010`） | 仅 delete-pending，minifilter 仍在册 | ⚠️ 只能 `fltmc unload` 使其失活；映像释放需重启（推断） | 过滤器仍被 FltMgr 持有；直接删文件被拒 |
| `npf.sys`（x86） | `npf` | **有**，`0x10B36`，写 `[DriverObject+0x34]` | ✅ 预期成功 | 可 | ✅ 可 | 取下层协议后残余句柄竞态 |
| `tdifilter.sys`（x86） | `tdifilter`（推断） | **无**（`+0x34` 从未写） | **失败**（`0xC0000010`） | 仅 delete-pending | ❌ 只能重启 | 已 attach 到 Tcp/Udp，无 detach → 悬空 |

---

## §A easyusbflt.sys（WDM **设备过滤器**，非 minifilter）

**身份**：x64 PE32+，51736 B，sha256 `502a7bfd640ba6e7…`，时间戳 `0x63451AD1`（2022-10-11）。
**入口链**：AEP `0x939C` → `entry 0x1939C`（先 `0x19340 __security_init_cookie`）→ **真 `DriverEntry = 0x19008`**。
**导入面**：有 `IoAttachDeviceToDeviceStack / IoDetachDevice / IoCreateDevice / IoGetAttachedDeviceReference`，**无任何 `Flt*`** ⇒ 设备过滤器（WDM filter DO），不是 minifilter，也不是 NDIS。

### A.1 DriverEntry（0x19008）动作序列

| # | 地址 | 动作 |
|---|---|---|
| 1 | `0x1902C` | `DbgPrint("OE-Entered the Driver Entry easyusbflt")` |
| 2 | `0x1903F–0x19078` | 复制 `DriverObject->RegistryPath` 到全局 `0x14440/0x14448` |
| 3 | `0x1905E` 后 | `ExAllocatePool(0,0x1FA0)` → `0x14430`；**返回值未检查** |
| 4 | — | `InitSafeBootMode` → `0x143C0` 安全模式标志 |
| 5 | 调 `0x11AAC` | 打开 `Parameters`，`ZwQueryValueKey("list")` 读白名单，`DbgPrint("ReadWhiteListParameters whitelist=%s")`；再读 `0x2F20` 指向的 DWORD 到 `0x14420` |
| 6 | `0x190A0–0x1914C` | 8 次 `MmGetSystemRoutineAddress`：FsRtlRegisterFileSystemFilterCallbacks、IoAttachDeviceToDeviceStackSafe、IoEnumerateDeviceObjectList、IoGetLowerDeviceObject、IoGetDeviceAttachmentBaseRef、IoGetDiskDeviceObject、IoGetAttachedDeviceReference、RtlGetVersion（失败退回 `PsGetVersion`）；**只解析、未见调用点（推断）** |
| 7 | `0x1925B` `STOSQ.REP` ×0x1C | `MajorFunction[0..0x1B]` 全 = `0x11C98`（默认直通） |
| 8 | `0x1925E / 0x1926C` | `MajorFunction[27] (IRP_MJ_PNP) = 0x16244` |
| 9 | `0x19265 / 0x1928A` | `DriverObject->DriverExtension->AddDevice = 0x16008` |
| 10 | **`0x1928E / 0x1929C`** | **`DriverObject->DriverUnload (+0x68) = 0x16694`** |
| 11 | `0x1927D` | `MajorFunction[22] (IRP_MJ_POWER) = 0x11DA8` |
| 12 | `0x192C7` | `MajorFunction[15] (IRP_MJ_INTERNAL_DEVICE_CONTROL) = 0x1136C` |
| 13 | — | `MajorFunction[0/2/14/18] = 0x167FC`（CREATE/CLOSE/DEVICE_CONTROL/CLEANUP 统一桩） |
| 14 | — | `KeInitializeEvent`、`ExInitializePagedLookasideList(0x14340)`；**DriverEntry 不创建设备** |

> **A.1 直接回答**：`DriverObject->DriverUnload`（偏移 0x68）**被赋值**，值为 `0x16694`；指令 `0x1928E LEA RAX,[0x16694]` / `0x1929C MOV qword ptr [RBX+0x68],RAX`。
> 故前序把 1052 归因于「没有卸载例程」不成立——它与 `FbdATS`（确实从未写 0x68）不是同一情形。

### A.2 为什么 `sc stop` 是 1052 而不是「卸载失败」

- `1052 = ERROR_INVALID_SERVICE_CONTROL` 是 **SCM 自己**产生的错误码，不是 `RtlNtStatusToDosError` 的映射结果。出现它说明**控制请求在 SCM 层就被拒绝，根本没下发到内核**（否则应看到 `0xC0000010 / 0xC0000160` 之类内核错误的包装码）。
- SCM 的判据只有两条：服务登记项的类型/启动类型，以及它启动时算出的 `dwControlsAccepted`（`SERVICE_ACCEPT_STOP` 位）。驱动侧**没有任何接口**能告诉 SCM「我有卸载例程」，SCM 也不读 `DriverObject->DriverUnload`。这就是「粘性 NOT_STOPPABLE」的来源：该位在 `StartService` 时算一次并缓存，直到服务状态再变。
- 驱动侧证据：`DriverUnload` 存在（`0x16694`）；而绕开 SCM 的另一条路径（SYSTEM + `NtUnloadDriver`）返回 **`0xC0000061 = STATUS_PRIVILEGE_NOT_HELD`**，说明请求仍未走到 `0x16694`（该码由 `SeSinglePrivilegeCheck` 拒绝，比 DriverUnload 判定更早）。
- 全机唯一可用差分是 `OeNetLimit`：两者都有卸载例程（0x16694 / 0x12338），但 `OeNetLimit`（安装器写 `Start=2` 自动）`sc stop` **成功**，`easyusbflt`（DriverInstall.exe 安装后被 NSIS 改写为 `Start=1` 系统启动）**1052**。
- **推断（高置信）**：SCM 对 `SERVICE_BOOT_START(0)` / `SERVICE_SYSTEM_START(1)` 驱动不受理 STOP，只有 `AUTO_START(2)` / `DEMAND_START(3)` 才置 `SERVICE_ACCEPT_STOP`。复核：目标机 `sc qc easyusbflt` + `sc query easyusbflt`（看是否 `STOPPABLE`），再将 `Start` 改 3 并重启复测。

### A.3 目标串、IRP_MN_REMOVE_DEVICE 与 driver-unload 的分工

**那串名字不是「附加列表」，而是 USB 栈识别集合**，位于 `0x1136C`（`IRP_MJ_INTERNAL_DEVICE_CONTROL` 处理函数，体 `0x1136C–0x118C5`，1370 B）。它沿 `DeviceObject->DriverObject->DriverName` 逐层比对：

```
\DRIVER\hidusb      \Driver\usbhub      \Driver\usbccgp     \Driver\usbvideo
\Driver\DisplayLinkUsbPort  \Driver\MHIKEY10  \Driver\D12TEST  \Driver\usbprint
\Driver\UASPStor    \Driver\usbaudio    \Driver\ksthunk     \Driver\USBSTOR
\DRIVER\USBSTOR（大小写敏感比较）      \DRIVER\*USB*（FsRtlIsNameInExpression 通配）
```

证据：13 个字面量集中在 `0x12C00` 一带，唯一引用点 `0x11416`。特殊分支：USBSTOR 有 `DAT_000143C0 == 0` 前置条件 ⇒ **安全模式下 USBSTOR 不参与识别**；随后 `FUN_00012090` 做 `*USB*` 通配判定。

**真正的附加点是 `AddDevice 0x16008`**：只对 `\DRIVER\USBSTOR` 精确匹配或 `\DRIVER\*USB*` 通配匹配的设备生效（`IsWdmVersionAvailable(1,0x20)` 失败时取下层 `DeviceType`）→ `IoCreateDevice(0x54 扩展)` → `IoAttachDeviceToDeviceStack` → 继承 DO 位 → `IoInitializeRemoveLockEx("FilT")`。

| 事件 | 谁做 | 具体动作 |
|---|---|---|
| `IRP_MN_START_DEVICE`（分支 0） | PnP → `0x16244` | 下发下层；成功后状态 1；此前状态 ≠3 则调 `0x166C0` |
| **`0x166C0` 懒创建控制设备** | 仅 START_DEVICE 调用 | 快锁 `0x14460` + 引用计数 `0x143C4`；首次时 `WdmlibIoCreateDeviceSecure(\Device\EasyUsbflt, type 0x22, SDDL "D:P(A;;GA;;;SY)(A;;GA;;;BA)")`（串在 `0x18790`，用于 `0x16721`）+ `IoCreateSymbolicLink(\DosDevices\EasyUsbflt)`，置 `DO_BUFFERED_IO` |
| **`IRP_MN_REMOVE_DEVICE`（分支 2）** | PnP | `IoReleaseRemoveLockAndWaitEx` → 调整 `CurrentLocation` → 下发 → **引用计数 -1**；归零时删 `\DosDevices\EasyUsbflt` + `IoDeleteDevice(控制设备)`；随后 `IoDetachDevice` + `IoDeleteDevice(过滤设备)` |
| **`DriverUnload 0x16694`** | SCM/内核 | 仅 3 件事：`ExDeletePagedLookasideList(0x14340)`、`0x1225C` 释放设备名链表 `0x14418`、`0x1255C` 释放产品信息链表 `0x14428` |

> **若卸载时仍有 1 个目标设备挂着**：`0x16694` **不 detach、不删过滤设备、不删控制设备/符号链接**。内核不因残留 DO 而拒绝卸载，映像照样释放，于是 USB 栈里那层过滤 DO 的 MajorFunction 仍指向已释放的 `0x167FC / 0x1136C` ⇒ 该设备下一次 IRP（拔插、查询属性、IOCTL 0x220003）跳到野指针 → **0x7E/0x50/0xD6 蓝屏**。正确顺序是先让相关 USB 设备走 REMOVE_DEVICE（禁用/移除设备），再谈停驱动。

### A.4 结论

- **`sc stop`**：不可行，SCM 层 1052；根因是启动类型=系统启动，不是缺少卸载例程。
- **`sc delete`**：只把服务标为 delete-pending（实测再删 1072），注册表键重启后清除，**映像与已附加的过滤设备继续驻留**。
- **免重启停用**：**不可行**。只能「功能失效」——用 PnP 禁用/移除被过滤的 USB 设备族（触发 REMOVE_DEVICE 逐个摘掉过滤 DO，最终删掉 `\Device\EasyUsbflt`），或把 `Parameters\list` 白名单清空让 IOCTL 路径不再匹配（`0x11AAC` 读的就是它）。代码卸载必须重启。
- **风险**：任何绕过 SCM 的强停都会因 `0x16694` 不拆设备而留下悬空 DO。

---

## §B OeNetLimit.sys（WFP callout，**不是** NDIS LWF）

**身份**：x64 PE32+，44568 B，sha256 `25b75af685377d79f7b809964d5022273022cbc57d14cbbc774aaabcfb0d6046`，时间戳 `0x641E93AE`（2023-03-25）；x86 同名构建 `samples/di_flat/OeNetLimit.sys`（42520 B，`0x35054AD6…`，时间戳 `0x641E93CE`）。
**入口链**：AEP `0x18064` → `0x28064 entry` → **`DriverEntry = 0x117F0`**。

### B.0 与前序「已知事实」的核验差异（重要）

| 前序值 | 本样本实测 | 结论 |
|---|---|---|
| DriverEntry `0x19008` | `0x117F0` | ❌ 不可复现 |
| DriverUnload `0x16694` | `0x12338` | ❌ 不可复现（0x16694 实际是 **easyusbflt** 的卸载例程） |
| 「NDIS **LWF**」 | 导入表**无** `NdisFRegisterFilterDriver` 等，仅 `NdisAdvance/RetreatNetBufferDataStart` | ❌ 非 LWF，纯 WFP callout |
| sublayer GUID `ED6A516A-36D1-4881-BCF0-ACEB4C04C21C` | 同 | ✅ 字节一致（`0x161D0`） |
| callout GUID `…AD40/41/42`（3 个） | `…AD40/41/42/43`（**4 个**） | ⚠️ 少算 1 个 |
| 「卸载判断反向、2 个 callout 残留」 | 方向正确，但范围更大：**11 个注销槽全部反向 + 传 id=0** | ✅ 现象成立，机理更严重（§B.4） |

> `0x19008` 恰是 easyusbflt 的真 DriverEntry，`0x16694` 恰是其 DriverUnload——前序很可能串了两驱动的事实。本报告以本样本实测为准。

### B.1 DriverEntry（0x117F0）动作与每步失败返回

| # | 动作 | 失败返回 / 已存在时 |
|---|---|---|
| 0 | `DbgPrint("OE DriverEntry DriverObject %wZ")`；复制 RegistryPath；`ExAllocatePool(0,0x1FA0)` | 分配失败不致命 |
| 1 | `DriverObject == NULL` 判定 | `0xC0000001` |
| 2 | `MajorFunction[0]=[2]=[14]=[18]=0x11480`，`[14]=0x11B10`（DEVICE_CONTROL） | — |
| 3 | `IoCreateDevice(\Device\OeNetLimit, type 0x12, flags 0, ext 0)` | **返回码被丢弃**，仅判空指针。设备已存在 → `0xC0000035 (OBJECT_NAME_COLLISION)` 且出参 NULL ⇒ 走「CreateDevice failed」→ **`0xC0000001`** |
| 4 | 置 `DO_BUFFERED_IO`；`IoCreateSymbolicLink(\DosDevices\OeNetLimit)` | **返回码被丢弃**；链接已存在 → `0xC0000035`，**不影响加载**（只是新设备拿不到链接） |
| 5 | `ExAllocatePool(0,0x601C)` + `0x13B1C` 读 `%WINDIR%\WhiteProcessPath.txt` | 失败 **非致命**（释放、置 0、继续） |
| 6 | 内置白名单 `StormPlayer.exe / acad.exe / LMU.exe / SLDWORKS.exe` | — |
| 7 | **`InitWfp = 0x11CCC`** | 任一失败 ⇒ 统一 `0xC0000001` |
| 8 | `PsSetCreateProcessNotifyRoutine(FUN_00011730, 0)` | **原样上抛**该 NTSTATUS（`iVar5 = iVar2`）。重复注册同一例程一般仍成功（内核数组上限 64，满则 `0xC000009A`）⇒ 真正风险是第 9 步不执行 |
| 9 | **`DriverObject->DriverUnload = 0x12338`** | 仅在第 8 步成功后执行 ⇒ **第 8 步失败则驱动没有卸载例程**（次生不可停） |
| 10 | 回滚：`0x11F88`（WFP 拆除）、`0x11C6C`（删链接+设备）、释放白名单池/链表 | — |

**`InitWfp 0x11CCC` 内部序列**（汇编逐条核过；此处反编译器会截断为「只剩 FwpmEngineOpen0」）：

| 顺序 | 地址 | 调用 | 已存在/失败返回 | 致命? |
|---|---|---|---|---|
| 1 | `0x11D2B` | `FwpmEngineOpen0(NULL, RPC_C_AUTHN_WINNT(10), NULL, &session)` | BFE 未运行等 → `0xC0000001` | 是 |
| 2 | `0x11D71` | 检查 `DAT_00017120`（设备对象） | 空 → `0xC0000001` | 是 |
| 3 | `0x11DD0` | `FwpsCalloutRegister1(GUID **…AD42**, classify 0x1345C)` | 重复 GUID → `0xC0220009 (STATUS_FWP_ALREADY_EXISTS)` | **是（不容忍）** |
| 4 | `0x11E22` | `FwpsCalloutRegister1(GUID **…AD43**, 0x1352C)` | 同上 | **是** |
| — | `0x11D8F` | 若白名单计数（池+`0x5DC0`）== 0，**跳过 3/4** | — | — |
| 5 | `0x11E6A` | `FwpsCalloutRegister1(GUID **…AD40**, 0x12F84)` | 同上 | **是** |
| 6 | `0x11EB5` | `FwpsCalloutRegister1(GUID **…AD41**, 0x131D8)` | 同上 | **是** |
| 7 | `0x11ED6` | `0x1245C WfpAddCallouts`：4×`FwpmCalloutAdd0` | `0xC0220009` **显式容忍**（比较 `-0x3FDDFFF7`） | 否 |
| 8 | `0x11F33` | `FwpmSubLayerAdd0(GUID ED6A516A-…-C21C, weight 0xFFFF, name 0x14C40)` | 重复 → `0xC0220009` | **是（`0x11F3C` 分支直接返回 `0xC0000001`）** |
| 9 | `0x11F4C` | `0x126D8 WfpAddFilters`（`FwpmFilterAdd0`，layer key 如 `0x497E21CDC86FD1BF` / `0x585C885C4217BBA0`） | `0xC0220009` 容忍 | 否 |

> 注册包装是 `0x123B0`：`FWPS_CALLOUT1{flags, calloutKey, classifyFn, notifyFn, flowDeleteFn}`，GUID 取自 `0x16200/0x16210/0x161E0/0x161F0`（`…AD42/…AD43/…AD40/…AD41`）。失败仅 `DbgPrint("WfpRegisterCalloutImple FwpsCalloutRegister failed:%d")`，状态原样留在 EAX（推断：`0x13EA0 __security_check_cookie` 不改 EAX），由 `InitWfp` 的 `CMP EAX,0 / JZ` 消费。

### B.2 ★ OeNetLimit 二次加载失败决策树

**结论先行：`0xC0000034 (STATUS_OBJECT_NAME_NOT_FOUND)` → SCM「错误 2」不可能由本驱动 DriverEntry 产生。**
本驱动失败路径只有两种返回值：`0xC0000001`（InitWfp/设备创建任意失败）与 `PsSetCreateProcessNotifyRoutine` 的原始状态。前者映射 **Win32 31 (ERROR_GEN_FAILURE)**；后者不会是 OBJECT_NAME_NOT_FOUND。

| 第 N 次 | 阶段 | 命中条件 | 内核返回 | `sc start` 表现 |
|---|---|---|---|---|
| 第 1 次 | 全部 | 全新 | `STATUS_SUCCESS` | 成功；设备+链接建立、WFP 会话打开 |
| 第 2 次（原服务名） | **加载器/服务解析（DriverEntry 之前）** | `ImagePath` 指向的 .sys 不在原路径，或 `…\Services\OeNetLimit` 键不可解析 | `0xC0000034` | **错误 2** ← 实测 |
| 第 2 次（改名映像 + 新服务） | DriverEntry → InitWfp 3/4/5/6 步 | 旧 callout GUID 仍注册 | `0xC0220009` → 折叠为 `0xC0000001` | **错误 31** ← 实测 |
| 第 2 次（sublayer 未删净） | InitWfp 第 8 步 | `FwpmSubLayerAdd0` 撞已有键 | 同上 → `0xC0000001` | 31 |
| 任意次（BFE 被停） | InitWfp 第 1 步 | `FwpmEngineOpen0` 失败 | `0xC0000001` | 31 |
| 任意次（设备名残留） | DriverEntry 第 3 步 | 设备名冲突（出参 NULL） | `0xC0000001` | 31 |

**为什么「sublayer 已清 0 但 2 个 callout 仍在」会阻断二次注册**：

1. `FwpmSubLayerAdd0` 与 `FwpsCalloutRegister1` 是**两套命名空间**。sublayer 是引擎内 ACL 分组对象，`0x11F88` 里 `FwpmSubLayerDeleteByKey0` 是**无条件调用**（`0x120FE / 0x12105`），所以它确实被删净（实测 3→0）。sublayer 归零**不代表** callout 注册表归零。
2. `FwpsCalloutRegister1` 把 GUID 登记进 BFE 的**全局 callout 注册表**（按设备对象/provider 归属），只由 `FwpsCalloutUnregisterById` 结束。本驱动注销循环因**判断反向 + 传 id=0** 从不执行（§B.4），于是 `…AD40/…AD41`（白名单为空时仅这 2 个）永久留在表里。
3. 二次加载时 `FwpsCalloutRegister1` 对同一 GUID 返回 `0xC0220009`，而**只有 `FwpmCalloutAdd0` / `FwpmFilterAdd0` 容忍该码**（硬编码比较 `-0x3FDDFFF7`），callout 注册不容忍 ⇒ `InitWfp` 立即返回 `0xC0000001` ⇒ DriverEntry 失败 ⇒ SCM 31。
4. 因此重载失败是**驱动自己上次卸载不彻底造成的自锁**，与 sublayer 无关；手工删 sublayer 不会让重载成功，必须清掉 callout 注册（可靠手段只有重启/BFE 重启）。

**关于实测「错误 2」的最可能解释（推断，但被差分实验强力支持）**：后续测试把映像改名后能进 DriverEntry 并得到 31，说明「错误 2」那次连 DriverEntry 都没进——是 `NtLoadDriver` / SCM 在解析 `ImagePath`（或服务键）时返回 `0xC0000034`。常见成因：.sys 被改名/删除/隔离，或 `sc delete` 后重建时 `ImagePath` 写错（缺 `\SystemRoot\System32\drivers\` 前缀或指向不存在目录）。**校验**：`sc qc OeNetLimit` 取 `BINARY_PATH_NAME` 再 `dir` 该路径；若一致仍报 2，则在 DriverEntry 首行观察 `DbgPrint` 是否出现即可判定分界。

### B.3 注册的对象名与停止后的残留

| 类别 | 具体对象 | 停止后 |
|---|---|---|
| 设备 | `\Device\OeNetLimit`（type 0x12 = `FILE_DEVICE_NETWORK`，`DO_BUFFERED_IO`） | `0x11C6C` 删除 ✅ |
| 符号链接 | `\DosDevices\OeNetLimit`（无 SDDL，默认 DACL） | `0x11C6C` 删除 ✅ |
| WFP 引擎会话 | `FwpmEngineOpen0(NULL, WINNT, NULL, …)` = **动态会话，无名字** | `FwpmEngineClose0` ✅（会话内 Add 的对象随之消失） |
| WFP sublayer | 键 GUID `ED6A516A-36D1-4881-BCF0-ACEB4C04C21C` | `FwpmSubLayerDeleteByKey0` ✅（实测 3→0） |
| WFP callout（注册） | `D969FC67-6FB2-4504-91CE-A97C3C32AD40/41/42/43` | **残留 ❌**（§B.4） |
| WFP callout（对象） | 同 4 个 GUID，名 `WfpSampleInboundIPV4CalloutName` / `…Outbound…` / `…AleResourceAssignment…` / `…AleResourceRelease…`（照抄 WFP 示例） | 随会话关闭消失 ⚠️ |
| WFP filters | 多个，layer key `0x497E21CDC86FD1BF`、`0x585C885C4217BBA0` 等 | filter 循环判断**正确**（`!=0`）✅ |
| 进程回调 | `PsSetCreateProcessNotifyRoutine(FUN_00011730)` | `0x12338` 以 `remove=1` 注销 ✅ |
| NDIS | **无**（未注册 LWF/协议/小端口） | — |

> 白名单文件 `%WINDIR%\WhiteProcessPath.txt` 由用户态 `ManagerWhtProcPath.exe` 维护，驱动只读；文件缺失**不阻塞加载**，但会跳过 3/4 步注册——这正是「残留 2 个」而非 4 个的原因（推断，与实测计数吻合）。

### B.4 DriverUnload（0x12338）清理清单与漏项

```
0x12338: FUN_00011F88()             ; WFP 拆除（见下）
         FUN_00011C6C()             ; IoDeleteSymbolicLink(\DosDevices\OeNetLimit) + IoDeleteDevice
         if (0x26718) ExFreePoolWithTag(白名单池)
         PsSetCreateProcessNotifyRoutine(FUN_00011730, 1)   ; remove = TRUE ✅
         while (白名单链表非空) 摘链 + 释放 ✅
```

`0x11F88` 内部：11 个 filter 删除 → `FwpmSubLayerDeleteByKey0` → 11 个 `FwpmCalloutDeleteById0` → 11 个 `FwpsCalloutUnregisterById0` → `FwpmEngineClose0`。

**两处反向判断（指令级证据）**：

| 位置 | 字节 | 指令 | 应有语义 | 实际语义 |
|---|---|---|---|---|
| `0x1211A–0x12129`（第 1 个 `FwpmCalloutDeleteById0`，另 10 处同构） | `39 1D 08 50 00 00` | `CMP dword ptr [0x17128],EBX` + `JNZ 0x1212F` | id≠0 用**该 id** 删除 | id≠0 **跳过**；仅 id==0 进入，且 `XOR EDX,EDX` **传 id=0** |
| `0x1222B–0x1223A`（第 1 个 `FwpsCalloutUnregisterById0`，另 10 处同构） | 同形态 | `CMP [0x171A8],EBX` + `JNZ 0x12240` | id≠0 注销该 id | 同样跳过 + `XOR ECX,ECX` 传 0 |

对照：同函数 **filter** 循环写作 `MOV RDX,[0x17150]; CMP RDX,RBX; JZ skip; CALL`（`0x11FA0–0x11FB1`）——极性正确且传真实 id。**同一函数内 filter 用 `!=`、callout 用 `==`**，排除反编译假象，是真实源码级反向判断（把 `if (id) delete(id)` 写成 `if (!id) delete(0)`）。

**漏项清单**：
1. **所有 callout 注销都不执行**（上述 2 处 ×11 槽）⇒ GUID `…AD40/41(/42/43)` 永久残留。
2. `FwpmCalloutDeleteById0` 同样不执行（对象靠会话关闭兜底，非显式清理）。
3. 未复位 `MajorFunction`；未清 `DAT_000171E0` 之外的策略态（无害）。
4. 若 DriverEntry 第 8 步失败，`DriverUnload` 从未赋值 ⇒ 该次加载**连卸载入口都没有**（次生风险）。
5. `IoCreateDevice` / `IoCreateSymbolicLink` 返回码在 DriverEntry 被丢弃，链接冲突被静默忽略。

### B.5 能否免重启恢复网络管控 / 最小可行替代

- **不能靠重载驱动恢复**：二次加载必卡 `FwpsCalloutRegister1`（§B.2）。且 `sc stop` 会把策略态一起丢掉（`0x171E0` 的 0xF534 字节 SpeedControl 结构、`0x26720` 的 0x324 字节规则表），重启后仍需用户态重新下发。
- **可行点 1（推荐）：不停驱动，只用 IOCTL 关管控。** `IRP_MJ_DEVICE_CONTROL`（`0x11B10`）接受 `IOCTL_SET_SpeedControl = 0x122048`，输入长度必须 `0xF534`；把 `disableInternet` / `disableNet` 两字节置 0 即触发 `memset(0x26720, 0, 0x324)`（清空规则表），`DbgPrint("OE_NET IOCTL_SET_SpeedControl disableInternet:%d disableNet:%d isDownLimit:%d")` 可作验证；配 `IOCTL_GET_SpeedControl = 0x122044` 回读确认。**完全不需要卸载驱动**，是免重启恢复网络的最小改动。
- **可行点 2（只 invoke 卸载例程里清 callout 的部分）：不可行。** `0x11F88` 是驱动内部函数，未通过 IOCTL 暴露；且其 callout 分支本身是坏的，即便被调用也不注销。用户态也无法代劳——`FwpsCalloutUnregisterById` 只能在驱动设备对象上下文调用。
- **可行点 3（先删 sublayer 再重载）：无效。** sublayer 与 callout 注册表是两套命名空间（§B.2 第 1 点）；实测 sublayer 已归零仍失败即证。
- **真要重载**：只能重启（清 BFE 的 callout 注册表），或先修驱动（两处 `JNZ` 改 `JZ`，并把 `XOR EDX,EDX` / `XOR ECX,ECX` 改为载入槽内真实 id）。后者是字节级小补丁 + 重新签名。

---


## §C mtpcpt.sys / mtdrpt.sys（反杀组件）

### C.1 卸载入口

| 驱动 | DriverEntry | DriverUnload | 证据 |
|---|---|---|---|
| `mtpcpt.sys`（服务 `ssdtTookit`） | `0x140001450` | **有：`0x140001700`** | `0x140001450` 内 `*(code**)(param_1+0x68)=FUN_140001700` |
| `mtdrpt.sys`（服务 `mmcprotect`） | `0x140006000` | **无 DriverUnload**；有 minifilter 的 `FilterUnloadCallback = 0x140005000` | `0x140006000` 全函数无 `[RCX+0x68]` 写；`FLT_REGISTRATION @0x140002180`：Size=0x68、Version=0x202、OperationRegistration=`0x140002120`、**FilterUnloadCallback=`0x140005000`** |

`mtpcpt` 初始化：`\Device\mtpcpt`（type 0x22、**独占**、0x10 扩展）+ `\??\mtpcpt_link`、`DO_BUFFERED_IO`；`ObRegisterCallbacks(version=ObGetFilterVersion(), PsProcessType, operations=0x3 (HANDLE_CREATE|HANDLE_DUPLICATE), preOp=0x140001350)`；失败只 `IoDeleteDevice`（**不删已建链接**，错误路径残留）。
`mtdrpt` 初始化：`FltRegisterFilter` → `FltStartFiltering` → `FltBuildDefaultSecurityDescriptor(0x1F0001)` → `FltCreateCommunicationPort("\MmcProtectPort")`；任一步失败都 `FltUnregisterFilter`。

### C.2 sc stop 实际结果与残留

- **`sc stop ssdtTookit`（mtpcpt）**：服务由 AntiHelper.dll 以 `SERVICE_DEMAND_START` 建立 ⇒ SCM 下发 STOP；卸载例程完整——`ObUnRegisterCallbacks(0x140003F68)` → 从设备扩展取回链接串 → `IoDeleteSymbolicLink` → `IoDeleteDevice`。**预期成功、无残留**。变数：设备是独占的，若保护进程仍持 `\??\mtpcpt_link` 句柄，`IoDeleteDevice` 会因引用未清而延后释放。8 槽 PID 表 `0x140003098`（`0x22A400` 增 / `0x22A404` 删）**全程无锁**（推断：并发下发有竞态与越界风险，槽数硬编码 8）。
- **`sc stop mmcprotect`（mtdrpt）**：`DriverObject->DriverUnload == NULL` ⇒ `NtUnloadDriver` 返回 **`STATUS_INVALID_DEVICE_REQUEST (0xC0000010)`**，服务保持 RUNNING；SCM 侧表现为 1052/1054。**残留**：minifilter 仍在 FltMgr 过滤器链表、实例仍挂各卷、通信端口 `\MmcProtectPort` 仍可被 `FilterConnectCommunicationPort` 连上。

### C.3 fltmc unload 与文件删除

- **`fltmc unload mmcprotect`**：走 FltMgr 的 filter-unload → `0x140005000`：`FltCloseCommunicationPort(0x140003258)` → `FltUnregisterFilter(0x140003260)`。这条路径**能让过滤行为停止**（各卷解绑、端口关闭），是免重启去活的可行手段；但映像是否连带释放取决于 FltMgr 是否替驱动完成 image unload（`DriverObject->DriverUnload` 为空）——**推断：映像仍驻留**，因为没有代码把它写进 `+0x68`。
- **`mtdrpt.sys` 能否删除**：映像若仍被映射，`del` / `rename` 会被 `STATUS_SHARING_VIOLATION`（Win32 32）拒绝；`fltmc unload` 后若 `fltmc filters` 已无该过滤器，可再试删除，**删除是否成功就是「映像是否真卸了」的判据**（建议实测）。
- altitude `370160` **不在**驱动二进制内（`search_strings "370160"` 无命中）⇒ 来自安装 INF/注册表 `Instances\"mmcprotect Instance"`，属安装配置，与能否停止无关。

### C.4 结论：能否免重启停掉反杀

- `ssdtTookit`（进程/句柄保护）：**能**。demand-start + 完整 DriverUnload，`sc stop` 即让 `ObRegisterCallbacks` 注销，句柄打开/复制不再被拦。代价：AntiHelper.dll 下次被加载会再次 `StartServiceW` 拉起（前序已证实其 DllMain 显式启动）。
- `mmcprotect`（目录保护）：**部分能**。`fltmc unload` 可让目录保护失效（实际可用的免重启手段）；`sc stop` 必然失败；要真正腾空映像、删除 .sys 仍需重启。
- 通用提醒：两者都由 `MMPC.exe / AntiHelper.dll` 现拉现起，单纯停服务而不阻断拉起方（`OE_MMPC` 服务 / AntiHelper 加载点）会在秒级内被恢复。

---

## §D npf.sys / tdifilter.sys（x86 遗留，简答）

**npf.sys**（Npcap/WinPcap 内核，PE32，46264 B，sha256 `cd2630e6ddbeecbc…`）
- `DriverEntry = 0x1146C`（AEP `0x15F05` 先做 cookie）：`PsGetVersion` 选版本常量（5.0 → 0x480，否则 0x80）→ `NdisRegisterProtocol("PacketDriver", …)`（15 个 Ndis* 回调）→ 成功后写 `[DriverObject+0x34]=0x10B36`（**DriverUnload**）与 `+0x38/+0x40/+0x44/+0x48/+0x70/+0x80` = CREATE/CLOSE/READ/WRITE/DEVICE_CONTROL/CLEANUP，随后按注册表枚举接口逐个建 `\Device\NPF_{GUID}` + 链接。
- **有 Unload（`0x10B36`）**：遍历设备链逐个 `IoDeleteSymbolicLink` + `IoDeleteDevice`，再 `NdisDeregisterProtocol` + 释放接口表。
- `sc stop npf`：**预期成功**（demand-start 协议驱动 + 卸载例程完整），可反复 stop/start。风险：卸载瞬间仍有抓包句柄时，读取中的 MDL/事件失效（0x50 / BAD_POOL_CALLER 面）。

**tdifilter.sys**（TDI 过滤，PE32，28856 B，sha256 `a83a5c637aaeeafa…`）
- `DriverEntry = 0x115AE`：建 3 个设备 `\Device\TdiFltDev / TcpFltDev / UdpFltDev` + 链接 `\??\tdifilter`；`PsSetCreateProcessNotifyRoutine(FUN_00010778, 0)`（失败即返回该状态）；`MajorFunction[0..0x1A]=0x10E16`，其中 CREATE=`0x1110E`、CLOSE/CLEANUP=`0x112B8`、DEVICE_CONTROL=`0x113DC`；启动期 `IoAttachDeviceToDeviceStackSafe` 挂到 Tcp/Udp 栈并 `PsCreateSystemThread` 起工作线程。
- **无 Unload**：`[DriverObject+0x34]` 从未写（对照 npf 同偏移有写）。
- `sc stop tdifilter`：**失败**（`0xC0000010`）⇒ 服务保持 RUNNING，只能重启。风险最高：三设备 + 两条已 attach 的设备栈 + 进程回调 + 系统线程全部无拆除路径，强停立刻留下悬空 DeviceObject。

---

## §E 与用户态接口

| 驱动 | 设备 / 端口 | 控制码（实测） | 数据约定 |
|---|---|---|---|
| `easyusbflt` | `\Device\EasyUsbflt` + `\DosDevices\EasyUsbflt`（**按需创建**：只有 `IRP_MN_START_DEVICE` 触发 `0x166C0` 才出现；SDDL `D:P(A;;GA;;;SY)(A;;GA;;;BA)`，`DO_BUFFERED_IO`） | 控制设备分支（扩展首 DWORD == 2）一律直接完成；过滤设备走 `IRP_MJ_INTERNAL_DEVICE_CONTROL` 的内部码 **0x220003** 做 USB 栈识别 | 无公开 IOCTL；`0x16694` 卸载前不清设备 |
| `OeNetLimit` | `\Device\OeNetLimit` + `\DosDevices\OeNetLimit`（`DO_BUFFERED_IO`，type 0x12） | `IOCTL_GET_SpeedControl = 0x122044`（输入长度须 0xF534，回填 0xF534 字节）；`IOCTL_SET_SpeedControl = 0x122048` | 结构体 `0xF534` 字节；`disableInternet / disableNet / isDownLimit` 位于 `0x171E0+`；置位时 `memset(0x26720,0,0x324)` |
| `mtpcpt` | `\Device\mtpcpt` + `\??\mtpcpt_link`（**独占**，`DO_BUFFERED_IO`） | `0x22A400` = 加 PID（输入 4 字节）；`0x22A404` = 删 PID；其他码返回 `0xC000000D` | 8 槽表 `0x140003098`，满则丢弃 |
| `mtdrpt` | 无设备；minifilter 通信端口 `\MmcProtectPort`（`FltCreateCommunicationPort`，MaxConnections=1） | message 由 `0x140001800 / 0x140001840 / 0x140001870` 三个回调处理 | 未见明文协议结构 |
| `npf` | 每接口一个 `\Device\NPF_{GUID}` + `\DosDevices\NPF_{GUID}` | WinPcap/Npcap 标准 IOCTL 族（未展开） | packet 池 + 事件 + MDL 环形缓冲 |
| `tdifilter` | `\Device\TdiFltDev`（+`\??\tdifilter`）、`\Device\TcpFltDev`、`\Device\UdpFltDev` | CREATE/CLOSE/CLEANUP + DEVICE_CONTROL `0x113DC` | 未见明文协议结构 |

---

## §F 残余未知

1. `easyusbflt` 的**安装方式**未能从样本内确认：驱动有 `AddDevice`，但样本里没有它的 INF；若只被 `easyusbinstall.exe` 建成裸服务（无 INF / 无 `UpperFilters`），PnP 永不会调 `AddDevice`，`\Device\EasyUsbflt` 也就永不出现。需在目标机核 `HKLM\SYSTEM\CurrentControlSet\Control\Class\{…}\UpperFilters` 与 `sc qc easyusbflt` 的 `SERVICE_START_NAME`。
2. **SCM 拒绝 STOP 的精确规则**（boot/system-start 不受理 STOP）属 Windows 语义推断，样本内无法证明；需目标机 `sc query` 的 `STOPPABLE` 位 + 改 `Start` 后复测钉死。
3. `OeNetLimit` 实测「WFP 计数 4→2」的精确构成：静态显示注册 4 个 GUID、注销 0 个；按代码只有当白名单为空时才注册 2 个。若目标机 `WhiteProcessPath.txt` 为空则残 2 与实测一致，否则应为 4。需 `netsh wfp show state` 复核。
4. `mtdrpt` 在 `fltmc unload` 之后映像是否真正释放（`DriverObject->DriverUnload` 为空）取决于 `fltmgr.sys` 内部，本会话未分析。
5. `mtpcpt` 的 `[DriverExtension+0x68] |= 0x20`（`0x1400014E0` 附近）语义不明——该偏移超出 `DRIVER_EXTENSION` 常规大小，可能是编译器把别的全局折叠到同一表达式；标为未解释。
6. `easyusbflt` 的 `ExAllocatePool(0,0x1FA0)` 返回值未检查（`0x1905E` 后），低内存空指针路径未评估。
7. `npf` 的具体 IOCTL 语义、`tdifilter` 的 `0x113DC` 载荷布局未展开（按任务要求「简答」）。

---

### 附：一次性证据地址速查

- easyusbflt：`0x19008` DriverEntry；`0x1925E/0x1926C` PNP；`0x19265/0x1928A` AddDevice；`0x1928E/0x1929C` DriverUnload；`0x1136C`（体 `0x1136C–0x118C5`）内部 IOCTL/USB 栈识别；`0x11416` 表首引用；`0x16008` AddDevice 体；`0x16244` PnP 派发；`0x16694` 卸载；`0x166C0` 控制设备创建；`0x18730/0x18760/0x18790` 设备名/链接/SDDL。
- OeNetLimit：`0x117F0` DriverEntry；`0x11CCC` InitWfp；`0x11B10` IOCTL；`0x11F88` WFP 拆除；`0x11C6C` 设备拆除；`0x12338` DriverUnload；`0x123B0` callout 注册包装；`0x1245C` WfpAddCallouts；`0x126D8` WfpAddFilters；`0x1211A/0x12120/0x12122` 与 `0x1222B/0x12231/0x12233` 反向判断；GUID `0x161D0`（sublayer）、`0x16200/0x16210/0x161E0/0x161F0`（callouts）。
- mtpcpt：`0x140001450` DriverEntry；`0x140001700` Unload；`0x140001810` IOCTL；`0x140003098` PID 表；字符串 `0x140001E20/0x140001E40`。
- mtdrpt：`0x140006000` DriverEntry；`0x140005000` FilterUnloadCallback；`0x140002180` FLT_REGISTRATION；`0x140003258/0x140003260` 端口/过滤器句柄。
- npf：`0x1146C` DriverEntry；`0x10B36` Unload（`[+0x34]`）。
- tdifilter：`0x115AE` DriverEntry；`[+0x34]` 无写入。


---

## §E（续）免重启停用点（追加问题 1–3）

> 现场约束：**绝对不能重启** ⇒ 只能「驱动留着、管控失效」。本节先落骨架，证据补充中；已确证项与待取证项分别标注。

### E.1 easyusbflt 的用户态停用开关

- **已确证**：`IRP_MJ_DEVICE_CONTROL`（MajorFunction[14]，DriverEntry `0x1925B` 之后的统一桩 `0x167FC`）与 CREATE/CLOSE/CLEANUP 共用 `0x167FC`。其分派逻辑：设备扩展首 DWORD == 1（过滤设备）→ 转 `0x11C98` 直通；否则当扩展[1] == 0 且 IRP minor == 0x0E 时进入 **IOCTL 处理体 `0x169CC`**，其余返回 `0xC00000B6`（STATUS_INVALID_DEVICE_REQUEST）。
- **已确证**：设备名 `\Device\EasyUsbflt`、符号链接 `\DosDevices\EasyUsbflt`、SDDL `D:P(A;;GA;;;SY)(A;;GA;;;BA)` ⇒ **SYSTEM 与内置 Administrators 有 GA（可打开）**，普通用户不可。
- 【待取证】`0x169CC` 内的全部 IOCTL 码、功能码/访问位/METHOD、输入结构与语义；是否存在「关闭 USB 管控 / 放行全部设备」的码。

### E.2 OeNetLimit 的 IOCTL_SET_SpeedControl 结构布局

- **已确证**：`IOCTL_SET_SpeedControl = 0x122048` 输入长度必须 `0xF534`，整体 `memcpy` 到 `0x171E0`；已知字段：`+0x02` = isDownLimit、`+0x3F` 与 `+0x40` = 两个 disable 开关（`DbgPrint` 参数顺序为 disableInternet、disableNet），二者任一非 0 即 `memset(0x26720, 0, 0x324)`。
- **已确证**：链接名 `\DosDevices\OeNetLimit`；`IoCreateDevice` 未指定 SDDL ⇒ 默认 DACL（SYSTEM/Administrators）。
- 【待取证】`0x00–0xF533` 的完整字段图（含规则数组起始偏移、条数上限、单条大小）；`0x122048` 的访问位（是否需要 FILE_WRITE_ACCESS）；「两字段置 0 ⇒ 不限速/不断网」的语义确认与可构造字节模板。

### E.3 mtpcpt / mtdrpt：只停服务能维持多久

- 【待取证】`AntiHelper.dll` 的 `DllMain` 是否建线程/定时器；`MMPC.exe`（服务 `OE_MMPC`）是否存在周期性 `StartService` / 重装（判据：`CreateThread`/`SetTimer`/`NtSetTimer`/`WaitForSingleObject` 循环 + 服务相关字符串的引用点）。给出「有/无周期性重装」的静态判据与维持时长估计。


### E.1 结论（已取证）— easyusbflt 的停用开关

**处理链**：`MajorFunction[14] = 0x167FC`（CREATE/CLOSE/CLEANUP 共用）。该函数内：设备扩展首 DWORD == 1（过滤设备）→ 转 `0x11C98` 直通；否则当扩展[1] == 0 且 IRP minor == 0x0E 时进入 **IOCTL 体 `0x169CC`**，其余返回 `0xC00000B6`。

**IOCTL 族**（全部 DeviceType = **0x9C41**（自定义）、Access = **0**（FILE_ANY_ACCESS）、Method = **0**（METHOD_BUFFERED）、Function 0x901 至 0x907 连续）：

| IOCTL | Fn | 语义 | 证据 |
|---|---|---|---|
| `0x9C412404` | 0x901 | **加白名单**：输入按宽字符串处理（inlen），`RtlUnicodeStringToAnsiString` 后 `0x118CC` 入链（先清空再插入） | `0x169CC` 首分支 |
| `0x9C412408` | 0x902 | **读白名单**：输出文本，`Information` = 实际长度 | 第二分支 |
| `0x9C41240C` | 0x903 | **清空全部白名单**（`DbgPrint("Del ALL White Entry!")`） | 第三分支 |
| **`0x9C412410`** | 0x904 | **`DAT_00014420 = 0` ⇒ 关闭管控、放行全部 USB** ← **停用开关** | `0x16AAB` |
| `0x9C412414` | 0x905 | 置 1 ⇒ 开启管控（禁止未放行设备） | `0x16B15` |
| `0x9C412418` | 0x906 | 产品信息查询：输入 8 字节头 + 数据，回填 count/pid | 第六分支 |
| `0x9C41241C` | 0x907 | 回读开关：输出 4 字节 = 当前 `0x14420` | `0x16B24` |

**语义证据（关键）**：`0x1136C` 尾部

```
if ((cVar11 == 0) && (DAT_00014420 != 0)) {     // 非放行设备 且 管控开启
    DbgPrint("URB: mydev=%p, lowerdev=%p, urbfunc=%p  Forbid!!!!!!!\n", ...);
    status = 0xC0000001;  ext[0x14] = 1;  *(u32*)(urb+4) = 0x80000700;  return 0xC0000001;
}
```

⇒ **1 = 管控生效（Forbid），0 = 不拦截**。旁证：DriverEntry 在安全模式下把该标志强制置 1（fail-closed）。

**访问控制**：设备 SDDL `D:P(A;;GA;;;SY)(A;;GA;;;BA)` ⇒ SYSTEM 与内置 Administrators 拥有 GA（可打开、可下发）。更关键的是 `FUN_000125C0`（打印 `OEDRV_IsPassProcess` 的那个"进程校验"）**函数体只有 `return 1;`** ⇒ 校验是空壳，**管理员进程即可直接下发，无需在白名单内**。

**唯一前提**：控制设备按需创建（只有 `IRP_MN_START_DEVICE` 触发 `0x166C0` 才建 `\Device\EasyUsbflt`）。若当前没有受管 USB 设备在跑，`\\.\EasyUsbflt` 打不开——需先接入/启用一个被过滤设备。

**结论**：**存在用户态停用开关**：`DeviceIoControl(h, 0x9C412410, NULL, 0, NULL, 0, &ret, NULL)` 即关闭 USB 管控，**驱动继续驻留、无需重启**；`0x9C412414` 可随时恢复。


### E.2 结论（已取证）— OeNetLimit 的 0xF534 结构

**整体布局**（`0x171E0` 起 0xF534 = 62772 字节，SET 时整块 `memcpy` 进来）：

| 偏移 | 大小 | 内容 |
|---|---|---|
| `+0x000..+0x532` | 0x533 | 头部标量区；已定位 `+0x02` = **isDownLimit**（byte）、`+0x3F` = **disableInternet**（byte）、`+0x40` = **disableNet**（byte） |
| `+0x533..+0x7D32` | 0x7800 | **表 B**：120 槽 × **0x100** 字节的 NUL 结尾字符串（基址 `0x17713`） |
| `+0x7D33..+0xF532` | 0x7800 | **表 A**：120 槽 × 0x100 字节（基址 `0x1EF13`） |
| `+0xF533` | 1 | 末尾字节 |

算术自洽：`0x533 + 0x7800 + 0x7800 + 1 = 0xF534`。**条数上限 120**（`0x12BE8` / `0x12B3C` 的循环上限 `0x77`），**每条 0x100 字节**，首字节 0 表示表结束，首字符 `*` 表示 `strstr` 通配。

**语义（重要修正）**：这两个字段不是总开关，而是**选表开关**：
- 二者均为 0 ⇒ 走 **表 A**（`0x12BE8`），命中即 **DROP**（`DbgPrint("OE Wfp_Sample_Inbound_IPV4_ClassifyFn_V4 OP_DROP")`）；
- 任一非 0 ⇒ 走 **表 B**（`0x12B3C`），命中后调 `0x11030`（限速/标记路径）；且 SET 时 `memset(0x26720, 0, 0x324)` 清规则缓存。

⇒ **「把这两个字段置 0 就等于不限速/不断网」不成立**（置 0 反而启用表 A 的 DROP 判定）。真正的「无管控」状态是**整块 0xF534 全 0**：switches = 0 且表 A 首字节 0 ⇒ `0x12BE8` 立即返回 0，不 DROP，表 B 不参与；但仍有 `0x111AC` 的二级判定未展开（**推断**：全 0 是"无规则"状态，不等价于物理上不可能限速）。

**可直接构造的模板**：

```
; 最小"清空规则"载荷：62772 字节全 0
python: open("speed.bin","wb").write(b"\x00" * 0xF534)
Win32:  h = CreateFileA("\\\\.\\OeNetLimit", GENERIC_READ|GENERIC_WRITE, 0, 0, OPEN_EXISTING, 0, 0);
        DeviceIoControl(h, 0x122048, speed.bin, 0xF534, NULL, 0, &ret, NULL);   // SET
        DeviceIoControl(h, 0x122044, NULL, 0, out, 0xF534, &ret, NULL);         // GET 回读
        期望: 两次调用均成功, GET 的 Information == 0xF534
```

只想让表 A 不再 DROP：把 `+0x7D33` 置 0（等价空表）；想保留表内容仅切开关：把 `+0x3F` / `+0x40` 置同一非 0 值并清空表 B（`+0x533` 起首字节 0）。

**访问位与名字**：`0x122048` = DeviceType **0x22（FILE_DEVICE_UNKNOWN）**、Function **0x812**、Method **0**（BUFFERED）、Access **0**（FILE_ANY_ACCESS）；`0x122044` 为同族 Function 0x811。设备 `\Device\OeNetLimit` / 链接 `\DosDevices\OeNetLimit` ⇒ 用户态路径 **`\\.\OeNetLimit`**；`IoCreateDevice` 未传 SDDL ⇒ 采用创建者（SYSTEM）默认 DACL，管理员可写（**推断**）。

**前提**：驱动必须已加载、设备存在。现场 `\??\GLOBALROOT\Device\OeNetLimit` 打不开（err 2）正说明当时驱动未加载，此方案也随之不可用。


### E.3 结论（已取证）— mtpcpt / mtdrpt：只停服务能维持多久

- **AntiHelper.dll（x86，44032 B）**：`DllMain = 0x100066D0`（`reason==1` → `0x10004280`；`reason==0` → `0x10004440`）。`0x10004280`：按位数选 `x86\mtpcpt.sys` / `x64\mtpcpt.sys` → `FUN_10006930("ssdtTookit", path)`，成功即 `0x100071C0` 启动；再装 `mtdrpt.sys`（altitude `370160`）→ `FUN_100069D0("mmcprotect", …)` → 同样启动。`0x100071C0` = `OpenSCManagerW → OpenServiceW → QueryServiceStatusEx`；STOPPED(1) 才 `StartServiceW`，START_PENDING(3) 则 `Sleep(2000)` 轮询，RUNNING(4) 走 `ControlService(STOP)` 分支。
- **无自愈线程（强判据）**：AntiHelper 的导入里**没有** `CreateThread` / `_beginthread` / `SetTimer` / `CreateWaitableTimer` / `RegisterWait`；全 DLL 未导入线程或定时器 API ⇒ **DLL 自身不会周期性重装**，每次重装只能由外部重新加载 DLL 触发。
- **MMPC.exe（x86）**：只含 `AntiHelper.dll`（`0x46BF00`）与导出名 `AddProcessPid`（`0x46BEF0`）/ `DelProcessPid`（`0x46BF20`），**没有** `ssdtTookit` / `mmcprotect` 字符串 ⇒ 它不直接建服务，只经 DLL 的 DllMain 间接安装。4 个一次性包装 `0x437A40`（AddProcessPid）/ `0x437F80`（DelProcessPid）/ `0x43A9F0` / `0x43AE20` = `LoadLibrary + GetProcAddress + 调用`；`0x437A40` 全函数**未见 FreeLibrary** ⇒ 引用计数保持 ≥1，**DllMain 每个 MMPC 进程只执行一次**。4 个包装的调用者全是命令处理路径（`0x436910` / `0x437D10` / `0x438B70` / `0x43A7B0`），**未见任何定时器回调指向它们**。
- **判据汇总**：**无固定周期重装**（DLL 无线程/定时器 API；MMPC 的 `CreateWaitableTimerW / SetWaitableTimer / _beginthreadex` 用于其它业务，未与 AntiHelper 加载绑定）；**有按需重装**（MMPC 进程重新加载 DLL 即触发 DllMain）。
- **因此维持时长 ≈ MMPC 进程的剩余寿命**：只停 `ssdtTookit` / `mmcprotect` 而不换进程，静态上**不会被自动拉起**（可长期维持）；一旦 MMPC 重启或被服务守护拉起，DllMain 立即重装并 StartService。
- **未穷尽路径（标未确认）**：MMPC 自身导入了 `FreeLibrary`；若某业务路径对 AntiHelper 执行 `FreeLibrary` 使计数归零，则下一次 `"AddProcessPid / DelProcessPid"` 调用会重新触发 DllMain ⇒ 退化为"按命令重装"。静态未找到这样的配对调用。
- **现场判据**：停服务后 `sc query ssdtTookit` 若数秒内回弹 RUNNING ⇒ 存在上述重装调用者或外部守护；长期停留 STOPPED ⇒ 与本节静态结论一致。

---

## §F 实测修正（2026-11-29，windows-latest 真机）

本节修正 §E.2 里一条**未经验证的推断**。原文说「`+0x3F`/`+0x40` 为 0 时会走表 A 并 DROP，所以清 0 不能放开」——实测不成立：

| 实测动作 | 结果 |
|---|---|
| 策略块整块 0xF534 全 0 | 外网**正常**（HTTP 200），GET 回读全 0 |
| 只置 `+0x3F = 1`（其余全 0） | 外网**立即断**（curl rc=28 解析超时） |
| 原厂 `OeNetlimit.dll!DisableInternet()` | 断网；驱动内写入 `0x3F=1`、`0x41=1`、`0x45..0x48=0xFF×4` |
| 原厂 `!EnableNet()` | 恢复；只把 `0x3F` 归 0，**不清** `0x41` 与那段掩码 |
| 原厂返回值 | `0x1_80055901` / `0x1_8006AC01`，`GetLastError()=0` —— 不能作为成败判据 |

结论：`+0x3F` 是断网标志位，全 0 即「无规则 = 放行」。§E.5 给的最小模板 `b"\x00" * 0xF534` 因此**是对的**；那条「只清两位不够、要整块清零」的操作建议仍然保留（整块清零还能顺带清掉黑白名单），但**理由要改成「更彻底」而不是「否则会 DROP」**。

完整对照与日志摘录见 [`50_UNLOCK_COMPARE.md`](50_UNLOCK_COMPARE.md)。
