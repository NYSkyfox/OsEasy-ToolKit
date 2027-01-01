# 教师端 9003 连接关闭行为

- 目标样本：samples/os-easy/&#123;Teacher.exe, MainLogic.dll&#125;
- 产物身份（SHA-256，只读复核）：
  - Teacher.exe  e55c79fd0f0470a6269d22d0fc1c56aee2d01c5bab68a5b697b1b32092b9e143（PE32 i386，ImageBase **0x400000**，.text = 0x401000-0x671E00）
  - MainLogic.dll  781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf（PE32 i386，ImageBase **0x10000000**，.text = 0x10001000-0x1014A2FF）
- 工具：REA + Ghidra 12.1.4（只读会话，未打 patch、未写样本）；交叉复核：自写 PE 解析器 + objdump -Mintel（--adjust-vma=0x10000C00，映射式：VA = file_off + 0x10000C00）。
- 证据分级：**[观测]** = 字节/反汇编/导入表直证；**[推断]** = 由观测推得；**[未验证]** = 需 Windows 上机确认。
- 地址约定：下文 VA 均为模块内地址（MainLogic.dll 基址 0x10000000，RVA = VA - 0x10000000）。该 DLL 带 .reloc（可 ASLR），现场应以「模块基址 + RVA」定位。

> 关键前提纠正：**9003 服务端不在 Teacher.exe 里**。Teacher.exe 只导入基础 ws2_32（13 项），模块内没有 ConnectPort 字符串；而 MainLogic.dll 导入 MSWSOCK.AcceptEx / GetAcceptExSockaddrs、WSARecv/WSASend、WSASocketW、WSAIoctl，并含全部 NodeManager 日志串（NodeManager accept:%s @0x101564C8、NodeManager m_nCurConnectsOnline:%d, max:%d @0x101564E8、CheckConnectedCount err:%s @0x101564A0、ConnectPort @0x1014F828）。9003 的监听/acceptor 全部在 MainLogic.dll 内，Teacher.exe 通过加载该 DLL 承载。[观测：两文件导入表 + 字符串定位]

---

## Q1  9003 的监听 / accept 循环在哪？

### 端口来源：配置，不是硬编码
skin/core.conf 第 11 行：/ConnectPort/9003/ [观测：文件内容]
读取点 FUN_1005e5e0（VA 0x1005E5E0 / RVA 0x5E5E0）：依次读 AssistIp -> +0x98（绑定 IP）、ConnectPort -> **WORD 存于 +0x58**、LimitFileSize -> +0xF8、CompressMode、TransferType、WaitSeconds -> +0x74、OuterDataPort、H264Quality、JpegQuality。[观测：伪代码]
这解释了为什么全库搜不到 9003 的立即数常数（十进制 9003、0x232B、htons(9003)=0x2B23 在两个模块中均无命中）。[观测：字节扫描]

### 建立监听 -> accept 的调用链

    FUN_10064990  (RVA 0x64990)  Logic 构造：+0x30/+0x34/+0x38 = 0（三个 NodeManager 指针）
      +- FUN_1005e5e0 (0x5e5e0)   读配置（含 ConnectPort -> +0x58）
      +- FUN_100712d0 (0x712d0)   NodeManager 创建器（param_1 = 端口 WORD；与 0x232C=9004 比较）
           +- FUN_100408c0(...port...)   组装 endpoint
           +- FUN_1009dac0 (0x9dac0)    NodeManager 构造
                +- max -> +0xB0, 0 -> +0xB4                 [观测]
                +- FUN_1009cbd0 (0x9cbd0) 监听器：
                     "open"        -> socket open(TCP)
                     "set_option"  -> reuse_address(true)
                     "bind"        -> FUN_1009f8d0
                     "listen"      -> FUN_100a03f0(..., 0x7FFFFFFF)   // backlog = INT_MAX
                +- FUN_1009d250 (0x9d250)  启动第一个 async_accept
                     +- FUN_1009d2b0 -> FUN_100416a0 -> FUN_1009d980 -> FUN_1009d3d0 (0x9d3d0)
                          +- accept op: FUN_100a0880 (0xa0880) / FUN_100a0960 (0xa0960)
                               +- AcceptEx  (thunk VA 0x10136880 / RVA 0x136880, MSWSOCK.DLL::AcceptEx)

