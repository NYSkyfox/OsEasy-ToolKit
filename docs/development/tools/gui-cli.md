# GUI 与 CLI 实现

工具箱提供统一的图形界面和命令行入口。GUI 按需加载页面、后台执行阻塞任务；CLI 与 GUI 共用同一套业务模块，避免两份逻辑产生行为差异。

## 界面截图

![主窗口首页](/assets/images/screenshot-home.png)

*主窗口首页。*


## 1. GUI 入口与装配

| 模块 | 职责 |
| --- | --- |
| `main.py` | 统一入口；无参数进入 GUI，其余交给 CLI |
| `app/gui/shell/window.py` | 主窗口、主题、后台任务泵、状态栏、退出钩子 |
| `app/gui/shell/launch.py` | `--dir`、`--tab`、`--shot` 与主循环 |
| `app/gui/shell/notebook.py` | 顶部页签与懒加载 |
| `app/gui/shell/menu.py`、`statusbar.py`、`shutdown.py` | 菜单、状态栏、退出清理 |
| `app/gui/pages/__init__.py` | 页面类名到模块的映射与按需导入 |
| `app/gui/common/widgets.py` | 后台任务、通用控件、对话框基类 |
| `app/gui/theme/`、`app/gui/style/theme.py` | 自绘主题、主题切换与动画 |
| `features/preferences/` | 偏好设置与可调间隔 |
| `features/remote/executor.py` | 本机/远端执行方 |

启动时只构建首页；点击未访问的页签时，`pages.__getattr__` 才导入对应模块并构造控件。这样减少启动阶段的导入链和外部查询，页面构造函数不遍历注册表、不启动外部进程。

## 2. 界面与后台任务

- `Background` 提供 `submit()` 与 `post()`：耗时任务在后台线程执行，结果回主线程更新 Tk 控件；错误由统一回调记录，不静默。
- 每个页面通过 `shutdown()` 释放连接、停止线程、关闭子进程和文件服务；主窗口退出时逐页调用。
- 日志由 `LogArea` 统一提供保存、清空与折叠；补丁页使用日志分发，多个子页共享同一份输出。
- 顶部执行方可以在本机与已连接的远端 Agent 之间切换，页面通过 `run_remote()` 把同一组 CLI 参数发给远端执行器。
- 主题可在 OE / VISTA / CLAM 之间切换（可用项随平台变化），选择写入偏好；OE 自绘主题覆盖 ttk 控件、表格、滚动条和自绘页签。
- 可调间隔集中在 `features/preferences/timing.py`，由「间隔设置」修改并持久化。

## 3. 页面布局

主窗口页签为：首页、环境、伪学生端、伪教师端、9030 命令、远程控制、8045 LissHelper、ARP工具、补丁、VOI 还原、抓包、高级、解锁、挂载、屏幕广播 / 本机 IP；OsEasy 配置已迁入环境页作为第二个子页。

各页按功能域拆分为独立模块；页面之间只共享明确注入的全局状态（授权勾选、教师机缓存、当前执行方），不直接读写对方内部变量。

## 4. CLI

入口为 `python3 main.py <子命令>` 或 `python3 -m oseasy_toolkit <子命令>`。主要子命令如下：

| 子命令 | 用途 |
| --- | --- |
| `gui`、`selftest` | 启动图形界面、无界面结构自检 |
| `teacher`、`student`、`zero` | 9003 伪教师端、伪学生端与零文件命令通道 |
| `mmpc`、`mmpc-regress` | 9030 发送、预设、批量与实机回归 |
| `liss` | 8045 命令发送与探针 |
| `arp env|scan|poison|restore|lab` | 二层环境、扫描、投毒、恢复与 netns 实验 |
| `scan` | 局域网扫描，支持 CIDR、目标列表与多种模式 |
| `agent` | 目标端 Agent 投放、文件、命令、截图与探测 |
| `patch` | 文件/内存/扩展补丁、备份、导出与专项工具 |
| `capture` | 实时抓包、过滤与 pcap/文本输出 |
| `find-teacher` | 监听 7777 发现教师机 |
| `netcfg` | 本机 IP 配置与命令预览 |
| `osconfig` | `core.conf` 读取/保存与服务控制 |
| `mount` | 网络驱动器挂载、检测与卸载 |
| `unlock` | 解锁动作与状态检查 |
| `remote-run` | 通过远端 Agent 执行工具箱 CLI |

CLI 参数由 `app/cli/parser.py` 声明，子命令实现位于 `app/cli/` 对应模块。业务错误通过退出码和 stderr 返回；需要交互确认的高风险命令提供 `--yes`，但不会绕过目标校验。

## 5. 验证与限制

- 结构自检：`python3 main.py --selftest`；完整测试入口：`python3 tests/smoke.py`。
- GUI 截图与主题测试会校验页面结构与 `docs/assets/images/` 的一致性；界面改动后需要重新生成截图。
- 页面懒加载意味着未打开的页面不会执行构造逻辑，依赖全局缓存的页面需自行刷新。
- 远端执行依赖已连接的 Agent；没有 Agent 时 `run_remote()` 返回 False，页面继续走本机路径。

## 6. 相关文档

- [架构说明](../ARCHITECTURE.md)
- [使用教程](/guide/)
