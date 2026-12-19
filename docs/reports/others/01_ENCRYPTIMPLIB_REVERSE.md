# EncryptImpLib.dll 完整逆向分析

> 分析工具：REA 6.7.0 (MCP) + Ghidra 12.1.3 headless
> 分析方式：全量反编译 + RTTI 重建 + vftable 恢复 + 字符串交叉引用
> 本文所有结论均基于静态证据，已标注证据类型与置信度。

---

## §0 结论速览

**`EncryptImpLib.dll` 不是"加密连接库"，而是一个 ET99 USB 加密狗（软件保护锁）授权模块。**

它的真实职责只有一句话：

> 检测飞特（Feitian）ET99 USB 加密狗是否插入、校验其 PIN、读出其序列号，并据此决定学生端/教师端是否允许建立与教师的加密连接。

关键证据链：

| 证据 | 内容 |
|---|---|
| 导入表 | `FT_ET99_API.dll` 15 个函数：`et_FindToken` / `et_OpenToken` / `et_Verify` / `et_GetSN` / `et_HMAC_MD5` / `et_SetKey` / `et_GenPID` / `et_GenSOPIN` / `et_ResetPIN` / `et_ChangeUserPIN` / `et_SetupToken` / `et_Read` / `et_Write` / `et_CloseToken` / `MD5_HMAC` |
| 设备标识 | 硬编码字符串 `vid_096e&pid_0303`（USB\VID_096E&PID_0303，Feitian ET99 的 USB 设备实例 ID） |
| 硬编码**设备 ID** | `09189434`（出现 4 次；8 个 hex 字符 → 4 字节 `09 18 94 34`，作为 `et_FindToken` / `et_OpenToken` 的 `devIdHex` 参数） |
| 硬编码**用户 PIN** | `0123456789ABCDEF`（出现 2 次；16 个 hex 字符 → 8 字节，作为 `et_Verify` 的 `pinHex` 参数，`pinType=0`） |
| 自定义字母表 | `ABC1DF2GHI3JKL4MNPQR6STU7VWX8YZ9`（Base32 编码表） |
| 设备通知 | `RegisterDeviceNotificationW` + GUID `{a5dcbf10-6530-11d2-901f-00c04fb951ed}` = `GUID_DEVINTERFACE_USB_DEVICE` |
| 弹窗类名 | `UIDogPnpWindow` / `UIDogPnpWindowFirst`（DuiLib 窗口） |

> **勘误（2026-10，由 `others/04_FT_ET99_API_REVERSE.md` §10.2.1 修正）**：
> 本文早期版本把 `09189434` 标为"硬编码 PIN"、把 `0123456789ABCDEF` 标为"字符集参数"，**两处都错**。
> 正确对应关系由 `FT_ET99_API.dll` 的导出 ABI 反推确定：
> - `et_FindToken(char *devIdHex8, int *count)` / `et_OpenToken(void**, char *devIdHex8, int slot)` → 8 个 hex 字符 = **设备 ID** ⇒ `09189434`
> - `et_Verify(void *h, int pinType, char *pinHex16)` → 16 个 hex 字符 = **PIN** ⇒ `0123456789ABCDEF`（`pinType=0` = 用户 PIN）
> 字符串长度（8 / 16）与参数位置**精确吻合**。
| RTTI | `ILCETAuthorize`（纯虚接口）、`CET99Operation`（实现）、`EncryptManager`、`CDogPnpWindow`、`IPnpNotify`、`UsrencryData`（结构体） |
| 构建路径 | `D:\dmt\master\10.9\Output\Release\EncryptImpLib.pdb` → 产品版本 **10.9** |

**对复刻的意义**：如果没有实体 ET99 加密狗，任何"复刻通信协议"的尝试都会卡在这一层——不是密码学问题，而是硬件令牌问题。

---

## §1 目标身份

| 项 | 值 |
|---|---|
| 文件名 | `EncryptImpLib.dll` |
| 大小 | 752,128 字节 |
| SHA-256 | `ee1a1134292f93f6fe2cdcbffd031443404819fffb87877da29e029576892596` |
| 格式 | PE32 (i386)，DLL，`IMAGE_FILE_DLL` + `IMAGE_FILE_32BIT_MACHINE` |
| ImageBase | `0x10000000` |
| 入口点 | `0x10072f1a`（CRT `dllmain_dispatch`） |
| 子系统 | 2 (GUI) |
| 编译器 | MSVC 14.x，`/MD`（动态 CRT），`/GS` 栈保护 + `/guard:cf` CFG |
| 内嵌 PDB | **无**（PDB 路径字符串存在，但调试目录被剥离） |
| 构建路径 | `D:\dmt\master\10.9\Output\Release\EncryptImpLib.pdb` |

### 1.1 节表

