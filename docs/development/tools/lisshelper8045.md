# 8045 LissHelper 实现

8045 页面向本机 LISS 代理 `LissHelper.exe` 发送 UDP 命令，并对回包契约、监听者与进程副作用做检查。页面和 9030 共用三栏 UDP 组件，命令目录来自 `domain/commands/lisshelper8045.py`。

## 界面截图

![8045 LissHelper 页](/assets/images/screenshot-8045.png)

*8045 LissHelper 页。*


## 1. 模块与职责

| 模块 | 职责 |
| --- | --- |
| `app/gui/pages/liss8045.py` | 页面入口、命令表、探针按钮、结果展示 |
| `app/gui/pages/base_udp.py` | 通用 UDP 表单、参数、报文预览、批量与日志 |
| `domain/commands/lisshelper8045.py` | 6 条命令的字段、风险与回包规则 |
| `features/udp/lisshelper.py` | 构造、发送、批量、回包判定、探针与报告 |
| `core/transport.py` | UDP 发送与回包收集 |

## 2. 协议与命令

传输为 UDP 8045，负载为 JSON 对象，服务端缓冲区为 1024 字节；超长、非 JSON 或 `type` 非字符串的报文会被静默丢弃。当前命令表包含：

| 命令 | 回包 | 作用 |
| --- | --- | --- |
| `check-liss-sdk` | `success`/`failed` | 探测 `LISSClientSDK.dll` 是否可加载 |
| `can-broadcast` | `success`/`failed` | 询问当前是否允许屏幕广播 |
| `support-use-device-control` | `success`/`failed` | 查询/上报四个维度的管控支持位 |
| `stop-device-control` | `success`/`failed` | 请求停止对应维度管控 |
| `send-broadcast-type` | 无 | 通知 SDK 广播类型与起停 |
| `start-lissNet` | 无 | 启动 LISS 网络监控/嗅探组件 |

`send_cmd()` 统一调用 `features/udp` 的发送实现；页面按命令表展示字段，`payloads.py` 负责类型转换和长度校验。

## 3. 回包判定与探针

`judge()` 按协议规范判断回包是否满足契约：需要回包的命令必须收到 `success` 或 `failed`，无回包命令按预期等待超时；服务端未安装或监听者不存在时输出 `BLOCKED` 或对应说明。

`probe()` 的流程为：

1. 用 `netstat`、`tasklist` 或等价接口记录 8045 监听者与相关进程。
2. 保存 MMPC、学生端组件和 LISS 相关进程快照。
3. 依次发送 6 条命令，记录原始回包、耗时和协议违约。
4. 执行 `start-lissNet` 后再次枚举进程，观察是否新增 `LISSNetInfoSniffer.exe`。
5. 汇总为 `results.json` 与 `summary.md`，并返回退出码。

探针逻辑不把 `success` 直接等同于功能生效：缺少 `LISSClientSDK.dll` 时，`support-use-device-control` 仍可能返回 `success`，这是服务端的 fail-open 行为；验证报告明确指出这一点，见 [8045 Windows 验证记录](../../oseasy/reports/behaviorcontrol/04_ACTION_LIVE_VALIDATION.md)。

## 4. 界面与并发

页面复用三栏结构：左侧目标与批量、中部命令参数和报文预览、右侧发送与日志。单发与批量通过后台线程执行；批量目标并发发送，回包按目标独立收集。探针输出写到日志，并可选保存报告文件。

## 5. 限制

- 8045 只面向本机回环地址上的 LissHelper；跨主机发送通常不会得到预期响应。
- 命令没有认证，`success` 只表示代理返回了成功字符串，不代表 SDK 或驱动侧实际完成了操作。
- `start-lissNet`、`stop-device-control` 等命令具有进程或管控副作用，需在实验环境中确认目标状态。
- 监听者、进程快照与报告依赖 Windows 命令输出格式；非 Windows 平台只适合协议构造与发送测试。

## 6. 相关文档

- [LissHelper 协议分析](../../oseasy/reports/others/03_LISSHELPER_REVERSE.md)
- [8045 回环端口分析](../../oseasy/reports/others/07_PORT_8045_LOOPBACK.md)
- [8045 报文规范](../../oseasy/reports/behaviorcontrol/03_8045_PROTOCOL_SPEC.md)
