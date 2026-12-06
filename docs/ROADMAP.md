# 未来开发清单

这份清单只记**已知但故意没做**的事 —— 它们不该散落在 README 各版的说明里被忘掉，
也不该混进 issue 里等别人重新发现。每条都写清：现状 / 为什么没做 / 真要做怎么做 / 验收标准。

> 想做的时候按条目名在 README 里 grep 一下，通常能翻到当时为什么停在这里。

---

## 1. 让自绘页签条读取系统主题（uxtheme / msstyle）

**现状**：`PageTabs`（`oseasy_toolkit/app/gui/pages/mmpc9030/agent/pagetabs.py`）是
`tk.Frame` + `tk.Label` 自绘的。它**不经过 uxtheme**，所以无论系统装了什么主题（包括
Rectify11 这类把 Win32 底片改成深色的魔改 msstyle），它都不会变 —— 而 `ttk` 的控件
（`vsapi` 元素）会。这就是「Tk 程序整体变深、只有页签条还是浅蓝」的原因。

**为什么没做**：ttk 的 `vsapi` 元素已经把「读主题 + 9 宫格 + 每状态位图 + DPI + 主题变更」
全做完了；自己重写等于用 Python 再实现一遍绘制层，而唯一独占的收益只有「✕ 能长在页签内部」。

**三条可选路线**（代价差一个数量级）：

| 路线 | 做法 | 代码量 | 拿到什么 | 主要风险 |
| --- | --- | --- | --- | --- |
| A′ 只换配色 | 颜色改成 Windows 系统色名（`SystemButtonFace` / `SystemWindow` / `SystemWindowText` / `SystemGrayText` / `SystemHighlight`），Linux 上 `winfo_rgb` 探测失败就回退现值 | ~60 行 | 配色跟随（无渐变/圆角） | 前提是主题真的改了系统色；`GetSysColor` 不是深色则无效 |
| B′ 原生页签 + 贴片 | 页签本体用 `ttk.Notebook`，✕ 作为页签**文字后缀**（命中区按字体度量算），＋ 用 `ttk.Button` 贴 `bbox(最后一个页签)` | ~120 行 | 形状/渐变/hover 全跟随 | 位置要随 `<<NotebookTabChanged>>`/`<Configure>` 重排 |
| C 取位图回 Tk 画 | `GetThemeBitmap` 取每状态位图 → `PhotoImage`，9 宫格自己切（`GetThemeMargins`） | ~300~400 行 | 位图外观 | 主题变更/DPI 变化要重建；圆角 alpha 要自己算 |

**不建议**：用 ctypes 直接 `DrawThemeBackground` 往 Tk 的 DC 上画（要么和 Tk 重绘抢时序，
要么自建 HWND + `WNDPROC` —— 那等于在 Python 里写原生控件，且异常逃出 `WNDPROC` 会杀进程）。

**开工前先跑探测**（Windows，只读）：

- `user32.GetSysColor(COLOR_BTNFACE/COLOR_WINDOW)` 是否深色 → 决定 A′ 有没有意义；
- `uxtheme.GetThemeBitmap(h, TABP_TABITEM, TIS_SELECTED, TMT_DIBDATA, GBF_DIRECT, &bmp)`
  是否返回位图 → 决定 C 可不可行（全是「无位图」说明该主题用矩形+纯色画页签，A′ 就够）；
- `GetThemeColor(h, TABP_TABITEM, TIS_SELECTED, TMT_FILLCOLOR)` 是否有值。

**验收**：装 Rectify11（或等效魔改主题）后截图，页签条与相邻 `ttk` 控件的底色/文字/圆角一致；
Linux 上回退到现有浅色外观且 23 张截图不出现跨平台差异。

---

## 2. 页签栏的溢出与排序

**现状**：页签只往右排，不换行也不滚动；页签一多（>8 个）会被父框裁掉，末尾的 ＋ 也会被裁。
也没有拖动排序 / 双击空白处新建。

**为什么没做**：`AGENT_MAX_TARGETS = 8` 之下，单目标开 8 个页签已经很少见；先留着观察。

**真要做**：页签行加横向滚动（左右各一个 `ttk.Button` 或按住中键拖动），拖动排序用
`<B1-Motion>` + `place` 预览，落点用 `x` 坐标算插入位。

**验收**：开 20 个页签后 ＋ 仍可见可点；拖动排序后 `_pages` 顺序与显示一致。

---

## 3. 老 Agent 的 INFO 字段缺失

**现状**：`OverviewPage._fetch` 只做长度保护（缺的字段显示 `—`），没有在真机上制造过
「INFO 少于四段」的老版本 Agent，也没验证过 `PWD` 不存在时的表现。

