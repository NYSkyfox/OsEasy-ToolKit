# 教师端「学生端密码」设置与下发链路 —— 完整逆向（REA）

> 目标：教师端设置页的「设置安全码」面板 → 查看/修改**学生端退出密码** → 通过网络下发到学生机。
> 方法：**REA MCP（Ghidra 12.1.4 provider）**全流程取证；教师端 `Teacher.exe`、连接层 `MainLogic.dll`、接收端 `Student.exe` 三端交叉验证。
> 口径：**观察**（反编译/汇编/字节/导出表）、**推断**（C++/JSON 语义等价）、**未知**（未取证）三级标注。
> 日期：2026-11-15

---

## §0 结论速览

| # | 问题 | 结论 | 置信 |
|---|---|---|---|
| 1 | 设置页在哪 | `skin/SetMenu.xml`（及 `SetMenuTran.xml`）的 `option3`「设置安全码」面板 | 观察 |
| 2 | 学生端密码控件 | `Edit name="StudentPas1"/"StudentPas2"`（`password="true"`，maxchar 32，掩码显示） | 观察 |
| 3 | 「按安全码快捷键查看当前密码」 | `Label name="TeacherTip" text="请按安全码快捷键查看当前密码"`；配套 `CPassWordTipDlg` + `PassWordTipWnd.xml`（`LabelStu` / `LabelServer` 两行，显示“学生/服务器当前安全验证码”） | 观察 |
| 4 | 教师端存在两套密码 | ①**学生端密码**：配置键 `StuPassword` + `Password`；②**关机验证码**：`DaasShutdownPassword` | 观察 |
| 5 | 本地怎么存 | 教师端自写 `skin\core.conf`；密钥材料同学生端（825 字符常量 `Teacher.exe` 文件偏移 `0x273FC8`，`/MD5/` 字母表 `0x2783B4`） | 观察 |
| 6 | 有没有网络下发 | **有**。设置页保存后调用转发器 `FUN_00581250`，它以名字解析并**间接调用** `MainLogic.dll!SendStudentParaConfig` | 观察 |
| 7 | 下发报文长什么样 | `MainLogic` 内部以 **JSON 方法 `StuSet`** 组装，序列化后追加分隔符 **`/*//`**，写入 `*(this+0x30)` 的学生连接集合 | 观察 |
| 8 | 学生端怎么收 | `Student.exe!FUN_00493a80` 的自定义消息 **`0x1C`** 分支：取字段 `StuPassword`（密文）→ `FUN_00499a40` 解密 → 写配置键 `Password` → 通知保存 | 观察 |
| 9 | 学生端会落盘成什么 | 即 `core.conf` 的 `/Password/`（96 位 hex 密文）与 `/MD5/` 重签（见 `student/02`） | 推断（解密+写配置直接可见，落盘由配置层完成） |
| 10 | 同一消息还有别的能力 | 同分支可命中“终止”键（`0x5898A0` 比较）后直接 `FUN_004a0160`→`TerminateProcess` | 观察 |

**端到端链路（一句话）**

```
教师 设置页 StudentPas1/2
  → 加密写本地 core.conf（StuPassword / Password）
  → 配置段序列化（FUN_005c7e10 → 0x5cbcf0）
  → FUN_00581250 动态解析 "MainLogic.dll"+"SendStudentParaConfig" 并间接调用
  → MainLogic!SendStudentParaConfig（导出序号 43）
      → 内部方法 0x1006e160：JSON {method:"StuSet", ...} + "/*//"
      → 写成到 *(this+0x30)（学生连接队列）→ 9003 下发
  → 学生 FUN_00493a80 消息 0x1C：StuPassword → 0x499a40 解密 → 写配置 "Password"
```

---

## §1 样本与证据基线

