# -*- coding: utf-8 -*-
"""GUI 冒烟场景的公共底座：路径引导、轮询泵、样例目录。"""
from __future__ import annotations

import os as _os
import sys as _sys
import time

_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(
    _os.path.abspath(__file__))))
for _path in (_os.path.join(_ROOT, "tests"), _ROOT):
    if _path not in _sys.path:
        _sys.path.insert(0, _path)

# 扫描缓存隔离：避免读到开发机上已有的缓存而影响断言
_os.environ.setdefault("OSEASY_CACHE_DIR", "/tmp/oseasy_gui_cache_shared")

ROOT = _ROOT
SAMPLE = _os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def pump_until(app, pred, timeout=6.0, step=0.05):
    """轮询等后台任务回主线程：补丁体检已改成后台线程，固定 sleep 在慢盘上会抖。"""
    end = time.time() + timeout
    while time.time() < end:
        app.update()
        if pred():
            return True
        time.sleep(step)
    app.update()
    return pred()


# --------------------------------------------------------------------------
# 右键菜单（PopupMenu 门面）的公共取法：basics 与 other 两个场景都要用
# --------------------------------------------------------------------------
def _tkmenu(ctx):
    """取到底层 tk.Menu。

    重构后 ContextMenu.menu 是 PopupMenu 门面：Windows 走系统原生菜单
    （不受 Tk 管理），其它平台才持有一个 tk.Menu（_tk_menu）。
    Xvfb 下走的是后者，断言照旧看这个对象。
    """
    return getattr(getattr(ctx, "menu", None), "_tk_menu", None) or ctx.menu


def _labels_of(menu):
    return [menu.entrycget(_i, "label")
            for _i in range(menu.index("end") + 1)
            if menu.type(_i) == "command"]


def _idx_of(menu, label):
    for _i in range(menu.index("end") + 1):
        if menu.type(_i) == "command" and menu.entrycget(_i, "label") == label:
            return _i
    return -1


__all__ = ["ROOT", "SAMPLE", "pump", "pump_until",
           "_tkmenu", "_labels_of", "_idx_of"]