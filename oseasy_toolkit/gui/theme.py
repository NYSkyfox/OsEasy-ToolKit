# -*- coding: utf-8 -*-
"""ttk 主题：优先 vista，失败回退 clam / default。"""
from __future__ import annotations

from tkinter import ttk


def setup(root):
    style = ttk.Style(root)
    chosen = "default"
    for name in ("vista", "winnative", "clam", "alt", "default"):
        try:
            if name in style.theme_names():
                style.theme_use(name)
                chosen = name
                break
        except Exception:
            continue
    try:
        base = "Microsoft YaHei UI" if chosen in ("vista", "winnative") else "TkDefaultFont"
        style.configure(".", font=(base, 9))
        style.configure("Treeview", rowheight=20)
        style.configure("Treeview.Heading", font=(base, 9, "bold"))
        style.configure("Head.TLabel", font=(base, 10, "bold"))
    except Exception:
        pass
    return chosen, style
