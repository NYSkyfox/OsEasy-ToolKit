# 学生端「掉线 1–2 秒又自动恢复」静态逆向报告

- 目标样本目录：`/opt/dockers/ghidra/ghidra/samples/os-easy/`（只读，未改动任何字节）
- 分析对象与产物身份（SHA-256 实测）：

| 模块 | 字节数 | SHA-256（前 8 / 后 8） | ImageBase | .text (VA) |
|---|---|---|---|---|
| Student.exe | 2161152 | b97a03a0 / 3939450 | 0x400000 | 0x401000–0x572600 |
| StudentLogic.dll | 2887680 | 468ddbe8 / 324c1700 | 0x10000000 | 0x10001000–0x1023316C |
| MMPC.exe | 551424 | 2588ef27 / 0e7ee5437d | 0x400000 | 0x401000–0x467FBC |
| LissHelper.exe | 185856 | f8e50429 / 4b94cbb7df2 | 0x400000 | 0x401000–0x4216BC |
| MmcImplBase.dll | 150016 | 1745e794 / 62595e366 | 0x10000000 | 0x10001000–0x1001C80C |

- 工具：**纯静态**——自写 PE 解析器（python3，解析节表/导入表/IAT/导出表）、`strings -a / -e l`、`objdump -Mintel -d --no-show-raw-insn`、自写「文件偏移↔RVA↔VA」换算 + 「地址→指令」索引（把 32 位立即数与字符串引用精确回判到指令边界）。**未使用任何 REA 工具**，未执行样本。
- 证据分级：**[观测]** = 字节/反汇编/导入表/配置文件直证；**[推断]** = 由观测推出（附推理链）；**[未验证]** = 需现场上机或抓包确认。
- 方法论提醒：所有「端口立即数」结论都做过**指令边界校验**。原始字节搜索会大量假阳性——例如 MMPC.exe 文件偏移 0x3D671 处确实存在小端 `2B 23 00 00`（=9003），但它落在 `0x43E270: call 0x4405A0` 的 rel32 字段内部，**不是** 9003 的引用。[观测]

---

## 0. 结论速览

1. **学生端不监听 9003。** 四个模块都没有把 9003 当常量：全 173 个文件的 ASCII `9003`、UTF-16LE `9003`、imm32 `0x232B` 全部零命中（唯一 0x232B 命中即上述 rel32 假阳性）。9003 是**教师端**监听端口（教师端报告已证监听在 MainLogic.dll，端口取自 `skin/core.conf` 的 `/ConnectPort/9003/`），学生端是它的 **TCP 客户端**。
   - 因此「扫描时自己探测自己的 9003 形成自连接」**不成立**（学生机 9003 无人 listen，TCP connect 只会拿到 RST）。
   - 但同一机制换方向成立：扫描器从学生机 IP 发出的零字节 TCP connect 若打到**教师在 9003 的监听**，教师端会以「对端 IP（端口强制清零）」为键登记新节点并**踢掉该 IP 的旧连接**。这是与现象最吻合的触发链（§9.2 路径 A）。
2. **不存在应用层心跳定时器。** 无 heartbeat/心跳/keepalive（除 boost.beast 的 WebSocket 字面量 `keep-alive`）/超时判定类网络语义串；中文网络状态词（心跳/超时/断开/掉线/离线/重连/在线/连接）在 UTF-16LE、GBK、UTF-8 三种编码下**全部零命中**。保活靠 **TCP keepalive（SIO_KEEPALIVE_VALS）** + **事件驱动**。
3. **1–2 秒恢复更符合「会话被打断后立即重连」**，不是「心跳超时后重连」。关键常量见 §3：网络重连路径上**没有**固定间隔 Sleep/定时器；学生端反而在 `cmd==0x56` 优雅告别帧路径上有 **Sleep(3000)**（与 1–2 秒不符）。
4. **单连接状态机：存在。** 9003 会话是 StudentLogic 里一个大对象上的**单一成员**（栈帧 `sub esp,0x3E518` 量级），在线判定经虚调用 0x1007F720（vtable+0x30），日志统一带单一 `[%d]` id；无「服务器 IP → 连接」映射表或多连接池。
5. **无端口扫描/异常流量检测。** 全库无 scan/attack/intrusion/defend/限速阈值类产品文案；唯一带 scan 的产品串是配置项 `ChannleScanPort`。

---

## 1. Q1：学生端监听哪些端口？

### 1.1 导入表直读（按序号导入，需先做序号映射）

ws2_32 稳定序号：`#1=accept #2=bind #3=closesocket #4=connect #13=listen #23=socket #111=WSAGetLastError #115=WSAStartup #116=WSACleanup`。

| 模块 | socket | bind | listen | accept | connect | sendto |
|---|---|---|---|---|---|---|
| Student.exe | 有 | **无** | **无** | 无 | **无** | 有 |
| StudentLogic.dll | 有 | 有 | 有 | 有(+AcceptEx) | 有 | 有 |
| MMPC.exe | 有 | 有 | **无** | 无 | **无** | 有 |
| LissHelper.exe | 有 | 有 | **无** | 无 | **无** | 有 |
| MmcImplBase.dll | 有 | 有 | 有 | 无 | 有 | 有 |

