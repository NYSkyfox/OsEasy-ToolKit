# -*- coding: utf-8 -*-
"""生成「OsEasy 配置」页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "screenshot-osconfig.png"))


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


app = ToolKitApp()
try:
    app.nb.select(app.osconfig)
    app.osconfig.v_dir.set(SAMPLE)
    pump(app, 0.5)
    app.osconfig.password.read_pw()   # 让日志里出现一次真实的解密结果
    pump(app, 1.0)
    from PIL import ImageGrab
    ImageGrab.grab().save(OUT)
    print("saved", OUT)
finally:
    app.destroy()