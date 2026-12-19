# 屏幕广播：全类型统一走「窗口广播」链路的 Patch 方案（v2 · 已用 REA 复核）

> 目标：让 `pmgb-full` / `pmgb-rect` / `pmgb-window` **全部**落到窗口广播那一档
> —— (1) 不锁鼠标键盘 (2) 窗口化显示 (3) 不切换新桌面
>
> **推荐方案：F（改 `fullscreen` 启动参数，1 处 3 字节）** —— 见 §19。
> 不改控制流、对区域/窗口广播零影响、与「不切桌面」天然兼容。
>
> ~~原推荐方案 E（改分发点，1 处 5 字节）~~ —— 见 §2。仍可用，但已被方案 F 取代。
>
> 依据：[`10_multiclient_receive.md`](10_multiclient_receive.md) §2.5 / [`20_screen_subprocesses.md`](20_screen_subprocesses.md)
> 工具：`tools/patch_broadcast_window.py`（已实测：校验通过 / 生成成功 / 可回滚）

---

## ⚠️ 0. 勘误：本文件 v1 的 patch 点写错了

v1 给出的「改一个字节 `FOff 0x2C4C6` 即 `PUSH 1→2`」**是错的**，原因是我混淆了两个相邻的 `PUSH 1`：

| 地址 | 反汇编 | 真实含义 |
|---|---|---|
| `0x42CF5B` | `PUSH 1` → `CALL 0x0041A3B0` | **mode**（广播模式参数）← v1 漏掉了它 |
| `0x42D0C5` | `PUSH 1` → `CALL 0x0042DB00` | **锁参数**（0=解锁、≠0=加锁）← v1 改的是这个 |

把锁参数从 `1` 改成 `2` 后**仍然非零**，锁仍生效；而真正的 `mode` 还是 1，广播仍走全屏分支。
**即 v1 的产物不会有任何预期效果**（与此前审计报告 ⑯ 的"实测无效"同因）。

本 v2 已用 REA `read_function_instructions` 取得 `onMessage` 完整权威反汇编（证据 `ev_1eb715f4…`）逐个核对。
后续据用户提示改为**从分发点入手**（方案 E，§2），比三点改法更彻底。

---

## 1. 权威反汇编（`FUN_0042b8c0` = `App::onMessage`，REA 证据）

```asm
; ===== pmgb 分支（cmd 0x1D/0x1F, f1=0）=====
0x42ceb4: MOV dword ptr [EAX+0x34], 1      ; 标记"屏幕广播"
0x42cf5b: PUSH 0x1                          ; ★ mode = 1（全屏）
0x42cfd9: CALL 0x0041a3b0                   ; StartMulticast(mode=1)
0x42d0c5: PUSH 0x1                          ; ★ 锁参数 = 1（加锁）
0x42d0cd: CALL 0x0042db00                   ; lock(1) → 锁鼠标键盘

; ===== qygb 分支（cmd 0x1D/0x1F, f1=3）=====
0x42d6a1: MOV dword ptr [EAX+0x34], 2      ; 标记"区域广播"
0x42d748: PUSH 0x2                          ; ★ mode = 2（区域/窗口）
0x42d8ad: CALL 0x0041a3b0                   ; StartMulticast(mode=2)
0x42d8b2: PUSH 0x1                          ; 锁参数 = 1（加锁）
0x42d8ba: CALL 0x0042db00
0x42d963: PUSH 0x0                          ; ★ 解锁（覆盖上一步）
0x42d96b: CALL 0x0042db00
```

> **关键**：`mode` 与「锁参数」是两个完全不同的 `PUSH 1`。要到"窗口链路"必须**同时**改 mode（改走 else 分支）和锁参数（改 0）。

---

## 2. ⭐ 首选方案 E：在分发点把 pmgb「改判」成 qygb

你的思路是对的，而且比我前面的做法更好。MultiClient 收到广播帧后确实**先分类、再分流**：
`f1`（帧第 2 字节）决定走 pmgb 块还是 qygb 块，两条块各自完成"上报类型 / 通报 regedit / 切桌面 / 拉起 ScreenRender / 加锁或解锁"。
所以**只要让 pmgb 帧走进 qygb 那一块**，全部下游行为自动整体变成窗口广播。

### 2.1 分发结构（REA 权威反汇编）

```asm
; cmd 判定
0x42cc62: CMP [EBP-0x224], 0x1D ; 0x42cc69 JZ  0x42cc78
0x42cc6b: CMP [EBP-0x224], 0x1F ; 0x42cc72 JNZ 0x42d98e   ; 非广播帧直接返回
; f1 串行判定
0x42cc78: CMP [EBP-0x224], 0        ; ← pmgb 判定
0x42cc7f: JNZ 0x42d2aa
0x42cc85: <pmgb 块体> ... 0x42d2a5: JMP 0x42d98e
0x42d2aa: CMP f1,1 ; JNZ 0x42d403   ; 全停
0x42d403: CMP f1,2 ; JNZ 0x42d465   ; 部分停
0x42d465: CMP f1,3 ; JNZ 0x42d98e   ; ← qygb 判定
0x42d472: <qygb 块体>                ; 目标
```

> `f1` 槽 `[EBP-0x224]` 在 `onMessage` 内共出现 11 次：1 次写入（`0x42b9eb` 从头解包）+ 4 次分类比较
> + 6 次被 `cmd==0x2C/0x7E/0x81/0x9D` 等**其它分支**当作各自参数读取（那些分支不经过广播块，互不影响）。

### 2.2 改法（1 处，5 字节）

在 **pmgb 块入口**用 `JMP` 覆盖两条仅服务于 pmgb 块内日志的参数准备指令，直接跳进 qygb 块体：

| 项 | 值 |
|---|---|
| 文件偏移 | `0x0002C085` |
| VA | `0x42CC85` |
| 原始 | `83 EC 18 8B CC`（`SUB ESP,0x18` / `MOV ECX,ESP`） |
| 新值 | `E9 E8 07 00 00`（`JMP 0x42D472`） |
| 跳转验算 | `0x42CC85 + 5 + 0x7E8 = 0x42D472` ✅ |

**为什么安全**：被覆盖的两条只用于给紧随的 `PUSH 0x4F0140`（`"recv pmgb"` 日志）准备 `std::string` 栈参；
而 `0x42D472` 起是 qygb 块体，它会自己重新 `SUB ESP,0x18`。**栈平衡不受影响**，且不产生悬空压栈。

### 2.3 效果（一站式）

| 环节 | 原 pmgb | 改判后（走 qygb 块） |
|---|---|---|
| `+0x34` 状态 | 1 | **2** |
| `StartMulticast` mode | 1（全屏分支：`SwitchDesktop` + `regedit-broadcast(1)`） | **2**（else 分支：**不切桌面**、`regedit-broadcast(0)`） |
| 传给 ScreenRender `fullscreen` | 1 → `WS_POPUP` 全屏 | **2** → `0xC40000` 带边框窗口 |
| 键鼠锁 | `PUSH 1` 落定 → **锁** | `PUSH 1` 后 `0x42D963 PUSH 0` **抵消 → 不锁** |
| 上报 broadcasttype | `pmgb-full` | `pmgb-rect` |

**一处改动即同时满足三项要求，且不残留任何全屏状态**（`+0x34`、mode、锁、桌面全部由 qygb 块自己收尾）。

### 2.4 代价与副作用

1. **日志文本变成 `recv qygb`**（pmgb 块内的字符串不再执行）。仅影响排障可读性。
2. **上报类型变 `pmgb-rect`**：LissHelper(8045) 策略层与日志会记为"区域广播"。若策略层对 `pmgb-full` 有专门判定需确认。
3. **只影响 `cmd 0x1D/0x1F`**：`cmd==0x2C`（全屏切换）走另一条 `CMP [EBP-0x450],1` 的独立分支，**不受本改动影响**。若该命令也会下发全屏，需再处理（见 §6 注意 1）。
4. 产物：`outputs/patch/MultiClient_window_E.exe`（1 处 5 字节，SHA256 `30e88ea9…`）。

### 2.5 ⚠️ 一次失败的尝试（留档）

最初想"把 `0x42CC78` 的 `CMP f1,0` 立即数 `0` 改成 `3`"——**这是无效的**：
那只是改"比较值"，`f1` 仍是 0；于是 0/1/2/3 四处全部不匹配，最后 `JNZ 0x42D98E` 直接返回，**广播完全不处理**。
必须像方案 E 那样改变**控制流**（跳进 qygb 块），而不是改判定常量。

---

## 3. 备选方案 B：改三处参数

| # | 文件偏移 | VA | 原始 | 新值 | 语义 | REA 证据 |
|---|---|---|---|---|---|---|
| 1 | `0x0002C2B7` | `0x42CEB7` | `01` | `02` | `MOV [EAX+0x34],1 → ,2`：状态标记改成 qygb 值，使所有 `CMP [+0x34],1` 判据（`0x42C01F`/`0x42C1F5`/`0x42D337`）不再命中 | `ev_09f2b9a4…`(偏移) / `ev_fbff6d01…`(字节) |
| 2 | `0x0002C35C` | `0x42CF5C` | `01` | `02` | `PUSH 1 → 2`：**mode=2** → `StartMulticast` 走 else 分支（不切桌面、`regedit-broadcast(0)`、JSON `fullscreen=2`） | `ev_84913bd5…`(偏移) / `ev_8298a860…`(字节) |
| 3 | `0x0002C4C6` | `0x42D0C6` | `01` | `00` | `PUSH 1 → 0`：**锁参数=0** → `FUN_0042db00(0)` → `FUN_00418c90(0)` 走 `EnableKeyboard` + 清 `DAT_00513004` → 不锁 | `ev_331f8079…`(偏移) |

