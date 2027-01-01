# 抓包与高级工具实现

抓包页在目标机上实时捕获 UDP/TCP 流量并识别 Os-Easy 协议载荷；高级页提供远程崩溃实验、教师机发现与兼容入口。两者都复用协议解码、传输和后台任务组件。

## 界面截图

![抓包页](/assets/images/screenshot-capture.png)

*抓包页。*

![高级页](/assets/images/screenshot-advanced.png)

*高级页。*


## 1. 抓包页

代码入口为 `app/gui/pages/capture.py`，抓包核心为 `features/capture/live.py`，载荷解码为 `features/capture/decoders.py`，批量上传为 `uploader.py`。

### 模式与权限

| 模式 | 权限 | 行为 |
| --- | --- | --- |
| `raw` | Windows 管理员 | 使用 RawSocket/SIO_RCVALL 抓本机进出 IP 包，写标准 pcap（linktype 101） |
| `listen` | 普通权限 | 绑定指定 UDP 端口，仅收广播、组播和明确发往本机的包；输出文本日志 |
| `auto` | 自动选择 | Windows 管理员优先 raw，否则 listen |

抓包线程把收到的包交给 `parse_ip_packet()` 和 `describe()`；`decoders.py` 按端口和载荷识别 7777 频道广播、7771 通告、8040 控制 JSON、7778 H.264 广播、8002/8003 HTTP、8555/9100 TLV 与 9003 帧。识别结果为简短说明，完整解析仍建议使用 Wireshark 和专题报告。

界面表格最多保留 2000 行，按 200 ms 批量刷新；长时间抓包不会无限增长内存。端口过滤与 IP 过滤可叠加，IP 支持单个地址、CIDR、范围和排除；listen 模式可加入组播组。

可选上传器按间隔把捕获记录 POST 到接收端，记录包含时间、协议、源/目的、端口和载荷文本；上传地址为空时只保存本地。

### 抓包限制

- 单机不能抓取交换网络中其它主机之间的单播流量，需要镜像口或网络分流。
- listen 模式缺少 IP 头，不能生成合法 pcap；raw 模式只在 Windows 可用。
- 过滤器在应用层生效，不能替代系统防火墙或商用抓包设备。
- 抓包可能记录课堂通信内容，应在授权和最小必要范围内使用。

## 2. 高级页

`app/gui/pages/advanced.py` 提供两类实验入口，后台任务由 `app.bg` 执行：

### 远程崩溃实验

`features/crash/engine.py` 每轮生成随机载荷，向目标 TCP 端口发送首包和可选第二包，再尝试重新连接探测存活：

- 首次连接失败标记目标不可达，不把发送错误当作崩溃。
- 接收超时、发送错误和重连结果分开记录；只有探测重连失败才判为 `crashed`。
- 支持连接/接收超时、最大轮次、时长、轮次间隔、第二包开关、预览模式和停止事件。
- `features/crash/source.py` 可创建临时第二源地址，用于避开教师端按对端 IP 维护会话的行为；创建和清理通过系统网络配置接口完成。

### 教师机发现

`features/discovery/teacher_finder.py` 监听 UDP 7777 教师端广播，解析 `teacherip` JSON，按频道掩码与本地频道求交集；结果可以按教师 IP 合并，保留多个频道和原始掩码。页面显示发现时间、地址与频道号，供其他页面的教师机输入框复用。

页面还提供协议预览、日志保存、停止任务和关闭时清理；崩溃实验必须明确目标与授权，不能把无响应等同于崩溃。

## 3. 验证与限制

- 抓包解码与时序测试位于 `tests/cases/` 中相应模块；界面测试位于 `tests/gui/capture.py`、`tests/gui/advanced.py`。
- 崩溃实验的结果只代表当次网络与进程状态，不能替代服务端日志。
- 教师发现依赖同广播域和广播可达；跨网段或禁用广播时不会返回结果。
- 所有高级操作都应限制在自有或明确授权的实验环境中。

## 4. 相关文档

- [频道扫描协议分析](../../oseasy/reports/channelscan/01_FULL_REVERSE.md)
- [现场抓包分析](../../oseasy/reports/pcap/01_FIELD_CAPTURE_ANALYSIS.md)
- [教师端会话管理](../../oseasy/reports/teacher/03_9003_SESSION_MANAGEMENT.md)
