# 狗内授权数据、强制激活判定与「无狗可行性」

> 目标样本：`samples/os-easy/{EncryptImpLib.dll, FT_ET99_API.dll, Teacher.exe, Student.exe, skin/res.config}`
> 方法：复用 `ghidra/reports/others/01_ENCRYPTIMPLIB_REVERSE.md` 与 `04_FT_ET99_API_REVERSE.md` 的结论，
> 本报告只补齐前人未覆盖的部分；所有地址均用**独立 PE 解析**（imagebase + RVA → 文件偏移）与
> `objdump` 复核，不依赖 REA 会话自报的映像身份。
> 标注约定：**[观测]** = 反汇编/字节直接可见；**[推断]** = 由多处观测收敛但未运行验证；**[未验证]** = 明确没做到。

---

## 0. 结论速览

1. **「授权点数」不存在于任何 `et_*` 导出里。** 它是狗内存储 **地址 0x0000 起的 216（0xD8）字节块**中的一个字段，
   由 `EncryptImpLib!FUN_10022e90`（vtable 槽 +0x20）分 6 块读出，**点数在块内 +0xC8**。[观测偏移 / 推断语义]
2. **同一个 216 字节块还承载激活标志（+0xCC）、剩余天数（+0xD0）、上次使用时间戳（+0xD4）**，
   由 `FUN_10022230` 解析成 **status = 1 / 2 / 3 / 4**。[观测]
3. **「狗状态异常 → 强制激活 / 无法登录」的真正杀手是 status=3**：Teacher.exe 会弹
   `加密狗授权无效，程序即将自动关闭!`，然后 **`TerminateProcess(GetCurrentProcess(), 0)` 自我终止**。[观测]
4. **最大的落地陷阱：伪造「狗在、但授权块全 0」正是 status=3** ——
   全 0 块 ⇒ 剩余天数 = 0 ⇒ 直接命中 `status=3` ⇒ 教师端弹窗后自杀。
   这不是"没激活"，是"授权无效"。桩实现必须让 **+0xCC = 非 0（已激活）**，或干脆不产生任何状态。[观测+推断]
5. **无狗最省事的做法不是伪造狗，而是让狗这一层"静默不存在"**：
   桩掉 `EncryptImpLib` 的 4 个导出（`AddTeacherEncryptConnect` 空实现、`AddStudentEncryptConnect` 返回 0），
   教师端既不弹窗也不自杀；随后用已有的 `max_connect` 文件 patch 解除"无狗 5 点"上限。**两颗补丁互不依赖。**
6. 仓库里已有的 `nodog_dialog` 补丁（`Teacher.exe` 锚点 `558bec6aff687f18`）**命中的正是本报告分析的
   `FUN_0055a900`**，锚点在文件中唯一（实测 1 次）。它有效，但会连带跳过 state=2 的状态初始化，见 §6。

---

## 1. 地址与身份复核（独立 PE 解析）

| 文件 | ImageBase | .text VA / RawPtr | 说明 |
|---|---|---|---|
| `EncryptImpLib.dll` | `0x10000000` | `0x1000` / `0x400` | PE32, 752128 B |
| `Teacher.exe` | `0x400000` | `0x1000` / `0x400` | PE32, 3732480 B |

关键地址（本报告新增或纠正的部分）：

| 符号 | VA | RVA | 文件偏移 | 首字节 [观测] |
|---|---|---|---|---|
| `FUN_100228d0` 狗存在 + PIN 校验 | `0x100228d0` | `0x228d0` | `0x21cd0` | `55 8b ec 6a ff 68 a8 6d 07 10` |
| `FUN_10022230` 读授权块 → 状态机 | `0x10022230` | `0x22230` | `0x21630` | `55 8b ec 6a ff 68 1e 6d 07 10` |
| `FUN_10021b40` 挑战/HMAC/授权码 | `0x10021b40` | `0x21b40` | `0x20f40` | `55 8b ec 6a ff 68 7b 6c 07 10` |
| `FUN_100210e0` 写 0xCC 激活标志 | `0x100210e0` | `0x210e0` | `0x204e0` | `55 8b ec 83 ec 0c 89 4d fc 8b` |
| `FUN_100220d0` **教师**端初始化 | `0x100220d0` | `0x220d0` | — | — |
| `FUN_10022720` **学生**端初始化 | `0x10022720` | `0x22720` | — | — |
| `FUN_0055a900` 狗状态 → 弹窗/自杀 | `0x0055a900` | `0x15a900` | `0x159d00` | `55 8b ec 6a ff 68 7f 18 66 00` |
| `0x55ab4c` 调 `TerminateProcess` | `0x0055ab4c` | `0x15ab4c` | `0x159f4c` | `e8 5f 8c 00 00` |

