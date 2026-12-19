# 屏幕广播链路（二）：MultiClient 接收广播指令 → 拉起屏幕广播

> 组件：`MultiClient.exe`（学生机每生一个的本地代理/接收器，x86 PE，SHA256 `c04f76…c79a9`）
> 角色：教师广播指令在**学生机侧**的落地执行者 —— 把「广播控制命令」翻译成「开采集 / 切桌面 / 拉起 ScreenRender.exe 渲染窗口」。
> 本报告是整条链路的中枢；上游（教师端产生指令、学生端接收并转交）见 `40_teacher_originate.md`、`30_student_receive.md`；下游（ScreenRender/ScreenSender 渲染与采集）见 `20_screen_subprocesses.md`。

---

## 0. 结论速览

1. **两个入口，同一出口**：MultiClient 有两条广播指令入口 ——
   - **二进制命令通道**（`App::onMessage` @ `0x0042b8c0`，帧格式 `[cmd][f1][f2][len][data]`）：真正驱动屏幕广播的是 `0x1d/0x1f + f1=0`（`recv pmgb`，全屏/窗口广播开始）与 `0x1d/0x1f + f1=3`（`recv qygb`，区域广播开始），以及 `0x2c`（全屏切换）。
   - **JSON 命令表**（`type` 字符串 → std::function 回调，`FUN_0042b100` 注册）：`broadcast` / `broadcasttype` / `send-broadcast-type` / `can-broadcast`。
   两条入口最终都汇入 **`App::StartMulticast` @ `0x0041a3b0`**。
2. **模式整数决定一切**：`StartMulticast(mode)` 写入 `this+0x1a0`；同一整数 = 广播类型字符串 `pmgb-full`/`pmgb-rect`/`pmgb-window`。
   **实际取值只有 `{1, 2}`**（`ev_302a048a`，`onMessage` 完整反汇编：pmgb 两处 `PUSH 0x1`、qygb 两处 `PUSH 0x2`）；
   `StartMulticast` 里 `else → "pmgb-window"`（mode 既非 1 也非 2）只是**兜底分支，MultiClient 从不触发**。
   ScreenRender 侧**接受** `{0=比例窗, 1=全屏, 2=固定矩形}`，传入 `3` 会导致三支皆不命中、`local_18` 未初始化 → 建窗失败 → 进程退出（`ev_b9deaac7`，详见 `50_PATCH_UNIFIED_WINDOW.md` §19.3）。
3. **「正式拉起」= 启动 `ScreenRender.exe`**：`StartMulticast` 内部通过 `FUN_00419dd0` 用 `CreateProcess` 拉起 `ScreenRender.exe ` + 一段紧凑 JSON（`remote/local/port/decoderName/verityPort/fullscreen` 等），这是屏幕广播真正被"拉起"的那一步。
4. **全屏 vs 窗口化的核心差异在"桌面"**：
   - 全屏（mode=1）：切到专用隐藏桌面 **`NetTeachingDesktop`**（`SwitchDesktop(hTeachDesktop)`），并把桌面名 `"NetTeachingDesktop"` 传给 ScreenRender。
   - 窗口化/区域（mode=2）：**留在当前（线程）桌面**，传给 ScreenRender 的桌面提示为空串 `""`。
   - 二者的 `fullscreen` 字段值不同，决定子进程的窗口形态。

---

## 1. 对象关键字段（App 实例）

| 偏移 | 类型 | 语义 | 写入点 |
|---|---|---|---|
| `+0x34` | int | **广播种类标志（非布尔！）**：`1`=屏幕广播 pmgb、`2`=区域广播 qygb、`0`=无/已清除。`0x2c` 写入 `f1`；`recv pmgb` 置 **1**；`recv qygb` 置 **2**；停止时清 0 | 见 §2.5 |
| `+0x54` | int | **MircoStatus**（微图标状态机）。`0x7e` 写入时字面值是 `MircoStatus::CLOSEMIRCO / OPENMIRCO`(≈1/2)，但停止路径另以 1/2 区分**两套桌面切换句柄**；与 `+0x34` 是两个独立维度，勿混用 | `0x7e` 命令 |
| `+0x108` | HDESK | **hTeachDesktop**（`NetTeachingDesktop` 句柄） | 启动链初始化 |
| `+0x10c` | HDESK | hInputDesktop / 当前线程桌面 | `GetThreadDesktop` |
| `+0x110` | char | **switchFlag**（桌面切换开关：0=不切，1=切到教学桌面） | 初始化/配置 |
| `+0x114` | int | **上一次广播模式**（`FUN_004198a0` 用它判断模式是否变化） | `StartMulticast` 末尾 |
| `+0x1a0` | int | **当前广播模式** 1=full / 2=rect / 3=window | `StartMulticast` 开头 |
| `+0xc8` | obj | **ScreenRender 启动器子对象**（成员方法 `FUN_00419dd0`） | 构造期 |