| 节 | VA | VSize | RawPtr | RawSize |
|---|---|---|---|---|
| `.text` | `0x00001000` | `0x00078a40` | `0x00000400` | `0x00078c00` |
| `.rdata` | `0x0007a000` | `0x000342f2` | `0x00079000` | `0x00034400` |
| `.data` | `0x000af000` | `0x00003820` | `0x000ad400` | `0x00002c00` |
| `.rsrc` | `0x000b3000` | `0x000002e0` | `0x000b0000` | `0x00000400` |
| `.reloc` | `0x000b4000` | `0x00007590` | `0x000b0400` | `0x00007600` |

### 1.2 导入表（按 DLL）

| DLL | 函数数 | 说明 |
|---|---|---|
| `KERNEL32.dll` | 89 | 文件/线程/内存/注册表基础 |
| `USER32.dll` | 85 | 窗口、消息、`RegisterDeviceNotificationW`、`SetWindowRgn` |
| `MSVCP140.dll` | 65 | C++ 标准库 |
| `GDI32.dll` | 42 | DuiLib 绘图 |
| `gdiplus.dll` | 41 | DuiLib 绘图（GDI+） |
| **`FT_ET99_API.dll`** | **15** | **ET99 加密狗 API（核心）** |
| `VCRUNTIME140.dll` | 18 | C++ 运行时 |
| `api-ms-win-crt-*` | 71 | UCRT（分 9 个 api-set） |
| `ole32.dll` | 8 | `CoCreateGuid` / `CoInitialize` |
| `IMM32.dll` | 6 | 输入法（DuiLib 编辑框） |
| `OLEAUT32.dll` | 4 | `#2 #6 #8 #9`（序号导入） |
| `WS2_32.dll` | 2 | `#115`(WSAStartup) / `#116`(WSACleanup) |
| `COMCTL32.dll` | 2 | `_TrackMouseEvent` / `#17` |

**注意**：没有导入任何密码学原语（无 `Crypt*`、无 `BCrypt*`）。所有密码学运算都在 ET99 硬件内部完成，或通过 `FT_ET99_API!MD5_HMAC` 完成。

---

## §2 导出表：1,980 个导出，但只有 4 个是业务

这是本 DLL 最容易被误判的地方。

| 分类 | 数量 | 说明 |
|---|---|---|
| `DuiLib::*` | **1,952** | 静态链接的 DuiLib 界面库，全部被导出（`/EXPORT` 或 .def 全导出） |
| `CWndShadow::*` | 24 | 静态链接的窗口阴影辅助类 |
| **业务 API** | **4** | **`AddStudentEncryptConnect` / `AddTeacherEncryptConnect` / `EncryptDlg` / `UnLoadPnpWindow`** |

### 2.1 四个业务导出（序号 1977–1980）

| 序号 | VA | 函数体 | 签名 | 作用 |
|---|---|---|---|---|
| 1977 | `0x1001c080` | 1,079 B | `char __cdecl AddStudentEncryptConnect(HWND)` | **学生端**：初始化学生侧加密狗管理器，返回是否已插入有效狗 |
| 1978 | `0x1001c140` | 926 B | `void __cdecl AddTeacherEncryptConnect(HWND)` | **教师端**：初始化教师侧加密狗管理器并创建监控窗口 |
| 1979 | `0x1001c210` | 353 B | `void __cdecl EncryptDlg(void)` | **空壳**：仅销毁两个 `std::function` 临时对象，无实际逻辑 |
| 1980 | `0x1001c270` | 525 B | `void __cdecl UnLoadPnpWindow(void)` | 关闭加密狗监控窗口，释放单例 |

> **`EncryptDlg` 是死代码**。反汇编 `0x1001c210` 只有 `LEA ECX,[EBP+8]; CALL 0x1000ffd0; LEA ECX,[EBP+0x20]; CALL 0x1000ffd0; POP EBP; RET`——两次 `std::function::~function` 调用后返回。它保留在导出表里只是历史遗留（Teacher.exe 仍按名字加载它，见 §7.3）。

### 2.2 序号基址陷阱

导出目录 `Base = 1`，而 `AddressOfNameOrdinals` 数组存放的是**从 0 开始的索引**。直接按 `names[i]` 取名字会整体错位一位，导致全部 1,980 个名字丢失（本次分析中曾复现此 bug 并修正，见 §9.1）。

---

## §3 RTTI 重建出的类结构

从 `.data` 段的 `. ?AV...` 类型描述符 + Complete Object Locator + vftable 三件套重建：

```
ILCETAuthorize          纯虚接口，13 个纯虚方法（vftable 全部指向 purecall）
CET99Operation          : ILCETAuthorize   —— 唯一实现者
IPnpNotify              纯虚接口，2 个纯虚方法
CDogPnpWindow           : DuiLib::CWindowWnd —— 设备插拔监控窗口
EncryptManager          —— 授权状态机（2 个虚方法）
UsrencryData            结构体（boost::signals2 信号参数）
```

### 3.1 `CET99Operation` vftable（`0x1007c39c`）——13 个方法全部对应一个 ET99 API

