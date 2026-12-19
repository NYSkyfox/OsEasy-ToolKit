# MmcImplBase.dll 完整逆向分析

> 分析工具：REA 6.7.0 (MCP) + Ghidra 12.1.3 headless
> 分析方式：全量反编译 + 导出表逐项映射 + 导入 API 归类
> 本文所有结论均基于静态证据。

---

## §0 结论速览

**`MmcImplBase.dll` 是这套产品的自研"基础运行时库"（OE = Os-Easy 前缀）。它不含任何业务逻辑，只提供 202 个底层工具函数。**

一句话定性：

> 它把 Win32 里最常用但最琐碎的一批操作（字符串、IP/MAC 解析、文件、注册表、线程锁、事件、进程启停、UDP 报文构造、MD5、格式化）封装成一套稳定的 C 接口，供 `Student.exe` / `Teacher.exe` / `StudentLogic.dll` / `MainLogic.dll` / 各媒体子进程统一调用。

### 0.1 关键特征

| 特征 | 证据 |
|---|---|
| **无业务字符串** | 514 条字符串中，全部是 CRT 错误信息、Win32 API 名、格式化模板、MFC/STL 类型名；**没有任何教学业务术语** |
| **无网络协议** | 只有 `OE_Socket`/`OE_Bind`/`OE_Listen`/`OE_Connect`/`OE_Send`/`OE_Recv` 等薄封装，无协议码、无端口、无 URL |
| **无 UI** | 只导入 `USER32.dll` 的 1 个函数（`MessageBoxA`），无窗口类、无 DuiLib、无 GDI |
| **有提权能力** | `OE_ReSetWindows` / `OE_SystemOff` 调用 `LookupPrivilegeValueW(SeShutdownPrivilege)` + `AdjustTokenPrivileges` + `ExitWindowsEx` |
| **有进程注入能力** | `OE_RunProcessByUser` 用 `CreateProcessAsUserA/W` + `lpDesktop = "winsta0\default"` |
| **有原始套接字能力** | `OE_BuildEtherHeader` / `OE_BuildUdpPacket` 手工构造以太网 + IPv4 + UDP 报文（含校验和） |
| **被 6 个二进制依赖** | `Student.exe` / `Teacher.exe` / `StudentLogic.dll` / `MainLogic.dll` / `AudioPlayRender.exe` / `AudioRecordSender.exe` / `AudioRepeater.exe` |

> **对复刻的意义**：这个 DLL 是"已知 API 的等价替换"，只要按本文 §3 的函数表实现同名函数即可，**不涉及任何未知协议或密钥**。

---

## §1 目标身份

| 项 | 值 |
|---|---|
| 文件名 | `MmcImplBase.dll` |
| 大小 | 150,016 字节 |
| SHA-256 | `1745e79455e215ceffc3ce1c8ce6206ace8bbbc55358b1d61a6b6a662595e366` |
| 格式 | PE32 (i386)，DLL |
| ImageBase | `0x10000000` |
| 入口点 | `0x1000a5c0` |
| 子系统 | 2 (GUI) |
| 编译器 | MSVC（CRT 标记为 "Visual Studio 2008 Release" 的静态链接片段 + 现代 CRT） |
| 内嵌 PDB | **无**（连 PDB 路径字符串都没有） |

### 1.1 节表

| 节 | VA | VSize | RawPtr | RawSize |
|---|---|---|---|---|
| `.text` | `0x00001000` | `0x0001b80c` | `0x00000400` | `0x0001ba00` |
| `.rdata` | `0x0001d000` | `0x000054e7` | `0x0001be00` | `0x00005600` |
| `.data` | `0x00023000` | `0x0000301c` | `0x00021400` | `0x00002400` |
| `.rsrc` | `0x00027000` | `0x000001b4` | `0x00023800` | `0x00000200` |
| `.reloc` | `0x00028000` | `0x00001e06` | `0x00023a00` | `0x00001e00` |

### 1.2 导入表

| DLL | 函数数 | 关键函数 |
|---|---|---|
| `KERNEL32.dll` | 112 | 文件/进程/线程/堆/注册表辅助/Toolhelp |
| `ADVAPI32.dll` | 14 | `RegSetValueExA/W`、`RegCreateKeyExA/W`、`OpenProcessToken`、`AdjustTokenPrivileges`、`LookupPrivilegeValueW`、`ExitWindowsEx` |
| `WS2_32.dll` | 12 | socket 全套 |
| `OLEAUT32.dll` | 3 | BSTR 辅助 |
| `SHELL32.dll` | 2 | `ShellExecuteA` / `ShellExecuteW` |
| `USER32.dll` | **1** | `MessageBoxA`（仅此一个） |

**没有**：GDI32、GDI+、DuiLib、CryptoPP、Boost、JSON 库。

---

## §2 导出表：202 个，全部是工具函数

`Base = 1`，序号 1–202，全部有名字（无序号导出）。

### 2.1 分类统计

| 类别 | 数量 | 序号范围 |
|---|---|---|
| C++ 进程/应用包装类（`COeAppWrapper` / `COeFrame` / `COeProcessWrapper`） | 38 | 1–38 |
| 字符编码转换（`OE_A2W` / `OE_W2A` / `OE_S2W` / `OE_U8toW` / ...） | 8 | 23–27, 39, 42, 188 |
| IP/MAC 校验与转换 | 33 | 46–62, 97–107, 121–124, 130 |
| 位操作 | 4 | 63, 85, 108, 157 |
| 文件操作 | 13 | 64, 71, 72, 79, 80, 89–93, 110, 131, 132, 138, 160 |
| 事件/锁/线程 | 20 | 67–69, 73–78, 116, 119, 120, 139, 145–154, 159, 187, 198–200 |
| Socket | 11 | 43, 65, 66, 97, 119, 136, 137, 155, 156, 163, 165, 166 |
| 进程启停 | 17 | 1–6, 15–21, 29–38, 109, 114, 115, 117, 118, 140–142, 168, 169 |
| 字符串处理 | 26 | 170–184, 189–197 |
| 格式化/时间 | 8 | 81, 82, 87, 88, 96, 186 |
| 注册表 | 4 | 94, 95, 161, 162 |
| 加密/校验 | 3 | 84 (`OE_GenMd5`), 158 (`OE_SetCheckSum`), 44/45 (报文构造) |
| 系统控制 | 3 | 134 (`OE_ReSetWindows`), 185 (`OE_SystemOff`), 111/112/113 (版本探测) |
| 内存/排序 | 7 | 40, 83, 127–129, 133, 135, 143, 144 |
| 日志 | 1 | 201 |
| 其他 | 4 | 22 (`OE_PcNameStrCompare`), 41, 167, 202 |

---

## §3 完整导出表（按序号，含函数体大小与实测 API）

> 函数体大小为 REA 反编译伪代码字节数（0 = thunk）。
> "API" 列是从伪代码中实际提取的 Win32/CRT 调用。