> **勘误（对 01_ENCRYPTIMPLIB_REVERSE.md §7.4 / §10.2 的冲突）**：该报告 §7.4 把 `0x100220d0` 记为教师端、
> §10.2 表却把 `0x10022124`（在 `0x100220d0` 内）记为"学生端授权检查"。本节据函数体确认
> **`0x100220d0` = 教师端**（内含 55/60 试用回退 + 发信号），**`0x10022720` = 学生端**（只置 `this+0x59=0` 并建监控窗口）。[观测]

---

## 2. 授权校验全流程（问题 1）

### 2.1 对象与两个前置状态位 [观测]

`CET99Operation`（vtable `0x1007c39c`）对象内：

| 偏移 | 含义 | 谁维护 |
|---|---|---|
| `+0x04` | ET99 句柄 | `et_OpenToken` |
| `+0x0C` | 狗已打开标志 | `FUN_10022c30`（Login）成功后置 1 |
| `+0x0E` | PIN 已校验标志（ushort） | `et_Verify` 成功后置位 |

**所有核心方法的第一句都是** `if (!opened || !verified) return;` —— 这是"静默失败"的第一层：
不抛错、不写输出参数，调用方的缓冲区保持全 0。

### 2.2 `FUN_10021b40`（vtable +0x08）：生成会话密钥 + 生成授权码 [观测]

```c
void __thiscall FUN_10021b40(void *this, char *out_code)
{
    if (this->opened == 0 || this->verified == 0) return;      // ← 失败分支①：静默返回，out_code 不写
    FUN_10021e90(challenge);            // 15 字符挑战：CoCreateGuid + "%c"×15
    FUN_10022030(this, sn16);           // et_GetSN → 8 字节 → 16 字符大写 hex
    strcat(challenge, sn16);            // 实际拼成 "挑战15 + SN16" = 31 字节
    MD5_HMAC(challenge/*key,31*/, ..., digest16);   // 软件侧 HMAC-MD5
    ret = et_SetKey(this->token, /*slot*/1, digest16);   // 把本次会话密钥写进狗内槽 1
    if (ret != 3 && ret != 6) {         // ← 失败分支②：3/6 时不输出授权码
        FUN_10024f00(Base32_Encode, challenge);   // 自定义字母表 Base32，'-' 分隔
        strcpy(out_code, encoded);
    }
}
```

> **纠正既有报告的一个说法**：`01_ENCRYPTIMPLIB_REVERSE.md` §5.4 写"`et_SetKey` 返回 3/6 是成功码"。
> 按 `04_FT_ET99_API_REVERSE.md` §5 的返回码表，`0` 才是成功，`3` = `ERR_INVALID_PARAM`、`6` = 状态字节 `0xF5` 映射。
> 因此这段代码的真实语义是 **"只要不是明确的参数错/设备错，就输出授权码"**，即 **成功路径（ret=0）会输出**。[观测+推断]
> 该函数**不写授权标志**，它只产出"授权码字符串"和"狗内会话密钥槽 1"。

### 2.3 `FUN_10021420` → `FUN_100210e0`：真正"激活"的写路径 [观测]

```c
// FUN_100210e0 —— vtable +0x2C，激活入口
c = (*(vtable+0x04))(devId, 0, userPin);      // Login：et_FindToken→et_OpenToken→et_Verify
if (c) {
    if (FUN_10021420(this, userCode)) {        // 校验用户输入的授权码
        flag = 1;
        et_Write(this->token, 0x00CC, 4, &flag);   // ★ 狗内 0xCC 写 4 字节 = 1
        et_CloseToken(this->token);
        return 1;
    }
    et_CloseToken(this->token);
}
return 0;
```

