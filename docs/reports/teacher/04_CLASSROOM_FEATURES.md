# 教师端课堂功能区：命令码、官方 XML 与外部组件调用（2026-12-20）

> 范围：`Teacher.exe / MainLogic.dll` 顶部六类功能页签中的广播、互动、辅助、纪律、考核功能；
> 对照 `samples/os-easy/skin/*.xml` 官方二级弹窗，并把可验证的 9003 报文与 `ScreenSender.exe` 启动参数实现进工具箱。
> 工具实现：`oseasy_toolkit/features/proto9003/classroom.py`、
> `oseasy_toolkit/app/gui/dialog/classroom_dialogs.py`、`oseasy_toolkit/app/gui/pages/teacher.py`。

---

## 0. 结论速览

1. 9003 帧仍是 `[u32 frameLen][u32 cmd][u32 f1][u32 f2][u32 f3][payload]`，`frameLen=16+len(payload)`。
   MainLogic 内部 16 字节头 `{code,arg0,arg1,arg2}` 对应线上 `cmd,f1,f2,f3`。
2. 屏幕/区域广播控制面为 `cmd 0x1D`：
   - 全屏/窗口开始 `f1=0,f2=1`；区域开始 `f1=3,f2=1`；停止 `f1=1,f2=0`；
   - payload 为 ASCII `/<组播组>/<端口>/<编码器>/<校验端口>`（例 `/229.1.1.57/7778/h264/7788`）；
   - 教师端本地按官方 17 键 JSON 拉起 `ScreenSender.exe`，区域矩形写 `left/top/width/height`。
3. `0x1D` 只在官方/现场报告和 MainLogic 伪代码中闭合；本次工作区 9003 抓包未出现 `cmd 29`（§5）。
4. 学生演示/遥控转播为 `cmd 0x13`（Quit 分支 `f1=1`，`f2=0/2`），停止 `f1=1,f2=1`；
   教师端还伴随 `0x1F f1=1` 远程控制前置帧。
5. 击鼓传花/音乐共用 `cmd 0x51`（`StartMusical`）：击鼓 `f1=1,f2=1/0`；
   音乐 `f1=0,f2=0 + UTF-16LE "/路径/"`；停止 `f1=1,f2=0`。
6. 电子抢答 `cmd 0x52, f1=1, f2=1, f3=JSON长度`，JSON 键 `Question/Answer/CurName/ElectronicAnswer`。
7. 远程关机/重启为 `cmd 0x28/0x29`：`f1=倒计时秒数`，payload 为 UTF-16LE JSON `{"text":...,"second":...}`。
8. 其余已闭合简单帧：电子白板 `0x71`、收取作业 `0x61/0x67`、下发作业通知 `0x19 f1=1`、
   下发试卷通知 `0x68 f1=1`、在线考试 `0x32/0x33/0x34/0x35`、固定位置 `0x6F`、遥控监看 `0x7B`、
   屏幕录制 `0x6E/0x75`、点名 `0x0B f1=1`、键盘锁 `0x70 f1=0/1`、黑屏 `0x0C`。
9. 仍有 8 个按钮未接入：影音广播、视频直播、分组教学、联机讨论、一键关服务器、课堂作业、
   班级座位管理、试题编辑/试卷查询/试题工具下载；原因见 §6。
10. 作业文件下发已完整接入：0x19 通知 → 学生连教师 8555 发 `ready(6)+ack(7)` → 教师回 `file-offer(3)` → 教师连学生 9100 发 `file-offer(0)+file-data(2)` → 学生 `01000000` → 教师 `file-end(4)` → 学生 `02000000` → 学生 8555 回 `response(5)`。

---

## 1. 功能 → 官方 XML → 9003 报文总表

