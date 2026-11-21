# 教师端「解除连接数限制」内存 patch 无效 —— 根因分析

- 目标样本：`/opt/dockers/ghidra/ghidra/samples/os-easy/`
  - `MainLogic.dll`  md5 `022b8f1be58b9c02a0d4f0022d038f0f`  sha256 `781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf`（与 `tables.py` 中登记的 md5/size 一致，且为**未 patch 的原始态**：原始锚点在全文件出现 1 次，patch 后形态 0 次）
  - `Teacher.exe`   sha256 `e55c79fd0f0470a6269d22d0fc1c56aee2d01c5bab68a5b697b1b32092b9e143`
- 分析工具：REA / Ghidra 12.1.4（`pe`,`x86`）+ 本地 PE 头解析与 `objdump -Mintel`（用于绕过 Ghidra 对 3.7MB MFC 程序的超长导入）
- 结论分级：**[观测]** = 来自字节/反汇编/导入表的直接事实；**[推断]** = 由观测推得、但缺运行时验证；**[未验证]** = 需要 Windows 上机确认

---

## 0. 一句话结论

**RVA 没写错、字节也真改了；问题是"连接数上限"这个限制在运行时被固化进了一条会自我重排队的拒绝任务链**
（`FUN_1009e1e0` = `CheckConnectedCount` 泵），**而 `MEM_PATCHES` 只改了另一条链上的 `jge`**。
文件 patch 之所以"有效"，是因为它必定伴随教师端重启：重启后拒绝链**从未被建立**，被 patch 掉的 `jge` 让接受链永不走拒绝分支；
内存 patch 作用于一个**已经进入拒绝状态**的进程，此时接受链已经终止、拒绝泵正在自循环，改那 6 个字节对**不再被调度的代码**毫无作用。
补丁文件需要**同时改第二处（拒绝泵的 `jnz`）**，或改完内存后强制重启（但重启会丢掉内存 patch）。

---

## 1. 先排除的三类假设

### 1.1 RVA/锚点写错？—— 排除 [观测]

`MEM_PATCHES['maxconnect']` 的 `rva=652576=0x9F520`。核对：

| 项目 | 值 |
|---|---|
| `.text` 段 | `va=0x1000, rawptr=0x400` → `file_off = rva - 0xC00` |
| RVA 0x9F520 | file offset **0x9E920** |
| 该处字节 | `3b 91 b0 00 00 00 0f 8d a6 00 00 00` = `cmp edx,[ecx+0xB0]` ; `jge +0xA6` |
| 原始锚点 `3b91b0000000 0f8da6000000` 全文件计数 | **1** |
| patch 后形态 `3b91b0000000 909090909090` 计数 | 0（样本是原始态） |

所以 `_mem_patch()` 在 `base+0x9F520` 读到 anchor 完全成立 —— **锚点校验通过是正确行为，不是误判**。
文件 patch 用的也是同一 12 字节锚点（`engine.anchor_status()` 要求 `data.count(anchor)==1`），因此**两者确实改同一处字节**，RVA 假设不成立。

Ghidra 交叉确认：`resolve_containing_procedure(0x1009f520)` → `FUN_1009f230`（`0x1009f230..0x1009f690`，1121 字节），
该处正是函数体内第 `0x2F0` 偏移处的指令（evidence `ev_223844b28a72bf55ed4cb60b84113c4fd5b926aa096e1281cebce1993269b318`）。

### 1.2 MainLogic.dll 被多个进程加载？（lead 线索 3）—— 未发现 [观测，有边界]

扫描样本目录全部 50 个 `.exe` 与 84 个 `.dll`，分别按 **ASCII** 与 **UTF-16LE** 两种编码匹配 `MainLogic.dll` / `MainLogic`：

| 文件 | ASCII 命中 | UTF-16 命中 |
|---|---|---|
| `Teacher.exe` | 0 | 1（`MainLogic.dll`，另含 `GetAttention`/`GetUnique`/`Quit` 等导出名，构成动态解析表） |
| `MainLogic.dll` | 1（自身导出表 DLL 名） | 1 |
| 其余 132 个文件 | 0 | 0 |

补充：`AntiHelper.dll` 的 UTF-16 字符串**只**出现在 `MMPC.exe` 中（见 1.4）。
因此在本样本集内，"MainLogic.dll 被多个 EXE 各加载一份"**不成立**；假定真实安装目录与本样本一致。
**边界**：这只是本目录 + 静态字符串的证据；运行时是否 `LoadLibrary` 出第二份镜像（不同路径/不同名称）无法静态排除。