`FUN_10021420` 内的交叉校验（与既有报告一致，本次复核到行号级）：
`_strupr(userCode)` → `FUN_100252f0` 自定义 Base32 解码 → `FUN_10022540` 造 16 字节伪随机（`srand(GetTickCount())`）
→ `et_HMAC_MD5(token, slot, …)`（狗内密钥）与 `MD5_HMAC(…)`（软件侧）必须一致 → 一致才继续写。
**因此离线伪造授权码不可行**（狗内密钥不可导出）。

### 2.4 失败分支汇总

| 失败点 | 表现 | 后果 |
|---|---|---|
| `opened`/`verified` = 0 | 所有 vtable 方法**静默 return**，输出缓冲区保持调用方初始值 | 调用方看到"全 0 数据"，不是错误码 |
| `et_FindToken` 失败（无狗/VID-PID 不符） | `FUN_10022830` 返回 0 | 进入"无狗"分支（status=0） |
| `et_Verify` 失败 | `FUN_10022c30` 返回 0，且 `ret&0xf` 存入 `+0x08` 后**立即关狗** | 进入"无狗"分支 |
| `FUN_10022e90`（Read216）内部 `et_Read` 失败 | **返回值被调用方丢弃** | 缓冲区停留全 0 → **status=3**（见 §4.2） |
| 授权码校验失败 | `FUN_100210e0` 返回 0，不写 0xCC | 保持未激活 |

---

## 3. 授权数据块：狗内 `0x0000` 起 216 字节（问题 2）

### 3.1 读取方式 [观测]

```c
// FUN_10022e90 —— vtable +0x20，Read216
uint FUN_10022e90(void *this, ushort addr, int buf) {
    if (this->opened == 0) return 0;
    for (offset = 0, remain = 0xD8; remain != 0; remain -= chunk) {
        chunk = (remain < 0x31) ? remain : 0x30;         // 48 字节一块
        et_Read(this->token, addr + offset, chunk, buf + offset);
        offset += chunk;                                 // 4×48 + 24 = 216
    }
    return 1;
}
```

调用点（`FUN_10022230` 内）：`(*(vtable+0x20))(0, local_174)` ⇒ **addr = 0x0000**。
写回同理：`(*(vtable+0x1c))(0, local_174)` = `FUN_100234f0` Write216，同样是 addr=0、6 块。

### 3.2 字段表

| 块内偏移 | 大小 | 含义 | 证据等级 |
|---|---|---|---|
| `0x000`–`0xC7` | 200 | 不透明（未见逐字段使用；推测为授权数据的签名/摘要区） | [观测：无任何字段级读取] |
| **`0xC8`** | 4 | **授权点数**（被拷入 `LicenseInfo[1]`） | [观测：偏移与用法] / [推断：语义=点数] |
| **`0xCC`** | 4 | **激活标志**：`0` = 未激活，非 `0` = 已激活（`FUN_100210e0` 写 `1`） | [观测] |
| **`0xD0`** | 4 | **剩余天数**（仅未激活态使用，每天 -1） | [观测] |
| **`0xD4`** | 4 | **上次使用时间戳**（与当前时间比较，用于每天只扣一次） | [观测] |

> 216 字节的栈缓冲区在 Ghidra 框架里被拆成 `local_174[200]` + `local_ac/local_a8/local_a4/local_a0` 四个
> 看似独立的局部量；按 `ebp` 偏移换算（`0xac-0x174 = 0xC8`、`0xa8 → 0xCC`、`0xa4 → 0xD0`、`0xa0 → 0xD4`）
> 可得它们是**同一块缓冲区的尾部字段**。这是本次新增的关键还原。[观测]

### 3.3 上抛结构 `LicenseInfo`（`UsrencryData` 同族）

`FUN_1001f510`（拷贝构造）逐字段确认布局：

```c
int  [0x00] status;      // 0..4
int  [0x04] points;      // ← 来自块 +0xC8
int  [0x08] days;        // ← 块 +0xD0 + 1
???  [0x0C] serial;      // 序列号（16 字符 hex，std::wstring/std::function 形态）
```

教师端在 `FUN_100220d0` 末尾 `FUN_1001f510(temp, &info)` + `FUN_100207e0()` 发信号；
学生端 `FUN_10022720` **不发信号、不读授权块**，只做 `this+0x59 = 0` 并创建 PnP 监控窗口。

---

## 4. 状态机与「强制激活 / 自动关闭」（问题 3）

### 4.1 `FUN_10022230` 的决策逻辑 [观测]

