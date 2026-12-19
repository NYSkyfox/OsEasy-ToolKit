# 学生端退出密码链路 —— 完整逆向（REA / Ghidra 12.1.4）

> 目标：`Student.exe`（学生端主程序）托盘菜单「退出」→ 输入密码对话框 → 校验 → 退出 / 弹「密码错误」。
> 方法：全程 **REA MCP（Ghidra provider）**取证，另用同源算法离线复现加解密与 `/MD5/` 重签做闭环验证。
> 结论口径：**观察**（反编译/字节/文件原文）、**推断**（C++/Crypto++ 语义等价）、**未知**（未取证部分）三级标注。
> 日期：2026-11-15

---

## §0 结论速览

| # | 问题 | 结论 | 置信 |
|---|---|---|---|
| 1 | 退出密码存在哪里 | `skin\core.conf` 的 `/Password/`，96 位 hex = 48 字节密文 | 观察 |
| 2 | 用什么算法 | **Crypto++ `DefaultEncryptorWithMAC` 格式**（DES-EDE2-CBC + HMAC-SHA1 + Mash KDF + 8B keycheck），解密器在 `Student.exe!FUN_004d0290` 内构造 | 观察 + 实测 |
| 3 | 密钥是什么 | 硬编码 **825 字符 ASCII 常量**，`.rdata:0x576b48`（指针在 `.data:0x5e9000`），`Student.exe` 与 `MultiMediaConfig.exe`（`0x4a7a10`）内各有一份，内容完全相同 | 观察 |
| 4 | 明文是什么 | 本样本为 **`OSeasy`**（6 字符）；`/DaasShutdownPassword/` 同值 | **实测解密** |
| 5 | 谁在比对 | `FUN_004b5460`（`CSafeQuitDlg` 的“确定”处理器）：读 `groupname` 输入框 → 取配置 `Password` → 解密 → `operator==` → `AL` 返回 1/0 | 观察 |
| 6 | 错密码表现 | `FUN_004b5670` 在 `AL==0` 时新建 `L"Tip"` 窗口，正文取配置键 `WrongPassword`，`ShowModal`，随后清空输入框并重新聚焦 | 观察 |
| 7 | 对密码表现 | `CSafeQuitDlg` 以关闭码 **1** 关闭 → `FUN_0049a0c0` 判断 `ShowModal()==1` → 调 `FUN_00493280` 安全退出 | 观察 |
| 8 | 真正退出动作 | `FUN_00493280`：`KillTimer`、置 `+0x59a=1`（退出中）、清 `+0x599`（对话框标志）、`FUN_004a0160` 内 `GetCurrentProcess()+TerminateProcess(0)` | 观察 |
| 9 | patchtool 的 `0x4b5460` patch 是否正确 | 正确：样本 MD5 与 patch 记录一致；锚点 `558bec6aff681caf5600` 命中该函数序言；调用方把 `AL` 当返回值，`mov eax,1;ret` 等价“恒通过” | 观察 |
| 10 | 修改密码的写入端 | 产品侧**未定位**（`Student.exe`/`MultiMediaConfig.exe` 只见解密器），patchtool 的写入实现与样本格式一致，已用 `/MD5/` 复算 + 加解密往返验证 | 观察 + 未知 |

**一句话链路**

```
托盘菜单 StudentPopuoMenu*.xml [name=quit]
      │ 点击
      ▼
FUN_0049a0c0  (托盘菜单点击分发器；先比 L"quit" @0x49a0fc)
      │  置 this+0x599=1 防重入
      ▼
FUN_004b5390  CSafeQuitDlg 构造 (vftable 0x58e164) + 皮肤 L"StuSafePassWord.xml" @0x586d54
      │  Create(标题=配置 MainWnd.h_SafeExit) → ShowModal()
      ▼
FUN_004a2980 / FUN_004b5670  (对话框消息处理，按控件名分发)
      │  btn_OK("确定") → FUN_004b5460
      ▼
FUN_004b5460  读 groupname → 取配置 Password → Crypto++ 解密 → operator==(0x416b30)
      ├─ AL==0 → 弹 Tip（配置 WrongPassword）→ 留在对话框
      └─ AL!=0 → KillTimer + Close(1)
                     │ ShowModal 返回 1
                     ▼
              FUN_00493280 → 置 0x59a=1 → FUN_004a0160 → TerminateProcess(0)
```

---

## §1 样本与证据基线