**真要做**：把 `templates_py.py` 的 INFO 字段顺序当成协议常量，配一份「三段 INFO」的假 Agent，
断言概览页不抛异常、缺的字段显示 `—`、日志里给一句「目标机 Agent 版本较旧」。

---

## 4. vista 主题的真机观感

**现状**：`docs/` 里 23 张截图全部在 Linux/Xvfb 的 **clam** 主题下拍。Windows 的 vista 主题
（含魔改深色主题）从未截过图，README 只能写「观感需真机确认」。

**真要做**：在 Windows 上跑一遍 `python3 scripts/shots.py`（需要 Pillow），另存一套
`docs/win/` 截图，README 里并排展示 clam / vista 两套。

**验收**：两套截图都能在 README 里点开，且 diff 只体现在颜色与圆角上，布局一致。

---

## 5. ARP「恢复」缺一个可复制的兜底命令

**现状**：投毒后点「恢复」是按方向重发正确 ARP 帧；但如果当时不知道真实 MAC（`restorable=False`），
只能等对方缓存过期。1.28.4 又发现「受害机列表混进本机地址」会把自己的网关改掉，
修复是**阻止**，但已经中毒的机器仍需要手工恢复。

**真要做**：在 ARP 页加一行「本机恢复命令」，按当前网卡与网关生成并允许复制：

```bat
netsh interface ip delete neighbors "以太网" 192.168.1.1
arp -d 192.168.1.1
```

**验收**：故意投毒本机后用这条命令能立刻恢复；界面上给出的是**本机**网卡名与网关，不是受害机的。

---

## 6. 多目标上限的压力验证

**现状**：`AGENT_MAX_TARGETS = 8` 只是个数上限，没有测过 8 台同时在线时的内存与线程数
（每目标各一条心跳线程 + 一份 HTTP/反连服务）。

**真要做**：用 8 个假 Agent 起满，记录 `RSS`、线程数、5 分钟内的 `PING` 成功率；
再确认关闭第 3 台时它的线程确实退出（`threading.enumerate()` 里不残留）。

---

## 7. 把抓屏桥到登录会话（会话 0 的 Agent 怎么拿到用户桌面）

**现状**：Agent 由 MMPC 服务拉起 → 运行在 **会话 0**（SYSTEM）。会话 0 没有交互桌面，
`GetDC(0)`/`BitBlt`/`CopyFromScreen` 要么失败、要么只给一张全黑图。1.28.6 只做到
「检测出来并说清楚」，没有解决。

**为什么不能直接跨会话抓**：Windows 按会话隔离 window station 与 desktop，
`WinSta0` 属于登录会话，会话 0 只有 `Service-0x0-3e7$`。Desktop Duplication（DXGI）只能抓
**本会话**同一输出；`PrintWindow`/`BitBlt` 也只能作用于自己 window station 的窗口。
所以没有「读别人帧缓冲」的 API —— 必须让代码**在目标会话里执行**。

**三条路线**：

| 路线 | 做法 | 前提 | 代价 |
| --- | --- | --- | --- |
| A 会话内再起一份 Agent | `WTSGetActiveConsoleSessionId` → `WTSQueryUserToken` → `DuplicateTokenEx` → `CreateProcessAsUser(..., lpDesktop="winsta0\\default")` 拉起同一份脚本，形成第二条反连 | SYSTEM + `SE_TCB_NAME` / `SE_ASSIGNPRIMARYTOKEN` / `SE_INCREASE_QUOTA`（LocalSystem 默认具备）；有登录用户 | 工具要支持「同一主机的第二条连接」：现在 `AgentListener._accept` 只接第一个就退出，得改成多连接 + 会话列表 |
| B 一次性助手 + 文件中转 | 同样用 WTS + `CreateProcessAsUser` 拉起一个 15 行的 PS 抓屏脚本 → 写 `C:\Windows\Temp\oe_shot_<rnd>.png` → 会话 0 的 Agent 等文件出现后读出来回传 | 同 A | Agent 端约 +80 行；要处理超时、清理、目标机 Temp 的 ACL |
| C 计划任务 `/it` | `schtasks /create /tn ... /tr "..." /sc once /st 00:00 /it /ru <控制台用户> /f` → `/run` → 轮询文件 → `/delete /f` | 组策略没禁 `Task Scheduler`；目标有登录用户；`/it` 任务的密码要求随版本/策略而变 | 代码最少，但失败模式最多（任务残留、`/ru` 密码、策略拦截） |

**开工顺序**（每一档都要真机验，串行做）：