| 对象 | SHA-256 | 说明 |
|---|---|---|
| `Teacher.exe` | `e55c79fd0f0470a6269d22d0fc1c56aee2d01c5bab68a5b697b1b32092b9e143` | 教师端主程序（3,732,480 B，PE32/x86） |
| `MainLogic.dll` | `781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf` | 教师端连接/命令层（1,684,480 B，导出 61 个） |
| `Student.exe` | `b97a03a047f2020f63c292c871a5b74848630e7bb040f885cbf72df5d3939450` | 学生端接收端 |
| 皮肤/配置 | `samples/os-easy/skin/SetMenu.xml`、`SetMenuTran.xml`、`PassWordTipWnd.xml`、`core.conf` | 文本原文 |

> Ghidra 对 `Teacher.exe` 首次导入曾超默认 330 s 启动预算；按 REA 恢复流程把 `ghidra.startup_timeout_ms` 提到 900000 后正常完成（`update_analysis_settings` 已记录）。

---

## §2 教师端设置页 UI（观察）

`skin/SetMenu.xml`：

```xml
<Option name="option3" group="SetMenuOpt" text="设置安全码" ... />

<!-- 学生端密码 -->
<Text text="设置安全验证码" .../>
<Text text="新密码：" .../>
<Edit name="StudentPas1" password="true" maxchar="32" .../>
<Text text="确认新密码：" .../>
<Edit name="StudentPas2" password="true" maxchar="32" .../>

<!-- 教师关机验证码 -->
<Text text="设置关服务器安全验证码" .../>
<Edit name="TeacherPas1" password="true" maxchar="32" .../>
<Edit name="TeacherPas2" password="true" maxchar="32" .../>

<Label name="TeacherTip" text="请按安全码快捷键查看当前密码" visible="true" .../>
```

要点：
1. **掩码显示**来自 DuiLib `password="true"`，并非“星号由代码填”。因此“默认显示星号”是可编辑框的掩码效果。
2. “查看当前密码”走**独立的提示窗** `PassWordTipWnd.xml`（`CPassWordTipDlg`，RTTI `.?AVCPassWordTipDlg@@`），内含两行：
   - `LabelStu` ← 「学生当前安全验证码：」 ← 配置键 **`Password`**
   - `LabelServer` ← 「服务器当前安全验证码：」 ← 配置键 **`DaasShutdownPassword`**
   即“快捷键查看”一次性显示**学生端密码**与**服务器关机验证码**两项。

#### 2.1 “安全码快捷键”与两行的取值（已闭合）

| 观察点 | 结论 | 证据 |
|---|---|---|
| 快捷键实现 | **Ctrl+Alt+Q**：`WM_KEYDOWN(0x100)` 分支中 `GetKeyState(0x12)=Alt`、`GetKeyState(0x11)=Ctrl` 均为按下，且 `wParam==0x51('Q')`；ESC/Space 只置“已处理”标志 | `FUN_005ab730`：`0x5AB76F PUSH 0x12`、`0x5AB79B PUSH 0x11`、`0x5AB7E5 CMP [..],0x51`；`0x5AB813` 起为命中分支 |
| 弹出窗口 | `CWindowWnd::Create(..., L"Tip", 0x96c80000, ...)` + `ShowModal`，皮肤 `PassWordTipWnd.xml`、图标 `teacher.ico` | `0x5AB91C PUSH 0x6C5B44`(L"PassWordTipWnd.xml")、`0x5AB950 PUSH 0x6C5B6C`(L"Tip")、`0x5ABA52 ShowModal` |
| 第一行取值 | `0x6C5B20` = ASCII **`Password`** → 串1 | `0x5AB83C PUSH 0x6C5B20`；`read_bytes 0x6C5B1C` |
| 第二行取值 | `0x6C5B2C` = ASCII **`DaasShutdownPassword`** → 串2 | `0x5AB8B3 PUSH 0x6C5B2C` |
| 绑定控件 | 串1 → `[this+0x540]`（`LabelStu`）；串2 → `[this+0x544]`（`LabelServer`），均走控件 vtable `+0x3C`（`SetText`） | `FUN_005b39b0`；控件查找见 `FUN_005a87b0`（`FindControl(L"LabelStu"/L"LabelServer"/L"LabelServerDes")`） |
| 显示条件 | `RegisterType`（`0x6C5B4C` 附近键）读回值为 **0** 时，隐藏 `hl_top`、`LabelServerDes`、`LabelServer` —— 即**非服务器型注册看不到“服务器”一行** | `FUN_005a87b0`：`FUN_0040fcc0("RegisterType")` → `FUN_00419280()`；`==0` 分支调用控件 vtable `+0xE0` |

