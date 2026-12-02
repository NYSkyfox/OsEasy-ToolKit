# -*- coding: utf-8 -*-
"""文件浏览用的图标集：按扩展名缓存 PhotoImage，供 Treeview 逐行挂图标。

两个必须讲清的点：

1. **PhotoImage 必须由我们持有引用**。Tk 不会替你保活，局部变量一离开作用域，
   Python 侧对象被回收、Tk 里的图片就没了，列表里的图标会变成一片空白（Tk 的
   经典坑，表现为「刚打开有图标，过一会儿全消失」）。所以缓存的是 PhotoImage 本身。
2. **图标是装饰**。取不到（非 Windows、shell 调用失败、PNG 编码失败）就返回 None，
   列表照常显示名字 —— 绝不能因为图标问题让目录列不出来。
"""
from __future__ import annotations

import base64
import tkinter as tk

from oseasy_toolkit.platform.win import shell_icons


def _key_of(entry):
    """条目 → 缓存键：目录单独一个键，文件按扩展名（无扩展名用空串）。"""
    if entry.get("dir"):
        return shell_icons.DIR_KEY
    name = str(entry.get("name") or "")
    dot = name.rfind(".")
    # 开头的点不算扩展名（.gitignore 这种是文件名，不是扩展名）
    if dot <= 0 or dot == len(name) - 1:
        return ""
    return name[dot:].lower()


class IconSet(object):
    """扩展名 → PhotoImage 的缓存。线程不安全，但只在主线程用。"""

    def __init__(self, root=None):
        self.enabled = shell_icons.available()
        self.size = shell_icons.small_icon_size()
        self._cache = {}
        self._root = root
        if self.enabled:
            self._fit_row_height()

    def _fit_row_height(self):
        """行高要放得下图标：16px 图标在默认 20 行高里刚好，150% 的 24px 就挤了。

        全局改 Treeview 的行高（不只这一棵树）——同一个窗口里几棵树行高不一致比
        多占 4 个像素难看得多。
        """
        try:
            from tkinter import ttk
            style = ttk.Style(self._root)
            want = max(20, int(self.size) + 6)
            if int(style.lookup("Treeview", "rowheight") or 20) < want:
                style.configure("Treeview", rowheight=want)
        except Exception:        # noqa: BLE001 - 调不到样式就维持默认行高
            pass

    def get(self, entry):
        """条目对应的图标；没有就返回 None。"""
        if not self.enabled or not entry:
            return None
        key = _key_of(entry)
        if key in self._cache:
            return self._cache[key]
        image = None
        data = shell_icons.icon_png(key)
        if data:
            try:
                image = tk.PhotoImage(
                    data=base64.b64encode(data).decode("ascii"), master=self._root)
            except tk.TclError:
                image = None        # 老 Tk 不认 PNG：退化成没有图标
        self._cache[key] = image
        return image

    def count(self):
        """已缓存的图标种类数（诊断/测试用）。"""
        return len(self._cache)


__all__ = ["IconSet", "_key_of"]
