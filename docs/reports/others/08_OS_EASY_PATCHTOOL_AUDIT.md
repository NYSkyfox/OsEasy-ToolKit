# OsEasyPatchTool.py v1.4 —— 全部 Patch 点核对报告

> 核对对象（两个版本）：
> - **旧版**：`OsEasyPatchTool.py` 118,582 B，SHA-256 `5d20e6a1…40258`，2,724 行 —— 全量核对（§1–§7）
> - **新版**：`OsEasyPatchTool.py` 124,828 B，SHA-256 `a220d668…ec67`，2,785 行 —— 增量核对（**§8**，仅分析改动部分）
> 核对方法：以工具自身的数据结构（`SOLUTIONS` / `MEM_PATCHES` / `MMPC_FILE` / `EXTRA_TARGETS`）为输入，逐条在**真实样本二进制**上做字节级定位 + 反编译语义比对 + 驱动二进制常量核验
> 样本来源：`samples/os-easy/`（与工具内置 MD5/大小的完全匹配版本）
> 反编译数据：工作区既有 `outputs/{teacher,student,mainlogic,studentlogic,mmpc,multiclient}/`（前期 REA 全量反编译）

> **新版增量结论见 §8**：新增 ⑰ 定位正确；另发现「假截图 shellcode 重写」含 2 个致命 bug + 1 个回归，已给出修复版。

---

## §0 核对结论摘要

**共核对 23 个 patch 点 + 2 个运行时解锁功能。**

| 结论分类 | 数量 | 说明 |
|---|---|---|
| ✅ **机械校验 + 语义均正确**（静态） | 20 | 定位精确、字节匹配、语义链路完整 |
| ⚠️ **机械正确但语义存疑/有副作用** | 3 | 能 patch 成功，但可能被旁路或有副作用 |
| ❌ **实测无效** | 2 | `⑬`（旁路壳）+ `⑯`（改的是不参与决策的字段），均已给出修正方案 |
| 🔶 **依赖运行时环境，静态不可完全判定** | 2 | USB/网络解锁依赖驱动加载，常量已实证 |

**一句话结论**：

> 工具的 patch **定位精度是可靠的**（23 个点全部精确命中，无一条因“版本不符/锚点失效”而失败），
> 内置 MD5/大小校验与样本完全匹配。**问题集中在“patch 点选错层级”**：
> `⑬ 禁用屏幕广播` 与 `⑯ 屏幕广播统一窗口化` 经**用户实测均无效** ——
> 前者 patch 在不在广播主链上的 4 行转调壳，后者改的字段（`this+0x34`）不参与决策（决策读 `this+0x54`）。
> **§6.5 已给出两条的重新设计修正方案**（按用户澄清的语义）：
> - **⑬** → patch 广播宿主进程 WinMain `FUN_0042fac0`（VA `0x42FAC0`），根源阻断显示/锁键鼠/切桌面三条链路；
> - **⑯** → patch `dmt_screen_open` 类型分派（VA `0x41A435`），让全屏/矩形广播全部落入窗口分支。
>
> 另有 2 条（`⑥`/`⑫` MMPC）patch 在薄壳上，存在被旁路的可能，待实测。

---

## §1 核对方法

### 1.1 三层验证

| 层 | 方法 | 覆盖 |
|---|---|---|
| **L1 文件身份** | 计算样本 MD5 + 大小，比对工具内置 `md5`/`size` 字段 | 全部 6 个目标文件 |
| **L2 定位精度** | 按工具自身的 `loc_type`（anchor/offset/va）解析文件偏移，读取实际字节比对 `orig` | 全部 23 个 patch 点 |
| **L3 语义正确性** | 在工作区既有反编译数据中定位目标函数，读伪代码判断“改动是否真能达成声称效果” | 核心条目逐条人工判读 |

### 1.2 关键注意点：`offset` 是**文件偏移**而非 RVA

这是本工具最容易误读的地方，也是核对中一度产生假警报的原因：

```python
# tool.py:1424 _point_offset()
if lt == "offset":
    return pt["offset"], ""      # 直接当作文件偏移使用，不做 RVA 换算
```

以 MultiClient 为例（`.text`: 文件 `0x400` = RVA `0x1000`，差 `0xC00`）：

| 工具字段 | 文件偏移 | 实际字节 | 对应 RVA | 含义 |
|---|---|---|---|---|
| `mc_behavior` offset=`0x18BA0` | `0x18BA0` | `55 8b ec 6a ff 68 08 f0` | `0x197A0` | `FUN_004197a0` 入口 ✅ |
| `mc_keyblock` offset=`0x1A210` | `0x1A210` | `55 8b ec 6a ff 68 c6 f7` | `0x1AE10` | 与 `MEM_PATCHES ⑮` 的 RVA `0x1AE10` **同址** ✅ |

> **结论**：`0x1A210`(offset) 与 `0x1AE10`(RVA) 指同一个函数，二者不矛盾。工具内部一致，无 bug。

---

## §2 逐条核对结果

### 2.1 文件 Patch（`SOLUTIONS` + `MMPC_FILE`）—— 4 条

| # | 名称 | 目标 | MD5 | 锚点唯一 | 语义核对 | 结论 |
|---|---|---|---|---|---|---|
| 1 | 解除学生机连接数上限 | `MainLogic.dll` | ✅ `022b8f1b…` | ✅ 1 次 | **正确** | ✅ |
| 2 | 消除“未找到加密狗”弹窗 | `Teacher.exe` | ✅ `7b999b97…` | ✅ 1 次 | **正确（有副作用）** | ⚠️ |
| 3 | 学生端退出密码恒通过 | `Student.exe` | ✅ `326a77ed…` | ✅ 1 次 | **正确** | ✅ |
| 4 | MMPC 行为管控（⑫） | `MMPC.exe` | ✅ `4ea4493c…` | ✅ 1 次（14B 锚点） | **正确（薄壳）** | ⚠️ |

#### ① `max_connect` —— ✅ 语义正确

**定位**：锚点 `3b91b00000000f8da6000000` 唯一命中，文件偏移 `0x9E926`，`.text` 段 VA `0x9F526`。
**patch**：`0f8da6000000`（`jge +0xA6`）→ `909090909090`（6×NOP）。

**语义验证**（`outputs/mainlogic` `FUN_1009f230`）：

```c
local_98 = *(int *)((int)local_90 + 0xb4) + 1;   // 当前连接数 +1
*(int *)((int)local_90 + 0xb4) = local_98;
if (local_98 < *(int *)((int)local_90 + 0xb0)) { // cur < max
    ... 创建节点、加入管理（接受连接）
}
else {
    FUN_1009cd30(...);                           // 拒绝路径
}
```

日志字符串 `NodeManager m_nCurConnectsOnline:%d, max:%d` 证实字段语义：`+0xB4`=当前连接数，`+0xB0`=授权上限。

**判定**：`cmp edx,[ecx+0xb0]; jge +0xA6` 中的 `jge`（cur ≥ max）原本跳向**拒绝分支**。NOP 掉后执行流**落入接受分支** —— 连接数上限被解除。**patch 语义完全正确**，且直接命中“无狗最多 5 台”的根因。

---

#### ② `nodog_dialog` —— ⚠️ 有效但有副作用

**定位**：锚点 `558bec6aff687f18` 唯一命中（`FUN_0055a900` 入口 + SEH push），文件偏移 `0x159D00`。
**patch**：`558bec`（`push ebp; mov ebp,esp`）→ `31c0c3`（`xor eax,eax; ret`）。

**语义验证**（`outputs/teacher` `FUN_0055a900`）：该函数是**按 `param_1` 分支的弹窗分发器**，返回类型 `void`：

| `param_1` | 行为 |
|---|---|
| `3` | 创建 `DogInvalid`（狗无效）窗口 → `ShowModal` |
| `0` | 创建 `NotFoundDog`（未找到狗）窗口 → `ShowModal` |
| `1` | 条件性创建 `Tip` 窗口（`FUN_00419280()==0` 时） |
| `2` | **不弹窗**，仅执行 `FUN_00450270` / `FUN_00582700` / `FUN_00582730` |

**调用方式**：唯一注册点为 `FUN_005839e0`，通过 `pcStack_a38 = local_820(function ptr)` 注册为**回调**，由 `FUN_00532160` 驱动，非直接调用。

**判定**：
- ✅ **对“消除弹窗”目标有效**：函数返回 `void`，改 `xor eax,eax; ret` 不会破坏返回值契约，所有弹窗分支被跳过。
- ⚠️ **副作用**：`param_1 == 2` 分支内的**三个动作调用也被一并跳过**（该分支本不弹窗）。这些调用是否承担必要的初始化/状态同步，静态无法确定 —— 属**待运行时验证**项。
- 工具描述“仅消除弹窗表象，不解除点数限制”是**准确且诚实**的。

---

#### ③ `stu_exit_pwd` —— ✅ 语义正确

**定位**：锚点 `558bec6aff681caf5600` 唯一命中，文件偏移 `0xB4860`（`FUN_004b5460`）。
**patch**：`558bec6aff68`（6 B 序言）→ `b801000000c3`（`mov eax,1; ret`）。

**语义验证**（`outputs/student`）：

`FUN_004b5460` 的 Ghidra 伪代码签名显示为 `void`，但**调用方明确使用其返回值**：

```c
// FUN_004b5670（唯一调用者）
cVar2 = FUN_004b5460();
if (cVar2 == '\0') {
    ... 创建 Tip 窗口弹 "WrongPassword" ...     // 密码错
}
else {
    ... KillTimer + Close(2) ...                // 真正退出
}
```

**判定**：返回值语义是 **非 0 = 密码正确 → 允许退出**。改成 `mov eax,1; ret` 后 `cVar2=1`，走 else 分支真正退出。**语义完全正确**。

