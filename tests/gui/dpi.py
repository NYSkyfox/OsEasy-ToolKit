# -*- coding: utf-8 -*-
"""DPI 感知：非 Windows 不宣称启用，且绝不能偷偷改 scaling。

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
    # ---- DPI：非 Windows 不启用，且绝不能偷偷改 scaling
    from oseasy_toolkit.platform.win import dpi as _dpi
    assert hasattr(app, 'dpi_scaling'), '窗口未记录 dpi_scaling'
    if not _dpi.enabled():
        assert app.dpi_scaling is None, app.dpi_scaling