> 注：早期报告把 `+0x114` 记作"初始化完成标志"，本轮修正为**上次广播模式**（依据 `FUN_004198a0` 的 `*(this+0x114) != param_1` 判定）。

---

## 2. 入口一：二进制命令通道 `App::onMessage` @ `0x0042b8c0`

解包：`cmd=buf[0]` `f1=buf[1]` `f2=buf[2]` `len=buf[3]` `data=buf[4..]`。
开头先读配置 `TransferType` / `Multicast`：`TransferType=="udpSingle" || Multicast=="true"` ⇒ `normal_path=true`（日志 `type is normal`）。

### 2.1 命令码 → 行为全表（与屏幕广播相关）

| cmd | f1 | f2 | 行为 | 日志/证据 |
|---|---|---|---|---|
| `0x30` | — | — | 传输类型/屏幕数据路径设置；`f1==0 && f2==0`→`FUN_00417370`(槽A)、`f2==1`→`FUN_004169f0`(槽B)；`f1!=0` 时 `data` 为路径 | — |
| **`0x2c`** | **模式值** | — | 写 `+0x34=f1`；`FUN_00415c00()` 判定桌面：非 Default/Winlogon/NetTeachingDesktop ⇒ `other desktop` 分支（`FUN_0042b830`+`FUN_0042ee70`）；否则 `normal set fullscreen` ⇒ **`FUN_004198a0(this, f1)` → `StartMulticast(mode=f1)`**，再 `f1==1`→`FUN_0042db00(1)`（**锁定**） | `recv fullscreen: %d` |
| **`0x1d` / `0x1f`** | **0** | — | **`recv pmgb`**：屏幕广播开始 → `+0x34=1` → **`StartMulticast(mode=1)`**（切 NetTeachingDesktop）→ `db00(1)` **锁定鼠标键盘** | `recv pmgb` / `normal screen` |
| **`0x1d` / `0x1f`** | **3** | — | **`recv qygb`**：区域广播开始 → `+0x34=2` → **`StartMulticast(mode=2)`**（不切桌面）→ `db00(1)` 后立即 `db00(0)` **抵消（不锁）** | `recv qygb` / `qygb normal screen` |
| `0x1d` / `0x1f` | 1 | — | **停止广播（全停）**：`FUN_0042db00(0)`（**解锁**）+清 4 个接收槽+`FUN_00418ed0(0)`；若 `+0x34==1` 且 `+0x54∈{1,2}` 则切回桌面并清 `+0x34` | — |
| `0x1d` / `0x1f` | 2 | — | **部分停止**：仅停 `FUN_00417470`+`FUN_00416350` 两个接收槽 | — |
| `0x12` | 0 | — | 屏幕数据帧 START：据 `FUN_00415c00()` 选正常/异常路径，路径 `data` 拼成 `base+"/"+path` | — |
| `0x12` | ≠0 | — | 屏幕数据帧 STOP：`FUN_0042db00(0)` 等 | — |
| `0x81` | 2/4 | — | 弹幕 BARRAGE start/stop | `Online SHOT/BARRAGE` |
| `0x82` | 2/4 | — | 截图 SHOT start/stop | — |
| `0x7e` | 图标ID | — | 微图标 | `id == MIRCOICON %d` |

> **要点**：`0x1d`/`0x1f` 是屏幕广播的**主控**命令，`f1` 区分「pmgb 开始(0) / 全停(1) / 部分停(2) / qygb 开始(3)」；`0x2c` 是**全屏维度**的独立开关，也会触发 `StartMulticast`。

