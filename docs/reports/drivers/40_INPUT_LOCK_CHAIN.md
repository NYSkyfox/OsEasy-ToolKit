# 40 · 键鼠锁 / 锁屏链：LockKeyboard.dll + systemoper!SYS_LockScreen + 调用方

> 纯静态分析（REA/Ghidra 12.1.4，未执行任何 Windows 二进制）。真实机日志 `samples/os-easy/MultiClient.txt` 仅作行为佐证。
> 标识：`LockKeyboard.dll` sha256 `5d2e1d0c…fe199`（PE32，ImageBase **0x10000000**）；`systemoper.dll` sha256 `099ec51e…ea20c`（PE32，ImageBase **0x10000000**）；`MultiClient.exe` sha256 `c04f7634…c79a9`（PE32）。
> 结论分级：**观测**＝指令/字符串/导入表直接可读；**推断**＝机理推导；**残余未知**＝本轮未取证。

## 一页速查

| 组件 | 手段 | 需要的权限 | 锁 | 解锁 | 是否需重启 |
|---|---|---|---|---|---|
| `KbFilter.sys`（内核） | 键盘类上过滤驱动，`IRP_MJ_DEVICE_CONTROL` 私有码 `0x000B2004`/`0x000B2008`（见 20 报告 §2） | 加载驱动＝SYSTEM/管理员 | 0x0B2004 | 0x0B2008 | 不需要（`sc stop` 即恢复；但有悬空过滤设备风险，见 20 报告） |
| `LockKeyboard.dll`（用户态） | `DefineDosDeviceW(DDD_RAW_TARGET_PATH)` 把 `\DosDevices\Kbd` 重定向到 `\Device\KeyboardClass0/1` → `CreateFileW("\\.\Kbd")` → `DeviceIoControl` | 能对键盘类设备 `GENERIC_WRITE` 打开句柄（推断＝管理员，见 §A.4） | `0xB2004` | `0xB2008` | 不需要（进程内即时生效，无持久化） |
| `systemoper.dll!SYS_LockScreen`（用户态） | `CreateDesktopA("MCLOCK Desktop")` + `SetThreadDesktop` + `SwitchDesktop` + 换壁纸 + 调 `LockKeyboard.dll` | 桌面对象 `GENERIC_ALL`（同 window station，桌面安全描述符默认允许本会话用户创建/切换） | `bLock != 0` | `bLock == 0`（同一导出） | 不需要；进程/线程退出后 MCLOCK 桌面对象随引用消失 |
| `MultiClient.exe` / `StudentLogic.dll` | 直接 `LoadLibraryW(L"LockKeyboard.dll")` + `GetProcAddress("DisableKeyboard"/"EnableKeyboard")` | 同上 | 调 Disable | 调 Enable | 不需要 |
| `Student.exe` / `Teacher.exe` | 同上（含 `LockKeyboard.dll` 与两个导出名） | 同上 | 同上 | 同上 | 不需要 |

---

## A. LockKeyboard.dll

### A.0 身份（观测）

| 项 | 值 | 证据 |
|---|---|---|
| 导出 | `DisableKeyboard` RVA 0x1000 / `EnableKeyboard` RVA 0x1010（仅 2 个） | `inspect_native_exports` ev_b24fecfe… |
| 导入 DLL | **仅 KERNEL32.dll**（其余全部为静态链接 CRT） | `inspect_pe_imports` ev_7db3eedf… |
| 与锁定真正相关的 API | `DefineDosDeviceW`、`CreateFileW`、`DeviceIoControl`、`GetLastError`、`GetLocalTime` | 同上 / 反编译 |
| 日志 API | `GetModuleFileNameA`、`OutputDebugStringA`、`DeleteFileA` | 同上 |
| PDB | `LockKeyboard.pdb`（GUID 6a821a6c-…，RSDS），源文件 `Lock.cpp` | Ghidra program info |
| 导出实现 | 导出函数只是布尔归一化壳：`CALL impl; NEG EAX; SBB EAX,EAX; NEG EAX; RET` → 返回 `impl() != 0` | 0x10001000 / 0x10001010 |
| 真正实现 | `DisableKeyboard` → `FUN_10001030`（RVA 0x1030）；`EnableKeyboard` → `FUN_10001420`（RVA 0x1420） | 反编译 |

### A.1 完整调用序列与 `Lock.cpp` 行号对应（观测）

两个函数**结构完全相同**（仅 IOCTL 码与日志文案不同），顺序是**线性两通道**，不是「失败才重试」：

