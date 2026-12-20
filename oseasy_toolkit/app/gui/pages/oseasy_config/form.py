# -*- coding: utf-8 -*-
"""按 features/oseasy_config/schema.py 的字段表生成主题控件（不手写每个输入框）。

取值的 round-trip 全在这里：
  * choice 字段控件里显示中文（ThemeSelect 只读），values() 用 Field.value_of() 换回键值；
  * text / int 字段原样进出；
  * 校验失败只把说明文字标红，不弹窗（配置项多，弹窗会打断填写）。
"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeEntry, ThemeSelect


class ConfigForm(tk.Frame):
    """一组字段铺成网格：主题标签 | 主题控件 | 说明。"""

    def __init__(self, parent, fields, columns=2):
        tk.Frame.__init__(self, parent, bg=PAL.CARD)
        self.fields = list(fields)
        self.columns = max(1, columns)
        self.family = (getattr(parent, "_family", None)
                       or font_family(parent) or "TkDefaultFont")
        self.vars = {}
        self.widgets = {}
        self.tips = {}
        self._build()

    def _build(self):
        for i, f in enumerate(self.fields):
            row = i // self.columns
            col = (i % self.columns) * 3
            tk.Label(self, text=f.label, bg=PAL.CARD, fg=PAL.TEXT,
                     font=(self.family, 9), anchor="e").grid(
                row=row, column=col, sticky="e", padx=(10, 6), pady=5)
            var = tk.StringVar()
            self.vars[f.key] = var
            if f.kind == "choice" and f.choices:
                w = ThemeSelect(self, textvariable=var,
                                values=[text for _v, text in f.choices],
                                width=12, family=self.family, hint_key=f.label)
            else:
                w = ThemeEntry(self, textvariable=var, width=16,
                               family=self.family, hint_key=f.label)
            w.grid(row=row, column=col + 1, sticky="w", pady=5)
            self.widgets[f.key] = w
            tip = tk.Label(self, text=f.note, bg=PAL.CARD, fg=PAL.MUTED,
                           font=(self.family, 9), anchor="w")
            tip.grid(row=row, column=col + 2, sticky="w", padx=(8, 12))
            self.tips[f.key] = tip

    # ---- 读 ----------------------------------------------------------
    def load(self, conf):
        """按 conf 填控件；缺键时用字段登记的默认值。"""
        for f in self.fields:
            raw = conf.get(f.key)
            if raw is None:
                raw = f.default
            self.vars[f.key].set(f.label_of(raw) if f.kind == "choice" else raw)
            self.tips[f.key].config(text=f.note, fg=PAL.MUTED)

    def values(self):
        out = {}
        for f in self.fields:
            text = self.vars[f.key].get().strip()
            out[f.key] = f.value_of(text) if f.kind == "choice" else text
        return out

    # ---- 校验标记 ----------------------------------------------------
    def mark(self, errors):
        """errors: [(key, msg)]；把对应行的说明标红，其余恢复。"""
        bad = dict(errors or {})
        for f in self.fields:
            msg = bad.get(f.key)
            self.tips[f.key].config(text=msg or f.note,
                                    fg=PAL.DANGER if msg else PAL.MUTED)
        return bool(bad)


__all__ = ["ConfigForm"]