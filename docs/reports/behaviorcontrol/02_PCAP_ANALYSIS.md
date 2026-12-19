# 「行为管控」抓包实测分析（2026-09-22，学生机双网卡同步抓包）

> 数据：学生机（Windows 10 22H2 / 19045）Wireshark 同时抓 **以太网 + Loopback**，705.5 s，149,773 包（1.48 GB）。
> 学生机 `192.168.1.57`（MAC `EC:D6:8A:F6:E9:F2`），教师机 `192.168.1.200`。
> 分析工具：`tshark/capinfos`（本机）＋ REA 6.8.0 / Ghidra 12.1.3（`DeviceControl_x64.exe`）。
> 文件：`/analyze/抓包1(教师机192.168.1.200)等2个文件/未过滤.pcapng`（另有 `已过滤.pcapng`，仅保留作者认为重要的 22k 包）。
> 配套报告：[`01_FULL_CHAIN.md`](01_FULL_CHAIN.md)（静态链路）。

---

## 0. 摘要（实测结论）

1. **`9003` 是 TCP，教师端监听、学生端主动连接**：`192.168.1.57:52990 → 192.168.1.200:9003`（t=30.669，SYN）与 `192.168.1.57:60110 → 192.168.1.200:9003`（t=162.659），学生端为客户端 ⇒ 与静态结论一致。
2. **帧格式实测**：`[u32 长度][u32 cmd][u32 f1][u32 f2][u32 f3][payload]`，其中首字段 = 其后字节数（16 字节头 + payload）。与静态“`FUN_10076160` 读 4 个 u32 + `param_2-0x10` 偏移”吻合。
3. **`cmd 500`（0x1F4）就是行为管控**：教师端下发 JSON，学生端 `StudentLogic` **仅日志 + 原样转发**到 `127.0.0.1:8454`；实测 `8454` 报文与该帧 payload **逐字节相同**。
4. **策略 JSON 实测原文**（此前静态无法解析的部分）：
   ```json
   {
      "CtrlCode" : -1140850671,
      "sendState" : 1,
      "serverIp" : "192.168.1.200",
      "tipInfo" : "网页已经被拦截，请不要搜索限制内容!"
   }
   ```
   `-1140850671` = `0xBC000011`；清空策略为 `{"CtrlCode": -1140850688}` = `0xBC000000`。
5. **`tipInfo` 是 GBK 中文提示**，字段 `tipInfo`/`sendState` 在 **`Student.exe`** 中有字面量 ⇒ 提示由学生端外壳显示；策略生成方是 **`Teacher.exe`/`MainLogic.dll`**（两者都有 `CtrlCode`）。
6. **“断网” = 禁用外网（Disable NetWork），不是链路断开**：策略生效（30.95 s）后学生机访问非私网流量**归零**；147.6 s 清空策略后外网恢复；163.78 s 再次下发后再次归零。而 **LAN 内教学流量全程不断**（学生持续向教师机上传 JPEG 截图 109 帧）。
7. **8045 实测**：`check-liss-sdk` 回 **`failed`**（本机未安装 LISS SDK）⇒ 本环境的行为管控**不是 LISS** 实现的，而是 `DeviceControl` + `NetLimitInterface.dll` 原生实现。
8. **DeviceControl 位映射实测修正**：`CtrlCode & 1` 走 **“Disable NetWork”** 分支（`NET_LIMIT_INFO{mode=2}`），`& 2` 走 “Enable NetWork”；`& 4`/`& 8` 分别写 device/process 停止标志。旧报告把 `&1` 记为 “键盘过滤（Keyfilter）” **与实测不符，已勘误**。
9. **本机回环全貌**：`8454`（策略，3 包）、`8045`（LISS 能力询问，均 failed）、`9030`（MMPC：`daemon`/`npd-auto`/`set-teaAndStu-ip`/`regedit-broadcast`/`idv-terminal-mac`→`Null`），另有大量 `127.0.0.1` 相邻端口对的 TCP 长连接（媒体/渲染本地转发）。
10. **旁证**：`9002` TCP 同时被学生端连接（35.5 s / 149.7 s / 166.7 s 三次），是辅助通道；`9003` 上还有 `cmd 0x2B` 学生屏幕 JPEG 上报（约每 5 s 一帧）。

