# MMPC 9030 命令矩阵（工具箱短规格）

> 来源：`reports/mmpc/05_9030_COMMAND_COVERAGE.md`（2026-11-27）
> 目标：`MMPC.exe` · MD5 `4ea4493c99b2ecb52f6ecce57048be97` · SHA-256 `2588ef27…ee5437d`
> 协议：**UDP 9030**，单行 JSON `{"type":"<命令>", ...}`，≤1023 B，**无认证**、绑定 `0.0.0.0` + `::`
> 穷尽性：**恰好 19 条**（`FUN_00438b70` 内 19 级 `operator==`，每字面量唯一 xref）
> 分级：`[观测]` 静态可见 / `[推断]` 多路外推 / `[未验证]` 待定

## 命令表

| # | type | 语义 | 发送方二进制 | 触发条件 | 风险 |
|---|---|---|---|---|---|
| 1 | npd-auto | 启动 `DeviceControl_x86/x64.exe` 并把 PID 加入内核保护 | Student.exe `FUN_004bb570`；StudentLogic.dll `FUN_10082ad0`；MultiMediaConfig.exe | 学生端启动 / 网络重连 / 保存配置 | 中（拉起受保护管控进程，难杀） |
| 2 | quit-daemon | 守护开关置 0（`FUN_0043ab00(ctx,0)`） | Student.exe `FUN_004a3990`；UnInstall.exe；MultiMediaConfig.exe | 学生端主窗口初始化 / 卸载 / 保存配置 | 低 |
| 3 | daemon | 守护开关置 1 + 清 `ctx+0x120` | Student.exe `FUN_004a3990`；UnInstall.exe；MultiMediaConfig.exe | 同上 | 低 |
| 4 | multi-config | 以**登录用户身份**启动 `exePath` 指定的**任意程序** | Student.exe `FUN_004a3b00` | 学生端「安全退出」(`MainWnd.h_SafeExit`) 等 | **高**（任意路径执行） |
| 5 | vdi | `assist`+`desktop` 必填；经 `kvm` handler 走 multimedia 命名管道建 KVM/多媒体通道，回填 `result`/`client_ip` | StudentLogic.dll | 会话/多媒体通道建立 | 中（触发第三方管道交互） |
| 6 | quit | 结束 MMPC io_context（服务主体返回） | **MMPC.exe 自身** `FUN_00426300` | SCM 发 `STOP(1)`/`SHUTDOWN(5)` | 中（可远程停服务，绕过 SCM） |
| 7 | uninstall | 读 `add.map` 逐条删除 `MMC_*` 防火墙规则 | UnInstall.exe `0x413e3c` | 卸载器流程 | 中（解除防火墙管控痕迹） |
| 8 | start-teacher | **写 `TeaSide.ini [TeaSide] Flag=1`** 后以登录用户身份启动 `Teacher.exe` | Student.exe `FUN_004a3c20` | 学生端切教师端 | **高**（远程改角色 + 拉起教师端） |
| 9 | killallproc | 把 `cmd1`/`cmd3` 写入 `kill1.bat`/`kill3.bat` 并以 SYSTEM 执行 | Student.exe `FUN_004a3770` | 强打/下课等批量杀进程流程 | **最高**（等价 SYSTEM 任意命令） |
| 10 | set-teaAndStu-ip | 存 `teaIp`/`stuIp`；在 winlogon 桌面时发 UDP `stop-deamon-multiclient` + 杀 4 个多媒体进程 | StudentLogic.dll `FUN_100831b0` | 上课/收卷会话建立 | 中 |
| 11 | start-multiclient | 在 **winlogon 桌面**启动 `MultiClient.exe <teaIp> <stuIp>` | StudentLogic.dll `FUN_100835d0` | 登录前/锁屏期准备广播接收 | 中 |
| 12 | regedit-broadcast | 写 `HKLM\SOFTWARE\OCloud\Broadcasting` (DWORD) | **MultiClient.exe** `0x418f0c` | 广播开关状态变化 | 低 |
| 13 | desktop-type | 回填 `non-vdi` / `vdi` | StudentLogic.dll `FUN_1007be60` | 信息查询 | 低 |
| 14 | terminal-mac | 回填本机 MAC | StudentLogic.dll `FUN_1007d530` | 登录/取终端标识 | 低（信息泄露） |
| 15 | idv-terminal-mac | 回填 IDV 终端 MAC（与 #14 不同取值函数） | **MultiClient.exe** `0x42da26` | IDV 终端标识上报 | 低（信息泄露） |
| 16 | set-time | 改系统时间（`SetLocalTime`） | StudentLogic.dll `FUN_10083310` | 会话建立时校时 | 中（可用于绕过时间校验） |
| 17 | kill-deviceControl | 解除保护并强杀 `DeviceControl_x64/x86.exe` | **UnInstall.exe** `0x413b2c` | 卸载器流程 | 中 |
| 18 | kill-student | 解除保护并强杀 `Student.exe` | **UnInstall.exe** `0x413bfc`；MultiMediaConfig.exe；MultiMediaConfigForTradition.exe | 卸载 / 保存配置后让学生端重载 | 中 |
| 19 | start-lissNet | 以登录用户身份启动 `LISSNetInfoSniffer.exe <ip> <mac> <filepath>` | StudentLogic.dll `FUN_10083430` | LISS 抓包审计部署 | 中（部署内容审计器） |