```
DisableKeyboard(Lock.cpp) / EnableKeyboard
 1) DefineDosDeviceW(DDD_RAW_TARGET_PATH=1, L"Kbd", L"\\Device\\KeyboardClass0")   // 建/改 \DosDevices\Kbd 别名
    fail → 日志 A（Disable:21 / Enable:95）→ 继续
 2) CreateFileW(L"\\\\.\\Kbd", GENERIC_WRITE=0x40000000, FILE_SHARE_RW=3, NULL, OPEN_EXISTING=3, 0, NULL)
    → 存入模块全局 DAT_100160b4（**不 CloseHandle**）
    fail → 日志 B（Disable:28 / Enable:95′）→ 继续到 3)，句柄仍为 0xFFFFFFFF
 3) DeviceIoControl(h, 0xB2004(Disable) / 0xB2008(Enable), NULL,0, NULL,0, &nBytes, NULL)
    success → 跳过日志，直接进 4)
    fail    → 日志 C（Disable:36）
 4) DefineDosDeviceW(DDD_RAW_TARGET_PATH=1, L"Kbd", L"\\Device\\KeyboardClass1")   // 别名改指向第二键盘栈
    fail → 日志 D（Disable:44 / Enable:104′）→ **return 0**（唯一返回失败的分支）
 5) CreateFileW(L"\\\\.\\Kbd", …) 同 2)（覆盖同一全局句柄）
    fail → 日志 E **Lock.cpp:52**（Disable）/ **104**（Enable）→ 继续（无句柄检查）
 6) DeviceIoControl(h, 0xB2004 / 0xB2008, NULL,0, NULL,0, &nBytes, NULL)
    fail → 日志 F **Lock.cpp:58**（Disable）/ **111**（Enable）
 7) 无条件日志 **Lock.cpp:60** "Lock keyboard success" / **113** "UnLock keyboard success"
 8) MOV EAX,1 → return 1
```

**行号 ↔ 地址映射（指令立即数直接解码，观测）**：

| 源码行 | 地址 | 立即数 | 文案（证据字符串地址） |
|---|---|---|---|
| Lock.cpp:21 | 0x100010dd | 0x15 | `DisableKeyboard_DefineDosDevice Failed! Error:%d` @0x10012c50 |
| Lock.cpp:28 | 0x100011ed | 0x1c | `DisableKeyboard_CreateFile Failed! Error:%d` @0x10012cd0 |
| Lock.cpp:36 | 0x100011c7 | 0x24 | `DisableKeyboard_DeviceIoControl Failed! Error:%d` @0x10012cfc |
| Lock.cpp:44 | 0x10001277 | 0x2c | `DisableKeyboard_DefineDosDevice1 Failed! Error:%d` @0x10012d60 |
| **Lock.cpp:52** | 0x1000131f | **0x34** | `DisableKeyboard_CreateFile1 Failed! Error:%d` @0x10012d94 |
| **Lock.cpp:58** | 0x100013ae | **0x3a** | `DisableKeyboard_DeviceIoControl1 Failed! Error:%d` @0x10012dc4 |
| **Lock.cpp:60** | 0x100013f2 | **0x3c** | `Lock keyboard success` @0x10012df8 |
| Lock.cpp:104 | 0x100016ee | 0x68 | `EnableKeyboard_CreateFile1 …` |
| Lock.cpp:111 | 0x1000177d | 0x6f | `EnableKeyboard_DeviceIoControl1 …` |
| Lock.cpp:113 | 0x100017c1 | 0x71 | `UnLock keyboard success` |

日志格式串 `[%4d-%02d-%02d %02d:%02d:%02d][ERROR][%s,%d]%s` @0x10012c90，源文件名 `\Lock.cpp` @0x10012c84 → 与真机日志逐字符一致。
日志落盘函数 `FUN_10001a00`：`FUN_100018d0` 用 `GetModuleFileNameA(NULL,…)`（**宿主 EXE** 路径）换扩展名为 `.txt`；文件 >0x400000 (4 MB) 先 `DeleteFile` 轮转；`fopen("a+")` 追加失败则退回 `OutputDebugStringA`。**这就是 `MultiClient.txt` 的由来**（观测）。

`DefineDosDeviceW` 用法（观测）：`dwFlags` **恒为 1 = DDD_RAW_TARGET_PATH**，`lpDeviceName = L"Kbd"`（即 `\DosDevices\Kbd`，用户态可见为 `\\.\Kbd`），`lpTargetPath` 是**原始 NT 设备名** `\Device\KeyboardClass0|1`。全程**不出现 `DDD_REMOVE_DEFINITION`（0x2）**，也不出现 `DDD_EXACT_MATCH_ON_REMOVE`：代码从不删除别名，只反复覆盖，调用结束把别名留在 `\Device\KeyboardClass1`（不存在）上；因每次调用开头都重建，功能上不受影响。

### A.2 IOCTL 码与缓冲区（观测 + 解码）