---

## 1. 抓包元数据与拓扑

| 项 | 值 |
|---|---|
| 起止 | 2026-09-22 16:53:53.504 → 17:05:39.038（沪深，705.534 s） |
| 包数 / 大小 | 149,773 包 / 1,478 MB；平均 9,838 B/包 |
| 接口 | Interface#3 以太网（107,324 包，802.1Q 无）、Interface#4 Loopback（42,449 包） |
| 会话 | 教师机 `192.168.1.200`（另有多网卡 `192.168.0.200`/`192.168.2.200`），学生机 `192.168.1.57` |
| 组播 | `229.9.0.200/229.9.1.200/229.9.2.200`（教师端屏幕广播流） |

---

## 2. 时间线（关键事件）

| 相对时间 (s) | 事件 |
|---|---|
| 26.75 / 27.32 | 学生端 → `127.0.0.1:9030`：`{"type":"daemon"}`、`{"type":"npd-auto"}`（启动守护/拉起 DeviceControl） |
| **30.669** | **9003 建连（第 1 次）**：`.57:52990 → .200:9003` |
| 30.809（+0.14 s） | 教师端下发 `cmd 500` 策略帧（828 B，含 `CtrlCode=0xBC000011`） |
| 30.916 | `set-teaAndStu-ip` → `9030`（为 `start-multiclient` 预置 `teaIp/stuIp`，见 §11.5） |
| **30.950（+0.14 s）** | **`8454` 收到 171 B 策略**（与 9003 帧 payload 逐字节相同） |
| 30.950 | `8045`：`check-liss-sdk` → 回 `failed` |
| 31.32 | `8045`：`start-lissNet{ip,mac,filepath}`（无回包） |
| 31–147 | **外网流量为 0**（禁用外网生效），LAN 教学流量正常 |
| 35.4 / 35.5 | `send-broadcast-type{"closeall",false}` → 8045；`regedit-broadcast{broadcast:0}` → 9030；**9002 建连** |
| 37.48 | `idv-terminal-mac` → 9030，回 `Null` |
| 144.54 | 教师端第 1 次连接收尾（`cmd 500` 清空帧，`CtrlCode=0xBC000000`） |
| **147.609** | **`8454` 收到清空策略 64 B**（`{"CtrlCode": -1140850688}`） |
| 148–163 | **外网恢复**（360/微软更新、wpad 等） |
| **162.659** | **9003 第二次建连**：`.57:60110 → .200:9003` |
| 162.815（+0.16 s） | 教师端重发 `cmd 500` 策略（669 B） |
| **163.784（+0.13 s）** | **`8454` 再次收到 171 B 策略** |
| 163.8 之后 | **外网再次归零**，仅剩到教师机的 9003 与局域网流量，直至抓包结束（705 s） |

> 由此可见链路顺序：**9003 建连 → 策略帧 → 学生端回环到 8454 → 断网生效**，与静态推导逐跳一致。

---

## 3. `9003` 协议实测

### 3.1 帧格式

```
+0x00 u32 bodyLen      // 其后全部字节数 = 16 + payloadLen
+0x04 u32 cmd
+0x08 u32 f1
+0x0C u32 f2
+0x10 u32 f3           // 多数 JSON 帧 = payloadLen；部分帧为 0（用途待定）
+0x14 payload[...]
```

验证：两段流共 343 帧（98: 62 帧；463: 281 帧）全部按此切分对齐，无残片。

### 3.2 命令统计（实测）

**教师端 → 学生端**（两段流合计）：

