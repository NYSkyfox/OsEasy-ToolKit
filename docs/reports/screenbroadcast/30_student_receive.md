# 屏幕广播链路（一）：学生端接收教师广播指令 → 本地 RPC 转交

> 组件：`StudentLogic.dll`（学生机业务核心，20,562 函数；`Student.exe` 仅 DuiLib 外壳）
> 角色：学生机收到教师端的广播指令后，(1) 向 LISS 策略层登记广播类型；(2) 协调媒体子进程与桌面/黑屏/键鼠锁等准备动作；(3) 最终由 `MultiClient.exe` 的接收/渲染链拉起 `ScreenRender.exe`（见 `10_multiclient_receive.md`、`20_screen_subprocesses.md`）。
> 上游（教师端如何产生并发送指令）见 `40_teacher_originate.md`。

---

## 0. 结论速览

1. **入口 = 教师消息总调度器 `FUN_10076160`**（110 KB）。它按报文里的 **类型码 `iStack_3e51c`（即 `type`）** 分发 58 类教师消息；广播相关的类型码为：
   | type | 语义 | 关键动作 |
   |---|---|---|
   | `0x10`(16) | 屏幕数据帧 | 拷入接收缓冲 |
   | **`0x13`(19)** | **屏幕广播 / 区域广播（主）** | `iStack_3e510`(子码) 分流：0→教师屏幕/学生演示路径，1→另一路径；均先 `FUN_10088ea0()` |
   | **`0xc`(12)** | **黑屏肃静 / blacklock** | 置对象标志 `+0x2fc`、键鼠锁、`SetTimer(…FUN_1008d760)`，并 `FUN_10088ea0()` |
   | `0x17`(23) | 媒体（音频等） | 拷入缓冲 |
   | `0xd/0x27/0x28/0x29` | 文件/考试类 | 归 `FUN_1006f890` |
2. **登记广播类型**：`FUN_10076160` → `FUN_10088ea0(string,start)` → `FUN_10083060` 构造
   `{"type":"send-broadcast-type","broadcasttype":<string>,"start":<byte>}` →
   发送到 **`127.0.0.1:8045`（`0x1f6d`，LissHelper，UDP）**。
3. **准备/协调**：`FUN_10076160` 还会调度 `FUN_10083d20`（大处理器）：键鼠锁（`bLockKeyBorad start/stop`）、黑屏（`bSilenceScreen`）、启动媒体子进程（`ScreenRender.exe`/`MultiRender.exe`/`AudioRender.exe`/`Barrage.exe`/`VideoTechConsole.exe`/`VideoTechUi.exe`/`OePainter.exe`）、`start multiclient`、通道/远端 IP/iptables、`LocalStuInfo` 上报。
4. **黑屏肃静 `hpsj`**：`FUN_1008f730`（`bLockKeyBorad stop:%d`）→ 清 `+0x2fc`，实际"黑屏+锁键盘"。
5. **学生演示 `xsys`**：`FUN_10076160` 的 `0x13` 分支内含 `xueshengyanshi_teacher` 通道名，走学生被投屏/教师观看路径。

---

## 1. 关键函数与调用链（callgraph 实证）

```
FUN_10076160  (教师消息总调度器)
   ├─(type=0x13 屏幕广播)──► FUN_10088ea0(broadcasttype,start)
   │                             └─► FUN_10083060  → JSON send-broadcast-type → 127.0.0.1:8045
   ├─(type=0xc 黑屏)────────► FUN_10088ea0(...) + SetTimer(FUN_1008d760) + 置 +0x2fc
   ├─ 调度 ──► FUN_10083d20 (键鼠锁/黑屏/媒体子进程/start multiclient)
   │             └─► FUN_1008f730 (hpsj 锁键盘) 
   └─ 周期定时器 FUN_1008d760（0x1008d760，回调 FUN_10083d20）
```

由 `outputs/studentlogic/callgraph.json` 反查得到：
- `FUN_10083060 ← FUN_10088ea0 ← FUN_10076160`
- `FUN_1008f730 ← FUN_10083d20 ← FUN_1008d760`（且 `FUN_10083d20` 亦调用 `FUN_10083060`）

---

## 2. `FUN_10083060` —— 构造并发送 `send-broadcast-type`

```c
json j;                          // FUN_100801e0
j["type"]          = "send-broadcast-type";
j["broadcasttype"] = <param_string>;
j["start"]         = <param_byte>;      // 1=开始，0/其它=停止（见 §5）
sendto("127.0.0.1", 0x1f6d /*8045*/, j.dump());   // FUN_1008e6c0/FUN_1008f940
```
`FUN_10088ea0(string,start)` 是薄包装，仅把参数转给 `FUN_10083060`。

