# 学生端管控组件的启动与停止（驱动 / 服务）

> 面向工具箱使用者：本文回答「这些管控组件是谁装的、什么时候生效、能不能停、停了能不能再起来」。
> 完整证据链见仓库外报告 `reports/drivers/`（`00_START_STOP_MATRIX.md` 为总表）。

## 1. 一句话结论

| 组件 | 靠什么生效 | 能不能当场停 | 停掉能不能当场再起 |
|---|---|---|---|
| 键鼠锁 | `LockKeyboard.dll`（用户态，无驱动） | 能，调 `EnableKeyboard()` | 能，调 `DisableKeyboard()` |
| 锁屏 | `systemoper.dll!SYS_LockScreen`（切空桌面 `MCLOCK Desktop`） | 能，`SwitchDesktop` 回默认桌面 | 能 |
| 网络管控 | `OeNetLimit.sys`（WFP callout） | 能，但**别卸驱动**，用 IOCTL `0x122048` 关开关 | ✅ 同一 IOCTL 反向写 |
| 应用管控 | `ProcFireWall.sys` + `DeviceControl_x64.exe` | `sc stop ProcFireWall` 可停 | ✅ 可重载（有竞态小概率） |
| USB 管控 | `easyusbflt.sys`（设备过滤器） | `sc stop` → **1052**，不动 | ❌ |
| 外设/资产 | `FbdATS.sys`（legacy FS 过滤） | `sc stop` → **0xC0000010**，无卸载例程 | ❌ 只能重启 |
| 反杀 | `ssdtTookit`/`mmcprotect`（`AntiHelper.dll` 装） | `mtpcpt` 可停；`mtdrpt` 用 `fltmc unload` | ⚠️ 会被 MMPC 重装 |
| 抓包 | `npf.sys` | 可停 | ✅ |

## 2. 安装链：一切都要重启才生效

学生端安装脚本：

```bat
DriverInstall.exe /S /DIR=%~dp0 /OPT=install /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit
shutdown -r -t 0
```

- `/dN` 的 N 最大到 **32**，**执行顺序按 N 升序**，与书写顺序无关；每个子安装器的返回码**被丢弃**，失败不中断。
- 六个子安装器里**只有 `OeNetLimitSetup.exe /InstallAndStart` 调过 `StartService`**；其余只做「落文件 + 建服务 + 改类 `UpperFilters`」。
- 因此 `shutdown -r` 不是多余动作：`FbdATS`=1、`ProcFireWall`=1、`easyusbflt` 被改写为 1、`OeNetLimit`=2、`KbFilter`=3（靠键盘类 UpperFilters 在开机时加载）。

## 3. 现场最常问的三件事

### 3.1 「键盘鼠标全没反应，屏幕黑着」

不是驱动锁的，是两件用户态的事叠加：

1. `systemoper.dll!SYS_LockScreen` 建了一个空桌面 `MCLOCK Desktop` 并 `SwitchDesktop` 过去 —— 所以看不到任何东西；
2. `LockKeyboard.dll!DisableKeyboard()` 把键盘类设备关了 —— 所以按什么都没用。

解除：`SwitchDesktop(OpenInputDesktop())` 切回默认桌面 + `EnableKeyboard()`。**不需要停任何服务，也不需要重启。**

### 3.2 「网络被限制了，想临时放开」

不要 `sc stop OeNetLimit`（它停掉之后就再也起不来了，见 §4）。用驱动自己的开关：

| IOCTL | 长度 | 作用 |
|---|---|---|
| `0x122048` `SET_SpeedControl` | `0xF534` | 写入策略。**整块填 0 即无任何规则**（等于不限速、不断网） |
| `0x122044` `GET_SpeedControl` | `0xF534` | 回读当前策略 |

结构：`0x533` 头部 + 表 B（`+0x533`，120 槽 × 0x100）+ 表 A（`+0x7D33`，120 槽 × 0x100），合计 `0xF534`。
头部里 `+0x02`=isDownLimit、`+0x3F`=disableInternet、`+0x40`=disableNet。**2026-11-29 实测**（windows-latest）：整块全 0 → 外网立即恢复；只置 `+0x3F=1` → 外网立即断。所以清整块是可靠的放开手段，别只动这两位。

### 3.3 「USB 不让用了」

`easyusbflt` 是设备过滤器，`sc stop` 固定返回 **1052**（SCM 自己拒绝，请求根本没下发内核），绕开 SCM 用 `NtUnloadDriver` 得到 `0xC0000061`。而且它的卸载例程**不 detach 已附加的过滤设备**，残留一个就会蓝屏 —— 所以别卸。

免重启的正解是走它的控制设备 `\\.\EasyUsbflt`（ACL：System/Administrators 有 GA）：

| IOCTL | 语义 |
|---|---|
| `0x9C412410` | **关闭管控、放行全部**（内部 `DAT_14420` 置 0） |
| `0x9C412414` | 重新开启管控 |
| `0x9C412404` / `0x9C412408` / `0x9C41240C` | 加 / 读 / 清空白名单 |
| `0x9C41241C` | 回读状态 |

前提：设备是**按需创建**的（只有一次 `START_DEVICE` 才建），机器上没有任何受管 USB 设备时 `\\.\EasyUsbflt` 打不开 —— 那时也谈不上被管控。

## 4. 为什么 `OeNetLimit` 停了就起不来

```
第一次加载：4 个 WFP callout 注册成功 → sc stop 时注销循环判断写反（id≠0 反而跳过、且传 id=0）
           ⇒ 4 个 callout GUID 永久留在 WFP 引擎里
第二次加载：FwpsCalloutRegister 撞上自己的 GUID → 0xC0220009 → 折叠成 0xC0000001
           ⇒ sc start 报「错误 31」
若 ImagePath 解析就失败（文件被改名/挪走）→ 连 DriverEntry 都没进 → 报「错误 2」
```

关键：**sublayer 与 callout 是两套命名空间**，sublayer 清到 0 不代表 callout 清掉了，所以「先删 sublayer 再起」不会成功。

## 5. 与本工具箱的关系

- `oseasy_toolkit/platform/win/keyboard_unlock.py` 用的是 `0x000B2004/0x000B2008` 这两个码，**码本身是对的**：它们就是 `KbFilter.sys` 的私有用码，也是 `LockKeyboard.dll` 下发的同一组码。
- 但它打开的是 `\\.\OeKbdFilter`（过滤器自己的控制设备）。实测全包**没有任何客户端**用这个设备名，客户端走的是 `\\.\Kbd`（= `\Device\KeyboardClass0`）让私有用码顺键盘类栈下发、由 `KbFilter` 在栈上拦下。
- 两条路都能到达同一个驱动，所以现有模块可用；建议补一条「优先 `\\.\Kbd`，失败回落 `\\.\OeKbdFilter`」的路径，与厂商行为一致。
- 屏幕黑着时不要只解键盘：那是 `systemoper.dll!SYS_LockScreen` 切到了空桌面 `MCLOCK Desktop`，还需 `SwitchDesktop(OpenInputDesktop())` 切回来。