| cmd | 次数 | 内容 |
|---|---|---|
| `0x18` (24) | 59 | UTF-16 JSON `{"enable":1}`，周期性（≈每 9–10 s）心跳/使能 |
| `0x59` (89) | 132 | 空载荷，`f1=64`，保活/应答 |
| `0x74` (116) | 2 | `{"curflowernum":0,"ip":...,"name":"VOIPC57"/"1234","totalflowernum":0}` |
| `0x2d` (45) | 2 | 大配置 JSON：`assist_ip/controller_port:8040（=`UdpMessageControllerPort` 出厂值，MultiRender 控制/心跳端点；本抓包内 8040/8041 共 0 报文，见 [`screenbroadcast/60`](../screenbroadcast/60_multirender_control_8040.md)）/fileTransferPort:8555/general_education/ioControlLevel/local_time/lockedAfterNetBroken:0/screenUdpVerityPort:7788/transferType:"multicast"/waitseconds:80` |
| `0x1c` (28) | 2 | `{"LimitFileSize":0}` |
| `0x6f` (111) | 1 | `{"autosign":true,"ip":...,"mac":...,"name":...,"pcname":...,"shownum":true,"stunum":""}` |
| `0x1f4` (500) | 3 | **行为管控策略**（见 §4） |
| `0x5c`/`0x5f`/`0x69`/`0x43` | 各 1 | 空载荷控制帧 |
| `0xb` (11) | 1 | `f1=1`，路径字符串 |

**学生端 → 教师端**：

| cmd | 次数 | 内容 |
|---|---|---|
| `0x2b` (43) | 131 | **JPEG 屏幕截图**（约每 5 s 一帧，`f1=64`），教师端屏幕监看/演示 |
| `0x6` (6) | 2 | 注册串：`/VOIPC57/Administrator/2026-09-22 16:54:24//2/0/0/EC:D6:8A:F6:E9:F2/192.168.1.57/` |
| `0xb` (11) | 2 | `$1234$1244$$$AUTO$`、`$test$57$$$$`（名单/签到） |
| `0x11` (17) | 1 | 空载荷 |

### 3.3 补充观察

- 学生端**持续上传 JPEG**（109 帧/541 s），说明“屏幕监看/学生演示”与行为管控**共用 9003**。
- `9002` 为辅助 TCP 通道（三次短连接，最大 147 包 / 9 KB）。

---

## 4. 行为管控下发与本地回环（实测原文）

### 4.1 9003 上的策略帧（`cmd=500`）

字段（实测字节，UTF-8 JSON）：

```json
{
   "CtrlCode" : -1140850671,
   "sendState" : 1,
   "serverIp" : "192.168.1.200",
   "tipInfo" : "网页已经被拦截，请不要搜索限制内容!"
}
```
- `CtrlCode` 为有符号 int32：`-1140850671` = `0xBC000011`；
- 清空策略帧：`{"CtrlCode" : -1140850688}`（`0xBC000000`）；
- `tipInfo`：GBK 编码（`cd f8 d2 b3 ...` → “网页…”），随策略一并下发。

### 4.2 本机回环 `8454`

| 相对时间 | 端口 | 长度 | 内容 |
|---|---|---|---|
| 30.949860 | `62957 → 8454` | 171 (147 payload) | 上述策略 JSON（**与 9003 payload 逐字节一致**） |
| 147.609200 | `58251 → 8454` | 64 (40 payload) | `{"CtrlCode": -1140850688}`（清空） |
| 163.783940 | `54409 → 8454` | 171 | 再次下发同一策略 |

> 结论：`StudentLogic` 对策略**不解析、不修改，只做日志+转发**，与静态结论（`cmd 500` 分支）完全一致；策略内容由教师端决定。

### 4.3 本机回环其它端口（同一时刻）

