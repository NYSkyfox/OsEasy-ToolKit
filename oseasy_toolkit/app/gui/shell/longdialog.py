# -*- coding: utf-8 -*-
"""ARP 投放确认文本过长时不再溢出屏幕（1.30.0）。

原始反馈：ARP 页一次选 100+ 台设备，弹出的确认提示高度直接超过屏幕，确认按钮点不到，
只能盲按回车。根因是 messagebox 会把整段文本平铺，系统不会给它滚动条，也不会限高。

修法分两层：

  1. 文案层：把「逐行列出每台设备」改成「前 N 台 + 共 M 台」的摘要（_summarize）；
  2. 对话框层：文本超过阈值时改用自绘的可滚动窗口（ask_long），按钮固定可见。

为什么放在 shell 里：confirm/ask_kill 是全局唯一入口，所有页面（ARP/解锁/挂载/补丁）
的长确认都经过这里，改一处就全好了。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

#: 超过这个行数/字符数就换成可滚动窗口（messagebox 在这个量级会顶出屏幕）
LONG_LINES = 16
LONG_CHARS = 900

#: 摘要里最多列多少行原始内容（其余折成「…共 N 行」）
SUMMARY_LINES = 12


def is_long(text):
    text = text or ""
    return text.count("\n") + 1 > LONG_LINES or len(text) > LONG_CHARS


def summarize(text, keep=SUMMARY_LINES):
    """把超长文本折成「前 keep 行 + …共 N 行」；短文本原样返回。"""
    text = text or ""
    lines = text.splitlines()
    if len(lines) <= keep:
        return text
    head = lines[:keep]
    tail = lines[-1] if lines[-1].strip() and lines[-1] not in head else ""
    out = list(head)
    out.append("…（共 %d 行，完整内容见弹窗）" % len(lines))
    if tail:
        out.append(tail)
    return "\n".join(out)


def ask_long(app, title, text, ok="确定", cancel="取消"):
    """可滚动的确认窗口：高度封顶，按钮固定在底部，内容区可滚动。

    返回 True/False；窗口被关掉按 False 处理。
    """
    top = tk.Toplevel(app)
    top.title(title)
    top.transient(app)
    result = {"ok": False}

    body = ttk.Frame(top, padding=8)
    body.pack(fill="both", expand=True)
    txt = tk.Text(body, wrap="word", width=76, height=18,
                  font=("Consolas", 9), bd=0)
    bar = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
    txt.configure(yscrollcommand=bar.set)
    txt.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")
    txt.insert("1.0", text or "")
    txt.configure(state="disabled")

    foot = ttk.Frame(top, padding=(8, 0, 8, 8))
    foot.pack(fill="x")

    def close(flag):
        result["ok"] = bool(flag)
        top.destroy()

    ttk.Button(foot, text=cancel, command=lambda: close(False)).pack(side="right")
    ttk.Button(foot, text=ok, command=lambda: close(True)).pack(side="right",
                                                               padx=(0, 6))
    top.bind("<Escape>", lambda _e: close(False))
    top.bind("<Return>", lambda _e: close(True))
    top.protocol("WM_DELETE_WINDOW", lambda: close(False))
    # 限高：窗口不超过屏幕的 70%，避免又被 100 台设备的清单顶穿
    top.update_idletasks()
    want_h = top.winfo_reqheight()
    screen_h = top.winfo_screenheight()
    if want_h > int(screen_h * 0.7):
        txt.configure(height=max(6, txt.cget("height") - 6))
        top.geometry("+%d+%d" % (max(0, (top.winfo_screenwidth() - 640) // 2),
                                 max(0, (screen_h - int(screen_h * 0.7)) // 2)))
    try:
        top.grab_set()
    except tk.TclError:
        pass
    top.wait_window()
    return result["ok"]


__all__ = ["ask_long", "is_long", "summarize", "LONG_LINES", "LONG_CHARS",
           "SUMMARY_LINES"]

