# 局域网扫描导致学生机掉线 —— 根因确认

> 现象：在**一台已连教师端的学生机**上运行工具包的「扫描当前局域网」，扫描进行中该学生机自己掉线，1–2 秒后自动恢复。
> 结论分级：**[观测]** = 字节/反汇编/导入表/独立 PE 解析直证；**[推断]** = 由观测推得；**[未验证]** = 需上机确认。
> 本文件由两份子报告合成：
> - `scan-drop-teacher9003.md`（教师端 9003 服务端链路，REA/Ghidra + MainLogic.dll）
> - `scan-drop-student-heartbeat.md`（学生端心跳/重连/监听面，纯静态）

---

## 0. 一句话结论

**不是心跳超时，也不是端口扫描被防御；是工具包的 TCP 9003 探测把学生自己踢了。**

教师端 9003 服务端（在 `MainLogic.dll`）用 **对端 IP** 作节点表键（`sin_port` 被强制清零），
**同一 IP 只要再来一条 TCP 连接，就把该 IP 上已有的会话主动断掉**。
工具包的 `tcp_open()` 是「握手完成 → 立刻 close → 零字节发送」，而扫描跑在学生机上，
**源 IP 就是这个学生自己** → 教师端按 "该 IP 已有节点" 命中旧项 → 踢掉真实会话 → 学生端收到连接中断 → 立即重连（≈1 s）→ 恢复。

---

## 1. 工具包实际发出的 4 类包（排查边界）

| # | 包 | 目标 | 状态副作用 |
|---|---|---|---|
| 1 | ICMP echo（系统 ping） | 每台 | 无 |
| 2 | UDP 9030 `{"type":"desktop-type"}` | 每台:9030 | 无（产品自己的合法查询字） |
| 3 | UDP 8045 `{"type":"check-liss-sdk"}` | 每台:8045 | 无（同上） |
| 4 | **TCP connect → 立即 close，零字节** | 每台:9003 | **有：教师端同 IP 踢人** |

第 2、3 类在静态里都是产品正常命令字（StudentLogic 与 LissHelper 有同一套 type 表；
`check-liss-sdk` 长度 0xe，按结果回 `success`/`failed`），**没有 unknown command / 参数校验失败文案，也没有 scan/attack/防御 字样** —— 反扫描检测不成立 [观测]。

---

## 2. 教师端侧证据（MainLogic.dll，ImageBase 0x10000000）

### 2.1 9003 服务端不在 Teacher.exe 里 [观测]
`Teacher.exe` 只导入 13 项基础 `ws2_32`；`AcceptEx/GetAcceptExSockaddrs/WSARecv/WSASend/WSASocketW/WSAIoctl` 全在 **MainLogic.dll**，
NodeManager 日志串（`NodeManager accept:%s` @0x154CC8、`NodeManager m_nCurConnectsOnline:%d, max:%d` @0x154CE8）也在此。

### 2.2 端口来自配置，不是硬编码 [观测]
`skin/core.conf:11` → `/ConnectPort/9003/`；读取点 `FUN_1005e5e0`(0x5E5E0) 把端口以 WORD 存入 `Logic+0x58`。

### 2.3 监听 / accept 链 [观测]
`FUN_10064990`(Logic 构造) → `FUN_100712d0`(按端口 WORD 建 NodeManager) → `FUN_1009dac0`(构造: max→+0xB0, 0→+0xB4)
→ `FUN_1009cbd0`(监听器, backlog 0x7FFFFFFF) → `FUN_1009d250`/`FUN_1009d3d0` → accept op `FUN_100a0880`/`FUN_100a0960`
→ **AcceptEx thunk 0x10136880** → 完成回调 `FUN_1009f230`(0x9F230)。

### 2.4 握手完成即登记，不等 9003 帧 [观测]
`AcceptEx` 的 `dwReceiveDataLength = 0`（`0x100A0900: 6a 00`）⇒ **TCP 三次握手完成 = accept 完成 = 建节点表项**。
所以「只连不发」的探测**完全足够**触发后续逻辑。

### 2.5 节点表键 = 对端 IP，源端口被清零 [观测]
键由 `WSAAddressToStringW` 生成（`FUN_1008a3a0`），**端口被显式写 0**：

