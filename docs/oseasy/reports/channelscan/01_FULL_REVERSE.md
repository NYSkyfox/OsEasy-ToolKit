# UDP 7777 频道扫描

> **目标**：回答“7777 端口是干什么的”，并给出教师端广播、学生端接收、频道语义与抓包实测的完整证据链。
> **方法**：REA（Ghidra 12.1.3）静态逆向 + 705 s 课堂抓包复核。
> **样本**：
> - `MainLogic.dll` sha256 `781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf`（教师端主逻辑，PE32 x86）
> - `StudentLogic.dll` sha256 `468ddbe85dccd0bf36bf2056bbce7e227e610e6d9ce5e9460306ab42324c1700`（学生端主逻辑，PE32 x86）
> **抓包**：`/analyze/抓包1(教师机192.168.1.200)等2个文件/已过滤.pcapng`（705 s，149,773 包，学生机以太网+Loopback）
> **前置**：[`../00_SYSTEM_ARCHITECTURE.md`](../00_SYSTEM_ARCHITECTURE.md)、[`../teacher/01_FULL_REVERSE.md`](../teacher/01_FULL_REVERSE.md)、[`../student/01_FULL_REVERSE.md`](../student/01_FULL_REVERSE.md)

---

## §0 结论速览

| # | 结论 | 依据 |
|---|---|---|
| 1 | **UDP 7777 = 配置键 `ChannleScanPort`（出厂值 7777，源码拼写即 `Channle`）**，不是硬编码立即数 | `skin/core.conf:9`；字符串 `0x1014ed10`（MainLogic）、`0x102359b4`/`0x10235e0c`（StudentLogic） |
| 2 | 教师端每 **3000 ms** 向 **`255.255.255.255:7777`** 广播 JSON：`{channel, checksum, msg_id:"teacherip", teacher_ip}`，源端口 7777、源 IP = 教师机自身 LAN IP | `FUN_10064990` 定时器 + `FUN_10067fc0` 分发 + `FUN_1005ae30` 组包 + `FUN_1000d8d0` sendto；抓包 936 帧 |
| 3 | 广播仅在教师配置 **`ChannelSwith=1`** 时启用；socket 打开广播（IPv4 `SO_BROADCAST`）并 bind `teacher_ip:7777`，IPv6 走组播 `ff02::f188` | `FUN_10064990`、`FUN_1000d1d0` |
| 4 | `checksum` 字段**不是校验和**，是 6 位十进制随机序列：从最低位起**奇偶交替**（偶位∈&#123;0,2,4,6&#125;，奇位∈&#123;1,3,5,7&#125;） | `FUN_1004c380`；抓包 936 帧奇偶校验 0 违例 |
| 5 | 学生端 **bind `0.0.0.0:7777`** 接收广播，解析 JSON 后按 **`(包内 channel & 本地 channel) != 0`** 做位掩码过滤，命中即退出接收线程并记录教师 IP | `StudentLogic!FUN_1001bac0`；CI 实测 `Student` 绑 `0.0.0.0:7777` |
| 6 | 命中后学生向 **`http://<ChannelRegisterServer>:<VdiChannelServerPort>/channel_match`** 上报 `channel=%d`（出厂 `VdiChannelServerPort=8002`） | `FUN_1001c610`；`FUN_1001b890` 配置键分派 |
| 7 | 本地配置 `skin/core.conf` 的 **`/channel/`** 保存频道号（样本为 2），频道掩码由频道号换算：`mask = 1 << 频道号`；`/multichannel/1/` 表示启用多频道模式，匹配时对广播掩码与本地掩码执行按位与 | 配置实测；`core/channel.py`；`(channel & local)!=0` 逻辑 |
| 8 | 抓包中 4 台教师机广播的 channel 为掩码 **2 / 4 / 8 / 16**，分别对应频道号 **1 / 2 / 3 / 4**（`1 << 频道号`）；频道号由教师端启动时选择，与 IP 地址或所在网段无关 | 抓包统计；教师端频道选择逻辑 |
| 9 | 本次抓包中**没有** `channel_match` / `channel_register` HTTP 交互（仅 SSDP）；说明课堂场景下学生无需注册服务器即可完成教师发现，或注册服务器不在抓包网段 | `tcp.port==8002` 0 帧；`http.request` 仅 M-SEARCH |
| 10 | 7777 来自配置键 `ChannleScanPort`，运行时读入；二进制中无 `push 0x1E61` 立即数 | 见 §8 端口结论 |