| 时间 | 端口 | 原文 |
|---|---|---|
| 30.916 | `→ 9030` | `{"stuIp":"192.168.1.57","teaIp":"192.168.1.200","type":"set-teaAndStu-ip"}`（实测语义：预置 `MultiClient.exe <teaIp> <stuIp>` 的启动参数，见 §11.5） |
| 30.951 | `8055 ↔ 8045` | `{"type":"check-liss-sdk"}` → **`failed`** |
| 31.324 | `→ 8045` | `{"filepath":"","ip":"192.168.1.57","mac":"EC:D6:8A:F6:E9:F2","type":"start-lissNet"}` |
| 35.419 | `→ 8045` | `{"broadcasttype":"closeall","start":false,"type":"send-broadcast-type"}` |
| 35.434 | `→ 9030` | `{"broadcast":0,"type":"regedit-broadcast"}` |
| 37.483 | `9040 ↔ 9030` | `{"type":"idv-terminal-mac"}` → **`Null`** |
| 26.752 / 27.325 | `→ 9030` | `{"type":"daemon"}` / `{"type":"npd-auto"}` |

`8045` 实测**仅 `check-liss-sdk` 有回包且为 `failed`** ⇒ 无 LISS 组件；`start-lissNet` 等 fire-and-forget 无应答。

---

## 5. “断网”的真实效果与对照实验

### 5.1 学生机非私网流量时间桶（每 10 s，包数）

```
1:1  5:1  13:1  21:2  22:2  24:2  27:3  28:12
150:1 151:12 153:15 154:13 157:7 160:1 161:22 162:12 163:6
```

- **1–28 s**：正常上网（`edge-consumer-static.azureedge.net` 下载）；
- **31–147 s**：**零** —— 对应策略 `0xBC000011` 生效期间；
- **148–163 s**：恢复（360 更新、`wpad`、微软 WNS 等）；
- **164 s 之后**：再次为零 —— 对应第二次策略下发。

### 5.2 关键判读

| 观察 | 结论 |
|---|---|
| 非私网流量归零，但 **LAN 到教师机的 9003 仍持续 541 s**（含 JPEG 上传） | 是**选择性禁用外网**，不是断网卡/断链路 |
| `Auth` 无 DNS 超时、无重传、无 ARP 异常 | 客户端侧直接丢弃/拦截，非上游黑洞 |
| `tipInfo` = “网页已经被拦截…” | 面向“上网/网页”场景的拦截提示 |
| `CtrlCode & 1` → DeviceControl “Disable NetWork”（见 §6） | 位 0 = 禁用外网，与实测吻合 |

---

## 6. `DeviceControl` 位映射（REA 复核，修正旧结论）

目标：`DeviceControl_x64.exe` SHA-256 `f602617b02ed4d8604a548abe85e04047bf0cc0cf0906d442fc0e522a28f4587`；
分派器 `FUN_140029310`（973 条指令 / 133 块 / 19 字符串）。

`CtrlCode`（JSON 字段，存于 `[RSP+0x9c0]`）的位测试（逐指令）：

| 位 | 代码 | 结果 |
|---|---|---|
| `& 0x1` | `0x140029575 AND EAX,0x1` → `MOV byte [RSP+0x21],1` | 后续 `0x140029c23` 判 `[0x21]` → **`LEA RDX,[0x140062f68]`（“Disable NetWork”）+ `NET_LIMIT_INFO` 清零后写 `mode=2`** |
| `& 0x2` | `0x1400295ef AND EAX,0x2` → 分支日志 `[0x140062f10]` “Enable NetWork” | **启用网络规则（白名单）** |
| `& 0x4` | `0x140029a94 AND EAX,0x4` → `[RSP+0x24]=1` | 传给 stop-device-control 的标志（device 维） |
| `& 0x8` | `0x140029b3a AND EAX,0x8` → `[RSP+0x23]=1` | 传给 stop-device-control 的标志（process 维） |
| `& 0x10` | `0x140029588 AND EAX,0x10` → `[RSP+0x22]=1` | 另一维标志（本轮未逐字追到对应日志） |
| `& 0x100` / `0x1000` / `0x10000` | `0x1400295be/0x140029594/0x1400295a9` → `[RSP+0x20]=1` | 应用/设备相关标志（同上） |