```c
memset(block, 0, 0xD8);                    // 先全 0
if (IsPresent("09189434") && Login("09189434", 0, "0123456789ABCDEF")) {
    (*(vtable+0x30))(sn);                  // GetSN → 16 hex
    serial = MakeString(sn);               // 进 LicenseInfo[3]
    (*(vtable+0x20))(0, block);            // ★ Read216(addr=0) —— 返回值被丢弃
    status = (block[0xCC] == 0) ? 1 : 2;   // 未激活=1，已激活=2
    if (status == 1) {                     // 仅"未激活（试用）"态做时间账
        now = time();
        if (now != block_ts) {
            if (block_days > 0) block_days -= 1;
            block_ts = now;
            (*(vtable+0x1c))(0, block);    // ★ Write216 回写
        }
        if (block_days == 0)        status = 3;   // 到期 / 数据无效
        if (block_days > 14)        status = 4;   // 剩余天数异常（>14）
    }
    info.status = status;
    info.points = block[0xC8];
    info.days   = block_days + 1;
    Close();
}
```

| status | 触发条件 | 语义 |
|---|---|---|
| **1** | 狗在 + PIN 通过 + `block[0xCC] == 0` + 剩余天数 > 0 | 未激活，按天试用 |
| **2** | 狗在 + PIN 通过 + `block[0xCC] != 0` | **已激活（永不过期）** |
| **3** | 未激活且剩余天数 == 0 | **授权无效 / 已到期** |
| **4** | 未激活且剩余天数 > 14 | 授权数据异常（时间回拨/被篡改） |
| **0** | `FUN_100228d0` 返回 0（无狗 或 PIN 失败） | 走教师端的 55/60 试用回退，`info = {0, trialDays, 0, …}` |

### 4.2 ★ 关键陷阱：全 0 授权块 = status 3

`Read216` 的返回值**没有被检查**（`(*(vtable+0x20))(0, block);` 结果直接丢弃）。
因此任何"狗能打开、但读不出数据"的情形——空狗、被擦写的狗、或**读接口桩化后返回全 0 的伪造狗**——
都会得到 `block = 0` ⇒ `block[0xCC]=0` ⇒ status=1 ⇒ `block_days=0` ⇒ **status=3**。[观测+推断]

**这正解释了"狗被错误 patch → 状态异常 → 强制激活/无法登录"**：
不是"未激活"，而是被判定为**授权无效**，直接进入自我终止路径。

### 4.3 教师端反应：`FUN_0055a900` 四分支 [观测]

`FUN_0055a900(param)` 在 `0x584381` 被取地址（注册为委托，Teacher 内部唯一引用点），按 int 分支：

| param | 资源 key（VA） | 显示 | 之后做什么 |
|---|---|---|---|
| **0** | `NotFoundDog` `0x6b8b00` | `未找到加密狗，请与厂家联系!` | `ShowModal` 后继续运行（试用） |
| **1** | `TrialTime` `0x6b8b64` | `教师机试用，还剩%d天过期，过期后仅支持5个学生机链接…` | 继续运行 |
| **2** | （无弹窗） | — | 只调 `FUN_00582700` / `FUN_00582730` 置状态 |
| **3** | `DogInvalid` `0x6b8a5c` | `加密狗授权无效，程序即将自动关闭!` | `FUN_00590800` → **`FUN_005637b0`** |

`FUN_005637b0` 的函数体 [观测]：

```c
bool FUN_005637b0(void) {
    FUN_0054a0c0();
    HANDLE h = GetCurrentProcess();
    return TerminateProcess(h, 0) != 0;      // ← 教师端自杀
}
```

**status → param 映射** 最自然的解释是**直接透传**：0→0(`NotFoundDog`)、1→1(`TrialTime` 天数)、
2→2(无弹窗)、3→3(`DogInvalid`→自杀)。四个 param 与四种语义、四段字符串**一一对应**。
status=4 无对应弹窗（落入 else，仅执行收尾）。[推断：强；未运行验证]

---

## 5. 无狗可行性（问题 4）

### 5.1 三个层次与最小可行集

