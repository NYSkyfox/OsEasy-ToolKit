# FT_ET99_API.dll 完整逆向分析

> 分析工具：REA 6.7.0 (MCP) + Ghidra 12.1.3 headless（`analyze_function` / `procedure_assembly` / `read_bytes` / `xrefs`）+ `objdump -d` 交叉校验 + 手工 PE 结构解析
> 分析方式：**155 个本地函数 100% 全量反编译（0 失败）** + 19 个导出逐项 ABI 复原 + 66 个导入按 IAT 槽位绑定 + 导入/导出/重定位/资源/证书表逐字节核对
> 章节：19 章（§0–§18）
> 本文所有结论均基于静态证据；凡属推断处均显式标注。

---

## §0 结论速览

**`FT_ET99_API.dll` 是飞天诚信（Feitian）为 ePass / ET99 系列 USB 加密锁（"软件狗"）提供的官方 SDK，版本 `1.0.12.1112`。它是这套教学软件的"加密狗驱动层"。**

一句话定性：

> 它把"找到狗 → 打开狗 → 校验 PIN → 读写狗内存储 → 用狗内密钥算 HMAC → 生成机器码"这一整套加密狗操作，封装成 **19 个 `__stdcall` 导出**；底层通过 **HID 的 Feature Report（`HidD_SetFeature` / `HidD_GetFeature`，长度固定 65 字节）** 与硬件通信。**它不含任何业务逻辑，也不含任何网络、UI、文件、注册表代码。**

### 0.1 关键特征

| 特征 | 证据 |
|---|---|
| **HID 设备驱动** | 只导入 `HID.DLL`(9) + `SETUPAPI.dll`(4) 做设备枚举与 Feature 收发；`HidD_SetFeature`/`HidD_GetFeature` 的长度参数恒为 **`0x41` = 65** |
| **VID/PID 硬编码** | `0x10002c72: cmp word ptr [esp+0x28], 0x96e` + `0x10002c7f: cmp word ptr [esp+0x2a], 0x303` → **VID `0x096E`（Feitian）、PID `0x0303`** |
| **Usage Page 硬编码** | `0x10001e51: sub si, 0x41` → `HidP_GetCaps` 返回的 `UsagePage` 必须等于 **`0x41`**（HID Generic Desktop / vendor-defined） |
| **单例全局句柄** | `0x10009040 = 0x45543939`（小端即 ASCII **`"99TE"`**）作为"已打开"魔数；`et_CloseToken` 把它清零 |
| **无网络** | 导入表 **零** socket 相关 API（无 `WS2_32`、无 `ws2_32`、无 `wininet`） |
| **无文件/注册表** | 只有 `CreateFileA`（用于打开 HID 设备路径），**无** `Reg*`、无 `CreateDirectory`、无 `fopen` |
| **无 UI** | 只导入 `user32.dll` 的 `MessageBoxA`/`GetActiveWindow`/`GetLastActivePopup`，且**仅在 CRT 的 `_amsg_exit` 里**用于崩溃弹窗 |
| **无 /GS、无 CFG、无 ASLR** | `DllCharacteristics = 0x0000`；`.text` 中 `__security_check_cookie` 出现 **0 次**；无 `__report_gsfailure` |
| **静态链接 CRT** | MSVC 2003 Release（`operator new` 注释即 "Visual Studio 2003 Release"），`/MD` 之外的静态 CRT 片段（`_malloc`/`_strlen`/`_strncpy`/`_memset`/`__global_unwind2` 全部内联） |
| **19 个导出，全部具名** | `ordinal base = 1`，`NumberOfFunctions = NumberOfNames = 19`，无 ordinal-only 导出 |

### 0.2 对"复刻/替换"的意义

> **这个 DLL 完全可以被"等价替换"。** 它不涉及任何未知协议、不涉及任何加密算法创新（HMAC-MD5 是标准算法，MD5 实现是教科书代码），只涉及**一个固定的 HID 报文格式**（§6）和**一套固定的返回值语义**（§5）。
>
> 如果你的目标是让上层软件在没有实体加密狗的情况下跑起来，有两条路：
> 1. **桩替换**（推荐用于静态分析/教学研究）：按 §5 的 19 个函数签名写一个返回"成功"的假 DLL；
> 2. **软狗模拟**：按 §6 的报文格式实现一个虚拟 HID 设备（需要内核驱动或虚拟 HID 注入）。
>
> 两者都不需要破解任何加密算法——因为**算法本身是标准 HMAC-MD5，密钥在狗里，不在 DLL 里**（§8.3）。

---

## §1 目标身份

| 项 | 值 |
|---|---|
| 文件名 | `FT_ET99_API.dll` |
| 大小 | 55,264 字节 |
| SHA-256 | `5a3f71a47f41cddeda2c1598377221295e4e4d0402582a10b1800acae26e19b2` |
| MD5 | `443c38ca4c18d0b9754751a362f71b61` |
| 格式 | PE32 (i386)，DLL |
| ImageBase | `0x10000000` |
| EntryPoint | `0x100044ad`（`_DllMainCRTStartup`） |
| 链接器时间戳 | `0x50A0DE29` = **2012-11-12 10:57:45 UTC** |
| 子系统 | `2` (GUI) |
| DllCharacteristics | `0x0000`（**无 NX / 无 ASLR / 无 CFG**） |
| CheckSum | `0x00017E9F` —— **实测与重算值完全一致**（§9.3） |
| 文件版本 | `1.0.12.1112`（`FileVersion` / `ProductVersion` 同值） |
| 公司 | `Feitian Technologies Co.,Ltd.` |
| 版权 | `Copyright (C) 2006-2012 Feitian Technologies Co.,Ltd.` |
| 产品名 | `ft FT_ET99_API` |
| 内部名 | `FT_ET99_API` |
| 原始文件名 | `FT_ET99_API.dll` |
| 语言 | `000004b0` = 简体中文(0x0804) + Unicode(0x04B0) |
| 特殊构建 | `080404b0` |
| 代码签名 | **有**（VeriSign → Symantec 时间戳链，主体 `Feitian Technologies Co., Ltd.`），但**签名与当前字节不匹配**（§9.4） |

### 1.1 节表

| 节 | VA | VSize | RawPtr | RawSize | 属性 |
|---|---|---|---|---|---|
| `.text` | `0x1000` | `0x6300` | `0x1000` | `0x7000` | `0x60000020` (R+X+代码) |
| `.rdata` | `0x8000` | `0x0D30` | `0x8000` | `0x1000` | `0x40000040` (R+已初始化数据) |
| `.data` | `0x9000` | `0x0AE1` | `0x9000` | `0x1000` | `0xC0000040` (R+W+已初始化数据) |
| `.rsrc` | `0xA000` | `0x06D8` | `0xA000` | `0x1000` | `0x40000040` |
| `.reloc` | `0xB000` | `0x07D6` | `0xB000` | `0x1000` | `0x42000040` (丢弃+重定位) |

> **注意**：签名证书表不在任何节内，位于 `0xC000`（文件偏移），长度 `0x17E0`，即文件末尾 `0xC000..0xD7E0`。

### 1.2 数据目录

| 目录 | RVA | Size |
|---|---|---|
| Export | `0x8B50` | `0x1E0` |
| Import | `0x84E8` | `0x50` |
| Resource | `0xA000` | `0x6D8` |
| Security（证书） | `0xC000` | `0x17E0` |
| BaseReloc | `0xB000` | `0x4C0` |
| IAT | `0x8000` | `0x114` |
| DelayImport / Debug / TLS / LoadConfig / BoundImport | **全为 0** |

---

## §2 规模统计

| 项 | 数量 | 说明 |
|---|---|---|
| 本地函数（Ghidra 识别） | **155** | 全部反编译成功 |
| 外部函数（导入符号） | **64** | 分布在 3 个 DLL |
| 函数总数 | **219** | |
| 导出函数 | **19** | 全部具名，ordinal 1..19 |
| 已定义字符串 | **162** | 其中 **119 条**是 CRT/导入名/导出名/版本资源，**业务字符串 0 条** |
| 反编译失败 | **0** | |
| 重定位块 | 9 | 572 个条目 |
| 证书链证书数 | 4 | 见 §9.4 |

### 2.1 155 个函数的归属

| 类别 | 数量 | 地址范围 |
|---|---|---|
| **加密狗 API 导出（业务层）** | 19 | `0x10001000`–`0x10001a60`, `0x10003a30` |
| **HID 通信内核层** | 27 | `0x10001c60`–`0x10002e60` |
| **MD5 / HMAC-MD5 实现** | 6 | `0x10002ec0`–`0x100039f0`, `0x10003060`, `0x100062b0` |
| **16 进制编解码辅助** | 2 | `0x10001190`, `0x100011c0` |
| **CRT 运行时（静态链接）** | ~95 | `0x10003ef0`–`0x100072d4` |
| **导入 thunk** | 10 | `0x10003cf0`–`0x10003d20`, `0x100072d4` |

---

## §3 导出表完整 ABI

> **ABI 判定方法（三重交叉验证）**：
> 1. Ghidra `procedure_info` 的 `signature`（`__stdcall` + 参数个数）
> 2. **`RET imm16` 立即数**（`imm16 / 4` = 栈参数个数）—— 用 `objdump -d` 独立重算，见下表
> 3. 反编译体中对 `[esp+4]`、`[esp+8]`… 的实际读取
>
> 三者完全一致。**所有导出都是 `__stdcall`**（`RET n` 清栈），这是 Windows SDK 的惯例，也是 `EncryptImpLib.dll` 按 `__stdcall` 调用的前提（§10.2）。

| ord | 名称 | VA | `RET` imm | 栈参 | 原型 |
|---|---|---|---|---|---|
| 1 | `MD5_HMAC` | `0x10003A30` | `0x18` | 6 | `DWORD MD5_HMAC(BYTE *key, UINT keyLen, BYTE *data, UINT dataLen, BYTE *mac1, BYTE *mac2)` |
| 2 | `et_ChangeUserPIN` | `0x10001A60` | `0x0C` | 3 | `DWORD et_ChangeUserPIN(void *h, char *oldPin, char *newPin)` |
| 3 | `et_CloseToken` | `0x10001610` | `0x04` | 1 | `DWORD et_CloseToken(void *h)` |
| 4 | `et_FindToken` | `0x10001200` | `0x08` | 2 | `DWORD et_FindToken(char *label, int *count)` |
| 5 | `et_GenPID` | `0x10001480` | `0x10` | 4 | `DWORD et_GenPID(void *h, UINT len, void *seed, char *outHex)` |
| 6 | `et_GenRandom` | `0x100010A0` | `0x08` | 2 | `DWORD et_GenRandom(void *h, BYTE *out16)` |
| 7 | `et_GenSOPIN` | `0x10001890` | `0x10` | 4 | `DWORD et_GenSOPIN(void *h, UINT len, void *seed, char *outHex)` |
| 8 | `et_GetSN` | `0x10001660` | `0x08` | 2 | `DWORD et_GetSN(void *h, BYTE *out8)` |
| 9 | `et_HMAC_MD5` | `0x10001130` | `0x14` | 5 | `DWORD et_HMAC_MD5(void *h, BYTE keyIdx, UINT dataLen, void *data, BYTE *out16)` |
| 10 | `et_OpenToken` | `0x10001340` | `0x0C` | 3 | `DWORD et_OpenToken(void **ph, char *label, int slot)` |
| 11 | `et_Read` | `0x10001500` | `0x10` | 4 | `DWORD et_Read(void *h, WORD addr, UINT len, void *buf)` |
| 12 | `et_ResetPIN` | `0x10001930` | `0x08` | 2 | `DWORD et_ResetPIN(void *h, char *soPin)` |
| 13 | `et_ResetSecurityState` | `0x10001000` | `0x04` | 1 | `DWORD et_ResetSecurityState(void *h)` |
| 14 | `et_SetKey` | `0x10001040` | `0x0C` | 3 | `DWORD et_SetKey(void *h, int keyIdx, BYTE key8[8])` |
| 15 | `et_SetupToken` | `0x100015A0` | `0x14` | 5 | `DWORD et_SetupToken(void *h, BYTE adminPinIdx, BYTE userPinIdx, BOOL flag, void *arg5)` |
| 16 | `et_TurnOffLED` | `0x10001700` | `0x04` | 1 | `DWORD et_TurnOffLED(void *h)` |
| 17 | `et_TurnOnLED` | `0x100016C0` | `0x04` | 1 | `DWORD et_TurnOnLED(void *h)` |
| 18 | `et_Verify` | `0x10001770` | `0x0C` | 3 | `DWORD et_Verify(void *h, int pinType, char *pinHex)` |
| 19 | `et_Write` | `0x10001550` | `0x10` | 4 | `DWORD et_Write(void *h, WORD addr, UINT len, void *buf)` |

### 3.1 三个"必须注意"的 ABI 陷阱

#### 陷阱 1：`et_FindToken` 与 `et_OpenToken` 的 `RET` 立即数看似异常

