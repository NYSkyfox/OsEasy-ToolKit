# MMPC 9030 命令矩阵（工具箱短规格）

> 来源：`reports/mmpc/05_9030_COMMAND_COVERAGE.md`（初版 2026-11-27；**2026-11-28 更新 trigger 字段**，见该报告 §7.2；**2026-12-18 修正 multi-config/start-teacher 令牌与触发链**，见 §10、E14/E15）
> 目标：`MMPC.exe` · MD5 `4ea4493c99b2ecb52f6ecce57048be97` · SHA-256 `2588ef27…ee5437d`
> 协议：**UDP 9030**，单行 JSON `{"type":"<命令>", ...}`，≤1023 B，**无认证**、绑定 `0.0.0.0` + `::`
> 穷尽性：**恰好 19 条**（`FUN_00438b70` 内 19 级 `operator==`，每字面量唯一 xref）
> 分级：`[观测]` 静态可见 / `[推断]` 多路外推 / `[未验证]` 待定

## 命令表

| # | type | 语义 | 发送方二进制 | 触发条件 | 风险 |
|---|---|---|---|---|---|
| 1 | npd-auto | 启动 `DeviceControl_x86/x64.exe` 并把 PID 加入内核保护 | Student.exe `FUN_004bb570`；StudentLogic.dll `FUN_10082ad0`；MultiMediaConfig.exe | 学生端启动 / 网络断开重连 (`NetworkBroken`) / 保存配置 | 中（拉起受保护管控进程，难杀） |
| 2 | quit-daemon | 守护开关置 0（`FUN_0043ab00(ctx,0)`） | Student.exe `FUN_004a3990`；UnInstall.exe；MultiMediaConfig.exe | 学生端主窗口初始化 / 卸载 / 保存配置 | 低 |
| 3 | daemon | 守护开关置 1 + 清 `ctx+0x120` | Student.exe `FUN_004a3990`；UnInstall.exe；MultiMediaConfig.exe | 同上 | 低 |
| 4 | multi-config | 在活动控制台桌面以 **winlogon 的 SYSTEM 令牌**启动 `exePath` 完整命令行（**非登录用户**；explorer 仅建环境块） | Student.exe `FUN_004a3b00` | **学生端设置面板（`StuSetWnd.xml`）点「设 置」（`btn_config`）→ 安全密码/安全退出确认 → 按 `RegisterType` 选 `MultiMediaConfig[ForTradition].exe` + `" 1"`**（`FUN_004a2980` → `FUN_004a3b00`） | **高**（无认证 SYSTEM 任意命令行） |
| 5 | vdi | `assist`+`desktop` 必填；经 `kvm` handler 走 multimedia 命名管道建 KVM/多媒体通道，回填 `result`/`client_ip` | StudentLogic.dll | 会话/多媒体通道建立 | 中（触发第三方管道交互） |
| 6 | quit | 结束 MMPC io_context（服务主体返回） | **MMPC.exe 自身** `FUN_00426300` | SCM 发 `STOP(1)`/`SHUTDOWN(5)` | 中（可远程停服务，绕过 SCM） |
| 7 | uninstall | 读 `add.map` 逐条删除 `MMC_*` 防火墙规则 | UnInstall.exe `0x413e3c` | 卸载器流程 | 中（解除防火墙管控痕迹） |
| 8 | start-teacher | **写 `TeaSide.ini [TeaSide] Flag=1`** 后经 `FUN_0043afa0` 以 winlogon SYSTEM 令牌启动 `Teacher.exe` | Student.exe `FUN_004a3c20` | **合法教师加密狗连接成功回调 `FUN_004b1680` → `FUN_004a5950`**；另一路 `FUN_004bcc60`（含 `TurnOffTeacher`） | **高**（远程改角色 + 拉起教师端） |
| 9 | killallproc | 把 `cmd1`/`cmd3` 写入 `kill1.bat`/`kill3.bat` 并以 SYSTEM 执行 | Student.exe `FUN_004a3770` | **不是菜单项**：`FUN_00493a80` 的 `param_1 == 0x29` 动作码分支（退出并清理），仅以回调注册于 `FUN_0049d230` | **最高**（等价 SYSTEM 任意命令） |
| 10 | set-teaAndStu-ip | 存 `teaIp`/`stuIp`；在 winlogon 桌面时发 UDP `stop-deamon-multiclient` + 杀 4 个多媒体进程 | StudentLogic.dll `FUN_100831b0` | **登录后上课会话建立**：`FUN_1008d760 → FUN_10083d20 → FUN_10076160`（收卷/`udpSingle`） | 中 |
| 11 | start-multiclient | 在 **winlogon 桌面**启动 `MultiClient.exe <teaIp> <stuIp>` | StudentLogic.dll `FUN_100835d0` | 会话准备阶段 `FUN_1007fb60`（登录前/锁屏期） | 中 |
| 12 | regedit-broadcast | 写 `HKLM\SOFTWARE\OCloud\Broadcasting` (DWORD) | **MultiClient.exe** `0x418f0c`（UDP `sendto`） | 广播开关状态变化 | 低 |
| 13 | desktop-type | 回填 `non-vdi` / `vdi` | StudentLogic.dll `FUN_1007be60` | **登录/上线阶段**：← `FUN_100740f0`、`FUN_10083d20` | 低 |
| 14 | terminal-mac | 回填本机 MAC | StudentLogic.dll `FUN_1007d530` | **登录取终端标识**：← `FUN_10080820`（`GetTerminalMac:%s`） | 低（信息泄露） |
| 15 | idv-terminal-mac | 回填 IDV 终端 MAC（与 #14 不同取值函数） | **MultiClient.exe** `0x42da26`（UDP `sendto`，见 §7.3） | IDV 终端标识上报 | 低（信息泄露） |
| 16 | set-time | 改系统时间（`SetLocalTime`） | StudentLogic.dll `FUN_10083310` | **会话建立时校时**：← `FUN_10076160` | 中（可用于绕过时间校验） |
| 17 | kill-deviceControl | 解除保护并强杀 `DeviceControl_x64/x86.exe` | **UnInstall.exe** `0x413b2c` | 卸载器流程 | 中 |
| 18 | kill-student | 解除保护并强杀 `Student.exe` | **UnInstall.exe** `0x413bfc`；MultiMediaConfig.exe；MultiMediaConfigForTradition.exe | 卸载 / 保存配置后让学生端重载 | 中 |
| 19 | start-lissNet | 以登录用户身份启动 `LISSNetInfoSniffer.exe <ip> <mac> <filepath>` | StudentLogic.dll `FUN_10083430` | LISS 抓包审计部署 | 中（部署内容审计器） |

