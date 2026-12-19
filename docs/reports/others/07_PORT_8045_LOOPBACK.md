# 回环端口 8045（LissHelper）深挖：谁在用它、发什么、怎么发

> 目标：`LissHelper.exe`（185,856 B，sha256 `f8e504298629d1edb4062b862f21375f3e864fc97a75ac08ee2df4b94cbb7df2`）
> 及学生端各组件（`StudentLogic.dll` / `DeviceControl_x64|x86.exe` / `MultiClient.exe`）。
> 方法：REA 6.8.0 + Ghidra 12.1.3，全部为 shipped-artifact 静态证据；文中证据 ID 可在本会话 `get_evidence_bundle` 复核。
> 前置报告：[`03_LISSHELPER_REVERSE.md`](03_LISSHELPER_REVERSE.md)（服务端 1,092 函数全量逆向）。
> **完整报文规范（可发送/可解析全集、字段类型与默认值、回包判定、抓包核对）**：见 [`../behaviorcontrol/03_8045_PROTOCOL_SPEC.md`](../behaviorcontrol/03_8045_PROTOCOL_SPEC.md)。

---

## §0 结论速览

| # | 结论 | 依据 |
|---|---|---|
| 1 | **8045 = 学生端「行为管控 / 设备管控」的回环命令口**，用户猜测成立 | `DeviceControl` 向 `127.0.0.1:8045` 发 `support-use-device-control` / `stop-device-control` |
| 2 | 传输是 **UDP、单包 JSON、同步请求/应答**，服务端回纯文本 `success` / `failed` | `FUN_140027bb0`（有应答）/ `FUN_140027850`（无应答） |
| 3 | 客户端**只校验回包源端口 == 8045**，无签名 / 无 nonce / 无 token | `FUN_140027bb0` 内 `recvfrom` 后仅比较源端口 |
| 4 | **超时 = 视为“支持”**：`support-use-device-control` 的回包只有等于 `failed` 才算假；且服务端在**无 SDK 时也回 `success`（fail-open）** | `FUN_140027440` 返回 `!(reply=="failed")`；`LissHelper!FUN_0040df20` 无 SDK 分支落到末尾 `return 1` |
| 5 | 客户端用哪个地址由 `skin\core.conf` 的 **`IpProto`** 决定；**出厂值 0 ⇒ 走 IPv4 `127.0.0.1`** | `core.conf: /IpProto/0/`；`FUN_140002190` |
| 6 | 由此 **闭合** `03_LISSHELPER_REVERSE.md §18.2 U2`：生产路径就是 IPv4 → 服务端 `[::]:8045` 必然接受 IPv4 映射流量（否则功能不可用） | 1+5 |
| 7 | **本地任意进程可冒充 LissHelper**（在 8045 上回 `failed`）让 DeviceControl 认为“不支持管控” ⇒ 管控可被本地降级 | 3+4 |
| 8 | **激活前提（已被 Actions 实测修正）**：本安装包不带 `LISSClientSDK.dll`；但 **MMPC 服务启动约 10 s 后会拉起 `LissHelper.exe`，8045 立即监听并应答**（`check=failed`、`can=success`、`support=success(fail-open)`、`stop=success`）。静态“零入边”只说明 StudentLogic/MultiClient 包装不易静态证实调用，**不等于总线不活跃**（§9.3/§9.4） | §9.3、§9.4 |

---

## §1 客户端矩阵（谁向 8045 发包）

| 组件 | 发出的命令 |
|---|---|
| **StudentLogic.dll** | 全部 6 条：`can-broadcast` / `send-broadcast-type` / `check-liss-sdk` / `support-use-device-control` / `stop-device-control` / `start-lissNet` |
| **DeviceControl_x64.exe / x86** | 4 条：`check-liss-sdk` / `support-use-device-control` / `stop-device-control` / `start-lissNet` |
| **MultiClient.exe** | 2 条：`can-broadcast` / `send-broadcast-type` |
| `MMPC.exe` | **不**用 8045（只含 `start-lissNet` 字符串、无 `0x1F6D`）——它自己按 `x64\x64\LISSNetInfoSniffer.exe` 直接拉起（见 `00_OVERVIEW.md §9.2` 的缺文件缺陷） |
| `LissHelper.exe` | 服务端（6 条命令的分派表） |

