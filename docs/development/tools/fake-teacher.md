# 伪教师端实现

伪教师端监听 9003，模拟 Os-Easy 教师机完成握手、策略下发、课堂互动、消息收发和文件作业下发。界面对齐官方教师端布局，协议逻辑集中在 `features/proto9003`。

## 界面截图

![伪教师端主界面](/assets/images/screenshot-teacher.png)

*伪教师端主界面。*

![广播教学功能区](/assets/images/screenshot-teacher-broadcast.png)

*广播教学功能区。*

![行为管控弹窗](/assets/images/screenshot-teacher-advanced-policy.png)

*行为管控弹窗。*

![学生列表视图](/assets/images/screenshot-teacher-list.png)

*学生列表视图。*

![远程命令弹窗](/assets/images/screenshot-teacher-dialog-remote-command.png)

*远程命令弹窗。*

![会话配置弹窗](/assets/images/screenshot-teacher-dialog-session.png)

*会话配置弹窗。*


## 1. 代码入口

| 层次 | 模块 | 职责 |
| --- | --- | --- |
| 页面 | `oseasy_toolkit/app/gui/pages/teacher.py` | 顶部连接与设置、六类功能区、学生缩略图/列表、消息与日志 |
| 协议服务 | `oseasy_toolkit/features/proto9003/teacher.py` | 监听 9003、握手、心跳、广播、脚本回放、向指定学生发送帧 |
| 课堂功能 | `oseasy_toolkit/features/proto9003/classroom.py` | 广播/演示/互动/考核帧构造、`ScreenSender.exe` 启动与停止 |
| 文件下发 | `oseasy_toolkit/features/proto9003/filetransfer.py` | TCP 8555 控制服务、TCP 9100 数据推送 |
| 弹窗 | `oseasy_toolkit/app/gui/dialog/classroom_dialogs.py` | 15 类课堂功能参数窗口 |
| 零文件通道 | `oseasy_toolkit/features/proto9003/zero_file.py` | 经 `cmd 0x0D` 下发命令并回收 HTTP/SMB 结果 |

## 2. 会话与线程模型

`TeacherServer` 启动后绑定 9003 并运行接受线程。每个学生连接由独立处理函数读取帧，收发回调把事件投递到页面。服务器同时维护心跳、脚本时间表、抓包回放和 7777 广播等定时任务，停止时统一结束线程并关闭连接。

### 握手顺序

连接建立后依次发送 `0x18`、`0x74`、`0x5C`；学生回 `0x06` 身份帧后，再发送 `0x2D` 会话配置、`0x1F4` 策略与 `0x1C` 限制参数。身份帧超时不会阻断后续配置，以兼容旧客户端。

### 缩略图与消息

- 教师端在建连约 3 秒后发 `0x59`，此后每 5 秒请求一次；学生以 `0x2B` 回传 JPEG。页面优先用 ffmpeg 解码显示，失败时退回 Tk 原生图片解码。
- 收发消息使用 `0x10` 与 UTF-16LE 载荷；教师发 `f3=0`，学生回 `f3=载荷长度`。界面按连接匹配学生名与 IP，支持全体或定向发送。
- `0x0D` 远程命令以 UTF-16LE JSON 下发 `Path`、`Para`、`Tag`，页面提供路径、参数和运行窗口配置。

## 3. 六类功能区的实现

| 功能区 | 已接入能力 | 协议/外部组件 |
| --- | --- | --- |
| 常用功能 | 握手、请求身份、开启功能、会话配置、行为管控 | `0x18/0x74/0x5C`、`0x2D`、策略 `0x1F4` |
| 广播教学 | 屏幕/区域广播、学生演示、遥控转播 | `0x1D`、`0x13`；广播同时构造组播参数并拉起 `ScreenSender.exe` |
| 课堂互动 | 遥控监看、击鼓传花、电子抢答、音乐播放 | `0x7B`、`0x51`、`0x52` |
| 辅助教学 | 点名、作业下发与收取、远程命令、录制/回放、白板、开关机 | `0x0B`、`0x19`、`0x61/0x67`、`0x6E/0x75`、`0x71`、`0x28/0x29`；作业走 8555/9100 |
| 课堂纪律 | 黑屏、解除黑屏、键盘锁、行为管控、固定位置上机 | `0x0C`、`0x70`、策略 `0x1F4`、`0x6F` |
| 学生考核 | 在线考试、抢答、试卷通知、收取试卷 | `0x32/0x33/0x34/0x35`、`0x52`、`0x68` |