| 用途 | 码值 | CTL_CODE 分解 | 输入缓冲 | 输出缓冲 |
|---|---|---|---|---|
| 锁定 | `0x000B2004` | `CTL_CODE(0x0B=FILE_DEVICE_KEYBOARD, Function=0x901, METHOD_BUFFERED=0, FILE_ANY_ACCESS=0)` | `NULL / 0` | `NULL / 0`（仅 `lpBytesReturned`） |
| 解锁 | `0x000B2008` | `CTL_CODE(0x0B, 0x902, METHOD_BUFFERED, FILE_ANY_ACCESS)` | `NULL / 0` | `NULL / 0` |

指令证据：0x10001175 `PUSH 0xb2004`、0x10001336 `PUSH 0xb2004`（Disable 两通道）；0x10001565 `PUSH 0xb2008`、0x10001726 `PUSH 0xb2008`（Enable 两通道）。参数按 `DeviceIoControl(h,code,NULL,0,NULL,0,&local_dc,NULL)` 压栈。

**与 `ntddkbd.h` 对照**：键盘类公开控制码的函数号只在 `0x0000`（QUERY_ATTRIBUTES）、`0x0001`（SET_TYPEMATIC）、`0x0002`（SET_INDICATORS）、`0x0008`（QUERY_TYPEMATIC）、`0x0010`（QUERY_INDICATORS）、`0x0020`（`QUERY_INDICATOR_TRANSLATION`）、`0x0100`（`INSERT_DATA`）等低区间；**不存在 0x901/0x902**。⇒ 这两个码不是 kbdclass 的公开 IOCTL，而是**私有码**，且与 20 报告里 `KbFilter.sys` 的控制码 `0x000B2004` **完全相同**。

因为 `KbFilter` 是挂在键盘类 FDO 之上的**上过滤驱动**，用户态对 `\Device\KeyboardClass0` 下发的 IOCTL 会先进入它的分发例程。⇒ **LockKeyboard.dll 只是 KbFilter 的用户态遥控器**，自己不含任何拦截逻辑（无驱动、无钩子、无 `BlockInput`）。

缓冲语义：`nInBufferSize = nOutBufferSize = 0`，METHOD_BUFFERED 下即零长「置模式」命令，**没有结构体**；模式值（20 报告称 `mode 2`＝全禁）由驱动内部状态决定，不从用户态传参。

### A.3 幂等性（观测 + 推断）

- **用户态无任何状态机**：没有 `if (已锁)` 判断、没有引用计数、没有 `CloseHandle`。重复 `DisableKeyboard` 会**再次**下发 `0xB2004`。
- **句柄泄漏**：全局 `DAT_100160b4` 被覆盖而旧句柄不关；单键盘机型每次调用泄漏 **1** 个设备句柄（通道 2 的 `CreateFile` 失败），双键盘机型泄漏 **2** 个。长时间反复锁/解锁（10 次/会话量级）不致失败，但属确定性泄漏。
- **别名不恢复**：调用结束别名停在 `\Device\KeyboardClass1`；任何第三方在两次调用之间 `CreateFile("\\.\Kbd")` 都会拿到 `ERROR_FILE_NOT_FOUND(2)`。
- **驱动侧幂等性（推断）**：锁定/解锁是「置位/清位」型私有控制码，重复下发同一码应等价；`EnableKeyboard` **不依赖**先前的 `DisableKeyboard`（`0xB2008` 可独立下发），也**不依赖**驱动内部计数——但这一条是推断：KbFilter 的分发实现本轮未逐指令复核（见 20 报告 §2 的控制码表）。
- **返回值不表达真实结果**：唯一返回 0 的路径是「通道 2 的 `DefineDosDeviceW` 失败」；两通道 `DeviceIoControl` 全失败也返回 **1 (TRUE)**（0x10001406 `MOV EAX,1` 在无条件日志之后）。⇒ 上层永远认为成功。

### A.4 打开 `\\.\Kbd` 需要什么权限（部分观测 + 残余未知）

**观测**：真机日志里通道 2 失败码是 `ERROR_FILE_NOT_FOUND(2)`，**不是** `ERROR_ACCESS_DENIED(5)`；且通道 1 从未产生任何日志行 ⇒ 在 `MultiClient.exe` 的调用上下文中，`DefineDosDeviceW` 与 `CreateFileW(GENERIC_WRITE)` **都成功了**。
**推断**：`DefineDosDeviceW` 要写 `\DosDevices` 对象目录项、`kbdclass` 设备对象的默认安全描述符通常只给 SYSTEM/Administrators 写权限 ⇒ 该调用者应为**管理员或 SYSTEM 上下文**（Os-Easy 学生端常以服务/高权限父进程拉起 MultiClient）。
**残余未知**：`\Device\KeyboardClass0` 的实际 ACL 由内核 `IoCreateDevice` 的默认 SD 决定，**静态不可从这两个 DLL 取得**；本轮未读取调用方进程的令牌/清单（`MultiClient.exe` 的 manifest 也未展开），因此「是否必须管理员」只有行为侧证据，没有 ACL 侧证据。