#### 2.2 「服务器当前安全验证码」（`DaasShutdownPassword`）是什么

- **性质**：教师端为**服务器级危险操作**设置的独立口令，与“学生端退出密码”是两把不同的密钥（样本中两者恰好同值 `OSeasy`，因为 `/DaasShutdownPassword/` 与 `/Password/` 密文相同）。
- **用途（观察）**：`FUN_005635a0` 取 `FindControl(L"groupname")` 的输入文本，再读配置 `DaasShutdownPassword`（`0x56369B PUSH 0x6C4CA0`），两者直接 `operator==` 比对 —— 比对链上**只有字符串操作、无加密/哈希调用**，故参与比对的值与用户输入同为**明文**。该控件 `name="groupname" password="true"` 出现在 `StuSafePassWord.xml` 与 `UnInstallWnd.xml`，窗口标题均为「安全密码验证」；而与“服务器”语义直接对应的是 `ShutDownTipWnd.xml`（标题「关闭服务器」，警示“此操作会关闭所有桌面和服务器”）。
- **存储**：与 `StuPassword`/`Password` 同在设置保存函数 `FUN_005abdd0` 内写入配置 JSON（`0x5ADD64 PUSH 0x6C4CA0` → `0x5ADD6E` 附近的 `FUN_005c6200` 链路；`0x5AFD3B` 另一处同键引用），写入器 `FUN_005c6200 → FUN_005c7860` 为 jsoncpp `resolveReference`，即**内存 JSON 对象**而非直接落盘。
- **边界**：`DaasShutdownPassword` 是否也随 `StuSet` 下发到学生端，目前只有“同键存在于学生端 `core.conf`（`/DaasShutdownPassword/`）”这一侧证，尚未抓到该键出现在下发报文中的实例。
3. 控件名 `StudentPas1` 等以 UTF-16 存在（`Teacher.exe` `.rdata`），其代码引用落在 `FUN_005a88b0`（设置页控件绑定/回填）与 `FUN_005abdd0`（设置页消息处理，30 KB）。

---

## §3 教师端本地写入与加密材料

### 3.1 写入点（`FUN_005abdd0` 内，观察）

| 地址 | 动作 |
|---|---|
| `0x5ADA2D` | `PUSH 0x6C4C6C`（ASCII `StuPassword`）→ `FUN_005c6200`（配置写入器，87 调用者） |
| `0x5ADAB3` | `PUSH 0x6C4C78`（ASCII `Password`）→ 与 `0x6C4C84`（ASCII `user`）一起送入 `FUN_004850a0` |
| `0x5ADFEB` / `0x5AE0C2` / `0x5AE29B` … | 后续多轮 `FUN_005c6200`（同一“设置安全码”面板的其它字段/确认分支） |

配置键原文（`read_bytes 0x6C4C60`）：`****`（掩码常量）、`StuPassword`、`Password`、`user`、`DaasShutdownPassword`。

### 3.2 加密材料（观察）

| 项 | 位置 |
|---|---|
| 825 字符 passphrase | `Teacher.exe` 文件偏移 `0x273FC8`（内容与 `Student.exe` 的 `0x576B48` 完全一致） |
| `/MD5/` 字母表 `NPQR6STU7VWX8YZ9` | `Teacher.exe` 文件偏移 `0x2783B4` |

→ 教师端具备与学生端**同一套** Crypto++ `DefaultEncryptorWithMAC` 规格的算法材料（同密钥、同签名表），足以生成学生端可解密的 `/Password/` 密文。**具体加密函数未逐条定位**（见 §10），但“教师生成密文、学生解密落盘”这一方向由两端证据共同支撑。

---

## §4 序列化 → 下发调用（`FUN_005abdd0` 尾部，观察）