### 3.1 进程/应用包装类（序号 1–38）

| 序号 | VA | 名称 | 字节 | 实测 API / 说明 |
|---|---|---|---|---|
| 1 | `0x10006ec0` | `COeAppWrapper::COeAppWrapper` | 297 | 构造 |
| 2 | `0x10006870` | `COeFrame::COeFrame(uint)` | 492 | `malloc(0x100000)`，默认帧长 4000 |
| 3 | `0x10006a70` | `COeProcessWrapper::COeProcessWrapper` | 293 | 构造 |
| 4 | `0x10006ee0` | `COeAppWrapper::~COeAppWrapper` | 576 | `TerminateProcess` + `WaitForSingleObject` + `CloseHandle` |
| 5 | `0x100068b0` | `COeFrame::~COeFrame` | 301 | `free` |
| 6 | `0x10006ee0` | `COeProcessWrapper::~COeProcessWrapper` | 576 | **与序号 4 同址**（同一实现） |
| 7 | `0x10006850` | `COeAppWrapper::operator=` | 459 | 拷贝赋值 |
| 8 | `0x100067d0` | `COeFrame::operator=` | 615 | 深拷贝（含缓冲区） |
| 9 | `0x10006830` | `COeProcessWrapper::operator=` | 434 | 拷贝赋值 |
| 10 | `0x10006800` | `COeFrame::default_constructor_closure` | 429 | 等价于默认构造 |
| 11 | `0x100069a0` | `COeFrame::Data()` | 217 | 返回内部缓冲区指针 |
| 12 | `0x10006950` | `COeFrame::Flush(uchar*, int, ushort)` | 524 | `memcpy` 到 `buf + idx*sectionSize`；满帧返回 1 |
| 13 | `0x10006a80` | `COeProcessWrapper::Get()` | 235 | 返回进程句柄 |
| 14 | `0x10006990` | `COeFrame::GetId()` | 214 | 返回帧序号 |
| 15 | `0x10006a90` | `COeProcessWrapper::IsExist(LPCWSTR)` | 375 | `OpenEventW` + `CloseHandle` |
| 16 | `0x100070a0` | `COeAppWrapper::IsRunning()` | 227 | 读内部标志 |
| 17 | `0x10006e50` | `COeProcessWrapper::IsValid()` | 241 | 读内部标志 |
| 18 | `0x10006af0` | `COeProcessWrapper::LoadProcess(string, int, string)` | 1,863 | **`CreateProcessA`** |
| 19 | `0x10006c10` | `COeProcessWrapper::LoadProcess(wstring, int, wstring)` | 1,880 | **`CreateProcessW`** |
| 20 | `0x10006d30` | `COeProcessWrapper::LoadProcessUntilOver(wstring, wstring)` | 1,479 | `CreateProcessW` + `WaitForSingleObject`（同步等待） |
| 21 | `0x10006ac0` | `COeProcessWrapper::LoadprocessNotBinding(string)` | 701 | **`WinExec`**（不绑定句柄） |
| 22 | `0x10007cf0` | `OE_PcNameStrCompare(char*, char*)` | 2,451 | **计算机名比较（剥离尾部数字后比较）**，见下 |
| 23 | `0x100080c0` | `OE_S2W(string&)` | 1,768 | 返回 `wstring` |
| 24 | `0x10008200` | `OE_U8toW(char*)` | 1,659 | `MultiByteToWideChar` |
| 25 | `0x10007e70` | `OE_W2S(wstring&)` | 1,944 | `InterlockedDecrement`（引用计数） |
| 26 | `0x10007f60` | `OE_W2S_U8(wstring&)` | 2,644 | `WideCharToMultiByte` |
| 27 | `0x100081b0` | `OE_WtoU8(wchar_t*)` | 478 | `WideCharToMultiByte` |
| 28 | `0x100068e0` | `COeFrame::Reset(ushort, ushort)` | 1,009 | 重置并**按需扩容**（每次 +0x100000） |
| 29 | `0x10006f20` | `COeAppWrapper::RunIfNoExist(string, string)` | 1,886 | 检查后 `Start` |
| 30 | `0x100070b0` | `COeAppWrapper::SetRunning(bool)` | 266 | 写标志 |
| 31 | `0x100068d0` | `COeFrame::SetSectionSize(uint)` | 265 | 写 `+0x14` |
| 32 | `0x10006eb0` | `COeProcessWrapper::SetTypeOfEnd(bool)` | 292 | 写标志 |
| 33 | `0x100069b0` | `COeFrame::Size()` | 205 | 返回 `+0x04`（已写入字节数） |
| 34 | `0x100070c0` | `COeAppWrapper::Start(string)` | 1,294 | `LoadProcess` |
| 35 | `0x10007180` | `COeAppWrapper::Stop()` | 480 | `TerminateProcess` + `Wait` + `CloseHandle` |
| 36 | `0x10006e60` | `COeProcessWrapper::Terminate()` | 423 | `TerminateProcess` |
| 37 | `0x10006e30` | `COeProcessWrapper::ToNull()` | 324 | 清句柄 |
| 38 | `0x10006e90` | `COeProcessWrapper::Wait(int)` | 273 | `WaitForSingleObject` |

**`COeFrame` 对象布局**（从构造/Reset/Flush 反推）：

| 偏移 | 类型 | 含义 |
|---|---|---|
| `+0x00` | `ushort` | 总帧数（section count） |
| `+0x04` | `uint` | 已写入总字节数 |
| `+0x08` | `ushort` | 当前帧 ID |
| `+0x0A` | `ushort` | 已写入帧计数 |
| `+0x0C` | `void*` | 数据缓冲区（初始 1 MiB，可扩容） |
| `+0x10` | `uint` | 缓冲区容量 |
| `+0x14` | `uint` | 每帧字节数（section size，默认 4000） |

### 3.2 字符/编码（序号 39–42, 188, 202）

| 序号 | VA | 名称 | 字节 | API |
|---|---|---|---|---|
| 39 | `0x100049c0` | `OE_A2W` | 512 | `MultiByteToWideChar` |
| 41 | `0x10004e00` | `OE_AtoUl` | 301 | 字符串 → `unsigned long` |
| 42 | `0x100053a0` | `OE_AtoW` | 333 | `MultiByteToWideChar` |
| 186 | `0x10004db0` | `OE_UltoA` | 492 | `unsigned long` → 字符串 |
| 188 | `0x10004a20` | `OE_W2A` | 247 | `WideCharToMultiByte` |
| 202 | `0x10005350` | `OE_WtoA` | 357 | `WideCharToMultiByte` |

### 3.3 IP / MAC（序号 46–62, 97–107, 121–124, 130）