| 项 | 值 |
|---|---|
| 目标 | `samples/os-easy/Student.exe` |
| 大小 | 2,161,152 B |
| SHA-256 | `b97a03a047f2020f63c292c871a5b74848630e7bb040f885cbf72df5d3939450` |
| MD5 | `326a77edb4b5d03eaeeb7dafa2d9e08e`（与 `OsEasyPatchTool.py` 的 `stu_exit_pwd.md5` 一致） |
| 格式 / 架构 | PE32 / x86 / ImageBase `0x400000` |
| 对话框皮肤 | `samples/os-easy/skin/StuSafePassWord.xml` |
| 配置 | `samples/os-easy/skin/core.conf` |
| 辅助二进制 | `MultiMediaConfig.exe`（SHA-256 `951596dd78bb5101011ecb3cdfa417fb640c6a0d8a8034c8b9419cd51b5b6f56`） |

> 注意区分：`skin/PassWordTipWnd.xml`（标题「当前密码设置」，显示“学生/服务器当前安全验证码”）**不是**退出密码对话框，属另一套验证码展示窗。

---

## §2 入口：托盘菜单的「退出」

**观察**：`skin/StudentPopuoMenu.xml`（及 `StudentPopuoMenu-GeneralEducation.xml`、`StudentPopuoMenu-HigherEducation.xml`）中：

```xml
<ListContainerElement name="quit" height="28">
    <Label text="退出" mouse="false" textpadding="32,6,0,5" font="0" />
</ListContainerElement>
```

控件名 `quit` 以 UTF-16 出现在 `Student.exe` `.rdata:0x586d48`（紧邻 `StuSafePassWord.xml` 的 `0x586d54`），全文件仅 1 处代码引用：`0x49a0fc`，落在 `FUN_0049a0c0` 内。
（`search_strings "quit"` → addr `0x586d48`；`xrefs 0x586d48` → `0x49a0fc`）

**`FUN_0049a0c0` = 学生端托盘弹出菜单的点击分发器**（545 条指令 / 54 基本块 / 30 个字符串）。退出分支逐条如下（`procedure_assembly`）：

```asm
0x49a0fc  PUSH 0x586d48                 ; L"quit"
0x49a105  CALL 0x00477ed0               ; CDuiString::operator==(控件名, L"quit")
0x49a112  JZ   0x0049a26b               ; 不是 quit → 继续比下一项
0x49a11e  MOVZX EAX,[EDX+0x599]         ; 防重入标志
0x49a127  JZ   0x0049a13d
0x49a129..0x49a138                      ; 已在弹窗 → 直接返回
0x49a13d  MOV BYTE PTR [ECX+0x599],1    ; 置“正在弹密码框”
0x49a14a  PUSH 0x586d54                 ; L"StuSafePassWord.xml"
0x49a155  CALL 0x004b5390               ; ★ CSafeQuitDlg 构造
0x49a176  PUSH 0x96c80000 / 0x100 / 7 ... ; Create 的窗口样式与参数
0x49a186  PUSH 0x586d7c                 ; 配置键 L"MainWnd.h_SafeExit"
0x49a18b  CALL 0x00403dd0               ; 读配置 → 窗口标题
0x49a1cb  CALL [0x005a77a4]             ; CWindowWnd::Create
0x49a1ec  CALL [0x005a77b4]             ; CWindowWnd::ShowModal
0x49a1f2  CMP EAX,1
0x49a1f5  JNZ 0x0049a227                ; !=1（取消）→ 清 0x599，结束
0x49a1fd  CALL 0x00493280               ; ★ 密码正确：安全退出
0x49a227  MOV BYTE PTR [EAX+0x599],0    ; 取消：清标志
```

`0x586d7c` 处字节为 UTF-16 `MainWnd.h_SafeExit`（`read_bytes 0x586d70`），即对话框标题的本地化文案键，而非硬编码中文。

---

## §3 对话框：`CSafeQuitDlg` + `StuSafePassWord.xml`

**`FUN_004b5390` = `CSafeQuitDlg` 构造函数**（23 条指令）：

```c
FUN_004113b0(param_1, 0);            // CWindowWnd 基类，保存皮肤路径
*in_ECX        = CSafeQuitDlg::vftable;  // 0x58e164
in_ECX[4]      = CSafeQuitDlg::vftable;  // 0x58e1f4
in_ECX[8]      = CSafeQuitDlg::vftable;  // 0x58e1fc
in_ECX[9]      = CSafeQuitDlg::vftable;  // 0x58e204
in_ECX[10]     = CSafeQuitDlg::vftable;  // 0x58e20c
```

主 vftable `0x58e164` 指向 `0x4b53e0`（析构/调整）、`0x4b5a60`、`0x4b5a60` … 等方法簇；`0x58e1fc` 槽位含 `0x4b5670`（点击处理），`0x4b5460` 亦在同一方法簇内 —— 即 **校验与消息处理都是 `CSafeQuitDlg` 的成员**。

皮肤文件（`samples/os-easy/skin/StuSafePassWord.xml`）关键控件：

