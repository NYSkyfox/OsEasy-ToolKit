# 伪学生端实现

伪学生端以 9003 协议模拟 Os-Easy 学生机，用于连接教师端、接收课堂事件、回传身份与缩略图，并验证文件接收链路。界面入口为 `StudentTab`，协议客户端为 `StudentClient`。

## 界面截图

![伪学生端主界面](/assets/images/screenshot-student.png)

*伪学生端主界面。*

![收发消息弹窗](/assets/images/screenshot-student-dialog-chat.png)

*收发消息弹窗。*

![设置弹窗](/assets/images/screenshot-student-dialog-settings.png)

*设置弹窗。*


## 1. 实现目标与代码入口

| 层次 | 模块 | 职责 |
| --- | --- | --- |
| 界面 | `oseasy_toolkit/app/gui/pages/student.py` | 左列连接与身份、中列功能按钮、右列策略与日志，连接状态与日志回填 |
| 协议 | `oseasy_toolkit/features/proto9003/student.py` | 连接、握手、收发 9003 帧、自动响应、缩略图与远程命令 |
| 文件接收 | `oseasy_toolkit/features/proto9003/student.py`、`filetransfer.py` | 9100 数据接收、8555 控制握手与 `response` 回执 |
| 界面弹窗 | `oseasy_toolkit/app/gui/dialog/student_dialogs.py` | 消息、白板、排行榜、提交作业、录制、设置、关于 |
| 协议常量 | `oseasy_toolkit/core/protocol.py`、`domain/commands/commands9003.py` | 帧编解码、命令码与快速命令 |

页面只维护交互状态；网络收发、重连和文件接收都在后台线程执行，结果通过 `app.bg.post` 回到 Tk 主线程。

## 2. 连接与会话流程

1. 页面先读取本机频道和教师机缓存，填入教师机地址；端口默认 9003。
2. `StudentClient.start()` 创建守护线程，`_loop()` 负责连接、读取 9003 帧、处理断线与重连。
3. 建连后发送 `cmd 0x06` 身份帧，携带机器名、用户、IP、MAC、座位等配置。
4. 收到教师端 `0x5C` 身份请求时再次上报身份；收到 `0x59` 时按请求尺寸抓取屏幕 JPEG，以 `0x2B` 回传。
5. 教师端下发的事件由 `_handle()` 按命令码分派，再通过回调送到页面，例如 `0x10` 文本消息、`0x0D` 远程命令、`0x1F4` 策略、`0x71` 电子白板、`0x73/0x74` 排行榜与个人资料。
6. 断线后按「重连间隔」重新连接；页面退出时 `StudentTab.shutdown()` 停止客户端、文件接收器和子窗口。

### 自动应答

`StudentClient` 的处理分支覆盖课堂常用事件：

- `0x0C` 黑屏、`0x70` 键盘锁：记录并展示状态。
- `0x11` 电子举手：页面按钮调用 `send_hand_up()`。
- `0x0B` 电子点名：收到后调用 `respond_sign_in()`。
- `0x60` 提交作业请求：发送 `request_submit_file()`；可选附带 `0x2F` 文件内容。
- 屏幕录制、音乐、答题、录制起停、提交回执、考试通知等事件：写入页面消息提示与日志。

### 远程命令

`decode_command_json()` 兼容 UTF-16LE 与旧版 UTF-8 JSON。启用「执行 0x0D 命令」后，`run_remote_command()` 根据 `Path` 与 `Para` 调用系统命令；该功能默认关闭，需在高级设置中主动启用。

### 缩略图

`screen_jpeg()` 优先使用统一入口 `features/ffmpeg.py` 抓取一帧桌面并压成 JPEG；没有可用的 ffmpeg 时退回 Pillow；都不可用时返回空结果。教师端只在收到 `0x59` 后收到缩略图，客户端不主动上报。

## 3. 界面功能与协议映射

| 官方按钮 | 协议 | 实现 |
| --- | --- | --- |
| 收发消息 | 学生→教师 `0x10`，UTF-16LE；教师→学生 `0x10/0x0A` | `send_text()`、`send_message()`，`StudentChatDialog` |
| 电子举手 | 学生→教师 `0x11` | `send_hand_up()` |
| 电子白板 | 教师→学生 `0x71` | `StudentWhiteboardDialog`，可自动开/关 |
| 提交作业 | 学生→教师 `0x60`；可选 `0x2F` | `request_submit_file()`、`send_file_bytes()`、`StudentSubmitDialog` |
| 打开接收作业、打开接收目录 | 本地文件操作 | 打开最近收到的文件或 9100 接收目录 |
| 奖励排行榜 | 教师→学生 `0x73/0x74` | `StudentRankingDialog`、`StudentClient.profile/ranking` |
| 屏幕录制 | 本地功能 | `StudentRecordDialog` 按间隔保存桌面 JPEG 序列 |
| 访问因特网 | 本地功能 | 调用系统默认浏览器 |
| 设置、关于 | 本地功能 | `StudentSettingsDialog`、`StudentAboutDialog` 与左侧高级设置 |
| 签到应答 | 学生→教师 `0x0B` | `respond_sign_in()` |

界面与伪教师端使用同一套自绘主题：深蓝标题栏、白卡片、品牌蓝主按钮与橙色强调。功能图标优先从 OsEasy 安装目录的 `skin/` 读取，缺失时回退彩色汉字字牌。图标加载、裁剪与着色位于 `app/gui/theme/icons.py`；原始皮肤文件不会被修改。

## 4. 文件接收链路

连接成功后，页面自动启动两个后台组件：

| 组件 | 端口 | 作用 |
| --- | --- | --- |
| `FileReceiver` | TCP 9100 | 接收 `file-offer`、`file-data`，回 4 字节确认，完成后写盘并记录最近文件 |
| `FileControlClient` | TCP 8555 | 发送 `ready(6)`、`ack(7)`，接收 `file-offer(3)`，收完回 `response(5)` |

8555 控制消息与 9100 数据消息均为 TLV：`[u32 len][u32 type][len-4 字节 payload]`。接收目录、是否自动启动、重试间隔都在左侧高级设置中配置；断线时由页面按间隔重试。

## 5. 本地功能与日志

- 筛选策略、已收命令表、缩略图次数与最近策略预览由页面右侧面板展示。
- 所有收发帧写入日志区，支持保存与清空；日志内容含方向、命令码、`f1/f2/f3`、长度与载荷预览。
- 页面通过 `app.bg` 提交阻塞任务，后台结果以 `app.bg.post` 回主线程，避免网络等待卡住界面。

## 6. 验证范围与限制

- 现场抓包覆盖学生上行 `0x06/0x0D/0x10/0x2B/0x58`；`0x11/0x60/0x2F` 依据 StudentLogic 导出表与教师端 MainLogic 分支实现。
- `0x60` 附带 UTF-16LE 路径与 `0x2F` 文件内容属于兼容性扩展，尚未在 Windows 真机与官方教师端联调。
- 屏幕录制保存的是本地 JPEG 序列，不是视频编码。
- 文件接收依赖教师端 8555/9100 服务；没有教师端发起推送时，接收端只保持监听。

## 7. 相关文档

- [伪教师端实现](fake-teacher.md)
- [9003 学生端协议分析](../../oseasy/reports/impersonation/02_FAKE_STUDENT_9003.md)
- [教师端课堂功能分析](../../oseasy/reports/teacher/04_CLASSROOM_FEATURES.md)
- [使用教程：伪学生端](/guide/#伪学生端)
