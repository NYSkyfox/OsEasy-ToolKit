# -*- coding: utf-8 -*-
"""解锁页：顶部执行区、十个动作分四组、不可用置灰、循环执行。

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
    # ---- 「解锁」页：顶部执行区 + 十个动作分四组 + 不可用置灰 + 循环 -
    from oseasy_toolkit.domain import unlock_plan as _UP

    _ul = getattr(app, "unlock", None)
    assert _ul is not None, "缺少「解锁」页"
    _titles = [app.nb.tab(t, "text") for t in app.nb.tabs()]
    assert "解锁" in _titles, _titles
    # 每个动作一行勾选框 + 一枚状态标记
    assert len(_ul.vars) == len(_UP.ACTION_KEYS) == 10, sorted(_ul.vars)
    assert set(_ul.vars) == set(_UP.ACTION_KEYS), sorted(set(_ul.vars) ^ set(_UP.ACTION_KEYS))
    assert set(_ul.marks) == set(_UP.ACTION_KEYS), sorted(set(_ul.marks))
    assert set(_ul.checks) == set(_UP.ACTION_KEYS), sorted(set(_ul.checks))
    # 默认勾选与注册表一致（页面不能自己另定一套）
    _defaults = set(_UP.default_keys())
    for _key in _defaults:
        if _ul.available.get(_key, True):
            assert _ul.vars[_key].get() is True, ("默认项未勾选", _key)
        else:
            assert _ul.vars[_key].get() is False, ("不可用却仍勾选", _key)
    for _key in set(_UP.ACTION_KEYS) - _defaults:
        assert _ul.vars[_key].get() is False, ("非默认项被勾选", _key)
    assert _ul.v_interval.get() == "400", _ul.v_interval.get()
    # 键盘解锁已合并：页面上不再有独立的键盘循环面板与特殊键勾选框
    assert not hasattr(_ul, "v_spec"), "不应再有特殊键掩码勾选框（已并入动作项）"
    assert not hasattr(_ul, "unlocker"), "旧键盘循环对象应已移除"
    # 执行区必须在最上面：执行条的父容器是 left 的第 0 行
    _bar = _ul.btn_sel.master.master
    assert str(_bar.grid_info().get("row")) == "0", ("执行区不在最上面", _bar.grid_info())
    # 补丁页的 USB/网络解锁已搬到本页
    assert not hasattr(app.patch, "unlock"), "补丁页不应再持有 USB/网络解锁子页"
    _ptitles = [app.patch.tools.tab(t, "text") for t in app.patch.tools.tabs()]
    assert "USB/网络解锁" not in _ptitles, _ptitles
    # 周期校验：留空回落 400，非法值当场拦
    _ul.v_interval.set("")
    assert _ul._unlock_options().interval_ms == 400, _ul._unlock_options().interval_ms
    for _bad in ("abc", "10", "999999"):
        _ul.v_interval.set(_bad)
        try:
            _ul._unlock_options()
        except ValueError as _exc:
            assert "周期" in str(_exc), _exc
        else:
            raise AssertionError("非法周期未被拦: %r" % (_bad,))
    _ul.v_interval.set("400")
    assert _ul._unlock_options().interval_ms == 400
    # 状态体检：Linux 上十项里只有两项「随时可用」
    _ul.refresh()
    assert pump_until(app, lambda: _ul._busy is False, timeout=20.0), "状态刷新未收尾"
    assert "可用" in _ul.v_head.get(), _ul.v_head.get()
    assert all(_ul.marks[k].get() in ("可用", "不可用") for k in _ul.marks), \
        {k: v.get() for k, v in _ul.marks.items()}
    assert set(_ul.available) == set(_UP.ACTION_KEYS), sorted(_ul.available)
    # 不可用的项必须被禁用（变灰），可用的项可用
    for _key, _ok in _ul.available.items():
        _state = _ul.checks[_key].state()
        if _ok:
            assert "disabled" not in _state, (_key, _state)
        else:
            assert "disabled" in _state, (_key, _state)
    assert _ul.available["kbd_alias"] is True, "清理别名在非 Windows 上也应可用"
    # 全不选时执行要被拦下并说明原因
    _ul._check_all(False)
    _ul.log.clear()
    _ul.run_selected()
    pump(app, 0.1)
    assert "没有勾选" in _ul.log.dump(), _ul.log.dump()[-300:]
    # 「全选」不能把不可用项也勾上
    _ul._check_all(True)
    for _key, _ok in _ul.available.items():
        if not _ok:
            assert _ul.vars[_key].get() is False, ("不可用项被全选勾上", _key)
    # 勾一个可用动作跑一遍：非 Windows 也只能失败，但不能抛异常、不能卡死
    _ul._check_all(False)
    _ul.vars["kbd_alias"].set(True)
    _ul.log.clear()
    _ul.run_selected()
    assert pump_until(app, lambda: _ul._busy is False, timeout=20.0), "解锁执行未收尾"
    _dump = _ul.log.dump()
    assert "清理残留 Kbd 别名" in _dump, _dump[-300:]
    # 循环：未勾选时不启动；勾选后能起能停
    _ul._check_all(False)
    _ul.log.clear()
    _ul.start()
    pump(app, 0.1)
    assert _ul._running is False, "没有勾选时不应启动循环"
    assert "先勾选" in _ul.log.dump(), _ul.log.dump()[-300:]
    _ul.vars["kbd_alias"].set(True)
    # 间隔给大一点：本机每轮都会失败，50 ms 时 5 轮就自动放弃了
    _ul.v_interval.set("300")
    _ul.start()
    pump(app, 0.2)
    assert _ul.loop is not None, "未创建循环"
    assert _ul._running is True, "循环未进入运行态"
    assert _ul.loop.keys == ["kbd_alias"], _ul.loop.keys
    _ul.stop()
    assert pump_until(app, lambda: _ul._running is False, timeout=20.0), "循环未停下"
    assert "循环" in _ul.log.dump(), _ul.log.dump()[-300:]
    _ul.v_interval.set("400")
