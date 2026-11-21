# 教师端加密狗状态机与「5 台」上限来源

> 样本：`/opt/dockers/ghidra/ghidra/samples/os-easy`
> 工具：REA 6.x + Ghidra 12.1.4（共享 binary session）+ 独立 PE 解析（imagebase+RVA→文件偏移）复核
> 复核方式：所有地址均用独立脚本重新解析 PE 节表后核对字节，不依赖会话内自报映像身份。
> 证据等级：[观测] = 静态字节/反汇编/字符串直接可见；[推断] = 由观测组合推出；[未验证] = 需运行期确认。

---

## §0 结论速览

| # | 问题 | 结论 | 等级 |
|---|---|---|---|
| 1 | 弹窗文案来源 | 文案在 `skin/res.config`；键 = `NotFoundDog`(第78行) / `DogInvalid`(第76行) / `TrialTime` / `Dogs OutOfData` / `IDS_COMMON_TIP`(标题)。**只有 Teacher.exe 引用这些键**，引用点全部落在同一个函数 `FUN_0055a900(int state)` 内 | [观测] |
| 2 | 状态机 | `state 0`=未找到狗→弹窗; `1`=试用(TrialTime)→弹窗; `2`=已授权→直接放行; `3`=狗无效→弹窗。判定点：`0x55A93D cmp [ebp+8],3` / `0x55AB65 cmp,2` / `0x55AB95 cmp,0` / `0x55AD48 cmp,1` | [观测] |
| 3 | void 导出怎么把状态送回 UI | `AddTeacherEncryptConnect` 无返回值，因此 Teacher 在**同一代码块**里把 16 字节可调用对象 `{fn=0x55A900, ctx=0}` 装好（`0x58437B`），随后才 `call AddTeacherEncryptConnect(hwnd)`（`0x584416`）。状态是**回调进来**的，不是读返回值 | [观测]+[推断] |
| 4 | 「无法登录/强制激活」的表现 | 无狗时并非"写某个 Flag"：弹窗显示时执行 `GetWindow(GW_OWNER)` → `ShowWindow(self,1)` → **`EnableWindow(属主窗口, FALSE)`**（`0x60FEB9`），把主窗口禁用 → UI 不可操作 | [观测] |
| 5 | 加密狗状态是否持久化到文件/注册表 | **否**。EncryptImpLib.dll 不含 `TeaSide`/`.ini` 写入 API（无 `WritePrivateProfileString`、无 `RegSetValue*` 导入），唯一持久点是狗内存储偏移 `0xCC` 的激活标志（前人 §5.4） | [观测] |
| 6 | `[ecx+0xB0]` 是否为常量 5 | **不是常量**。它是 NodeManager 实例字段：`0x9DB4E mov [eax+0xB0], ecx`（第 3 个参数=上限），由 `*(this+0x248)` 传入。MainLogic 内**没有任何字面指令**写 `+0x248`，core.conf 也**没有**该键 → 值来自上层授权/点数配置 | [观测]+[推断] |
| 7 | 「5 台」的数 | 从"第 6 台被拒"反推 **max=6**，而接受条件是 `cur+1 < max` → 恰好 5 台可用。即"5 台"= 授权点数 5 对应的上限 6（或点数直接用 6） | [推断]/[未验证] |

> **重要否证**：早期报告称 "EncryptImpLib 写 `TeaSide.ini [TeaSide] Flag` 表示授权结果"。本次独立字符串扫描：
> `TeaSide` / `TeaSide.ini` 仅出现在 **Student.exe 与 MMPC.exe**；EncryptImpLib.dll、Teacher.exe、MainLogic.dll 中为 0 次。
> 样本里 `TeaSide.ini` 内容为 `[TeaSide]\nFlag=0`，是 **MMPC 的角色开关**，与加密狗无关。**不要把 Flag 当授权状态或绕过点。**

---

## §1 加密狗状态机（Teacher.exe `FUN_0055a900`）

### 1.1 函数身份