> Ghidra 因缺少原型信息把返回类型推断为 `void`，这是本次核对中唯一需要“越过反编译器表象”才能判对的地方。

---

#### ④ MMPC 行为管控（`MMPC_FILE` ⑫）—— ⚠️ 有效但为薄壳

**定位**：14 B 锚点 `558bec51894dfc8b450850e8d068` 唯一命中，文件偏移 `0x1AD60`（RVA `0x1B960`）。
**patch**：`558bec` → `31c0c3`。

**语义验证**（`outputs/mmpc`）：`FUN_0041b960` 是**极薄的转发器**，仅 156 字节伪代码：

```c
void __thiscall FUN_0041b960(void *this, undefined4 param_1) {
  undefined4 uVar1 = _Unfancy<>(param_1);   // 空转换
  _ApplyX<>(this, uVar1);                    // → FUN_0041b990 → FUN_004558d0 (10.8KB 真正的应用器)
}
```

**调用链唯一性核查**：
- `FUN_0041b960` ← `FUN_004130a0`（唯一调用者）
- `FUN_004130a0` ← `FUN_00415720`、`FUN_00415840`（命令列表遍历器）+ 2 个 SEH `Unwind` 函数（异常展开路径，非业务旁路）
- ✅ 正常路径无旁路

**判定**：
- ✅ **对“切断教师端管控指令下发”有效**：整条 `b960 → ApplyX → b990 → 4558d0` 管道被断在第一环，无业务旁路。
- ⚠️ **风险**：`FUN_004130a0` 是**通用命令应用器**（带 `param_1[2]` 长度校验），`FUN_0041b960` 收到的是 `this` 指向的**不同命令对象**。若 MMPC 尚有其他不经 `FUN_004130a0` 的管控下发路径（本次未穷举全部 4,434 个函数），patch 会被绕过。**建议运行时实测：下发断网/USB 指令，观察是否生效。**
- 工具自己加的注释（“11B 锚点全文件出现 56 次，会命中无关函数”）说明作者已意识到风险并改用 14 B 锚点 —— **处理是正确的**。

---

### 2.2 内存 Patch（`MEM_PATCHES`）—— 9 条

全部 9 条的 **RVA 与锚点字节在样本中 100% 精确命中**（`anchor==bytes@RVA ? True`）。逐条语义判定：

| # | 名称 | 目标 @ RVA | 锚点唯一性 | 语义 | 结论 |
|---|---|---|---|---|---|
| ⑥ | 禁用行为管控 | `MMPC.exe @0x1B960` | ⚠️ 56 次 | 同 §2.1④ | ⚠️ |
| ⑦ | 解除连接数限制 | `MainLogic.dll @0x9F520` | ✅ 1 次 | 同 §2.1① | ✅ |
| ⑧ | 退出密码恒通过 | `Student.exe @0xB5460` | ✅ 1 次 | 同 §2.1③ | ✅ |
| ⑨ | 拦截远程关机/重启 | `Student.exe @0xA9660` | ❌ 6019 次（3 B 锚点） | **正确**（见下） | ✅ |
| ⑩ | 停止截屏发送 | `StudentLogic.dll @0x7D650` | ❌ 12333 次（3 B 锚点） | **正确**（见下） | ✅ |
| ⑬ | 禁用屏幕广播 | `MultiClient.exe @0x2F970` | ✅ 1 次 | **薄壳，可能被旁路** | ⚠️ |
| ⑭ | 不锁键盘 | `StudentLogic.dll @0x74810` | ✅ 1 次（40 B 锚点） | 正确 | ✅ |
| ⑮ | 不锁鼠标 | `MultiClient.exe @0x1AE10` | ✅ 1 次（36 B 锚点） | **正确** | ✅ |
| ⑯ | 屏幕广播统一窗口化 | `MultiClient.exe @0x2BD8B` | ✅ 1 次 | **❌ 改错参数** | ❌ |

> **关于 ⑨/⑩ 的锚点非唯一**：内存 patch 用 **RVA 定位**（`base + rva`），锚点仅作**校验**用途。因此“锚点出现 6019/12333 次”**不影响工作**——只是失去“唯一定位”的额外保障。这是设计取舍，非 bug。

---

#### ⑨ 拦截远程关机/重启 —— ✅ 语义正确（一函数封两动作）

**RVA `0xA9660`** → `FUN_004a9660(char param_1)`：

```c
GetVersionExW(&local_12c);
if (BVar1 != 0 && local_12c.dwPlatformId == 2) {          // VER_PLATFORM_WIN32_NT
  OpenProcessToken(GetCurrentProcess(), 0x28, &hToken);
  LookupPrivilegeValueW(NULL, L"SeShutdownPrivilege", ...);
  AdjustTokenPrivileges(hToken, 0, ...);                   // 取得关机特权
  if (param_1 == '\0') ExitWindowsEx(6, 0);               // 0x6 = EWX_REBOOT|EWX_FORCE  → 重启
  else                  ExitWindowsEx(0xd, 0);             // 0xD = EWX_POWEROFF|EWX_FORCE|EWX_SHUTDOWN → 关机
}
```

**判定**：一个函数内 `param_1` 分支同时覆盖**重启(6)** 与 **关机(0xD)**，patch 入口后两个动作全部失效。
工具描述“一个点封两个动作”**完全准确**。✅

---

#### ⑩ 停止截屏发送 —— ✅ 语义正确

**RVA `0x7D650`** → `FUN_1007d650`（3 KB 截屏流水线）：

```c
iVar1 = FUN_10072ff0(...);                 // 前置检查
if (iVar1 != 0) {
  FUN_1008cb70();                          // ← 抓屏（BitBlt，即 E9 假截图要替换的函数）
  av_frame_alloc(); avpicture_fill(...);   // FFmpeg 帧缓冲
  sws_getContext(...);                     // 像素格式转换上下文
  sws_scale(...);                          // 缩放转换
  FUN_1020ebf1(...);                       // 分配发送缓冲
  ... 填充头(local_60=0x36 字节头) ...
}
```

**判定**：patch 入口后整条“抓屏 → 格式转换 → 缓冲分配 → 发送”链路被切断，**“停止截屏发送”成立**。✅
且 `FUN_1008cb70` 正是 E9 `screencap_fake` 要替换的抓屏函数 —— 两者设计自洽。

---

#### ⑬ 禁用屏幕广播 —— ❌ **实测无效；修正方案已按「根源阻断」重新设计**

> **用户实测（2026-11-05）：无效。**

**广播链路的行为差异（用户提供的关键语义）**：

| 广播类型 | 显示画面 | 锁键鼠 | 切安全桌面 |
|---|---|---|---|
| **全屏广播** | ✅ | ✅ **锁** | ✅ **切** |
| **窗口化广播** | ✅ | ❌ 不锁 | ❌ 不切 |

**「禁用屏幕广播」的正确语义（用户明确要求）**：
> 从**根源**禁止整个屏幕广播链路 —— 不论全屏还是窗口化，都**不再展示**、
> 都**不锁键鼠**、都**不切安全桌面**。

##### 原工具方案为何无效

工具 patch 的是 `FUN_0042f970`（RVA `0x2F970`，仅 4 行的零参数启动壳）：

```c
void FUN_0042f970(int param_1) { FUN_0042b3d0((int *)(param_1 + 0x3c)); }
```

**汇编级调用关系核查**（决定性证据）：

| 函数 | 作用 | `call` 指令级引用 |
|---|---|---|
| `FUN_0042f970`（**工具 patch 点**） | 转调壳 | 无任何 `call` 指向它 |
| `FUN_0042b3d0` | 广播桌面检查轮询 | 由 `FUN_0042f970` 等调用 |
| `FUN_0041a3b0` = `dmt_screen_open` | **开广播窗口 + 锁键鼠 + 切桌面** | 9 处引用，含 `FUN_0042b8c0` |
| `FUN_0041ad20` = `dmt_screen_close` | 关广播窗口 | `FUN_0042b8c0` |

工具 patch 的 `FUN_0042f970` **不在广播主链上**，改它不影响任何广播行为。

##### ✅ 修正方案：patch 广播宿主进程的 WinMain 入口

**关键发现**：广播宿主是一个**独立进程**——`MultiClient.exe` 自身在命令行有 3 个参数时，
进入 `FUN_0042fac0`（唯一同时含 `GetCommandLineW` + `CommandLineToArgvW` 的函数 = WinMain），
由它完成全部广播初始化：

```c
// FUN_0042fac0  (VA 0x42FAC0)
lpCmdLine = GetCommandLineW();
local_1d4 = CommandLineToArgvW(lpCmdLine, &nArgs);
if (local_1d4 != NULL && nArgs == 3) {      // ← 广播宿主模式
    ... 取两个参数存全局 ...
    ShowWindow(GetConsoleWindow(), 0);       // 隐藏控制台
    FUN_0042fa80();
    FUN_0040f790(local_1cc);                 // ★ 广播会话初始化：
                                             //   CreateDesktopA 建安全桌面
                                             //   置 this+0x110 切桌面标志
    FUN_00419730((int)local_1cc);            // ★ 后续链路
    FUN_00412820(local_1cc);                 // ★ 后续链路
}
```

**三条链路（显示 / 锁键鼠 / 切桌面）全部从 `FUN_0040f790` 发散**，而 `FUN_0040f790`
的唯一 `call` 指令级调用者就是 `FUN_0042fac0`（`0x42fbaf: call 0x40f790`）。
因此 patch 掉 `FUN_0042fac0` 入口 = **从根源阻断整条广播链路**。

