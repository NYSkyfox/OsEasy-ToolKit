# -*- coding: utf-8 -*-
"""页签 Notebook 构建：摆占位页，真页由 ToolKitApp 按需导入 + 按需构造。

为什么不一次建完：每个页面构造时都要向系统要东西（网卡枚举、net use、注册表、服务
状态），而用户每次只看得到一页。更贵的是**导入**：pages/__init__ 一次导全 12 个页面，
等于启动时把 features/platform 的整条依赖链都拉起来 ——「功能越多、启动越慢」就这么来的。
所以这里连类都不预先导入，只在 materialize 时 import 那一个模块。
"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.app.gui.constants import TAB_SPECS

#: 页签类名 -> 模块路径（按需导入；新页面进 TAB_SPECS 时在这里登记一条）
TAB_MODULES = {
    "HomeTab": "oseasy_toolkit.app.gui.pages.home",
    "EnvironmentTab": "oseasy_toolkit.app.gui.pages.environment",
    "TeacherTab": "oseasy_toolkit.app.gui.pages.teacher",
    "StudentTab": "oseasy_toolkit.app.gui.pages.student",
    "Mmpc9030Tab": "oseasy_toolkit.app.gui.pages.mmpc9030",
    "RemoteTab": "oseasy_toolkit.app.gui.pages.remote",
    "Liss8045Tab": "oseasy_toolkit.app.gui.pages.liss8045",
    "ArpTab": "oseasy_toolkit.app.gui.pages.arp",
    "PatchTab": "oseasy_toolkit.app.gui.pages.patch",
    "OsConfigTab": "oseasy_toolkit.app.gui.pages.oseasy_config",
    "VoiTab": "oseasy_toolkit.app.gui.pages.voi",
    "CaptureTab": "oseasy_toolkit.app.gui.pages.capture",
    "AdvancedTab": "oseasy_toolkit.app.gui.pages.advanced",
    "UnlockTab": "oseasy_toolkit.app.gui.pages.unlock",
    "MountTab": "oseasy_toolkit.app.gui.pages.mount",
    "OtherTab": "oseasy_toolkit.app.gui.pages.other",
}


def tab_class(cls_name):
    """按类名取页签类：只导入它自己那个模块。"""
    from importlib import import_module

    path = TAB_MODULES.get(cls_name)
    if path is None:
        # 兜底：新页面忘了登记也能跑通（代价是导入整个包）
        from oseasy_toolkit.app.gui import pages
        return getattr(pages, cls_name)
    return getattr(import_module(path), cls_name)


def build_tabs(app):
    """建 Notebook 与占位页；页签类都不导入，等 materialize() 再说。

    1.30.0：页签上面多一条「执行方」栏（本机/远端）。它是全局姿态，所以放在
    所有页面之外，页面自己不感知它。
    """
    from oseasy_toolkit.app.gui.shell.globalbar import GlobalBar
    app.globalbar = GlobalBar(app, app)
    app.globalbar.pack(side="top", fill="x", padx=4, pady=(4, 0))
    from oseasy_toolkit.app.gui.theme.stack_notebook import StackNotebook
    nb = StackNotebook(app)
    nb.pack(fill="both", expand=True, padx=4, pady=(4, 0))
    app.nb = nb
    # 自绘页签点击时先按需建页，再选中真实页面
    nb.prefetch = app.materialize_page
    pending = {}
    for attr, cls_name, title in TAB_SPECS:
        # 占位页用主题 Frame：万一没走预构建路径，背景也与 ttk 页面一致，
        # 不会再先闪一块白色/异色空页（1.46.9）。
        holder = ttk.Frame(nb.content())
        nb.add(holder, text=title)
        pending[attr] = (cls_name, title, holder)
    app._tab_pending = pending
    app._tab_built = []
    # 在 Notebook 类绑定改变选中页之前先建好目标页：页面一开始就是完整控件，
    # 不会出现「先显示空白占位页、再把控件逐个画出来」的一闪。
    nb.bind("<ButtonPress-1>",
            lambda event: app.click_tab_at(event.x, event.y), add="+")
    nb.bind("<<NotebookTabChanged>>",
            lambda _event: app.materialize_visible(), add="+")
    from oseasy_toolkit.app.startup import get as _startup_log
    _startup_log().mark("Notebook 与占位页（%d 个）" % len(pending), indent=1)
    # 第一页立刻建好：启动后看到的是完整的一页，而不是一个空框
    app.materialize(TAB_SPECS[0][0])
    return nb


__all__ = ["TAB_MODULES", "build_tabs", "tab_class"]
