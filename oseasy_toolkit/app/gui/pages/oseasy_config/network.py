# -*- coding: utf-8 -*-
"""「网络」分组：自动检测 / 手动设置 两行互斥（自绘主题控件）。"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import (
    SegmentedControl, ThemeEntry, ThemeSpinbox)
from oseasy_toolkit.features.oseasy_config import schema


class NetworkSection(tk.Frame):
    """两行模式选择 + 各自那一行的参数；接口与 ConfigForm 一致。"""

    def __init__(self, parent, log=None):
        tk.Frame.__init__(self, parent, bg=PAL.CARD)
        self._family = font_family(parent) or "TkDefaultFont"
        self.log = log
        self.v_mode = tk.StringVar(value="1")      # "1" 自动检测 / "0" 手动设置
        self.v_channel = tk.StringVar()
        self.v_ip = tk.StringVar()
        self._err = {}                             # key -> 错误文案（mark 期间）
        self._build()
        self.v_mode.trace_add("write", lambda *_a: self._sync())

    def _note(self, key):
        return schema.field(key).note

    def _build(self):
        f = self._family
        self.columnconfigure(1, weight=1)
        self.columnconfigure(3, weight=1)

        self.mode_seg = SegmentedControl(
            self, self.v_mode, [("1", "自动检测"), ("0", "手动设置")],
            bg=PAL.CARD, active_bg=PAL.CARD, active_fg=PAL.PRIMARY,
            fg=PAL.MUTED, border=PAL.BORDER, family=f)
        self.mode_seg.hint_key = "自动检测"
        self.mode_seg.grid(row=0, column=0, sticky="w", padx=(4, 10), pady=3)
        tk.Label(self, text="网络频道", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(f, 8)).grid(row=0, column=1, sticky="e", padx=(0, 6))
        self.e_channel = ThemeSpinbox(
            self, textvariable=self.v_channel, from_=1, to=30, increment=1,
            width=6, family=f, hint_key="网络频道")
        self.e_channel.grid(row=0, column=2, sticky="w")
        self.e_channel.entry.bind("<FocusOut>", lambda _e: self._clamp_channel())
        self.e_channel.entry.bind("<Return>", lambda _e: self._clamp_channel())
        self.lbl_ch_tip = tk.Label(
            self, text=self._note("channel"), bg=PAL.CARD, fg=PAL.MUTED,
            font=(f, 8), justify="left")
        self.lbl_ch_tip.grid(row=0, column=3, sticky="w", padx=(10, 0))

        tk.Label(self, text="教师机地址", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(f, 8)).grid(row=1, column=1, sticky="e", padx=(0, 6), pady=3)
        self.e_ip = ThemeEntry(
            self, textvariable=self.v_ip, width=28, family=f,
            hint_key="教师机地址")
        self.e_ip.grid(row=1, column=2, sticky="w", pady=3)
        self.lbl_ip_tip = tk.Label(
            self, text=self._note("RemoteIp"), bg=PAL.CARD, fg=PAL.MUTED,
            font=(f, 8), justify="left")
        self.lbl_ip_tip.grid(row=1, column=3, sticky="w", padx=(10, 0))
        self._sync()

    def _sync(self):
        auto = self.v_mode.get() == "1"
        self.e_channel.configure(state="normal" if auto else "disabled")
        self.e_ip.configure(state="disabled" if auto else "normal")
        self._paint(self.lbl_ch_tip, "channel", auto)
        self._paint(self.lbl_ip_tip, "RemoteIp", not auto)

    def _clamp_channel(self):
        self.v_channel.set(schema.clamp_channel(self.v_channel.get()))

    def _paint(self, label, key, enabled):
        err = self._err.get(key)
        if err:
            label.configure(text=err, fg=PAL.DANGER)
            return
        label.configure(text=self._note(key),
                        fg=PAL.MUTED if enabled else PAL.TEXT_DISABLED)

    # ---- 与 ConfigForm 同形的接口 ---------------------------------------
    def load(self, conf):
        self.v_mode.set(schema.normalize_mode(conf.get("SearchType")))
        self.v_channel.set(conf.get("channel") or "")
        self.v_ip.set(conf.get("RemoteIp") or "")
        self._sync()

    def values(self):
        return {
            "SearchType": self.v_mode.get(),
            "channel": self.v_channel.get().strip(),
            "RemoteIp": self.v_ip.get().strip(),
        }

    def mark(self, errors):
        self._err = dict(errors or {})
        self._sync()


__all__ = ["NetworkSection"]