| 控件 | 说明 |
|---|---|
| `Window size=260,145 roundcorner=3,3` | 无边框圆角窗 |
| `Text "安全密码验证"` | 标题栏文案 |
| `Edit name="groupname" password="true"` | **密码输入框**（掩码显示） |
| `Text "输入密码"` | 输入框左侧提示 |
| `Button name="btn_OK" text="确 定"` | 提交 |
| `Button name="btn_close" text="取 消"` | 取消 |

`StuSafePassWord.xml` 共有 2 处代码引用：
- `0x49a14a`（`FUN_0049a0c0` 退出分支，构造对话框时传入）；
- `0x4a2adc`（`FUN_004a2980`，见 §7 复用场景）。

---

## §4 校验：`FUN_004b5460`

`FUN_004b5460` 89 条指令 / 1 个基本块 / 12 个被调函数，**唯一调用者 `FUN_004b5670`**。逐条语义（`procedure_assembly`）：

```asm
0x4b5491  PUSH 0x58dc28                 ; L"groupname"
0x4b549f  CALL [0x005a7700]             ; CPaintManagerUI::FindControl(this+0x2c,...)
0x4b54c0  CALL [EDX+0x38]               ; 取控件文本（CDuiString）
0x4b54e4  CALL [0x005a76ec]             ; CDuiString → wchar_t*
0x4b54ee  CALL 0x004084a0               ; 转 std::wstring（用户输入）
0x4b54ff  CALL 0x0040a850               ; 再转成比较用对象
0x4b553f  PUSH 0x58dc3c                 ; ★ ASCII "Password"
0x4b5544  CALL 0x00403dd0               ; 读配置 Password（返回 std::string）
0x4b5550  CALL 0x00478ae0               ; 配置值 → 预处理（加锁包装，见 §5）
0x4b5562  CALL 0x004992f0               ; Crypto++ 解密 → 明文（密钥=0x5e9000→0x576b48）
0x4b5578  CALL 0x00416b30               ; ★ operator==(输入侧 -0x58, 明文侧 -0x40)
0x4b5580  MOV [EBP-0xdd], AL            ; 保存比较结果
0x4b559d  MOV AL,[EBP-0xdd]             ; ★ 以 AL 返回 → 调用方按“1=正确”
```

### 4.1 两个操作数的来源（关键取证点）

`0x416b30` 的两个实参由汇编直接给出：

```
0x4b5573  PUSH ECX        ; ECX = &[EBP-0x40]   ← 由 0x4b5562 CALL 0x004992f0 产出
0x4b5574  PUSH EDX        ; EDX = &[EBP-0x58]   ← 由 0x4b54fb CALL 0x0040a850 产出
0x4b5578  CALL 0x00416b30 ; operator==(A=[-0x40], B=[-0x58])
```

- `[EBP-0x58]`：由 `0x4084a0`（用户输入 → `std::wstring`）再经 `0x40a850` 得到 → **用户输入侧**；
- `[EBP-0x40]`：由 `0x4992f0` 产出 → **配置 `Password` 解密后的明文侧**。

因此“谁被解密、谁被直接比较”是明确的：**用户输入按原样参与比较，配置值被解密后参与比较**。旧文档（`13_student_exit_password.md`）把 `FUN_00478ae0` 描述为“对用户输入做变换→值A”属于**方向倒置**（它处理的是配置值一侧，输出作为 `0x4992f0` 的上下文）；这不影响其 patch 结论，但影响对链路的理解。

要点：

1. **参数语义**：函数原型被 Ghidra 显示为 `void`，但 `EAX/AL` 实际承载返回值，调用方 `movsx/test` 后分支。这解释了 patchtool 用 `mov eax,1; ret` 在**函数入口**短路为何有效（caller 只看 AL）。
2. **配置键是 ASCII `"Password"`**（`0x58dc3c`），全文件仅此 1 处引用（`0x4b553f`）。
3. **配置读取器 `FUN_00403dd0`**：43 条指令、275 个调用者、841 条入边，属通用 `GetConfigString(key)`；其内部 `FUN_00405d80 → FUN_00404110 → FUN_004046a0` 为配置容器查找，本身**不做解密**。
4. **比较器 `0x416b30`** = `operator==<>` 模板实例（8 条指令、1 个被调函数），即最终比较是**字符串相等**，不是哈希比对。

---

## §5 加解密：Crypto++ `DefaultEncryptorWithMAC`

### 5.1 密钥常量

| 项 | 值 |
|---|---|
| 常量内容 | 825 字符 ASCII hex 串，以 `1e7b44beea882d13` 开头，NUL 结尾 |
| Student.exe 位置 | `.rdata:0x576b48`（文件偏移 `0x175608`），另有 5 处重复副本：`0x5877a0/0x58d8b8/0x58eb78/0x590430/0x594d10` |
| 指针位置 | `.data:0x5e9000`（`PTR_s_1e7b44beea882d13636bc0290083b24a_005e9000`） |
| 直接代码引用 | `0x576b48` 无直接入边（经指针间接引用，故 `xrefs` 为空属正常） |
| 同源副本 | `MultiMediaConfig.exe` `.rdata:0x4a7a10`（指针 `.data:0x4e9000`，代码引用 `0x41861f`） |