> **`StartMulticast` 的模式参数来自硬编码 `PUSH`，不是消息字段**：汇编实证 `recv pmgb` 分支为 `PUSH 0x1`（@`0x42d0ba` 附近）→ mode=1；`recv qygb` 分支为 `PUSH 0x2`（@`0x42d8a2` 附近）→ mode=2；`0x2c` 分支传 `f1`。因此 **pmgb 恒为全屏(mode=1)、qygb 恒为区域(mode=2)**。

### 2.5 ★ 全屏广播独有的「锁定鼠标键盘」步骤

这是 pmgb 与 qygb 在 MultiClient 侧**最关键的行为差异**：

```
recv pmgb (cmd 0x1d/0x1f, f1=0)          recv qygb (cmd 0x1d/0x1f, f1=3)
  this->[+0x34] = 1                        this->[+0x34] = 2
  ... StartMulticast(this, mode=1) ...     ... StartMulticast(this, mode=2) ...
  FUN_0042db00(1)   ← 保留 → 锁定输入      FUN_0042db00(1)   ← 被下行覆盖
                                            FUN_0042db00(0)   ← 抵消 → 输入不锁
```

**加锁语义（按 `FUN_00418c90(param)` 实证，注意是"0=锁"）**：

| `FUN_0042db00(N)` | `FUN_00418c90(N)` 分支 | 日志 | 动作 |
|---|---|---|---|
| **`N = 1`（≠0）** | `DisableKeyboard` + `EnableMouseHook` | `MouseAndKeyBoardLock Disable()`（措辞误导，实际是**加锁**） | 卸载 `LockKeyboard.dll!EnableKeyboard`，装载 `DisableKeyboard`；`DAT_00513004=1` → **关闭** `SetWindowsHookExW(WH_MOUSE_LL=0xe)` 的持久循环 ⇒ **鼠标、键盘都被锁** |
| **`N = 0`** | `EnableKeyboard` + `DisableMouseHook` | `MouseAndKeyBoardLock Enable()`（实际是**解锁**） | 调用 `LockKeyboard.dll!EnableKeyboard` 恢复键盘；`DAT_00513004=0` → 进入 `while(DAT_00513004=='\0') PeekMessage/DispatchMessage` ⇒ **鼠标、键盘恢复** |

底层实现：
- **键盘**：动态加载 `LockKeyboard.dll`，按需取 `DisableKeyboard` / `EnableKeyboard` 导出（`FUN_004161d0` / `FUN_004162a0`）。
- **鼠标**：`SetWindowsHookExW(0xe /*WH_MOUSE_LL*/, FUN_00418780, hmod, dwThreadId)`（`FUN_00418780` 内 `0x0041xxxx` 附近），由全局标志 `DAT_00513004` 与消息泵循环共同控制启停（`FUN_00416330` 置 1 停钩子、`FUN_00416260` 清 0 进泵）。

> **结论（与用户描述一致）**：
> - **全屏广播**：`mode=1` → `StartMulticast` 切到 `NetTeachingDesktop` 桌面；随后 `db00(1)` 落定 ⇒ **锁定鼠标键盘 + 切换新桌面**。
> - **区域/窗口广播**：`mode=2` → `StartMulticast` 留在当前线程桌面（不切）；`db00(1)` 被紧随的 `db00(0)` 抵消 ⇒ **不锁鼠标键盘 + 不切桌面**。
>
> 另注：`0x2c`（全屏命令）路径同样以 `f1` 决定 `FUN_004198a0(this,f1)` 的 mode，并在 `f1==1` 时 `db00(1)` 锁定，与 pmgb 一致。

### 2.2 `recv pmgb` 与 `recv qygb` 分支的公共收尾

`recv pmgb`（f1==0）分支：
```
*(this+0x34) = 1;                       // 强制全屏状态
if (FUN_00415bf0()==0)  -> "other desktop" -> FUN_0042b830 + FUN_0042ee70
else if (FUN_00415c00()==0) -> "other desktop" ...
else {                                   // "normal screen"
    if (normal_path || !FUN_0042b5e0())
        StartMulticast(this, [路径...]);          // 正常组播
    else
        StartMulticast(this, [路径...]) + "udpSingle mutiTeacherIp %s";
    FUN_0042db00(1);
}
if (*(this+0x54)==2) { ... "NetTeachingDesktop" ... FUN_0042e790(_,1) }
else if (*(this+0x54)==1) { ... }
```
`recv qygb`（f1==3）分支结构相同，日志换成 `qygb normal screen`。