| 项 | 值 |
|---|---|
| 目标文件 | `MultiClient.exe` |
| patch 位置 | **VA `0x42FAC0`**（RVA `0x2EAC0`，文件偏移 **`0x2EEC0`**）|
| 目标函数 | `FUN_0042fac0` = 广播宿主进程 WinMain |
| 锚点（12B，全文件唯一）| `55 8b ec 81 ec e0 01 00 00 a1 64 33` |
| `anchor_off` | `0` |
| 原始字节 | `55 8b ec`（`push ebp; mov ebp,esp`）|
| 替换字节 | `31 c0 c3`（`xor eax,eax; ret`）|
| 效果 | 广播宿主进程启动即返回 0 退出 → **全屏与窗口化广播均不显示、不锁键鼠、不切桌面** |

**安全性验证**：
- `call 0x42fac0` 的调用点（`0x4DC8F1`，CRT `__scrt_common_main`）在调用后是
  `mov %eax,%esi` → `_cexit` → 正常退出返回，**early return 无副作用**。
- 该函数 `xor eax,eax; ret` 直接返回，未破坏栈（`ret` 正确弹出主调压入的返回地址）。

---

#### ⑮ 不锁鼠标 —— ✅ 语义正确（附实证）

**RVA `0x1AE10`** → `FUN_0041ae10`（1.8 KB）。伪代码显示它读取 JSON 配置项 `"lock"` 并据此执行锁定：

```c
cVar1 = FUN_004d7080(local_84, &stack0x00000004, local_98, 1);
if (cVar1 != '\0') {
  bVar2 = FUN_004d5430(local_98, "lock");
  if (bVar2) {
    pdVar3 = (double *)FUN_004d4090(local_98, "lock");
    local_88 = FUN_004d47f0(pdVar3);
    FUN_00418820(auStack_c4, "Lock:%d");       // 日志 "Lock:%d"
    ...
  }
}
```

**判定**：patch 入口后，整个“读取 `lock` 配置 → 执行键鼠锁”逻辑被跳过。**“不锁鼠标”目标达成**。附带效果：同一个函数同时处理键鼠锁（`FUN_0041a890` 系调用），所以**键鼠可能一起被解锁**，比描述效果更强，但不偏离意图。

---

#### ⑯ 屏幕广播统一窗口化 —— ❌ **实测无效；修正方案已按「全屏转窗口链路」重新设计**

> **用户实测（2026-11-05）：无效。**

**「统一窗口化」的正确语义（用户明确要求）**：
> 广播**仍要能正常启动**，但即使收到**全屏广播指令**（本会锁键鼠 + 切安全桌面），
> 也要走**窗口化广播的那条链路** —— 因为窗口化链路本身就不锁键鼠、不切桌面。
> 效果 = **全屏转窗口 + 不锁键鼠 + 不切桌面**。

##### 原工具方案为何无效

工具 patch 的 RVA `0x2BD8B`（`FUN_0042b8c0 + 0x4CB`）：

```asm
42bd8b: mov -0x21c(%ebp),%edx     ; fullscreen 值
42bd91: mov %edx,-0x450(%ebp)
42bda3: mov %ecx,0x34(%eax)       ; this->[0x34] = fullscreen    ← 工具改这里
42beda: cmpl $0x2,0x54(%eax)      ; ★ 但后续决策读的是 [0x54]
42bede: jne  0x42bf3a
42bf3a: cmpl $0x1,0x54(%ecx)
42bfbc: mov %eax,0x54(%edx)       ; ★ [0x54] 只在 cmd==0x7E 分支被赋值
```

**根因（两重）**：
1. 工具清零的是 `this+0x34`，但 `0x42beda` / `0x42bf3a` 的**决策判断读 `this+0x54`**；
2. `this+0x54` 只在 `cmd==0x7E` 分支（`0x42bfbc`）被赋值，`cmd==0x2C` 路径根本不写它。

即：**改的字段不参与决策**，因此无效。
（附带更正：我先前写的"`local_21C` 是矩形子类型"是错的；`local_21C` 就是 fullscreen 值，
工具改的变量没错，错在该字段写入后无人读取。）

##### ✅ 修正方案：在 `dmt_screen_open` 的类型分派处强制走窗口分支

**关键代码**（`FUN_0041a3b0` = `dmt_screen_open`，VA `0x41A3B0`）：

```asm
41a428: mov  0x58(%ebp),%edx       ; edx = 广播类型参数 type
41a42b: mov  %edx,0x1a0(%ecx)      ; this->[0x1a0] = type
41a431: cmpl $0x1,0x58(%ebp)       ; type == 1 ?
41a435: jne  0x41a455              ;   ← ★ patch 这一条
41a437: ... push "pmgb-full" ...   ; 全屏分支
41a450: jmp  0x41a495
41a455: cmpl $0x2,0x58(%ebp)       ; type == 2 ?
41a459: jne  0x41a479
41a45b: ... push "pmgb-rect" ...   ; 矩形分支
41a477: jmp  0x41a495
41a479: ... push "pmgb-window" ... ; ★ 窗口分支（目标）
41a495: push $0x0
41a497: call 0x418ed0              ; FUN_00418ed0(0) → 不锁键鼠
41a4a2: movzbl 0x110(%eax),%ecx    ; 检查切桌面标志（窗口模式下为 0）
```

**两种广播链路的关键差异，就体现在各自分支调用的 `FUN_00418ed0` 参数上**：

| 分支 | 锁键鼠调用 | 参数 | 是否切桌面 |
|---|---|---|---|
| 全屏（`0x41a5c6`）| `FUN_00418ed0(1)` | **1 = 锁** | `0x41a62c: call *0x4eb3dc`（`SwitchDesktop`）|
| 窗口（`0x41a495`）| `FUN_00418ed0(0)` | **0 = 不锁** | `0x110==0` → 跳过 `SwitchDesktop` |

**全文件 `FUN_00418ed0` 的 5 个调用点参数统计**（证实只有全屏分支传 1）：

| 调用点 | 参数 |
|---|---|
| `0x40fa64` | 0 |
| `0x41a497`（窗口/矩形公用）| 0 |
| **`0x41a5c8`（全屏分支）** | **1** ← 唯一的"锁" |
| `0x42d31e` | 0 |
| `0x42d44d` | 0 |

因此**只要让 type 走窗口分支，锁键鼠与切桌面就同时消失**，而广播画面仍正常显示。

| 项 | 值 |
|---|---|
| 目标文件 | `MultiClient.exe` |
| patch 位置 | **VA `0x41A435`**（RVA `0x1A435`，文件偏移 **`0x19835`**）|
| 所在函数 | `FUN_0041a3b0` = `dmt_screen_open` |
| 锚点（6B，全文件唯一）| `83 7d 58 01 75 1e`（`cmp $1,type; jne +0x1e`）|
| `anchor_off` | `4`（跳转指令位于锚点尾部）|
| 原始字节 | `75 1e`（`jne 0x41A455`，去检查 type==2）|
| 替换字节 | `75 42`（`jne 0x41A479`，**直接跳到窗口分支**）|
| 效果 | type==1（全屏）与 type==2（矩形）**均落入窗口分支** → 不锁键鼠、不切桌面、广播正常显示 |

**为何只改一条跳转就够**：
- `type==1` → `jne` 命中 → 跳 `0x41A479`（窗口）✅
- `type==2` → 先 `jne`（不等1）跳走，但目标已是 `0x41A479`（窗口）✅
- 其他值 → 同样落到 `0x41A479`（窗口）✅
- 三种情况**全部**走窗口分支，全屏分支（`0x41a437`–`0x41a453`）变成不可达代码。

**关闭路径一致性**：`dmt_screen_close`（`FUN_0041ad20`）按 `this+0x1a0` 三路分支
（`0x41ac44` 判 `==1`、`0x41ac6e` 判 `==2`），但**仅打日志文案、不做锁/解锁动作**，
故无需同步修改，不会留下"锁了没解"的残留。

---

### 2.3 扩展 Patch（`EXTRA_TARGETS`）—— 9 组 10 个文件点

| # | 名称 | 文件 | 定位 | 字节匹配 | 结论 |
|---|---|---|---|---|---|
| 1 | 禁用行为管控 | `MultiClient.exe` | offset `0x18BA0` | ✅ `55 8b ec` | ✅ |
| 2 | 禁用屏幕广播 | `MultiClient.exe` | anchor @`0x2ED70` | ✅ 唯一 | ⚠️ 同 ⑬，薄壳风险 |
| 3 | 屏幕广播窗口化 | `ScreenRender.exe` | anchor @`0x1BDA6` | ✅ 唯一 | ✅ |
| 4 | 屏幕广播统一窗口化（单点） | `MultiClient.exe` | anchor @`0x2B18B` | ✅ 唯一 | ❌ **同 ⑯** |
| 5 | 不锁键鼠 | `MultiClient.exe` | offset `0x1A210` | ✅ `55 8b ec` | ✅ |
| 6 | 双开教师端 | `Teacher.exe` | anchor @`0x1B8820` | ✅ 唯一 | ✅ |
| 6 | 双开学生端 | `Student.exe` | anchor @`0xBA4B0` | ✅ 唯一 | ✅ |
| 7 | 拦截远程关机/重启 | `Student.exe` | anchor @`0xA8A60` | ✅ 唯一 | ✅ |
| 8 | 停止截屏发送 | `StudentLogic.dll` | anchor @`0x7CA50` | ✅ 唯一 | ✅ |
| 9 | 假截图 | `StudentLogic.dll` | anchor @`0x8BF70` | ⚠️ **已是 patched 态** | 🔶 |

**说明**：

1. **第 4 条与 §2.2 ⑯ 是同一处**（`mc_broadcast_as_window` anchor `8b95e4fdffff8995b0fbffff` = MEM_PATCHES ⑯），**同样无效**。
2. **第 9 条 `screencap_fake`**：核对时 `patched_count=1` 而 `orig` 计数为 0，说明**该样本文件当前已处于被 patch 状态**（或该锚点与 patched 形态重合）。这不影响工具逻辑，但提示：**测试前需确保使用干净样本**。
3. **第 1、5 条用 `offset` 定位**（文件偏移），已按 §1.2 验证指向正确的函数入口，`orig` 字节精确匹配。

