# -*- coding: utf-8 -*-
"""生成9003 学生页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "screenshot-student.png"))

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
    # 截图固定用文档里的占位身份：不把构建机的真实 IP/主机名/MAC 带进 README
    app.student.v_ip.set("10.13.0.200")
    app.student.v_user.set("student")
    app.student.v_pc.set("LAB-PC010")
    app.student.v_mac.set("02:00:00:00:00:10")
    app.student.v_rxdir.set(r"C:\Users\student\Desktop\received")   # 别把构建机的绝对路径带进截图
    app.nb.select(app.student)
    pump(app, 1.0)
    grab(OUT)
finally:
    app.destroy()