1. 在目标机手工跑一遍路线 C 的命令（docs/CHANGELOG.md §80 里那条 `for /f` + `schtasks`），确认能不能拿到非黑图；
2. 若 C 通：把 C 写进 Agent 的 `SHOT` 分支（会话 0 时走桥，否则走直抓），并给 `SHOT` 加**硬超时**（建议 12 秒），
   失败仍回原来那句人话，绝不把主循环卡住；
3. 若 C 不通（策略/密码）：实现 B（`CreateProcessAsUser`），做法与 C 相同，只是换启动方式；
4. 只有当「每台机器要同时看两个会话」变成真需求时，才值得做 A（监听器改成多连接）。

**验收**：

- 目标机有登录用户且 Agent 在会话 0：`SHOT` 返回**非黑**的 PNG，尺寸等于 `[Windows.Forms.SystemInformation]::VirtualScreen`；
- 没有登录用户（登录界面）：必须回一句「当前没有登录用户，截不到桌面」，而不是黑图或超时；
- 连续实时抓 30 秒（间隔 1 秒）：不残留计划任务、不残留临时文件、Agent 主循环不阻塞；
- 全部失败路径都在 12 秒内返回。

**为什么 1.28.6 没直接做**：这段代码只能在 Windows 上验证；一旦写错，`SHOT` 会从
「立刻报错」变成「卡住直到超时」，比现在更糟。先把检测与文案落地，桥接按上面的顺序来。

---

## 8. 真正切到 SYSTEM（本机 GUI 与目标会话）

**现状**：1.28.7 只做「提权自检」——显示当前身份、是否管理员、构建号是否落在
CVE-2026-69451 的受影响区间、以及该走哪条路。真正换身份没做。

**两条互不相干的需求**：

### A 本机 GUI 以 SYSTEM 运行（管理员起步，不需要漏洞）

> **1.28.8 已实现**：`platform/win/elevate.py` 的两阶段引导 + 菜单「文件 → 尝试提权 → 以 SYSTEM 重启」（1.28.10 收进二级菜单）；下面的设计保留作为对照，**尚未在真机上验过**。

不能直接用 `schtasks /ru SYSTEM` 或建服务：那会落到**会话 0**，界面根本看不见
（和抓屏卡住是同一个原因，见第 7 条）。可行做法：

1. `OpenProcess(winlogon.exe 的 pid)` → `OpenProcessToken` → `DuplicateTokenEx(TokenPrimary)`；
2. 用 `CreateProcessAsUser` 带 `STARTUPINFO.lpDesktop = "winsta0\\default"` 启动本工具；
3. 前提：管理员 + `SeDebugPrivilege`（可自行启用）、目标进程不是 PPL。

**验收**：点「以 SYSTEM 重启」后，标题栏/日志显示 `nt authority\system`，界面仍在可见桌面；
随后一个 SYSTEM-only 操作（例如读 `C:\Windows\System32\config\SAM` 的备份）能成功。

### A2 本机 GUI 以 TrustedInstaller 运行（1.28.9 已实现，待真机验证）

> `platform/win/trusted.py` + 菜单「文件 → 尝试提权 → 以 TrustedInstaller 重启」+ `--as ti` / `--probe`。
> 上半段仍走 A 那条「管理员 → SYSTEM」的计划任务，只是阶段 2 换的令牌不同。

比 SYSTEM 多出来的必要性：CBS / `Windows\servicing` / WinSxS 的 ACL 里写的是
`NT SERVICE\TrustedInstaller`，SYSTEM 也进不去。做法是「复制它的令牌」而不是「抢它的进程」：

1. TI 是**手动启动**的服务，先 `sc start TrustedInstaller` 并轮询 `sc queryex` 拿 PID；
2. `OpenProcess` + `OpenProcessToken` + `DuplicateTokenEx(TokenPrimary)`（要 SeDebug）；
3. 令牌会话是 0，`SetTokenInformation(TokenSessionId=控制台会话)`（要 SeTcb）；
4. `CreateProcessAsUser(lpDesktop="winsta0\\default")`（要 SeAssignPrimaryToken/SeIncreaseQuota）。

**验收两条**（分开验，先验令牌再验窗口）：
- `python main.py --elevate-system --as ti --probe` → `logs/trusted_probe-*.log` 里 `whoami /all`
  的账户行是 `nt service\trustedinstaller`；