---

### 2.4 运行时解锁（不修改文件）

#### ④ USB 解锁 —— ✅ 常量全部实证

| 工具常量 | 值 | 驱动/DLL 侧证据 | 结论 |
|---|---|---|---|
| `_IOCTL_STOP` | `0x9C412410` | `easyusbflt.sys` 中命中 **2 次**；`EasyUsb_StopWorking`(`0x10001a70`) 实际使用该码 | ✅ |
| `_IOCTL_START` | `0x9C412414` | `easyusbflt.sys` 中命中 **2 次**；`EasyUsb_StartWorking`(`0x10001b00`) 实际使用该码 | ✅ |
| `_IOCTL_ISWORKING` | `0x9C41241C` | `easyusbflt.sys` 中命中 **1 次** | ✅ |
| `_USB_DEV` | `\\.\EasyUsbflt` | `easyusbctrl.dll` 中 `CreateFileW(L"\\\\.\\EasyUsbflt", 0xc0000000, 0, NULL, 3, 0x80, NULL)` 完全一致 | ✅ |

> **附注**：`easyusbctrl.dll` 中还有 `0x9c412404`/`408`/`40c`/`418` 四个码，属于**其他导出函数**（设置白名单等），与工具所用的三个码不冲突。

**⚠️ 工具遗漏的一个动作**：`EasyUsb_StopWorking` 在 IOCTL 之后还执行：

```c
SHSetValueW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Services\\easyusbflt",
            L"pw", REG_DWORD, &zero, 4);
```

工具**只发 IOCTL，不写这个注册表值**。该 `pw` 值的作用（是否影响服务重启后的状态恢复）在驱动反汇编中未找到直接消费者，**属待运行时验证**项，暂不判定为 bug。

#### ⑤ 网络解锁 —— ✅ 常量与结构偏移全部实证

| 工具常量 | 值 | 驱动侧证据 | 结论 |
|---|---|---|---|
| `_NET_DEV` | `\\.\OeNetLimit` | `OeNetLimit.sys` 中 `OeNetLimit` 字符串存在 | ✅ |
| `_NET_IOCTL_GET` | `0x122044` | `OeNetLimit.sys` 反汇编：`if (*(int*)(lVar1+0x18) == 0x122044) { if (len == 0xf534) memcpy(_Dst, &DAT_000171e0, 0xf534); }` | ✅ |
| `_NET_IOCTL_SET` | `0x122048` | 同上：`if (*(int*)(lVar1+0x18) == 0x122048) { if (len != 0xf534) error; memcpy(&DAT_000171e0, _Dst, 0xf534); }` | ✅ |
| `_NET_BUF_SIZE` | `0xF534` | 驱动中长度校验常量，出现 2 次 | ✅ |
| `_OFF_DISABLE_INTERNET` | `0x3F` | 驱动 `DbgPrint("...disableInternet:%d disableNet:%d...", cVar2=DAT_0001721f, ...)`；`0x1721F - 0x171E0 = 0x3F` | ✅ |
| `_OFF_DISABLE_NET` | `0x40` | 同上一行，`cVar3 = DAT_00017220`；`0x17220 - 0x171E0 = 0x40` | ✅ |

**结构基址实证**：驱动中 `memcpy(&DAT_000171e0, _Dst, 0xf534)` 明确给出结构体在驱动数据段的落点 `0x171E0`，而 `disableInternet`/`disableNet` 分别位于 `0x1721F`/`0x17220` —— 与工具偏移**逐字节吻合**。

**判定**：网络解锁的 GET→清零→SET→回读 全流程实现正确，常量有驱动级硬证据。**✅ 完全可信**。

---

## §3 问题清单（按严重度排序）

| # | 条目 | 严重度 | 问题 | 证据 | 建议 |
|---|---|---|---|---|---|
| **P1** | `⑯` / `mc_broadcast_as_window`（实测无效） | 🔴 **高（已确认）** | **改错参数**：清零的是 `in_stack_1c[2]`（`local_21C`，矩形子类型），而 fullscreen 值是 `in_stack_1c[1]`（`iVar5`）。`cmd==0x2C` 全屏分支完全未受影响 | §2.2 ⑯ | 改 `this+0x34` 赋值处或 `FUN_004198a0` 调用前强制 `iVar11=0`；修正前**不应宣传该功能** |
| **P2** | `⑬` / `mc_screen`（含 E2，实测无效） | 🔴 **高（已确认）** | patch 的是**零参数启动壳** `FUN_0042f970`，而真正干活的 `FUN_0042b3d0` 有 **6 个调用者**，其余 5 个未受影响 | §2.2 ⑬ | 运行时实测是否真能停止广播采集；若无效应改 patch `FUN_0042b3d0` |
| **P3** | `⑥` / `⑫` MMPC | 🟡 中 | patch 的是**薄转发器** `FUN_0041b960`（156 B），真正应用器是 `FUN_004558d0`（10.8 KB）。当前调用链唯一，但未穷举 MMPC 全部 4,434 函数 | §2.1④ | 运行时下发断网/USB 指令实测；或直接 patch `FUN_004558d0` 更稳妥 |
| **P4** | `nodog_dialog` | 🟢 低 | 跳过弹窗的同时，也跳过了 `param_1==2`（正常无弹窗路径）内的三个动作调用 `FUN_00450270`/`FUN_00582700`/`FUN_00582730` | §2.1② | 观察是否影响启动流程；如无影响可保持 |
| **P5** | USB 解锁 | 🟢 低 | 未复现 `EasyUsb_StopWorking` 的注册表写入（`Services\easyusbflt\pw = 0`） | §2.4 | 如遇“解锁后重启又锁上”，补写该值 |
| **P6** | `screencap_fake` | 🔵 提示 | 核对时样本 `StudentLogic.dll` 已处于 patched 态 | §2.3 | 测试前用干净样本，避免误判 |

---

## §4 与用户反馈“已知部分 patch 无效”的对照

用户反馈“部分 patch 无效”，本次核对可定位到具体条目：

| 可能表现 | 对应条目 | 静态判定 |
|---|---|---|
| 勾选“统一窗口化”后仍全屏、仍锁键鼠 | **⑯ / mc_broadcast_as_window** | ✅ **实测无效**（改了 `this+0x34`，但决策看 `this+0x54`；P1 已给出修正） |
| 勾选“禁用屏幕广播”后画面仍在传输 | **⑬ / mc_screen** | ✅ **实测无效**（patch 旁路壳 `FUN_0042f970`；P2 已给出修正） |
| 内存 patch MMPC 后管控仍生效 | **⑥** | ⚠️ **可能无效**（未穷举旁路，P3） |

**其余 20 个点**：定位精确、字节匹配、语义链路完整，**静态层面判定为有效**。

---

## §5 工具整体质量评价

### 优点

1. **定位精度高**：23 个 patch 点全部字节级精确命中，无一条因版本漂移失效；内置 MD5+大小双校验，样本匹配度 100%。
2. **实现严谨**：
   - 内存 patch 走 `OpenProcess(PROCESS_ALL_ACCESS)` → 读校验 → `VirtualProtectEx` → 写 → 还原保护 → **回读验证**，且有幂等处理（已是目标态则跳过）。
   - 文件 patch 自动备份（`.bak`），支持一键还原。
   - 锚点设计有意识：MMPC 从 11 B 短锚点（出现 56 次）改为 14 B 唯一锚点，并留下注释说明原因。
3. **描述诚实**：`nodog_dialog` 明确写“仅消除弹窗表象，不解除点数限制，建议配合方案1”，没有夸大。
4. **运行时解锁常量全部有二进制实证**：USB 三码、网络两码 + 结构偏移，均与驱动反汇编逐字节吻合。

### 缺点

1. **语义验证不足**：`⑯` 是典型的“字节匹配就认为成功”的误判 —— 定位对了、字节改对了，但**改的不是那个变量**。这说明工具开发时缺少“读反编译确认真实数据流”这一步。
2. **倾向 patch 薄壳**：`⑬`、`⑥` 都选了最表层的转发函数，而未验证是否被旁路。薄壳 patch 成功率高（锚点好找），但**生效概率低**。
3. **混淆 `offset` 与 RVA 的表达**：虽然代码内部一致（都用文件偏移），但字段名叫 `offset` 而 `MEM_PATCHES` 里叫 `rva`，容易让维护者误改（本次核对初期即因此产生假警报）。

---

## §6 逐条核对总表

