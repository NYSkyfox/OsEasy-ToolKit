# TCP 9003 会话与节点管理（教师端 MainLogic.dll）

> 样本：MainLogic.dll md5 022b8f1be58b9c02a0d4f0022d038f0f / sha256 781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf（1,684,480 B，ImageBase 0x10000000）
> 交叉样本：StudentLogic.dll md5 0b79c3f65fff8c74ca74776fc730af76 / sha256 468ddbe85dccd0bf36bf2056bbce7e227e610e6d9ce5e9460306ab42324c1700（2,887,680 B，ImageBase 0x10000000）；Teacher.exe md5 7b999b972ea50b540c44800be1e4e465
> 工具：REA 6.x / Ghidra 12.1.4（PE, x86）+ 独立 PE 节表解析与 objdump -Mintel 字节复核（不依赖会话自报映像身份）
> 地址口径：正文以 VA 为主（MainLogic.dll 基址 0x10000000，RVA = VA − 0x10000000；.text 段 va=0x1000 / rawptr=0x400 ⇒ 文件偏移 = RVA − 0xC00）
> 证据分级：✅ 静态证据（字节/反汇编/导入表直证）；「推断」（由观测推得）；「现场观测」（运行期现象，未附抓包）；未验证

---

## 0. 摘要

| 项 | 结论 |
|---|---|
| 9003 服务端位置 | MainLogic.dll（非 Teacher.exe）——Teacher.exe 仅导入 13 项基础 ws2_32，无 AcceptEx；MSWSOCK.AcceptEx/GetAcceptExSockaddrs、WSARecv/WSASend/WSASocketW/WSAIoctl 与全部 NodeManager 日志串均在 MainLogic.dll ✅ |
| 端口来源 | 配置键而非立即数：skin/core.conf 的 /ConnectPort/9003/，读取后以 WORD 存入 Logic+0x58 ✅ |
| 接受时机 | AcceptEx 的接收缓冲长度为 0 ⇒ TCP 三次握手完成即登记节点，不要求对端发送任何 9003 帧 ✅ |
| 节点表键 | 对端 IP。地址字符串由 WSAAddressToStringW 生成，且 sin_port 被显式写 0 ⇒ 键形如 a.b.c.d:0，与源端口无关 ✅ |
| 同一 IP 二次接入 | 终止该 IP 上已有会话（发 0x56/f1=0 告别帧 → shutdown → close → 表项被新连接覆盖）✅ |
| 会话控制帧 | cmd=0x56：f1=1 上线/欢迎，f1=0 下线/告别 ✅（`00_SYSTEM_ARCHITECTURE` 教师端命令表已登记 `0x56 → FUN_1009ea90`；本文补 `f1` 语义与调用条件） |
| 空闲判死 | 应用层无超时；仅 TCP keepalive SIO_KEEPALIVE_VALS(1, 15000 ms, 5000 ms) ⇒ 约 15–20 s 才判死 ✅ |
| 连接数接纳 | 有计数门（cur+1 < max）与拒绝泵，但不清表、不影响已连节点；且 cur++ 在比较前执行、拒绝分支不减回（计数单调漂高）✅ |
| 与学生端行为的关系 | 学生端收到 0x56 → Sleep(3000) 后重连（≈3 s）；收到原始 EOF/RST → 立即重连（≈1 s）✅ |

**核心语义**：教师端 9003 以「一个对端 IP 对应一个节点」为约束管理会话。任何来自同一源 IP 的第二条 TCP 连接（包括不发送任何应用层数据的瞬时连接）都会导致该 IP 上已建立的会话被服务端主动终止，客户端随后自动重连并重新注册。

---

## 1. 端口来源（非硬编码）✅

| 项 | 证据 |
|---|---|
| 配置项 | skin/core.conf:11 → /ConnectPort/9003/ |
| 读取点 | FUN_1005e5e0（RVA 0x5E5E0）把端口以 WORD 存入 Logic+0x58 |
| 与既有结论一致 | 99_CONCLUSION §3 已记 core.conf /ConnectPort/9003/；本文补的是服务端侧 |
| 学生端侧（对照） | 学生端读同一配置键存连接对象 +0x60，由 FUN_10083d20 发起 Asio async_connect（见 behaviorcontrol/01 §9） |

---

## 2. 监听与接受链 ✅

```
FUN_10064990   Logic 构造
  └─ FUN_100712d0   按"端口 WORD"创建 NodeManager
       └─ FUN_1009dac0   NodeManager 构造：max → +0xB0，0 → +0xB4
            └─ FUN_1009cbd0   监听器（日志串 "open"/"set_option"/"bind"/"listen"）
                 └─ FUN_1009d250 → FUN_1009d3d0    挂接受操作
                      └─ FUN_100a0880 / FUN_100a0960   accept 操作
                           └─ AcceptEx thunk 0x10136880
                                └─ FUN_1009f230   完成回调（打印 "NodeManager accept:%s"）
```