| 槽 | VA | 函数体 | 调用的 ET99 API | 语义推断 |
|---|---|---|---|---|
| 0 | `0x10022830` | 194 B | `et_FindToken` | **枚举/查找令牌**，返回 bool |
| 1 | `0x10022c30` | 1,013 B | `et_FindToken` → `et_OpenToken` → `et_Verify` | **打开令牌 + 校验 PIN** |
| 2 | `0x10021b40` | **4,008 B** | `MD5_HMAC` → `et_SetKey` | **授权码校验（核心）**，见 §5 |
| 3 | `0x10021ab0` | 624 B | `et_GenPID` | 生成产品 ID（PID） |
| 4 | `0x100231a0` | 857 B | `et_GenSOPIN` → `et_Verify` | 生成超级操作员 PIN 并校验 |
| 5 | `0x10023250` | 439 B | `et_ChangeUserPIN` | 修改用户 PIN |
| 6 | `0x10021830` | 280 B | `et_CloseToken` | 关闭令牌 |
| 7 | `0x100234f0` | 786 B | `et_Write` | **分块写令牌**（每块 ≤0x30，共 0xD8=216 字节） |
| 8 | `0x10022e90` | 784 B | `et_Read` | **分块读令牌**（同上分块策略） |
| 9 | `0x10021860` | 550 B | `et_SetupToken` | 初始化/格式化令牌 |
| 10 | `0x10022ff0` | 492 B | `et_ResetPIN` | 重置 PIN |
| 11 | `0x100210e0` | 676 B | `et_Write` + `et_CloseToken` | **写授权标志 + 关闭**（见 §5.4） |
| 12 | `0x100225b0` | 174 B | （内部） | 读序列号并返回成功 |

### 3.2 `CET99Operation` 对象布局

| 偏移 | 类型 | 含义 |
|---|---|---|
| `+0x00` | `void**` | vftable 指针 |
| `+0x04` | `HANDLE` | **ET99 令牌句柄**（所有 `et_*` 调用的第 1 参数） |
| `+0x08` | `uint` | 错误码（`et_*` 返回 0xEF..0xFF 时取低 4 位） |
| `+0x0C` | `bool` | **令牌已打开标志**（所有方法的前置判断） |
| `+0x0E` | `ushort` | **校验通过标志**（PIN 位数或校验结果，0 = 未通过） |
| `+0x10` | `byte[]` | 读出的序列号（8 字节原始 → 16 字符 ASCII hex） |

### 3.3 `CDogPnpWindow` vftable（`0x1007c418`）

| 槽 | VA | 内容 |
|---|---|---|
| 0 | `0x100225d0` | `GetWindowClassName()` → 返回 `L"UIDogPnpWindow"` |
| 1 | `0x10027d00` | `GetClassStyle()` → DuiLib 默认 |
| 2 | `0x10021ff0` | `GetClassStyle()` → 返回 `0x80b`（`CS_DBLCLKS\|CS_HREDRAW\|CS_VREDRAW`） |
| 3 | `0x100225e0` | **`HandleMessage()`** —— 设备插拔消息处理 |
| 4 | `0x10022d50` | `~CDogPnpWindow` |

---

## §4 设备插拔监控（`CDogPnpWindow::HandleMessage`）

`FUN_100225e0`（1,298 B）关键逻辑：

```c
if (msg == WM_DEVICECHANGE /* 0x219 */) {
    Sleep(1000);                       // 等设备就绪
    bHandled = FUN_10022d00(wParam, lParam);
}
else if (msg == WM_CREATE /* 1 */) {
    DEV_BROADCAST_DEVICEINTERFACE_W filter = {
        .dbcc_size       = 0x20,       // sizeof(DEV_BROADCAST_DEVICEINTERFACE_W)
        .dbcc_devicetype = 5,          // DBT_DEVTYP_DEVICEINTERFACE
        .dbcc_classguid  = {a5dcbf10-6530-11d2-901f-00c04fb951ed}  // GUID_DEVINTERFACE_USB_DEVICE
    };
    RegisterDeviceNotificationW(hWnd, &filter, 0);
}
if (!bHandled) CWindowWnd::HandleMessage(msg, wParam, lParam);
```

`FUN_10022d00`（设备事件分派）：

```c
if ((wParam == DBT_DEVICEARRIVAL /* 0x8000 */ || wParam == DBT_DEVICEREMOVECOMPLETE /* 0x8004 */)
    && *(int*)(lParam + 4) == DBT_DEVTYP_DEVICEINTERFACE /* 5 */) {
    return FUN_100233b0(lParam, wParam);
}
return 0;
```

`FUN_100233b0`（1,640 B）用 `lParam + 0x1C` 处的**设备路径宽字符串**（`\\?\USB#VID_096E&PID_0303#...`）在已注册的狗列表里查找，找到后：

- `DBT_DEVICEARRIVAL` → 调用 vtable 槽 0（**插入回调**）
- `DBT_DEVICEREMOVECOMPLETE` → 调用 vtable 槽 1（**拔出回调**）

> 这意味着：**拔掉加密狗会立即触发授权失效**，不需要重启程序。

---

## §5 授权校验核心（`FUN_10021b40`，4,008 B）

这是整个 DLL 最关键的函数。反编译后语义如下：