---

## §1 配置与常量出处

`skin/core.conf`（样本内教师/学生共用的扁平 `/Key/Value/` 配置）：

```
:8   /ChannelSwith/1/
:9   /ChannleScanPort/7777/
:78  /VdiChannelServerPort/8002/
:86  /channel/2/
:92  /multichannel/1/
```

- `ChannelSwith`：频道功能开关（字符串名有笔误，代码按字面量读取）。
- `ChannleScanPort`：频道扫描/广播 UDP 端口（`Channle` 拼写错误，代码与配置一致）。
- `channel`：本机频道号（1–30）；广播报文中的对应值为频道掩码 `1 << 频道号`。`multichannel=1` 表示启用多频道模式，多个频道组合为位掩码。
- `VdiChannelServerPort`：VDI 频道注册服务器端口（学生 `channel_match` / 教师 `channel_register` 共用）。

字符串分布（`search_strings`）：

| 文件 | 字符串 | 地址 | 次数 |
|---|---|---|---|
| MainLogic.dll | `ChannleScanPort` | `0x1014ed10` | 1 |
| MainLogic.dll | `checksum` | `0x1014f7ac` | 1 |
| MainLogic.dll | `msg_id` | `0x1014f7c4` | 1 |
| MainLogic.dll | `teacherip` | `0x1014f7cc` | 1 |
| MainLogic.dll | `ChannelSwith` | —（`FUN_10064990` 内） | 1 |
| StudentLogic.dll | `ChannleScanPort` | `0x102359b4`、`0x10235e0c` | 2 |
| StudentLogic.dll | `teacherip` | `0x10234bc4`、`0x10235e60` | 2 |
| StudentLogic.dll | `MutiTeacherIp` | `0x1023b05c` | 1 |

> 全样本中无 `push 0x1E61` 立即数：端口来自 **配置键**，运行时读入后再 `htons`，二进制中没有 7777 立即数。

---

## §2 教师端发送链（MainLogic.dll）

### 2.1 调用链

```
Load (0x10019810)
└─ FUN_10064990(0x1018faa0)            # 主逻辑初始化
   ├─ FUN_1005e5e0(this)               # 读配置（ChannelSwith / ChannleScanPort / teacher_ip …）
   ├─ if ChannelSwith==1:
   │  ├─ port = FUN_10020aa0(ChannleScanPort)         # u16，出厂 7777
   │  ├─ FUN_1000d1d0(port, this+0x40 teacher_ip)     # MessageSender::Initialize（socket+bind+广播）
   │  ├─ SetTimer(NULL, 4, 3000, FUN_100773b0)        # 3000 ms → this+0x5e8
   │  └─ 失败日志 “MessageSender Initailize Failed”
   └─ 其他定时器 10/10/100/5000/100/10/1000 ms → +0x5d8/0x5dc/0x5e0/0x5e4/0x5ec/0x5f0/0x5f4

每 3000 ms:
FUN_100773b0 → FUN_10067fc0(DAT_10190180, id=4)
└─ 分支 (this+0x5e8 == id):
   ├─ FUN_1005ae30()                   # 组 JSON {teacher_ip, checksum, channel, msg_id}
   │  └─ FUN_1000d8d0() → sendto
   └─ HTTP POST http://<RegisterServerIp>:<VdiChannelServerPort>/channel_register   # ip=…&channel=…
```

### 2.2 `FUN_10064990` 初始化节选（伪码）

```c
FUN_10008b40(&s, "ChannelSwith"); FUN_10002a50();
if (FUN_10002a50() == 1) {
    FUN_10008b40(&s, "ChannleScanPort");
    local_38 = FUN_10020aa0();                    /* u16 端口，7777 */
    FUN_1000d1d0(local_38, this + 0x40);          /* teacher_ip */
    SetTimer(NULL, 4, 3000, FUN_100773b0);        /* → this+0x5e8 */
}
```

### 2.3 `FUN_1000d1d0`（MessageSender 初始化）