### 1.3 文件被动态卸载/重载导致内存 patch 被冲掉？—— 证据不支持 [观测]

`Teacher.exe` 的 `LoadLibraryW` 有 9 个调用点、`GetProcAddress` 23 处、`FreeLibrary` 仅 3 处（`0x443735 / 0x4727e7 / 0x5e7984`）。
逐一解析 9 个 `LoadLibraryW` 的目标名字符串，全部是**别的** DLL，没有一处直接加载 MainLogic.dll：

| 调用点 VA | 加载的 DLL | 备注 |
|---|---|---|
| 0x472792 | `user32.dll` | 紧跟 `GetProcAddress("ChangeWindowMessageFilterEx")` + `FreeLibrary`，一次性 API 探测 |
| 0x4513dd | `ntdll.dll` | |
| 0x54a7a5 | `RICHED20.dll` | |
| 0x5a2772 | `LISSClientSDK.dll` | |
| 0x621766 | `msimg32.dll` | |
| 0x60870a | `msftedit.dll` | |
| 0x44e8a2 / 0x6236cb / 0x637a82 | 运行时计算的名称（`push eax` / `push [ebp+8]`） | 通用加载器入口 |

而 53 处 `MainLogic.dll` 名称引用全部走 `0x44b8c0`（`this+0x770` 的 map 查找，单例表 `0x740940`）——**导出函数指针带缓存**，
即 MainLogic 属于"首次使用时加载并常驻"（对应的 `LoadLibraryW` 就在上面那三个"计算名"站点之一）。
因此"卸载重载把 code page 冲回原样"缺少证据（仍列为低概率未验证项）。

### 1.4 AntiHelper.dll 是否做代码页校验/回写？—— 排除 [观测]

`AntiHelper.dll` 导入表（evidence `inspect_pe_imports`）：`KERNEL32`（`LoadLibraryW/GetProcAddress/FreeLibrary/GetModuleFileNameW/DeviceIoControl/QueryDosDeviceW/CreateFileA/IsDebuggerPresent/TerminateProcess/GetCurrentProcessId`）、
`ADVAPI32`（`OpenSCManagerW/OpenServiceW/CreateServiceW/StartServiceW/ControlService/QueryServiceStatusEx/RegSetValueExW`）、`FLTLIB`（`FilterConnectCommunicationPort/FilterSendMessage`）。

- **没有** `ReadProcessMemory` / `WriteProcessMemory` / `VirtualProtectEx` / `OpenProcess` / `CreateToolhelp32Snapshot` / `Module32*`
  → 它**在技术上无法**读写别的进程镜像、也无法改代码页保护，**不可能把 Teacher.exe 里的 MainLogic.dll 写回原样**。
- 它具备的是"进程/服务看门狗"能力：`TerminateProcess` + `CreateServiceW/ControlService` + 文件过滤（minifilter）通信。
  → 它能做的破坏是**杀掉/重启 Teacher.exe**（效果等价于"内存 patch 丢失"）。是否真的会这样做，**未验证**（需要 Windows 上机看服务行为）。
- 且它只被 `MMPC.exe` 加载，与 Teacher.exe 是不同进程。

`MainLogic.dll` 自身也**没有** `VirtualProtect`/`WriteProcessMemory`/`ReadProcessMemory`/`Module32Next` 导入（只有 `OpenProcess`+`CreateToolhelp32Snapshot`+`IsDebuggerPresent`，用于进程列举/反调试），
`Teacher.exe` 也没有 `VirtualProtect` 导入。→ **"自身校验线程把代码页写回"缺乏能力基础**。

---

## 2. 补丁点语义：这条 `jge` 到底在判什么 [观测]

### 2.1 反汇编（`FUN_1009f230`，节选自 `procedure_assembly`）

