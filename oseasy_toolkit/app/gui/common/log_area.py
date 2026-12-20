# -*- coding: utf-8 -*-
"""统一日志区组件：标题 + 只追加日志面板 + 保存/清空按钮。

各页面不再自己拼 ``LabelFrame + LogPanel + 按钮``，统一使用这里的 LogArea：
  * 样式由 ttk 主题统一控制（标题带橙色竖杠、白色面板、统一按钮）；
  * 默认自带「保存」「清空」两个按钮，保存走 save_text_dialog；
  * ``log=LogFanout`` 时自动把内部面板登记进共享日志，清空时清整份共享日志；
  * ``collapsible=True`` 支持首页/挂载页的默认收起、来消息自动展开；
  * ``add_button`` 可追加页面专属动作（如抓包页的「打开输出目录」）。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.style.theme import install_accent_labelframes
from oseasy_toolkit.app.gui.common.widgets import LogPanel, save_text_dialog
from oseasy_toolkit.config import limits

install_accent_labelframes()      # 保证 LogArea 继承带橙色竖杠标题的 LabelFrame


class LogArea(ttk.LabelFrame):
    """统一日志区：标题 + 日志面板 + 保存/清空按钮。"""

    def __init__(self, parent, log=None, height=limits.LOG_SUB_HEIGHT,
                 title="日志", initialfile="toolkit.log", padding=4,
                 collapsible=False, expanded=True, auto_expand=False,
                 on_toggle=None, **kw):
        ttk.LabelFrame.__init__(self, parent, text=title, padding=padding, **kw)
        self._source = log
        self._collapsible = bool(collapsible)
        self._auto_expand = bool(auto_expand)
        self._on_toggle = on_toggle
        self._expanded = True if not self._collapsible else bool(expanded)
        self.initialfile = initialfile
        self._head = None
        self.v_log_open = None
        self.btn_log = None
        if self._collapsible:
            self._head = ttk.Frame(self)
            self._head.pack(fill="x", pady=(0, 4))
            self.v_log_open = tk.BooleanVar(master=self, value=self._expanded)
            self.btn_log = ttk.Checkbutton(
                self._head, text=("收起日志" if self._expanded else "展开日志"),
                variable=self.v_log_open, command=self._toggle)
            self.btn_log.pack(side="left")
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.bar = ttk.Frame(self.body)
        self.bar.pack(side="bottom", fill="x", pady=(4, 0))
        self.panel = LogPanel(self.body, height=height)
        self.panel.pack(fill="both", expand=True)
        self.text = self.panel.text
        if self._source is not None and hasattr(self._source, "add"):
            self._source.add(self.panel)
        self.btn_clear = ttk.Button(self.bar, text="清空", command=self.clear)
        self.btn_clear.pack(side="right")
        self.btn_save = ttk.Button(self.bar, text="保存", command=self.save)
        self.btn_save.pack(side="right", padx=(0, 4))
        if self._collapsible and not self._expanded:
            self._apply_expanded(notify=False)

    # ---- 可折叠（首页/挂载页） -----------------------------------------
    def _apply_expanded(self, notify=True):
        if not self._collapsible:
            return
        opened = bool(self._expanded)
        try:
            if opened:
                self.body.pack(fill="both", expand=True)
            else:
                self.body.pack_forget()
            self.btn_log.configure(text="收起日志" if opened else "展开日志")
        except tk.TclError:
            return
        if notify and self._on_toggle is not None:
            try:
                self._on_toggle(opened)
            except Exception:            # noqa: BLE001 - 布局回调失败不影响日志
                pass

    def _toggle(self):
        if not self._collapsible:
            return
        self._expanded = bool(self.v_log_open.get())
        self._apply_expanded()

    def set_expanded(self, flag):
        if not self._collapsible:
            return
        flag = bool(flag)
        self._expanded = flag
        if self.v_log_open is not None:
            self.v_log_open.set(flag)
        self._apply_expanded()

    def expand(self):
        if self._collapsible and not self._expanded:
            self.set_expanded(True)

    def collapse(self):
        if self._collapsible and self._expanded:
            self.set_expanded(False)

    def is_expanded(self):
        return bool(self._expanded)

    # ---- 日志接口（与 LogPanel 同形，可当 page.log 用） ----------------
    def log(self, text, tag="info"):
        if self._auto_expand and self._collapsible and not self._expanded:
            self.expand()
        sink = self._source if (self._source is not None
                                and hasattr(self._source, "log")) else self.panel
        sink.log(text, tag)

    def clear(self):
        if self._source is not None and hasattr(self._source, "clear"):
            self._source.clear()
        else:
            self.panel.clear()

    def dump(self):
        return self.panel.dump()

    def save(self):
        """保存当前日志区内容到文本文件。"""
        path, err = save_text_dialog(self, self.dump() or "", self.initialfile,
                                     defaultextension=".log", title="保存日志")
        if err:
            self.log("保存失败：%s" % err, "err")
        elif path:
            self.log("日志已保存到 %s" % path, "done")
        return path

    def add_button(self, text, command, side="left", **kw):
        """追加页面专属按钮（不替代统一的保存/清空）。"""
        btn = ttk.Button(self.bar, text=text, command=command, **kw)
        if side == "left":
            btn.pack(side="left", padx=(0, 6))
        else:
            btn.pack(side="right", padx=(0, 4))
        return btn


__all__ = ["LogArea"]