| 页签 | 按钮 | 官方 XML / 控件 | 线上报文 | 载荷/说明 | MainLogic 证据 |
|---|---|---|---|---|---|
| 广播教学 | 屏幕广播 | `BroadCast.xml`；模式串 `pmgb-full/window/rect` | `0x1D f1=0(全屏/窗口) 或 3(区域) f2=1`；停止 `f1=1 f2=0` | ASCII `/<组>/<port>/<encoder>/<verityPort>` | `FUN_1006aa50` / `FUN_1006b110` / `FUN_10065860` |
| 广播教学 | 区域广播 | `BroadCastRect.xml` | `0x1D f1=3 f2=1`；停止同上 | 同上 + Sender JSON rect | `FUN_1006b110` |
| 广播教学 | 学生演示 | `DemoFromStu.xml` | `0x13 f1=1 f2=0`；停止 `0x13 f1=1 f2=1` | 另有 `0x1F f1=1` 前置 | `Quit` @`0x100691b0` / `StopRemoteControlToAll` @`0x10075df0` |
| 广播教学 | 遥控转播 | `DemoRemoteControl.xml` | `0x13 f1=1 f2=2`；停止同上 | 同上 | 同上 |
| 课堂互动 | 遥控监看 | `RemoteWatch.xml`、`RemoteSetDlg.xml` | `0x7B f1=1` 开始 / `f1=2` 停止 | 无载荷 | `RemoteWatch` @`0x10069e40` |
| 课堂互动 | 击鼓传花 | `TeaMusicalWnd.xml` | `0x51 f1=1 f2=1` 开始 / `f2=0` 停止 | 无载荷 | `StartMusical` @`0x10074e00` |
| 课堂互动 | 音乐播放 | 无独立 XML（同一 `TeaMusicalWnd` 面板） | `0x51 f1=0 f2=0`；停止 `f1=1 f2=0` | UTF-16LE `/<路径>/` | `StartMusical` @`0x10074e00` |
| 课堂互动 | 电子抢答 | `TeaElectronicAnswerWnd.xml` | `0x52 f1=1 f2=1 f3=len` | UTF-8 JSON，4 键 | `StartElectronicAnswer` @`0x10074240` |
| 辅助教学 | 电子点名 | `CallSignWnd.xml`（普教/高教变体） | `0x0B f1=1` | UTF-16LE `/` 分隔学生信息 | `SendCallSignToNewStudent` @`0x1006c010`、`SendToCallSign` @`0x1006e4e0`、`FUN_10077700` |
| 辅助教学 | 下发作业 | `FileTransfer.xml` 等 | `0x19 f1=1` 通知 + 8555 控制 + 9100 数据 | `file-offer(3)`/`file-offer(0)`/`file-data(2)`/4 字节确认/`file-end(4)`；完整流程见 §4.7 | `Quit` 的 `wjcs` 分支 + 现场 pcap 8555/9100 |
| 辅助教学 | 收取作业 | `FileRecv*.xml`、`AutoSubmitPath.xml` | `0x61` 接受提交；一键 `0x67` | `0x67` 载荷 UTF-16LE 路径 | `AcceptFileSubmitRequst` @`0x100597c0`、`AutoSumbitFile` @`0x1005ad00` |
| 辅助教学 | 屏幕录制 | `ScreenRecord.xml` | `0x6E` 开始 / `0x75` 停止 | 无载荷 | 学生端 `FUN_10076160` 0x6E/0x75 |
| 辅助教学 | 屏幕回放 | `ScreenRecordPlayback.xml` | 本机打开文件 | 不经过 9003 | 工具箱本机播放器 |
| 辅助教学 | 电子白板 | 无独立对话框；`ScreenPenToolsMenu.xml` | `0x71 f1=1` 开 / `f1=0` 关 | 无载荷 | `SwitchOnWhiteboard` @`0x10076ac0` |
| 辅助教学 | 远程开机 | 无 XML；`menu_Rebote` | WOL 魔术包 UDP 9 | MAC 来自学生登录帧 | Teacher UI `link_yckj`；非官方 9003 分支 |
| 辅助教学 | 远程重启 | `RemoteShutDownWnd.xml` | `0x29 f1=秒` | UTF-16LE JSON `{text,second}` | `SetRemoteCommand` @`0x10075250` |
| 辅助教学 | 远程关机 | `RemoteShutDownWnd.xml` | `0x28 f1=秒` | 同上 | 同上 |
| 课堂纪律 | 黑屏肃静 | `LockStuDlg.xml` | `0x0C` | `/1/<文本>，解锁方式：<模式>/` 或 `/0//` | `BlackSilent` / 抓包三模式 |
| 课堂纪律 | 锁定/解锁键盘 | 无独立 XML | `0x70 f1=0/1` | 无载荷 | `SetKeyBoardLock` @`0x10071a40` |
| 课堂纪律 | 固定位置上机 | `FixedPosition.xml` | `0x6F f1=0` | UTF-8 JSON `autosign/ip/mac/name/pcname/shownum/stunum` | `SendFixedPosition` @`0x1006c300` |
| 学生考核 | 在线考试 | `ExamOnlineInterface.xml`、`ExamPauseWnd.xml` | `0x32/0x33/0x34/0x35` | 无载荷 | `ExamTchStart/Pause/Continue/End` |
| 学生考核 | 下发试卷 | `ExamSendExaminationWnd.xml` | `0x68 f1=1` 通知 | 无载荷；文件传输未接入 | `Quit` 的 `xfsj` 分支 |
| 学生考核 | 收取试卷 | 无独立 XML | `0x35` | 无载荷 | `ExamTchEnd` @`0x10061130` |