> 注意：搜索该常量必须用 **ASCII 字节**（`31 65 37 62 …`），按二进制字节 `1e 7b 44 be …` 搜会 0 命中。

### 5.2 解密器构造 `FUN_004d0290`

```c
void FUN_004d0290(char *passphrase, ...)   // 实参 = .data:0x5e9000 指向的 825 字符常量
{
  FUN_004ce130(0,0,0,param_2);
  *in_ECX      = CryptoPP::DefaultDecryptorWithMAC::vftable;   // ★
  in_ECX[1]    = CryptoPP::DefaultDecryptorWithMAC::vftable;
  ...
  in_ECX[0x12] = Mash(passphrase, len);        // FUN_004d1f80
  in_ECX[0x13] = functor(in_ECX[0x12], 0, 2);  // FUN_004cdff0
  ...
  *puVar4      = CryptoPP::DefaultDecryptor::vftable;          // ★
  ...
}
```

`CryptoPP::DefaultDecryptorWithMAC` / `DefaultDecryptor` 的 vftable 名由 Ghidra 从 RTTI 恢复，属**观察**（非字符串猜测）。其调用链上游：`FUN_004992f0`（SEH 包装）→ `FUN_004d0290`；`FUN_004992f0` 有 4 个调用者：`0x488370`、`0x49b910`、`0x49d230`、`0x4b5460`（即本链路）。

### 5.3 算法规格（与 patchtool 完全一致，已实测）

```
blob   = salt(8) | encKeyCheck(8) | encBody(32)      → 48 字节 → 96 位大写 hex
key||iv= Mash(passphrase || salt, 24, 200)            ; Crypto++ Mash（SHA-1，2字节大端计数器）
mkey   = Mash(passphrase, 16, 1)
keyChk = SHA1(passphrase || salt)[:8]
 cipher = DES-EDE2 / CBC / PKCS#7，**CBC 链跨块延续**（encBody 的前驱是 encKeyCheck，不是 IV）
 完整性 = HMAC-SHA1(mkey, plaintext) 附在明文尾部（20 字节）后整体再加密
```

### 5.4 实测闭环（离线复现）

用上述规格对 `skin/core.conf` 实解：

```text
/PASSWORD/HEX96/                → 明文 b"OSeasy" (len 6)
/DAASSHUTDOWNPASSWORD/HEX96/    → 明文 b"OSeasy" (len 6)   ← 同值
```

并以同一 passphrase 加密再解密往返：

```text
b"OSeasy"                       → A024E691C664FCBED050F7BD… → b"OSeasy"     OK
GBK "密码测试123"                → 6A26543BCA9C76763F3D61AE… → 原字节          OK
```

→ **算法、密钥、密文、明文四者互相印证**，可判定该实现对 Crypto++ `DefaultEncryptorWithMAC` 的转写正确。

---

## §6 结果分支：`FUN_004b5670`（对话框消息处理）

`FUN_004b5670`（235 条指令 / 12 基本块 / 21 个被调），入口先判通知类型 `L"click"`，再 `GetName→FindControl`，按控件名分发；`textchanged` 走另一分支。`btn_OK` 分支（伪代码 + 汇编）：

```c
cVar2 = FUN_004b5460();            // 返回 AL
if (cVar2 == 0) {                  // ── 密码错误
    FUN_004216e0();                                   // 构造提示窗对象
    CWindowWnd::Create(local_6b8, NULL, L"Tip",
                       0x96c80000, 0x88, ...);        // 弹出式提示窗
    FUN_00403dd0("WrongPassword");                    // ★ 提示正文取配置
    ... CDuiString ... 
    FUN_00450770();                                   // 装配文本
    CWindowWnd::ShowModal(local_6b8);                 // 模态显示
    pCVar5 = FindControl(..., L"groupname");
    (**(vtable+0x3c))();                              // 清空输入框
    (**(vtable+0x104))();                             // 重新聚焦
} else {                           // ── 密码正确
    KillTimer(hwnd, *(UINT_PTR*)(this+0x520));
    *(u32*)(this+0x520) = -1;
    CWindowWnd::Close(this-0x20, 1);                  // ★ 关闭码 = 1
}
```

关键字符串（`read_bytes 0x58dc80`）：`L"Tip"`、`L"Student.ico"`、`L"Tips"`、`ASCII "WrongPassword"`、`L"groupname"`、`L"btn_close"`。
`WrongPassword` 仅 1 处代码引用：`0x4b58df`（落在 `FUN_004b5670` 体内）。

