# -*- coding: utf-8 -*-
"""悬停说明：全控件覆盖、页签说明、指针移开后的还原。

从 tests/gui_smoke.py 拆出（1.28.2）：原来 19 个场景挤在一个 1690 行的 main() 里，
且共享一整套局部变量。按「连续的一段」拆开之后，单文件只装一个页面的断言；
顺序由 tests/gui_smoke.py 的 SCENES 决定，与拆分前完全一致。
"""
from __future__ import annotations

from __future__ import annotations
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from tkinter import filedialog
from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.features.proto9003 import student as S

from gui._util import ROOT, SAMPLE, pump, pump_until  # noqa: F401

def run(app):
    """见模块说明。"""
    # ---- 悬停说明（tooltip → 底部提示条）：全控件覆盖 + 页签 + 还原 ----
    from oseasy_toolkit.app.gui.shell import hints as _hints
    from oseasy_toolkit.config import limits as _limits
    from oseasy_toolkit.config import tooltips as _tips
    from oseasy_toolkit.config import ui as _ui

    # ① 状态栏三件套：事件消息、悬停说明、实际显示文本
    # 注意：xvfb 里指针默认停在窗口左上角，可能已经压在某个控件上并写入了说明，
    # 所以这里只断言「显示的是 hint（有就优先）或 status」，不假定 hint 为空。
    assert app.status.get(), "状态栏要有常驻文案"
    assert app.bar_text.get() == (app.hint.get() or app.status.get()), app.bar_text.get()
    # 底栏必须真的可见：pack 顺序写错时它会缩成 1x1（1.22.x 之前就是这样，界面上
    # 一直没显示过状态栏，而所有断言都只读变量、看不出来）
    assert app.hint_label.winfo_ismapped(), "状态栏没有显示出来（pack 顺序？）"
    assert app.hint_label.winfo_height() >= 10, app.hint_label.winfo_geometry()
    assert app.hint_label.winfo_width() > 200, app.hint_label.winfo_geometry()

    # ② 全控件覆盖：每个交互控件都必须能查到一句说明（0 遗漏）
    _inter = ("TButton", "TCheckbutton", "TRadiobutton", "TEntry", "TCombobox",
              "TSpinbox", "Treeview", "Listbox", "Text", "TNotebook",
              "TProgressbar", "TScale")
    _missing = []

    def _sweep(widget):
        for child in widget.winfo_children():
            if child.winfo_class() == "Toplevel":
                continue
            if child.winfo_class() in _inter:
                if not _hints.describe(app, child):
                    _missing.append("%s/%s/%s" % (
                        _hints.page_key(app, child) or "-",
                        child.winfo_class(),
                        _hints._text_of(child) or _hints.row_label(child) or "?"))
            _sweep(child)

    for _name in ("environment", "teacher", "student", "mmpc", "liss", "arp", "patch",
                  "oseasy_config", "capture", "advanced", "unlock", "other"):
        _sweep(getattr(app, _name))
    assert not _missing, "有控件没有悬停说明: %s" % _missing[:8]

    # ③ 悬停实测：Enter 之后提示条显示「提示：…」，就是表里那一句
    def _find(root, cls, text):
        for child in root.winfo_children():
            if child.winfo_class() == cls and _hints._text_of(child) == text:
                return child
            hit = _find(child, cls, text)
            if hit is not None:
                return hit
        return None

    # 教师页此时未选中：隐藏页里的控件收不到 event_generate，先切过去
    app.nb.select(app.teacher)
    pump(app, 0.2)
    btn = _find(app.teacher, "TButton", "启动")
    if btn is None:
        btn = _find(app.teacher, "Label", "启动")   # 主题自绘按钮
    assert btn is not None, "找不到伪教师端页的「启动」按钮"
    btn.event_generate("<Enter>")
    app.update()
    assert app.hint.get() == _ui.HINT_PREFIX + _tips.HINTS["teacher"]["启动"], app.hint.get()
    assert app.bar_text.get() == app.hint.get(), "提示条要显示悬停说明而不是常驻文案"
    # 事件消息不被覆盖：移开鼠标后回到原消息
    before = app.status.get()
    btn.event_generate("<Leave>")
    pump(app, _limits.HINT_RESTORE_MS / 1000.0 + 0.6)
    assert app.hint.get() == "", app.hint.get()
    assert app.bar_text.get() == before, app.bar_text.get()

    # ④ 页签悬停：外层与内层各自有说明
    app.nb.event_generate("<Enter>")
    app.update()
    app.nb.event_generate("<Motion>", x=30, y=12)
    app.update()
    first_tab = app.nb.tab(app.nb.index("@30,12"), "text")
    assert app.hint.get() == _ui.HINT_PREFIX + _tips.TABS[first_tab], (
        first_tab, app.hint.get())
    app.nb.select(app.mmpc)
    pump(app, 0.2)
    # 1.29.1：9030 页不再有内层 notebook —— Agent 拆成了独立的「远程控制」一级页。
    # 内层悬停这一项改成：一级页签里有「远程控制」，且它有悬停说明。
    _titles = [app.nb.tab(i, "text") for i in range(len(app.nb.tabs()))]
    assert "远程控制" in _titles, _titles
    assert "9030 命令" in _titles, _titles
    assert "9030 命令/Agent" not in _titles, _titles
    assert _tips.TABS.get("远程控制"), "远程控制页缺少悬停说明"

    # ⑤ Tk 自建控件没有 Python 包装对象：下拉列表窗（ttk::combobox::PopdownWindow）、
    #    tk_messageBox 的对话框等在事件里 event.widget 是 Tk 路径**字符串**。
    #    真机上鼠标划过下拉列表会每划一次刷一条 AttributeError traceback。
    class _FakeEvent(object):
        def __init__(self, widget):
            self.widget = widget

    for _weird in (".ttk::combobox::PopdownWindow", ".__tk__messagebox", None, 123):
        app.hint_bar._on_enter(_FakeEvent(_weird))
        app.hint_bar._on_leave(_FakeEvent(_weird))
        app.hint_bar._on_destroy(_FakeEvent(_weird))
        app.hint_bar._on_notebook_motion(_FakeEvent(_weird))
    app.update()
    assert _hints._widget_of(_FakeEvent(".pop")) is None
    assert _hints._widget_of(_FakeEvent(btn)) is btn