补充核对：

- MainLogic.dll 导入表含 listen / AcceptEx / GetAcceptExSockaddrs ✅（Teacher.exe 不含 AcceptEx）。
- 监听 backlog 立即数为 0x7FFFFFFF（push 0x7FFFFFFF）；全文件出现 3 次（VA 0x1008EE71、0x1009CCD7、0x100EC123），其中 0x1009CCD7 落在监听器函数 0x1009CBD0–0x1009D250 区间内 ✅。
- 接受侧是「完成一个再挂一个」的串行 AcceptEx，多连接可并存 ✅（「推断」：监听状态机本身不因反复 connect/close 而重置）。

---

## 3. 会话建立时序 ✅

1. AcceptEx(sListen, ..., dwReceiveDataLength = 0, ...) —— 汇编 0x100A0900: 6a 00（push 0）✅
2. ⇒ TCP 三次握手完成时接受即完成，完成回调节点登记；不等待、也不要求对端发送任何 9003 帧。
3. 登记后向该节点发送 cmd=0x56, f1=1（上线/欢迎）。

**含义**：协议上没有「应用层握手」这一关。任何完成 TCP 握手的连接都会进入节点表，与其后是否发送数据无关。

---

## 4. 节点表键 = 对端 IP（源端口被清零）✅

键由 WSAAddressToStringW 生成（FUN_1008a3a0，RVA 0x8A3A0），生成前显式把 sin_port 置 0：

```
0x1008A3EE: 33 c9                 xor  ecx, ecx
0x1008A3F0: 66 89 8d 7e ff ff ff  mov  word ptr [ebp-0x82], cx    ; sin_port = 0
0x1008A3F7: 8b 55 0c              mov  edx, [ebp+0x0c]
0x1008A3FA: 8b 02                 mov  eax, [edx]                 ; 只取 4 字节 sin_addr
```

| 结论 | 依据 |
|---|---|
| 键 = a.b.c.d:0 | sin_port 恒为 0、只取 sin_addr ✅ |
| 源端口不参与键 | 同一 IP 的任意源端口都命中同一条表项 ✅ |
| 目的端口不参与键 | 同一进程内按 NodeManager 实例隔离（见 §8），键内不含目的端口 ✅（「推断」） |

**含义**：「一个 IP 一个节点」的约束由键本身决定，属于设计选择而非偶发缺陷。

---

## 5. 同一 IP 二次接入 → 终止已有会话 ✅

```
0x1009F3AB: 0f b6 51 70        movzx edx, byte ptr [ecx+0x70]   ; 旧表项"在用"标志
0x1009F3AF: 85 d2              test  edx, edx
0x1009F3B1: 74 1b              je    +0x1b                    ; 未在使用 → 跳过断开
            6a 00 / 8d 45 d8 / 50 ...                         ; 参数 0
0x1009F3C9: e8 99 e9 ff ff     call  0x1009C1D0               ; 对"旧连接"强制断开
0x1009F3E3: 89 10              mov   [eax], edx               ; 表项指针被新连接覆盖
0x1009F403: e8 88 d2 ff ff     call  0x1009C690               ; 表项后续处理
0x1009F40D: 8b 4d 08 e8 c0 ca ff ff                          ; 对新连接发送 0x56/f1=1
0x1009F410: c7 45 c8 56 00 00 00  c7 45 cc 01 00 00 00        ; cmd=0x56, f1=1
```

强制断开函数 FUN_1009c1d0(conn, 0) 的动作顺序：cancel → 尽力发送 0x56/f1=0 → shutdown(SD_BOTH) → close → 在线计数 −1 → 该表项 +0x70 = 0 ✅

**时序**：新连接登记 → 旧连接被终止并置 +0x70=0 → 新连接取得表项并置 +0x70=1。

---

## 6. 会话控制帧 0x56 及其 f1 语义 ✅

| 方向 | cmd | f1 | 语义 | 证据 |
|---|---|---|---|---|
| S→C | 0x56 | 1 | 上线 / 欢迎 | 0x1009F410: c7 45 c8 56 00 00 00 + c7 45 cc 01 00 00 00 |
| S→C | 0x56 | 0 | 下线 / 告别（随后 shutdown） | 0x1009EAC2: c7 45 e0 56 00 00 00 + c7 45 e4 00 00 00 00 |

