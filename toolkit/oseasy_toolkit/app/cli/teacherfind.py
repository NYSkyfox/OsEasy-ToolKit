# -*- coding: utf-8 -*-
"""CLI：从 7777 教师端广播里取教师机 IP（全局能力的命令行入口）。

GUI 侧对应 app/gui/common/picker.py；两者都只调
features/discovery/teacher_finder，不重复实现协议。
"""
from __future__ import annotations

import json

from oseasy_toolkit.app.cli.shared import _log


def cmd_find_teacher(args):
    from oseasy_toolkit.features.discovery import teacher_finder as F

    mode = args.channel
    if mode == "auto":
        expected, explain = F.resolve_channel("auto", student_dir=args.student_dir)
    elif mode == "off":
        expected, explain = None, "不按频道过滤"
    else:
        expected, explain = F.resolve_channel("mask", mode, student_dir=args.student_dir)

    _log(explain, "info")
    _log("监听 7777，最多 %.1f 秒…" % args.timeout, "info")

    def on_event(kind, data):
        if kind == "heard":
            _log("听到广播 teacher_ip=%s channel=%s 来自 %s"
                 % (data.get("teacher_ip"), data.get("channel"), data.get("src")), "info")
        elif kind == "skip":
            _log("忽略 %s：%s" % (data.get("src"), data.get("why")), "dim")

    result = F.find_teacher(timeout=args.timeout, port=args.port,
                            expected_channel=expected, require_lan=not args.allow_loopback,
                            on_event=on_event)
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        for line in result.describe().splitlines():
            print(line)
    return 0 if result.ok else 1
