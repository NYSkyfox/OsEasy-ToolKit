# -*- coding: utf-8 -*-
"""生成「OsEasy 配置 ▸ 服务」子页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
OUT = os.environ.get("SHOT_OUT", os.path.join(
    ROOT, "docs", "screenshot-oseasy-config-service.png"))


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


app = ToolKitApp()
try:
    app.nb.select(app.oseasy_config)
    app.oseasy_config.v_dir.set(SAMPLE)
    pump(app, 0.5)
    app.oseasy_config.nb.select(app.oseasy_config.service)
    app.oseasy_config.service.refresh()
    pump(app, 0.8)
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT)
finally:
    app.destroy()
