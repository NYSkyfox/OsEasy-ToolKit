# 教师机与学生机抓包分析

> **数据**：`samples/packet_capture/教师机抓包.pcapng`（1.00 GB / 198,259 包 / 409.6 s）、`samples/packet_capture/学生机抓包.pcapng`（973 MB / 200,240 包 / 417.1 s）。
> **时间**：2026-11-10 17:26:02–17:33:02（学生）、17:26:13–17:33:03（教师），同一课堂两机并行抓包。
> **环境**：Windows 10 22H2，Dumpcap 4.6.8，抓包接口 = 以太网 + Loopback。
> **工具**：`tools/pcap_oseasy.py`，tshark 4.0.17；产物在 `outputs/pcap_analysis/`。

---

## §0 结论速览

1. **首次拿到 9003 教学主通道完整真实报文**：1 条会话、183 帧、15 种命令，帧格式 `[u32 frameLen][cmd][f1][f2][f3][payload]`（frameLen=16+payload），与静态报告一致。实测到**教师身份请求（cmd 0x5C）→学生登录帧（cmd 0x06，f3=164）、策略下发（cmd 500）、远程命令下发（cmd 0x0d，UTF-16LE JSON；学生回两条 cmd 0x0d UTF-16LE "1" 回执）、学生缩略图 JPEG 回传（cmd 0x2b，77 张，64×64）、5 s 缩略图请求（cmd 0x59，f1=64）、会话配置（cmd 0x2d）、目录查询（0x57/0x58）**。
2. **行为管控链实测闭环**：9003 cmd 500 策略 JSON 被转发到本机 UDP 8454，**除尾部 1 个 0x00 外逐字节一致**（修正既有报告“完全逐字节一致”的说法）。
3. **屏幕广播数据面 7778 协议首次还原**：`/MultiCastPort/7778/`，16 B 私有头 + H.264 Annex-B；实测 1920×1080、分片 1,416 B、单帧 153/170 分片、约 1.6 帧/s、354 KB/s；组播组 `229.1.<subnet>.<host>`。
4. **文件下发/作业分发通道首次实测**：`/FileNodeManagerPort/8555/`（控制）+ `/FileTransferPort/9100/`（数据），记录 `[u32 len][u32 type][payload]`。现场抓到**教师机把 OsEasyPatchTool.py（143,584 B，MD5 64ffbf9a…）推送给学生机**，与工作区版本完全一致。
5. **交换机组播未隔离**：学生机只对 229.1.1.57 发过 IGMP 加入报告，却仍收到另一教师 192.168.0.200 的 151 MB 屏幕流 ⇒ 跨班屏幕内容在二层泛洪。
6. **教师发现 7777**：5 台教师机（192.168.1.57 channel 掩码 1024，对应频道 10；.0/.1/.2/.3.200 channel 掩码 2/4/8/16，对应频道 1/2/3/4），3.0 s 周期，格式与 channelscan 报告一致。
7. **新发现未记录信道**：`229.9.<subnet>.<host>:7771`，载荷 7 字节 ASCII "teacher"，约 10 Hz。
8. **环境异常**：192.168.3.241 疑似离线服务器，267 台主机 417 s 内发出 48,138 次未应答 ARP + 60 个 ICMP echo。
9. **本机回环 2 Hz / 1 MiB 全零 TCP 搬运**（823 条连接，806 MB），进程归属未定。

---

## §1 拓扑与身份判定

| 项 | 教师机抓包 | 学生机抓包 |
|---|---|---|
| 本机 IPv4 | **192.168.1.57** | **192.168.1.58** |
| 本机 MAC | ec:d6:8a:f6:e9:f2 | 学生注册报文自报 EC:D6:8A:F6:E9:05 |
| 角色证据 | 监听 TCP 9003（会话服务端）；发 7777 广播；发 229.1/229.9 组播 | 向 192.168.1.57:9003 建连；IGMP 加入 229.1.1.57 |
| 主机名 | — | VOIPC58（9003 cmd 0x06） |
| 登录用户 | — | Administrator |

网段 192.168.0.0/22（0–3 四个 /24 同一二层域）。另有 4 台教师机：

