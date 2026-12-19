# 20 · 内核驱动加载与可停性：KbFilter / ProcFireWall / FbdATS

> 纯静态分析（REA / Ghidra 12.1.4，PE32+ x64，Subsystem = 1 NATIVE）。未执行任何 Windows 二进制。
> 所有结论均可追溯到 VA 地址或字符串；标注「推断」者为未由反汇编直接证实的推理。
> 地址以 Ghidra 载入地址为准，同时给出 RVA 便于对照其它反汇编器。

## 0. 样本与坐标系（已静态核验 PE 头）

| 驱动 | SHA-256 | ImageBase | SizeImage | RVA 换算 |
|---|---|---|---|---|
| KbFilter.sys | `03896f68c0ac88f3920e5017abc90bd2a79af91d4523e21e8310d3b7d08ec15b` | **0x140000000** | 0x9000 | VA = 0x140000000 + RVA |
| ProcFireWall.sys | `5afdc39c27b4e6e460d104fc061a9ce04ba0cb353332c5a78f41a4690c89556b` | 0x10000 | 0x7000 | VA = 0x10000 + RVA |
| FbdATS.sys | `76a4a36a82d5dd5cffc0986e78050d34bea1e9382710520937e04d7329530af4` | 0x10000 | 0x9000 | VA = 0x10000 + RVA |

> ⚠️ **勘误**：任务书给 KbFilter 的 ImageBase 为 0x400000，实测 PE 可选头 ImageBase = **0x140000000**（x64 默认基址），SizeImage = 0x9000。Ghidra 载入地址 0x14000xxxx 与该值一致。下文 KbFilter 地址一律按 0x140000000 基址给出。

---

## 1. 可停性速查表

| 驱动 | 服务名（SCM） | DriverUnload | `sc stop` 结果 | `sc delete` 结果 | 免重启重载 |
|---|---|---|---|---|---|
| **KbFilter.sys** | `KbFilter`（推断，安装器 KbDriver.exe 建服务） | **有** — 0x1400061F0（RVA 0x61F0） | 成功回到 STOPPED；但**残留**：AddDevice 建的键盘过滤设备不 detach、三条链表不释放 ⇒ 之后键盘 IRP 走进已卸载映像（蓝屏 0x50/0x7E 风险）。若 \\.\OeKbdFilter 仍有未关闭句柄，NtUnloadDriver 返回 **STATUS_DEVICE_BUSY (0xC0000160)** | 只删注册表服务项，映像仍在内存；**必须先停服务**。若未同时清 UpperFilters，重启后键盘类初始化失败（键盘不可用） | ❌ 不安全。需先 sc stop，且必须确认无残留过滤设备；生产上等同「重启才干净」 |
| **ProcFireWall.sys** | `ProcFireWall`（推断） | **有** — 0x15008（RVA 0x5008） | 成功回到 STOPPED。Unload 正确注销 PsSetCreateProcessNotifyRoutine 并释放 lookaside list、删符号链接与设备。**但无 in-flight 等待**（无 ExWaitForRoutineReturns）⇒ 与正在执行的进程通知回调存在竞态（UAF） | 只删注册表项 | ⚠️ 基本可重载。竞态窗口之外可 sc stop → sc start；高并发建进程时存在小概率崩溃 |
| **FbdATS.sys** | `FbdATS`（推断） | **无** — DriverEntry 从未写 DriverObject->DriverUnload（偏移 0x68） | **失败**。NtUnloadDriver 检查到 DriverUnload == NULL，返回 **STATUS_INVALID_DEVICE_REQUEST (0xC0000010)**；SCM 侧表现为「无法停止」（Win32 1052/1054 一类），服务保持 RUNNING，映像不可能卸载 | 只删注册表服务项，**映像与所有已附加的卷过滤设备继续驻留内存**，直到重启 | ❌ 不可能。**只有重启** |

> FbdATS 是 legacy 文件系统过滤驱动（SFilter 衍生，IoRegisterFsRegistrationChange + IoAttachDeviceToDeviceStackSafe），**不是 minifilter**（未用 FltRegisterFilter），因此不存在「minifilter 可被 SCM 停止」的语义。

---

## 2. KbFilter.sys

### 2.1 DriverEntry —— 地址 0x140007000（RVA 0x7000）

入口 entry @ 0x1400071B0 先调 __security_init_cookie()，再调用 0x140007000。
DbgPrint("Ctrl2cap.SYS: entering DriverEntry\n")（字符串 @ 0x140007240）表明本驱动以微软 Ctrl2cap 键盘过滤样例为蓝本改写。

