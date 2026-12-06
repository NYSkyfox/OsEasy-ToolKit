# Os-Easy 配置工具（MultiMediaConfigForTradition.exe）落地规格

> 用途：给工具箱「OsEasy 配置」页签直接生成表单控件用。**只写实现需要的事实**，完整逆向与证据见
> `reports/others/09_MULTIMEDIACONFIG_REVERSE.md`。
> 样本：`MultiMediaConfigForTradition.exe`（PE32，sha256 `d7dfd4d4…fa9cdfa3`）

---

## 1. 一句话

读 `<安装目录>\skin\core.conf` → 改 11 个业务键 → **整体重写**该文件（键按 ASCII 升序、CRLF、`/k/v/` 每行一条）→ **重算 `/MD5/`** → 写 `TeaSide.ini` 的 `[TeaSide]Flag=0` → 杀学生端进程使其重载。

---

## 2. 键 → 控件 → 取值（14 键全表）

| 键 | 界面中文标签（原文） | 控件名 | 类型 | 默认 | 取值域 | 写盘时机 |
|---|---|---|---|---|---|---|
| `RemoteIp` | 网络地址： | `ip1``ip2``ip3``ip4` / `remote_ip` | str | `0.0.0.0` | 每段 0–255；IPv6 ≤39 字符 | 点保存，且手动模式 |
| `channel` | 网络频道： | `SetChannelEdit`+`up1``down1` | int | `5` | **1–30** | 点保存，且自动模式 |
| `SearchType` | 自动检测 / 手动设置 | `Automatic`/`Manual` | int | 按现配置 | 0=手动, 1=自动 | 点保存，恒写 |
| `IpProto` | 选择IP协议 | `ipv4`/`ipv6` | int | 按现配置 | **0=IPv4, 6=IPv6** | 点保存，恒写 |
| `GeneralEducation` | 高教场景 / 普教场景 | `genneral`/`genneral1` | int | 按现配置 | 0=高教, 1=普教 | 点保存，恒写 |
| `IpAddressFilter` | 本机IP匹配项 | `stu_multi_ip`→`mask_str` | str | 空 | 自由文本 | 点保存，且 side==2 |
| `Limit` | 安装行为管控 | `Limit` | int | 0 | 0/1 | 点保存，恒写 |
| `ShowStuMainDlg` | 学生端显示主面板界面 | `ShowStuMainDlg` | int | 1 | 0/1 | 点保存，恒写 |
| `StuAutoStart` | 开机时自动启动 | `AutoStart` | int | 1 | 0/1（受上一项门控） | 点保存，恒写 |
| `StuNavPos` | 学生自助栏位置 | `PosTop`/`PosRight`/`PosHide` | int | 0 | 0=顶部 1=右侧 2=隐藏 | 点保存，恒写 |
| `StuNavShow` | 学生自助栏显示 | `ShowMove`/`ShowPush` | int | 0 | 0=触碰弹出 1=按压拖出 | 点保存，恒写 |
| `MD5` | （无控件） | — | md5 | 算 | 32 字符 | **每次保存重算** |
| `LogLevel` | （无控件） | — | str | `info` | — | **只读**（启动期读一次） |
| `ChannelSwith` | （无控件；=1 显示「提示：频道在当前环境，设置将不生效」） | `channel_prompt1` | int | 1 | 0/1 | **只读** |

**其余 79 个键本工具不解析、不改动、原样透传**（含 `/ConnectPort/9003`、`/MultiCastPort/7778`、`/UdpMessageControllerPort/8040`、`/FileTransferPort/9100`、`/Password/`、`/DaasShutdownPassword/` …）。

---

## 3. 文件读写流程（伪代码）