> `00_SYSTEM_ARCHITECTURE` 的教师端命令导出表已登记 `0x56 → FUN_1009ea90`，且该函数体内 `0x1009EAC2` 正是 `cmd=0x56/f1=0` 的构造点 ⇒ 该导出即「发送下线帧」的实现（与本文 §5 的断开路径一致）。本文补其 `f1` 语义（1 上线 / 0 下线）与调用条件。抓包实测命令表（`behaviorcontrol/02`、`pcap/01`）未见 0x56 帧，与「仅在上下线时发送」一致（「推断」）。告别帧为「尽力发送」——发送后立即 shutdown，对端可能收不到完整帧（见 §9 的路径判别）。

---

## 7. 保活与判死 ✅

| 项 | 值 | 证据 |
|---|---|---|
| SO_KEEPALIVE | 1 | 0x1009C752 区域设置 |
| SIO_KEEPALIVE_VALS | onoff=1, time=15000 ms, interval=5000 ms | 0x1009C722: 98 3a(15000) / 0x1009C729: 88 13(5000) / +0xE4=1；ioctl 码 0x98000004 |
| 应用层连接超时 | 无（accept → 读帧头链路无定时器） | 反汇编 ✅ |

⇒ 静默失效的连接约在 15–20 s 后被清理；该清理只作用于本连接，不波及同表其它节点 ✅。

---

## 8. 连接计数接纳与拒绝泵 ✅

- 接纳判定：cmp edx, [ecx+0xB0]（0x1009F520），条件 cur + 1 < max；max 来自 NodeManager +0xB0，构造时由 FUN_1009dac0 写入。
- 不满足条件 → FUN_1009e1e0（CheckConnectedCount 拒绝泵）：cur == max 时自循环重排队；cur < max 时重挂一个 accept。不清表、不终止已连接节点 ✅
- NodeManager 在本文件内有 3 个实例（字段 +0x30/+0x34/+0x38），按角色/消息分别创建 ✅（「推断」：三实例分工未逐一确认）
- 计数缺陷：cur++ 在比较之前无条件执行（0x1009F4ED–0x1009F508 → 0x1009F520），拒绝分支丢弃的连接对象从不减回 ⇒ 计数值随时间单调漂高 ✅
- 另存在全表清空函数 FUN_1009ed90（param=1 时不清表不通信），触发源未定位（见 §13）

**与「同 IP 踢人」的关系**：两者是独立机制。后者由 §4/§5 的键约束决定，与授权点数、与计数门限无关——即便 max 很大或无限制，同 IP 二次接入仍会终止旧会话。

---

## 9. 学生端对应的断连/重连行为 ✅

### 9.1 学生端不监听 9003

按 ws2_32 序号映射读导入表：

| 模块 | bind | listen | accept | 结论 |
|---|---|---|---|---|
| Student.exe | ✘ | ✘ | ✘ | 不监听 |
| StudentLogic.dll | ✔ | ✔ | ✔（含 AcceptEx） | TCP 服务端，端口来自配置键 |
| MMPC.exe | ✔ | ✘ | ✘ | UDP 9030 |
| LissHelper.exe | ✔ | ✘ | ✘ | UDP 8045 |

且四个模块中 9003 的 ASCII / UTF-16LE / imm32 0x23230000 全部零命中 ⇒ 学生端在本协议中是纯客户端，不存在 9003 自连接路径 ✅

### 9.2 应用层无心跳

无 heartbeat/keepalive 语义串；中文网络状态词（UTF-16LE/GBK/UTF-8 三种编码）零命中。保活走 SIO_KEEPALIVE_VALS（0x98000004，WSAIoctl @0x100346CA / 0x10037915）✅
⇒ 9003 上没有「周期性心跳帧」这一机制；客户端在线状态由连接存续决定。

### 9.3 两条断连路径，延迟相差约 2 s ✅

```
路径 A：收到 cmd = 0x56（优雅告别）
  0x1007621A  83 bd e8 1a fc ff 56   cmp dword [ebp-0x3e518], 0x56   ; 全文件唯一
  → 日志 "disconnted" → 状态清零
  0x10076346  68 b8 0b 00 00         push 0xBB8 (3000)
              ff 15 a4 40 23 10      call [0x102340a4]  (Sleep)
  → 约 3 s 后恢复

路径 B：原始 EOF / RST（未收到 0x56）
  → 日志 "[%d]disconnect" → Asio 回调立即 connect
  → 约 1 s 后恢复
```

另确认 0x10076E12: cmp dword[ebp-0x3e518], 0x59（0x59 = 教师缩略图请求，f1 为边长；全文件唯一）⇒ 学生端收到后按 f1 生成 JPEG 回 0x2b；官方自身不主动发应用层心跳。

