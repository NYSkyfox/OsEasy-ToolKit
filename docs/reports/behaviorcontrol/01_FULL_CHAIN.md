# 学生端 ↔ 教师端 `9003` 通道与「行为管控」本地回环链路（REA 静态取证）

> 目标：`StudentLogic.dll`（32 位 PE，SHA-256 `468ddbe85dccd0bf36bf2056bbce7e227e610e6d9ce5e9460306ab42324c1700`）
> 工具：REA 6.8.0 + Ghidra 12.1.3（`x86:LE:32:default:windows`）。
> **专题位置**：本报告原为 `remotecommand/21_9003_BEHAVIOR_CONTROL_CHAIN.md`，2026-11-08 起独立为「行为管控」专题目录 `reports/behaviorcontrol/`（跨组件业务链，不属于单一 PE）。
> 关联报告：[`devicecontrol/01_FULL_REVERSE.md`](../devicecontrol/01_FULL_REVERSE.md) §7、[`others/07_PORT_8045_LOOPBACK.md`](../others/07_PORT_8045_LOOPBACK.md)。
> 生成日期：2026-11-08。**仅用于自有资产的授权测试。**

---

## 0. 结论摘要

1. **`9003` 来自配置，不是代码里的立即数**：`skin\core.conf` 第 11 行 `/ConnectPort/9003/`；`StudentLogic` 里的字符串 `ConnectPort` 只有一处（`0x1023a80c`），由 `FUN_100740f0` 读取并**存入连接对象的 `+0x60`（u16）**。
2. **学生端是客户端**：`StudentLogic` 导入 `connect(4)`、`listen(13)`、`accept(1)`、`AcceptEx`，但**唯一的 `listen` 调用点是 Boost.Asio 的 `select_interrupter` 自唤醒 socket**（`FUN_10038210`，`inet_addr("127.0.0.1")` + 端口 0）；工程内**没有**监听 9003 的代码 ⇒ 9003 的**监听方在教师端**，学生端 `async_connect` 连过去。
3. **帧格式**：`[cmd:u32][f1:u32][f2:u32][len:u32][payload]`（**16 字节头**），payload 从帧偏移 `+0x10` 开始，长度取 `len` 字段；这与 `MultiClient` 的 `[cmd][f1][f2][len][data]` 五元组同源（共用 `MmcImplBase` 基建）。
4. **分派器**：`FUN_10076160`（`0x10076160`，5489 条指令 / 291 个基本块 / 153 个被调用者 / 82 个字符串）按 `cmd` 分派；`cmd` 既有 ASCII 码（`'V'=0x56`、`'W'=0x57`、`'a'=0x61`…），也有数值码（`0x15`、`0x70`、**`500 (0x1F4)`**、`0x2f`、`0x32`…）。
5. **行为管控 = `cmd 500` 分支**：把帧体**原样**作为 UDP payload 发往 `127.0.0.1:8454`（`DeviceControl`）；先打一条 `info` 级别日志。**`StudentLogic` 全程不解析策略字段**（全文件不存在 `CtrlCode` / `apps` / `app` / `act` 字面量）⇒ 策略 JSON 由**教师端**生成，学生端只做透明转发。
6. 本地执行回环：`DeviceControl` 解析 `CtrlCode` 位掩码 + `apps` 数组后分三通道执行（键盘过滤 / 网络限速或禁用 / USB(DUOC) 启停 / 应用黑白名单），其中 LISS 相关能力再经 **UDP 8045** 问 `LissHelper`。

---

## 1. `9003` 的配置侧取证

### 1.1 `core.conf`（随安装包分发）

```
/ConnectPort/9003/
/IpProto/0/
/MutiTeacherIp/…（运行期写入）
```

`ConnectPort` 是本套系统的**主连接端口**；`IpProto` 只影响 UDP 侧地址族选择（见 §6）。

### 1.2 `StudentLogic` 读取 `ConnectPort`

字符串清单（`search_strings("ConnectPort")`）：**全文件仅 1 条**

| 地址 | 值 |
|---|---|
| `0x1023a80c` | `ConnectPort` |