- 监听器四条语句由字符串 "open"/"set_option"/"bind"/"listen" 直接标注（boost.Asio 异常上下文串）。[观测：FUN_1009cbd0 伪代码]
- WSAStartup（WS2_32 ord115）唯一调用点 0x10019070（模块初始化）。[观测：callers]
- accept 完成回调 = FUN_1009f230（RVA 0x9F230），即日志 NodeManager accept:%s 的发出点（汇编 0x1009F321 push 0x101564C8）。[观测]

### 决定性细节：AcceptEx 的接收缓冲区长度为 0

    100A08FC  mov edx,[ebp+0x20]     ; dwLocalAddressLength
    100A08FF  push edx
    100A0900  push 0x0               ; <<< dwReceiveDataLength = 0
    100A0902  mov eax,[ebp+0x1c]     ; lpOutputBuffer
    100A0905  push eax
    100A0913  call 0x10136880        ; AcceptEx

**[观测]** AcceptEx(..., dwReceiveDataLength=0, ...)。即：**TCP 三次握手一完成，accept 操作立刻完成并回调 FUN_1009f230，不需要对端发任何应用层字节。**「只握手、零字节即关闭」的探测连接与正常学生连接在教师端走**完全相同**的登记路径。
参数中 0x3E5（997 = ERROR_IO_PENDING）判定出现在 0x100A092A。[观测]

---

## Q2  accept 之后是否要求对端先发 9003 帧才登记？立即 close 走哪条分支？

### (1) 登记时机：**不要求任何帧**
FUN_1009f230 开头只做：取对端地址串 -> 日志 -> 查表/踢旧 -> 写表 -> FUN_1009c690（置在线标志 + keepalive）-> FUN_1009bed0（才开始读第一帧头）。整条登记路径没有任何「先读帧/校验帧」的前置动作。[观测：伪代码 + 汇编 0x1009F230-0x1009F410]
结论：**只要 TCP 握手成功，这个 IP 就已被当作一个 NodeManager 节点占位**，哪怕一个字节都没发。

### (2) 对端立即 close（recv->0 / EOF / WSAECONNRESET）的分支
读帧头回调 FUN_1009bcb0（RVA 0x9BCB0，日志串 ReadedHeader error:%s）：

    if (error) {                      // EOF / 连接被重置 / 任何 I/O 错误
        log("ReadedHeader error:%s");
        FUN_1009c1d0(conn, 0);        // 通用断开
    } else {
        read_body(*(conn + 0x4c));    // 读 16 字节头之后声明的 body
        post(FUN_1009bb90);
    }

FUN_1009c1d0（RVA 0x9C1D0）= 通用断开：

    if (socket_is_open(this)) {                       // FUN_1008b970 -> FUN_1008b9a0(is_open)
        cancel_all_async_io();                        // FUN_1009bf90  ("cancel")
        send_frame({cmd=0x56, f1=0, f2=0, f3=0});     // FUN_1009ea90  <<< 告别帧
        shutdown(socket, 2 /* SD_BOTH */);            // FUN_10095840(2) ("shutdown")
        close(socket);                                // FUN_100815c0    ("close")
        if (param == 0) {                             // 本路径 param = 0
            lock;
            manager->+0xB4 -= 1;                      // 在 FUN_1009ea90 内做 cur--
        }
    }
    *(this + 0x70) = 0;                               // 清在线标志

[观测：伪代码 + 汇编 0x1009EAC2 mov [ebp-0x20],0x56 等四连写]

逐项回答：
- **(a) 只关闭这个 socket** -> **是**（cancel + 尽力发 0x56/0 + shutdown + close 本连接）。
- **(b) 从节点表移除已有节点** -> **否**。只操作 this 指向的连接对象；没有 erase 其它键、也没有遍历表。表项留着并置 +0x70=0（后果见 Q3）。
- **(c) 触发 CheckConnectedCount 拒绝泵** -> **否**（FUN_1009c1d0 不调用 FUN_1009e1e0）。
- **(d) 向全体节点广播/踢出** -> **否**（唯一遍历全表并逐个断开的是 FUN_1009ed90，见 Q4，与 EOF 无关）。

**注意**：即使连接已死，教师端仍会对它「尽力发送」cmd=0x56 / f1=0 的告别帧（发送失败无副作用）。[推断]

---

## Q3  节点表是否以「对端 IP」为键？同 IP 第二连接会否替换/踢掉旧连接？ —— **核心假设成立**

### 表结构
NodeManager+0x4C 是 `键(std::string) -> 连接对象指针` 的映射；插入/查找用 FUN_10011490(end)、FUN_10011ab0(find)、FUN_1009dd60(&value)。[观测：FUN_1009f230 汇编 0x1009F35A-0x1009F3E3]

