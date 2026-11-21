# -*- coding: utf-8 -*-
"""GUI 公共组件：日志面板、动态表单、后台任务封装。"""
from __future__ import annotations

import json
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk

LOG_TAGS = {
    "info": {"foreground": "#1f4e79"},
    "done": {"foreground": "#1e7b34"},
    "warn": {"foreground": "#b26a00"},
    "err": {"foreground": "#b00020"},
    "head": {"foreground": "#333333", "font": ("TkDefaultFont", 9, "bold")},
    "dim": {"foreground": "#666666"},
}


class LogPanel(ttk.Frame):
    def __init__(self, parent, height=14, **kw):
        ttk.Frame.__init__(self, parent, **kw)
        self.text = tk.Text(self, height=height, wrap="word", state="disabled",
                            font=("Consolas", 9), background="#fbfbfb")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=bar.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        for tag, cfg in LOG_TAGS.items():
            self.text.tag_configure(tag, **cfg)
        self._count = 0

    def log(self, text, tag="info"):
        self.text.configure(state="normal")
        self.text.insert("end", time.strftime("[%H:%M:%S] ") + str(text) + "\n", tag)
        self._count += 1
        if self._count > 5000:
            self.text.delete("1.0", "500.0")
            self._count = 4900
        self.text.see("end")
        self.text.configure(state="disabled")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")
        self._count = 0

    def dump(self):
        return self.text.get("1.0", "end")


class FormBuilder(ttk.Frame):
    """按字段描述生成表单。

    fields: [{"name","kind","default","hint","choices"}]；kind in bool/choice/str/int
    """

    def __init__(self, parent, fields, columns=2, **kw):
        ttk.Frame.__init__(self, parent, **kw)
        self.vars = {}
        self.widgets = {}
        row = 0
        for f in fields:
            name = f["name"]
            kind = f.get("kind", "str")
            var = tk.BooleanVar(value=bool(f.get("default"))) if kind == "bool" else tk.StringVar(value="" if f.get("default") is None else str(f.get("default")))
            self.vars[name] = var
            label = ttk.Label(self, text=name)
            label.grid(row=row, column=0, sticky="w", padx=(0, 6), pady=2)
            if kind == "bool":
                w = ttk.Checkbutton(self, variable=var)
            elif kind == "choice":
                w = ttk.Combobox(self, textvariable=var, values=list(f.get("choices") or []),
                                 state="readonly", width=22)
            else:
                w = ttk.Entry(self, textvariable=var, width=26)
            w.grid(row=row, column=1, sticky="we", pady=2)
            if f.get("hint"):
                # 提示文字过长时换行，否则会把输入框挤成一条竖线
                ttk.Label(self, text=f["hint"], foreground="#666666",
                          wraplength=210, justify="left").grid(
                    row=row, column=2, sticky="w", padx=(8, 0))
            self.widgets[name] = w
            row += 1
        if not fields:
            # 无字段命令：给一句明确提示，而不是留一个空的表单容器（会渲染成一条空凹槽）
            ttk.Label(self, text="该命令无参数，直接发送",
                      foreground="#666666").grid(row=0, column=0, sticky="w")
        self.columnconfigure(1, weight=1, minsize=150)

    def get(self):
        out = {}
        for name, var in self.vars.items():
            out[name] = var.get()
        return out

    def set_values(self, values):
        for name, var in self.vars.items():
            if name in values:
                try:
                    var.set(values[name])
                except Exception:
                    pass


class CommandTable(ttk.Frame):
    """左侧命令列表 + 过滤框。"""

    def __init__(self, parent, rows, columns=("type", "desc", "risk"), on_select=None):
        ttk.Frame.__init__(self, parent)
        self.all_rows = list(rows)
        self.on_select = on_select
        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="we")
        ttk.Label(top, text="过滤").pack(side="left")
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *a: self._refill())
        ttk.Entry(top, textvariable=self.filter_var, width=18).pack(side="left", padx=4, fill="x", expand=True)
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse", height=14)
        widths = {"type": 170, "desc": 330, "risk": 50}
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=widths.get(col, 100), anchor="w")
        self.tree.grid(row=1, column=0, sticky="nsew")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.grid(row=1, column=1, sticky="ns")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.bind("<<TreeviewSelect>>", self._selected)
        self._refill()

    def _refill(self):
        kw = self.filter_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        for row in self.all_rows:
            if kw and kw not in " ".join(str(x) for x in row).lower():
                continue
            self.tree.insert("", "end", values=row)

    def _selected(self, _evt=None):
        sel = self.tree.selection()
        if sel and self.on_select:
            values = self.tree.item(sel[0], "values")
            self.on_select(values[0])


class Background(object):
    """后台线程执行 + 队列回主线程（线程安全地更新 Tk）。"""

    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.root.after(120, self._pump)

    def post(self, fn):
        """从任意线程把一个无参回调排到主线程执行。"""
        self.q.put((lambda _r: fn(), None, None))

    def submit(self, fn, on_done=None, on_error=None):
        def worker():
            try:
                res = fn()
                self.q.put((on_done, res, None))
            except Exception as exc:
                self.q.put((on_error, None, exc))
        threading.Thread(target=worker, daemon=True).start()

    def _pump(self):
        while True:
            try:
                cb, res, err = self.q.get_nowait()
            except queue.Empty:
                break
            try:
                if err is not None:
                    if cb:
                        cb(err)
                elif cb:
                    cb(res)
            except Exception:
                pass
        self.root.after(120, self._pump)


def labeled_entry(parent, label, var, width=26, row=None, col=0):
    ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=(0, 6), pady=2)
    e = ttk.Entry(parent, textvariable=var, width=width)
    e.grid(row=row, column=col + 1, sticky="we", pady=2)
    return e


def text_preview(obj):
    try:
        return json.dumps(obj, ensure_ascii=False)
    except Exception:
        return str(obj)