## 关键结论（给界面加列时要用的）

1. **19 条即全部**：不存在第 20 条；`type` 之外无整数/前缀分派。
2. **`vdi` 是唯一多键命令**：`assist` + `desktop` 必填，内部还有 `kvm` 分派键。
3. **9030 无认证**：`type` 即命令，不校验来源地址、不校验 `vender_id`（`oseasy.mmc.udp` 只是 MMPC 自己外发时填的标记，MMPC 从不校验它）。
4. **角色开关不可逆**：远程只能 `Flag=1`（`start-teacher`）；**没有任何远程命令能写 `Flag=0`**。
5. **`Flag` 只在 MMPC 启动时读一次**：写 `Flag=0` 后必须重启 MMPC 才真正变学生端。
6. **`Teacher.exe` / `MainLogic.dll` 不是 9030 发送方**（缓存全量无命令字面量）。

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
      "trigger": "student start / net reconnect / config save",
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
      "semantic": "launch arbitrary exePath as logged-on user",
      "senders": [
        "Student.exe!FUN_004a3b00"
      ],
      "trigger": "student safe-exit (MainWnd.h_SafeExit)",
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
      "cmp": "0x438e1a",
      "extra_keys": [
        "assist",
        "desktop"
      ],
      "internal_key": "kvm"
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
      "trigger": "switch to teacher side",
      "risk": "high",
      "va": "0x46b7f0",
      "cmp": "0x43900f",
      "writes_flag": 1
    },
    {
      "n": 9,
      "type": "killallproc",
      "semantic": "write cmd1/cmd3 into kill*.bat and execute as SYSTEM",
      "senders": [
        "Student.exe!FUN_004a3770"
      ],
      "trigger": "mass process kill flows",
      "risk": "critical",
      "va": "0x46b800",
      "cmp": "0x439037"
    },
    {
      "n": 10,
      "type": "set-teaAndStu-ip",
      "semantic": "store teacher/student IP; send udp stop-deamon-multiclient; kill 4 media procs",
      "senders": [
        "StudentLogic.dll!FUN_100831b0"
      ],
      "trigger": "class/exam session setup",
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
      "trigger": "pre-login broadcast prep",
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
      "trigger": "broadcast state change",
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
      "trigger": "query",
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
      "trigger": "login / terminal id",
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
      "trigger": "IDV terminal id report",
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
      "trigger": "session time sync",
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
  ]
}
```