### 9.4 路径判别（现场）

§6 的告别帧是「尽力发送后立刻 shutdown」，对端可能只看到 FIN/RST 而非完整 0x56 帧。
现场观测到的恢复时长约 1–2 s，与路径 B 一致 ⇒ 该场景下学生端走的是 EOF/RST 分支 ✅（「推断」：未附 9003 抓包；区分方法见 §11）

---

## 10. 可观测后果

在「某终端已与教师端建立 9003 会话」的前提下，若同一 IP 再向教师端 9003 发起一条 TCP 连接（无论是否发送数据）：

| 观测点 | 现象 |
|---|---|
| 该终端界面 | 提示连接断开（「掉线」） |
| 恢复时间 | 约 1–2 s 自动重连并重新注册（「现场观测」；与 §9.3 路径 B 一致） |
| 教师端节点表 | 该 IP 表项先被新连接覆盖、随后随新连接 EOF 清空，最终 +0x70=0 |
| 同网段其它终端 | 不受影响——冲突键只涉及发起第二条连接的源 IP ✅ |
| 重复性 | 每建立一条这样的额外连接，对应 IP 上至多发生一次终止；随后表项已 +0x70=0，不会再触发踢除 ✅ |

**边界**：若从一台本身没有 9003 会话的主机发起同类连接，只会在教师端留下一条瞬时表项，不终止任何既有会话 ✅。若某台主机的 9003 恰好也有监听方，则该连接会命中监听方自身的节点表（现象取决于该实现）。

---

## 11. 验证方法与判据

| # | 手段 | 期望 |
|---|---|---|
| V1 | 教师机抓 tcp.port==9003 | 看到「来自某 IP 的一条连接、零字节、随后被服务端关闭」，且同一时刻该 IP 的原有长连接收到 0x56/f1=0 或直接 FIN/RST |
| V2 | 教师端日志 | 出现 NodeManager accept:%s（同一 IP 两次 accept）与 NodeManager m_nCurConnectsOnline:%d, max:%d 计数变化 |
| V3 | 学生端日志 | 路径 A 出现 disconnted（恢复≈3 s）；路径 B 出现 [%d]disconnect（恢复≈1 s）——可据此判定告别帧是否送达 |
| V4 | 对照实验 | 对同一网段其它 IP 发起同类连接（该 IP 无 9003 监听）→ 无任何会话被终止 |

---

## 12. 与既有报告的衔接

| 既有内容 | 本文关系 |
|---|---|
| 99_CONCLUSION §3 端口表「TCP 9003 监听方 = 教师端 MainLogic.dll」 | 一致；本文补服务端逐函数取证 |
| 99_CONCLUSION §7-A.8「教师端 MainLogic.dll 的 listen 9003 现场未逐函数取证」 | 本文闭合该项（§2 监听/接受链、§3 接受时机） |
| 99_CONCLUSION §7-A.8「业务层是否校验 context/callSign」 | 本文未涉及，仍待抓包 |
| behaviorcontrol/01 §9（学生端 9003 客户端侧） | 本文 §9 为其服务端对侧补充 |
| impersonation/01（9003 帧格式与零认证） | 帧格式一致；本文新增 0x56 会话控制帧语义 |
| `00_SYSTEM_ARCHITECTURE` 教师端命令表（`0x56 → FUN_1009ea90`） | 一致；本文补 `f1` 语义、调用条件与对端处理 |
| 连接数上限 patch 相关分析（maxconnect 主题） | 本文 §8 说明其与「同 IP 踢人」为独立机制，不可互相替代 |

---

## 13. 残余未知

1. 全表清空函数 FUN_1009ed90（RVA 0x9ED90，param=1）的触发源未定位；若被触发会导致全部节点同时断开，与「单个 IP 受影响」的现象不同。
2. §9.4 的路径判别未附抓包：本场景恢复时长（1–2 s）指向 EOF/RST 分支，但告别帧是否被对端完整接收需 V1/V3 实测确认。
3. NodeManager 3 个实例各自的角色分工（教师/学生/考试等）未逐一确认。
4. MainLogic.dll 未导入 WSAStartup（套接字初始化归属其它模块，具体调用点未追）；不影响本文结论。
5. 同 IP 覆盖时「旧连接 +0x70 已为 0」边缘情形下是否仍发告别帧，未逐指令确认。
6. 学生端 CLSID_NetworkListManager + Advise 的连通性事件（network is down → Net no → 键鼠锁 → Net ok）亦可在 1–2 s 量级产生网络状态抖动；本文结论不依赖该机制，但两者在无抓包条件下存在现象层重叠，需 V1/V3 区分。
