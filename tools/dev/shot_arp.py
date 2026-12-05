# -*- coding: utf-8 -*-
"""生成ARP 二层页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "screenshot-arp.png"))

def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def grab(path):
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, path)
    print("saved", path)

app = ToolKitApp()
try:
    app.nb.select(app.arp)
    pump(app, 1.0)
    grab(OUT)
finally:
    app.destroy()