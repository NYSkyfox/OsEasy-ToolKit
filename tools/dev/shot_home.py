#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""截图：首页（本机 / OsEasy / 运行状态 / 教师机 / 工具箱）。"""
from __future__ import annotations

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.config import paths

#: 截图用样本安装目录：Linux 上没有 C:\Program Files，不指样本的话版本/频道是空的
SAMPLE = os.environ.get("OSESAMPLE",
                        "/opt/dockers/ghidra/ghidra/samples/os-easy")


def main():
    os.environ.setdefault("OSEASY_NO_DPI", "1")
    app = ToolKitApp()
    try:
        app.nb.select(app.home)
        tab = app.home
        tab.set_install_dir(SAMPLE)
        # 1.43.0 起首页启动即扫教师机（最长 3 秒），截图要等它落定，否则拍到「读取中…」
        for _ in range(400):
            app.update()
            time.sleep(0.02)
            if tab.lbl_state.cget("text") == "完成" and \
                    tab._labels[("teacher", "count")].cget("text") not in ("", "读取中…"):
                break
        print("home page ready（%s）" % tab.lbl_state.cget("text"))
        from PIL import ImageGrab  # noqa: F401  （shot_util.grab 内部用）
        from shot_util import grab
        out = os.path.join(ROOT, "docs", "assets", "images", "screenshot-home.png")
        grab(app, out)
        print("saved", out)
    finally:
        app.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