> 注：`0x19` 在 `Assign` 导出中也有“分配/分组”含义；`Quit` 的 `wjcs` 分支同样发 `0x19 f1=1` 空载荷，
> 说明它是“进入作业流程”的通用通知码，具体语义由当前 UI/流程上下文决定。

---

## 2. ScreenSender.exe 启动契约

MainLogic `FUN_10073280`（`ScreenSender` 启动器）按以下 17 键构造紧凑 JSON，并拼接命令：

```text
ScreenSender.exe {"remote":"229.1.x.y","port":7778,"local":"<教师IP>",
 "encoderType":"h264","dataSource":"display","transferType":"multicast",
 "verfityPort":7788,"quality":1,"mouse":1,"outer_port":0,"host":"<教师IP>",
 "waitseconds":80,"extendString":"","left":0,"top":0,"width":1920,"height":1080}
```

要点：
- 键名拼写是 **`verfityPort`**（不是 `verityPort`，与 `ScreenRender`/`MultiRender` 参数区分）。
- 全屏/窗口广播 `left/top/width/height` = 目标屏幕或窗口矩形；区域广播 = 用户框选矩形。
- 组播组官方按 `229.1.<本机IP第3段>.<本机IP第4段>` 生成；例 `192.168.1.57 → 229.1.1.57`。
- 教师端也可在需要本地预览时拉起 `MultiRender.exe`（`MainLogic!FUN_10072940`），参数键：
  `teacher_ip/remote/port/local/decoderName/des/appType/verityPort/controler_port/controler_host/fullscreen`。
  本版课堂广播只拉起 `ScreenSender.exe`；`MultiRender.exe` 启动器已在报告中保留证据，尚未绑定到按钮。
- 工具箱实现：`classroom.find_component` 依次查找安装目录、`skin/`、`OSEASY_COMPONENT_DIR`、当前目录；
  找不到 `ScreenSender.exe` 时仍发送 `0x1D` 控制帧，并在日志/弹窗提示缺失组件。

---

## 3. 官方二级弹窗对照