```python
# ---------- 读 ----------
def load():
    p = "skin/core.conf"                       # 0x4a657c（备用 "..\skin\core.conf" 0x4a6614）
    m = {}                                     # std::map → 天然按 key 升序
    for line in open(p, "rb").read().split(b"\r\n"):   # getline，文本模式
        parts = line.split("/")                # 两次切分：段1=key 段2=value
        m[parts[1]] = parts[2]                 # 其它段忽略；空行/注释行 → 丢弃
    return m

# ---------- 写 ----------
def save_core(m):
    # ① 重算 MD5（0x420910 / 0x416cf0）
    acc = "".join(k + v for k, v in sorted(m.items()) if k != "MD5")
    dig = md5(acc.encode())                    # 16 字节
    m["MD5"] = "".join(TBL[dig[i] >> 4] + TBL[dig[i] & 0xF] for i in range(16))
    # ② 整体截断重写
    with open("skin/core.conf", "w", newline="\r\n") as f:
        for k in sorted(m):                    # std::map 迭代序
            f.write(f"/{k}/{m[k]}/\r\n")

TBL = "NPQR6STU7VWX8YZ9"                       # hex 0..f → 字符，一一对应

# ---------- 保存后的副作用 ----------
def after_save(side, ip_proto, limit_selected, argv_flag):
    # ① Limit 勾选 + argv[1]=="0"（安装流程）才装：Npcap + DriverInstall(FbdATS/easyusbflt/
    #    ProcFireWall/OeNetLimit)。正常双击运行 argv_flag=0 → 这一段不执行（§11.4）。
    if limit_selected and argv_flag:
        winexec("<x86|x64>/npcapSetup.exe")
        winexec("DriverInstall.exe /S /OPT=install /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit")
    # ② 恒执行：FUN_00416ee0 返回的是 dwPlatformId，NT 系恒为 2（§11.2）
    if platform_id() == 2:
        winexec("Windows6.1-KB3033929-x64.msu")
    ini = "TeaSide.ini"                        # [TeaSide] Flag=0  → 本机是学生端
    write_private_profile_string("TeaSide", "Flag", "0", ini)
    udp_send("::1" if ip_proto == 6 else "127.0.0.1", 9030, '{"type":"kill-student"}')
    for name in ["FileTransferClient.exe", "DeviceControl_x64.exe", "DeviceControl_x86.exe",
                 "MultiClient.exe", "MacRender.exe", "AudioRender.exe", "AudioRecordSender.exe",
                 "AudioPlayRender.exe", "MultiRender.exe", "ScreenSender.exe", "SharedDesktop.exe",
                 "student.exe", "StudentScreenHelper.exe", "ScreenRender.exe", "OePainter.exe",
                 "Barrage.exe"]:
        kill_by_name(name)                     # Toolhelp + OpenProcess + TerminateProcess
```

**写盘时机**：**只有在主窗口点「保 存」后统一写一次**（`ShowModal` 返回非 0 → 顺序写 7 组键 → 落盘）。改控件本身不落盘。

---

## 4. `/MD5/` 结论（必须复刻）

- 算法：`MD5( 所有 key≠"MD5" 的 (key+value) 拼接 )` → 16 字节 → 每字节 **高半字节在前** 查表 `NPQR6STU7VWX8YZ9` → 32 字符。
- 拼接顺序：**键的 ASCII 字典序**（不是文件行序；官方写出的文件本来就是字典序，两者等价）。
- 已与本项目既有结论**逐项比对一致**（字符集、半字节次序、键+值直接拼接、排除 MD5 自身）。
- **本工具读取时不校验 `/MD5/`，只在保存时重算并覆盖**；所以「改配置不重签」不会被它拦，但学生端可能校验 → **本项目的实现必须重签**。

## 5. `/Password/` 结论（不要复刻）

- 本工具**完全不处理** `/Password/`（也不处理 `/DaasShutdownPassword/`）：无相关常量、无 Mash/DES/HMAC 调用进保存链。
- 它把 `/Password/…/` 当普通键读入并原样写回（值不变，位置按字典序重排）。
- 结论：**改这些键不会让退出密码失效**；工具箱不需要内嵌 passphrase，也不应该试图在本页签设置退出密码（该功能属 Student.exe 链路）。

---

## 6. 复刻清单

**要复刻（行为等价）**