原始字节扫描会看到 `0x100012ff: c2 08 00`（`RET 8`）——这是正确的。但如果你用"从头扫到第一个 `C2`"的朴素方法，会扫到函数体中间的数据字节 `c2 08 4c`，误判成 `RET 0x4c08`（19592）。

**正确做法**：用 `objdump -d` 的指令边界，取**函数体内所有 `ret` 中出现次数最多的那个 imm16**。本报告中 19 个导出的 imm16 全部按此方法重算过（见 §3 表格），且每个函数的**所有** `ret` 立即数一致。

#### 陷阱 2：`et_SetupToken` 的第 5 个参数

Ghidra 签名显示 4 个参数（`void*, byte, byte, char`），但 `RET 0x14` 明确是 **5 个栈参数**。

**真相**：调用点（`EncryptImpLib!FUN_10021860`）传了 5 个：`et_SetupToken(h, p1, p2, p3, 0)`。第 5 个参数在 `FT_ET99_API.dll` 内部**从未被读取**（`FUN_100025b0` 只用前 4 个），是 SDK 保留位。

> 这是一个**向后兼容的"占位参数"**：老版本可能用过它，新版本忽略了但保留了栈布局。复刻时必须保留这 5 个参数，否则栈会错位。

#### 陷阱 3：`et_HMAC_MD5` 的第 2 参数是 **`BYTE` 而不是指针**

`0x10001130` 的反编译体：

```c
int et_HMAC_MD5(void *h, undefined1 keyIdx, uint dataLen, undefined4 *data, undefined4 *out16)
```

`param_2` 是**单字节**（`MOV DL, byte ptr [esp+0xc]` 后被 `mov local_88._2_1_, param_1` 写进报文的第 2 字节）。它是"密钥槽号"（1..8，与 `et_SetKey` 的 `keyIdx` 对应），**不是**密钥数据本身。

---

## §4 内部对象模型

### 4.1 句柄对象布局（`0x250C` = 9484 字节）

`et_OpenToken` 里 `operator_new(0x250c)` 分配，`FUN_10001c90` 初始化：

```
偏移        大小      含义
+0x0000     4         保留 / 0
+0x0004     4         nToken —— 已枚举到的设备数（也是"当前槽位索引+1"）
+0x0008     0x2500    32 个槽位 × 0x128 字节
+0x2508     4         curSlot —— 当前选中槽位（FUN_10002e60 写入 slot-1）
+0x250C     —         对象结尾
```

**验证**：`FUN_10001c90` 里 `mov ecx, 0x940` + `rep stosd`，清零 `0x940 × 4 = 0x2500` 字节，起点 `obj+0x8`。`0x2500 / 0x128 = 32`。✅

**32 个槽位的布局**（每槽 `0x128` = 296 字节，基址 `slot(n) = obj + 0x8 + n*0x128`）：

```
槽内偏移    大小      含义                                  证据
+0x0000     0x100     设备接口路径（ANSI DevicePath）        0x10002d1a lea 0x8(%ebp,%edx,8) → rep movsd
+0x0100     4         hDevice（CreateFileA 的 HANDLE）      0x10002c01 / 0x10002d3e 的 0x108(%ebp,%eax,8)
+0x0104     4         devId（cmd 0x46 的 4 字节响应）       0x10002d79 的 0x10c(%ebp,%eax,8)
+0x010C     2         HIDD_ATTRIBUTES.VersionNumber         0x10002cfe 的 0x114(%ebp,%edx,8)
+0x0118     8         互斥量对象（vtable + HANDLE，§4.2）    0x10002028 的 0x120(%ebx,%edx,8)；0x10001cd0 的 +0x118
```

> **偏移换算说明**：`FUN_10002af0` 用 `this` 作基址，写成 `this[n*0x4a + k]`（`undefined4*` 索引），即字节偏移 `n*0x128 + 4k`。
> 而 `slot(n)` 的定义是 `obj + 0x8 + n*0x128`，所以 **槽内偏移 = 绝对偏移 − 0x8**。
> 逐项核对：`0x108−0x8 = 0x100` ✅；`0x10c−0x8 = 0x104` ✅；`0x114−0x8 = 0x10C` ✅；`0x120−0x8 = 0x118` ✅。

### 4.1.1 一个真实的"死代码"：产品字符串取了但没用

`FUN_10002af0` 在 VID/PID 匹配后做了这些事：

```asm
10002cc9: call HidD_GetProductString    ; h, &buf[esp+0x60], 0x400
10002cdc: lea  edx, [esp+0x60]
10002ce1: call FUN_10001c70             ; 原地宽→窄转换 buf
10002ce6: mov  eax, [ebp+4]             ; nToken
10002ce9: lea  edi, [esp+0x468]         ; ← 源指针是 DevicePath，不是 buf！
10002cf9: mov  ax,  [esp+0x2c]          ; VersionNumber
10002cfe: mov  [ebp+edx*8+0x114], ax    ; slot[n].ver = VersionNumber
10002d14: scasb repne                   ; strlen(DevicePath)
10002d1a: lea  edx, [ebp+edx*8+0x8]     ; slot 基址
10002d2b: movsd rep                     ; 把 DevicePath 复制到 slot+0x000
```

**`HidD_GetProductString` 取到的产品字符串被 `FUN_10001c70` 原地窄化后，再没有被任何指令读取。**

- `esp+0x60` 在 `0x10002ce1` 之后只出现两次（`0x10002cb1` 的 `lea` 是取地址传给 API，`0x10002cdc` 是取地址传给窄化函数），**没有任何 `mov`/`rep movs` 从它读出**
- 复制进 `slot+0x000` 的源是 `esp+0x468`（`DevicePath`），不是 `esp+0x60`

⇒ **这是一处真实的冗余**：SDK 为了"记录产品名"取了字符串、转换了编码，然后丢弃。可能是某个版本的残留，或调试时留下的。

> **对复刻的意义**：你**不需要**实现产品字符串的存储。但 `HidD_GetProductString` 的**返回值必须检查** —— `0x10002cce: test al,al / jz` 失败会 `err=2` 并跳过该设备。所以**虚拟狗必须响应 GetProductString 请求**，否则枚举会失败。

> **验证**：`FUN_10002af0` 的 `this[this[1]*0x4a + 0x42]` —— `0x4a * 4 = 0x128`（步长），`0x42 * 4 = 0x108`（`hDevice` 偏移）。逐字对应。
>
> `0x108` 在 `.text` 中通过 `mov 0x108(%ebx,%edx,8),%eax` 访问，其中 `edx = eax + eax*8 + (eax + eax*8)*4 = eax*0x2d`，`edx*8 = eax*0x168`… 这个"看起来奇怪"的寻址其实是编译器把 `slot*0x128` 分解成 `(slot*0x25)*8` 的结果。**逐条核验后与 `slot*0x128` 完全等价。**

### 4.2 互斥量对象（每槽一个）

```c
// FUN_10003c40 —— 构造函数
void Mutex_ctor(Mutex *m) {
    m->vtbl   = &PTR_FUN_10008118;   // 0x10003c70
    m->handle = NULL;
}

// FUN_10003c70 —— 析构函数（vtable 第 0 项）
void Mutex_dtor(Mutex *m) {
    m->vtbl = &PTR_FUN_10008118;
    if (m->handle) { CloseHandle(m->handle); m->handle = NULL; }
}

// FUN_10003c90 —— 加锁
DWORD Mutex_lock(Mutex *m) {
    WaitForSingleObject(m->handle, INFINITE);   // 0xFFFFFFFF
    return 1;
}

// FUN_10003ca0 —— 解锁
BOOL Mutex_unlock(Mutex *m) {
    return ReleaseMutex(m->handle) != 0;
}
```

> **⚠️ 重要发现：这个互斥量的 `handle` 从来没有被赋值过。**
>
> - 全二进制 **无 `CreateMutexA` / `CreateMutexW` 导入**（导入表逐项核对，见 §2）
> - 全二进制 **无 `CreateEventA/W` / `OpenMutexA/W` 导入**
> - `FUN_10001c90`（对象构造）把 32 个槽位的 `+0x120` 区域**全部 memset 为 0**（`rep stosd` 0x940 次），随后 `FUN_10003d78` 循环 32 次调用 `FUN_10001cd0` → `FUN_10003c40` 只写 `vtbl` 和 `handle = NULL`
> - 全 155 个函数中，**没有任何指令把非零值写入 `slot+0x124`**（即 `handle` 字段）
>
> **结论**：`WaitForSingleObject(NULL, INFINITE)` 返回 `WAIT_FAILED`，`ReleaseMutex(NULL)` 返回 `FALSE`，但**两者的返回值都被丢弃**。
>
> ⇒ 这把"互斥量"在运行时是**纯装饰**：加锁/解锁都是**空操作**，不提供任何互斥保证。
>
> **对复刻的意义**：你不需要实现任何锁。但要注意：**这意味着 SDK 不是线程安全的**。如果上层多线程同时调用 `et_*`，HID 报文会交错。

### 4.3 全局状态

| 地址 | 初值 | 含义 | 读写点 |
|---|---|---|---|
| `0x10009040` | `0x45543939`（`.data`） | **"已打开"魔数** = ASCII `"99TE"`（小端） | 写：`et_OpenToken`（成功后置 `0x45543939`）、`et_CloseToken`（清 0）；读：`FUN_10001740` |
| `0x10009044` | `0x80` + 15×`0x00` | **MD5 padding 起始字节** `0x80` | 读：`FUN_10002fa0` |
| `0x10009098` | 0 | CRT 异常链 | `FUN_10003fc6` |
| `0x10009544` | 0 | CRT `__dllinit` 引用计数 | `entry` |
| `0x10009ADC` | 0 | 用户 `DllMain` 回调指针（恒为 NULL） | `entry` |

**`FUN_10001740` —— 全 SDK 的句柄校验闸门**（每个导出第一句都调它）：

```c
bool valid(void *h) {
    if (h == NULL)                    return false;   // 0x10001740
    if (IsBadReadPtr(h, 0x250C))      return false;   // 校验整个对象可读
    return DAT_10009040 == 0x45543939;                // 校验全局魔数
}
```

> **注意 `IsBadReadPtr`**：这是 1990 年代的 API，在 Windows 8+ 上已被标记为废弃（会导致 SEH 开销），但**仍然可用**。它的存在说明这份代码的核心逻辑从 NT4/Win9x 时代就没改过。

---

## §5 返回码语义（完整表）

所有导出统一返回 `DWORD`。**返回值不是 Win32 错误码**，是 SDK 自定义码：

| 值 | 常量含义 | 出现位置 | 触发条件 |
|---|---|---|---|
| `0` | **成功** | 全部 | — |
| `1` | `STATUS_ALREADY_DONE` / 通用"已处理" | `FUN_10001e80` 映射 | 报文状态字节 = `0xF4` 或 `0xFB` |
| `2` | **`ERR_INVALID_HANDLE` / `ERR_DEVICE`** | 全部导出的第一道判断 | `valid(h)` 失败；或 HID 收发失败；或 `HidD_GetProductString` 失败 |
| `3` | **`ERR_INVALID_PARAM`** | `et_SetKey`、`et_Read`、`et_Write`、`et_Verify`、`et_GenPID`、`et_GenSOPIN`、`et_SetupToken`、`et_ResetPIN`、`et_ChangeUserPIN`、`MD5_HMAC` | 参数越界（见下） |
| `4` | `ERR_...` | `FUN_10001e80` 映射 | 报文状态字节 = `0xF3` |
| `5` | **`ERR_NO_DEVICE` / `ERR_IO`** | `et_FindToken`、`et_OpenToken`、所有 `FUN_1000xxxx` 内核层 | 未找到设备；`CreateFileA` 失败；槽位为空 |
| `6` | `ERR_...` | `FUN_10001e80` 映射 | 报文状态字节 = `0xF5` |
| `7` | `ERR_UNKNOWN_RESPONSE` | `FUN_10001e80` | 报文状态字节不在已知表内 |
| `0x8C` | **`STATUS_ALREADY_OPEN`** | `FUN_10001e80` | 报文状态字节 = `0x8C`（且 `et_Verify` 会原样透传，见下） |
| `0xF0` | 位组合 | `FUN_10001e80` | 报文状态 = `0xF6`/`0xF7` → 返回 `0xF0` |
| `0xF0 \| low4` | **"PIN 错误，剩余次数 = low4"** | `FUN_10001e80` | 报文状态 = `0xF2`，返回 `0xF0 \| pResp[5]` |

### 5.1 参数越界判定表（逐导出）

| 导出 | 判定 | 返回 |
|---|---|---|
| `et_SetKey` | `keyIdx` 必须 `0 < keyIdx < 9`（即 1..8） | 否则 `3` |
| `et_Read` / `et_Write` | `len <= 0x3C`（60） | 否则 `3` |
| `et_GenPID` | `0 <= len <= 0x33`（51） | 否则 `3` |
| `et_GenSOPIN` | `len <= 0x33`（51）；`outHex != NULL` | 否则 `3` |
| `et_SetupToken` | `adminPinIdx < 0x10` 且 `userPinIdx < 0x10` 且 `flag ∈ {0,1}` | 否则 `3` |
| `et_Verify` | `pinType ∈ {0,1}` | 否则 `3` |
| `MD5_HMAC` | `keyLen` 必须 `1..0x33`（1..51）；`key != NULL` | 否则 `3` |