交叉引用（`xrefs 0x1023a80c`）：**仅 1 处** `0x1007414d`，位于 `FUN_100740f0`（`0x100740f0..0x100743b1`，706 字节）。

### 1.3 保存位置：连接对象 `+0x60`

`FUN_100740f0` 的关键汇编（节选）：

```
0x1007414d: PUSH 0x1023a80c          ; "ConnectPort"
0x10074152: CALL 0x100133f0          ; std::string 临时对象（key）
0x10074157: CALL 0x1000aa90          ; 读 core.conf → int
0x1007415f: MOV  [EBP-0x50], EAX
0x10074165: MOV  DX, word [EBP-0x50]
0x10074169: MOV  word [ECX+0x60], DX ; ← ConnectPort = 9003 存入对象 +0x60
0x10074170: MOV  dword [EAX+0x64], 0x1e   ; 相邻字段=30
```

同函数读取的其它键（顺序与偏移）：

| 键 | 偏移 | 说明 |
|---|---|---|
| `SearchType`（`0x1023a800`） | — | 先读，用于分支 |
| `ConnectPort`（`0x1023a80c`） | `+0x60` (u16) | **9003** |
| `SharedDeskTopAppBindPort`（`0x1023a818`） | `+0x6a` (u16) | 共享桌面绑定端口 |
| `VirtualMachineType`（`0x1023a834`） | `+0x6c` (u32) | `local`=1 / `kvm`=2 / 其它 |

> 依据：`ev_d456e8215753f5622218c82c9d9da8b90cc1fb1a4d275a195784d897de78c607`（字符串块字节）、
> `ev_2872b6e86b6c9bc69aa7441630cc54f7280ff02b3098d76b737c35906288581e`（`FUN_100740f0` 全汇编）、
> `ev_302114e317f632b1e0a891d805f210f31be1ea50096bf15e41819ea76e3e3ede`（伪码）。

### 1.4 端口字段的消费点

按指令字节扫描 `MOVZX r32, word ptr [reg+0x60]`（`0F B7 ?? 60`）：
只有 `0F B7 48 60`（`movzx ecx, word [eax+0x60]`）命中，且两处都在 **`FUN_10083d20`**：

| 命中地址 | 所在函数 |
|---|---|
| `0x10084627` | `FUN_10083d20` |
| `0x1008574e` | `FUN_10083d20` |

`0x10084627` 的上下文（汇编）：

```
0x10084615: MOV  ECX, [EBP-0x494]      ; this
0x1008461b: CALL 0x1002acc0            ; 取远端 IP 字符串
0x10084620: PUSH EAX
0x10084621: MOV  EAX, [EBP-0x494]      ; this
0x10084627: MOVZX ECX, word [EAX+0x60] ; ← 端口 = ConnectPort = 9003
0x1008462b: PUSH ECX
0x1008462c: SUB  ESP, 0x18
0x10084637: LEA  EDX, [EBP-0x110]
0x1008463d: PUSH EDX
0x1008463e: CALL 0x100132b0            ; std::string 拷贝
0x10084643: MOV  EAX, [EBP-0x494]
0x10084649: PUSH EAX                   ; this
0x1008464a: PUSH 0x100824e0            ; ← 完成回调
0x1008464f: LEA  ECX, [EBP-0x450]
0x10084655: PUSH ECX
0x1008465a: CALL 0x1004e3e0            ; Boost.Asio 异步连接发起
```

`FUN_1004e3e0` 规模 88 条指令 / 9 个被调用者 / 1 个调用者，符合 Asio `async_connect` 外层封装；其下层 connect 原语为 `FUN_100312c0`（23 字节包装，调用 `connect`，调用点 `0x100312cf`，其唯一上层引用 `0x10036b15`）。