### 键怎么来的：WSAAddressToString，且**端口被强制置 0**
键由新连接对象（[ebp+0x8]）经 FUN_100a0660 取 remote_endpoint 派生（该函数内含字符串 "remote_endpoint"），最终由 FUN_10097730 -> FUN_1008a3a0 调 **WSAAddressToStringW** 生成。关键汇编（FUN_1008a3a0，RVA 0x8A3A0，AF_INET 分支）：

    1008A3E8  mov eax,0x2
    1008A3ED  mov WORD PTR [ebp-0x84],ax   ; sin_family = AF_INET
    1008A3F4  xor ecx,ecx
    1008A3F6  mov WORD PTR [ebp-0x82],cx   ; <<< sin_port = 0（端口被显式清零）
    1008A3FD  mov edx,[ebp+0xc]
    1008A400  mov eax,[edx]                ; 只取 4 字节地址
    1008A402  mov [ebp-0x80],eax           ; sin_addr = 对端 IPv4

IPv6 分支同样把端口字清零（0x1008A41D xor edx,edx / 0x1008A41F mov WORD [ebp-0x82],dx）。[观测]
生成后还有一步找 "%" 并截断（0x1009F2BD push 0x101564C4 即 "%"，0x1009F2C7 call 0x100888c0），用于剥掉 IPv6 的 %scope 后缀——进一步说明该串是「地址字符串」而非「地址:端口」。[观测 + 推断]

**因此键 = 对端 IP（渲染为 a.b.c.d:0 形式），与源端口无关。** 同一 IP 的所有连接（含扫描器的短连接）落在同一个键上。

### 同 IP 第二连接的完整处理（汇编原文）

    1009F35A..F38B  find(map@+0x4c, key)        ; 是否已存在
    1009F395        je 0x1009F3CE               ; 不存在 -> 直接建
    1009F3AB        movzx edx,BYTE [ecx+0x70]   ; 旧节点「在线」标志
    1009F3B1        je 0x1009F3CE               ; 标志=0（已离线）-> 不再踢
    1009F3B3        push 0                      ; param = 0
    1009F3C9        call 0x1009C1D0             ; >>> 强制断开旧连接
    1009F3D2..F3E3  *slot = param_1             ; 表项改写为新连接对象
    1009F403        call 0x1009C690             ; 新连接：+0x70=1、keepalive
    1009F40B        call 0x1009BED0             ; 开始读帧头

即：**同 IP 新连接 -> 旧连接被 cancel / 发 0x56(f1=0) / shutdown / close -> 表项替换为新连接。**

在线标志 +0x70 由 FUN_1009c690 在**接受后立刻**置 1（不是登录成功后才置位）：

    1009C6xx  *(this+0x70) = 1
              setsockopt(s, SOL_SOCKET(0xFFFF), 8 /*SO_KEEPALIVE*/, TRUE, 1)
              WSAIoctl(s, 0x98000004 /*SIO_KEEPALIVE_VALS*/,
                       &{onoff=1, keepalivetime=0x3A98(15000ms), keepaliveinterval=0x1388(5000ms)}, 12, ...)

[观测：汇编 0x1009C722 mov [ebp-0x18],0x3A98；0x1009C729 mov [ebp-0x14],0x1388；0x1009C752 push 0x98000004]

---

## Q4  是否存在「踢出/强制下线」路径？触发条件？

存在三条，均为教师端主动动作：

| # | 路径 | 具体动作 | 触发条件 | 证据 |
|---|---|---|---|---|
| 1 | **同 IP 重复接入**（本事件命中） | cancel I/O -> 发 cmd=0x56,f1=0 -> shutdown(SD_BOTH) -> close；+0x70=0；+0xB4 减 1 | accept 完成时键（=IP）已存在且旧连接 +0x70==1 | 0x1009F3AB-0x1009F3C9 [观测] |
| 2 | **任何异常断开**（含 EOF） | 同上（尽力发 0x56/0 后关闭） | 读帧头 / 帧体报错 | FUN_1009bcb0、FUN_1009bb90 -> FUN_1009c1d0(...,0) [观测] |
| 3 | **全表清空** | 遍历 +0x4C 对**每个**节点调 FUN_1009c1d0(entry,1)，再清表（param=1 时**不发** 0x56、**不减**计数） | 由 0x1009E3C0 调用；该包装在本模块内**无静态调用者**（疑虚表/回调/外部模块） | FUN_1009ed90（0x9ED90）[观测]；触发源 [未验证] |