[观测：导入表解析]

推论：Student.exe 只有 `socket+sendto`，**不 bind / 不 listen / 不 connect** → 纯 UDP 发送的 UI 宿主。MMPC/LissHelper 有 bind 但**无 listen** → bind 的是 **UDP**（UDP 收包无需 listen）。只有 StudentLogic.dll 与 MmcImplBase.dll 同时具备 bind+listen(+accept) 与 connect → 才是 TCP 服务端/客户端所在。

### 1.2 IAT 槽位（供调试器核验）

StudentLogic.dll（基址 0x10000000）：

    bind        IAT = 0x10234734      listen      IAT = 0x10234700
    accept      IAT = 0x10234714      connect     IAT = 0x10234710
    WSASocketW  IAT = 0x102346E0      socket      IAT = 0x102346E4
    setsockopt  IAT = 0x102346E8      select      IAT = 0x102346EC
    WSAIoctl    IAT = 0x102346F4      WSARecvFrom IAT = 0x102346C4
    sendto      IAT = 0x102346C0      Sleep       IAT = 0x102340A4
    SetTimer    IAT = 0x1023463C      KillTimer   IAT = 0x10234640

MMPC.exe：bind=0x468534, WSASocketW=0x468504, socket=0x468508, WSASendTo=0x46850C, WSASend=0x468510, WSARecvFrom=0x468514, setsockopt=0x46852C, htons=0x468530
LissHelper.exe：bind=0x4222A8, htons=0x42229C, WSASocketW=0x4222BC, WSARecvFrom=0x4222B4, WSASendTo=0x4222C4
Student.exe：socket=0x574808, sendto=0x574820, htons=0x574828, inet_addr=0x574824
MmcImplBase.dll：socket=0x1001D224, bind=0x1001D24C, listen=0x1001D250, connect=0x1001D240, send=0x1001D22C, sendto=0x1001D234, recv=0x1001D248, recvfrom=0x1001D23C

### 1.3 bind / listen / accept / connect 的真实调用点

StudentLogic.dll（`call DWORD PTR ds:[IAT]`）：

    bind    : 0x1001BC0E 0x1001C15C 0x1002F67D 0x1002F747 0x100312AF
              0x1007F05D 0x1007F157 0x1008EAEF 0x1008EDF8  (+ 蹦床 0x101F6A81)
    listen  : 0x1003823F
    accept  : 0x10031274
    connect : 0x100312CF     (封装入口 0x100312C0，全库唯一调用者 0x10036B15)
    setsockopt: 0x1000EB07 0x1001BC92 0x1002F627 0x1002F70B 0x10034662
                0x1003A399 0x1007F0D6 0x1007F1D0

[观测]

listen 调用点直接显示它是 **boost.asio 的通用 socket_ops 封装**，不是业务代码：

    10038216: cmp  DWORD PTR [ebp+0x8],0xffffffff
    1003821C: push 0x2719                  ; 10009 = WSAEBADF，asio 错误码常量
    1003822E: call 0x10022370              ; asio 错误处理
    1003823E: push edx                     ; s
    1003823F: call DWORD PTR ds:0x10234700 ; listen(s, backlog, err)

accept(0x10031274)/connect(0x100312CF)/bind 多处同理，均为参数原样透传的薄封装。**端口不在这些点，而在调用者，且来自配置。**

MmcImplBase.dll 是手写 C 风格，单函数内全分支：
`socket 0x1000447F → connect 0x100044AF → bind 0x100044CF → listen 0x100044EA → send 0x10004514 → sendto 0x1000453E → recv 0x10004564 → recvfrom 0x1000458E → setsockopt 0x100045B9`。
→ 该 DLL 是「既可当服务端又可当客户端」的通信基类（Student.exe 与 StudentLogic.dll 都导入其 `OE_Ev*/OE_Sleep` 系列）。

### 1.4 端口的真实来源：配置，不是硬编码

StudentLogic.dll 的端口/通道配置键（std::string 比较字面量）：

| 字符串 | VA | 含义 |
|---|---|---|
| SharedDeskTopAppBindPort | 0x1023A818 | 共享桌面 App 绑定端口 |
| VdiChannelServerPort | 0x23317C | VDI 通道服务端口 |
| ChannelRegisterServer | 0x2331F8 / 0x237870 / 0x237934 | 通道注册服务器 |
| ChannleScanPort（原文拼写） | 0x233FB4（引用 0x1001BBAE）/ 0x23440C（引用 0x1001C102） | 通道扫描端口 |
| controler_port / verityPort | 0x23C848 / 0x23C83C | 控制端口 / 校验端口 |
| channel=%d | 0x233140 | 通道号→端口 |
| http://%s:%d/channel_match | 0x23314C | libcurl 访问通道注册服务器 |

[观测]