- 读 `IpProto`：
  - `== 6`：`socket(AF_INET6)`，`sockaddr_in6.sin6_family = 0x17`、`sin6_port = htons(port)`、`inet_pton("ff02::f188")`（IPv6 组播组），`bind`。
  - 否则 IPv4：`socket(AF_INET)` → `setsockopt(SO_BROADCAST)`（失败日志 `ChannelSender::Initialize::setsockopt failed with error: %d`）→
    `sockaddr_in{ sin_family = 2, sin_port = htons(port), sin_addr = inet_addr(teacher_ip) }` → `bind`。
- 成功后对象内记录：`*(u16*)(obj+1) = 2`（AF_INET）、`*(u16*)(obj+6) = htons(port)`、**`obj[2] = 0xffffffff`（目的地址 = `255.255.255.255`）**，返回 1。

### 2.4 `FUN_1005ae30`（组包）与 `FUN_1000d8d0`（发送）

```c
/* FUN_1005ae30 */
json = FUN_1012c860(&j, 0);
FUN_1012d050(json, "teacher_ip");  FUN_1012cc70(... this+0x40 ...);   /* 字符串 */
FUN_1004c380(&checksum);                                           /* 见 §3 */
FUN_1012c7c0(json_checksum, checksum);
FUN_1012c7c0(json_channel, *(int *)(this + 0x3c));                  /* channel */
FUN_1012c820(json_msgid, "teacherip");
FUN_1012ecb0(json, &serialized);                                    /* jsoncpp 序列化（pretty）*/
FUN_1000d8d0();                                                     /* sendto */
```

`FUN_1000d8d0`：读 `IpProto` 决定 sockaddr 长度（IPv6 `0x1c` / IPv4 `0x10`）；socket 在消息对象头部 `*local_14`；最终 `sendto`（WS2_32 序号 20）。唯一调用者即 `FUN_1005ae30`。

### 2.5 抓包报文原文（`192.168.0.200`，第 1 帧附近）

```json
{
 "channel" : 2,
 "checksum" : 36301,
 "msg_id" : "teacherip",
 "teacher_ip" : "192.168.0.200"
}
```

> 带空格的 pretty 输出风格与 jsoncpp `StyledWriter` 一致；`checksum` 每包变化。

---

## §3 `checksum` 算法（`FUN_1004c380`）

```c
*param_1 = 0;
for (i = 0; i < 6; i++) {
    *param_1 *= 10;
    r = rand() & 0x80000003;            /* 符号修正后 = 0..3 */
    if ((i & 1) == 1) *param_1 += 1 + r * 2;   /* 奇数位 ∈ {1,3,5,7} */
    else              *param_1 += r * 2;       /* 偶数位 ∈ {0,2,4,6} */
}
```

- 结果：6 位十进制；最高位可能为 0 → 实际出现 5 位（如 `10167`）。
- 每位与 `rand()` 直接相关，**不携带任何可校验语义**，作用更像“帧序号/防重放标记”。
- 抓包全量校验（936 帧）：5 位 223 个、6 位 713 个；按“从最低位起奇偶交替”校验 **0 违例**；取值范围 10167–676743。

---

## §4 抓包实测（705 s）

### 4.1 总量与形态

```
过滤器 udp.port==7777          936 帧
目的 MAC                      ff:ff:ff:ff:ff:ff
目的 IP                       255.255.255.255
udp.srcport == udp.dstport    7777
单播                          0 帧
```

### 4.2 四台教师机

| 教师 IP | channel 掩码 | 频道号 | 帧数 | 首帧(s) | 末帧(s) | 周期 |
|---|---|---|---|---|---|---|
| 192.168.0.200 | 2 | 1 | 236 | 0.3849 | 705.3879 | 3.0 s |
| 192.168.1.200 | 4 | 2 | 230 | 2.7031 | — | 3.0 s |
| 192.168.2.200 | 8 | 3 | 235 | 0.4209 | — | 3.0 s |
| 192.168.3.200 | 16 | 4 | 235 | 0.6406 | — | 3.0 s |

频道掩码按 **`1 << 频道号`** 计算：频道 1→2、2→4、3→8、4→16。四台教师机的 IP 恰好位于不同 /24 网段，但频道号来自教师端启动时的选择，不由 IP 地址或网段推导；抓包中掩码与网段的对应关系仅是本次现场的取值结果。

### 4.3 未见频道匹配 HTTP

