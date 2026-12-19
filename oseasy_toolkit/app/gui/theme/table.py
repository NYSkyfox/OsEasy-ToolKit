# -*- coding: utf-8 -*-
"""自绘数据表：主题化表头 + 可选中行 + 细滚动条。

替代 ttk.Treeview 的常用子集（insert/delete/get_children/item/exists/
selection/selection_set/selection_remove/focus/yview），供教师页学生列表使用。
"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.scroll import SlimScrollbar

_ROW_SEP = "#edf2f9"
_ROW_ALT = "#fbfdff"
_ROW_SELECTED = "#eaf2fd"


class DataTable(tk.Frame):
    """轻量表格控件；columns 为 (id, title, width) 列表。"""

    def __init__(self, parent, columns, height=8, family=None, hint_key=None,
                 **kw):
        tk.Frame.__init__(self, parent, bg=PAL.CARD, **kw)
        self._family = family or font_family(parent) or "TkDefaultFont"
        self._columns = [(str(c[0]), str(c[1]), int(c[2])) for c in columns]
        self._rows = {}
        self._order = []
        self._selected = []
        self._focus_iid = None
        self._seq = 0
        self._yscrollcommand = None
        if hint_key:
            self.hint_key = hint_key

        self.header = tk.Frame(self, bg=PAL.PANEL_HEADER)
        self.header.grid(row=0, column=0, sticky="we")
        for idx, (_cid, title, width) in enumerate(self._columns):
            self.header.columnconfigure(idx, minsize=width, weight=width)
            tk.Label(self.header, text=title, bg=PAL.PANEL_HEADER,
                     fg=PAL.HEADER_DARK, anchor="w", padx=8, pady=6,
                     font=(self._family, 9, "bold")).grid(
                row=0, column=idx, sticky="we")
        tk.Frame(self.header, bg=PAL.BORDER, height=1).grid(
            row=1, column=0, columnspan=len(self._columns), sticky="we")

        self.canvas = tk.Canvas(self, bg=PAL.CARD, highlightthickness=0, bd=0,
                                height=max(3, int(height)) * 30)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.scroll = SlimScrollbar(self, command=self.canvas.yview,
                                    bg=PAL.CARD, width=10)
        self.scroll.grid(row=0, column=1, rowspan=2, sticky="ns")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.inner = tk.Frame(self.canvas, bg=PAL.CARD)
        self._win = self.canvas.create_window((0, 0), window=self.inner,
                                              anchor="nw")
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind(seq, self._on_wheel)
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    # ------------------------------------------------------------ 布局同步
    def _on_inner_configure(self, _event=None):
        self._sync_scrollregion()

    def _on_canvas_configure(self, event):
        try:
            self.canvas.itemconfigure(self._win, width=event.width)
        except tk.TclError:
            pass
        self._sync_scrollregion()

    def _sync_scrollregion(self):
        try:
            height = max(1, self.inner.winfo_reqheight())
            width = max(1, self.canvas.winfo_width())
            self.canvas.configure(scrollregion=(0, 0, width, height))
        except tk.TclError:
            pass

    def _on_wheel(self, event):
        try:
            if getattr(event, "num", None) == 4:
                self.canvas.yview_scroll(-2, "units")
            elif getattr(event, "num", None) == 5:
                self.canvas.yview_scroll(2, "units")
            elif getattr(event, "delta", 0):
                self.canvas.yview_scroll(
                    -1 if event.delta > 0 else 1, "units")
            return "break"
        except tk.TclError:
            return None

    # ------------------------------------------------------------ 行
    def _make_row(self, iid, values):
        row = tk.Frame(self.inner, bg=PAL.CARD)
        labels = []
        for idx, (_cid, _title, width) in enumerate(self._columns):
            row.columnconfigure(idx, minsize=width, weight=width)
            text = str(values[idx]) if idx < len(values) else ""
            label = tk.Label(row, text=text, bg=PAL.CARD, fg=PAL.TEXT,
                             anchor="w", padx=8, pady=5,
                             font=(self._family, 9))
            label.grid(row=0, column=idx, sticky="we")
            label.bind("<Button-1>", lambda _e, i=iid: self._click(i))
            labels.append(label)
        sep = tk.Frame(row, bg=_ROW_SEP, height=1)
        sep.grid(row=1, column=0, columnspan=len(self._columns), sticky="we")
        row.bind("<Button-1>", lambda _e, i=iid: self._click(i))
        sep.bind("<Button-1>", lambda _e, i=iid: self._click(i))
        return row, labels

    def _reorder(self):
        for iid in self._order:
            rec = self._rows.get(iid)
            if rec is not None:
                rec["frame"].pack_forget()
        for iid in self._order:
            rec = self._rows.get(iid)
            if rec is not None:
                rec["frame"].pack(side="top", fill="x")
        self._sync_scrollregion()

    def _apply_style(self, iid=None):
        targets = [iid] if iid is not None else list(self._order)
        for key in targets:
            rec = self._rows.get(key)
            if rec is None:
                continue
            selected = key in self._selected
            try:
                if selected:
                    bg = _ROW_SELECTED
                    fg = PAL.HEADER_DARK
                else:
                    pos = self._order.index(key)
                    bg = _ROW_ALT if pos % 2 else PAL.CARD
                    fg = PAL.TEXT
                rec["frame"].configure(bg=bg)
                for label in rec["labels"]:
                    label.configure(bg=bg, fg=fg)
            except tk.TclError:
                pass

    def _emit_select(self):
        try:
            self.event_generate("<<TreeviewSelect>>")
        except tk.TclError:
            pass

    def _click(self, iid):
        if iid not in self._rows:
            return
        self._selected = [iid]
        self._focus_iid = iid
        self._apply_style()
        self._emit_select()

    # ------------------------------------------------------------ Treeview 兼容接口
    def insert(self, parent="", index="end", iid=None, values=(), **kw):
        if iid is None:
            self._seq += 1
            iid = "row%d" % self._seq
        iid = str(iid)
        values = tuple("" if v is None else str(v) for v in values)
        if iid in self._rows:
            self.item(iid, values=values)
            return iid
        row, labels = self._make_row(iid, values)
        self._rows[iid] = {"frame": row, "labels": labels,
                           "values": values}
        if index in ("end", "", None):
            self._order.append(iid)
        else:
            try:
                self._order.insert(int(index), iid)
            except (TypeError, ValueError):
                self._order.append(iid)
        self._reorder()
        self._apply_style(iid)
        return iid

    def delete(self, *iids):
        for item in iids:
            if isinstance(item, (list, tuple)):
                self.delete(*item)
                continue
            iid = str(item)
            rec = self._rows.pop(iid, None)
            if rec is None:
                continue
            try:
                rec["frame"].destroy()
            except tk.TclError:
                pass
            if iid in self._order:
                self._order.remove(iid)
            if iid in self._selected:
                self._selected.remove(iid)
            if self._focus_iid == iid:
                self._focus_iid = None
        self._apply_style()
        self._sync_scrollregion()

    def get_children(self):
        return tuple(self._order)

    def exists(self, iid):
        return str(iid) in self._rows

    def item(self, iid, option=None, **kw):
        iid = str(iid)
        rec = self._rows.get(iid)
        if rec is None:
            if option == "values":
                return ()
            return {} if option is None else ""
        if "values" in kw:
            values = tuple("" if v is None else str(v)
                           for v in kw.get("values") or ())
            rec["values"] = values
            for idx, label in enumerate(rec["labels"]):
                label.configure(text=values[idx] if idx < len(values) else "")
        if option is None:
            return {"values": rec["values"]}
        if option == "values":
            return rec["values"]
        if option == "text":
            return rec["values"][0] if rec["values"] else ""
        return ""

    def selection(self):
        return tuple(iid for iid in self._order if iid in self._selected)

    def selection_set(self, *items):
        chosen = []
        for item in items:
            if isinstance(item, (list, tuple)):
                chosen.extend(str(x) for x in item)
            else:
                chosen.append(str(item))
        self._selected = [iid for iid in self._order if iid in chosen]
        self._apply_style()
        self._emit_select()

    def selection_remove(self, *items):
        chosen = set()
        for item in items:
            if isinstance(item, (list, tuple)):
                chosen.update(str(x) for x in item)
            else:
                chosen.add(str(item))
        self._selected = [iid for iid in self._selected if iid not in chosen]
        self._apply_style()
        self._emit_select()

    def focus(self, iid=None):
        if iid is None:
            return self._focus_iid or ""
        self._focus_iid = str(iid)
        return self._focus_iid

    def yview(self, *args):
        return self.canvas.yview(*args)

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
            cnf = None
        if "yscrollcommand" in kw:
            self._yscrollcommand = kw.pop("yscrollcommand")
        if cnf is None and not kw:
            return None
        return tk.Frame.configure(self, cnf, **kw)

    config = configure


__all__ = ["DataTable"]
