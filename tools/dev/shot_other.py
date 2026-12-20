# -*- coding: utf-8 -*-
"""生成「其他」页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

OUT = os.path.join(ROOT, "docs", "assets", "images", "screenshot-other.png")

app = ToolKitApp()
app.update()
app.nb.select(app.other)
app.update()

tab = app.other
# 没有真实网卡（Linux）时直接给个名字，演示用
tab.v_adapter.set("以太网")
tab.v_base.set("192.168.1")
tab.v_seat.set("23")
tab._apply_seat()
tab._preview()
for _ in range(20):
    app.update()
    time.sleep(0.05)

try:
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT)
except Exception as exc:
    print("screenshot failed:", exc)
finally:
    app.destroy()