> 依据：`ev_ef6e91017b6b887c8e3439e1d292b3a9aa5e21ebc31200530b66b98be172ecfc`（字节扫描）、
> `ev_2ad74c9d8b562af9a445d0c856c57039323845141fb2af89532aaa7cec93da27`（该段汇编）、
> `ev_7d7b52a9415278f145cbb901355b0da1207eaac4d2ca614fa8d29d6d28e67285`（`FUN_1004e3e0` 摘要）、
> `ev_b2d2fcd075e5147db60f8bbeae05808bbf9f4dd8debbfc5217c0df6bc85f4fbf`（`connect` IAT 引用）、
> `ev_96b3ca75c0dd845263467610702a9ec7250c0c1f8f0910492503043c463ff6a9`（`FUN_100312c0` 引用）。

### 1.5 「学生端不监听 9003」

`listen` 的 IAT 槽（`0x10234700`）全文件只有**一个**引用：`0x1003823f`，位于 `FUN_10038210`（105 字节），即 Asio `select_interrupter` 的自唤醒 socket 对（`inet_addr(0x7F000001)`、端口 0）。
另有 `accept`（`0x10031274`）与 `AcceptEx`（`0x101f6b4d`）引用，均位于 Asio 内部收发/接受包装层，且工程内没有对应的 `bind(...9003)` 逻辑。

⇒ 结构上：**教师端listen 9003，学生端 connect 9003**。这一点与运行期日志一致：

```
[StudentLogic][GetDataFromTeacher]_TalkbackClient.Start[local_ip:%s][remote_ip:%s][port:%d]
```

> 依据：`ev_2ab28137a5e3f979dee3a2cd31d78a9ff6f6398328c0e8a3964ce35af605fc67`（`listen` 唯一引用）、
> `ev_95e8b60a81aadd59c6e0f83587525d1e2a529ca986224e2a416d2b91fb38bdc9`（`accept`）、
> `ev_6d54e66891adf438cdf55fb65a1559617464d41d4be5abc7351a8b169e9a010c`（`AcceptEx`）、
> `ev_813fc360dbd75923bcd1c56261331d2237563feea2c9737fc7a389a33bfdf8cf`（日志字符串清单）。

---

## 2. 收包 → 分派 的调用链

```
Asio socket 可读
   └─ 完成/事件回调 FUN_1008d760(id)        ; 源码: if (DAT_102a8688) FUN_10083d20(param_3)
        └─ FUN_10083d20(eventId)            ; 2239 条指令 / 178 块 / 114 被调用者
             ├─ if (this->[0x3d8] == eventId && this->[0x70])
             │    ├─ FUN_1001ce60(this->[0x70], &buf)   ; 取一帧（返回 bool）
             │    ├─ FUN_10019c70(buf)                  ; 取 payload 指针
             │    ├─ FUN_1002f290(buf)                  ; 取 payload 长度
             │    └─ FUN_10076160(this, ptr, len)       ; ← 协议分派器
             └─ 其它 eventId 分支（重连/心跳等）
```

`FUN_10083d20` 的入口汇编（节选）：

```
0x10083d62: MOV  ECX, [EAX+0x3d8]
0x10083d68: CMP  ECX, [EBP+0x8]        ; 比较事件 id
0x10083d6b: JNZ  0x10083dcc
0x10083d73: CMP  dword [EDX+0x70], 0
0x10083d77: JZ   0x10083dcc
0x10083d86: MOV  ECX, [ECX+0x70]       ; 帧缓冲对象
0x10083d89: CALL 0x1001ce60
0x10083d95: MOV  ECX, [EBP-0x4d4]
0x10083d9b: CALL 0x10019c70
0x10083da0: PUSH EAX
0x10083da7: CALL 0x1002f290
0x10083dac: PUSH EAX
0x10083dad: MOV  ECX, [EBP-0x494]      ; this
0x10083db3: CALL 0x10076160            ; ← 分派
```

> 依据：`ev_afcb3d7690fc2d960717cf659deca2763089a228dccb1dd7741402d83f9c8870`（`FUN_10083d20` 完整证据）、
> `ev_59b119b4ff07cfeebff5a51ae0a685bba3a443f420ce8d79ce64f243f94d3949`（首 70 条汇编）、
> `ev_ab8a6433c7fc89c26b7912efa9e0a0e004827d8ec53f99e31e6dc00f5c93a187`（`FUN_1008d760` 伪码）、
> `ev_1c2d0ad6e2f8752df5e55b873bbf308bcbfe5d411e9f978cb22589a4947c99c9`（`0x10083db3` 指令）。

