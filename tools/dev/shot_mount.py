#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""截图：挂载页（三方案选择 + 参数 + 日志）。"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.config import paths


def main():
    paths.NO_DPI_ENV in os.environ or os.environ.setdefault("OSEASY_NO_DPI", "1")
    app = ToolKitApp()
    try:
        app.nb.select(app.mount)
        tab = app.mount
        tab.v_target.set("10.13.0.57")
        tab.v_target_pick.set("10.13.0.57（8080/4444）")
        tab.v_method.set("admin_share")
        tab._method_changed()
        tab.log("挂载页：先选方案，再从在线目标下拉里选目标机与盘符；"
                "方案 2/3 使用所选目标的 Agent", "info")
        tab.log("方案 1（管理员共享）：被控机零改动，只需要 445 与管理员口令", "info")
        app.update()
        for _ in range(20):
            app.update()
        print("mount page ready")
        from PIL import ImageGrab
        from shot_util import grab
        out = os.path.join(ROOT, "docs", "assets", "images", "screenshot-mount.png")
        grab(app, out)
        print("saved", out)
    finally:
        app.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())

