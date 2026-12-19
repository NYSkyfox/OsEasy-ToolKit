# 屏幕广播完整链路总览：从「收到广播指令」到「屏幕广播被正式拉起」

> 本文件是 Os-Easy 多播教学系统「屏幕广播」子系统的端到端总览。四个分报告：
> - [`40_teacher_originate.md`](40_teacher_originate.md) —— 教师端产生并下发指令（链路起点）
> - [`30_student_receive.md`](30_student_receive.md) —— 学生端接收指令并转交
> - [`10_multiclient_receive.md`](10_multiclient_receive.md) —— MultiClient 指令中枢 + 拉起
> - [`20_screen_subprocesses.md`](20_screen_subprocesses.md) —— ScreenSender/ScreenRender 数据面
> - [`60_multirender_control_8040.md`](60_multirender_control_8040.md) —— MultiRender 的 UDP 控制通道（8040 / `coming in` 心跳 / 8041）
>
> 分析方法：REA 6.7.0 + Ghidra 12.1.3 静态反编译（附 evidence_id）+ 既有全量反编译语料。
> 均属**静态证据**，不代表运行期执行观察。

---

## 1. 一句话链路

**教师点「屏幕广播」** → `MainLogic!Quit` 分派器选 `pmgb-full/rect/window` → `MMPCSendBroadcastType` 生成广播码(0/6,1/7,2/8…) → ①**控制面**：广播码经教师消息通道下发；②**数据面**：`ScreenSender.exe`（含 rect）采屏编码推流 → 学生机 `StudentLogic` 按 type 分发并登记 → MultiClient 解析二进制命令 `0x1d/0x1f(f1=0/3)`、`0x2c` → **`App::StartMulticast(mode)`** → 切 `NetTeachingDesktop`（全屏）/留当前桌面（窗口/区域）+ 单实例拉起 **`ScreenRender.exe`**（传 JSON：remote/local/port/decoderName/verityPort/fullscreen）→ ScreenRender 按 `m_nFullScreen` 建 **WS_POPUP 全屏窗 / 有边框比例窗 / rect 窗**，加入组播 `IP_ADD_MEMBERSHIP`、`avcodec_decode_video2` 解码绘制。

---

## 2. 角色分工

| 组件 | 端 | 职责 | 关键函数 |
|---|---|---|---|
| `Teacher.exe`/`MainLogic.dll` | 教师 | UI→广播类型→广播码→启动推流 | `FUN_100691b0`, `FUN_10065860`, `FUN_10073280` |
| `ScreenSender.exe` | 教师 | GDI 采屏 + avcodec 编码 + 组播/单播发送 | `BitBlt`/`GetDIBits`, `avcodec_encode_video2` |
| `StudentLogic.dll` | 学生 | 接收教师消息(按 type) + 登记广播类型 + 环境准备 | `FUN_10076160`, `FUN_10083060`, `FUN_10083d20` |
| `MultiClient.exe` | 学生 | 二进制命令中枢 + 桌面切换 + 拉起渲染 | `App::onMessage(0x0042b8c0)`, `StartMulticast(0x0041a3b0)`, `FUN_00419dd0` |
| `ScreenRender.exe` | 学生 | 建窗 + 组播接收 + 解码渲染 | `FUN_0041e470`(建窗), `FUN_00420ef0`(接收) |
| `LissHelper.exe`(UDP 8045) | 学生 | 广播策略代理（`send-broadcast-type`/`can-broadcast`） | — |
| `MultiRender.exe`(UDP 8040) | 教师/学生 | 多路音视频渲染与 UDP 控制/心跳（`coming in`，1 s） | `FUN_0042d800`/`FUN_0042e4a0`（[`60`](60_multirender_control_8040.md)） |

---

## 3. 命令/模式全对照

### 3.1 广播类型 → 广播码（教师端 `FUN_10065860`）

| 类型串 | 开始码 | 停止码 | 学生端 MultiClient mode |
|---|---|---|---|
| `pmgb-full` | 0 | 6 | 1（全屏：切 NetTeachingDesktop） |
| `pmgb-rect` | 1 | 7 | 2（区域：当前桌面） |
| `pmgb-window` | 2 | 8 | 3（窗口：当前桌面） |
| `yygb` | 3 | 9 | —（音视频子进程，不入 StartMulticast） |
| `xsys` | 4 | 10 | —（学生演示） |
| `hpsj` | 5 | 11 | —（黑屏肃静） |
| `closeall` | 12 | 12 | 全停（0x1d/0x1f f1=1） |