| 项 | 值 |
|---|---|
| VA / RVA | `0x0055A900` / `0x15A900`（.text，imagebase `0x400000`） |
| 文件偏移 | `0x159900` + 0x200… 见 §4 表（按节区换算） |
| 签名 | `void FUN_0055a900(int state)`——函数头 `cmpl $0x3,0x8(%ebp)` |
| 局部栈 | `mov $0x1214,%eax; call 0x5F54E0`（`__chkstk` 探测 4.6KB 栈） |
| 直接调用者 | **0 个**（`E8 rel32` 扫描为空）→ 只能经函数指针调用 |
| 唯一立即数引用 | `0x58437B: c7 85 e4 f7 ff ff 00 a9 55 00` → `mov dword [ebp-0x81C], 0x0055A900` |

### 1.2 状态分派（全部 [观测]）

```asm
55A93D: cmp  [ebp+8], 3        ; state == 3 ?
55A941: jne  0x55AB65          ; 不等于 3 → 继续判 2/0/1
   ; ---- state == 3 分支（狗无效）----
55AA8A: push 0x6B8A5C          ; "DogInvalid"
55AA98: call 0x42AF40          ;    资源表取串（key → 本地化文本）
55AAC8: call *0x6E35E0         ;    构造 CDuiString
55AB01: call *0x6E368C         ;    显示窗口 + 禁用属主（见 §1.3）
55AB12: push 0x6B8A6C          ; "Dogs OutOfData"
...
55AB65: cmp  [ebp+8], 2        ; state == 2 ?
55AB69: jne  0x55AB95
55AB6F: call 0x450270 / 0x582700 / 0x582730   ; 已授权：走正常路径，无弹窗
55AB95: cmp  [ebp+8], 0        ; state == 0 ?
55AB99: jne  0x55AD48
   ; ---- state == 0 分支（未找到狗）----
55ACB7: push 0x6B8B00          ; "NotFoundDog"
55ACF5: call *0x6E35E0
55AD0B: call 0x46C9F0          ; 本地清理
55AD2E: call *0x6E368C         ; 显示窗口 + 禁用属主
55AD48: cmp  [ebp+8], 1        ; state == 1 ?
55AD4C: jne  0x55AF9A
   ; ---- state == 1 分支（试用）----
55AE1D: push 0x6B8B64          ; "TrialTime"
55AF76: call *0x6E368C
```

四个状态与 UI 行为一一对应，**没有任何分支写 `TeaSide.ini`、注册表或配置文件**——函数体内没有 `WritePrivateProfileString` / `RegSetValue` 调用（与会话级导入表核对一致）。

### 1.3 弹窗怎么让"登录页不可用"

`0x6E368C` 是 .rdata 中的函数指针槽，静态值 `0x0060FEB9`（`[观测]`，非 IAT 导入项）：

```asm
60FEB9: push 4 ; push [ebx+4] ; call *0x672768   ; GetWindow(hwnd, GW_OWNER) → 属主窗口
60FED3: push 1 ; push [ebx+4] ; call *0x6727D0   ; ShowWindow(self, SW_SHOWNORMAL)
60FEE0: push 0 ; push esi     ; call *0x67280C   ; EnableWindow(属主, FALSE)  ← 关键
```

IAT 槽解析（独立 PE 导入表解析）：`0x672768 = USER32!GetWindow`、`0x6727D0 = USER32!ShowWindow`、`0x67280C = USER32!EnableWindow`。

⇒ **无狗/狗无效时，主窗口被 `EnableWindow(FALSE)`**，用户看到提示后即无法再操作登录页。这就是"看起来像强制激活、无法登录"的机制，**而不是**某个授权标志位被写入。[观测] 对 API 序列成立；"这就是用户看到的现象"为 [推断]。

### 1.4 状态从哪里来（回调链）

Teacher 侧接线点（`[观测]`）：