| 工具箱弹窗 | 官方 XML | 关键控件（官方 name） | 线上行为 |
|---|---|---|---|
| 屏幕广播 / 区域广播 | `BroadCast.xml` / `BroadCastRect.xml` | `wndsize`、`startsound`、`localsound`、`screenpen`、`barrage`、`screenshot`、`closebtn` | `0x1D` + `ScreenSender.exe` |
| 学生演示 / 遥控转播 | `DemoFromStu.xml` / `DemoRemoteControl.xml` | `Showwnd/Hidewnd`、`studentsound`、`wndsize`、`control`、`startsound` | `0x13` + `0x1F` |
| 遥控监看 | `RemoteWatch.xml` / `RemoteSetDlg.xml` | `single/all/none/startloop/stoploop/mouseLock`、`SetSec` | `0x7B f1=1/2` |
| 击鼓传花 | `TeaMusicalWnd.xml` | `CrossUnSignInAndUndefined`、`drum`、`stuname`、`okbtn`、`cancel` | `0x51 f1=1 f2=1/0` |
| 电子抢答 | `TeaElectronicAnswerWnd.xml` | 题目输入、开始/停止、`LabelAnswer`、对/错 | `0x52` JSON |
| 电子点名 | `CallSignWnd.xml` | `ComboGrade`、`EditClass`、`CheckNumber`、`CheckInstitute`、`start` | `0x0B f1=1` |
| 固定位置上机 | `FixedPosition.xml` | `ClassCombo`、`AutoYesOpt/AutoNoOpt`、`StuNumOpt/ExamNumOpt`、`okbtn` | `0x6F` JSON |
| 远程关机/重启 | `RemoteShutDownWnd.xml` | `EditMsg`、`SetMsgEdit`、立即关闭选项、`okbtn/cancelbtn` | `0x28/0x29` |
| 在线考试 | `ExamOnlineInterface.xml` / `ExamPauseWnd.xml` | 开始/暂停/继续/结束 | `0x32/0x33/0x34/0x35` |
| 下发试卷 | `ExamSendExaminationWnd.xml` | `EditExamPath`、`BtnExamPath`、`BtnExamStart`、`BtnExamPre` | `0x68 f1=1`（文件面待接入） |
| 屏幕回放 | `ScreenRecordPlayback.xml` | `PlayBack/FileBackup/FileImport`、`Retrieval`、`okbtn` | 本机打开文件 |
| 屏幕录制 | `ScreenRecord.xml` | `startrecord/pauserecord/stoprecord` | `0x6E/0x75` |

---

## 4. 报文格式细节

### 4.1 0x1D 屏幕广播
```text
start(full/window): cmd=0x1D f1=0 f2=1 f3=0 payload="/229.1.x.y/7778/h264/7788"
start(rect):        cmd=0x1D f1=3 f2=1 f3=0 payload=同上
stop:               cmd=0x1D f1=1 f2=0 f3=0 payload=""
```
payload 由 `FUN_10008b40` 拼接、`FUN_10099650` 按字节追加；长度为字节数而非字符数，因此按 ASCII/UTF-8 单字节字符串处理。

### 4.2 0x13 学生演示 / 遥控转播
```text
start xsys: cmd=0x13 f1=1 f2=0 f3=0 payload=""
start ykzb: cmd=0x13 f1=1 f2=2 f3=0 payload=""
stop:       cmd=0x13 f1=1 f2=1 f3=0 payload=""
companion:  cmd=0x1F f1=1 f2=0 f3=0 payload=""
```
Quit 分支的 `xsys`/`ykzb` 分支还调用 `FUN_1006cd50` 向 `/*//` 发送 `0x1F f1=1`；
`FUN_1005c1e0`（`param_1==0x11`）另有一条 `f1=0`、`f2=0/2` 的 xsys/ykzb 路径，属于预览/控制通道，本版按 Quit 实际按钮路径实现。

### 4.3 0x51 击鼓传花 / 音乐
```text
drum start: cmd=0x51 f1=1 f2=1 payload=""
drum stop:  cmd=0x51 f1=1 f2=0 payload=""
music:      cmd=0x51 f1=0 f2=0 payload=UTF-16LE "/<路径>/"
music stop: cmd=0x51 f1=1 f2=0 payload=""
```
`StartMusical("")` 对应击鼓开局，`StartMusical("close")` 停止，`StartMusical("false")` 为另一子状态（`f1=0,f2=1`）。

### 4.4 0x52 电子抢答
```json
{"Question":"","Answer":"","CurName":"<选中学生>","ElectronicAnswer":"ElectronicAnswer-Begin"}
```
载荷 UTF-8；`f3=len(payload)`；状态值：`ElectronicAnswer-Begin/Close/Selected/NotSelected/ReLoad-Begin/Publish-Answer`、`Answer-Yes/No`。

### 4.5 0x28/0x29 远程关机/重启
```json
{"text":"您的机器将在倒计时完成后关闭","second":30}
```
payload UTF-16LE；`f1=second`（0=立即）；`second==0` 时 `FUN_004a6a30` 直接执行 `shutdown -s -t 1`，否则 `SetTimer(second*1000)` 后关机/重启。

