# -*- coding: utf-8 -*-
"""Python 模式诊断报告对话框：结论在上，原始报告在下。

报告由 features/agent/probe.py 的目标端脚本回传，本对话框只负责展示：
  * 上半区是判读结论（按可能性排序的标题 + 处理建议）；
  * 下半区是原始 KEY=value 报告，便于把原文发给别人继续看；
  * 「复制报告」把结论与原文一起复制到剪贴板。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

#: 结论卡片配色（按 code 归类，只是视觉提示，不代表严重程度排序）
CODE_COLORS = {
    "ok": "#1e7b34",
    "stale_path": "#b26a00",
    "wow64": "#b26a00",
    "user_path": "#b26a00",
    "store": "#b26a00",
    "blocked": "#b00020",
    "not_system": "#b00020",
    "empty": "#b00020",
    "not_installed": "#b00020",
}


class ProbeReportDialog(tk.Toplevel):
    """展示一次诊断的结论与原始报告。"""

    def __init__(self, parent, report, findings, target=""):
        tk.Toplevel.__init__(self, parent)
        self.report = report or ""
        self.findings = list(findings or [])
        self.title("Python 模式诊断%s" % ("：" + target if target else ""))
        self.minsize(760, 520)
        self.transient(parent.winfo_toplevel())
        self._build(parent)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.grab_set()
        self._place(parent)

    # ---- 构建 ----
    def _build(self, parent):
        outer = ttk.Frame(self, padding=10)
        outer.pack(fill="both", expand=True)

        head = ttk.LabelFrame(outer, text="判读结论", padding=8)
        head.pack(fill="x")
        if not self.findings:
            ttk.Label(head, text="没有可用的结论").pack(anchor="w")
        for item in self.findings:
            code = item.get("code") or ""
            color = CODE_COLORS.get(code, "#333333")
            row = ttk.Frame(head)
            row.pack(fill="x", pady=(0, 6))
            ttk.Label(row, text="● " + (item.get("title") or ""),
                      foreground=color, wraplength=700,
                      justify="left").pack(anchor="w")
            advice = item.get("advice") or ""
            if advice:
                ttk.Label(row, text="    " + advice, foreground="#444444",
                          wraplength=700, justify="left").pack(anchor="w")

        body = ttk.LabelFrame(outer, text="原始报告（KEY=value）", padding=8)
        body.pack(fill="both", expand=True, pady=(8, 0))
        box = ttk.Frame(body)
        box.pack(fill="both", expand=True)
        self.text = tk.Text(box, height=12, wrap="none", font=("Consolas", 9),
                            background="#fbfbfb")
        ysb = ttk.Scrollbar(box, orient="vertical", command=self.text.yview)
        xsb = ttk.Scrollbar(box, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="we")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        self.text.insert("1.0", self.report or "（空）")
        self.text.configure(state="disabled")

        bar = ttk.Frame(outer)
        bar.pack(fill="x", pady=(8, 0))
        ttk.Button(bar, text="关闭", width=8, command=self._close).pack(side="right")
        ttk.Button(bar, text="复制报告", width=10,
                   command=self._copy).pack(side="right", padx=(0, 6))
        self.lbl_copied = ttk.Label(bar, text="", foreground="#1e7b34")
        self.lbl_copied.pack(side="left")

    def _place(self, parent):
        try:
            self.update_idletasks()
            w = max(760, self.winfo_reqwidth())
            h = max(520, self.winfo_reqheight())
            top = parent.winfo_toplevel()
            x = top.winfo_rootx() + max(0, (top.winfo_width() - w) // 2)
            y = top.winfo_rooty() + max(0, (top.winfo_height() - h) // 3)
            self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        except tk.TclError:
            pass

    # ---- 动作 ----
    def summary_text(self):
        """结论 + 原文的可复制文本（也供测试断言）。"""
        lines = ["【判读结论】"]
        for item in self.findings:
            lines.append("- " + (item.get("title") or ""))
            if item.get("advice"):
                lines.append("  " + item["advice"])
        lines.append("")
        lines.append("【原始报告】")
        lines.append(self.report or "（空）")
        return "\n".join(lines)

    def _copy(self):
        try:
            self.clipboard_clear()
            self.clipboard_append(self.summary_text())
            self.lbl_copied.config(text="已复制到剪贴板")
        except tk.TclError:
            pass

    def _close(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


__all__ = ["CODE_COLORS", "ProbeReportDialog"]