**9030 / 8045 在学生端是「发送目标」，不是「监听端口」。** 两族代码形态一致（`push <port>; sub esp,0x18; mov ecx,esp; ...`，0x18=24 字节 sockaddr_in 预留），集中在 0x10082xxx–0x10083xxx：

    端口 9030 (push 0x2346)：0x1007BEF2 0x1007D5C2 0x10082B58 0x100832A4
                            0x100833D0 0x10083658 0x10083CA4
    端口 8045 (push 0x1F6D)：0x10073352 0x10082C32 0x10083155 0x10083558
                            0x1008381B 0x10083A1B

Student.exe 同形态，端口 9030：0x4A3864 0x4A3A24 0x4A3AB9 0x4A3BC0 0x4A3CA8 0x4BB5F8
MMPC.exe 两处：

    0x42639F: push 0x2346 ; 紧接 push 0x469530 ("127.0.0.1") ; 随后 push 0x46953C ("Notify Service Stop") 写日志
    0x43526D: push 0x2346 ; 把 endpoint 写入对象 +0x4/+0x20/+0x3C/+0x88/+0xB8

[观测]

### 1.5 MMPC / LissHelper 的 bind 端口

- **MMPC.exe**：bind 唯一调用点 0x4304FF（封装入口 0x4304F0，纯透传）。配合 `sample/log.txt` 可确认它是 UDP 命令总线接收方：
  - `bind success!`（15 次）
  - `receive type:regedit-broadcast` / `npd-auto` / `daemon` / `set-teaAndStu-ip` / `start-multiclient` / `quit` / `idv-terminal-mac` / `kill-student` / `multi-config`
  - `teaIp:%s,stuIp:%s`、`start multiclient:...MultiClient.exe %s %s`
  [观测：log.txt + 反汇编]
- **LissHelper.exe**：bind 唯一调用点 0x40FE13（封装入口 0x40FDD0）。8045 构造**明确经 htons**：

      409BDB: mov  esi,0x17            ; 23 = AF_INET6（不是长度）
      409BE6: push 0x1F6D              ; 8045
      409BF7: mov  WORD PTR [eax+0x4],si   ; sin6_family = AF_INET6
      409BFB: call DWORD PTR ds:0x42229C   ; htons(8045)
      409C07: mov  WORD PTR [edx+0x6],ax   ; sin6_port = htons(8045)
      409E33: call 0x40FDD0 (bind)

  [观测]

### 1.6 Q1 答案

| 组件 | 监听 | 端口 | 依据 |
|---|---|---|---|
| Student.exe | **不监听** | — | 导入表无 bind/listen/accept/connect；仅 UDP sendto |
| StudentLogic.dll | TCP 服务端 + UDP | **全部来自配置**（SharedDeskTopAppBindPort / VdiChannelServerPort / ChannleScanPort / controler_port） | bind/listen/accept 全是 asio 封装；无端口立即数 |
| MMPC.exe | **UDP** | **9030** | bind 0x4304FF + `push 0x2346` + log.txt |
| LissHelper.exe | **UDP** | **8045** | `htons(8045)` + bind 0x40FE13 |
| MmcImplBase.dll | TCP+UDP 基类 | 调用者参数 | 单函数全分支 |

> **9003 归属教师端；学生端不监听 9003，也无任何 9003 常量 →「扫描器探测学生机自己 9003 造成自连接」排除。**

---

## 2. Q2：心跳间隔与超时

### 2.1 字符串层面：无心跳语义

- `heartbeat/heart/beat/keepalive/alive/timeout/offline/disconnect/reconnect` 在四个模块内：`alive` 仅命中 boost.beast 的 WebSocket `keep-alive`(0x23E71C)；`timeout` 命中均为第三方库文案，含 beast 的 `The socket was closed due to a timeout`(0x23F5FC，通用 WebSocket 文案，非 9003 会话超时)。
- **中文网络状态词零命中**：对 `心跳/超时/断开/掉线/离线/重连/恢复/在线/连接` 在 UTF-16LE、GBK、UTF-8 三种编码下逐字节搜索四个二进制，**全部零命中**；而同文件内 `语音连麦` 等中文串能正常检出，证明搜索方法有效。[观测]

### 2.2 定时器：只有 1s/2s/3s/5s/10ms 五档

StudentLogic.dll 的 SetTimer 全部 17 处形态统一：
`push 0x1008D760 (lpTimerFunc) ; push <elapse> ; push <id> ; push 0 ; call SetTimer`

| 调用点 | id | elapse | 含义 |
|---|---|---|---|
| 0x10074201 | 3 | 1000 ms | |
| 0x10074245 | 3 | 1000 ms | |
| 0x100742E6 | 4 | 1000 ms | |
| 0x10074339 | 3 | 1000 ms | |
| 0x1007436E | 6 | **3000 ms** | |
| 0x10076A30 | 5 | **2000 ms** | |
| 0x10076AEB | 2 | **5000 ms** | 语义未完全落实 |
| 0x100782FE | 1 | 1000 ms | |
| 0x100802AB | 1 | 10 ms | |
| 0x100805A7 | 7 | 1000 ms | |
| 0x10080604 | 0x10 | 10 ms | |
| 0x10080661 | 0x1B | 10 ms | |
| 0x10085AD7 | 3 | 1000 ms | |
| 0x10085B12 | 6 | 3000 ms | |
| 0x10085C05 | 5 | 2000 ms | |
| 0x1008D2DD | 1 | 10 ms | |