| # | 地址 | 动作 | 证据 |
|---|---|---|---|
| 1 | 0x14000701F | FUN_140001C54(RegistryPath) → 把 DriverObject->RegistryPath 深拷贝到全局 UNICODE_STRING {0x140004CA0, 0x140004CA2, 0x140004CA8}；另 ExAllocatePool(0, 0x1FA0) 存入 0x140004C90 | 0x140001C54 |
| 2 | 0x140007024-0x140007034 | STOSQ.REP 把 MajorFunction[0..26]（0x70..0x147）全部填为默认处理 0x1400060B0（ECX = 0x1B = 27 项） | 反汇编 |
| 3 | 0x14000703E | MajorFunction[IRP_MJ_CREATE(0x00)] = 0x140001650 | [RBX+0x70] |
| 4 | 0x140007050 | MajorFunction[IRP_MJ_CLOSE(0x02)] = 0x140001530 | [RBX+0x80] |
| 5 | 0x140007065 | MajorFunction[IRP_MJ_READ(0x03)] = 0x140001000 | [RBX+0x88] |
| 6 | 0x140007073 | MajorFunction[IRP_MJ_DEVICE_CONTROL(0x0E)] = 0x140001780 | [RBX+0xE0] |
| 7 | 0x140007081 | MajorFunction[IRP_MJ_POWER(0x16)] = 0x1400061B0 | [RBX+0x120] |
| 8 | 0x14000708F | MajorFunction[IRP_MJ_PNP(0x1B)] = 0x140006110 | [RBX+0x148] |
| 9 | 0x14000709D | **DriverObject->DriverUnload = 0x1400061F0** | [RBX+0x68] |
| 10 | 0x1400070A5 | DriverObject->DriverExtension(0x30)->AddDevice(+0x8) = 0x140006000 | 键盘类 UpperFilters 挂载入口 |
| 11 | 0x1400070AE | RtlInitUnicodeString(&sym, L"\\DosDevices\\OeKbdFilter") | 字符串 @ 0x140007270 |
| 12 | 0x1400070C0 | RtlInitUnicodeString(&dev, L"\\Device\\DevOeKbdFilter") | 字符串 @ 0x1400072A0 |
| 13 | 0x1400070EA | IoCreateDevice(DriverObject, 0, &dev, 0x0B /*FILE_DEVICE_KEYBOARD*/, 0, 0, &devObj) | 失败 → DbgPrint("[HookDeviceIocontrol] Error, IoCreateDevice = 0x%x\r\n") @ 0x1400072D0 |
| 14 | 0x14000711A | 全局 0x140004040 = devObj（控制设备） | |
| 15 | 0x140007121 | IoCreateSymbolicLink(&sym, &dev)；失败 → DbgPrint @ 0x140007310 并 IoDeleteDevice | |
| 16 | 0x14000715B | devObj->Flags (dev+0x30) |= 0x2004（0x4 = DO_BUFFERED_IO；0x2000 为原样位，**推断**为样例代码遗留） | |
| 17 | 0x140007167 | BTR [dev+0x30], 7 → 清 DO_DEVICE_INITIALIZING(0x80) | |
| 18 | 0x14000716C | qword [0x140004D40] = 0 | |
| 19 | 0x140007174/0x140007187/0x14000719A | 三次 FUN_140001D28(head, &lock) = 初始化 3 条自旋锁保护的链表：(0x140004D20, lock 0x140004CC0)、(0x140004D00, lock 0x140004CB8)、(0x140004CE0, lock 0x140004CB0) | |

**未使用**的机制（导入表中不存在，可据此排除）：ObRegisterCallbacks、PsSetCreateProcessNotifyRoutine、FltRegisterFilter、IoRegisterDriverReinitialization、KeSetTimer、PsCreateSystemThread。

### 2.2 DriverUnload —— 0x1400061F0（RVA 0x61F0）

```c
void FUN_1400061f0(PDRIVER_OBJECT DriverObject) {
    if (g_ControlDevice /*0x140004040*/ != NULL) {
        RtlInitUnicodeString(&s, L"\\DosDevices\\OeKbdFilter");
        IoDeleteSymbolicLink(&s);
        IoDeleteDevice(DriverObject->DeviceObject);   // [DriverObject+0x8]
    }
}
```

**关键结论**：sc stop KbFilter 的内核侧能否成功，完全取决于 IopUnloadDriver 的引用计数检查：
- 无进程持有 \\.\OeKbdFilter 句柄 → 卸载例程被调用，服务转 STOPPED；
- 有未关闭句柄 → NtUnloadDriver 返回 **STATUS_DEVICE_BUSY (0xC0000160)**，sc stop 报「设备正在使用中」。

### 2.3 IRP 分发表

| IRP | 索引/偏移 | 处理函数 | 行为 |
|---|---|---|---|
| IRP_MJ_CREATE | 0x00 / 0x70 | 0x140001650 | ++g_OpenCount(0x140004B70)；若 DeviceObject == 0x140004040（本控制设备）→ 写日志 + IofCompleteRequest 成功；否则拷贝栈位后 IofCallDriver 下传 |
| IRP_MJ_CLOSE | 0x02 / 0x80 | 0x140001530 | ++g_CloseCount(0x140004B74)；控制设备 → 写日志 + 成功完成；否则下传 |
| IRP_MJ_READ | 0x03 / 0x88 | 0x140001000 | 键盘读路径：IoCopyCurrentIrpStackLocationToNext（MOVUPS [RAX-0x48..]）→ 设完成例程 0x140001060（[next-0x10]）、DeviceObject（[next-0x8]）、Control = 0xE0 → JMP qword [0x140003018]（IoCallDriver） |
| IRP_MJ_DEVICE_CONTROL | 0x0E / 0xE0 | 0x140001780 | 见 §2.4 |
| IRP_MJ_INTERNAL_DEVICE_CONTROL | 0x0F / 0xE8 | 0x1400060B0（默认） | 若已 attach 到下层设备则 IofCallDriver 下传，否则直接以 STATUS_SUCCESS 完成。**无自定义语义** |
| IRP_MJ_POWER | 0x16 / 0x120 | 0x1400061B0 | PoStartNextPowerIrp → 下传 → PoCallDriver |
| IRP_MJ_PNP | 0x1B / 0x148 | 0x140006110 | MinorFunction < 2 → 日志；== 2 (IRP_MN_REMOVE_DEVICE) → 下传 → IoDetachDevice → IoDeleteDevice；其它下传 |