> 判定方法：全样本 PE 扫描 `"can-broadcast"` 等 6 个命令字符串 + `0x1F6D(8045)` 常量；命中矩阵见上。

### 1.1 逐函数明细（REA 指令级）

| 组件 | 发送函数 | 报文 | 回包处理 |
|---|---|---|---|
| StudentLogic.dll | `0x100732C0` | `{"type":"can-broadcast"}` | 有（`operator==(reply,"failed")`，见 `0x100733E0`） |
| StudentLogic.dll | `0x10082BA0` | `{"type":"check-liss-sdk"}` | 有 |
| StudentLogic.dll | `0x10083060` | `{"type":"send-broadcast-type","broadcasttype":<str>,"start":<bool>}` | 无（`FUN_1008E6C0` 分支） |
| StudentLogic.dll | `0x10083430` | `{"type":"start-lissNet","ip":<str>,"mac":<str>,"filepath":<str>}` | 无 |
| StudentLogic.dll | `0x100836A0` | `{"type":"stop-device-control","stopnetworktraffic":b,"stopnetwork":b,"stopdevice":b,"stopprocess":b}` | 有（`FUN_1008E960` + 回调） |
| StudentLogic.dll | `0x100838A0` | `{"type":"support-use-device-control","networktraffic":b,"network":b,"device":b,"process":b}` | 有 |
| MultiClient.exe | `0x415A30` | `{"type":"can-broadcast"}` | 有（`operator==(...,"failed")`，调用者 `0x415B50`） |
| MultiClient.exe | `0x418D80` | `{"type":"send-broadcast-type","broadcasttype":<str>,"start":<bool>}` | 无（调用者 `0x4197A0`） |
| DeviceControl_x64 | `0x140025500/650/830/AA0` | 见 §2 | 见 §2 |

- **StudentLogic 侧地址固定**：`FUN_100133F0("127.0.0.1")` + `puStack… = 0x1F6D`，**没有** `IpProto` 分支（与 DeviceControl 不同）。
- 证据：`ev_960843fdfc7647de099fb8fb7acf3d4dc2418482cd5da263cc10c80b55aa07d3`（三个包装）、
  `ev_bcce763b8d4b0a773eb597ce95d07b5aab344cf8b6430a54ac050b7e308c1d3e`（4 个上层包装）、
  `ev_8f38d946…`（DeviceControl 四个包装）。

> 命令字符串证据：`ev_f7da49a22bcbc06f56b83caa8e5d944ee7d74f73a22464457f5b7eaef5e02429`（DeviceControl 的 `support/stop`）。

---

## §2 四个 client 包装（DeviceControl_x64，指令级）

同一函数族，均为「构造 JSON → 走 `FUN_140027bb0/850` 发到 `127.0.0.1:8045`」：

| 函数 | 报文 | 是否等回包 |
|---|---|---|
| `FUN_140025500` | `{"type":"check-liss-sdk"}` | ✅ 返回回包字符串 |
| `FUN_140025650` | `{"type":"start-lissNet","ip":…,"mac":…,"filepath":…}` | ❌ fire-and-forget（发完 `Sleep(10)`） |
| `FUN_140025830` | `{"type":"stop-device-control","stopnetworktraffic":b,"stopnetwork":b,"stopdevice":b,"stopprocess":b}` | ❌ |
| `FUN_140025aa0` | `{"type":"support-use-device-control","networktraffic":b,"network":b,"device":b,"process":b}` | ✅ |

键名原文（`.rdata` `0x140065380` 起）：`ev_2ca7f85582db9e21cab9f0a8a61bd74ce51ceefa274156acb456033cdb0ce1bb`
```
"::"  "socket INVALID_SOCKET"  "type"  "start-lissNet"  "ip"  "mac"  "filepath"
"support-use-device-control" "networktraffic" "network" "device" "process"
"check-liss-sdk" "stop-device-control" "stopnetworktraffic" "stopnetwork" "stopdevice" "stopprocess"
```
四个包装的反编译：`ev_8f38d9462d8f4899f13337544a23fecb2c1cfa2598285cd7cbd4583e77042ddc`。

---

## §3 行为管控语义：位图 → 四个维度

入站入口 `FUN_140029310`（5,061 B，**静态无调用者** ⇒ 由函数指针/消息映射进入）把「管控配置位图」
翻译成 8 个布尔量，再分两批下发：