Student.exe 另有 28 处（UI 用），如 `0x40C85B: push 0xBB8 / push 1`（id=1, 3000 ms）。

**分发器**：`lpTimerFunc = 0x1008D760` 只把 wParam（timer id）转发给 `ds:0x102A8688` 对象的方法 0x10083D20：

    1008D763: cmp DWORD PTR ds:0x102A8688,0x0
    1008D76C: mov eax,DWORD PTR [ebp+0x10]   ; wParam = timer id
    1008D776: call 0x10083D20

0x10083D20 用**对象里保存的 id 字段**分发：+0x3D8 / +0x3E0 / +0x3E8 / +0x3EC / +0x3F0 / +0x3F4；触发后自杀：

    10083D62: mov ecx,[eax+0x3D8]
    10083DD2: mov edx,[ecx+0x3F4]
    10083FA6: mov edx,[ecx+0x3F0]
    10084489: mov ecx,[eax+0x3E0]        ; 与 wParam 比较
    10084596: mov DWORD PTR [eax+0x3E0],0xffffffff  ; KillTimer 后置 -1

[观测]

### 2.3 已确证语义的 1 秒定时器 = 通道/重定向配置刷新（不是心跳）

处理分支 0x10084483 起：调 0x10088E30 判定 → 0x10089CF0 或 0x10089560 → `KillTimer(0,[obj+0x3E0]); [obj+0x3E0]=-1`，日志串依次：

    0x10239234 'TemplateShare'      0x10239244 'RemoteIp'
    0x10239250 'channel'            0x10239258 'default'
    0x10239260 'ConfigRemoteIp'     0x10239270 'ChannelRegisterServer'

与另一处 `timerIdCheckRedirection start`(0x2379C4) 语义吻合。[观测]

同族装配函数（0x100741xx–0x100743xx）按 JSON 配置 `VirtualMachineType`（local/kvm/none/vdi，串 0x1023A848/50/54/74）与 `SharedDeskTopAppBindPort`(0x1023A818) 决定挂哪些定时器，状态写 `obj+0x6C`（0/1/2）。

### 2.4 真正维持连接：TCP keepalive

- StudentLogic.dll 中 `0x98000004`（SIO_KEEPALIVE_VALS）出现 1 次；WSAIoctl 真实调用 2 处（0x100346CA、0x10037915）。
- 教师端侧对称存在 setsockopt(SO_KEEPALIVE) + WSAIoctl(SIO_KEEPALIVE_VALS)。[观测]

**Q2 答案**：不存在应用层心跳间隔。保活靠 **TCP keepalive**（周期由运行时写入的 tv_sec/tv_msec 结构决定，静态不可见），业务层靠**事件**而非超时轮询。定时器仅 1/2/3/5 秒与 10 ms 五档，已确证的 1 秒档是**配置/通道刷新**。

---

## 3. Q3：重连回退时间

### 3.1 网络重连路径上没有固定延迟

学生端 Sleep 全部立即数（18 处调用逐点提取）：

| 调用点 | 立即数 | 语境 |
|---|---|---|
| 0x1007634B | **3000** | **cmd==0x56 告别帧分支内**（§5） |
| 0x1003CA36 | 2000 | 未定位网络语义 |
| 0x10080066 | 10 | 输入钩子消息泵轮询 |
| 0x1008208D | 10 | 同族 |
| 0x1007DE13 | 5 | 未定位 |
| 0x100819BC | 1 | **消息泵让出**（非重连） |
| 0x101FAD44 | 0 | YieldProcessor 风格 |

其余 11 处为变量/库函数。

**易误判点澄清**：`Sleep(1)` 所在函数是**键鼠钩子消息泵**，与重连无关：

    10081978: SetWindowsHookExW (IAT 0x10234660)
    10081983: loop { PeekMessageA(0x10234610) → TranslateMessage(0x10234608)
                     → DispatchMessageW(0x1023460C) ; else Sleep(1) }   ; 0x100819BC
    100819CB: UnhookWindowsHookEx(0x1023462C)

[观测：IAT 身份逐项核对]

### 3.2 重连是事件驱动、立即发起

- `connect()` 的唯一封装入口 0x100312C0 全库只有 1 个调用者：0x10036B15。
- 连接对象状态日志是**回调式**：0x100743C0(bool) 在 0x1006E0EC 被调用（0 → `[%d]disconnect`；1 → `[%d]connected succeed`）。「I/O 失败 → 回调 → 打日志 → 重建」是异步事件链，中间无 Sleep。
- 全库无 reconnect/retry/backoff/attempt/指数退避表。

[观测]

### 3.3 唯一的 3 秒等待只在 0x56 路径