> 这与 `MultiClient.exe` 内 `FUN_00418d80`（同样键、同样发 127.0.0.1）**同构**——两端都向本机 LissHelper(8045) 登记广播类型，供 LISS 策略层决策。

---

## 3. 调度器 `FUN_10076160` 的广播分支（伪代码摘录）

报文头解析出 `type = iStack_3e51c`、子码 `iStack_3e510`、子码2 `iStack_3e50c`、长度 `sStack_3e508`；`data = param_1+4`。

**type=0x13（屏幕/区域广播）**
```c
else if (type == 0x13) {
    if (subcode /*iStack_3e510*/ == 0) {
        FUN_10088ea0();                       // 上报广播类型
        if (sub2 /*iStack_3e50c*/ == 0 || == 2) {
            ... FUN_10080740(); ...           // 教师屏幕路径
            ... "xueshengyanshi_teacher" ...  // 学生演示通道
            FUN_1008b4d0();
        }
    } else if (subcode == 1) {
        FUN_10088ea0();
        if (sub2==0||sub2==2) FUN_1008c6e0();
        else if (sub2==1)     FUN_1008c6e0();
    }
}
```
**type=0xc（黑屏肃静）**
```c
else if (type == 0xc) {
    ... 解析 blacklock ...
    if (ready) { FUN_10088ea0(); ...; obj[0x2fc] = 0; }        // 关黑屏
    else if (obj[0x2fc] == 0) { FUN_10088ea0(); ...; obj[0x2fc] = 1; }  // 开黑屏
    else { SetTimer(NULL,1,1000,FUN_1008d760); obj[0x3f4]=timer; }      // 已有锁，起定时器
}
```
**type=0x10（屏幕数据）**：`memcpy(buf, data, len)` → `FUN_1006f890()`（交数据面）。
**type=0x17 / 0xd/0x27/0x28/0x29**：拷入缓冲 → 音频/文件处理。

---

## 4. 准备动作处理器 `FUN_10083d20`（string-xref 实证引用下列资源）

该函数（约 53 KB 伪代码）引用的字符串（xref 地址均落在其体内）表明它负责**广播前的环境准备与子进程编排**：

| 字符串 | xref | 含义 |
|---|---|---|
| `bLockKeyBorad start:%d` / `stop:%d` | 0x10083e5a / 0x100783e6 | **键盘锁**开关 |
| `bSilenceScreen>>>` | 0x100842e3 | **黑屏** |
| `start multiclient` / `MultiClient.exe` | 0x10085883 / 0x10085860 | 启动媒体接收代理 MultiClient |
| `ScreenRender.exe` | 0x10085e29 | 屏幕渲染子进程 |
| `MultiRender.exe` | 0x10085e1c | 多路渲染 |
| `AudioRender.exe` | 0x10085e0f | 音频渲染 |
| `Barrage.exe` / `VideoTechConsole.exe` / `VideoTechUi.exe` / `OePainter.exe` | 0x10085e36… | 弹幕/影音广播/电子画笔 |
| `IpProto` / `RemoteIp` / `channel` / `ChannelRegisterServer` | 0x100858fa… | 通道/远端 IP/注册 |
| `matchiptables` | 0x10084742 | 防火墙规则（放行媒体流） |
| `LocalStuInfo` / `UpdateLocalStuInfo` | 0x10086064… | 学生信息上报 |
| `Get desktop:%s` | 0x10085a15 | 当前桌面探测 |

- **`hpsj`（黑屏肃静）**：`FUN_1008f730` 写日志 `bLockKeyBorad stop:%d`，调用锁接口后把 `*(this+0x2fc)=0`。
- 对象字段：`+0x2fc` = 黑屏/肃静状态；`+0x3f4` = 周期定时器句柄。

---

## 4.5 ★ 屏幕广播 与 黑屏肃静 是两个不同功能（勿混淆）

二者**共享部分底层能力**（都用到键鼠锁、都要清屏/遮罩），但在消息码、处理函数、状态字段、生命周期上完全独立：

| 维度 | 屏幕广播（pmgb / qygb） | 黑屏肃静（hpsj / blacklock） |
|---|---|---|
| 教师端类型串 | `pmgb-full` / `pmgb-rect` / `pmgb-window` | `hpsj`（内部 `blacksilent`） |
| 教师端广播码 | 0/6、1/7、2/8 | 5/11 |
| 学生端消息 type | **`0x13`(19)** | **`0xc`(12)** |
| 学生端主要处理 | `FUN_10076160` 0x13 分支 → `FUN_10088ea0` + 教师屏幕/学生演示通道 | `FUN_10076160` 0xc 分支 → 置 `+0x2fc`、`FUN_1008f730` |
| 状态字段 | `+0x35c` 屏幕通道 / `+0x560..0x56c` 区域矩形 / `+0x5c4` 通道索引 | **`+0x2fc`**（黑屏肃静开关）、`+0x3f4` 定时器 |
| 键鼠锁 | 全屏广播时由 **MultiClient** 侧 `db00(1)` 锁定 | 由 `FUN_1008f730`（`bLockKeyBorad stop:%d`）另行控制 |
| 是否拉 ScreenRender | **是**（核心目的） | **否**（只遮屏+锁输入，不拉渲染进程） |

