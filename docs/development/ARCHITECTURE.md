# 架构说明

## 分层（由 tools/arch_check.py 强制，tests/smoke.py 里跑 --strict）

    app/                      装配层：CLI 与 GUI（唯一允许 print / tkinter）
     │
     ├──► features/          功能域：会话对象与业务流程（回调日志，不碰 tkinter）
     │      │
     │      └──► reporting/  表现辅助：回调日志、表格渲染
     │      └──► platform/   平台能力：Windows 原语（进程/模块/内存读写）
     │
     ├──► domain/            业务模型：命令元数据 + 字段转换 + 报文构造（无 IO）
     │      │
     │      └──► core/       纯函数与传输：协议编解码、TLV、地址解析、UDP 总线、x86 发射器
     │
     └──► regress/           回归编排（脚本性质，允许依赖 features/platform）

层号：core(0) < domain(1) < platform/reporting(2) < features/regress(3) < app(4)。
只允许向下依赖；core/domain/platform/reporting 之间另有额外禁向约束（见 arch_check.py）。

## 各层职责

- **core**：对字节的纯函数。9003 帧/payload/7777/8555-9100 TLV（protocol.py）、
  目标与网段解析（net.py）、UDP 总线（transport.py：单发/并发、回包早退、广播 socket）、
  单包字节上限（limits.py：9030=1023、8045=1024，两个值对应不同协议约束，**不要合并**）、
  x86 机器码发射器（x86/emitter.py）。不依赖任何上层模块。
- **domain**：命令元数据（commands/mmpc9030、lisshelper8045、commands9003）与字段转换
  （payloads.py）。GUI 表单、CLI 校验、服务层发送都从这一份数据生成，避免三处漂移。
- **platform**：平台原语。platform/win/process.py 提供 Win32 绑定、进程/模块枚举
  （list_processes / process_image_paths，回归观测与补丁定位共用）、OpenProcess/读写内存包装；
  不含任何补丁业务逻辑。非 Windows 平台可 import，调用时才失败。
  platform/win/__init__.py 是唯一的 Win32 类型兼容层，features/patch/winapi.py 只做 re-export。
- **reporting**：表现辅助。logging 适配（log.py：CallbackLog / to_stdout / null_log）
  与表格渲染（tables.py）。只允许依赖 core/domain。
- **features**：有状态、可启停的会话对象与业务流程。构造函数接收 Options，运行期通过
  on_log/on_frame/on_session/on_state 回调外部；不 import tkinter，不直接 print。
  - features/agent.py：Agent 通道——PowerShell 与 Python 两份目标端脚本模板、脚本 HTTP
    分发、反连监听、行协议客户端（含 STAT/PING）、端口挑选与 AgentSession 生命周期。
    9030 的 UDP 投放仍在 features/mmpc9030.py，二者通过 deploy_agent_cmd3 衔接。
    Agent 侧的 HTTP「回传」端口已删除：两份模板都不会往它投递数据。
  - features/scan/：networks（平台网段识别）/ probe（icmp/tcp/9030/8045 探测与证据分级）/
    scan（模式矩阵、并发、聚合）；features/discovery.py 是兼容 facade。
  - features/discovery/：arp（二层帧构造、网卡/网关/邻居发现、网段扫描、投毒与恢复、
    内核转发开关；平台差异只收在 send_l2/recv_l2）、teacher_finder（7777 找教师机）、
    scan_cache、arp_lab（netns 链路实验）。「场景 → 投毒方向」的映射在
    domain/arp_plan.py（纯逻辑，界面与 CLI 共用同一份判断，不做 IO）。
  - features/capture/：live（实时抓包引擎：Windows raw socket / 免管理员 UDP 监听、
    pcap 写盘、IP/UDP/TCP 解析、9003 流重组）、decoders（载荷识别，纯函数）、
    uploader（攒批上传：默认 5s / 200 条一批，失败整批重试）。端口与 IP 两维过滤都在引擎内
    生效（同样作用于落盘与上传）。纯标准库实现，
    不依赖 Npcap/tshark；旧的离线 pcap 解析器已移除。
  - features/crash/：engine（崩溃发包循环 + 重连探测判定）。载荷常量在 domain/crashpayload.py，
    判定流程只在这里，界面不重复实现。
  - features/unlock/：engine（键盘解锁循环）。后端（真正的 IOCTL）从 platform 注入，
    节奏与失败策略只在这里，界面不重复实现。
  - features/patch/：tables（数据）/ engine（文件补丁）/ memory_patch（内存补丁业务）/
    fake_screen（假截图）/ crypto / pe / verify / runtime_unlock / broadcast；
    memory.py 与 shellcode.py 是兼容 facade。
- **regress**：runner（编排与报告写盘）/ observers（Win32 观测原语，进程表与镜像路径
  委托 platform 层）/ cases（步骤与判定）；
  mmpc_regress.py 是兼容 facade，也保留直跑入口。