### A.5 为什么 `KeyboardClass1` 必失败（观测 + 推断）

1. `DefineDosDeviceW(DDD_RAW_TARGET_PATH, L"Kbd", L"\\Device\\KeyboardClass1")` **不校验目标是否存在**——它只写一条符号链接，`STATUS_SUCCESS`。这就是为什么日志里**没有** `DefineDosDevice1 Failed`（那才会 `return 0`）。
2. 单键盘栈的机器上 `\Device\KeyboardClass1` **根本不存在**（kbdclass 只创建一个类 FDO，第二个实例只在第二套键盘栈时出现）⇒ 紧接着的 `CreateFileW("\\.\Kbd")` 解析到不存在的目标，返回 `ERROR_FILE_NOT_FOUND = 2`——**与日志 `CreateFile1 Failed! Error:2` 完全吻合**。
3. 代码**不检查** `CreateFile` 失败后的句柄，直接对 `0xFFFFFFFF` 调 `DeviceIoControl` ⇒ `ERROR_INVALID_HANDLE = 6`——**与日志 `DeviceIoControl1 Failed! Error:6` 完全吻合**。这两条错误码的组合是「无句柄检查 + 别名指向不存在设备」的唯一自洽解释。
4. **设计意图（推断）**：厂商按「可能存在第二套键盘设备栈（PS/2 + USB，或远程注入的第二个 kbdclass 实例）」写的兼容代码，第二通道不是「重试」，而是「第二个设备实例」。在多键盘机型上它才会真正生效。
5. **后果**：末行 `Lock keyboard success`（Lock.cpp:60）**无条件打印**，`DisableKeyboard` 返回 TRUE ⇒ 学生端日志永远显示锁定成功，掩盖了「只有第一通道可能真正生效」这一事实。

---

## B. systemoper.dll `SYS_LockScreen`

### B.0 导出与入口（观测）

11 个导出：`SYS_AddToDomainSvr` / `SYS_GetDllFilePath` / `SYS_GetModuleFilePath` / `SYS_InternetSynchro` / **`SYS_LockScreen` @0x10009010** / `SYS_Login` / `SYS_RunCommand` / `SYS_RunProcess` / `SYS_ServerSynchro` / `SYS_Shutdown` / `SYS_UnJoinDomain`。

```
SYS_LockScreen(BYTE bLock, const wchar_t* wallpaperPath)      // __cdecl
  0x10009010  MOVZX ECX,[EBP+8] / PUSH [EBP+0xc] / CALL 0x10008bc0 / ADD ESP,8 / RET
  → FUN_10008bc0: 把 (bLock, wallpaperPath) 拷进栈结构 {BYTE; WCHAR[265]}，
                  CreateThread(NULL,0,FUN_10008010,&struct,0,NULL)，
                  WaitForSingleObject(h, INFINITE) + GetExitCodeThread + CloseHandle  ← **同步阻塞**
  → FUN_10008010(struct): 真正干活（下面两分支）
```

线程体内所有日志的源文件名 `%s` 实参为 `"FarLock"`（字符串 @0x1001b50c/0x1001b57c/0x1001b5ec/0x1001b834/0x1001b8f4…，出现 5+ 次）⇒ 源文件 `FarLock.cpp`。

### B.1 锁分支（`bLock != 0`）完整顺序（观测，地址 0x10008010 起）

