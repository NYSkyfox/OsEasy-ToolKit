# -*- coding: utf-8 -*-
"""生成「OsEasy 配置」页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
WIN_DIR = r"C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system"   # 截图里显示的安装目录（文档默认值），不暴露本机构建路径
OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-oseasy-config.png"))


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


app = ToolKitApp()
try:
    app.nb.select(app.environment)
    env = app.environment
    env.tabs.select(env.osconfig)
    oc = env.osconfig
    oc.v_dir.set(SAMPLE)
    pump(app, 0.5)
    oc.core.password.load(silent=False)   # 强制刷一次并让日志可见
    pump(app, 1.0)
    oc.v_dir.set(WIN_DIR)   # 同上：显示文档用的安装目录
    pump(app, 0.3)
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT)
finally:
    app.destroy()