- **app**：装配层。app/cli/ 是 argparse 声明 + 各命令族薄壳；app/gui/ 只做编排，
  耗时操作走 Background.submit，回调经队列回主线程；app/selftest.py 是 CLI/GUI 共用的结构自检。

## 拆分约定：原路径保留 facade

任何模块被拆成子包后，**原模块路径保留为 facade**（逐名 re-export）。
好处：调用点不感知内部结构，拆分可以增量进行、随时回退；代价是每个分包多一个
10~80 行的门面文件，它只做 import，不放逻辑。

## 单一来源清单（同一事实只允许有一处定义）

| 事实 | 唯一定义处 | 复用方式 |
|---|---|---|
| 9003 帧结构/命令码/TLV | core/protocol.py | 直接 import |
| 命令元数据（字段/必填/枚举） | domain/commands/* | 直接 import |
| 字段转换/报文构造/序列化/长度校验 | domain/payloads.py | 直接调用（8045 走宽松模式） |
| 单包字节上限 | core/limits.py | 各模块 import 为本地 MAX_PAYLOAD |
| Win32 类型兼容层 | platform/win/__init__.py | 其余路径 re-export |
| 进程表/镜像路径枚举 | platform/win/process.py | 回归观测委托调用 |
| Os-Easy 端口表（26 个） | core/ports.py | 抓包默认过滤、解码分派、CLI/GUI 共用 |
| IPv4 过滤规则（单 IP/CIDR/范围/排除） | core/net.py 的 IpFilter | 抓包引擎过滤 + CLI/GUI 提示 |
| 掩码/前缀换算、网段与可用主机数 | core/net.py | netplan 推荐、netcfg 命令构造 |
| 机房 IP 惯例（座位号/网关/DNS 推荐） | domain/netplan.py | GUI「其他」页 + CLI netcfg |
| netsh 命令构造与输出解析 | platform/win/netcfg.py | 预览/应用/读当前配置 |
| 抓包载荷识别 | features/capture/decoders.py | 抓包引擎逐包调用 |
| 上传接收端默认地址 | features/capture/uploader.py | CLI/GUI 默认值（可覆盖） |
| 崩溃载荷（路径模板 / 188 字符第二包 / 默认端口） | domain/crashpayload.py | GUI 预览、引擎、自检共用 |
| 教师机 IP 发现（7777 广播 + core.conf 频道） | platform/teacher_finder.py | GUI teacher_picker + CLI find-teacher |
| 崩溃判定流程（双包 → 双静默 → 重连探测） | features/crash/engine.py | GUI「高级」页唯一入口 |
| 键盘解锁 IOCTL（0xB2008 / 0xB2048、设备路径） | platform/win/kbdunlock.py | GUI「解锁」页与自检共用，界面不写字面量 |
| 解锁循环节奏（周期、失败退避、放弃阈值） | features/unlock/engine.py | 后端可注入，测试用假后端 |
| 广播分片协议（16 字节头 / 重组阈值 / TS 封装） | domain/castproto.py | GUI 收流与自检共用，界面不写字面量 |
| 组播组推导（229.1.x.y）与收流服务 | platform/livecast.py | 「其他」页唯一入口 |
| 分层与循环依赖规则 | tools/arch_check.py | smoke 里跑 --strict |

## 线程模型

- 每个服务（教师/学生/Agent/HTTP）各自持有 daemon 线程与 Event 停止信号。
- AgentSession 统一持有脚本/反连两个服务与心跳线程；start() 前先 stop() 回收旧端口，
  stop() 幂等，因此重复投放不会泄漏监听。
- TeacherServer.start() 在调用线程内完成 bind（端口占用立即报错），accept 在后台；
  学生断开由 _reader 的 finally 负责 shutdown+close+从 clients 移除，_handle 用 reader.join() 收尾。
- 所有 socket 读写都有超时；UDP 收包在拿到首个回包后只留很短的 grace 窗口（drain=False）。
- GUI 的 Background 每 120 ms 泵一次队列，回调异常会打 traceback 并上报状态栏；
  回调里只做 Tk 操作，禁止在读 worker 线程里碰 Tk 变量。

## 补丁执行链

1. verify.report(dir) 读取文件，对每个方案/目标计算状态（按 mtime_ns+size 做进程内缓存）。
2. 用户选中后调用 engine.apply_solution / apply_target / mmpc_file_patch。
3. 逐点：定位（anchor_off+orig 边界校验）→ 原字节比对 → 备份 → 原子写（.tmp→fsync→replace）
   → 回读校验 → 失败则逆序回滚。
4. restore_* 从 .bak / .orig.bak 恢复。

## 兼容 Python 3.8

- 不使用 match、X | Y 类型联合、list[str]、removeprefix/removesuffix。
- from __future__ import annotations 仅用于注解，运行期不依赖新语法。
- tests/smoke.py 用 ast.parse(feature_version=(3, 8)) 对全部源文件做硬校验。