**实测 `0xBC000011` = 位 0（禁用外网）+ 位 4（0x10，另一维）**，与抓包中“外网全断”完全一致。

> **勘误**：`devicecontrol/01_FULL_REVERSE.md` §7.2 旧表把 `&1` 记为“键盘过滤（Keyfilter）”，依据不足；本轮指令级证据显示 **位 0 = Disable NetWork**。键盘过滤分支对应哪一个位仍需单独复核。

---

## 7. 与静态结论对照

| 结论 | 状态 |
|---|---|
| 9003 = TCP，教师端监听、学生端 Asio 客户端，端口来自 `core.conf /ConnectPort/` | ✅ 实测确认（SYN 方向 + 端口 9003） |
| 帧头 4×u32 + payload，student 端按 cmd 分派 | ✅ 实测确认（343 帧全对齐）；补充：帧前另有 4 字节总长前缀 |
| `cmd 500` = 行为管控；学生端仅日志 + 原样转发 8454 | ✅ 实测确认（8454 与 payload 逐字节一致，延迟 0.14 s） |
| 策略 JSON 由教师端生成 | ✅ 实测确认（`Teacher.exe`/`MainLogic.dll` 含 `CtrlCode`；`StudentLogic` 无字面量） |
| `8045` 即使无 LISS SDK 也活跃（MMPC 拉起 LissHelper）；`check-liss-sdk` 可判“不支持”，但 `support` 会 fail-open 回 success | ✅ 抓包 `failed`；CI 实测 `support=success` |
| `8454` 位掩码触发本地管控 | ✅ 实测（禁用外网生效） |
| `&1 = 键盘过滤` | ❌ **修正为“禁用外网（Disable NetWork）”**（见 §6） |
| `CtrlCode` 0xBC000000 为“基线/清空” | ✅ 实测清空后外网恢复 |

---

## 8. 残余未知

1. `f3`（第 5 个 u32）语义：多数帧等于 payloadLen，但 `0x18`/`0x1c` 帧为 0（可能是“压缩标志/应答长度”）。
2. `CtrlCode` 位 `0x10`/`0x100`/`0x1000`/`0x10000` 的精确动作名未逐位闭合（旧表映射不可靠）。
3. 拦截提示的**渲染进程**：`tipInfo` 字面量在 `Student.exe`，但“网页已经被拦截”页面由浏览器/本地代理/外壳以何种方式显示，尚未抓取其 UI 行为验证。
4. `127.0.0.1:567 ↔ 49732`（635 包 / 704 s）与大量相邻端口对（如 `49716↔49717`）的进程归属未定（疑为 `MultiClient`/`ScreenRender`/`AudioRender` 的本地 TCP 桥）。
5. `ICMP 192.168.1.57 ↔ 192.168.3.241`（75 包，164 s 后仍在）用途未定。

---

## 9. 复现命令（关键几条）

```bash
F='/analyze/抓包1(教师机192.168.1.200)等2个文件/未过滤.pcapng'

# 建连
tshark -r "$F" -Y 'tcp.port==9003 && tcp.flags.syn==1' \
  -T fields -e frame.time_relative -e tcp.stream -e ip.src -e tcp.dstport

# 策略帧（cmd=500）与 8454 原文
tshark -r "$F" -Y '(tcp.stream==98 || tcp.stream==463) && tcp.payload contains f4:01:00:00' \
  -T fields -e frame.time_relative -e tcp.stream -e ip.src -e tcp.len
tshark -r "$F" -Y 'udp.port==8454' \
  -T fields -e frame.time_relative -e udp.srcport -e udp.payload

# 断网对照：非私网流量
tshark -r "$F" -Y 'ip.src==192.168.1.57 && !(ip.dst==192.168.0.0/16) && !(ip.dst==224.0.0.0/4)' \
  -T fields -e frame.time_relative
```

## 10. 证据（REA）

