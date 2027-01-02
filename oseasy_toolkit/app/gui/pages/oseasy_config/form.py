# -*- coding: utf-8 -*-
"""按 features/oseasy_config/schema.py 的字段表生成自绘主题控件。"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeEntry, ThemeSelect


class ConfigForm(tk.Frame):
    """一组字段铺成网格：标签 | 控件 | 说明。"""

    def __init__(self, parent, fields, columns=2, family=None):
        tk.Frame.__init__(self, parent, bg=PAL.CARD)
        self._family = family or font_family(parent) or "TkDefaultFont"
        self.fields = list(fields)
        self.columns = max(1, columns)
        self.vars = {}
        self.widgets = {}
        self.tips = {}
        self._build()

    def _build(self):
        f = self._family
        for i, field in enumerate(self.fields):
            row = i // self.columns
            col = (i % self.columns) * 3
            tk.Label(self, text=field.label, bg=PAL.CARD, fg=PAL.TEXT,
                     font=(f, 8), anchor="e").grid(
                row=row, column=col, sticky="e", padx=(8, 4), pady=3)
            var = tk.StringVar(master=self)
            self.vars[field.key] = var
            if field.kind == "choice" and field.choices:
                widget = ThemeSelect(
                    self, textvariable=var,
                    values=[text for _v, text in field.choices],
                    width=14, family=f, bg=PAL.CARD, hint_key=field.label)
            else:
                widget = ThemeEntry(
                    self, textvariable=var, width=14, family=f,
                    hint_key=field.label)
            widget.grid(row=row, column=col + 1, sticky="w", pady=3)
            self.widgets[field.key] = widget
            tip = tk.Label(self, text=field.note, bg=PAL.CARD, fg=PAL.MUTED,
                           font=(f, 8), justify="left", wraplength=240)
            tip.grid(row=row, column=col + 2, sticky="w", padx=(6, 10))
            self.tips[field.key] = tip

    def load(self, conf):
        for field in self.fields:
            raw = conf.get(field.key)
            if raw is None:
                raw = field.default
            self.vars[field.key].set(
                field.label_of(raw) if field.kind == "choice" else raw)
            self.tips[field.key].config(text=field.note, fg=PAL.MUTED)

    def values(self):
        out = {}
        for field in self.fields:
            text = self.vars[field.key].get().strip()
            out[field.key] = field.value_of(text) if field.kind == "choice" else text
        return out

    def mark(self, errors):
        bad = dict(errors or {})
        for field in self.fields:
            msg = bad.get(field.key)
            self.tips[field.key].config(text=msg or field.note,
                                        fg=PAL.DANGER if msg else PAL.MUTED)
        return bool(bad)


__all__ = ["ConfigForm"]