```c
if ((bitmap & 4) != 0) { ... log("Disbale DUOC");                 stop[2]=1; }   // 设备
if ((bitmap & 8) != 0) { ... log("Disable Application Limit");    stop[3]=1; }   // 进程/应用
if (0 < (int)bitmap)   FUN_1400273d0(stop[0..3]);                 // → stop-device-control
support_ok = FUN_140027440(sup[0..3]);                            // → support-use-device-control
if (support_ok) { if (sup.network) { ... "Disable NetWork" ... 应用限速结构 NET_LIMIT_INFO ... } }
```
证据：`ev_ca2c472d0494fff4f5c7737d112fa83d2ead6e3f8c50acf189e0eddf20c470f1`

它引用的开关字符串（即「行为管控」的面板）：
`Enable KC` / `Disable Keyfilter`（键盘过滤）、`Enable NetWork` / `Disable NetWork`（网络）、
`Enable DUOC` / `Disbale DUOC`、`Enable Application Limit` / `Disable Application Limit`、
`Enable Application White Mode` / `Enable Application Black Mode`（应用白/黑名单）、
`LissSdk exist`、`keywords.json`、`UIStudentMainWnd`。

⇒ **"行为管控" = 键盘 / 网络 / 设备(DUOC) / 应用(进程) 四个维度**，其开关状态最终以
`support-use-device-control`（上报支持位）与 `stop-device-control`（请求停止位）交给 LissHelper。

---

## §4 传输细节（`FUN_140027bb0` / `FUN_140027850`）

```
IpProto == 6 ?  把 "127.0.0.1" 改写成 "::1" : 保持 IPv4
本地 bind：端口 = param_3 + 10（即 8045+10 = 8055），失败则 +1 递增重试
sendto 目标：param_3（8045）
等回包（仅 FUN_140027bb0）：
    select(timeout = {0s, 100000us} = 100 ms) × 最多 100 轮   ⇒ 上限 ≈10 s
    recvfrom 后 **只检查源端口 == 8045**，其余一概不校验
    回包按 NUL 截断，长度 > 0x3FF 触发 __report_rangecheckfailure
无回包 ⇒ 返回空串
```
证据：`ev_7cb751d9d82bc2b4267c5e6f727b892af43c33ccb48f54d924ea57dcda02d1f2`

**判定语义（关键缺陷）**：`FUN_140027440` 里
```c
cVar1 = FUN_1400020b0(reply, "failed");   // 相等判断
return (cVar1 == '\0');                    // 只有严格等于 "failed" 才返回 false
```
⇒ **超时/空回包被当成“支持”**（true）。LissHelper 未运行或被打掉时，DeviceControl 仍会继续应用管控逻辑。

---

## §5 `IpProto` 与 U2 闭合

`FUN_140002190("IpProto")`：配置树查 `/IpProto/0/`，键不存在或为空 → 返回 0。
出厂配置 `skin\core.conf` 实际内容：`/IpProto/0/` ⇒ **0**（证据 `ev_e78a286cb1d602a9d882d352e24b69f1b1fe41ec08c96d88796e797a4b1a2caa`）。

因此默认部署下：
- 客户端走 **IPv4 `127.0.0.1`**；
- 服务端 `LissHelper` 绑定 **`[::]:8045`**（`AF_INET6` 通配、未显式设 `IPV6_V6ONLY`）；
- 两者能对上 ⇒ **Windows 双栈默认接受 IPv4 映射流量**这一点由「厂商自身唯一工作路径」反证成立。

> 这**闭合**了 `03_LISSHELPER_REVERSE.md §18.2 U2`（原为“平台行为推断”）。
> 仍属**静态+配置**推断，若要 100% 钉死需在真机 `netstat -ano -p UDP` 看 8045 绑定形态并发一条 IPv4 包实测。

---

## §6 安全含义