```asm
0x1009f4ed: MOV EAX, [EBP-0x8c]        ; this = NodeManager*
0x1009f4f3: MOV ECX, [EAX+0xb4]        ; m_nCurConnectsOnline (当前在线数)
0x1009f4f9: ADD ECX, 1
0x1009f4fc: MOV [EBP-0x94], ECX
0x1009f502: MOV EDX, [EBP-0x8c]
0x1009f508: MOV EAX, [EBP-0x94]
0x1009f50e: MOV [EDX+0xb4], EAX        ; 先自增并写回
0x1009f514: MOV ECX, [EBP-0x8c]
0x1009f51a: MOV EDX, [EBP-0x94]
0x1009f520: CMP EDX, [ECX+0xb0]        ; ★ patch 点：cur+1  vs  max（授权点数）
0x1009f526: JGE 0x1009f5d2             ; ★ 6 字节，被 NOP 掉的那条
0x1009f52c: ...  创建 node(0x78) → 线程池派发 FUN_1009f230（接受链继续）
0x1009f5d2: MOV [EBP-0x54], 3 ; FUN_1001ab30 → FUN_1009cd30 → 投递 +0xb8 队列
0x1009f622: PUSH 0x1009e1e0 ; FUN_1002fc00 → FUN_1009d2d0(+0xb8)   ; ★ 派发"拒绝泵"
```

对应伪代码（`procedure_pseudo_code`）：

```c
local_98 = *(int *)((int)local_90 + 0xb4) + 1;
*(int *)((int)local_90 + 0xb4) = local_98;              // 先自增
if (local_98 < *(int *)((int)local_90 + 0xb0)) {        // 接受
    ...
    pvVar2 = FUN_1009d3d0(local_114, FUN_1009f230, local_90, local_a0, ...); // 自我续链
    FUN_1009d250(...);
} else {                                                // 拒绝
    local_b0 = 3; piVar3 = FUN_1001ab30(local_100,&local_b0);
    FUN_1009cd30((undefined8 *)piVar3);
    FUN_100a0100(local_f0);
    pvVar2 = FUN_1002fc00(local_108, FUN_1009e1e0, local_90, ...);  // 交给拒绝泵
}
```

日志串可作交叉验证：`"NodeManager accept:%s "`、`"NodeManager m_nCurConnectsOnline:%d, max:%d "`
（`0x101564c8` / `0x101564e8`），印证 `+0xB0 = max`、`+0xB4 = 当前在线数`。

### 2.2 接受链的起点与"max"来源

| 事实 | 证据 |
|---|---|
| `FUN_1009dac0` 是 NodeManager 构造/初始化：`*(this+0xB0)=param_3`（max）、`*(this+0xB4)=0`，随后派发一次 `FUN_1009f230` | 伪代码 + 字节 `push 0x1009f230` 出现在 `0x1009dc3c` |
| 构造点唯一：`FUN_100712d0(0x100712d0)`，形如消息处理器（`param_1 == 0x232C` 分支），max = `*(config+0x248)`（`FUN_10060960(x)=x+0x150` 后解引用） | 伪代码 |
| 该文件里 NodeManager 有 **3 个实例**（`local_70+0x30/0x34/0x38`），按消息/角色创建 | 伪代码 |
| `FUN_1009f230` / `FUN_1009e1e0` 都**没有直接 call 调用者**（只经线程池函数指针派发） | `procedure_callers` 返回空 + `relation_discovery: unknown` |
| 派发点（`push <addr>` 立即数扫描）：`FUN_1009f230` ← `0x1009dc3c`(构造)、`0x1009e306`(泵)、`0x1009f5a9`(自身续链)；`FUN_1009e1e0` ← `0x1009e26e`(自身)、`0x1009f622`(`FUN_1009f230` 的拒绝分支) | `search_bytes` |

**语义**：接受条件 `cur+1 < max`（严格小于 → 实际可接 `max-1` 台）。这与"无狗 5 台"的 `max=5` 存在 1 台的口径差异，
说明 `max` 很可能已是"点数+1"，或首台连接不走此路径 —— 见 §5 未验证项。

---

## 3. 真正的根因：第二处判定在"拒绝泵" `FUN_1009e1e0` 里 [观测 + 推断]

### 3.1 泵的代码（`FUN_1009e1e0` = `CheckConnectedCount`）

```asm
0x1009e21f: MOV ECX,[EBP-0x2c]
0x1009e222: MOV EDX,[EBP-0x2c]
0x1009e225: MOV EAX,[ECX+0xb4]        ; count
0x1009e22b: CMP EAX,[EDX+0xb0]        ; ★ 第二处判定 #1: count == max ?
0x1009e231: JNZ 0x1009e293            ; ★ 字节 75 60（2 字节短跳）
0x1009e233: MOV [EBP-0x3c],3 ; FUN_1001ab30 → FUN_1009cd30 ; 投递 +0xB8
0x1009e26e: PUSH 0x1009e1e0 ; FUN_1009d2d0(+0xB8)   ; ★ 泵把"自己"重新排队 —— 无限拒绝循环
0x1009e28e: JMP 0x1009e324            ; 返回
0x1009e293: MOV EAX,[ECX+0xb4]
0x1009e29f: CMP EAX,[EDX+0xb0]        ; 第二处判定 #2: count < max ?
0x1009e2a5: JGE 0x1009e324            ; 字节 7D 7D（count >= max 就不接受）
0x1009e2a7: ... 创建 node → 派发 FUN_1009f230（重启接受链）
```

