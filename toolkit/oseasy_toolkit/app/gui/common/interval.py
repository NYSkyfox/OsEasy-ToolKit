# -*- coding: utf-8 -*-
"""就地可调的间隔输入框：标签 + 数值 + 单位，改完立刻存并生效。

为什么不做统一设置页：间隔属于它控制的那个功能，摆在功能旁边才直观
（补丁页的进程刷新在补丁页、广播直连的监听间隔在广播直连里）。
存储与校验仍走 features/preferences/timing.py，所以换页面也能记住。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.features.preferences import timing


def fmt_interval(value):
    """整数不带小数点：2000 而不是 2000.0。"""
    num = float(value)
    return str(int(num)) if abs(num - int(num)) < 1e-9 else ("%g" % num)


class IntervalField(ttk.Frame):
    """一个可编辑的间隔。

    回车或失焦即保存；非法输入把输入框标红并回调 on_error（页面通常丢给日志），
    不会弹模态框打断操作。合法时回调 on_change(新值)，需要立即重启某段循环的
    页面可以借它响应（多数消费方每轮都重新读，不需要）。
    """

    def __init__(self, parent, key, label=None, width=7, on_change=None, on_error=None):
        ttk.Frame.__init__(self, parent)
        self.key = key
        self._spec = timing.spec(key)
        if self._spec is None:
            raise KeyError("未登记的间隔: %s" % key)
        self._on_change = on_change
        self._on_error = on_error
        text = label if label is not None else self._spec.label.split("：")[-1]
        ttk.Label(self, text=text).pack(side="left")
        self.var = tk.StringVar(value=fmt_interval(timing.get(key)))
        self.entry = ttk.Entry(self, textvariable=self.var, width=width)
        self.entry.pack(side="left", padx=(3, 2))
        ttk.Label(self, text=self._spec.unit).pack(side="left")
        self.entry.bind("<Return>", lambda _e: self.commit())
        self.entry.bind("<FocusOut>", lambda _e: self.commit())

    # ---- 读写 ----------------------------------------------------------
    def value(self):
        """当前生效值（从存储读，不是输入框里的草稿）。"""
        return timing.get(self.key)

    def reload(self):
        """把存储里的值刷回输入框。"""
        self.var.set(fmt_interval(timing.get(self.key)))
        self.entry.configure(foreground="")

    def apply_value(self, value):
        """由代码设置（例如"跟随另一处输入"），同样落盘。"""
        ok, _msg = timing.set_value(self.key, value)
        if ok:
            self.reload()
        return ok

    def commit(self):
        """保存输入框里的值；失败标红并回调。"""
        raw = self.var.get().strip()
        ok, msg = timing.set_value(self.key, raw)
        if ok:
            self.reload()
            if self._on_change is not None:
                self._on_change(self.value())
            return True
        self.entry.configure(foreground="#b00020")
        if self._on_error is not None:
            self._on_error(msg)
        return False


__all__ = ["IntervalField", "fmt_interval"]