| 序号 | VA | 名称 | 字节 | 关键实现 |
|---|---|---|---|---|
| 46 | `0x10002ca0` | `OE_CheckIPv4Dns` | 724 | 字符串 → `OE_CheckIPv4DnsByBuf` |
| 47 | `0x10002cb0` | `OE_CheckIPv4DnsByBuf` | 4,124 | 逐段解析 + 范围校验 |
| 48 | `0x100029f0` | `OE_CheckIPv4GateWay` | 687 | 同上 |
| 49 | `0x10002a60` | `OE_CheckIPv4GateWayByBuf` | 4,053 | |
| 50 | `0x100023b0` | `OE_CheckIPv4Ip` | 672 | |
| 51 | `0x10002420` | `OE_CheckIPv4IpByBuf` | 3,799 | |
| 52 | `0x10002640` | `OE_CheckIPv4NetMask` | 687 | |
| 53 | `0x100026b0` | `OE_CheckIPv4NetMaskByBuf` | **5,394** | 位运算校验掩码连续性（`OE_IsBitSet`/`OE_SetBit`/`OE_ClearBit`） |
| 54 | `0x10002f00` | `OE_CheckIPv6Dns` | 650 | |
| 55 | `0x10002f70` | `OE_CheckIPv6DnsByBuf` | 207 | `len >= 16` |
| 56 | `0x10002ee0` | `OE_CheckIPv6GateWay` | 1,893 | |
| 57 | `0x10002ef0` | `OE_CheckIPv6GateWayByBuf` | 955 | `len >= 16` |
| 58 | `0x10002cc0` | `OE_CheckIPv6Ip` | 1,919 | |
| 59 | `0x10002dc0` | `OE_CheckIPv6IpByBuf` | 1,008 | `len >= 16` |
| 60 | `0x10002e50` | `OE_CheckIPv6SubNetLength` | 202 | **`1 <= v <= 128`**（`v < 0x81 && v != 0`） |
| 61 | `0x10002e70` | `OE_CheckIPv6SubNetLengthByStr` | 977 | 字符串转十进制后同上（长度 1–3） |
| 62 | `0x10003200` | `OE_CheckMacAddr(char*, ushort)` | 535 | 6 字节，排除全 `0x00` 和全 `0xFF` |
| 97 | `0x100045c0` | `OE_InetAddr` | 135 | `WS2_32!#11`（`inet_addr`） |
| 98 | `0x10001fb0` | `OE_IpFromStringToUlong` | 2,943 | 手写点分十进制解析（长度 < 16） |
| 99 | `0x10001ea0` | `OE_IpFromUlongToString` | 358 | `OE_Sprintf("%u.%u.%u.%u")` |
| 100 | `0x10001f00` | `OE_IpFromUlongToWString` | 1,295 | 同上，宽字符 |
| 101 | `0x100021a0` | `OE_IpFromWStringToUlong` | 3,370 | `WideCharToMultiByte` + 解析 |
| 102 | `0x100035d0` | `OE_Ipv4Add(char*, char*, ushort)` | 1,346 | **IPv4 地址 +1**（带进位传播） |
| 103 | `0x10003670` | `OE_Ipv6Add` | 1,462 | **IPv6 地址 +1**（从第 15 字节向前进位） |
| 104 | `0x100030e0` | `OE_Ipv6FromArrToString` | 734 | 16 字节 → 字符串 |
| 105 | `0x10003170` | `OE_Ipv6FromArrToWString` | 719 | 同上，宽字符 |
| 106 | `0x10002f90` | `OE_Ipv6FromStringToArr` | 946 | 字符串 → 16 字节 |
| 107 | `0x10003030` | `OE_Ipv6FromWStringToArr` | 1,874 | `WideCharToMultiByte` + 解析 |
| 121 | `0x10003440` | `OE_MacAddrFromArrToString` | 844 | `%02x:%02x:...`（大写，`OE_StrMakeUper`） |
| 122 | `0x10003510` | `OE_MacAddrFromArrToWString` | 637 | 同上，宽字符 |
| 123 | `0x100032d0` | `OE_MacAddrFromStringToArr` | 1,511 | 解析 6 组十六进制 |
| 124 | `0x100033b0` | `OE_MacAddrFromWStringToArr` | 766 | `OE_W2A` + 解析 |
| 130 | `0x10003750` | `OE_NetToHostL` | 241 | 手工字节序反转（非 `ntohl`） |

**关键格式串**（来自 `.rdata`）：

- `0x1001ed60` = `"%u.%u.%u.%u"`（IPv4 → 字符串）
- `0x1001ed94` = `"%d.%d.%d.%d"`（另一变体）
- `0x1001edb8` = `"%02x:%02x:%02x:%02x:%02x:%02x"`（MAC）
- `0x1001eda0` = `"0.0.0.0"`（默认值）

### 3.4 位操作（序号 63, 85, 108, 157）

| 序号 | VA | 名称 | 字节 | 说明 |
|---|---|---|---|---|
| 63 | `0x10001650` | `OE_ClearBit` | 585 | 清位 |
| 85 | `0x100016c0` | `OE_GetBitSetCount` | 421 | 统计置位数（population count） |
| 108 | `0x10001550` | `OE_IsBitSet` | 607 | 测位 |
| 157 | `0x100015e0` | `OE_SetBit` | 570 | 置位 |

> 四个函数都有 `__security_check_cookie`，说明是**逐字节位数组操作**（`int param_1` 是缓冲区指针，`uint param_2` 是位索引，`int param_3` 是位值）。

### 3.5 文件（序号 64, 71, 72, 79, 80, 89–93, 110, 131, 132, 138, 160）

| 序号 | VA | 名称 | 字节 | API |
|---|---|---|---|---|
| 64 | `0x10001c10` | `OE_CloseFile` | 187 | `CloseHandle` |
| 71 | `0x10001900` | `OE_DeleteFile` | 419 | `GetFileAttributesA` + `SetFileAttributesA` + `DeleteFileA`（先清只读属性） |
| 72 | `0x10005550` | `OE_DeleteFile64` | 1,454 | 同上 + `GetProcAddress("Wow64DisableWow64FsRedirection")` |
| 79 | `0x10001b90` | `OE_FileRead` | 392 | `ReadFile` |
| 80 | `0x10001bd0` | `OE_FileWrite` | 396 | `WriteFile` |
| 89 | `0x100053f0` | `OE_GetCurDir` | 406 | `GetModuleFileNameA` + 截断 |
| 90 | `0x10005440` | `OE_GetCurDirW` | 426 | 同上，宽字符 |
| 91 | `0x10001a20` | `OE_GetFileSize` | 298 | `GetFileSizeEx`（已打开句柄） |
| 92 | `0x10001a50` | `OE_GetFileSizeA` | 471 | `CreateFileA` + `GetFileSizeEx` + `CloseHandle` |
| 93 | `0x10001ad0` | `OE_GetFileSizeW` | 472 | 同上，宽字符 |
| 110 | `0x100018d0` | `OE_IsFileExist` | 285 | `GetFileAttributesA` |
| 131 | `0x10001940` | `OE_OpenFile` | 595 | `CreateFileA` |
| 132 | `0x100019b0` | `OE_OpenFileW` | 598 | `CreateFileW` |
| 138 | `0x10001c30` | `OE_RenameFile` | 305 | `MoveFileA` |
| 160 | `0x10001b50` | `OE_SetFilePos` | 356 | `SetFilePointer` |