伪代码：

```c
void FUN_1009e1e0(int *param_1) {
  if (FUN_1000c130(param_1)) { /* log "CheckConnectedCount err:%s" */ }
  else if (*(int*)((int)local_30 + 0xb4) == *(int*)((int)local_30 + 0xb0)) {   // count == max
      local_40 = 3; ... FUN_1001ab30 ... FUN_1009cd30 ...                     // 构造状态码 3 的拒绝响应
      pvVar3 = FUN_1002fc00(local_70, FUN_1009e1e0, local_30, ...);           // ★ 重新排队自己
      FUN_1009d2d0((void*)((int)local_30 + 0xb8), pvVar3);
  }
  else if (*(int*)((int)local_30 + 0xb4) < *(int*)((int)local_30 + 0xb0)) {    // count < max
      ... FUN_1009d3d0(local_7c, FUN_1009f230, local_30, local_38, ...);       // 重启接受链
  }
  /* count > max：什么都不做，链自然死亡 */
}
```

两处拒绝（`FUN_1009f230` 的 else 分支、`FUN_1009e1e0` 的 `count==max` 分支）构造的是**同一套**响应：
`local=3` → `FUN_1001ab30` → `FUN_1009cd30` → 投递到 `this+0xB8` 异步队列。

### 3.2 状态机推演（这是"文件有效/内存无效"的真正分野）

| 时刻 | 事件 | 链状态 |
|---|---|---|
| 启动/建班 | `FUN_1009dac0` 派发 1 个 `FUN_1009f230` | 接受链 **存活**，泵 **未建立** |
| 每接入 1 台 | `count+1 < max` → 自我续链 | 接受链继续存活 |
| 第 max 台之后再来连接 | `cur+1 >= max` → 发状态码 3 + **派发泵**，且**不再自我续链** | 接受链 **终止**；泵 **建立** |
| 泵运行 | `count == max` → 发状态码 3 + **把自己重新排队** | 泵 **永久自循环**（拒绝一切后来者，且拒绝不改变 count） |
| 学生掉线使 `count < max` | 泵走 `< max` 分支 → 派发接受任务 | 接受链被**重启**（泵自身结束） |

**所以"上限"不是一个数值判断，而是一个被固化的运行时状态**（一条活着的拒绝泵 + 一条死掉的接受链）。

于是：

- **文件 patch（有效）**：必须是"关掉教师端 → 改文件 → 启动"。进程重启后链从头建立；因为 `jge` 已被 NOP，
  接受分支永不走到 `else`，**泵永远不被建立**，于是无论来多少台都直接接受。✅ 与观察一致。
- **内存 patch（无效）**：用户是在教师端已运行、且**通常已经有满员连接**（`count == max`，接受链已死、泵已在自循环）的状态下打的补丁。
  此时：
  1. 被改的那条 `jge` 属于**已经不会再被调度**的接受任务（它把自己换成了泵就结束了）；
  2. 真正在决定"拒绝"的是泵里的 `CMP EAX,[EDX+0xB0] / JNZ`，而 `MEM_PATCHES` 里**没有这一条**；
  3. 泵每轮都重新排队自己，于是"第 6 台起被拒"稳定复现，且**字节回读校验当然是通过的**（改的确实是那 6 个字节）。
  ✅ 与"写入成功但不生效"的现象完全一致。

补一句自洽性检查：如果内存 patch 是在**一台学生机都没连**、且补丁后**没有先触发过拒绝**的情况下打的，理论上应当立即生效
——这与"现象依赖打补丁的时机"是同一结论的两面，也解释了为什么这个 bug 显得"时灵时不灵"。

---

## 4. 修正方案

### 方案 A（推荐）：内存 patch 增补第二处判定 —— 5 分钟可落地

保持第 ① 条不变（让接受任务无条件接受），**新增第 ② 条**：把泵的 `count==max` 拒绝分支改成**无条件跳进接受分支**。