```asm
0x5AF72F  CALL 0x005a7630          ; 选项布尔值之一 → 配置
0x5AF737  LEA EDX,[EBP-0x2BC]
0x5AF73E  LEA ECX,[EBP-0x7D4]
0x5AF744  CALL 0x005c7e10          ; ★ 配置段 → 字符串（序列化）
0x5AF760  CALL 0x00418330          ; std::string 拷贝（构造实参）
0x5AF768  CALL 0x00581250          ; ★ 调“下发参数配置”转发器
```

`FUN_005c7e10` 本身是薄封装（39 条指令）：`FUN_005cac30` → `FUN_005cbcf0(config, out)` → `FUN_005c5a40`，即“把配置段写进输出字符串”。

---

## §5 转发器 `FUN_00581250` —— 证明“网络下发”的关键（观察）

该函数 178 字节，完整逻辑：

```asm
0x581284  PUSH 0x6ba76c            ; ASCII "SendStudentParaConfig"
0x581289  CALL 0x0040fcc0          ; → std::string
0x58129D  PUSH 0x6803f0            ; UTF-16 L"MainLogic.dll"
0x5812A2  CALL 0x004157d0          ; → std::string
0x5812AE  CALL 0x004504a0          ; 取模块句柄（LoadLibrary/GetModuleHandle 封装）
0x5812B9  CALL 0x0044b8c0          ; GetProcAddress(模块, "SendStudentParaConfig")
0x5812C7  CMP [EBP-0x10], 0        ; 解析失败则跳过
0x5812D5  LEA EDX,[EBP+0x8]        ; 实参：序列化后的配置字符串
0x5812D9  CALL 0x0044dbe0          ; 构造 std::string 实参
0x5812DE  CALL dword ptr [EBP-0x10]; ★ 间接调用 MainLogic!SendStudentParaConfig
```

→ **教师端设置保存必然调用 `SendStudentParaConfig`**；字符串 `SendStudentParaConfig` 在 `Teacher.exe` 仅 1 处代码引用（`0x581284`）；`MainLogic.dll` 名字串有 53 处引用（动态加载体系）。

---

## §6 `MainLogic.dll!SendStudentParaConfig`：JSON `StuSet` + `/*//`

### 6.1 导出与入口（观察）

`inspect_native_exports`：导出序号 **43**，名 `SendStudentParaConfig`，VA `0x10019B40`（另有 `SendTSapceFuncMsg`、`SendMsgToWebClient` 等同类导出可对照）。

`0x10019B40` 是 16 条指令的包装：

```asm
0x10019B50  CALL 0x10016600          ; 复制入参（std::string）
0x10019B55  MOV ECX, 0x1018FAA0      ; ★ 全局单例
0x10019B5A  CALL 0x1006E160          ; → 真正的下发逻辑
```

### 6.2 下发逻辑 `0x1006E160`（观察）

伪代码关键行：

```c
FUN_10016740(auStack_78, L"StuSet");        // ★ JSON 方法名 "StuSet"
...
FUN_10099650(local_4c, pvVar3, sVar2);      // 追加内容
FUN_10008b40(auStack_78, "/*//");           // ★ 追加分隔符 "/*//"
...
pvVar3 = get(local_4c);
FUN_1009e070(*(void**)(this + 0x30), pvVar3, sVar2);  // ★ 写入连接集合
```

含义：方法名 `StuSet`（学生机设置）+ 参数体 + `/*//` 结束标记，写入 `this+0x30`（教师侧连接/发送队列对象），由网络层按 9003 连接逐个下发。

> 旁证：`Student.exe` 内并不存在名为 `StuSet` 的消息类型字符串（其 `StuSet` 仅是 RTTI `CStuSettingDlg` 前缀与皮肤名 `StuSetWnd.xml`）。因此 `StuSet` 是 **MainLogic 内部 JSON-RPC 方法名**，学生端按“配置字段”而非方法名处理。

---

## §7 学生端接收与应用（`FUN_00493a80`，观察）

`FUN_00493a80`（11,582 B）是学生端一个窗口消息处理器，按 `param_1`（消息号）分发。其中 **`0x1C`（28）** 分支为“应用下发参数”：

