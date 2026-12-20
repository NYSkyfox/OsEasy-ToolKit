# -*- coding: utf-8 -*-
"""生成「解锁」页截图（需 DISPLAY / xvfb-run）。只拉界面，不打开设备、不发 IOCTL。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

OUT = os.path.join(ROOT, "docs", "assets", "images", "screenshot-unlock.png")

app = ToolKitApp()
app.update()
app.nb.select(app.unlock)
app.update()

tab = app.unlock
tab.v_interval.set("400")
tab.log.log("说明：截图在 Linux 下生成，键盘解锁只在 Windows 上真正下发 IOCTL；"
            "设备探测那条「非 Windows 平台」是生成环境导致的。", "dim")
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
