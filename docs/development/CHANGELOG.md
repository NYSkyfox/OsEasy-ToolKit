# 变更日志

本文件记录 OsEasy-ToolKit 的版本变更。格式参考 Keep a Changelog 1.1.0，版本号遵循语义化版本 2.0.0，
写作规范见 [`DOC-STYLE.md`](DOC-STYLE.md)。

条目分六类：新增、变更、修复、移除、安全、验证。「验证」列出该版本实际执行过的检查，
以及未能在目标环境确认的部分。发布日期的口径为打包时间；早期未留存打包记录的版本不标日期。

功能的协议原理与逆向依据不写入本文件，相关材料见 `docs/oseasy/analysis/`。

## [1.49.24] - 2027-01-02

### 变更
- 文档站启用新 Logo：导航栏与首页 Hero 改用透明底双版本 SVG，按明暗主题自动切换 `logo-light.svg` / `logo-dark.svg`；旧 `logo.svg` 移除。

### 验证
- 已通过：`cd docs && npm run docs:build` 构建成功（1072.38s），产物含 `logo-light.svg` / `logo-dark.svg`，首页 HTML 同时引用两套 Logo 且无旧 `logo.svg` 引用。

## [1.49.23] - 2027-01-02

### 新增
- 新增第二个顶层页「环境」，位于首页右侧；环境页及其子页面使用与伪教师端、伪学生端相同的自绘主题（`HeaderBar` + `ThemeTabs` + `SectionCard` + `ThemeMultiSelect` + `ThemeButton`）。
- 环境页首个「设备列表」子页：自动识别本机所有 IPv4 网段并默认全部勾选，后台按网段扫描局域网设备，结果按网段分组展示。
- 设备列表支持卡片/列表两种呈现模式，默认卡片；两种模式都只保留 IP 与 MAC；扫描结果中教师机默认置顶。
- 新增右侧设备详情栏：点击设备后显示 IP、MAC、所属网段、角色，并列出 9030 端口是否可达与 MMPC 服务状态（9030 未监听判为 MMPC 未启动）；未选中设备时显示完整本机信息（主机名、用户、系统、架构、处理器、内存、Python、IP、MAC、权限、角色）与全部操作。侧栏从扫描范围顶部向下延伸并支持滚动。
- 普通设备 / 本机在侧栏显示 9030 快捷操作：退出学生端、重启学生端、停止网络管控、停止移除屏幕广播；屏幕广播操作用 `quit-daemon` 后由 `killallproc` 循环杀 MultiClient 并改名为 `MultiClient.exe.bak`（源文件消失才退出循环），同时杀 ScreenRender。
- 教师机快捷操作切换为「崩溃连接」与「关闭教师端」：崩溃连接复用高级页崩溃教师端逻辑；关闭教师端通过 MMPC 9030 `killallproc` 执行 `taskkill /F /IM Teacher.exe`，MMPC 未启动时该按钮置灰。
- OsEasy 配置页从顶层页签迁入环境页作为第二个子页（设备列表 → OsEasy 配置），界面改为环境同款自绘主题（自绘页签、卡片、按钮、输入框、分段选择与日志）。
- 侧栏新增自定义 9030 报文下拉，列出全部 19 条命令并按目录生成字段；`killallproc` 保留 `cmd3`/`cmd1` 自定义输入。
- 侧栏新增远程连接：复用远程控制页 AgentPanel 与共享授权，目标与连接状态同步。
- 每个网段分组显示该网段缓存的教师机 IP 与频道；教师机信息只读首页 7777 探测缓存，不重复探测；首页刷新教师机列表后环境页同步更新。

### 变更
- 顶层页签顺序调整为：首页、环境、伪学生端、伪教师端、9030 命令等（OsEasy 配置移入环境子页）；同步更新窗口页签、悬停提示、文档与截图。

### 验证
- 已通过：环境扫描单元测试（多网段识别、过大网段收窄、教师机缓存复用、分组与 stop_event）；`xvfb-run ... python3 -P tests/gui_smoke.py` 23 个场景通过；`python3 -B tests/smoke.py` ALL PASS。
- 截图：新增 `screenshot-environment.png` 与 `screenshot-environment-device.png`，并重拍受影响截图。

## [1.49.22] - 2027-01-02

### 新增
- 伪教师端顶部新增频道多选下拉（1–30 频道，参照 `ChannelMenuWnd.xml` 的频道复选列表），默认留空；至少选中一个频道才允许启动，未选时启动按钮置灰且 `start()` 拒绝启动。
- 7777 广播每次发送都写一条日志，不再只记录第 1 次和每 100 次。

### 变更
- 伪教师端频道设置从「设置」弹窗移动到顶部标题栏原端口位置；监听端口移入设置弹窗「服务端参数」。
- 多选频道按位或生成 7777 报文中的频道掩码，日志同时给出所选频道号。

### 验证
- 已通过：`python3 -B tests/smoke.py` ALL PASS；`xvfb-run ... python3 -P tests/gui_smoke.py` 22 个场景通过。
- 截图：重拍受界面改动影响的截图并通过 `scripts/shots.py --check`。

## [1.49.21] - 2027-01-02

### 新增
- 挂载页目标机改为与顶栏远端执行一致的在线机器下拉（取自远程控制页在线目标），移除「从 9030 取」按钮并重整参数区布局。
- 文件浏览新增「挂载为网络磁盘」按钮，可跳转到挂载页并预选当前目标机，附提示文案。
- 高级页崩溃教师端新增「退出教师端」按钮：向所选教师机 9030 发送 killallproc 报文，以 SYSTEM 执行 `taskkill /F /IM Teacher.exe`。
- 已连接目标列表支持按「连接时间 / 目标 IP」排序，并可切换升序/降序。
- 主题列表改为 OE / VISTA / CLAM（全大写），自绘主题改名 OE，Windows 上新增 CLAM 主题。
- 「投屏 / 本机 IP」页改名为「屏幕广播 / 本机 IP」；运行状态区新增内嵌实时预览，收到广播流且当前页面可见时自动显示，未收到时显示提示文案，无关闭按钮。
- ARP 工具页目标区改为可逐台勾选/取消的复选框列表；打开页面不再自动扫描或加载局域网邻居列表，加载改为后台线程，需手动点击「刷新邻居表」或「扫描网段」。

### 变更
- 桌面预览按预览区域实际尺寸等比缩放，窗口最大化后自动铺满；自动截图最小间隔由 0.2 秒降至 0.05 秒（约 20 帧/秒，实际上限受抓屏与网络往返限制）。
- 屏幕广播手动开始收流后也会自动监控帧并拉起播放器；收流回调统一分发，直连播放器与底部预览共享同一份整帧。
- 远端执行回调与日志回到主线程更新界面，远端结果统一输出到页面日志；远端解压优先使用配置的目标机 Python 解释器，长任务按任务超时放宽 socket 等待。

### 修复
- 崩溃教师端：临时源地址添加失败时清空残留源 IP，并在绑定源地址失败时回退本机地址，修复每轮都报连接失败的问题。
- 自绘主题复选框由 clam 的叉号改为对勾图标。
- 远端执行：解压找不到 main.py 时把解压输出写入错误说明；远端命令结果不再因跨线程回调丢失。

### 验证
- 已通过：`python3 -B tests/smoke.py` ALL PASS；`xvfb-run ... python3 -P tests/gui_smoke.py` 22 个场景通过；64 张截图重拍并通过 `scripts/shots.py --check`。
- 未验证：Windows 真机上的 PowerShell killallproc 退出教师端、CLAM/VISTA 原生主题观感、远端执行在真实 Agent 目标机上的部署与回传。

## [1.49.20] - 2027-01-02

### 新增
- 远程控制文件浏览：最上级改为「此电脑」，可列出并进入目标机磁盘；Agent 新增 `DRIVES` 命令（协议版本 4），旧协议 Agent 退回当前盘所在根；在「此电脑」下拒绝文件操作。
- 挂载页新增「目标盘」选择（C:–Z:）：管理员共享按目标盘映射 `C$`/`D$` 等；临时 SMB 与 WebDAV 的默认远端根跟随目标盘，并保留子目录输入。CLI 新增 `--target-drive`（默认 `C:`），旧调用保持不变。

### 变更
- 远程控制：批量连接改为分帧创建目标工作区（每帧 1 台），网络投放继续在后台线程执行；批量期间不再逐台切换当前目标，结束时只选最后一个，避免连接几十台时阻塞 UI。

### 修复
- 远程控制：移除手工投放 Agent 的 8 台数量上限（删除 `AGENT_MAX_TARGETS`）；手工逐台投放与批量连接一样按实际目标数量工作。

### 验证
- 已通过：`python3 -B tests/smoke.py` ALL PASS；`xvfb-run ... python3 -P tests/gui_smoke.py` 22 个场景通过（含新增 `agent_batch`、原有 `agent_connect`/`agent_files`、`mount`）。
- 性能基准：30 台批量投放入口约 0.0001s 返回，总耗时约 1.07s，UI 心跳最大间隔约 72.6ms（改造前 30 台同步创建约 1.57s 冻结）。
- 截图：重拍 `shot_agent`/`shot_mount`；其余 59 张仅因 `config/limits.py` 的公共指纹被判过期，确认界面未变后用 `scripts/shots.py --adopt` 认下。
- 未验证：Windows 真机上的 Agent PowerShell `DRIVES` 实际列盘、`net use \\host\D$` 与 `net share ...=D:\` 实际挂载；当前 Linux/Xvfb 环境只能验证协议、命令构造与 GUI 交互。

## [1.49.19] - 2026-12-27

- 页签自检复用窗口注册表，仅在缺少 Tk 时跳过；修正架构检查对相对导入的解析。
- 截图清单升级为 v3，增加逐图 SHA256 和原子写入。摘要匹配不代表视觉渲染正确。
- GUI 测试记录拖动开始及结束事件，退出时清理资源并报告回调异常。
- 新增 6 组独立质量回归测试，移除源码树中过期的构建信息。

## [1.49.18] - 2026-12-26

### 修复
- 修复伪教师端功能区页签下划线不可见：`ThemeTabs` 的 `_strip` 是 `tk.Canvas`，原 `canvas.lift()` 调用的是画布图元 `tag_raise` 而非窗口置顶（异常被吞掉），Canvas 仍在页签盒下层；新增 `_raise_strip()` 用 Tcl 窗口级 `raise` 置顶，主 Notebook 的 `StackUnderline` 同步修正；测试补充下划线 Canvas 顶层命中断言。
- 修复伪学生端顶部「断开」按钮无效：`ThemeButton` 构造时若初始 `state="disabled"` 会跳过事件绑定，之后 `configure(state="normal")` 只改颜色不补绑定，导致按钮永远点不动；改为只要存在 `command` 就绑定交互事件（处理函数内部判断 `enabled`），后续动态设置 `command` 也会补绑定。测试补充禁用→启用按钮可点击、学生端断开按钮调用 `client.stop()` 并复位按钮状态的断言。

### 验证
- 已通过：smoke ALL PASS、arch 308/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.18。
- 未验证：Windows 真机界面观感（下划线像素/断开按钮已在 Linux Xvfb 下验证）。

## [1.49.17] - 2026-12-26

### 新增
- 窗口拖动守卫（`shell/drag_guard.py`）：`<Configure>` + 轻量位置轮询（Windows 下用 Win32 `GetWindowRect` 兜底读取实时窗口矩形）检测顶层窗口位置变化；只有位置变化且尺寸不变才判定为拖动，resize/最大化不触发，140ms 防抖后视为停手。
- 拖动期间暂停/降频：页签下划线动画（`StackUnderline`/`TtkNotebookUnderline`/`ThemeTabs`）不排队动画帧（`AnimatedBar` 直接落位）、后台任务泵降频到 ≥300ms、GlobalBar 刷新、GrabWatchdog、教师时钟、补丁监视、抓包刷新、自动截图、悬停提示与输入框拖选滚动跳过一次或暂停；停手后恢复布局与动画。

### 修复
- 修复 Windows 拖动标题栏时动画/后台定时器与 modal move loop 争抢主线程造成窗口滞后、松手后追赶的问题；动画路径保持只做 Canvas `coords`/`itemconfigure`，不重建图元、不调用 `update`/`update_idletasks`。

### 验证
- 已通过：smoke ALL PASS、arch 308/0、undefined 0、selftest OK、GUI 冒烟（含拖动守卫暂停/恢复/resize 断言）OK、截图一致（64 张）、win_check OK、打包 1.49.17；Windows Actions `win-drag-probe` 与 `win-anim-probe` 通过：程序化移动 24 步单次 update 平均 2.86ms（custom）/2.94ms（native）、最大 3.73/3.59ms，拖动守卫命中 20/16 步；自绘主题悬停/切页动画帧间隔仍稳定 10.1–11.0ms。
- 未验证：Windows 真机/低配学校机实际拖动跟手观感；GitHub Windows runner 上真实鼠标拖动探针存在输入限制（窗口位置只在松手时跳到终点），无法复现主题差异，因此不能仅凭 runner 断言真机拖动已完全跟手，需要在目标 Windows 机器复测。

## [1.49.16] - 2026-12-26

### 变更
- 主 Notebook 页签条由 `ttk.Notebook` 改为自绘轻量页签（固定宽度 `tk.Label`，选中加粗不改变布局）+ Canvas 下划线，保留 `add/insert/forget/select/index/tabs/tab`、悬停提示与动画接口；消除每次切页重绘 15 个 ttk 页签的开销。
- 内容栈几何只在主题/尺寸变化时重新计算，普通切页不再重复 `place`/`lift`；切页动画改为 `after_idle` 后再延后 16ms 启动，避免页面重绘阻塞动画首帧。
- 新增 GitHub Actions Windows 动画探针（`win-anim-probe` 工作流 + `scripts/ci/anim_probe.py`）：在 `windows-latest` 上实测自绘主题的定时器精度、悬停/切页/教师端 `ThemeTabs` 逐帧间隔、纯页面 `tkraise` 基线、切页重绘阻塞与慢机主线程阻塞模拟。

### 修复
- 修复自绘主 Notebook 按需建页替换占位页后视觉页签顺序错位（新页签被追加到末尾）的问题，并在测试中补充视觉顺序断言。

### 验证
- 已通过：smoke ALL PASS、arch 307/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.16；Windows Actions 探针连续实测：切页首次 `update()` 从 121–200ms（初版）降到 76–118ms（几何缓存）再到 11–59ms（自绘页签条），纯页面 `tkraise` 基线 15–20ms，滑动帧间隔稳定 10.1–10.9ms，慢机模拟（主线程阻塞 90ms）下帧间隔仍为 10.1ms。
- 未验证：普通低配 Windows 真机实际观感与不同 DPI 下的帧率；runner 为高配云主机，绝对毫秒只能作为结论下限，且不同次 runner CPU 型号不同（Xeon 8370C / EPYC 9V45）。

## [1.49.15] - 2026-12-26

### 变更
- 主 Notebook 改为「ttk 窄页签条 + 常驻页面栈」：真实页面放在下方独立栈中用 `tkraise` 切换，不再由 `ttk.Notebook` 整页取消地图与重新地图；保留原 ttk 页签外观、2px 主题边框以及 `add/insert/forget/select/index/tabs/tab` 等接口。
- `ThemeTabs` 与 `PageTabs` 的页面切换同样改为常驻栈 + `tkraise`；新增 `common/visibility.py` 的 `is_shown`，供自动截图等场景判断页面真实可见性（替代被遮挡页面仍为 mapped 的假设）。
- 页签下划线动画：切页滑动延后 16ms 等页面重绘完成后再启动；帧间隔由 16ms 调为 10ms，Windows 下通过 `winmm.timeBeginPeriod(1)` 提高定时器精度；页签几何仅在尺寸/主题/页签数量变化时重新测量，普通切页复用缓存。

### 修复
- 修复切页与悬停动画被整页重绘拖住产生可见跳帧卡顿的问题；本机 Xvfb 探针下切页后的首次 `update()` 平均由约 100ms 降至约 50ms，滑动帧间隔稳定在 10–11ms（此前首帧常出现 20–60ms 跳帧）。

### 验证
- 已通过：smoke ALL PASS、arch 307/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.15；动画与切页专项探针验证悬停/滑动帧间隔、快速连续切页收敛、原生主题隐藏恢复，以及 `is_shown` 对主/子页面切换的判断。
- 未验证：Windows 真机实际帧率、不同 DPI 下的动画/切页观感与 1ms 定时器实际效果未在本机确认（本机 Linux/Xvfb 下验证）。

## [1.49.14] - 2026-12-25

### 变更
- 优化页签鼠标命中性能：`ThemeTabs` 新增 `_tab_geom` 几何缓存，只在布局防抖结束后刷新，`_pointer_page` 不再在每次 Motion 事件中逐页签调用四次 `winfo_*`。
- 优化提示页签归属查询：`page_key` 将结果缓存到控件的 `_hint_page_key`，避免每次按 Enter 都重复遍历 40 层父链与全部已建页签。

### 验证
- 已通过：缓存专项验证（`page_key` 二次调用不重复扫描页签、`ThemeTabs._pointer_page` 使用几何缓存且布局防抖后刷新）、`tools/arch_check.py --strict`（305 模块、0 违规）、`tools/check_undefined.py`（0 未定义）、`main.py --selftest`。
- 未完成全量验证：`tests/smoke.py`、`tests/win_check.py` 受本机缺少 OsEasy 样本/环境及界面源码变更后未重拍截图影响，未全量通过；`tests/gui_smoke.py` 未运行，真实交互帧率未测。

## [1.49.13] - 2026-12-21

### 修复
- 修复首次点击未构建页签需要点两遍：新增 `click_tab_at`（真实点击先按需建页再选中目标页），`prefetch_tab_at` 保持只预构建、不改变选中页的原有语义。
- 提升自绘页签与切换流畅度：`ThemeTabs.select` 去掉阻塞的 `update_idletasks`，选中/未选中统一字体避免每次切换宽度抖动；全局 Notebook 覆盖 Canvas 仅在几何变化时 `place`、`lift` 只做一次；Notebook/ThemeTabs 的 Configure 事件做 30ms 防抖，避免最大化/还原时反复测量、重排与控件发黑闪烁。
- 测试补充首次点击未建页签一次切换成功、快速连续切页动画收敛以及原生/自绘切换隐藏断言；更新 README 与 CHANGELOG。

### 验证
- 已通过：smoke ALL PASS、arch 305/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.13；动画专项脚本验证悬停伸缩/切页滑动单调、快速切换收敛、原生隐藏恢复；openbox 模拟最大化/还原无发黑帧且指示条位置正确。
- 未验证：Windows 真机实际帧率与不同 DPI 下的动画/缩放观感（本机 Linux/Xvfb + openbox 下验证）。

## [1.49.12] - 2026-12-21

### 修复
- 修复页签下划线动画极度卡顿：指示条改用固定 Canvas 图元绘制，每帧只更新 `coords` / `itemconfigure`，不再逐帧 `place`/`lift` 窗口触发重排重绘；页签几何改用单次 Tcl 循环扫描（约 3ms），不再逐像素 Python/Tcl 调用。
- 修复切换到原生主题后页签下方横条仍残留：自绘 `ThemeTabs` 跟随全局主题模式，原生主题下隐藏 Canvas 横条与动画，切回自绘恢复；`ttk.Notebook` 覆盖层同步隐藏。
- 修复 `ThemeTabs` 内部 `_root` 属性覆盖 tkinter 内部方法导致主题切换遍历控件时报 `TypeError` 的问题（改名 `_theme_root`）。
- 测试补充 Canvas 动画与原生/自绘主题切换隐藏断言；更新 README 动画说明与 CHANGELOG。

### 验证
- 已通过：smoke ALL PASS、arch 305/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.12。
- 未验证：Windows 真机实际帧率与不同 DPI 下的动画流畅度（本机 Linux/Xvfb 下验证位置、缓动与主题切换；Canvas 图元更新）。

## [1.49.11] - 2026-12-21

### 新增
- 仿 Microsoft Office 的页签下划线动画（`theme/tab_anim.py`）：选中横条在切换页签时滑动到新页签底部；鼠标未悬浮时居中收缩（约 68% 页签宽度），悬浮选中页签时展开到整格宽度；鼠标悬浮未选中页签时显示灰色下划线，移开后收缩消失；使用 180ms 滑动 / 140ms 悬停 ease-out 缓动。
- 同时支持全局 `ttk.Notebook`（通过 `_AnimatedNotebook` 补丁为 `oseasy` 主题下的主 Notebook 与所有内嵌子页签叠加动画条，`Oseasy.TabAccent` 改为预留 3px 透明占位）与自绘 `ThemeTabs`（伪教师端功能区与浅色弹窗页签）；切换原生主题时隐藏动画条。

### 变更
- 修复 `tools/dev/shot_teacher.py` 中首页后台刷新覆盖安装目录缓存导致教师端图标回退字牌的问题（固定样本目录并禁用后台刷新）。
- 测试补充全局 Notebook 与 ThemeTabs 动画断言（初始短条、悬停伸缩、灰色悬停条、切换滑动位置、移开收缩）；补充 `tab_anim.py` 结构检查，更新 README 主题说明与 CHANGELOG。

### 验证
- 已通过：smoke ALL PASS、arch 305/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.11。
- 未验证：Windows 真机实际帧率与不同 DPI 下的动画流畅度（本机 Linux/Xvfb 下验证位置与缓动，动画基于 `after` 定时器）。

## [1.49.10] - 2026-12-21

### 变更
- 伪教师端/伪学生端及共用自绘主题配色优化：primary 主操作按钮由橘红 `#fb712d` + 白字（对比度 2.8:1）改为品牌蓝 `#2069bd` + 白字（5.5:1），悬停 `#2b74c8`、按下 `#174f91`，禁用态改为浅蓝底 `#dbe6f4` + 灰蓝字 `#6d819a`；新增强调色令牌 `ACTION_BG/ACTION_HOVER/ACTION_PRESS/ACTION_BORDER/ACTION_DISABLED_BG/ACTION_DISABLED_FG`。
- 标题栏次要按钮（设置/停止/断开、弹窗关闭）改为同栏底描边样式，悬停填充亮蓝，使实心 primary（启动/连接/发送/提交/应用等）成为清晰的主操作层级；橙色保留在页签下划线、分组标题竖杠、选中边框与勾选/单选强调。
- 测试补充 primary/header 按钮配色与禁用态令牌断言；重拍全部 64 张截图并更新 README 主题/学生端说明与 CHANGELOG。