```
0x1008A3EE: 33 c9                 xor  ecx, ecx
0x1008A3F0: 66 89 8d 7e ff ff ff  mov  word ptr [ebp-0x82], cx   ; sin_port = 0
```

⇒ 键形如 `a.b.c.d:0`，**与源端口无关**。同一 IP 的第二条连接必然命中同一条表项。

### 2.6 同 IP 新连接 → 踢掉旧连接 [观测]
```
0x1009F3AB  查旧表项 +0x70
0x1009F3C9  e8 99 e9 ff ff  → call 0x1009C1D0   ; 对"旧连接"执行强制断开
0x1009F3E3  表项被新连接覆盖
0x1009F403  新连接 +0x70=1 并设 keepalive
```

强制断开函数 `FUN_1009c1d0(conn, 0)` 的动作顺序：cancel → **尽力发 0x56/f1=0 告别帧** → `shutdown(SD_BOTH)` → close → 在线计数−1 → `+0x70=0`。

### 2.7 两种 0x56 帧 [观测]
```
上线/欢迎: 0x1009F410  c7 45 c8 56 00 00 00 / c7 45 cc 01 00 00 00   ; cmd=0x56 f1=1
下线/告别: 0x1009EAC2  c7 45 e0 56 00 00 00 / c7 45 e4 00 00 00 00   ; cmd=0x56 f1=0
```

### 2.8 超时判死不参与本次现象 [观测]
应用层**无**连接超时；只有 TCP keepalive：`SO_KEEPALIVE=1` + `SIO_KEEPALIVE_VALS(onoff=1, 15000ms, 5000ms)`
（`0x1009C722: 98 3a` = 15000、`0x1009C729: 88 13` = 5000、`+0xE4=1`）⇒ 空闲 15 s 起探测、约 15–20 s 判死。
**1–2 秒就恢复，量级上排除 keepalive / 心跳判死。**

### 2.9 连接数拒绝泵与此无关 [观测]
`FUN_1009e1e0`(0x9E1E0) 只做「`cur==max` 自循环重排队；`cur<max` 重挂 accept」，**不清表、不影响已连接节点**。
（另有一处缺陷：`cur++` 在比较前无条件执行，拒绝分支不减回，计数会漂高——但官方授权无点数限制，与本现象无关。）

---

## 3. 学生端侧证据

### 3.1 学生端不监听 9003 [观测]
按 ws2_32 序号映射读导入表：

| 模块 | bind | listen | accept | connect | 结论 |
|---|---|---|---|---|---|
| Student.exe | ✘ | ✘ | ✘ | ✘ | 不监听 |
| StudentLogic.dll | ✔ | ✔ | ✔(+AcceptEx) | ✔ | TCP 服务端，端口来自配置键 |
| MMPC.exe | ✔ | ✘ | ✘ | ✘ | UDP 9030 |
| LissHelper.exe | ✔ | ✘ | ✘ | ✘ | UDP 8045（`htons(8045)` @0x409BFB） |

并且四个模块中 `9003` 的 **ASCII / UTF-16LE / imm32 `0x23230000` 全部零命中**（本次独立复核确认）。
⇒ 「学生自己监听 9003、扫描时自连接」不成立；学生是 **9003 客户端**。

### 3.2 无应用层心跳；只有 TCP keepalive [观测]
无 heartbeat/keepalive 语义串，中文网络状态词（UTF-16LE/GBK/UTF-8）零命中。
保活靠 `SIO_KEEPALIVE_VALS`(0x98000004)，WSAIoctl @0x100346CA / 0x10037915。
定时器 `SetTimer(0,id,elapse,…)` 17 处，elapse 仅 1000/2000/3000/5000/10 ms 五档。

### 3.3 重连是事件驱动、立即重试 [观测]
全库 `connect` 封装唯一调用者 0x10036B15；网络重连路径无固定 `Sleep`。
⇒ 连接一断，立即发起重连（≈1 s 量级）。