```python
# 追加到 oseasy_toolkit/patch/tables.py 的 MEM_PATCHES（与现有条目同格式）
{'key': 'maxconnect_pump', 'num': '⑦b', 'group': 'tch',
 'btn': '⑦b 连接数-拒绝泵(MainLogic)',
 'title': '解除连接数上限（第二处：CheckConnectedCount 拒绝泵）',
 'proc': 'Teacher.exe', 'module': 'MainLogic.dll',
 'rva': 0x9E22B,
 'anchor': bytes.fromhex("3b82b00000007560"),   # cmp eax,[edx+0xB0] ; jnz +0x60
 'anchor_off': 6,
 'orig': bytes.fromhex("7560"),                  # jnz +0x60  → 0x1009e293（进入拒绝块）
 'new':  bytes.fromhex("eb74"),                  # jmp +0x74  → 0x1009e2a7（直接进入接受块）
 'label': 'MainLogic CheckConnectedCount 拒绝分支',
 'effect': '拒绝泵不再回状态码 3，而是直接派发接受任务；配合 ⑦ 即可突破上限',
 'miss': '教师端未运行？',
 'note': '教师端/系统重启后 patch 丢失；需持久请用「文件 Patch」第 ① 项'},
```

字节推导（已在本机核对）：

| 站点 | RVA | 文件偏移 | 原始字节 | 补丁后 | 说明 |
|---|---|---|---|---|---|
| ① 现有 | 0x9F520 | 0x9E920 | `3b 91 b0 00 00 00` `0f 8d a6 00 00 00` | 后 6 字节 → `90*6` | 接受任务不再走拒绝分支 |
| ② 新增 | 0x9E22B | 0x9D62B | `3b 82 b0 00 00 00` `75 60` | `75 60` → `eb 74` | 泵的 `jnz` 改为无条件 `jmp` 到 `0x1009e2a7`（接受块） |

- 锚点唯一性：`3b82b00000007560` 全文件 **1 次**；`3b82b0000000eb74`（已 patch 形态）0 次 → 与 `engine.anchor_status()` 的唯一性要求兼容，可用于文件 patch 与还原。
- 目标地址核算：`EB rel8` 从 `0x1009e233` 起算，`0x1009e233 + 0x74 = 0x1009e2a7` = 接受块首指令 `PUSH 0x78`。跳转只跳过一条比较，不破坏任何寄存器/EH 状态（`-0x4` 的 C++ EH 状态在 0x1009e2b4 处才设置）。
- 因为 `new` 与 `orig` **等长（2 字节）**，现有 `_mem_patch()`（要求 `new`/`orig` 在锚点内等长替换）**无需改代码**，只加一行表项。

### 方案 B（不推荐，仅作解释）：内存 patch 后强制重启教师端

重启会重建链，patched `jge` 使泵永不建立 → 行为与文件 patch 相同。但**重启会丢弃内存 patch**，
所以它只在"同时已做文件 patch"时才有意义；作为纯内存方案自相矛盾。

### 方案 C（可选，最稳但成本高）：直接改对象字段

把每个 NodeManager 实例的 `+0xB0`（max）改成很大的值，则两条链的判定都自然放行。
代价：需要枚举 `Teacher.exe` 中 ≥3 个 NodeManager 实例（本文件确认有 3 个：`0x30/0x34/0x38` 三个字段），
定位方式只能用内存扫描（`count==max` 且 `max` 为点数+1 的对象）→ 脆弱、易误伤，**不推荐**。

### 方案 D（建议顺手做）：把所有加载该模块的进程都打一遍

`memory._find_pid_by_name()` 目前**只返回第一个匹配 PID**（`memory.py:263-289`），
`mem_patch_full()` 也只对一个 PID 下手。
虽然本次静态证据显示只有 `Teacher.exe` 加载该模块（§1.2），但：
- 教师端确实可能被 AntiHelper/服务拉起多实例（§1.4 未验证项）；
- 现有实现遇到多实例时属于"静默只改一个"，正好会造成"回读通过但无效"的同类故障。

建议把 `_find_pid_by_name` 改为返回 PID 列表，`mem_patch_full` 对每个 PID 依次 patch 并汇总结果（日志里打印命中进程数），
这样即使真实环境存在第二实例也能覆盖，属于低成本高收益的健壮性修复。

### 方案 E（治本）：文件 patch 也补第二点？

不需要。文件 patch 之后泵永不被建立（见 §3.2），保留单点即可；但若为了"文件/内存语义一致"，也可以把 ② 一并写入文件 patch 表（字节已核对可用）。