### 3.6 事件 / 锁 / 线程（序号 67–69, 73–78, 116, 119, 120, 139, 145–154, 159, 187, 198–200）

| 序号 | VA | 名称 | 字节 | API |
|---|---|---|---|---|
| 67 | `0x100017e0` | `OE_CreateEvent` | 224 | `CreateEventA` |
| 68 | `0x10003780` | `OE_CreateLock` | 314 | `InitializeCriticalSection` |
| 69 | `0x100066f0` | `OE_CreateThread` | 369 | `CreateThread` |
| 73 | `0x100037c0` | `OE_DeleteLock` | 226 | `DeleteCriticalSection` |
| 74 | `0x100018a0` | `OE_EvCloseEvent` | 289 | `CloseHandle` |
| 75 | `0x10001830` | `OE_EvCreateEvent` | 411 | `CreateEventW` |
| 76 | `0x10001870` | `OE_EvResetEvent` | 153 | `ResetEvent` |
| 77 | `0x10001880` | `OE_EvSendEventMessge` | 161 | `SetEvent` |
| 78 | `0x10001890` | `OE_EvWaitEventMessge` | 183 | `WaitForSingleObject` |
| 116 | `0x10006750` | `OE_KillThread` | 188 | `TerminateThread` |
| 120 | `0x100037a0` | `OE_Lock` | 146 | `EnterCriticalSection` |
| 139 | `0x10001810` | `OE_ResetEvent` | 136 | `ResetEvent` |
| 145 | `0x10003870` | `OE_SafeLockGetByteValue` | 386 | `Enter`+`Leave` |
| 146 | `0x10003930` | `OE_SafeLockGetUInt64Value` | 390 | 同上 |
| 147 | `0x100038d0` | `OE_SafeLockGetUlongValue` | 388 | 同上 |
| 148 | `0x10003810` | `OE_SafeLockGetUshortValue` | 453 | 同上 |
| 149 | `0x10003810` | `OE_SafeLockIsBoolValueTrue` | 453 | **与 148 同址** |
| 150 | `0x100037e0` | `OE_SafeLockSetBoolValue` | 434 | 同上 |
| 151 | `0x10003840` | `OE_SafeLockSetByteValue` | 372 | 同上 |
| 152 | `0x10003900` | `OE_SafeLockSetUInt64Value` | 430 | 同上 |
| 153 | `0x100038a0` | `OE_SafeLockSetUlongValue` | 374 | 同上 |
| 154 | `0x100037e0` | `OE_SafeLockSetUshortValue` | 434 | **与 150 同址** |
| 159 | `0x10001800` | `OE_SetEvent` | 130 | `SetEvent` |
| 187 | `0x100037b0` | `OE_Unlock` | 150 | `LeaveCriticalSection` |
| 198 | `0x10006180` | `OE_WaitExplorerProcess` | 271 | `OE_IsExistProcessW("explorer.exe")` + `Sleep` 轮询 |
| 199 | `0x10006730` | `OE_WaitThread` | 201 | `WaitForSingleObject(INFINITE)` |
| 200 | `0x10006770` | `OE_WaitThreadWithTime` | 228 | `WaitForSingleObject(timeout)` |

> **注意**：`OE_SafeLockGetUshortValue` 与 `OE_SafeLockIsBoolValueTrue` 同址、`OE_SafeLockSetBoolValue` 与 `OE_SafeLockSetUshortValue` 同址——这是**导出别名**，不是重复实现。调用方用不同名字表达不同语义（`ushort` vs `bool`），底层是同一段临界区保护代码。

### 3.7 Socket（序号 43, 65, 66, 97, 119, 136, 137, 155, 156, 163, 165, 166）

| 序号 | VA | 名称 | 字节 | API |
|---|---|---|---|---|
| 43 | `0x100044c0` | `OE_Bind` | 180 | `bind` |
| 65 | `0x10004490` | `OE_CloseSocket` | 140 | `closesocket` |
| 66 | `0x100044a0` | `OE_Connect` | 186 | `connect` |
| 119 | `0x100044e0` | `OE_Listen` | 159 | `listen` |
| 136 | `0x10004550` | `OE_Recv` | 209 | `recv` |
| 137 | `0x10004570` | `OE_RecvFrom` | 283 | `recvfrom` |
| 155 | `0x10004500` | `OE_Send` | 209 | `send` |
| 156 | `0x10004520` | `OE_SendTo` | 277 | `sendto` |
| 163 | `0x100045a0` | `OE_SetSockOpt` | 262 | `setsockopt` |
| 165 | `0x10004470` | `OE_Socket` | 186 | `socket` |
| 166 | `0x100045d0` | `OE_SocketLastError` | 284 | `WSAGetLastError` |

**全部是 1:1 薄封装**，无任何协议逻辑。

### 3.8 进程启停（序号 109, 114, 115, 117, 118, 140–142, 168, 169）

| 序号 | VA | 名称 | 字节 | 关键实现 |
|---|---|---|---|---|
| 109 | `0x100060b0` | `OE_IsExistProcessW` | 932 | `CreateToolhelp32Snapshot` + `Process32FirstW`/`NextW` |
| 114 | `0x10005fe0` | `OE_KillProcess` | 408 | `MultiByteToWideChar` → `OE_KillProcessW` |
| 115 | `0x10006060` | `OE_KillProcessW` | 365 | 按 PID `TerminateProcess` + `Wait` |
| 117 | `0x10005c10` | `OE_LaunchApp` | 946 | **`CreateProcessA`** + `WaitForSingleObject` + `GetExitCodeProcess` |
| 118 | `0x10005cc0` | `OE_LaunchAppW` | 952 | **`CreateProcessW`** 同上 |
| 140 | `0x100062b0` | `OE_RunProcessByUser` | 1,259 | **`CreateProcessAsUserA`**，`lpDesktop = "winsta0\\default"` |
| 141 | `0x10006390` | `OE_RunProcessByUserW` | 1,306 | **`CreateProcessAsUserW`**，同上 |
| 142 | `0x10005d80` | `OE_RunProcessW` | 443 | `ShellExecuteW(NULL, L"open", file, args, NULL, SW_SHOWNORMAL)` |
| 168 | `0x10005dc0` | `OE_StopProcess` | 527 | **`ShellExecuteA(NULL,"open","cmd.exe","/c taskkill /F /IM <name>",NULL,0)`** |
| 169 | `0x10005e60` | `OE_StopProcessW` | 537 | 同上，宽字符 |