### 4.6 其它简单帧
| 功能 | cmd/f1/f2/f3 | payload |
|---|---|---|
| 遥控监看开始/停止 | `0x7B / 1或2 / 0 / 0` | 空 |
| 电子白板开/关 | `0x71 / 1或0 / 0 / 0` | 空 |
| 收取作业 | `0x61 / 0 / 0 / 0` | 空 |
| 一键收取作业 | `0x67 / 0 / 0 / 0` | UTF-16LE 路径 |
| 下发作业 | `0x19 / 1 / 0 / 0` + 8555/9100 | 见 §4.7 |
| 下发试卷通知 | `0x68 / 1 / 0 / 0` | 空 |
| 开始/暂停/继续/结束考试 | `0x32/0x33/0x34/0x35` | 空 |
| 屏幕录制开始/停止 | `0x6E / 0 / 0 / 0`、`0x75 / 0 / 0 / 0` | 空 |
| 固定位置上机 | `0x6F / 0 / 0 / 0` | UTF-8 JSON（7 键） |
| 电子点名 | `0x0B / 1 / 0 / 0` | UTF-16LE `/` 分隔学生信息 |

### 4.7 作业/文件下发（8555 控制 + 9100 数据）

现场教师机抓包（帧 123377–123680）逐包核对结果：

| 阶段 | 方向/端口 | 记录 | 抓包字节 |
|---|---|---|---|
| 学生就绪 | 学生 → 教师 8555 | `ready(type=6)` | `04 00 00 00 06 00 00 00` |
| 学生确认 | 学生 → 教师 8555 | `ack(type=7)` | `04 00 00 00 07 00 00 00` |
| 教师文件清单 | 教师 → 学生 8555 | `file-offer(type=3)` | 总长 782B：`0a 03 00 00 03 00 00 00` + 774B 负载 |
| 学生文件头 | 教师 → 学生 9100 | `file-offer(type=0)` | 30B 负载：`size(u32) + 0 + name_len(u32) + name` |
| 学生文件数据 | 教师 → 学生 9100 | `file-data(type=2)` | 每条 `len(u32) + data`；抓包为 143584B 单文件 |
| 学生数据就绪 | 学生 → 教师 9100 | 4 字节 | `01 00 00 00` |
| 教师结束 | 教师 → 学生 9100 | `file-end(type=4)` | `04 00 00 00 04 00 00 00` |
| 学生完成 | 学生 → 教师 9100 | 4 字节 | `02 00 00 00` |
| 学生回执 | 学生 → 教师 8555 | `response(type=5)` | 1320B，首 u32=`03`（成功） |

TLV 统一格式：`[u32 len][u32 type][len-4 字节 payload]`，其中 `len` 包含 4 字节 type。
8555 的 `file-offer(3)` 负载当前实现采用 `protocol.file_offer_payload`（与抓包前缀字段一致：UTF-16LE 文件名 + NUL + 固定元数据 + UTF-16LE 目标目录）；
9100 文件名按 UTF-8 写入 `file-offer(0)`，接收端兼容 UTF-8/GBK 解码。

教师端实现：
- `filetransfer.FileTransferServer` 监听 0.0.0.0:8555，登记学生 `ready/ack`，向目标 IP 发送 `file-offer(3)`；
- `filetransfer.send_data_file` 连接目标 9100，发送文件头与分块 `file-data(2)`，等待 `01000000` 后发 `file-end(4)`，等待 `02000000`；
- `teacher.py::send_homework_file` 先发 9003 `0x19 f1=1`，再按目标学生逐个走 8555/9100；
- `student.py::FileReceiver` 收到完整数据后回 `01000000`，收到 `file-end` 后回 `02000000`；
- 未连 8555 的旧/简易学生端仍可直接走 9100（会等待 8555 超时后继续并记录告警）。

---

## 5. 抓包核对与未决