| # | 条目 | 类型 | 目标 | MD5 | 定位 | 字节 | 语义 | 总评 |
|---|---|---|---|---|---|---|---|---|
| 1 | 解除连接数上限 | 文件 | MainLogic.dll | ✅ | ✅ 唯一 | ✅ | ✅ 正确 | **✅ 有效** |
| 2 | 消除狗弹窗 | 文件 | Teacher.exe | ✅ | ✅ 唯一 | ✅ | ⚠️ 有副作用 | **⚠️ 有效** |
| 3 | 退出密码恒通过 | 文件 | Student.exe | ✅ | ✅ 唯一 | ✅ | ✅ 正确 | **✅ 有效** |
| 4 | MMPC 行为管控 | 文件 | MMPC.exe | ✅ | ✅ 唯一 | ✅ | ⚠️ 薄壳 | **⚠️ 待实测** |
| ⑥ | 禁用行为管控 | 内存 | MMPC.exe | — | ✅ RVA | ✅ | ⚠️ 薄壳 | **⚠️ 待实测** |
| ⑦ | 解除连接数 | 内存 | MainLogic.dll | — | ✅ RVA | ✅ | ✅ 正确 | **✅ 有效** |
| ⑧ | 退出密码 | 内存 | Student.exe | — | ✅ RVA | ✅ | ✅ 正确 | **✅ 有效** |
| ⑨ | 拦截关机 | 内存 | Student.exe | — | ✅ RVA | ✅ | ✅ 正确 | **✅ 有效** |
| ⑩ | 停止截屏 | 内存 | StudentLogic.dll | — | ✅ RVA | ✅ | ✅ 正确 | **✅ 有效** |
| ⑬ | 禁用屏幕广播 | 内存 | MultiClient.exe | — | ✅ RVA | ✅ | ❌ 旁路壳 | **❌ 实测无效** |
| ⑭ | 不锁键盘 | 内存 | StudentLogic.dll | — | ✅ RVA | ✅ | ✅ 正确 | **✅ 有效** |
| ⑮ | 不锁鼠标 | 内存 | MultiClient.exe | — | ✅ RVA | ✅ | ✅ 正确 | **✅ 有效** |
| ⑯ | 统一窗口化 | 内存 | MultiClient.exe | — | ✅ RVA | ✅ | ❌ 非决策字段 | **❌ 实测无效** |
| E1 | 禁用行为管控 | 扩展 | MultiClient.exe | ✅ | ✅ offset | ✅ | ✅ | **✅ 有效** |
| E2 | 禁用屏幕广播 | 扩展 | MultiClient.exe | ✅ | ✅ 唯一 | ✅ | ❌ 旁路壳 | **❌ 实测无效** |
| E3 | 广播窗口化 | 扩展 | ScreenRender.exe | ✅ | ✅ 唯一 | ✅ | ✅ | **✅ 有效** |
| E4 | 统一窗口化 | 扩展 | MultiClient.exe | ✅ | ✅ 唯一 | ✅ | ❌ 同⑯ | **❌ 实测无效** |
| E5 | 不锁键鼠 | 扩展 | MultiClient.exe | ✅ | ✅ offset | ✅ | ✅ | **✅ 有效** |
| E6a | 双开教师端 | 扩展 | Teacher.exe | ✅ | ✅ 唯一 | ✅ | ✅ | **✅ 有效** |
| E6b | 双开学生端 | 扩展 | Student.exe | ✅ | ✅ 唯一 | ✅ | ✅ | **✅ 有效** |
| E7 | 拦截关机 | 扩展 | Student.exe | ✅ | ✅ 唯一 | ✅ | ✅ | **✅ 有效** |
| E8 | 停止截屏 | 扩展 | StudentLogic.dll | ✅ | ✅ 唯一 | ✅ | ✅ | **✅ 有效** |
| E9 | 假截图 | 扩展 | StudentLogic.dll | ✅ | ✅ 唯一 | 🔶 已patch | 未验证 | **🔶 需干净样本** |
| R1 | USB 解锁 | 运行时 | easyusbflt.sys | — | ✅ 常量 | ✅ | ✅ | **✅ 有效** |
| R2 | 网络解锁 | 运行时 | OeNetLimit.sys | — | ✅ 常量+偏移 | ✅ | ✅ | **✅ 有效** |

**统计**：✅ 有效 **20** / ⚠️ 待实测 **1**（仅 `⑥`/`⑫` MMPC）/ ❌ **实测无效 2**（`⑬`+`⑯`，含 E2/E4 重复项共 4 处）/ 🔶 需补测 **1**

---

## §6.5 实测反馈与修正方案汇总（2026-11-05）

用户实测：**⑬ 禁用屏幕广播无效、⑯ 屏幕广播统一窗口化无效，其余未测。**

两条均被静态复核确认为**真实的工具缺陷**，并已在二进制层面定位根因、给出可用的修正方案。
本次修正方案已按用户澄清的**语义要求**重新设计（区别于初版）：

| 条目 | 用户要求的正确语义 |
|---|---|
| **⑬** | **根源阻断整条广播链路**：全屏与窗口化广播**都不再展示**、**都不锁键鼠**、**都不切安全桌面** |
| **⑯** | **广播仍要正常启动**，但即使收到全屏指令，也走**窗口化链路**（该链路本就不锁键鼠、不切桌面）→ 全屏转窗口 + 不锁键鼠 + 不切桌面 |

### 广播链路的两种行为（用户提供的实测语义 + 代码印证）

| 广播类型 | 显示画面 | 锁键鼠 | 切安全桌面 | 代码依据 |
|---|---|---|---|---|
| **全屏广播** | ✅ | ✅ 锁 | ✅ 切 | `FUN_00418ed0(1)` @`0x41a5c8` + `SwitchDesktop` @`0x41a62c` |
| **窗口化广播** | ✅ | ❌ 不锁 | ❌ 不切 | `FUN_00418ed0(0)` @`0x41a497` + `0x110==0` 跳过 `SwitchDesktop` |

---

### 修正方案 A —— ⑬ / E2「禁用屏幕广播」：patch 广播宿主 WinMain

| 项 | 原工具（实测无效） | **修正后** |
|---|---|---|
| 目标文件 | `MultiClient.exe` | `MultiClient.exe`（不变）|
| patch 位置 | RVA `0x2F970`（`FUN_0042f970`，4 行转调壳） | **VA `0x42FAC0`** / RVA `0x2EAC0` / 文件偏移 **`0x2EEC0`** |
| 目标函数 | `FUN_0042f970` | **`FUN_0042fac0` = 广播宿主进程 WinMain** |
| 锚点（12B）| `558bec51894dfc8b4dfc83c13ce84e` | **`55 8b ec 81 ec e0 01 00 00 a1 64 33`**（count=1）|
| `anchor_off` | 0 | 0 |
| 原始字节 | `55 8b ec` | `55 8b ec`（不变）|
| 替换字节 | `31 c0 c3` | `31 c0 c3`（不变）|
| 根因 | **不在广播主链上**（无任何 `call` 指向它）| — |
| 为何有效 | — | 显示/锁键鼠/切桌面三条链路全部从 `FUN_0040f790` 发散，而其唯一指令级 `call` 来自 `FUN_0042fac0`（`0x42fbaf`）。阻断入口 = 阻断全部 |

**关键证据链**：
```
MultiClient.exe --(cmdline 3 args)--> FUN_0042fac0 (WinMain)
                                        ├─ FUN_0040f790  ← 建安全桌面 + 置 0x110 标志
                                        ├─ FUN_00419730
                                        └─ FUN_00412820
FUN_0040f790 的唯一 call 指令级调用者 = FUN_0042fac0 (0x42fbaf)
```

---

### 修正方案 B —— ⑯ / E4「屏幕广播统一窗口化」：强制类型分派走窗口分支

| 项 | 原工具（实测无效） | **修正后** |
|---|---|---|
| 目标文件 | `MultiClient.exe` | `MultiClient.exe`（不变）|
| patch 位置 | RVA `0x2BD8B`（`FUN_0042b8c0+0x4CB`） | **VA `0x41A435`** / RVA `0x1A435` / 文件偏移 **`0x19835`** |
| 所在函数 | `FUN_0042b8c0`（广播命令处理） | **`FUN_0041a3b0` = `dmt_screen_open`** |
| 锚点（6B）| `8b95e4fdffff8995b0fbffff` | **`83 7d 58 01 75 1e`**（count=1）|
| `anchor_off` | 0 | **4**（跳转指令在锚点尾部）|
| 原始字节 | `8b 95 e4 fd ff ff 89 95 b0 fb ff ff`（11B）| **`75 1e`**（2B）|
| 替换字节 | `31 d2 89 95 b0 fb ff ff 90 90 90 90` | **`75 42`**（目标改为 `0x41A479` 窗口分支）|
| 根因 | 改的是 `this+0x34`，但决策读 `this+0x54`，且 `0x54` 只在 `cmd==0x7E` 分支被赋值 | — |
| 为何有效 | — | `type==1`/`type==2`/其他值 **全部**跳到 `0x41A479` 窗口分支；全屏分支（含 `FUN_00418ed0(1)` 与 `SwitchDesktop`）变为不可达 |

**类型分派结构**：
```asm
41a431: cmpl $1,type  ; 41a435: jne 0x41a455   ← 改为 jne 0x41a479
41a455: cmpl $2,type  ; 41a459: jne 0x41a479
41a479: 窗口分支  →  41a497: FUN_00418ed0(0)  (不锁键鼠) + 0x110==0 (不切桌面)
```

---

### 验证状态

| 项 | 状态 |
|---|---|
| 字节位置核实 | ✅ `objdump` 逐指令确认 |
| 锚点唯一性 | ✅ 方案 A 锚点 12B count=1；方案 B 锚点 6B count=1 |
| **往返一致性** | ✅ 用工具自身 `anchor_status` 逻辑：`orig → patched → orig`，还原后与原件**完全一致** |
| 跳转/栈安全 | ✅ 方案 A：`call 0x42fac0` 后即 `mov %eax,%esi`→`_cexit`，early return 无副作用；<br>✅ 方案 B：`0x41A479` 是同函数内的合法分支目标，栈平衡不受影响 |
| **运行时效果** | ⏳ **待真机验证**（本环境无 Windows / 无 Os-Easy）|

### 可直接替换的配置片段

**方案 A —— `EXTRA_TARGETS` 中 `mc_screen`**（`MEM_PATCHES ⑬` 同步把 `rva` 改为 `0x2EAC0`）：

```python
files=[dict(
    name="MultiClient.exe", loc_type="anchor",
    md5="b8bb9b809e8f45918f6759d4cb51f5b0", size=1189376,
    points=[dict(label="广播宿主 WinMain（根源阻断）",
                 anchor=bytes.fromhex("558bec81ece0010000a16433"),
                 anchor_off=0, orig=_PROLOGUE3, new=_NOP3)],
)],
```

**方案 B —— `EXTRA_TARGETS` 中 `mc_broadcast_as_window`**（`MEM_PATCHES ⑯` 同步改 RVA 与锚点）：

```python
points=[dict(label="广播类型强制走窗口分支",
             anchor=bytes.fromhex("837d5801751e"),
             anchor_off=4,
             orig=bytes.fromhex("751e"),
             new=bytes.fromhex("7542"))],
```