见 §5：收到 `cmd=0x56/c1=0` 后清理状态 → **Sleep(0xBB8)=3000 ms** → 调 0x10089720。该路径恢复 ≥3 秒，与观测的 1–2 秒**不符**。

**Q3 答案**：重连是**立即重试**（事件驱动、无固定间隔），不是「定时器 1 秒后」。产品里确有 3 秒等待，但它属于「收到教师端踢人帧后的优雅下线」，不是通用重连回退。1–2 秒对应的是**原始 socket 错误路径**（无 Sleep），耗时主要是 connect 往返 + asio 完成队列调度。

---

## 4. Q4：是否存在单连接状态机 —— 存在

1. **对象布局**：cmd 分发函数栈帧达 `sub esp,0x3E518` 量级（0x1007621A 用 [ebp-0x3E518] 取 cmd），全部状态从同一 this（[ebp-0x3E514]）派生：+0x1F8 / +0x204 / +0x228 / +0x260 / +0x269 / +0x2BC / +0x2F4 / +0x2FB / +0x2FC / +0x328 / +0x334 / +0x3E0 / +0x3E4 / +0x3E8 / +0x3EC。
2. **在线判定是单一虚调用**：

       1007F720: lea ecx,[ebp-0x8]            ; WORD 出参
       1007F73A: mov eax,[edx]                ; vtable
       1007F744: mov ecx,[eax+0x30]           ; vtable+0x30 = IsConnected 型
       1007F747: call ecx
       1007F74C: cmp DWORD PTR [ebp-0x14],0x0 ; 返回 <0 → 未连接
       1007F756: cmp edx,0xffffffff           ; 出参 == -1 → true

   **没有「按服务器 IP 查表」的代码，也没有连接数组/链表遍历。**
3. **单 id 日志**：`[%d]disconnect`(0x1023E92C) / `[%d]connected succeed`(0x1023E93C) / `[%d]try to connect:%d`(0x1023E9AC) / `[%d] socket null` / `[%d] write fail %s` / `[%d] io stop:%s` / `[%d]DealSendLogic failed %s` / `[%d] EnableClient failed:%s`。
4. **重建痕迹**：`close failed:%s`、`Socket bind func error :%d`、`socket INVALID_SOCKET`、`StudentLogic::CloseOnlineFunc`(0x238B94)，均属「先拆旧、再建新」的单一对象生命周期。
5. 教师端以「对端 IP」为键、同 IP 新连接强制断开旧的并发 0x56（教师端报告）；学生端只要单连接，就与「被踢→立即重连」完全自洽。

[观测]

---

## 5. Q5：收到 RST/FIN（或教师 0x56）后的行为 —— 两条路径，延迟差别很大

### 路径 A：收到 cmd == 0x56（踢人前的告别帧）→ 清理 + **Sleep(3000)** + 恢复

    1007621A: cmp DWORD PTR [ebp-0x3E518],0x56     ; 收到的 cmd
    10076221: jne 0x100764AE
    10076227: cmp DWORD PTR [ebp-0x3E50C],0x0      ; f1 == 0 ?
    1007622E: jne 0x1007639B
    1007623F: push 0x1023AD74                      ; 'disconnted'（原文拼写错误）
    10076280: add ecx,0x228  / call 0x1008C6E0
    10076291: add ecx,0x204  / call 0x1008C6E0
    1007629E: call 0x10082EA0(8)                   ; 状态 = 8
    100762B5: add ecx,0x260  / call 0x1008C670
    100762C6: add ecx,0x269  / call 0x1008C6A0
    100762D3: call 0x10082CC0(1)
    100762DE: call 0x10073D80
    100762EF: add ecx,0x328  / call 0x1008C770
    100762FA: mov BYTE PTR [eax+0x334],0x0
    10076307: cmp DWORD PTR [ecx+0x3E4],0xffffffff ; 待处理定时器?
    1007631F: call KillTimer(0,[obj+0x3E4]) ; [obj+0x3E4] = -1
    10076341: add ecx,0x1F8  / call 0x1008C8D0
    10076346: push 0xBB8                           ; <<< 3000 ms
    1007634B: call Sleep                           ; <<< 睡 3 秒
    10076353: push 0x3 / call 0x10012F70
    10076360: call 0x10089720                      ; 恢复/重启（两分支共用）

[观测]

### 路径 B：socket 层 EOF / RST / 写失败 → `[%d]disconnect` → 立即异步重连

无 Sleep 参与，由 asio 完成回调驱动（§3.2）。该路径同时触发网络状态上报（§6），把界面切成「离线 + 锁键盘」——就是用户看到的「掉线」。

### 观测的 1–2 秒对应哪条

    路径A（0x56）   : 清理 + Sleep(3000) + 恢复   → 约 3 秒，偏慢
    路径B（EOF/RST）: 回调 + 立即 connect + 握手  → 约 1 秒量级，与观测吻合