「密码错误」对话框的正文并不在 exe 里硬编码，而是**语言配置项 `WrongPassword`**；标题固定 `L"Tip"`。

---

## §7 成功后的退出：`FUN_00493280`

```c
void FUN_00493280(void)                     // this = 主窗口对象
{
  KillTimer(*(HWND*)(this+4), 1);
  FUN_004a3990(0);
  FUN_004a0050();
  *(u8*)(this+0x59a) = 1;                   // “正在退出”标志
  *(u8*)(this+0x599) = 0;                   // 清密码框防重入标志
  FUN_004ac720();
  FUN_004ac710();
  FUN_004a0160();                           // ↓ 真正结束进程
}

bool FUN_004a0160(void)
{
  FUN_00493210();
  return TerminateProcess(GetCurrentProcess(), 0);
}
```

因此“输入正确密码 → 学生端退出”的落地动作是 **`TerminateProcess(GetCurrentProcess(), 0)`**，不是 `PostQuitMessage`（`PostQuitMessage` 只是 exe 里另一处导入字符串，与本链无关）。

---

## §8 存储格式：`skin\core.conf`

样本 `skin/core.conf` 相关行（原文）：

```ini
/DaasShutdownPassword/DA97E410CB7A766DB0189A34EA39CC0DA3B521ED5EFD473581C02866B88E8758043FAE93BA67871F82A1A191198A7755/
/MD5/RPYUVVPT8V99XN6ZQ6ZUWNUPSXVZZR8X/
/Password/DA97E410CB7A766DB0189A34EA39CC0DA3B521ED5EFD473581C02866B88E8758043FAE93BA67871F82A1A191198A7755/
```

| 项 | 结论 |
|---|---|
| 行格式 | `/键/值/`，GBK 文本 |
| `/Password/` | 96 位 hex（48 字节 Crypto++ 密文），本样本明文 `OSeasy` |
| `/DaasShutdownPassword/` | 与本样本 `/Password/` **完全相同**（同一密文，复用于“关机/卸载”类口令） |
| `/MD5/` | 整文件签名，字母表 `NPQR6STU7VWX8YZ9`（16 个 nibble 映射字符） |
| 签名算法 | 去掉 `/MD5/` 行后，按行取 `/k/v/` 的 `k+v` 顺序拼接 → `MD5` → 每个 hex nibble 映射到字母表 |

**实测**：对样本 `core.conf` 复算签名

```text
文件内 /MD5/ = RPYUVVPT8V99XN6ZQ6ZUWNUPSXVZZR8X
复算结果     = RPYUVVPT8V99XN6ZQ6ZUWNUPSXVZZR8X   → MATCH
```

→ 写入 `/Password/` 后必须同步重算 `/MD5/`，否则配置整体校验会失败（patchtool 的 `.bak` 备份 + 重签流程即为此设计）。

---

## §9 「读取 / 修改密码」的旁路与复用

1. **对话框复用**：`FUN_004a2980`（另一窗口的点击处理器，引用 `StuSafePassWord.xml` 于 `0x4a2adc`）也会 **new 一个 `CSafeQuitDlg`** 弹出同样的“安全密码验证”，成功后按配置在 `MultiMediaConfigForTradation.exe` / `MultiMediaConfig.exe` 之间二选一启动外部配置工具（`0x58c9f8/0x58ca3c/0x58ca68` 一组字符串，`FUN_004a3b00` 负责拉起）。即：**同一密码校验被“设置/配置”入口复用**。
2. **`MultiMediaConfig.exe` 侧**：含同一条 825 字符密钥（`0x4a7a10`）、同构的 `CryptoPP::DefaultDecryptorWithMAC` 构造器 `FUN_004473a0`、解密包装 `FUN_00418550`（调用者 `FUN_0041ad30` 引用 `skin\core.conf`）——**只做读取/解密展示**。
3. **写入端未知**：`Student.exe` 与 `MultiMediaConfig.exe` 的 RTTI 中均**未出现** `DefaultEncryptor*`（`search_strings "DefaultEncryptor"` 0 命中），`MultiMediaConfig.exe` 里的 CryptoPP `MD5` RTTI 用于 `/MD5/` 签名而非口令加密。→ 生成 `/Password/` 密文的组件**尚未定位**（可能在 `Teacher.exe` / `MMPC` / 安装器侧）。这是本报告唯一的实质性未知。

> patchtool 的“修改密码”直接改写 `core.conf` 并重签，绕过了产品写入端；其正确性已由 §5.4/§8 的实测闭环独立证明，不依赖该未知项。

---

## §10 与 `OsEasyPatchTool.py` 的对应关系（勘误确认）