---

## 3. 入口二：JSON 命令表（`FUN_0042b100` 注册）

命令表 = 「字符串键 → std::function 回调」。广播相关键：

| `type` | 方向 | 构建/处理 | 语义 |
|---|---|---|---|
| `regedit-broadcast` | MultiClient → 127.0.0.1 | `FUN_00418ed0(int)` | 注册当前广播状态 `{"type":"regedit-broadcast","broadcast":N}` |
| `send-broadcast-type` | MultiClient → 127.0.0.1 | `FUN_00418d80(type,start)` | 上报广播类型 `{"type":"send-broadcast-type","broadcasttype":"pmgb-full","start":1}` |
| `can-broadcast` | 查询 | 命令表 | 是否允许广播 |
| `broadcast` / `broadcasttype` | — | 命令表 | 广播/广播类型键 |

> 这两个 JSON 都是 **MultiClient 主动外发到 `127.0.0.1`**（即 `LissHelper.exe` UDP 8045 / 本地 RPC），作用是**向 LISS 策略层登记/上报广播类型**，不是触发源。触发源是入口一的二进制命令。

`FUN_00418d80` 伪代码骨架：
```
json j = {};
j["type"]          = "send-broadcast-type";
j["broadcasttype"] = <param>;
j["start"]         = <param>;
send("127.0.0.1", j.dump());   // FUN_0041af60 → FUN_0041ba30
```
`FUN_00418ed0` 同构，但键为 `type=regedit-broadcast` / `broadcast=<int>`。

---

## 4. 中枢：`App::StartMulticast` @ `0x0041a3b0`

调用者：`FUN_004198a0`（模式切换重启）、`FUN_0042b3d0`（`StartCheckDesktop` 后台线程）、`App::onMessage`（4 处）。

### 4.1 逻辑（按伪代码还原）

```c
void StartMulticast(App* this, int mode /*栈+0x54*/, ...路径/教师IP等) {
    log("do ->>>>:%s", "");
    this->mode = mode;                                   // +0x1a0
    // ① 上报广播类型到 127.0.0.1（LissHelper）
    if (mode==1)      FUN_004197a0("pmgb-full");
    else if (mode==2) FUN_004197a0("pmgb-rect");
    else              FUN_004197a0("pmgb-window");
    FUN_00418ed0(0);                                     // ② regedit-broadcast broadcast=0

    if (this->switchFlag /*+0x110*/ == 0) {
        // ③-A 不切桌面：开屏幕采集 + 常规拉起
        build("dmt_screen_open"); FUN_00419810();
        FUN_00419dd0(this+0xc8, /*desktopHint=""*/);   // 拉起 ScreenRender.exe
    } else if (mode == 1) {
        // ③-B 全屏：切到 NetTeachingDesktop
        FUN_00418ed0(1);
        if (desktopName==L"Default") this->hInputDesktop = GetThreadDesktop(...);
        if (this->switchFlag) SwitchDesktop(this->hTeachDesktop /*+0x108*/);
        FUN_00419dd0(this+0xc8, /*desktopHint="NetTeachingDesktop"*/);
    } else {
        // ③-C 矩形/窗口：留在当前线程桌面
        this->hInputDesktop = GetThreadDesktop(GetCurrentThreadId());
        if (this->switchFlag) SwitchDesktop(this->hInputDesktop);
        FUN_00419dd0(this+0xc8, /*desktopHint=""*/);
    }
    this->lastMode = mode;   // +0x114；并缓存路径/教师IP 等入参
}
```

### 4.2 模式 → 广播类型字符串（`FUN_004197a0` → `FUN_00418d80`）

| mode (`+0x1a0`) | 字符串 | 含义 | MultiClient 是否实际传入 |
|---|---|---|---|
| 1 | `pmgb-full` | 全屏广播 | ✅ `0x42CF5B` / `0x42D042` 两处 `PUSH 0x1` |
| 2 | `pmgb-rect` | 矩形区域广播 | ✅ `0x42D748` / `0x42D82F` 两处 `PUSH 0x2` |
| 其它（含 3） | `pmgb-window` | 窗口广播 | ❌ 兜底分支，**从不触发** |