> ⚠️ IRP_MN_REMOVE_DEVICE 只在 PnP 主动移除时清理 AddDevice 建的过滤设备。**DriverUnload 不触发这条路径**——这是 §2.7 残留的根因。

### 2.4 IOCTL 语义（全部 METHOD_BUFFERED，DeviceType = 0x0B）

处理函数 0x140001780：IoControlCode = [Irp->Tail.Overlay.CurrentStackLocation + 0x18]，SystemBuffer = [Irp+0x18]，InputBufferLength = [stack+0x10]。

| IOCTL | 功能 |
|---|---|
| 0x000B2004 | **全禁**：g_Mode(0x140004000) = 2；DbgPrint("KEYBOARD_ALL_DISALE")（原文拼写如此） |
| 0x000B2008 | **放行**：g_Mode = 1；清空三条链表（FUN_140001CBC ×3）；DbgPrint("KEYBOARD_ALL_RELEASE") |
| 0x000B200C | g_Mode = 2，「除 Ctrl+Enter 全禁」 |
| 0x000B2010 | g_Mode = 3，「除密码框全禁」 |
| 0x000B2014 | g_Mode = 4，「除密码框+中文输入全禁」 |
| 0x000B2018 | g_Mode = 5，「除密码框+中文+Alt 全禁」 |
| 0x000B201C | g_Mode = 6，DbgPrint("KEYBOARD_DISABLE_TASK_MGR") 禁任务管理器热键 |
| 0x000B2020 | g_Mode = 7；解析输入数组 {int type; uint count; ...}：type==2 → FUN_140001DBC 向 0x140004D00 链表插 0x18 字节节点；type==4 → FUN_140001D34 向 0x140004D20 链表插 0x20 字节节点（tag 'lfbk' = 0x6B62666C） |
| 0x000B2024 | 把 0xB00 字节按键统计块 0x140004060 回拷到 SystemBuffer，Information = 0xB00 |
| 0x000B2040 | g_LogKeys(0x140004B60) = 1（开启按键统计） |
| 0x000B2044 | g_LogKeys = 0 且 memset(0x140004060, 0, 0xB00) |
| 0x000B2048 | **按修饰键/单键掩码禁用**：写 18 字节掩码 0x140004048..0x140004059（ctrl/win/alt/shift + 单 VK 位）；DbgPrint("IOCTL_KB_DISABLE_SPEC ctrl: %d win: %d alt: %d, shift: %d") |
| 其它 | 转默认 0x1400060B0 |

**进程白名单门**：0x000B2004/08/0C/10/14/18/1C/20/24/40/44 先调 FUN_140001C50()；若返回 0 则 IoStatus.Status = 0xC0000022 (STATUS_ACCESS_DENIED) 并完成。
> **FUN_140001C50 是 return 1; 的恒真桩**（0x140001C50: B8 01 00 00 00 C3）。即：门禁在本版本**实际不生效**，任何进程都能下发这些控制码。DbgPrint("OEDRV KbFilter OEDRV_IsPassProcess \n") 仅为痕迹。

**输入长度校验缺失（真实缺陷）**：
- 0x000B2048 直接从 SystemBuffer 读 18 字节，**不检查 InputBufferLength**；
- 0x000B2024 直接向 SystemBuffer 写 0xB00(2816) 字节，**不检查 OutputBufferLength**。
METHOD_BUFFERED 的系统缓冲大小为 max(InLen, OutLen)，故短缓冲下会越界读写内核池。

### 2.5 锁 / 定时器 / 轮询

- **无定时器、无系统线程、无注册表轮询、无文件轮询**（导入表无 KeSetTimer / IoInitializeTimer / PsCreateSystemThread / ZwOpenKey）。
- 唯一的并发原语是自旋锁，用于三条链表：KeAcquireSpinLockRaiseToDpc / KeReleaseSpinLock
  - 清空：FUN_140001CBC(head, &lock) @ 0x140001CBC
  - 插 0x18 字节节点：FUN_140001DBC @ 0x140001DBC（ExAllocatePoolWithTag(0, 0x18, 'lfbk')）
  - 插 0x20 字节节点：FUN_140001D34 @ 0x140001D34（ExAllocatePoolWithTag(0, 0x20, 'lfbk')）
- 锁的触发条件：只有用户态下发 0x000B2008（清空）与 0x000B2020（插入）时持有。**键盘热路径（READ 完成例程）不加锁**，直接改 KEYBOARD_INPUT_DATA。

### 2.6 \SystemRoot\log.txt 是写还是读

**是写（追加），不是读。** 函数 FUN_140001FFC @ 0x140001FFC：