> **要点**：`hpsj` 走的是"黑屏遮罩 + 输入锁"，**不会**走 `StartMulticast`/`ScreenRender` 的屏幕采集渲染链；它与屏幕广播共享的只是"锁鼠标键盘"这类底层原子能力。
> 同理，MultiClient 的 `+0x54`（MircoStatus）与 `+0x34`（广播种类）也是不同维度，不可互相替代。

---

## 5. `start` 参数语义

- `FUN_10083060` 的 `start` 来自参数（byte）。`type=0x13` 开始广播时传"开始"值，`type=0xc` 关/开黑屏分别传对应值；`FUN_10076160` 在打开与关闭两个方向各调用一次。
- 与 MultiClient 侧 `FUN_00418d80` 的 `start` 一致（1=开始 / 0 或其它=停止）。8 位字节，具体开/停取值随广播类型方向变化（`0x13` 开始≈1）。

---

## 6. Student.exe 的角色

`Student.exe` 只是 DuiLib 外壳 + 进程启动器：它把 6 条 JSON 控制命令（`daemon`/`quit-daemon`/`start-teacher`/`npd-auto`/`multi-config`/`killallproc`）发到 `127.0.0.1:9030`，真正的广播消息接收与处理全在 `StudentLogic.dll`（`FUN_10076160` 等）。**广播链路不经过 Student.exe 的调度逻辑**，而是 StudentLogic 直接处理并协调 MultiClient/子进程。

> 注：`Student.exe` 的 27 路连接/考试码调度是 UI 与连接层，不参与屏幕广播数据面。

---

## 7. 证据索引

| 函数 | 地址 | 作用 |
|---|---|---|
| 教师消息总调度器 | `0x10076160` | 58 类消息分发（type 码） |
| 发送广播类型 | `0x10083060` / 包装 `0x10088ea0` | `send-broadcast-type` → 8045 |
| 准备动作/子进程编排 | `0x10083d20` | 键鼠锁/黑屏/媒体子进程 |
| hpsj 锁键盘 | `0x1008f730` | 黑屏肃静 |
| 周期回调 | `0x1008d760` | 定时驱动 `FUN_10083d20` |

数据源：`outputs/studentlogic/decompiled.jsonl`（REA 生成，20,562 函数）+ `callgraph.json` + `string_xrefs.jsonl` + `strings.jsonl`。

---

## 8. REA 复核记录（REA 6.7.0 + Ghidra 12.1.3，target=`StudentLogic.dll`）

对下列函数执行 `analyze_function`（detail=summary）取得权威 evidence_id：

| 函数 | 地址 | evidence_id |
|---|---|---|
| 教师消息总调度器 | `0x10076160` | `ev_63d6e7d932b5a134cb37169defe207d7ceebcb63e930deaa1361ad751468a270` |
| 发送广播类型 `FUN_10083060` | `0x10083060` | `ev_2ab4b9768afa6e26f603784f51d81e4cda1ab51daf2df0a6dee65711da73c50d` |
| 准备动作/子进程编排 `FUN_10083d20` | `0x10083d20` | `ev_a268657fca178d572a4d5ee07978e3a7d1d7fa7348d630b96791bb230fef2efa` |
| hpsj 锁键盘 `FUN_1008f730` | `0x1008f730` | `ev_8d815b7424c4dac912517227c744ba2b75b504f829e41fbddd6490cba5e0d15a` |

> Ghidra 静态反编译证据，**不代表运行期执行观察**；调用链由 `callgraph.json` 反查 + dossier callees 交叉确认。

---

## 9. 未解 / 待确认

- 教师消息 `type` 码到"屏幕广播 vs 区域广播 vs 影音广播"的精确对应（`0x13` 为屏幕/区域，子码 0/1/2 区分全屏/区域/学生演示，需与 `40_teacher_originate.md` 的广播码表对齐）。
- **学生端 → MultiClient 的直接触发通道**：本 DLL 直接发的是 `send-broadcast-type` 到 LissHelper(8045)；MultiClient 解析的二进制 `0x1d/0x1f/0x2c` 帧来源需进一步确认（由教师媒体流直接送达 MultiClient，还是 StudentLogic 转发）。这是全链路最后一个待钉死的接缝。
- `FUN_10076160` 中"薉᎐…"等乱码宽串疑似运行时解密的资源，需动态确认。
