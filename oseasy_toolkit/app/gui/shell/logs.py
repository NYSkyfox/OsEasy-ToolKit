# -*- coding: utf-8 -*-
"""文件 → 保存全部日志：把每个页面的日志收成一份 zip（一页一个 .log）。

各页挂日志面板的属性名历史上不统一（log / panel / pane / agent_panel，还有 pane.log
这种嵌套写法），统一在这里探测，不再散落到菜单里。zip 的命名、索引与写入在
oseasy_toolkit/reporting/logbundle.py（纯逻辑，能单测）；本模块只做界面那半。
"""
from __future__ import annotations

import os
from tkinter import filedialog, messagebox

from oseasy_toolkit.app.gui.constants import TAB_SPECS
from oseasy_toolkit.app.gui.shell import diagnose
from oseasy_toolkit.app.gui.shell.statusbar import set_status
from oseasy_toolkit.reporting import logbundle
from oseasy_toolkit.version import __version__

__all__ = ['LOG_ATTRS', 'panel_of', 'collect', 'describe', 'save_all_logs']

#: 页面自己挂日志面板的属性名（顺序即优先级）
LOG_ATTRS = ('log', 'panel', 'pane', 'agent_panel')
#: 面板可能被包一层的属性名（mpc 页是 pane.log，Agent 页是 agent_panel.log）
_HOLDERS = ('pane', 'agent_panel')


def panel_of(page):
    """找某个页面的日志面板（有 dump() 的那个对象）；找不到返回 None。"""
    if page is None:
        return None
    for attr in LOG_ATTRS:
        obj = getattr(page, attr, None)
        if obj is not None and hasattr(obj, 'dump'):
            return obj
    for attr in _HOLDERS:
        holder = getattr(page, attr, None)
        inner = getattr(holder, 'log', None) if holder is not None else None
        if inner is not None and hasattr(inner, 'dump'):
            return inner
    return None


def collect(app):
    """按页签顺序收集 [(标题, 正文)]。

    没有日志面板、面板抛异常、正文为空，都只是给一段空串 —— 页面仍然留在列表里，
    这样 index.txt 能写出「这页是空的」，而不是让人以为漏收了。
    """
    items = []
    # 页签是按需建的：没建过的页只要一条空正文，不要为了收日志把它们全建一遍
    probe = getattr(app, "built_page", None)
    for attr, _cls, title in TAB_SPECS:
        panel = panel_of(probe(attr) if callable(probe) else getattr(app, attr, None))
        text = ''
        if panel is not None:
            try:
                text = panel.dump() or ''
            except Exception:            # noqa: BLE001 - 单页坏了不该毁掉整包
                text = ''
        items.append((title, text))
    return items


def describe(items):
    """一句话概括：几页、其中几页有内容。"""
    filled = sum(1 for _title, text in items if (text or '').strip())
    return '%d 页，其中 %d 页有内容' % (len(items), filled)


def save_all_logs(app):
    """弹保存框 → 把所有页日志写成 zip。返回路径；取消或没内容返回 None。"""
    items = collect(app)
    if not any((text or '').strip() for _title, text in items):
        messagebox.showinfo('保存全部日志', '所有页面的日志都是空的，没有什么可保存。',
                            parent=app)
        return None
    here = diagnose.ensure_log_dir()
    path = filedialog.asksaveasfilename(
        parent=app, title='保存全部日志',
        initialfile=logbundle.bundle_name(),
        initialdir=here or os.getcwd(),
        defaultextension='.zip',
        filetypes=[('ZIP 压缩包', '*.zip'), ('所有文件', '*.*')])
    if not path:
        return None
    try:
        result = logbundle.build_zip(path, items, version=__version__)
    except OSError as exc:                # noqa: BLE001 - 写不进去要说清
        messagebox.showerror('保存全部日志', '写入失败：%s' % exc, parent=app)
        return None
    set_status(app, '全部日志已保存：%s（%d 页）' % (path, len(result['entries'])))
    return path