```c
RtlInitUnicodeString(&path, L"\\SystemRoot\\log.txt");   // 字符串 @ 0x140002A70，唯一 xref 0x14000203D
ZwCreateFile(&h, 0xC0000000 /*GENERIC_READ|GENERIC_WRITE*/, ...);
ZwQueryInformationFile(h, ..., &fsi, 0x18);              // FileStandardInformation，取文件大小
sprintf(buf, "%s,Error Code is %x\r\n", msg, code);      // 格式化一行
ZwWriteFile(h, ...);                                      // 追加
ZwClose(h);
```

调用点：IRP_MJ_CREATE(0x140001650)、IRP_MJ_CLOSE(0x140001530)、IRP_MJ_DEVICE_CONTROL(0x140001780) 各一次。
即：**每次打开/关闭/下发 IOCTL 都往 %SystemRoot%\log.txt 追加一行**，文件单调增长，无轮转、无大小上限。既是取证痕迹，也是磁盘占用的现实问题。

### 2.7 卸载/停止后残留

| 项 | 是否清理 | 证据 |
|---|---|---|
| 符号链接 \DosDevices\OeKbdFilter | ✅ 删除 | 0x1400061F0 内 IoDeleteSymbolicLink |
| 控制设备 \Device\DevOeKbdFilter | ✅ 删除（DriverObject->DeviceObject） | 0x1400061F0 内 IoDeleteDevice([DriverObject+0x8]) |
| **AddDevice 建的键盘过滤设备**（0x140006000，IoCreateDevice(...,0x0B,...) + IoAttachDeviceToDeviceStack） | ❌ **不 detach、不删除** | 0x1400061F0 全文只处理 DriverObject->DeviceObject；只有 IRP_MN_REMOVE_DEVICE(0x140006110) 才 IoDetachDevice+IoDeleteDevice |
| 三条链表（0x140004D00/0x140004D20/0x140004CE0）及其节点 | ❌ 泄漏 | Unload 未调用 0x140001CBC |
| RegistryPath 副本（0x140004CA8）、0x140004C90(0x1FA0) | ❌ 泄漏 | Unload 未 ExFreePool |
| 注册的回调 | 无（本驱动未注册任何回调） | 导入表 |

> **后果**：卸载后键盘设备栈上仍挂着一个「所有者映像已不在内存」的过滤设备，其 MajorFunction 指向已释放的代码段。下一次键盘 IRP → 跳转到无效地址 → **IRQL_NOT_LESS_OR_EQUAL (0xA) / PAGE_FAULT_IN_NONPAGED_AREA (0x50) 类蓝屏**。这是该驱动最严重的可停性缺陷。

### 2.8 现场结论

- sc stop KbFilter：内核侧会真正调用 Unload（因 DriverUnload != NULL）。无句柄时返回 STATUS_SUCCESS；有句柄时 STATUS_DEVICE_BUSY (0xC0000160)。
- **但即便成功，系统已处于「键盘栈残留悬空过滤设备」的危态**。安全做法是：先 sc stop，随后**立即重启**；不能在运行期反复 stop/start。
- sc delete KbFilter：仅删 HKLM\SYSTEM\CurrentControlSet\Services\KbFilter。**必须先 stop**，否则映像仍驻留。删服务后若 HKLM\SYSTEM\CurrentControlSet\Control\Class\{4D36E96B-E325-11CE-BFC1-08002BE10318}\UpperFilters 仍含 KbFilter，下次启动键盘类初始化会失败（键盘不可用）。
- 免重启重载：**不建议**。重载会在键盘栈上再叠一层过滤设备，且旧设备残留。

---

## 3. ProcFireWall.sys

### 3.1 DriverEntry —— 地址 0x16008（RVA 0x6008）

入口 entry @ 0x16240 → FUN_000161E4（security cookie）→ 0x16008。

| # | 地址 | 动作 |
|---|---|---|
| 1 | 0x1601F-0x1605A | 保存 RegistryPath 到全局 UNICODE_STRING {0x131E0, 0x131E2, 0x131E8}（ExAllocatePool(0, Length) + RtlCopyUnicodeString）；0x131D8 = ExAllocatePool(0, 0x1FA0) |
| 2 | 0x16087 | MajorFunction[IRP_MJ_CREATE(0x00)] = 0x15060 |
| 3 | 0x16092 | MajorFunction[IRP_MJ_CLOSE(0x02)] = 0x15060（**与 CREATE 同一函数**） |
| 4 | 0x160A0 | MajorFunction[IRP_MJ_DEVICE_CONTROL(0x0E)] = 0x15088 |
| 5 | 0x160AE | **DriverObject->DriverUnload = 0x15008** |
| 6 | 0x160C7 | IoCreateDevice(DriverObject, 0, &dev, 0x22 /*FILE_DEVICE_UNKNOWN*/, 0, 0, &devObj)，dev = L"\\Device\\devProcFireWall"（字符串 @ 0x16260） |
| 7 | — | IoCreateSymbolicLink(L"\\DosDevices\\ProcFireWall" /*0x16290*/, &dev)；失败 → IoDeleteSymbolicLink + IoDeleteDevice |
| 8 | — | 0x131F0 = 0（自旋锁）、0x13228 = 0、0x13230 = 0、0x13220 = 1（fast mutex） |
| 9 | — | KeInitializeEvent(&0x13238, 1 /*NotificationEvent*/, FALSE) |
| 10 | — | 链表头 0x13200 自初始化（[0x13208] = [0x13200] = 0x13200） |
| 11 | — | ExInitializeNPagedLookasideList(&0x13140, NULL, NULL, 0, 0x18, 'PROM' /*0x50524F4D*/, 0) |
| 12 | — | PsSetCreateProcessNotifyRoutine(0x110D0, 0) —— **注册进程创建回调**；失败则回滚删除符号链接与设备 |