### 3.2 学生端 StudentLogic 消息 type（`FUN_10076160`，`iStack_3e51c`）

| type | 语义 | 动作 |
|---|---|---|
| `0x13`(19) | 屏幕/区域广播 | `FUN_10088ea0→FUN_10083060` 登记；子码分流教师屏幕/学生演示 |
| `0x10`(16) | 屏幕数据帧 | 拷入缓冲 |
| `0xc`(12) | 黑屏肃静 blacklock | 置 `+0x2fc`、键盘锁、定时器、登记 |
| `0x17`/`0xd/0x27/0x28/0x29` | 音频/文件/考试 | 交对应处理 |

### 3.3 MultiClient 二进制命令（`App::onMessage 0x0042b8c0`，帧 `[cmd][f1][f2][len][data]`）

| cmd | f1 | 动作 |
|---|---|---|
| `0x1d`/`0x1f` | 0 | **pmgb 开始** → `StartMulticast` |
| `0x1d`/`0x1f` | 3 | **qygb 开始** → `StartMulticast` |
| `0x1d`/`0x1f` | 1 | 停止（全停，若全屏则复位桌面） |
| `0x1d`/`0x1f` | 2 | 部分停止 |
| `0x2c` | =全屏状态 | 写 `+0x34`；若桌面正常 → `FUN_004198a0(this,f1)`→`StartMulticast` |
| `0x12` | 0/≠0 | 屏幕数据帧 start/stop |
| `0x30` | — | 传输类型/数据路径 |
| `0x81/0x82/0x7e` | — | 弹幕/截图/微图标 |

---

## 4. 全屏 vs 窗口化：四层差异（核心）

| 层 | 全屏 (full) | 窗口 (window) / 区域 (rect) |
|---|---|---|
| **教师端** | 码 0/6；Sender JSON rect=整屏 | 码 2/8 或 1/7；Sender JSON 带 left/top/width/height（窗口矩形 / 框选区域） |
| **StudentLogic** | type 0x13，登记 broadcasttype | 同，子码区分 |
| **MultiClient（桌面）** | mode=1：`SwitchDesktop(NetTeachingDesktop)`，desktopHint="NetTeachingDesktop" | mode=2：留 `GetThreadDesktop` 当前桌面，hint="" |
| **MultiClient（输入锁）★** | `FUN_0042db00(1)` 落定 ⇒ **锁定鼠标+键盘**（`LockKeyboard.dll!DisableKeyboard` + 关 WH_MOUSE_LL） | `db00(1)` 被紧随的 `db00(0)` 抵消 ⇒ **不锁鼠标键盘** |
| **ScreenRender** | `m_nFullScreen==1`→`CreateWindowExW(WS_POPUP 0x80000000, 0,0,屏宽,屏高)` 全屏覆盖 + 置顶定时器(10) | `==0`→`0x00C40000`(CAPTION\|THICKFRAME) 比例窗 / `==2`→固定 (W/8,H/8,3W/4,3H/4)，rect 由定时器(0xc) 用 `+0x85c..868` 定位 |

> **★ 全屏广播独有：锁定鼠标键盘 + 切换新桌面。** 汇编实证 `StartMulticast` 的 mode 为硬编码 `PUSH 0x1`(pmgb) / `PUSH 0x2`(qygb)；
> 加锁语义是"参数 0=锁、非 0=解锁"（`FUN_00418c90`）：pmgb 分支末尾 `db00(1)` **保留** → 锁定；qygb 分支末尾 `db00(1)` 被共享清理路径的 `db00(0)` **抵消** → 不锁。
> 锁定实现 = `LockKeyboard.dll` 的 `DisableKeyboard`/`EnableKeyboard` + `SetWindowsHookExW(WH_MOUSE_LL)` 由 `DAT_00513004` 控制启停。

> **关键结论**：MultiClient 只在"桌面"维度区分全屏/非全屏；**真正的窗口形态（是否全屏覆盖 / 带边框 / 指定矩形）由 ScreenRender 依 JSON `fullscreen` 字段（映射到 `m_nFullScreen`）决定**；区域的像素矩形由教师 `ScreenSender` 启动时随 JSON 下发。

---