### 5.1 前置条件

```c
if (this->opened == false || this->verified == 0) return;   // +0x0C / +0x0E
```

### 5.2 第一步：生成随机挑战（16 字节）

```c
CoCreateGuid(&guid);
sprintf(challenge16, "%c%c%c%c%c%c%c%c%c%c%c%c%c%c%c", ...);  // 15 字符
challenge16[15] = '\0';
```

> 实际用的是 `CoCreateGuid` 的 15 个字节 → 15 个字符（`%c`），并非真正的随机数生成器。

### 5.3 第二步：取序列号 + HMAC

```c
// 读 8 字节 SN，转成 16 字符大写 hex
et_GetSN(this->token, sn8);
for (i = 0; i < 8; i++) {
    out[i*2+0] = hexchar(sn8[i] >> 4);   // FUN_10024cf0
    out[i*2+1] = hexchar(sn8[i] & 0xF);
}
sn16[16] = '\0';

// HMAC-MD5(SN, challenge) —— 用狗内部的密钥
MD5_HMAC(challenge16, 15, sn16, 16, digest16);

// 把 digest16 写进狗里作为会话密钥
et_SetKey(this->token, digest16, 1);
```

> **关键**：`et_SetKey` 的密钥材料 = `HMAC-MD5(SN, GUID)`。这是每次调用都不同的会话密钥，但完全由狗内密钥 + SN + GUID 决定。**没有狗就无法计算出这个密钥**。

### 5.4 第三步：生成授权码字符串

```c
if (et_SetKey 返回 != 3 && != 6) {          // 3/6 = 成功码
    // 用自定义 Base32 编码表把 challenge16 编码成 5 字符一组、'-' 分隔
    FUN_10024f00(&challenge16);              // 编码器，见 §6.1
    strcpy(out_license, encoded);
}
```

### 5.5 第四步：`FUN_100210e0` —— 写授权标志

```c
c = (**(vtable+4))(param_2, 0, param_3);     // 槽1：OpenToken + Verify(PIN)
if (c) {
    if (FUN_10021420(this, param_1)) {       // 写令牌，见 §5.6
        int flag = 1;
        et_Write(this->token, 0xCC, 4, &flag);   // 偏移 0xCC 写 4 字节 = 1
        et_CloseToken(this->token);
        return 1;
    }
    et_CloseToken(this->token);
}
return 0;
```

> **令牌偏移 `0xCC` 处的 4 字节 = "已激活"标志**。这是狗内的持久化状态。

### 5.6 `FUN_10021420` —— 写令牌（含 MD5 二次校验）

```c
_strupr(param_1);                             // 输入授权码转大写
FUN_100252f0(&decoded, param_1);              // Base32 解码（§6.2）
strcpy(buf, decoded);

et_GetSN(token, sn8);  → sn16 (16 字符 hex)
FUN_10022540(rand16, 0x10);                   // 生成 16 字节随机串（§6.3）
et_HMAC_MD5(token, sn16, 16, rand16, 16, hmac16);   // 狗内 HMAC

MD5_HMAC(rand16, 16, sn16, 16, md5_16);       // 软件侧 HMAC

// 比对 decoded 与 md5_16（逐字节，遇 0 停止）
if (memcmp_loop(decoded, md5_16) == 0) {
    // 通过 —— 后续写令牌
}
```

> 这是一个**双向交叉校验**：软件算一遍 `MD5_HMAC(rand16, sn16)`，狗算一遍 `et_HMAC_MD5(sn16, rand16)`，两者必须一致。因为狗内密钥不可导出，软件侧无法伪造。

---

## §6 三个自研编解码器

### 6.1 `FUN_10024f00` —— 自定义 Base32 编码（6,799 B）

```c
if (input.size() % 5 != 0) return;             // 输入必须是 5 的倍数
const char* ALPHA = "ABC1DF2GHI3JKL4MNPQR6STU7VWX8YZ9";   // 32 字符，注意顺序非字典序

for each 5-byte group (b0,b1,b2,b3,b4):
    emit ALPHA[(b0 & 0xF8) >> 3];
    emit '-';
    emit ALPHA[((b1 & 0xC0) >> 6) + (b0 & 0x07) * 4];
    emit '-';
    emit ALPHA[(b1 & 0x3E) >> 1];
    emit '-';
    emit ALPHA[(b2 & 0xF0) >> 4 + (b1 & 0x01) * 0x10];
    emit '-';
    emit ALPHA[((b2 & 0x80) >> 7) + (b2 & 0x0F) * 2];
    ...
```

**输出格式**：每 5 字节 → 8 个字符 + 7 个 `-` 分隔符 = 15 字符一组。

> **这不是标准 Base32**。字母表被刻意打乱（`ABC1DF2G...`），且插入了 `-` 分隔符。复刻时必须逐位照抄位运算，不能用任何现成 Base32 库。

### 6.2 `FUN_100252f0` —— 对应的解码器（5,543 B）

