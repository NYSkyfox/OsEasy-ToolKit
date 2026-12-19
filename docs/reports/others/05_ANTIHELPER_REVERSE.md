# `AntiHelper.dll` 完整逆向报告

> 目标：`AntiHelper.dll`（44,032 B / PE32 i386 / MSVC 14.20）
> 定位：**MMC 教学系统的"进程反杀 + 目录保护"用户态遥控器**
> 方法：REA 6.7.0 MCP → Ghidra 12.1.3 headless，全量反编译 + 导入表逐槽位绑定 + 驱动侧交叉验证
> 版本：build **10.9**，`2023-11-17 09:14:21`

---

## §0 结论速览

`AntiHelper.dll` 只有 **4 个导出、合计 658 字节**，但它做的是整个系统里权限最高的一件事：
**它自己不实现任何"反杀"，而是把两个内核驱动装进系统，并给上层一个 4 个函数的遥控器。**

```
┌──────────────────────────────────────────────────────────────────┐
│  MMPC.exe（SYSTEM 服务）                                          │
│    LoadLibraryW("AntiHelper.dll")                                 │
│         │                                                         │
│         ▼  DllMain(DLL_PROCESS_ATTACH)  ← 副作用！                │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ AntiHelper.dll                                             │  │
│  │  ① 建服务 ssdtTookit  → x86\mtpcpt.sys  (内核驱动)         │  │
│  │  ② 建服务 mmcprotect  → x86\mtdrpt.sys  (文件系统微过滤)   │  │
│  │  ③ 写 minifilter 注册表实例 + Altitude=370160              │  │
│  │  ④ StartServiceW 把两个驱动拉起来                          │  │
│  └────────────────────────────────────────────────────────────┘  │
│         │                                                         │
│         ▼  4 个导出                                                │
│  AddProcessPid(pid) ──┐                                           │
│  DelProcessPid(pid) ──┤→ \\.\mtpcpt_link  (DeviceIoControl)      │
│                       │     IOCTL 0x22A400 / 0x22A404              │
│                       │     → mtpcpt.sys 里 8 槽位 PID 表          │
│                       │     → ObRegisterCallbacks 摘 PROCESS_TERMINATE│
│  SetProtectDirectory ─┐                                           │
│  ResetProtectDirectory┘→ \MmcProtectPort (FilterSendMessage)      │
│                          → mtdrpt.sys 保护一个 NT 设备路径          │
└──────────────────────────────────────────────────────────────────┘
```

### 五个最重要的结论

| # | 结论 | 依据 |
|---|---|---|
| **1** | **加载即提权**：`DllMain(DLL_PROCESS_ATTACH)` 直接创建并启动两个内核驱动服务，不需要任何显式"安装"调用 | `dllmain_dispatch` → `FUN_100066d0(h,1)` → `FUN_10004280()`，见 §4 |
| **2** | 服务名 **`ssdtTookit`** 是**误导性遗留命名**：驱动实际用的是 **`ObRegisterCallbacks`**（句柄权限剥离），**没有 SSDT hook** | `mtpcpt.sys` 导入 `ObRegisterCallbacks`/`ObUnRegisterCallbacks`，见 §14.1 |
| **3** | 受保护进程上限 **8 个**，写死在驱动里的定长数组 | `mtpcpt.sys` `0x40304c` 数组、`cmpl $0x8` 循环边界，见 §14.2 |
| **4** | 4 个导出**全部无返回值、全部静默失败**，且全部是 **`__cdecl`**（不是 `__stdcall`） | `ret` 无 imm16；`mov ebp,esp; pop ebp; ret`，见 §3 |
| **5** | 目录保护传的是**裸宽字符串**（无 NUL、无长度前缀、无 flag），而驱动侧 `DbgPrint("Path:%ws,%d")` 期望**多一个整数** | DLL 侧 `2*wcslen` 字节；驱动侧格式串，见 §7.4 / §17-E3 |

---

## §1 目标身份

### 1.1 文件身份

| 项 | 值 |
|---|---|
| 路径（样本） | `samples/os-easy/AntiHelper.dll` |
| 大小 | **44,032** B（0xAC00） |
| **SHA-256** | `4472fb7de041ffb0212be6c7d8dfcd743afbae4f0d4e670e7a1441ca55253f5b` |
| **MD5** | `8889293e61af93f68704894dd8e6c8ce` |
| 格式 | PE32（`0x10b`），DLL，Subsystem = 2（GUI） |
| 机器 | `0x014c` = i386 |
| 链接器 | 14.20（VS 2019 16.10 工具链） |
| **时间戳** | `0x6556BE6D` = **2023-11-17 09:14:21**（本地）/ 01:14:21 UTC |
| **PDB** | `D:\dmt\master\10.9\Output\Release\AntiHelper.pdb` |
| 调试目录 | DebugDir RVA `0x9C40`，Type 2（CodeView/RSDS），Size 0x49，GUID `{EE548D96-E7BF-4AFD-90AF-391BBEC54393}`，Age 1 |
| ImageBase | `0x10000000` |
| EntryPoint | `0x8080`（`_DllMainCRTStartup`） |
| SizeOfImage | `0xE000` |
| **CheckSum** | **`0x00000000`（未设置）** |
| **DllCharacteristics** | **`0x0140`** = `DYNAMIC_BASE`(0x40) \| `NX_COMPAT`(0x100) |
| **Security Directory（DataDir[4]）** | **`0/0` → 无 Authenticode 签名** |
| 栈/堆保留 | 栈 0x100000 / 提交 0x1000；堆 0x100000 / 提交 0x1000 |

> **PDB 路径的横向价值**：`D:\dmt\master\10.9\Output\Release\` 与 `MultiClient.exe` / `Student.exe` / `Teacher.exe` / `MMPC.exe` / `FT_ET99_API.dll` 的构建树**完全一致**（同为 10.9）。
> 但两个驱动的 PDB 是 `E:\yzj\master\10.9\Source\Teacher\Release\` —— **不同的开发机/源码树**，说明驱动与 DLL 由不同人/不同工程产出。

### 1.2 节表

| 节 | VA | VirtualSize | RawPtr | RawSize | 熵 | 特征 |
|---|---|---|---|---|---|---|
| `.text` | `0x1000` | `0x7CDC` | `0x400` | `0x7E00` | 5.93 | `0x60000020` 代码+可执行+可读 |
| `.rdata` | `0x9000` | `0x1F54` | `0x8200` | `0x2000` | 4.89 | `0x40000040` 只读+已初始化 |
| `.data` | `0xB000` | `0x4B4` | `0xA200` | `0x200` | 3.01 | `0xC0000040` 读写+已初始化 |
| `.rsrc` | `0xC000` | `0x1E0` | `0xA400` | `0x200` | 4.71 | `0x40000040` |
| `.reloc` | `0xD000` | `0x534` | `0xA600` | `0x600` | 6.09 | `0x42000040` 丢弃+可读 |

- 重定位：**11 个块，622 条** → ASLR 可用。
- 熵值正常（无壳、无压缩）。

### 1.3 资源

只有 **1 个资源**：

| 类型 | 名称 | 语言 | RVA | 大小 |
|---|---|---|---|---|
| `RT_MANIFEST`(24) | 2 | 1033 | `0xC060` | 381 B |

```xml
<?xml version='1.0' encoding='UTF-8' standalone='yes'?>
<assembly xmlns='urn:schemas-microsoft-com:asm.v1' manifestVersion='1.0'>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security>
      <requestedPrivileges>
        <requestedExecutionLevel level='asInvoker' uiAccess='false' />
      </requestedPrivileges>
    </security>
  </trustInfo>
</assembly>
```

> **注意**：`asInvoker` 只是"不主动要求提权"。真正让 `CreateServiceW` 成功的是**宿主进程 MMPC.exe 已经是 SYSTEM 服务**。AntiHelper.dll 自身没有 `requireAdministrator`。

**没有 `RT_VERSION`（版本信息）** —— 这是它和 `FT_ET99_API.dll`（有完整 VERSIONINFO）的明显差别：`AntiHelper.dll` 里**查不到公司名、产品名、版本号**，只能从 PDB 路径和文件时间判断。

---

## §2 规模与覆盖度

| 指标 | 值 |
|---|---|
| 总 procedure（REA `binary_overview`） | **452** |
| 本地函数 | **384** |
| 外部导入 procedure | **68**（导入表 69 槽，`_cexit` 未被引用故无 procedure 记录） |
| **反编译成功** | **384 / 384 = 100.00%，0 失败** |
| 字符串（REA `list_strings`） | **129** |
| 导出 | **4** |
| 导入 DLL | **9** |
| 导入函数 | **69** |
| 业务代码占比 | 约 **880 B / 31,964 B（.text）= 2.8%**；其余 97.2% 是 MSVC 静态 CRT + `std::string`/`std::function` 模板实例 |

### 2.1 函数构成

| 类别 | 数量 | 说明 |
|---|---|---|
| 产品业务函数 | **15** | §4–§10 全部覆盖 |
| MSVC 静态 CRT（`_initterm` / `_except_handler4` / `__scrt_*` / `security_init_cookie` …） | 172 | Ghidra 已用 FLIRT 单匹配命名 |
| `std::string` / `std::function` / `std::vector` 模板实例 | ~202 | 只被"拼路径字符串"用到 |
| 未枚举函数体 | **1** | `0x100081F8`（28 B，CRT 辅助，见 §17-E6） |

### 2.2 产品业务函数清单（15 个）

| 地址 | 大小 | 名称 | 角色 |
|---|---|---|---|
| `0x100040B0` | 151 B | `FUN_100040b0` | **FltSendMessage 发送器**（唯一出口） |
| `0x10004280` | 448 B | `FUN_10004280` | **安装 + 启动两个驱动** |
| `0x10004440` | 32 B | `FUN_10004440` | **停止两个驱动** |
| `0x10006060` | 236 B | `FUN_10006060` | `IsWow64Process` 动态解析包装 |
| `0x10006610` | 89 B | **`AddProcessPid`** | 导出 1 |
| `0x10006670` | 89 B | **`DelProcessPid`** | 导出 2 |
| `0x100066D0` | 64 B | `FUN_100066d0` | **真正的 DllMain** |
| `0x10006710` | 80 B | **`ResetProtectDirectory`** | 导出 3 |
| `0x10006760` | 400 B | **`SetProtectDirectory`** | 导出 4 |
| `0x10006930` | 160 B | `FUN_10006930` | 创建**内核驱动**服务 |
| `0x100069D0` | 1,936 B | `FUN_100069d0` | 创建**微过滤驱动**服务 + 写注册表实例 |
| `0x10007160` | 96 B | `FUN_10007160` | 查询服务是否已存在 |
| `0x100071C0` | 544 B | `FUN_100071c0` | **启动/重启**服务 |
| `0x100073E0` | 416 B | `FUN_100073e0` | **停止**服务 |
| `0x10003F40` | 320 B | `FUN_10003f40` | 拼 `宿主目录\<相对路径>` |

> 合计 **15 个**产品函数，约 5,600 B 反编译源码。其中 4 个是导出，11 个是内部辅助。

---

## §3 导出表完整 ABI

### 3.1 导出目录原始数据

```
ExportDir RVA 0xA6E0  Size 0xA8
  Characteristics = 0
  TimeDateStamp   = 0
  Name            = 0xAA9C → "AntiHelper.dll"
  Base            = 1
  NumberOfFunctions = 4
  NumberOfNames     = 4