## 5. 「正式拉起」的两个物理动作

1. **进程拉起**：`MultiClient!FUN_00419dd0` → 先 `FUN_00419260`（单实例：`FUN_00423710` 检测 + `FUN_00423930` 杀旧 `ScreenRender.exe`）→ 拼 `"ScreenRender.exe " + 紧凑JSON`（去 `\t`）→ `FUN_00423b10` CreateProcess。
2. **窗口拉起**：`ScreenRender!FUN_0041e470` 依 `m_nFullScreen` 建窗（全屏 `WS_POPUP` / 窗口矩形 `0xC40000`）→ `ShowWindow(SW_HIDE)` → 定时器 `SetWindowPos` 定位/置顶 → `IP_ADD_MEMBERSHIP` 收流 → `avcodec_decode_video2` 解码贴图。

---

## 6. 证据索引（REA evidence_id）

| 端 | 函数 | 地址 | evidence_id |
|---|---|---|---|
| MainLogic | Quit 分派 | `0x100691b0` | `ev_c4af63f9d4d8cee165bd46a0e18a0889bf170597e6d8ea63eb85107bf3ba8c86` |
| MainLogic | 广播码表 | `0x10065860` | `ev_54e7abe4eca6e1590efa42a4217565de721ed578355a847b64f7e7605f039045` |
| MainLogic | Sender 启动 | `0x10073280` | `ev_28c1d60b2c31cb74c1b4f5cbac80baf37333bd6d27307c61eba6441203e7db9b` |
| StudentLogic | 消息总调度 | `0x10076160` | `ev_63d6e7d932b5a134cb37169defe207d7ceebcb63e930deaa1361ad751468a270` |
| StudentLogic | 登记广播类型 | `0x10083060` | `ev_2ab4b9768afa6e26f603784f51d81e4cda1ab51daf2df0a6dee65711da73c50d` |
| StudentLogic | 准备动作 | `0x10083d20` | `ev_a268657fca178d572a4d5ee07978e3a7d1d7fa7348d630b96791bb230fef2efa` |
| MultiClient | 命令分派 | `0x0042b8c0` | `ev_d8f9f5a6cceb0453d40e990ad97bd8066169f3fdf0d0868a180beed05ddaf636` |
| MultiClient | StartMulticast | `0x0041a3b0` | `ev_b9788b154fa3ae4812008c454c9e2dcc77b82e751b37de056fe4828c1f73cd07` |
| MultiClient | 启动器 | `0x00419dd0` | `ev_d89744888dd871c80da69ae962b748195ea0e39073b0747b23b574a41939a13d` |
| ScreenRender | 建窗 | `0x0041e470` | `ev_839138fb78305ff1f77e40a7ad2498ffa42165b5d0c5ca1bbe32a060fb1f0dab` |
| ScreenRender | 接收解码 | `0x00420ef0` | `ev_6102a6e853bd9148e7755795162c18c8c1101c49085708309698677e763bc404` |

---

## 7. 仍有待动态确认的接缝

1. **StudentLogic → MultiClient 的直接激活方式**：StudentLogic 直接外发的是 `send-broadcast-type`→LissHelper(8045)；MultiClient 解析的二进制 `0x1d/0x1f/0x2c` 帧究竟是教师媒体流直达 MultiClient，还是经 StudentLogic 转发，需抓包/断点确认。
2. 教师**广播控制码**下发报文（16 字节头+通道名）的确切 socket 目的地。
3. `+0x54`(MircoStatus)、`fullscreen` 字段与 `m_nFullScreen` 的精确赋值链。
4. `verityPort`(`ScreenUdpVerityPort`) 校验协议。

---

## 8. 附：MultiRender 的 UDP 控制通道（8040）

`UdpMessageControllerPort`（`skin/core.conf` 出厂 **8040**）不是广播端口：教师经 9003 `cmd 0x2d` 以 `controller_port` 下发给学生，教师/学生两端启动 `MultiRender.exe` 时再以 `controler_port/controler_host` 传入；MultiRender 用裸 WS2_32 UDP 建立控制端点，心跳线程每 1000 ms 发 ASCII `coming in`（9 B），8041 = 8040+1 被写进 xsys 预指令。本次 705 s 抓包中 8040/8041 共 0 报文（该场景未触发）。详见 [`60_multirender_control_8040.md`](60_multirender_control_8040.md)。