| 步 | 动作 | 失败处理 / 证据 |
|---|---|---|
| 1 | `GetCurrentThreadId` → `GetThreadDesktop` → `OpenInputDesktop(0,FALSE,DESKTOP_READOBJECTS=0x100)` | — |
| 2 | `GetUserObjectInformationA(threadDesk, UOI_NAME=2, buf_thread)`、`GetUserObjectInformationA(inputDesk, UOI_NAME, buf_input)` | — |
| 3 | 内联字符串比较 `buf_input` vs `"MCLOCK Desktop"`（@0x1001b4fc） | **相等 ⇒ 日志 `this pc has been locked,desktopName %s` 并直接返回**（幂等保护，@0x1001b528） |
| 4 | `FUN_10007c00(&savedThreadName,&savedInputName,&savedWallpaper,&tile,&style)` 快照当前状态 | 返回 0 ⇒ 直接返回（不解锁也不锁） |
| 5 | 成功则 `SystemParametersInfoA(SPI_SETDESKWALLPAPER=0x14, 0xff, &savedWallpaper, 3)` + 日志 `restore the wallpaper` | — |
| 6 | **`CreateDesktopA("MCLOCK Desktop", NULL, NULL, 0, GENERIC_ALL=0x10000000, NULL)`**（@0x1001b5dc） | 之后**无条件**打印 `CreateDesktop Error Code = %d\n!!`（@0x1001b5f8，成功也打印 ⇒ 噪声日志）；句柄为 NULL ⇒ 日志 `fail to create desktop`（@0x1001b648）并返回 |
| 7 | `SystemParametersInfoW(SPI_SETSCREENSAVEACTIVE=0x11, 0, NULL, 2)`；`SystemParametersInfoA(0x73, 0xff, &buf, 0)` | — |
| 8 | 写 `HKCU\Control Panel\Desktop` 的 `TileWallpaper` / `WallpaperStyle`（`FUN_100078c0`） | — |
| 9 | **`SetThreadDesktop(hMCLOCK)`** | 仅置返回码，未校验 |
| 10 | **`SwitchDesktop(hMCLOCK)`** | 失败 ⇒ 日志 `SwitchDesktop Faill!   Error:%u`（@0x1001b710）并返回（此时键鼠未锁、桌面未切，安全落空） |
| 11 | 写 `TileWallpaper="0"` / `WallpaperStyle="2"`（`FUN_10007940`）；`FUN_10007a80` 备份状态（供解锁回读，解锁侧删 `backup.log`） | — |
| 12 | **`LoadLibraryW(L"LockKeyboard.dll")`**（@0x1001b788） | 失败 ⇒ 日志 `fail to load LockLeyboard  ,err code%d`（@0x1001b7c0，注意原文拼写 LockLeyboard）并返回 |
| 13 | `GetProcAddress(h,"DisableKeyboard")` → **直接调用**（无返回值检查）+ 日志 `disKeyboard %s` | — |
| 14 | 若 `PathFileExistsW(wallpaperPath)` → `SystemParametersInfoW(SPI_SETDESKWALLPAPER=0x14, 0, wallpaperPath, 3)`；否则日志 `the wallpaper path is invalid` | — |
| 15 | `FUN_100079f0()`（杂项收尾），线程退出 | — |

**结论**：`LoadLibraryW` **动态加载**（非静态导入——`systemoper.dll` 导入表中**没有** `LockKeyboard.dll`；`LockKeyboard.dll` 的 UTF-16 名串出现 **2** 次：0x1001b788（锁）、0x1001b88c（解锁））。DLL 名来源就是这两个内嵌 UTF-16 常量，无路径拼接、无版本后缀。

**关于 `LockWorkStation`**：`systemoper.dll` 静态导入 `USER32!LockWorkStation`（IAT @0x100191dc），但该槽的唯一代码引用在 **0x100070da**，属 `FUN_10006fb0`，与字符串 `Shutdown--lock` / `lock system faild`（@0x1001aecc / 0x1001ae60）同族 ⇒ **`SYS_LockScreen` 路径不调用 `LockWorkStation`**（观测：`SYS_LockScreen`→`FUN_10008bc0`→`FUN_10008010` 全文无此调用）；`LockWorkStation` 用于 `SYS_Shutdown` 的 lock 分支（推断，未逐指令确认）。

### B.2 锁定后的桌面结构 / `SetThreadDesktop` / 有无钩子

- **桌面结构**：在会话的同一 window station（`WinSta0`）下新建一个**独立 desktop 对象** `MCLOCK Desktop`。切过去后：旧桌面的所有窗口不可见、不接收输入；`MCLOCK` 桌面上**没有任何窗口**（锁屏画面实际是**桌面壁纸**，通过 `SPI_SETDESKWALLPAPER` 换成 `wallpaperPath`）。⇒ 所谓「锁屏界面」＝纯壁纸，不是窗口/程序。
- **`SetThreadDesktop` 的作用**：把**当前线程**绑定到 `MCLOCK` 桌面，使其后创建的窗口/钩子落在该桌面（否则线程仍属旧桌面，`SwitchDesktop` 后线程的窗口会「漂」在原桌面）。注意它必须在**尚未创建任何窗口/钩子**的线程上调用，否则 `ERROR_BUSY(170)`——这解释了为什么整个流程要**新开一个线程**再干活。
- **无输入钩子**：`systemoper.dll` 导入表无 `SetWindowsHookExW`、无 `BlockInput`、字符串中亦无 hook 相关项（观测）。鼠标键盘的**键屏蔽完全交给 `LockKeyboard.dll`+`KbFilter`**；桌面切换只负责「视觉 + 输入队列归属」。
- **无残留句柄管理**：锁分支创建的 `hMCLOCK` 未 `CloseDesktop`，随线程退出由内核回收；桌面对象因「当前活动桌面」被会话持有引用而存活，直到解锁切走。