| 方案 | 需要桩化的东西 | 最小可行集 | 副作用 / 风险 |
|---|---|---|---|
| **A. 桩 `EncryptImpLib.dll`**（推荐） | 4 个业务导出 | `AddTeacherEncryptConnect` 空实现；`AddStudentEncryptConnect` 返回 **0**；`EncryptDlg`、`UnLoadPnpWindow` 空实现 | 教师端**不会**收到任何 status ⇒ 不弹窗、不自杀；学生端 `TeaSide\Flag=0`（等价无狗，最安全） |
| **B. 只桩 `FT_ET99_API.dll`（保留原 `EncryptImpLib`）** | 19 个 `__stdcall` 导出**全部** | 必须同时 patch `FUN_100228d0` 返回 0，否则空块 → status 3 → 自杀 | 工作量大且脆：`et_CloseToken` 失败要返回 0、`et_SetupToken` 要保留 5 参数等怪癖 |
| **C. 纯 patch（不换 DLL）** | 无 | §6 的 P2 / P3 | 最省事，但只能消除症状，点数上限仍受"无狗 5 点"限制 |

### 5.2 必须"看起来合理"的字段

若走"伪造狗"路线（虚拟 HID 或 IAT hook），216 字节块至少要让：

| 字段 | 建议值 | 理由 |
|---|---|---|
| `+0xCC` 激活标志 | **非 0**（如 `1`） | 落 status=2，**跳过全部时间账**，永不过期、不回写 |
| `+0xC8` 点数 | 期望的并发学生数（如 `0x63`） | 上抛为 `LicenseInfo[1]` |
| `+0xD0` 剩余天数 | `0` | status=2 时不读，填 0 最安全 |
| `+0xD4` 时间戳 | `0` | 同上 |

> **反面教材**：只把 `+0xC8` 填成 999 但把 `+0xCC` 留 0 ⇒ status=1 且天数 0 ⇒ **status 归 3 ⇒ 自杀**。
> 只把天数填 999 而 `+0xCC`=0 ⇒ 天数 > 14 ⇒ **status=4**（异常态）。二者都是"看起来合理、实际致命"。

### 5.3 关于 `res.config` 的一处硬发现 [观测]

`skin/res.config`（823 行）里有大量狗相关文案，但**逐字节（ANSI + UTF-16LE 两种编码）全样本扫描**结果为：

| key | 是否存在 | 是否被任何二进制引用 |
|---|---|---|
| `DogInvalid` / `NotFoundDog` / `TrialTime` / `DogFunctions` | 有 | **仅 Teacher.exe 引用** |
| `NodogPrompt`（`未插入加密狗,产品未激活,默认可试用%d点`） | 有 | **无** |
| `DogWithActivationInfo`（`授权使用%d点,授权永久使用`） | 有 | **无** |
| `DogWithoutActivationInfo` / `DogBroken` / `ActivationWithActivation` / `FriendlyNodogaPrompt` / `ConfigDogApp` / `ConfigNoDogApp` | 有 | **无** |

⇒ 本 build **没有"把狗内点数显示出来"的路径**（那批 key 是遗留/给未随包发布的"狗生产工具"用的）。
所以"点数"只能通过 `LicenseInfo[1]` 影响逻辑，不会在 UI 上显示。这直接缩小了 patch 面。

---

## 6. 可落地 patch 建议（问题 5）

> 所有锚点均已在文件中验证**唯一**（实测出现次数 1）。字节均按文件偏移给出。

### P1（已有，复核通过）消除狗状态弹窗 —— `nodog_dialog`

| 项 | 值 |
|---|---|
| 目标 | `Teacher.exe` |
| 函数 | `FUN_0055a900`（狗状态分派器） |
| VA / RVA / 文件偏移 | `0x55a900` / `0x15a900` / `0x159d00` |
| 锚点（唯一） | `55 8b ec 6a ff 68 7f 18 66 00` |
| 原始字节 | `55 8b ec` |
| 新字节 | `31 c0 c3`（`xor eax,eax; ret`） |
| 预期效果 | 四个分支全部短路：不弹"未找到狗/试用
天数/授权无效"，**也不会执行 `TerminateProcess`** |
| 风险 | **会连带跳过 param=2 的 `FUN_00582700`/`FUN_00582730` 状态初始化**，教师端"已授权"UI 状态可能停留在默认值 [推断] |
| 成对修改 | 建议与 `max_connect`（MainLogic.dll）配合；否则只是不弹窗，仍是 5 点 |

### P2（新增，推荐替代 P1 的外科手术式改法）只掐掉自我终止