### 验证
- 已通过：smoke ALL PASS、arch 305/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.10。
- 未验证：Windows 真机高对比度/深色系统设置下的实际观感（本机 Linux/Xvfb 下验证自绘主题与截图）。

## [1.49.9] - 2026-12-21

### 变更
- 伪教师端顶部功能区图标优化：取消彩色方块底块（`IconTile`/`TileRow` 新增 `bare_icon` 与 `tint_by_color`）；从 `skin/` 读取的纯白剪影图标按对应按钮配色自动着色，`behavior`/`remote_restart` 沿用图标自带深蓝高光，`online_exam` 保留自带深色原图；图标缺失仍回退彩色汉字字牌，禁用按钮保持灰色。
- 新增纯标准库 PNG 图标分析与着色 `_colorize_png`：按白色像素占比区分纯白剪影/自带高光/完整彩色图标，着色仅作用于内存，不修改 OsEasy 安装目录原文件，不依赖 Pillow。
- 测试补充教师端功能图标去底块、按钮配色着色、自带颜色保留断言；重拍全部 64 张截图并更新 README 第 5.2 节与 CHANGELOG。

### 验证
- 已通过：smoke ALL PASS、arch 305/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.9。
- 未验证：Windows 真机其他皮肤版本的图标着色结果（本机以样本 `skin/` 验证纯白剪影、自带高光、完整彩色三类图标的判定与显示）。

## [1.49.8] - 2026-12-20

### 变更
- 伪学生端功能列图标优化：`IconTile` 新增 `bare_icon` 选项，原始皮肤图标自带颜色时直接展示，不再叠加彩色方块底；签到应答的 `dzdm.png` 是白色实心方块 + 镂空手势，加载时提取轮廓并重新着色为绿色线条图标（`ICON_TINTS` + `ICON_OUTLINES`，纯标准库 PNG 解码/重编码，不改 skin 原文件）；仅当图标缺失回退汉字字牌时保留彩色底块。伪教师端保持原样。
- 学生端功能按钮文字改为自适应宽度（不再固定 `button_width=8`），修复「打开接收作业」「打开接收目录」6 字文本左右两端被截断的问题。
- 测试补充：彩色皮肤图标去底块、字牌回退保留彩色底块、长文字按钮不固定宽度断言；重拍学生端 8 张截图并更新 README 第 5.3 节与报告。

### 验证
- 已通过：smoke ALL PASS、arch 305/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.8。
- 未验证：Windows 真机不同 DPI 下图标与按钮文字宽度（本机 Linux/Xvfb 下验证，按钮改为自适应宽度）。

## [1.49.7] - 2026-12-20

### 变更
- 伪学生端功能列图标改为与伪教师端一致：运行时从 OsEasy 安装目录 `skin/` 读取，优先使用官方 `StudentMainDlg.xml` 的 `element/func_list.png` 雪碧图 9 个功能单元（收发消息、电子举手、提交作业、屏幕录制、电子白板、访问因特网、打开接收作业、打开接收目录、奖励排行榜），签到/设置/关于使用 `dzdm.png`、`set1.png`、`about1.png`；未安装、文件缺失或读取失败时回退汉字字牌。`theme/icons.py` 新增 `ICON_CROPS` 雪碧图裁剪支持。
- 主选项卡「OsEasy 配置」移到「伪教师端」与「9030 命令」之间；README 图形界面章节与截图清单同步调整为新顺序。
- 新增学生端 7 张二级弹窗截图（收发消息、电子白板、提交作业、奖励排行榜、屏幕录制、设置、关于），README 第 5.3 节补齐；电子举手、签到应答、打开接收作业/目录、访问因特网无二级弹窗，直接执行不硬截。
- 测试新增：`ICON_CROPS`/学生端 12 个皮肤图标映射、雪碧图裁剪加载、缺失回退字牌、选项卡顺序断言；更新学生端 GUI 场景并重拍全部 64 张截图。

### 验证
- 已通过：smoke ALL PASS、arch 305/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（64 张）、win_check OK、打包 1.49.7。
- 未验证：Windows 真机 OsEasy 安装目录 `skin/` 下的图标显示（本机以样本 `skin/` 验证裁剪与加载，缺失时回退字牌已测）；其余同 1.49.6（0x11/0x60/0x2F 未与官方教师端联调、屏幕录制为 JPEG 序列）。

## [1.49.6] - 2026-12-20

### 新增
- 伪学生端页面改版为伪教师端同款自绘主题：深蓝 `HeaderBar` + 三栏布局；中列为 12 个学生端功能按钮（icon tile）+ 消息提示，右上为策略（0x1F4 策略帧/命令统计/最近策略预览），右下为自绘日志卡片（保存/清空），左侧为连接教师机、本机身份（含学号/姓名/签到/红花）与默认收起的高级设置。
- 新增学生端自绘弹窗 `app/gui/dialog/student_dialogs.py`：收发消息（StuSendMsgWnd 风格，Enter/Ctrl+Enter）、电子白板画布、奖励排行榜、提交作业、屏幕录制（本地 JPEG 序列）、学生端设置、关于。
- 协议层新增：`StudentClient.send_hand_up()`（0x11）、`request_submit_file()`（0x60）、`respond_sign_in()`（0x0B）、`send_file_bytes()`（0x2F）、0x74 学生信息/红花与 0x73/0x71/0x52/0x51/0x6E/0x75/0x0C/0x70/0x61/0x67/0x68 事件回调；新增 `FileControlClient`（8555 ready/ack/file-offer/response），`FileReceiver` 增加完成回调；连接后自动启动 9100 接收端与 8555 控制客户端。

### 变更
- 「打开接收作业」打开最近收到的文件（无记录时取接收目录最新文件）；「打开接收目录」打开 9100 目录；断线/退出同时回收 8555/9100 客户端。
- 补充学生后端协议测试（0x11/0x10/0x60/0x0B + 0x74/0x73/0x71 事件、8555 文件控制回环）与 GUI 场景 `tests/gui/student_features.py`；更新 README 第 5.3 节、悬停说明与截图脚本，重拍全部 57 张截图。
- 新增 `docs/oseasy/reports/student/03_FAKE_STUDENT_GUI_FEATURES.md` 功能对照报告并登记到报告索引。

### 验证
- 已通过：smoke ALL PASS、arch 303/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（57 张）、win_check OK、打包 1.49.6。
- 未验证：Windows 真机官方学生端/教师端对 0x11、0x60、0x2F 的完整交互（现场抓包只含学生上行 0x06/0x0D/0x10/0x2B/0x58，其余按 StudentLogic 导出与教师端 MainLogic 分支实现；0x60 附带路径与 0x2F 文件内容为兼容性扩展）；屏幕录制为本地 JPEG 序列而非视频编码。

## [1.49.5] - 2026-12-20

### 新增
- 新增独立日志区组件 `app/gui/common/log_area.py` 的 `LogArea`：统一提供日志标题、`LogPanel` 日志面板、底部「保存 / 清空」按钮；支持接入 `LogFanout` 共享日志、首页/挂载页可折叠与消息自动展开、`add_button()` 追加页面专属动作。

### 变更
- 全部页面日志区统一替换为 `LogArea`：首页、学生端、补丁（文件 / 内存 / 备份 / 广播窗口化 / 假截图 / ffmpeg）、OsEasy 配置右侧共享日志、ARP、解锁、挂载、其他、抓包、高级、9030/8045、VOI、Agent 会话日志；所有日志区均带「保存」与「清空」。
- 统一日志保存行为（`save_text_dialog`，保存后写入日志提示）；共享日志的清空会同步清空所有关联面板；抓包保留「打开输出目录 / 清空表格」，VOI 日志查看器补齐保存/清空，Agent 会话日志保留 `log_page.panel` 兼容接口。
- 伪教师端保留自己的独立自绘控件与自绘日志卡片（不改用通用 ttk 日志区），仅在自绘日志卡片上补齐“保存”按钮并保持“清空”。
- 补充统一日志区 GUI 测试（组件类型、保存/清空按钮、保存落盘与清空），同步 README 与 CHANGELOG，重拍全部 57 张截图。

### 验证
- 已通过：smoke ALL PASS、arch 302/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（57 张）、win_check OK、打包 1.49.5。
- 未验证：Windows 真机 vista 原生主题 ↔ oseasy 自绘主题切换后的控件尺寸与视觉检查；本机在 Linux/Xvfb 下验证 clam 原生与 oseasy 自绘切换及全部 GUI 冒烟。

## [1.49.4] - 2026-12-20

### 变更
- OsEasy 配置页日志区由底部移到右侧，配置 / 服务两个子页共用同一日志面板；左侧配置区获得完整纵向空间，页面布局不再被底部日志挤压。
- 自绘 ttk 主题细节对齐伪教师端：`TNotebook.Tab` 改为无方块背景、选中项下方 3px 橙色横条（自定义图片元素 `Oseasy.TabAccent`）；`ttk.LabelFrame` 标题自动带左侧橙色竖杠（`labelwidget`），切到原生主题时自动退回普通标题。
- 同步补充 GUI/静态测试（共享日志、右侧布局、页签下划线、标题竖杠切换）、README 与 CHANGELOG，并重拍全部 57 张截图。

### 验证
- 已通过：smoke ALL PASS、arch 302/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（57 张）、win_check OK、打包 1.49.4。
- 未验证：Windows 真机 vista 原生主题 ↔ oseasy 自绘主题切换后的控件尺寸与视觉检查（本机在 Linux/Xvfb 下验证 clam 原生与 oseasy 自绘切换）。

## [1.49.3] - 2026-12-20

### 变更
- 自绘 ttk 主题 `oseasy` 视觉对齐 OsEasy 配置页/伪教师端：通用页改为白色卡片底、浅色分组标题条 + 深蓝标题、橙色勾选/单选强调、白色表格与滚动条轨道，分页页签使用浅蓝栏 + 白色选中页。
- OsEasy 配置页（配置 / 服务两个子页、表单、网络、密码区）改回标准 ttk 控件，不再单独套用自绘卡片/控件，外观跟随全局自绘/原生主题切换；MMPC 服务状态机与控制逻辑保持不变。
- 同步更新主题测试断言、README 主题说明，并按统一后的白卡片风格重拍全部 57 张截图。

### 验证
- 已通过：smoke ALL PASS、arch 302/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（57 张）、win_check OK、打包 1.49.3。
- 未验证：Windows 真机 vista 原生主题 ↔ oseasy 自绘主题切换后的控件尺寸与视觉检查（本机在 Linux/Xvfb 下验证 clam 原生与 oseasy 自绘切换）。

## [1.49.2] - 2026-12-20

