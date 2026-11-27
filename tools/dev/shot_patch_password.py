# -*- coding: utf-8 -*-
"""生成「core.conf 密码」子页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "screenshot-patch-password.png"))

def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def grab(path):
    from PIL import ImageGrab
    ImageGrab.grab().save(path)
    print("saved", path)

app = ToolKitApp()
try:
    app.nb.select(app.patch)
    app.patch.v_dir.set(SAMPLE)
    app.patch.refresh(sync=True)
    pw = app.patch.password
    # 默认路径现在由 ospaths.core_conf_path() 给出（<安装目录>/skin/core.conf）
    pump(app, 0.2)
    app.patch.nb.select(pw)
    pump(app, 0.5)
    pw.read_pw()          # 让日志里出现「passphrase 来源 / 明文密码」两行
    pump(app, 0.8)
    grab(OUT)
finally:
    app.destroy()