**下发命令码**：0x56（十进制 86）是连接控制码：
- f1=1 -> accept 成功后立即发给新连接（0x1009F410-0x1009F425：&#123;0x56,1,0,0&#125;）——「已上线/欢迎」。[观测]
- f1=0 -> 断开前发给被踢的连接（0x1009EAC2：&#123;0x56,0,0,0&#125;）——「被下线/告别」。[观测]
两者由同一组帧函数（FUN_1003fba0 / FUN_1003f850）构造、FUN_1009de60(manager, key, buf, len) 按**键**投递。若学生端收到 0x56/f1=0 后主动重连，表现即「1-2 秒自动恢复」。
题目中猜测的 0x0D、0x2x 等**不是**踢人码；本路径是 0x56 + TCP shutdown。

---

## Q5  未完成握手的连接有超时清理吗？

- **没有应用层超时（有界否定）**：accept 完成 -> FUN_1009c690 -> FUN_1009bed0 直接发起「读 16 字节帧头」，该链路上未见任何 timer/deadline 对象，读操作无时限。[观测：accept->读链路伪代码；未做全模块穷举]
- **只有 TCP keepalive**：SO_KEEPALIVE=1 + SIO_KEEPALIVE_VALS(15000 ms, 5000 ms)。空闲 15 s 起探测、每 5 s 一次，对端无响应后由内核判死（通常 15-20 s 内），随后读回调报错走 Q2 的断开。[观测]
- **清理不会误伤已有节点**：清理只作用于该连接对象（Q2(b) 已证）。
- **实践上零字节连接的寿命由对端决定**：扫描器自己 close 后立刻 EOF；即使不关，也会在 15 s 后被 keepalive 清掉。
- 配置里还有 WaitSeconds -> Logic+0x74（数值型），消费点未定位，不排除是某类等待超时（如文件传输）。[未验证]

---

## Q6  CheckConnectedCount 拒绝泵真正做什么？

FUN_1009e1e0（RVA 0x9E1E0）：

    if (error)  log("CheckConnectedCount err:%s ");
    else if (cur == max) { post_delayed(3); post_self(FUN_1009e1e0); }   // 自循环重排队
    else if (cur <  max) { new conn object(0x78); rearm_accept(FUN_1009f230); }

**[观测]** 泵只做两件事：cur==max 时把自己重新排队（带 3 的延迟量），cur&lt;max 时**重新挂一个 accept**。它**不会**清空/重置节点表，也不影响任何**已连接**节点 -&gt; 只拒绝新的 accept 完成，已在线者不受影响。

但有一个**会咬人的计数缺陷**（与本事件无关，属同一段代码的风险）：accept 完成回调里 cur++ 在比较**之前**无条件执行（0x1009F4ED-0x1009F508），随后 0x1009F520 cmp edx,[ecx+0xb0]；而拒绝分支里那个新连接对象被丢弃、**从不减回来**。持续冲击可让 +0xB4 单调上涨直到恒 >= max，此后所有新学生都只能被拒到进程重启。[推断；与授权点数无关]

---

## Q7  单连接状态机还是多连接？反复 connect/close 会否打乱状态？

- **多连接**：同时可持有多个已建立连接；listen backlog = 0x7FFFFFFF。[观测]
- **accept 侧是「一次一个」的串行重挂**：每个 accept 完成后由 FUN_1009f230（或泵 FUN_1009e1e0）再挂**一个** AcceptEx。同一 NodeManager 任意时刻只有 1 个 pending accept，但已建立连接数不受此限。[观测]
- **反复 connect/close 不会重置监听状态**：没有「单连接状态机」的复位逻辑；监听 socket 与 acceptor 属于 Logic/NodeManager（FUN_10064990 -> FUN_1009dac0），不随单个连接变化。[观测]
- **但计数会错**：见 Q6 末段（cur++ 无条件、拒绝分支不减）。此外每条连接的 cur-- 只在 is_open 成立时发生（FUN_1009c1d0 内的 if），重复清理不会重复减——漂移方向是偏高。[推断]
- **三个 NodeManager 实例按端口创建**：FUN_100712d0 以端口 WORD 作参数（与 0x232C=9004 比较），分别挂到 Logic+0x30/+0x34/+0x38。[观测] 9003 的实例对应 Logic+0x58（/ConnectPort/9003/）。

---

## 现场事件链（与观测现象逐条对齐）

扫描器跑在**已连上教师端的学生机**上，故第 4 类探测包的源 IP 就是该学生自己：