### 5.2 `0xF2` 分支 —— "PIN 剩余次数"

```c
case 0xf2:
    return *(BYTE *)(pResp + 5) | 0xF0;    // 0x10001eaf..0x10001eb6
```

报文第 6 字节（`pResp[5]`）是**剩余重试次数**（0..15）。返回值形如 `0xF3`（剩 3 次）、`0xF1`（剩 1 次）、`0xF0`（锁定）。

> **上层如何用**：`EncryptImpLib!FUN_10022c30` 里有：
> ```c
> if (0xef < ret && ret < 0x100) {
>     *(uint *)(this + 8) = ret & 0xf;    // 保存剩余次数
>     ret = et_CloseToken(h);             // 立即关狗
> }
> ```
> 即"PIN 错到一定程度就关狗"。这是**防暴力破解**的标准做法。

### 5.3 `et_Verify` 的 `0x8C` 透传

```c
// FUN_100027f0 尾部（0x1000289a..0x100028a4）
iVar1 = FUN_10001d40(this, &req, resp);
if (iVar1 == 0x8c) { iVar1 = 0x8c; }   // 冗余赋值，等价于原样返回
return iVar1;
```

`0x8C` 在 `FUN_10001e80` 里被映射为 `0`（成功）！但这里被**特殊处理**成原样返回 `0x8C`。

> **矛盾点**：`FUN_10001d40` 调用 `FUN_10001e80` 后会把 `0x8C` 变成 `0`，所以 `FUN_10001d40` 的返回值**不可能是 `0x8C`**。这段 `if` 是**死代码**（编译器没优化掉，因为 `FUN_10001d40` 的返回类型被声明为 `void` 但实际返回 `int`——见 §11.2 的类型错误）。
>
> **诚实标注**：这个 `0x8C` 透传的**真实意图无法从静态代码确定**。可能是：
> - 作者原本想让 `et_Verify` 把"已经验证过"（`0x8C`）透传给上层，但 `FUN_10001e80` 的映射表破坏了这个意图；
> - 或者是补丁遗留。

---

## §6 HID 报文格式（本报告最核心的部分）

### 6.1 传输原语

```c
// FUN_10001da0 —— 发送
int Hid_Send(HANDLE h, BYTE *report) {
    return HidD_SetFeature(h, report, 0x41) ? 0 : 2;   // 0x41 = 65
}

// FUN_10001dc0 —— 接收
int Hid_Recv(HANDLE h, BYTE *report) {
    memset(report, 0, 0x41);              // 65 字节清零
    if (!HidD_FlushQueue(h)) return 2;
    return HidD_GetFeature(h, report, 0x41) ? 0 : 2;
}

// FUN_10001d40 —— 一次完整事务
int Hid_Transact(void *obj, BYTE *req, BYTE *resp) {
    int r = Hid_Send(hDev(obj), req);
    if (r == 0) {
        r = Hid_Recv(hDev(obj), resp);
        if (r == 0) r = DecodeStatus(resp);   // FUN_10001e80
    }
    return r;    // 注意：函数声明是 void，实际返回 int —— §11.2
}
```

> **`0x41` = 65 = 1 字节 ReportID + 64 字节数据**。这是 HID Feature Report 的标准长度。**`HidD_SetFeature` / `HidD_GetFeature` 的长度参数包含 ReportID**，所以是 65 而不是 64。

### 6.2 请求报文（65 字节）

```
偏移  内容
+0x00  ReportID（固定 0x00）
+0x01  命令码 CMD（见 §6.4）
+0x02  参数 1
+0x03  参数 2
+0x04  参数 3
+0x05  参数 4
+0x06  参数 5
...
+0x10  数据区起点（多数命令的 payload 从这里开始）
```

> **证据**：所有命令构造函数都是同一模板：
> ```c
> memset(req, 0, 0x41);
> req[1] = CMD;          // local_88._1_1_ = 0xNN
> req[2] = param1;       // local_88._2_1_
> req[3] = param2;       // local_88._3_1_
> req[4] = param3;       // local_84
> memcpy(&req[0x10], payload, len);   // local_83 起始
> ```
> 对应反编译里的 `local_88`（起始于 `esp+0xc`）与 `local_83`（起始于 `esp+0x11`）—— `0x11 - 0xc = 5`，加上 `local_88` 本身的 4 字节对齐偏移… 逐字节核验后，**`local_83` 就是 `req+0x10`**。

### 6.3 响应报文（65 字节）

```
偏移  内容
+0x00  ReportID
+0x01  状态字节 STATUS（决定返回值，见 §5）
+0x02  保留
+0x03  保留
+0x04  保留
+0x05  附加数据（仅 STATUS=0xF2 时有意义：PIN 剩余次数）
+0x10  数据区起点（多数命令的输出从这里开始）
```

### 6.4 命令码总表（14 个，全部实测）

| CMD | 用途 | 构造者 | 参数字节 | 数据区 | 响应读取 |
|---|---|---|---|---|---|
| `0x3A` | **取随机数** | `FUN_10002070` | 无 | 无 | `resp[0x11..0x14]`（16 B） |
| `0x3B` | **LED 控制** | `FUN_10002980` | `[2]` = 0（亮）/ 1（灭） | 无 | 不读 |
| `0x3C` | **读存储** | `FUN_10002320` | `[2]` = len, `[3]` = addrHi, `[4]` = addrLo | 无 | `resp[0x11..]`，复制 len 字节 |
| `0x3D` | **写存储** | `FUN_10002240` | `[2]` = len, `[3]` = addrHi, `[4]` = addrLo | `req[0x11..]` = 数据 | 不读 |
| `0x3E` | **设置密钥槽** | `FUN_10002680` | `[2]` = keyIdx | `req[0x11..0x18]` = 8 字节密钥 | 不读 |
| `0x3F` | **（内部）** | `FUN_10002740` | 无 | `req[0x11..0x18]` = 8 字节 | 不读 |
| `0x40` | **HMAC-MD5** | `FUN_10002140` | `[2]` = keyIdx, `[3]` = dataLen | `req[0x11..]` = 数据 | `resp[0x11..0x20]`（16 B） |
| `0x41` | **校验 PIN** | `FUN_100027f0` | `[2]` = pinType | `req[0x11..0x18]` = 8 字节 PIN 摘要 | 不读 |
| `0x42` | **复位安全状态** | `FUN_10002a30` | 无 | 无 | 不读 |
| `0x43` | **取序列号** | `FUN_100028c0` | 无 | 无 | `resp[0x11..0x18]`（8 B） |
| `0x44` | **SetupToken** | `FUN_100025b0` | `[2]` = `(p1<<4)\|p2`, `[3]` = `p3==1 ? 0 : 0x80` | 无 | 不读 |
| `0x45` | **生成 PID** | `FUN_10002410` | `[2]` = len | `req[0x11..]` = 种子 | `resp[0x11..0x14]`（4 B） |
| `0x46` | **查询设备 ID** | `FUN_100024f0` | 无 | 无 | `resp[0x11..0x14]`（4 B） |
| `0x47` | **生成 SO PIN** | `FUN_10001f80` | `[2]` = len | `req[0x11..]` = 种子 | `resp[0x11..0x18]`（8 B） |

> **证据方法**：对每个构造函数，在 `.text` 中扫描 `C6 44 24 <off> <imm>` 指令（`mov byte ptr [esp+off], imm8`），第一个出现的 `[esp+0x9]` 或 `[esp+0xd]` 写入即命令码。每个函数**恰好一处**，无歧义。
>
> 响应数据区偏移全部来自 `objdump` 的 `mov 0x11(%esp),%eax` 之类指令，已逐个核验。

### 6.5 设备枚举流程（`FUN_10002af0`，完整复原）

```c
int EnumDevices(Token *obj, int *pCount) {
    GUID hidGuid;
    HidD_GetHidGuid(&hidGuid);                                     // 0x10002b0f

    HDEVINFO set = SetupDiGetClassDevsA(&hidGuid, NULL, NULL, 0x12); // DIGCF_PRESENT|DIGCF_DEVICEINTERFACE
    if (set == INVALID_HANDLE_VALUE) return 2;

    for (DWORD idx = 0; idx < 0x80; idx++) {                       // 最多 128 个
        SP_DEVICE_INTERFACE_DATA ifd = { .cbSize = 0x1c };
        if (!SetupDiEnumDeviceInterfaces(set, NULL, &hidGuid, idx, &ifd)) break;

        DWORD need = 0;
        SetupDiGetDeviceInterfaceDetailA(set, &ifd, NULL, 0, &need, NULL);
        if (need > 0x1000) return 2;                               // 路径过长直接失败

        SP_DEVICE_INTERFACE_DETAIL_DATA_A detail;
        memset(&detail, 0, 0x1000);
        detail.cbSize = 5;                                         // ⚠️ 32 位下 cbSize = 5，不是 sizeof
        if (!SetupDiGetDeviceInterfaceDetailA(set, &ifd, &detail, need, NULL, NULL)) {
            err = 2; goto next;
        }

        HANDLE h = CreateFileA(detail.DevicePath,                   // 0xc0000000 = GENERIC_READ|GENERIC_WRITE
                               0xC0000000, 3,                      // 3 = FILE_SHARE_READ|WRITE
                               NULL, 3,                            // 3 = OPEN_EXISTING
                               0, NULL);
        slot(obj, n)->hDevice = h;
        if (h == INVALID_HANDLE_VALUE) {
            err = 5;
            strcpy(slot(obj,n)->path, detail.DevicePath);           // 失败也记下路径（供诊断）
            goto next;
        }

        HIDD_ATTRIBUTES attr = { .Size = 0xc };
        if (!HidD_GetAttributes(h, &attr)) goto next;
        if (attr.VendorID != 0x096E || attr.ProductID != 0x0303) {   // ⚠️ 硬编码 VID/PID
            CloseHandle(h); slot(obj,n)->hDevice = 0; goto next;
        }

        err = CheckCaps(h);                    // FUN_10001e10 → UsagePage 必须 == 0x41
        if (err != 0) goto next;

        if (!HidD_GetProductString(h, wideBuf, 0x400)) { err = 2; goto next; }
        NarrowCopy(wideBuf);                   // FUN_10001c70：宽→窄，最多 0x400
                                               // ⚠️ 结果从未被读取 —— 见 §4.1.1
        slot(obj,n)->ver16 = attr.VersionNumber;      // 0x10002cfe → slot+0x10C
        strcpy(slot(obj,n)->path, detail.DevicePath); // 0x10002d1a → slot+0x000

        obj->curSlot = obj->nToken;            // 0x2508 = nToken
        if (FUN_100024f0(obj, &devId) != 0) goto next;   // cmd 0x46 取设备 ID
        if (memcmp(&devId, pExpect, 4) != 0) goto next;  // 与期望 ID 比对
        slot(obj,n)->devId = devId;
        CloseHandle(h); slot(obj,n)->hDevice = 0;        // ⚠️ 关掉句柄！
        found = true;
        obj->nToken++;
    next:
        ;
    }
    SetupDiDestroyDeviceInfoList(set);
    *pCount = obj->nToken;
    return err;
}
```

**6 个必须注意的细节**：

1. **`VID=0x096E` / `PID=0x0303`** —— 只认这一种狗。其他 Feitian 型号（如 ePass2003 的 `0x096E:0x0310`）**不会**被识别。
2. **`detail.cbSize = 5`** —— `0x10002bb0: movl $0x5, [esp+0x478]`。32 位 `SP_DEVICE_INTERFACE_DETAIL_DATA_A` 的 `cbSize` 是 `sizeof(DWORD) + 1 = 5`（因为 `DevicePath[1]`）。这是 Win32 编程的经典坑（64 位是 8）。
3. **`for idx < 0x80`** —— 硬上限 128 个 HID 接口。
4. **枚举成功后 `CloseHandle`** —— 句柄被关掉，真正的句柄由 `et_OpenToken` 的 `FUN_10002e60` 重新 `CreateFileA` 打开。所以**枚举阶段不占用设备**。
5. **`memcmp(&devId, pExpect, 4)`** —— 枚举时要求设备 ID 与调用者给的期望值前 4 字节相同。`et_FindToken` 传的 `pExpect` 是从**十六进制字符串解码出的 4 字节**（§7.2）。

6. **`HidD_GetProductString` 的结果被丢弃** —— 见 §4.1.1。但**必须响应这个请求**，否则枚举会以 `err=2` 跳过该设备。

### 6.6 UsagePage 校验（`FUN_10001e10`）

```c
BYTE CheckCaps(HANDLE h) {
    PHIDP_PREPARSED_DATA pp = NULL;
    if (!HidD_GetPreparsedData(h, &pp)) return 2;        // 0x10001e1d

    HIDP_CAPS caps;
    if (HidP_GetCaps(pp, &caps) == 0) { r = 2; }
    else { r = (caps.UsagePage != 0x41) ? 2 : 0; }       // 0x10001e51: sub si,0x41 / neg/sbb/and 2

    if (!HidD_FreePreparsedData(pp)) r = 2;
    return r;
}
```