- 菜单「以 TrustedInstaller 重启」→ 新窗口里 `whoami` 是 TI，且能打开 `C:\Windows\WinSxS\` 下
  的目录（SYSTEM 打开会拒绝访问）。

**已知风险**：TI 令牌的组里没有交互式用户的桌面权限，`winsta0\default` 的 ACL 若不接受这个
SID，进程会起来但没有窗口 —— 所以先跑 probe 路线；失败时再考虑给窗口站加 ACE（需在会话 1
里做，阶段 2 在会话 0 够不到，暂未实现）。

**已知失败模式**：UAC 未提权（拿不到 winlogon 句柄）、杀软拦令牌复制、PPL 保护（1809+ 默认开启）。

### B 目标机：把 Agent 自己换成 SYSTEM 并保持同一条连接

需要监听器支持「同一主机的第二条连接」（第 7 条路线 A），或者用第 7 条路线 B 的
「SYSTEM 侧执行单条命令 + 文件回传」。后者已经可用：文件窗格上传 + 命令终端 `EXEC`，
只是拿不到「整条会话都是 SYSTEM」。

**验收**：目标机上 9030 投放的 Agent 若是普通用户身份，点一次按钮后，新会话的 `whoami` 是
`nt authority\system`，且旧会话不断、不重投。
## 9. 接管真实学生端的 9003 连接（D 路，暂缓）

**动机**：教师端按「对端 IP:0」登记会话（见 `docs/analysis/scan-drop-rootcause.md` §2.5），同 IP 的
新连接会先踢旧连接。1.28.16–1.28.17 试过「复用一条我们自己建立的会话」，但那要求工具自己就是
教师端眼里的那台学生；教学现场跑着真实 `Student.exe`，这条路退化成「换源 IP 新建连接」
（1.28.16 已实现，高级页「源 IP」）。若要真正做到「零新连接、零额外学生」，只能借用**真实学生端
那条**连接。

**为什么现在不做**：要往学生端进程里注入代码，失败会把它或它的连接搞断——那正是最需要保护的对象；
杀软/EDR 会拦；还要跟着学生端版本长期同步。1.28.18 已把工具箱里的实验实现整块移除，只留这份计划。

### 技术前提（2026-12 评估结论）

1. **句柄复制不等于能用**：`DuplicateHandle` 拿到的 AFD 句柄在本进程 `send()` 会报 `WSAENOTSOCK`
   ——Winsock 的 socket 上下文挂在创建它的进程里。唯一文档化的做法是在**目标进程内**调
   `WSADuplicateSocket(fd, 0, &info)`，把 `WSAPROTOCOL_INFO` 传回本进程
   `WSASocket(FROM_PROTOCOL_INFO)`；另有未文档化的 `NtDeviceIoControlFile(AFD_SEND)` 直发路线，
   版本脆弱、不采用。
2. **帧边界必须先解决**：教师端登记完成后立刻读 16 字节帧头（`FUN_1009f230` → `FUN_1009bed0`，
   读头 `FUN_1009bcb0`、读体 `FUN_1009bb90`）。往学生连接里塞裸字节会被当成帧头 → 读头报错 →
   教师端按「异常断开」处理（发 `0x56` → shutdown → close），等于亲手踢掉真学生。因此只能注入
   **完整合法帧**，且要与学生端自身的发送互斥（建议 hook `WS2_32.send` / `WSASend`，在调用边界
   整帧写入）。
3. **崩溃入口未知**：参考载荷是「裸路径 + 裸 JPEG 十六进制」，它有效很可能因为畸形字节喂进了
   读头/读体。若缺陷就在畸形头解析里，合法帧永远复现不了，本方案结构性不可行——**这是必须先验的
   第一件事**。

### 若要启动，按这个顺序

1. 实验机用 Frida attach `Student.exe`，hook `WS2_32.send`，记录 fd 与前 16 字节，确认帧头结构；
2. 用 `NativeFunction` 在同一 socket 上插入一整帧（`0x0D` 的 `Path`、`0x58` 的路径各试一次），
   观察三件事：教师端是否崩、真学生会话是否保持、教师端是否报帧错；
3. 只有「崩 + 会话保持 + 无帧错」同时成立，才考虑写成注入器（DLL + `WSADuplicateSocket` 路线）；
4. 注入器必须一键卸载、失败回滚、默认关闭，绝不进主流程。

### 验收

- 教师端崩溃，且监控画面里**本机那一格保持最后一帧、不出现掉线**；
- `Student.exe` 进程未被结束、连接未被重建（教师端 `NodeManager accept` 日志无该 IP 的新记录）；
- 卸载后学生端功能（心跳、截屏、禁用）恢复正常。

### 风险

注入失败或被拦 → 学生端崩溃/掉线；畸形帧被教师端当攻击 → 断连并记录；版本差异导致 hook 失效；
EDR 告警。**结论：除非「零额外学生」是硬需求，否则继续用「临时 IP」方式。**
