# -*- coding: utf-8 -*-
"""CLI 其它子命令：arp（二层）、mmpc-regress（回归）、selftest（自检）、gui（启动界面）。"""
from __future__ import annotations

from oseasy_toolkit.app.cli.shared import _log


def cmd_arp(args):
    from oseasy_toolkit.features.discovery import arp as A
    if args.action == "lab":
        return A.run_lab(out_path=args.out, keep=args.keep)
    if args.action == "poison":
        frame = A.poison(args.iface, args.victim, args.victim_mac, args.teacher_ip,
                         interval=args.interval, count=args.count,
                         dry_run=args.dry_run, on_log=_log)
        if args.dry_run:
            _log(frame.hex())
        return 0
    if args.action == "restore":
        A.restore(args.iface, args.victim, args.victim_mac, args.teacher_ip,
                  args.teacher_mac, on_log=_log)
        return 0
    return 2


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
