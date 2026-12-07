# -*- coding: utf-8 -*-
"""窗口关闭：先让每个页签停掉自己持有的服务/线程，再停后台泵并销毁窗口。"""
from __future__ import annotations

import sys

from tkinter import messagebox

from oseasy_toolkit.app.gui.constants import TAB_ATTRS

#: 关闭确认文案
CLOSE_PROMPT = "确定退出？运行中的服务会被停止。"


def shutdown_tabs(app):
    """逐个页签调用 shutdown()；关不掉的要留痕迹（不静默）。

    1.28.25 起页签按需创建：只停**已经建出来**的。没建过的页面没起过任何服务，
    也不需要停 —— 更不该为了「停它」而在退出时把十二个页面全建一遍。
    """
    built = getattr(app, "built_tabs", None)
    if callable(built):
        pages = built()
    else:
        pages = [getattr(app, attr, None) for attr in TAB_ATTRS]
    for tab in pages:
        if tab is None:
            continue
        try:
            tab.shutdown()
        except Exception as exc:      # noqa: BLE001 - 退出流程不抛
            sys.stderr.write("关闭页签 %s 失败: %s: %s\n"
                             % (tab.__class__.__name__, type(exc).__name__, exc))


def on_close(app):
    """WM_DELETE_WINDOW 处理：确认 → 停页签 → 停泵 → 停看门狗 → 销毁。"""
    if not messagebox.askyesno("退出", CLOSE_PROMPT, parent=app):
        return
    shutdown_tabs(app)
    try:
        app.bg.stop()
    except Exception as exc:
        sys.stderr.write("停止后台任务泵失败: %s\n" % exc)
    try:
        app.grab_watch.stop()
    except Exception:
        pass
    app.destroy()


__all__ = ["on_close", "shutdown_tabs", "CLOSE_PROMPT"]