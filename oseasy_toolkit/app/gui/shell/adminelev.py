# -*- coding: utf-8 -*-
"""管理员自动提权（FodHelper）的界面流程：启动提示 + 左上角/菜单入口。"""
from __future__ import annotations

import os
import sys
from tkinter import messagebox

TITLE = "自动提取管理员权限"
MENU_LABEL = "自动提取管理员权限（FodHelper）"
ASK_TEXT = (
    "当前不是管理员身份。\n\n"
    "是否尝试自动提取管理员权限？\n"
    "提权后会重新打开本工具，并清理临时写入的注册表项。")


def is_windows():
    return sys.platform == "win32"


def is_admin():
    if not is_windows():
        return False
    from oseasy_toolkit.platform.win import elevate
    return elevate.is_admin()


def maybe_prompt(app):
    """启动时提示：仅 Windows、非管理员、且不是提权回收进程时弹一次。"""
    if not is_windows() or is_admin():
        return False
    from oseasy_toolkit.platform.win import fodhelper
    if os.environ.get(fodhelper.SKIP_PROMPT_ENV) == "1":
        return False
    if getattr(app, "_admin_prompted", False):
        return False
    app._admin_prompted = True
    if not messagebox.askyesno(TITLE, ASK_TEXT, parent=app):
        return False
    return request_elevation(app, ask=False)


def request_elevation(app, ask=True):
    """执行一次 FodHelper 提权。ask=True 时先弹确认框，返回是否已提交任务。"""
    if not is_windows():
        messagebox.showinfo(TITLE, "自动提取管理员权限仅在 Windows 上可用。", parent=app)
        return False
    if is_admin():
        messagebox.showinfo(TITLE, "当前已经是管理员身份，无需提权。", parent=app)
        return False
    if getattr(app, "_admin_elevating", False):
        return False
    if ask and not messagebox.askyesno(TITLE, ASK_TEXT, parent=app):
        return False
    app._admin_elevating = True
    bar = getattr(app, "globalbar", None)
    if bar is not None and hasattr(bar, "set_admin_busy"):
        bar.set_admin_busy(True)

    def job():
        from oseasy_toolkit.platform.win import fodhelper
        return fodhelper.elevate_current()

    def finish_ui():
        app._admin_elevating = False
        if bar is not None and hasattr(bar, "set_admin_busy"):
            bar.set_admin_busy(False)

    def done(result):
        finish_ui()
        ok, msg = result if isinstance(result, tuple) else (bool(result), "")
        if ok:
            messagebox.showinfo(
                TITLE, "已以管理员身份启动新窗口，当前窗口将关闭。\n\n" + msg, parent=app)
            try:
                app.on_close()
            except Exception:
                pass
        else:
            messagebox.showwarning(
                TITLE, "自动提取管理员权限未完成：\n" + msg, parent=app)

    def failed(exc):
        finish_ui()
        messagebox.showerror(
            TITLE, "自动提取管理员权限失败：\n%s" % exc, parent=app)

    app.bg.submit(job, on_done=done, on_error=failed)
    return True


__all__ = ["TITLE", "MENU_LABEL", "ASK_TEXT", "is_windows", "is_admin",
           "maybe_prompt", "request_elevation"]