| 教师 IP | MAC | 7777 channel | 间隔 | 屏幕组播组 |
|---|---|---|---|---|
| 192.168.0.200 | 20:88:10:75:d5:ef | 2 | 3.00 s | 229.1.0.200:7778 |
| 192.168.1.200 | 20:88:10:75:eb:e2 | 4 | 3.00 s | — |
| 192.168.2.200 | 20:88:10:75:d9:e9 | 8 | 3.00 s | — |
| 192.168.3.200 | 20:88:10:75:a0:60 | 16 | 3.00 s | — |
| **192.168.1.57** | ec:d6:8a:f6:e9:f2 | **1024** | 3.00 s | 229.1.1.57:7778 |

> channel 为频道掩码，频道号 N 对应 `1 << N`：2/4/8/16 对应频道 1/2/3/4，1024 对应频道 10。学生按广播掩码与本地频道掩码按位与过滤。

---

## §2 端口总表（抓包实测 vs skin/core.conf）

| 端口 | core.conf 键 | 实测角色 | 状态 |
|---|---|---|---|
| TCP **9003** | /ConnectPort/9003/ | 教师监听；学生 Asio 客户端；教学主通道 |  全量解帧 |
| TCP **8555** | /FileNodeManagerPort/8555/ | 教师监听；学生连入；文件分发**控制** |  记录级还原 |
| TCP **9100** | /FileTransferPort/9100/ | **学生监听**；教师连入；文件分发**数据** |  文件级还原 |
| UDP **7777** | /ChannleScanPort/7777/ | 教师→255.255.255.255 频道/教师 IP 广播 |  支持  |
| UDP **7778** | /MultiCastPort/7778/ | 屏幕广播数据面（组播） |  头格式还原 |
| UDP **7771** | （配置无） | 229.9.x 组播，载荷 "teacher"，~10 Hz |  新发现 |
| UDP **8040** | /UdpMessageControllerPort/8040/ | 本机/局域网控制 JSON（getpathinfo、BroadCastRect…） |  支持  |
| UDP **8454** | （回环） | 策略落地通道（9003 cmd500 转发） |  支持  |
| UDP **9030** | （回环） | MMPC 本地控制（set-teaAndStu-ip / regedit-broadcast / idv-terminal-mac） |  支持  |
| UDP **8045/8055** | （回环） | LissHelper（check-liss-sdk / start-lissNet / can-broadcast / send-broadcast-type） |  支持  |
| TCP 567 | （无） | _node_login / trayClientNode 第三方 VOIP 托盘客户端 |  第三方 |

> 其余配置端口（8908/8889/8898/8888/7788/9101/8003/9979/9997/9201/9202/9001/8002）本次无流量。

---

## §3 9003 教学主通道（核心）

### 3.1 帧格式（183 帧全部合法，0 解帧错误）

```
线上: [u32 frameLen][u32 cmd][u32 f1][u32 f2][u32 f3][payload]
      frameLen = 16 + len(payload)   (frameLen 不计自身 4 字节)
payload: UTF-8 JSON / UTF-16LE JSON / UTF-16LE 字符串 / JPEG / 二进制
```

### 3.2 命令分布（学生机抓包；T=教师→学生，S=学生→教师）