---

## 3. 帧格式（由分派器反推并逐指令验证）

`FUN_10076160(param_1, param_2)` 开头（伪码）：

```
iStack_3e51c = *param_1;        // cmd
iStack_3e510 = param_1[1];      // f1
iStack_3e50c = param_1[2];      // f2
sStack_3e508 = param_1[3];      // len
...
memcpy(local, param_1 + 4, param_2 - 0x10);   // payload（+0x10 起）
```

⇒ 线上的数据报/流帧：

```
偏移 +0x00  u32 cmd
偏移 +0x04  u32 f1
偏移 +0x08  u32 f2
偏移 +0x0C  u32 len
偏移 +0x10  payload[len]
```

每个分支都用 `(cmd[, f1, f2])` 三重条件筛选，例如：

```
0x10078f0d: CMP dword [EBP-0x1518], 0x15      ; cmd 21
0x10078fcf: CMP dword [EBP-0x1518], 0x70      ; cmd 112
0x1007901c: CMP dword [EBP-0x1518], 0x1f4     ; cmd 500
0x1007917a: CMP dword [EBP-0x1508], 0x2f      ; cmd 47
```

ASCII 分支示例（伪码）：`if (cmd == 0x56 'V')`、`0x57 'W'`、`0x5f '_'`、`0x61 'a'`、`0x63 'c'`、`0x65 'e'`、`0x67 'g'`、`0x69 'i'`、`0x6a 'j'`、`0x6f 'o'`、`0x71 'q'`、`0x72 'r'`、`0x73 's'`、`0x74 't'`、`0x75 'u'`、`0x77 'w'`、`0x78 'x'`、`0x79 'y'`、`0x7a 'z'`、`0x7d '}'`；其中 `'W'` 还按 `f2∈{1,2,3}` 三分支。

> 依据：`ev_5c3fd25b0b2a09fd6e4b41d5cdfb504f769696920cc03c28a1bfa5accdae23cd`（`FUN_10076160` 完整证据）、
> `ev_5a4560da301a017c3d530a22719b1aad8eb37897212ad87c65b7af1eb802f1a4`（摘要：5489 条指令 / 82 字符串）、
> `ev_123afc7078c9cb24c2905035098746b1af59168d443e7047c3e5dfc5e8d25089` / `ev_2ea45d91948f60ed9b537f09cfad3764cfc83241aa5d29def12e8e5e8ece64c0` / `ev_b4401b27d54f397f626aebec08fd6ed3b9664ab0d135d3c9826ac75031afef2d` / `ev_e9322798c1b033a98fc128da8762917cab344dfa38ec22921340be7e73e941f4`（伪码分页）。

---

## 4. 分派器引用的字符串语义（命令族）

`FUN_10076160` 引用 82 个字符串，按功能归类（地址为字符串 VA）：

| 族 | 证据字符串 |
|---|---|
| 连接 | `id:%d,`、`connected`、`disconnted`、`[StudentLogic][GetDataFromTeacher]_TalkbackClient.Start[local_ip:%s][remote_ip:%s][port:%d]` |
| 配置读取 | `ScreenUdpVerityPort`、`TransferType`、`MutiTeacherIp`、`home_work_server_ip`、`GeneralEducation`、`OnceConfigIp`、`IpProto` |
| 行为管控相关 | `get json bLockAfterNetWorkBroken:%d`、`blacklock:%s`、`bLockKeyBorad start:%d`、`bLockKeyBorad stop:%d`、`Set Lock machine After Network broken`、`Cancel Setting Of Locking machine After Network broken`（均通过 `ConfBackupRestore.exe` 执行） |
| 屏幕/演示 | `SharedDesktop.Start`、`multi_render.Start`、`xueshengyanshi_teacher` |
| 语音对讲 | `AUDIOTALKSWITCH-PERMITTALK/AUTOTALK/LIMITTALK/EXITAUDIOTALK`、`AudioTalkingCmd`、`VoiceTalk:TSpace no work now`、传输模式 `udpSingle` |
| 文件/考试 | `Recv FILETRANSFER, start Client_console`、`Recv EXAMFILETRANSFER, start Client_console`、`client_console.exe`、`%s %d 0 0`、`%s %d 0 1` |
| 弹幕 | `Qt BARRAGEMSG Type:%s`、`BARRAGEMSG json error` |
| 其它 | `callSign:%s`、`UpdateLocalStuInfo`、`context`、`info`、`/`、`new folder:%s`、`redirectUseDir folder:%s` |

