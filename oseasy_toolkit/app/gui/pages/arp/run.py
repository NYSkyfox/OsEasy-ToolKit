# -*- coding: utf-8 -*-
"""④ 执行：四个按钮 + 计划预览 + 进度。

为什么把「计划预览」放在按钮正上方：用户点之前必须能一眼看到「现在会发生什么、影响到几台」。
上一版点下去才在确认框里说，看完已经来不及了。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

#: 危险度 → 颜色（越彻底越红）
DANGER_COLOR = {1: "#1e7b34", 2: "#b26a00", 3: "#b00020"}


class RunSection(ttk.LabelFrame):
    """执行区块。"""

    def __init__(self, parent, app, on_dry, on_start, on_stop, on_restore):
        ttk.LabelFrame.__init__(self, parent, text="④ 执行", padding=6)
        self.app = app
        self.columnconfigure(0, weight=1)
        # 右栏只有约 460px，四个按钮横排会挤成一团，改成 2×2 的等宽网格
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="we")
        bar.columnconfigure(0, weight=1)
        bar.columnconfigure(1, weight=1)
        self.btn_dry = ttk.Button(bar, text="试运行（只构造帧）", command=on_dry)
        self.btn_start = ttk.Button(bar, text="开始投毒", command=on_start)
        self.btn_stop = ttk.Button(bar, text="停止", command=on_stop, state="disabled")
        self.btn_restore = ttk.Button(bar, text="恢复", command=on_restore)
        self.btn_dry.grid(row=0, column=0, sticky="we")
        self.btn_start.grid(row=0, column=1, sticky="we", padx=(6, 0))
        self.btn_stop.grid(row=1, column=0, sticky="we", pady=(6, 0))
        self.btn_restore.grid(row=1, column=1, sticky="we", padx=(6, 0), pady=(6, 0))
        self.v_auto = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="停止后自动恢复", variable=self.v_auto).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.lbl_plan = ttk.Label(self, text="", justify="left", wraplength=430,
                                  foreground="#666666")
        self.lbl_plan.grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.lbl_progress = ttk.Label(self, text="未开始", foreground="#666666")
        self.lbl_progress.grid(row=2, column=0, sticky="w", pady=(4, 0))
        self._action_btns = [self.btn_dry, self.btn_start, self.btn_restore]

    # ---- 状态 ----------------------------------------------------------
    def show_plan(self, plan, backend_ok):
        """把 domain 算出来的计划摆到按钮下面：能做什么、影响几台、缺什么。"""
        problems = list(plan.get("problems") or [])
        warnings = list(plan.get("warnings") or [])
        if not backend_ok:
            problems.insert(0, "当前环境发不出二层帧")
        if problems:
            self.lbl_plan.config(text="还不能开始：" + "；".join(problems),
                                 foreground="#b00020")
        else:
            text = plan.get("summary") or ""
            steps = plan.get("steps") or []
            if steps:
                text += "\n" + "；".join(steps[:2])
                if len(steps) > 2:
                    text += "；…共 %d 个方向" % len(steps)
            if warnings:
                text += "\n注意：" + "；".join(warnings)
            self.lbl_plan.config(text=text,
                                 foreground=DANGER_COLOR.get(plan.get("danger") or 2,
                                                             "#666666"))
        self.set_enabled(bool(plan.get("ok")) and bool(backend_ok))

    def set_enabled(self, enabled):
        for btn in self._action_btns:
            btn.config(state="normal" if enabled else "disabled")

    def set_running(self, running):
        """投毒进行中：只留「停止」可按 —— 免得连点开始起出两个循环。"""
        if running:
            for btn in self._action_btns:
                btn.config(state="disabled")
            self.btn_stop.config(state="normal")
        else:
            self.btn_stop.config(state="disabled")

    def set_progress(self, text, color="#666666"):
        self.lbl_progress.config(text=text, foreground=color)


__all__ = ["RunSection", "DANGER_COLOR"]