```asm
0x495C40  CMP [EBP+8], 0x1c            ; 消息号 0x1C
...
0x495D75  PUSH 0x5898C8                ; ASCII "StuPassword"
0x495D80  CALL 0x004d9e50              ; 判断参数中是否存在该键
0x495D90  ... 取键值（0x5898D4 "StuPassword"）→ 0x4d95b0（取字符串）
0x495DD3  CALL 0x0040bce0              ; std::string 拷贝
0x495DDF  CALL 0x00499a40              ; ★ 解密（同族 Crypto++ 解密封装）
0x495E06  CALL 0x00404770              ; 结果转存
0x495E42  PUSH 0x5898E0                ; ASCII "Password"
0x495E47  CALL 0x00403dd0              ; 读配置 Password（旧值/上下文）
0x495E66  CALL 0x00403dd0              ; 另一键（0x5898EC）
0x495E6F  CALL 0x00478f60              ; ★ 写配置（新密码落盘）
0x495E8C  MOV ECX, 0x5EF758
0x495E91  CALL 0x004a7620              ; ★ 配置变更通知/保存
```

同分支内还有**终止**能力（同一“下发参数”消息）：

```asm
0x495CA7  PUSH 0x589880                ; 条件键
0x495CEC  CALL 0x00416b50              ; 值比较
0x495CF9  JZ ...
0x495CFB  MOV BYTE PTR [EAX+0x59A],1   ; 置“正在退出”
0x495D0E  MOV BYTE PTR [ECX+0x599],0   ; 清密码框标志
0x495D15  CALL 0x004a0160              ; → TerminateProcess(GetCurrentProcess(),0)
```

即：**同一条下发报文既可改学生端密码，也可令学生端进程退出**（后者与 `student/02` 的本地退出路径共享同一终止例程 `0x4a0160`）。

---

## §8 数据形态与可执行验证

### 8.1 数据形态（观察 + 推断）

| 层 | 形态 |
|---|---|
| 教师端配置 | `core.conf` 文本：`/StuPassword/<hex>/`、`/Password/<hex>/`、`/DaasShutdownPassword/<hex>/`、`/MD5/<sig>/` |
| 下发报文 | JSON 风格文本：方法 `StuSet` + 配置字段 + 结束符 `/*//`（全链路 3 个二进制都含 `/*//`） |
| 密码字段 | `StuPassword` 携带**密文**（学生端 `0x499A40` 解密后才写 `Password`） |
| 学生落盘 | `core.conf` 的 `/Password/`（96 位 hex）+ `/MD5/` 重签 |

### 8.2 抓包判据（可直接执行）

在教师机与交换机镜像口抓 9003（TCP）流量，按“载荷包含 `StuPassword` 或 `/*//`”筛选即可命中下发报文：

```bash
tshark -r teacher.pcap -Y 'tcp.port==9003' -T fields \
  -e frame.number -e ip.src -e ip.dst -e tcp.payload \
  | grep -iE '5374755365747c53747550617373776f7264|2f2a2f2f'
```

（`537475536574` = `StuSet`，`53747550617373776f7264` = `StuPassword`，`2f2a2f2f` = `/*//`）

### 8.3 非侵入式验证（不改任何二进制）

1. 教师端设置页把“学生端密码”改成一个已知值（如 `Test123`）。
2. 观察学生机 `skin\core.conf` 的 `/Password/` 是否**从一个 96 位 hex 变为另一个**、`/MD5/` 是否同步变化、`mtime` 是否刷新。
3. 若变化 → 下发链路成立（运行时证据）；再把学生端密码框输入 `Test123`，应可退出学生端，形成闭环。

> 该验证与静态链完全对应；静态部分已由本报告 §4–§7 的证据固定。

---

## §9 与「查看当前密码」快捷键的关系（已闭合，详见 §2.1）