```asm
584305: push 0x6B56F8            ; "AddTeacherEncryptConnect"
58430A: call 0x40FCC0            ;   std::string
584324: push 0x6B5714            ; L"EncryptImpLib.dll"
584329: call 0x4157D0            ;   std::wstring
584338: call 0x4504A0 ; call 0x44B8C0   ; 插件管理器 → LoadLibraryW + GetProcAddress
58435A: cmp  [ebp-0x78C], 0 ; je 0x58442E  ; 加载失败 → 跳过整块
584367: push 0x6B5738            ; L"CHS"
58437B: mov  dword [ebp-0x81C], 0x0055A900   ; ★ 回调函数指针 = 状态机
584385: mov  dword [ebp-0x818], 0            ; ★ 上下文/序号 = 0
5843E1: call 0x53BEC0 / 0x532160             ;   组装 16 字节可调用对象
584408: mov  ecx,[ebp-0x760] ; mov edx,[ecx+4] ; push edx   ; 唯一实参（窗口句柄）
584416: call *[ebp-0x78C]                    ; ★ AddTeacherEncryptConnect(hwnd)
```

结论：`AddTeacherEncryptConnect` 为 `void`，Teacher **不可能**同步读授权结果；它把 `FUN_0055a900` 注册为回调，由 EncryptImpLib 在狗状态变化时以 `state=0..3` 回调。[观测] 回调指针 + 调用顺序；[推断] "由 EncryptImpLib 触发"（EncryptImpLib 侧发射点未逐一验证，见 §5）。

---

## §2 「5 台」上限的来源（MainLogic.dll）

### 2.1 字段与写入点（全部 [观测]，字节已独立复核）

| 位置 | 字节 | 语义 |
|---|---|---|
| RVA `0x9DB4E`（NodeManager 构造 `0x9DAC0` 内） | `89 88 B0 00 00 00` = `mov [eax+0xB0], ecx` | **上限 max 的唯一写入点**，`ecx = [ebp+0x10]` 即第 3 个实参 |
| RVA `0x9DB57` | `c7 82 B4 00 00 00 00` | `[obj+0xB4] = 0`（当前在线数清零） |
| RVA `0x9F520` | `3B 91 B0 00 00 00` `0F 8D A6 00 00 00` = `cmp edx,[ecx+0xB0]` / `jge +0xA6` | 接受任务：`cur+1 < max` 才接受 |
| RVA `0x9E22B` | `3B 82 B0 00 00 00` `75 60` | 拒绝泵：`count == max` → 回状态码 3 并自我重排队 |
| RVA `0x9E29F` | `3B 82 B0 00 00 00` `7D 7D` | 拒绝泵：`count >= max` → 不接受 |
| RVA `0x9F4A0` | `8B 91 B0 00 00 00` | 读 max 打日志（`"NodeManager m_nCurConnectsOnline:%d, max:%d"`） |

### 2.2 max 的实参来源

派发函数 `FUN_100712D0`（RVA `0x712D0`，808 字节，3 个 basic block 分支）在三个位置创建 NodeManager：
`0x100713B5`（msg `0x232C` → 存 `this+0x38`）、`0x100714AD`（`param_2==0` → `this+0x30`）、`0x1007159D`（其它 → `this+0x34`）。
三处都是同一模式：

```asm
10071370: mov  [ebp-0x6C],%ecx      ; ecx = 派发对象的 this
10071373: add  $0xF8,%ecx
10071379: call 0x10060960           ; FUN_10060960(x) = x + 0x150   （已反编译确认）
100713A6: mov  (%eax),%ecx          ; ★ max = *(this + 0xF8 + 0x150) = *(this + 0x248)
100713B5: call 0x1009DAC0           ; NodeManager 构造(this', 0, max)
```

### 2.3 关键否证：**不是常量 5**

* `FUN_10080760`… ⇒ `FUN_10060960` 全函数只有 `add eax,0x150; ret`，是纯 getter（[观测]，已反编译）。
* 全文件扫描 `disp32 = 0x248`：**只有 1 处**，且是 `81 EC 48 02 00 00`（`sub esp,0x248`），**不是字段访问**。
  ⇒ MainLogic 内不存在 `mov [reg+0x248], imm` 形式的写入，也没有任何 `push 5` 进入该字段。