> **注意**：方案 B 的 `orig`/`new` 长度均为 **2**，`anchor_off=4`，符合工具「锚点内定位 + 等长替换」约定。

### 建议的验证顺序

1. **先测方案 A**（⑬）：打补丁 → 教师端发起全屏广播与窗口化广播 → 预期：**两种都不显示、键鼠可用、桌面不切换**。
2. **再测方案 B**（⑯）：还原 A → 打 B → 教师端发起全屏广播 → 预期：**以窗口显示、键鼠可用、桌面不切换**；再发起窗口化广播 → 仍正常窗口显示。
3. 两项互斥，**不要同时使用**（A 会让广播完全不启动，B 依赖广播正常启动）。

---

## §7 残留未知

| # | 未知 | 为何静态不可判 |
|---|---|---|
| U1 | `⑬`/E2 patch 薄壳后，屏幕广播是否真被停止 | 需运行时对比：patch 前后教师端广播是否仍到达学生机 |
| U2 | `⑥`/⑫ patch 后，MMPC 是否仍有其他管控下发路径 | 未穷举 MMPC 全部 4,434 个函数的管控关键字 |
| U3 | `nodog_dialog` 跳过的三个动作调用是否影响启动 | 需运行时观察教师端启动日志与功能完整性 |
| U4 | `pw` 注册表值是否影响 USB 解锁持久性 | 驱动反汇编中未找到该值的消费者，可能由用户态读取 |
| U5 | `⑯` 修正后的正确 patch 位置 | 需确认 `*((int*)this+0x34) = iVar5` 的机器码位置，或 `FUN_004198a0` 调用前插入 `xor` |
| U6 | `screencap_fake` 的 shellcode 正确性 | 本次样本已处于 patched 态，需干净样本 + 运行时验证截图像素 |

---

## 附录 A：复核方式（可独立复现）

| # | 结论 | 复现方法 |
|---|---|---|
| 1 | 样本身份匹配 | `md5sum samples/os-easy/{MainLogic.dll,Teacher.exe,Student.exe,MMPC.exe,MultiClient.exe,ScreenRender.exe,StudentLogic.dll}`，比对工具 `md5` 字段 |
| 2 | 锚点/偏移精确命中 | 加载 `tool.py`（stub tkinter）取 `SOLUTIONS`/`MEM_PATCHES`/`EXTRA_TARGETS`，按 `loc_type` 解析偏移后读字节 |
| 3 | `offset` 是文件偏移 | `tool.py:1424 _point_offset()`：`if lt == "offset": return pt["offset"]` |
| 4 | `①` 语义 | `outputs/mainlogic/decompiled.jsonl` → `FUN_1009f230`（`0x1009f230`），看 `local_98 < *(int*)(local_90+0xb0)` |
| 5 | `②` 语义 | `outputs/teacher/decompiled.jsonl` → `FUN_0055a900`（`0x55a900`），4 分支弹窗 |
| 6 | `③` 语义 | `outputs/student/decompiled.jsonl` → `FUN_004b5670`（`0x4b5670`），`cVar2 = FUN_004b5460(); if (cVar2=='\0')` |
| 7 | `⑥`/⑫ 调用链 | `outputs/mmpc/decompiled.jsonl` → `0x41b960`→`0x41b9b0`→`0x41b990`→`0x4558d0` |
| 8 | `⑬` 薄壳 | `outputs/multiclient/decompiled_annotated.txt` → `FUN_0042f970`（4 行）/ `FUN_0042b3d0`（6 callers） |
| 9 | `⑯` 改错参数 | `outputs/multiclient/decompiled_annotated.txt` → `FUN_0042b8c0`，`local_21c = in_stack_0000001c[2]` vs `iVar5 = in_stack_0000001c[1]` |
| 10 | USB IOCTL | `outputs/others/easyusbctrl_x86.txt` → `EasyUsb_StopWorking`(`0x10001a70`) 用 `0x9c412410`；`easyusbflt.sys` 中该值出现 2 次 |
| 11 | 网络 IOCTL+偏移 | `outputs/others/oenetlimit_all.txt` 第 580-620 行，`memcpy(&DAT_000171e0,...,0xf534)`，`DAT_0001721f`/`DAT_00017220` |

## 附录 B：产物位置

| 产物 | 路径 |
|---|---|
| 本报告 | `reports/others/08_OS_EASY_PATCHTOOL_AUDIT.md` |
| 工具副本（可写） | `/tmp/patchtool/tool.py` |
| 导出的 patch 表 | `/tmp/patchtool/tables.json` |
| 核对脚本 | `/tmp/patchtool/verify.py`、`/tmp/patchtool/load.py`、`/tmp/patchtool/mc.py` |

---

## §8 新版本（v1.4+, 124,828 B）增量核对

> 新版 SHA-256 `a220d668…ec67`，2,785 行（旧版 2,724 行）。与旧版逐行 diff 后，
> **仅 5 处改动**，其余 22 个 patch 条目与旧版完全一致（已在 §2 分析过，此处不重复）。

### 8.1 改动清单

| # | 位置 | 改动 |
|---|---|---|
| 1 | `MEM_PATCHES` | **新增 ⑰ `fullscreen_desktop`**（RVA `0x1A627`，1 字节 `08`→`0c`）|
| 2 | `EXTRA_TARGETS` | **新增 `mc_fullscreen_desktop`**（与 ⑰ 同址同补丁）|
| 3 | `_CodeBuilder` | 新增 `jne_rel32()` / `jmp_rel32()` 两个汇编辅助方法 |
| 4 | `build_fake_screen_shellcode` | **整体重写**（栈帧 0xC0→0x48、偏移后移、新增 BMP 校验与安全清零）|
| 5 | GUI | 互斥对增加 `("mc_broadcast_as_window","mc_fullscreen_desktop")` |

### 8.2 新增 ⑰ / `mc_fullscreen_desktop` —— ✅ **定位与语义均正确**

**锚点**：`08 01 00 00 51 ff 15 dc b3 4e 00 8d 4d 40 e8 46`，全文件 **count=1** ✅
**位置**：`0x41A627`，位于 `FUN_0041a3b0`（`dmt_screen_open`）全屏分支内。

**真实指令**：

```asm
41a61e: test %edx,%edx
41a620: je   0x41a632
41a622: mov  -0x44(%ebp),%eax
41a625: mov  0x108(%eax),%ecx      ; ← patch 点改这里的位移低字节 0x08 -> 0x0c
41a62b: push %ecx
41a62c: call *0x4eb3dc             ; SwitchDesktop
```

**字段语义核实**（`FUN_0040f790` + `FUN_0041a3b0` 伪代码）：

| 字段 | 含义 | 赋值来源 |
|---|---|---|
| `this+0x108` | **安全桌面** `NetTeachingDesktop`（纯黑） | `CreateDesktopA` / `OpenDesktopW` @`0x40fb14`/`0x40fb41` |
| `this+0x10c` | **真实桌面**（原始用户桌面） | `GetThreadDesktop` / `OpenInputDesktop` @`0x41a60b`/`0x40fa8a` |

改为 `0x10c` 后，全屏广播 `SwitchDesktop` 切到真实桌面 —— **语义正确**，与工具描述“修复纯黑背景”一致。

**但需注意两点**：
1. **它与 ⑯ 互斥**（工具已用 `_MUTEX_PAIRS` 处理）：⑯ 让所有广播走窗口分支，全屏分支变不可达，⑰ 的改动就不会被执行。
2. **它不解决锁键鼠**：`FUN_00418ed0(1)` @`0x41a5c8` 仍在全屏分支内被调用，⑰ 只改桌面切换、不改键鼠锁。
   因此 ⑰ 的定位是「保留全屏行为，只把黑桌面换成真实桌面」，**不是**“统一窗口化”的替代品。

**⑰ 的适用场景评估**：

| 场景 | ⑰ 是否合适 |
|---|---|
| 用户希望**保留全屏广播**，只是嫌切黑桌面后看不见自己桌面 | ✅ 正合适 |
| 用户希望**全屏转窗口 + 不锁键鼠 + 不切桌面** | ❌ 应用 **⑯**（本报告 §6.5 方案 B） |
| 用户希望**彻底禁用广播** | ❌ 应用 **⑬**（本报告 §6.5 方案 A） |

也就是说，⑰ 解决的是**另一个问题**（黑背景），而不是本次实测无效的 ⑬/⑯ 所声称的问题。
工具把它列为 `mc_broadcast_as_window`（⑯）的互斥项是正确的，因为二者都操作同一段全屏分支代码。

---

### 8.3 ⚠️ **`build_fake_screen_shellcode` 重写引入两个确定 bug**

新版 shellcode 的 **docstring 写对了**，但**代码没按 docstring 实现**。

**函数原型核实**（`StudentLogic.dll` `FUN_1008cb70`，反编译）：

```c
void FUN_1008cb70(void)        // __fastcall → 参数在 ECX
{
  int *in_ECX;                 // ECX = p（结构指针，不是宽/高）
  CreateCompatibleBitmap(hdc, *in_ECX, in_ECX[1]);   // p[0]=宽, p[1]=高
  GetDIBits(hdc_00, hbm, 0, in_ECX[1], (LPVOID)in_ECX[2], &local_30, 0);  // p[2]=缓冲
}
```

新版 docstring 也写明：`p[0]=宽  p[1]=高  p[2]=调用方已分配的 32bpp top-down 输出缓冲`。

#### Bug 1（致命）：从未解引用 `p`，宽/高/缓冲 全是**未初始化栈值**

新版 prologue 只做了：

```asm
55            push ebp
8B EC         mov  ebp,esp
83 EC 48      sub  esp,0x48
89 4D F0      mov  [ebp-0x10],ecx    ; 只存了 p 指针本身
```

