# -*- coding: utf-8 -*-
"""GUI 页面包（原 tabs）：主页面平铺在根，含子页面的页建同名子文件夹。

    根目录（主页面）    teacher / student（9003）· liss8045 · arp · capture
                        advanced · unlock · mount · other · base_udp（9030/8045 共用三栏基类）
    mmpc9030/           含子页面：pane（命令页）+ agent（Agent 页）+ tab（装配容器）
    patch/              含子页面：tab（外壳）+ files + memory + tools

本文件**刻意不 import 任何页面**：任何人导入这个包（哪怕只导其中一个子模块）都会先执行
这里，一次导全 12 个页面等于把 features/platform 的整条依赖链都拉起来 —— 那就是「功能越
多、启动越慢」。页签要哪个类，运行时用 pages.TeacherTab 取（PEP 562 模块级 __getattr__），
只导那一个模块。
"""
from __future__ import annotations

#: 导出名 -> 所在子模块
_MODULES = {
    "TeacherTab": "teacher",
    "EnvironmentTab": "environment",
    "StudentTab": "student",
    "Mmpc9030Tab": "mmpc9030",
    "Liss8045Tab": "liss8045",
    "ArpTab": "arp",
    "PatchTab": "patch",
    "OsConfigTab": "oseasy_config",
    "VoiTab": "voi",
    "CaptureTab": "capture",
    "AdvancedTab": "advanced",
    "UnlockTab": "unlock",
    "MountTab": "mount",
    "OtherTab": "other",
}


def __getattr__(name):
    """按需导入：pages.TeacherTab 只拉起 teacher 一个模块。"""
    module = _MODULES.get(name)
    if module is None:
        raise AttributeError("module %r has no attribute %r" % (__name__, name))
    from importlib import import_module
    return getattr(import_module("oseasy_toolkit.app.gui.pages." + module), name)


def __dir__():
    return sorted(_MODULES)


__all__ = ["EnvironmentTab", "TeacherTab", "StudentTab", "Mmpc9030Tab", "Liss8045Tab", "ArpTab",
           "PatchTab", "OsConfigTab", "VoiTab", "CaptureTab", "AdvancedTab",
           "UnlockTab", "MountTab", "OtherTab"]