## 命令 → UI 动作（2026-11-28 新增）

来源：`reports/mmpc/05_9030_COMMAND_COVERAGE.md` §7.2；文案取自 `skin/res.config`（DuiLib 资源串表）。

| 命令 | 用户可见动作 | 证据级别 |
|---|---|---|
| `multi-config` | 学生端设置面板点「**设 置**」（`btn_config`）→ 安全密码/「安全退出」确认 → 拉起配置器 | [观测] `StuSetWnd.xml` 的 `btn_config`/`btn_OK`、`FUN_004a2980` 分支与 `0x4a3b00` 调用（§10.2）；`MainWnd.h_SafeExit`=`/MainWnd.h_SafeExit/安全退出/`(`res.config:368`)；菜单 `quit` 分支无直接发送调用（E15） |
| `start-teacher` | 插入合法**教师加密狗**，连接成功后自动切教师端 | [观测] `FUN_004b1680`→`FUN_004a5950`→`FUN_004a3c20` |
| `killallproc` | **不是菜单项**：主窗口动作码 `0x29`（退出并清理） | [观测] REA：`FUN_00493a80` 的 `param_1==0x29` 分支；菜单分发 `FUN_0049a0c0` 被调者不含 `0x493a80` |
| `set-teaAndStu-ip` / `set-time` | 登录后**上课会话建立**（收卷 / `udpSingle` 阶段） | [观测] 调用链 + 串 `收取试卷`/`udpSingle` |
| `desktop-type` / `terminal-mac` | **登录/上线**：先取终端标识，再决定 VDI 界面 | [观测] 调用链 + 串 `login ip %s,%s`/`GetTerminalMac:%s` |
| 切回学生端（无命令） | 「**请先关闭老师端程序后，再开启学生端**」——本地人工动作 | [观测] `res.config:132` `/TurnOffTeacher/` |

