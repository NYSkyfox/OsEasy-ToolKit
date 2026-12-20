# -*- coding: utf-8 -*-
"""生成「内存 patch」子页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
WIN_DIR = r"C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system"   # 截图里显示的安装目录（文档默认值），不暴露本机构建路径
OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-patch-memory.png"))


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
    app.patch.nb.select(app.patch.memory)      # 默认就是这一页，显式选一次更稳
    pump(app, 0.8)
    rows = app.patch.mem_tree.get_children()
    if len(rows) > 1:
        app.patch.mem_tree.selection_set(rows[1])   # ⑦ 连接数：两个写入点，详情最有料
        app.patch.mem_tree.focus(rows[1])
    pump(app, 0.8)
    app.patch.v_dir.set(WIN_DIR)   # 同上：不把构建机路径印进截图
    pump(app, 0.3)
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT)
finally:
    app.destroy()