### B.3 解锁路径（同一导出，对称参数）

`SYS_LockScreen(0, wallpaperPath)` → 同一 `FUN_10008010` 的 **else 分支**（`local_441 == 0`）：

| 步 | 动作 |
|---|---|
| 1 | `FUN_10007c00(...)` 快照；失败则**直接返回（不解锁）** ← 已知脆弱点 |
| 2 | `OpenDesktopA(savedThreadName, 0, FALSE, GENERIC_ALL)` → **`SetThreadDesktop`** |
| 3 | `OpenDesktopA(savedInputName, 0, FALSE, GENERIC_ALL)` → **`SwitchDesktop`**（切回原输入桌面） |
| 4 | `OpenDesktopA("MCLOCK Desktop", 0, FALSE, GENERIC_ALL)` → **`CloseDesktop`**（@0x1001b95c；仅关闭本进程刚打开的句柄，不解锁别人持有的） |
| 5 | `FUN_10007940` 读回 `TileWallpaper`/`WallpaperStyle`，`SystemParametersInfoA(0x14, 0, savedWallpaper, 3)` 恢复壁纸 |
| 6 | `LoadLibraryW(L"LockKeyboard.dll")` → `GetProcAddress("EnableKeyboard")` → **调用** + 日志 `enableKeyboard %s`（DLL 名 @0x1001b88c） |
| 7 | `FUN_100079f0()`；**`DeleteFileW(L"backup.log")`** |

**没有独立解锁导出**：11 个导出里只有 `SYS_LockScreen` 能解锁，靠 `bLock=0`。调用方若只传 1 不传 0，桌面就永久停在 `MCLOCK Desktop`——这正是现场「黑屏/只有壁纸、键鼠无反应」的成因（推断）。

### B.4 是否锁鼠标

**不显式锁**（观测：无 `BlockInput`、无鼠标钩子、无鼠标类 IOCTL、无 `ClipCursor`/`ShowCursor`）。鼠标在锁定后「无效」的原因是**切桌面**：输入（含鼠标）被路由到 `MCLOCK Desktop`，而该桌面**没有任何窗口**，点击无落点；同时旧桌面的光标不再绘制 ⇒ 表现为「鼠标消失/无响应」。该解释成立，但属**输入队列归属**而非鼠标屏蔽——严格说锁定期鼠标仍能移动硬件光标（若桌面绘制了它）。

---

## C. 调用方

### C.1 MultiClient.exe（观测为主）

**解析方式**：`LoadLibraryW` + `GetProcAddress`，无静态导入（`MultiClient.exe` 导入表里没有 `LockKeyboard.dll`）。

| 证据 | 地址 |
|---|---|
| `L"LockKeyboard.dll"`（UTF-16） | 0x4edd7c（xref 0x416219 / 0x4162e9） |
| `"DisableKeyboard"`（ANSI，GetProcAddress 名） | 0x4edd6c（xref **0x4161fd**） |
| `"EnableKeyboard"`（ANSI） | 0x4edda0（xref **0x4162cd**） |
| 包装 `DisableKeyboard` | `FUN_004161d0`（0x4161d0–0x41625d）：构 `std::string` 名 + `std::wstring` DLL 名 → `FUN_004169e0()`（模块单例）→ `FUN_00409850`（解析导出）→ `CALL [ptr]` |
| 包装 `EnableKeyboard` | `FUN_004162a0`（同构，名字换成 EnableKeyboard） |

**业务层**：`FUN_00418c90(int opt)` = 日志中的 `MouseAndKeyBoardLock`，带**状态缓存** `DAT_0051a770`（`opt` 与上次相同则**什么都不做**）：

```
FUN_00418c90(opt):
  if (DAT_0051a770 == opt) return;                 // 去抖/幂等
  if (opt == 0) { log "MouseAndKeyBoardLock Enable()";  FUN_004162a0(); /*EnableKeyboard*/  FUN_00416330(); /*DAT_00513004=1*/ }
  else          { log "MouseAndKeyBoardLock Disable()"; FUN_004161d0(); /*DisableKeyboard*/ FUN_00416260(); /*清 DAT_00513004 + 停对象*/ }
  DAT_0051a770 = opt;
```

⇒ **`opt == 0` → 输入恢复（EnableKeyboard）；`opt != 0` → 输入禁用（DisableKeyboard）**（日志标签描述的是「输入是否可用」；与 LockKeyboard 内部 `Disable=锁` 一致）。