| 事实 | evidence_id |
|---|---|
| `DeviceControl` 含 `CtrlCode`/`serverIp` 字符串 | `ev_72055ec70e4c6f6033c15f452b4d0a8927a1482685182ef2bf853a809c59acdb`、`ev_aa24c30bd1aad8e03493c501f2a0cc68e4674560a6a15d4750bcfad0e17824fe` |
| `NetWork` 日志字符串与 `Disable NetWork` 引用点 | `ev_1b8f60666d86a89ddbdf43a39477692814fdb4a8eec56f5c990de5492492b980`、`ev_cce37abedfb7639e3e8f470a915b6e3bdcca6b45fb701ac9a5a8a69df5d80b92` |
| 分派器 `FUN_140029310` 规模 | `ev_4c157c223953f1902b139745f6a984e113dbeb64817517d57efbc1a55a70556b` |
| `CtrlCode & 1/2/4/8` 位测试汇编 | `ev_c908142a2236642709606cde1f48488d51de5313e34c2d8864b12cca665cdd4a`、`ev_e545c0cff99ce97a60450e6249d6406eab3d4eb4889dd7619f12436f20ddc05c` |
| “Disable NetWork”分支汇编 | `ev_e4918e749b28cb31e252bcc512598e48ff017c3ee220557d25b9912f7ce15688` |
| 日志字符串原文（Keyfilter/DUOC/Application/NetWork） | `ev_1ab8e9ed7024c1feade3ed6a01f41660298378d186b359cc8704ce062dfdf8e4` |
---

## 11. 回环机制与可达性（REA 复核，2026-11-08）

### 11.1 发送端（学生端 → 8454）

`StudentLogic!FUN_10076160` 的 `cmd 500` 分支（见 [`01_FULL_CHAIN.md`](01_FULL_CHAIN.md) §5）：

1. 把帧体拷贝为 `std::string`；
2. 调 `FUN_1001dc20("info", msg)` 打日志；
3. 调通用 UDP 发送器 `FUN_1008e6c0`：读 `IpProto` 配置 → 建 UDP socket → `inet_pton("127.0.0.1")` → `sendto(127.0.0.1:0x2106)` → `Sleep(10)` → `closesocket`。

特性：**单向、fire-and-forget、无应答、无重传**；源端口为临时端口（抓包中为 62957/58251/54409）。

### 11.2 接收端（`DeviceControl` 绑定与收包）

`FUN_14002f9c0`（初始化）实测伪码：

```c
if (!single_instance("DeviceControlEvent")) {
    ... _DAT_14007cdd0 = 0xbc000000;                    // 默认 CtrlCode 基线
    if (IpProto == 6)
        FUN_14000f8e0(&ctx, "::1",     0x2106, &FUN_140029310);   // IPv6 回环
    else
        FUN_14000f8e0(&ctx, "127.0.0.1", 0x2106, &FUN_140029310); // IPv4 回环
    FUN_14000fdf0(&ctx);   // 阻塞收包循环
}
```

`FUN_14000f170`（建 socket + bind）实测伪码要点：

```c
s = socket(AF_INET6|AF_INET, SOCK_DGRAM, 0);
setsockopt(s, SOL_SOCKET, SO_REUSEADDR, 1);
sin.sin_family = AF_INET;
sin.sin_port   = htons(ctx->port);        // 0x2106 = 8454
sin.sin_addr   = inet_addr(ctx->ipstr);   // "127.0.0.1"
bind(s, &sin, 16);
```

`FUN_14000fdf0`（收包循环）：`select(1 s)` → `recvfrom` → 按 `IpProto` 选 16/28 字节 `sockaddr` → 将数据体交给 `FUN_140029310` 分发；**未观察到对来源 IP/端口的校验或拒绝逻辑**（仅把来源地址填入上下文）。

### 11.3 三个“本地总线”的绑定范围对照