**三点合起来**才能同时满足「不锁 + 窗口化 + 不切桌面」。

### 2.1 为什么改 mode 就"不切桌面"

`StartMulticast` 只在 `mode==1` 时进全屏分支：

```asm
0x41a42c: CMP dword [EBP+0x58], 1
0x41a435: JNE 0x0041a455        ; mode != 1 → 跳过全屏分支
0x41a43b: PUSH 1
0x41a43d: ... CALL FUN_00418ed0 ; 全屏才发 regedit-broadcast(1)
0x41a5c8: CALL FUN_00418ed0    ; 全屏分支内的注册
0x41a62c: CALL [SwitchDesktop]  ; 全屏才切桌面
```

mode 改成 2 后 `JNE` 直接跳到 `0x41A455` → 不切桌面、不发全屏注册。

**旁路核查（REA `procedure_callees`）**：`+0x54`（MircoStatus）分支调用的 `FUN_0042e790` 的 30 个 callees 中**不含** `SwitchDesktop`（IAT `0x4eb3dc`），只调 `FUN_0042e1f0` / `FUN_0042e250` 等。
因此 pmgb 分支末尾那两处 `if([+0x54]==2/[+0x54]==1){…"NetTeachingDesktop"…}` 只做**渲染窗口放置**，不会二次切换桌面。
（`SwitchDesktop` 在 `App` 内的真正调用点仅 `0x41a62c`(mode==1 全屏分支) 与 `0x41a726`(else 分支内，受 `+0x110` 守卫) — 证据 `ev_deed80d5…`/`ev_ca939b5f…`）

---

## 4. 备选方案 C（方案 B + 兜底）

在 B 之上追加：

| # | 文件偏移 | VA | 原始 | 新值 | 语义 |
|---|---|---|---|---|---|
| 4 | `0x00019835` | `0x41A435` | `75 1E` | `EB 1E` | `StartMulticast` 的 `JNE`→`JMP`：**无论 mode 为何**都不进全屏分支 |

用途：兜住 `cmd==0x2C` 等其它 mode 来源（`0x2C` 分支的 mode 取自消息 `f1`，不受点 2 常量影响；REA 实证 `0x42BE57: CMP [EBP-0x450],1`）。
代价：语义面更大（全屏分支变成不可达），若将来需要恢复全屏广播要回滚。

---

## 5. 产物与校验（已实测）

| 产物 | 改动 | SHA256 |
|---|---|---|
| **`outputs/patch/MultiClient_window_E.exe`** ⭐ | **1 处 / 5 字节** | `30e88ea9634c81aefb4a30c83d0e0fa0f5b708b487747e74c65e30da90d2ede4` |
| `outputs/patch/MultiClient_window_B.exe` | 3 处 | `29c6efc94cd991a82a457ef77e14a8e648e9b7851bcbe75b2246e63c9a247302` |
| `outputs/patch/MultiClient_window_C.exe` | 4 处 | `9ddc8cc1565db1e50f715455062dc52a6c70de476d0165981cc1522ca8a5b7c8` |

- 文件大小不变（`1,189,376 B`），未加节、未改节表。
- 独立逐字节 diff 已确认仅上述偏移变化。
- 回滚校验：`--revert` 报 **"可安全回滚（无第三方改动）"**。

```bash
cd /opt/dockers/ghidra/ghidra
python3 tools/patch_broadcast_window.py samples/os-easy/MultiClient.exe --dry-run --scheme B
python3 tools/patch_broadcast_window.py samples/os-easy/MultiClient.exe \
        outputs/patch/MultiClient_window_B.exe --scheme B
```

---

## 6. 预期效果

| 教师端发起 | patch 前 | patch 后（方案 B） |
|---|---|---|
| 全屏 `pmgb-full` | 全屏覆盖 + 锁键鼠 + 切 NetTeachingDesktop | **带边框窗口** + 键鼠可用 + 桌面不变 |
| 区域 `pmgb-rect` | 窗口 + 不锁 + 不切 | 不变 |
| 窗口 `pmgb-window` | 窗口 + 不锁 + 不切 | 不变（见 §6 注意 2） |

---

## 7. 副作用与限制（务必阅读）

1. **`cmd==0x2C`（全屏切换命令）未被点 2/3 覆盖**：其 mode 来自消息 `f1`（`0x42BE44 MOV EDX,[EBP-0x450]; PUSH EDX`），不是常量。
   → 追加点 4（方案 C）可兜底；或另加 patch 把该 `f1` 强制改 2。
2. **`pmgb-window` 的真实 mode 未在 `onMessage` 中单独出现**。反汇编只有 `PUSH 1`(pmgb) 与 `PUSH 2`(qygb) 两个常量；`StartMulticast` 里 `mode==1→"pmgb-full"`、`==2→"pmgb-rect"`、**其它→"pmgb-window"**。说明"窗口广播"对应 **mode∉{1,2}**，很可能由 `0x2C` 命令携带别的值（如 3）进入。
   - 若 ScreenRender 收到 `fullscreen=3`：其建窗在 `==1/==0/==2` 三支之外 → **不建任何窗口**（见 `20_…` §1.2）。
   - 这只影响"教师端显式发起窗口广播"的场景；本 patch 的目标（全屏→窗口）不受影响。
3. **广播类型上报串会变成 `pmgb-rect`**（`FUN_004197a0` 依 mode 选串）→ LissHelper(8045) 策略层与日志会记录为"区域广播"。若策略层对 `pmgb-full` 有专门判定，需同步确认。
4. **PE 校验和 / Authenticode 签名失效**：分发前需重算校验和；有签名强校验时需重签。
5. **版本绑定**：patch 点绑定 SHA256 `c04f76…79a9`。其它版本脚本会 fail-closed 拒绝（`--allow-other-build` 仅在你已确认同源代码时使用）。
6. **仅静态推断，未动态验证**。`FUN_0042db00(0)`→"解锁"的结论来自 `FUN_00418c90` 的分支方向（0→`EnableKeyboard`+清 `DAT_00513004`），已用 REA 复核，但仍建议按 §7 实测。

---

## 8. 验证清单

1. **基线**：原版 → 发起全屏广播 → 应为 全屏 + 键鼠锁 + 切桌面。
2. **方案 B**：打补丁 → 同一操作 → 应为 **窗口 + 键鼠可用 + 桌面不变**。
3. **回归**：发起区域广播 → 仍窗口且不锁。
4. **回归**：发起窗口广播 → 观察是否"无显示"（对应 §6 注意 2）。
5. **停止**：广播结束 → 键鼠锁正确解除、无桌面残留。
6. **回滚**：`--revert` 应报"可安全回滚"。

---

## 9. 与既有审计报告的差异

`reports/others/08_OS_EASY_PATCHTOOL_AUDIT.md` §6.5「方案 B」建议 `0x41A435: 75 1e → 75 42`。复核结论：

- **无法解决"锁键鼠"**：它只改 `dmt_screen_open` 的类型分派；`onMessage` 里 pmgb 的 `PUSH 1; CALL 0x42DB00`（`0x42D0CD`）照常执行 → 仍锁。
- **有跨模式副作用**：`0x41A479` 是 mode=1/2/其它 的**共用汇合块**，让 mode=1 跳过去会改变 mode=2 的路径判定；且该块内含 `0x110==0` 的 `SwitchDesktop` 路径。
- **把 `FUN_00418ed0(0)` 当作"不锁键鼠"是误判**：它是 `regedit-broadcast`（上报广播状态），与输入锁无关；锁在 `FUN_0042db00`→`FUN_00418c90`→`LockKeyboard.dll`。

本方案直接改**数据源**（mode + 锁参数），比在分派分支做跳转更小且更完整。

---

## 10. REA 证据索引

| 用途 | 操作 / 地址 | evidence_id |
|---|---|---|
| `onMessage` 完整权威反汇编 | `read_function_instructions` @`0x42b8c0` | `ev_1eb715f466d0cad339f9305ed360b85411f5b7203455de15cdab1b2ab53f417d` |
| `StartMulticast` 摘要（26 BB / 344 insn） | `analyze_function` @`0x41a3b0` | `ev_b9788b154fa3ae4812008c454c9e2dcc77b82e751b37de056fe4828c1f73cd07` |
| `StartMulticast` 全屏守卫字节 | `read_bytes` @`0x41a435` = `75 1e 6a 01…` | `ev_dcc287e89b680f910c913c6328bb6224d7a48be2728d9c84fc37b7dc12cb1695` |
| pmgb mode 字节 | `read_bytes` @`0x42cf55` | `ev_8298a860e52a20226f5ce56ce90783afd3aa1319f73e20cc1c9bc01e43783f83` |
| `+0x34` 赋值字节 | `read_bytes` @`0x42ceb4` | `ev_fbff6d017f953292e0d04711fbc8c93268bcf8959357fa8a213633440ddf9876` |
| qygb mode 字节（对照） | `read_bytes` @`0x42d748` = `6a 02` | `ev_797f7ffd8e9a68cf64ed8a899ca3e6398edc0f10783bd425ff88d2cd6743be4c` |
| `+0x54` 分支不切桌面（callees 无 SwitchDesktop） | `procedure_callees` @`0x42e790` | `ev_a303575bd791415dfb60facd4e48de9fac8d112d92dbc76a0bf215ce5747c4a4` |
| f1 判定点 `CMP f1,0` | `inspect_native_instruction` @`0x42cc78` | `ev_1441082d16a78be917b0ab3c1f6659b0a796e6e149b9df4794e2565cd75e85f9` |
| qygb 判定点 `CMP f1,3` | `inspect_native_instruction` @`0x42d465` | `ev_489e86fca1e8addc315ed7e19bdb241bcf6d0dad7c210fd69148e10bd176c427` |
| qygb 块体入口 | `inspect_native_instruction` @`0x42d472` | `ev_a7cc10545969e1f26c88280480a37ee50891210691adb5e10a71810054f79367` |
| pmgb 入口被覆盖字节 | `read_bytes` @`0x42cc85` | `ev_fc026ae7c0ab7105a5e18e04f09268b09e3b5cbe05cb849cead6af1ac341e249` |
| 分发点文件偏移 | `address_to_file_offset` @`0x42cc78` | `ev_81698a99ecd9dee50c33c8800557801e2217a4ac572c638bdc18033cbc88e9d1` |
| 锁控制器 0=解锁/≠0=加锁 | `procedure_pseudo_code` @`0x418c90` | `ev_dd78d028a677ebccc216d8fc141f386a3c9e29105622ffd3427f3c14e7e6c24b` |
| 各点文件偏移 | `address_to_file_offset` | `ev_09f2b9a4…`(0x42ceb7) / `ev_84913bd5…`(0x42cf5c) / `ev_331f8079…`(0x42d0c5) / `ev_363340b7…`(0x42cf5b) |