| cmd | 名称（推断） | 次数 | 方向 | 形态 |
|---|---|---|---|---|
| 0x06 (6) | 学生注册 | 1 | S→T | UTF-16 `/VOIPC58/Administrator/2026-11-10 17:26:34//10/0/0/EC:D6:8A:F6:E9:05/192.168.1.58/` |
| 0x18 (24) | enable | 2 | T→S | UTF-16 &#123;"enable" : 1&#125; |
| 0x74 (116) | 学生信息 | 1 | T→S | JSON &#123;"curflowernum":0,"ip":"192.168.1.58","name":"VOIPC58","totalflowernum":0&#125; |
| 0x5c (92) | **身份请求** | 1 | T→S | 空；学生随后回 `0x06` 登录帧 |
| 0x2d (45) | 会话配置 | 1 | T→S | JSON：assist_ip / controller_port=8040 / fileTransferPort=8555 / screenUdpVerityPort=7788 / transferType=multicast / waitseconds=80 … |
| 0x1f4 (500) | **策略** | 3 | T→S | CtrlCode + apps + keys + tipInfo(GBK) |
| 0x1c (28) | LimitFileSize | 1 | T→S | UTF-16 &#123;"LimitFileSize" : 0&#125; |
| 0x0d (13) | **远程命令** | 3 | 双向 | T→S：UTF-16LE JSON &#123;"Para":"echo test","Path":"C:\\Windows\\System32\\cmd.exe","Tag":0&#125;；S→T：两条 UTF-16LE "1" 回执（f3=2） |
| 0x2b (43) | **缩略图 JPEG** | 77 | S→T | 64×64 JPEG（690–1455 B，约 1 张 / 5 s）；f1 回显请求 f1=64，f2=0，f3=JPEG 长度 |
| 0x59 (89) | **缩略图请求**（非心跳） | 77 | T→S | 空载荷，f1=64（缩略图边长），约 5.0 s |
| 0x0c (12) | 黑屏/桌面类 | 6 | T→S | 3 二进制 + 3 UTF-16 |
| 0x19 (25) | 通知 | 3 | T→S | 空 |
| 0x57 (87) | 目录请求 | 2 | T→S | f2=1；空或 UTF-16LE 路径 |
| 0x58 (88) | 目录响应 | 2 | S→T | f3=165,296（0x285B0）：偏移 0 目录项数，0x4 起 64×0xA0C 目录项，0x28304 盘符数，0x28308 盘符列表（160 B），0x283A8 当前路径 UTF-16LE（520 B） |
| 0x10 (16) | **收发消息文本** | 2 | 双向 | UTF-16LE 文本：T→S 30 B「教师端，对所有学生发送消息测试」（f3=0）；S→T 20 B「学生端：回应消息测试」（f3=20）；详见 [`chat/01_TEACHER_STUDENT_MESSAGE.md`](../chat/01_TEACHER_STUDENT_MESSAGE.md) |

### 3.3 会话时间线（学生机相对时间）

```
31.887  TCP 三次握手（学生 62114 → 教师 9003）
31.91   0x18 enable=1
31.95   0x74 学生信息 / 0x5c 身份请求
31.96   学生 0x06 登录帧（f3=164，/VOIPC58/Administrator/…//10/0/0/MAC/192.168.1.58/）
32.02   0x2d 会话配置（8040/8555/7788/multicast）
32.06   0x18 enable=1
32.06   0x1f4 策略 #1  CtrlCode=-1140850688 (0xBC000000)  apps=[msedge.exe]
32.06   0x1c LimitFileSize=0
32.18   本机 9030  set-teaAndStu-ip {stuIp:192.168.1.58, teaIp:192.168.1.57}
32.21   本机 8454  策略原文（与 cmd500 仅差尾部 1 字节 0x00）
32.21   本机 8045  check-liss-sdk → "failed"（无 LISS SDK，实测）
32.24   本机 8045  start-lissNet {ip,mac,filepath:""}
34.14   本机 8045  send-broadcast-type closeall start=false
34.17   本机 9030  regedit-broadcast broadcast=0
34.89   0x59 缩略图请求 f1=64（此后每 5 s，学生回 0x2b 64×64 JPEG）
36.21   本机 9040→9030  idv-terminal-mac → "Null"
44.73   本机 8045  can-broadcast → "success"; send-broadcast-type pmgb-full start=true
47.68   本机 8045  send-broadcast-type pmgb-full start=false（全屏广播约 3 s）
82.93   0x0d 远程命令（UTF-16LE）{"Para":"echo test","Path":"cmd.exe","Tag":0} → 学生两条 0x0d UTF-16LE "1" 回执
114.63  0x1f4 策略 #2  CtrlCode=-1140780781 (0xBC011113)，keys=[{"keyName":"测试关键词"}]
230.14  8040 getpathinfo {ip:192.168.1.58, path:""}
241.71  0x58 学生回 path 信息
255.00  TCP 9100 开始推送 OsEasyPatchTool.py（教师→学生）
255.74  8040 client-console-reset / getpathinfo {path:"C:\\Users\\Administrator\\Desktop"}
256.87  0x58 学生回 path 信息
258.16  8040 filetransferclose
265.21  8555 ready/ack → 教师下发 file offer（UTF-16 "OsEasyPatchTool.py"）→ 学生 response
292.81  0x10 30 B
317.39  0x10 20 B
328.36  8040 BroadCastRect {left:346, top:222, width:1357, height:645}
409.00  0x1f4 策略 #3  CtrlCode=0xBC000000
```