**之后再无任何 `mov eax,[ecx]` / `[ecx+4]` / `[ecx+8]` 解引用**。而后续代码却读：

```asm
 cmp  -0x10(%ebp),%edx     ; 把 p 指针当"宽"来比较 ← 逻辑错误
 imul -0xc(%ebp),%eax      ; [ebp-0x0C] 从未写入 ← 未初始化栈垃圾
 mov  -0x8(%ebp),%eax      ; [ebp-0x08] 从未写入 ← 未初始化栈垃圾（当缓冲指针用）
```

**栈槽审计结果**（逐条核对 352 字节反汇编）：

| 栈槽 | 状态 | 说明 |
|---|---|---|
| `-0x10` | ✅ 已写 | 但存的是 **p 指针**，被误当“宽”用 |
| `-0x14` | ✅ 已写 | `pReadFile` |
| `-0x18` | ✅ 已写 | `hFile` |
| `-0x1C` / `-0x40` | ✅ 地址引用 | `bytesRead` / 54B 头缓冲，合法 |
| `-0x24`/`-0x2E`/`-0x2A`/`-0x36` | ✅ 头内偏移 | `biBitCount`/`biWidth`/`biHeight`/`bfOffBits`，**偏移全部正确** |
| **`-0x0C`** | ❌ **从未写入** | 被当“高”参与 `imul` |
| **`-0x08`** | ❌ **从未写入** | 被当“p[2] 缓冲”参与 `ReadFile` 与 `rep stosd` |

**后果**：
- `n = 宽*高*4` 中的“高”是栈垃圾 → `n` 不可预测；
- `ReadFile(hFile, n, ?, p[2]=垃圾)` → **向随机地址写入最多 n 字节** → **几乎必然崩溃或内存破坏**；
- 失败路径 `rep stosd` 用垃圾 `edi` 清零 → 同样非法写入。

> 每一条路径（成功/失败/全黑）都用到了 `[ebp-0x08]`，因此**这个 patch 打上去必然崩溃**，不是概率问题。

#### Bug 2：`biHeight` 未按绝对值比较

```asm
9e: mov -0x2a(%ebp),%edx     ; biHeight（BMP 常为负，表示 top-down）
a1: cmp -0xc(%ebp),%edx      ; 与 param 高直接比
```

`biHeight` 为负数时（top-down BMP 的标准写法，且与 `GetDIBits` 的 `biHeight = -p[1]` 一致），
负值 ≠ 正值，**校验必然失败** → 永远走“全黑”路径，即使 BMP 完全正确也不会显示。

应比较 `|biHeight|`（取绝对值后再比）。

#### Bug 3（次要）：`bfType` 比较用了 4 字节

```asm
78: mov -0x40(%ebp),%eax
7b: cmp $0x4d42,%eax         ; 等价于比较 "BM  "
```

BMP 前 2 字节是 `BM`，后 2 字节是 `bfSize` 低 16 位（通常非 0）。
`cmp $0x4d42,%eax` 要求第 3、4 字节均为 0 —— **一般 BMP 不满足**。
应改为 `cmpw $0x4d42,-0x40(%ebp)`（16 位比较）。

> 这是**新引入的回归**：旧版用 `mov eax,[ebp-0xA0]; cmp eax,0x4D42` 也有同样问题
> （旧版栈布局不同），但新版既然重写了，应当修正。

#### ✅ 修复方案（已验证，可直接合并）

修复分两部分：**补上 `p` 的解引用** + **修正三处校验**。

```python
# ===== 1. prologue：解引用 p 取 w/h/buf =====
cb.emit(0x55)                 # push ebp
cb.emit(0x8B, 0xEC)           # mov ebp,esp
cb.emit(0x83, 0xEC, 0x48)     # sub esp,0x48
cb.emit(0x89, 0x4D, 0xF0)     # mov [ebp-0x10],ecx   ; p

# ★ 新增 6 条（原版缺失，导致用未初始化栈值）
cb.emit(0x8B, 0x01)           # mov eax,[ecx]        ; p[0]
cb.emit(0x89, 0x45, 0xF4)     # mov [ebp-0x0C],eax   ; w
cb.emit(0x8B, 0x41, 0x04)     # mov eax,[ecx+4]      ; p[1]
cb.emit(0x89, 0x45, 0xF8)     # mov [ebp-0x08],eax   ; h
cb.emit(0x8B, 0x41, 0x08)     # mov eax,[ecx+8]      ; p[2]
cb.emit(0x89, 0x45, 0xFC)     # mov [ebp-0x04],eax   ; buf

# ===== 2. 校验修正 =====
# (a) bfType 改 16 位比较
cb.emit(0x66, 0x81, 0x7D, 0xC0, 0x42, 0x4D)   # cmpw $0x4D42,[ebp-0x40]
cb.jne_rel32("close_fail")

# (b) biWidth 与 w 比较
cb.emit(0x8B, 0x55, 0xD2)     # mov edx,[ebp-0x2E]  ; biWidth
cb.emit(0x3B, 0x55, 0xF4)     # cmp edx,[ebp-0x0C]  ; w
cb.jne_rel32("close_fail")

# (c) biHeight 取绝对值后与 h 比较
cb.emit(0x8B, 0x55, 0xD6)     # mov edx,[ebp-0x2A]  ; biHeight
cb.emit(0x85, 0xD2)           # test edx,edx
cb.emit(0x79, 0x02)           # jns +2
cb.emit(0xF7, 0xDA)           # neg edx
cb.emit(0x3B, 0x55, 0xF8)     # cmp edx,[ebp-0x08]  ; h
cb.jne_rel32("close_fail")

# ===== 3. 像素读取与清零改用新槽位 =====
# 读像素: n = w*h*4
cb.emit(0x8B, 0x45, 0xF4)     # mov eax,[ebp-0x0C]  ; w
cb.emit(0x0F, 0xAF, 0x45, 0xF8)  # imul eax,[ebp-0x08] ; *h
cb.emit(0xC1, 0xE0, 0x02)     # shl eax,2
...
cb.emit(0x8B, 0x45, 0xFC)     # mov eax,[ebp-0x04]  ; buf（原 -0x08）

# 清零: 同样用 w*h*4 与 buf
cb.emit(0x8B, 0x45, 0xF4)     # mov eax,[ebp-0x0C]
cb.emit(0x0F, 0xAF, 0x45, 0xF8)  # imul eax,[ebp-0x08]
cb.emit(0xC1, 0xE0, 0x02)
cb.emit(0x89, 0xC1)           # mov ecx,eax
cb.emit(0x8B, 0x7D, 0xFC)     # mov edi,[ebp-0x04]  ; buf（原 -0x08）
cb.emit(0x31, 0xC0)           # xor eax,eax
cb.emit(0xF3, 0xAB)           # rep stosd

# ===== 4. 偏移常量后移（因代码增至 308B）=====
_FAKE_FP_OFF = 0x138   # 原 0x130 不够
_FAKE_RF_OFF = 0x150   # 保持 0x18 间距；0x150+9=0x159 < 0x160(func_size)
```

**验证结果**（修复版实测）：

| 项 | 结果 |
|---|---|
| 生成长度 | **352 字节 = `func_size`**，恰好填满，无溢出 ✅ |
| 未初始化栈槽 | **0 个**（修复前 2 个）✅ |
| 栈槽赋值 | `-0x10`=p、`-0x0C`=w、`-0x08`=h、`-0x04`=buf、`-0x14`=pReadFile、`-0x18`=hFile ✅ |
| BMP 头字段偏移 | `-0x24`=biBitCount(+0x1C)、`-0x2E`=biWidth(+0x12)、`-0x2A`=biHeight(+0x16)、`-0x36`=bfOffBits(+0x0A) 全部正确 ✅ |
| `bfType` 校验 | `66 81 7D C0 42 4D` = `cmpw $0x4D42,[ebp-0x40]` ✅ |
| `biHeight` 符号 | `test/jns/neg` 取绝对值后比较 ✅ |
| 反汇编复核 | 已用 `objdump -b binary -m i386` 逐条确认 |

> 完整修复版文件见 `outputs/patchtool/tool_fixed_shellcode.py`（仅改 `build_fake_screen_shellcode` 与两个偏移常量）。

---

### 8.4 其他改动 —— ✅ 无问题

| 改动 | 核对 |
|---|---|
| `jne_rel32` / `jmp_rel32` | 编码正确（`0F 85` / `E9`），`_patch_jumps` 走 `is32=True` 分支 ✅ |
| `_FAKE_FP_OFF` 0x100→0x130、`_FAKE_RF_OFF` 0x118→0x148 | 两者间距仍为 0x18=24，`_FAKE_MAX_FP`=23 不变 ✅ |
| 互斥对新增 `(mc_broadcast_as_window, mc_fullscreen_desktop)` | 逻辑正确，二者确实冲突 ✅ |

---

### 8.5 增量结论

| 条目 | 结论 |
|---|---|
| ⑰ `fullscreen_desktop` / `mc_fullscreen_desktop` | ✅ **定位、锚点、语义均正确**（1 字节 `0x108`→`0x10c`，把黑桌面换成真实桌面）；但与 ⑯ 互斥，且不解决锁键鼠 |
| `_CodeBuilder` 新增两方法 | ✅ 正确 |
| 偏移常量后移 | ✅ 正确 |
| 互斥对 | ✅ 正确 |
| **`build_fake_screen_shellcode` 重写** | ❌ **含 2 个致命 bug + 1 个回归**：<br>① 从未解引用 `p`，宽/高/缓冲全为未初始化栈值（**必然崩溃**）<br>② `biHeight` 未取绝对值（负高度 BMP 必然校验失败）<br>③ `bfType` 用 32 位比较（一般 BMP 不满足）<br>已在 §8.3 给出完整修复代码 |

---

## §9 「不锁键鼠」专项复核（⑭ kb_lock / ⑮ mouse_lock / mc_keyblock）