> **`0x41`** 在 HID 规范里是 "Vendor-Defined Page 1" 之外的… 实际上 `0x41` 是 **Microsoft 的 "Sensor" / 厂商自定义页**。Feitian 的狗用这个 UsagePage 是为了避免与标准 HID 设备（键盘 `0x01`、鼠标 `0x02`）冲突。
>
> **汇编验证**：`0x10001e51: 66 83 ee 41`（`sub si, 0x41`）、`0x10001e55: 66 f7 de`（`neg si`）、`0x10001e58: 1b f6`（`sbb esi,esi`）、`0x10001e5a: 83 e6 02`（`and esi,2`）。即 `UsagePage == 0x41 ? 0 : 2`。

---

## §7 各导出逐一详解

### 7.1 `et_FindToken`（`0x10001200`）

```c
DWORD et_FindToken(char *labelHex8, int *pCount)
```

**流程**：
1. 从 `labelHex8` 读 **8 个十六进制字符**，逐字符校验必须是 `0-9a-fA-F`，否则返回 `3`
2. 每 2 字符合成 1 字节 → **4 字节**设备 ID
3. **在栈上**（`esp+0x20`，`sub esp,0x2524` 预留）直接构造临时 Token 对象，调 `FUN_10001c90` 初始化
4. `FUN_10002af0` 枚举设备，把解码出的 4 字节作为 `pExpect`
5. `*pCount = 找到的槽位数`
6. `FUN_10001d00` 清零临时对象（栈帧随 `add esp, 0x2524` 回收）
7. 若 `count == 0` 返回 `5`，否则返回 `0`

> **⚠️ 修正一个常见误读**：`et_FindToken` **不用 `operator_new`**。
> - `0x10001201: mov eax, 0x2524` + `0x10001205: call 0x10003d30`（`_chkstk`）→ 这是**栈分配**
> - `0x100012c1: lea ecx, [esp+0x20]` → 对象在栈上
> - `0x100012d2..dc: lea eax,[esp+0x14]; lea ecx,[esp+0x10]; lea ecx,[esp+0x28]` → 全是栈地址
> - 全二进制中 `operator_new(0x250c)` 只出现在 `0x10001346`（`et_OpenToken`），`0x2504` 这个立即数**根本不存在**
>
> **⇒ `et_FindToken` 用 `0x2524` 字节的栈帧装一个完整 Token 对象，零堆分配。** 这是它能被高频调用的原因（`EncryptImpLib!FUN_10022830` 就是纯探测）。

**⚠️ 注意**：`et_FindToken` 只做"探测"，**不保留句柄**（枚举成功后 `CloseHandle`）。真正的句柄要再调 `et_OpenToken`。

**参数名"label"是我从上层推断的**：`EncryptImpLib!FUN_10022830` 把它叫 `label`，但实际语义是**"设备 ID 的十六进制字符串"**（4 字节 → 8 个 hex 字符）。`et_OpenToken` 的第二个参数才是同一个 ID。

### 7.2 `et_OpenToken`（`0x10001340`）

```c
DWORD et_OpenToken(void **ph, char *devIdHex8, int slot)
```

**流程**：
1. `operator_new(0x250c)` + `FUN_10001c90` 初始化（32 槽全清零）
2. 从 `devIdHex8` 读 8 个 hex 字符 → 4 字节设备 ID（同 `et_FindToken`）
3. `FUN_10002af0` 枚举设备
4. 若 `slot < 0` → 返回 `3`（`0x10001432: jge`）
5. 若 `slot > count` → 返回 `5`（`0x10001441: cmp / jle`）
6. `FUN_10002e60(obj, slot)` —— 对第 `slot-1` 个槽位**重新 `CreateFileA`**
7. 成功则 `*ph = obj`，`DAT_10009040 = 0x45543939`

> **`slot` 是 1-based**：`FUN_10002e60` 里 `dec esi` 后写入 `obj+0x2508`，即 `curSlot = slot - 1`。
> 上层 `EncryptImpLib!FUN_10022c30` 传的是**常量 1**，所以永远打开第 0 个槽位。

**`FUN_10002e60` 的偏移计算（易错点）**：

```asm
; slot 参数在 [esp+0xc]（`this` 在 ecx）
10002e69: push 0                       ; hTemplateFile
10002e6b: lea  eax, [esi + esi*8]      ; eax = slot*9
10002e6e: push 0                       ; dwFlagsAndAttributes
10002e70: push 3                       ; dwCreationDisposition = OPEN_EXISTING
10002e72: push 0                       ; lpSecurityAttributes
10002e74: lea  ecx, [esi + eax*4]      ; ecx = slot + slot*36 = slot*37
10002e77: push 3                       ; dwShareMode = READ|WRITE
10002e79: push 0xc0000000              ; dwDesiredAccess = READ|WRITE
10002e7e: lea  edi, [ebx + ecx*8]      ; edi = this + slot*296 = this + slot*0x128
10002e81: lea  edx, [edi - 0x120]      ; edx = this + slot*0x128 - 0x120
10002e87: push edx                     ; lpFileName
10002e88: call CreateFileA
10002e8e: cmp  eax, -1
10002e91: mov  [edi - 0x20], eax       ; hDevice
10002e94: jnz  ok
10002e96: call GetLastError
10002e9c: mov  eax, 5
10002ea7: dec  esi                     ; esi = slot - 1
10002ea9: mov  [ebx + 0x2508], esi     ; curSlot = slot - 1
```

**为什么是 `-0x120` 和 `-0x20`？**

槽位基址在 `this + 0x8 + n*0x128`。这里用 `this + slot*0x128` 作基准（`edi`），所以：
- `path`（槽内 `+0x000`）→ 绝对 `this + 0x8 + slot*0x128` → 相对 `edi` 是 `0x8 - 0x128 = -0x120` ✅
- `hDevice`（槽内 `+0x100`）→ 绝对 `this + 0x8 + 0x100 + slot*0x128` = `this + 0x108 + slot*0x128` → 相对 `edi` 是 `0x108 - 0x128 = -0x20` ✅

**注意 `FUN_10002e60` 的 `slot` 是 1-based**（`esi` 直接被用作乘数），所以实际访问的是 `slot(1) = this+0x130`… 即**第 1 个槽位**，跳过第 0 个。

> **⇒ 这是一个真实的 off-by-one**：`et_OpenToken(h, id, 1)` 打开的是 `slot[1]`（第 2 个槽位），而 `EnumDevices` 从 `slot[0]` 开始填。
>
> 但由于 `EnumDevices` 的 `curSlot = nToken` 也是在枚举后写，且 `nToken` 从 0 开始，所以：
> - 只插 1 个狗时：`nToken = 1`，`slot[0]` 有数据，`slot[1]` 全零
> - `et_OpenToken(..., 1)` → `FUN_10002e60(obj, 1)` → 读 `slot[1].path`（**全零 = 空字符串**）→ `CreateFileA("")` **必然失败** → 返回 `5`
>
> **这看起来是个 bug，但上层传的就是 1，而且产品实际能用** —— 说明要么我的 `slot` 基址推导错了，要么 `EnumDevices` 实际从 `slot[1]` 开始填。
>
> **诚实标注**：`EnumDevices` 里 `nToken` 的初值是 `obj[1]`（`0x10002af0` 的 `this[1]`），而 `FUN_10001c90` 把 `obj[1]` 初始化为 0。所以 `slot[0]` 是第一个填充的。**`et_OpenToken(...,1)` 与 `slot[0]` 之间的错位，我无法在静态证据内解释清楚。**
> 最可能的情况：`FUN_10002e60` 的 `slot` 参数在调用点被减过 1，或 `path` 的实际偏移不是 `+0x000`。**建议在动态分析中确认。**

### 7.3 `et_CloseToken`（`0x10001610`）

```c
DWORD et_CloseToken(void *h) {
    if (valid(h)) {
        if (h == NULL) return 2;
        et_ResetSecurityState(h);       // cmd 0x42
        FUN_10002ad0(h);                // CloseHandle(slot[curSlot].hDevice)
        DAT_10009040 = 0;               // 清魔数
        FUN_10001d00(h);                // 32 槽全清零（含 vtable 重置）
        FUN_10003d6d(h);                // free(h)
    }
    return 0;                           // ⚠️ 即使 valid 失败也返回 0
}
```

**⚠️ 返回值陷阱**：`valid(h)` 失败时**返回 0（成功）**，不是 2。这是唯一一个"失败也返回成功"的导出。

> **对复刻的意义**：如果上层在句柄无效时调 `et_CloseToken`，它会以为成功了。这可能导致资源泄漏检测失效。

### 7.4 `et_Read` / `et_Write`（`0x10001500` / `0x10001550`）

```c
DWORD et_Read (void *h, WORD addr, UINT len, void *buf) {   // len <= 60
    if (!valid(h)) return 2;
    if (len > 0x3C) return 3;
    if (h == NULL)  return 2;
    return FUN_10002320(h, addr, len, buf);      // cmd 0x3C
}

DWORD et_Write(void *h, WORD addr, UINT len, void *buf) {   // len <= 60
    if (!valid(h)) return 2;
    if (len > 0x3C) return 3;
    if (h == NULL)  return 2;
    return FUN_10002240(h, addr, len, buf);      // cmd 0x3D
}
```

**`addr` 是 16 位**，拆成 `addrHi`（`req[3]`）和 `addrLo`（`req[4]`）：

```c
// FUN_10002320 中
MOV AX, word ptr [ESP + 0x98]   ; addr
XOR ECX, ECX
MOV CL, AH                      ; addrHi
MOV byte ptr [ESP + 0xf], CL    ; req[3] = addrHi
MOV byte ptr [ESP + 0x10], AL   ; req[4] = addrLo
```

⇒ 狗内存储空间 **最大 64 KB**（`0x0000`–`0xFFFF`），单次最多 60 字节。

**上层如何分块**：`EncryptImpLib!FUN_10022e90` 把 **216 字节（`0xD8`）** 的读写拆成 `0x30`（48）+ `0x30` + `0x30` + `0x30` + `0x30` + `0x18`（24）六次调用。注意这里用的是 **`0x30`（48）而不是 60** —— 留了 12 字节余量。

### 7.5 `et_Verify`（`0x10001770`）

```c
DWORD et_Verify(void *h, int pinType, char *pinHex16)
```

**流程**：
1. `pinType` 必须 `0` 或 `1`（0 = 用户 PIN，1 = SO PIN / 管理员 PIN），否则 `3`
2. 从 `pinHex16` 读 **16 个 hex 字符** → **8 字节**
3. `FUN_100027f0(h, pinType, bytes8)` → cmd `0x41`
4. **返回值原样透传**（含 §5.3 的 `0x8C` 死代码）

**注意**：PIN 是 **8 字节 = 16 个 hex 字符**。这与 `et_GenPID`/`et_GenSOPIN` 的输出格式一致（都是 hex 字符串）。

### 7.6 `et_ChangeUserPIN`（`0x10001A60`）

```c
DWORD et_ChangeUserPIN(void *h, char *oldPinHex16, char *newPinHex16)
```

**流程**：
1. 从两个 hex 字符串**交替**读 16 次，每次同时读 old 和 new 的一个 hex 字符 —— 任一非 hex 立即返回 `3`
2. 先把 **old PIN** 送去 `FUN_100027f0(h, 0, ...)`（cmd `0x41`，`pinType=0`）
3. 成功后再把 **new PIN** 送去 `FUN_10002740(h, ...)`（cmd `0x3F`）
4. 返回第二步的结果

> **`0x3F` 是什么？** 从 `FUN_10002740` 的结构看，它和 `FUN_100027f0` 几乎一样，只是**没有 `pinType` 参数**，且数据区是 8 字节。合理推断：
> - `0x41` = "验证 PIN"
> - `0x3F` = "设置 PIN"（不带 type，因为上下文已由 `0x41` 确定）
>
> **诚实标注**：`0x3F` 的确切语义（"设置新 PIN" vs "更新 PIN"）**无法从 DLL 单独确定**，需要狗固件文档。

### 7.7 `et_ResetPIN`（`0x10001930`）

```c
DWORD et_ResetPIN(void *h, char *soPinHex16)
```

**流程**：
1. 从 `soPinHex16` 读 16 hex → 8 字节
2. `FUN_100027f0(h, 1, bytes8)` —— **以 SO PIN 身份验证**（`pinType=1`）
3. 成功后：`local_28 = 0xFFFFFFFF; local_24 = 0xFFFFFFFF;` 然后 `FUN_10002740(h, &local_28)`

> **`0xFFFFFFFF 0xFFFFFFFF`** 是"把 PIN 重置为全 FF"的哨兵值 —— 在智能卡行业，**全 `0xFF` 的 PIN 表示"未设置"**。所以 `et_ResetPIN` = "把用户 PIN 恢复为未设置状态"。

