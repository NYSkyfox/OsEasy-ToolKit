# OeNetLimit 服务「停得掉、起不来」分析

日期：2026-11-29 · 样本：`samples/os-easy/OeNetLimit.sys`（44,568 B，x64，SHA256 见下）
验证环境：GitHub Actions `windows-latest`（Windows Server 2025，Python 无关）

## 1. 结论先说

**这是一个每次开机只能加载一次的驱动。** `sc stop` 会正常卸载，但 `sc start` 第二次加载必然失败，
报 **Win32 错误 2（The system cannot find the file specified）**——它并不是「文件真的找不到」，
而是内核返回的 `STATUS_OBJECT_NAME_NOT_FOUND` 被 SCM 映射后的结果。

| 事实 | 证据 |
|---|---|
| 错误码是 2，不是 31/183/577 | `sc start` 输出、System 事件日志 #7000 同文 |
| 2 = `0xC0000034` | 在 runner 上实测 `RtlNtStatusToDosError`：`0xC0000034→2`、`0xC0000001→31`、`0xC0000035→183`、`0xC0220009→2150760457` |
| 与 WFP 冲突无关 | `STATUS_FWP_ALREADY_EXISTS` 映射到 2150760457，不是 2 |
| 与文件/路径无关 | 启动失败瞬间 `Test-Path` = True，`sc qc` 的 `BINARY_PATH_NAME` 正确 |
| 与签名无关 | 驱动与 .cat 均 `Valid`，签名者 `武汉噢易云计算股份有限公司` |
| 与设备名冲突无关（第一次失败时） | `\\.\OeNetLimit` 打不开（Win32 2），符号链接已删 |
| 与服务项无关 | 删除服务、重新 `sc create`、甚至换服务名 `OeNetLimitAlt` 后仍报 2 |
| 一次失败后状态进一步恶化 | 之后的启动变成 **31**（`CreateDevice failed`），说明设备对象被漏掉了 |

## 2. 组件是什么

`OeNetLimit.inf`（UTF-16，DriverVer 2009-04-21）把它登记成 `NetService` 类驱动：

```
ServiceType = 1   ; SERVICE_KERNEL_DRIVER
StartType   = 1   ; SERVICE_SYSTEM_START
ErrorControl= 1
Ndi\FilterType = 2 / FilterClass = compression / UpperRange=noupper / LowerRange=nolower
NetCfgInstanceId = {00007D53-7B62-04BF-5AC1-62E24E55183F}  ← 固定值
ServiceBinary = %12%\OeNetLimit.sys
```

虽然带 NDI 段，但它**不是 NDIS 轻量过滤器**：导入表里只有 `NdisAdvanceNetBufferDataStart` /
`NdisRetreatNetBufferDataStart` 两个缓冲区 API，真正的过滤走 **WFP**：

```
ntoskrnl.exe : IoCreateDevice, IoCreateSymbolicLink, IoDeleteDevice, IoDeleteSymbolicLink,
               PsSetCreateProcessNotifyRoutine, ZwOpenFile, ZwQueryInformationFile, ...
NDIS.SYS     : NdisAdvanceNetBufferDataStart, NdisRetreatNetBufferDataStart
fwpkclnt.sys : FwpmEngineOpen0, FwpmSubLayerAdd0, FwpmCalloutAdd0, FwpsCalloutRegister1,
               FwpmFilterAdd0, FwpmCalloutDeleteById0, FwpmFilterDeleteById0,
               FwpmSubLayerDeleteByKey0, FwpsCalloutUnregisterById0, FwpmEngineClose0
```

驱动自带的关键字符串也印证了这一点：`OE WfpAddCallouts FwpmCalloutAdd6/7/8/9 failed:%d`、
`OE DriverEntry CreateDevice failed`、`OE DriverEntry InitWfp failed`。

## 3. DriverEntry 的顺序（0x117f0）

```
1. RtlCopyUnicodeString(DriverObject->DriverName)，ExAllocatePool 两块缓冲
2. DriverObject->MajorFunction[IRP_MJ_CREATE/CLOSE/CLEANUP] = FUN_00011480
   DriverObject->MajorFunction[IRP_MJ_DEVICE_CONTROL]      = FUN_00011b10
3. IoCreateDevice(..., L"\Device\OeNetLimit", 0x12, ...)   ← **返回值未检查**
   IoCreateSymbolicLink(L"\DosDevices\OeNetLimit", L"\Device\OeNetLimit") ← **返回值未检查**
4. DAT_00017120 = DeviceObject;  若为 NULL -> "CreateDevice failed" -> 返回 0xC0000001
5. InitWhiteProcessList（StormPlayer.exe / acad.exe / LMU.exe / SLDWORKS.exe 等白名单）
6. FUN_00011ccc() = InitWfp：FwpmEngineOpen0 → SubLayerAdd → CalloutAdd ×N → FilterAdd ×11
7. PsSetCreateProcessNotifyRoutine(FUN_00011730, 0)
8. DriverObject->DriverUnload = FUN_00012338
失败时：FUN_00011f88()（WFP 清理）→ FUN_00011c6c()（删符号链接 + 删设备）→ 返回状态
```

