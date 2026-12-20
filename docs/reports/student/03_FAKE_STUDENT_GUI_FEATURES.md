# 伪学生端功能对照与实现（1.49.8）

> 依据：`skin/StudentMainDlg.xml`、`StudentWnd*.xml`、`Stu*.xml`、`docs/reports/student/01_FULL_REVERSE.md`（StudentLogic 导出表与 0x76160 分派）、`docs/reports/chat/01_TEACHER_STUDENT_MESSAGE.md`、`docs/reports/teacher/04_CLASSROOM_FEATURES.md`、现场双点抓包 9003 帧。

## 1. 官方主界面按钮 → 协议 → 实现

| 官方按钮（StudentMainDlg.xml） | 方向/命令 | 实现 |
| --- | --- | --- |
| 收发消息 `sendmsg` | 学生→教师 `0x10`（UTF-16LE）；教师→学生 `0x10/0x0A` | `StudentClient.send_text/send_message`；自绘 `StudentChatDialog`（Enter/Ctrl+Enter） |
| 电子举手 `handsup` | 学生→教师 `0x11`（RequestHandUp，空载荷） | `StudentClient.send_hand_up()`；中列按钮 |
| 电子白板 `Whiteboard` | 教师→学生 `0x71`（f1=1 开/0 关） | 自绘 `StudentWhiteboardDialog`，收到 0x71 自动开/关 |
| 提交作业 `submitfile` | 学生→教师 `0x60`（RequestSubmitFile）；可选 `0x2F`（SendFile） | `StudentClient.request_submit_file()` / `send_file_bytes()`；`StudentSubmitDialog` |
| 打开接收作业 `openfile` | 打开最近收到的文件 | 9100 `FileReceiver.on_done` 记录 `last_received`；`open_received_homework()` |
| 打开接收目录 `openfloder` | 打开 9100 接收目录 | `open_receive_dir()` |
| 奖励排行榜 `rewardRanking` | 教师→学生 `0x73` 排行榜、`0x74` 学生信息/红花 | `StudentRankingDialog`、`StudentClient.profile/ranking` |
| 屏幕录制 `screen` | 本地功能（无 9003 控制） | 自绘 `StudentRecordDialog`：按间隔写 JPEG 序列 |
| 访问因特网 `surfInternet` | 本地启动浏览器 | `open_internet()`（默认 `http://www.baidu.com`） |
| 设置（StuSetConfigWnd） | 本地 | `StudentSettingsDialog` + 左侧高级设置 |
| 签到状态 / 签到应答 | 学生→教师 `0x0B`（RespondSignIn） | `respond_sign_in()` / `do_sign_in()`；0x0B 点名自动应答 |

## 2. 其它教师事件（StudentLogic 分派）

`0x74` 学生信息/红花 JSON、`0x73` 排行榜、`0x71` 白板、`0x52` 电子答题、`0x51` 音乐、`0x6E/0x75` 录制起停、`0x0C` 黑屏、`0x70` 键盘锁、`0x61/0x67` 提交回执、`0x68` 考试通知：均经 `StudentClient.on_event(kind, data)` 回调到页面消息提示与日志。

## 3. 文件接收（8555 控制 + 9100 数据）

- `FileControlClient` 连接教师 8555，发送 `ready(6)+ack(7)`；收到 `file-offer(3)` 后提示文件名；文件收完回 `response(5)`（总长 1320B，首 u32=3）。
- 连接成功后自动启动 9100 `FileReceiver` 与 8555 控制客户端；断线/退出一并停止。

## 4. 界面

与伪教师端同一套自绘主题：顶部深蓝 `HeaderBar`，左列连接/身份/高级设置，中列 12 个功能按钮 + 消息提示，右上策略（命令计数/最近策略预览），右下自绘日志卡片（保存/清空）。

功能列图标与伪教师端功能区同机制：`theme/icons.py` 从 OsEasy 安装目录 `skin/` 读取，原始皮肤图标自带颜色，`IconTile(..., bare_icon=True)` 直接展示而不叠加彩色方块底；签到应答 `dzdm.png` 原图是白色实心方块 + 镂空手势，加载时用纯标准库 PNG 解码提取可见轮廓并重新着色为绿色线条（`ICON_TINTS` + `ICON_OUTLINES`，不改安装目录原文件）；缺失时才回退彩色汉字字牌。功能按钮文字自适应宽度，不截断 6 字按钮文案。9 个功能图标取自官方 `StudentMainDlg.xml` 使用的 `element/func_list.png` 雪碧图（`ICON_CROPS` 按 48×48 单元裁剪）：

| 功能 | 雪碧图坐标 (x1,y1,x2,y2) | 官方控件名 |
| --- | --- | --- |
| 收发消息 | 0,0,48,48 | sendmsg |
| 电子举手 | 96,0,144,48 | handsup |
| 提交作业 | 192,0,240,48 | submitfile |
| 屏幕录制 | 288,0,336,48 | screen |
| 电子白板 | 384,0,432,48 | Whiteboard |
| 访问因特网 | 480,0,528,48 | surfInternet |
| 打开接收作业 | 576,0,624,48 | openfile |
| 打开接收目录 | 768,0,816,48 | openfloder |
| 奖励排行榜 | 864,0,912,48 | rewardRanking |

其余三个：签到应答 `dzdm.png`、设置 `set1.png`、关于 `about1.png`。

二级弹窗截图（README 5.3）：`screenshot-student-dialog-chat.png`、`-whiteboard.png`、`-submit.png`、`-ranking.png`、`-record.png`、`-settings.png`、`-about.png`。

## 5. 未验证

现场抓包只包含学生上行 `0x06/0x0D/0x10/0x2B/0x58`；0x11/0x60/0x2F 依据 StudentLogic 导出表和教师端 MainLogic 分支实现，其中 0x60 附带 UTF-16LE 路径与 0x2F 文件内容属于兼容性扩展，未在 Windows 真机与官方教师端联调。屏幕录制为本地 JPEG 序列，不是视频编码。