**未使用**：ObRegisterCallbacks、FltRegisterFilter、IoRegisterDriverReinitialization、定时器、系统线程。

### 3.2 DriverUnload —— 0x15008（RVA 0x5008）

```c
void FUN_00015008(PDRIVER_OBJECT DriverObject) {
    PsSetCreateProcessNotifyRoutine(FUN_000110d0, TRUE);   // 注销回调
    ExDeleteNPagedLookasideList(&DAT_00013140);            // 释放 lookaside
    RtlInitUnicodeString(&s, L"\\DosDevices\\ProcFireWall");
    IoDeleteSymbolicLink(&s);
    IoDeleteDevice(DriverObject->DeviceObject);
}
```

注销是**正确且必要**的（PsSetCreateProcessNotifyRoutine(..., TRUE)），因此 sc stop ProcFireWall 可以成功。

**残留缺陷**：
- 未等待正在执行的进程通知回调返回（无 ExWaitForRoutineReturns 一类同步）→ 与 0x110D0 存在释放后使用竞态。
- 链表 0x13200 上仍挂在 FIFO 里的节点不会被 ExDeleteNPagedLookasideList 回收（只回收 SLIST 0x13140 上的）→ 小量池泄漏。
- 未 ExFreePool 掉 RegistryPath 副本（0x131E8）与 0x131D8(0x1FA0)。

### 3.3 IRP 分发表

| IRP | 偏移 | 处理函数 | 行为 |
|---|---|---|---|
| IRP_MJ_CREATE | 0x70 | 0x15060 | IoStatus.Status = 0; Information = 0; IofCompleteRequest(irp, 0) — 直接成功，**无引用计数、无独占检查** |
| IRP_MJ_CLOSE | 0x80 | 0x15060 | 同上（与 CREATE 共用） |
| IRP_MJ_DEVICE_CONTROL | 0xE0 | 0x15088 | 见 §3.4 |
| 其余 25 项 | — | 0（未赋值） | 未设置的 MajorFunction 由 I/O 管理器返回 STATUS_INVALID_DEVICE_REQUEST |

### 3.4 IOCTL 语义

| IOCTL | 处理函数 | 功能 |
|---|---|---|
| 0x00222000 | 0x11150 | **注册通知事件**：先 drain 队列（把 FIFO 节点压回 SLIST 或释放），g_pCommR3Event(0x131C0) = ObReferenceObjectByHandle(Input[0], 0x100000 /*EVENT_MODIFY_STATE*/, ExEventObjectType, ...)，g_pThreadEvent(0x131C8) = ObReferenceObjectByHandle(Input[1], ...)。输入为 0 → STATUS_INVALID_BUFFER_SIZE (0xC0000206) |
| 0x00222004 | 0x113B4 → 0x113E0 | **拉取 PID 列表**：若 g_pCommR3Event != 0，把 FIFO 中最多 **30**（0x1E）个节点各写一个 DWORD PID 到 SystemBuffer，每取一个 g_QueueCount(0x131D0)--。**不检查 OutputBufferLength** → 短缓冲下越界写内核池（真实缺陷）。Information 被错填为 InputBufferLength 而非 count*4 |
| 0x00222008 | 0x11354 | **停止**：ObfDereferenceObject(g_pCommR3Event); g_pCommR3Event = 0; 同 g_pThreadEvent；持 ExAcquireFastMutex(0x13220) |
| 其它 | — | 0xC000000D (STATUS_INVALID_PARAMETER) |

**进程白名单门**：0x222000 与 0x222008 先调 FUN_000114B0()，返回 0 则 0xC0000022。
> FUN_000114B0 是 return 1; 的恒真桩 ⇒ 门禁**不生效**。0x222004 甚至不进这个门。
> 痕迹字符串："OEDRV ProcFireWall OEDRV_IsPassProcess \n" @ 0x11EE0。

### 3.5 锁 / 阻塞点（本驱动最关键的运行时语义）

PsSetCreateProcessNotifyRoutine 回调 FUN_000110D0(ProcessId, Create) @ 0x110D0：

```c
if (Create) {
    if (FUN_00011008(ProcessId)) {          // 入队，上限 0x1E；满了丢弃
        ExAcquireFastMutex(&DAT_00013220);
        if (g_pCommR3Event) KeSetEvent(g_pCommR3Event, 0, 0);                          // 唤醒用户态
        if (g_pThreadEvent) KeWaitForSingleObject(g_pThreadEvent, 0, 0, 0, &timeout);  // 阻塞等 ack
        ExReleaseFastMutex(&DAT_00013220);
    }
}
```

- **每个新建进程都被内核阻塞**，直到用户态 ProcFireWall 服务 SetEvent 回来。用户态若卡死/被杀，进程创建会被拖住（超时值 local_res20 = 0xFFFFFFFFFF676980，**推断**为较大值而非无限）。
- 队列满 30 时 FUN_00011008 返回 0 → 该次创建不被阻塞（丢弃），不会无限堆积。
- FUN_000114F8 会 KeBugCheckEx(0xF7 /*DRIVER_OVERRAN_STACK_BUFFER*/, ...)，但当前调用图中未可达。
- 无定时器、无系统线程；只有自旋锁 0x131F0 保护队列，fast mutex 0x13220 保护事件对象。

