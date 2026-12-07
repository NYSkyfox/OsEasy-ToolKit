# -*- coding: utf-8 -*-
"""页签 Notebook 构建：按 constants.TAB_SPECS 摆占位页，真页由 ToolKitApp 按需建。"""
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
    """建 Notebook 与**占位页**，结果写到 app.nb / app._tab_pending。

    为什么不再一次建完：每个页面构造时都要向系统要东西（网卡枚举、net use、注册表、
    服务状态），页面越多启动越慢；而用户每次只看得到一页。现在启动只建第一页，其余页
    在**被选中**或**被访问**（app.mount 这种）时才建，单页 5~20 ms。

    占位页是个空 ttk.Frame：真页建好后按**同一索引** insert 再 forget 占位，所以页签
    顺序、标题、--tab 的序号都不变。
    """
    nb = ttk.Notebook(app)
    nb.pack(fill="both", expand=True, padx=4, pady=(4, 0))
    app.nb = nb
    classes = _tab_classes()
    pending = {}
    for attr, cls_name, title in TAB_SPECS:
        holder = ttk.Frame(nb)
        nb.add(holder, text=title)
        pending[attr] = (classes[cls_name], title, holder)
    app._tab_pending = pending
    app._tab_built = []
    nb.bind("<<NotebookTabChanged>>",
            lambda _event: app.materialize_visible(), add="+")
    # 第一页立刻建好：启动后看到的是完整的一页，而不是一个空框
    app.materialize(TAB_SPECS[0][0])
    return nb


__all__ = ["build_tabs"]