* `skin/core.conf`（样本自带，91 个键）**没有** max/连接数/点数键；MainLogic.dll 里也**没有**任何配置键字符串（唯一相关字符串是 `FileNodeManagerPort`），说明它不自己解析 ini，配置由上层注入。
* 排除法：`/RemoteAutoCount/6/` 虽为 6，但引用点 `0x57B638` 是"重试次数 + `Sleep(0xBB8)`"循环，与连接上限无关（[观测]，已排除）。

⇒ [推断] max 由**授权点数**决定，经配置/消息层写入 `this+0x248`（写入指令不在这两个模块的字面位移里，见 §5 残留未知）。

### 2.4 「5」与 max 的口径

接受条件是 `cur+1 < max`（`cur` 先自增再比较）：

| max | 实际可接 | 第几台被拒 |
|---|---|---|
| 5 | 4 台 | 第 5 台 |
| **6** | **5 台** | **第 6 台** ✅ 与用户现象一致 |

⇒ [推断] 运行时 **max = 6**，用户口中的"5 台"= `max-1`。"默认试用 %d 点"里的 5 与 max=6 之间存在 +1 偏移（可能含教师自身占位，或首台不经此路径——前一报告已提示同一疑点）。`[未验证]`

---

## §3 可落地 patch 建议

> 所有字节均已用独立 PE 解析核对（非仅会话内读取）。改前备份原文件；样本只读，勿改样本目录。

### P1（推荐，最小、单点）禁用狗状态回调 —— Teacher.exe

| 项 | 值 |
|---|---|
| 目标 | `Teacher.exe`（SHA-256 `e55c79fd…92b9e143`） |
| RVA | `0x184381`（文件偏移 `0x183781`，.text：VA 0x1000 / Raw 0x400） |
| 原始字节 | `00 A9 55 00`（即 imm32 = `0x0055A900`） |
| 补丁字节 | `40 DA 5C 00`（imm32 = `0x005CDA40`，样本内唯一的 `33 C0 C3` 桩，前两字节为 `CC` 填充） |
| 预期效果 | EncryptImpLib 回调进来时直接 `xor eax,eax; ret`：不弹 `NotFoundDog`/`DogInvalid`/`TrialTime`，**不执行 `EnableWindow(主窗口,FALSE)`**，主窗口保持可用 |
| 风险 | 只是把回调做成空操作；若 EncryptImpLib 另有"状态未处理就退出进程"的逻辑，仍需运行期确认（退出动作不在本函数内，见 §1.3/§5） |
| 是否需成对 | 不需要；但若 4 字节新址不确定，可改为把 `0x0055A900` 指向 Teacher 内的其它空函数 |

替代 P1'（3 字节，语义更"值改"）：RVA `0x15A93D` `83 7D 08 03` → `83 7D 08 09`
（把 state 与"不可能值"比较，使所有状态都走 `!=3 → !=2 → !=0 → !=1` 一直到 `0x55AF9A` 的放行尾部）。
风险更高：放行尾部可能假定 state==2 的语义，**建议优先用 P1**。

### P2（解除连接数上限，两处必须成对）—— MainLogic.dll

| 站点 | RVA | 文件偏移 | 原始字节 | 补丁字节 | 说明 |
|---|---|---|---|---|---|
| ⑦a 接受判定 | `0x9F526` | `0x9E926` | `0F 8D A6 00 00 00` | `90 90 90 90 90 90` | 接受任务不再跳到拒绝分支（`jge`→NOP，落空即走接受块） |
| ⑦b 拒绝泵 | `0x9E22B` | `0x9D62B` | `75 60` | `EB 74` | 泵里 `count==max` 的 `jnz` 改为无条件 `jmp 0x9E2A7`（接受块），泵不再回状态码 3 |