### 3.6 卸载/停止后残留

| 项 | 是否清理 | 证据 |
|---|---|---|
| 进程创建通知回调 | ✅ 注销 | 0x15008 首行 PsSetCreateProcessNotifyRoutine(0x110D0, 1) |
| Lookaside list 0x13140 | ✅ 删除 | ExDeleteNPagedLookasideList |
| 符号链接 \DosDevices\ProcFireWall | ✅ | IoDeleteSymbolicLink |
| 设备 \Device\devProcFireWall | ✅ | IoDeleteDevice([DriverObject+0x8]) |
| FIFO 链表 0x13200 上未消费的节点 | ❌ 泄漏 | Unload 未 drain |
| RegistryPath 副本 / 0x131D8 | ❌ 泄漏 | 无 ExFreePool |
| 事件对象 | ✅ 已在 0x222008 或 Unload 中 ObfDereferenceObject | |

### 3.7 现场结论

- sc stop ProcFireWall：**成功**（DriverUnload 存在且正确注销回调）。
- 风险：与正在执行的 0x110D0 有竞态；建议停服务前先让用户态停止建进程（或接受极低概率蓝屏）。
- sc delete ProcFireWall：仅删注册表项；**必须先 stop**，否则回调继续生效但服务已不可控。
- 免重启重载：**可以**（sc stop → sc start），这是三个驱动里唯一设计上允许循环重载的。

---

## 4. FbdATS.sys

### 4.1 DriverEntry —— 地址 0x17008（RVA 0x7008）

入口 entry @ 0x1769C → FUN_00017640（security cookie）→ 0x17008。
字符串 "SFilter!SfFsNotification:" / "SFilter!SfAttachToFileSystemDevice:" 等（0x16A90–0x16BF0）确认其为微软 **SFilter** 样例衍生的 legacy 文件系统过滤驱动。

| # | 地址 | 动作 |
|---|---|---|
| 1 | 0x170xx | FUN_00011A00(&0x13120, 0, 0x40) 清零 0x40 字节函数指针槽 |
| 2 | — | MmGetSystemRoutineAddress 逐个解析并存入：0x13120 = FsRtlRegisterFileSystemFilterCallbacks、0x13128 = IoAttachDeviceToDeviceStackSafe、0x13130 = IoEnumerateDeviceObjectList、0x13138 = IoGetLowerDeviceObject、0x13140 = IoGetDeviceAttachmentBaseRef、0x13148 = IoGetDiskDeviceObject、0x13150 = IoGetAttachedDeviceReference、0x13158 = RtlGetVersion |
| 3 | — | 若 RtlGetVersion 不可用 → PsGetVersion(&0x13160, &0x13164, 0, 0)；否则填 local_148 = 0x114 后调用并取 Major/Minor |
| 4 | — | 保存 RegistryPath 到 {0x13190, 0x13192, 0x13198}；0x13180 = ExAllocatePool(0, 0x1FA0) |
| 5 | — | IoCreateDevice(DriverObject, 0, L"\\FileSystem\\Filters\\SFilterOEAssets" /*0x176C0*/, 8 /*FILE_DEVICE_DISK*/, ...)；若返回 0xC0000034 (STATUS_OBJECT_NAME_NOT_FOUND) → 回退 L"\\FileSystem\\SFilterOEAssets" /*0x17710*/ |
| 6 | — | 全局 0x13170 = devObj |
| 7 | — | IoCreateSymbolicLink(L"\\DosDevices\\FbdAssets" /*0x17750*/, &devName) |
| 8 | — | MajorFunction[0..27] 全填 0x11154（默认），再覆盖 ↓ |
| 9 | — | [0x70] IRP_MJ_CREATE = 0x15168；[0x78] IRP_MJ_CREATE_NAMED_PIPE = 0x15168；[0x108] IRP_MJ_DIRECTORY_CONTROL = 0x15168 |
| 10 | — | [0xD8] IRP_MJ_CLEANUP = 0x152C4；[0x88] IRP_MJ_READ = 0x1121C；[0x90] IRP_MJ_WRITE = 0x112A4；[0xE0] IRP_MJ_DEVICE_CONTROL = 0x11008 |
| 11 | — | DriverObject->FastIoDispatch(+0x50) = ExAllocatePoolWithTag(0, 0xE0, 'Sful')，填 18 个快速 I/O 例程（0x1587C…0x15EB4、0x113D4、0x11418、0x1145C、LAB_00015F50），首 DWORD = 0xE0 |
| 12 | — | 若 FsRtlRegisterFileSystemFilterCallbacks(0x13120) 可用 → 用 6 组 {SkipRoutine = LAB_000114A0, CompletionRoutine = 0x114AC} 调用注册 FS 过滤回调 |
| 13 | — | 0x131A0 = 1；KeInitializeEvent(&0x131B8, 1, FALSE) |
| 14 | — | IoRegisterFsRegistrationChange(DriverObject, 0x15014) —— **注册文件系统注册变更回调** |
| 15 | — | IoGetDeviceObjectPointer(L"\\Device\\RawDisk" /*0x17780*/, 0x80, ...) 成功 → 0x15014(devObj, TRUE)（立即 attach）→ ObfDereferenceObject；对 L"\\Device\\RawCdRom" /*0x177A0*/ 同样处理 |
| 16 | — | [0x13170+0x30] &= ~0x80（清 DO_DEVICE_INITIALIZING） |
| 17 | — | IoRegisterDriverReinitialization(DriverObject, 0x15008, 0)；0x15008 处指令为 **C2 00 00（RET，空桩）** |
| — | — | **全文从未写 [DriverObject+0x68]** |