> 这张表证明：`pmgb-window` 这个字符串在本版本里是死代码路径。
> MultiClient 侧不存在「窗口广播」这个独立模式 —— 窗口/区域的差别全部由
> ScreenRender 依据 `fullscreen` 字段（+裁剪区域）自行决定。
> 佐证：`ev_302a048a`（`onMessage` 完整反汇编）。

### 4.3 模式切换重启 `FUN_004198a0(this, mode)`
```
if (FUN_00418760(this+0xc8) /*已在广播*/ && *(this+0x114) != mode) {
    FUN_0041aa00(this+0xc8);        // 停旧广播
    FUN_00428f10(10);               // 轻微停顿/清理
    ... 传 路径/教师IP ...
    StartMulticast(this, mode);     // 用新模式重启
}
```
即：广播进行中改变模式（例如全屏↔窗口）会**先停后起**。

---

## 5. 「正式拉起」：`FUN_00419dd0` 启动 ScreenRender.exe

`FUN_00419dd0`（`this` = `App+0xc8` 启动器对象）：
1. 若未在运行：`this[8]=0` 判定后先 `FUN_00413640("")`、`FUN_00419260()`；
2. `FUN_00419260()` = **单实例**：`FUN_00423710(L"ScreenRender.exe")` 检测，已存在则 `FUN_00423930(L"ScreenRender.exe")` 结束旧进程；
3. `FUN_00416780(local_5c, "ScreenRender.exe ")` 作为命令行前缀；
4. 用 JSON writer 构造参数对象并 `FUN_004d59c0` 序列化，再**逐个字符去掉 `\t`**（压缩美化 JSON）；
5. `FUN_00402d40("ScreenRender.exe " + compactJson)` 拼成完整命令行；
6. `FUN_00423b10(...)` 执行创建（CreateProcess 封装）。

### 5.1 传给 ScreenRender 的 JSON 字段

| 键 | 来源 | 说明 |
|---|---|---|
| `teacher_ip` | 栈 arg | 教师机 IP |
| `remote` | 栈 arg | 远程（组播/发送端）地址 |
| `port` | short arg | 端口 |
| `local` | 栈 arg | 本地绑定地址 |
| `decoderName` | 栈 arg | 解码器名（avcodec） |
| `verityPort` | short arg | 校验端口（`ScreenUdpVerityPort`） |
| `fullscreen` | 栈 arg | **全屏标志**（决定子进程窗口形态） |

> `ScreenRender.exe` 侧期望 `argc==2`，把 `argv[1]` 当 JSON 解析（详见 `20_screen_subprocesses.md`）。`teacher_ip` 为 MultiClient 额外附带、ScreenRender 可能忽略的键。

---

## 6. 全屏 vs 窗口化：逐层差异对照

| 维度 | 全屏（mode=1） | 区域/窗口（mode=2，两者同路） |
|---|---|---|
| 广播类型串 | `pmgb-full` | `pmgb-rect`（`pmgb-window` 仅兜底，实际不触发） |
| 桌面 | **切到 `NetTeachingDesktop`**（`SwitchDesktop(+0x108)`） | 留在当前线程桌面（`GetThreadDesktop→+0x10c`） |
| desktopHint 入参 | `"NetTeachingDesktop"` | `""` |
| `fullscreen` 字段（传给 ScreenRender） | `1`（=mode 原值） | `2`（=mode 原值；`==0` 的比例窗分支 MultiClient 不走） |
| `regedit-broadcast` | 全屏分支发 `broadcast=1`；其余 `broadcast=0` | `broadcast=0` |
| 触发命令 | `0x1d/0x1f f1=0`（pmgb）或 `0x2c f1=1` | `0x1d/0x1f f1=3`（qygb） |

> **「区域广播(rect)」与「窗口广播(window)」在 MultiClient 层完全同路**：都走 `qygb` 分支、都传 `mode=2`、都不切桌面。
> 二者的矩形裁剪差异完全下沉到 ScreenRender（见 `20_screen_subprocesses.md`）。
> 因此若要让屏幕广播「窗口化」，**不要在 MultiClient 侧找 mode=3**，而应改传给 ScreenRender 的 `fullscreen` 字段
> （方案 F，见 `50_PATCH_UNIFIED_WINDOW.md` §19）。

