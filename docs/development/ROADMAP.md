# 开发路线

这份清单只记录**当前尚未实现、未来可能推进**的事项。已实现的能力从清单中移除，以当前代码和工具开发文档为准。每条写清：现状 / 为什么暂未做 / 实现思路 / 验收标准。

> 想做的时候按条目名在 README 里 grep 一下，通常能翻到当时为什么停在这里。

---

## 1. 让自绘页签条读取系统主题（uxtheme / msstyle）

**现状**：`PageTabs`（`oseasy_toolkit/app/gui/theme/tabs.py`）是
`tk.Frame` + `tk.Label` 自绘的。它**不经过 uxtheme**，所以无论系统装了什么主题（包括
Rectify11 这类把 Win32 底片改成深色的魔改 msstyle），它都不会变 —— 而 `ttk` 的控件
（`vsapi` 元素）会。这就是「Tk 程序整体变深、只有页签条还是浅蓝」的原因。

**为什么没做**：ttk 的 `vsapi` 元素已经把「读主题 + 9 宫格 + 每状态位图 + DPI + 主题变更」
全做完了；自己重写等于用 Python 再实现一遍绘制层，而唯一独占的收益只有「 能长在页签内部」。

**三条可选路线**（代价差一个数量级）：

| 路线 | 做法 | 代码量 | 拿到什么 | 主要风险 |
| --- | --- | --- | --- | --- |
| A′ 只换配色 | 颜色改成 Windows 系统色名（`SystemButtonFace` / `SystemWindow` / `SystemWindowText` / `SystemGrayText` / `SystemHighlight`），Linux 上 `winfo_rgb` 探测失败就回退现值 | ~60 行 | 配色跟随（无渐变/圆角） | 前提是主题真的改了系统色；`GetSysColor` 不是深色则无效 |
| B′ 原生页签 + 贴片 | 页签本体用 `ttk.Notebook`， 作为页签**文字后缀**（命中区按字体度量算），＋ 用 `ttk.Button` 贴 `bbox(最后一个页签)` | ~120 行 | 形状/渐变/hover 全跟随 | 位置要随 `<<NotebookTabChanged>>`/`<Configure>` 重排 |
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

**为什么没做**：此前以手工目标数上限 8 为由暂缓；现在 8 台上限已移除，多目标场景会更常见，页签溢出/排序更值得做。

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

**现状**：当前截图在 Linux/Xvfb 的 **clam** 主题下生成。Windows 的 vista 主题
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

## 6. 多目标并发压力验证

**现状**：手工 8 台上限已移除，手工投放和批量连接都可一次创建几十个目标；
所有目标共用一个 AgentHub，每目标一条连接和一条心跳线程，尚未在几十台同时在线时
验证内存、线程数和关闭回收。

**真要做**：用几十个假 Agent 起满，记录 `RSS`、线程数、5 分钟内的 `PING` 成功率；
再确认关闭其中一台时它的线程确实退出（`threading.enumerate()` 里不残留）。

---

## 7. Agent 会话整体切换到 SYSTEM

**现状**：9030 `killallproc` 投放的 Agent 继承 MMPC 服务身份，默认是 SYSTEM；在 Agent 为普通用户的情况下，当前“SYSTEM 执行”通过外部 PoC 只执行一条命令并把输出读回，不会把整条 Agent 会话升级为 SYSTEM。

**真要做**：让目标端 Agent 在不重建连接、不停止旧会话的前提下切换到 SYSTEM 身份，或由监听器接受同一主机的第二条 SYSTEM 会话并接管原工作区。可复用的部分包括 `features/agent/elevate.py` 的 PoC 执行链、`AgentListener` 的连接路由和 `TargetView` 的会话迁移。

**验收**：目标机上 9030 投放的 Agent 为普通用户时，点一次按钮后，新会话的 `whoami` 是 `nt authority\system`，旧会话保持在线、不重复投递，文件与终端工作区自动切到新会话；PoC 缺失或目标已修复时明确失败并保留原会话。

**已知失败模式**：目标系统未受影响、PoC 被安全产品拦截、令牌或服务权限不足、旧会话与新会话无法唯一关联。