### 新增
- 新增自绘 ttk 主题 `oseasy`（`app/gui/style/theme.py`，以 clam 为父主题）：统一接管全部 ttk 控件（Button/Entry/Combobox/Spinbox/Checkbutton/Radiobutton/Notebook/Tab/Treeview/Scrollbar/Progressbar/Labelframe/Separator/Panedwindow/Scale），页面继续使用标准 `ttk.*` 控件类即可整体换肤。
- 顶栏新增「主题」下拉（自绘 / 原生），支持运行中实时切换；底栏环境文案同步，选择写入 `prefs.json` 并在下次启动沿用。
- 纯 tk 控件（Text/Listbox/Entry/Menu/Toplevel）跟随主题：通过 option database 与控件树重刷切换配色；深色终端与自绘弹窗/卡片保持自身配色。

### 变更
- `ToolKitApp` 新增 `set_theme()`，`statusbar` 新增 `sync_theme()`，`globalbar` 新增主题下拉与同步逻辑；默认主题为自绘，系统原生主题作为可切换项保留。
- 主题引擎改为「原生主题名 + oseasy 主题」双主题结构，ttk 样式按主题隔离保存，切回原生不残留自绘颜色。
- 更新悬停说明、GUI 冒烟新增主题切换场景、静态主题测试补齐；README 第 5 节补充主题切换说明，全部 57 张截图按新主题重拍。

### 验证
- 已通过：smoke ALL PASS、arch 302/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（57 张）、win_check OK、打包 1.49.2。
- 未验证：Windows 真机 vista 原生主题 ↔ oseasy 自绘主题切换后的控件尺寸与视觉检查（本机在 Linux/Xvfb 下验证 clam 原生与 oseasy 自绘切换）。

## [1.49.1] - 2026-12-20

### 新增
- OsEasy 配置页两个子页（配置 / 服务）统一改用自绘主题：卡片、页签、按钮、输入框、下拉框、分段选择、复选框、主题数值框与日志；新增 `ThemeSpinbox`、`ScrollFrame`，并统一主题输入框的禁用/只读配色。
- `features/oseasy_config/service.py` 扩展 MMPC 服务控制：`query()` 区分运行/停止/启动中/停止中/未创建/未知/非 Windows；新增 `action_states()`、`start()`、`stop()`、`restart()`、`delete()`（先停止再 `sc delete`）、`create()` 与 `find_mmpc_exe()`（在安装目录递归查找 `MMPC.exe` 后 `sc create ... start= auto`）。
- 服务页新增「启动」「停止」「重新启动」「停止并删除」「创建服务」「刷新状态」控制，按服务状态自动点亮/置灰；动作在后台线程执行，结果回主线程刷新状态与日志。

### 变更
- 配置页「网络」组改用主题分段选择切换自动检测/手动设置；频道框改用主题数值框并保留 1–30 夹取；密码区改为主题卡片。
- 外层 OsEasy 配置页改用 `ThemeTabs`/`SectionCard`/`ThemedLog`，日志区压缩为固定高度，配置内容使用主题滚动容器。
- 修复首页服务状态读取与 `MMPC_SVC.query()` 返回值不一致的问题（改为传入可读状态文本）。
- 同步悬停说明、GUI 冒烟状态机断言、静态主题复用断言、README 与截图脚本。

### 验证
- 已通过：smoke ALL PASS、arch 302/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（57 张）、win_check OK、打包 1.49.1。
- 未验证：Windows 真机 `sc start/stop/delete/create` 与真实服务控制管理器交互（本机在 Linux 下用模拟 `sc` runner 与状态机断言验证）；Windows 实机界面视觉检查。

## [1.49.0] - 2026-12-20

### 新增
- 完整实现作业文件下发：新增 `features/proto9003/filetransfer.py`，按现场抓包实现 8555 控制面（`ready(6)+ack(7)` → `file-offer(3)` → `response(5)`）与 9100 数据面（`file-offer(0)+file-data(2)` → 学生 `01000000` → `file-end(4)` → 学生 `02000000`），支持分块推送与超时/失败诊断。
- 伪学生端 `FileReceiver` 按抓包在 9100 数据完成后回 `01000000`、收到 `file-end` 后回 `02000000`。
- 「下发作业」弹窗升级为完整文件下发：文件选择、接收对象（所有/单个学生）、学生端存放路径、异步发送进度；`0x19` 仅作为完整下发的前置通知，不再提供仅通知入口。
- 新增 24 个伪教师端二级弹窗截图（远程命令、黑屏肃静、会话配置、行为管控、设置两页、屏幕/区域广播、学生演示、遥控转播、遥控监看、击鼓传花、电子抢答、音乐播放、电子点名、固定位置上机、远程关机/重启、下发作业、在线考试、下发试卷、电子白板、屏幕录制/回放）。
- 新增 `docs/assets/images/` 资源目录，全部界面截图统一迁入；`scripts/shots.py` 与全部 `tools/dev/shot_*.py` 输出路径同步更新。

### 变更
- README 伪教师端截图章节补齐全部二级弹窗截图；截图总数由 36 张增至 57 张。
- `tests/cases/filetransfer.py`、`tests/gui/classroom.py` 增加 8555/9100 协议、端到端文件回环与 GUI 落盘断言。
- `docs/oseasy/reports/teacher/04_CLASSROOM_FEATURES.md` 补充 §4.7 文件下发完整流程、抓包帧号、TLV 结构与实现说明。

### 验证
- 已通过：smoke ALL PASS、arch 302/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（57 张）、win_check OK、打包 1.49.0。
- 未验证：Windows 真机官方 `FileTransferClient` 在 8555/9100 上与工具箱对发（本机用真实 TCP 回环与抓包字节断言验证）；8555 `file-offer(3)` 负载使用抓包前缀构造器，未重建抓包中 774B 的完整嵌套路径元数据。

## [1.48.16] - 2026-12-20

### 新增
- 伪教师端课堂功能区批量接入：屏幕/区域广播（`cmd 0x1D` + `ScreenSender.exe`）、学生演示/遥控转播（`0x13`）、遥控监看（`0x7B`）、击鼓传花/音乐播放（`0x51`）、电子抢答（`0x52` JSON）、电子点名（`0x0B`）、作业/试卷通知（`0x19/0x68`）、收取作业（`0x61/0x67`）、电子白板（`0x71`）、屏幕录制（`0x6E/0x75`）、远程关机/重启（`0x28/0x29`）、远程开机（Wake-on-LAN）、固定位置上机（`0x6F` JSON）、在线考试（`0x32-0x35`）。
- 新增 `oseasy_toolkit/features/proto9003/classroom.py` 报文构造与 `ScreenSender.exe` 启动器（17 键官方 JSON，支持区域矩形与进程回收）。
- 新增 `oseasy_toolkit/app/gui/dialog/classroom_dialogs.py`：按官方 `skin/*.xml` 建模的 15 类二级弹窗（BroadCast/BroadCastRect、DemoFromStu/DemoRemoteControl、RemoteWatch/RemoteSetDlg、TeaMusicalWnd、TeaElectronicAnswerWnd、CallSignWnd、FixedPosition、RemoteShutDownWnd、ExamSendExaminationWnd、ScreenRecordPlayback 等）。
- 新增分析报告 `docs/oseasy/reports/teacher/04_CLASSROOM_FEATURES.md`：功能→官方 XML→9003 报文总表、ScreenSender 启动契约、抓包未覆盖项与未接入功能清单。
- 新增 `tests/cases/classroom.py`、`tests/gui/classroom.py`，覆盖协议字节、启动器替身与真实 9003 回环下的弹窗发送。

### 变更
- 伪教师端广播教学/课堂互动/辅助教学/课堂纪律/学生考核页中已核实为简单报文的按钮由置灰改为可点击；具体配置改由对应官方风格二级弹窗承载。
- `stop()` 会终止本页拉起的 `ScreenSender.exe`；找不到该组件时仍发送 `0x1D` 控制帧并记录提示。
- 更新悬停说明、README 伪教师端章节、结构断言与截图脚本。

### 验证
- 已通过：smoke ALL PASS、arch 301/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（36 张）、win_check OK、打包 1.48.16。
- 未验证：Windows 真机 `ScreenSender.exe` 实际推流与 `0x1D` 学生端渲染（本机在 Linux/Xvfb 下用协议回环与启动器替身验证）；`MultiRender.exe` 本地预览与影音广播/视频直播等未接入项见 `docs/oseasy/reports/teacher/04_CLASSROOM_FEATURES.md`。

## [1.48.15] - 2026-12-20

### 新增
- 伪教师端新增官方风格二级弹窗：远程命令（`RemoteCommandDlg.xml`：命令路径、命令重命名、命令参数、运行窗口默认/最大化/最小化）、黑屏肃静（`LockStuDlg.xml`：屏幕信息、手动/按时/锁定时长解锁与时间设置）、会话配置（教师机IP/控制端口）、行为管控（`BehaviorControl.xml` / `NPDControl.xml` 字段布局）与设置（服务端参数、自定义帧）。
- 黑屏肃静按抓包三种模式构造 `cmd 0x0C` 载荷：`/1/黑屏肃静，解锁方式：手动解锁/`、`...按时解锁/`、`...锁定时常/`；按时与锁定时长模式支持到时自动发送 `/0//` 解除。
- 新增 `tests/gui/teacher_dialogs.py` 场景，覆盖远程命令三种窗口 Tag、黑屏三种模式、行为管控策略、会话配置与自定义帧发送。

### 变更
- 伪教师端顶部移除「文本消息」与「查询目录」内联输入行（消息改由右侧收发消息栏处理）。
- 顶部功能区只保留 6 个官方页签与每个页签下的功能图标按钮，移除页签下方的说明文字与内联子选项；删除「高级设置」顶层页签，原行为管控/服务端参数/自定义帧改为二级弹窗，标题栏新增「设置」入口。
- 更新悬停说明、README、结构断言与截图脚本；默认黑屏屏幕信息改为「黑屏肃静」，远程命令运行窗口映射为 Tag 0/1/2。

### 验证
- 已通过：smoke ALL PASS、arch 298/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（36 张）、win_check OK、打包 1.48.15。
- 未验证：Windows 真机下与官方教师端/学生端对照的弹窗字体与 DPI 观感（本机在 Linux/Xvfb 下验证）；远程命令三种窗口模式当前抓包集中只见 `Tag:0` 一帧，Tag 1/2 按官方对话框选项顺序实现。

## [1.48.14] - 2026-12-19

### 新增
- 伪教师端右侧新增官方风格「收发消息」栏：消息历史区、发送到（所有学生/单个已连接学生）、消息内容与发送/清空消息；按官方 `cmd 0x10`、UTF-16LE 载荷实现教师与学生互发文本（教师端 `f3=0`，学生端 `f3=载荷长度`），`Enter` 发送、`Shift+Enter` 换行。
- `TeacherServer.on_message` 与 `send_to_peer`：接收学生 `0x10/0x0A` 文本并上抛界面，支持按连接定向发送；`StudentClient` 新增 `on_message`、`messages` 与 `send_text`，可接收教师文本并回发 `0x10`。
- 协议层新增 `decode_text_message`，`cmd 0x10` 名称改为 `chat-message`。

### 变更
- 伪教师端右侧布局调整为 309px 宽，依次显示选中学生、收发消息与日志；消息栏占据主高度，日志改为紧凑高度。
- 截图脚本为教师端演示数据写入示例收发消息；新增 9003 收发消息回环测试与独立 GUI 场景，重拍 36 张截图。

### 验证
- 已通过：smoke ALL PASS（含 9003 收发消息/定向发送）、arch 298/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（36 张）、win_check OK、打包 1.48.14。
- 未验证：Windows 真机下与官方学生端/教师端实机互发文本的界面观感与输入法/回车行为（本机在 Linux/Xvfb 下用伪学生端回环验证）。

## [1.48.13] - 2026-12-19

### 变更
- 伪教师端顶部移除「连接后自动握手」复选框；连接后自动握手按官方行为固定启用，启动参数恒为 `handshake=True`。
- 教师机IP与端口输入框仅在启动前可修改；启动成功后自动禁用置灰，停止（或服务按持续秒/单会话自动结束）后恢复可编辑。
- 新增结构/界面回归断言（无握手开关、启动后字段禁用、停止后恢复）并更新 README；重拍教师端 10 张截图。

### 验证
- 已通过：smoke ALL PASS、arch 298/0、undefined 0、selftest OK、GUI 冒烟 OK、截图一致（36 张）、win_check OK、打包 1.48.13。
- 未验证：Windows 真机下输入框禁用态的字体/DPI 观感（本机在 Linux/Xvfb 下验证）。

## [1.48.12] - 2026-12-19

### 变更
- 依据工作区 V10.9.1.5145 教师机/学生机双点抓包校正伪教师端缩略图请求节奏：TCP 建连约 3.0 秒后首次发送 `cmd 0x59`（f1=64），此后每 5.0 秒一次（77/78 次请求间隔 4.983–5.031 s，中位 5.000 s）；`TeacherOptions` 新增 `heartbeat_delay`（默认 3.0 s，按实际建连时间起算）。
- 核对伪学生端：仅在收到 `0x59` 后按请求 f1 生成方形 JPEG 并回 `0x2B`（f1 回显、f2=0、f3=长度），无主动上报、无应用层心跳；与抓包一致（学生响应延迟 73–1072 ms，中位约 585 ms）。
- 对照 `oseasy-helper` / `oseasy-helper-multi`（均基于 10.9.0.4820，非工作区 10.9.1.5145）记录版本差异：multi 回显 f1 适配 0x100/320px 部署，旧 helper 写死 kind==64；当前工作区实测仍为 f1=64/64×64 JPEG，未照搬旧仓库参数。

### 验证
- 已通过：教师缩略图心跳节奏单测（首拍约 3 s、周期 5 s、短周期不额外等待）；smoke、arch 298/0、undefined 0、selftest、GUI 冒烟、截图一致（36 张）、win_check、打包 1.48.12。
- 未验证：Windows 真机实时抓包下的毫秒级调度抖动（本机以抓包结论与注入时钟单测验证）。

## [1.48.11] - 2026-12-19

### 变更
- 伪教师端顶部移除监听地址输入框，固定监听 `0.0.0.0`；改为「教师机IP」与「端口」输入框（默认 9003，校验 1–65535）。
- 移除学生区与右侧日志之间的收起/展开按钮，学生列表区与右侧「选中学生 / 日志」面板常驻显示。
- 移除伪教师端的手动请求/刷新缩略图按钮与「缩略图刷新（秒）」参数；页面不再主动发 `0x59`。教师端心跳线程在连接就绪后立即发送一次 `0x59` 并按心跳间隔重复，学生端自动回传 `0x2B`。
- 冒烟测试提速：UDP 批量/回环用例改为收到首包即返回（`drain=False`），缩短 CLI/WebDAV/扫描等固定等待，HTTP 服务关停轮询 0.5s → 0.05s，Agent 监听 accept 轮询 0.5s → 0.1s 且 stop 等待线程退出以释放端口；本机测试运行时间由约 61s 缩短至约 27s。
- 同步更新悬停说明、结构测试、README 与版本号，重拍教师端 10 张截图。

### 验证
- 已通过：smoke ALL PASS、arch 298/0、undefined 0、selftest OK、GUI 冒烟 OK（含固定 0.0.0.0 监听与自动心跳缩略图）、截图一致（36 张）、win_check OK、打包 1.48.11。
- 未验证：Windows 现场真实学生端与教师端的缩略图自动节奏、以及 Windows 下端口/进程资源释放时机（本机以回环学生端与模拟 Agent 验证）。

## [1.48.10] - 2026-12-19

### 变更
- 移除内置的 `app/gui/theme/icons/` PNG 图标与打包资源，缩小工具箱体积；`theme/icons.py` 改为按 `ICON_SOURCES` 映射从 OsEasy 安装目录的 `skin/` 读取官方图标（安装目录来自 `core.ospaths.cached_install_dir()`），并用 Tk 原生 zoom/subsample 缩放到约 24px。
- 图标读取失败（未安装、skin 缺失、文件不存在或 PNG 损坏）时，`IconTile` 回退到原来的汉字字牌（会/身/启/屏/控等）；伪教师端 44 个功能按钮同时保留图标名与回退字。
- 精简包恢复「不含图片/压缩包」规则；截图脚本生成教师端截图前设置样本安装目录缓存以展示图标；README 说明改为运行时从本机 skin 读取。

### 验证
- 已通过：主题图标测试（不内置 PNG、skin 路径解析与缺失回退）、GUI 冒烟实测从样本 skin 加载图标并在无安装目录时返回 None、smoke、arch 298/0、undefined 0、selftest、界面冒烟、截图一致（36 张）、win_check、打包 1.48.10。
- 未验证：真实 Windows 现场从服务/进程定位到的非默认安装目录读取图标（本机用样本目录缓存验证读取与回退）。