| 面 | 说明 |
|---|---|
| **本地无鉴权** | 8045 只有 `{"type":...}`，无 token/会话/源地址校验；本机任意进程都能驱动 |
| **可冒充服务端** | 客户端只认回包**源端口**。若 LissHelper 未运行，攻击者先占 `UDP 8045` 即可回 `failed` ⇒ 让管控“看起来不支持”；回 `success` 亦可诱导其继续下发限制 |
| **管控可被静默降级** | 因为是 fire-and-forget（`stop-device-control`）且失败无回执，丢掉这些包**不会报错**，只表现为“管控不生效” |
| **局域网暴露面** | 8045 是 `[::]` 通配绑定 ⇒ 与 9030 同样可被同网段直接发；但回包只回给源地址（`WSASendTo`）。风险主要是“可远程改管控状态”，不是 SYSTEM RCE |
| **与 9030 的区别** | 9030 落盘执行脚本 ⇒ SYSTEM 任意命令；8045 只切换管控开关/驱动 SDK 调用 ⇒ 权限取决于 LissHelper 进程（`asInvoker`，通常普通用户） |
| **激活前提** | ① `LissHelper.exe` 运行并绑定 8045 —— **CI 实测默认成立**（MMPC 服务拉起后约 10 s 监听，无需安装 LISS SDK）；② 真实管控/广播/嗅探需 `LISSClientSDK.dll` —— 未安装时命令仍可用但多为 fail-open/空转（§9.3/§9.4）。因此 **8045 的命令面暴露是默认存在的**，实际管控效果才取决于是否安装 LISS |

---

## §7 证据索引

| 结论 | 证据 |
|---|---|
| DeviceControl 是 8045 客户端、4 条命令 | `ev_8f38d946…`、`ev_f7da49a2…`、`ev_e15d7bb4…`、`ev_f7af88e9…`、`ev_f4c5ae09…` |
| 报文键名原文 | `ev_2ca7f855…` |
| 行为管控位图 → 4 维 | `ev_ca2c472d…` |
| 传输/超时/源端口校验 | `ev_7cb751d9…` |
| IpProto 默认 0 | `ev_e78a286c…` |
| 包装函数的调用者 | `ev_a21744d3…`、`ev_9ca9ddce…` |
| 全样本客户端矩阵 | 本报告 §1（PE 字符串+常量扫描，可复现） |
| StudentLogic 6 个包装 | `ev_960843fdfc7647de099fb8fb7acf3d4dc2418482cd5da263cc10c80b55aa07d3` |
| MultiClient 2 个包装 | `ev_7af19817221a998dccf0a5bd38a5ddcfcb2113aaec34ab06c6368702da17d9e9` |
| 两条并行路径（SDK vs 8045） | `ev_8628d18ab23b24530812cb689f972c7dbbc942254516e723fe902b484d48d45c` |
| StudentLogic 导出表（54 项，无 8045 包装） | `ev_6854f4ac75e40f480ddd0aac882289dabda8d368722fdf40ada60594adf073c6` |
| 静态可达性：公开层 0 入边 | `ev_cef88c6576bfab5bbcf0f66bcd75597b113d2bace223c27d5d856531d17271e7`、`ev_6fba822d7d81b747ef020c2c905ea563c3ca49bb7b6517110334b6c618e4fe1c` |

---

## §8 未完成 / 待验证

| # | 项 | 说明 |
|---|---|---|
| 1 | **真机 IPv4 实测** | 见 §5 末尾；静态已足够，实测只差一条 `netstat` + 一发 IPv4 包 |
| 2 | ~~**`StudentLogic.dll` 的 6 个包装**~~ | ✅ **已闭合**：6 个包装全部反编译，字段/目标/回包处理见 §1.1；并发现公开层静态无入边（§9） |
| 3 | ~~**`MultiClient.exe` 的 2 个包装**~~ | ✅ **已闭合**：`0x415A30`/`0x418D80` 已反编译，目标 `127.0.0.1:8045`、字段见 §1.1 |
| 4 | ~~**`can-broadcast` / `send-broadcast-type` 的回包语义**~~ | ✅ **已闭合（客户端侧）**：`can-broadcast` 的调用点 `0x100733E0`/`0x415B50` 均以 `reply == "failed"` 判假；`send-broadcast-type` 为 fire-and-forget |
| 5 | **`start-lissNet` 的 ip/mac 参数来源** | 部分：`StudentLogic!0x1007C1C0` 是上层流程（读配置 → 判 `FUN_10019810` → 发），但 ip/mac 的最终来源仍在更上层，未逐字追完 |
| 6 | **「DUOC」是什么** | 字符串 `Enable DUOC` / `Disbale DUOC`，与 `device` 维度对应；全称未在样本中出现（疑为 “Device Use Of Control” 一类缩写），保持原文不做臆测 |
| 7 | 其他回环端口 | 9030（MMPC，已详）；`TCP 9030`（MultiClient 的 `ws://127.0.0.1:9030` 客户端）；`7777`（**已闭合**：配置键 `ChannleScanPort`，教师频道广播 / 学生接收，见 [`../channelscan/01_FULL_REVERSE.md`](../channelscan/01_FULL_REVERSE.md)）；命名管道 `\\.\Global\com.morningcloud.tcloud.multimedia` |