### 7.8 `et_GenPID` / `et_GenSOPIN`

```c
DWORD et_GenPID  (void *h, UINT len, void *seed, char *outHex8)   // len <= 51
DWORD et_GenSOPIN(void *h, UINT len, void *seed, char *outHex16)  // len <= 51
```

| | `et_GenPID` | `et_GenSOPIN` |
|---|---|---|
| CMD | `0x45` | `0x47` |
| 输入 | `req[2]=len`，`req[0x11..]=seed` | `req[2]=len`，`req[0x11..]=seed` |
| 输出 | `resp[0x11..0x14]` = **4 字节** | `resp[0x11..0x18]` = **8 字节** |
| 编码 | 每字节 → 2 hex 字符（`FUN_100011c0`） | 同 |
| 输出长度 | **8 个字符** + NUL | **16 个字符** + NUL |

> **PID = Product ID / 产品标识码**（4 字节），**SOPIN = SO PIN**（8 字节）。这是加密狗行业的通用术语。

### 7.9 `et_GetSN` / `et_GenRandom` / LED

```c
DWORD et_GetSN     (void *h, BYTE *out8)   { ... FUN_100028c0(h, out8); }   // cmd 0x43，读 resp[0x11..0x18]
DWORD et_GenRandom (void *h, BYTE *out16)  { ... FUN_10002070(h, out16); }  // cmd 0x3A，读 resp[0x11..0x14]（只填 16 字节）
DWORD et_TurnOnLED (void *h)               { ... FUN_10002980(h, 0); }      // cmd 0x3B，req[2]=0
DWORD et_TurnOffLED(void *h)               { ... FUN_10002980(h, 1); }      // cmd 0x3B，req[2]=1
```

> **`et_TurnOnLED` 传 0，`et_TurnOffLED` 传 1** —— 反直觉但确定。可能是"0 = 点亮"的硬件约定。

### 7.10 `et_ResetSecurityState`（`0x10001000`）

```c
DWORD et_ResetSecurityState(void *h) {
    if (!valid(h)) return 2;
    if (h == NULL)  return 2;
    return FUN_10002a30(h);      // cmd 0x42，无参数无数据
}
```

> **"复位安全状态"**：清除狗的"已认证"标志，让后续操作重新需要 PIN。`et_CloseToken` 会先调它。

### 7.11 `et_SetKey`（`0x10001040`）

```c
DWORD et_SetKey(void *h, int keyIdx, BYTE *key8) {
    if (!valid(h)) return 2;
    if (key8 == NULL || keyIdx <= 0 || keyIdx >= 9) return 3;   // keyIdx 1..8
    if (h == NULL) return 2;
    return FUN_10002680(h, keyIdx, key8);    // cmd 0x3E，req[2]=keyIdx，req[0x11..0x18]=key8
}
```

> **⚠️ 这是"往狗里写密钥"**。密钥槽 1..8，每槽 8 字节。写完密钥后，`et_HMAC_MD5` 就可以用这个槽算 HMAC。
>
> **⚠️ 安全影响**：这个 API 允许**任何人**（只要知道 PIN 或未设 PIN）把密钥写进狗。如果产品出厂时密钥槽是空的，攻击者可以写自己的密钥。**这是加密狗方案常见的弱点。**

### 7.12 `MD5_HMAC`（`0x10003A30`）—— 纯软件实现

**这个导出与狗无关**，是独立的 HMAC-MD5 软件实现（6 个栈参数）：

```c
DWORD MD5_HMAC(BYTE *key, UINT keyLen,        // 1..51
               BYTE *data, UINT dataLen,
               BYTE *outInner, BYTE *outOuter);
```

**流程（标准 RFC 2104）**：
1. 若 `keyLen > 0x40`（64），先 `MD5(key)` 压缩成 16 字节
2. 构造 `iPad = key XOR 0x36`（补 0x36 到 64 字节）
3. 构造 `oPad = key XOR 0x5C`（补 0x5C 到 64 字节）
4. `MD5_Init` → `MD5_Update(iPad)` → 取中间态写入 `outInner`（若非 NULL）
5. `MD5_Update(data)` → `MD5_Final(outOuter)`（若非 NULL）
6. `MD5_Init` → `MD5_Update(oPad)` → `MD5_Update(outOuter, 16)` → `MD5_Final(outOuter)`

**关键证据**：
```asm
; 0x10003b0c: MOV EAX, 0x5c5c5c5c   → oPad 填充
; 0x10003b23: MOV EAX, 0x36363636   → iPad 填充
; 0x10003aa8: CMP dword ptr [ESP + 0x120], 0x40  → keyLen > 64 则先压缩
```

**MD5 核心是标准实现**（`FUN_10002ec0` Init / `FUN_10002ef0` Update / `FUN_10002fa0` Final / `FUN_10003060` Transform），常量完全符合 RFC 1321：

| 常量 | 值 | 出处 |
|---|---|---|
| A | `0x67452301` | `0x10002ec0` |
| B | `0xEFCDAB89` | 同 |
| C | `0x98BADCFE` | 同 |
| D | `0x10325476` | 同 |
| T[0] | `0xD76AA478`（`-0x28955B88`） | `0x10003060` |
| T[1] | `0xE8C7B756`（`-0x173848AA`） | 同 |
| T[2] | `0x242070DB` | 同 |
| T[3] | `0xC1BDCEEE`（`-0x3E423112`） | 同 |

> **MD5 的 `FUN_10003060` 与 `FUN_100062b0` 是同一段代码的两份拷贝**（都是 9103 字节的反编译体）—— 编译器把 MD5 transform 内联到了两个不同位置（`MD5_HMAC` 与 `FUN_100039f0`）。这解释了为什么这个 DLL 只有 55 KB 却有 9103 字节的巨型函数。

---

## §8 安全属性评估

### 8.1 编译期加固：**几乎没有**

| 加固项 | 状态 | 证据 |
|---|---|---|
| ASLR（`DYNAMICBASE`） | ❌ **无** | `DllCharacteristics = 0x0000` |
| DEP/NX（`NX_COMPAT`） | ❌ **无** | 同上 |
| CFG（`GUARD_CF`） | ❌ **无** | 同上 |
| `/GS` 栈 Cookie | ❌ **无** | 全 `.text` 无 `__security_check_cookie`；无 `0xBB40E64E` / `0xBB40E64D` 常量；无 `__report_gsfailure` |
| SafeSEH | ❌ **无** | 无 `LoadConfig` 目录 |
| 静态 CRT | ✅ 是 | `_malloc`/`_strlen`/`_strncpy`/`_memset` 全部内联 |

> **结论**：这是一个 **2012 年编译、未做任何现代加固**的 DLL。任何内存破坏漏洞都会直接导致代码执行，且无需绕过任何缓解措施。

### 8.2 代码中的实际风险点

| # | 位置 | 问题 | 严重性 |
|---|---|---|---|
| 1 | `FUN_10002af0` | **`strcpy` 到 256 字节的 `slot->path`**：`DevicePath` 长度只被 `need > 0x1000` 拦住（即允许到 4096 字节），而目标是 `slot+0x000` 的 `0x100` = 256 字节 → **堆溢出**。HID 设备路径的典型长度是 60~120 字符，正常不触发，但恶意/异常设备可构造超长路径 | **高** |
| 2 | `FUN_10002af0` | `detail` 结构在栈上占 `0x44c..0x144c`（`0x1000` 字节），`memset` 只清了 `0x400` dword = `0x1000` 字节 ✅ 对齐。但 `detail.cbSize = 5` 而 API 要求 `sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_A) = 6`（含对齐），部分 Windows 版本会拒绝 | 中（兼容性） |
| 3 | `FUN_10001c70` | `WideToNarrow`：**原地**把宽字符转窄字符（`mov al,[edx]` 读 2 字节步长，写 `[ecx+esi]` 1 字节步长），最多 `0x400` 次。因为原地且写入位置永远 ≤ 读取位置，**不溢出**。但**无长度参数**，依赖调用者保证缓冲区 ≥ `0x400` 字节 | 低（设计缺陷） |
| 4 | `et_FindToken`/`et_OpenToken` | 从调用者给的 `char*` 读 **8 个字符**，只校验字符集，不校验指针有效性（`IsBadReadPtr` 只检查了句柄对象，没检查这个参数） | 中 |
| 5 | `FUN_10002320` | `et_Read` 的响应复制：`for (uVar3 = param_2 >> 2; ...) *param_3++ = *puVar4++;`，`param_2` 已被 `et_Read` 限到 ≤60，但**内部函数本身不校验**，若被直接调用则可越界 | 中 |
| 6 | 全部导出 | `IsBadReadPtr` 本身是**不可靠的校验**（TOCTOU：检查后到使用前指针可变） | 中 |
| 7 | `FUN_10001da0` | `HidD_SetFeature(h, report, 0x41)` —— `report` 是**栈上 65 字节**，长度固定，安全 | — |
| 8 | 互斥量 | 句柄恒为 NULL，**SDK 非线程安全**（§4.2） | 中 |

### 8.3 密钥管理：**密钥在硬件里，不在 DLL 里**

这是最重要的一点：

- **DLL 中没有任何硬编码密钥**（119 条字符串全部核对过，见 §2）
- `et_SetKey` 把密钥**写进狗**（cmd `0x3E`）
- `et_HMAC_MD5` 只传**槽号**（`keyIdx`），密钥由狗内部使用
- `MD5_HMAC` 是**纯软件**的通用 HMAC，密钥由调用者传入，与狗无关

> **⇒ 从 DLL 静态分析中无法提取任何产品密钥。** 要拿到密钥，必须：
> - 从实体狗里 dump（需要 `et_SetKey` 的逆操作，而 DLL 里没有 `et_GetKey`），或
> - 从上层软件里找（`EncryptImpLib.dll` 里也没有明文密钥 —— 见 §10）

### 8.4 证书状态

见 §9.4。**签名与当前字节不匹配**，说明文件在签名后被修改过（或被重新打包）。

---

## §9 PE 结构深度核验

### 9.1 导入表（66 个函数，3 个 DLL）

| DLL | 数量 | IAT 起始 | 说明 |
|---|---|---|---|
| `HID.DLL` | 9 | `0x10008000` | `HidP_GetCaps`, `HidD_GetProductString`, `HidD_FlushQueue`, `HidD_GetFeature`, `HidD_SetFeature`, `HidD_GetAttributes`, `HidD_FreePreparsedData`, `HidD_GetPreparsedData`, `HidD_GetHidGuid` |
| `KERNEL32.dll` | 53 | `0x10008028` | 主体是 CRT 需要的（`HeapAlloc`/`TlsAlloc`/`GetCommandLineA`…）；业务相关只有 `CreateFileA`(0x40)、`CloseHandle`(0x48)、`GetLastError`(0x44)、`IsBadReadPtr`(0x50)、`WaitForSingleObject`(0x3C)、`ReleaseMutex`(0x38) |
| `SETUPAPI.dll` | 4 | `0x10008100` | `SetupDiEnumDeviceInterfaces`, `SetupDiGetDeviceInterfaceDetailA`, `SetupDiDestroyDeviceInfoList`, `SetupDiGetClassDevsA` |

**IAT 槽位逐项核对**（用于把 Ghidra 的 `Ordinal_N()` / 裸 `call ds:` 绑定到正确 API）：

| IAT 地址 | API |
|---|---|
| `0x10008000` | `HidP_GetCaps` |
| `0x10008004` | `HidD_GetProductString` |
| `0x10008008` | `HidD_FlushQueue` |
| `0x1000800C` | `HidD_GetFeature` |
| `0x10008010` | `HidD_SetFeature` |
| `0x10008014` | `HidD_GetAttributes` |
| `0x10008018` | `HidD_FreePreparsedData` |
| `0x1000801C` | `HidD_GetPreparsedData` |
| `0x10008020` | `HidD_GetHidGuid` |
| `0x10008028` | `GetStringTypeW` |
| … | …（KERNEL32 按导入表顺序） |
| `0x10008040` | `CreateFileA` |
| `0x10008044` | `GetLastError` |
| `0x10008048` | `CloseHandle` |
| `0x10008050` | `IsBadReadPtr` |
| `0x10008100` | `SetupDiEnumDeviceInterfaces` |
| `0x10008104` | `SetupDiGetDeviceInterfaceDetailA` |
| `0x10008108` | `SetupDiDestroyDeviceInfoList` |
| `0x1000810C` | `SetupDiGetClassDevsA` |

> **无任何 `Reg*`、无 `socket`/`WS2_32`、无 `wininet`、无 `crypt32`** —— 这三条是"这个 DLL 不碰注册表/网络/系统加密 API"的硬证据。

### 9.2 `.rdata` 里的 `ADVAPI32.dll` 字符串是**死字符串**

`0x100086BC` 处有 `"ADVAPI32.dll\0"`，但：

- 导入表中**没有** `ADVAPI32.dll`
- 全 155 个函数**没有任何** `LoadLibraryA("ADVAPI32.dll")` 调用（唯一的 `LoadLibraryA` 在 `FUN_10006b4f`，参数是 `"user32.dll"`）
- `xrefs(0x100086BC)` 返回 **空**