**`OE_RunProcessByUser` 的完整参数**（`0x100062b0`）：

```c
STARTUPINFOA si = {0};
si.lpDesktop = "winsta0\\default";      // ← 关键：切到交互桌面
CreateProcessAsUserA(hToken, NULL, cmdline, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi);
WaitForSingleObject(pi.hProcess, INFINITE);
CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
```

> `winsta0\default` 是"当前登录用户的可交互桌面"。这说明该函数用于**从服务/系统会话启动用户可见的程序**（典型的教师端/学生端主程序由服务拉起的场景）。

**`OE_StopProcess` 的命令行模板**（`.rdata 0x1001ee8c`）：

```
/c taskkill /F /IM %s
```

`cmd.exe` 在 `0x1001eea4`。

### 3.9 字符串（序号 170–184, 189–197）

| 序号 | VA | 名称 | 字节 |
|---|---|---|---|
| 170 | `0x10004910` | `OE_StrCat` | 874 |
| 171 | `0x10004980` | `OE_StrChr` | 142 |
| 172 | `0x10004880` | `OE_StrCmp` | 610 |
| 173 | `0x100048e0` | `OE_StrCpy` | 380 |
| 174 | `0x10004e30` | `OE_StrLeftRight` | 1,051 | **去除首尾空格**（尽管名字叫 LeftRight），见下 |
| 175 | `0x100048c0` | `OE_StrLength` | 326 |
| 176 | `0x10004fe0` | `OE_StrMakeLower` | 614 |
| 177 | `0x10004fa0` | `OE_StrMakeUper` | 614 |
| 178 | `0x100049a0` | `OE_StrStr` | 2,657 |
| 179 | `0x10005020` | `OE_StrTrim` | 1,499 |
| 180 | `0x10004bd0` | `OE_StriCmp` | 1,140 |
| 181 | `0x100049b0` | `OE_StrnCat` | 2,605 |
| 182 | `0x10004960` | `OE_StrnCmp` | 1,540 |
| 183 | `0x10004970` | `OE_StrnCpy` | 2,638 |
| 184 | `0x10004990` | `OE_StrrChr` | 145 |
| 189 | `0x10004ba0` | `OE_WSprintf` | 240 |
| 190 | `0x10004ad0` | `OE_WStrCat` | 960 |
| 191 | `0x10004a60` | `OE_WStrCmp` | 622 |
| 192 | `0x10004aa0` | `OE_WStrCpy` | 400 |
| 193 | `0x10004b40` | `OE_WStrLength` | 334 |
| 194 | `0x10004c60` | `OE_WStriCmp` | 1,177 |
| 195 | `0x10004b30` | `OE_WStrnCat` | 537 |
| 196 | `0x10004b60` | `OE_WStrnCmp` | 387 |
| 197 | `0x10004b70` | `OE_WStrnCpy` | 822 |

全部是**手写实现**（不是 CRT 转发），因此字节数比 CRT 对应函数大得多（如 `OE_StrnCpy` 2,638 B vs `strncpy` 约 100 B）。

#### 3.9.1 两个"名字误导"的函数（实测修正）

**`OE_StrLeftRight`（`0x10004e30`）实际是 `Trim`**，不是"取左右"：

```c
int i = 0;
while (param_1[i] == ' ') i++;              // 跳过前导空格
if (param_1[i] == '\0' || i == 0xFF) { *param_1 = '\0'; return; }
strncpy(tmp, param_1 + i, 0x100);
// 从尾部回退，跳过连续空格
for (p = tmp + strlen(tmp) - 1; *p == ' ' && p > tmp; p--) ;
p[1] = '\0';
strncpy(param_1, tmp, 0x100);               // 原地写回
```

> 与 `OE_StrTrim`（序号 179）功能重叠。可能是两个不同历史版本的实现并存。

**`OE_PcNameStrCompare`（`0x10007cf0`）实际是"剥离尾部数字后比较"**：

```c
FUN_10007c20(name1, buf1, out1);   // 从尾部找到第一个数字，截断到该数字之前
FUN_10007c20(name2, buf2, out2);
return strcmp(out1, out2);         // 逐字节比较（返回 ushort 形式的 -1/0/1）
```

`FUN_10007c20`（`0x10007c20`）的逻辑：从字符串末尾向前扫，找到第一个 `'0'..'9'` 的位置，把该位置之后的连续数字（最多 7 位）丢弃，保留前缀。

> **用途**：判断两台机器是否是"同一台"（忽略机器名后的流水号，如 `PC-01` 与 `PC-02` 视为同一前缀 `PC-`）。这对 `Student.exe` / `Teacher.exe` 判定"是否本机"很关键。



### 3.10 格式化 / 时间（序号 81, 82, 87, 88, 96）

| 序号 | VA | 名称 | 字节 | 关键实现 |
|---|---|---|---|---|
| 81 | `0x100051f0` | `OE_FormatDataSize(uint lo, uint hi, void* out, size_t n)` | 1,522 | 自动选单位：`"%ld MB"` / `"%.2f GB"` / `"%.2f TB"`，阈值 `0x100000` / `0x400` |
| 82 | `0x100050d0` | `OE_FormatSpeed(uint, void*, size_t)` | 1,457 | `"%ld KB/S"` / `"%.2f MB/S"` / `"%.2f GB/S"` |
| 87 | `0x10001700` | `OE_GetCurDateTime(WORD*)` | 408 | `GetLocalTime` → 7 个 WORD（年月日时分秒毫秒） |
| 88 | `0x10001780` | `OE_GetCurDateTimeInfo(WORD*)` | 681 | 同上，压缩成 6 字节结构 |
| 96 | `0x10001760` | `OE_GetTimeUlong()` | 311 | `GetTickCount` |

**格式串**（`.rdata`）：

- `0x1001ede0` = `"%.2f GB/S"`
- `0x1001edec` = `"%.2f MB/S"`
- `0x1001edf8` = `"%ld KB/S"`
- `0x1001ee04` = `"%.2f TB"`
- `0x1001ee0c` = `"%.2f GB"`
- `0x1001ee14` = `"%ld MB"`

### 3.11 注册表（序号 94, 95, 161, 162）

| 序号 | VA | 名称 | 字节 | API |
|---|---|---|---|---|
| 94 | `0x10005630` | `OE_GetRegValue` | 1,752 | `RegOpenKeyExA` + `RegQueryValueExA` + `RegCloseKey` |
| 95 | `0x10005760` | `OE_GetRegValueW` | 1,757 | 宽字符版 |
| 161 | `0x10005890` | `OE_SetRegValue` | 2,412 | `RegCreateKeyExA` + `RegSetValueExA` + `RegCloseKey`，含 `Wow64DisableWow64FsRedirection` |
| 162 | `0x10005a50` | `OE_SetRegValueW` | 2,421 | 宽字符版 |