| 项 | 值 |
|---|---|
| 目标 | `Teacher.exe` |
| 位置 | `0x55ab4c`（param=3 分支内，弹窗之后） |
| VA / RVA / 文件偏移 | `0x0055ab4c` / `0x15ab4c` / `0x159f4c` |
| 原始字节 | `e8 5f 8c 00 00`（`call 0x5637b0` = TerminateProcess） |
| 新字节 | `90 90 90 90 90` |
| 预期效果 | 狗授权无效时仍弹提示，但**程序继续运行**；param=0/1/2 分支完全不受影响（保留 state=2 的初始化） |
| 风险 | 提示框仍会出现；若上层随后仍依赖 status，可能出现"弹了提示但功能异常"的半状态 |
| 成对修改 | 与 P3 二选一即可；两者同时上加更保险 |

### P3（新增）让教师端走"无狗"干净路径 —— 掐 `FUN_100228d0`

| 项 | 值 |
|---|---|
| 目标 | `EncryptImpLib.dll` |
| 函数 | `FUN_100228d0`（狗存在 + PIN 校验，返回 char） |
| VA / RVA / 文件偏移 | `0x100228d0` / `0x228d0` / `0x21cd0` |
| 锚点（唯一） | `55 8b ec 6a ff 68 a8 6d 07 10` |
| 原始字节 | `55 8b ec` |
| 新字节 | `31 c0 c3`（返回 0 = 无狗） |
| 预期效果 | 教师端进入 `FUN_100220d0` 的 else 分支：`FUN_100265c0(this+0x34, 55, 60)` 设试用，随后 `info[0]=0`（status）、`info[1]=FUN_10020e40(...)`（额度）、`info[2]=0`（天数）⇒ **绝不产生 status 3** |
| 风险 | `FUN_100265c0(…,0x37,0x3c)` 的 55/60 语义尚未确定为"天数"（见 §7）；若它的实现依赖狗状态，可能在无狗时算出非预期值 |
| 成对修改 | 与 P1 或 P2 配合：P3 消除 status 3，P1/P2 消除残留弹窗 |

> **注意**：`FUN_100228d0` 在 Ghidra 中被还原为 `void`，但汇编尾部是
> `… call *%eax (vtable+0x18 Close) ; mov -0x81(%ebp),%al ; … ; call __security_check_cookie`，
> 即**明确返回 AL = 狗状态标志**；调用点 `0x1002216e: movzbl %al,%eax ; test ; je` 也证明它是 char 返回。
> 这是 Ghidra 的类型错误，不影响 patch。 [观测]

### P4（推荐最终形态）桩 `EncryptImpLib.dll` —— 无需打字节补丁

```c
// 目标：x86 DLL，导出名必须与样本完全一致（PE32 / __cdecl）
__declspec(dllexport) char __cdecl AddStudentEncryptConnect(HWND h) { return 0; }  // 0 → TeaSide Flag=0
__declspec(dllexport) void __cdecl AddTeacherEncryptConnect(HWND h) { /* 什么都不做 */ }
__declspec(dllexport) void __cdecl EncryptDlg(void) { }
__declspec(dllexport) void __cdecl UnLoadPnpWindow(void) { }
```

| 要点 | 说明 |
|---|---|
| 为什么 `AddStudentEncryptConnect` 返回 0 | 非 0 会让 `Student.exe` 写 `TeaSide\Flag=1`（启用加密连接），需教师端同步支持；返回 0 等价"无狗"，最稳 |
| 是否需要导出 1952 个 `DuiLib::*` | **不需要**：`skin/` 下没有任何 XML 使用 `class="Encrypt"`（已全量 grep，0 命中），`UIDogPnpWindow` 也无 XML，窗口类由代码 `Create` [观测 + 推断] |
| `RegisterType("Encrypt","CHS",obj)` 会不会崩 | 不会立即崩：`Load("EncryptDlg")` 返回的函数指针被当作不透明对象登记，只要没有 XML 实例化它就不会被调用 [推断，未验证] |
| 保守做法 | 若担心上述推断，可**保留原 DLL 的 1980 个导出、只 patch 4 个业务函数体**（在 `0x1001c080` / `0x1001c140` 处写 `31 c0 c3` / `c3`） |

### 推荐组合