尚未接入的官方按钮显示为浅灰禁用态，悬停说明标注未接入；界面存在并不代表已实现。

## 4. 广播与外部组件

`start_screen_broadcast()` 先按模式生成 `0x1D` 控制帧，再调用 `launch_screen_sender()` 启动 Os-Easy 自带的屏幕发送组件。组播组按 `229.1.<教师 IP 第 3 段>.<第 4 段>` 计算，区域广播使用 `f1=3` 并携带矩形。

启动参数采用官方 17 键 JSON，包含广播范围、组播组、端口、编码器、校验端口和音频参数。组件按安装目录、当前目录、`OSEASY_COMPONENT_DIR` 的顺序查找。找不到 `ScreenSender.exe` 时仍发送控制帧，并在日志中提示缺失；停止广播或关闭页面时会结束本页拉起的进程。

## 5. 文件下发链路

作业与试卷文件分两段传输：

1. 教师端启动 TCP 8555 控制服务，等待学生发送 `ready(6)` 与 `ack(7)`。
2. 控制通道发送 `file-offer(3)`，告知文件名与目标目录。
3. 教师端连接学生 9100，发送 `file-offer(0)`、`file-data(2)`，等待 4 字节确认后发 `file-end(4)`。
4. 学生经 8555 回 `response(5)`，教师端据此标记完成。

文件列表按目标学生分别记录，界面显示发送进度和日志；失败会保留在日志中，不把未完成文件记为成功。

## 6. 界面与后台任务

- 页面采用自绘主题，功能按钮图标从 OsEasy 安装目录 `skin/` 读取，缺失时回退汉字字牌。
- 所有协议回调通过页面线程安全入口写入日志；`app.bg` 负责启动探测、驱动和文件任务，避免阻塞 Tk 主线程。
- 黑屏、锁屏等带时长功能由 `after()` 定时解除，页面关闭时清理定时器、连接、子进程与文件服务。
- 右侧消息历史、学生列表、缩略图视图和日志共享同一批会话对象，切换列表/缩略图不会重建连接。

## 7. 验证与限制

- 单元测试覆盖帧字节、17 键广播 JSON、外部进程启动替身和 8555/9100 文件回环：`tests/cases/classroom.py`、`tests/cases/filetransfer.py`。
- GUI 测试在真实 9003 回环下断言弹窗、发送帧与文件落盘：`tests/gui/classroom.py`。
- Windows 真机 `ScreenSender.exe` 推流与学生端渲染、`MultiRender.exe` 本地预览尚未绑定验证。
- 广播控制帧使用明文协议，默认按已获授权的独立实验环境使用；同一 IP 的重复 9003 连接会替换该 IP 的既有会话。
- 9003 `cmd 0x0D` 零文件命令通道需要先占据学生配置的教师 IP，仅作研究记录；当前常用路径是 9030 Agent 或单条命令。

## 8. 相关文档

- [伪学生端实现](fake-student.md)
- [9030 命令页实现](mmpc9030.md)
- [9003 教师端协议分析](../../oseasy/reports/impersonation/01_FAKE_TEACHER_9003.md)
- [教师端课堂功能分析](../../oseasy/reports/teacher/04_CLASSROOM_FEATURES.md)
- [统一窗口广播补丁方案](../../oseasy/reports/screenbroadcast/50_PATCH_UNIFIED_WINDOW.md)