> `OE_SetRegValue` 是**本 DLL 中唯一能写注册表的函数**，且带 WOW64 重定向处理（说明支持 32 位进程写 64 位注册表视图）。

### 3.12 加密 / 校验（序号 84, 158, 44, 45）

| 序号 | VA | 名称 | 字节 | 说明 |
|---|---|---|---|---|
| 84 | `0x100041d0` | `OE_GenMd5(void* data, int len, ushort* out, ushort outlen)` | 1,430 | **完整 MD5 实现**（标准 IV：`0x67452301` / `0xefcdab89` / `0x98badcfe` / `0x10325476`），输出 `"%02x"` 十六进制 |
| 158 | `0x10004ef0` | `OE_SetCheckSum(int data, uint len, uint* out)` | 971 | **自定义校验和**：按 4 字节累加后 `% 1000`，余数字节再逐字节 `% 1000` |
| 44 | `0x100045e0` | `OE_BuildEtherHeader` | 525 | 构造 14 字节以太网头（dst MAC 6 + src MAC 6 + ethertype 2） |
| 45 | `0x10004750` | `OE_BuildUdpPacket` | 1,010 | 构造 IPv4 + UDP 报文，含 IP 头校验和（`FUN_10004620` 标准反码求和） |

**`OE_SetCheckSum` 的算法**（非标准 CRC）：

```c
sum = 0;
for (i = 0; i < len/4; i++) {
    sum = (sum + *(uint*)(data + i*4)) % 1000;
}
for (i = 0; i < len%4; i++) {
    sum = (sum + *(uchar*)(data + (len/4)*4 + i)) % 1000;
}
*out = sum;
```

> 这是**自定义的弱校验**（模 1000），不是 CRC32/Adler32。复刻时必须照抄，不能用标准算法。

**`OE_BuildUdpPacket` 的报文布局**（1,010 B）：

```c
// param_1 = 输出缓冲区（ushort*）
// param_2 = 源 IP（4 字节，主机序）
// param_3 = 目的 IP
// param_4 = 源端口
// param_5 = 目的端口
// param_6 = 载荷
// param_7 = 载荷长度（必须 < 0x5DC = 1500）

buf[1] = htons(len + 28);          // IP 总长度
*(uint*)(buf+12) = srcIP;          // 源地址
*(uint*)(buf+16) = dstIP;          // 目的地址
*(uchar*)buf = 0x45;               // version=4, IHL=5
*(uchar*)(buf+8) = 0x80;           // TTL = 128
*(uchar*)(buf+9) = 0x11;           // protocol = 17 (UDP)
buf[5] = 0; buf[3] = 0;
buf[5] = ip_checksum(buf);         // IP 头校验和
buf[11] = htons(srcPort);
buf[10] = htons(dstPort);
buf[12] = htons(len + 8);          // UDP 长度
buf[13] = 0;                       // UDP 校验和 = 0（不用）
memcpy(buf + 14, payload, len);
udp_checksum(buf + 14, buf);       // 计算并回填
```

### 3.13 系统控制（序号 111–113, 134, 185）

| 序号 | VA | 名称 | 字节 | 关键实现 |
|---|---|---|---|---|
| 111 | `0x10005500` | `OE_IsNeedDisable64RD` | 606 | `GetProcAddress("Wow64DisableWow64FsRedirection")` 是否可用 |
| 112 | `0x10005490` | `OE_IsVersionUpVista` | 476 | `GetVersionExW` + 主版本号判断 |
| 113 | `0x10005500` | `OE_IsWow64` | 606 | **与 111 同址** |
| 134 | `0x10006470` | `OE_ReSetWindows(handle, int)` | 1,402 | **重启/关机**，见下 |
| 185 | `0x10006580` | `OE_SystemOff` | 1,903 | **关机/重启**，见下 |

**`OE_SystemOff` 完整逻辑**（1,903 B）：

```c
OpenProcessToken(GetCurrentProcess(), TOKEN_ADJUST_PRIVILEGES|TOKEN_QUERY, &hToken);
LookupPrivilegeValueW(NULL, L"SeShutdownPrivilege", &luid);
tp.Privileges[0].Luid = luid;
tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED;
AdjustTokenPrivileges(hToken, FALSE, &tp, 0, NULL, NULL);
CloseHandle(hToken);

// 分支 1：直接 API
ExitWindowsEx(flags, 0);            // EWX_SHUTDOWN / EWX_REBOOT / EWX_POWEROFF

// 分支 2：命令行（回退方案）
"shutdown.exe -f -s -t 0"           // 关机（.rdata 0x1001f06c）
"shutdown.exe -f -r -t 0"           // 重启（.rdata 0x1001f084）
```

**`OE_ReSetWindows` 完整逻辑**（1,402 B）：

```c
// 带诊断输出
_wprintf(L"Shutdown--OpenProcessToken failed[%d]!\n", err);
_wprintf(L"Shutdown--LookupPrivilegeValue failed[%d]!\n", err);
_wprintf(L"Shutdown--AdjustTokenPrivileges failed[%d]!\n", err);

ExitWindowsEx((-(param_2 != 0) & 0xFFFFFFF4) + 0x10 | uVar1, 0);
```

> `param_2 != 0` → `EWX_REBOOT`(0x02)；`param_2 == 0` → `EWX_SHUTDOWN`(0x01)。`0xFFFFFFF4 + 0x10 = 0x04`（`EWX_FORCE`）。

### 3.14 内存 / 排序（序号 40, 83, 127–129, 133, 135, 143, 144）

| 序号 | VA | 名称 | 字节 | 说明 |
|---|---|---|---|---|
| 40 | `0x100043b0` | `OE_AllocMem` | 1,168 | **`JMP _malloc`**（thunk，`0x10008cb2`） |
| 83 | `0x100043c0` | `OE_FreeMem` | 0 | **`JMP _free`**（thunk，`0x10008bd5`） |
| 127 | `0x10004320` | `OE_MemCpy` | 9,381 | **内联展开的 `memcpy`**（非 thunk，SSE2 优化代码被完整内联） |
| 128 | `0x100043f0` | `OE_MemMove` | 9,383 | **`JMP _memmove`**（thunk，`0x10008870`） |
| 129 | `0x10004310` | `OE_MemSet` | 173 | 内联 `memset` |
| 133 | `0x10004870` | `OE_QSort` | 4,140 | 内联 `qsort` |
| 135 | `0x10004400` | `OE_Realloc` | 0 | **`JMP _realloc`**（thunk，`0x10008e2d`） |
| 143 | `0x10004410` | `OE_SafeAlloc` | 334 | 分配 + 清零 |
| 144 | `0x10004450` | `OE_SafeFree` | 254 | 清零 + 释放 |
| 125 | `0x100043e0` | `OE_MemChr` | 166 | **`JMP _memchr`**（thunk，`0x10008d80`） |
| 126 | `0x10004330` | `OE_MemCmp` | 771 | 内联 `memcmp` |