1. **只想跑起来、不要 5 点限制**：P4（桩 DLL） + 现有 `max_connect` 文件 patch。
2. **不想替换任何 DLL**：P3 + P2（先让狗层判"无狗"，再掐自杀调用），仍配 `max_connect`。
3. **绝对不要做**：伪造"狗在但授权块全 0"。那会把 status 推成 3，教师端弹窗后 `TerminateProcess`。

---

## 7. 残留未知（请勿当作结论）

| # | 未知 | 影响 | 为什么没解决 |
|---|---|---|---|
| 1 | **status / param 从 EncryptImpLib 回到 Teacher.exe 的确切通道** | 中 | `FUN_100207e0`（发信号）只被教师端路径调用；Teacher 侧在 `0x584381` 把 `FUN_0055a900` 包成委托（`FUN_0053bec0`/`FUN_00532160`），但两 DLL 都只导出 4 个业务函数，无法静态确定委托如何跨模块触发。候选：DuiLib 消息/窗口属性（两边都导入 `SendMessageW`/`PostMessageW`/`SetPropW`）、或 Teacher 自身 WndProc 收到通知后回调 |
| 2 | `FUN_100265c0(this, 0x37, 0x3c)` 的 55/60 到底是什么 | 中 | 其实现经 `FUN_10019cd0(0x37,0x3c)/FUN_10019cd0(10,0xb)` 再 `FUN_100232c0` 变换，是混淆计算；既有报告猜测为"55 天警告 / 60 天到期"，本次未能证实 |
| 3 | `block+0xC8` 一定是"授权点数"吗 | 中 | 只观测到它被拷入 `LicenseInfo[1]`；"点数"语义来自 res.config 文案与 `max_connect` 补丁描述的交叉推断 |
| 4 | `block+0x00..0xC7`（200 字节）用途 | 低 | 未见字段级读取，疑为签名/摘要区；若是，则"伪造狗"还需伪造该区（但当前读路径不校验，见 §4.2） |
| 5 | status=4 在 Teacher 侧的落点 | 低 | 四个 param 已全部对应 0/1/2/3，4 无对位；未运行验证 |
| 6 | `Dogs OutOfData`（`0x6b8a6c`，注意中间有空格）是否被引用 | 低 | 未做立即数扫描 |
| 7 | 无狗时"5 个点"的常量落点 | 中 | 属 task-3 范围（`MainLogic.dll` 连接数判定）；本报告只确认它与狗内 `+0xC8` 是**两条独立来源** |

---

## 8. 复核清单（可逐条复现，无需 Ghidra）

```bash
cd /opt/dockers/ghidra/ghidra

# 1) 锚点唯一性（各应为 1）
python3 - <<'EOF'
t=open('samples/os-easy/Teacher.exe','rb').read()
e=open('samples/os-easy/EncryptImpLib.dll','rb').read()
for name,blob,pat in [
 ('Teacher FUN_0055a900', t, '558bec6aff687f186600'),
 ('Teacher 0x55ab4c call', t, 'e85f8c0000'),
 ('EIL FUN_100228d0',      e, '558bec6aff68a86d0710')]:
    b=bytes.fromhex(pat); n=0; st=0
    while True:
        i=blob.find(b,st)
        if i<0: break
        n+=1; st=i+1
    print(name, 'count=', n)
EOF

# 2) 关键反汇编（VA = imagebase + RVA）
objdump -d --start-address=0x100220d0 --stop-address=0x100221b0 samples/os-easy/EncryptImpLib.dll  # 教师分支 + je trial
objdump -d --start-address=0x10022a20 --stop-address=0x10022a40 samples/os-easy/EncryptImpLib.dll  # 返回 AL 的收尾
objdump -d --start-address=0x55ab40 --stop-address=0x55ab60 samples/os-easy/Teacher.exe            # call TerminateProcess

# 3) res.config 狗文案
grep -n 'Dog\|Trial\|Encrypt' samples/os-easy/skin/res.config | head -20

# 4) 缓存的全量反编译（本次结论的主要来源之一）
python3 - <<'EOF'
import json
for f,addr in [('outputs/encryptimplib/decompiled.jsonl',0x10022230),
               ('outputs/teacher/decompiled.jsonl',0x55a900)]:
    for line in open(f,encoding='utf-8'):
        r=json.loads(line)
        if int(r['address'],16)==addr:
            print('='*20, f, r['name']); print(r['pseudocode'][:1200]); break
EOF
```
