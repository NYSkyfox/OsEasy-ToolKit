# -*- coding: utf-8 -*-
"""生成「OsEasy 配置 ▸ 服务」子页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
WIN_DIR = r"C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system"  # 截图显示的安装目录
OUT = os.environ.get("SHOT_OUT", os.path.join(
    ROOT, "docs", "assets", "images", "screenshot-oseasy-config-service.png"))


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
    oc.nb.select(oc.service)
    # 截图固定展示 Windows 下「运行中」状态，便于看到按钮联动：
    # 启动/创建置灰，停止/重新启动/停止并删除点亮。
    oc.service.refresh({"state": "running", "code": 4, "exists": True,
                        "text": "运行中", "supported": True, "ok": True})
    pump(app, 0.4)
    oc.v_dir.set(WIN_DIR)   # 不把构建机路径印进截图；防抖 400ms，截完即销毁
    pump(app, 0.1)
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT)
finally:
    app.destroy()