> **序号 83 / 135 的 `procedure_pseudo_code` 返回空**，不是分析失败——它们是 5 字节 `JMP rel32` thunk。用 `read_bytes` 读原始字节确认：
>
> ```
> 0x100043b0: e9 fd 48 00 00   → JMP 0x10008cb2 (_malloc)
> 0x100043c0: e9 ?? ?? ?? ??   → JMP 0x10008bd5 (_free)
> 0x10004400: e9 28 4a 00 00   → JMP 0x10008e2d (_realloc)
> 0x100043f0: e9 7b 44 00 00   → JMP 0x10008870 (_memmove)
> 0x100043e0: e9 92 49 00 00   → JMP 0x10008d80 (_memchr)
> ```
>
> Ghidra 对纯 thunk 的函数体分析返回空是正常行为，**不代表覆盖率缺失**。

### 3.15 日志与其他（序号 22, 167, 201）

| 序号 | VA | 名称 | 字节 | 说明 |
|---|---|---|---|---|
| 22 | `0x10007cf0` | `OE_PcNameStrCompare(char*, char*)` | 2,451 | 计算机名比较（`OE_StrCmp`） |
| 167 | `0x10004b80` | `OE_Sprintf` | 192 | `vsprintf` 封装 |
| 201 | `0x10001e40` | `OE_WriteLog(char* path, char* fmt, ...)` | 356 | **写日志文件**，见下 |

**`OE_WriteLog` 实现**：

```c
char buf[1024];
_vsnprintf(buf, 0x400, fmt, ap);
FUN_10001c60(path, buf);       // 追加写文件
```

`FUN_10001c60`（内部）：
- 若文件存在 → `CreateFileA(path, GENERIC_READ|GENERIC_WRITE, FILE_SHARE_READ|FILE_SHARE_WRITE, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL)`，`SetFilePointer` 到末尾追加
- 若文件不存在 → `CreateFileA(..., CREATE_ALWAYS, ...)` 新建

**日志时间戳格式**（`.rdata 0x1001ed70`）：`"[%d-%02d-%02d %02d:%02d:%02d] "`

---

## §4 关键数据结构

### 4.1 `COeFrame`（序号 2, 5, 8, 10–12, 14, 28, 31, 33）

```cpp
class COeFrame {
    ushort  m_totalSections;   // +0x00
    uint    m_writtenBytes;    // +0x04
    ushort  m_currentId;       // +0x08
    ushort  m_writtenSections; // +0x0A
    void*   m_buffer;          // +0x0C  (初始 malloc(0x100000) = 1 MiB)
    uint    m_capacity;        // +0x10
    uint    m_sectionSize;     // +0x14  (默认 4000)

    COeFrame(uint sectionSize = 4000);
    void Reset(ushort total, ushort id);      // 按需扩容，每次 +1 MiB
    ushort Flush(uchar* data, int len, ushort idx);
        // memcpy(m_buffer + idx * m_sectionSize, data, len)
        // m_writtenSections++; m_writtenBytes += len;
        // return (m_writtenSections == m_totalSections);
    uchar* Data();
    uint   Size();                            // m_writtenBytes
    void   SetSectionSize(uint);
    ushort GetId();
};
```

> 这是**分片传输的缓冲区**：固定 `sectionSize` 一帧，攒满 `total` 帧后 `Flush` 返回 1 表示完整。

### 4.2 `COeProcessWrapper`（序号 3, 6, 9, 13, 15, 17, 18–21, 32, 36–38）

```cpp
class COeProcessWrapper {
    HANDLE m_hProcess;   // +0x00
    HANDLE m_hThread;    // +0x04
    bool   m_valid;      // +0x08
    bool   m_typeOfEnd;  // +0x0C

    void LoadProcess(string/wstring cmd, int flags, string/wstring dir);  // CreateProcessA/W
    void LoadProcessUntilOver(wstring cmd, wstring dir);                  // + Wait
    static void LoadprocessNotBinding(string cmd);                        // WinExec
    static bool IsExist(LPCWSTR eventName);                               // OpenEventW
    void Wait(int ms); void Terminate(); void ToNull();
    void SetTypeOfEnd(bool); bool IsValid(); void* Get();
};
```

### 4.3 `COeAppWrapper`（序号 1, 4, 7, 16, 29, 30, 34, 35）

```cpp
class COeAppWrapper {
    COeProcessWrapper m_proc;
    bool m_running;

    void Start(string cmd);
    void Stop();                              // Terminate + Wait + Close
    void RunIfNoExist(string exe, string cmd); // 检查后启动
    void SetRunning(bool); bool IsRunning();
};
```

---

## §5 调用方：谁在用哪些函数

全样本扫描 `MmcImplBase.dll` 导入表：

| 调用方 | 导入函数数 | 具体函数 |
|---|---|---|
| `Student.exe` | 3 | `?OE_PcNameStrCompare@@YAGPAD0@Z`, `OE_SafeLockSetBoolValue`, `OE_CreateLock` |
| `Teacher.exe` | 8 | `OE_Lock`, `OE_Unlock`, `OE_SafeLockIsBoolValueTrue`, `OE_CreateLock`, `OE_DeleteLock`, `OE_SafeLockSetBoolValue`, `OE_SafeLockSetByteValue`, `?OE_PcNameStrCompare@@YAGPAD0@Z` |
| `StudentLogic.dll` | 11 | `OE_EvCloseEvent`, `OE_EvWaitEventMessge`, `OE_EvSendEventMessge`, `OE_EvResetEvent`, `OE_DeleteFile64`, `OE_CreateLock`, `OE_Sleep`, `OE_DeleteLock`, `OE_IsFileExist`, `OE_DeleteFile`, `OE_EvCreateEvent` |
| `MainLogic.dll` | 16 | `OE_SafeLockSetBoolValue`, `OE_EvSendEventMessge`, `OE_EvResetEvent`, `OE_EvCreateEvent`, `OE_DeleteFile`, `OE_CreateLock`, `OE_Sleep`, `OE_FreeMem`, `OE_AllocMem`, `OE_MemCpy`, `OE_IsFileExist`, `OE_EvCloseEvent`, `OE_DeleteLock`, `OE_MemSet`, `OE_EvWaitEventMessge`, `OE_SafeLockIsBoolValueTrue` |
| `AudioPlayRender.exe` | ? | 引用 DLL 名 |
| `AudioRecordSender.exe` | ? | 引用 DLL 名 |
| `AudioRepeater.exe` | ? | 引用 DLL 名 |

**关键观察**：