```c
if (input.size() % 8 != 0) return;             // 编码后的长度必须是 8 的倍数
const char* ALPHA = "ABC1DF2GHI3JKL4MNPQR6STU7VWX8YZ9";

// 逐字符查表得 0..31 的值，再按位拼回字节
b0 = (v0 << 3) | (v1 >> 2);
b1 = (v1 << 6) | (v2 << 1) | (v3 >> 4);
b2 = (v3 << 4) | (v4 >> 1);
b5 = (v4 << 7) | (v5 << 2) | (v6 >> 3);
...
```

`FUN_10024810` 是查表辅助：`ALPHA.find(c)`，找不到返回 `npos`。

### 6.3 `FUN_10022540` —— 伪随机串生成（348 B）

```c
srand(GetTickCount());
for (i = 0; i < len; i++) {
    rand();
    i += sprintf(buf + i, "%d", rand());   // 十进制，可变长度
}
```

> **弱点**：随机源是 `GetTickCount()` + `rand()`，完全可预测。但因为它只用于 `et_HMAC_MD5` 的输入（狗内密钥参与运算），预测随机串并不能绕过校验。

---

## §7 上层集成：谁在用它、怎么用

### 7.1 静态依赖关系（全样本扫描）

| 二进制 | 引用 `EncryptImpLib` | 方式 |
|---|---|---|
| `EncryptImpLib.dll` | 自身 | — |
| `FT_ET99_API.dll` | 被依赖 | 导入表 |
| `Student.exe` | **是** | `GetProcAddress` 动态（字符串 `"AddStudentEncryptConnect"`） |
| `Teacher.exe` | **是** | `GetProcAddress` 动态（字符串 `"AddTeacherEncryptConnect"` + `L"EncryptDlg"`） |
| `StudentLogic.dll` / `MainLogic.dll` / `MultiClient.exe` | **否** | — |

**重要结论**：`EncryptImpLib.dll` 只被两个主程序 exe 使用，**不被两个核心逻辑 DLL 使用**。因此它不影响 `StudentLogic.dll` / `MainLogic.dll` 的协议分析结论。

### 7.2 学生端调用点（`Student.exe!FUN_0049d230`，35,676 B）

这是学生端主窗口初始化（`TeaSide` 相关）的大函数。关键片段：

```c
pcStack_5ec = "AddStudentEncryptConnect";
local_4a0   = FUN_00403dd0();          // 构造 std::string("AddStudentEncryptConnect")
local_4a8   = FUN_004084a0();          // 构造 std::wstring(...)
FUN_0040c1f0();                        // 取插件管理器单例 (&DAT_005ef7c0)
local_3b8   = (code*)FUN_0040b7e0();   // 插件管理器::GetProcAddress → 返回函数指针
local_2ac   = local_3b8;

if (local_3b8 == NULL) {
    // 加载失败 → 写 TeaSide\Flag = 0（禁用加密连接）
    pWVar3 = FUN_004093e0();           // 取 ini 文件路径
    WritePrivateProfileStringW(L"TeaSide", L"Flag", L"0", pWVar3);
}
else {
    local_3c0 = FUN_004b1680;          // 回调：连接成功
    local_3bc = NULL;
    ...
    local_259 = (*local_2ac)();        // 调用 AddStudentEncryptConnect(hwnd)
    local_258[0x5b4] = local_259;      // 保存返回值（狗句柄）
}
```

随后再次检查：

```c
if (local_258[0x5b4] == 0) {           // 返回 0 = 没有有效狗
    pWVar3 = FUN_004093e0();
    WritePrivateProfileStringW(L"TeaSide", L"Flag", L"0", pWVar3);
    DuiLib::CDuiString::operator=(&this->field_0x50c, L"");
    ...
}
```

**`TeaSide\Flag` 语义**（`TeaSide.ini`）：

| 值 | 含义 | 写入位置 |
|---|---|---|
| `"0"` | 加密连接**禁用**（无狗 / 加载失败 / 调用返回 0） | `Student.exe!0x49d230` 两处 |
| `"1"` | 加密连接**启用**（狗校验通过） | `Student.exe!FUN_004b1680`（连接成功回调） |

`FUN_004b1680`（2,224 B）是成功回调，末尾：

```c
WritePrivateProfileStringW(L"TeaSide", L"Flag", L"1", lpFileName);
*(DWORD*)(this + 0x590) = 1;           // UI 状态标志
```

### 7.3 教师端调用点（`Teacher.exe!FUN_005839e0`，24,132 B）

反编译该函数时 Ghidra 超时（函数体约 43 KB），改用 `objdump` 直接反汇编关键片段：

