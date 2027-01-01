# ARP 二层与局域网扫描实现

ARP 页直接构造和发送以太网帧，用于验证同网段内的 ARP 映射变化、流量中断与恢复；局域网扫描对话框复用 ARP 邻居表、UDP 指纹与 ICMP 探测，用于发现目标主机。

## 界面截图

![ARP 二层页](/assets/images/screenshot-arp.png)

*ARP 二层页。*

![ARP 双向场景](/assets/images/screenshot-arp-both.png)

*ARP 双向场景。*

![局域网扫描对话框](/assets/images/screenshot-scan.png)

*局域网扫描对话框。*


## 1. ARP 模块

| 模块 | 职责 |
| --- | --- |
| `app/gui/pages/arp/` | 环境检查、目标/场景选择、试运行、投毒与恢复 |
| `features/discovery/arp.py` | 帧构造、网卡/网关/邻居发现、收发帧、内核转发控制 |
| `domain/arp_plan.py` | 场景到冒充对象的映射与参数校验 |
| `platform/win/arp_l2.py` | Windows Npcap 后端 |
| `features/discovery/arp_lab.py` | Linux netns 实验，验证 baseline → poison → restore |

### 二层帧与场景

`build_arp()` 构造 ARP 应答，告诉受害机「某个 IP 对应另一个 MAC」。页面不直接拼帧，而是先按场景生成计划：

| 场景 | 冒充对象 | 结果 |
| --- | --- | --- |
| 断开外网 | 网关 | 受害机访问外网的流量被送到本机后丢弃 |
| 断开上下行 | 网关与受害机 | 双向不可达 |
| 断开教师机 | 教师机 | 课堂广播、点名、下发中断 |
| 冒充任意 IP | 指定 IP | 发往该 IP 的流量进入本机 |
| 中间人（Linux） | 网关与受害机 | 打开内核转发后流量经本机转发 |

`dry_run()` 只构造帧并返回十六进制预览；`poison()` 按间隔重复发送所有方向；`restore()` 使用真实 MAC 把正确映射发回。页面默认在停止时恢复，关闭时会执行一次恢复。

### 平台与权限

Linux 使用 `AF_PACKET` 原始套接字，需要 root；Windows 通过 Npcap 的 `wpcap.dll` 发送，需要管理员。`ifaces()` 统一返回网卡、MAC、IP、前缀、网关和后端设备名；Windows 缺少 Npcap 时页面会给出安装或不可用原因。

中间人模式还需要 Linux 内核转发，模块提供 `forward_get()`、`forward_set()` 并在写入后回读校验。Windows 不提供该模式。

### 实验与边界

`arp_lab.py` 在独立 netns 中创建 veth/bridge，依次执行 baseline、投毒、恢复，并断言 ARP 表和学生侧结果。它不依赖 scapy，适合在 Linux 网络实验环境复现二层过程。

投毒失败常见于静态 ARP、跨 VLAN、交换机 DAI/端口安全、无线客户端隔离、IPv6 邻居发现或帧发送不足；页面只断言“自己发出的帧是否成功”，不承诺目标一定接受。

## 2. 局域网扫描

扫描对话框支持以下模式：

| 模式 | 探测方式 | 说明 |
| --- | --- | --- |
| `udp9030` | 9030 `desktop-type` | 最快确认 MMPC 在线 |
| `udp8045` | 8045 `check-liss-sdk` | 确认 LissHelper 在线 |
| `os-easy` | 9030、8045、9003 三重指纹 | 区分 Os-Easy 组件 |
| `auto` | ping + 三重指纹 + ARP 回填 | 结果最完整，耗时最长 |
| `icmp` | 系统 ping | 只判断存活 |
| `arp` | 读取本机 ARP 邻居表 | 零发包 |

扫描目标来自 CIDR 或显式地址列表，默认最多 1024 个地址；CIDR 会自动排除网络号和广播号。结果包含 IP、MAC、延迟、判定类型、置信度、证据和中文说明；`auto` 与 `arp` 模式会用邻居表回填 MAC。

`features/scan/scan.py` 负责并发编排、停止事件与进度回调；`probe.py` 负责单点探测和证据等级；`networks.py` 负责本机网段识别和 CIDR 展开。9003 探测会跳过本机地址，避免同一 IP 的再次连接替换已有教师端会话。

扫描结果可缓存到 `~/.oseasy_toolkit/scan_cache.json`，目录可用 `OSEASY_CACHE_DIR` 覆盖；重新打开时读取缓存并标注时间。

## 3. 验证与限制

- ARP 页面依赖真实二层发送能力，普通权限、虚拟网卡或缺少 Npcap 时只能查看环境检查与构造结果。
- 扫描结果中的 MAC 可能来自 ARP 缓存而非当前主动探测；置信度和证据列用于区分。
- 9030/8045 的 `success` 只代表协议响应，不保证组件功能完整。
- 扫描可能触发安全设备告警；WOL、ARP 投毒与流量转发只应在受控网段使用。

## 4. 相关文档

- [ARP 投毒实验报告](../../oseasy/reports/impersonation/01_FAKE_TEACHER_9003.md)
- [抓包与高级工具实现](capture-advanced.md)