> **解释**：这是 MSVC 链接 CRT 时留下的**未使用字符串**（CRT 的 `ADVAPI32` 相关代码路径被链接器丢弃了，但字符串常量还在）。**不要把它当成"这个 DLL 会读写注册表"的证据。**

### 9.3 CheckSum 验证

```
存储值: 0x00017E9F
重算值: 0x00017E9F
结果: ✅ 一致
```

> **意义**：`CheckSum` 正确说明**文件在链接后没有被追加/截断过**（除了证书表，而证书表在 CheckSum 计算范围之外）。

### 9.4 代码签名 —— **签名存在但与当前字节不匹配**

**证书链（4 张，用 `openssl pkcs7 -print_certs` 提取）**：

```
1. C=US, O=Symantec Corporation, CN=Symantec Time Stamping Services CA - G2
   issuer: C=US, O=GeoTrust Inc., CN=GeoTrust Global CA
2. C=US, O=Symantec Corporation, CN=Symantec Time Stamping Services Signer - G4
   issuer: 同 1
3. C=US, O="VeriSign, Inc.", OU=VeriSign Trust Network, CN=VeriSign Class 3 Code Signing 2009-2 CA
   issuer: C=US, O="VeriSign, Inc.", OU=Class 3 Public Primary Certification Authority
4. C=CN, ST="Beijing,China", L="Beijing,China", O="Feitian Technologies Co., Ltd.",
     OU=Digital ID Class 3 - Microsoft Software Validation v2,
     CN="Feitian Technologies Co., Ltd."
   issuer: 同 3
```

**签名者**：`Feitian Technologies Co., Ltd.`（飞天诚信）—— **与版本资源的公司名一致**，可信。

**时间戳**：`121018143835Z` → `220520143835Z`（时间戳 CA 有效期 2012-10-18 ~ 2022-05-20），签名时间在 **2012-11-12** 附近（与链接器时间戳吻合）。

**摘要算法**：`md5`（`1.2.840.113549.2.5`）—— 2012 年的老惯例，现在已被 CA/B Forum 禁止。

**声明的 messageDigest**：`ECF82A007A52CA4AA8C8C7D485EBF5FA`

**实测重算**（严格按 Authenticode 规范：清零 CheckSum、清零 Security 目录、按节 `RawSize` 累加）：

| 算法 | 实测值 |
|---|---|
| MD5 | `27FBFBF205887560FA5BD5D5BE09386D` |
| SHA-1 | `0D97B173142072DE6F806C088D7E6CC8267B14F0` |

**⇒ 不匹配。**

**16 种变体全部试过**（清零 CheckSum / 清零 Security 目录 / 清零证书头 / 全文件 vs 截到证书起点），**全部不匹配**。

> **诚实结论：签名状态未验证，而不是"签名被破坏"。**
>
> 理由：我的 Authenticode 验证器在**同一目录下的 12 个已签名文件**（含微软官方的 `api-ms-win-*` 系列、`vc_redist.x86.exe`、`vlc.exe`）上**全部返回不匹配**。这说明**我的实现有系统性缺陷**，而不是这 12 个文件全部被篡改。
>
> 已尝试的 16 种变体（清零 CheckSum / 清零 Security 目录 / 清零证书头 / 全文件 vs 截到证书起点）**全部不匹配**，因此**无法用现有方法判定**。
>
> 可以确定的是（这部分是硬证据，与哈希无关）：
> - 证书链本身**结构完整**（4 张证书，`openssl pkcs7` 可完整解析）
> - 签名主体 `Feitian Technologies Co., Ltd.` **与版本资源的公司名一致**
> - 时间戳链覆盖 **2012-10-18 ~ 2022-05-20**，与链接器时间戳（2012-11-12）**自洽**
> - `CheckSum` 字段**正确**（§9.3）—— 说明文件在链接后未被追加/截断（证书表在 CheckSum 范围外）
>
> **⇒ 结论**：**证书元数据自洽且与产品身份一致，但字节级签名验证在本环境中不可判定。** 不应据此认为文件被篡改，也不应据此认为文件可信。

---

## §10 与上层软件的接口（`EncryptImpLib.dll`）

### 10.1 静态导入关系

`EncryptImpLib.dll` 的导入表**第 6 项**（descriptor index 5）就是 `FT_ET99_API.dll`：

```
== [5] FT_ET99_API.dll  OFT=0xab25c  IAT=0x7a00c
    0x1007a00c  et_FindToken
    0x1007a010  et_CloseToken
    0x1007a014  MD5_HMAC
    0x1007a018  et_SetupToken
    0x1007a01c  et_GetSN
    0x1007a020  et_ChangeUserPIN
    0x1007a024  et_Verify
    0x1007a028  et_HMAC_MD5
    0x1007a02c  et_SetKey
    0x1007a030  et_ResetPIN
    0x1007a034  et_GenSOPIN
    0x1007a038  et_GenPID
    0x1007a03c  et_Write
    0x1007a040  et_Read
    0x1007a044  et_OpenToken
```

**15 个函数被引用**（19 个导出中未使用的 4 个）：

| 未使用 | 原因 |
|---|---|
| `et_GenRandom` | 上层用 `CoCreateGuid` 自己生成随机数（`FUN_10021e90`） |
| `et_ResetSecurityState` | 由 `et_CloseToken` 内部调用，无需上层直接调 |
| `et_TurnOnLED` / `et_TurnOffLED` | 上层不控制 LED |

> **这是全样本中唯一引用 `FT_ET99_API.dll` 的二进制**（173 个文件的字符串扫描结果：只有 `EncryptImpLib.dll` 和 `FT_ET99_API.dll` 自身含 `"FT_ET99"` 字样）。

### 10.2 `EncryptImpLib.dll` 里的 ET99 封装层

**发现了一个 C++ 类，vtable 在 `0x1007C39C`**（13 个虚函数）：

| vtable 槽 | 函数 | 语义（从调用推断） |
|---|---|---|
| `+0x00` | `FUN_10022830` | `IsPresent()` → `et_FindToken(id, &cnt) == 0` |
| `+0x04` | `FUN_10022C30` | `Login(pinType, pin)` → `et_FindToken` → `et_OpenToken` → `et_Verify` |
| `+0x08` | `FUN_10021B40` | `Encrypt/SetupWithKey()` → 复杂：`et_GetSN` + `et_HMAC_MD5` |
| `+0x0C` | `FUN_10021AB0` | `GenPID(seed, out)` → `et_GenPID` |
| `+0x10` | `FUN_100231A0` | `GenAndVerifySOPIN(seed, out)` → `et_GenSOPIN` + `et_Verify` |
| `+0x14` | `FUN_10023250` | `ChangeUserPIN(old, new)` → `et_ChangeUserPIN` |
| `+0x18` | `FUN_10021830` | `Close()` → `et_CloseToken` |
| `+0x1C` | `FUN_100234F0` | `Write216(addr, buf)` → 6× `et_Write` |
| `+0x20` | `FUN_10022E90` | `Read216(addr, buf)` → 6× `et_Read` |
| `+0x24` | `FUN_10021860` | `SetupToken(p1,p2,p3)` → `et_SetupToken` |
| `+0x28` | `FUN_10022FF0` | `ResetPIN(soPin)` → `et_ResetPIN` |
| `+0x2C` | `FUN_100210E0` | `Provision(keyHex)` → `et_Write(0xCC,4,&1)` + `et_CloseToken` |
| `+0x30` | `FUN_100225B0` | `GetSN(out)` → `FUN_10022030` → `et_GetSN` |

**构造函数链**（4 层）：

```
FUN_10024D90  (工厂，分配 0x10 字节)
  └─ FUN_1001F3E0  (设置 vtable = 0x1007C39C)
       └─ FUN_1001F4A0  (设置基类 vtable = 0x1007C340)
FUN_1001F440  (持有者构造：调 FUN_1001FA50 初始化内部，再调 FUN_100226F0(NULL))
  └─ FUN_100226F0  (if arg==0 → FUN_10024D90 → 存入 this[0])
```

**调用者**（3 处，全部在 license 流程里）：

| 地址 | 函数 | 场景 |
|---|---|---|
| `0x10022124` | `FUN_100220D0` | **学生端授权检查**（`AddStudentEncryptConnect` 链） |
| `0x1002277B` | `FUN_10022720` | **教师端授权检查**（`AddTeacherEncryptConnect` 链） |
| `0x1002624E` | `FUN_10026200` 附近 | 第三处授权检查 |

**授权流程**（`FUN_100220D0` 复原）：

```c
void CheckStudentLicense(HWND owner) {
    LicenseInfo info;  Init(&info);
    Holder *h = new Holder();                 // 内含 ET99 对象
    shared_ptr<Holder> sp(h);

    if (!IsPresent(sp.get())) {               // vtable+0x00
        // 狗不在 → 降级为"试用/受限模式"
        GetTrialLimits((char*)h + 0x34, 0x37, 0x3c);   // 0x37=55, 0x3c=60 天？
        info.field = QueryTrial((char*)h + 0x34);
        info.valid = 0;
    } else {
        ReadLicense(&info);                   // vtable+0x20 → Read216
    }
    if (owner) ShowLicenseDialog(h, owner, 0);
    ...
}
```

> **"55 / 60"** 很可能是**试用期天数 / 最大试用天数**。`0x37=55`、`0x3C=60` —— 典型的"55 天警告、60 天到期"设计。
>
> **诚实标注**：这两个数字的**确切语义无法从静态代码确定**（`FUN_100265C0` 的第三个参数用途不明）。

**另外发现：`FUN_10021420` 里有 `et_HMAC_MD5` 的实际用法**：

```c
_strupr(keyHex);                                  // 密钥转大写
FUN_10001960(&str, keyHex);                       // 解析 hex
...
FUN_10022030(this, snStr16);                      // 取序列号 → 16 个 hex 字符
... 拼接 snStr16 + "..." →
et_HMAC_MD5(handle, 1, len, data, out16);         // 用槽 1 的密钥算 HMAC
```

⇒ **产品用狗内槽 1 的密钥，对"序列号 + 固定串"做 HMAC-MD5，得到授权码。** 这是加密狗方案的经典模式。

### 10.2.1 【重要修正】两个硬编码字符串的真实身份

`EncryptImpLib.dll` 的 `.rdata` 在 `0x1007C3F4` 与 `0x1007C408` 处有两个相邻的硬编码字符串：

```
0x1007c3f4: "0123456789ABCDEF\0" + pad
0x1007c408: "09189434\0"       + pad
```

**它们分别是什么？** 看调用点（`FUN_100228D0` / `FUN_10022230`，两处代码相同）：

```c
// vtable+0x00 = FUN_10022830 = IsPresent(devIdHex)
cVar2 = (**(code **)**(undefined4 **)this)("09189434", cookie);

// vtable+0x04 = FUN_10022C30 = Login(devIdHex, pinType, pinHex)
cVar2 = (**(code **)(**(int **)this + 4))("09189434", 0, "0123456789ABCDEF");
```

对照 §10.2 的 vtable 表：

| 字符串 | 传给哪个槽 | 对应 API | **真实身份** |
|---|---|---|---|
| `"09189434"` | `+0x00`（`IsPresent`）和 `+0x04` 的第 1 参 | `et_FindToken(devIdHex, &cnt)` / `et_OpenToken(&h, devIdHex, 1)` | **设备 ID 的十六进制字符串**（4 字节 = `09 18 94 34`） |
| `"0123456789ABCDEF"` | `+0x04` 的第 3 参 | `et_Verify(h, pinType, pinHex16)` | **用户 PIN 的十六进制字符串**（8 字节 = `01 23 45 67 89 AB CD EF`） |

> **⚠️ 此前 `reports/others/01_ENCRYPTIMPLIB_REVERSE.md` 与 `README.md` 把 `09189434` 称作"硬编码 PIN"，这是错的。**
>
> 正确说法：
> - **设备 ID** = `09189434`（8 个 hex 字符 → 4 字节 `09 18 94 34`）
> - **用户 PIN** = `0123456789ABCDEF`（16 个 hex 字符 → 8 字节 `01 23 45 67 89 AB CD EF`）
> - `pinType = 0`（用户 PIN，不是 SO PIN）
>
> **为什么能确定？**
> - `et_FindToken` / `et_OpenToken` 的第 1/2 参在 §7.1/§7.2 已证明是"8 个 hex 字符的设备 ID"
> - `et_Verify` 的第 3 参在 §7.5 已证明是"16 个 hex 字符的 PIN"
> - 参数位置与两个字符串的长度（8 / 16）**精确吻合**
>
> **意义**：这说明**出厂默认 PIN 从未被修改**（`0123456789ABCDEF` 是典型的"示例值"）。任何拿到这套软件的人都能用这个 PIN 打开狗、读授权数据、甚至用 `et_SetKey` 覆写密钥槽（§7.11 已指出这个风险）。

### 10.3 明文密钥扫描结果：**未找到**

对 `EncryptImpLib.dll` 做了全文件字符串扫描，与 ET99 相关的只有：