### 4.2 DriverUnload —— **不存在**

DriverEntry 反编译与反汇编均无 [param_1 + 0x68] 赋值；MajorFunction 覆盖只到 0x108，0x68 保持 IoCreateDriver 传入时的 NULL。

⇒ **sc stop FbdATS 在内核侧的第一步就失败**：NtUnloadDriver 检测 DriverObject->DriverUnload == NULL 后返回 **STATUS_INVALID_DEVICE_REQUEST (0xC0000010)**。服务状态保持 RUNNING，**映像不可能被卸载**。

SCM 侧表现：sc stop 典型为 Win32 错误 **1052 / 1054**（「服务无法接受控制消息」/「服务无法停止」），具体包装码取决于 Windows 版本（**推断**），但内核返回码 0xC0000010 是确定的。

### 4.3 IRP 分发表

默认处理 0x11154：若 DeviceObject == 0x13170（控制设备）→ 直接成功完成；否则拷贝栈位（[Irp+0xB8] += 0x48，[Irp+0x43]++）后 IofCallDriver([DeviceExtension+0]) 下传。

| IRP | 偏移 | 处理函数 | 行为 |
|---|---|---|---|
| IRP_MJ_CREATE | 0x70 | 0x15168 | 控制设备 → 成功；卷过滤设备 → 按 0x13178 掩码与 FUN_000111A0 位测试判定，命中则 STATUS_ACCESS_DENIED (0xC0000022)，否则下传。另含盘符归一化（0x60<ch<0x7B → ch-0x20） |
| IRP_MJ_CREATE_NAMED_PIPE | 0x78 | 0x15168 | 同上 |
| IRP_MJ_DIRECTORY_CONTROL | 0x108 | 0x15168 | 同上 |
| IRP_MJ_CLEANUP | 0xD8 | 0x152C4 | 按 MinorFunction（[stack+1]）分派：1 → 0x15314；3 → 0x1565C；其它下传 |
| IRP_MJ_READ | 0x88 | 0x1121C | 若 [DeviceExtension+0x8] != 0 且掩码命中且 FUN_000111A0 判为禁止 → STATUS_ACCESS_DENIED；否则下传 |
| IRP_MJ_WRITE | 0x90 | 0x112A4 | 同上（写保护） |
| IRP_MJ_DEVICE_CONTROL | 0xE0 | 0x11008 | 见 §4.4 |
| IRP_MJ_INTERNAL_DEVICE_CONTROL | 0x0F / 0xE8 | 0x11154（默认） | 无自定义语义，下传 |

### 4.4 IOCTL 语义（DeviceType = 0x8599，METHOD_BUFFERED）

仅在 DeviceObject == 0x13170（控制设备）时生效：

| IOCTL | 解码 | 功能 |
|---|---|---|
| 0x85990010 | Function=4, METHOD_BUFFERED | **写 4 字节标志**：若 SystemBuffer != NULL && InputBufferLength > 3 → g_Flag(0x13178) = *SystemBuffer，Information = 4；否则 STATUS_INVALID_BUFFER_SIZE (0xC0000023) |
| 0x8599000C | Function=3, METHOD_BUFFERED | **读 4 字节标志**：若 SystemBuffer != NULL && OutputBufferLength >= 4 → *SystemBuffer = g_Flag(0x13178)，Information = 4；否则 0xC0000023 |
| 其它 | — | 转 0x11154 |

> ⚠️ **与任务书描述相反**：任务书称 0x85990010 = 读、0x8599000C = 写。按反汇编，**0x85990010 是 SET（校验 InputBufferLength 并写入 g_Flag），0x8599000C 是 GET（校验 OutputBufferLength 并读出）**。以此处为准。
> 该 4 字节标志的第 8..13 位是「保护类别」位（FUN_000111A0 按 1/2/4/8/0x10/0x20 分别测试 bit8/9/10/11/12/13），与卷过滤设备扩展 +0xA4 的访问掩码按位与，决定 CREATE/READ/WRITE 是否被 0xC0000022 拒绝。

### 4.5 锁 / 定时器 / 轮询

- 无定时器、无系统线程、无主动轮询。
- 并发原语：ExAcquireFastMutex / ExReleaseFastMutex（保护 0x13178 标志与卷扩展的读写）。
- **被动触发点**：IoRegisterFsRegistrationChange(0x15014) 在每次文件系统注册/注销时被调用 —— 这就是「上锁」的触发条件；0x15014 在 param_2 != 0（activate）时调 0x15FAC 向新卷 IoAttachDeviceToDeviceStackSafe 挂载过滤设备；param_2 == 0（deactivate）时 IoDetachDevice + IoDeleteDevice 摘除。