1. 解析：逐行按 `/` 切分取 key/value；**未知键全部保留**（本项目可保留行序，比官方更安全）。
2. 写回：`/k/v/` 每行一条、CRLF、整体重写，ASCII 升序（为与官方逐字节一致）。
3. **重算 `/MD5/`**（§4）。
4. `TeaSide.ini` → `[TeaSide]Flag=0`。
5. 取值域约束：频道 1–30、IPv4 每段 0–255、IPv6 ≤39 字符；`IpProto` 用 0/6。
6. 「学生端要重启」的语义：杀掉上面 16 个进程让它们重载（可做成可选按钮，不要默认静默杀）。

**不要复刻（副作用/危险行为）**

1. `WinExec("Windows6.1-KB3033929-x64.msu")` —— 官方**每次保存都会尝试**（判据是 `dwPlatformId`，NT 恒 2，见 §11.2）。
2. 无条件强杀 15 个进程（无提示、无确认）——本项目改为需要用户点击的按钮。
3. `Limit` 置 1 时联动 `FUN_0041f6c0` 装 Npcap + DriverInstall —— 官方只在 argv 带 `0` 时真正执行，工具箱一律不装（§11.4）。
4. 单实例事件 `MultiMediaConfigForTraditionEvent`（本项目需要能重复打开）。
5. 保存失败/无备份的写盘方式：**本项目用「临时文件+原子替换+备份 `core.conf.bak`」**（官方无任何备份）。
6. `side` 判定依赖网卡探测（`side` = 本机 IP 个数，取不到就报错退出）——工具箱不设这个门槛，`IpAddressFilter` 永远可填。

## 6.1 工具箱落地：与官方不同的三处「有意差异」

| 项 | 官方 | 工具箱（`app/gui/pages/oseasy_config`） | 理由 |
|---|---|---|---|
| `IpAddressFilter` | 仅当 `side==2`（本机 ≥2 个 IP）才显示并写 | 永远可填、永远写 | 本项目不做网卡探测；填写即写出 |
| 「让改动生效」 | 直接杀 15 个进程 + 发 `kill-student` | 「结束学生端进程」需确认；另设「重启 MMPC 服务」 | 被杀进程由 MMPC 守护会重拉，且角色（TeaSide.ini）根本不在这条路径上生效 |
| `TeaSide.ini` 生效 | 官方写完即算完（它自己也只影响下次服务启动） | 保存后显式提示「需重启 MMPC 服务」，并显示当前角色 | `Flag` 只在 MMPC 服务启动时读一次（05 报告 §310），不提示会让人以为改完就变了 |
| 网络区交互 | `Automatic` / `Manual` 同组单选，选自动时 IP 区隐藏、选手动时频道不可用 | 两个 `Radiobutton` 同一变量，**勾哪行另一行整行置灰**（`NetworkSection`） | 官方只写被选中那一半，两边都能填等于骗用户 |

**页面上两组「看着像配置、其实要重启服务」的项**：

1. `TeaSide.ini [TeaSide] Flag` —— 本机角色，MMPC 启动期读一次；
2. `Limit` —— MMPC 在「学生→教师」分支里读它，决定要不要发 9030 `npd-auto` 拉起 DeviceControl。

`core.conf` 其余 11 键由学生端各进程在**自身启动时**读取，所以「结束学生端进程」对它们是有效的；这两项不是。

---

## 7. 键表 JSON（可直接生成表单）