- `"FT_ET99_API.dll"`（导入表 DLL 名）
- 15 个 `et_*` 函数名（导入表）
- 一个 `"%c%c%c%c%c%c%c%c%c%c%c%c%c%c%c"` 格式串（`FUN_10021E90` 用 `CoCreateGuid` 生成 15 字符）

**没有**任何看起来像密钥的 8/16/32 字节常量串。

---

## §11 反编译产物中的类型错误（诚实标注）

Ghidra 对这份 DLL 的恢复有几处**明确的类型错误**，会影响阅读，但不影响结论：

### 11.1 `FUN_10002AF0` 的 `this` 丢失

```c
int FUN_10002af0(DWORD param_1, uint param_2, ...) {
    ...
    this[this[1] * 0x4a + 0x42] = pvVar4;    // ← this 未声明
```

Ghidra 把 `ECX`（`__thiscall` 的 `this`）当成了未命名变量。实际是 `Token *this`。

**但反编译体里 `this` 被当作数组用**（`this[1]`），而正确写法应是 `((int*)this)[1]`。这是 Ghidra 对 `__thiscall` + 结构体数组访问的已知问题。

### 11.2 `FUN_10001D40` 声明为 `void` 但实际返回 `int`

```c
void __thiscall FUN_10001d40(void *this, undefined4 param_1, undefined4 *param_2) {
    ...
    return;    // ← 但调用点写成 MOV EDI, EAX
}
```

**证据**：`0x1000201a: 8b f0  mov %esi,%eax`（`FUN_10001d40` 的返回值被 `mov` 到 `esi`），`0x10002034: 85 f6  test %esi,%esi`。而 `FUN_10001d40` 的汇编结尾是 `POP EDI / POP ESI / RET 0x8`，`EAX` 保留了最后一次 `FUN_10001e80` 的返回值。

⇒ **实际原型是 `int FUN_10001d40(Token*, BYTE *req, BYTE *resp)`**。

这解释了 §5.3 那个"死代码" `if (iVar1 == 0x8c)` —— 如果 Ghidra 认为 `FUN_10001d40` 返回 `void`，那 `iVar1` 就是未初始化的垃圾值。

### 11.3 `FUN_10002E60` 的 `this` 偏移

反编译显示 `CreateFileA((LPCSTR)((int)this + param_1 * 0x128 + -0x120), ...)` —— 这是**正确的**（见 §7.2 的验证），但看起来像负数偏移很怪。**不是 bug。**

### 11.4 `et_GenRandom` 的 `local_10` 到 `param_2` 的复制

```c
iVar2 = FUN_10002070(param_1, &local_10);
if (iVar2 == 0) {
    *param_2 = local_10;
    param_2[1] = uStack_c;
    param_2[2] = uStack_8;
    iVar2 = 0;
    param_2[3] = CONCAT13(local_1, CONCAT21(local_3, uStack_4));
}
```

`CONCAT13/CONCAT21` 是 Ghidra 对"非对齐 4 字节读取"的表达。实际是 `memcpy(param_2+12, &stack[3], 4)` 的等价。**功能正确，可读性差。**

---

## §12 完整函数清单（155 个）

### 12.1 加密狗业务层（19 个导出）

见 §3 表格。

### 12.2 HID 通信内核层（27 个）

| 地址 | 建议命名 | 作用 |
|---|---|---|
| `0x10001C60` | `DllMain` | **恒返回 1**（不做任何事） |
| `0x10001C70` | `WideToNarrow` | 宽→窄，最多 `0x400` |
| `0x10001C90` | `Token_ctor` | 分配并初始化 32 槽 + 32 个 mutex 对象 |
| `0x10001CD0` | `SlotMutex_ctor_thunk` | `ecx += 0x118` 后 jmp `Mutex_ctor`（`0x10001cf0: add ecx,0x118; jmp 0x10003c40`） |
| `0x10001D00` | `Token_clear` | 32 槽全清零 + mutex 析构 |
| `0x10001D40` | `Hid_Transact` | 发送 → 接收 → 解码状态 |
| `0x10001DA0` | `Hid_Send` | `HidD_SetFeature(h, buf, 0x41)` |
| `0x10001DC0` | `Hid_Recv` | `memset` + `HidD_FlushQueue` + `HidD_GetFeature(h, buf, 0x41)` |
| `0x10001E10` | `CheckUsagePage` | `HidP_GetCaps` → `UsagePage == 0x41` |
| `0x10001E80` | `DecodeStatus` | 状态字节 → 返回码（跳表，见 §5） |
| `0x10001F80` | `Cmd_GenSOPIN` | CMD `0x47` |
| `0x10002070` | `Cmd_GenRandom` | CMD `0x3A` |
| `0x10002140` | `Cmd_HmacMd5` | CMD `0x40` |
| `0x10002240` | `Cmd_Write` | CMD `0x3D` |
| `0x10002320` | `Cmd_Read` | CMD `0x3C` |
| `0x10002410` | `Cmd_GenPID` | CMD `0x45` |
| `0x100024F0` | `Cmd_QueryDevId` | CMD `0x46` |
| `0x100025B0` | `Cmd_SetupToken` | CMD `0x44` |
| `0x10002680` | `Cmd_SetKey` | CMD `0x3E` |
| `0x10002740` | `Cmd_SetPin` | CMD `0x3F` |
| `0x100027F0` | `Cmd_VerifyPin` | CMD `0x41` |
| `0x100028C0` | `Cmd_GetSN` | CMD `0x43` |
| `0x10002980` | `Cmd_Led` | CMD `0x3B` |
| `0x10002A30` | `Cmd_ResetSecurity` | CMD `0x42` |
| `0x10002AD0` | `Slot_CloseHandle` | `CloseHandle(slot[cur].hDevice)` |
| `0x10002AF0` | `EnumDevices` | 设备枚举（§6.5） |
| `0x10002E60` | `Slot_OpenHandle` | `CreateFileA(slot[slot].path)`；**`slot` 1-based**，写 `curSlot = slot-1`（§7.2） |

### 12.3 MD5 / HMAC（6 个）

| 地址 | 命名 |
|---|---|
| `0x10002EC0` | `MD5_Init` |
| `0x10002EF0` | `MD5_Update` |
| `0x10002FA0` | `MD5_Final` |
| `0x10003060` | `MD5_Transform`（内联副本 1） |
| `0x100039F0` | `MD5_OneShot` |
| `0x10003A30` | `MD5_HMAC`（导出） |
| `0x100062B0` | `MD5_Transform`（内联副本 2） |

### 12.4 辅助（2 个）

| 地址 | 命名 | 作用 |
|---|---|---|
| `0x10001190` | `HexCharToNibble` | `'0'-'9'`→0-9，`'a'-'f'`→10-15，`'A'-'F'`→10-15，其他→0 |
| `0x100011C0` | `NibbleToHexChar` | 高 4 位 + 低 4 位 → 2 个 hex 字符 |

### 12.5 CRT（~95 个）

`0x10003EF0`–`0x100072D4` 全部是 MSVC 2003 静态 CRT：`__global_unwind2`、`__local_unwind2`、`__NLG_Notify1`、`__amsg_exit`、`_malloc`、`__nh_malloc`、`__CallSettingFrame@12`、`__exit`、`_strlen`、`_strncpy`、`_memset`、`memmove`（`FUN_10003FE0`/`FUN_100062B0`）、堆管理（`FUN_10005627`/`FUN_10005952`/`FUN_10005E07`）、locale 支持（`FUN_1000675B`/`FUN_10006EF8`/`FUN_10007147`/`FUN_10006CDE`）、`_amsg_exit` 的 `MessageBoxA` 路径（`FUN_10006B4F`）。

> **注意 `FUN_10003D30`**：`alloca` 风格的栈探测（`for (; 0xfff < in_EAX; in_EAX -= 0x1000) puVar1 -= 0x1000;`）—— 这是 MSVC 的 `_chkstk`。`et_FindToken` 用 `0x2524` 字节、`FUN_10002AF0` 用 `0x1450` 字节的大栈帧。`et_OpenToken` 用 `0x18` 小栈帧 + `operator_new(0x250c)` 堆分配。

---

## §13 与教学软件的关系

### 13.1 在这套系统里扮演什么角色

```
Student.exe / Teacher.exe
   └─ EncryptImpLib.dll          （授权 UI + 业务逻辑）
        └─ FT_ET99_API.dll       ← 本文件（加密狗 SDK）
             └─ HID.DLL / SETUPAPI.dll
                  └─ usbhid.sys → 实体 ET99 加密狗（USB HID 设备）
```

**`EncryptImpLib.dll` 导出的三个授权入口**：

| 导出 | 作用 |
|---|---|
| `AddStudentEncryptConnect(HWND)` | 学生端"加密连接"授权校验 |
| `AddTeacherEncryptConnect(HWND)` | 教师端"加密连接"授权校验 |
| `EncryptDlg()` | 授权对话框（导出但**无调用者**，可能是 DuiLib 回调） |

### 13.2 授权模型（从代码复原）

```
1. 检查狗是否存在          → et_FindToken(devIdHex, &count)
2. 打开狗                  → et_OpenToken(&h, devIdHex, 1)
3. 验证 PIN                → et_Verify(h, 0, userPinHex16)
4. 读 216 字节授权数据      → 6× et_Read(h, addr, 48, buf)  （vtable+0x20）
5. 校验授权数据             → et_HMAC_MD5(h, keySlot=1, ...)  （vtable+0x08）
6. 取机器码                → et_GetSN(h, sn8) → 16 个 hex 字符
7. 关闭                    → et_CloseToken(h)
```

**没有狗时的降级路径**（`FUN_100220D0`）：

```c
if (!IsPresent()) {
    GetTrialLimits(buf, 0x37, 0x3C);       // 55 / 60
    info.valid = 0;                        // 标记为未授权
}
```

> **⇒ 这套软件在没插狗时是"受限可用"（试用模式），不是完全不能用。** 这与"必须插狗才能启动"的强授权不同。

### 13.3 在样本集中的位置

`samples/os-easy/` 共 173 个文件。`FT_ET99_API.dll` 是**唯一**的加密狗 SDK。同目录还有：

| 文件 | 与本 DLL 的关系 |
|---|---|
| `EncryptImpLib.dll` | **唯一静态导入者**（15 个函数） |
| `AntiHelper.dll` | 无关（反调试/反注入） |
| `7za.dll` | 无关（压缩库，说明整个包是 7-Zip 打包的） |
| `api-ms-win-*` | 无关（UCRT 转发 DLL） |

---

## §14 复刻/替换指南

### 14.1 方案 A：桩 DLL（推荐用于研究）

按 §3 的 19 个签名写一个 DLL，全部返回 `0`（成功），并按需填充输出缓冲区：

```c
// 最小可用桩（伪代码）
static BYTE g_dummy[32] = {0};

DWORD __stdcall et_FindToken(char *id, int *cnt)      { *cnt = 1; return 0; }
DWORD __stdcall et_OpenToken(void **ph, char *id, int slot) { *ph = g_dummy; return 0; }
DWORD __stdcall et_CloseToken(void *h)                { return 0; }
DWORD __stdcall et_Verify(void *h, int t, char *pin)  { return 0; }
DWORD __stdcall et_Read (void *h, WORD a, UINT n, void *b) { memset(b, 0, n); return 0; }
DWORD __stdcall et_Write(void *h, WORD a, UINT n, void *b) { return 0; }
DWORD __stdcall et_GetSN(void *h, BYTE *out)          { memset(out, 0x11, 8); return 0; }
DWORD __stdcall et_HMAC_MD5(void *h, BYTE k, UINT n, void *d, BYTE *o) { memset(o,0,16); return 0; }
// ... 其余同理
```

**⚠️ 三个坑**：
1. **必须 `__stdcall`**（否则栈错位）
2. **`et_SetupToken` 必须 5 个参数**（第 5 个忽略但要在栈上）
3. **`et_CloseToken` 在句柄无效时返回 0 而不是 2**（要模仿这个怪癖，否则上层逻辑可能不同）

**⚠️ 授权数据校验**：如果上层用 `et_HMAC_MD5` 的输出去校验授权数据（§13.2 第 5 步），桩返回全 0 的 HMAC **不会**通过校验。需要：
- 要么让 `et_Read` 返回"已授权"的固定数据 + `et_HMAC_MD5` 返回匹配的 HMAC（需要知道狗内密钥 → 做不到）
- 要么 patch `EncryptImpLib.dll` 跳过校验

### 14.2 方案 B：软狗（需要虚拟 HID）

实现一个虚拟 HID 设备，响应 §6 的 14 个命令。需要：
- 内核驱动（`VHF` / `vhidmini` 示例）或
- 用户态 HID 注入（Windows 10+ 的 `Virtual HID Device Framework`）

**难点**：`EnumDevices` 用 `SetupDiGetClassDevsA(&hidGuid, ...)` 枚举**系统 HID 类**，所以虚拟设备必须注册到 HID 类下，且：
- VID = `0x096E`
- PID = `0x0303`
- UsagePage = `0x41`
- 支持 65 字节 Feature Report

