# -*- coding: utf-8 -*-
"""可折叠的说明区（1.38.0）：一行标题 + 展开后的若干灰色说明行。

为什么需要：好几页都把「原理/怎么选/注意事项」常驻写在界面里，一屏被说明吃掉
一两百像素，而它们只在第一次用时有用。投屏页、高级页、抓取页、教师页各写过一遍，
这里收成一个组件，行为和文案格式统一。

用法::

    notes = CollapsibleNotes(parent, "说明", ["第一行", "第二行"])
    notes.pack(fill="x")

默认收起；收起时标题里写清「共几条、点击展开」，展开时变成「收起说明」。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

#: 收起状态下的标题模板
CLOSED_TITLE = "%s（%d 条，点击展开）"
#: 展开状态下的标题
OPEN_TITLE = "收起%s"


class CollapsibleNotes(ttk.Frame):
    """可折叠说明区。`lines` 为空时整块不显示（不占一行空白）。"""

    def __init__(self, parent, title="说明", lines=(), wraplength=640, **kw):
        ttk.Frame.__init__(self, parent, **kw)
        self._title = title
        self._lines = [one for one in (lines or ()) if one]
        self.v_open = tk.BooleanVar(value=False)
        self.btn = ttk.Checkbutton(self, text="", variable=self.v_open,
                                   command=self._toggle)
        self.btn.grid(row=0, column=0, sticky="w")
        self.body = ttk.Frame(self)
        for index, text in enumerate(self._lines):
            ttk.Label(self.body, text=text, justify="left",
                      foreground="#666666", wraplength=wraplength).grid(
                row=index, column=0, sticky="w",
                pady=(4, 0) if index == 0 else 0)
        self.body.grid(row=1, column=0, sticky="we")
        self._sync()
        if not self._lines:
            self.grid_remove()

    # ------------------------------------------------------------------ 状态
    def is_open(self):
        return bool(self.v_open.get())

    def open(self):
        """展开（外部想默认展开时调它）。"""
        if not self.v_open.get():
            self.v_open.set(True)
            self._sync()

    def close(self):
        if self.v_open.get():
            self.v_open.set(False)
            self._sync()

    def _toggle(self):
        self._sync()

    def _sync(self):
        if self.v_open.get():
            self.body.grid()
            self.btn.configure(text=OPEN_TITLE % self._title)
        else:
            self.body.grid_remove()
            self.btn.configure(text=CLOSED_TITLE % (self._title, len(self._lines)))


__all__ = ["CLOSED_TITLE", "OPEN_TITLE", "CollapsibleNotes"]
