# -*- coding: utf-8 -*-
"""生成 ARP 页「双向（上下行都断）」场景截图（需 DISPLAY / xvfb-run）。

为什么单独一张：场景切换是本页最容易被忽略的能力 —— 选中不同场景，
页面上要填的东西和下方「会发生什么」都会变。主截图（默认 gateway）看不出这一点。
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

OUT = os.environ.get("SHOT_OUT",
                     os.path.join(ROOT, "docs", "assets", "images", "screenshot-arp-both.png"))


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
    pump(app, 0.8)
    tab = app.arp
    tab.target._merge([{"ip": "10.13.0.57", "mac": "02:00:4C:4F:4F:51"},
                       {"ip": "10.13.0.58", "mac": "02:00:4C:4F:4F:52"}])
    tab.scene.v_scene.set("both")
    tab.scene._changed()
    pump(app, 0.4)
    grab(OUT)
finally:
    app.destroy()