## [1.48.9] - 2026-12-19

### 变更
- 伪教师端顶部功能按钮改用官方教师端 `skin` 图标：从 `MainInterface.xml` 对应关系提取 42 个功能图标，统一缩放为 24×24 白色透明 PNG 内置到 `app/gui/theme/icons/`，由 `theme/icons.py` 加载（`ICON_SOURCES` 记录与官方 skin 文件的对应关系）。
- `theme/tiles.py` 的 `IconTile` 支持图标图片徽章，图标文件缺失时回退汉字占位；伪教师端 6 个功能页签的 44 个按钮全部换成对应官方图标，未接入功能的图标随禁用态一起变浅灰。
- README 5.2 说明图标来源；重拍全部截图。

### 验证
- 已通过：主题图标测试（图标文件齐全且为合法 PNG、教师页使用图标名、`IconTile` 加载图标）；smoke、arch 298/0、undefined 0、selftest、界面冒烟、截图一致（36 张）、win_check、打包 1.48.9。
- 未验证：Windows 高 DPI 下官方图标缩放观感（本机在 Linux/Xvfb 下验证）。

## [1.48.8] - 2026-12-19

### 变更
- 新增 `app/gui/theme/` 统一主题控件：`controls.py`（`ThemeButton` / `ThemeEntry` / `ThemeSelect` / `ThemeCheckbox` / `SegmentedControl`）、`notebook.py`（`ThemeTabs`）、`panels.py`（`SectionCard` / `ThemeText` / `ThemedLog`）、`scroll.py`（`SlimScrollbar`）与 `table.py`（`DataTable`）；`tiles.py` 的图标按钮改用主题按钮。
- 伪教师端页面全部改用主题控件：顶部标题栏按钮/输入框/复选框、7 个功能页签与高级设置 3 个内页签、各页表单、底部学生区工具栏与缩略图/列表视图、右侧选中学生与日志面板；页面不再直接使用 ttk 原生交互控件，未接入功能统一为浅灰禁用态并保留悬停说明。
- 悬停说明引擎支持主题控件的 `hint_key`、`section_title` 与自绘页签文字；`config/tooltips.py` 新增「学生列表」说明。
- 截图脚本新增 `tools/dev/shot_teacher.py`，覆盖教师端 6 个功能页签、高级设置 3 个内页签与列表视图共 10 张截图；README 5.2 按子页面逐一对应展示。
- 补充主题目录结构测试（教师页复用主题控件、不得混用 ttk 交互控件），重拍全部截图。

### 验证
- 已通过：smoke、arch 297/0、undefined 0、selftest、界面冒烟、截图一致（36 张）、win_check、打包 1.48.8。
- 未验证：Windows 上主题控件与系统 DPI 缩放下的实际观感（本机在 Linux/Xvfb 下截图验证）。

## [1.48.7] - 2026-12-19

### 变更
- 新增 `app/gui/theme/` 主题目录，集中放置自绘 UI 控件：`palette.py`（语义配色）、`header.py`（深色标题栏 `HeaderBar`）、`tiles.py`（图标按钮 `IconTile` / 按钮行 `TileRow`）、`cards.py`（缩略图卡片 `ThumbCard` / 画布占位绘制）与 `tabs.py`（自绘页签条 `PageTabs`）。
- 伪教师端页面改为复用 `HeaderBar`、`TileRow`、`ThumbCard` 与主题配色；页面文件只保留业务逻辑与布局，不再内联自绘卡片的创建、占位绘制与选中态样式。
- 远程控制工作区的自绘页签条从 `pages/mmpc9030/agent/pagetabs.py` 迁到 `app/gui/theme/tabs.py`；移除其中硬编码的「新建终端 / 新建文件窗格」菜单，改由 `targetview.py` 通过 `menu_items=MENU_NEW` 注入，主题控件不再依赖具体页面业务。
- 同步更新导入、回归测试与 ROADMAP 中的路径引用；重拍受影响的教师端与远程控制截图。

### 验证
- 已通过：新增主题目录/页面复用结构测试（主题文件齐全、教师页复用控件且不再内联实现、旧页签条文件已移除、PageTabs 不绑定页面菜单）；GUI 回归覆盖教师缩略图卡片与远程工作区页签条；smoke、arch 292/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.7。
- 未验证：后续整套 Tk UI 改为自绘时各页面复用主题控件的实际改造效果（本版只抽离当前已有的自绘元素）。

## [1.48.6] - 2026-12-19

### 变更
- 新增 `features/ffmpeg.py` 作为 ffmpeg 渲染/抓屏调用的统一入口：统一查找（显式路径 / `OSEASY_FFMPEG` / 启动缓存或默认的 OsEasy 安装目录 / `PATH`）、共享低延迟参数、一次性命令执行、JPEG/PNG 转 PPM 与桌面抓帧；删除 `features/preview.py`。
- 教师端学生缩略图、远程控制桌面预览、伪学生端抓屏与屏幕广播统一复用 `features/ffmpeg.py`；`student.py` 与 `screencast/player.py` 保留原函数名作为兼容入口，内部委托统一模块。
- `core/ospaths.py` 增加安装目录缓存（`remember_install_dir` / `cached_install_dir` / `install_dir_source` / `clear_install_cache`）；首页启动采集检测到 OsEasy 目录后写入缓存，供 ffmpeg 查找等组件复用，不再各找各的。
- 屏幕广播与自带窗口共用 `features/ffmpeg.py` 中的低延迟参数；`player.py` / `view.py` 保留原常量名兼容旧调用。
- patch 页的 `features/patch/ffmpeg_sdl.py`（旧版 ffmpeg SDL 整窗刷补丁）保持独立，不属于本次 ffmpeg 渲染调用拆分。

### 验证
- 已通过：新增 ffmpeg 统一查找/安装目录缓存测试（缓存目录下的假 ffmpeg 被教师/远程/学生/播放器共同解析）；既有播放器查找、自带窗口解码、学生抓屏与预览渲染测试全部通过；smoke、arch 287/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.6。
- 未验证：真实 Windows 现场中首页启动检测目录后 ffmpeg 渲染与屏幕广播的实际路径选择（本机以临时目录与假 ffmpeg 验证缓存复用逻辑）。

## [1.48.5] - 2026-12-19

### 新增
- 新增 `features/preview.py`：统一查找 ffmpeg（显式路径 / `OSEASY_FFMPEG` / OsEasy 安装目录自带 `ffmpeg.exe` / `PATH`），把 JPEG/PNG 按展示尺寸缩放并转成 PPM；不依赖 Pillow。
- 伪教师端学生缩略图默认优先用 ffmpeg 渲染（`cmd 0x2B` JPEG → PPM → Tk `PhotoImage`）；ffmpeg 不可用或失败时退回 Tk 原生 `PhotoImage`，JPEG 无法解码则显示缩略图大小与时间。
- 远程控制页桌面预览默认优先用 ffmpeg 缩放并转 PPM 渲染；ffmpeg 不可用或失败时退回现有 Tk 原生 PNG 渲染与整数倍 subsample。

### 变更
- 移除教师页预览渲染中的 Pillow 解码路径，预览渲染不再需要 Pillow/ImageTk；学生端抓屏的既有可选后备保持不变。
- README 与悬停/说明同步为 ffmpeg 优先、Tk 兜底。

### 验证
- 已通过：新增预览渲染回归（PNG/JPEG 尺寸解析、等比缩放、ffmpeg 转 PPM、ffmpeg 不可用返回 None、预览路径无 Pillow 导入）；GUI 回归覆盖远程控制桌面预览与伪教师端缩略图；smoke、arch 287/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.5。
- 未验证：真实 Windows 官方学生端/远程 Agent 帧在本机 ffmpeg 缺失时退回 Tk 原生渲染的实际效果（本机 ffmpeg 可用，已覆盖 ffmpeg 路径；Tk PNG 回退由既有逻辑保持）。

## [1.48.4] - 2026-12-19

### 新增
- 伪教师端仿官方教师端整体重写：顶部深蓝标题栏 + 官方六类功能页签 + 图标式功能按钮（另设「高级设置」承载行为管控/服务端参数/自定义帧），底部为「已连接学生机」区域。
- 底部默认使用缩略图卡片网格：每台学生显示主机名、座位、IP、用户、在线状态与缩略图，可切换列表视图；支持全选/取消、刷新缩略图、收起/展开右侧面板。
- 学生登录后自动请求缩略图；9003 教师服务端新增 `on_thumb` 回调，接收 `cmd 0x2B` JPEG 后按连接归档。
- 缩略图显示用 Pillow 解码并转 PPM 交给 Tk PhotoImage，不依赖 ImageTk；未装 Pillow 时回退显示缩略图大小与时间。
- 右侧保留「选中学生」与日志；底部显示在线图例与已上课时间。

### 变更
- 功能页签改用官方图标式按钮；切到「高级设置」时功能区自动拉高；页签文案「行为管控 / 高级」改为「高级设置」。

### 验证
- 已通过：新增 9003 缩略图回调测试（0x59→0x2B→on_thumb 带 peer/JPEG）；GUI 回归覆盖默认缩略图视图、卡片创建、自动请求缩略图、缩略图/列表切换、多学生卡片增删与清空；smoke、arch 286/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.4。
- 未验证：真实 Windows 官方学生端回传的 64×64 JPEG 在缩略图卡片上的显示效果（本机以模拟学生端与固定 JPEG 验证）；未安装 Pillow 的 Windows 环境下仅显示缩略图大小而非图片（已做降级）。

## [1.48.3] - 2026-12-19

### 变更
- 伪教师端「在线学生」改为多学生列表：支持同时连接多台学生端，每台连接一行显示主机名/IP/座位/状态；收到登录帧后填充身份，选中行显示用户、MAC 与登录时间，断开后自动移除。
- 所有业务操作仍广播给全部已连接学生；新增多学生场景说明「操作会发送给全部已连接学生」。

### 验证
- 已通过：新增伪教师端多学生后端测试（两客户端同时握手并分别解析身份）；GUI 回归覆盖双学生同时连接、列表两行、广播命令两端接收、断开后移除与清空；smoke、arch 286/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.3。
- 未验证：真实 Windows 多台官方学生端同时在线的现场显示效果（本机以两个模拟学生端验证）。

## [1.48.2] - 2026-12-19

### 变更
- 伪教师端页面按官方 `skin/MainInterface.xml` 功能分组重排：顶部页签改为官方六类「常用功能 / 广播教学 / 课堂互动 / 辅助教学 / 课堂纪律 / 学生考核」，并新增「行为管控 / 高级」承载真实可用的策略、服务端参数与自定义帧。
- 广播教学、课堂互动、辅助教学、课堂纪律、学生考核按官方按钮名称铺开；已接入的按钮直接发送对应 9003 命令，尚未接入的官方功能显示为灰色并在悬停说明中明确标注。
- 辅助教学下方接入远程命令（命令路径、命令参数、执行命令），课堂纪律接入黑屏肃静/解除黑屏、行为管控入口、锁定/解锁键盘，学生考核接入「收取试卷」(0x35)。
- 「行为管控 / 高级」改为嵌套页签：行为管控策略配置、服务端参数、自定义帧；行为管控与官方 `BehaviorControl.xml` 方向一致，保留业务下拉与程序限制列表。
- 同步更新悬停说明、GUI 回归、README、CHANGELOG；重拍 27 张截图。

### 验证
- 已通过：GUI 回归覆盖 7 个外层页签与 3 个内层页签、官方灰色按钮存在、`0x0A/0x5C/0x70/0x0D/0x35` 业务按钮发送、行为管控入口切页；smoke、arch 286/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.2。
- 未验证：灰色标注的官方功能（广播数据面、课堂互动、文件作业、远程开关机、考核等）本身未接入协议，仅按官方皮肤保留入口与说明；真实 Windows 官方教师端视觉一致性未现场比对。

## [1.48.1] - 2026-12-19

### 变更
- 顶层页签显示名由「9003 教师」改为「伪教师端」，与「伪学生端」命名一致；同步悬停说明、日志页名测试、README 与界面截图。

### 验证
- 已通过：GUI 回归更新页签断言；日志打包测试更新页名；smoke、arch 286/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.1。
- 未验证：无新增运行时逻辑；真实 Windows 界面字体与页签宽度未现场确认。

## [1.48.0] - 2026-12-19

### 修复
- 伪教师端握手补上 `cmd 0x5C` 身份请求：按官方现场顺序发送 `0x18/0x74/0x5C`，等待学生回 `0x06` 登录帧后再发 `0x2D/策略/0x1C` 配置段（超时仍继续配置，兼容旧端）。此前缺少 `0x5C` 会导致官方学生端不回登录身份，表现为连不上/不上线。
- 修正文本消息快捷命令为 `cmd 0x0A`（原误写为 `0x10`）；键盘锁载荷改为空载荷并按 `f1=0/1` 区分锁定/解锁；新增身份请求 `0x5C`、解锁键盘、结束考试快捷项。
- 服务端解析学生 `cmd 0x06` 登录帧（主机名/用户/时间/座位/MAC/IP），通过回调传给界面展示。

### 变更
- 9003 教师页整体改版为业务界面：左侧「连接与监听 + 在线学生」；中部「常用功能 / 行为管控 / 高级 / 自定义帧」三页签，原始 cmd/f1/f2/f3 只保留在高级页。
- 常用功能提供发送握手、请求学生身份、开启功能、发送会话配置、请求缩略图、黑屏/解除黑屏、锁定/解锁键盘、结束考试、文本消息、远程命令、目录查询等按钮与输入项。
- 行为管控改为面向业务的下拉与列表（常用方案、网络、程序黑/白名单、程序动作、USB、外设、提示语、程序限制列表），实时显示将下发的动作摘要，不再要求手填策略字母。
- 服务端低频参数（学生 IP/名称、控制端口、缩略图刷新间隔、持续秒、握手间隔、广播频道/间隔、启动时策略、单会话退出）与自定义帧收进高级页。

### 验证
- 已通过：新增握手/身份测试覆盖 `0x5C → 0x06` 与教师端解析回调；策略映射测试覆盖网络/程序/USB/外设位与常用方案；GUI 回归覆盖三页签、身份显示、业务按钮发送 `0x0A/0x5C/0x70`；smoke、arch 286/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.48.0。
- 未验证：真实 Windows 官方学生端在伪教师端下的完整握手、黑屏/键盘锁/行为管控落地效果（本机 Linux，以协议回环、抓包样本和本地模拟学生端验证）。

## [1.47.2] - 2026-12-19

### 变更
- 页签顺序调整：伪学生端与 9003 教师（伪教师端）互换位置，窗口内依次为首页、伪学生端、9003 教师、9030 命令等。
- 伪学生端连接区改版：顶部「本机频道」右侧显示「建议的教师机：当前频道对应的教师机 IP」（不展示端口）；「教师机」行改为只读下拉菜单，条目格式为「频道 x · 教师机IP x」，内容来自启动扫描已获取的教师机列表，默认选中当前频道建议项，也可从下拉中手动切换。
- 教师机端口与「手动指定教师机」移入默认收起的高级设置：端口默认 9003、单独填写；手动指定只接受 IPv4，启用后停用下拉选择；连接状态与日志提示不再在 IP 后显示端口。
- 首页 7777 扫描缓存新增 `items` 字段（每台教师机的 IP、频道号与原始掩码）；下拉列表保留全部已获取教师机，`current_teacher()` 优先取与当前频道匹配的一台。

### 验证
- 已通过：首页缓存测试覆盖 `items` 映射与当前频道优先选择；GUI 回归覆盖页签互换、建议教师机、下拉条目格式与默认选中、下拉切换、高级设置内端口校验与手动指定、地址拒绝拼接端口、刷新钩子更新；smoke、arch 285/0、undefined 0、selftest、界面冒烟、截图一致、win_check、打包 1.47.2。
- 未验证：真实 Windows 多教师机 7777 广播环境下的下拉排序与手动切换现场效果（以缓存夹具与本地 TCP 模拟验证）。

## [1.47.1] - 2026-12-19

### 新增
- 伪学生端内置 Windows 桌面抓屏：标准库 `ctypes` 调 GDI `BitBlt` 取虚拟桌面像素，GDI+ 缩放并编码 JPEG，默认回传缩略图不再需要 ffmpeg 或 Pillow；非 Windows/桌面不可见/API 失败时自动回退 ffmpeg（安装目录/PATH）与 Pillow。
- 高级设置新增「启用固定缩略图」开关：默认关闭；启用后必须选择存在且可读的 JPEG 文件，否则拒绝连接，未启用时路径输入禁用且不会使用固定文件。