---

## 7. 停止路径

| 触发 | 行为 |
|---|---|
| `0x1d/0x1f f1=1` | `FUN_0042db00(0)` + 清 4 个接收槽（`FUN_0041aa00`×4）+ `FUN_00418ed0(0)`；若全屏且 `+0x54∈{1,2}` 切回桌面并清 `+0x34` |
| `0x1d/0x1f f1=2` | 仅停 `FUN_00417470`+`FUN_00416350`（部分停止） |
| `0x2c f1=0` | `FUN_004198a0(this,0)`（切非全屏）+ `FUN_0042db00(0)` |
| `0x12 f1≠0` | 屏幕数据帧停止 |

---

## 8. 后台守护线程 `FUN_0042b3d0`（`StartCheckDesktop`）
循环每 100ms 检查：若到达目标桌面（`FUN_00415bf0` && `FUN_00415c00`）则记录 `[DataLogic][StartCheckDesktop][FullScreen][%d]` 并再次 `StartMulticast(this, fullscreen)`；若 `+0x34==1` 则恢复 `FUN_0042db00`。作用：**广播拉起后持续保证桌面/全屏状态正确**。

---

## 9. 证据索引（Ghidra/REA）

| 函数 | 地址 | 作用 |
|---|---|---|
| `App::onMessage` | `0x0042b8c0` | 二进制命令分派 |
| `App::StartMulticast` | `0x0041a3b0` | 广播启动中枢 |
| `StartMulticast` 重启封装 | `0x004198a0` | 模式切换 |
| 上报广播类型 | `0x004197a0` → `0x00418d80` | `send-broadcast-type` |
| 注册广播状态 | `0x00418ed0` | `regedit-broadcast` |
| ScreenRender 启动器 | `0x00419dd0` | 构造 JSON + CreateProcess |
| 单实例结束旧进程 | `0x00419260` → `0x00423710`/`0x00423930` | 杀旧 ScreenRender |
| 命令行前缀 | `0x00416780` | `"ScreenRender.exe "` |
| 桌面名判定 | `0x00415c00` | Default/Winlogon/NetTeachingDesktop |
| 桌面检查线程 | `0x0042b3d0` | StartCheckDesktop |

（REA evidence_id 见文末 §10，由 Ghidra 会话复核后补入。）

---

## 10. REA 复核记录（REA 6.7.0 + Ghidra 12.1.3，target=`MultiClient.exe`）

对下列函数执行 `analyze_function`（detail=summary），取得权威 evidence_id；伪代码与第 2–8 节一致：

| 函数 | 地址 | evidence_id |
|---|---|---|
| `App::StartMulticast` | `0x0041a3b0` | `ev_b9788b154fa3ae4812008c454c9e2dcc77b82e751b37de056fe4828c1f73cd07` |
| `App::onMessage` | `0x0042b8c0` | `ev_d8f9f5a6cceb0453d40e990ad97bd8066169f3fdf0d0868a180beed05ddaf636` |
| ScreenRender 启动器 `FUN_00419dd0` | `0x00419dd0` | `ev_d89744888dd871c80da69ae962b748195ea0e39073b0747b23b574a41939a13d` |
| 单实例 `FUN_00419260` | `0x00419260` | `ev_18a7bc607910d0dcdbd05696457d8a0837119ed7e2be424d76d6751289747212` |
| `regedit-broadcast` `FUN_00418ed0` | `0x00418ed0` | `ev_86ee0743c938251cab3f3ac14db3549a6cf37b6f00ecc1f15161615d6bbcdfe8` |
| `send-broadcast-type` `FUN_00418d80` | `0x00418d80` | `ev_8acc5b2895acf5a5276bc821c30f9bfc50886160a5cad9258feb03ca1cd34b63` |
| 桌面检查线程 `FUN_0042b3d0` | `0x0042b3d0` | `ev_9db5485105685b9fa2f4b624c7cc85cc6f224ecc7112f92b7b01d6aae2c31ea7` |