### 3.4 策略原文（实测）

```json
{
   "CtrlCode" : -1140850688,
   "apps" : [ { "app" : "msedge.exe", "exec" : "msedge.exe", "type" : "1" } ],
   "sendState" : 1,
   "serverIp" : "192.168.1.57",
   "tipInfo" : "<GBK>网页已经被拦截，请不要搜索限制内容!</GBK>"
}
```
- CtrlCode = -1140850688 = 0xBC000000（策略 #1/#3）；策略 #2 为 -1140780781 = 0xBC011113，额外带 keys=[&#123;"keyName":"测试关键词"&#125;]。
- **落链验证**：UDP 8454 的 3 个数据报与 9003 三个 cmd500 payload 前缀完全相等，仅 9003 侧多 1 个尾部 0x00（259/260、334/335、334/335）。两者相差 1 个 C 字符串结尾 NUL 字节。

---

## §4 屏幕广播数据面 UDP 7778

### 4.1 16 字节私有头 + H.264 Annex-B

| 偏移 | 字段 | 实测值 |
|---|---|---|
| 0–1 | magic | 0xFFFF |
| 2–3 | 分片序号（大端） | 0 … frag_total-1 |
| 4–5 | 本帧分片总数（小端） | 153 / 170 / 1 |
| 6–7 | 宽（小端） | 1920 |
| 8–9 | 高（小端） | 1080 |
| 10–11 | 帧号（小端，整帧递增） | 连续计数 |
| 12–13 | 宽（小端） | 1920 |
| 14–15 | 高（小端） | 1080 |
| 16… | H.264 Annex-B 分片 | 帧首分片以 00 00 00 01 67/68/65 开始 |

分片净荷 1,416 B（UDP 1,458 B）。NAL 实测：type 5(IDR)、type 1(非 IDR)、type 7(SPS)。

### 4.2 流统计

| 源 → 组 | 包数 | 字节 | 速率 | 帧率(估) |
|---|---|---|---|---|
| 192.168.0.200 → 229.1.0.200:7778 | 105,490 | 151,162,090 | **353.9 KB/s** | ~1.6 fps（单帧 217–241 KB） |
| 192.168.1.57 → 229.1.1.57:7778 | 1,386 | 1,974,426 | 6.5 KB/s | ~0.03 fps（仅整帧刷新） |

### 4.3 组播泛洪（安全影响）

- 学生机仅对 229.1.1.57 发出 IGMPv2 加入报告（反复重报），**从未加入 229.1.0.200**；
- 但学生机仍收到 229.1.0.200 的 105,490 包 / 151 MB（教师机亦收到 148 MB）；
- ⇒ 接入交换机未启用 IGMP Snooping 或未隔离组播域，不同班级/频道屏幕在二层泛洪。

---

## §5 教师发现 UDP 7777

报文与 channelscan/01 一致，实测 3.0 s 周期，MAC 需用 eth.src 取：

```json
{ "channel": 1024, "checksum": 2336367, "msg_id": "teacherip", "teacher_ip": "192.168.1.57" }
```

5 台教师（channel 2/4/8/16/1024）各 ~136–139 帧/417 s；教师机抓到本机 .57 的 262 帧（2×），为同一报文被两块网卡/两个方向重复观测，非重复发送。

---

## §6 新增信道 UDP 7771（229.9.x）

