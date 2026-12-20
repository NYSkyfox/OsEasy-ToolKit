# -*- coding: utf-8 -*-
"""「网络」分组：自动检测 / 手动设置 两行互斥（主题控件版）。

官方界面上 `Automatic` / `Manual` 是同一组单选（写 `SearchType` = 1 / 0），保存时按模式门控
（见 features/oseasy_config/schema.plan）：**自动模式只写 `channel`、手动模式只写 `RemoteIp`**。

所以这里不能像其它分组那样平铺成「标签 + 控件」：如果两个都能填，用户改完 IP 却没写盘，
会以为工具坏了。勾哪一行，另一行就整行置灰 —— 与「实际只写一半」保持一致。
"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import (
    SegmentedControl, ThemeEntry, ThemeSpinbox)
from oseasy_toolkit.features.oseasy_config import schema


class NetworkSection(tk.Frame):
    """寻址方式分段选择 + 频道/教师机地址，两者按模式互斥置灰。

    对外接口与 ConfigForm 一致（load / values / mark），tab 里可以无差别合并。
    """

    def __init__(self, parent, log=None):
        tk.Frame.__init__(self, parent, bg=PAL.CARD)
        self.log = log
        self.family = (getattr(parent, "_family", None)
                       or font_family(parent) or "TkDefaultFont")
        self.v_mode = tk.StringVar(value="1")      # "1" 自动检测 / "0" 手动设置
        self.v_channel = tk.StringVar()
        self.v_ip = tk.StringVar()
        self._err = {}                             # key -> 错误文案（mark 期间）
        self._build()
        self.v_mode.trace_add("write", lambda *_a: self._sync())

    # ---- 装配 ----------------------------------------------------------
    def _note(self, key):
        return schema.field(key).note

    def _label(self, text, row):
        tk.Label(self, text=text, bg=PAL.CARD, fg=PAL.TEXT,
                 font=(self.family, 9), anchor="e").grid(
            row=row, column=0, sticky="e", padx=(10, 8), pady=5)

    def _build(self):
        self.columnconfigure(3, weight=1)          # 说明列吃掉余宽，窗口拉宽时不再挤控件

        self._label("寻址方式", 0)
        self.seg_mode = SegmentedControl(
            self, self.v_mode,
            (("1", "自动检测"), ("0", "手动设置")),
            command=self._sync, bg=PAL.CARD, family=self.family)
        self.seg_mode.grid(row=0, column=1, columnspan=3, sticky="w", pady=5)

        self._label("网络频道", 1)
        self.e_channel = ThemeSpinbox(
            self, textvariable=self.v_channel, from_=1, to=30,
            increment=1, width=6, command=self._clamp_channel,
            family=self.family, hint_key="网络频道")
        self.e_channel.grid(row=1, column=1, sticky="w", pady=5)
        self.e_channel.entry.bind("<FocusOut>",
                                  lambda _e: self._clamp_channel())
        self.e_channel.entry.bind("<Return>",
                                  lambda _e: self._clamp_channel())
        self.lbl_ch_tip = tk.Label(
            self, text=self._note("channel"), bg=PAL.CARD, fg=PAL.MUTED,
            font=(self.family, 9), anchor="w")
        self.lbl_ch_tip.grid(row=1, column=2, columnspan=2, sticky="w",
                             padx=(10, 0))

        self._label("教师机地址", 2)
        self.e_ip = ThemeEntry(self, textvariable=self.v_ip, width=30,
                               family=self.family, hint_key="教师机地址")
        self.e_ip.grid(row=2, column=1, sticky="w", pady=5)
        self.lbl_ip_tip = tk.Label(
            self, text=self._note("RemoteIp"), bg=PAL.CARD, fg=PAL.MUTED,
            font=(self.family, 9), anchor="w")
        self.lbl_ip_tip.grid(row=2, column=2, columnspan=2, sticky="w",
                             padx=(10, 0))
        self._sync()

    # ---- 互斥联动 ------------------------------------------------------
    def _sync(self):
        """按当前模式置灰另一半；分段选择本身始终可点（否则切不回去）。"""
        auto = self.v_mode.get() == "1"
        self.e_channel.configure(state="normal" if auto else "disabled")
        self.e_ip.configure(state="disabled" if auto else "normal")
        self._paint(self.lbl_ch_tip, "channel", auto)
        self._paint(self.lbl_ip_tip, "RemoteIp", not auto)

    def _clamp_channel(self):
        """手输越界时夹到 1–30。规则本体在 schema.clamp_channel（界面只是触发器）。"""
        self.v_channel.set(schema.clamp_channel(self.v_channel.get()))

    def _paint(self, lbl, key, enabled):
        err = self._err.get(key)
        if err:
            lbl.configure(text=err, fg=PAL.DANGER)
            return
        lbl.configure(text=self._note(key),
                      fg=PAL.MUTED if enabled else PAL.TEXT_DISABLED)

    # ---- 与 ConfigForm 同形的接口 ---------------------------------------
    def load(self, conf):
        """从 CoreConf 回填。`SearchType` 非 "1" 一律按手动（官方只认 1/0）。"""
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
        """校验失败的那一行说明标红（与 ConfigForm.mark 同语义）。"""
        self._err = dict(errors or {})
        self._sync()


__all__ = ["NetworkSection"]