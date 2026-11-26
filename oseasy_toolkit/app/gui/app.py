# -*- coding: utf-8 -*-
"""GUI 入口（纯导入）：实现分别在 shell/ 与 pages/ 各文件。

    shell/window.py    ToolKitApp 主窗口类
    shell/launch.py    main()：--dir / --tab / --shot 与主循环
    shell/menu.py      菜单栏
    shell/statusbar.py 状态栏
    shell/notebook.py  页签装配
    shell/shutdown.py  退出流程
    shell/watchdog.py  模态 grab 看门狗
    shell/actions.py   确认框 / 本机 IP / 内部错误上报
    constants.py       标题与页签表
"""
from oseasy_toolkit.app.gui.shell.launch import main
from oseasy_toolkit.app.gui.shell.window import TAB_ATTRS, ToolKitApp
from oseasy_toolkit.app.selftest import run_selftest as selftest

__all__ = ["main", "ToolKitApp", "TAB_ATTRS", "selftest"]


if __name__ == "__main__":
    raise SystemExit(main())
