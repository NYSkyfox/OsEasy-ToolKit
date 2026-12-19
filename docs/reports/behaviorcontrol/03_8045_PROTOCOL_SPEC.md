# UDP 8045（`LissHelper.exe`）完整报文规范：可发送 / 可解析全集

> 目标：`LissHelper.exe`（185,856 B，SHA-256 `f8e504298629d1edb4062b862f21375f3e864fc97a75ac08ee2df4b94cbb7df2`，x86）
> 方法：REA 6.8.0 + Ghidra 12.1.3（`FUN_0040c000` 分派器指令级）＋ 真机抓包（2026-09-22，705 s，未过滤 pcapng）交叉核对
> 关联：[`../others/03_LISSHELPER_REVERSE.md`](../others/03_LISSHELPER_REVERSE.md)（服务端全量逆向）、[`../others/07_PORT_8045_LOOPBACK.md`](../others/07_PORT_8045_LOOPBACK.md)（客户端矩阵）、[`02_PCAP_ANALYSIS.md`](02_PCAP_ANALYSIS.md)（本次抓包）
> 仅用于自有资产授权测试。

---

## 0. 一页速查

| 项 | 值 |
|---|---|
| 传输 | **UDP**，单数据报，端口 **8045** |
| 绑定 | `[::]:8045`（通配；IPv4 走 v4-mapped，抓包实测 IPv4 `127.0.0.1` 可达） |
| 请求编码 | **UTF-8 JSON 对象**，必须含字符串字段 `type` |
| 响应编码 | **纯文本** `success`（7 B）/ `failed`（6 B）；不是 JSON |
| 会话/鉴权 | **无**（无 token/nonce/会话 ID/来源校验） |
| 命令总数 | **恰好 6 条**（分派器内命令字面量全量枚举：26/19/13/14/19/13 字节精确匹配） |
| 有回包的命令 | `support-use-device-control`、`can-broadcast`、`check-liss-sdk`、`stop-device-control` |
| 无回包的命令 | `send-broadcast-type`、`start-lissNet` |
| 请求上限 | 接收缓冲 **1024 B**（`obj+0x88`，`wsabuf.len=0x400`）；超长数据报被截断 → JSON 解析失败 → 静默丢弃 |
| 丢弃条件 | 非 JSON / 缺 `type` / `type` 非字符串 / `type` 未知 → **静默丢弃，不回任何包** |

---

## 1. 解析管线与“可解析”边界（REA 实测）

`FUN_0040c000(this, msg)` 开头（伪码）：

```c
Json::Value root;  Json::Reader reader;
if (!reader.parse(msg, root))            goto done;   // ① 非 JSON → 丢弃
if (!root.isMember("type"))              goto done;   // ② 缺 type → 丢弃
if (!root["type"].isString())            goto done;   // ③ type 非字符串 → 丢弃
std::string type = root["type"].asString();
LOG("[LissHelper] type:%s", type);
if (FUN_00406c60(data, len, "support-use-device-control", 26)) { ... }
else if (FUN_00406c60(data, len, "send-broadcast-type",        19)) { ... }
else if (FUN_00406c60(data, len, "can-broadcast",              13)) { ... }
else if (FUN_00406c60(data, len, "check-liss-sdk",             14)) { ... }
else if (FUN_00406c60(data, len, "stop-device-control",        19)) { ... }
else if (FUN_00406c60(data, len, "start-lissNet",              13)) { ... }
// ④ 以上都不匹配 → 落到 done：静默丢弃
```

要点：

- 匹配是**定长 + 内容精确比较**：大小写敏感、不加空格/换行容错（`"can-broadcast "` 不会命中）。
- **未知 `type` 不回包**（不是回 `failed`）；不要把“无回包”一律当作 no-reply 命令。
- 字段缺失按 JsonCpp 默认值：`asBool()` → `false`，`asString()` → `""`；多余字段忽略。
- 不校验来源 IP/端口；回包发往**本数据报的源地址**（`WSASendTo`，`from_addr`）。
- 接收缓冲 1024 B：`wsabuf = {obj+0x88, 0x400}`，全生命周期复用。

> 证据：`ev_0ba5a4b4…`（解析/比较伪码）、`ev_a9e1c6c8…`（37 个引用字符串全表）、`ev_9f248258…`（start-lissNet 分支）、`ev_afcef3c8…`（stop/check 分支）、`ev_acefa53b…`（support/send/can 分支）。