```asm
; ---- 第一处：EncryptDlg ----
5759ac: push $0x6b3c5c          ; L"EncryptDlg"
5759b1: call 0x40fcc0           ; std::string("EncryptDlg")
5759ce: push $0x6b3c68          ; L"EncryptImpLib.dll"
5759d3: call 0x4157d0           ; std::wstring("EncryptImpLib.dll")
5759e2: call 0x4504a0           ; 取插件管理器单例
5759f0: call 0x44b8c0           ; 插件管理器::Load(名字, 文件)
575a07: push $0x6b3c8c          ; L"CHS"
575a3a: push $0x6b3c94          ; L"Encrypt"
575a4b: call 0x42af40           ; RegisterType("Encrypt", CHS, obj)

; ---- 第二处：AddTeacherEncryptConnect ----
584305: push $0x6b56f8          ; "AddTeacherEncryptConnect"（ASCII）
58430a: call 0x40fcc0           ; std::string
584324: push $0x6b5714          ; L"EncryptImpLib.dll"
584329: call 0x4157d0           ; std::wstring
584338: call 0x4504a0           ; 单例
584343: call 0x44b8c0           ; Load
58435a: cmp  -0x78c(%ebp), 0
584361: je   0x58442e           ; 加载失败 → 跳过
584367: push $0x6b5738          ; L"CHS"
584372: call 0x4157d0
584377: ...                     ; RegisterType("...", CHS, obj)
584416: call *-0x78c(%ebp)      ; 调用 AddTeacherEncryptConnect(hwnd)
```

配套日志字符串：

- `0x6b5740` = `"[MainWnd][Register<----end]"`
- `0x6b575c` = `"info"`
- `0x6b5568` = `"[MainWnd][SetTeacherIp][start]"`
- `0x6b581c` = `"[MainWnd][SetTeacherIp][end]"`

**教师端流程**：

1. `插件管理器::Load("EncryptDlg", "EncryptImpLib.dll")` → 找到导出 `EncryptDlg`（但该导出是空壳）
2. `插件管理器::Load("AddTeacherEncryptConnect", "EncryptImpLib.dll")` → 找到导出
3. `RegisterType(名字, "CHS", 对象)` 注册到 DuiLib 类型表
4. 调用 `AddTeacherEncryptConnect(hwnd)`

> 教师端和学生端的差异：教师端通过**插件管理器**（`FUN_0044b8c0` → `FUN_0044e840` → `LoadLibraryW`）加载，学生端直接 `GetProcAddress`。但两者最终都走 `AddXxxEncryptConnect(HWND)`。

### 7.4 完整授权流程时序

```
Teacher.exe 启动
  └─ FUN_005839e0  (MainWnd 初始化)
       ├─ Load("EncryptDlg", "EncryptImpLib.dll")        ← 空壳，无效果
       └─ Load("AddTeacherEncryptConnect", "EncryptImpLib.dll")
            └─ AddTeacherEncryptConnect(hwnd)  [0x1001c140]
                 ├─ 懒初始化单例 (DAT_100b1bd4)
                 │    └─ FUN_1001ca10 → FUN_10018830  (构造 EncryptManager)
                 ├─ FUN_1001ccf0   ← 绑定 boost::signals2 回调
                 └─ FUN_1001cdb0(singleton, hwnd)
                      └─ FUN_100220d0(hwnd)  [1,851 B]
                           ├─ FUN_100228d0  ← 校验狗
                           │    ├─ vtable+0  et_FindToken
                           │    ├─ vtable+4  et_OpenToken(devId="09189434") + et_Verify(pinType=0, pin="0123456789ABCDEF")
                           │    ├─ vtable+0x30  et_GetSN → 16 字符 hex
                           │    ├─ vtable+0x18  et_CloseToken
                           │    └─ 失败 → FUN_100265c0(&err, 0x37, 0x3C)  (错误码 55/60)
                           └─ FUN_10022a60(singleton, hwnd, 0)
                                └─ new CDogPnpWindow (0x4AC 字节)
                                     ├─ Create(hwnd, L"UIDogPnpWindowFirst", 0x56000000, ...)
                                     ├─ ShowWindow(SW_HIDE)
                                     └─ RegisterDeviceNotificationW(GUID_DEVINTERFACE_USB_DEVICE)
                                          ↓
                                     [等待 WM_DEVICECHANGE]
                                          ├─ DBT_DEVICEARRIVAL        → 回调槽 0
                                          └─ DBT_DEVICEREMOVECOMPLETE → 回调槽 1
```

学生端同理，但走 `AddStudentEncryptConnect` → `FUN_10013600` → `FUN_10022720` → `FUN_100228d0` + `FUN_10022a60`。

---

## §8 配置文件与路径

| 字符串 | VA | 用途 |
|---|---|---|
| `APPDATA` | `0x1007b150` | 环境变量，取 `%APPDATA%` |
| `Mmc` | `0x1007b158` | 子目录名 → `%APPDATA%\Mmc\` |
| `skin\core.conf` | `0x1007b15c` | 主配置 |
| `user.conf` | `0x1007b16c` | 用户配置 |
| `.conf` | `0x1007b178` | 配置扩展名 |
| `..\skin\core.conf` | `0x1007b194` | 相对路径回退 |
| `general.conf` | `0x1007b1a8` | 通用配置（`FUN_10013010`） |
| `skin\res.config` | `0x1007b1b8` | 资源映射 |
| `info` | `0x1007b184` | 日志级别 |
| `debug` | `0x1007b18c` | 日志级别 |
| `/` | `0x1007b180` | 配置项分隔符（`FUN_10013910` 逐行解析用） |
| `EncryptImpLib.dll` | `0x100946e0` | 自身模块名（`GetModuleFileNameW` 用） |

`FUN_10013010`（读 `general.conf`）和 `FUN_10013460`（读 `user.conf`）结构一致：

```c
读取 <config>.conf 的每一行
  用 '/' 分割成 key/value
  FUN_1000c920 → 构造解析器
  FUN_10013910 → 逐行回调写入 map