### 3.4 两条断连路径，延迟差 3 秒（**这是判别关键**）[观测]
```
路径A  收到 cmd=0x56（优雅告别）
  0x1007621A  83 bd e8 1a fc ff 56   cmp dword [ebp-0x3e518], 0x56   ; 全文件唯一
  → 日志 "disconnted" → 状态清零
  0x10076346  68 b8 0b 00 00         push 0xBB8 (3000)
              ff 15 a4 40 23 10      call [0x102340a4]  (Sleep)
  → 恢复  ≈ 3 秒

路径B  原始 EOF / RST
  → 日志 "[%d]disconnect" → asio 回调立即 connect
  → 恢复  ≈ 1 秒
```
另确认 `0x10076E12: cmp …, 0x59`（全文件唯一）⇒ 学生确实处理心跳命令 0x59。

---

## 4. 现场时序（与现象完全对齐）

```
学生 A（IP X）在线，教师端表项键 "X:0"，标志 +0x70=1
  → 扫描器从 X 本机 connect 教师端 9003（AcceptEx 握手完成即 accept，不等帧）
  → 键 "X:0" 命中旧项 → 调 FUN_1009c1d0 踢掉 A 的真实会话（发 0x56/f1=0 + shutdown）
  → 表项被这条零字节连接覆盖，+0x70=1
  → 扫描器早已 close → 教师端读帧头 EOF → 再清理一次，+0x70=0
  → A 的连接中断；告别帧因"尽力发 + 立刻 shutdown"未完整送达 → 走 EOF 路径
  → StudentLogic 立即重连并重新注册 → 1–2 秒恢复
  → 此时旧项 +0x70=0，不再踢 → 稳定
```

**为什么只有这一台掉线**：踢人键是「扫描发起方的 IP」，只有该 IP 上自己的会话会被撞掉；其它学生 IP 上根本没有 9003 监听，探测直接失败、无副作用。
**为什么只掉一次**：每个 IP 只探测一次；且探测完该表项已变成 `+0x70=0`。

---

## 5. 可现场验证的预测

| # | 操作 | 预测 |
|---|---|---|
| P1 | `--teacher-port 1`（9003 指向关闭端口） | **不再掉线** |
| P2 | 观察掉线时刻 | 恰好是扫描轮到**教师端 IP**的那一刻（并发 64、按 IP 升序） |
| P3 | 抓 `tcp.port==9003` | 看到「来自学生 IP 的一条连接、零字节、随后被服务端关闭」，同一时刻学生长连接收到 **0x56/f1=0** 或直接 FIN/RST |
| P4 | 从**非学生机**（如管理本）执行同样扫描 | 教室会话**不受影响**（只留一条幽灵表项） |
| P5 | 恢复耗时 | 若学生端日志是 `[%d]disconnect` → ≈1 s（EOF 路径）；若是 `disconnted` → ≈3 s（0x56 路径） |

---

## 6. 残余未验证项

1. 教师端"全表清空"函数 `FUN_1009ed90`(0x9ED90, param=1) 的**触发源**未定位（若被触发会造成**全部**学生同时掉线，与本次"仅本机"不符，可排除为本因）。
2. 学生端 `CLSID_NetworkListManager` + `Advise` 的连通性事件（`network is down` → `Net no` → 锁键盘 → `Net ok`）也能产生 1–2 秒量级抖动，是本因之外**唯一**的替代解释；判别见 P3/P5（若同时出现 9003 重连与教师端同 IP 两次 accept，则本因成立）。
3. `MainLogic.dll` 未导入 `WSAStartup`（子报告曾给出一处调用点），套接字初始化归属需另查；不影响本结论。

---

## 7. 结论对工具包的含义

- 该副作用**只发生在"在被监控的学生机上、对教师端 IP 执行 TCP 9003 探测"**这一组合下。
- UDP 9030 / 8045 指纹探测与 ICMP 均**无**此副作用，可安全使用。
- 缓解方向（尚未实施，按用户要求暂不改探测逻辑）：
  1. 默认**排除本机 IP**；
  2. **默认不发 TCP 9003 探测**，改为显式开关（如 `--probe-teacher-port`）；
  3. 新增 `--safe` 模式 = 仅 ICMP + ARP 缓存，零 Os-Easy 协议包；
  4. GUI 在学生机场景下提示"请勿在学生机上探测教师端 9003"。
