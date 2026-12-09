# -*- coding: utf-8 -*-
"""公共动作：确认对话框、本机 IP、内部错误上报。"""
from __future__ import annotations

import sys

from tkinter import messagebox


def confirm(app, text):
    """是/否确认框。

    长文本（ARP 一次 100+ 台、解锁批量项等）必须走可滚动窗口：messagebox 会把整段
    平铺，高度不受控，确认按钮会被顶到屏幕外，用户只能盲按回车（现场反馈）。
    """
    from oseasy_toolkit.app.gui.shell import longdialog
    if longdialog.is_long(text):
        return longdialog.ask_long(app, "确认", text)
    return messagebox.askyesno("确认", text, parent=app)


def ask_kill(app, names, title="进程正在运行"):
    """目标进程在跑时的三态提示（不是硬约束，用户拒绝也照常继续）。

    返回 True  = 先结束这些进程再继续
          False = 不结束，直接继续
          None  = 取消本次执行
    """
    if not names:
        return False
    return messagebox.askyesnocancel(
        title,
        "以下进程正在运行：\n\n%s\n\n"
        "是否先结束它们？\n\n"
        "是 = 结束进程后继续\n"
        "否 = 不结束，直接继续（补丁可能要到进程重启后才完全生效）\n"
        "取消 = 不执行" % "\n".join("    " + n for n in names),
        parent=app)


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