- `tcp.port==8002`：**0 帧**。
- `http.request`：仅教师机 → `239.255.255.250:1900` 的 SSDP `M-SEARCH`（帧 331/364/395/429/1505…）。
- `frame contains "channel_match"` / `"MutiTeacherIp"`：**0 命中**。

⇒ 课堂实测里学生通过 7777 广播即完成教师发现，未触发注册服务器路径（或服务器不在抓包网段）。

---

## §5 学生端接收链（StudentLogic.dll）

### 5.1 `FUN_1001bac0`（接收线程，0x1001bac0–0x1001c600，2881 B）

```
读 IpProto
├─ ==6 : socket(AF_INET6) → bind :ChannleScanPort →
│        inet_pton(ff02::f188) → setsockopt 加入组播
└─ else: socket(AF_INET) → bind 0.0.0.0:ChannleScanPort
循环 7 轮:
  select → __WSAFDIsSet → memset(0x400) → recvfrom(1024)
  解析 JSON:
    FUN_10202190 构造 parser → FUN_101fc820 解析 → FUN_102061a0 成功?
    FUN_101fff90 字符串非空 → FUN_101fd440 取对象
    uVar4 = FUN_101fe6a0()      /* json 整数 → channel 之一 */
    uVar5 = FUN_1020f4e0()      /* 另一 channel 值（本地/缓存） */
    if ((uVar4 & uVar5) != 0 && 字符串非空) {
        关 socket、清理、记录 teacher_ip、退出线程
    }
```

- 关键判定是**按位与**：`(包 channel & 本地 channel) != 0`。
- 接收函数内还引用 `channel` / `teacher_ip` 键串（`0x10235cbc` 等，xref `0x1001beb2`），用于把发现结果写回/构造本地教师信息（落盘细节未逐行闭合）。
- CI 实测（`portprobe` run `42491779860`）：`Student` 绑 `0.0.0.0:7777`，与静态一致。

### 5.2 命中后的频道匹配上报（`FUN_1001c610`）

```
channel=%d
http://%s:%d/channel_match
```

- 请求体/查询串 `channel=%d`（本地频道），URL 主机/端口来自 `FUN_1001b890` 的配置分派：`ConfigRemoteIp` / `0x10234bf4` / `ChannelRegisterServer`。
- 响应按 jsoncpp 解析；随后按 `IpProto` 用 `.` / `:` 判断地址族并打印 `IpProto:%d,teacherip:%s`。
- 失败/无响应路径未见日志字符串，推测静默容忍（课堂抓包本就无此请求）。

### 5.3 9003 分发器中的 `MutiTeacherIp`

- `FUN_10076160`（9003 帧分发器）在 `0x1007688d` 处 `PUSH 0x1023b05c`（`"MutiTeacherIp"`）作为 JSON 键参数。
- 推断：学生把 7777 发现的多个教师 IP 汇总成列表存/传，供后续连接选择；具体结构与消费点未闭合（§9）。

---

## §6 频道号语义与部署含义

1. **频道号与频道掩码**：频道号是教师端启动时选择的逻辑编号（教师端登录流程要求选择频道），广播报文中的 `channel` 字段是对应掩码，计算公式为 `1 << 频道号`。学生配置中的 `/channel/N/` 保存频道号，匹配时与本机掩码按位与。
2. **与 IP 网段无关**：教师可在任一网段选择任意频道号。抓包现场中四台教师机的掩码 2/4/8/16 对应频道 1/2/3/4，这只是各教师选择的频道不同，不能据此把频道号解释为网段编号。
3. **教师端开关**：`ChannelSwith=1` 才发广播；教师 UI 的 `SetChannelEdit` 界面读取 `ChannelSwith`/`ChannleScanPort`（见 [`../teacher/01_FULL_REVERSE.md`](../teacher/01_FULL_REVERSE.md) §12/§13A）。
4. **注册服务器旁路**：教师侧同时向 `RegisterServerIp:VdiChannelServerPort/channel_register` 上报 `ip`+`channel`；学生侧对应 `channel_match` 查询。课堂抓包里该路径未启用（无 8002 流量）。

---

## §7 复现/验证