| patchtool 记载 | 本次 REA 核对 | 结论 |
|---|---|---|
| 目标 `Student.exe` MD5 `326a77edb4b5d03eaeeb7dafa2d9e08e` | 样本 MD5 相同 | ✅ 同一构建 |
| 「总校验函数 `FUN_004b5460`」 | 确为“确定”处理器 + 最终比较实现体 | ✅ 表述可用（严格说它是 `CSafeQuitDlg` 的按钮处理器） |
| 锚点 `558bec6aff681caf5600`（含 SEH `0x56af1c`） | `0x4b5460` 序言即 `push ebp; mov ebp,esp; push -1; push 0x56af1c` | ✅ 唯一命中 |
| 改为 `mov eax,1; ret` → 恒通过 | 调用方 `cVar2 = FUN_004b5460(); if(cVar2==0) 弹错误` | ✅ 返回 1 即跳过错误框 |
| 「与 core.conf 里 Crypto++ 加密的密文比对」 | 配置 `Password` 经 Crypto++ 解密后与输入做 `operator==` | ✅ 方向正确（比对的是**解密后的明文**，不是密文） |

补充可选项（未改代码，仅记录）：若不 patch 校验函数，也可只改写 `core.conf` 的 `/Password/` 为已知明文（如 `OSeasy`）的新密文并重签；两种方式效果等价。

### 10.1 patch 点位字节级核对（与旧文档 `13_student_exit_password.md` 互验）

旧文档给出的定位数据，本次在样本上逐项本地复算，**全部成立**：

| 项 | 旧文档 | 本次实测 | 结论 |
|---|---|---|---|
| 函数 VA | `0x004b5460` | 同 | ✅ |
| 文件偏移 | `0xB4860` | `find(anchor)` = `0xB4860`；PE 节表独立换算亦为 `0xB4860` | ✅ |
| 锚点（10B） | `55 8b ec 6a ff 68 1c af 56 00` | 全文件 count = **1** | ✅ 唯一 |
| 裸序言 `558bec6aff68` | 全文件 1509 次（不可用作锚点） | count = **1509** | ✅ |
| 原始 6B | `55 8b ec 6a ff 68` | 现场字节一致 | ✅ |
| 替换 6B | `b8 01 00 00 00 c3` | 等长（`mov eax,1; ret`），不破坏后续 `push` | ✅ |
| 调用点数量 | 全局仅 1 处 | `procedure_callers 0x4b5460` = `["0x4b5670"]` | ✅ |

> 等长约束是真约束：`new` 若超过 6 字节会顶掉紧随其后的 `68`（`push 0x56af1c` 的操作码），导致锚点失配与状态识别失败。

### 10.2 与旧文档的三处语义校正

旧文档是“patch 规格说明”，链路骨架正确，但有三处与 REA 取证不符，使用时应以本节为准：

| # | 旧文档说法 | REA 取证结论 |
|---|---|---|
| 1 | `FUN_00403dd0("WrongPassword")` = “记日志(非弹窗)” | ❌ 它是**错误提示框的正文来源**：`Create(..., L"Tip", ...)` 建窗 → 取配置 `WrongPassword` 装配文本 → `CWindowWnd::ShowModal`（§6）。不是日志 |
| 2 | passphrase “位于 Student.exe 数据段 `0x5e9000`” | ❌ `0x5e9000` 是 `.data` 里的**指针**；825 字符常量实体在 **`.rdata:0x576b48`**（§5.1）。按 `0x5e9000` 去读会读到指针字节而非字符串 |
| 3 | `FUN_00478ae0(&x)` = “对**用户输入**做变换 → 值A” | ❌ 方向倒置：它处理**配置值一侧**，输出作为 `0x4992f0` 的上下文；用户输入侧是 `0x4084a0→0x40a850` 得到的 `-0x58`（§4.1）。patch 结论不受影响 |

另外旧文档未覆盖、本次补齐的部分：`CSafeQuitDlg` 类身份与 vftable、`StuSafePassWord.xml` 控件表、托盘 `quit` 入口、`Close(1)→ShowModal==1→FUN_00493280→TerminateProcess` 的完整退出链、`/MD5/` 签名算法与实算一致、以及**明文 `OSeasy`** 的实测解出。

---

## §11 残余未知与边界

