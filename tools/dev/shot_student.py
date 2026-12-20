# -*- coding: utf-8 -*-
"""生成「伪学生端」页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-student.png"))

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
    # 首页启动扫描在 Linux 上读不到样本目录；截图前固定示例缓存，避免把构建机信息带进来
    app.home.refresh = lambda *a, **k: None
    from oseasy_toolkit.features.home import status as HOME
    HOME.cache_clear()
    HOME.cache_put("channel", {"path": "skin/core.conf", "indices": [2], "n": 2,
                               "mask": 4, "text": "频道 2（掩码 4）"})
    HOME.cache_put("teachers", {
        "count": 2, "ips": ["10.13.0.57"], "channels": [2], "masks": [4],
        "reason": "ok", "text": "2 台教师机：10.13.0.57，10.13.0.58",
        "at": 1.0, "error": "",
        "items": [{"ip": "10.13.0.57", "channels": [2], "masks": [4]},
                  {"ip": "10.13.0.58", "channels": [2], "masks": [4]}]})
    HOME.cache_put("device", {"ip": "10.13.0.200"})
    # 截图固定用文档里的占位身份：不把构建机的真实 IP/主机名/MAC 带进 README
    app.student.v_ip.set("10.13.0.200")
    app.student.v_user.set("student")
    app.student.v_pc.set("LAB-PC010")
    app.student.v_mac.set("02:00:00:00:00:10")
    app.student.v_rxdir.set(r"C:\Users\student\Desktop\received")   # 别把构建机的绝对路径带进截图
    app.nb.select(app.student)
    app.student.refresh_auto()
    app.globalbar.sync_info()
    pump(app, 0.5)
    grab(OUT)
finally:
    app.destroy()