```

> 注意 `FUN_10013620` 还调用了 `GetFileAttributesW` 检查文件存在性，且区分 `param_1 == '\0'` 与 `!= '\0'` 两条分支（宽字符 vs 窄字符路径）。

---

## §9 分析过程中的坑（供复现参考）

### 9.1 PE 导出表序号基址 bug

`tools/rea/peinfo.py` 原实现：

```python
names[u32(d, oo + i*2)] = nm      # ← 错：AddressOfNameOrdinals 是 WORD
for i in range(nfun):
    out['exports'].append({'ord': i, 'name': names.get(i)})   # ← 错：忽略了 Base
```

导致 1,980 个导出全部 `name=None`。修正为：

```python
names[u16(d, oo + i*2)] = nm
obase = u32(d, o + 16)          # 导出目录 +0x10 = Base
for i in range(nfun):
    out['exports'].append({'ord': i + obase, 'rva': rva, 'name': names.get(i)})
```

### 9.2 RTTI 类型描述符搜索必须限定在 `.data`

`.rdata` 段里也有大量 `. ?AV...` 形态的字符串（DuiLib 的 `#pragma comment(lib)` 痕迹、`__FILE__` 残留），若全文件搜索会产生数百条噪声。真正的 TypeDescriptor 都在 `.data` 段（本例 `0x100af900`–`0x100b1a00`）。

### 9.3 COL 识别必须校验 `signature == 0`

Complete Object Locator 的 `signature` 字段（+0x00）在 x86 上必须为 0。若不校验，会误把 TypeDescriptor 自身的 vftable 指针当成 COL，得到错误的 vftable 地址。

### 9.4 Ghidra 对超大函数的限制

`Teacher.exe!FUN_0056cc60`（0x56cc60–0x577760，约 43 KB）的 `procedure_pseudo_code` 在 600 秒后超时失败。这不是 Ghidra 缺陷，而是该函数规模超出反编译器默认预算。**替代方案**：`objdump -d --start-address=... --stop-address=...` 直接反汇编指定区间，精度足够定位调用序列。

---

## §10 复刻所需的最小实现

若目标是"在没有实体加密狗的情况下让程序跑起来"，有三个层次：

### 层次 1：让 `AddStudentEncryptConnect` / `AddTeacherEncryptConnect` 返回"成功"

`Student.exe` 只看返回值是否非 0，然后写 `TeaSide\Flag=1`。因此一个**桩 DLL** 只需：

```c
char __cdecl AddStudentEncryptConnect(HWND h) {
    // 创建一个假的"狗已插入"状态，让上层认为成功
    return 1;                      // 非 0 即成功
}
void __cdecl AddTeacherEncryptConnect(HWND h) { /* 同上，无返回值 */ }
void __cdecl EncryptDlg(void) { }
void __cdecl UnLoadPnpWindow(void) { }
```

配合 `TeaSide.ini` 的 `[TeaSide] Flag=1`，即可绕过狗检测。

### 层次 2：保留狗的语义但用软件模拟

需要实现 `ILCETAuthorize` 的 13 个方法 + 一个软件 ET99 模拟器（把 `et_*` 换成内存/文件存储）。关键是 `MD5_HMAC` 的密钥——**这个密钥只存在于实体狗内，静态分析无法得到**。所以层次 2 只能在层次 1 的"信任自己"前提下成立，无法与正版狗互通。

### 层次 3：完整复刻（需实体狗）

需要：
1. 一只 ET99 狗，用 `et_GenSOPIN` / `et_SetKey` 初始化
2. 逐位复刻 §6.1/§6.2 的 Base32 编解码（不能用现成库）
3. 复刻 §5 的四步校验

---

## §11 与其他组件的关系

```
Student.exe ──GetProcAddress──> EncryptImpLib.dll ──import──> FT_ET99_API.dll ──HID/SETUPAPI──> ET99 USB 狗
Teacher.exe ──LoadLibraryW────>        │
                                       └──> 写 TeaSide.ini [TeaSide] Flag = 0/1

StudentLogic.dll ──import──> MmcImplBase.dll  （与加密狗无关）
MainLogic.dll    ──import──> MmcImplBase.dll  （与加密狗无关）
```

**结论**：`EncryptImpLib.dll` 是**授权层**，不是**传输层**。它不参与任何教学消息的加密/解密。`Student.exe` 里出现的 CryptoPP `3DES-EDE2/CBC` 是另一套独立机制（用于与教师的加密通道），与 ET99 无关。