| 项 | 状态 | 说明 |
|---|---|---|
| 密文生成组件 | **未知** | 未见 `DefaultEncryptor*` RTTI；`Student.exe`/`MultiMediaConfig.exe` 只有解密器 |
| `FUN_00478ae0 → FUN_00482900 → FUN_00483850` 内部逐指令字节流 | **部分推断** | 操作数归属已由 `operator==` 两个实参来源确定（§4.1）；但这 3 层包装内部的逐条数据搬运未展开。结论依据：CryptoPP 构造器 RTTI + 密钥指针 + 实测解密一致 |
| `FUN_004a2980` 所属窗口类名 | **未定名** | 其 vtable 槽位在 `.rdata:0x58c90c`，与 `CSafeQuitDlg`（`0x58e164`）不同类；功能上复用同一密码框 |
| 配置键 `MainWnd.h_SafeExit` / `WrongPassword` 的实际中文文案 | **未取** | 属语言/皮肤资源，不在 exe 字符串表；运行时由配置语言包提供 |
| `Student_duo_open.exe` 等变体 | **未验证** | 本报告仅覆盖原始 `Student.exe` |

---

## §12 复现命令（离线、无需 Windows）

```bash
# 1) 取样本
cd samples/os-easy

# 2) 提取 825 字符密钥（ASCII 锚点，非二进制）
python3 - <<'EOF'
d=open('Student.exe','rb').read(); a=b'1e7b44beea882d13'
o=d.find(a); e=d.find(b'\x00',o); print(d[o:e].decode())
EOF

# 3) 解出 /Password/ 明文（使用本机 patchtool 的 Crypto++ 转写）
#    见 OsEasyPatchTool.py 中 pw_mash/pw_keys/pw_cbc/pw_decrypt 一组函数
```

---

## §13 证据索引（REA Evidence）