> 依据：`ev_813fc360dbd75923bcd1c56261331d2237563feea2c9737fc7a389a33bfdf8cf`（全 82 条，含引用源地址）。

---

## 5. `cmd 500`（行为管控）分支：逐指令

伪码结构（`cmd == 500`，`iStack_3e51c` 即 `cmd`）：

```c
else if (cmd == 500) {
  if (0 < (int)len) {
    buf = new char[len+1];  memset(buf, 0, len+1);  memcpy(buf, payload, len);
    // 1) 日志：LOG("info", buf)
    std::string msg(buf);        // FUN_100133f0
    std::string lvl("info");     // FUN_100133f0（字符串 0x1023b5cc = "info"）
    FUN_1001dc20(lvl, msg);      // 两参数字符串日志器
    // 2) 转发：把同一份 buf 原样发到 127.0.0.1:8454
    std::string body(buf);
    FUN_1008e6c0(body, 0x2106 /*8454*/, "127.0.0.1");
    free(buf);
  }
}
```

关键点（全部有单条指令级证据）：

| 事实 | 证据 |
|---|---|
| 分支判定 `cmd == 0x1F4 (500)` 且 `len > 0` | `0x1007901c: CMP [EBP-0x1518], 0x1f4`；`0x1007902c: CMP [EBP-0x1508], 0` |
| payload 的拷贝（`memset/memcpy`，长度=len，内容=帧体） | `0x10079042..0x10079086` |
| 先 `LOG("info", payload)` | `0x100790c9: PUSH 0x1023b5cc`（`"info"`）；`0x100790d5: CALL 0x1001dc20` |
| 目标是 `127.0.0.1` | `0x10079111: PUSH 0x1023b5d4` |
| 端口 8454 | `0x10079101: PUSH 0x2106` |
| 发送 | `0x10079122: CALL 0x1008e6c0` |

`FUN_1008e6c0` = 通用 UDP 发送器：

```
读 IpProto（==6 → IPv6，否则 IPv4）
htons(port) → inet_pton → socket() → sendto() → Sleep(10) → closesocket()
```

⇒ 学生端**不解析**策略 JSON：整个 `StudentLogic.dll` 中检索不到 `CtrlCode`、`ctrlCode`、`apps`、`"app"` 任一字节序列（ASCII 与 UTF-16 均无）。策略 JSON 只在两个地方存在键名：**教师端生成处**与 **`DeviceControl` 解析处**。

> 依据：`ev_9693bd1a89b4cf75fffacedfd9fb50bb12b3ba4731d5120d86fc0a1a7f586a3d`（`0x1007902c..0x10079158` 汇编）、
> `ev_dac3cb8c63fe15bc9fc4d96153ef2b1112410ffb9b6d7a34ebe2986cf3f66e9c`（发送前汇编）、
> `ev_edb42cb0de185c02d05531845a1218c43fbe09cc4295f309b9b75ecdfb5e15b7`（`"info"`/`"127.0.0.1"` 字节）、
> `ev_60920814eae787bba022e17f658104a660cb3c1b588caf3596d43de7fb8ef390`（`PUSH 0x2106`）、
> `ev_9026995b3cc2a3b28d798215af8d6e13381a529e5904d2500a526ac5cbc937cf`（`FUN_1008e6c0` 伪码）、
> `ev_b2ad59c8d5159b2c8680c696c41767dbe99501f05e88eaf28117bbeefbf176ee`（`FUN_100133f0` = `std::string` 构造）、
> `ev_fda234ac7a3919ee07eba31bc8a836016a5c2a7968ce7cefdb756910c2228a1d`（`FUN_1001dc20` = 两参数字符串日志器）。