### 4.6 卸载/停止后残留

| 项 | 是否清理 | 证据 |
|---|---|---|
| 设备 \FileSystem\Filters\SFilterOEAssets | ❌ 永不删除 | 无 DriverUnload；IoDeleteDevice 只在 DriverEntry 的错误回滚路径 |
| 符号链接 \DosDevices\FbdAssets | ❌ 永不删除 | 同上 |
| FS 注册变更回调 0x15014 | ❌ 永不注销（无 IoUnregisterFsRegistrationChange） | 导入表无该 API |
| 已附加到各卷的过滤设备 | ❌ 永不 detach | 仅 0x15014 的 deactivate 分支会 detach |
| FastIoDispatch (0xE0, 'Sful')、RegistryPath 副本、0x13180(0x1FA0) | ❌ 泄漏 | 无 ExFreePoolWithTag 于卸载路径 |
| 重初始化例程 0x15008 | — 空桩（C2 00 00 = RET），无残留 | 0x15008 字节 |

### 4.7 现场结论

- sc stop FbdATS：**必然失败**，STATUS_INVALID_DEVICE_REQUEST (0xC0000010)。服务不会转 STOPPED。
- sc delete FbdATS：只删 HKLM\SYSTEM\CurrentControlSet\Services\FbdATS 注册表项。**映像仍在内存、过滤设备仍挂在所有卷与 RawDisk/RawCdRom 上、FS 回调仍生效** —— 最危险的组合：服务已「看不见」，行为却继续存在，且无法通过 SCM 停止。
- 免重启重载：**不可能**。唯一干净路径是**重启**；若必须移除，应先删服务项再重启（否则下次启动会重新加载）。

---

## 5. 与用户态的接口

| 驱动 | 设备名 | 用户态路径 | IOCTL | 语义 |
|---|---|---|---|---|
| KbFilter | \Device\DevOeKbdFilter (Type 0x0B) | \\.\OeKbdFilter | 0x000B2004 | 全禁（mode 2） |
| | | | 0x000B2008 | 全放行（mode 1）+ 清空链表 |
| | | | 0x000B200C | 除 Ctrl+Enter 全禁（mode 2） |
| | | | 0x000B2010 | 除密码框全禁（mode 3） |
| | | | 0x000B2014 | 除密码+中文（mode 4） |
| | | | 0x000B2018 | 除密码+中文+Alt（mode 5） |
| | | | 0x000B201C | 禁任务管理器热键（mode 6） |
| | | | 0x000B2020 | 自定义键表（type 2/4 链表） |
| | | | 0x000B2024 | 读回 0xB00 字节按键统计 |
| | | | 0x000B2040 / 0x000B2044 | 开 / 关按键统计 |
| | | | 0x000B2048 | 18 字节修饰键掩码禁用 |
| ProcFireWall | \Device\devProcFireWall (Type 0x22) | \\.\ProcFireWall | 0x00222000 | 注册两个事件句柄（CommR3 / Thread），buffer = 2×HANDLE |
| | | | 0x00222004 | 拉取最多 30 个待审 PID（DWORD 数组） |
| | | | 0x00222008 | 停止（deref 两事件） |
| FbdATS | \FileSystem\Filters\SFilterOEAssets（回退 \FileSystem\SFilterOEAssets，Type 8） | \\.\FbdAssets | 0x85990010 | 写 4 字节保护标志（bit8..13 = 保护类别） |
| | | | 0x8599000C | 读 4 字节保护标志 |

---

## 6. 残余未知

1. **服务名未经注册表/安装器二进制核验**：KbFilter / ProcFireWall / FbdATS 三个 SCM 名来自设备名与已知事实（安装器建 KbFilter 服务），未在本轮读取安装器的 CreateService 调用。若实际服务名不同（如带 Oe 前缀），sc 目标需相应替换。
2. **KbFilter AddDevice 是否真被调用**：取决于键盘类是否把 KbFilter 放进 UpperFilters。若未放，则 §2.7 的悬空过滤设备风险不成立（但 IoCreateDevice 的 8 字节设备扩展仍泄漏）。本报告按「已注册 UpperFilters」的已知事实推演。
3. **ProcFireWall KeWaitForSingleObject 的超时值**：local_res20 = 0xFFFFFFFFFF676980 被反编译为相对时间量，**推断**为较大值（约 -10,000,000 个 100ns 单位 ≈ 1 秒），无法确认是否为无限等待。若为无限，用户态卡死会永久挂住进程创建。
4. **FbdATS 的 FastIoDispatch 18 个例程逐个语义**未展开（0x1587C…0x15EB4）；本报告只确认表结构与来源（SFilter 衍生），未逐项证明每个快速 I/O 的拒绝条件。
5. **ProcFireWall 0x222004 越界写的实际可利用性**：取决于 METHOD_BUFFERED 分配大小（max(InLen, OutLen)）与池布局，静态分析只能确认「缺少长度检查」，未构造 PoC（不执行 Windows 二进制）。
6. **三个驱动的签名/时间戳一致性**未核验（本轮只做可停性，未做 inspect_signature）。
7. **KbFilter 的 0x2000 标志位**：dev->Flags |= 0x2004 中高位的语义在公开 wdm.h 中无对应 DO_* 常量，**推断**为样例代码遗留，未进一步证实。