| 取证点 | 工具 | Evidence ID |
|---|---|---|
| Student.exe 绑定 | `open_binary` | `b97a03a047f2020f63c292c871a5b74848630e7bb040f885cbf72df5d3939450` |
| `FUN_004b5460` 函数档案 | `analyze_function` | `ev_a5219eb4a409990bee4043e172acbdd05cabb3e9c98eb7644103c6665833e5b7` |
| `FUN_004b5460` 伪代码（2 页） | `procedure_pseudo_code` | 父 `ev_841514b5c8a6f89950b24dca37a9801c2ee846de76403cf8ebc9fd400e170bfe` |
| `FUN_004b5460` 汇编（89 条） | `procedure_assembly` | `ev_e1f879238b1264eee57c8abb6ef3ff0cc291586c168128840a09c1f141244f5e` |
| `FUN_004b5670` 档案 | `analyze_function` | `ev_1b7d55884b8ccad62799102c2d449c1c90d79b45bf3cb6007a3c643c3821330d` |
| `FUN_004b5670` 伪代码 | `procedure_pseudo_code` | 父 `ev_99f2a44686d1112c52e7508ba02c6fc6b5d56042ea50dd54a90811ed0cbb7293` |
| `0x4b5460` 调用者 | `procedure_callers` | `ev_5e826c4f34cbfb0cedc8be6fcbcf6c80be9c253baaebecec583c5dcd9bab6063` |
| `WrongPassword` 引用点 `0x4b58df` | `xrefs` / `resolve_containing_procedure` | `ev_aaae31de2a682e497a4e885a8aafdfac245c5da538d8dde4ff97cd30b7a9de25` / `ev_30740fba5ff19318da85209b6d13e8b06c4c7498b8594e0c209efbdb6f76c1c4` |
| `Password` 字符串 12 条 | `search_strings` | `ev_085161f6e2b1c9b408fc9869663e5c8c1aff8e279f3985eff46b96422e90ad3e` |
| `中文"密码"` 0 命中（证明文案在资源层） | `search_strings` | `ev_62771df1b739b9471f63e0d1ab993a7ccff8fc1fa64ef45a0ee3b7d0751a6b33` |
| `L"quit"` 引用 `0x49a0fc` | `xrefs` | `ev_5791a521601d60bd852f3b8e84ed7d2f563c5ca5aaaa38f9d3dbc67554fd8d2d` |
| `FUN_0049a0c0` 全汇编（退出分支） | `procedure_assembly` | `ev_126a51a7e32b3b01582773b1888a2763a1691949af90d5034d04f3c77970bfcd` |
| `StuSafePassWord.xml` 两处引用 | `trace_feature` | 父 `ev_ddfd5337895ec683a679c7c8e5f58daa2da76b261784db314faa0480d1ca4a51` |
| `CSafeQuitDlg::vftable=0x58e164` | `procedure_assembly 0x4b5390` | `ev_49b7273a98d9ad5007f82ddf247ca570478ac73b4d3765dcdfa0cebda376cf7f` |
| vtable 指针表 `0x58e164` | `read_bytes` | `ev_1a0e9ebe5401a0d78c9262ef8c6f051f5127298a0b9e06f43dd2907420c7a427` |
| `FUN_004b5670` 在接口 vtable `0x58e1fc` | `search_bytes 70 56 4b 00` | `ev_30bd1cdfa702cf587fde29d26d0a200815727679a3ad79d2bac1bf0fa0a24fa3` |
| `FUN_00493280` 退出例程 | `analyze_function` / `procedure_pseudo_code` | `ev_8a0010fb6f2cc09ca1863d3dedaa4cf5fb8bba40e5e72edf7330f46a1ffd9133` / `ev_a9664896d8263439065d47001a12c708630241ee9bd05c841a5ea5244cfe2fb9` |
| `FUN_004a0160` = `TerminateProcess` | `procedure_pseudo_code` | `ev_336c94700faffa6d5bbb0eb20f048223d76a125e825cf85e0bcbbdbf6bf3125b` |
| 825 字符密钥 6 处位置 | `search_bytes` | `ev_ddd78009a20d5a5484aa1bd6f524511940af33ebfc1688f9fb0172099cbcde01` |
| 密钥原文与 NUL 结尾 | `read_bytes 0x576b48` | `ev_520d955226d0b64616780d54b5aceddcfd8d53c14fcfaf5b996dd905ac2875a5` |
| `CryptoPP::DefaultDecryptorWithMAC` | `procedure_pseudo_code 0x4d0290` | `ev_f328612fd4de0dcd776be2e146445e7aca41837dcf0cc8887cd33041d36bca1d` |
| `FUN_004992f0` 解密包装 | `procedure_pseudo_code` | `ev_a3c87a5da773232f29054973bb26563b83b4dc80a1e9f4e9bf71f8fea540dda5` |
| `FUN_004992f0` 调用者 4 个 | `procedure_callers` | `ev_6cde3b3b69cc747441859818229a1cc418148ffcdd125b8e9908cfaa1e4d0d20` |
| `FUN_00478ae0` 调用者 5 个 | `procedure_callers` | `ev_1871929b427996161e91281fcfdb4bbc5b0e70fe68f0149a8b5a0d031ec8c84b` |
| `FUN_00478ae0` 加锁包装汇编 | `procedure_assembly` | `ev_2d5b7de1a06d17bf881ba244bfaab0929594d01ccbfece6a7781770918dac026` |
| `operator==` 比较器 | `analyze_function 0x416b30` | `ev_5cc76f8240a432c69806be6952f7364abfef056b4226d2f5e0c0e25d68e3bb72` |
| 配置读取器 `FUN_00403dd0` | `analyze_function` / 伪代码 | `ev_853fd2f92f8cdd31d6564d5ba93b16328e3eaf65792ea031c4116764b3c37a57` / `ev_b1c608419e33ae37ca43eb9444dd528fc9250e1b49e034b846ea88c9c8db9018` |
| `core.conf` 三处引用 | `xrefs 0x58b404` | `ev_40fcb5d0bdf13677a899b13133ca99d7db78a712c5913e9c0eecc02aaebfb655` |
| `Tip/WrongPassword/groupname` 字节 | `read_bytes 0x58dc80` | `ev_85aec5bff4ec1270c413841907865842e1a599df10b72848cb6b4e2bf331a8e8` |
| `MainWnd.h_SafeExit` 字节 | `read_bytes 0x586d70` | `ev_42a7fb3705b8fecf5afad209c57e8307a4ba975ad09f7e7e7594a119c419ecdb` |
| 按钮/皮肤/外部工具字符串 | `read_bytes 0x58c980` | `ev_20782acc653166607bf1bec9c3876e8f050d297bb1b2e73e703a4405e2ce80f2` |
| `FUN_004a2980`（复用密码框） | `analyze_function` / 汇编 | `ev_d0555936d31ed38aeeabaff55a1c7cfd0801277566cc1494736d0775a7c366f3` / `ev_6692ccdd840545f19285d045ed9edec7db1ac7c42768ed42865ebeca8d2e3165` |
| MultiMediaConfig 绑定 | `open_binary` | `951596dd78bb5101011ecb3cdfa417fb640c6a0d8a8034c8b9419cd51b5b6f56` |
| MMConfig 密钥 `0x4a7a10` | `search_strings` / `xrefs` | `ev_bbef9ddd91d58e3b3db11a95a0fa970aab7c51a306ba11d82e6afe0c2c3fa5a8` / `ev_3a5d9c74d6df6ba264c24a8a55025bdb777ded949baa1fc8253d6133a815a632` |
| MMConfig `DefaultDecryptorWithMAC` | `procedure_pseudo_code 0x4473a0` | `ev_5f3af9097995dd27f0a5cb4f454975a9dc680e9c32033299b665af49bcb68b5d` |
| MMConfig 解密包装 `0x418550` | `procedure_assembly` | `ev_0056b9b3a2ec4a2823b5f6f0b502c02567184de1431a6b3f356ae39f657433b6` |
| MMConfig 仅解密（无 `DefaultEncryptor*`） | `search_strings` | `ev_2d6830143f254fcb61d97b9a91efb7235f7c920fb20b74f80c8773ecb0ee5869` |