---

## 11. OsEasyPatchTool.py 修复记录（2026-11-07）

> 文件：`OsEasyPatchTool.py`（124,828 B，SHA256 `a220d668…`），已放入工作区根目录。
> 该脚本原有「屏幕广播统一窗口化」功能，用户实测**无效**。本次按方案 E 修复。

### 11.1 原实现为什么无效

原脚本两处（内存版 ⑯ `broadcast_as_window`、文件版第 7 项 `mc_broadcast_as_window`）
都改同一处，anchor = `8b95e4fdffff8995b0fbffff`（VA `0x42BD8B`），把
`MOV EDX,[EBP-0x21c] ; MOV [EBP-0x450],EDX` 改成 `XOR EDX,EDX ; MOV [EBP-0x450],0`。

问题有两层：

1. **改错了变量**：`[EBP-0x21c]`（原 `iVar5`/`local_21c`）是**帧第 3 字节 f2**（矩形子类型），
   全程**没有任何地方读它**；真正决定流程的 `[EBP-0x224]`（f1）和 `[EBP-0x218]`（len）都没动。
   所以把 f2 清零对广播行为**零影响**——与旧审计报告 §6.5 的判断一致。
2. **注释与实现不符**：描述写"patch cmd=0x2c 分支把 fullscreen 强制为 0"，
   实际改的是 cmd 0x1D/0x1F 广播分支里的一个死变量，**根本没碰到 0x2C 分支**。

### 11.2 修复后的实现（方案 E）

| 项 | 内存版 ⑯ | 文件版第 7 项 |
|---|---|---|
| key | `broadcast_as_window` | `mc_broadcast_as_window` |
| RVA / 定位 | `rva=0x0002CC85` | anchor 定位 |
| anchor | `83ec188bcc89a5d0f9ffff` | 同左 |
| orig → new | `83ec188bcc` → `e9e8070000` | 同左 |
| 语义 | pmgb 分支入口 `SUB ESP,0x18; MOV ECX,ESP` → `JMP 0x42D472` | 同左 |

**效果**：pmgb 帧（cmd `0x1D/0x1F`, f1=0）不再走自己的全屏处理块，而是整体跳进
qygb（区域/窗口）处理块 → 一次拿到
`+0x34=2`、`StartMulticast(mode=2)`（**不切桌面**）、`fullscreen=2`（**窗口化**）、
末尾 `PUSH 0` 抵消加锁（**不锁键鼠**）。

### 11.3 修复后的校验结果（已在真实样本上实测）

| 检查项 | 结果 |
|---|---|
| 脚本 `ast.parse` 语法 | ✅ 通过 |
| anchor 在样本中命中数 | ✅ 唯一（1 次） |
| `orig` == `anchor[:len(orig)]` | ✅ 是 |
| `locate()` 定位 | ✅ `0x2C085`，无错误 |
| 应用后 `anchor_status` | ✅ `patched` |
| 应用后 JMP 目标 | ✅ `0x42D472`（精确） |
| 还原后与原文逐字节一致 | ✅ 是 |
| 旧 anchor / `2BD8B` / `31d28995` 残留 | ✅ 无 |

### 11.4 保留的既有约束

- 与 `mc_fullscreen_desktop`（⑰ 全屏桌面切换修复）的**互斥关系保留**：
  本方案让全屏分支不可达，⑰ 失去意义，二者不应同时启用。
- 内存版标注"进程重启后丢失，需持久请用「修补」第 7 项"，语义仍成立。

---

## 12. 独立复核（2026-11-07 · 应用补丁后重新反编译验证）

> 方法：把方案 E 应用到样本副本 `/tmp/MC_E_test.exe`（SHA256 `30e88ea9…`），
> **用 REA 重新打开"已打补丁的二进制"并再次反编译**，观察真实控制流 —— 而非只做字节比对。

### 12.1 检查项与结果

| # | 检查 | 方法 | 结果 |
|---|---|---|---|
| 1 | 有无跳转/调用目标落在被覆盖的 5 字节内 | 全 `.text` 扫描 E9/E8/0F8x/7x/EB 相对跳转 | ✅ **0 个**；`0x42CC85` 唯一到达路径是 `0x42CC7F` 的 `JNZ` 落空 |
| 2 | 补丁后能否正确解码 | REA `inspect_native_instruction` @`0x42CC85` | ✅ `JMP 0x0042d472`，`UNCONDITIONAL_JUMP`，`direct_destinations:["0x42d472"]` |
| 3 | **补丁后控制流是否真的翻转** | REA 反编译 `onMessage`（补丁版） | ✅ pmgb 块体消失；`f1==0` 路径现为 `if(iVar5!=0){...; if(iVar5!=3) goto}` → 直接落入 `"recv qygb"` 块 |
| 4 | `+0x34` 是否等于 2 | 字节 `C7 40 34 01…` 仍在，但 pmgb 块不再执行 | ✅ 唯一执行的是 qygb 块的 `MOV [EAX+0x34],2` |
| 5 | `StartMulticast` mode | 补丁版 `0x41a431 CMP [EBP+0x58],1` / `0x41a435 JNZ` | ✅ mode=2 → `JNZ` 跳过全屏分支，**不调** `SwitchDesktop(+0x108)` |
| 6 | 是否还会切到 NetTeachingDesktop | 两处 `SwitchDesktop` 目标对比 | ✅ `+0x108`(教学桌面) 仅在 mode==1 分支；mode=2 走 `+0x10c`(当前线程桌面)，幂等无副作用 |
| 7 | 传给 ScreenRender 的 fullscreen | `switchFlag==0` 与 `!=0` 两分支 | ✅ 两分支都用 `MOV ECX,[EBP+0x58]; PUSH ECX` → fullscreen=**2** → 带边框窗口 |
| 8 | 锁 → 解锁的覆盖是否成立 | 补丁版 `FUN_0042db00` 伪代码 | ✅ 构造 `{"lock":N}` → `FUN_0041ae10` → `FUN_00418c90`；qygb 块 `db00(1)` 后**必经** `db00(0)`（`0x42D963` 无分支越过） |
| 9 | 栈平衡 | 被覆盖指令语义分析 | ✅ 被覆盖的 `SUB ESP,0x18; MOV ECX,ESP` 只服务于 pmgb 自己的日志；`0x42D472` 起 qygb 块自会重新 `SUB ESP,0x18` |
| 10 | 脚本 anchor 唯一性与可逆性 | 真实调用 `anchor_status`/`locate` | ✅ 命中 1 次、定位 `0x2C085`、应用后 `patched`、还原后逐字节一致 |

### 12.2 补丁版 `onMessage` 的关键证据片段

```c
if ((local_224 != 0x1d) && (local_224 != 0x1f)) goto LAB_0042d98e;
if (iVar5 != 0) {
    if (iVar5 == 1) { ...全停... goto LAB_0042d98e; }
    if (iVar5 == 2) { ...部分停... goto LAB_0042d98e; }
    if (iVar5 != 3) goto LAB_0042d98e;
}
FUN_0040d4b0(auStack_80c,"recv qygb");      // ← f1==0 也落到这里
...
*(undefined4 *)((int)this + 0x34) = 2;      // +0x34 = 2
...
FUN_0041a3b0(pvVar4);                        // StartMulticast(mode=2)
...
        FUN_0042db00(1);                     // 加锁
    }
    FUN_0042db00(0);                         // ← 无条件解锁，覆盖上一行
```

> 对照：**原版**反编译里这段是 `if (iVar5 != 0) { ... }` 进入独立的 pmgb 块（含 `"recv pmgb"`），
> f1==0 走的是全屏分支。补丁版该块不再可达。

### 12.3 结论

**方案 E 经"应用后重新反编译"验证成立**：pmgb 帧的控制流确实整体汇入 qygb 处理块，
`+0x34=2`、`mode=2`（不切教学桌面）、`fullscreen=2`（带边框窗口）、`db00(0)` 解锁
四项同时生效，且不残留全屏状态。

### 12.4 仍存在的已知限制（非缺陷，是范围）

1. **`cmd==0x2C`** 走独立的 `*(this+0x34)=iVar5` + `FUN_004198a0(this,f1)` + `db00(f1==1?1:0)` 分支，
   **不受本方案影响**。若教师端会下发 `0x2C f1=1`，仍会全屏+锁。需另加 patch 点。
2. **日志文本**变为 `recv qygb`。
3. **上报类型**变 `pmgb-rect`（LissHelper 8045 侧）。

---

## 13. `cmd == 0x2C` 对应的教师端功能（溯源结论）

### 13.1 结论

**`0x2C`（`recv fullscreen: %d`）不是教师端某个独立功能按钮发出的命令；
在本样本的教师→学生信令里没有找到任何构造并发送 `0x2C` 帧的代码。**

