# -*- coding: utf-8 -*-
"""公共动作：确认对话框、本机 IP、内部错误上报。"""
from __future__ import annotations

import sys

from tkinter import messagebox


def confirm(app, text):
    """是/否确认框。"""
    return messagebox.askyesno("确认", text, parent=app)


def local_ip():
    """本机出口 IP（委托 core.protocol，GUI 不重复实现）。"""
    from oseasy_toolkit.core.protocol import local_ip as _local_ip
    return _local_ip()


def report_internal_error(app, exc):
    """后台回调自身抛出的异常（R30）：状态栏 + 教师端日志 + stderr，绝不静默。"""
    text = "%s: %s" % (type(exc).__name__, exc)
    try:
        app.status.set("内部错误（详见控制台）：%s" % text)
    except Exception:
        pass
    try:
        panel = getattr(getattr(app, "teacher", None), "log", None)
        if panel is not None:
            panel.log("内部错误: %s" % text, "err")
    except Exception:
        pass
    sys.stderr.write("内部错误: %s\n" % text)


__all__ = ["confirm", "local_ip", "report_internal_error"]