> **用户实测反馈（旧版）**：该功能**半失效** —— 全屏广播启动时鼠标未被锁，但**键盘仍被锁**。

### 9.1 结论速览

**根因已定位，且是两个独立的错误叠加：**

| 条目 | 原意图 | 实际 patch 的对象 | 错误性质 |
|---|---|---|---|
| **`mc_keyblock`**（"不锁键鼠"）| 不锁键鼠 | MultiClient `FUN_0041ae10`（RVA `0x1AE10`）| **与 ⑮ 同址**，只能挡住 MultiClient 那条链路；**完全没碰 StudentLogic 的键盘锁** |
| **⑭ `kb_lock`** | 不锁键盘 | StudentLogic `FUN_10074810` = **`"DisableKeyboard"`（解锁键盘）** | **方向反了**：把“解锁”改成空操作 → 键盘反而**永久锁死** |

> 两个错误叠加的净效果：MultiClient 侧键鼠锁被挡住（鼠标锁失效 ✓），
> 但 StudentLogic 侧的 `EnableKeyboard` 仍然执行、而 `DisableKeyboard` 被废掉
> → **键盘被锁住且再也解不开** —— 与实测“只解锁鼠标、键盘仍被锁”完全吻合。

### 9.2 键盘锁的完整链路（两条独立来源）

工具只考虑了其中一条。

#### 来源 A —— `MultiClient.exe`（`mc_keyblock` / ⑮ 覆盖到了）

```
FUN_0041ae10  (RVA 0x1AE10，读 JSON 配置项 "lock")
  └─ FUN_00418c90  "MouseAndKeyBoardLock" 总开关 (汇编 0x41af0b call)
       ├─ param==0 → Enable
       │    Ō─ 0x418d57 call FUN_004162a0  "EnableKeyboard"  → LoadLibrary(L"LockKeyboard.dll") + 调导出
       │    └─ 0x418d61 call FUN_00416330  置 DAT_00513004 = 1
       └─ else     → Disable
            Ō─ 0x418d0a call FUN_004161d0  "DisableKeyboard" → 同上 DLL
            └─ 0x418d14 call FUN_00416260  清 DAT_00513004 = 0 + 起鼠标钩子线程
```

**鼠标锁实现**：`FUN_00418c10` 起 `SetWindowsHookExW(0x0E = WH_MOUSE_LL)` 低级鼠标钩子，
循环 `while (DAT_00513004 == ' ')`，退出时 `UnhookWindowsHookEx`。

**✅ 结论**：patch `FUN_0041ae10` 确实能同时断掉此处的键盘与鼠标锁 —— `mc_keyblock` 对来源 A 有效。

#### 来源 B —— `StudentLogic.dll`（**工具完全遗漏**）

```
FUN_1007fa80  "KeyBoardLock"               ├─ param==0 → FUN_10074a10 "EnableKeyboard"
                                           └─ else     → FUN_10074810 "DisableKeyboard"
FUN_100819e0  "MouseAndKeyBoardLock"       ├─ param==0 → FUN_10074a10 + FUN_10074aa0(鼠标)
                                           └─ else     → FUN_10074810 + FUN_100748a0
```

两个函数都是 `LoadLibrary(L"LockKeyboard.dll")` + 取导出 + 调用：

| 函数 | RVA | 字符串 | 作用 |
|---|---|---|---|
| `FUN_10074a10` | `0x74A10` | `"EnableKeyboard"` | **锁键盘** |
| `FUN_10074810` | `0x74810` | `"DisableKeyboard"` | **解锁键盘** |

### 9.3 ⑭ `kb_lock` 的方向性错误（关键）

**工具参数**：`module=StudentLogic.dll`、`rva=0x74810`、`orig=558bec`、`new=31c0c3`

**实际目标**：`0x74810` = `FUN_10074810` = **`"DisableKeyboard"`（解锁键盘）**

```asm
10074810: 55                push %ebp
10074811: 8b ec             mov %esp,%ebp
...
10074838: 8b cc             mov %esp,%ecx
1007483d: 68 9c eb 23 10    push $0x1023EB9C     ← "DisableKeyboard"
10074842: e8 a9 eb f9 ff    call 0x100133f0
10074847: ...                                    ← LoadLibrary(L"LockKeyboard.dll") + 调用导出
```

把入口改成 `xor eax,eax; ret` = **“解锁键盘”变成空操作**。

**后果**：广播结束时本应调用它解锁，现在解锁动作被吞掉 → **键盘保持锁定状态**。
这直接解释了用户观察到的“键盘仍被锁”。

> **对照**：`FUN_10074a10` 才是 `"EnableKeyboard"`（上锁），patch 它才能阻止键盘被锁。

### 9.4 ✅ 修正方案

#### 修正 A —— ⑭ `kb_lock` 改 patch `EnableKeyboard`

| 项 | 原工具（方向反了） | **修正后** |
|---|---|---|
| 目标文件 | `StudentLogic.dll` | `StudentLogic.dll`（不变）|
| RVA | `0x74810`（DisableKeyboard）| **`0x74A10`**（EnableKeyboard）|
| 文件偏移 | `0x73C10` | **`0x73E10`** |
| 锚点 | `558bec6aff68e083211064a1000000005083ec18a104d6281033c5508d45f464a30000000083ec188bcc8965e8689c`（47B）| **`558bec6aff68e083211064a1000000005083ec18a104d6281033c5508d45f464a30000000083ec188bcc8965e868d0eb2310`**（50B，`push $0x1023EBD0` 区分）|
| 锚点唯一性 | count=1（靠 `68 9c` 区分，但指错了函数）| **count=1**（靠 `68 d0 eb 23 10` 区分）✅ |
| `orig` / `new` | `558bec` / `31c0c3` | 同（不变）|
| 效果 | 键盘**永久锁死** ❌ | 键盘**不会被锁** ✅ |

> **踩坑点**：两函数前 32 字节**完全相同**（`count=3`），短锚点无法区分。
> 必须在锚点中包含各自的 `push $字符串地址` 指令：
> `0x10074838` 推 `$0x1023EB9C`（Disable）、`0x10074A38` 推 `$0x1023EBD0`（Enable）。

**往返验证**：用工具自身 `anchor_status` 逻辑跑 `orig → patched → orig`，还原后与原文件**完全一致** ✅

#### 修正 B —— `mc_keyblock` 补上 StudentLogic 的键盘锁

`mc_keyblock` 当前只 patch MultiClient 的 `FUN_0041ae10`（等价于 ⑮），
**不覆盖 StudentLogic 的键盘锁**。若要真正做到“不锁键鼠”，需同时处理：

```python
dict(
    key="mc_keyblock", name="不锁键鼠（MultiClient + StudentLogic）", tag="[学生端]",
    desc="同时 patch MultiClient 键鼠锁总开关 与 StudentLogic 的 EnableKeyboard",
    files=[
        # (1) MultiClient：键鼠锁总入口（原逻辑，保留）
        dict(name="MultiClient.exe", loc_type="anchor",
             md5="b8bb9b809e8f45918f6759d4cb51f5b0", size=1189376,
             points=[dict(label="键鼠锁指令",
                          anchor=bytes.fromhex("558bec6aff68c6"), anchor_off=0,
                          orig=_PROLOGUE3, new=_NOP3)]),
        # (2) StudentLogic：EnableKeyboard（★ 新增，修正方向）
        dict(name="StudentLogic.dll", loc_type="anchor",
             md5="0b79c3f65fff8c74ca74776fc730af76", size=2887680,
             points=[dict(label="EnableKeyboard 阻止上锁",
                          anchor=bytes.fromhex(
                              "558bec6aff68e083211064a1000000005083ec18a1"
                              "04d6281033c5508d45f464a30000000083ec188bcc8965e868d0eb2310"),
                          anchor_off=0,
                          orig=_PROLOGUE3, new=_NOP3)]),
    ],
),
```

> **注意**：若只修 ⑭ 而不改 `mc_keyblock`，则 MultiClient 侧键盘锁仍可能生效；
> 若只改 `mc_keyblock` 而不修 ⑭，则 ⑭ 反而会让键盘永久锁死。
> **两者必须一起修**。

### 9.5 ⑮ `mouse_lock` —— ✅ 本身正确，但与 `mc_keyblock` 重复

| 项 | 值 |
|---|---|
| RVA | `0x1AE10`（MultiClient `FUN_0041ae10`）|
| 锚点 | `558bec6aff68c6f74d0064a1...`（36B，count=1）✅ |
| 效果 | 跳过 `FUN_00418c90` → 键鼠锁都不执行 |

> ⑮ 与 `mc_keyblock` **是同一处 patch**（`mc_keyblock` 的文件偏移 `0x1A210` == ⑮ 的 RVA `0x1AE10`）。
> 二者功能重复，且**都只覆盖 MultiClient 侧**。

### 9.6 §9 结论

| 条目 | 结论 |
|---|---|
| **⑭ `kb_lock`** | ❌ **方向反了** —— patch 的是 `DisableKeyboard`（解锁），导致键盘永久锁死。应改 patch `EnableKeyboard`（RVA `0x74A10`）|
| **⑮ `mouse_lock`** | ✅ 定位正确，对 MultiClient 侧键鼠锁有效 |
| **`mc_keyblock`（"不锁键鼠"）** | ⚠️ **名不副实** —— 只 patch MultiClient 一处，**完全没覆盖 StudentLogic 的键盘锁**；且与 ⑮ 重复 |
| **用户实测"只解锁鼠标、键盘仍锁"** | ✅ 完全可解释：`mc_keyblock`/⑮ 挡住 MultiClient 键鼠（鼠标锁失效），但 StudentLogic 的 `EnableKeyboard` 仍在、`DisableKeyboard` 被 ⑭ 废掉 → 键盘锁死且解不开 |