它是 MultiClient 的**内部全屏状态通知/同步命令**：用于把"全屏态"写进 `this+0x34`
并触发 `FUN_004198a0(this, f1)` → `StartMulticast(mode=f1)`，
属于**屏幕广播（pmgb）链路内部的状态同步**，而非如"学生演示/黑屏肃静"那样的独立功能。

### 13.2 证据

| # | 事实 | 依据 |
|---|---|---|
| 1 | `0x2C` 分支写 `*(this+0x34)=f1`，再按桌面判定调 `FUN_004198a0(this,f1)`，`f1==1` 时 `db00(1)` 加锁 | `onMessage` 反汇编 `0x42bd8b` / `0x42be52` / `0x42be57-0x42be68` |
| 2 | `0x2C` 与 pmgb 共享同一出口 `StartMulticast(mode)` 与同一状态位 `+0x34` | 见 `10_multiclient_receive.md` §2.5 |
| 3 | **StudentLogic 全库无任何函数构造 `0x2C` 帧**（关键词 `fullscreen` 仅 1 处字符串，且属于 ScreenRender 启动 JSON，不是 0x2C 帧） | StudentLogic 20,562 函数伪代码全量检索 |
| 4 | StudentLogic 中 `fullscreen` 字符串（`0x1023e268`）唯一 xref 在 `FUN_1008b4d0` | `string_xrefs.jsonl` |
| 5 | `FUN_1008b4d0` 构造的是**启动 `MultiRender.exe` 的命令行**（`"MultiRender.exe "` @`0x1023e1ec`，由 `FUN_100426c0` 拉起），JSON 键为 `teacher_ip/remote/port/local/decoderName/appType/verityPort/controler_port/controler_host/fullscreen`；**原文“发给 MultiClient 启动 ScreenRender”有误**（ScreenRender 的 JSON 由 `MultiClient!FUN_00419dd0` 另生成，且不含 `des/appType/controler_*`） | REA `procedure_pseudo_code` @`0x1008b4d0`，evidence `ev_9b2912a9…`；`xrefs(0x1023e1ec)=0x1008b532`；订正记录见 `99_CONCLUSION` 台账 #21、[`60_multirender_control_8040.md`](60_multirender_control_8040.md) §7.1 |
| 6 | 该函数由**教师消息总调度器** `FUN_10076160` 在 **`type=0x13`（19）分支、`appType==1` 子分支**调用，紧邻 `"xueshengyanshi_teacher"`（学生演示）通道名 | `FUN_10076160` 反编译 L1558 / L1778 / L1791 |

### 13.3 与"学生演示(xsys)"的关系

`FUN_1008b4d0` 所在分支同时出现 `"xueshengyanshi_teacher"`（学生演示）字样，
说明 **`type=0x13 + appType==1` 这条路径**才是学生演示/被投屏类场景，
它通过启动 `ScreenRender.exe` 并传 `fullscreen` 参数来呈现画面。

也就是说：
- **`fullscreen` 这个"值"**（0/1/2/…）由教师端经 `type=0x13` 消息随 `appType` 一起下发；
- **`0x2C` 这个"命令"** 是本地侧的另一种表达方式，反编译中未见教师端使用。

### 13.4 对打补丁的实际影响

**风险很低**：既然找不到教师端构造 `0x2C` 的代码，正常广播流程不会走 `0x2C f1=1`，
因此**方案 E 不覆盖 `0x2C` 在实践中通常无害**。

但为稳妥起见（防某些版本/场景会用到），若你要求"任何情况下都不锁键鼠+不全屏"，
可以追加一点兜底 patch：

| 项 | 值 |
|---|---|
| 位置 | `0x42BE57`（`CMP [EBP-0x450],1`） |
| 原 | `83 BD B0 FB FF FF 01`（`CMP ...,1`） |
| 改 | `83 BD B0 FB FF FF 03`（`CMP ...,3`） |
| 效果 | `f1==1` 不再命中 → 走 `PUSH 0` → **解锁**（全屏分支仍由 `FUN_004198a0` 的 mode 决定） |

> 注意：这一条只改**加锁判定**，不改 `StartMulticast` 的 mode，
> 因此若 `0x2C f1=1` 真被下发，画面仍可能全屏，只是不锁键鼠。
> 若要连全屏也拦住，应改用方案 C 的 `0x41A435 JNZ→JMP` 兜底。

---

## 14. 补查：教师端完整溯源（修正 §13 的范围不足）

> §13 的结论建立在"仅做关键字检索"之上，**证据范围不足**。本节补齐 MainLogic.dll 的
> 完整调用链分析。Teacher.exe 仍仅做字符串层面核对（见 §14.5 的说明）。

### 14.1 教师端「学生演示」的完整链路

**`MainLogic!FUN_1005c1e0`** 是教师端媒体功能的总分派（按功能名分派 `ykzb`/`xsys`/`pmgb`/`wjcs`…）。
其中学生演示分支：

```c
// 1) 判定当前功能名，决定子类型
if (功能名 == L"ykzb")  local_424 = 2;      // 遥控转播
else if (功能名 == L"xsys") local_424 = 0;   // 学生演示

// 2) 组播地址段
FUN_10016740(..., L"229.1.");                // 229.1.x.x 组播段（区别于屏幕广播）
// transferType 只接受 udpSingle / multicast，其余 "not support" 抛异常

// 3) 生成广播码并下发
FUN_10008b40(&stack_fffff820, "xsys");
FUN_10065860();                              // = MMPCSendBroadcastType

// 4) 消息载荷：type=0x13, f2=0, f3=子类型
local_ac = 0x13;      // type = 19
local_a8 = 0;         // f2 = 0
local_a4 = local_424; // f3 = 0(xsys) / 2(ykzb)
```

### 14.2 与学生端的精确对齐

| 教师端字段 | 值 | 学生端 `FUN_10076160` 对应 |
|---|---|---|
| `local_ac`(type) | **`0x13`** | `iStack_3e51c == 0x13` 分支 |
| `local_a8`(f2) | `0` | `iStack_3e510 == 0` 分支 |
| `local_a4`(f3) | `0`(xsys) / `2`(ykzb) | `iStack_3e50c == 0 或 == 2` 分支 |

> 两侧字段**完全吻合**，确认 `type=0x13 / f2=0 / f3∈{0,2}` 就是学生演示+遥控转播的控制消息。
> 这正是 `FUN_1008b4d0`（构造 ScreenRender 启动 JSON）的进入条件。

### 14.3 关键：教师端 `"fullscreen"` 是**布尔**，不是 mode

REA 权威反编译 `MainLogic!FUN_10072940`（启动 `MultiRender.exe`）：

```c
local_78 = (uint)(in_stack_0000001c != '\0');   // ← 布尔归一化
FUN_1012c7c0(local_134, local_78);
FUN_1012d050(local_74, "fullscreen");
```

传入的 JSON 键集：
`teacher_ip / remote / port / local / decoderName / des / appType / verityPort / controler_port / controler_host / fullscreen`

而学生端 `StudentLogic!FUN_1008b4d0` 构造的是同构 JSON（启动 `ScreenRender.exe`），
`fullscreen` 走的是**整数写入器**（`FUN_101fc710`），语义为 0/1/2 的模式值。

> ⚠️ **两端 `fullscreen` 语义不一致**：教师端 (MainLogic→MultiRender) 是 **bool**；
> 学生端 (StudentLogic→ScreenRender) 是 **int 模式值**。这是两套独立的启动器，不要混用。

### 14.4 结论（修正 §13）

1. **`0x2C` 仍然不是教师端功能**。教师端经 `type=0x13` 下发的是**消息载荷**（f2/f3），
   不是 `0x2C` 帧。§13 的结论方向正确，但当时证据只有"关键字检索"，现在有了完整调用链支撑。
2. **教师端确有独立「学生演示(xsys)」功能**，与屏幕广播 `pmgb` 在 `FUN_1005c1e0` 中**并列分派**，
   用不同的组播段（`229.1.` vs 屏幕广播段）和不同的广播码（`xsys` vs `pmgb-*`）。
3. **学生演示的画面来源**是某个学生机（教师端指定），经 `229.1.` 组播分发，
   由学生端 `ScreenRender.exe` 呈现 —— 与你描述的"广播某个学生的屏幕"一致。
4. **对补丁的影响**：方案 E 只改 `cmd 0x1D/0x1F` 的 pmgb 分支，
   **不影响 `type=0x13` 的学生演示链路**。若你希望学生演示也走窗口化，
   需要另外处理 `FUN_1008b4d0` 传入的 `fullscreen` 值（学生端侧）。

### 14.5 关于 Teacher.exe 的说明

`Teacher.exe` 未做完整反编译（仅核对字符串）。但从架构上看，教师端功能编排在 `MainLogic.dll`
（此前报告已确认 Teacher.exe 是 DuiLib 外壳 + 授权/行为管控，媒体功能全在 MainLogic 与子进程），
因此 `FUN_1005c1e0` / `FUN_10072940` 已是教师端信令的权威落点。
若需 100% 覆盖 Teacher.exe，可另开一轮对其 20,530 函数做 `xsys`/`pmgb` 关键字回溯。

---

## 15. Teacher.exe 补查（闭合 §14.5 的证据缺口）

> 对 `Teacher.exe`（20,530 函数）做全库关键字回溯，命中 5 个函数。

### 15.1 Teacher.exe 命中清单