> 这一点修正了此前报告中"即便通道由 `EncryptImpLib.dll` 建立"的推断——`EncryptImpLib.dll` 只决定**是否允许**建立加密连接，不负责**如何**加密。

---

## §12 关键函数索引

| VA | 大小 | 名称 | 作用 |
|---|---|---|---|
| `0x1001c080` | 1,079 B | `AddStudentEncryptConnect` | 学生端入口 |
| `0x1001c140` | 926 B | `AddTeacherEncryptConnect` | 教师端入口 |
| `0x1001c210` | 353 B | `EncryptDlg` | **空壳** |
| `0x1001c270` | 525 B | `UnLoadPnpWindow` | 关闭监控窗口 |
| `0x10021b40` | 4,008 B | `CET99Operation::Verify` | **授权码校验核心** |
| `0x10021e90` | 319 B | — | 生成 15 字符 GUID 挑战 |
| `0x10022030` | 775 B | — | `et_GetSN` → 16 字符 hex |
| `0x10021420` | 4,740 B | — | 写令牌 + MD5 交叉校验 |
| `0x10022230` | 3,030 B | — | 授权状态机（错误码 1/2/3/4） |
| `0x10022720` | 1,513 B | — | 学生端初始化 |
| `0x100220d0` | 1,851 B | — | 教师端初始化 |
| `0x100228d0` | 1,474 B | — | 狗校验（devId `09189434` + PIN `0123456789ABCDEF`） |
| `0x10022540` | 348 B | — | 伪随机串（`srand(GetTickCount())`） |
| `0x100225e0` | 1,298 B | `CDogPnpWindow::HandleMessage` | 设备插拔消息 |
| `0x10022d00` | 256 B | — | `DBT_DEVICEARRIVAL` 分派 |
| `0x100233b0` | 1,640 B | — | 按设备路径查狗并回调 |
| `0x10024f00` | 6,799 B | — | 自定义 Base32 编码 |
| `0x100252f0` | 5,543 B | — | 自定义 Base32 解码 |
| `0x10024810` | 540 B | — | 字母表查表 |
| `0x100210e0` | 676 B | — | 写 `0xCC` 激活标志 |
| `0x10022a60` | 1,050 B | — | 创建 `CDogPnpWindow` |

---

## §13 覆盖度与残留未知

### 13.1 机械覆盖度

| 指标 | 值 |
|---|---|
| 过程总数 | 5,247（本地 4,803 + 外部 444） |
| 反编译成功 | **4,803 / 4,803（100%）** |
| 空函数体 | 0 |
| 伪代码总字节 | 3,450,154 |
| 伪代码中位数 | 357 B |
| 最大函数 | `0x1003bfb9` `DuiLib::CRenderEngine::DrawHtmlText` 76,439 B |
| 调用边 | 5,814 |
| 字符串 | 3,346 |
| 业务字符串 xref | 58 个全部解析，0 失败 |

### 13.2 残留未知（诚实清单）

| # | 未知项 | 原因 | 影响 |
|---|---|---|---|
| 1 | **`FT_ET99_API.dll` 内部实现未逆向** | 本次范围限定在两个 DLL；但它是真正的 HID 驱动层（`HidD_*` + `SetupDi*`），若需要完整复刻狗通信必须再逆向 | 中 |
| 2 | **狗内 HMAC 密钥** | 硬件内部，静态不可得 | 高（无法离线伪造授权） |
| 3 | **`et_*` 返回码语义表** | 只观察到 `3`、`6` 为成功，`0xEF`–`0xFF` 为失败（取低 4 位存 `+0x08`）；完整码表需 `FT_ET99_API.dll` 或官方文档 | 低 |
| 4 | **`0x10022230` 的状态机错误码 `1/2/3/4`** | 反编译可见 `local_180 = 1 或 2`、`local_17c = 3 或 4`，但映射到中文提示需运行时观察 | 低 |
| 5 | **`skin\core.conf` / `user.conf` 的实际键值** | 配置文件不在样本内 | 低（不影响授权逻辑） |
| 6 | **`CDogPnpWindow` 的 DuiLib XML 皮肤** | `UIDogPnpWindow.xml` 不在样本内 | 低 |
| 7 | **`EncryptDlg` 为何保留** | 已证实为空壳，保留原因属历史遗留，无法从二进制确定 | 无 |

### 13.3 与已有报告的关系

- `reports/student/01_FULL_REVERSE.md` §19 曾把"`EncryptImpLib!AddStudentEncryptConnect` 的加密算法"列为未解项 —— **本文已解决**，但结论是"它不是加密算法，是加密狗授权"。
- `reports/student/01_FULL_REVERSE.md` §1633 关于"通道由 EncryptImpLib 建立"的表述 —— **本文修正**为"EncryptImpLib 只决定是否允许，不参与通道加密"。
- `reports/00_SYSTEM_ARCHITECTURE.md` §206/§211 把本 DLL 列为"学生端加密连接（仍未逆向）" —— **本文已完成**，并修正定性为"ET99 加密狗授权模块"。