| 端口 | 进程 | 绑定 | 到达范围 | 抓包证据 |
|---|---|---|---|---|
| **UDP 8454** | `DeviceControl_x64/x86` | **`127.0.0.1` 或 `::1`（仅回环）** | **仅本机** | 抓包中 8454 报文全部为 `127.0.0.1 ↔ 127.0.0.1` |
| UDP 8045 | `LissHelper.exe` | `[::]`（通配，未设 `IPV6_V6ONLY`） | 本机 + **局域网（含 IPv4-mapped）** | 见 `others/07_PORT_8045_LOOPBACK.md` |
| UDP 9030 | `MMPC.exe`（SYSTEM 服务） | `0.0.0.0` + `[::]`（通配） | 本机 + **局域网** | 已实测 LAN 可达（`killallproc`） |

### 11.4 安全含义

1. **不能**像 9030 那样从局域网直接给任意学生机发 8454 管控策略：该 socket 绑定在回环地址，Windows 也不会把网卡上目的地址为 `127.0.0.1` 的包投递给它。抓包中 8454 只有回环流量，未见任何 LAN 侧尝试。
2. **本机任意用户进程可以发**：无来源校验 + `SO_REUSEADDR`，低权限进程可伪造政策（篡改/关闭管控、注入提示语），甚至抢占/重复绑定 8454 以截获教师下发的策略（`SO_REUSEADDR` 在 Windows 上的语义允许同地址重复 bind，行为依赖先绑顺序）。
3. **真正 LAN 可达的无认证总线是 9030 与 8045**：9030 已是 SYSTEM 级命令执行（见 `remotecommand/`）；8045 可被局域网伪造 `check-liss-sdk`/`start-lissNet`/`stop-device-control` 等（是否产生实际效果取决于 LISS 组件是否存在，本环境实测 `failed`）。
4. 若目标是“远程篡改管控”，更现实的路径是 **9003（需冒充教师端，TCP 源可达但需会话）** 或 **本机代码执行后打 8454**，而不是直接打 8454。

### 11.5 抓包中 `set-teaAndStu-ip` 的真实语义（REA 复核）

**旧结论**：“只写 `ctx`、无外部副作用” —— 事实正确，但容易被误读为“无意义”。REA 复核后确认它**有明确语义**：

| 环节 | 证据（MMPC x86，SHA-256 `2588ef27…`） |
|---|---|
| `set-teaAndStu-ip` 分支写入 | `FUN_00438b70`（955 条指令 / 3899 B）内：`0x439202` 把 JSON 值赋给 `std::string` **`ctx+0x13c`**；另一个字段 **`ctx+0x124`** 同分支赋值；日志 `0x439245 → "teaIp:%s,stuIp:%s"` |
| `start-multiclient` 分支读取 | 同一函数 `0x4392dc` 读 **`ctx+0x124`**、`0x4392f8` 读 **`ctx+0x13c`** |
| 拼命令行 | `0x439314` 取 UTF-16 `L"MultiClient.exe"` + `0x439329` 取格式串 **`L" %s %s"`**（`0x46b8ac`）→ `0x43933d..0x439358` 格式化 → `0x43b510` 在 `winsta0\winlogon` 启动 |
| 结论 | `set-teaAndStu-ip` = **为 MultiClient 的启动参数预置 `teaIp/stuIp`**；`start-multiclient` = 消费方 |

**与抓包的对应**：学生端在**每次 9003 建连后**都会发它（t=30.916、163.753：`{"teaIp":"192.168.1.200","stuIp":"192.168.1.57"}`），说明这是连接建立流程的一部分；抓包中未见 `start-multiclient`（其 winlogon 分支要求 `ctx+0x154 != 0`，本机非该模式），因此“无即时外部现象”成立。

> 影响：该命令**不改变学生端连接目标**（§C.4.2 结论不变），但**决定 MMPC 之后拉起 MultiClient 时的教师/学生 IP 参数**；远程伪造它可影响后续 MultiClient 的连接参数，而不仅是“写日志”。