| 地址 | 函数 | 命中关键词 | 性质 |
|---|---|---|---|
| `0x48c070` | `FUN_0048c070` | `pmgb` / `pmgb.png` / `pmgb2.png` / `pmgb3.png` / `link_pmgb` / `xsys` / `xsys.png` … | **DuiLib UI 控件绑定**（按钮名/图标名），非信令 |
| `0x50a830` | `FUN_0050a830` | `pmgb` / `xsys` / `yydj` | **UI 状态/按钮名分派** |
| `0x56b930` | `FUN_0056b930` | `xsys` | 薄封装（`FUN_004157d0(L"xsys")`） |
| `0x582650` | `FUN_00582650` | `FindWindowW(L"MultiRenderWindowClass", …)` | **查找渲染窗口** |
| `0x585810` | `FUN_00585810` | 同上 | 查找/操作渲染窗口 |

**关键判断**：Teacher.exe 里**没有**构造广播消息载荷（`type=0x13`）或 `0x2C` 帧的代码；
它做的是 **UI 绑定 + 窗口查找**。信令编排确实在 `MainLogic.dll`（`FUN_1005c1e0`）。

### 15.2 重要修正：`MultiRenderWindowClass` 是三端共用的窗口类

| 二进制 | UTF-16 出现次数 |
|---|---|
| `Teacher.exe` | 4 |
| `ScreenRender.exe` | 5 |
| `MultiRender.exe` | 6 |
| `MainLogic.dll` | 0 |
| `MultiClient.exe` | 0 |

> 此前我在 `20_screen_subprocesses.md` 说该窗口类是 ScreenRender 专用 —— **不准确**。
> 它是 **ScreenRender / MultiRender / Teacher 共用的渲染窗口类**：
> - `ScreenRender.exe` / `MultiRender.exe` **注册并创建**它；
> - `Teacher.exe` 用 `FindWindowW` **查找**它（用于定位教师端本地预览/遥控窗口）。

### 15.3 三端功能对照总表（最终）

| 功能 | 教师端入口 | 教师端载体 | 学生端消息 | 学生端载体 |
|---|---|---|---|---|
| **屏幕广播 pmgb** | `link_pmgb` → `FUN_10065860("pmgb-full/rect/window")` | `ScreenSender.exe` | `cmd 0x1D/0x1F, f1=0` | `MultiClient` → `ScreenRender.exe` |
| **区域广播 qygb** | `link_qygb` | `ScreenSender.exe` | `cmd 0x1D/0x1F, f1=3` | `MultiClient` → `ScreenRender.exe` |
| **学生演示 xsys** | `link_xsys` → `FUN_1005c1e0` 分派 | **`MultiRender.exe`** | **`type=0x13, f2=0, f3=0`** | `StudentLogic!FUN_1008b4d0` → `ScreenRender.exe` |
| **遥控转播 ykzb** | `ykzb` → 同分支 | 同上 | `type=0x13, f2=0, f3=2` | 同上 |
| **黑屏肃静 hpsj** | `link_hpsj` → `blacksilent` | — | `type=0x0C` | `StudentLogic` 黑屏+输入锁 |

### 15.4 对补丁的最终影响

- **方案 E（改 `cmd 0x1D/0x1F` 的 pmgb 分支）**：只影响 **屏幕广播**。
- **不影响学生演示 xsys**：后者走 `type=0x13` → `StudentLogic!FUN_1008b4d0` → 启动 `ScreenRender.exe`
  并传 `fullscreen`（int）。若需学生演示也窗口化，要另改学生端 `FUN_1008b4d0` 的 `fullscreen` 取值。
- **`0x2C` 仍无教师端来源**（Teacher.exe + MainLogic.dll 双向确认）：可放心不加兜底。

---

## 16. 学生演示（xsys）会不会锁键鼠 / 全屏 / 切桌面？

### 16.1 结论速览

| 动作 | 学生演示 xsys | 依据 |
|---|---|---|
| **锁鼠标键盘** | ❌ **不会** | `type=0x13` 分支内无 `db00` 锁调用、无 `LockKeyboard.dll`；锁相关代码在 `FUN_10083d20`/`FUN_10074810`，属**黑屏肃静(type=0x0C)**路径 |
| **全屏** | ❌ **不会**（固定窗口） | `FUN_1008b4d0` 第 1 参数硬编码 `PUSH 0x0`（汇编 `0x10078e0d`）→ JSON `"fullscreen":0` |
| **切换新桌面** | ❌ **不会** | `type=0x13` 分支内无 `SwitchDesktop`；两处 `SwitchDesktop` 包装调用（`0x100781ca`/`0x100783ce`）落在 **type=0x0C** 区间 |

**结论：学生演示与全屏屏幕广播在输入/桌面/全屏三个维度上完全不同 —— 它本来就是窗口化、不锁输入、不切桌面。**

### 16.2 关键证据

**① `fullscreen` 是硬编码 0**

调用点 `0x10078e34: CALL 0x1008b4d0` 之前：

```asm
0x10078e0d: PUSH 0x0            ; ← FUN_1008b4d0 的第 1 个参数 = 0（常量）
0x10078e0f: SUB ESP, 0x18
...
0x10078e34: CALL 0x1008b4d0
```

`FUN_1008b4d0` 内对该 byte 参数做归一化：

```asm
0x1008b7c6: MOVZX ECX, byte ptr [EBP + 0x20]   ; 取该参数
0x1008b7cc: JZ  → [EBP-0x74] = 0
0x1008b7ce: MOV [EBP-0x74], 1
...
0x1008b7f8: PUSH "fullscreen" → 写入
```

因此 `fullscreen` 恒为 **0**（布尔）→ `ScreenRender` 走 `m_nFullScreen==0` 分支 → **带边框比例窗**。

**② `type=0x13` 分支内没有任何锁/桌面动作**

该分支（`0x1007868f` 起）内全部 `PUSH` 立即数为：
`0x1, 0x1000, 0x0, 0x2, 0x80, 0x3 …` —— 均为参数/长度，无锁或桌面相关调用。

调用图佐证：
- `FUN_10083d20`（含 `SwitchDesktop`）唯一调用者是 `FUN_1008d760`（定时器回调），**不在** `type=0x13` 链上；
- `FUN_1008ac40` / `FUN_1008c710`（`SwitchDesktop` 包装）的调用点 `0x100781ca` / `0x100783ce`
  位于 `type=0x0C`(黑屏) 与 `type=0x17` 之间，**不是** 0x13；
- 伴随字符串 `"bLockKeyBorad start:%d"`（`0x100781e2`）同样在该区间 → 锁键盘属黑屏肃静。

### 16.3 三方对照（最终）

| 维度 | 全屏屏幕广播 pmgb-full | 区域/窗口广播 pmgb-rect/window | 学生演示 xsys |
|---|---|---|---|
| 消息 | `cmd 0x1D/0x1F, f1=0` | `cmd 0x1D/0x1F, f1=3` | **`type=0x13, f2=0, f3=0`** |
| 锁鼠标键盘 | ✅ **锁**（`db00(1)`） | ❌ 不锁（被 `db00(0)` 抵消） | ❌ **不锁** |
| 切桌面 | ✅ **切 NetTeachingDesktop** | ❌ 不切 | ❌ **不切** |
| ScreenRender fullscreen | `1` → 全屏 `WS_POPUP` | `2` → 带边框窗 | **`0`(硬编码)** → 带边框窗 |
| 教师端载体 | `ScreenSender.exe` | `ScreenSender.exe` | `MultiRender.exe` |

### 16.4 对补丁的启示

- **方案 E 与学生演示无关**，互不影响。
- 若你观察到学生演示出现"全屏/锁输入"，那不是 xsys 本身的静态行为，
  可能来自：① 教师端同时下发了 `pmgb-full`；② 该场景实际走的是 `ykzb`(遥控转播, f3=2) 等其它子码；③ 配置项影响。
  建议实录一次确认实际消息码。

---

## 17. 「禁用屏幕广播」(⑬ / 第5项) 修复

### 17.1 原实现为什么无效

脚本两处（内存版 ⑬ `mc_screen`、文件版第 5 项）都 patch：

| 项 | 值 |
|---|---|
| 位置 | `RVA 0x2F970` / anchor `558bec51894dfc8b4dfc83c13ce84e` |
| 动作 | `55 8b ec` → `31 c0 c3`（`xor eax,eax; ret`） |

**问题：patch 的目标根本不是广播入口。** REA 确认 `FUN_0042f970` 只是：

```c
void FUN_0042f970(int p) { FUN_0042b3d0((int*)(p + 0x3c)); }
```

即一个转调壳，转去调 `FUN_0042b3d0`（= `StartCheckDesktop` 桌面检查守护线程）。
且该函数**只有一处数据引用**（`0x4f0828`，函数指针表项，与 `"TSpaceInUse"` 相邻），
**没有任何代码 call 它**。

所以把它变成 `return` 只会让「桌面检查线程」停摆 —— **完全不影响广播的接收、显示、锁键鼠、切桌面**。
这与旧审计报告 §6.5 的判断一致（"patch 在不在广播主链上的 4 行转调壳"）。

### 17.2 新方案：在帧分派处整帧丢弃

广播相关帧都从 `FUN_0042b8c0`（`App::onMessage`）的同一段分派进入：

```asm
0x42c87f: CMP cmd, 0x12          ; 屏幕数据帧
0x42c886: JNZ 0x42CC62           ; ← 不相等则去判 0x1D/0x1F
0x42c88c: ... 0x12 处理（含 db00(1) 加锁）...
0x42cc62: CMP cmd, 0x1D
0x42cc69: JZ  0x42CC78
0x42cc6b: CMP cmd, 0x1F
0x42cc72: JNZ 0x42D98E
0x42cc78: ... 0x1D/0x1F 处理（pmgb/qygb）...
0x42d98e: <函数收尾/返回>
```

**改法**：把 `0x42C886` 的 `JNZ 0x42CC62` 改为 `JMP 0x42D98E`。