## 4. 卸载路径（0x12338）

```
FUN_00011f88()                        ; 删 11 个 filter → 删 sublayer → 删 callout → FwpmEngineClose0
FUN_00011c6c()                        ; IoDeleteSymbolicLink + IoDeleteDevice
ExFreePoolWithTag(白名单缓冲)
PsSetCreateProcessNotifyRoutine(FUN_00011730, 1)
清空进程链表
```

## 5. 静态分析发现的两个真实缺陷

### 5.1 删 callout 的分支条件写反了

`FUN_00011f88` 的汇编（节选，0x1211a 起）：

```asm
0x1210a  MOV  RCX, [0x171d8]        ; engine handle
0x12111  CMP  RCX, RBX              ; RBX = 0
0x12114  JZ   0x1222b               ; engine==0 -> 结束
0x1211a  CMP  dword [0x17128], EBX
0x12120  JNZ  0x1212f               ; ← ID != 0 时**跳过删除**
0x12122  XOR  EDX, EDX              ; 把 id=0 传进去
0x12124  CALL 0x13f56               ; FwpmCalloutDeleteById0(engine, 0)
```

对照上面删 filter 的同类代码用的是 `JZ`（ID≠0 就删，正确）。callout 这里用 `JNZ`，
结果是**真实 callout ID 永远不会被传进去，只对 ID 0 调用一次删除**。

运行时证据（`netsh wfp show state` 前后对比）：

| 时点 | sublayer GUID 命中 | callout GUID 命中 |
|---|---|---|
| 停止前 | 3 | 4 |
| 停止后 | **0**（删干净了） | **2**（残留） |

即：sublayer 删掉了，callout 确实残留 —— 与汇编判断一致。

### 5.2 失败路径没有真正清掉设备对象

第一次失败后的再启动变成 **31**（`0xC0000001`，即 `CreateDevice failed` 分支），
说明此时 `\Device\OeNetLimit` 仍然存在：`IoCreateDevice` 撞名 → 返回的 `DeviceObject` 为 NULL → 走那个分支。
而 `IoDeleteDevice` 明明在 `FUN_00011c6c` 里……这条只能解释为：**某次失败的清理没跑到/没生效**，
于是设备名被永久占用。具体是哪一次，需要内核调试器（`!object \Device`）才能确认，CI 里做不到。

## 6. 为什么错误码是 2 而不是 31

DriverEntry 里能产生 `0xC0000034`（→2）的路径只有**把某个调用的返回状态原样上抛**这一步；
而代码里显式写死 `0xC0000001`（→31）的分支有两处（CreateDevice 失败、InitWfp 失败）。
实测第一次失败是 2、之后是 31，说明：

- 第一次：某个「按名字查找」的内核操作失败（`STATUS_OBJECT_NAME_NOT_FOUND`），状态被上抛；
- 之后：那个操作留下的名字占位让 `IoCreateDevice` 撞名，于是走 31 分支。

由于驱动只用 `DbgPrint`（不是 WPP/ETW），CI 里拿不到那行 `OE ...` 调试输出，所以**具体是哪一个调用**
仍需内核调试器（WinDbg + `!dbgprint`）确认。已知候选只有 `PsSetCreateProcessNotifyRoutine` 与
`FwpsCalloutRegister1` 两处会把状态上抛。

## 7. 对使用的意义

| 做法 | 结果 |
|---|---|
| `sc stop OeNetLimit` 后不再启动 | 网络限制失效，但系统正常 |
| `sc stop` 后 `sc start` | **失败（错误 2），本次开机内无法恢复** |
| 删服务重新注册 / 换服务名 | 仍然失败（残留是全局的） |
| `pnputil /add-driver` / `netcfg -c p -i` | 在本环境**挂起无响应**（2009 年的 INF，现代系统不适用） |
| 重启 | 恢复（WFP 动态状态与设备名随内核重建清空） |

所以：**要么不碰这个服务，要么接受必须重启才能恢复。**

## 8. 复现方式

```bash
# 仓库 NYskyfox/Os-Easy
GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py
# Actions → oenetlimit / restart → Run workflow
```

脚本 `ci/oenetlimit_restart.ps1` 会：装到 `System32\drivers` 与 `%TEMP%` 各测一轮、每次启动前记录
`Test-Path`/`sc qc`/设备探测、失败后换服务名对照、并打印 `RtlNtStatusToDosError` 映射表。

## 9. 样本信息

```
OeNetLimit.sys  sha256 25b75af685377d79f7b809964d5022273022cbc57d14cbbc774aaabcfb0d6046
                PE32+ x64, subsystem=native, 44568 字节
签名            Valid，CN=武汉噢易云计算股份有限公司（.sys 内嵌 + oenetlimitx64.cat 均可验）
WFP sublayer    ED6A516A-36D1-4881-BCF0-ACEB4C04C21C
WFP callout     D969FC67-6FB2-4504-91CE-A97C3C32AD40 / 41 / 42
```