---

## 5. 未验证 / 开放问题（请勿当作结论）

1. **"无狗 5 台" 与 `max-1` 的口径差**：代码接受条件是 `cur+1 < max`，若 `max=5` 只能接 4 台。观察到"第 6 台被拒"说明 `max` 实际为 6（或点数+1，或首台不经此路径）。**未验证**：需要在 Windows 上读到某次会话的 `max` 与拒绝日志 `"NodeManager m_nCurConnectsOnline:%d, max:%d"`。
2. **AntiHelper 是否会杀/重启 `Teacher.exe`**：它有 `TerminateProcess` + 服务控制 + minifilter，能力上可以；是否实际这么做**未验证**。若会，则任何内存 patch 都会被"进程重启"抹掉，这会把本 bug 变成必然复现。
3. **Teacher.exe 是否存在第二个同名实例**（GUI + 会话进程）：静态无法判断；方案 D 可覆盖。
4. **运行时确认"泵被建立"**：本报告的状态机是由控制流推出的**推断**；建议在 Windows 上用调试器在 `MainLogic.dll+0x9E1E0` 下断点，观察第 6 台连接时是否会命中、`[this+0xB4]` 与 `[this+0xB0]` 的取值，即可一次性证实/推翻。
5. 三个 NodeManager 实例分别服务哪种连接（教师/学生/考试）**未验证**。

---

## 6. 复核清单（可逐条复现）

```bash
# 1) 锚点唯一性 + 文件偏移（无需反汇编器）
python3 - <<'PY'
d=open("/opt/dockers/ghidra/ghidra/samples/os-easy/MainLogic.dll","rb").read()
a1=bytes.fromhex("3b91b00000000f8da6000000")   # 站点①（已有）
a2=bytes.fromhex("3b82b00000007560")           # 站点②（新增）
print("①", d.count(a1), "off", hex(d.find(a1)), "rva", hex(0x1000+d.find(a1)-0x400))
print("②", d.count(a2), "off", hex(d.find(a2)), "rva", hex(0x1000+d.find(a2)-0x400))
PY

# 2) 反汇编（Ghidra 里用 procedure_assembly；本机可用 objdump 复核 RVA→VA=imgbase+rva）
objdump -d -Mintel --start-address=0x1009f500 --stop-address=0x1009f540 MainLogic.dll
objdump -d -Mintel --start-address=0x1009e215 --stop-address=0x1009e2b0 MainLogic.dll
```

REA 侧对应证据（同一 `MainLogic.dll` sha256 `781bd087…e60cf`）：
- `resolve_containing_procedure(0x1009f520)` → `FUN_1009f230`，`ev_223844b2…b318`
- `procedure_pseudo_code/assembly(0x1009f230)`、`(0x1009e1e0)`、`(0x1009dac0)`、`(0x100712d0)`
- `search_bytes("3B ?? B0 00 00 00")` → 命中 3 处：`0x1009e22b`、`0x1009e29f`（均在 `FUN_1009e1e0`）、`0x1009f520`（`FUN_1009f230`）
- `search_bytes("68 E0 E1 09 10" / "68 30 F2 09 10")` → 派发点（见 §2.2）
- `inspect_native_exports(MainLogic.dll)`（`ev_8eb5a07b…4f79`）：`GetAttention/GetUnique/Quit…` 与 Teacher.exe 的解析表一致
- `inspect_pe_imports(Teacher.exe)`（`ev_0c150c68…c672`）、`inspect_pe_imports(AntiHelper.dll)`、`inspect_pe_imports(MainLogic.dll)`
- `procedure_callers(0x1009f230)`（`ev_f30eff02…2bb3`）：空，且 `discovery.callers.status = unknown`（线程池派发，非直接 call）

---

## 7. 给工具/文档的最小改动建议（不改代码，只列清单）

1. `tables.MEM_PATCHES` 增加 `maxconnect_pump`（方案 A 的条目），并在 UI/CLI 上把 ⑦ 与 ⑦b 作为"成对应用"。
2. `memory._find_pid_by_name` → 返回列表；`mem_patch_full` 逐 PID 应用（方案 D）。
3. README「内存 patch（运行时）」小节补一条注意事项：
   > 涉及"连接数/在线状态"的补丁属于**状态型**限制：若打补丁时已经触发过拒绝，进程内可能残留自循环的拒绝任务，
   > 仅改接受分支不生效；请成对应用 ⑦+⑦b，或改为文件 patch 后重启教师端。