| 项 | 值 |
|---|---|
| anchor | `83 bd dc fb ff ff 12 0f 85 d6 03 00 00`（13B，唯一） |
| `anchor_off` | **7**（跳过 `CMP cmd,0x12` 的 7 字节，只覆盖 `JNZ`） |
| orig | `0f 85 d6 03 00 00`（6B） |
| new | `e9 03 11 00 00 90`（6B，`JMP 0x42D98E` + NOP） |
| RVA | `0x2C886` / 文件偏移 `0x2BC86` |

**效果**：`cmd == 0x12`、`0x1D`、`0x1F` 三种帧全部直接返回 → **不显示、不锁键鼠、不切桌面**。
而 `0x30`(传输类型) / `0x2C`(全屏) / `0x7E`(微图标) / `0x81`(弹幕) / `0x82`(截图) **不受影响**（它们在 `0x12` 判定之前）。

### 17.3 补丁后反编译验证（REA，决定性证据）

对打过补丁的副本重新反编译 `FUN_0042b8c0`，函数体变为：

```c
if (local_224 == 0x30) { ... }          // 保留
else if (local_224 == 0x2c) { ... }      // 保留
else if (local_224 == 0x7e) { ... }      // 保留
else if (local_224 == 0x81) { ... }      // 保留
else if (local_224 == 0x82) { ... }      // 保留
// ← 0x12 / 0x1D / 0x1F 三个分支整体消失
local_8._0_1_ = 1;
... 收尾返回 ...
```

**三个广播分支被彻底移除，五个正常命令完整保留。**

### 17.4 与「统一窗口化」(⑯/7) 的区别

| | 禁用屏幕广播 (⑬/5) | 统一窗口化 (⑯/7) |
|---|---|---|
| 目标 | 广播**完全不生效** | 广播生效但走**窗口**链路 |
| 手法 | 帧分派处 JMP 返回 | pmgb 块入口 JMP 到 qygb 块 |
| 位置 | `0x42C886`（`JNZ`→`JMP`） | `0x42CC85`（`JMP 0x42D472`） |
| 表现 | 无画面、无锁、无切桌面 | 有窗口画面、无锁、无切桌面 |

**二者互斥**（脚本 `_MUTEX_PAIRS` 已配置 `mc_screen ↔ sr_windowed`，建议同时确保与 `mc_broadcast_as_window` 也互斥）。

### 17.5 校验结果

| 检查 | 结果 |
|---|---|
| `ast.parse` 语法 | ✅ |
| anchor 唯一性 | ✅ 1 次命中 |
| `anchor[off:off+6] == orig` | ✅ |
| `len(orig) == len(new)` | ✅ 6 == 6 |
| `locate()` | ✅ `0x2BC86` |
| 应用后 `anchor_status` | ✅ `patched` |
| JMP 落点 | ✅ `0x42D98E` |
| 还原逐字节一致 | ✅ |
| 补丁后反编译 | ✅ 三个广播分支消失、五个正常命令保留 |

### 17.6 注意

- `cmd == 0x2C`（全屏切换）**未包含**在本方案内 —— 它在 `0x12` 判定之前，且我们已确认教师端不发 `0x2C`。
  若实测发现仍有全屏，可再补 `0x42BE57`（`CMP f1,1` → `CMP f1,3`）使加锁判定失效。
- 以 `0x12` 丢弃**不会**影响正常屏幕广播之外的业务（`0x12` 仅在广播会话中存在）。
- PE 校验和/签名失效。

---

## 18. 「窗口化 + 可自选不锁键鼠 + 可自选不切桌面」三件套诊断

> 相比"一刀切禁用"，这套方案的设计意图更灵活：**三个维度独立可选**。
> 用户反馈：**半成品，部分有效、部分无效**。本节定位根因。

### 18.1 组成与定位校验

| 项 | key | 目标 | 动作 | 定位 |
|---|---|---|---|---|
| ⑥ / 第6项 | `sr_windowed` | `ScreenRender.exe` | `MOV [EDX+0x844],EAX` → `xor eax,eax;nop`（fullscreen 强制 0） | ✅ anchor 唯一 |
| ⑭ | `kb_lock` | `StudentLogic.dll` | `FUN_10074810` 入口 → `xor eax,eax;ret` | ✅ anchor 唯一 |
| ⑮ | `mouse_lock` | `MultiClient.exe` | `FUN_0041ae10` 入口 → `xor eax,eax;ret` | ✅ anchor 唯一 |
| ⑧ | `mc_fullscreen_desktop` | `MultiClient.exe` | `MOV ECX,[EAX+0x108]` → `+0x10C` | ✅ anchor 唯一 |

**四项定位、字节匹配、长度对齐全部正确**（非定位问题）。

### 18.2 有效项

| 项 | 结论 | 依据 |
|---|---|---|
| ⑥ 窗口化 | ✅ **有效** | `0x1BDA6` 正是 `m_nFullScreen` 赋值点（`+0x844` 直接来自 JSON `fullscreen`，无二次映射）；强制 0 → 走 `m_nFullScreen==0` 分支 → 带边框比例窗 |
| ⑮ 不锁鼠标 | ✅ **有效** | `FUN_0041ae10` 是 `{"lock":N}` 的解析+分发点；其唯一下游 `FUN_00418c90`（REA `procedure_callers` 确认）也只被它调用。改 `ret` 后 MultiClient 侧整条锁链（`LockKeyboard.dll` 键盘 + `WH_MOUSE_LL` 鼠标）**全部失效** |

### 18.3 无效/半有效的根因

#### ① ⑭「不锁键盘」只覆盖了一半 —— 拦不住 MultiClient 侧的键盘锁

```
StudentLogic.exe ──FUN_10074810(DisableKeyboard)──▶ LockKeyboard.dll   ← ⑭ 拦住了这条
MultiClient.exe  ──FUN_004161d0(DisableKeyboard)──▶ LockKeyboard.dll   ← ⑭ 没拦这条！
```

`MultiClient.exe` 自己也有两处加载 `LockKeyboard.dll`（`FUN_004161d0` / `FUN_004162a0`，
见 §2.5）。而**全屏广播实际执行的是 MultiClient 的 `FUN_0042db00(1)`**，
它走的是 MultiClient 自己那份 `DisableKeyboard`。

→ **⑭ patch StudentLogic 对本机全屏广播的键盘锁无能为力**。这解释了"键盘有时仍被锁"。

> 正确做法：不锁键盘应与 ⑮ 一样在 **MultiClient** 侧动手（改 `FUN_0041ae10` 即可同时覆盖键鼠），
> 或用 ⑯/方案E 让 `db00(1)` 被 `db00(0)` 抵消。

#### ② ⑧「不切桌面」把 `+0x108` 换成 `+0x10C` —— 但 `+0x10C` 在全屏分支里常常未初始化

REA 权威反汇编（`0x41a5f0` 起）：

```asm
0x41a5f0: PUSH 0x4ec24c              ; "Default"
0x41a5f9: CALL 0x402cc0              ; operator==(桌面名, "Default")
0x41a604: TEST AL,AL
0x41a606: JZ   0x41a614              ; ← 不是 "Default" 就【跳过】
0x41a608: MOV EDX,[EBP-0x44]
0x41a60b: MOV EAX,[EBP-0x58]
0x41a60e: MOV [EDX+0x10C],EAX        ; ← 只有 Default 才写 +0x10C
```

而 `+0x10C` 的**常规赋值只在 else 分支**（`mode != 1`）：

```asm
0x41a7??: +0x10C = GetThreadDesktop(GetCurrentThreadId())
```

初始化逻辑（`FUN_0040f790`）：

```c
+0x10C = GetThreadDesktop(...);              // 当前桌面
if (+0x10C != 0) {
    +0x108 = OpenDesktopA("NetTeachingDesktop", ...);
    if (+0x108 == 0) +0x108 = CreateDesktopA("NetTeachingDesktop", ...);
    if (+0x108 != 0) +0x110 = 1;             // switchFlag = 1 → 会切桌面
} else {
    +0x108 = +0x10C;                          // 回退：用当前桌面
    +0x110 = 0;
}
```

**问题**：全屏广播（`mode==1`）时，若当前输入桌面名**不等于 `"Default"`**
（比如已在 `NetTeachingDesktop`、`Winlogon`、或为其它桌面），`+0x10C` 不会被赋上"真实桌面"，
可能是**陈旧值或未初始化**。此时用它做 `SwitchDesktop` 目标 → 切到无效句柄。

→ 表现为：**有时桌面确实没切（有效），有时黑屏 / 切到错误桌面 / 切换异常（无效或副作用）**。
**这正是"部分有效"的直接原因。**

### 18.4 修正方案

#### 方案 A（推荐，最小）：不切桌面改为「让 `+0x110` switchFlag 恒为 0」

`SwitchDesktop` 的两处调用**都**受 `+0x110` 守卫：

```asm
0x41a617: MOVZX EDX, byte [ECX+0x110] ; TEST ; JZ  → 跳过 SwitchDesktop
0x41a711: MOVZX EAX, byte [EDX+0x110] ; TEST ; JZ  → 跳过 SwitchDesktop
```

只需把 `+0x110` 在 `StartMulticast` 入口处置 0（或在 `FUN_0040f790` 里让它保持 0），
**两处 SwitchDesktop 全部自动跳过**，且不影响 `+0x108`/`+0x10C` 的语义。

> 定位建议：`FUN_0040f790` 中 `+0x110 = 1` 的那条（`0x40f8??`）改 0；
> 或更稳：把 `StartMulticast` 里两处 `MOVZX [reg+0x110]` 后的 `TEST` 直接改成恒跳。
> **待下一轮给出精确字节。**

#### 方案 B：不锁键盘/鼠标统一在 MultiClient 侧

