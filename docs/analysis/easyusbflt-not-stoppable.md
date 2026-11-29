# easyusbflt 为什么管理员也 stop 不掉

日期：2026-11-29 · 样本：`samples/os-easy/easyusbflt.sys`（51,736 B，x64，签名 Valid，武汉噢易云计算）
验证环境：GitHub Actions `windows-latest`（Windows Server 2025）

## 1. 结论先说

`sc stop easyusbflt` 报的是 **`ControlService FAILED 1052: The requested control is not valid for this service`**，
**不是**「拒绝访问」（那会是 5）。而且这个 1052 是**一次性的转折点**：

| 时点 | `sc query` 的状态 | `sc stop` 结果 |
|---|---|---|
| 刚启动 | `RUNNING (STOPPABLE, …)` | — |
| 第一次 stop 之后 | `RUNNING (NOT_STOPPABLE, …)` | **1052** |
| 之后任意次（含 SYSTEM） | 仍是 `NOT_STOPPABLE` | 立即 1052 |

也就是说：**第一次确实去卸载了，驱动侧没卸成功；SCM 随即把这个服务标记为「不可停」，本次开机内不再尝试。**
用户看到「怎么都停不掉」，看到的就是这个被标记之后的状态。

## 2. 排除了什么

| 猜测 | 证据 |
|---|---|
| 服务 DACL 不给管理员 STOP 权限 | `sc sdshow`：`(A;;CCDCLCSWRPWPDTLOCRSDRCWDWO;;;BA)` —— BA 含 **RP**(SERVICE_STOP) |
| 驱动没有卸载例程 | 静态：DriverEntry 里 `MOV [RBX+0x68], 0x16694`（0x68 = DRIVER_OBJECT.DriverUnload），且全程 `RBX` 未被改写 |
| 1052 是某个 NTSTATUS 映射来的 | runner 上实测：`0xC0000010→1`、`0xC000004F→282`、`0xC0000022→5`、`0xC0000120→995` —— **没有 1052** |
| 它是 minifilter（要用 fltmc） | `fltmc filters` 里没有 easyusbflt；导入表里也没有 `fltmgr.sys` |
| 设备名被占导致打不开 | `\\.\easyusbflt` / `\\.\EasyUsbFilter` 都是 Win32 2（没有该 DOS 链接） |

## 3. 它是什么

**WDM 设备过滤器**（不是 minifilter，也不是网络过滤）：挂在 USB 相关驱动栈上做管控。

```
导入：IoAttachDeviceToDeviceStack, IoDetachDevice, IoBuildDeviceIoControlRequest,
      PoCallDriver, ObOpenObjectByPointer, ObQueryNameString, IoAcquireRemoveLockEx …
字符串：\Driver\USBSTOR, \DRIVER\hidusb, \Driver\usbhub, \Driver\usbccgp,
        \Driver\usbprint, \Driver\usbaudio, \Driver\usbvideo, \Driver\DisplayLinkUsbPort,
        \DRIVER\*USB*（模式匹配）
安全：  D:P(A;;GA;;;SY)(A;;GA;;;BA)      ← 它自己的设备对象 DACL
        \Registry\Machine\System\CurrentControlSet\Control\Class
```

DriverEntry（入口跳板 `0x1939c` → `0x19008`）设置：

```
DriverObject->DriverUnload        = 0x16694
DriverObject->MajorFunction[0xe0] = 0x167fc   ; IRP_MJ_DEVICE_CONTROL
DriverObject->MajorFunction[0x70] = 0x167fc   ; IRP_MJ_CREATE
DriverObject->MajorFunction[0x80] = 0x167fc   ; IRP_MJ_CLOSE
DriverObject->MajorFunction[0x100]= 0x167fc   ; IRP_MJ_CLEANUP
```

卸载例程本身很短（0x16694）：

```asm
0x16694  SUB RSP, 0x28
0x16698  LEA RCX, [0x14340]        ; 某个全局锁/链表
0x1669f  CALL qword ptr [0x130a0]  ; 取锁
0x166a5  CALL 0x1225c              ; 主体（摘设备栈 / 释放引用）
0x166aa  LEA RCX, [0x14428]
0x166b1  ADD RSP, 0x28
0x166b5  JMP 0x1255c               ; 尾调用：释放锁并收尾
```

## 4. 最可能的原因

`NtUnloadDriver` 在内核里调用 `DriverUnload` 之后，还会检查这个驱动对象是否真的可以释放：
只要它**还挂在别人的设备栈上**（`IoAttachDeviceToDeviceStack` 之后没 `IoDetachDevice`），
或者还有未释放的引用，卸载就失败，SCM 把失败统一报成 **1052** 并把服务记为 `NOT_STOPPABLE`。

这与它的工作方式吻合：它按 `\DRIVER\*USB*` 模式往多套 USB 驱动栈上挂过滤设备；
runner 上没有 USB 设备，理论上应该干净，但实测第一次 stop 就失败了 —— 说明**摘链逻辑本身有遗漏**
（例如只摘了部分栈，或摘链依赖某个只有真实 USB 设备在场时才成立的条件）。

要精确到「哪一个设备栈没摘掉」，需要在真机上用 WinDbg：

```
!drvobj easyusbflt 2        ; 看 DriverUnload 与 DeviceObject 链
!devobj <每个 device>       ; 看 AttachedDevice 链是否还指着 easyusbflt
bp easyusbflt!<unload>      ; 停在卸载例程里，单步看它摘了几个
```

## 5. 对使用的意义

| 做法 | 结果 |
|---|---|
| `sc stop easyusbflt`（管理员/SYSTEM 都一样） | 首次可能真的尝试，之后固定 1052，服务状态 `NOT_STOPPABLE` |
| 再试 `sc start`/`sc stop` | 1052，直到重启 |
| `fltmc unload` | 不适用（它不是 minifilter） |
| `NtUnloadDriver` 直接调用 | 管理员令牌缺 `SeLoadDriverPrivilege`，返回 `0xC0000061`(1314)；即使提权也仍受同一卸载失败限制 |
| 重启 / 禁用其开机启动 | 唯一可靠方式 |

所以「管理员也关不掉」不是权限被设计成这样，而是**卸载失败后 SCM 把它锁成不可停**；
这也解释了为什么报错看起来像「不允许这个操作」而不是「拒绝访问」。

## 6. 复现

```bash
GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py
# Actions → easyusbflt / stop → Run workflow
```

脚本 `ci/easyusbflt_stop.ps1` 会打印服务 DACL、设备探测、NTSTATUS 映射表、
`sc stop` 前后两次 `sc query` 的状态对比，以及 `fltmc filters`。
