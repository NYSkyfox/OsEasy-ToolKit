# -*- coding: utf-8 -*-
"""左侧「已连接目标」列表：一行一个目标，状态与实际端口跟着变。

从 tab.py 拆出来的理由：它是一块自洽的界面（Treeview + 两个按钮 + 右键菜单），
和「怎么投放」「参数怎么存」没有关系。面板只通过四个回调与它打交道：

    on_pick(iid)            用户点了某一行
    on_disconnect()         断开当前行对应的目标
    on_close()              关闭当前行对应的目标
    on_disconnect_all()     全部断开

行内容三列：目标（#0）/ 状态 / 端口（脚本/反连）。状态文字由 TargetView 决定，
这里只负责显示，不判断业务。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

#: 右键菜单里「选中某行」时的静默选择：避免 selection_set 触发一次多余的 on_pick
_SILENT = object()


class TargetList(ttk.Labelframe):
    """目标列表（左栏）。"""

    def __init__(self, parent, on_pick=None, on_disconnect=None, on_close=None,
                 on_disconnect_all=None):
        ttk.Labelframe.__init__(self, parent, text="已连接目标", padding=(4, 2))
        self.on_pick = on_pick or (lambda iid: None)
        self.on_disconnect = on_disconnect or (lambda: None)
        self.on_close = on_close or (lambda: None)
        self.on_disconnect_all = on_disconnect_all or (lambda: None)
        self._silent = False
        self._build()

    def _build(self):
        tree = ttk.Treeview(self, columns=("state", "ports"),
                            show="tree headings", selectmode="browse", height=8)
        tree.heading("#0", text="目标")
        tree.heading("state", text="状态")
        tree.heading("ports", text="端口 脚本/反连")
        tree.column("#0", width=104, stretch=True)
        tree.column("state", width=84, stretch=False, anchor="w")
        tree.column("ports", width=116, stretch=False, anchor="w")
        tree.pack(fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", self._on_select)
        tree.bind("<Button-3>", self._menu)
        self.tree = tree

        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=(4, 0))
        self.button_all_bye = ttk.Button(btns, text="全部断开", width=9,
                                         command=self.on_disconnect_all)
        self.button_all_bye.pack(side="left")
        self.button_close = ttk.Button(btns, text="关闭目标", width=9,
                                       command=self.on_close)
        self.button_close.pack(side="right")

    # ---- 增删改 ----
    def add(self, iid, label, state_text, ports):
        self.tree.insert("", "end", iid=iid, text=label,
                         values=(state_text, ports))

    def update_row(self, iid, label, state_text, ports):
        try:
            self.tree.item(iid, text=label, values=(state_text, ports))
        except tk.TclError:
            pass

    def remove(self, iid):
        try:
            self.tree.delete(iid)
        except tk.TclError:
            pass

    # ---- 选择 ----
    def select(self, iid):
        """程序化选中（不触发 on_pick）。"""
        self._silent = True
        try:
            if self.tree.selection() != (iid,):
                self.tree.selection_set(iid)
            self.tree.focus(iid)
        except tk.TclError:
            pass
        finally:
            self._silent = False

    def current(self):
        sel = self.tree.selection()
        return sel[0] if sel else ""

    def rows(self):
        return self.tree.get_children()

    # ---- 事件 ----
    def _on_select(self, _event=None):
        if self._silent:
            return
        iid = self.current()
        if iid:
            self.on_pick(iid)

    def _menu(self, event):
        try:
            iid = self.tree.identify_row(event.y)
        except tk.TclError:
            return
        if not iid:
            return
        self.select(iid)
        self.on_pick(iid)          # 右键也切换当前目标，菜单里的动作才有所指
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="断开此目标", command=self.on_disconnect)
        menu.add_separator()
        menu.add_command(label="关闭此目标", command=self.on_close)
        menu.add_command(label="全部断开", command=self.on_disconnect_all)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass


__all__ = ["TargetList"]