```bash
# 广播总量与四台教师
tshark -r 已过滤.pcapng -Y 'udp.port==7777' -T fields \
  -e frame.time_relative -e ip.src -e eth.dst -e ip.dst -e udp.srcport -e udp.dstport

# 周期与 channel
tshark -r 已过滤.pcapng -Y 'udp.port==7777' -T fields -e ip.src -e udp.payload | ...
```

`checksum` 奇偶校验（Python）：

```python
s = str(checksum)
ok = all((int(d) % 2) == ((len(s)-1-i) % 2 == 0) for i, d in enumerate(s[::-1]))
# 即从最低位起：第 0 位奇、第 1 位偶、第 2 位奇 …
```

> 注意：`checksum` 长度 5 或 6，校验时按实际长度从右往左数位。

---

## §8 端口结论

- 7777 来自配置键 `ChannleScanPort`，教师端 `MainLogic` 每 3000 ms 广播，学生端 `StudentLogic` 绑定 `0.0.0.0:7777` 接收。
- 学生在 7777 的接收由 `StudentLogic!FUN_1001bac0` 绑定，再按 `channel & 本地channel` 过滤后上报 `channel_match`。
- `ChannelSwith` 与 `ChannleScanPort` 为配置键，二进制中无 7777 立即数；实现细节见本报告正文。

## §9 未决 / 待证

1. `checksum` 的**用途**：学生端代码未发现校验逻辑，仅用于填充报文；推测防重放/序号，未实证。
2. `MutiTeacherIp` 的**结构与消费点**：仅确认 9003 分发器引用该键；列表如何生成、何时使用未闭合。
3. `channel_match` 的**触发条件**：抓包未见；可能仅在 VDI/注册服务器可达时触发，或需要特定配置分支。
4. 学生接收函数中广播掩码与本地频道掩码的**字段归属**仍未逐行确认；按位与逻辑已由静态分析证实。
5. IPv6 分支（`ff02::f188` 组播）无抓包实证。

---

## §10 证据索引（REA）

| 证据 ID | 内容 |
|---|---|
| `ev_921f358daf43f216a36847c6b194213deffb0642911615a2c9ae5b3deb134eb5` | MainLogic `search_strings`（7777 相关字符串地址） |
| `ev_8cf2ac68…` | `ChannleScanPort` xref → `0x10064cdc` |
| `ev_c855ae31…` / `ev_8134e5b9…` / `ev_e0635e05…` | `checksum` / `msg_id` / `teacherip` xref（均在 `FUN_1005ae30`） |
| `ev_14351c67…` / `ev_b74963e2…` | 字符串包含函数（`FUN_1005ae30` / `FUN_10064990`） |
| `ev_3a0c35b0…` / `ev_ab7ebc1a…` | 两函数 `analyze_function` parent |
| `ev_a6ffecd0…` / `ev_0a50b0ea…` / `ev_3da0eea3…` | `FUN_1005ae30` / `FUN_1004c380` / `FUN_1000d8d0` 伪码 |
| `ev_b479f30b…` / `ev_fc38cf13…` / `ev_5fd06bb6…` | callers（`FUN_1005ae30`←`FUN_10067fc0`；`FUN_1000d8d0`←`FUN_1005ae30`；`FUN_10064990`←`Load`） |
| `ev_ab752e62…` | `FUN_10067fc0`（定时器分发 + channel_register POST） |
| `ev_bc9cafb9…` | MainLogic PE 导入（WS2_32 序号→函数名映射） |
| `ev_7113ce3f…` | StudentLogic `search_strings`（`ChannleScanPort`/`teacherip`） |
| `ev_68d0bf9a…` / `ev_41132a6d…` / `ev_c0672e59…` | `FUN_1001bac0` analyze / 伪码 / callers（空） |
| `ev_c798a00d…` | 辅助函数批量反编译（配置读取、jsoncpp 取值等） |
| `ev_dd8e4d60…` | StudentLogic 第二组 `search_strings`（`channel_match`/`MutiTeacherIp`） |
| `ev_8e2e392b…` / `ev_2bdd64f0…` | `MutiTeacherIp` / `channel=%d` 引用指令 |
| `ev_cca8d3ce…` | `FUN_1001c610`（channel_match）+ `FUN_1001b890`（配置分派）批反编译 |
| `ev_78c66e6c…`、`ev_1fa5ced1…`、`ev_bed0e197…`、`ev_564f64d9…`、`ev_7c7441d7…` | 学生端字符串 xref |