---

## 2. 六条命令（完整清单）

> 模板均为 UTF-8 JSON，可带换行；`type` 必须精确。

### 2.1 `support-use-device-control`（26 B）

```json
{"type":"support-use-device-control","networktraffic":false,"network":false,"device":false,"process":false}
```

| 字段 | 类型 | 缺省 | 含义 |
|---|---|---|---|
| `networktraffic` | bool | false | 网络流量管控维度 |
| `network` | bool | false | 网络管控维度 |
| `device` | bool | false | 设备（USB 等）维度 |
| `process` | bool | false | 进程/应用维度 |

- **回包**：`success` / `failed`。
- 判定：`FUN_0040df20(process,device,network,traffic)`：
  - **若无 SDK（两个导出指针为空）：打 `No LissSDK` 后仍落到末尾 `return 1` ⇒ 回 `success`（fail-open，实测确认）**；
  - 有 SDK 时：`ret==0 && support!=0` 才 `success`，否则 `failed`。
- 因此 **`support-use-device-control` 不能用于判断“是否支持管控”**；唯一可靠的 SDK 探测是 `check-liss-sdk`。
- 抓包：2026-09-22 抓包未出现；**GitHub Actions 实测出现并回 `success`（无 SDK，fail-open）**（run `42479654799`）。

### 2.2 `send-broadcast-type`（19 B）

```json
{"type":"send-broadcast-type","broadcasttype":"closeall","start":false}
```

| 字段 | 类型 | 缺省 | 含义 |
|---|---|---|---|
| `broadcasttype` | string | "" | 广播类型（见下表） |
| `start` | bool | false | true=开始 / false=结束 |

- **回包：无**（分支末尾 `JMP done`）。
- 行为：`FUN_0040dcd0` 把 `broadcasttype+start` 映射为 SDK 的 `int code`，调用 `LISS_SDK_SendBroadcastTypeInternal(code)`。无 SDK 时仅记日志，无副作用。
- 类型→码表（SDK 定义）：

| `broadcasttype` | start=true | start=false |
|---|---|---|
| `pmgb-full` | 0 | 6 |
| `pmgb-rect` | 1 | 7 |
| `pmgb-window` | 2 | 8 |
| `yygb` | 3 | 9 |
| `xsys` | 4 | 10 |
| `hpsj` | 5 | 11 |
| `closeall` | 12 | 12 |
| 其它 | **复用上一次的码**（首次未匹配时全局初值 0 ⇒ 等价 `pmgb-full` 开始） | 同左 |

- 抓包：3 次 `{"broadcasttype":"closeall","start":false}`，均无回包（符合静态）。

### 2.3 `can-broadcast`（13 B）

```json
{"type":"can-broadcast"}
```

- 参数：无。
- **回包**：`success` / `failed`。
- 行为：`FUN_0040db20()` → 无 SDK 直接 `TRUE`（=success）；有 SDK 时最多 10 轮轮询 `IsLoginUiGoingToShow`，`ret==0` 时以 `show!=0` 为结果，轮询耗尽/异常返回 `TRUE`。
- 抓包：本次未出现。

### 2.4 `check-liss-sdk`（14 B）

```json
{"type":"check-liss-sdk"}
```

- 参数：无。
- **回包**：`success` / `failed`（`FUN_004113b0()` 加载/探测 `LISSClientSDK.dll` 的结果）。
- 抓包：**3 次 → 均 `failed`**（本环境未安装 SDK），往返约 **1.2 ms**。

### 2.5 `stop-device-control`（19 B）

```json
{"type":"stop-device-control","stopnetworktraffic":false,"stopnetwork":false,"stopdevice":false,"stopprocess":false}
```

| 字段 | 类型 | 缺省 |
|---|---|---|
| `stopnetworktraffic` | bool | false |
| `stopnetwork` | bool | false |
| `stopdevice` | bool | false |
| `stopprocess` | bool | false |

- **回包：恒为 `success`**（有 SDK 调 `SendMMCStopStrategy(4 bool)`；无 SDK 走 `No LissSDK` 日志后同样落到 success 发送点）。
- 含义：不是“查询支持”，而是**请求 LISS 停止对应维度管控**；无回执语义，`success` 不代表真的停了。
- 抓包：本次未出现。

