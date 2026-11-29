# -*- coding: utf-8 -*-
"""CLI 其余子命令：mmpc-regress（回归）、selftest（自检）、gui（启动界面）。

arp 子命令已独立到 app/cli/arp.py —— 它有自己的五个动作与十几项参数，
继续堆在这个「杂项」文件里会让两组无关的东西互相牵制。
"""
from __future__ import annotations

from oseasy_toolkit.app.cli.shared import _log


def cmd_regress(args):
    from oseasy_toolkit.regress import mmpc_regress
    return mmpc_regress.run_regress(args.outdir, on_log=_log)


def cmd_selftest(_args):
    """结构自检：只依赖 app.selftest，不再 import GUI（避免入口层反向依赖）。"""
    from oseasy_toolkit.app.selftest import run_selftest
    return run_selftest()


def cmd_gui(_args):
    from oseasy_toolkit.app.gui import app as gui_app
    return gui_app.main([])