**Q5 答案**：**不是等定时器/心跳周期，而是立即重连**；但若先收到 0x56 帧，会被那条 `Sleep(3000)` 拖成约 3 秒。观测 1–2 秒更像「没收到 0x56、直接吃到 EOF/RST」。**现场抓包看有无 cmd=0x56 下行即可定论。** [未验证]

---

## 6. 掉线的「外观」：Net no / NetworkBroken / 锁键盘

    10080345: call 0x1007F720(obj+0x2BC)     ; IsConnected 型判定
    1008034F: jne 0x10080511                  ; 连上 → "Net ok"
    100803A6: push 0x102398EC  ("Net no")
    100803F3: push 0x102398FC  ("NetworkBroken") → call 0x1007D230
    1008040F: add ecx,0x21C / call 0x1008AC40
    10080427: push 0x1023990C  ("bLockKeyborad:%d")
    1008046F: mov BYTE PTR [ecx+0x2FB],0x1    ; 标记已锁
    10080511: push 0x10239930  ("Net ok")

配套：`IsConnected..` 0x102398D4、`Net no` 0x102398EC、`NetworkBroken` 0x102398FC、`bLockKeyborad:%d` 0x1023990C、`Net ok` 0x10239930；策略与持久化：`bLockAfterNetWorkBroken:%d` 0x1023A6E4（引用 0x100828F4）、`NetworkBroken` 0x1023A708（引用 0x1008297A）、`NetWorkBroken.json` 0x102395F4 / `Load NetWorkBroken.json` / `... isExist true/false`、`lockedAfterNetBroken` 0x23C3C4、`Set Lock machine After Network broken` 0x23A0D8、`network is ok` 0x238C80 / `network is down` 0x238CCC、`StudentLogic::CloseOnlineFunc` 0x238B94。[观测]

→ 一旦判定未连接，按策略 `bLockAfterNetWorkBroken` 锁键盘/静音屏（`bSilenceScreen`），恢复后解锁：肉眼即「掉线一下又好了」。

### 另一条可能的「自伤」通道：Windows 网络状态 COM

    CLSID_NetworkListManager:%s            0x23CC5C
    pNetworkListManager->QueryInterface:%s 0x23CC78
    pCPContainer->FindConnectionPoint:%s   0x23CCA0
    pConnectPoint->Advise:%s               0x23CCC8   ; 订阅连通性事件
    类型 .?AUINetworkListManagerEvents@@    0x28F628

[观测]

→ 若扫描的大流量突发让 NLM 判连通性变化，学生端可能**自己**切成 `network is down` → `Net no` → `NetworkBroken` → 锁键盘，随后 NLM 恢复 → `Net ok`。NLM 重评估通常就是 1–2 秒量级，与观测**同样吻合且不需教师端参与**。

---

## 7. Q6：MMPC / LissHelper 对扫描包的处理痕迹

### 7.1 两个组件共用同一套 type 词表

StudentLogic.dll（0x23D2EC–0x23D468）与 LissHelper.exe（0x216EC–0x217E0）各有一份**完全相同**的表：

    npd-auto   assist   desktop   set-teaAndStu-ip   teaIp / stuIp
    start-multiclient   set-time / time   send-broadcast-type / broadcasttype
    start / start-lissNet / filepath    desktop-type   terminal-mac
    can-broadcast   support-use-device-control
    networktraffic   network   device   process
    check-liss-sdk   stop-device-control
    stopnetworktraffic   stopnetwork   stopdevice   stopprocess

LissHelper 另有 `[LissHelper] type:%s`(0x21BB8)、`[SupportUseDeviceControl] process:%d device:%d network:%d traffic%d`(0x21A68)、`[StopDeviceControl] %d:%d:%d:%d`、`[SendKeywordFilepath] Filepath:%s`；MMPC 有 `[MMPCSendBroadcastType] type:%s start:%d`(0x695C4)。

**扫描器发的 `{"type":"desktop-type"}` 与 `{"type":"check-liss-sdk"}` 正是产品自己的合法命令字**，不属于未知/畸形输入。

### 7.2 check-liss-sdk 的实际处理（LissHelper）

    40C361: push 0xE                       ; strlen("check-liss-sdk") = 14
    40C363: push 0x422B90                  ; "check-liss-sdk"（文件偏移 0x21790）
    40C375: call 0x406C60                  ; 长度 + 内容比较
    40C37D: test al,al / je 0x40C3A7       ; 不匹配 → 比下一个 type
    40C381: call 0x4113B0                  ; 探测 LISS SDK 状态
    40C388: mov edx,0x422BF8               ; "failed"
    40C38D: mov ecx,0x422BF0               ; "success"
    40C392: cmove ecx,edx                  ; 依结果选应答
    40C395: push ecx / call 0x408F20       ; 组包回发

[观测] → 正常回 `success`/`failed`，是产品设计内的探测应答，不是异常处理。

### 7.3 desktop-type

- StudentLogic.dll：`desktop-type` VA 0x1023EDA4（在 type 表内），对应日志 `Get desktop:%s`(0x2379A4)，紧邻 `IpProto`、`start multiclient`。
- MMPC.exe：`desktop-type` 文件 0x6AD30 → VA 0x4AB930，同样在自己的分发表内。

