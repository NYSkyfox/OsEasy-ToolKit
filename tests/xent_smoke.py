# -*- coding: utf-8 -*-
"""xenthon 前端无头冒烟：用假 xenthon 模块构建全部页面与基本事件。

不启动窗口、不依赖 Windows：CI（Linux/Windows）都能跑，用来防止页面注册、
AppState 字段、事件分派或控件关键字在后续改动中回归。
"""
from __future__ import annotations

import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _install_fake():
    module = types.ModuleType("xenthon")

    class NavKind:
        ITEM = "item"

    class NavPaneMode:
        LEFT = "left"

    class NavTitleBar:
        TALL = "tall"

    class Theme:
        SYSTEM = "system"

    class Backdrop:
        MICA = "mica"

    module.NavKind = NavKind
    module.NavPaneMode = NavPaneMode
    module.NavTitleBar = NavTitleBar
    module.Theme = Theme
    module.Backdrop = Backdrop

    def __getattr__(name):
        def fn(*args, **kwargs):
            return {name: (args, kwargs)}
        return fn

    module.__getattr__ = __getattr__
    module.post = lambda msg: True
    module.run = lambda *args, **kwargs: 0
    return module


def run():
    sys.modules["xenthon"] = _install_fake()
    from oseasy_toolkit.app.gui_xent import app as A  # noqa: E402
    import main as ENTRY  # noqa: E402

    assert len(A.MIGRATED_PAGES) == 15, len(A.MIGRATED_PAGES)
    for index in range(15):
        state = A.build_state(index)
        assert state.page == index, (index, state.page)
        view = A.view(state)
        assert view is not None, index

    # 导航事件逐个切页，不能产生 notice（异常会被 update 捕获成提示）
    for index in range(15):
        state = A.update(A.build_state(0), ("nav", index))
        assert state.page == index, (index, state.page)
        assert not state.notice, (index, state.notice)

    # 每个新页面的字段事件都要落到对应状态字段
    state = A.update(A.build_state(2), ("student", "seat", "7"))
    assert state.student.seat == "7", state.student.seat
    state = A.update(A.build_state(3), ("teacher", "listen", "0.0.0.0:9003"))
    assert state.teacher.listen == "0.0.0.0:9003"
    state = A.update(A.build_state(5), ("remote", "mode", 1))
    assert state.remote.mode == 1
    state = A.update(A.build_state(7), ("arp", "scenario", 2))
    assert state.arp.scenario == 2
    state = A.update(A.build_state(8), ("patch", "select_solution", "max_connect", True))
    assert "max_connect" in state.patch.selected_solutions
    state = A.update(A.build_state(9), ("voi", "tab", 1))
    assert state.voi.subtab == 1
    state = A.update(A.build_state(10), ("capture", "mode", 1))
    assert state.capture.mode == 1
    state = A.update(A.build_state(13), ("mount", "method", 2))
    assert state.mount.method == 2
    state = A.update(A.build_state(14), ("other", "subtab", 1))
    assert state.other.subtab == 1

    # 默认入口必须是 xenthon；显式 tk 才回退旧界面
    old = os.environ.pop("OSEASY_GUI_BACKEND", None)
    try:
        assert ENTRY._wants_xent() is True
        os.environ["OSEASY_GUI_BACKEND"] = "tk"
        assert ENTRY._wants_xent() is False
    finally:
        os.environ.pop("OSEASY_GUI_BACKEND", None)
        if old is not None:
            os.environ["OSEASY_GUI_BACKEND"] = old
    print("xent smoke OK: 15 pages")
    return 0


if __name__ == "__main__":
    sys.exit(run())