---

## 6. 本地回环与「行为管控」的实际执行

```
教师端 (MainLogic)
   │  TCP 9003，帧 [cmd=500][f1][f2][len][策略JSON]
   ▼
学生端 StudentLogic
   │  仅日志 + 透明转发
   ▼  UDP 127.0.0.1:8454
DeviceControl_x64/x86
   ├─ 解析 CtrlCode 位掩码 + apps 数组（devicecontrol/01 §7）
   ├─ 自身三通道执行：
   │    · 键盘过滤（Keyfilter / KC）
   │    · 网络：NET_LIMIT_INFO{mode=2 禁用 / mode=3 启用} + IP/城市名单
   │    · USB：EasyUsb/DUOC 启停
   │    · 应用：进程监控 + 黑/白名单
   └─ LISS 能力协商  UDP 127.0.0.1:8045 → LissHelper（加载 LISSClientSDK 后执行真实管控）
```

### 6.1 `CtrlCode` 位 → 动作（devicecontrol/01 §7.2 已逐位取证）

| 位 | 动作 |
|---|---|
| `& 1` | **禁用外网（`Disable NetWork`）** —— `NET_LIMIT_INFO{mode=2}`（2026-09-22 抓包实测复现，见 §10） |
| `& 2` | 启用网络规则（`Enable NetWork`，`mode=3` + `SetWhiteRule`） |
| `& 4` | DUOC 停用（`EasyUsb_StopWorking`） |
| `& 8` | 应用管控停用 |
| `& 0x10` | 应用黑名单模式 |
| `& 0x100` | 应用管控启用（白/黑分支前提） |
| `& 0x1000` | DUOC 启用（`EasyUsb_StartWorking`） |
| `& 0x10000` / `& 0x100000` | FbdAssets 开关 / 白黑模式选择 |
| 组合 | `Disable NetWork`：`NET_LIMIT_INFO{mode=2}` + IP/城市名单 |

父子校验：`(CtrlCode & 0xBC000000) == 0xBC000000`，不满足则整包丢弃。

> **2026-11-08 抓包复核（详见 [`02_PCAP_ANALYSIS.md`](02_PCAP_ANALYSIS.md) §5/§6）**：
> 实测策略 `CtrlCode = -1140850671 (0xBC000011)` 期间学生机**非私网流量归零、LAN 教学流量不受影响**；清空为 `0xBC000000` 后立即恢复。`DeviceControl_x64!FUN_140029310` 的指令级证据显示 `& 1` 走 `Disable NetWork` 分支（`0x140029575 AND 1` → `[RSP+0x21]` → `0x140029c23` → 日志 `0x140029c50`），因此 **`& 1` 应读作“禁用外网”，而非旧表的“键盘过滤”**；`& 2` 才是 `Enable NetWork`。其余位（`&4/&8/&0x10/&0x100/&0x1000/&0x10000`）的精确动作名仍以 `devicecontrol/01` §7.2 + 本次勘误为准。

### 6.2 `8045` 的角色

`DeviceControl` 在收到策略后，还要问 `LissHelper`：

- `support-use-device-control{networktraffic,network,device,process}` → 上报“本机支持哪些管控”；
- `stop-device-control{...}` → 请求停止相应管控（fire-and-forget）。

语义陷阱：`support-*` 的判定是 `!(reply == "failed")` —— **超时等于“支持”**（没人应答时返回假支持）。因此未安装 LISS 时，管控会表现为“支持但没有实际效果”。

> 详见 [`others/07_PORT_8045_LOOPBACK.md`](../others/07_PORT_8045_LOOPBACK.md) §3/§4。

### 6.3 学生端本地直接执行的“管控类”动作（不经 8454）

`FUN_10076160` 的其它命令分支直接在本机执行，且与“行为管控”同属教学管理面：