### 变更
- 缩略图取图顺序调整为：启用固定 JPEG 时使用固定文件；否则优先 Windows 内置 GDI/GDI+，再回退 ffmpeg、Pillow。固定 JPEG 不再是默认首选。
- 伪学生端抓屏失败提示、悬停说明、README 与协议说明同步更新为「内置 GDI/GDI+ 默认，ffmpeg/Pillow 后备」。

### 验证
- 已通过：新增抓屏优先级回归覆盖固定 JPEG（仅启用时）、Windows 内置 GDI/GDI+、ffmpeg、Pillow 的回退顺序；GUI 回归覆盖固定缩略图默认关闭、输入禁用、启用后空值/不存在文件拒绝、有效 JPEG 通过；smoke、arch 285/0、undefined 0、selftest、界面冒烟、截图一致、win_check。
- Windows 验证：GitHub Actions `win-toolkit-check` 新增 `student-capture` 步骤（windows-latest，Python 3.8/3.11），真实调用内置抓屏并校验 64×64 JPEG；本机 Linux 未直接运行 Win32 抓屏代码。

## [1.47.0] - 2026-12-19

### 变更
- 完全重写伪学生端页面：默认按本机频道自动读取启动时缓存的教师机地址（复用首页 7777 扫描缓存，不重复扫描/读取）；频道与教师机只读展示；手动指定教师机改为开关，默认关闭，打开后可填写 IPv4 或 IPv4:端口。
- 移除常驻的服务器、用户、机器名/MAC/IP、心跳秒、JPEG 路径等手填项：本机身份自动读取系统信息并以只读摘要展示；座位、固定缩略图 JPEG、9100 接收目录、重连间隔与「允许执行 0x0D 命令（危险）」收进默认收起的「高级设置」。
- 页面布局改为左侧连接与身份卡片、右侧运行摘要 + 已收命令 + 日志；按钮与悬停文案同步润色。

### 修复
- 首页 7777 启动扫描结果按本机频道过滤：其它频道的教师广播不再进入当前教师机缓存，`current_teacher()` 取到的必为同频道教师机；并补通道不匹配测试。

### 验证
- 已通过：GUI 回归覆盖频道/教师机缓存自动展示、默认不显示手动输入、手动指定教师机与非法地址拒绝、高级设置默认收起/展开、刷新钩子与 `_build_options`；单元测试覆盖首页 7777 扫描结果按本机频道过滤；smoke、arch 284/0、undefined 0、selftest、界面冒烟、27 张截图重拍一致、win_check。
- 未验证：真实 Windows 教师端广播存在时启动缓存自动选中正确教师机与手动指定覆盖的现场连接效果（本机 Linux，以缓存桩与本地 TCP 模拟教师端验证）。

## [1.46.10] - 2026-12-18

### 修复
- 伪学生端（原 9003 学生页）补全 9003 连接链路：收到教师 cmd 0x5C 后回登录帧 cmd 0x06（0.8 秒内未收到时兜底一次，兼容不发 0x5C 的旧伪教师），f3 按载荷长度填写（旧值 0 导致教师端解析不到主机名/IP）；不再主动多发 0x0B，只有教师发 0x0B 时才回应。
- 缩略图请求 cmd 0x59 回 cmd 0x2B 时按请求 f1 生成对应边长（64/256 等）并回显 f1；自动用 OsEasy 安装目录/PATH 的 ffmpeg gdigrab 或 Pillow 抓取桌面 JPEG（支持固定 JPEG 路径），不再因未传 JPEG 黑屏。
- cmd 0x57 目录请求只处理 f2=1；cmd 0x58 响应体改为 0x285b0 字节、路径位于 0x283a8、f3=长度。
- cmd 0x0D 远程命令 JSON 兼容 UTF-16LE（现场抓包版本）与 UTF-8，执行后回两条 cmd 0x0D 载荷 "1"（与抓包一致）；收到 0x56/f1=0 按官方 3 秒延迟重连；新增断线自动重连（复用界面重连间隔，默认 600 ms）；状态区显示缩略图应答次数；停用不符合官方实现的反向心跳发送。

### 变更
- 页面标题由「9003 学生」改为「伪学生端」；9003 教师页暂不改；心跳/JPEG 路径提示按实际机制更新。

### 验证
- 已通过：新增伪学生端回归覆盖 cmd 0x5C→cmd 0x06 登录帧字段与 f3、cmd 0x59（f1=0x100/64）→cmd 0x2B 回显 f1 与 JPEG、cmd 0x57（f2=1）→cmd 0x58 体布局/长度、cmd 0x0D UTF-16LE/UTF-8 JSON 解析与断线自动重连；smoke、arch 284/0、undefined 0、selftest、界面冒烟、截图一致、win_check。
- 未验证：真实 Windows 教师端下主机名/IP 显示、缩略图黑屏修复与 0x0D 回执的现场效果（本机 Linux，以现场抓包夹具与本地 TCP 模拟教师端验证；Teacher.exe 对 cmd 6 / 43 的解析未逐行反编译；cmd 0x10 与实时屏幕查看 cmd 0x6D kind=5 仍未实现）。

## [1.46.9] - 2026-12-18

### 变更
- 页签切换去掉占位页白屏：鼠标按下页签时在 Notebook 选中前先构建目标页；`materialize` 先切到真页再移除占位页；占位页改用主题 `ttk.Frame`，背景与页面一致。
- 折叠说明（`CollapsibleNotes`）把多行内容合并为单个标签，并在展开/收起后统一提交一次几何计算，减少展开瞬间的区域闪动与文字拖影。

### 验证
- 已通过：GUI 回归覆盖页签按下前预构建不改变当前选中页、占位页为主题 Frame、折叠说明合并为单标签并可正常展开/收起；smoke、arch 284/0、undefined 0、selftest、界面冒烟、27 张截图重拍一致、win_check。
- 未验证：真实 Windows 桌面上的肉眼流畅度与不同 DPI/主题下的观感（本机为 xvfb，仅验证结构与布局行为）。

## [1.46.8] - 2026-12-18

### 变更
- 远程控制「信息概览」改版：本次连接移到设备信息下方，右列整块改为「桌面预览」；预览容器固定请求尺寸并禁止子控件反向撑开，同时删除抓屏状态文字，换帧/占位时预览区不再左右上下抖动。
- 桌面预览自动截图默认间隔由 3 秒改为 0.5 秒（约 2 帧/秒），可调范围 0.2~120 秒；每帧不再写会话日志（仅首帧与失败节流记录），避免刷屏。
- 「实时」开关改名「自动截图」并把间隔时间放到其右侧；移除「抓屏」「保存」按钮，改为「保存一张截图」导出当前帧原始 PNG（断开后仍可保存最后一帧）。
- 预览缩略图上限放大到 480x280，充分利用右侧空间。

### 验证
- 已通过：GUI 回归覆盖本次连接位于设备信息下方、右侧桌面预览固定容器、自动截图默认 0.5 秒、抓屏/状态文案移除、换帧前后预览区宽高不变与「保存一张截图」导出当前帧；smoke、arch 284/0、undefined 0、selftest、界面冒烟、27 张截图重拍一致、win_check。
- 未验证：真实机房 Windows 目标在 0.5 秒间隔下长时间连续截图的 CPU/带宽占用与画面观感（本机以假 Agent 验证流程与布局；默认值及 0.2 秒下限可在界面调整）。

## [1.46.7] - 2026-12-18

### 变更
- 管理员自动提取入口统一到「文件 → 尝试提权」菜单（与「以 SYSTEM 重启」「以 TrustedInstaller 重启」同级），移除顶部栏的「提取管理员权限」按钮。
- 顶部执行方移除主机「刷新」按钮：远端主机下拉在远程控制页目标新增、移除、上线、掉线、主动断开时立即同步，仅保留 3 秒兜底轮询。
- 顶部栏在执行方选择区与「刷新教师机列表」按钮之前各添加一条竖向分隔线。

### 验证
- 已通过：GUI 回归覆盖顶部无管理员/主机刷新按钮、执行方下拉由远程控制页目标变化主动刷新（在线显示、离线过滤）；smoke、arch 284/0、undefined 0、selftest、界面冒烟、27 张截图重拍一致、win_check。
- 未验证：真实 Windows 下多台目标上下线时顶部下拉的现场观感（本机以注入式目标视图验证同步路径）。

## [1.46.6] - 2026-12-18

### 新增
- 顶部执行方栏新增「刷新教师机列表」按钮：清掉当前教师机列表缓存，重新监听 7777 广播获取，并同步首页教师机卡片、顶部摘要以及高级页与「其他」页的教师机输入框。
- 高级「崩溃教师端」页不再放置独立的获取教师机按钮与频道行，教师机 IP 自动读取启动时扫描写入的缓存（可手填）；「其他」页的教师机控件同样自动从缓存填写，仍保留本页的手动获取按钮。

### 变更
- 移除首页顶部「重新扫描教师机（3 秒）」按钮，避免与顶部「刷新教师机列表」重复；首页仍保留启动时自动扫描一次。
- 首页提示与悬停说明同步改为指向顶部刷新按钮。

### 验证
- 已通过：回归覆盖顶部刷新按钮先清教师机列表缓存再重扫并同步首页卡片、「其他」页与高级页；高级页无获取按钮且按缓存/刷新结果自动填写；首页无旧扫描按钮；smoke、arch 284/0、undefined 0、selftest、界面冒烟、27 张截图重拍一致、win_check。
- 未验证：真实 Windows 上教师端在线时点顶部刷新获取 7777 广播并自动填写的现场效果（本机为 Linux，以注入式扫描结果与缓存桩验证）。

## [1.46.5] - 2026-12-18

### 修复
- 「获取教师机 IP」在教师机同时勾选多个频道时被判为频道不匹配：7777 广播的 `channel` 是所选频道的掩码按位或（频道 1、2 同时勾选时为 `2|4=6`），发现逻辑此前用 `channel == 本机掩码` 精确比较，虽然能解析出「频道 1、2」，却永远不命中并最终报「收到了广播，但频道都不匹配」。现在 `core/channel.py` 新增 `intersects()`，按位与判断广播频道是否包含本机频道：包含即命中，不包含仍拒绝。

### 验证
- 已通过：新增多频道广播解析/掩码交集断言、真实 UDP 多频道广播（掩码 6）被本机频道 1 命中的回归用例；smoke、arch、undefined、selftest、界面冒烟、截图一致、win_check。
- 未验证：真实 Windows 教师端多选频道广播的现场发现（本机无教师端，按抓包字段构造报文验证）。

## [1.46.4] - 2026-12-18

### 新增
- 自动提取管理员权限（FodHelper）：普通权限下可通过 `HKCU\Software\Classes\ms-settings\Shell\Open\command` 临时接管 `ms-settings` 协议并由 FodHelper 以管理员令牌重启本工具。提权回收入口（`main.py --fodhelper-finish`）在启动 GUI 前恢复注册表，父进程在 `finally` 再兜底恢复一次：原本不存在的键全部删除，原本存在的值按快照还原，避免残留导致 `ms-settings:` 无法打开设置。
- 启动时检测管理员权限：非管理员启动会弹窗询问是否自动提取管理员权限；左上角新增「提取管理员权限」按钮，「文件 → 尝试提权」菜单新增「自动提取管理员权限（FodHelper）」。

### 验证
- 已通过：新增 FodHelper 回归测试（payload 可逆、命令行拼装、原注册表快照/恢复、已有键值保留、提权成功与启动失败/超时均清理、已是管理员不写注册表）；smoke、arch、undefined、selftest、界面冒烟、截图重拍一致、win_check。
- 未验证：真实 Windows 上 FodHelper 自动提升、UAC 策略拦截情形与 `ms-settings:` 链接恢复效果（本机为 Linux，仅覆盖命令拼装与假注册表生命周期）。

## [1.46.3] - 2026-12-18

### 修复
- 「崩溃教师端」挑空闲 IP 后本机断网：Windows 默认关闭 DHCP 与静态 IP 共存，直接用 `netsh interface ipv4 add address` 会把自动获取 IP 的网卡切成静态并关闭 DHCP，删除临时地址后网络不会自动恢复。现在添加前先对 DHCP 网卡执行 `dhcpstaticipcoexistence=enabled`；清理时若检测到 DHCP 未启用再执行 `source=dhcp`；共存命令失败或无法判断 DHCP 状态时放弃临时地址，退回本机 IP 发送，避免误伤网络。

### 验证
- 已通过：新增 DHCP 共存回归测试（先开共存再添加、清理后恢复 DHCP、共存生效时不重复改 DHCP、共存失败/状态未知时不添加、静态网卡不加共存）；smoke、arch、undefined、selftest、界面冒烟、截图重拍一致、win_check。
- 未验证：真实 Windows 上 `dhcpstaticipcoexistence` 的可用性与 `netsh` 输出解析（本机为 Linux，仅覆盖命令拼装与注入式生命周期）。

## [1.46.2] - 2026-12-18

### 修复
- 9030 / 8045 页切换左侧命令时报文中列宽度反复变化：三列改为同一 `uniform` 列组（权重 2:3:2），列宽按视口比例固定，不再随参数/触发/注意文案的请求宽度重新分配；窗口缩放时保持稳定。

### 验证
- 已通过：GUI 回归新增 9030/8045 全命令切选列宽一致性断言；smoke、arch、undefined、selftest、界面冒烟、截图重拍一致、win_check。
- 未验证：真实 Windows 下的 DPI/字体差异对列宽比例的影响（本机为 Linux xvfb）。

## [1.46.1] - 2026-12-18

### 变更
- 9030 命令目录修正 `multi-config` 的逆向结论：它由学生端设置面板「设 置」（`StuSetWnd.xml` 的 `btn_config`）经安全密码/安全退出确认后发送，`exePath` 为 `<安装目录>\MultiMediaConfig[ForTradition].exe 1`；MMPC 用活动会话 `winlogon.exe` 的 SYSTEM 令牌创建进程，`explorer.exe` 令牌仅用于环境块，`WTSQueryUserToken` 返回值未用于建进程；`exePath` 是原样传入的完整命令行，初始 `SW_HIDE`。
- 9030 命令页显示目录里已有的 `warn` 注意项（此前只定义未渲染）；`multi-config` 字段提示改为完整命令行，默认示例改为 `notepad.exe`，回归提示改为 SYSTEM 身份。
- 根目录整理：删除遗留日志文件 `bug` 与弃用兼容入口 `run_gui.py`（入口统一为 `main.py` / `python3 -m oseasy_toolkit`）；清理 `dist_ci/` 空目录；`outputs/`、`captures/`、`logs/` 加入 `.gitignore`；新增 `OSEASY_OUTPUT_DIR` 环境变量，测试改用临时目录，不再向仓库根写 VOI 备份；README 目录树与目录锚点同步。

### 验证
- 已通过：catalog 回归断言校验 `multi-config` 描述含 SYSTEM/非登录用户、warn 含 SYSTEM/SW_HIDE、trigger 含 `btn_config`/`FUN_004a2980`；smoke、arch、undefined、selftest、界面冒烟、截图重拍一致、win_check。
- 未验证：本机为 Linux，未在真实 Windows 上复核 MMPC 创建子进程的令牌身份、`MultiMediaConfig` 窗口显示与 `warn` 文本的实际排版；结论基于 REA 静态证据与既有 `05_9030_COMMAND_COVERAGE.md` §10。

## [1.46.0] - 2026-12-16

### 新增
- 远程控制 Agent 在会话 0（SYSTEM / MMPC 服务会话）可以抓取当前登录用户桌面的截图：启用 SeTcbPrivilege（及 SeAssignPrimaryTokenPrivilege、SeIncreaseQuotaPrivilege），用 WTSGetActiveConsoleSessionId / WTSEnumerateSessions 找活动用户会话（优先活动控制台会话），WTSQueryUserToken 取用户令牌，DuplicateTokenEx 转主令牌，再以 CreateProcessAsUserW（lpDesktop=winsta0\default、隐藏窗口）在用户会话里启动 worker。
- Python 模式：用同一个 sys.executable 以 `-c` 执行内嵌的 base64 worker 源码（同一套 GDI BitBlt + zlib PNG 编码写临时文件，父进程读回）。
- PowerShell 模式：`powershell.exe -EncodedCommand` 运行 worker（System.Windows.Forms / System.Drawing CopyFromScreen 保存 PNG）；令牌/会话辅助用 Add-Type 内嵌 C#（OeUserShot），只在首次会话 0 截图时编译。
- worker 输出走 `%SystemRoot%\Temp\oe_shot_*.png`（不存在时退回系统临时目录），父进程读后删除；worker 失败把原因写 `.err` 回传；20 秒超时终止并报错。