## 关键结论（给界面加列时要用的）

1. **19 条即全部**：不存在第 20 条；`type` 之外无整数/前缀分派。
2. **`vdi` 是唯一多键命令**：`assist` + `desktop` 必填，内部还有 `kvm` 分派键。
3. **9030 无认证**：`type` 即命令，不校验来源地址、不校验 `vender_id`。
4. **角色开关不可逆**：远程只能 `Flag=1`（`start-teacher`）；**没有任何远程命令能写 `Flag=0`**。
5. **`Flag` 只在 MMPC 启动时读一次**：写 `Flag=0` 后必须重启 MMPC 才真正变学生端。
6. **`Teacher.exe` / `MainLogic.dll` 不是 9030 发送方**。
7. **MultiClient 走裸 UDP**（`sendto`/`recvfrom`），与 MMPC 同层同端口，无 WS 冲突（§7.3）。

## JSON（界面直接消费）

```json
{
  "target": "MMPC.exe",
  "md5": "4ea4493c99b2ecb52f6ecce57048be97",
  "sha256": "2588ef277a114f035e09d415d95ca8dd2038b8014696e82a2577cf0e7ee5437d",
  "transport": {
    "proto": "udp",
    "port": 9030,
    "auth": false,
    "bind": [
      "0.0.0.0",
      "::"
    ],
    "max_bytes": 1023
  },
  "exhaustive": true,
  "command_count": 19,
  "role_switch_reachable": "one_way_only",
  "flag_writer_in_mmpc": "FUN_0043b930 (start-teacher, writes 1)",
  "flag_effective_on": "MMPC service start (FUN_00435230, sole caller FUN_004268d0)",
  "ui_evidence": {
    "multi_config_control": "MainWnd.h_SafeExit",
    "multi_config_label": "安全退出 (skin/res.config:368)",
    "turn_off_student_prompt": "请先手动关闭学生端程序后，再开启教师端 (skin/res.config:128)",
    "turn_off_teacher_prompt": "请先关闭老师端程序后，再开启学生端 (skin/res.config:132)"
  },
  "commands": [
    {
      "n": 1,
      "type": "npd-auto",
      "semantic": "start DeviceControl_x86/x64 and protect PID",
      "senders": [
        "Student.exe!FUN_004bb570",
        "StudentLogic.dll!FUN_10082ad0",
        "MultiMediaConfig.exe"
      ],
      "trigger": "student start / network reconnect (NetworkBroken) / config save",
      "risk": "medium",
      "va": "0x46b6cc",
      "cmp": "0x438c5d"
    },
    {
      "n": 2,
      "type": "quit-daemon",
      "semantic": "daemon flag = 0 (FUN_0043ab00 ctx,0)",
      "senders": [
        "Student.exe!FUN_004a3990",
        "UnInstall.exe",
        "MultiMediaConfig.exe"
      ],
      "trigger": "student main window init / uninstall / config save",
      "risk": "low",
      "va": "0x46b714",
      "cmp": "0x438cfc"
    },
    {
      "n": 3,
      "type": "daemon",
      "semantic": "daemon flag = 1 + ctx+0x120=0",
      "senders": [
        "Student.exe!FUN_004a3990",
        "UnInstall.exe",
        "MultiMediaConfig.exe"
      ],
      "trigger": "same as #2",
      "risk": "low",
      "va": "0x46b768",
      "cmp": "0x438d26"
    },
    {
      "n": 4,
      "type": "multi-config",
      "semantic": "launch arbitrary exePath via winlogon SYSTEM token in active console session (explorer token only env; WTSQueryUserToken unused); lpCommandLine=exePath",
      "senders": [
        "Student.exe!FUN_004a3b00"
      ],
      "trigger": "StuSetWnd.xml btn_config (设置) -> StuSafePassWord.xml / MainWnd.h_SafeExit confirm -> RegisterType selects MultiMediaConfig[ForTradition].exe + ' 1' -> FUN_004a3b00",
      "risk": "high",
      "va": "0x46b770",
      "cmp": "0x438d60"
    },
    {
      "n": 5,
      "type": "vdi",
      "semantic": "KVM/multimedia channel via broker pipe; requires assist+desktop",
      "senders": [
        "StudentLogic.dll"
      ],
      "trigger": "session / multimedia channel setup",
      "risk": "medium",
      "va": "0x46b79c",
      "cmp": "0x438e1a"
    },
    {
      "n": 6,
      "type": "quit",
      "semantic": "stop MMPC io_context",
      "senders": [
        "MMPC.exe!FUN_00426300"
      ],
      "trigger": "SERVICE_CONTROL_STOP/SHUTDOWN",
      "risk": "medium",
      "va": "0x46b7dc",
      "cmp": "0x438fb3"
    },
    {
      "n": 7,
      "type": "uninstall",
      "semantic": "delete MMC_* firewall rules from add.map",
      "senders": [
        "UnInstall.exe"
      ],
      "trigger": "uninstaller flow",
      "risk": "medium",
      "va": "0x46b7e4",
      "cmp": "0x438fdd"
    },
    {
      "n": 8,
      "type": "start-teacher",
      "semantic": "write TeaSide Flag=1 then launch Teacher.exe",
      "senders": [
        "Student.exe!FUN_004a3c20"
      ],
      "trigger": "teacher dong connect success callback FUN_004b1680 -> FUN_004a5950 (also FUN_004bcc60)",
      "risk": "high",
      "va": "0x46b7f0",
      "cmp": "0x43900f"
    },
    {
      "n": 9,
      "type": "killallproc",
      "semantic": "write cmd1/cmd3 into kill*.bat and execute as SYSTEM",
      "senders": [
        "Student.exe!FUN_004a3770"
      ],
      "trigger": "main-window action code 0x29 (param_1 == 0x29 in FUN_00493a80); NOT a menu item - menu items are dispatched by FUN_0049a0c0 whose callees never include 0x493a80",
      "risk": "critical",
      "va": "0x46b800",
      "cmp": "0x439037"
    },
    {
      "n": 10,
      "type": "set-teaAndStu-ip",
      "semantic": "store teacher/student IP; udp stop-deamon-multiclient; kill 4 media procs",
      "senders": [
        "StudentLogic.dll!FUN_100831b0"
      ],
      "trigger": "class session setup after login: FUN_1008d760 -> FUN_10083d20 -> FUN_10076160 (exam collect / udpSingle)",
      "risk": "medium",
      "va": "0x46b81c",
      "cmp": "0x439101"
    },
    {
      "n": 11,
      "type": "start-multiclient",
      "semantic": "launch MultiClient.exe with teaIp/stuIp on winlogon desktop",
      "senders": [
        "StudentLogic.dll!FUN_100835d0"
      ],
      "trigger": "session prep via FUN_1007fb60",
      "risk": "medium",
      "va": "0x46b878",
      "cmp": "0x4392ad"
    },
    {
      "n": 12,
      "type": "regedit-broadcast",
      "semantic": "write HKLM SOFTWARE OCloud Broadcasting",
      "senders": [
        "MultiClient.exe"
      ],
      "trigger": "broadcast state change (UDP sendto)",
      "risk": "low",
      "va": "0x46b8e8",
      "cmp": "0x439469"
    },
    {
      "n": 13,
      "type": "desktop-type",
      "semantic": "reply non-vdi / vdi",
      "senders": [
        "StudentLogic.dll!FUN_1007be60"
      ],
      "trigger": "login stage: FUN_100740f0 / FUN_10083d20",
      "risk": "low",
      "va": "0x46b930",
      "cmp": "0x4394c9"
    },
    {
      "n": 14,
      "type": "terminal-mac",
      "semantic": "reply host MAC",
      "senders": [
        "StudentLogic.dll!FUN_1007d530"
      ],
      "trigger": "login stage: FUN_10080820 (GetTerminalMac)",
      "risk": "low",
      "va": "0x46b94c",
      "cmp": "0x4395a5"
    },
    {
      "n": 15,
      "type": "idv-terminal-mac",
      "semantic": "reply IDV terminal MAC",
      "senders": [
        "MultiClient.exe"
      ],
      "trigger": "IDV terminal id report (UDP sendto)",
      "risk": "low",
      "va": "0x46b95c",
      "cmp": "0x439660"
    },
    {
      "n": 16,
      "type": "set-time",
      "semantic": "SetLocalTime",
      "senders": [
        "StudentLogic.dll!FUN_10083310"
      ],
      "trigger": "session time sync via FUN_10076160",
      "risk": "medium",
      "va": "0x46b970",
      "cmp": "0x439709"
    },
    {
      "n": 17,
      "type": "kill-deviceControl",
      "semantic": "unprotect and kill DeviceControl_x86/x64",
      "senders": [
        "UnInstall.exe"
      ],
      "trigger": "uninstaller flow",
      "risk": "medium",
      "va": "0x46b984",
      "cmp": "0x43979b"
    },
    {
      "n": 18,
      "type": "kill-student",
      "semantic": "unprotect and kill Student.exe",
      "senders": [
        "UnInstall.exe",
        "MultiMediaConfig.exe",
        "MultiMediaConfigForTradition.exe"
      ],
      "trigger": "uninstall / config save",
      "risk": "medium",
      "va": "0x46b9f0",
      "cmp": "0x4397e7"
    },
    {
      "n": 19,
      "type": "start-lissNet",
      "semantic": "launch LISSNetInfoSniffer.exe with ip/mac/filepath",
      "senders": [
        "StudentLogic.dll!FUN_10083430"
      ],
      "trigger": "LISS audit deployment",
      "risk": "medium",
      "va": "0x46ba18",
      "cmp": "0x439826"
    }
  ],
  "menu_map": {
    "source": "skin/StudentPopuoMenu*.xml (external files, NOT in .rsrc) + skin/res.config",
    "items": [
      {
        "name": "sendmsg",
        "text": "收发消息",
        "sends_9030": null
      },
      {
        "name": "stuhomework",
        "text": "学生作业",
        "sends_9030": null,
        "variant": "GeneralEducation only"
      },
      {
        "name": "submitfile",
        "text": "提交作业",
        "sends_9030": null
      },
      {
        "name": "handsup",
        "text": "电子举手",
        "sends_9030": null
      },
      {
        "name": "screen",
        "text": "屏幕录制",
        "sends_9030": null
      },
      {
        "name": "Whiteboard",
        "text": "电子白板",
        "sends_9030": null
      },
      {
        "name": "surfInternet",
        "text": "访问因特网",
        "sends_9030": null,
        "action": "launch explorer.exe with URL"
      },
      {
        "name": "openfile",
        "text": "打开接收作业",
        "sends_9030": null,
        "variant_text": "打开接收文件"
      },
      {
        "name": "openfloder",
        "text": "打开接收作业目录",
        "sends_9030": null,
        "variant_text": "打开接收文件目录"
      },
      {
        "name": "openMainDlg",
        "text": "打开主界面",
        "sends_9030": null,
        "variant": "Higher/General only"
      },
      {
        "name": "setting",
        "text": "设置",
        "sends_9030": null,
        "opens": "StuSetWnd.xml (btn_config=设置; its click -> FUN_004a2980 -> multi-config)"
      },
      {
        "name": "about",
        "text": "关于",
        "sends_9030": null,
        "variant": "Higher/General only"
      },
      {
        "name": "quit",
        "text": "退出",
        "sends_9030": null,
        "note": "constructs StuSafePassWord.xml/MainWnd.h_SafeExit UI; no direct 0x4a3b00/0x4a2980 callee (E15)"
      }
    ],
    "not_in_menu": {
      "killallproc": "triggered by action code 0x29 in FUN_00493a80 (exit/cleanup); see report 05 section 8.A"
    }
  },
  "multi_config": {
    "sender": "Student.exe!FUN_004a2980 (StuSetWnd.xml btn_config=设置) -> FUN_004a3b00",
    "exePath": "<Student.exe dir>\\MultiMediaConfigForTradition.exe 1 if RegisterType==0 else <dir>\\MultiMediaConfig.exe 1",
    "arg1_effect": "local_f58=0, local_f54=0: skips f58-gated env/file and Npcap actions; config dialogs (ShowModal) still run",
    "mmpc_launcher": "FUN_0043afa0: winlogon.exe SYSTEM primary token, active console session, lpDesktop=winsta0\\default, STARTF_USESHOWWINDOW+SW_HIDE, lpCommandLine=exePath"
  }
}
```
