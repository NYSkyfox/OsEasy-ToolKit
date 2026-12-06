#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""OsEasy-ToolKit 统一入口。

用法::

    python3 main.py                       # 无参数 -> 启动 GUI
    python3 main.py gui                   # 显式启动 GUI
    python3 main.py mmpc --preset probe --host 10.0.0.5
    python3 main.py patch --dir D:\Os-Easy --list
    python3 main.py --version
    python3 main.py --selftest
    python3 main.py --elevate-system [--as system|ti] [--dry-run|--probe]

其余子命令与 python3 -m oseasy_toolkit <子命令> 完全一致（同一份 argparse）。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _option(argv, name, default=None):
    """取 --opt value 形式参数的值：引导参数只有几个，不值得为它引 argparse。"""
    if name in argv:
        index = argv.index(name)
        if index + 1 < len(argv):
            return argv[index + 1]
    return default


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    if argv and argv[0] in ("-V", "--version", "version"):
        from oseasy_toolkit.version import __version__
        print("%s %s" % ("OsEasy-ToolKit", __version__))
        return 0

    if argv and argv[0] == "--elevate-system":
        # 本工具自己换身份：阶段 1 需要管理员，只建一次性任务并触发
        # --as system|ti 选目标身份（默认 system），--probe 只验 TI 令牌、不拉窗口
        from oseasy_toolkit.platform.win import elevate
        return elevate.run_stage1(target=_option(argv, "--as", elevate.TARGET_SYSTEM),
                                  dry_run="--dry-run" in argv[1:],
                                  probe="--probe" in argv[1:])

    if argv and argv[0] == "--elevate-stage2":
        # 内部入口：由阶段 1 建的计划任务以 SYSTEM 调起，不面向用户
        from oseasy_toolkit.platform.win import elevate
        return elevate.run_stage2(target=_option(argv, "--as", elevate.TARGET_SYSTEM),
                                  probe="--probe" in argv[1:])

    if argv and argv[0] == "--selftest":
        try:
            from oseasy_toolkit.app.selftest import run_selftest
        except ImportError:                 # 尚未完成 S4 拆分时的过渡
            from oseasy_toolkit.app.gui.app import selftest as run_selftest
        return run_selftest()

    # 无参数 = GUI；"gui" 子命令也走这里，避免 GUI 与 CLI 各维护一个入口
    if not argv or argv[0] == "gui":
        from oseasy_toolkit.app.gui.app import main as gui_main
        return gui_main(argv[1:] if argv else [])

    from oseasy_toolkit.app.cli import main as cli_main
    return cli_main(argv)


if __name__ == "__main__":
    sys.exit(main())