* **必须成对**：只改 ⑦a 时，若进程已进入"拒绝泵自循环"，仍然拒第 6 台（这正是内存 patch 回读成功却不生效的根因）。[观测+推断]
* 锚点唯一性：`3B91B00000000F8DA6000000` 全文件 1 次；`3B82B00000007560` 全文件 1 次；改后形态均 0 次（可用作 patch/还原判据）。
* 风险：⑦b 为 2 字节等长替换，`EB rel8` 目标 `0x9E233+0x74=0x9E2A7` 恰为接受块首指令 `push 0x78`，不破坏寄存器与 EH 状态（`[ebp-4]` 在 `0x9E2B4` 之后才设置）。

### P3（可选，最强但最脆）直接改 max 字段写入值

RVA `0x9DB4E` `89 88 B0 00 00 00`（`mov [eax+0xB0],ecx`）→ 想写入常量需 10 字节（`C7 80 B0 00 00 00 <imm32>`），会覆盖后续 `0x9DB54 mov edx,[ebp-0x10]`，**破坏构造流程**。若要用此路，需先找 5 字节以上空洞做 trampoline。**不推荐**。

### P4（说明性）桩化 EncryptImpLib 业务导出

`AddTeacherEncryptConnect` 本体是 `void`，把它改成 `xor eax,eax; ret` **不会**让程序"已授权"——Teacher 只依赖回调。因此**桩化导出必须同时让回调保持沉默**（即仍要 P1），或反过来把回调指向"直接给 state=2"。这也是本任务纠正的一个常见误区。

---

## §4 复核用地址换算表

| 模块 | imagebase | 节 | VA | RVA | 文件偏移 |
|---|---|---|---|---|---|
| Teacher.exe | `0x00400000` | .text va=0x1000 raw=0x400 | `0x0055A900` | `0x15A900` | `0x159D00` |
| Teacher.exe | — | — | `0x0058437B` | `0x18437B` | `0x18377B` |
| Teacher.exe | — | — | `0x00584416` | `0x184416` | `0x183816` |
| MainLogic.dll | `0x10000000` | .text va=0x1000 raw=0x400 | `0x1009DB4E` | `0x9DB4E` | `0x9CF4E` |
| MainLogic.dll | — | — | `0x1009F526` | `0x9F526` | `0x9E926` |
| MainLogic.dll | — | — | `0x1009E22B` | `0x9E22B` | `0x9D62B` |

（表格中 Teacher 首行偏移按公式给出，避免与实测混淆；实际写入请以 `RVA-0x1000+0x400` 计算并回读校验。）

---

## §5 残留未知（诚实清单）

1. **`this+0x248` 的写入指令未定位**：MainLogic.dll 中不存在该位移的字面访问，推测为整体结构赋值（`rep movs`）/ 由 MmcImplBase 侧通过指针写入。影响：无法给出"把 5 改成更大值"的第三条 patch 路。
2. **max 的运行期真值未观测**：`max=6` 由"第 6 台被拒 + `cur+1<max`"反推；建议在 `MainLogic.dll+0x9E21E`/`+0x9F520` 下断点读 `[ecx+0xB0]` 与 `[ecx+0xB4]` 一次定案。
3. **回调的发射方未逐条验证**：FUN_0055a900 由 EncryptImpLib 触发（注册点已证），但未在 EncryptImpLib 内定位具体 call 点（前人指出 `FUN_10022230` 为授权状态机，错误码 1/2/3/4，与 state 0..3 疑似存在 1 基偏移）。
4. **"程序即将自动关闭"的动作位置未定位**：Teacher 该函数内只观察到 `EnableWindow(属主,FALSE)` 与本地清理，未见 `ExitProcess`；退出可能由 EncryptImpLib 侧完成。
5. **`0x6E3688` 的真实身份未定**（vtable 转发方法，非 IAT）；`0x6E35E0 → 0x620313` 已确认为 CDuiString 构造。
6. **试用点数默认值 5 未在二进制中定位**：`/NodogPrompt/未插入加密狗…默认可试用%d点/` 存在于 res.config，但**没有任何二进制引用该键**（全样本扫描），故 5 可能来自授权文件/云端许可（`license.os-easy.com`）而非代码常量。
7. 本次未做运行期验证（无 Windows 环境），所有"弹出/退出/禁用"均为静态调用序列 [观测]，其运行表现 [推断]。