**触发条件**：`FUN_0041ae10` 从配置对象读**整型键 `"lock"`**（`FUN_004d7080`/`FUN_004d5430`/`FUN_004d4090`/`FUN_004d47f0` 为 JSON 取值族），先日志 `Lock:%d`，再 `FUN_00418c90(value)`。三个调用点（`procedure_callers`）：**0x419100 / 0x419430 / 0x42db00**。
其中 **0x419100** 已展开：先 `FUN_00419260/00419290`、`TerminateProcess("AudioRender.exe")`、`SwitchDesktop(*(hdsk)(this+0x10c))`，然后 **写 `lock=1` → 调 0x41ae10 → 写 `lock=0` → 再调 0x41ae10** ⇒ 这是**会话复位/收尾**路径（先禁再恢复，净效果＝输入恢复可用）。

**对应哪个报文号（残余未知）**：`0x419430`、`0x42db00` 未展开，因此「9003 的哪条 cmd / 8040 / 8045 的哪条指令 / WS 9030」**未在静态证据上定名**；可确定的是它走**配置字典的 `lock` 键**（整型），而非独立工具函数。

### C.2 Student.exe / StudentLogic.dll / Teacher.exe（字符串级观测）

| 文件 | `LockKeyboard.dll` | `DisableKeyboard`/`EnableKeyboard` | `systemoper` | `MouseAndKeyBoardLock` | `MCLOCK` | `SYS_LockScreen` |
|---|---|---|---|---|---|---|
| MultiClient.exe | 有 | 有 | **无** | 有 | 无 | 无 |
| Student.exe | 有 | 有 | 有（UTF-16） | 无 | 无 | **无** |
| StudentLogic.dll | 有 | 有 | 无 | **有** | 无 | 无 |
| Teacher.exe | 有 | 有 | 无 | 无 | 无 | 无 |
| systemoper.dll | 有 | 有 | — | 无 | **有（3 处）** | **有** |

- 三个学生/教师进程**都直接 `LoadLibrary(L"LockKeyboard.dll")` + `GetProcAddress`** 锁键，可绕过 `systemoper` 独立锁键盘。
- `StudentLogic.dll` 同时含 `MouseAndKeyBoardLock`（与 `MultiClient.exe` 同源实现）⇒ 学生端逻辑库自带该路径。
- **`SYS_LockScreen` 在本样本集内没有按名字的调用方**：`Student.exe` 只解析 `SYS_RunCommand`/`SYS_RunProcess`（`grep 'SYS_'` 仅命中这两项）。⇒ 全屏锁屏的调用方应为样本外模块（服务端/其它组件），或按**序号 5** 调用（`GetProcAddress(h,(LPCSTR)5)`）——**残余未知**。
- **先后/重复**：同进程内重复下发同值被 `DAT_0051a770` 拦截；但 `MultiClient.exe` 与 `StudentLogic.dll` 若同时锁键，各自持有独立 `LockKeyboard.dll` 实例与独立 `DAT_100160b4`，**会重复下发 `0xB2004`**（推断：无跨进程互斥/无命名锁）。

---

## D. 与 `KbFilter.sys` 的关系（一句话 + 说明）

**一句话**：`KbFilter.sys` 才是**真正拦键的内核执行者**，`LockKeyboard.dll` 只是它用同一对私有码（`0x000B2004`/`0x000B2008`）操纵的**用户态遥控器**，而 `systemoper` 的 `SYS_LockScreen` 是**用户态桌面切换 + 壁纸遮挡**、顺手再遥控一次键屏蔽；三者**互补、不互斥**。

- `KbFilter` 未加载/未挂到键盘类设备栈时：`\Device\KeyboardClass0` 上没有处理器认识 `0xB2004`，`DeviceIoControl` 失败，但 LockKeyboard **仍然打印 success 并返回 TRUE** ⇒ **静默失效**（这是本链最危险的一处：日志无法区分真锁和假锁）。
- `systemoper` 的锁屏**强依赖** `LockKeyboard.dll`（第 12/13 步），不依赖 `KbFilter` 直接存在；但 `LockKeyboard` 的效果又取决于 `KbFilter`。
- 场景分工：`KbFilter`+`LockKeyboard`＝**只禁键鼠、不动桌面**（考试中禁输入、仍可见屏幕）；`systemoper!SYS_LockScreen`＝**全屏锁 + 禁键鼠**（下课/锁机）；两者可同时生效，解锁顺序建议**先解桌面再解键**（否则解键时看不到桌面）。

---

## 解锁操作手册（API 级，可执行步骤）

**前提**：在与锁定进程**同一会话**（同 window station，通常 `WinSta0`）的进程里执行；`SetThreadDesktop` 必须在**未创建任何窗口/钩子**的线程上调用。

