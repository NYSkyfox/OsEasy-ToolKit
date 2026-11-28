# -*- coding: utf-8 -*-
"""ttk 主题：优先 vista，失败回退 clam / default。"""
from __future__ import annotations

from tkinter import font as tkfont
from tkinter import ttk

# 这些是 Tk 的「命名字体」对象名，不是字体族名，不能直接放进 font=(...)
NAMED_FONTS = ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont")


def _family_for(root, chosen):
    """挑一个真实存在的族名；Windows 下优先雅黑。"""
    default = None
    try:
        default = tkfont.nametofont("TkDefaultFont", root).actual("family")
    except Exception:
        default = None
    if chosen in ("vista", "winnative"):
        try:
            if "Microsoft YaHei UI" in tkfont.families(root):
                return "Microsoft YaHei UI"
        except Exception:
            pass
    return default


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
    family = _family_for(root, chosen)
    if family:
        # R68：原先写 font=("TkDefaultFont", 9)，把命名字体当成了族名；非 Windows 下
        # Tk 找不到这个"族"就静默回退，整段字号/加粗配置等于没生效。
        # 正确做法：先把命名字体本身改成目标族名，再在 style 里用真实族名。
        for name in NAMED_FONTS:
            try:
                tkfont.nametofont(name, root).configure(family=family, size=9)
            except Exception:
                continue
        try:
            style.configure(".", font=(family, 9))
            style.configure("Treeview", rowheight=20)
            style.configure("Treeview.Heading", font=(family, 9, "bold"))
            style.configure("Head.TLabel", font=(family, 10, "bold"))
        except Exception:
            pass
    return chosen, style