### 2.6 `start-lissNet`（13 B）

```json
{"type":"start-lissNet","ip":"192.168.1.57","mac":"EC:D6:8A:F6:E9:F2","filepath":""}
```

| 字段 | 类型 | 缺省 | 用途 |
|---|---|---|---|
| `ip` | string | "" | 交给 SDK / 拼 sniffer 命令行 |
| `mac` | string | "" | 同上 |
| `filepath` | string | "" | 关键词库/输出路径参数 |

- **回包：无**。
- 行为：
  - SDK 可用：调 SDK 监控接口（`FUN_0040e8c0`，`ip/mac` 参与），返回后直接结束；
  - SDK 不可用：先用 Toolhelp 枚举并结束已存在的 `LISSNetInfoSniffer.exe`，再拼 `"x86\\LISSNetInfoSniffer.exe " + ip + mac + filepath` 并以 `CreateProcessA` 启动。
- 抓包：3 次（`ip=192.168.1.57`，`mac=EC:D6:8A:F6:E9:F2`，`filepath=""`），无回包；抓包只能看到 UDP，未验证进程是否真的拉起。

---

## 3. 客户端调用与超时语义（决定“怎么收发”）

| 命令 | 客户端是否等回包 | 正确做法 |
|---|---|---|
| `support-use-device-control` | 是（`!(reply=="failed")` ⇒ **超时=支持**） | 等回包；注意超时会被当成“支持” |
| `can-broadcast` | 是（只有 `failed` 才判否） | 等回包 |
| `check-liss-sdk` | 是（`success/failed`） | 等回包 |
| `stop-device-control` | 是（但结果恒 success，无信息量） | 可不等 |
| `send-broadcast-type` | **否** | 发完即弃 |
| `start-lissNet` | **否** | 发完即弃 |

- 客户端实现（`DeviceControl!FUN_140027bb0`）：`sendto` → `select`（100×100 ms，≈10 s 上限）→ `recvfrom`；**仅比较回包源端口是否为 8045**，不校验源 IP、不看内容签名。
- `StudentLogic` 的 6 个包装固定发 `127.0.0.1`；`DeviceControl` 由 `core.conf /IpProto/` 决定 IPv4/IPv6。

---

## 4. 抓包核对（2026-09-22，未过滤 pcapng）

| # | 相对时间 | 方向 | 载荷 | 回包 |
|---|---|---|---|---|
| 6781/6782 | 30.9504 / 30.9516 | `8055→8045` / `8045→8055` | `{"type":"check-liss-sdk"}` / `failed` | ✅ 1.2 ms |
| 6910 | 31.3236 | `62958→8045` | `{"filepath":"","ip":"192.168.1.57","mac":"EC:D6:8A:F6:E9:F2","type":"start-lissNet"}` | 无 |
| 7566 | 35.4195 | `50009→8045` | `{"broadcasttype":"closeall","start":false,"type":"send-broadcast-type"}` | 无 |
| 31272/31273 | 147.6098 / 147.6107 | `8055→8045` / 回 | `check-liss-sdk` / `failed` | ✅ |
| 31788 | 150.6655 | `51191→8045` | `start-lissNet`（同参数） | 无 |
| 34351/34352 | 163.7844 / 163.7852 | `8055→8045` / 回 | `check-liss-sdk` / `failed` | ✅ |
| 34353 | 163.8158 | `54410→8045` | `start-lissNet`（同参数） | 无 |
| 35368 | 166.6788 | `54411→8045` | `send-broadcast-type closeall/false` | 无 |

结论：抓包只覆盖了 **3 条**（`check-liss-sdk` / `start-lissNet` / `send-broadcast-type`）；`support-use-device-control`、`can-broadcast`、`stop-device-control` 本次未被触发，其报文形态由 REA 静态给出（客户端包装逐字见 [`07_PORT_8045_LOOPBACK.md`](../others/07_PORT_8045_LOOPBACK.md) §1.1/§2）。

---

## 5. 攻击面与实用结论