---

## §9 静态可达性：这些「8045 客户端」在本包里到底跑不跑？

这是本轮最需要如实记录的发现。

### 9.1 两条并行路径：进程内 SDK 调用 vs 8045 代理

`StudentLogic.dll` 里同时存在两种「设备管控」实现：

| 路径 | 实现 | 证据 |
|---|---|---|
| **A. 直接调 LISS SDK** | `FUN_100812D0`（support）/ `FUN_1008CA10`（stop）经函数指针 `DAT_102A8620` / `DAT_102A8624` 调用 SDK 导出；**SDK 指针为空时打印 `[SupportUseDeviceControl] No LissSDK` 并直接返回** | `ev_8628d18ab23b24530812cb689f972c7dbbc942254516e723fe902b484d48d45c` |
| **B. 经 UDP 8045 转给 LissHelper** | `FUN_100838A0` / `FUN_100836A0` 构造 JSON 发 `127.0.0.1:8045` | `ev_960843fd…`、`ev_bcce763b…` |

`DAT_102A8620/24` 的引用点：`0x100734FA`、`0x10073520`、`0x1008135C`、`0x1008139E`、`0x100A118C`（`ev_858f347d335c9e4bb168c699712555d7a3d549df8bd45b68acf9aefbf23628dc`）。

### 9.2 可达性检查（三重）

| 检查 | StudentLogic 的 6 个包装 | MultiClient 的 2 个包装 |
|---|---|---|
| Ghidra `procedure_callers` | 只有「公开包装 → 发送包装」这一层；**公开层 0 入边** | 只有「`0x415B50`→`0x415A30`」「`0x4197A0`→`0x418D80`」；再上层 **0 入边** |
| `xrefs`（含数据引用） | 0 | 0 |
| 文件内 4 字节绝对指针扫描（`struct.pack('<I', VA)`） | **0 命中**（8 个地址全为 0） | **0 命中**（4 个地址全为 0） |

⇒ 在**静态**层面，这些包装既没有直接调用者、也没有出现在任何指针/虚表中；但这**不等于运行时不活跃**（见 §9.4 的 Actions 实测）。

### 9.3 本包不带 LISS SDK 的后果（已被实测修正）

- 包内仅有 `LissHelper.exe`、`x86\LISSNetInfoSniffer.exe`、0 字节 `x86\LISSMonDb.dll`；`HKLM\SOFTWARE\LISSClient` **不存在**，常见目录内也**没有** `LISSClientSDK.dll`；
- 但 **MMPC 服务启动后仍会拉起 `LissHelper.exe`**（约 10 s），8045 监听并应答：
  `check-liss-sdk=failed`、`can-broadcast=success`、`support=success`（fail-open）、`stop=success`、
  `send-broadcast-type`/`start-lissNet` 无回包；`start-lissNet` 会拉起 `LISSNetInfoSniffer.exe`；
- 结论：**8045 是「MMPC/学生端内部能力总线」，不是“装了 LISS 才存在”的可选总线**；SDK 缺失只影响真实管控/广播/嗅探的 SDK 实现路径，命令本身仍可用。

### 9.4 实测（GitHub Actions / Windows）：MMPC 拉起 LissHelper，8045 可用

workflow `probe8045`（run `42479654799`，PASS 6/6）：

- `OE_MMPC` 服务 RUNNING；UDP **9030** 在 2 s 监听；`Student.exe` 8 s、`LissHelper.exe` 10 s 出现；`0.0.0.0:8045` 监听；
- 六条命令全部通过协议断言；`support` 无 SDK 仍回 `success`（fail-open，已勘误，见 `99_CONCLUSION.md` 台账 #20）；
- 工件：`bringup.txt` / `liss_inventory.txt` / `results.json` / `summary.md`。