### 变更
- 界面：会话 0 不再关闭实时截图，也不再提示「只会得到黑图」；改为日志提示「截图会转到当前登录用户会话里执行；没有已登录用户时截图会失败」。
- 删除 shotview.note_session_zero()（不再需要禁用实时截图）。

### 验证
- 已通过：tests/cases/agent_resilience.py 新增 test_agent_user_session_shot（两版模板都含 WTS 令牌 + 用户会话 worker 链路；Python worker 源码可解析且可执行定义）；smoke ALL PASS、arch、undefined、selftest、界面冒烟、截图重拍一致、win_check。
- 已通过：本机用 PowerShell 7.4.6 解析生成的 PS 脚本（0 错误）、用 Add-Type 编译 OeUserShot C# 助手（编译通过）、运行去掉 Windows 专属 SHOT 分支的 PS 脚本连接本地监听器并完成 HELLO4/PING/PWD/BYE。
- 未验证：真实 Windows 上 WTSQueryUserToken + CreateProcessAsUser 在用户会话启动 worker 的完整链路（本机为 Linux，无 Windows 会话/GDI）；用户会话下的 GDI 截图（含多显示器/锁屏/不同缩放）；非 SYSTEM 身份运行 Agent 时会因缺 SeTcbPrivilege 失败（会返回原因）。

## [1.45.3] - 2026-12-16

### 修复
- PowerShell 模式投放后连不上任何主机：9030 的 kill3.bat 以 SYSTEM 身份执行，其 PATH 可能不含 WindowsPowerShell，裸 `powershell` 解析不到；改为 `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe` 绝对路径。下载器同时清掉系统代理（`$w.Proxy=$null`）并按 UTF-8 解码（`[Text.Encoding]::UTF8`），避免 WebClient 默认走代理或按系统 ANSI 解码 UTF-8 脚本。
- 首次连接后状态立刻跳回「等待回连」但仍能执行命令：倒计时线程每秒通过 bg.post 排队的 `_set_state(STATE_WAITING, …)` 在回连成功后仍会执行并覆盖 ONLINE；另一个来源是 `_deploy_sent` 晚于 `_on_online` 执行时再次写等待状态并起倒计时。现在倒计时回调、超时处理都在执行时复查状态，`_deploy_sent` 发现已在线时不再改状态。
- 频繁掉线重连、日志刷屏：重复投放会多起一个目标端脚本或多建一个同地址目标视图；新连接到达时服务端直接顶掉旧连接（不发 BYE），旧脚本 10 秒后重连又顶回去，两个脚本无限互踢。现在：两版目标端脚本新增同机同端口单实例互斥量（Python `CreateMutexW`、PowerShell `System.Threading.Mutex`），重复投放的新脚本直接退出；在线目标收到回连时先 ping 现有连接（2 秒），正常就给新连接发 BYE 令其退出、失败才替换；同一地址复用已有目标视图，已在线时拒绝重复投放并提示先断开。
- `_on_lost` 的重复判死回调只处理一次。

### 变更
- `stop_with_timeout` 从 targetview.py 移到 shutdownall.py（targetview.py 到达 760 行结构上限）。

### 验证
- 已通过：新增 tests/cases/agent_resilience.py 4 个用例（模板单实例与 PowerShell cmd3 加固、在线去重探活、同地址复用/在线拒绝重复投放、倒计时/超时/部署回调状态竞态）；smoke ALL PASS、arch 282/0、undefined 0、selftest OK、win_check OK、界面冒烟、截图重拍一致。
- 已通过：本地用 PowerShell 7.4.6 实际运行生成的 PowerShell 脚本与新的 cmd3 下载器（连接、HELLO4、PING/PWD、BYE；Linux 下替换了 SHOT 分支的 Windows.Forms 引用与 -WindowStyle）。
- 未验证：真实 Windows 上 SYSTEM PATH 缺 WindowsPowerShell 的机器是否由此解决（本机为 Linux）；PowerShell 5.1 与 7 的差异（-WindowStyle、KeepAliveValues 等）；真实环境多脚本/多视图互踢的复现（用替身覆盖判定逻辑）。

## [1.45.2] - 2026-12-15

### 移除
- 「VOI 还原」的抓策略包功能整体移除：被动抓包、本地 ZMQ 转发、ZMTP 帧切分、策略回包解析、`plugin.json` 临时改写与还原、抓包前体检与重连方式选择、已抓包文件解析（`features/voi/grab.py`、`domain/voi_policy.py`、`features/voi/policy.py` 的转发与解析部分、页面对应控件与悬停说明）。实测 1.45.0 的改还原方式本身已成功、抓包抓不到，抓包改用「抓包」页。
- 「策略与补丁」子页的「还原 plugin.json」按钮移除（不再改写该配置）。

### 新增
- 重启 VOI 客户端：概览工具栏与「组件与日志」子页各有一个入口。按「结束全部 VoiClient.exe 进程（含子进程）→ 未被禁用时试 `sc start` → 禁用或启动失败时按服务登记的 BINARY_PATH_NAME 直接拉起 → 回查进程」执行，失败码翻成中文说明。
- 「组件与日志」子页新增「服务被禁用时先改成「手动」」勾选：勾选后若服务启动类型为 DISABLED，重启前先把启动类型改成手动再起服务（一次系统改动，默认不勾）。

### 变更
- 「策略与补丁」子页仅保留 serveraddr 只读显示与 ImageManageHelper 补丁（打补丁 / 从备份还原 / 打开插件目录）。
- `features/voi/policy.py` 只保留 `config_path` 与 `server_addr`；`state.snapshot()` 去掉 `pending` 字段。
- `platform/win/voi_proc.py` 改为重启客户端专用：`restart_client` 取代原来的抓包用 `restart(state/process/none)`，去掉连接枚举与体检；保留 1058/1061/1056 等失败码翻译。
- `platform/win/voi_ctl.py` 的 `restart_service` 不再被页面调用（SCM 停止/启动对 VoiClient 无效），保留为平台接口。
- VOI 还原页改为双栏：左侧四个子页、右侧日志占满整列（原先日志挤在底部只有五行、右侧大面积空白）；四个子页补齐列权重，内容撑满左栏。

### 验证
- 已通过：`tests/smoke.py` 移除 7 个抓包相关用例、新增 `test_voi_restart_client`（正常路径、服务被禁用时直接拉起、勾选改手动后 sc start、sc start 失败回落拉起、杀进程失败报错、拉起后无进程报错）；界面冒烟新增重启按钮与「抓包控件已移除」断言。
- 已通过：分层检查、未定义名检查、`main.py --selftest`、`tests/win_check.py`、截图重拍一致。
- 未验证：真实 Windows 上结束 VoiClient 进程树后，`sc start` 或直接按 BINARY_PATH_NAME 拉起能否让它完整恢复运行；勾选改成手动启动类型后 `sc start` 是否成功。

## [1.45.1] - 2026-12-15

### 修复
- 「VOI 还原」的抓策略包在现场必然失败：它只会执行 `sc stop` + `sc start`，而 `VoiClient` 的 `sc stop` 返回 1061（服务不接受停止控制）、`sc start` 返回 1058（服务被禁用），客户端从未重连，20 秒后固定报「客户端没有重新连接」。
- 抓包计时的口径错误：固定从开始抓取算 20 秒，而不是从客户端真正连上转发端口那一刻开始算。

### 新增
- 被动抓包（默认方式）：用 raw socket 抓 678 端口现有流量，不需要重启任何组件；抓到策略回包即提前结束。
- 抓包前体检：显示服务状态、启动类型（DISABLED/AUTO 等）、`VoiClient` 进程 PID 与到管理端的 TCP 连接数。
- 转发方式可选三种重连手段：不重启、重启服务（可选先把被禁用的服务改成手动）、结束进程并重启；`sc` 失败码翻成中文说明（1058/1061/1053/1060 等）。
- 抓包产物改为「按流拼接的原始字节 + 同名 `.json` 索引」，被动与转发两种方式同构，可离线解析。

### 变更
- 页面抓包区改为「方式」单选（被动抓包 / 本地转发）+「转发时怎么让客户端重连」下拉；选被动时重连控件自动置灰。
- 抓取秒数上限由 120 放宽到 300；被动方式默认 60 秒。
- 移除了原先把超时固定为 20 秒且必然走 SCM 的旧抓包实现，避免两条路径行为不一致。

### 验证
- 已通过：新增 4 个用例（`sc qc` 启动类型解析与 `sc config` 参数、1061/1058 文案翻译与命令行拆分、抓包文件「按流拼接 + 索引回流」、被动抓包在非 Windows 上明确拒绝）；界面冒烟新增抓包方式切换与置灰断言；分层检查、未定义名检查、selftest、截图重拍。
- 未验证：真机上的被动抓包能否抓到 ZMTP 策略回包（需要管理员 + 现场有 678 连接）；「结束进程并重启」能否让 3 个进程的客户端树完整回来；改成手动启动类型后 `sc start` 是否成功。

## [1.45.0] - 2026-12-15

### 新增
- 首页「OsEasy 安装与版本」卡片新增「VOI 还原模式」一行：读取本机 VOI 客户端的还原方式与磁盘条数，未安装或驱动未就绪时照实显示原因。
- 新增「VOI 还原」页签，含四个子页：概览（控制设备、权限、OS 信息、逐盘还原方式表、导出 dump、退出编辑模式）、还原模式（选盘与方式、预览、写入、备份回滚）、策略与补丁（serveraddr、抓策略包、DLL 补丁）、组件与日志（服务重启、日志尾读与筛选）。
- 还原方式读写：解析并改写 0x87D6 字节的 VP_OS_INFO，第 i 条磁盘记录的还原类型在 `+0xFD5+i*0xC91`、还原日期在 `+0xFD6+i*0xC91`；读取走 `VH_GetCurOsInfo`（IOCTL 0x222030），写入走 `VH_UpdateOsInfo`（IOCTL 0x222038）。
- 写入保护链：写前落原始二进制备份（备份失败即不写）、驱动返回成功后回读逐盘校验、不一致自动回灌备份、非管理员拒绝写入。
- 服务端策略包抓取：把 `plugin.json` 的 serveraddr 临时指向本机 ZMQ 透明转发端口，落盘原始字节并解析「1 字节条数 + n*0xCA」的策略回包（类型 +0x77、日期 +0x78）；无论成败都还原配置，异常退出后可用「还原 plugin.json」补做。
- `ImageManageHelper.dll` 策略补丁：3 个还原类型写入点与 3 个还原日期写入点整条改 NOP，先备份 `.voi-bak`，按已知哈希与站点字节双重校验，版本不符时拒绝按偏移修改。
- 组件与日志：`VoiClient` 服务状态与重启、日志尾读（`VoiClient.log`/`ImageManage.log` 等）、按「还原相关/策略相关」关键词筛选。
- 新增环境变量 `OSEASY_VOI_DIR`（客户端目录）与 `OSEASY_VOI_OSINFO`（非 Windows 上的样本 dump，供测试与截图复现整条读写链路）。

### 变更
- 首页采集新增 `voi` 一项；「OsEasy 安装与版本」卡片字段顺序调整为：安装目录、OsEasy 版本、本机角色、VOI 还原模式、当前频道、core.conf、缺失文件、安装盘。
- 页签顺序中「VOI 还原」位于「OsEasy 配置」之后、抓包之前，共 15 个页签。

### 验证
- 已通过：`tests/smoke.py` 新增 13 个 VOI 用例（结构偏移、解析/改写/越界拒绝、枚举文案、策略回包解析、ZMTP 帧切分、补丁站点表、补丁应用/还原/拒绝错版本、读写回滚链路、策略地址改写与还原、本地转发抓包、首页摘要、页签登记一致性、日志筛选键）。
- 已通过：界面冒烟新增 VOI 场景（四子页、逐盘表、预览→写入→回读、备份回滚、补丁开关、服务与日志、退出契约）；分层检查、未定义名检查、`main.py --selftest`、`tests/win_check.py`、截图重拍一致。
- 未验证：真实 VOI 客户端上的驱动读写（本机没有 `\.\VOiKernel`）；管理端 678 端口的实际策略回包结构；`ImageManageHelper` 补丁在「每次还原」周期内的持久性；`\.\VOiKernel` 的 ACL 是否允许普通管理员写入。

### 安全
- 涉及内核驱动写：所有写入都以「先备份、后回读、不一致自动回灌」为前提，并在确认框中标注该操作直接改磁盘元数据。
## [1.44.3] - 2026-12-15