- **快捷键 = Ctrl+Alt+Q**，由 `FUN_005ab730` 的 `WM_KEYDOWN(0x100)` 分支直接判定（`GetKeyState(0x11/0x12)` + `wParam==0x51`），命中后 `Create(L"Tip", PassWordTipWnd.xml, teacher.ico)` 并 `ShowModal`。**没有** `RegisterHotKey`/钩子参与——它是设置页窗口自己的键盘消息处理，所以只在设置页有焦点时生效。
- 两行来源已定位：`LabelStu` ← 配置键 `Password`（`0x6C5B20`），`LabelServer` ← 配置键 `DaasShutdownPassword`（`0x6C5B2C`），经 `FUN_005b39b0` 写入控件 `[this+0x540]`/`[this+0x544]`。
- 显示值的形态：`DaasShutdownPassword` 的取值链在 `FUN_005635a0` 中直接与「安全密码验证」对话框的输入文本 `operator==` 比较，链上无加密/哈希调用 ⇒ 取回的是**明文**；同一取值链在 `FUN_005ab730` 里填 Label，故提示窗显示的是**可直接抄写的明文**（密文只存在于落盘/下发载荷中，见 §4、`student/02`）。

---

## §10 残余未知与边界

| 项 | 状态 | 说明 |
|---|---|---|
| 9003 帧的 **cmd 数值** | **未知** | 静态证据到 `*(this+0x30)` 连接队列为止；未展开该类到 socket 写出的 `cmd` 常量，也未在 pcap 中定位到一帧实例 |
| `StuSet` JSON 的**完整键集** | 部分 | 直接观察到的键：`StuPassword`、`Password`、`user`、`DaasShutdownPassword`；其余为设置页各选项（`LockedAfterNetBroken`、`LimitFileSize`、`SaveLastCallInfo`、`AutoCreateDir`、`AutoHideTools`…） |
| 教师端**加密函数** | 部分 | 材料（825 字符密钥、`/MD5/` 字母表）与写入点已定位；具体 Crypto++ 构造器未逐条取证 |
| 「查看当前密码」快捷键实现 | ✅ **已定位** | `FUN_005ab730`：Ctrl+Alt+Q（`GetKeyState(0x11/0x12)` + `wParam==0x51`）→ 模态 `PassWordTipWnd.xml` |
| 「服务器当前安全验证码」语义 | ✅ **已定位** | 配置键 `DaasShutdownPassword`；用于「安全密码验证」对话框的输入比对（`FUN_005635a0`）；服务器型注册才显示该行（`RegisterType!=0`） |
| 学生端消息 `0x1C` 的投递者 | 部分 | 消息处理器与字段语义已确证；由哪个 9003 cmd 解析后 `PostMessage(0x1C)` 未取证 |
| `Student_duo_open.exe` 等变体 | **未验证** | 本报告仅覆盖原始三件套 |

---

## §11 证据索引（REA Evidence）

