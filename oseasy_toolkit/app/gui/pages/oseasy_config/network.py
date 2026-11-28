# -*- coding: utf-8 -*-
"""「网络」分组：自动检测 / 手动设置 两行互斥单选。

官方界面上 `Automatic` / `Manual` 是同一组单选（写 `SearchType` = 1 / 0），保存时按模式门控
（见 features/oseasy_config/schema.plan）：**自动模式只写 `channel`、手动模式只写 `RemoteIp`**。

所以这里不能像其它分组那样平铺成「标签 + 控件」：如果两个都能填，用户改完 IP 却没写盘，
会以为工具坏了。勾哪一行，另一行就整行置灰 —— 与「实际只写一半」保持一致。

为什么 `IpProto` 不在这里：它恒写、与模式无关（官方也把它放在单独一组），所以它单独成
「IP 协议」分组，永远可编辑。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.features.oseasy_config import schema


class NetworkSection(ttk.Frame):
    """两行模式单选 + 各自那一行的参数。

    对外接口与 ConfigForm 一致（load / values / mark），tab 里可以无差别合并。
    """

    def __init__(self, parent, log=None):
        ttk.Frame.__init__(self, parent)
        self.log = log
        self.v_mode = tk.StringVar(value="1")      # "1" 自动检测 / "0" 手动设置
        self.v_channel = tk.StringVar()
        self.v_ip = tk.StringVar()
        self._err = {}                             # key -> 错误文案（mark 期间）
        self._build()
        self.v_mode.trace_add("write", lambda *_a: self._sync())

    # ---- 装配 ----------------------------------------------------------
    def _note(self, key):
        return schema.field(key).note

    def _build(self):
        self.columnconfigure(3, weight=1)          # 说明列吃掉余宽，窗口拉宽时不再挤控件

        # 第一行：自动检测（靠 7777 频道广播找教师机）
        self.rb_auto = ttk.Radiobutton(self, text="自动检测", variable=self.v_mode,
                                       value="1", command=self._sync)
        self.rb_auto.grid(row=0, column=0, sticky="w", padx=(4, 10), pady=3)
        # 不设 width：ttk.Label 的 width 按字符数算、中文按 2 计，"教师机地址" 5 字会被裁掉
        ttk.Label(self, text="网络频道").grid(
            row=0, column=1, sticky="e", padx=(0, 6))
        # 官方频道框最右边有一对 ▲/▼（`up1`/`down1`），点一下加/减 1 并夹在 1–30。
        # ttk.Spinbox 就是「输入框 + 上下两个小控件」，与官方那对按钮等价。
        self.e_channel = ttk.Spinbox(self, from_=1, to=30, increment=1, width=6,
                                     textvariable=self.v_channel,
                                     command=self._clamp_channel)
        self.e_channel.grid(row=0, column=2, sticky="w")
        self.e_channel.bind("<FocusOut>", lambda _e: self._clamp_channel())
        self.e_channel.bind("<Return>", lambda _e: self._clamp_channel())
        self.lbl_ch_tip = ttk.Label(self, text=self._note("channel"),
                                    foreground="#888888")
        self.lbl_ch_tip.grid(row=0, column=3, sticky="w", padx=(10, 0))

        # 第二行：手动设置（直接指定教师机地址）
        self.rb_manual = ttk.Radiobutton(self, text="手动设置", variable=self.v_mode,
                                         value="0", command=self._sync)
        self.rb_manual.grid(row=1, column=0, sticky="w", padx=(4, 10), pady=3)
        ttk.Label(self, text="教师机地址").grid(
            row=1, column=1, sticky="e", padx=(0, 6))
        self.e_ip = ttk.Entry(self, textvariable=self.v_ip, width=28)
        self.e_ip.grid(row=1, column=2, sticky="w")
        self.lbl_ip_tip = ttk.Label(self, text=self._note("RemoteIp"),
                                    foreground="#888888")
        self.lbl_ip_tip.grid(row=1, column=3, sticky="w", padx=(10, 0))

        self._sync()

    # ---- 互斥联动 ------------------------------------------------------
    def _sync(self):
        """按当前模式置灰另一半；radio 本身始终可点（否则切不回去）。"""
        auto = self.v_mode.get() == "1"
        self.e_channel.configure(state="normal" if auto else "disabled")
        self.e_ip.configure(state="disabled" if auto else "normal")
        self._paint(self.lbl_ch_tip, "channel", auto)
        self._paint(self.lbl_ip_tip, "RemoteIp", not auto)

    def _clamp_channel(self):
        """手输越界时按官方行为夹到 1–30（官方是 >30→30、<1→1，静默纠正）。

        非数字不强行改写：留给 schema.validate 报「需要整数」，比默默改成 1 更诚实。
        """
        text = self.v_channel.get().strip()
        if not text:
            return
        try:
            n = int(text, 10)
        except ValueError:
            return
        if n < 1:
            n = 1
        elif n > 30:
            n = 30
        if str(n) != text:
            self.v_channel.set(str(n))

    def _paint(self, lbl, key, enabled):
        err = self._err.get(key)
        if err:
            lbl.configure(text=err, foreground="#b00020")
            return
        lbl.configure(text=self._note(key),
                      foreground="#888888" if enabled else "#c0c0c0")

    # ---- 与 ConfigForm 同形的接口 ---------------------------------------
    def load(self, conf):
        """从 CoreConf 回填。`SearchType` 非 "1" 一律按手动（官方只认 1/0）。"""
        self.v_mode.set("1" if (conf.get("SearchType") or "1").strip() == "1" else "0")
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