| 功能 | 证据字符串（同上 §4） |
|---|---|
| 键盘/鼠标锁定 | `bLockKeyBorad start:%d` / `stop:%d`、`blacklock:%s` |
| 断网锁机（策略持久化） | `get json bLockAfterNetWorkBroken:%d`、`ConfBackupRestore.exe` + `Set/Cancel Lock machine After Network broken` |
| 文件/考试文件传输 | `client_console.exe %s %d 0 0|1` |
| 屏幕共享 / 多屏渲染 | `SharedDesktop.Start`、`multi_render.Start`、`xueshengyanshi_teacher` |
| 语音对讲 | `AUDIOTALKSWITCH-*`、`udpSingle` |
| 弹幕 | `Qt BARRAGEMSG Type:%s` |

---

## 7. 安全含义

| 项 | 结论（基于本报告证据） |
|---|---|
| 传输 | 教师端监听、学生端主动连接的 **TCP 9003**（Asio 异步连接）；端口来自 `core.conf /ConnectPort/` |
| 认证 | 帧头 16 字节中**没有** token/会话/签名/序号字段；业务层是否有校验（如 `context` 字段）**未验证**（需抓包） |
| 策略来源授权 | 学生端对 `cmd 500` 的 payload **不做任何来源或内容校验**，直接转发给本机 `DeviceControl`；只要能在 9003 上冒充教师端，就能让整班学生机执行任意管控策略 |
| 横向影响 | 后果不是 RCE，而是**教学管控被篡改/关闭**（USB、网络、应用黑白名单、键盘过滤），以及 `ConfBackupRestore.exe` 断网锁机持久化（若被注入） |
| 与 9030 的区别 | 9003 = 教学业务通道（教师↔学生）；9030 = MMPC 本机 SYSTEM 命令总线；两者无直接关系 |

---

## 8. 证据索引（REA evidence_id）

| 用途 | evidence_id |
|---|---|
| `ConnectPort` 字符串清单 | `ev_cbec73b3025694f272c3ca93712e4f03e99b78ff8edc17e4ca0334acb7b8c798` |
| `ConnectPort` 字符串交叉引用 | `ev_869641baed067498f3e5d68bf6f9b89ff41a14587154b1eba385e8d5fa34f4f2` |
| 包含 `0x1007414d` 的函数 | `ev_1e1917252e2c9d87462aad9e1d3a7c41d88aaa4f163d6491b66d9f15320e083a` |
| `FUN_100740f0` 汇编 / 伪码 / 字符串块 | `ev_2872b6e8…` / `ev_302114e3…` / `ev_d456e821…` |
| 对象 `+0x60` 读取点（2 处） | `ev_ef6e91017b6b887c8e3439e1d292b3a9aa5e21ebc31200530b66b98be172ecfc` |
| 9003 → `async_connect` 现场汇编 | `ev_2ad74c9d8b562af9a445d0c856c57039323845141fb2af89532aaa7cec93da27` |
| `FUN_1004e3e0` 摘要 | `ev_7d7b52a9415278f145cbb901355b0da1207eaac4d2ca614fa8d29d6d28e67285` |
| `listen` 唯一引用 | `ev_2ab28137a5e3f979dee3a2cd31d78a9ff6f6398328c0e8a3964ce35af605fc67` |
| `accept` / `AcceptEx` 引用 | `ev_95e8b60a…` / `ev_6d54e668…` |
| 收包分派函数 `FUN_10083d20` | `ev_afcb3d76…`（完整）、`ev_59b119b4…`（首 70 条） |
| 事件蹦床 `FUN_1008d760` | `ev_ab8a6433…`（伪码）、`ev_102a4142…`（摘要） |
| 分派器 `FUN_10076160` | `ev_5c3fd25b…`（完整）、`ev_5a4560da…`（摘要） |
| 分派器引用字符串（82 条） | `ev_813fc360dbd75923bcd1c56261331d2237563feea2c9737fc7a389a33bfdf8cf` |
| `cmd 500` 分支汇编 | `ev_9693bd1a89b4cf75fffacedfd9fb50bb12b3ba4731d5120d86fc0a1a7f586a3d`、`ev_dac3cb8c63fe15bc9fc4d96153ef2b1112410ffb9b6d7a34ebe2986cf3f66e9c` |
| `"info"` / `"127.0.0.1"` 字节 | `ev_edb42cb0de185c02d05531845a1218c43fbe09cc4295f309b9b75ecdfb5e15b7` |
| `PUSH 0x2106` | `ev_60920814eae787bba022e17f658104a660cb3c1b588caf3596d43de7fb8ef390` |
| `FUN_1008e6c0`（UDP 发送器） | `ev_9026995b3cc2a3b28d798215af8d6e13381a529e5904d2500a526ac5cbc937cf` |
| `FUN_100133f0` / `FUN_1001dc20` | `ev_b2ad59c8…`（`std::string` 构造）/ `ev_fda234ac…`（两参数字符串日志器） |
| `StudentLogic` 导入表（含 WS2_32 全量） | `ev_a23d4c5e83a5d84bbcf4021a2842e6944351434829266e6e56db92b0f772fb41` |