| 取证点 | 工具 | Evidence ID |
|---|---|---|
| Teacher.exe 绑定 | `open_binary` | `e55c79fd0f0470a6269d22d0fc1c56aee2d01c5bab68a5b697b1b32092b9e143` |
| 控件名 `StudentPas1` 两处 | `search_strings` | `ev_b020fa9b102c4c2b3bd71b7ea76fa246700662d35c5259691fa4e6ce801e38d4` |
| `StudentPas1` 引用点 `0x5A8BEA` | `xrefs` | `ev_a4005c66a26c8c976981484f7f2e2d95a58e8bddb5ecad8f11bb042735a646c1` |
| 设置页控件绑定函数 `FUN_005a88b0` | `analyze_function` / 汇编 | `ev_1c97f14e23f89b47168b963166cc3d156ace02ec4f48b4a1359dc358abf427c8` |
| `Password` 全部字符串（含 `StuPassword`/`DaasShutdownPassword`/`PassWordTipWnd.xml`/`CPassWordTipDlg`） | `search_strings` | `ev_b66ea21d6aeb2259e121ba5b1816d20d48ac79da5b2c23788cbc1fdbcfb932cc` |
| `core.conf` 教师端路径 | `search_strings` | `ev_512466fc7532285476f59ed8719fe5641b8466c447a6ad486e3919a2201f2410` |
| `DaasShutdownPassword` 四处 | `search_strings` | `ev_64aa4c4fa8e477700a8418813734db56f1fc8d7c1ef790c379975718ac5afbb8` |
| 配置键 `StuPassword`/`Password`/`user` 字节 | `read_bytes 0x6C4C60` | `ev_54aa7c554da86a01d0ff2aa830c265749218bf05b76ac6631494b0bb433cf725` |
| 设置页保存汇编（含 `0x5ADA2D`/`0x5ADAB3`/`0x5AF768`） | `procedure_assembly FUN_005abdd0` | `ev_747cf392d325218c8526ba6ac152a10f1c14f0c4415be1878480ff487dc4b456` |
| 配置写入器 `FUN_005c6200` | `analyze_function` | `ev_c82ab7d9493f145cd265aa08da7dfdfdc33fc5c20b5c707e309791651a7fab6f` |
| 序列化封装 `FUN_005c7e10` | `procedure_pseudo_code` / `analyze_function` | `ev_975fb5506d917f922dd6d38554d4e96fad97ab5d827204f7bfd47a40cb64d58c` / `ev_6514112f2fe90d314a708f14c047b1557a8effd9e8668b08a70a88eccc25c8e4` |
| 转发器 `FUN_00581250`（GetProcAddress + 间接调用） | `procedure_assembly` | `ev_a8cb2dab3c0a669adeb7b01066ac57be7c1ff3faa2368704446ad4e30c59d2bf` |
| `"SendStudentParaConfig"` 教师端唯一引用 | `search_strings` / `xrefs` / `resolve_containing_procedure` | `ev_eb11b6d3a75ef2f778eb94c8163256456b01a0d4b5ffce8d138c4cf9a4ad7c78` / `ev_13457a415beab1a2ec170ae195f887b732c08666198fb2f7adbde84434ada8a1` / `ev_8acb7012632e51347cfd3b13014ea4194353ac153c482e785e7227f74950fe01` |
| MainLogic 导出表（`SendStudentParaConfig` 序号 43） | `inspect_native_exports` | `ev_8eb5a07b6dcaf017a268bfce7cd56fb6140e8db2872144aa3890d0c7ee544f79` |
| 导出包装 `0x10019B40` | `analyze_function` / 汇编 | `ev_745d862342bab14a031b74f6d94aeef6ed6591560e8a56d3f6be1141b68d4575` / `ev_3951f3242d7cc9c7fe4a0aced6644312c79bc14fc716a7c1c973f931d6a6dabc` |
| 下发逻辑 `0x1006E160`（`L"StuSet"`、`/*//`、`this+0x30`） | `procedure_pseudo_code` | 父 `ev_7dc470909866db74cab70aa347b369a790b34be920e3ecb53c48abaeeda1b3a0`（页 `ev_1351225b…`、`ev_fb005c14…`） |
| Student 端 `"StuPassword"`/`"Password"` 引用 | `xrefs` | `ev_ef4e1b5d67df6d6720c231e9db67ccc0f49973fbfd34970e4bb8d30b81a7ae54`（`0x495D75`）/ `ev_d8919ddd808f5b9bf68230ef46713f9812ade4ceac544105b4611425173e3387`（`0x495E42`） |
| 学生端消息处理器 `FUN_00493a80`（消息 `0x1C`） | `procedure_assembly` | `ev_1b107dd285854012f26fea3b1b4eb0cd5ce66f612581eef3512a855dcdb849fd` |
| 三端 `/*//` 等标记字节扫描 | 本地字节核验 | `Teacher.exe 0x28EFC0`、`Student.exe 0x179334`、`MainLogic.dll 0x14E34C`（见 §8.2） |

---

## §12 一句话给操作者

- **想验证下发**：教师端改一次学生端密码，盯学生机 `core.conf` 的 `/Password/`+`/MD5/` 是否同步变化即可；抓包按 `StuPassword`/`/*//` 过滤命中 9003。
- **想改学生端密码**：不必走教师端——直接改学生机 `core.conf` 的 `/Password/` 并重签 `/MD5/` 即可（算法与实测见 `student/02_PASSWORD_CHAIN.md`）。
- **想让某台学生机退出**：同一条下发通道里存在“终止”分支（`0x495CFB`→`TerminateProcess`），属该通道的附带能力。