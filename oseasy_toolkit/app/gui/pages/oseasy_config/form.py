# -*- coding: utf-8 -*-
"""按 features/oseasy_config/schema.py 的字段表生成控件（不手写每个输入框）。

取值的 round-trip 全在这里：
  * choice 字段控件里显示中文（Combobox 只读），values() 用 Field.value_of() 换回键值；
  * text / int 字段原样进出；
  * 校验失败只把说明文字标红，不弹窗（配置项多，弹窗会打断填写）。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class ConfigForm(ttk.Frame):
    """一组字段铺成网格：标签 | 控件 | 说明。"""

    def __init__(self, parent, fields, columns=2):
        ttk.Frame.__init__(self, parent)
        self.fields = list(fields)
        self.columns = max(1, columns)
        self.vars = {}
        self.widgets = {}
        self.tips = {}
        self._build()

    def _build(self):
        for i, f in enumerate(self.fields):
            row = i // self.columns
            col = (i % self.columns) * 3
            ttk.Label(self, text=f.label).grid(row=row, column=col, sticky="e",
                                              padx=(8, 4), pady=3)
            var = tk.StringVar()
            self.vars[f.key] = var
            if f.kind == "choice" and f.choices:
                w = ttk.Combobox(self, textvariable=var, state="readonly",
                                 values=[text for _v, text in f.choices], width=12)
            else:
                w = ttk.Entry(self, textvariable=var, width=14)
            w.grid(row=row, column=col + 1, sticky="w", pady=3)
            self.widgets[f.key] = w
            # 说明必须短到一行放得下：ttk.Label 的 wraplength 会把请求宽度写死，grid 会据此
            # 重新分配列宽，两列布局整体右移错位（实测过）。长解释放页面底部那行「说明」。
            tip = ttk.Label(self, text=f.note, foreground="#888888")
            tip.grid(row=row, column=col + 2, sticky="w", padx=(6, 10))
            self.tips[f.key] = tip

    # ---- 读 ----------------------------------------------------------
    def load(self, conf):
        """按 conf 填控件；缺键时用字段登记的默认值。"""
        for f in self.fields:
            raw = conf.get(f.key)
            if raw is None:
                raw = f.default
            self.vars[f.key].set(f.label_of(raw) if f.kind == "choice" else raw)
            self.tips[f.key].config(text=f.note, foreground="#888888")

    def values(self):
        out = {}
        for f in self.fields:
            text = self.vars[f.key].get().strip()
            out[f.key] = f.value_of(text) if f.kind == "choice" else text
        return out

    # ---- 校验标记 ----------------------------------------------------
    def mark(self, errors):
        """errors: [(key, msg)]；把对应行的说明标红，其余恢复。"""
        bad = dict(errors or [])
        for f in self.fields:
            msg = bad.get(f.key)
            self.tips[f.key].config(text=msg or f.note,
                                    foreground="#b00020" if msg else "#888888")
        return bool(bad)


__all__ = ["ConfigForm"]