### 1) 先解桌面（恢复界面）
```c
HDESK hIn = OpenInputDesktop(0, FALSE, DESKTOP_SWITCHDESKTOP|DESKTOP_READOBJECTS);
if (!hIn) hIn = OpenDesktopA(/*原桌面名，通常 "Default"*/ "Default", 0, FALSE, GENERIC_ALL);
SetThreadDesktop(hIn);            // 新线程内调用；失败 ERROR_BUSY 说明该线程已有窗口
SwitchDesktop(hIn);               // 切回可见桌面
HDESK hLock = OpenDesktopA("MCLOCK Desktop", 0, FALSE, GENERIC_ALL);
if (hLock) CloseDesktop(hLock);   // 关掉本进程句柄，桌面对象随后被销毁
```

### 2) 再解键盘（等价两条路，任选）
```c
// 路 A：走厂商 DLL（推荐，与厂商行为一致）
HMODULE h = LoadLibraryW(L"LockKeyboard.dll");
auto p = (BOOL(*)())GetProcAddress(h, "EnableKeyboard");
if (p) p();

// 路 B：直接下发等价控制码（不需要 LoadKeyboard.dll）
DefineDosDeviceW(DDD_RAW_TARGET_PATH, L"Kbd", L"\\Device\\KeyboardClass0");
HANDLE d = CreateFileW(L"\\\\.\\Kbd", GENERIC_WRITE, FILE_SHARE_READ|FILE_SHARE_WRITE,
                       NULL, OPEN_EXISTING, 0, NULL);
if (d != INVALID_HANDLE_VALUE) { DWORD n; DeviceIoControl(d, 0x000B2008 /*UNLOCK*/, NULL,0,NULL,0,&n,NULL); CloseHandle(d); }
```

### 3) 恢复壁纸与桌面参数
```c
SystemParametersInfoA(SPI_SETDESKWALLPAPER /*0x14*/, 0, /*原壁纸全路径*/, SPIF_UPDATEINIFILE|SPIF_SENDCHANGE /*3*/);
// 原壁纸可读：HKCU\Control Panel\Desktop\WallPaper
```

### 4) 彻底解除（进程已退出但设备仍被锁时）
```c
// a) 先确认别名是否被劫持（被指向 KeyboardClass1 时任何 \\.\Kbd 打开都会 ERROR_FILE_NOT_FOUND）
DefineDosDeviceW(DDD_RAW_TARGET_PATH|DDD_REMOVE_DEFINITION /*0x3*/, L"Kbd", NULL);   // 删别名
// b) 仍无法解键 → 从内核侧停过滤器（会成功停，但残留过滤设备，见 20 报告 §2 的蓝屏风险）
//    sc stop KbFilter   （恢复需 sc start KbFilter 或重启）
```

---

## 残余未知

1. **`\Device\KeyboardClass0` 的实际 ACL**：静态不可得（由内核 `IoCreateDevice` 默认 SD 决定，样本内无该设备的安全描述符）。「需管理员」只有行为侧证据（错误码 2 而非 5）。
2. **`KbFilter` 对 `0x0B2004/0x0B2008` 的处理是否计数型**：本轮未逐指令复核其分发例程；「幂等/置位型」为推断（依据 20 报告的控制码表与 `mode 2` 描述）。
3. **`SYS_LockScreen` 的报文触发点**：样本集内**无**按名字调用者；`MultiClient` 的 `lock` 键三个入口只展开了 `0x419100`，`0x419430`/`0x42db00` 未展开 ⇒ 416/9003/8040/8045/9030 的具体报文号未定名。
4. **`Student.exe` 是否按序号 5 调 `SYS_LockScreen`**：未取证（其 `GetProcAddress` 参数未逐个回读）。
5. **`MultiClient.exe` 自身的桌面切换代码用途**：它静态导入 `CreateDesktopA/SwitchDesktop/OpenInputDesktop/GetThreadDesktop/SetWindowsHookExW`，但无 `MCLOCK` 字符串，且 `SetWindowsHookExW` 的钩子类型未展开（`MultiClient.exe` 内未见 `MouseAndKeyBoardLock` 之外的锁屏实现）；属共享工具库还是另一套锁屏，未定。
6. **`FUN_00419260/00419290`、`FUN_00416260` 中被停掉的对象语义**（`FUN_00408b50`/`FUN_00402440`/`FUN_00413250`，回调 `FUN_00418c10`）：仅观测到「解锁分支会停止它」，其功能（定时器/监督器/钩子）未展开。
7. **`MultiClient.txt` 中 2024-10-09、2026-06-28 仅有两行 success（无 52/58 错误）**：可能来自双键盘栈机型或不同构建版本，无法从单份日志判定机型（日志是多机追加）。