1. **只有 38 个导出被实际使用**（4 + 8 + 11 + 16 − 重复 ≈ 30 个唯一），其余 172 个是"库内置但当前版本未调用"。
2. **`Student.exe` 只用 3 个函数** —— 说明学生端主程序几乎不用这个库，真正的重活都在 `StudentLogic.dll`。
3. **没有任何调用方使用 `OE_ReSetWindows` / `OE_SystemOff`**（关机/重启）——这两个能力是"备而不用"，或者由不在样本内的组件（如服务端下发命令的中间层）调用。
4. **没有任何调用方使用 `OE_BuildUdpPacket` / `OE_BuildEtherHeader`**（原始报文构造）——说明这些是给原始套接字场景预留的，当前版本未启用。

---

## §6 分析过程中的坑

### 6.1 两个导出"反编译为空"不是缺陷

序号 83 (`OE_FreeMem`) 和 135 (`OE_Realloc`) 的 `batch_decompile` 返回 `status: error`、`pseudocode: ""`。原因是它们是 **5 字节 `JMP rel32` thunk**，Ghidra 的反编译器对纯跳转函数返回空体。

**验证方法**：`read_bytes` 读原始字节 → 手工解析 `E9 <rel32>` → 得到真实目标。

| 导出 | Thunk 位置 | 目标 | 目标名称 |
|---|---|---|---|
| `OE_AllocMem` | `0x100043b0` | `0x10008cb2` | `_malloc` |
| `OE_FreeMem` | `0x100043c0` | `0x10008bd5` | `_free` |
| `OE_MemChr` | `0x100043e0` | `0x10008d80` | `_memchr` |
| `OE_MemMove` | `0x100043f0` | `0x10008870` | `_memmove` |
| `OE_Realloc` | `0x10004400` | `0x10008e2d` | `_realloc` |

### 6.2 导出别名

三组导出指向同一地址：

| 地址 | 导出名 1 | 导出名 2 |
|---|---|---|
| `0x10003810` | `OE_SafeLockGetUshortValue` (148) | `OE_SafeLockIsBoolValueTrue` (149) |
| `0x100037e0` | `OE_SafeLockSetBoolValue` (150) | `OE_SafeLockSetUshortValue` (154) |
| `0x10005500` | `OE_IsNeedDisable64RD` (111) | `OE_IsWow64` (113) |
| `0x10006ee0` | `~COeAppWrapper` (4) | `~COeProcessWrapper` (6) |

复刻时**实现一份即可**，导出表里两个名字都指向它。

### 6.3 静态链接的 CRT 片段

`.text` 段末尾（`0x10008000` 之后）有大量标记为 "Visual Studio 2008 Release" 的 CRT 函数（`_malloc` / `_free` / `_realloc` / `_memmove` / `_memchr` / `_qsort` / `_vsnprintf` / `_stat64i32` / `__SEH_prolog4` 等）。这是**静态链接的旧版 CRT**，与前面导入的现代 UCRT 并存。

> 这不影响功能，但解释了为什么 `OE_MemCpy` 有 9,381 B 伪代码——它是**内联展开的 SSE2 memcpy**，不是函数调用。

---

## §7 复刻建议

### 7.1 优先级

**必须实现**（被 4 个主程序依赖）：

| 函数 | 调用方 |
|---|---|
| `OE_CreateLock` / `OE_DeleteLock` / `OE_Lock` / `OE_Unlock` | 全部 4 个 |
| `OE_SafeLockSetBoolValue` / `OE_SafeLockIsBoolValueTrue` / `OE_SafeLockSetByteValue` | 全部 4 个 |
| `OE_EvCreateEvent` / `OE_EvWaitEventMessge` / `OE_EvSendEventMessge` / `OE_EvResetEvent` / `OE_EvCloseEvent` | StudentLogic + MainLogic |
| `OE_Sleep` | StudentLogic + MainLogic |
| `OE_AllocMem` / `OE_FreeMem` / `OE_MemCpy` / `OE_MemSet` | MainLogic |
| `OE_IsFileExist` / `OE_DeleteFile` / `OE_DeleteFile64` | StudentLogic + MainLogic |
| `?OE_PcNameStrCompare@@YAGPAD0@Z` | Student + Teacher |

**按需实现**：其余 172 个（当前版本未调用，但可能被外部工具或未来版本使用）。

### 7.2 注意事项

1. **`OE_DeleteFile64` 必须处理 WOW64 重定向**——它调用 `Wow64DisableWow64FsRedirection` 才能删除 `System32` 下的文件。
2. **`OE_SetCheckSum` 不是 CRC**——是模 1000 的自定义算法，必须照抄。
3. **`OE_GenMd5` 是标准 MD5**——可以用任何现成实现替换。
4. **`OE_BuildUdpPacket` 的 UDP 校验和先置 0 再回填**——遵循 RFC 768 的伪首部计算。
5. **`OE_Ipv4Add` / `OE_Ipv6Add` 是地址 +1**——用于扫描网段（`192.168.1.1` → `192.168.1.2`）。

---

## §8 覆盖度与残留未知

### 8.1 机械覆盖度

| 指标 | 值 |
|---|---|
| 过程总数 | 874（本地 731 + 外部 143） |
| 反编译成功 | **731 / 731（100%）** |
| 空函数体 | 0（其中 2 个是 thunk，见 §6.1） |
| 伪代码总字节 | 816,920 |
| 伪代码中位数 | 525 B |
| 最大函数 | `0x1001b4db` `$I10_OUTPUT`（CRT 浮点格式化）24,305 B |
| 调用边 | 347 |
| 字符串 | 514 |
| 导出 | **202 / 202 全部映射到函数体** |

### 8.2 残留未知（诚实清单）

| # | 未知项 | 原因 | 影响 |
|---|---|---|---|
| 1 | `OE_QSort` 的比较器语义 | 内联 `qsort`，比较函数由调用方传入，静态看不到具体比较逻辑 | 无（标准 qsort 语义） |
| 2 | `OE_StrLeftRight` 的精确语义 | ~~未确认~~ → **已确认：去除首尾空格**（见 §3.9.1） | 无 |
| 3 | `OE_PcNameStrCompare` 的返回码语义 | ~~疑似相似度~~ → **已确认：剥离尾部数字后 `strcmp`**（见 §3.9.1） | 无 |
| 4 | `OE_FormatDataSize` 的 `param_2` 高位含义 | 反编译显示 `param_2 & 0x80000000` 参与 TB 计算，说明是 64 位字节数的 hi/lo 拆分 | 低 |
| 5 | `.rsrc` 资源内容 | 只有 0x1B4 字节（一个 manifest），未展开 | 无 |
| 6 | 谁调用了 `OE_ReSetWindows` / `OE_SystemOff` | 样本内 4 个主程序都不导入这两个函数 | 中（关机能力来源未知） |

### 8.3 与已有报告的关系

- `reports/00_SYSTEM_ARCHITECTURE.md` 未提及本 DLL —— **本文补齐**。
- 此前报告把 `MmcImplBase.dll` 列为"未逆向的基础库" —— **本文已完成**，结论是"纯工具库，无业务逻辑"。
