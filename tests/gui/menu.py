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
    # 1.28.11：Ctrl+S 从「存当前页」改成「一次性打包全部页日志」
    assert _file_labels[:2] == ['保存全部日志', '打开日志目录'], _file_labels
    assert _file_labels[-1] == '退出', _file_labels
    # 1.28.10：提权收进二级菜单——一级菜单里只有一个「尝试提权」
    from oseasy_toolkit.app.gui.shell import menu as _emenu
    assert _file_labels[2] == _emenu.ELEV_MENU_LABEL == '尝试提权', _file_labels
    assert _file_menu.type(2) == 'cascade', _file_menu.type(2)
    _elev_menu = app.nametowidget(_file_menu.entrycget(2, 'menu'))
    _elev_count = _elev_menu.index('end') + 1
    _elev_labels = [_elev_menu.entrycget(_i, 'label') for _i in range(_elev_count)]
    # 三种权限，顺序 = 从低到高（管理员 FodHelper → SYSTEM → TrustedInstaller）
    assert _elev_labels == ['自动提取管理员权限（FodHelper）', '以 SYSTEM 重启',
                            '以 TrustedInstaller 重启'], _elev_labels
    assert [_elev_menu.type(_i) for _i in range(_elev_count)] == ['command'] * 3, \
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
    # ---- 1.28.11：保存全部日志——zip 真写出来，再解回去核对
    import tempfile as _tempfile
    import zipfile as _zipfile
    from oseasy_toolkit.app.gui.constants import TAB_SPECS
    from oseasy_toolkit.app.gui.shell import logs as _logs
    from oseasy_toolkit.reporting import logbundle as _lb

    # 收集必须走完所有页签、顺序与 TAB_SPECS 一致（内容随运行状态变，只看条数与顺序）
    _real = _logs.collect(app)
    assert [t for t, _x in _real] == [spec[2] for spec in TAB_SPECS], _real
    # 端到端：对话框换成固定路径，内容固定两份 + 一份空的
    _fake = [(_real[0][0], 'page one marker' + chr(10)), (_real[1][0], ''),
             ('抓包', 'x')]
    _orig_collect, _orig_dialog = _logs.collect, filedialog.asksaveasfilename
    _target = os.path.join(_tempfile.mkdtemp(prefix='oe_all_logs_'), 'all.zip')
    _logs.collect = lambda _app=None: list(_fake)
    filedialog.asksaveasfilename = lambda **kw: _target
    try:
        _saved = _logs.save_all_logs(app)
    finally:
        _logs.collect, filedialog.asksaveasfilename = _orig_collect, _orig_dialog
    assert _saved == _target, _saved
    assert '全部日志已保存' in app.status.get(), app.status.get()
    with _zipfile.ZipFile(_target) as _bundle:
        _names = _bundle.namelist()
        assert _names == ['01_%s.log' % _lb.safe_title(_fake[0][0]), '02_抓包.log',
                          _lb.INDEX_NAME], _names
        assert 'marker' in _bundle.read(_names[0]).decode('utf-8')
        _index = _bundle.read(_lb.INDEX_NAME).decode('utf-8')
        assert '（空，未写入）' in _index and _fake[1][0] in _index, _index
    assert app.bind('<F5>'), 'F5 未绑定'
    # F5 在没有 refresh() 的页上要给提示而不是崩
    from oseasy_toolkit.app.gui.shell import menu as _menu
    assert _menu.refresh_current(app) in (True, False)
    assert app.status.get()