1. **绑定 `[::]` + 无鉴权**：局域网内任意主机可直接向某学生机 `8045` 发送上述 6 条命令，并解析 `success/failed`。
2. **`stop-device-control` 恒 success**：伪造它没有“停止管控”的实际保证，但可用 `success` 响应让调用方误判。
3. **`start-lissNet`（无 SDK 路径）是唯一可产生本机进程的 8045 命令**：参数 `ip/mac/filepath` 全部来自报文，可在受害机上以登录用户权限拉起 `x86\LISSNetInfoSniffer.exe`（抓包路径无法确认进程创建，但静态代码闭合）。
4. **`support-use-device-control` 仅信息性**：回报四个维度的支持位；伪造可影响调用方对“支持什么管控”的判断。
5. **`can-broadcast` / `send-broadcast-type`**：与屏幕广播类型联动；无 SDK 时 `can-broadcast` 恒 success、`send-broadcast-type` 无实际动作。
6. **回包可被本地/同机伪造**：客户端只看源端口 8045；本机任意进程可在 8045 上回 `failed`（若抢先绑定/`SO_REUSEADDR`）让调用方认为“不支持管控”。

### 可复制的发送/解析最小示例（仅自有设备）

```python
import socket, json
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.settimeout(1.0)
s.sendto(b'{"type":"check-liss-sdk"}', ("127.0.0.1", 8045))
try:
    data, addr = s.recvfrom(1024)
    print(addr, data)          # addr 应含源端口 8045；data 为 b"success"/b"failed"
except socket.timeout:
    print("no reply")          # 对 send-broadcast-type / start-lissNet / 未知 type 正常
```

---

## 6. 证据索引（REA）

| 事实 | evidence_id |
|---|---|
| 分派器 `FUN_0040c000`（680 指令 / 37 字符串） | `ev_5b00fa750e86db0cf371c98431c99ffdebbc6342e8e208515b792489a6e18790`（完整）、`ev_5595cf4f…`（摘要） |
| 解析/丢弃/6 条精确比较（伪码） | `ev_0ba5a4b4b485f2c78ae40d9f558a20ad93c717409cbf84ff483af51ffea7b84b8f` |
| 37 条引用字符串（含 6 命令 + 字段 + success/failed + sniffer 路径） | `ev_a9e1c6c89f7695602a998b73b28810d860f2c57b80da2423e41778d4278aa916` |
| support / send-broadcast / can-broadcast 分支汇编 | `ev_acefa53bf41a77c6a5f0e4af559cb41b26772a8edcbfa9b3339d3badbd0483e5` |
| check-liss-sdk / stop-device-control 分支汇编（stop 恒 success） | `ev_afcef3c8c9266e6e3b519db16793be911e6142cdc5510021bf656a2edded56c1` |
| start-lissNet 分支汇编（无回包、杀进程+CreateProcessA） | `ev_9f248258d4a41bd2f10a9815074d9550c1a9f0b83e96ab73e8c24d3db1e37dff` |
| `ip`/`mac`/`filepath` 字符串与 `start-lissNet` 字面量 | `ev_4392228dda7fa4fc5e28769bb2d815fb865cf2ec59d272f95a719ff90a427464` |
| `success` / `failed` 字符串地址 | `ev_e2d1f7b2…`、`ev_dbd106ed…` |
| `support-use-device-control` 无 SDK fail-open（`FUN_0040df20` 落到 `return 1`） | `ev_23640a25d039d05f89d8c52d05ee3ac29d93723cdd7bda1f3e7c378bf7529e99` |
| CI 实测（全部回包命令 PASS；无 SDK 时 support=success） | workflow `probe8045` run `42479654799`（PASS）、`42479013631`（PASS） |

---

## 7. 残余未知

1. **SDK 可用时的真实副作用**（`SendMMCStopStrategy` / `IsSupportMMCStrategy` / `SendBroadcastTypeInternal` / `SendMMCMonitorKeywordFilePath` 的 ABI 已还原，但 SDK 不在样本中，运行效果无法静态确认）。
2. `start-lissNet` 无 SDK 路径的实际进程创建：抓包只能证明 UDP 已发送，未抓进程/文件系统。
3. `send-broadcast-type` 未匹配类型“复用上一次码”的初值行为：BSS 全局默认 0（=pmgb-full 开始）为静态推断，未经实测。
4. 超过 1024 B 的请求被截断后是否一定解析失败（取决于截断位置），未逐字节实测。