### 修复
- 远程控制刚连上就掉线、之后周期性「断开 → 重连」：心跳每 5 秒发一次 PING、超时只有 3 秒，刚上线时的抓图与 INFO/PWD、浏览 `C:\` 根目录时的目录列举都会把 PING 排在后面，一旦超时即关闭连接，目标端脚本随即重连。
- 掉线重连后文件浏览跳回 `system32`：重连时按「Agent 当前目录」重新列举，丢掉了用户正在看的目录。

### 变更
- 心跳只探测真正空闲的会话：最近 20 秒内有过收发、或正在执行后台操作时跳过该次探测。
- 单次 PING 超时由 3 秒放宽到 8 秒。
- `Client` 记录最后一次收发时刻（`last_io`），供心跳判断会话是否活跃。
- 文件页新增 `restore_after_reconnect()`：重连后回到断开前所在目录。

### 验证
- 已通过：`tests/smoke.py` 新增心跳判定用例（刚有收发不发 PING、后台忙不发 PING、空闲且 PING 失败判掉线、空闲且成功不掉线）、分层检查、`tools/check_undefined.py`、`main.py --selftest`、`tests/win_check.py`、界面冒烟；截图重拍一致。
- 未验证：真实 Windows 目标机上浏览大目录（如 `C:\Windows`）时的重连行为，需现场复核。

## [1.44.2] - 2026-12-14

### 新增
- 局域网扫描对话框新增「不显示教师机」：扫描开始前把首页缓存中的教师机地址从目标列表中剔除，扫描过程中也不会向它们发探测包；已完成的扫描同样按此过滤结果表，取消勾选立即恢复显示。

### 变更
- 扫描对话框的说明文字补充该项的行为描述。

### 说明
- 教师机地址取自首页启动扫描写入的缓存（有效期 120 秒），此处不重复绑定 7777；缓存过期即视为没有教师机，不做过滤。
- 在目标层跳过而非扫描后丢弃：三重指纹会向 9003 发探测，对教师机做该探测会影响其已有会话，与「9003 跳过本机」同一考虑。

### 验证
- 已通过：界面冒烟新增断言（勾选后结果表隐藏该地址、目标列表被跳过、取消勾选恢复、未勾选时不改动目标）、全套自检、分层检查、`tests/win_check.py`；截图随界面重拍。

## [1.44.1] - 2026-12-14

### 变更
- 进程信息统一走 `platform/psapi`：进程表、镜像路径与按名结束进程优先使用内置 psutil，取不到时回落 ctypes。受影响处：补丁页进程快照与「结束进程」、回归观测、首页进程状态、安装目录定位。
- 服务状态与二进制路径优先使用 psutil（`scm.query` / `scm.binary_path`），取不到时回落 `sc query` / `sc qc`；ARP 驱动检查、解锁动作与配置页服务状态随之受益。
- 内存总量优先取 `psutil.virtual_memory().total`，回落 `GlobalMemoryStatusEx`。

### 验证
- 已通过：`tests/smoke.py`（新增用例注入模拟 psutil，断言进程表、镜像路径、结束进程、服务状态与路径、内存总量以及 `scm.query` 均走 psutil，且在不启动 `sc` 子进程的情况下返回）、分层检查（266 模块，0 违规）、`tools/check_undefined.py`、`main.py --selftest`、`tests/win_check.py`、界面冒烟；界面未改动，截图保持一致。
- 未验证：Windows 上真实 psutil 调用与服务枚举（本机为 Linux，仅验证回落分支与注入分支）。

## [1.44.0] - 2026-12-13

### 新增
- 内置 psutil 5.9.8（BSD-3-Clause）：源码置于 `oseasy_toolkit/vendor/psutil`，Windows 轮子为 cp37-abi3，一个二进制覆盖 Python 3.7 以上，随包分发，用户无需安装。
- `platform/psapi.py`：进程信息的统一入口，提供 `process_rows`、`exe_map`、`names`；内置 psutil 可用时走它，否则回落本仓库的 ctypes 实现。

### 变更
- 安装目录定位的进程一级改用 `psapi`，可用时不再自行枚举镜像路径。
- 首页进程状态在 psutil 可用时不再启动 `tasklist` 子进程。
- `tools/arch_check.py` 与 `tools/check_undefined.py` 跳过 `vendor`：原样第三方代码不按本仓库规则评判。

### 验证
- 已通过：`tests/smoke.py`（新增内置文件齐全与非 Windows 回落的用例；打包范围断言 pyd 进入完整包与精简包）、分层检查（266 模块，0 违规）、`tools/check_undefined.py`、`main.py --selftest`、`tests/win_check.py`；界面未改动，截图保持一致。
- 未验证：Windows 上 psutil 的实际调用路径（本机为 Linux，仅验证了回落分支与打包内容）。

## [1.43.1] - 2026-12-13

### 新增
- `features/oseasy_config/locate.py`：安装目录三级定位 —— 先查服务（`sc qc` 的 `BINARY_PATH_NAME`，MMPC 优先），再查进程镜像路径（MMPC / Student / Teacher / MultiClient / ScreenRender），都没有才返回未知。
- `platform/win/scm.binary_path()`、`platform/win/elevate.privilege()`（普通用户 / 管理员 / SYSTEM / TrustedInstaller）、`features/home/status.broadcast_of()`（按当前教师机地址探测 7778 组播）。

### 变更
- 首页「本机」移除 Python 一行（与「工具箱」重复），末尾新增「权限」一行。
- 首页「安装与版本」移除「目录状态」一行；安装目录检测不到时直接显示「未知」，找到时在括号内注明来源（服务或进程）。
- 首页「运行状态」新增「屏幕广播」一行，显示当前教师机频道下是否收到广播流。

### 修复
- 启动扫描进行中点击「刷新」或「重新扫描教师机」会被静默丢弃：改为排队，扫描结束后补跑一次。

### 验证
- 已通过：`tests/smoke.py`（新增安装目录定位、权限标签、屏幕广播探测用例）、界面冒烟、分层检查、`tools/check_undefined.py`、`tests/win_check.py`。
- 截图随界面重拍。
- 未验证：真实 Windows 上 `sc qc` 与进程镜像路径的实际返回（本机为 Linux）；无教师端时的广播探测只覆盖「无地址不探测」与打桩路径。

## [1.43.0] - 2026-12-13

### 新增
- 首页在启动后自动执行一次教师机扫描（7777 广播，3 秒窗口），与首屏绘制并行，不阻塞窗口显示。
- 顶部执行方栏右侧新增当前设备摘要：本机地址、当前教师机地址与频道，每 3 秒从缓存刷新。
- `features/home/status.py` 新增 `teachers_cached`、`current_teacher`、`teacher_ip`、`current_local_ip`，供其它功能直接读取扫描结果。

### 变更
- 教师机扫描结果缓存期限由 20 秒延长至 120 秒；首页刷新与顶部摘要均复用该缓存。
- 主动扫描不再读取旧结果：`teacher_scan=True` 时强制真正绑定端口扫描一次。
- 首页按钮改为「重新扫描教师机（3 秒）」；未取到结果时显示「本次未取到（可重试）」而非「未扫描」。
- 投屏页的自动监听在缺少教师机地址时先取缓存，命中则直接武装，不再重复监听 7777。

### 验证
- 已通过：`tests/smoke.py`（新增教师机缓存复用、主动扫描强制真扫的用例）、界面冒烟（新增启动即扫与顶部摘要断言）、分层检查、`tests/win_check.py`。
- 截图随界面重拍（25 张一致）。
- 未验证：Windows 上与学生端同时绑定 7777 时的广播投递分流表现。

## [1.42.2] - 2026-12-13

### 修复
- 顶部执行方选择「本机」时，右侧的远端设备下拉与「刷新」按钮仍可操作，容易被理解为切换设备即可远端执行；现按执行方置灰。

### 变更
- 执行方栏新增控件状态同步：本机模式下远端下拉与刷新均不可用；切到远端且存在在线目标时恢复为可选与可用。

### 验证
- 已通过：界面冒烟新增三组断言（本机模式、选定远端但无在线目标时的回落、有在线目标时的可用状态）、全套自检、分层检查、`tests/win_check.py`。
- 截图随界面重拍。
## [1.42.1] - 2026-12-13

### 变更
- README 按标准项目文档结构重写：项目概述、功能特性、系统要求、安装与运行、图形界面、关键操作、
  命令行、配置、目录结构、数据与兼容性、已知限制、安全与合规、开发与测试、版本策略，
  并附端口速查、常见问题与许可。
- 图形界面一章按页签组织，每页统一为用途、字段、操作与限制，并配当前版本截图。
- 变更日志改写为 Keep a Changelog 格式，取消章节编号，按版本号倒序排列。
- README 不再收录功能原理、逆向依据与实现取舍，相关内容后续另行整理。

### 移除
- README 中的「功能与迁移对照」表（早期原型到现有模块的对应关系，属历史材料）。
- README 与变更日志中的章节编号及其交叉引用。

### 新增
- `docs/development/DOC-STYLE.md`：语言语气、变更日志格式、README 章节顺序与校验规则。

### 验证
- 已通过：`tests/smoke.py`（文档结构用例改为校验章节连续、截图引用存在、当前版本已记录）、
  `tools/arch_check.py --strict`、`tools/check_undefined.py`、`main.py --selftest`、`tests/win_check.py`。
## [1.42.0] - 2026-12-13

### 新增
- `core/channel.py`：7777 频道掩码与频道号互换的纯函数（`mask_of`、`channels_of`、`channel_of`、`describe`、`parse_channel`）。
- `find-teacher --mask`、`teacher --broadcast-mask`：需要按报文原值操作时可直接指定掩码。

### 变更
- 首页「听到的频道」由显示报文原值改为显示频道号，原值以括号附注；`teachers_of()` 的 `channels` 改为频道号，新增 `masks` 保留原值。
- 教师机控件的手动过滤入口改为填写频道号（选项「手动指定频道」），`resolve_channel()` 新增 `channel` 模式。
- 教师页「广播频道」与 `--broadcast-channel` 改为填写频道号，构造服务端参数时换算为掩码；填 0 仍表示不发送广播。
- 抓包解码与伪教师广播日志在掩码后附注频道号；`config/tooltips.py` 中五条相关说明同步改写。

### 修复
- 修正 `resolve_channel("auto")` 说明文本把掩码当作频道号输出的问题。
- 删除 `app/gui/pages/teacher.py` 顶部重复的 `import` 语句。

### 验证
- 已通过：`tests/smoke.py`、`tools/arch_check.py --strict`（264 模块，0 违规）、`tools/check_undefined.py`、`main.py --selftest`、界面冒烟、`tests/win_check.py`，截图 25 张重拍一致。
- 未验证：真实教师端广播中 `channel` 是否恒为单一位置位；伪教师改为发送掩码后官方学生端能否发现。

## [1.41.0] - 2026-12-12

### 修复
- 9030 与 8045 页中间列被压缩至 227 像素、参数说明反复折行：`LogPanel` 的文本控件默认宽度为 80 字符（约 646 像素），使三栏请求宽度合计超过窗口，列权重失效。文本控件改为固定 24 字符宽。
- 命令表列宽由 170/330/50 调整为 120/180/44，并启用按列拉伸。

### 变更
- 三栏权重调整为 2:3:2，左栏改为四向填充；报文正文收起时多余高度分配给参数区，展开时转给正文区。

### 验证
- 已通过：全套自检、分层检查、界面冒烟与截图重拍。实测三栏宽度为 472 / 455 / 393 像素。
- 未验证：1180 像素窗口宽度下命令表出现横向滚动。

## [1.40.0] - 2026-12-12

### 变更
- 远程控制页的 CLI 输出框改为可收起，收到输出时自动展开。
- OsEasy 配置页日志高度由 7 行减至 5 行；该页日志由三个子页与后台线程共同写入，收起状态下展开涉及跨线程操作，故不做收起。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.39.0] - 2026-12-12

### 新增
- `app/gui/common/collapse.py`：统一的折叠说明组件 `CollapsibleNotes`，供投屏、高级与抓包页复用。

### 变更
- 三个页面的说明区改为折叠组件，标题显示条目数与展开动作。
- 教师、学生与 8045 页的列宽重新分配。

### 验证
- 已通过：全套自检、界面冒烟、截图重拍。

## [1.38.0] - 2026-12-12

### 变更
- 教师页命令参数区与日志区列宽调整为 1:2，标签由「文本」改为「命令参数」。
- 学生页列宽调整为 2:1；挂载页日志改为可收起，出现消息时自动展开。

### 修复
- 补丁页重复刷新时提前返回，体检结果按上次状态去重，避免刷新期间界面抖动。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.37.0] - 2026-12-12

### 变更
- 页面说明区默认收起，需要时展开；说明内容较多的页面改为「说明」折叠块。
- 投屏功能拆分为子页签，本机 IP 设置与其分离。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.36.0] - 2026-12-12

### 变更
- 页签名称调整：`8045 命令`、`投屏 / 本机 IP`；悬停说明与快捷键表同步。
- 授权勾选项在相关页面统一用词与位置。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.35.1] - 2026-12-12

### 变更
- 契约测试补充分帧单位与握手分支的对账项。

### 验证
- 已通过：全套自检。

## [1.35.0] - 2026-12-12

### 新增
- `features/agent/protocol.py`：集中定义代理命令、应答、握手形式与分块标签；`tests/cases/agent_contract.py` 校验脚本模板、客户端与规格三方一致。

### 变更
- 代理脚本模板与客户端改为引用同一份规格，不再各自维护命令名。

### 验证
- 已通过：全套自检（含新增契约测试）。

## [1.34.2] - 2026-12-12

### 修复
- 扫描结果表默认按置信度排序，排序箭头方向与实际顺序一致。
- 授权勾选状态改为全局唯一来源，避免各页各存一份。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.34.1] - 2026-12-12

### 变更
- 退出时多目标关闭改为并发执行并共用一份时间预算（`agent/shutdownall.py`）。
- 代理监听握手改为线程池处理（并发 8），首页九项状态采集改为线程池并发。

### 修复
- 心跳线程增加代次计数，避免重复启动。

### 验证
- 已通过：全套自检、界面冒烟与截图重拍。
- 未验证：100 台规模下的退出与重连耗时。

## [1.34.0] - 2026-12-12

### 变更
- 「其他」页拆分为 `other/` 包（公共、投屏、本机 IP 与容器），原导入路径保留转发。
- 9030 页的转发方法独立为 `mmpc9030/forward.py`。
- 扫描结果表改为批量刷新并去抖。

### 验证
- 已通过：全套自检、分层检查与界面冒烟。

## [1.33.1] - 2026-12-12

### 修复
- 代理会话重连后心跳线程重复启动。
- 扫描重复进入时上一次的结果覆盖新结果。
- 远端执行结果回传串台：按目标串行化并校验一次性随机串。
- 会话断开后界面仍显示在线。

### 变更
- 文件下载改为先写入临时文件再原子替换，避免残留半截文件。

### 验证
- 已通过：全套自检。

## [1.33.0] - 2026-12-12

### 新增
- 新增 `osconfig` 与 `mount` 两个命令行子命令，使远端执行中参数明确的页面操作均有对应入口。
- 反连握手新增 16 位十六进制通道口令。

### 修复
- 远端执行不再在本机静默回退：未连接目标时明确提示，而非假装在远端执行。
- 下载路径按来源地址净化，拒绝目录穿越。

### 验证
- 已通过：全套自检与界面冒烟。
- 未验证：`mount --method admin_share` 在真机上的 `net use` 结果；`osconfig` 对真实 `core.conf` 的写入。
## [1.32.0] - 2026-12-11

### 新增
- 全部页面接入远端执行：参数明确的操作直接映射到命令行子命令，参数组合复杂的操作经远端命令确认窗执行（涉及 12 个文件、18 处入口）。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.31.0] - 2026-12-11

### 变更
- 「一键全部」改为「批量连接」：先打开扫描对话框，勾选目标后再连接。
- 扫描对话框增加搜索、仅显示在线目标、反选、全选与导出，并支持常用快捷键。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.30.2] - 2026-12-11

### 修复
- 批量连接首次回连时弹出恢复确认。
- 批量连接被 8 台上限截断，现按实际勾选数量连接。
- 多目标共用脚本服务时的并发访问问题。

### 验证
- 已通过：全套自检。

## [1.30.1] - 2026-12-10

### 变更
- 在 GitHub Actions 上完成 Windows 侧的编译、自检、分层检查与远端链路验证（Python 3.8 与 3.11）。

### 验证
- 已通过：两套 Python 版本的完整检查。

## [1.30.0] - 2026-12-10

### 新增
- 顶部全局执行方选择（本机 / 远端）。
- 远端执行框架：将工具箱自身投放到目标机，以命令行任务形式执行并回传结果。

### 修复
- 确认对话框内容过长时溢出窗口。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.29.1] - 2026-12-10

### 变更
- 原 9030 页内的代理子页拆分为独立一级页签「远程控制」，9030 页只保留命令发送。

### 验证
- 已通过：全套自检、界面冒烟与截图重拍。

## [1.29.0] - 2026-12-10

### 新增
- 代理支持同时连接多个目标，每目标独立的终端、文件浏览与会话日志。
- 掉线自动恢复：目标端脚本保活重连，重连时提示恢复或接入。

### 变更
- 主动断开时目标端清理自身并退出；正常关闭工具时逐个发送退出指令。

### 验证
- 已通过：全套自检与界面冒烟。
- 未验证：目标机重启后的重连时延。

## [1.28.34] - 2026-12-09

### 修复
- 目标机 9030 未监听时，投放立即判定失败并回收本地端口，不再等待反连超时。

### 验证
- 已通过：全套自检。

## [1.28.33] - 2026-12-09

### 修复
- 取消自动监听时界面卡顿：停止操作只置标志位，探测按 200 毫秒分片以便及时中断。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.28.32] - 2026-12-09

### 新增
- 新增直连收流方案：裸 H.264 直接送入播放器标准输入，不封装传输流、不启动本地 HTTP 服务。

### 变更
- 收流设置改为「方案下拉与画面样式单选」，默认使用直连方案。

### 验证
- 已通过：全套自检。
- 未验证：不同播放器版本对标准输入的兼容性。

## [1.28.31] - 2026-12-09

### 变更
- 广播画面延迟优化：每客户端队列由 64 帧改为 3 帧，播放器缓存设为 150 毫秒，首帧时间戳由 1 秒降至 0.1 秒，并调整解码参数。

### 验证
- 已通过：全套自检。实测端到端延迟下降，绝对值依赖目标机性能。

## [1.28.30] - 2026-12-08

### 修复
- WebDAV 挂载返回错误 67 时，按映射子目录与代理探测两条路径给出处理建议。

### 验证
- 已通过：全套自检与挂载页冒烟。

## [1.28.29] - 2026-12-08

### 修复
- 挂载前置检查的认证级别解析、条件判定与错误 1327 的提示。

### 验证
- 已通过：全套自检。
- 未验证：不同 Windows 版本上的 `net use` 返回码差异。

## [1.28.28] - 2026-12-08

### 修复
- 多目标投放时自动端口撞车：改为先绑定端口再生成配置。
- 拖放文件导致界面异常退出：改为入队后由主线程轮询处理。

### 验证
- 已通过：全套自检与界面冒烟。
## [1.28.27] - 2026-12-08

### 新增
- 新增「首页」页签：本机信息、安装与版本、运行状态、教师机发现、工具箱自身状态集中展示。

### 变更
- 首页先绘制骨架，再由后台线程逐项回填；广播扫描仅在点击按钮时执行，文件读取带 5 秒缓存。

### 验证
- 已通过：全套自检与界面冒烟，新增断言校验新建实例建窗时取值表为空。

## [1.28.26] - 2026-12-08

### 新增
- 启动过程输出阶段、耗时与最慢导入模块；输出被重定向时默认静默，可用环境变量强制开关。

### 变更
- 页面模块改为按需导入，启动期导入模块数由 12 个降至 1 个。

### 验证
- 已通过：全套自检。主窗口构造耗时由 170 毫秒降至 72 毫秒（Linux + xvfb 中位数）。

## [1.28.25] - 2026-12-07

### 变更
- 页签改为按需构建，启动只构造首页；网卡枚举增加缓存，一次启动仅查询一次。

### 验证
- 已通过：全套自检。主窗口构造耗时由 357 毫秒降至 170 毫秒，启动期外部进程由 22 次降至 1 次。

## [1.28.24] - 2026-12-07

### 新增
- 挂载页新增「诊断」，汇总平台、权限、端口、已有 SMB 会话、盘符占用、WebClient 配置与代理状态，并可复制报告。

### 修复
- 失败信息保留 `net use` 原文；错误 1219 自动断开旧会话后重试；WebDAV 根目录与端点先行自检。

### 验证
- 已通过：全套自检。

## [1.28.23] - 2026-12-07

### 变更
- 「自动监听」改为全局探测，发现教师端后以置顶弹窗确认再开始收流。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.28.22] - 2026-12-07

### 变更
- 广播画面三种方案平铺展示；应用补丁前询问是否修补；`MultiClient.exe` 改为原地补丁。
- 自动监听在勾选后即开始监听，不需要额外操作。

### 验证
- 已通过：全套自检。

## [1.28.21] - 2026-12-07

### 新增
- 补丁页新增 ffmpeg 补丁：修改 `SDL_UpdateRect` 的坐标与尺寸参数，使每帧整窗刷新；仅 16 字节变化，写入前保留备份，提供校验模式。

### 验证
- 已通过：全套自检。
- 未验证：不同 ffmpeg 版本的四字节站点一致性由校验模式在目标机判定。

## [1.28.20] - 2026-12-07

### 修复
- 更正 ffmpeg 补丁的作用位置：缺少的是一次整窗刷新调用，补丁改为在该调用处写入，并说明取舍。

### 验证
- 已通过：全套自检。

## [1.28.19] - 2026-12-07

### 变更
- 广播画面改为自绘：窗口可任意缩放，画面按等比缩放并补充黑边。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.28.18] - 2026-12-06

### 移除
- 移除「经会话投递」的实验实现，相关计划转入 `docs/development/ROADMAP.md`。

### 验证
- 已通过：全套自检。

## [1.28.17] - 2026-12-06

### 修复
- 更正崩溃实验的地址选择建议：现场应使用临时地址，不应借用真实学生端的连接。

### 验证
- 已通过：全套自检。

## [1.28.16] - 2026-12-06

### 新增
- 崩溃实验支持指定源地址发送，避免工具自身连接被中断。

### 验证
- 已通过：全套自检。
- 未验证：目标机网络策略对临时地址的限制。

## [1.28.15] - 2026-12-06

### 变更
- 抓包上传改为显式配置：仅在填写接收端地址时外发，默认仅落盘。

### 验证
- 已通过：全套自检。

## [1.28.14] - 2026-12-06

### 变更
- 变更日志独立为 `docs/development/CHANGELOG.md`，README 只保留使用说明与参考信息。

### 验证
- 已通过：全套自检。
## [1.28.13] - 2026-12-06

### 变更
- 文档口径统一为面向公开仓库的表述：去除场景化与定位性叙述，保留可验证的事实与操作说明。

### 验证
- 已通过：全套自检。

## [1.28.12] - 2026-12-06

### 变更
- 截图脚本按页面拆分，支持只重拍改动页面；截图清单记录分组，校验时按组比对源码指纹。

### 验证
- 已通过：全套自检，截图一致性校验通过。

## [1.28.11] - 2026-12-06

### 新增
- `Ctrl+S` 保存全部页面日志并打包为 zip，内含每页一个日志文件与索引。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.28.10] - 2026-12-06

### 变更
- 提权入口收进「文件」菜单二级项，主界面不再占用按钮位置。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.28.9] - 2026-12-06

### 新增
- 支持将本工具提权至 TrustedInstaller 令牌，用于访问受保护的系统资源。

### 验证
- 已通过：全套自检。
- 未验证：不同 Windows 补丁级别下的令牌复制结果。

## [1.28.8] - 2026-12-06

### 新增
- 本工具自身可提权至 SYSTEM，采用两阶段执行并在提权后复核会话。

### 验证
- 已通过：全套自检。

## [1.28.7] - 2026-12-06

### 新增
- 对 CVE-2026-69451 的构建号判定与概念验证编排：按系统构建号判断受影响状态，提供命令拼接、输出判定与缺失提示。

### 验证
- 已通过：全套自检。
- 未验证：在受影响与已修复两类真实构建上的判定结果。

## [1.28.6] - 2026-12-06

### 修复
- 抓屏失败的提示按三类原因分别说明：会话 0 无法截取用户桌面、缺少依赖、多显示器环境。

### 变更
- 会话 0 的成因与接入用户桌面的说明整理为独立文档。

### 验证
- 已通过：全套自检。

## [1.28.5] - 2026-12-06

### 变更
- 远程桌面改为实时抓取，概览页支持保存当前画面。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.28.4] - 2026-12-06

### 新增
- 概览页增加远程桌面实拍画面。

### 修复
- 修正 ARP 页在目标为本机时使自身断网的问题。

### 验证
- 已通过：全套自检。

## [1.28.3] - 2026-12-05

### 变更
- 工作区页签改版：页签自带关闭与新建按钮，默认展示设备信息页且不可关闭。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.28.2] - 2026-12-05

### 变更
- 自检代码按主题拆分为多个模块，调度文件只负责编排；单个文件行数纳入结构检查。

### 验证
- 已通过：全套自检。

## [1.28.1] - 2026-12-05

### 变更
- 远程控制页拆分：外壳、命令终端、文件浏览与会话日志各自独立，原导入路径保留转发。

### 验证
- 已通过：全套自检、分层检查与界面冒烟。
## [1.28.0] - 2026-12-05

### 新增
- 远程控制支持同时连接多个目标：每目标独立的会话、终端、文件浏览与日志，原全局单例改为按目标持有。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.27.0] - 2026-12-05

### 新增
- 工作区支持多开终端与文件浏览页签，页签栏提供新建与关闭按钮，并显示当前数量。
- 文件列表支持多选与拖拽传输。

### 变更
- 页签支持中键关闭与右键菜单关闭。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.26.0] - 2026-12-04

### 变更
- 远程控制页重排：高级参数折叠，默认模式下禁用的控件不再占用固定高度。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.25.3] - 2026-12-04

### 修复
- 文件浏览的「上一级」在 UNC 路径下越过共享边界，现停在共享根目录。

### 验证
- 已通过：全套自检，新增盘符与 UNC 两类边界的断言。

## [1.25.1] - 2026-12-03

### 修复
- 文件浏览中的文件夹显示为盘符图标：取图标时给目录传入了空路径，现按目录类型查询。

### 验证
- 已通过：全套自检。
- 未验证：不同 Windows 版本的系统图标取法差异。

## [1.25.0] - 2026-12-03

### 新增
- 新增「挂载」页签：管理员共享、临时 SMB 共享与 WebDAV 代理三种方案，将被控机目录映射为本机盘符。

### 验证
- 已通过：全套自检。
- 未验证：三种方案在真实域环境与策略受限环境下的结果。

## [1.24.0] - 2026-12-02

### 新增
- 文件浏览显示系统图标：按扩展名向本机 shell 查询，不向目标机请求图标数据。

### 变更
- 补充挂载为网络驱动器的可行性评估。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.23.4] - 2026-12-02

### 修复
- 路径框修改后未刷新时，删除、改名、复制会作用于上一个目录。
- 命令终端执行失败时无任何输出。
- PowerShell 模式下修改过的端口与等待时间未被记住。
- 另修复三处会话与提示问题，共六项。

### 验证
- 已通过：全套自检。

## [1.23.3] - 2026-12-02

### 修复
- Python 模式脚本补齐删除、移动、复制的失败提示，与 PowerShell 版行为一致。

### 验证
- 已通过：全套自检。

## [1.23.2] - 2026-12-02

### 修复
- ARP 双向与中间人场景自动补全网关 MAC，不再要求用户先 ping 一次网关。
- 另修复三处现场反馈问题，涉及会话状态与提示文案。

### 验证
- 已通过：全套自检。

## [1.23.1] - 2026-12-01

### 修复
- 悬停提示在真机上反复刷屏：事件对象取到的控件有时不是控件实例。
- 另一处按现场日志修复的界面问题。

### 验证
- 已通过：全套自检。

## [1.23.0] - 2026-12-01

### 新增
- 新增 `config/` 包集中存放可配置的值（程序信息、厂商事实、界面参数、悬停说明、间隔默认值与上限）。
- 全部控件补充悬停说明。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.22.4] - 2026-12-01

### 变更
- 说明 Windows 下菜单为系统原生菜单，界面截图为 Linux 环境产物。
- 增加 DPI 感知声明，改善高分屏显示。

### 验证
- 已通过：全套自检。
- 未验证：不同缩放比例下的实际观感。
## [1.22.3] - 2026-11-30

### 变更
- 将「文件」「帮助」菜单中的两个空项补为实际入口：快捷键一览与诊断信息。
- 诊断信息汇总版本、位数、系统、权限、主题、解释器、工作目录与解锁动作可用性，可复制或保存。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.22.2] - 2026-11-30

### 变更
- 解锁页执行区上移，循环参数通用化；不可用动作置灰并说明原因；去除重复条目。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.22.0] - 2026-11-29

### 新增
- 解锁页由三类动作扩展为十项，均按驱动行为实现，覆盖输入与桌面、网络、USB、服务与进阶四组。

### 修复
- 网络解锁由清除两个标志位改为按实际选表开关处理，此前会导致网络限制未被解除。

### 验证
- 已通过：全套自检。
- 未验证：各动作在真实教学镜像上的组合效果，直连 IOCTL 与原厂 DLL 的差异见 `docs/oseasy/analysis/`。

## [1.21.0] - 2026-11-29

### 新增
- ARP 页由单一动作扩展为五种场景（断开外网、断开上下行、断开教师机、冒充任意 IP、中间人），并按场景自动生成所需输入。
- 支持手动安装与撤销 Npcap，用于 Windows 下的二层帧发送。

### 修复
- 参数命名由「教师机 IP」改为「冒充的 IP」，覆盖通用场景。

### 验证
- 已通过：全套自检；Windows 侧通过 GitHub Actions 在真实 runner 上验证。
- 未验证：交换机启用动态 ARP 检测时的效果。

## [1.20.1] - 2026-11-28

### 修复
- 安装与解包按钮此前仅在后端不可用时显示，现常驻显示并按可用性置灰。

### 验证
- 已通过：全套自检。

## [1.20.0] - 2026-11-28

### 新增
- 从 Npcap 安装器中解出运行所需组件，使 64 位 Python 无需运行安装器即可发送二层帧。

### 验证
- 已通过：全套自检。
- 未验证：解包方式在目标机上的驱动加载结果（后续版本证实该方式不可用，已改为运行官方安装器）。

## [1.19.2] - 2026-11-27

### 新增
- ARP 页提供 Npcap 安装入口，可静默运行安装目录内的安装器，并支持撤销驱动服务。

### 验证
- 已通过：全套自检。

## [1.19.1] - 2026-11-27

### 新增
- Windows 下通过系统已安装的 Npcap 驱动发送二层帧，不引入 Python 第三方依赖。

### 验证
- 已通过：全套自检。
- 未验证：未安装 Npcap 时的提示路径由环境检查覆盖。
## [1.19.0] - 2026-11-28

### 变更
- ARP 页由表单式布局改为三段引导：环境检查、场景选择、目标选择、执行与收尾。
- 场景选择后仅显示该场景需要的输入项，并在下方给出影响范围与收尾方式。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.18.9] - 2026-11-28

### 变更
- README 的架构章节按实际目录重写；删除已失效的截图资产。

### 验证
- 已通过：全套自检。

## [1.18.8] - 2026-11-28

### 变更
- 界面层只保留界面代码，非界面逻辑下沉至功能层。
- 命令行补充端到端用例，覆盖读取样本目录与发包两条主路径。

### 验证
- 已通过：全套自检。

## [1.18.7] - 2026-11-28

### 变更
- 配置页按子页拆分文件，容器文件只负责装配与公共部分。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.18.6] - 2026-11-28

### 变更
- 配置页拆分为「配置」与「服务」两个子页；「退出密码」更名为「学生端密码」，并在页面内自动读取当前值。
- 网络频道输入框增加步进控件，越界按官方行为夹取。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.18.5] - 2026-11-28

### 变更
- 配置页的网络设置改为两行互斥单选：自动检测（频道）与手动设置（教师机地址），保存时只写被选中一组。

### 验证
- 已通过：全套自检。

## [1.18.4] - 2026-11-28

### 修复
- 修正配置页三处事实性错误，涉及键的实际作用与生效方式，此前按页面说明操作无法生效。

### 验证
- 已通过：全套自检。

## [1.18.3] - 2026-11-28

### 变更
- 清零剩余四项未决结论，修正一处方法性判断错误。

### 验证
- 已通过：全套自检。

## [1.18.2] - 2026-11-28

### 修复
- 修正 PE32 映像基址偏移计算（可选头偏移与 PE32+ 不同），影响锚点换算。

### 变更
- 闭合三项残余结论，其中两项推翻此前判断。

### 验证
- 已通过：全套自检。

## [1.18.1] - 2026-11-28

### 新增
- 9030 命令表补充发送方与触发条件说明。

### 验证
- 已通过：全套自检。

## [1.18.0] - 2026-11-27

### 新增
- 新增「OsEasy 配置」页：读写 `skin/core.conf`、学生端密码、服务控制与角色写入，行为与厂商配置工具对齐。

### 验证
- 已通过：全套自检与界面冒烟。
- 未验证：在真实配置文件上的写入结果与厂商工具的一致性。

## [1.17.0] - 2026-11-27

### 变更
- README 按页面顺序逐页配图，补全此前缺失的六个页面。

### 验证
- 已通过：全套自检，截图一致性校验通过。

## [1.16.2] - 2026-11-27

### 变更
- 界面改动后重拍截图写入维护约定，并由自检校验截图与源码指纹一致。

### 验证
- 已通过：全套自检。

## [1.16.1] - 2026-11-27

### 修复
- 补丁页拆分后将页签移至顶部，文件补丁与内存补丁两页结构对齐。

### 验证
- 已通过：全套自检与界面冒烟。
## [1.15.0] - 2026-11-27

### 变更
- 补丁页重排：支持选中单条直接应用，批量操作显示选中数量，筛选与搜索移至左侧。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.14.2] - 2026-11-27

### 修复
- 扫描对话框的勾选符号此前显示为叉号，统一改为方框勾选。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.14.1] - 2026-11-27

### 变更
- 全部界面截图重拍，替换不同时期的历史截图。

### 验证
- 已通过：全套自检。

## [1.14.0] - 2026-11-27

### 新增
- 各功能页内的周期参数就地可调：心跳、握手、广播、扫描、重连等间隔，取值范围与默认值集中登记于 `prefs.json`。

### 验证
- 已通过：全套自检。

## [1.13.1] - 2026-11-27

### 新增
- 内存补丁补充「消除加密狗弹窗」条目，与文件方案对应同一函数。

### 验证
- 已通过：全套自检。

## [1.13.0] - 2026-11-27

### 变更
- 补丁页交互调整：「状态」列只表示可定位性，与运行时状态分列显示；新增进程状态监视。

### 验证
- 已通过：全套自检与界面冒烟。

## [1.12.10] - 2026-11-27

### 修复
- 默认安装目录统一为 32 位程序目录，安装位置只保留一处定义。

### 验证
- 已通过：全套自检。

## [1.12.9] - 2026-11-27

### 修复
- 代理探测脚本存在未闭合字符串，导致下载成功但无结果回传。

### 变更
- 自检新增脚本语法检查，避免同类问题进入发布。

### 验证
- 已通过：全套自检。

## [1.12.8] - 2026-11-27

### 修复
- 代理监听存在竞态：接受连接与回调顺序颠倒，可能导致会话状态不一致。

### 验证
- 已通过：全套自检；并在 GitHub Actions 的 Windows runner 上连通真实 MMPC 服务验证。

## [1.12.7] - 2026-11-27

### 变更
- 代理诊断结果自动回传，脚本输出全为 ASCII；回传体限制 8 KB，失败时区分「脚本未下载」与「已下载未回传」。

### 验证
- 已通过：全套自检。

## [1.12.6] - 2026-11-27

### 修复
- Python 模式的启动失败判定细化为三条独立原因（服务 PATH 快照、安装位置、解释器别名），探测文件按项给出判据。

### 验证
- 已通过：全套自检。

## [1.12.5] - 2026-11-27

### 变更
- 目录重构后的完整性验收：模块迁移对照、导入路径与兼容入口一并核对。
- 原生右键菜单与 Tk 菜单的分支差异写入说明。

### 验证
- 已通过：全套自检；原生菜单分支仅验证了回退路径。

## [1.12.4] - 2026-11-25

### 修复
- Python 模式在 SYSTEM 会话下找不到解释器：9030 服务以 SYSTEM 执行，可见的系统 PATH 与交互式会话不同。

### 验证
- 已通过：全套自检。

## [1.12.3] - 2026-11-24

### 修复
- 扫描局域网时报未定义变量：入口函数引用了未赋值的局部名。

### 验证
- 已通过：全套自检。