弃用 ⑭（StudentLogic），统一用 ⑮（MultiClient `FUN_0041ae10`），
即可一次性覆盖**键盘+鼠标**两条链路。

#### 方案 C：直接用 ⑯/方案E

让 pmgb 走 qygb 链路 —— 不切桌面、窗口化、末尾解锁，一步到位（但不可分项选择）。

### 18.5 建议的「可自选」组合

| 想要的效果 | 应选 | 不要选 |
|---|---|---|
| 窗口化 | ⑥ `sr_windowed` | — |
| 不锁键鼠 | ⑮ `mouse_lock`（**不要用 ⑭**） | ⑭ `kb_lock`（只覆盖 StudentLogic，不全） |
| 不切桌面 | 新方案 A（`+0x110` 恒 0） | ⑧ `mc_fullscreen_desktop`（`+0x10C` 未初始化） |

> 注意 ⑧ 与 ⑯ 互斥（脚本已配）；若采用新方案 A，应**移除**⑧。

### 18.6 修正方案 A 的精确 patch 点（不切桌面，推荐）

**目标**：让 `+0x110`（switchFlag）恒为 0 —— 两处 `SwitchDesktop` 自然全部跳过，
且**不触碰** `+0x108` / `+0x10C` 的语义（避免 ⑧ 的未初始化问题）。

**定位**（REA `read_bytes` @`0x40fb55` 实测，并已用 `anchor_status` 双态验证）：

```
FOff 0x0EF5F : C6 80 10 01 00 00 01   ; MOV byte ptr [EAX+0x110], 1
                                 ^^ 立即数，唯一
```

| 项 | 值 |
|---|---|
| 文件偏移 | anchor 起点 `0x000EF5A`；实际变动字节在 `0x000EF65`（`01`→`00`） |
| VA / RVA | anchor 起点 `0x40FB5A` / `0xEF5A`；变动字节 `0x40FB65` / `0xEF65` |
| 语义 | `+0x110 = 1` → `+0x110 = 0`（switchFlag 恒 0） |
| anchor（12B，唯一） | `75 0a 8b 45 d4 c6 80 10 01 00 00 01` |
| `anchor_off` | 0（整块替换） |
| orig | `75 0a 8b 45 d4 c6 80 10 01 00 00 01` |
| new | `75 0a 8b 45 d4 c6 80 10 01 00 00 00` |

> **为什么必须用 12 字节 anchor**：`FUN_0040f790` 里还有一处 `+0x110 = 0` 的赋值（FOff `0xEDBC`），
> 其字节序列 `8b45d4c680100100 00` 与本处的目标值（`...00`）**完全相同**。
> 若只用 10 字节 anchor，`anchor_status` 会因 `patched` 态先命中 `0xEDBC` 而**误判为"已打过补丁"**，
> 导致 `locate()` 返回错误偏移（实测复现，已修正）。
> 加上前缀 `75 0a`（`JNZ +0x0A`）后两态均可唯一区分。

**效果验证逻辑**：

```asm
; StartMulticast 内两处 SwitchDesktop 都被 +0x110 守卫
0x41a617: MOVZX EDX, byte [ECX+0x110] ; TEST EDX,EDX ; JZ → 跳过
0x41a711: MOVZX EAX, byte [EDX+0x110] ; TEST EAX,EAX ; JZ → 跳过
```

`+0x110` 恒 0 ⇒ 两处都跳过 ⇒ **全屏广播不再切换任何桌面**，
且 `+0x108`（NetTeachingDesktop）仍正常创建（不影响 ScreenRender 的窗口宿主判断）。

> 该点替代 ⑧ `mc_fullscreen_desktop`，且**可单独叠加** ⑥（窗口化）+ ⑮（不锁键鼠），
> 实现用户想要的「三个维度独立可选」。

### 18.7 「三件套」修正后的推荐组合

| 目标 | 组件 | 状态 |
|---|---|---|
| 窗口化 | ⑥ `sr_windowed`（ScreenRender `0x1BDA6`） | ✅ 原样有效，保留 |
| 不锁键盘+鼠标 | ⑮ `mouse_lock`（MultiClient `FUN_0041ae10`） | ✅ 原样有效，**替代 ⑭** |
| 不切桌面 | **新方案 A**（`+0x110` 1→0，FOff `0xEF65`） | 🔧 替代 ⑧ |

三项均**独立可选**，可任意组合：

| 组合 | 效果 |
|---|---|
| ⑥ only | 窗口化，但会锁键鼠、会切桌面 |
| ⑥ + ⑮ | 窗口化 + 不锁键鼠，仍切桌面 |
| ⑥ + A | 窗口化 + 不切桌面，仍锁键鼠 |
| ⑥ + ⑮ + A | 窗口化 + 不锁键鼠 + 不切桌面（= 用户期望的完整效果） |

> 与「一刀切禁用」(⑬) 的区别：本组合广播**正常显示**，只是不锁、不切、走窗口。

---

## 19. 方案 F：在 MultiClient 侧改 `fullscreen` 启动参数（2026-11-07 · 最终采用）

> 思路来自用户：「不用手动 patch 屏幕广播渲染程序，可以从 MultiClient 动手 ——
> 把全屏分支要启动屏幕广播的参数改成窗口化参数」。
> **本节经 REA 完整复核后确认可行，并优于方案 E。**

### 19.1 为什么比方案 E / 方案 B 更好

| 维度 | 方案 E（分发点改判 pmgb→qygb） | 方案 F（改启动参数，本节） |
|---|---|---|
| 改动处数 | 1 处 / 5 字节 | **1 处 / 3 字节** |
| 是否改动控制流 | 是（整块跳到 qygb 块） | **否**（只改一个立即数来源） |
| 对「区域/窗口广播」的影响 | 会被一并卷入 qygb 块 | **零影响**（它们本来就走正确分支） |
| 是否残留全屏状态 | 依赖 qygb 块自行收尾 | **不涉及**，`+0x34`/`+0x54` 等状态完全按原逻辑 |
| 与 ⑰「不切桌面」共存 | 需注意 | **天然兼容**（见 §19.5） |
| 是否改 ScreenRender.exe | 否 | **否**，且对每次广播重建都生效 |

### 19.2 REA 观测链（决定性证据）

`StartMulticast` 内三个分支最终都调用 `FUN_00419dd0` 拉起 ScreenRender，
而 `FUN_00419dd0` 是 ScreenRender 的**唯一**启动器（`ev_931fa479`）：

```
xrefs(0x00419dd0) = [0x41a5a6, 0x41a6e2, 0x41a7dc]
     ↑ 全部落在 FUN_0041a3b0 (StartMulticast, 0x41a3b0–0x41a880) 内
```

`fullscreen` 键的取值只有**一处**序列化点（`ev_fa1abc9f`，`FUN_00419dd0`）：

```asm
0x419FD7:  8B 45 20    MOV EAX, [EBP+0x20]    ; ← fullscreen 实参
0x419FDA:  50          PUSH EAX
0x419FDB:  ...         CALL 0x004D3780        ; 构造 JSON number
0x419FF1:  PUSH 0x4EDBD8                      ; 键名 "fullscreen"
```

三个分支压给该参数的实参，**都是 `mode` 原值**：

| 调用点 | 分支条件 | 压栈指令 | 证据 |
|---|---|---|---|
| `0x41A580` | `switchFlag(+0x110) == 0` | `8B 4D 58` / `51` | `ev_a25ef36e` |
| `0x41A6BC` | `switchFlag != 0 && mode == 1`（**全屏**） | `8B 45 58` / `50` | `ev_cf23f037` |
| `0x41A7B6` | `switchFlag != 0 && mode != 1` | `8B 4D 58` / `51` | `ev_a25ef36e` |

重启路径 `FUN_004198a0` 同样按新 `mode` 原样压栈（`0x41990B: MOV EAX,[EBP+0x8]; PUSH EAX`，`ev_afeef121`）。

### 19.3 ⚠️ 重要勘误：`mode` 的值域只有 `{0,1,2}`，没有 3

本文件 §2 曾把 mode 描述为「1=全屏 / 2=矩形 / 3=窗口」。**这是错的。**
ScreenRender 建窗函数 `FUN_0041E470`（`ev_b9deaac7`）实测为：

```c
if (m_nFullScreen /*+0x844*/ == 1) {
    CreateWindowExW(..., "MultiRenderWindowClass", L"ScreenRender",
                    0x80000000 /*WS_POPUP*/, 0,0, W, H, ...);      // 全屏
    SetTimer(h, 10, 500, NULL);
} else {
    if (m_nFullScreen == 0) {
        // WS_CAPTION|WS_THICKFRAME 比例窗 W/8,H/8,3W/4,3H/4
        // （另有两档 1/16、7/8 变体，由 FUN_0041dcc0() 决定）
        SetTimer(h, 0x0B, 500, NULL);
    } else if (m_nFullScreen == 2) {
        // 同 0xC40000，固定 (W/8,H/8,3W/4,3H/4)，无定时器微调
    }
}
// 没有 else 兜底！三个分支都不命中时 local_18 未初始化
```

**结论（两级）**：

1. **ScreenRender 可接受的**值域是 `{0=比例窗, 1=全屏, 2=固定矩形}`。
   若传入 `3`，`if/else if` 全部不成立，`local_18` 保持未初始化 → 建窗失败 →
   `FUN_0041E470` 返回 false → 上层走到错误分支 → 进程退出。
   **所以「把 mode 改成 3 来实现窗口化」是不可能的。**