---

## 9. 未决项与后续取证建议

1. **教师端监听代码未在本轮打开**：`MainLogic.dll` 也用 `ConnectPort`，但 `listen` 现场未逐函数核实（静态结论来自"学生端无监听"）。建议下一轮对 `MainLogic.dll` 做 9003 `bind/listen/accept` 取证。
2. **业务层鉴权**：帧头无 token，但 `context`/`callSign` 字段可能承载会话标识；需真机抓 9003 流量确认是否存在会话校验。
3. **`cmd 500` 的 `f1/f2` 语义**：本轮只确认 `cmd` 与 `len`；`f1/f2` 的取值分支未逐条展开（对转发行为无影响）。
4. **策略 JSON 的教师端生成点**：`MainLogic.dll` 中应存在 `CtrlCode`/`apps` 字面量，建议直接检索确认，从而把"谁决定管控内容"钉死。
5. **`DeviceControl` 的 `CtrlCode` 位语义**为既有 REA 结论（`devicecontrol/01` §7.2），本轮未重复打开 x64 目标复核。
---

## 10. 抓包实测验证（2026-09-22，学生机以太网 + Loopback 同步抓包）

> 完整分析见 [`02_PCAP_ANALYSIS.md`](02_PCAP_ANALYSIS.md)；本节只列“静态结论被实测确认/修正”的要点。

| 静态结论 | 实测结果 |
|---|---|
| 教师端监听 9003、学生端为客户端 | ✅ `192.168.1.57:52990 → 192.168.1.200:9003`（t=30.669 SYN）、`192.168.1.57:60110 → 192.168.1.200:9003`（t=162.659 SYN） |
| 帧头 4×u32 + payload（本报告 §3） | ✅ 343 帧全部对齐；补充：帧前另有 4 字节总长前缀（`bodyLen = 16 + payloadLen`） |
| `cmd 500` 转发 8454 | ✅ 策略帧后 **+0.14 s** 出现 `127.0.0.1:8454` 报文，payload **逐字节相同** |
| 学生端不解析策略 | ✅ `StudentLogic` 仅日志 + 转发（`CtrlCode`/`tipInfo` 字面量只在 `Teacher.exe`/`MainLogic.dll`/`Student.exe`） |
| `8045` 需 LISS | ✅ `check-liss-sdk` 实测回 **`failed`** |
| `&1` 位语义 | ❌ **修正**：`&1 = 禁用外网（Disable NetWork）`；`&2 = Enable NetWork` |
| 策略内容 | ✅ 实测原文：`{"CtrlCode":-1140850671,"sendState":1,"serverIp":"192.168.1.200","tipInfo":"网页已经被拦截，请不要搜索限制内容!"}`（`tipInfo` 为 GBK） |

**可复现对照实验**：策略 `0xBC000011` 生效（30.95 s）→ 学生机外网流量归零（31–147 s）；清空 `0xBC000000`（147.6 s）→ 外网恢复（148–163 s）；再次下发（163.78 s）→ 外网再次归零，而 LAN 内 9003（含学生屏幕 JPEG 上传）全程不断。