> 说明：以上为 Ghidra 静态反编译证据，**不代表运行期执行观察**；调用关系（谁调谁）来自 `decompiled_all_functions.txt` 全量函数体内的交叉引用扫描 + 上述 dossier 的 callees/callers。

---


### 10.1 锁定/解锁链证据（本轮新增）

| 函数 | 地址 | 作用 | evidence_id |
|---|---|---|---|
| `FUN_0042db00(int)` | `0x0042db00` | 构造 `{"lock":N}` 并调用锁控制器 | `ev_0608acdba8009709fa428ee702c7eb4bae0e7a2cca3f045aa80af9c0edc43fb4` |
| `FUN_0041ae10` | `0x0041ae10` | 解析 JSON `lock` 字段 → `FUN_00418c90` | `ev_4657969038cc0acba18027aa0707860a5ee3f310ce55cf913d922d4365e5e73b` |
| `FUN_00418c90` | `0x00418c90` | **锁控制器**：0=锁 / ≠0=解锁 | `ev_5a5c6974d800020e528ef24236854bdf9df3f49e7a418a93eebd29bb626482e2` |
| `EnableKeyboard`(LockKeyboard.dll) | `0x004162a0` | 恢复键盘 | `ev_e81c55efcc87cb4c5863c588075673b2ae7f13c679c43d88550bbdb7dfd8d01b` |
| `DisableKeyboard`(LockKeyboard.dll) | `0x004161d0` | 禁用键盘 | `ev_cab3e60f0743a0cdfb19932bc05765d7da6c52b08c99b1b5ad8081184cde0a88` |
| 鼠标钩子启停标志 | `0x00416330` | `DAT_00513004=1`（停钩子/锁） | `ev_7654ea629ce77a26b1957168c110d1b4ab6d617229b0513f906d24fedce81e09` |
| `App::onMessage`（权威伪代码） | `0x0042b8c0` | 分支与 PUSH 常量 | `ev_874b1040f954c0c16abddb82604f440c1dbd170282ac3f655e946bebe17c64d4` |
| `App::StartMulticast`（权威伪代码） | `0x0041a3b0` | mode 分支与桌面切换 | `ev_4c356bdcd9bf2677c3d32d6de30f612fc241a5007cbe44315d07fd07e12b2324` |

## 11. 其它广播类型是否走同一入口（closeall / yygb / xsys / hpsj）

- **`pmgb`（屏幕广播）**：是，走 `0x1d/0x1f f1=0` → `StartMulticast`（本报告主线）。
- **`qygb`（区域广播）**：是，走 `0x1d/0x1f f1=3` → `StartMulticast`（mode=2）。
- **`closeall`（全部关闭）**：不单独成命令；由 `0x1d/0x1f f1=1`（全停）/`0x2c f1=0` 实现，属停止路径。
- **`yygb`（音视频广播）**：**不在 MultiClient 的 `StartMulticast` 内** —— 屏幕画面之外的音视频由独立子进程族（`AudioSender/AudioRender/VideoTechConsole/VideoTechUi`）承担，MultiClient 只经 `FUN_00418ed0`/`FUN_00418d80` 向 LissHelper 登记类型。
- **`xsys`（学生演示）/ `hpsj`（黑屏肃静）**：属**教师端广播类型**（`MMPCSendBroadcastType`），学生机侧对 `xsys` 是"被我方投屏"、`hpsj` 是黑屏，二者不进入 `StartMulticast` 的屏幕采集渲染链，而走学生端准备动作（见 `30_student_receive.md`）。

> 结论：MultiClient 的屏幕采集/渲染拉起只由 **pmgb / qygb（+ 0x2c 全屏）** 驱动；其余类型在别处分流。

---

## 12. 未解 / 待确认

- `+0x54`（MircoStatus）与 NetTeachingDesktop 的 1/2 分支精确语义（微图标状态机？）。
- `0x2c` 的 `f1` 与 `mode` 是否严格等价（`0x2c f1=2` 是否等于 rect？现有证据表明确为"全屏状态"，但会直接传入 `StartMulticast`）。
- `ScreenUdpVerityPort`/`verityPort` 的取值来源与校验协议（下沉到 ScreenRender）。
- 上游如何选择 0x1d/0x1f 与 f1（pmgb/qygb）——见 `30_student_receive.md`。