```

| 序号 | 名称 | RVA | VA | 大小 |
|---|---|---|---|---|
| 1 | `AddProcessPid` | `0x6610` | `0x10006610` | 89 B |
| 2 | `DelProcessPid` | `0x6670` | `0x10006670` | 89 B |
| 3 | `ResetProtectDirectory` | `0x6710` | `0x10006710` | 80 B |
| 4 | `SetProtectDirectory` | `0x6760` | `0x10006760` | 400 B |

**无转发器（forwarder）**，4 个都是实地址。序号连续 1–4，无空洞。

### 3.2 调用约定：`__cdecl`，不是 `__stdcall`

这是**容易搞错的关键点**。四个导出全部以裸 `ret`（`0xC3`）结尾，**没有 `ret imm16`**：

```
10006665:	8b e5        mov    %ebp,%esp
10006667:	5d           pop    %ebp
10006668:	c3           ret            ← AddProcessPid，裸 ret
...
10006752:	8b e5        mov    %ebp,%esp
10006754:	5d           pop    %ebp
10006755:	c3           ret            ← ResetProtectDirectory，裸 ret
```

并且参数从 `0x8(%ebp)` 读取（标准 cdecl 首参），例如：

```
10006775:	8b 45 08     mov    0x8(%ebp),%eax     ; SetProtectDirectory 的 param_1
```

> **对比**：`FT_ET99_API.dll` 的 19 个导出全部是 `__stdcall`（`ret imm16`）。
> 同一套产品里两个 SDK 的约定不同 —— 复刻时**不要照抄 ET99 的约定**。
> MMPC 侧的调用点 `FUN_00437a40` 也是按 cdecl 处理的（caller 清栈）。

### 3.3 完整签名（还原后）

```c
// 全部 __cdecl，全部无返回值
void AddProcessPid(DWORD pid);              // 89 B
void DelProcessPid(DWORD pid);              // 89 B
void ResetProtectDirectory(void);           // 80 B
void SetProtectDirectory(const wchar_t *path); // 400 B
```

**没有返回值、没有错误码、没有日志** —— 这是本 DLL 最"粗暴"的设计特征：
驱动没装、服务没起来、句柄打不开、IOCTL 失败，上层**一律无法感知**。

---

## §4 架构总览：`DllMain` 就是安装器

### 4.1 调用链（REA `procedure_callers` / `procedure_callees` 实测）

```
entry(0x10008080)                          ; _DllMainCRTStartup
 └─ dllmain_dispatch(0x10007F4F)           ; MSVC CRT
     ├─ dllmain_raw(0x10008055)            ; return 1
     ├─ dllmain_crt_dispatch(0x10007D65)   ; CRT 初始化
     └─ FUN_100066d0(0x100066D0)  ★ 用户 DllMain
         ├─ [reason==1 DLL_PROCESS_ATTACH] → FUN_10004280()   ← 安装+启动
         └─ [reason==0 DLL_PROCESS_DETACH] → FUN_10004440()   ← 停止