- 组地址规律：229.9.&lt;subnet&gt;.&lt;host&gt;，端口 **7771**，载荷固定 7 字节 ASCII **"teacher"**；
- 频率：3,838 包 / 417 s ≈ 9.2 包/s（≈108 ms），0.5 KB/s；
- 该端口不在 core.conf，既有报告亦无记录 → 新增发现；消费方本次未取证；
- 推测为教师端在线/音频/控制心跳（229.9 与屏幕 229.1 平行）。

---

## §7 文件分发通道 TCP 8555 + 9100（本次最重要业务发现）

### 7.1 协议

两端口共用记录分帧：`[u32 len][u32 type][len-4 字节 payload]`

| 端口 | 角色 | 观测记录 |
|---|---|---|
| **8555** /FileNodeManagerPort/ | 教师监听，学生连入，**控制/协商** | type 6(ready)、7(ack)、3(file-offer：UTF-16 文件名 OsEasyPatchTool.py)、5(1320 B response) |
| **9100** /FileTransferPort/ | **学生监听**，教师连入，**数据** | type 0(file-offer：size=143584 + name)、2(file-data)、4(end) |

### 7.2 实测文件

| 项 | 值 |
|---|---|
| 文件名 | OsEasyPatchTool.py |
| 声明/实际大小 | 143,584 B / 143,584 B |
| SHA-256 | 07932e58333d14aca60ce42e8ef351ee68cfa1990e8d461283b363b432f9d4db |
| MD5 | 64ffbf9a5929a6a07370c9c29dba76aa |
| 对照 | **与工作区 OsEasyPatchTool.py MD5 完全一致** |
| 时间 | 教师机 t=255.0（学生机 t=265.7），耗时 ~3 s |
| 伴随控制 | 8040 getpathinfo（学生桌面）、client-console-reset、filetransferclose |

> 结论：现场是**教师用 OsEasy 自带“下发作业/文件分发”功能把 OsEasyPatchTool.py 推送到学生机**。静态佐证：Teacher.exe 字符串含 getpathinfo/filetransferclose/FileTransferDlg/下发作业；core.conf 明确 /FileNodeManagerPort/8555/、/FileTransferPort/9100/。

---

## §8 本机控制总线（回环）

| 端口对 | 实测报文（要点） | 对照 |
|---|---|---|
| 9030 | set-teaAndStu-ip、regedit-broadcast、idv-terminal-mac（回 Null） |  与 mmpc/01 一致 |
| 8454 | 策略 JSON（§3.4） |  修正尾部 NUL 差异 |
| 8045/8055 | check-liss-sdk→failed、start-lissNet、can-broadcast→success、send-broadcast-type（closeall/pmgb-full） |  与 behaviorcontrol/03 一致；再次实测无 SDK fail-open |
| 8040 | getpathinfo、client-console-reset、filetransferclose、BroadCastRect&#123;346,222,1357,645&#125;，vender_id="oseasy.mmc.udp" | 8040 不只心跳，还承载文件/广播控制 JSON |
| 9040→9030 | idv-terminal-mac 源端口 9040 | — |

---

## §9 环境异常与杂项

### 9.1 192.168.3.241 ARP 风暴

- 请求 48,138 次（学生机）/ 46,931 次（教师机），涉及 ~267 台主机（0–3 子网均匀分布）；
- 应答 0；另有 60 个 ICMP echo 有去无回（仅学生机 .58 发出）；
- 判定：.241 是已离线但被大量客户端持续访问的服务器（疑似教学/考试服务器），ARP 未解析导致每主机 ~2.3 s 重试一次。

### 9.2 回环 1 MiB 全零 TCP 搬运（未定进程）

- 823 条连接（教师机 816 条），每条 SYN(port n→n-1) → 16×65,495 B + 656 B ≈ 恰好 1,048,576 B → FIN；
- 全部载荷 0x00（抽样 30 帧非零字节 0），速率 ≈ 2 次/s ≈ 1.9 MB/s；
- 417 s 共 806 MB（教师机 845 MB）——两个 pcap 体积大的主因；
- 端口对恒为 n→n-1，属同一进程内的数据搬运/共享内存式 IPC；进程归属需真机 netstat/ETW；
- 从 t=0 起持续存在（早于广播开始 44.7 s），是常驻后台管线而非广播本身。

### 9.3 第三方