### 7.4 有无 unknown / type error / 参数校验失败日志？

**没有。** 全库 `unknown|invalid|illegal|type error|bad type|not support|unsupport` 的命中全来自第三方库（boost.json 的 invalid escape、beast 的 invalid status-code、WebSocket 握手校验）与 `Unknown exception/Unknown error`；与 UDP type 分发相关的只有通用 JSON 键 `unknown`(0x23C1B8)。**无任何「未知命令/类型错误/参数校验失败」的产品级文案。**

### 7.5 有无 scan / attack / 防御 / 入侵 字样？

**没有。** `scan|flood|attack|intru|malform|defend|abnormal|suspicious|too many|frequen|rate limit` 的命中只有：`GdipCreateBitmapFromScan0`(GDI+)、`.?AV?$intrusive_ref_counter...`(boost.smart_ptr)、`too many codes / too many log attribute names / too many symbols`(第三方库)、`Too Many Requests`(HTTP 文案)。唯一带 scan 的产品串是配置键 `ChannleScanPort`(0x233FB4/0x23440C)，语义为「发现教师侧通道的扫描端口」，与被扫描防御无关。

[观测]

**Q6 答案**：MMPC/LissHelper 把扫描包当**合法协议命令**处理并正常应答；**不存在** unknown-type 分支、参数校验失败日志，也**不存在** scan/attack/防御/入侵 字样。

---

## 8. Q7：是否存在端口扫描 / 异常流量检测？

**字符串面：没有迹象。**

- 无「同源大量连接」「限速」「阈值」「封禁」「黑名单」类文案；
- 无计数器/统计字段的可读线索（`m_nCurConnectsOnline` 这类命名只出现在**教师端 MainLogic.dll**，学生端无对应物）；
- 唯一带数字阈值的判定在输入钩子里：`cmp eax,0x2710`（10000 ms，0x10080037）→ 空闲 10 秒后合成一次 `keybd_event(VK_ESCAPE)` 按下/抬起（0x10080046 / 0x10080054），与网络无关。

[观测]

**限定**：字符串零命中**不能**证明绝对不存在（可能用纯数值常量且无文案）。但「无文案 + 无计数表结构 + 无阈值常量簇」三点合起来，**静态证据不支持学生端存在扫描/异常流量检测**。

---

## 9. 综合判定

### 9.1 明确回答

**「1–2 秒恢复」更符合「会话被打断后立即重连」，而不是「心跳超时后重连」。**

1. **不存在心跳间隔常量**：无 heartbeat/心跳语义串；定时器只有 1/2/3/5 秒与 10 ms 五档，已确证的 1 秒档是**配置/通道刷新**（日志 TemplateShare/RemoteIp/channel/ConfigRemoteIp/ChannelRegisterServer）。[观测]
2. **不存在「心跳超时」判定**：存活性判定只有 IsConnected 型虚调用（vtable+0x30，0x1007F720）与 TCP keepalive；没有「N 周期未收到→判离线」的计数器。[观测]
3. **重连无固定间隔**：connect() 封装全库仅 1 个调用者（0x10036B15），由 I/O 完成回调驱动 → 立即重连。[观测]
4. **存在方向相反的 3 秒**：收到 `cmd=0x56` 时反而 `Sleep(3000)`（0x1007634B）；观测 1–2 秒说明现场大概率没走 0x56 路径。[观测+推断]

### 9.2 三条候选触发链

| # | 触发链 | 关键证据 | 预测恢复时长 | 吻合度 |
|---|---|---|---|---|
| **A** | 扫描器从学生机 IP 对**教师 9003** 发零字节 connect → 教师以「对端 IP（端口清零）」为键登记新节点 → **踢掉该 IP 旧连接** → 学生端吃 EOF/RST → `[%d]disconnect` → 立即重连 → `[%d]connected succeed` | 教师端：键=对端 IP、端口强制 0、同 IP 新连接调 0x1009C1D0 强制断开；学生端：单连接 + 无固定重连间隔 | **1–2 秒** | **高** |
| **B** | 扫描流量突发 → 学生端 NLM（CLSID_NetworkListManager + Advise）判连通性变化 → `network is down` → `Net no`/`NetworkBroken` → 锁键盘 → NLM 恢复 → `Net ok` | 学生端 NLM COM 订阅、network is ok/down、NetWorkBroken.json、bLockAfterNetWorkBroken | **1–2 秒** | **中**（机制具备，是否触发取决于网卡/驱动） |
| **C** | 教师踢人时 0x56 **成功送达** → 走 0x56 分支 → `Sleep(3000)` → 恢复 | 0x1007621A 比较 0x56；0x10076346 `push 0xBB8` | **≈3 秒** | **低**（与 1–2 秒不符） |

### 9.3 被排除的假设