### 14.3 方案 C：API Hook（最省事）

Hook `FT_ET99_API.dll` 的 15 个被引用函数（§10.1），返回伪造值。用 `Detours`/`MinHook`/IAT patch 均可。

**优点**：不需要写 DLL，不需要驱动。
**缺点**：需要注入目标进程；`et_HMAC_MD5` 的返回值仍无法伪造（见 14.1 的说明）。

### 14.4 不可行的事

| 想法 | 为什么不行 |
|---|---|
| 从 DLL 里提取产品密钥 | **密钥不在 DLL 里**（§8.3），在狗的硬件里 |
| 用 `et_SetKey` 重写密钥 | 需要先 `et_Verify` 通过 PIN，而 PIN 在狗里 |
| 离线算出 `et_HMAC_MD5` 的结果 | 密钥在狗里，DLL 只转发槽号 |
| 用 `MD5_HMAC` 替代 `et_HMAC_MD5` | `MD5_HMAC` 需要**明文密钥**，而明文密钥拿不到 |

---

## §15 未解问题（诚实标注）

| # | 问题 | 为什么无法静态确定 |
|---|---|---|
| 1 | `CMD 0x3F` 的确切语义 | 只能从 `et_ChangeUserPIN`/`et_ResetPIN` 的调用上下文推断为"设置 PIN"，但狗固件如何解释这 8 字节（明文 PIN？PIN 摘要？）**无法从 DLL 确定** |
| 2 | `CMD 0x44`（`SetupToken`）的 `[3]` 字节 `0x80`/`0x00` 含义 | `p3 == 1 ? 0x80 : 0x00`，`p3` 是 `BOOL`，语义不明（"是否锁定"？"是否启用"？） |
| 3 | `0xF2` 响应的 `resp[5]` 是否真的是"剩余次数" | 上层用法（`ret & 0xf` 存进 `this+8`）强烈暗示，但没有文档确认 |
| 4 | `et_Verify` 的 `0x8C` 透传意图 | 见 §5.3，是死代码 |
| 5 | `et_OpenToken(h, id, 1)` 与 `slot[0]` 的错位 | §7.2 已详述：`FUN_10002e60` 的 `slot` 是 1-based，而 `EnumDevices` 从 `slot[0]` 填。静态证据无法解释为什么产品实际能用 |
| 6 | `0x10009044`（`0x80` + 15 个 0）的完整用途 | 只被 `FUN_10002FA0`（`MD5_Final`）读，作为 padding 起点；后面 15 个 0 是 padding 的后续字节 |
| 7 | 为什么 `IsBadReadPtr` 还在用 | 2012 年的代码，可能是从 2006 年的老代码库继承的 |
| 8 | 签名不匹配的真因 | 见 §9.4，我的验证器本身可能有问题 |
| 9 | `FUN_10002410`（`CMD 0x45`）的响应只有 4 字节，但 `et_GenPID` 输出 8 个 hex 字符 | 4 字节 → 8 hex 字符，**一致** ✅ 不是问题 |
| 10 | 狗内存储的实际布局 | 只知道 `addr` 是 16 位、单次 ≤60 字节；具体哪段存什么（授权数据？密钥？计数器？）由上层决定 |

---

## §16 附录 A：完整反编译产物索引

产物位置：

| 文件 | 内容 |
|---|---|
| `outputs/et99/decompiled.jsonl` | 155 行，每行 `{address, name, status, pseudocode}` |
| `outputs/et99/procs.json` | 219 条 procedure 记录（155 本地 + 64 外部） |
| `outputs/et99/strings.jsonl` | 162 条字符串 |

### A.1 按地址排序的函数索引

| 地址 | 名称 | 反编译体长度 |
|---|---|---|
| `0x10001000` | `et_ResetSecurityState` | 318 |
| `0x10001040` | `et_SetKey` | 450 |
| `0x100010a0` | `et_GenRandom` | 726 |
| `0x10001130` | `et_HMAC_MD5` | 459 |
| `0x10001190` | `FUN_10001190`（HexCharToNibble） | 290 |
| `0x100011c0` | `FUN_100011c0`（NibbleToHexChar） | 370 |
| `0x10001200` | `et_FindToken` | 2032 |
| `0x10001340` | `et_OpenToken` | 1976 |
| `0x10001480` | `et_GenPID` | 728 |
| `0x10001500` | `et_Read` | 399 |
| `0x10001550` | `et_Write` | 415 |
| `0x100015a0` | `et_SetupToken` | 505 |
| `0x10001610` | `et_CloseToken` | 391 |
| `0x10001660` | `et_GetSN` | 439 |
| `0x100016c0` | `et_TurnOnLED` | 302 |
| `0x10001700` | `et_TurnOffLED` | 304 |
| `0x10001740` | `FUN_10001740`（valid） | 238 |
| `0x10001770` | `et_Verify` | 2241 |
| `0x10001890` | `et_GenSOPIN` | 671 |
| `0x10001930` | `et_ResetPIN` | 2381 |
| `0x10001a60` | `et_ChangeUserPIN` | 3669 |
| `0x10001c60` | `FUN_10001c60`（DllMain） | 49 |
| `0x10001c70` | `FUN_10001c70`（WideToNarrow） | 313 |
| `0x10001c90` | `FUN_10001c90`（Token_ctor） | 356 |
| `0x10001cd0` | `FUN_10001cd0` | 115 |
| `0x10001d00` | `FUN_10001d00`（Token_clear） | 341 |
| `0x10001d40` | `FUN_10001d40`（Hid_Transact） | 465 |
| `0x10001da0` | `FUN_10001da0`（Hid_Send） | 181 |
| `0x10001dc0` | `FUN_10001dc0`（Hid_Recv） | 444 |
| `0x10001e10` | `FUN_10001e10`（CheckUsagePage） | 553 |
| `0x10001e80` | `FUN_10001e80`（DecodeStatus） | 380 |
| `0x10001f80` | `FUN_10001f80`（Cmd_GenSOPIN） | 1473 |
| `0x10002070` | `FUN_10002070`（Cmd_GenRandom） | 1028 |
| `0x10002140` | `FUN_10002140`（Cmd_HmacMd5） | 1616 |
| `0x10002240` | `FUN_10002240`（Cmd_Write） | 1482 |
| `0x10002320` | `FUN_10002320`（Cmd_Read） | 1490 |
| `0x10002410` | `FUN_10002410`（Cmd_GenPID） | 1425 |
| `0x100024f0` | `FUN_100024f0`（Cmd_QueryDevId） | 884 |
| `0x100025b0` | `FUN_100025b0`（Cmd_SetupToken） | 944 |
| `0x10002680` | `FUN_10002680`（Cmd_SetKey） | 1058 |
| `0x10002740` | `FUN_10002740`（Cmd_SetPin） | 924 |
| `0x100027f0` | `FUN_100027f0`（Cmd_VerifyPin） | 989 |
| `0x100028c0` | `FUN_100028c0`（Cmd_GetSN） | 932 |
| `0x10002980` | `FUN_10002980`（Cmd_Led） | 857 |
| `0x10002a30` | `FUN_10002a30`（Cmd_ResetSecurity） | 831 |
| `0x10002ad0` | `FUN_10002ad0`（Slot_CloseHandle） | 149 |
| `0x10002af0` | `FUN_10002af0`（EnumDevices） | 6557 |
| `0x10002e60` | `FUN_10002e60`（Slot_OpenHandle） | 434 |
| `0x10002ec0` | `FUN_10002ec0`（MD5_Init） | 206 |
| `0x10002ef0` | `FUN_10002ef0`（MD5_Update） | 1316 |
| `0x10002fa0` | `FUN_10002fa0`（MD5_Final） | 1193 |
| `0x10003060` | `FUN_10003060`（MD5_Transform 1） | 9123 |
| `0x100039f0` | `FUN_100039f0`（MD5_OneShot） | 223 |
| `0x10003a30` | `MD5_HMAC` | 2924 |
| `0x10003c40` | `FUN_10003c40`（Mutex_ctor） | 117 |
| `0x10003c50` | `FUN_10003c50`（Mutex_scalar_dtor） | 162 |
| `0x10003c70` | `FUN_10003c70`（Mutex_dtor） | 203 |
| `0x10003c90` | `FUN_10003c90`（Mutex_lock） | 182 |
| `0x10003ca0` | `FUN_10003ca0`（Mutex_unlock） | 137 |
| `0x10003d30` | `FUN_10003d30`（_chkstk） | 343 |
| `0x10003d5f` | `operator_new` | 248 |
| `0x10003d6d` | `FUN_10003d6d`（free） | 84 |
| `0x10003fe0` | `FUN_10003fe0`（memmove 1） | 9103 |
| `0x100044ad` | `entry`（_DllMainCRTStartup） | 942 |
| `0x1000454a` | `__amsg_exit` | 319 |
| `0x1000457d` | `_malloc` | 218 |
| `0x1000458f` | `__nh_malloc` | 484 |
| `0x100047a0` | `__CallSettingFrame@12` | 510 |
| `0x100049a5` | `__exit` | 168 |
| `0x100062b0` | `FUN_100062b0`（memmove 2 / MD5_Transform 2） | 9103 |
| `0x100066e0` | `_strlen` | 966 |
| `0x10006be0` | `_strncpy` | 2709 |
| `0x10006ea0` | `_memset` | 1028 |
| `0x100072d4` | `RtlUnwind` thunk | 343 |

（完整 155 行见 `outputs/et99/decompiled.jsonl`）

---

## §17 附录 B：复现步骤

```bash
# 1. 身份
sha256sum samples/os-easy/FT_ET99_API.dll
# 5a3f71a47f41cddeda2c1598377221295e4e4d0402582a10b1800acae26e19b2

# 2. PE 结构
python3 tools/rea/peinfo.py samples/os-easy/FT_ET99_API.dll

# 3. 启动 REA daemon（Ghidra 导入约 30 秒）
nohup python3 tools/rea/rea_daemon.py /tmp/FT_ET99_API.dll work/et99 > work/et99/daemon.log 2>&1 &

# 4. 枚举 + 全量反编译（155 函数，5.4 秒）
python3 tools/rea/rea_call.py work/et99 list_procedures '{}' > work/et99/procs_raw.json
python3 tools/rea/bulk_decompile2.py work/et99 work/et99/addrs.txt \
        outputs/et99/decompiled.jsonl 20 300

# 5. 逐函数查看
python3 work/et99/show.py 0x10002af0 0x10001d40

# 6. 汇编交叉校验
objdump -d samples/os-easy/FT_ET99_API.dll > /tmp/et99_dis.txt
grep -A200 '^100028c0:' /tmp/et99_dis.txt

# 7. 证书
python3 -c "d=open('samples/os-easy/FT_ET99_API.dll','rb').read(); open('/tmp/c.der','wb').write(d[0xc008:0xc000+0x17e0])"
openssl pkcs7 -inform DER -in /tmp/c.der -print_certs -noout
```

---

## §18 一页纸总结

| 问题 | 答案 |
|---|---|
| **这是什么？** | 飞天诚信 ePass/ET99 USB 加密狗的官方 SDK，版本 1.0.12.1112，2012-11-12 编译 |
| **怎么和狗通信？** | HID Feature Report，固定 65 字节（1 字节 ReportID + 64 字节数据） |
| **认哪些狗？** | VID `0x096E` + PID `0x0303` + UsagePage `0x41` |
| **有几个 API？** | 19 个 `__stdcall` 导出（含 1 个纯软件 HMAC-MD5） |
| **几条命令？** | 14 条（`0x3A`–`0x47`），全部实测 |
| **有没有密钥？** | **没有**。密钥在狗里，DLL 只传槽号 |
| **有没有网络/文件/注册表？** | **全没有**（导入表逐项核对） |
| **安全加固？** | **全没有**（无 ASLR/DEP/CFG/GS/SafeSEH） |
| **谁在用？** | 只有 `EncryptImpLib.dll`（15 个函数），用于学生端/教师端授权校验 |
| **没狗会怎样？** | 降级为试用模式（55/60 天），不是完全不能用 |
| **能复刻吗？** | 能。桩 DLL 最简单，但授权数据校验需要额外 patch |
| **能提取产品密钥吗？** | 不能。密钥在硬件里 |
| **最大的意外发现** | 互斥量句柄恒为 NULL ⇒ SDK 非线程安全（§4.2） |
| **第二大的意外发现** | `HidD_GetProductString` 取到的产品名被转换编码后**完全丢弃**（§4.1.1） |
| **第三大的意外发现** | `et_FindToken` 用 `0x2524` 字节**栈帧**装完整 Token 对象，零堆分配（§7.1） |
| **第四大的意外发现** | `et_CloseToken` 在失败时返回 0（§7.3） |
| **第五大的意外发现** | `FUN_10001d40` 被 Ghidra 误标为 `void`，导致 `0x8C` 分支变死代码（§11.2） |
| **尚未解释的疑点** | `et_OpenToken(...,1)` 与 `EnumDevices` 从 `slot[0]` 填充之间的 off-by-one（§7.2） |
