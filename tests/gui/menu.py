# -*- coding: utf-8 -*-
"""菜单栏与快捷键：文件/帮助两组、级联下标、条目与快捷键都要真的挂上。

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
    # ---- 菜单栏：文件/帮助两组，条目与快捷键都要真的挂上
    _bar = getattr(app, 'menubar', None)
    assert _bar is not None, "菜单栏未装配"
    def _cascade_indexes(menu):
        found = []
        for _index in range(menu.index('end') + 1):
            if menu.type(_index) == 'cascade':
                found.append(_index)
        return found

    # 菜单栏自身不能有 tearoff 虚线项
    assert _bar.type(0) == 'cascade', _bar.type(0)
    _cascades = [_bar.entrycget(_index, 'label')
                 for _index in _cascade_indexes(_bar)]
    assert _cascades == ['文件', '帮助'], _cascades
    _file_menu = app.nametowidget(_bar.entrycget(0, 'menu'))
    _help_menu = app.nametowidget(_bar.entrycget(1, 'menu'))
    assert _file_menu.type(0) == 'command', '子菜单不该有 tearoff 项'
    assert _help_menu.type(0) == 'command', '子菜单不该有 tearoff 项'
    _file_labels = []
    for _index in range(_file_menu.index('end') + 1):
        try:
            _file_labels.append(_file_menu.entrycget(_index, 'label'))
        except Exception:
            _file_labels.append('---')
    assert _file_labels[:2] == ['保存当前页日志', '打开日志目录'], _file_labels
    assert _file_labels[-1] == '退出', _file_labels
    # 1.28.10：提权收进二级菜单——一级菜单里只有一个「尝试提权」
    from oseasy_toolkit.app.gui.shell import menu as _emenu
    assert _file_labels[2] == _emenu.ELEV_MENU_LABEL == '尝试提权', _file_labels
    assert _file_menu.type(2) == 'cascade', _file_menu.type(2)
    _elev_menu = app.nametowidget(_file_menu.entrycget(2, 'menu'))
    _elev_count = _elev_menu.index('end') + 1
    _elev_labels = [_elev_menu.entrycget(_i, 'label') for _i in range(_elev_count)]
    # 两种权限，顺序 = 从低到高（SYSTEM 在前，TrustedInstaller 在后）
    assert _elev_labels == ['以 SYSTEM 重启', '以 TrustedInstaller 重启'], _elev_labels
    assert [_elev_menu.type(_i) for _i in range(_elev_count)] == ['command', 'command'], \
        '二级菜单不该有 tearoff 项或分隔线'
    _help_labels = []
    for _index in range(_help_menu.index('end') + 1):
        try:
            _help_labels.append(_help_menu.entrycget(_index, 'label'))
        except Exception:
            _help_labels.append('---')
    assert _help_labels[0] == '快捷键一览', _help_labels
    assert '诊断信息（可复制）' in _help_labels, _help_labels
    assert _help_labels[-1] == '关于', _help_labels
    # 快捷键真的绑在窗口上（绑不上这里会抛）
    assert app.bind('<Control-s>'), 'Ctrl+S 未绑定'
    assert app.bind('<Control-q>'), 'Ctrl+Q 未绑定'
    assert app.bind('<F5>'), 'F5 未绑定'
    # F5 在没有 refresh() 的页上要给提示而不是崩
    from oseasy_toolkit.app.gui.shell import menu as _menu
    assert _menu.refresh_current(app) in (True, False)
    assert app.status.get()
