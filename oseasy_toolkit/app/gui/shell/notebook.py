# -*- coding: utf-8 -*-
"""页签 Notebook 构建：按 constants.TAB_SPECS 实例化并挂进 Notebook。"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.app.gui.constants import TAB_SPECS


def _tab_classes():
    """延迟导入页签类：本模块只做装配，页签包在调用时才拉起（避免循环导入）。"""
    from oseasy_toolkit.app.gui import pages
    return {
        "TeacherTab": pages.TeacherTab,
        "StudentTab": pages.StudentTab,
        "Mmpc9030Tab": pages.Mmpc9030Tab,
        "Liss8045Tab": pages.Liss8045Tab,
        "ArpTab": pages.ArpTab,
        "PatchTab": pages.PatchTab,
        "OsConfigTab": pages.OsConfigTab,
        "CaptureTab": pages.CaptureTab,
        "AdvancedTab": pages.AdvancedTab,
        "UnlockTab": pages.UnlockTab,
        "MountTab": pages.MountTab,
        "OtherTab": pages.OtherTab,
    }


def build_tabs(app):
    """建 Notebook 与全部页签，结果写到 app.<属性名> 与 app.nb。"""
    nb = ttk.Notebook(app)
    nb.pack(fill="both", expand=True, padx=4, pady=(4, 0))
    app.nb = nb
    classes = _tab_classes()
    for attr, cls_name, title in TAB_SPECS:
        tab = classes[cls_name](nb, app)
        setattr(app, attr, tab)
        nb.add(tab, text=title)
    return nb


__all__ = ["build_tabs"]