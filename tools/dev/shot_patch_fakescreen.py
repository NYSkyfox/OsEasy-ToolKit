# -*- coding: utf-8 -*-
"""生成「假截图」子页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "screenshot-patch-fakescreen.png"))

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

import tempfile

app = ToolKitApp()
tmp = "/tmp/oseasy-demo"
os.makedirs(tmp, exist_ok=True)
try:
    from PIL import Image
    bmp = os.path.join(tmp, "fake-screen.bmp")
    img = Image.new("RGB", (320, 200), (32, 96, 168))
    img.save(bmp)
    app.nb.select(app.patch)
    app.patch.v_dir.set(SAMPLE)
    app.patch.refresh(sync=True)
    app.patch.fake_screen.v_bmp.set(bmp)
    app.patch.nb.select(app.patch.fake_screen)
    pump(app, 1.0)
    grab(OUT)
finally:
    app.destroy()
    import shutil as _sh
    _sh.rmtree(tmp, ignore_errors=True)