2. **MultiClient 实际只会传 `{1, 2}`**（`ev_302a048a`，`onMessage` 完整反汇编）：

   | 块 | 压栈指令 | 调用 | 语义 |
   |---|---|---|---|
   | pmgb（全屏） | `0x42CF5B: PUSH 0x1` | `0x42CFD9: CALL 0x41A3B0` | mode=1 |
   | pmgb else 分支 | `0x42D042: PUSH 0x1` | `0x42D0C0: CALL 0x41A3B0` | mode=1 |
   | qygb（区域/窗口） | `0x42D748: PUSH 0x2` | `0x42D7C6: CALL 0x41A3B0` | mode=2 |
   | qygb else 分支 | `0x42D82F: PUSH 0x2` | `0x42D8AD: CALL 0x41A3B0` | mode=2 |

   即 **「区域广播」与「窗口广播」在 MultiClient 侧完全同路，都是 mode=2**，
   区别下沉到 ScreenRender 的裁剪逻辑。所以 §1 所说的 `mode ∈ {1,2,3}` 中
   **`3` 从未被实际使用**，`StartMulticast` 里 `else → "pmgb-window"` 只是兜底分支。

3. **`== 0` 这条分支虽然 MultiClient 不走，但代码是完整的**（含 `SetTimer(0x0B)`
   与 `SetTimer(0x15)` 位置微调、`FUN_0041dcc0()` 的 1/8 与 1/16 两档切换）。
   本方案把它用作目标值，正是为了拿到「带位置微调的比例窗」——
   与 mode=2 的**固定**矩形窗相比更接近原生窗口广播的手感。

### 19.4 改法（1 处，3 字节）

```asm
; 文件偏移 FOff = 0x193D7  (= VA 0x419FD7 - 0x400C00)
; 原始
8B 45 20     mov eax, [ebp+0x20]
; 改为
31 C0        xor eax, eax      ; fullscreen 恒 0
90           nop
```

| 项目 | 值 |
|---|---|
| 文件 | `MultiClient.exe`（MD5 `b8bb9b809e8f45918f6759d4cb51f5b0`，1,189,376 B） |
| 锚点 | `8B 45 20 50 8D 8D 14 FF FF FF E8`（全文**唯一**命中，`ev_1ebf063a`） |
| `anchor_off` | `0` |
| `orig` | `8B 45 20` |
| `new` | `31 C0 90` |

改后：`fullscreen` 恒为 `0` → ScreenRender 走 `== 0` 分支建带边框比例窗。
区域/矩形广播原本就传 `2`（走 `==2` 分支）不受影响；窗口广播原本就传 `0`，改后仍为 `0`，**无变化**。

### 19.5 为什么这一处能覆盖所有分支（关键）

`0x419FD7` 位于 `FUN_00419dd0` **内部**，三个调用分支最终都汇合到这里。
因此即便 ⑰「不切换黑桌面」把 `+0x110` 置 0、令控制流改走 `0x41A580` 分支，
`fullscreen` 依旧恒 0 —— **窗口化与不切桌面天然兼容，不会互相破坏**。

> 这也是本方案优于「只改全屏分支 `0x41A6BC`」的原因：
> 单独改 `0x41A6BC` 在勾选 ⑰ 后会被完全绕过。

`+0x110` 的全部写入点（`ev_025ddb79`、`ev_eafb5ce6`）只有三处：
`0x40F9BF`(写0)、`0x40FAC6`(写0)、`0x40FB5F`(写1)。⑰ 改的是最后一处。

### 19.6 工具中的实现（`OsEasyPatchTool.py`）

**修补页第 6 项**已从「patch ScreenRender.exe」改为本方案，并带两个可选子项：

```
6. ☑ 屏幕广播窗口化（MultiClient 参数级·自动联动子项）  [学生端·推荐]
     └ ☑ 不锁定键盘鼠标（放开 FUN_0041ae10 键鼠锁总控）
     └ ☑ 不切换黑桌面（switchFlag 恒 0，跳过两处 SwitchDesktop）
```

| 子项 | 定位 | FOff / RVA | orig → new |
|---|---|---|---|
| 主项：`fullscreen` 恒 0 | `anchor` | `0x193D7` | `8B 45 20` → `31 C0 90` |
| ? `nokbd` 不锁键鼠 | `anchor` | `0x1A210` | `55 8B EC` → `31 C0 C3` |
| ? `nodesk` 不切黑桌面 | `anchor` | `0x0EF5A` | `…10 01 00 00 **01**` → `…**00**` |

两个子项默认勾选，可单独取消（走已有的 `toggle_key` / `opt_vars` 机制）。

**内存页 ⑯** 同步改为同一原理（RVA `0x193D7`）；
原「分发点改判」方案降级为修补页第 7 项 `mc_broadcast_as_window` 保留。

### 19.7 顺带修复的真实缺陷：`anchor_off` 从未生效

本次回归发现修补页第 5 项「禁用屏幕广播」报 `MISMATCH`。查明 `_point_offset()`
对 `loc_type == "anchor"` **完全没有应用 `anchor_off`**：

```python
# 修复前
if data.count(anchor) == 1:
    return data.find(anchor), ""              # ← 丢了 anchor_off
# 修复后
aoff = pt.get("anchor_off", 0)
if data.count(anchor) == 1:
    return data.find(anchor) + aoff, ""
```

后果：第 5 项（`anchor_off=7`）会把 6 字节补丁写到锚点**起点**，
既没命中 `JNZ`，又把前面的 `83 BD DC FB FF FF` 破坏掉。
**这是此前就存在的缺陷，与本次改动无关。** 修复后补丁精确落在 `0x2BC86`（`base+7`）。

### 19.8 验证结果（实测）

| 项目 | 结果 |
|---|---|
| 10 项文件补丁定位 | 全部 `OK` |
| `sr_windowed` 三点定位 | `0x193D7` / `0x1A210` / `0x0EF5A`，均 `ORIG-OK` |
| apply → restore 往返（10 项） | **10/10 字节级完全还原** |
| 子项独立性 | 默认 `skips=∅`；全取消 → `{nodesk, nokbd}` |
| 幂等性 | 重复应用字节不变 |
| 改动字节数 | 7（主项 3 + 不锁键鼠 3 + 不切桌面 1） |
| 第 5 项 `anchor_off` 修复 | 补丁落在 `base+7`，前置锚点字节完好 |
| GUI 冒烟（xvfb） | 4 tab 正常，`opt_vars = [sr_windowed:nodesk, sr_windowed:nokbd]` |

### 19.9 本节新增 REA 证据

| 用途 | 操作 / 地址 | evidence_id |
|---|---|---|
| `StartMulticast` 全量指令 | `read_function_instructions` @`0x41a3b0` | `ev_c1964c99` |
| `FUN_00419dd0` 全量指令（含 `0x419FD7`） | `read_function_instructions` @`0x419dd0` | `ev_fa1abc9f` |
| ScreenRender 启动器调用者（仅 3 处） | `xrefs` @`0x419dd0` | `ev_931fa479` |
| 全屏分支压栈 `8B 45 58 50` | `search_bytes` → `0x41a6bc` | `ev_cf23f037` |
| 另两分支压栈 `8B 4D 58 51` | `search_bytes` → `0x41a580`/`0x41a7b6` | `ev_a25ef36e` |
| 全屏分支文件偏移 105148 | `address_to_file_offset` @`0x41a6bc` | `ev_071297f2` |
| 分支 A 文件偏移 104832 | `address_to_file_offset` @`0x41a580` | `ev_c20e28ba` |
| 重启路径 `FUN_004198a0` | `procedure_assembly` @`0x4198a0` | `ev_afeef121` |
| `fullscreen` 序列化点上下文 | `read_bytes` @`0x419fd0` | `ev_c81c7814` |
| 新锚点唯一性（FOff 103383） | `search_bytes` `8B4520508D8D14FFFFFFE8` | `ev_1ebf063a` |
| **`onMessage` 完整反汇编（4 处 mode 压栈 1/1/2/2）** | `read_function_instructions` @`0x42b8c0` | `ev_302a048a` |
| **ScreenRender 建窗 `FUN_0041E470`** | `procedure_pseudo_code` @`0x41e470` | `ev_b9deaac7` |
| ScreenRender JSON 解析 `FUN_00419280` | `procedure_pseudo_code` @`0x419280` | `ev_cfdd2538` |
| `"fullscreen"` 字符串两处 | `search_strings` | `ev_259fd97f` |
| `+0x110` 三个写入点 | `read_function_instructions` @`0x40f790` | `ev_025ddb79` |
| `C6 80 10 01 00 00` 命中 | `search_bytes` → `0x40f9bf`/`0x40fb5f` | `ev_eafb5ce6` |
| 全屏分支 13 字节锚点唯一性 | `search_bytes` `C645FC0C8B4558 50` | `ev_27f42845` |
| 分支 A 8 字节锚点唯一性 | `search_bytes` `C645FC088B4D58 51` | `ev_a0805f64` |
| 分支 C 8 字节锚点唯一性 | `search_bytes` `C645FC0F8B4D58 51` | `ev_7795f787` |
| pmgb mode 常量 `PUSH 1` | `inspect_native_instruction` @`0x42cf5b` | `ev_05cd56f4` |
| pmgb `CALL StartMulticast` | `inspect_native_instruction` @`0x42cfd9` | `ev_98167782` |

### 19.10 已知限制

- `fullscreen` 恒 0 后，**全屏广播不再全屏**（这是本方案的预期效果）。
  若用户想保留「全屏但不锁键鼠、不切桌面」，应只勾选两个子项、取消主项 —— 但主项是必选，
  故该组合需改用 `mc_broadcast_as_window` 之外的其它路线，本工具未提供。
- 本方案不改变「屏幕广播被拉起」这一事实，也不影响 `cmd==0x2C` 的全屏切换通知分支。
- 补丁点绑定 `MultiClient.exe` SHA256 `c04f7634…` / MD5 `b8bb9b80…`，异版本会 fail-closed。