---

## §10 本轮静态分析完成度

| 项 | 状态 |
|---|---|
| 客户端清单与 6 条命令 → 组件映射 | ✅ 完成（§1、§1.1） |
| 6 条报文的字段与类型（含 DeviceControl 4 条） | ✅ 完成（§1.1、§2） |
| 传输语义（UDP、同步/异步、超时、源端口校验、超时=支持） | ✅ 完成（§4） |
| 行为管控四维 ↔ `support`/`stop` 映射 | ✅ 完成（§3） |
| `IpProto` 与 U2 闭合 | ✅ 完成（§5） |
| 两条并行路径（直接 SDK vs 8045 代理） | ✅ 完成（§9.1） |
| 静态可达性 + 缺 `LISSClientSDK.dll` 的结论 | ✅ 完成（§9.2、§9.3） |
| 真机运行时验证（LissHelper 是否启动、8045 是否监听、IPv4 是否通） | ⛔ 需实测环境 |
| 「DUOC」全称 | ⛔ 样本中无展开字符串，不做臆测 |

---

## §11 延伸：8454 的上游已定位为 `StudentLogic.dll`（2026-11-08 REA）

`devicecontrol/01` 里 DeviceControl 的 **UDP 8454 策略入口**上游一直标为「推断为 LISSClientSDK 侧」。本轮在
`StudentLogic.dll` 中取证到确证：

| 观测 | 证据 |
|---|---|
| `PUSH 0x2106`（8454）位于教师消息总调度器 `FUN_10076160` 的 `0x10079101` | `ev_60920814eae787bba022e17f658104a660cb3c1b588caf3596d43de7fb8ef390` |
| 紧随其后以字面量 `0x1023B5D4` 构造 `"127.0.0.1"` 目标串 | `ev_e220a8548bdc0e98db6313371def00a3aae8eef1e56a275502006399dd697e51` |
| 再调 `FUN_1008E6C0`——与 8045 系列同款 UDP 发送器（`htons→inet_addr/inet_pton→socket→sendto→Sleep(10)→closesocket`，无回包） | `ev_2b3087992dedbd127b58f8e7278befd4cdf36e8b6f9b86ae442c9f511dc4d8b8` |

⇒ 本机管控链方向：
```
Teacher.exe →（教师消息）→ StudentLogic!FUN_10076160 → UDP 127.0.0.1:8454 → DeviceControl
                                                       → UDP 127.0.0.1:8045 → LissHelper →（SDK，若已安装）
```
**`LISSClientSDK` 不在 8454 的上游**；它只可能是 `LissHelper` 侧的 SDK 加载者。这解释了两件事：
① 本包不带 SDK 时 DeviceControl 的策略仍能生效（策略来自 StudentLogic）；
② `support/stop-device-control` 只能“看起来支持”（8045 无人应答 → 客户端按「超时=支持」处理）。

### 11.1 同时澄清的两个端口问题

| 问题 | 结论 | 依据 |
|---|---|---|
| `UDP 7777` 归属 | ❌ **此前结论作废**：7777 是端口（配置键 `ChannleScanPort`，运行时读取，故无 `push 0x1E61`）；教师 `MainLogic` 每 3 s 广播、学生 `StudentLogic` `bind 0.0.0.0:7777` 接收（[`../channelscan/01`](../channelscan/01_FULL_REVERSE.md)） | `ev_921f358d…`、`ev_8cf2ac68…`、`ev_41132a6d…` |
| `TCP 9030` 服务端 | **本安装包内未找到应用层服务端**：`MultiClient` 仅 WS **客户端**；唯一 `listen` 落在 Boost.Asio `select_interrupter`（`inet_addr(0x7F000001)`+端口 0）与 asio 内部包装；`MMPC`/`LissHelper`/`Student.exe` 无 `listen/accept/connect` 导入 | `ev_96a19416751149b7f57d76c53cef915570904c90d3f852c96484cb8cb5ffb9b5`、`ev_6569362c3214c8ef5900821536496dc4f051a378e99aa8e04cfdf4621d4d6050`、`ev_3fb61b26d2f14ebd7f4770a1c27af31ad8286381a4732f780d8f4866aa639835` |