```json
[
  {
    "key": "RemoteIp",
    "label": "网络地址：",
    "kind": "str",
    "default": "0.0.0.0",
    "range": "IPv4: 四段 0-255；IPv6: 长度<=39",
    "note": "控件 ip1/ip2/ip3/ip4(IPv4, 中间三个点标签 label1-3) 或单框 remote_ip(IPv6)。仅 SearchType=0(手动) 时写；自动模式不写、保留原值。IPv6 超 39 字符弹「IP格式错误!」。"
  },
  {
    "key": "channel",
    "label": "网络频道：",
    "kind": "int",
    "default": "5",
    "range": "1..30",
    "note": "控件 SetChannelEdit（数字键盘 only）+ 加减按钮 up1/down1（步进夹 1..30）。只在 SearchType=1(自动检测) 时写；手动模式保留原值。core.conf 里是十进制字符串。"
  },
  {
    "key": "SearchType",
    "label": "自动检测 / 手动设置",
    "kind": "int",
    "default": "1",
    "range": "0=手动设置, 1=自动检测",
    "note": "同组单选 Automatic/Manual。每次保存都写。"
  },
  {
    "key": "IpProto",
    "label": "选择IP协议（说明：教师机和学生机IP协议需一致）",
    "kind": "int",
    "default": "0",
    "range": "0=IPv4, 6=IPv6",
    "note": "单选 ipv4/ipv6。注意取值是 0/6 而非 0/1（读侧判断 ==6）。每次保存都写。"
  },
  {
    "key": "GeneralEducation",
    "label": "选择教学场景（高教场景 / 普教场景）",
    "kind": "int",
    "default": "0",
    "range": "0=高教场景, 1=普教场景",
    "note": "单选 genneral/genneral1。每次保存都写。"
  },
  {
    "key": "IpAddressFilter",
    "label": "本机IP匹配项（说明：当学生机存在多个ip或网卡时，通过该字符串匹配绑定的ip.）",
    "kind": "str",
    "default": "",
    "range": "自由文本，无显式长度校验",
    "note": "控件 stu_multi_ip 下的 mask_str。仅 side==2 时写。"
  },
  {
    "key": "Limit",
    "label": "行为管控 / 安装行为管控",
    "kind": "int",
    "default": "0",
    "range": "0=不安装, 1=安装",
    "note": "控件 Limit（组 control_limit/text_limit）。关联动作：置 1 时会调 FUN_0041f6c0（疑为安装管控组件）；命令行 argv[1]==\"0\" 会抑制该动作。每次保存都写。"
  },
  {
    "key": "ShowStuMainDlg",
    "label": "学生机主面板设置 / 学生端显示主面板界面",
    "kind": "int",
    "default": "1",
    "range": "0=否, 1=是",
    "note": "勾选框 ShowStuMainDlg。取消勾选会同时强制 StuAutoStart=0 并让 AutoStart 不可勾。每次保存都写。"
  },
  {
    "key": "StuAutoStart",
    "label": "开机时自动启动",
    "kind": "int",
    "default": "1",
    "range": "0=否, 1=是",
    "note": "勾选框 AutoStart。受 ShowStuMainDlg 门控。每次保存都写。"
  },
  {
    "key": "StuNavPos",
    "label": "学生机悬浮框位置 / 学生自助栏位置",
    "kind": "int",
    "default": "0",
    "range": "0=顶部(PosTop), 1=右侧(PosRight), 2=隐藏(PosHide)",
    "note": "三个单选，点击即改内存字段。每次保存都写。"
  },
  {
    "key": "StuNavShow",
    "label": "学生自助栏显示",
    "kind": "int",
    "default": "0",
    "range": "0=触碰弹出(ShowMove), 1=按压拖出(ShowPush)",
    "note": "两个单选。每次保存都写。"
  },
  {
    "key": "MD5",
    "label": "（无界面控件）",
    "kind": "md5",
    "default": "自动计算",
    "range": "32 字符，字符集 NPQR6STU7VWX8YZ9",
    "note": "每次保存由工具重算并覆盖：拼接所有 key!=MD5 的 (key+value)，按 **键字典序**，MD5 后每字节高半字节→低半字节查表。复刻时必须照做，否则学生端可能判定配置被篡改。"
  },
  {
    "key": "LogLevel",
    "label": "（无界面控件）",
    "kind": "str",
    "default": "info",
    "range": "info/debug/…",
    "note": "启动期只读（wWinMain 起手读一次）。本工具不写。"
  },
  {
    "key": "ChannelSwith",
    "label": "（无界面控件；==1 时显示「提示：频道在当前环境，设置将不生效」）",
    "kind": "int",
    "default": "1",
    "range": "0/1",
    "note": "只读判断，控制 channel_prompt1 显隐。本工具不写。"
  }
]
```