- **「学生自己也监听 9003，扫描自连接把自己顶掉」——排除。** 学生端四模块均无 9003 常量；Student.exe 无 bind/listen/accept；MMPC/LissHelper 的 bind 是 UDP 9030/8045。学生机 9003 无人 listen。
- **「应用层心跳超时」——排除。** 无心跳帧、无超时判定、无固定周期。
- **「扫描检测/防扫描反击」——静态不支持。** 无检测文案与阈值结构。

### 9.4 现场判别（一次抓包即可定论）

1. 学生端那条会话被关之前，**是否有 cmd=0x56 帧下行**？有 → 路径 A/C；无 → 纯 EOF/RST（路径 A 典型形态）。
2. 学生机 IP 是否向**教师 IP:9003** 发起过额外短连接？教师端是否出现同 IP 两次 accept？
3. 学生端目录下 `NetWorkBroken.json` 是否被新建/更新、是否有 `Net no`/`NetworkBroken`/`network is down` 日志？有 → 路径 B 参与。

---

## 10. 待办 / 未完成

| 项 | 说明 |
|---|---|
| 定时器 id 2（5000 ms，0x10076AEB）语义 | 已定位挂载点，未追到处理分支；彻底排除「5 秒心跳」需补 |
| 0x1007639B 分支（0x56 且 f1≠0） | 未展开 |
| 0x10089720（0x56 后恢复动作） | 未展开函数体，无法确认是否即「发起重连」 |
| StudentLogic 的 TCP 监听实际端口 | 需读现场 `skin/core.conf`（SharedDeskTopAppBindPort / VdiChannelServerPort） |
| SIO_KEEPALIVE_VALS 的 tv_sec/tv_msec 实参 | 运行时写入，静态未解析 |

---

## 附录 A：关键字符串 → VA（StudentLogic.dll，基址 0x10000000）

| 字符串 | VA | 引用指令 |
|---|---|---|
| [%d]try to connect:%d | 0x1023E9AC | 0x1006E639 |
| [%d]disconnect | 0x1023E92C | 0x10074402 |
| [%d]connected succeed | 0x1023E93C | 0x10074496 |
| disconnted（0x56 分支） | 0x1023AD74 | 0x1007623F |
| IsConnected.. | 0x102398D4 | 0x1008035D |
| Net no | 0x102398EC | 0x100803A6 |
| NetworkBroken | 0x102398FC | 0x100803F3 |
| bLockKeyborad:%d | 0x1023990C | 0x10080427 |
| Net ok | 0x10239930 | 0x1008051C |
| bLockAfterNetWorkBroken:%d | 0x1023A6E4 | 0x100828F4 |
| timerIdGetConfigValue lock bLockAfterNetWorkBroken:%d | 0x10239178 | 0x1008412E |
| NetWorkBroken.json | 0x102395F4 | 0x10075CEC |
| SharedDeskTopAppBindPort | 0x1023A818 | 0x1007417F |
| ChannleScanPort | 0x102359B4（文件 0x233FB4） | 0x1001BBAE |
| Get desktop:%s | 0x2379A4 | — |
| Build WebSocket Server port:%d | 0x23EC9C | — |
| keep-alive（beast） | 0x23E71C | — |
| CLSID_NetworkListManager:%s | 0x23CC5C | — |
| pConnectPoint->Advise:%s | 0x23CCC8 | — |

## 附录 B：关键立即数 → 指令地址

| 立即数 | 含义 | 指令地址 |
|---|---|---|
| push 0x2346 | 9030（StudentLogic 发送目标） | 0x1007BEF2 0x1007D5C2 0x10082B58 0x100832A4 0x100833D0 0x10083658 0x10083CA4 |
| push 0x2346 | 9030（Student.exe） | 0x4A3864 0x4A3A24 0x4A3AB9 0x4A3BC0 0x4A3CA8 0x4BB5F8 |
| push 0x2346 | 9030（MMPC） | 0x42639F 0x43526D |
| push 0x1F6D | 8045（StudentLogic 发送目标） | 0x10073352 0x10082C32 0x10083155 0x10083558 0x1008381B 0x10083A1B |
| push 0x1F6D | 8045（LissHelper 绑定，经 htons） | 0x409BE6 |
| push 0x3E8 | 1000 ms | 0x100741F8 0x1007423C 0x100742DD 0x10074330 0x100782F5 0x1008059E 0x10085ACE |
| push 0x7D0 | 2000 ms | 0x10076A27 0x10085BFC |
| push 0xBB8 | 3000 ms | 0x10074365 0x10085B09 / **0x10076346（0x56 分支的 Sleep）** |
| push 0x1388 | 5000 ms | 0x10076AE2 |
| push 0xA | 10 ms | 0x100802A5 0x100805FE 0x1008065B |
| cmp …,0x56 | 教师端告别帧 | 0x1007621A |
| cmp …,0x59 | 工具包所称心跳 cmd（仅比较出现） | 0x10076E12 |
| cmp eax,0x2710 | 10000 ms 空闲阈值（输入钩子） | 0x10080037 |

---

*本报告为纯静态结论；标注 [未验证] 的条目需在 Windows 现场用抓包/调试器确认。分析过程未修改样本目录任何文件。*
