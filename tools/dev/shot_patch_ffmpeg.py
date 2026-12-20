# -*- coding: utf-8 -*-
"""生成「ffmpeg 补丁」子页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
WIN_DIR = r"C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system"
OUT = os.environ.get("SHOT_OUT",
                    os.path.join(ROOT, "docs", "assets", "images", "screenshot-patch-ffmpeg.png"))


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


app = ToolKitApp()
try:
    app.nb.select(app.patch)
    app.patch.v_dir.set(SAMPLE)
    app.patch.refresh(sync=True)
    # 「ffmpeg 补丁」是补丁页最后加的子页签，显式选一次（顺带同步输入/输出路径）
    app.patch.ffmpeg_sdl.sync_paths()
    app.patch.nb.select(app.patch.ffmpeg_sdl)
    pump(app, 0.5)
    app.patch.ffmpeg_sdl.dry()     # 让日志里出现一次真实的站点校验结果
    pump(app, 2.0)
    app.patch.v_dir.set(WIN_DIR)   # 不把构建机路径印进截图
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT)
finally:
    app.destroy()