```

### 4.2 `FUN_100066d0` = 用户 `DllMain`

```c
undefined4 FUN_100066d0(undefined4 hinst, int reason)
{
  if (reason == 0)      FUN_10004440();   // DLL_PROCESS_DETACH → 停服务
  else if (reason == 1) FUN_10004280();   // DLL_PROCESS_ATTACH → 装服务
  return 1;                               // 永远成功
}
```

**关键点：**

1. **`return 1` 恒定**，因此 `dllmain_dispatch` 里的失败回滚分支
   `if ((reason == 1) && (iVar1 == 0)) { ... 回滚 ... }` **永远不可达**。
   也就是说：**即使驱动安装彻底失败，`LoadLibrary` 也会成功返回。**
2. `reason == 2/3`（线程 attach/detach）**不做任何事**。
3. 这意味着 **`LoadLibraryW("AntiHelper.dll")` 本身就是"安装内核驱动"这个特权动作**。
   任何能 `LoadLibrary` 该 DLL 且具备管理员权限的进程，都会把两个驱动装进系统。

### 4.3 `FUN_10004280` —— 安装 + 启动（448 B）

```c
void FUN_10004280(void)
{
  std::wstring path;

  // ── 驱动 1：内核驱动 ssdtTookit ───────────────────────────
  path = L"";
  if (IsWow64Process() == 0)  path = dir_of_host_exe + L"x86\mtpcpt.sys";
  else                        path = dir_of_host_exe + L"x64\mtpcpt.sys";

  if (FUN_10006930(L"ssdtTookit", path.c_str()) != 0)   // 建服务
      FUN_100071c0(L"ssdtTookit");                       // 启动

  // ── 驱动 2：文件系统微过滤 mmcprotect ─────────────────────
  path = L"";
  if (IsWow64Process() == 0)  path = dir_of_host_exe + L"x86\mtdrpt.sys";
  else                        path = dir_of_host_exe + L"x64\mtdrpt.sys";

  if (FUN_100069d0(L"mmcprotect", path.c_str(), L"370160") != 0)  // 建服务+注册表
      FUN_100071c0(L"mmcprotect");                                 // 启动
}
```

### 4.4 驱动路径的基目录 = **宿主 EXE 目录**，不是 DLL 目录

`FUN_10003f40`：

```c
GetModuleFileNameW(NULL, buf, 0x104);        // ← NULL = 当前进程 EXE
iVar2 = FUN_10006540(buf, L'\');            // wcsrchr，找最后一个反斜杠
*(wchar_t*)(iVar2 + 2) = 0;                  // 截断成目录
// 然后把 "x86\mtpcpt.sys" 拼上去
```

> `GetModuleFileNameW((HMODULE)0, ...)` 返回的是**宿主进程可执行文件**的路径。
> 所以驱动必须与**宿主 EXE** 同目录下的 `x86\` / `x64\` 子目录里。
> 实践中 `MMPC.exe` 与 `AntiHelper.dll` 同级，两者等价；但如果把 DLL 拷到别处加载，
> 驱动路径会**跟着宿主 EXE 走**，而不是 DLL 所在目录。

### 4.5 32/64 位选择：`IsWow64Process` 动态解析

`FUN_10006060`（236 B）**不用静态导入**（因为 `IsWow64Process` 是 Vista+ API，且导入表里没有它）：

```c
hKernel32 = LoadLibraryW(L"kernel32.dll");
pfnIsWow64Process = GetProcAddress(hKernel32, "IsWow64Process");
if (pfnIsWow64Process) pfnIsWow64Process(GetCurrentProcess(), &bWow64);
return bWow64;
```

选择逻辑：

| 运行环境 | `IsWow64Process` | 选用驱动 | 是否正确 |
|---|---|---|---|
| 32 位 Windows | FALSE | `x86\*.sys` | ✅ |
| 64 位 Windows + 32 位进程 | TRUE | `x64\*.sys` | ✅ |
| 64 位 Windows + 64 位进程 | FALSE | `x86\*.sys` | ❌（但 AntiHelper.dll 只有 32 位版，此路不通） |

> 逻辑对"32 位 DLL 被 32 位进程加载"这个唯一可行场景是**正确**的。

---

## §5 双驱动体系

| 服务名 | 驱动文件 | 驱动类型 | 启动方式 | 作用 |
|---|---|---|---|---|
| **`ssdtTookit`** | `x86\mtpcpt.sys` / `x64\mtpcpt.sys` | `SERVICE_KERNEL_DRIVER`(1) | `SERVICE_DEMAND_START`(3) | **进程反杀保护**（8 槽位 PID 表） |
| **`mmcprotect`** | `x86\mtdrpt.sys` / `x64\mtdrpt.sys` | `SERVICE_FILE_SYSTEM_DRIVER`(2) | `SERVICE_DEMAND_START`(3) | **目录保护**（minifilter） |

### 5.1 用户态 ↔ 内核态的两条通道

| 通道 | 用户态 API | 设备/端口名 | 驱动侧 |
|---|---|---|---|
| 进程保护 | `CreateFileA` + `DeviceIoControl` | `\\.\mtpcpt_link` | `\Device\mtpcpt` + 符号链接 `\??\mtpcpt_link` |
| 目录保护 | `FilterConnectCommunicationPort` + `FilterSendMessage` | `\MmcProtectPort` | `FltCreateCommunicationPort` |

### 5.2 为什么用两套完全不同的机制

- **进程保护**不需要拦截文件操作，只需要"别让人 TerminateProcess 我"，所以走**普通设备 + IOCTL**（最轻量）。
- **目录保护**需要拦截 `IRP_MJ_CREATE/SET_INFORMATION`（删除/改名/写），必须挂在文件系统栈上，所以走**minifilter + 通信端口**（唯一合法姿势）。

> 这也解释了为什么 `mmcprotect` 的 `CreateServiceW` 必须带
> `lpLoadOrderGroup = L"FSFilter Activity Monitor"` 和 `lpDependencies = L"FltMgr"` —— 微过滤驱动必须由 `FltMgr` 加载。

---

## §6 进程保护通道：`mtpcpt`

### 6.1 `AddProcessPid` / `DelProcessPid` 完整反编译

```c
void AddProcessPid(DWORD pid)     // 0x10006610，89 B，__cdecl，void
{
  DWORD bytes;
  HANDLE h = CreateFileA("\\.\mtpcpt_link",   // 0x10009508
                         0x40000000,             // GENERIC_WRITE
                         0,                      // dwShareMode = 0  ← 独占！
                         NULL,
                         2,                      // OPEN_EXISTING
                         0x80,                   // FILE_ATTRIBUTE_NORMAL
                         NULL);
  if (h != INVALID_HANDLE_VALUE) {
    DeviceIoControl(h,
                    0x22A400,                // IOCTL_ADD_PID
                    &pid, 4,                 // 输入 = 指向 PID 的 4 字节
                    NULL, 0,                 // 无输出
                    &bytes, NULL);
    CloseHandle(h);
  }
}

void DelProcessPid(DWORD pid)     // 0x10006670，89 B，唯一差别是 IOCTL 号
{
  ...
  DeviceIoControl(h, 0x22A404, &pid, 4, NULL, 0, &bytes, NULL);   // IOCTL_DEL_PID
  ...
}
```

**逐字段对照（objdump 实测）**

| 位置 | 指令 | 含义 |
|---|---|---|
| `0x10006616` | `push $0x0` | `lpSecurityAttributes = NULL` |
| `0x10006618` | `push $0x80` | `dwFlagsAndAttributes = FILE_ATTRIBUTE_NORMAL` |
| `0x1000661d` | `push $0x2` | `dwCreationDisposition = OPEN_EXISTING` |
| `0x1000661f` | `push $0x0` | `dwShareMode = 0` |
| `0x10006621` | `push $0x0` | `lpSecurityAttributes`（其实这是第 4 参） |
| `0x10006623` | `push $0x40000000` | `dwDesiredAccess = GENERIC_WRITE` |
| `0x10006628` | `push $0x10009508` | `lpFileName = "\\.\mtpcpt_link"` |
| `0x1000662d` | `call *0x1000909c` | → `CreateFileA`（IAT 槽 `0x1000909C`） |
| `0x1000664c` | `push $0x22a400` | `dwIoControlCode` |
| `0x10006655` | `call *0x10009060` | → `DeviceIoControl`（IAT 槽 `0x10009060`） |
| `0x1000665f` | `call *0x10009094` | → `CloseHandle`（IAT 槽 `0x10009094`） |

### 6.2 IOCTL 码解码

`CTL_CODE(DeviceType, Function, Method, Access)`：

```
            0x22A400
  DeviceType = (0x22A400 >> 16) & 0xFFFF = 0x22   = FILE_DEVICE_UNKNOWN (34)
  Access     = (0x22A400 >> 14) & 0x3    = 0x2    = FILE_WRITE_ACCESS
  Function   = (0x22A400 >>  2) & 0xFFF  = 0x900
  Method     =  0x22A400        & 0x3    = 0x0    = METHOD_BUFFERED
```

| IOCTL | DeviceType | Access | Function | Method | 语义 |
|---|---|---|---|---|---|
| **`0x22A400`** | `0x22` UNKNOWN | WRITE | `0x900` | BUFFERED | **ADD** PID |
| **`0x22A404`** | `0x22` UNKNOWN | WRITE | `0x901` | BUFFERED | **DEL** PID |

> Function 号 `0x900/0x901` 异常地高（一般驱动用 0x800 以下），说明作者是随手取的。

### 6.3 三个隐藏的行为约束

| 约束 | 后果 | 证据 |
|---|---|---|
| **`dwShareMode = 0`（独占）** | 两个进程**同时**调用 `AddProcessPid` 时，后一个会 `ERROR_SHARING_VIOLATION` 失败，而调用方**完全不知情** | `0x1000661f: push $0x0` |
| **`GENERIC_WRITE` 而非 `FILE_ANY_ACCESS`** | 必须以有写权限的句柄打开；普通用户对 `\\.\mtpcpt_link` 无权限 → 静默失败 | `0x10006623: push $0x40000000` |
| **无返回值** | 上述两种失败都**不可观测** | `ret` 前无 `mov eax,...`；Ghidra 签名为 `void` |

---

## §7 目录保护通道：`mtdrpt` / `\MmcProtectPort`

### 7.1 `FUN_100040b0` —— 唯一的发送器（151 B）

```c
void FUN_100040b0(const wchar_t *msg)     // 0x100040b0
{
  HRESULT hr;
  HANDLE  hPort = INVALID_HANDLE_VALUE;
  DWORD   bytesReturned = 0;

  hr = FilterConnectCommunicationPort(L"\MmcProtectPort",  // 0x10009528
                                      0,      // dwOptions
                                      NULL,   // lpContext
                                      0,      // dwSizeOfContext
                                      NULL,   // lpSecurityAttributes
                                      &hPort);
  if (hr >= 0) {                            // HRESULT 成功判定
    FilterSendMessage(hPort,
                      msg,
                      wcslen(msg) * 2,      // ★ 裸宽字符串，无 NUL
                      NULL, 0,              // 无输出缓冲
                      &bytesReturned);
    CloseHandle(hPort);
  }
}
```

**精确的长度算术（objdump 逐指令验证）**

```
100040ef: mov  0x8(%ebp),%edx          ; p = msg
100040f2: mov  %edx,-0x8(%ebp)         ; cur = p
100040f5: mov  -0x8(%ebp),%eax
100040f8: add  $0x2,%eax
100040fb: mov  %eax,-0x14(%ebp)        ; start = p + 2
100040fe: mov  -0x8(%ebp),%ecx
10004101: mov  (%ecx),%dx              ; 读一个 wchar
10004104: mov  %dx,-0x2(%ebp)
10004108: addl $0x2,-0x8(%ebp)         ; cur += 2
1000410c: cmpw $0x0,-0x2(%ebp)
10004111: jne  0x100040fe              ; 循环到 NUL
10004113: mov  -0x8(%ebp),%eax
10004116: sub  -0x14(%ebp),%eax        ; cur - (p+2) = 2*len
10004119: sar  %eax                    ; /2  → len
1000411b: mov  %eax,-0x1c(%ebp)
...
10004126: mov  -0x1c(%ebp),%edx
10004129: shl  %edx                    ; *2  → 2*len
1000412b: push %edx                    ; dwInBufferSize
1000412c: mov  0x8(%ebp),%eax
1000412f: push %eax                    ; lpInBuffer
10004130: mov  -0xc(%ebp),%ecx
10004133: push %ecx                    ; hPort
10004134: call 0x100079ab              ; FilterSendMessage
```

⇒ **`dwInBufferSize = 2 × wcslen(msg)`**，即：
- **不含** NUL 终止符
- **不含** 长度前缀
- **不含** 任何附加字段（没有 flag / 没有操作码）

### 7.2 `ResetProtectDirectory` —— 发空消息

```c
void ResetProtectDirectory(void)      // 0x10006710，80 B
{
  wchar_t buf[260];
  memset(buf, 0, 0x208);              // 全部清零
  FUN_100040b0(buf);                  // wcslen == 0 → 发送 0 字节
}
```

⇒ **"清空保护目录" 的语义就是发一条 0 长度消息**。
驱动侧据此把保护路径表清空。

### 7.3 `SetProtectDirectory` —— 发 NT 设备路径（400 B）

完整逻辑（反编译 + 汇编双重确认）：

```c
void SetProtectDirectory(const wchar_t *path)   // 0x10006760
{
  wchar_t drive[4] = {0,0,0,0};
  wchar_t ntdev[260];
  wchar_t msg[260];
  size_t  len;

  len = wcslen(path);
  if (len < 3) return;                        // 太短直接放弃（静默）

  wcsncpy(drive, path, 2);                    // 取前 2 个字符，如 L"C:"
  memset(ntdev, 0, 0x208);
  QueryDosDeviceW(drive, ntdev, 0x104);       // "C:" → L"\Device\HarddiskVolume2"

  // 把 path+2（即 "\Windows\System32"）追加到 ntdev 尾部
  wcscat_inline(ntdev, path + 2);

  FUN_100040b0(ntdev);                        // 发送 L"\Device\HarddiskVolume2\Windows\System32"
}
```

**变换示例**

| 输入 | 中间 `drive` | `QueryDosDeviceW` 结果 | 最终发送的消息 |
|---|---|---|---|
| `C:\Program Files\OsEasy` | `"C:"` | `\Device\HarddiskVolume2` | `\Device\HarddiskVolume2\Program Files\OsEasy` |
| `D:\Teach` | `"D:"` | `\Device\HarddiskVolume4` | `\Device\HarddiskVolume4\Teach` |
| `\server\share` | `"\\"` | **失败，ntdev 保持全 0** | **`server\share`**（被截断，见 E5） |
| `C:\` | `"C:"` | `\Device\HarddiskVolume2` | `\Device\HarddiskVolume2\` |

> **为什么要做这个变换**：minifilter 在 `IRP_MJ_CREATE` 里拿到的是
> `FILE_OBJECT->FileName`，形如 `\Device\HarddiskVolume2\path`，
> **不是** Win32 的 `C:\path`。所以用户态必须先把盘符翻译成 NT 设备名才能做前缀匹配。

### 7.4 ⚠️ 一个真实的不一致：DLL 少发了 4 字节

驱动侧 `mtdrpt.sys` 的调试输出格式串是：

```
Path:%ws,%d
```

`%ws` 后面还有 **一个 `%d`（整数）**。但 DLL 侧只发 `2*wcslen(path)` 字节的字符串，
**没有** 尾随的整数。

两种可能（静态分析无法判定，见 §17-E3）：
1. 驱动的消息结构是 `{ WCHAR path[260]; ULONG flags; }`，DLL 发少了 → `%d` 读到的是
   驱动内部缓冲区里的**残留数据**（可能是上一次消息的内容）；
2. 驱动对 `%d` 只是调试打印，实际逻辑只用 `%ws`，缺失无害。

> 复刻时必须先解决这个歧义，否则行为可能与原版不一致。

### 7.5 `SetProtectDirectory` 的静默放弃条件

```c
len = wcslen(path);
if (2 < len - 1) { ... }        // 反编译表达式
```

汇编实测（`0x100067c2`）：

```
100067ae: mov -0x8(%ebp),%ecx
100067b4: sub -0x14(%ebp),%ecx     ; ecx = 2*len
100067ba: sar %ecx                  ; ecx = len
100067bc: mov %ecx,-0x234(%ebp)
100067c2: cmpl $0x3,-0x234(%ebp)
100067c9: jb   0x100068d2           ; len < 3 → 跳到函数尾（什么都不做）
```

⇒ **`wcslen(path) < 3` 时静默返回**，不发任何消息、不报错。
所以 `SetProtectDirectory(L"")` / `SetProtectDirectory(L"C")` 都是**无声的 no-op**。

---

## §8 服务安装细节

### 8.1 `FUN_10006930` —— 创建内核驱动服务（160 B）

```c
undefined4 FUN_10006930(LPCWSTR name, LPCWSTR imagePath)
{
  if (FUN_10007160(name))            // 服务已存在？
      return 1;                      // 直接成功，不重建

  SC_HANDLE scm = OpenSCManagerW(NULL, NULL, 0xF003F);
  if (!scm) return 0;

  SC_HANDLE svc = CreateServiceW(scm, name, name,
                                 0xF01FF,        // dwDesiredAccess
                                 1,              // SERVICE_KERNEL_DRIVER
                                 3,              // SERVICE_DEMAND_START
                                 1,              // SERVICE_ERROR_NORMAL
                                 imagePath,      // 驱动完整路径
                                 NULL,           // lpLoadOrderGroup
                                 NULL,           // lpdwTagId
                                 L"",            // lpDependencies = 空串
                                 NULL,           // lpServiceStartName
                                 NULL);          // lpPassword
  if (!svc) { CloseServiceHandle(scm); return 0; }
  CloseServiceHandle(svc); CloseServiceHandle(scm);
  return 1;
}
```

| 参数 | 值 | 含义 |
|---|---|---|
| `dwDesiredAccess` | `0xF01FF` | `SERVICE_ALL_ACCESS` |
| `dwServiceType` | `1` | `SERVICE_KERNEL_DRIVER` |
| `dwStartType` | `3` | `SERVICE_DEMAND_START`（不随系统启动） |
| `dwErrorControl` | `1` | `SERVICE_ERROR_NORMAL`（启动失败只记日志） |
| `lpBinaryPathName` | `<宿主目录>\x86\mtpcpt.sys` | 绝对路径 |
| `lpLoadOrderGroup` | `NULL` | 普通驱动，不需要加载组 |
| `lpDependencies` | `L""` | **空串**（不是 NULL） |
| `lpServiceStartName` | `NULL` | `LocalSystem` |

### 8.2 `FUN_100069d0` —— 创建微过滤驱动服务 + 写注册表（1,936 B，本 DLL 最大的函数）

**第一步：建服务**

```c
scm = OpenSCManagerW(NULL, NULL, 0xF003F);
svc = CreateServiceW(scm, name, name,
                     0xF01FF,
                     2,                             // SERVICE_FILE_SYSTEM_DRIVER
                     3,                             // SERVICE_DEMAND_START
                     0,                             // SERVICE_ERROR_IGNORE  ← 注意是 0
                     imagePath,
                     L"FSFilter Activity Monitor",  // lpLoadOrderGroup  ★
                     NULL,
                     L"FltMgr",                     // lpDependencies    ★
                     NULL, NULL);
if (!svc) {
    DWORD e = GetLastError();
    if (e == 0x431) { /* ERROR_SERVICE_EXISTS → 正常，忽略 */ }
    CloseServiceHandle(svc); CloseServiceHandle(scm);
    return;
}
```

| 参数 | 值 | 含义 |
|---|---|---|
| `dwServiceType` | `2` | `SERVICE_FILE_SYSTEM_DRIVER` |
| `dwErrorControl` | **`0`** | `SERVICE_ERROR_IGNORE`（**比内核驱动更宽松**） |
| `lpLoadOrderGroup` | **`"FSFilter Activity Monitor"`** | minifilter 的加载组 |
| `lpDependencies` | **`"FltMgr"`** | 必须由 Filter Manager 加载 |

**第二步：写 `Instances` 子键**

```
HKLM\SYSTEM\CurrentControlSet\Services\mmcprotect\Instances
    DefaultInstance = REG_SZ  "mmcprotect Instance"
```

**第三步：写实例子键**

```
HKLM\SYSTEM\CurrentControlSet\Services\mmcprotect\Instances\mmcprotect Instance
    Altitude = REG_SZ  "370160"
    Flags    = REG_DWORD  0
```

| 值 | 类型 | 内容 | 说明 |
|---|---|---|---|
| `DefaultInstance` | `REG_SZ`(1) | `"mmcprotect Instance"` | 默认实例名 |
| `Altitude` | `REG_SZ`(1) | **`"370160"`** | minifilter 高度值（字符串） |
| `Flags` | `REG_DWORD`(4) | `0` | 0 = 不随系统启动（手动） |

> **`Altitude = 370160`** 是微过滤驱动的排序权重。数值越大越靠近用户态（越晚被调用）。
> `370160` 落在 `FSFilter Activity Monitor` 组内 —— 这个组专门用于"监控类"过滤驱动。
> 每次写完都调用 `RegFlushKey` 强制落盘。

### 8.3 `FUN_10007160` —— 服务是否已存在（96 B）

```c
bool FUN_10007160(LPCWSTR name)
{
  SC_HANDLE scm = OpenSCManagerW(NULL, NULL, 0xF003F);
  if (!scm) return false;
  SC_HANDLE svc = OpenServiceW(scm, name, 1);   // SERVICE_QUERY_STATUS
  bool exists = (svc != NULL);
  if (exists) CloseServiceHandle(svc);
  CloseServiceHandle(scm);
  return exists;
}
```

> 只查"服务记录在不在"，**不查驱动是否真的在运行**。
> 所以"服务已注册但驱动未加载"的情况下，`FUN_10004280` 会认为一切就绪、
> 然后 `FUN_100071c0` 会把它启动起来 —— 逻辑上是自洽的。

---

## §9 服务启停状态机

### 9.1 `FUN_100071c0` —— 启动 / 重启（544 B）

```c
void FUN_100071c0(LPCWSTR name)
{
  DWORD bytesNeeded;
  SC_HANDLE scm = OpenSCManagerW(NULL, L"ServicesActive", 1);  // SC_MANAGER_CONNECT
  if (!scm) return;

  SC_HANDLE svc = OpenServiceW(scm, name, 0xF01FF);
  if (!svc) { CloseServiceHandle(scm); return; }

  SERVICE_STATUS_PROCESS st;
  if (!QueryServiceStatusEx(svc, SC_STATUS_PROCESS_INFO, &st, 0x24, &bytesNeeded)) { ...; return; }

  switch (st.dwCurrentState) {
  case 1:  // SERVICE_STOPPED
      StartServiceW(svc, 0, NULL);
      break;
  case 3:  // SERVICE_STOP_PENDING
      do { Sleep(2000); QueryServiceStatusEx(...); } while (st.dwCurrentState != 1);
      StartServiceW(svc, 0, NULL);
      break;
  case 4:  // SERVICE_RUNNING
      ControlService(svc, 1 /* SERVICE_CONTROL_STOP */, &status);
      do { Sleep(2000); QueryServiceStatusEx(...); } while (st.dwCurrentState != 1);
      StartServiceW(svc, 0, NULL);
      break;
  default: // 2/5/6/7 → 什么都不做
      break;
  }
  CloseServiceHandle(svc); CloseServiceHandle(scm);
}
```

**状态处理矩阵**

| `dwCurrentState` | 值 | 行为 |
|---|---|---|
| `SERVICE_STOPPED` | 1 | `StartServiceW` |
| `SERVICE_START_PENDING` | 2 | **不做任何事** |
| `SERVICE_STOP_PENDING` | 3 | 每 2s 轮询直到 STOPPED，然后 `StartServiceW` |
| `SERVICE_RUNNING` | 4 | `ControlService(STOP)` → 轮询到 STOPPED → `StartServiceW`（**= 强制重启**） |
| `SERVICE_CONTINUE_PENDING` | 5 | 不做任何事 |
| `SERVICE_PAUSE_PENDING` | 6 | 不做任何事 |
| `SERVICE_PAUSED` | 7 | 不做任何事 |

> **`dwCurrentState` 的偏移验证**：`QueryServiceStatusEx` 的缓冲区是 `BYTE local_2c[4]; int local_28;`
> → `local_28` = 缓冲区 **+4** = `SERVICE_STATUS_PROCESS.dwCurrentState`。✅

> ⚠️ **潜在死循环**：`while (dwCurrentState != 1)` **没有超时、没有最大重试次数**。
> 若驱动因签名强制/内核不兼容而永远卡在 `STOP_PENDING`，这里会**每 2 秒查询一次、无限循环**，
> 把宿主服务（MMPC）永久挂住。

### 9.2 `FUN_100073e0` —— 停止（416 B）

与 `FUN_100071c0` 结构几乎相同，**唯一差别是不调用 `StartServiceW`**：

```c
switch (st.dwCurrentState) {
case 1: local_58[1] = 1; break;                             // STOPPED → 标记
case 3: do { Sleep(2000); Query... } while (state != 1);
        local_58[1] = 1; break;
case 4: ControlService(svc, 1, &status);
        do { Sleep(2000); Query... } while (state != 1);
        local_58[1] = 1; break;
}
```

> **两处代码缺陷（无害但确实是 bug）：**
> 1. `local_58[1] = 1` 是**死存储** —— 该变量是 `QueryServiceStatusEx` 的 `lpBytesNeeded` 出参，
>    函数返回前再没有被读。
> 2. **`DeleteService` 从未被调用** —— 服务注册永久留在注册表里。
>    所以卸载 MMPC 之后，`ssdtTookit` / `mmcprotect` 两条服务记录仍会存在，
>    只是处于 STOPPED 状态，下次 MMPC 启动会直接复用（`FUN_10007160` 命中）。

### 9.3 完整生命周期

```
MMPC.exe 启动（SYSTEM）
   └─ LoadLibraryW("AntiHelper.dll")
        └─ DllMain(ATTACH)
             ├─ CreateServiceW("ssdtTookit",  ...\mtpcpt.sys)   [若不存在]
             ├─ StartServiceW ("ssdtTookit")                     → mtpcpt.sys 加载
             ├─ CreateServiceW("mmcprotect",  ...\mtdrpt.sys)
             ├─ RegCreateKeyExW(...\mmcprotect\Instances) + DefaultInstance
             ├─ RegCreateKeyExW(...\mmcprotect\Instances\mmcprotect Instance)
             │     + Altitude="370160" + Flags=0
             └─ StartServiceW ("mmcprotect")                     → mtdrpt.sys 加载

MMPC.exe 运行中
   ├─ AddProcessPid(GetCurrentProcessId())    → 保护自己（8 槽位之一）
   └─ SetProtectDirectory(自身安装目录)         → 保护文件不被删

MMPC.exe 退出
   └─ FreeLibrary / 进程终止 → DllMain(DETACH)
        ├─ ControlService("mmcprotect", STOP) + 轮询
        └─ ControlService("ssdtTookit",  STOP) + 轮询
        （服务记录保留，驱动卸载）
```

---

## §10 与 MMPC 的接口对照

MMPC 报告 §6 记录了 4 个转发函数。本节把两侧对齐。

| MMPC 侧函数 | 地址 | 大小 | 转发的导出 | AntiHelper 侧实现 |
|---|---|---|---|---|
| `FUN_00437a40` | `0x437A40` | 1,114 B | `AddProcessPid` | `0x10006610`，89 B |
| `FUN_00437f80` | `0x437F80` | 1,114 B | `DelProcessPid` | `0x10006670`，89 B |
| `FUN_0043ae20` | `0x43AE20` | 1,120 B | `SetProtectDirectory` | `0x10006760`，400 B |
| `FUN_0043a9f0` | `0x43A9F0` | 1,093 B | `ResetProtectDirectory` | `0x10006710`，80 B |

> MMPC 侧的 1,100 字节里，绝大部分是 `LoadLibraryW` + `GetProcAddress` + `std::wstring`
> 拼接的样板代码，**真正的转发只有一行 `fn(param)`**。

### 10.1 调用时序（MMPC `FUN_0043a7b0` "Open AntiFunc"）

```c
FUN_00415720("Open AntiFunc..!");
FUN_00437a40(GetCurrentProcessId());   // ① 保护 MMPC 自己
dir = <MMPC 自身目录>;
FUN_0043ae20(dir);                     // ② 保护安装目录
ctx[0x11c] = 1;                        // ③ 置"已开启"标志
```

### 10.2 与 `add.map` / `protect.map` 的关系

安装目录下有两个文本文件，长期未解释：

| 文件 | 大小 | 内容 |
|---|---|---|
| `protect.map` | 11 B | 单行 `Student.exe` |
| `add.map` | 469 B | 24 行可执行文件名清单（`AudioOrVideoBroadcast.exe` … `LissHelper.exe`） |

**静态证据的边界（必须诚实说明）**：
- 这两个文件**在 `AntiHelper.dll` 里没有任何字符串引用**（129 条字符串已全部核对）。
- 它们的读取者不在本 DLL 内 —— 最可能在 `MMPC.exe`（本次未重新验证其读取代码）。
- 因此：**"`protect.map` 决定保护哪个进程" 目前只是合理推测，不是已证事实。**

> 若推测成立，则 `protect.map` 里的 `Student.exe` 与
> `FUN_00437a40(GetCurrentProcessId())` 是两条不同路径：前者按**映像名**保护，后者按 **PID** 保护。
> 但 `mtpcpt.sys` 只有 8 个槽位，`add.map` 有 24 项 —— **数量上不可能全部装进去**（见 §14.2）。

---

## §11 导入表完整 IAT 表（69 个）

### 11.1 `KERNEL32.dll` —— 25 个，IAT 基址 `0x1000903C`

| IAT | 函数 | 被谁使用 |
|---|---|---|
| `0x1000903C` | `WideCharToMultiByte` | CRT |
| `0x10009040` | `Sleep` | `FUN_100071c0` / `FUN_100073e0`（轮询 2000ms） |
| `0x10009044` | `FormatMessageW` | `FUN_10004200`（异常消息） |
| `0x10009048` | `LocalFree` | `FUN_10004200` |
| `0x1000904C` | `LoadLibraryW` | `FUN_10006060`（kernel32） |
| `0x10009050` | `GetProcAddress` | `FUN_10002930` / `FUN_10006060` |
| `0x10009054` | `GetModuleFileNameW` | **`FUN_10003f40`**（驱动路径基目录） |
| `0x10009058` | `FreeLibrary` | CRT |
| `0x1000905C` | `GetCurrentProcess` | `FUN_10006060` |
| **`0x10009060`** | **`DeviceIoControl`** | **`AddProcessPid` / `DelProcessPid`** |
| `0x10009064` | `GetLastError` | `FUN_10002930` / `FUN_100069d0` |
| `0x10009068` | `IsProcessorFeaturePresent` | CRT |
| `0x1000906C` | `IsDebuggerPresent` | CRT |
| `0x10009070` | `UnhandledExceptionFilter` | CRT |
| `0x10009074` | `SetUnhandledExceptionFilter` | CRT |
| `0x10009078` | `MultiByteToWideChar` | CRT |
| `0x1000907C` | `TerminateProcess` | CRT（`_invalid_parameter` 自杀路径） |
| `0x10009080` | `QueryPerformanceCounter` | CRT |
| `0x10009084` | `GetCurrentProcessId` | CRT |
| `0x10009088` | `GetCurrentThreadId` | CRT |
| `0x1000908C` | `GetSystemTimeAsFileTime` | CRT |
| `0x10009090` | `InitializeSListHead` | CRT |
| **`0x10009094`** | **`CloseHandle`** | **`AddProcessPid` / `DelProcessPid` / `FUN_100040b0`** |
| **`0x10009098`** | **`QueryDosDeviceW`** | **`SetProtectDirectory`** |
| **`0x1000909C`** | **`CreateFileA`** | **`AddProcessPid` / `DelProcessPid`** |

### 11.2 `ADVAPI32.dll` —— 11 个，IAT 基址 `0x10009000`

| IAT | 函数 | 被谁使用 |
|---|---|---|
| `0x10009000` | `RegCloseKey` | `FUN_100069d0` |
| `0x10009004` | `RegFlushKey` | `FUN_100069d0` |
| `0x10009008` | `RegSetValueExW` | `FUN_100069d0`（`DefaultInstance` / `Altitude` / `Flags`） |
| **`0x1000900C`** | **`StartServiceW`** | **`FUN_100071c0`** |
| **`0x10009010`** | **`QueryServiceStatusEx`** | **`FUN_100071c0` / `FUN_100073e0`** |
| `0x10009014` | `OpenServiceW` | `FUN_10007160` / `FUN_100071c0` / `FUN_100073e0` |
| `0x10009018` | `OpenSCManagerW` | 上述全部 5 个服务函数 |
| `0x1000901C` | `RegCreateKeyExW` | `FUN_100069d0` |
| **`0x10009020`** | **`CreateServiceW`** | **`FUN_10006930` / `FUN_100069d0`** |
| `0x10009024` | `ControlService` | `FUN_100071c0` / `FUN_100073e0` |
| `0x10009028` | `CloseServiceHandle` | 上述全部 |

### 11.3 其余 6 个 DLL

| DLL | IAT 基址 | 函数 | 性质 |
|---|---|---|---|
| **`FLTLIB.DLL`** | `0x10009030` | `FilterSendMessage`, `FilterConnectCommunicationPort` | **产品逻辑（核心）** |
| `OLEAUT32.dll` | `0x100090B0` | `#9`, `#6`, `#2` | CRT 的 `_com_util::ConvertBSTRToString` 用，**与 COM 无关** |
| `MSVCP140.dll` | `0x100090A4` | `?_Xout_of_range`, `?_Xlength_error` | C++ 标准库异常 |
| `VCRUNTIME140.dll` | `0x100090C0` | `memmove`,`wcsrchr`,`_CxxThrowException`,`__CxxFrameHandler3`,`memcmp`,`memcpy`,`memset`,`_except_handler4_common`,`__std_exception_copy`,`__std_exception_destroy`,`__std_type_info_destroy_list` | CRT |
| `api-ms-win-crt-runtime-l1-1-0.dll` | `0x10009100` | 11 个 `_initterm`/`_cexit`/`_seh_filter_dll` 等 | CRT 启动 |
| `api-ms-win-crt-string-l1-1-0.dll` | `0x10009130` | `wcsncpy` | **`SetProtectDirectory`** 用它截盘符 |
| `api-ms-win-crt-heap-l1-1-0.dll` | `0x100090F0` | `free`, `_callnewh`, `malloc` | CRT |

### 11.4 导入表的三个"负面证据"

| 检查项 | 结果 | 意义 |
|---|---|---|
| 有无 `WS2_32` / `WININET` | **无** | 纯本地，无网络 |
| 有无 `RegQueryValueEx` / `RegOpenKeyEx` | **无**（只有 `RegCreateKeyEx`/`RegSetValueEx`/`RegFlushKey`/`RegCloseKey`） | **只写注册表，从不读** |
| 有无 `DeleteService` | **无** | 服务永不删除 |
| 有无 `CreateMutex` / `CreateEvent` / `CreateSemaphore` | **无** | 无任何进程间同步 |
| 有无 `SetWindowsHookEx` / `NtQuerySystemInformation` | **无** | 不挂用户态钩子 |
| 有无 `Crypt*` / `BCrypt*` | **无** | 无加密 |

---

## §12 全局变量 / 安全 Cookie / 初始化

### 12.1 关键全局

| 地址 | 值 / 类型 | 用途 |
|---|---|---|
| `0x1000B020` | `0xBB40E64E`（`__security_cookie` 默认值） | **/GS 栈保护 cookie**；每个函数 `xor ebp,eax` 后存 `-0x4(%ebp)`，返回前 `__security_check_cookie` |
| `0x1000B168` | int | `dllmain_dispatch` 的"CRT 已初始化"标志（`< 1` 时拒绝 `DLL_PROCESS_DETACH`） |
| `0x1000B000` | 函数指针 | `_com_issue_error` 用 |
| `0x1000B020` 之后 | `__xi_a`/`__xi_z` 初始化表 | `_initterm` 遍历 |

> **`__security_check_cookie` 出现频率**：15 个产品函数中 **7 个**带 GS 检查
> （`ResetProtectDirectory`、`SetProtectDirectory`、`FUN_10004280`、`FUN_100069d0`、
> `FUN_100071c0`、`FUN_100073e0`、`FUN_10003f40`）。
> 其余 8 个（含 2 个 PID 导出）局部变量少且无数组，编译器未插入检查。
> 说明编译时 **`/GS` 默认开启**。

### 12.2 初始化顺序（`dllmain_crt_dispatch` → `FUN_10007db8`）

```
__scrt_initialize_crt
 → __scrt_acquire_startup_lock
 → _initterm_e(__xi_a, __xi_z)          ; C++ 全局构造
 → _initterm(__xc_a, __xc_z)            ; C 初始化
 → __scrt_release_startup_lock
```

本 DLL **没有全局 C++ 对象**（`.data` 里没有 vtable、没有 `std::string` 全局实例），
所以 `_initterm` 实际什么都不做。

---

## §13 驱动侧交叉验证（`mtpcpt.sys` / `mtdrpt.sys`）

> **范围声明**：这一节是对 DLL 行为的**交叉验证**，不是驱动的完整逆向。
> 两个驱动是独立目标，完整分析不在本报告范围内（见 §17-E1）。

### 13.1 文件身份

| 驱动 | 大小 | SHA-256 | PDB |
|---|---|---|---|
| `x86/mtpcpt.sys` | 28,184 B | `d1306d017d672774c921e99791fd834e66ac0d60869520b8d6f931bea3f3d8b4` | `E:\yzj\master\10.9\Source\Teacher\Release\mtpcpt.pdb` |
| `x86/mtdrpt.sys` | 28,696 B | `d5d9ebf837248848e26c30c2d2ef583574d3ca08ed90147e56b314be808978c2` | `E:\yzj\master\10.9\Source\Teacher\Release\mtdrpt.pdb` |
| `x64/mtpcpt.sys` | 30,744 B | — | — |
| `x64/mtdrpt.sys` | 32,280 B | — | — |

### 13.2 `mtpcpt.sys`：名字骗人，机制是 `ObRegisterCallbacks`

**全部调试字符串**：

```
[mtpcpt] mtpcptTookitIoControl/n
Add Pid:%d/n
Del Pid:%d/n
[mtpcpt] DeviceIoControl Over/n
[mtpcpt] DeviceIoControl/n
[SSDTTookit] DriverEntry/n            ← 名字带 SSDT
[mtpcpt] IoCreateDevice FALSE: %.8X/n
[mtpcpt] IoCreateDevice SUCCESS/n
[mtpcpt] IoCreateSymbolicLink FALSE: %.8X/n
[mtpcpt] IoCreateSymbolicLink SUCCESS/n
```

**导入函数**：

```
memset, RtlInitUnicodeString, DbgPrint, IofCompleteRequest,
IoCreateDevice, IoCreateSymbolicLink, IoDeleteDevice, IoDeleteSymbolicLink,
ObRegisterCallbacks, ObUnRegisterCallbacks      ← ★
```

**设备名**（`strings` 实测）：

```
\Device\mtpcpt
\??\mtpcpt_link          ← 正好对上 DLL 的 \\.\mtpcpt_link
```

> **结论**：驱动名/服务名/日志都写着 "SSDT Tookit"，但**导入表里没有 `KeServiceDescriptorTable`、
> 没有任何 `Zw*` 的 SSDT patch 迹象，只有 `ObRegisterCallbacks`**。
> 也就是说它用的是 **Windows Vista+ 官方支持的"句柄权限剥离"**：
> 注册 `PsProcessType` 的 pre-operation 回调，在别人拿到目标进程句柄时
> **摘掉 `PROCESS_TERMINATE` 位**，从而使 `TerminateProcess` / `taskkill /f` 失败。
>
> 这是"名字与实际不符"的典型案例 —— **逆向时不能信字符串**。

### 13.3 `mtpcpt.sys` 的 IOCTL 分发（`0x4015A0`，逐指令）

```asm
4015a0: push ebp / mov esp,ebp / sub esp,0x20
4015a6: push 0x401744 ; call DbgPrint        ; "[mtpcpt] mtpcptTookitIoControl"
4015b1: push [ebp+0xc] ; call 0x40150A       ; 取 IoStackLocation
4015b9: mov  -0x10(ebp),eax                  ; stackLoc
4015bf: mov  0xc(eax),eax ; mov -0x14(ebp)   ; IoControlCode
4015c8: mov  0x8(eax),eax ; mov -0x18(ebp)   ; InputBufferLength
4015d1: mov  0xc(ebp),eax ; mov 0xc(eax)     ; Irp->AssociatedIrp.SystemBuffer
4015d7: cmp  -0x14(ebp), 0x22A400 ; jne 0x40166E
        ; ── ADD PID ─────────────────────────────────
4015e4: cmp  -0x18(ebp), 4 ; jne 0x40165E    ; 长度必须 == 4
4015ea: mov  -0x1c(ebp),eax ; mov (eax),eax   ; pid = *(DWORD*)SystemBuffer
4015ef: mov  %eax,-0xc(ebp)
4015f2: push -0xc(ebp) ; push 0x401766 ; call DbgPrint   ; "Add Pid:%d"
401601: andl $0,-0x4(ebp)                    ; i = 0
401605: jmp 0x40160E
401607: mov -0x4(ebp),eax ; inc eax ; mov -0x4(ebp)      ; i++
40160e: cmp  -0x4(ebp), 8 ; jae 0x401627     ; ★ 表长 8
401614: mov -0x4(ebp),eax
401617: mov 0x40304C(,eax,4),eax              ; ★ 全局 PID 表
40161e: cmp -0xc(ebp),eax ; jne 0x401625
401623: jmp 0x401627                           ; 已存在 → 跳出
401627: cmp -0x4(ebp), 8 ; jne 0x40165E       ; 找到 → 结束
        ; 未找到：找第一个空槽
40162d: andl $0,-0x4(ebp)                     ; i = 0
40163a: cmp  -0x4(ebp), 8 ; jae 0x40165E      ; 满了 → 丢弃！
401640: mov -0x4(ebp),eax
401643: cmpl $0, 0x40304C(,eax,4) ; jne 0x40165C
40164d: mov -0x4(ebp),eax ; mov -0xc(ebp),ecx
401653: mov %ecx, 0x40304C(,eax,4)            ; 写入 PID
40165e: andl $0, 0x1c(eax)                    ; IoStatus.Information = 0
401665: andl $0, 0x18(eax)                    ; IoStatus.Status = 0 (SUCCESS)
40166c: jmp 0x4016E6
40166e: cmp  -0x14(ebp), 0x22A404 ; jne 0x4016D5
        ; ── DEL PID ─────────────────────────────────
401677: cmp  -0x18(ebp), 4 ; jne 0x4016C5
40167d: mov -0x1c(ebp),eax ; mov (eax),eax ; mov %eax,-0x20(ebp)
401685: push -0x20(ebp) ; push 0x401774 ; call DbgPrint  ; "Del Pid:%d"
401694: andl $0,-0x8(ebp)                     ; i = 0
4016a1: cmp  -0x8(ebp), 8 ; jae 0x4016C5
4016a7: mov -0x8(ebp),eax
4016aa: mov 0x40304C(,eax,4),eax
4016b1: cmp -0x20(ebp),eax ; jne 0x4016C3
4016b6: mov -0x8(ebp),eax
4016b9: andl $0, 0x40304C(,eax,4)             ; 清槽
4016d5: mov 0xc(ebp),eax ; andl $0,0x1c(eax)  ; Info = 0
4016df: movl $0xC000000D, 0x18(eax)           ; STATUS_INVALID_PARAMETER
4016e6: xor dl,dl ; mov 0xc(ebp),ecx ; call *0x402034   ; IofCompleteRequest
4016fc: mov 0xc(ebp),eax ; mov 0x18(eax),eax  ; return IoStatus.Status
```

**驱动侧确认的事实**：

| # | 事实 | 证据 |
|---|---|---|
| 1 | 设备名 `\Device\mtpcpt`，符号链接 `\??\mtpcpt_link` | 字符串表 |
| 2 | 只接受两个 IOCTL：`0x22A400` / `0x22A404` | `0x4015D7` / `0x40166E` |
| 3 | **输入长度必须严格 == 4**，否则走错误路径 | `0x4015E4` / `0x401677` |
| 4 | 输入是 `*(DWORD*)SystemBuffer`（**METHOD_BUFFERED**，与 CTL_CODE 的 Method=0 一致） | `0x4015EA` |
| 5 | **PID 表是全局定长 8 项**（`0x40304C`，`cmpl $0x8`） | `0x401617` / `0x40160E` |
| 6 | ADD 时若 PID 已在表中 → **不重复添加**（幂等） | `0x40161E`→`0x401623` |
| 7 | ADD 时若表已满 → **静默丢弃**（不报错，仍返回 SUCCESS） | `0x40163A` `jae 0x40165E` 走 SUCCESS 分支 |
| 8 | DEL 时按值线性查找，找到就清 0 | `0x4016B9` |
| 9 | 其它 IOCTL → `STATUS_INVALID_PARAMETER (0xC000000D)` | `0x4016DF` |
| 10 | `IoStatus.Information` 恒为 0 | `0x40165E` / `0x4016D5` |

> **`0x40163A` 这条 `jae` 是本报告最重要的驱动侧发现之一**：
> 表满时 `AddProcessPid` **返回成功但什么也没做**。
> 结合 §10.2 的 `add.map` 有 24 项 —— **如果真按 `add.map` 逐个调用，
> 只有前 8 个能进去，后面 16 个静默丢失**。

### 13.4 `mtdrpt.sys`：minifilter

**调试字符串**：

```
[mini-filter] NPMiniConnect
[mini-filter] NPMiniDisconnect
[mini-filter] NPMiniMessage
Path:%ws,%d                        ← ★ 期望一个宽字符串 + 一个整数
myFilter!myFilterPostOperation: Entered
MMCProtect!MMCProtectUnload: Entered
MMCProtect!DriverEntry: Entered
```

**导入**：`FltCreateCommunicationPort`, `FltCloseCommunicationPort`, `FltCloseClientPort`, …

**端口名**：`\MmcProtectPort` —— 与 DLL 侧 `FilterConnectCommunicationPort(L"\MmcProtectPort")` 完全一致。

**已确认**：

| # | 事实 | 证据 |
|---|---|---|
| 1 | 用 `FltCreateCommunicationPort` 建 `\MmcProtectPort` | 字符串 + 导入 |
| 2 | 有 connect / disconnect / message 三个回调 | 三条 `[mini-filter] NPMini*` 日志 |
| 3 | message 回调里打印 `Path:%ws,%d` | 格式串 |
| 4 | 有 post-operation 回调（`myFilterPostOperation`） | 日志 |
| 5 | 过滤器的真实内部名是 **`MMCProtect`**（`MMCProtect!DriverEntry`） | 日志 |

> **`Path:%ws,%d` 与 DLL 的 `2*wcslen` 长度矛盾** → 记为未解问题 E3（§17）。

---

## §14 安全属性评估

### 14.1 二进制加固

| 项 | 状态 | 依据 |
|---|---|---|
| ASLR | ✅ **开启** | `DllCharacteristics & 0x40`；622 条重定位 |
| DEP / NX | ✅ **开启** | `DllCharacteristics & 0x100` |
| **CFG（控制流保护）** | ❌ **未开启** | `DllCharacteristics & 0x4000` == 0；无 `_guard_check_icall` 导入 |
| **/GS 栈保护** | ✅ **开启** | `__security_cookie` @ `0x1000B020`；7/15 产品函数有 check |
| **SafeSEH** | ❓ **无 `.sxdata` 节**，但有 `Load Config Directory`(RVA `0x9C98`, size `0xA4`) | 见 14.2 |
| **Authenticode 签名** | ❌ **未签名** | `DataDir[4] = 0/0` |
| CheckSum | ❌ **0（未计算）** | 头部 `CheckSum` 字段 |
| 版本信息 | ❌ **无 `RT_VERSION`** | 资源树只有 `RT_MANIFEST` |
| 编译时间戳 | ⚠️ 真实（非 0、非伪造） | `2023-11-17`，与文件系统时间一致 |

### 14.2 Load Config Directory（RVA `0x9C98`，Size `0xA4`）

```
a4000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000
00000000 00000000 00000000 00000000 00000000 00000000 00000000 20b00010
```

- `Size = 0xA4`（164 B）—— 只覆盖到 `SEHandlerTable` 之前的字段。
- **`SEHandlerTable` / `SEHandlerCount` 全为 0** → 没有 SafeSEH 表。
- 但本 DLL 用 `__except_handler4_common`（SEH4，VS2010+ 的 `/GS` 配套机制），
  SEH4 本身通过 cookie 校验链表指针，**在功能上替代了 SafeSEH**。
  → 所以这里**不能简单判为"无 SEH 保护"**，如实记为「无 SafeSEH 表，但有 SEH4」。

### 14.3 权限模型

| 动作 | 需要的权限 | 说明 |
|---|---|---|
| `LoadLibrary("AntiHelper.dll")` | 普通用户即可 | `asInvoker` |
| `CreateServiceW` / `StartServiceW` | **管理员 / SYSTEM** | 非提权进程会失败（静默） |
| `CreateFileA("\\.\mtpcpt_link", GENERIC_WRITE)` | 取决于设备 DACL（驱动未设 ACL → 默认仅管理员） | 失败静默 |
| `FilterConnectCommunicationPort` | 取决于端口安全描述符（传 `NULL` → 默认） | 失败静默 |
| `OpenSCManagerW(NULL,NULL,0xF003F)` | 管理员 | 失败静默 |

> **整个 DLL 的失败路径都是"静默"**：15 个产品函数里，
> 只有 `FUN_10006930` / `FUN_100069d0` 通过返回值把成败告诉 `FUN_10004280`，
> 而 `FUN_10004280` 又把这些返回值**只用来决定"要不要启动"**，从不上报。
> 最终 `DllMain` 无条件 `return 1`。
>
> ⇒ **系统可以在"驱动完全没装上"的状态下正常跑完整个 MMPC 启动流程，
> 且没有任何日志/事件记录这件事。**

### 14.4 攻击面（防御方视角）

| 攻击面 | 描述 | 严重度 |
|---|---|---|
| **`LoadLibrary` 即装驱动** | 任何能写 `MMPC.exe` 目录的进程，替换 `x86\mtpcpt.sys` 即可让 SYSTEM 服务加载任意内核驱动 | **高** |
| **驱动路径取自宿主 EXE 目录** | 同上；且路径未做完整性/签名校验 | **高** |
| **服务永不删除** | 卸载后 `ssdtTookit`/`mmcprotect` 仍注册，可被第三方 `StartService` 重新拉起 | 中 |
| **`Altitude` 固定 370160** | 恶意驱动可用更小 Altitude 抢占（更靠近内核）以绕过保护 | 中 |
| **8 槽位 PID 表** | 保护能力有限；且"表满静默丢弃"意味着攻击者只要先占满 8 槽即可让后续保护失效 | 中 |
| **无签名** | 现代 Windows（Secure Boot + HVCI + 驱动签名强制）下**大概率根本装不上** | 中 |
| **无限等待循环** | `while (state != STOPPED)` 无超时 → 可被用于 DoS 宿主服务 | 低 |

### 14.5 与现代 Windows 的兼容性判断（推断）

`mtpcpt.sys` 用 `ObRegisterCallbacks`（Vista+ API，合法），理论上可以在 Win10/11 上工作。
但 `mtdrpt.sys` / `mtpcpt.sys` 都**未签名**（`DataDir[4]=0` 是 DLL 的；驱动的签名状态本次未验证），
在开启"驱动签名强制"的 64 位系统上会被拒绝加载。

> 这是**推断**，不是静态可证的事实。要确认必须看驱动的 `WIN_CERTIFICATE` 表。

---

## §15 复刻指南

### 15.1 最小可用复刻（用户态部分）

```c
// ── 1. 安装并启动两个驱动（等价 DllMain(ATTACH)）──────────────
void InstallAndStart(void)
{
    wchar_t dir[MAX_PATH]; GetModuleFileNameW(NULL, dir, MAX_PATH);
    *wcsrchr(dir, L'\\') = 0;                       // 去掉文件名

    BOOL wow64 = FALSE;
    IsWow64Process(GetCurrentProcess(), &wow64);      // 等价 FUN_10006060
    const wchar_t *arch = wow64 ? L"x64" : L"x86";

    // ① 内核驱动
    wchar_t p1[MAX_PATH];
    swprintf(p1, L"%s\\%s\\mtpcpt.sys", dir, arch);
    if (CreateDriverService(L"ssdtTookit", p1, SERVICE_KERNEL_DRIVER))
        StartOrRestartService(L"ssdtTookit");

    // ② 微过滤驱动
    wchar_t p2[MAX_PATH];
    swprintf(p2, L"%s\\%s\\mtdrpt.sys", dir, arch);
    if (CreateFilterService(L"mmcprotect", p2, L"370160"))
        StartOrRestartService(L"mmcprotect");
}
```

```c
// ── 2. 进程保护（等价 AddProcessPid / DelProcessPid）──────────
void AddProcessPid(DWORD pid)
{
    HANDLE h = CreateFileA("\\.\mtpcpt_link", GENERIC_WRITE, 0, NULL,
                           OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h != INVALID_HANDLE_VALUE) {
        DWORD n;
        DeviceIoControl(h, 0x22A400, &pid, 4, NULL, 0, &n, NULL);
        CloseHandle(h);
    }
}
// DelProcessPid 完全同上，IOCTL 换成 0x22A404
```

```c
// ── 3. 目录保护（等价 SetProtectDirectory / ResetProtectDirectory）──
static void SendToFilter(const wchar_t *msg)
{
    HANDLE h;
    if (FilterConnectCommunicationPort(L"\\MmcProtectPort", 0, NULL, 0, NULL, &h) >= 0) {
        DWORD n;
        FilterSendMessage(h, (PVOID)msg, (DWORD)(wcslen(msg) * sizeof(wchar_t)),
                          NULL, 0, &n);
        CloseHandle(h);
    }
}

void SetProtectDirectory(const wchar_t *path)
{
    if (wcslen(path) < 3) return;
    wchar_t drive[4] = {0}, ntdev[260] = {0}, msg[260];
    wcsncpy(drive, path, 2);
    QueryDosDeviceW(drive, ntdev, 260);
    swprintf(msg, L"%s%s", ntdev, path + 2);
    SendToFilter(msg);
}

void ResetProtectDirectory(void)
{
    wchar_t empty[260] = {0};
    SendToFilter(empty);            // wcslen == 0 → 0 字节
}
```

### 15.2 复刻时必须注意的 7 个细节

| # | 细节 | 原因 |
|---|---|---|
| 1 | 导出用 **`__cdecl`**，不是 `__stdcall` | §3.2 |
| 2 | 4 个导出**都返回 `void`** | 原版不报告错误 |
| 3 | `CreateFileA` 的 `dwShareMode` 必须是 **`0`** | §6.3；改成 `FILE_SHARE_*` 行为会变 |
| 4 | 驱动路径基目录取 **`GetModuleFileNameW(NULL)`** 的目录 | §4.4，不是 DLL 目录 |
| 5 | `SetProtectDirectory` 必须做 **`QueryDosDeviceW` 盘符→NT 设备名** 变换 | §7.3 |
| 6 | `ResetProtectDirectory` 发的是 **0 字节消息**，不是 NULL 指针 | §7.2 |
| 7 | `FilterConnectCommunicationPort` 的返回值按 **`HRESULT >= 0`** 判成功 | §7.1（`shr $0x1f` + `cmp $1`） |

### 15.3 若要自己实现驱动（不依赖原版 `.sys`）

**进程保护**（对应 `mtpcpt.sys`）：

```c
// 关键：不是 SSDT hook，是 ObRegisterCallbacks
OB_PREOP_CALLBACK_STATUS PreOp(PVOID ctx, POB_PRE_OPERATION_INFORMATION info)
{
    if (info->ObjectType == *PsProcessType) {
        DWORD pid = (DWORD)(ULONG_PTR)PsGetProcessId((PEPROCESS)info->Object);
        if (IsProtected(pid))
            info->Parameters->CreateHandleInformation.DesiredAccess &= ~PROCESS_TERMINATE;
    }
    return OB_PREOP_SUCCESS;
}
// 注册：ObRegisterCallbacks with OB_OPERATION_HANDLE_CREATE|OB_OPERATION_HANDLE_DUPLICATE
```

**目录保护**（对应 `mtdrpt.sys`）：
- `FltRegisterFilter` + `FltCreateCommunicationPort(L"\MmcProtectPort")`
- `InstanceSetup` 里设 Altitude（或依赖注册表 `Altitude` 值）
- `FltStartFiltering`
- `IRP_MJ_CREATE` / `IRP_MJ_SET_INFORMATION` 的 pre/post 回调里做 NT 路径前缀匹配

> **不要照抄服务名 `ssdtTookit`** —— 它暗示 SSDT patch，但那既不稳定也不合法。

---

## §16 未解问题（诚实清单）

| # | 未解问题 | 为什么静态分析无法定论 | 建议验证方式 |
|---|---|---|---|
| **E1** | `mtpcpt.sys` / `mtdrpt.sys` 的**完整内部逻辑** | 本次只做了交叉验证（设备名/IOCTL/端口/关键常量），未做全量反编译。两者各 28 KB，是独立目标 | 单独用 REA 全量分析（`projects/mtpcpt-analysis`、`projects/mtdrpt-analysis` 已存在） |
| **E2** | `mtdrpt.sys` 的**受保护操作集合**（是只挡删除？还是也挡写/改名？） | 只见 `myFilterPostOperation` 一个日志串，无法确定注册了哪些 `FLT_OPERATION_REGISTRATION` | 反编译 `DriverEntry` 的注册表数组 |
| **E3** | **`Path:%ws,%d` 的 `%d` 是什么** | DLL 只发 `2*wcslen` 字节，驱动却期望额外 4 字节整数。是驱动 bug、还是 DLL bug、还是 `%d` 只是调试噪声 —— 静态无法区分 | 动态断点：在 `NPMiniMessage` 里 dump `lpInBuffer` 与 `cbInBuffer` |
| **E4** | **`add.map` / `protect.map` 的真实读者与语义** | 两个文件在 `AntiHelper.dll` 的 129 条字符串里**零引用**；读取者应在 MMPC.exe（未重新验证） | 在 MMPC.exe 里搜 `add.map` / `protect.map` 字符串引用 |
| **E5** | **UNC 路径（`\\server\share`）的行为** | `QueryDosDeviceW(L"\\\\")` 必失败 → `ntdev` 全 0 → 最终消息变成 `server\share`（丢了前导 `\\`）。这是**从代码推出的**，但没有动态验证驱动会如何解释它 | 动态测试 |
| **E6** | **`0x100081F8` 的 28 字节未枚举函数** | Ghidra 未把它识别为独立函数（夹在 `FUN_100081db` 与 `FUN_10008215` 之间）。从指令看是 CRT 辅助（调 `FUN_10008159` + `FUN_100087e3`），**与业务无关** | 无需处理，仅记录覆盖度 |
| **E7** | **两个 `.sys` 的签名状态** | 本次未解析驱动的 `WIN_CERTIFICATE` 表 | `peinfo` 扩展或 `inspect_pe_resources` |
| **E8** | **MMPC 为何只用 8 槽中的 1–2 个** | 已知 `FUN_0043a7b0` 只保护 MMPC 自己 + 目录。`add.map` 的 24 项若真被使用，会溢出 | 在 MMPC.exe 里定位 `add.map` 的读取与循环 |
| **E9** | **服务停止时的 `DeleteService` 缺失是否有意** | 代码里完全没有该导入。可能是"故意保留以便快速重启"，也可能是疏忽 | 无静态判据 |

---

## §17 附录 A：产物索引

| 文件 | 内容 |
|---|---|
| `outputs/ah/decompiled.jsonl` | **384 条**，每条 `{address, name, status, pseudocode}`，250 KB |
| `outputs/ah/procs.json` | **452 条** procedure 清单（384 本地 + 68 外部），32 KB |
| `outputs/ah/strings.jsonl` | **129 条**字符串（地址 + 值 + 编码 + 长度），20 KB |
| `outputs/ah/callgraph.json` | 15 个关键函数的 `callers` / `callees`，2.7 KB |
| `work/ah/src/*.c` | 384 个单函数伪代码文件（便于 grep） |
| `work/ah/` | 守护进程工作目录（已 gitignore） |

---

## §18 附录 B：复现步骤

```bash
# 1. 启动 REA 守护进程（首次 open_binary 会触发 Ghidra 导入，约 40s）
cd /root/ghidra
mkdir -p work/ah/{req,res}
nohup python3 tools/rea/rea_daemon.py \
      "$PWD/samples/os-easy/AntiHelper.dll" "$PWD/work/ah" \
      > work/ah/daemon.log 2>&1 &
# 等 status.txt 出现 "READY"

# 2. 概览
REA_WORK=work/ah python3 tools/rea/call.py binary_overview
#   → procedure_count = 452, string_count = 129, image_base = 0x10000000

# 3. 枚举全部 procedure（递归前缀分裂）
python3 tools/rea/enum_procs2.py work/ah work/ah/procs_raw.json

# 4. 全量反编译（384 个本地函数，约 11 秒）
python3 - <<'EOF'
import json
p=json.load(open('work/ah/procs_raw.json'))
open('work/ah/addrs.txt','w').write(
    "\n".join(x['address'] for x in p
               if not x['address'].startswith('EXTERNAL'))+"\n")
EOF
python3 tools/rea/bulk_decompile2.py work/ah work/ah/addrs.txt \
        outputs/ah/decompiled.jsonl 20 240

# 5. 字符串
REA_WORK=work/ah python3 tools/rea/call.py list_strings > work/ah/strings_raw.json

# 6. 调用图（15 个关键函数）
#    见 outputs/ah/callgraph.json

# 7. 关掉守护进程
pkill -f "rea_daemon.py.*AntiHelper"    # 注意：先 pgrep 拿 PID，别直接 pkill -f 模式
```

### 18.1 环境

| 项 | 值 |
|---|---|
| REA | 6.7.0（`rea-agents`，MCP over stdio） |
| Ghidra | 12.1.3 headless，`/opt/ghidra-host/ghidra` |
| JDK | 21，`/opt/ghidra-host/jdk21` |
| Node | v24.19.0 |
| 内存上限 | `GHIDRA_HEADLESS_MAXMEM=1800M` |
| 启动超时 | `REA_GHIDRA_STARTUP_TIMEOUT_MS=2400000` |
| 反汇编交叉验证 | GNU `objdump`（`/usr/bin/objdump`） |

---

## §19 一页纸总结

**`AntiHelper.dll` 是什么**
> MMC 教学系统的**内核驱动安装器 + 用户态遥控器**。44 KB，4 个导出（合计 658 B），15 个产品函数。

**它做什么**
> 1. 被 `LoadLibrary` 时（`DllMain(ATTACH)`）**自动**创建并启动两个内核服务：
>    `ssdtTookit` → `mtpcpt.sys`（进程保护）、`mmcprotect` → `mtdrpt.sys`（目录保护 minifilter）。
> 2. 通过 `\\.\mtpcpt_link` + IOCTL `0x22A400`/`0x22A404` 增删受保护 PID（**上限 8 个**）。
> 3. 通过 `\MmcProtectPort` + `FilterSendMessage` 设置/清空受保护目录（**裸宽字符串**）。

**它不做什么**
> 不联网、不读注册表、不加密、不挂用户态钩子、不 patch SSDT、不做任何判断。

**最重要的 5 个事实**
1. **加载即装驱动** —— `LoadLibrary` 就是特权动作，且 `DllMain` 永远返回成功。
2. **`ssdtTookit` 名不副实** —— 实际是 `ObRegisterCallbacks` 摘 `PROCESS_TERMINATE`，没有 SSDT hook。
3. **8 槽位 PID 表** —— 表满时 `AddProcessPid` **静默丢弃并返回成功**。
4. **4 个导出全是 `__cdecl` + 无返回值 + 静默失败** —— 上层无法感知任何错误。
5. **目录保护消息缺 4 字节** —— DLL 发 `2*wcslen`，驱动 `Path:%ws,%d` 期望多一个整数。

**最大的风险**
> 任何能写 MMPC 安装目录的进程，都可以替换 `x86\mtpcpt.sys`，
> 让 SYSTEM 服务在下次启动时加载**任意内核驱动**。路径无签名校验、无哈希校验。

**下一步该分析什么**
> `mtpcpt.sys`（28 KB）与 `mtdrpt.sys`（28.7 KB）—— 它们才是真正的"反杀"实现体。
> 本报告已给出两者的设备名、IOCTL、端口、关键常量与 PDB，可直接作为起点。