- `samples/packet_capture/` 两份 pcap 的 9003 帧共 183 帧，命令分布：
  `0x06/0x0C/0x0D/0x10/0x18/0x19/0x1C/0x2B/0x2D/0x1F4/0x57/0x58/0x59/0x5C/0x74`。
  **未出现 `cmd 0x1D`、`0x13`、`0x51`、`0x52`、`0x7B`**；这些控制面命令的证据来自二进制静态反编译与既有专项报告。
- 黑屏三模式载荷已有抓包逐字节核对（`/1/黑屏肃静，解锁方式：手动解锁/` 等）；本轮沿用。
- 现场抓包中屏幕广播触发时只在教师本机看到 UDP 8045 `send-broadcast-type pmgb-full` 与 7778 组播数据，
  未能在 9003 会话里观测到 `0x1D` 帧；因此 `0x1D` 的 `f1/f2` 语义依赖 `FUN_1006aa50`/`FUN_1006b110` 的反编译结果。
- `ScreenSender.exe` 在本工作区不可运行（Linux + 无 Windows 可执行环境），启动参数与进程生命周期已用单元测试替身验证。
- 文件下发抓包实测：教师机 pcap 帧 123377–123680，8555 `ready/ack/file-offer/response` 与 9100 `file-offer/file-data/01000000/file-end/02000000` 全部命中；工作区 `outputs/pcap_analysis/学生机抓包/files/OsEasyPatchTool.py` 为落盘样本（143584B，sha256 `07932e58…`）。

---

## 6. 尚未接入的按钮与原因

| 功能 | 官方 XML / 证据 | 未接入原因 |
|---|---|---|
| 影音广播 | `AudioOrVideoBroadcastWnd.xml`；`spjx` → `yygb` | 控件为播放列表；9003 控制帧（0x30/0x1D 变体）与媒体子进程参数未闭合 |
| 视频直播 | `VideoBroadCastDlg.xml`；`yyzb` → `FUN_10067d50(…,6/8)` | 设备/编码参数与线上控制帧未闭合 |
| 分组教学 | `GroupTeachingWnd.xml`（官方 `MainInterface.xml` 中 `fenzjx` 隐藏） | `Quit` 的 `fenzjx` 为空分支，业务依赖 `Assign` 0x19 的外部数据 |
| 联机讨论 | `DiscussOnline*.xml`（官方隐藏 `ljtl`） | 会话/组播 229.8 与题库/绘画面板未闭合 |
| 一键关服务器 | `ShutDownTipWnd.xml` | 涉及电源管理，未找到教师端 9003 报文入口，避免误关服务器 |
| 课堂作业 | `ClassRoomWorkWnd.xml` | 需课堂作业服务器地址与文件流程 |
| 班级座位管理 | `ClassSitesManager.xml` | 需本地座位表持久化与导入导出 |
| 试题编辑/试卷查询/试题工具下载 | `Exam*.xml` | 依赖外部 `ExameditingTool.exe` / 历史库，本轮未接 |

---

## 7. 工具实现与验证

- 纯协议/启动器：`oseasy_toolkit/features/proto9003/classroom.py`。
- 文件下发：`oseasy_toolkit/features/proto9003/filetransfer.py`（8555 控制服务端 + 9100 数据推送）。
- 二级弹窗：`oseasy_toolkit/app/gui/dialog/classroom_dialogs.py`（15 类，按官方 XML 字段建模）。
- 界面接入：`oseasy_toolkit/app/gui/pages/teacher.py`；`stop()` 会终止本页拉起的 `ScreenSender.exe` 与 8555 服务端。
- 单元测试：`tests/cases/classroom.py`（帧字节、17 键 JSON、启动/停止替身）、`tests/cases/filetransfer.py`（TLV、8555 握手、9100 端到端文件回环）。
- GUI 测试：`tests/gui/classroom.py`（真实 9003 回环下逐项断言弹窗、发送帧与文件下发落盘）。
- 截图：`tools/dev/shot_teacher.py` 逐张生成伪教师端全部二级弹窗截图，统一存放在 `docs/assets/images/`。
- 未验证：Windows 真机 `ScreenSender.exe` 实际推流与 `0x1D` 学生端渲染；`MultiRender.exe` 本地预览未绑定按钮。
