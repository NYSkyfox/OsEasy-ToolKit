# -*- coding: utf-8 -*-
"""生成「高级」页截图（需 DISPLAY / xvfb-run）。只做预览，不连接任何目标。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

OUT = os.path.join(ROOT, "docs", "assets", "images", "screenshot-advanced.png")

app = ToolKitApp()
app.update()
app.nb.select(app.advanced)
app.update()

tab = app.advanced
tab.picker.set_ip("192.168.1.200")
tab.picker.set_status("已自动填写：192.168.1.200（本机频道 2）", "#1e7b34")
tab.v_port.set("9003")
tab.preview()
tab.log.log("目标 IP 也可以直接手填；顶部刷新教师机列表后会自动更新。", "info")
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