1. 学生 A（IP X）已与教师端建立 9003 会话，键 X:0，+0x70=1，cur 含它。
2. 扫描器从 IP X 对教师 **TCP connect:9003 后立即 close**（0 字节）。
3. 教师端 AcceptEx 以 dwReceiveDataLength=0 挂起 -> **握手完成即完成**，回调 FUN_1009f230。
4. 生成键 X:0（端口清零，与源端口无关）-> 命中已存在表项。
5. 旧表项 +0x70==1 -> FUN_1009c1d0(旧连接, 0)：cancel -> 发 &#123;0x56,0,0,0&#125; -> shutdown(SD_BOTH) -> close。**学生 A 的真实会话被强制下线**，cur 减 1。
6. 表项改写为扫描器那条零字节连接 -> +0x70=1、开 keepalive -> 开始读帧头。
7. 扫描器 socket 已关 -> 读帧头 EOF -> ReadedHeader error:%s -> FUN_1009c1d0(该连接,0)：再发一个 &#123;0x56,0&#125;（对已死 socket 无效）-> close -> cur 减 1、+0x70=0。
8. 学生 A 客户端发现断链 -> 自动重连（约 1-2 s）-> 新连接键仍是 X:0，此时旧表项 +0x70==0 => **不再踢**，直接替换 -> 恢复。

净效果：**每个 IP 一次探测 = 该 IP 上已连学生的一次强制断线 + 自动重连**；因为探测与重连之间 +0x70 已被清零，所以只踢一次、不形成死锁。与「扫描进行中自己掉线、1-2 秒后恢复」完全吻合。

---

## 结论

> **「TCP 9003 的 connect-then-close 探测能否踢掉已连接的学生节点」-> 能。**

依据（全部为字节/反汇编直证，不依赖会话自报）：
1. AcceptEx 的接收缓冲区 = 0（0x100A0900 push 0x0）=> 零字节连接同样走完整登记路径；
2. 注册键由 WSAAddressToString 生成且 **sin_port 被强制清零**（0x1008A3F6）=> 键 = 对端 IP，与源端口无关；
3. 键已存在且旧连接 +0x70==1 => 0x1009F3C9 调 FUN_1009c1d0 强制断开旧连接，随后 0x1009F3E3 用新连接覆盖表项；
4. 断开动作 = cancel + 发 cmd=0x56/f1=0 + shutdown(SD_BOTH) + close（FUN_1009c1d0 / FUN_1009ea90）。

**若现场实测仍踢不掉**（残余风险，需 Windows 上机确认），教师端这一侧最可疑的替代解释依次是：
1. **键的构成与出厂构建不同**——若该版本让端口参与渲染（键 = IP:源端口），零字节探测只会多出一条幽灵表项，无法覆盖旧节点。验证：抓 9003 流量，看教师端是否对探测连接回 0x56/f1=1 帧（回则说明它被当作正式节点登记了）。
2. **计数漂移导致拒绝而非踢出**（Q6 末段）——现象会是「新连接连不上」，不是「已连的掉线」，与本次现象不符。
3. **全表清空路径被触发**（FUN_1009ed90，触发源未定位）——那会**所有**学生同时掉线，与「仅本机掉线」不符，可排除。

## 未验证 / 边界
- FUN_1009ed90（清空全表）的**触发条件**未定位（模块内无静态 caller，疑为虚表/回调/外部模块）。
- WaitSeconds（Logic+0x74）的消费点未定位，是否构成某类超时未知。
- 帧体读取回调 FUN_1009bb90 只做了调用点核对，未逐行审阅其错误分支（结论不依赖它）。
- 以上均为静态分析结论；「踢掉」在运行时的可见形态（FIN 还是 RST、学生端是否显示提示）需上机用 Wireshark + 教师端日志（NodeManager accept:%s、m_nCurConnectsOnline）确认。

## 最小复现/验证步骤（Windows 上机）
1. 学生 A 正常连上教师端，教师端保持 1 个 9003 会话。
2. 从**学生 A 本机**执行：python -c "import socket;s=socket.create_connection((TEACHER_IP,9003));s.close()"。
3. 期望：教师端日志出现新的 NodeManager accept:&lt;A_IP&gt; 与 m_nCurConnectsOnline 变化；A 的 9003 会话收到 [len][0x56][0][0][0] 后断开，1-2 s 内自动重连。
4. 用与 A **不同**的源 IP 做同样操作：A **不应**掉线（键不同），作为对照。