- TCP 567：_node_login / trayClientNode（48 B），第三方 VOIP 托盘客户端，与 OsEasy 无关；
- 互联网侧：学生机 api.123278.com、login.live.com 等；教师机 go.microsoft.com、login.live.com、45.207.220.121:443（866 包/408 s 长连接，疑 OsEasy 云端，无 SNI）。

---

## §10 安全影响（抓包可实证部分）

| 级 | 结论 | 抓包证据 |
|---|---|---|
| 严重 | **9003 零认证**：可冒充教师 IP 下发策略/远程命令/黑屏 | 帧头无 token/签名；cmd 0x0d 直接下发 cmd.exe /c echo test |
| 严重 | **文件分发零认证**：8555 控制 + 9100 数据可推送任意文件 | §7 完整文件还原 |
| 高 | **屏幕流跨班泛洪**：未加入组也收到其他教师屏幕 | §4.3 IGMP 证据 |
| 高 | **策略可静默失效**：8454 仅回环单向；8045 support fail-open、超时=支持 | §8 |
| 中 | **7771 "teacher" 心跳**可被动识别教师在线 | §6 |
| 中 | 学生缩略图 JPEG（64×64，1/5 s）持续回传教师 → 隐私面 | 77 张 / 5 s |
| 低 | 环境 ARP 风暴（服务器离线） | §9.1 |

---

## §11 与既有报告的差异 / 新增

| # | 既有结论 | 本次抓包 |
|---|---|---|
| 1 | 9003 帧格式 [frameLen][cmd][f1][f2][f3][payload] |  逐帧验证 183 帧，0 错误 |
| 2 | cmd 500 策略被原样转发 8454 |  但差 1 个尾部 0x00（应修正“逐字节一致”） |
| 3 | 屏幕数据面端口来自配置/运行时 |  定为 /MultiCastPort/7778/，并还原 16 B 头 + H.264 |
| 4 | fileTransferPort=8555（9003 config 字段） |  另发现 9100 = FileTransferPort（数据面），8555 = FileNodeManagerPort（控制面） |
| 5 | 8040 = MultiRender 心跳 coming in |  另见 BroadCastRect/getpathinfo/filetransferclose 控制 JSON |
| 6 | 7777 频道广播 |  新增 channel=1024 案例；MAC 用 eth.src |
| 7 | 无 7771 记录 |  229.9.x:7771 "teacher" 10 Hz |
| 8 | 无 9003 命令表实测 |  15 种 cmd 的语义/频率/方向 |
| 9 | 无缩略图监看实测 |  cmd 0x59(f1=64)→cmd 0x2b 77 张 / 5 s，64×64，690–1455 B |
| 10 | 无文件分发实测 |  完整 TLV 协议 + 推送 patch 工具 |

---

## §12 复现

```bash
cd /opt/dockers/ghidra/ghidra
python3 tools/pcap_oseasy.py analyze \
  'samples/packet_capture/学生机抓包.pcapng' \
  'samples/packet_capture/教师机抓包.pcapng' \
  -o outputs/pcap_analysis
python3 tools/pcap_oseasy.py dissect9003 'samples/packet_capture/学生机抓包.pcapng' -o /tmp/out
python3 tools/pcap_oseasy.py media 'samples/packet_capture/学生机抓包.pcapng'
```

产物：summary.json / 9003_frames.jsonl / files/OsEasyPatchTool.py / 7777_channels.json / local_commands.jsonl / 7778_headers_sample.json。

---

## §13 残留未知

1. 1 MiB 全零回环搬运的进程归属（需真机 netstat -b / ETW）。
2. 7771 "teacher" 的消费方与用途。
3. cmd 0x0c、0x19 的精确业务语义（0x0A 文本分支的触发方仍未知；0x57/0x58 目录体布局见 [`impersonation/02_FAKE_STUDENT_9003.md`](../impersonation/02_FAKE_STUDENT_9003.md) §5）。
5. 7778 头中第二组 1920×1080 字段的作用（疑广播矩形/编码尺寸）。
6. 45.207.220.121:443 服务端身份。
7. 192.168.3.241 的真实角色。
