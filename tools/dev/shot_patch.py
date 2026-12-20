# -*- coding: utf-8 -*-
"""生成补丁页截图（需 DISPLAY / xvfb-run）：体检表 + 详情 + 工具页。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
WIN_DIR = r"C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system"   # 截图里显示的安装目录（文档默认值），不暴露本机构建路径
OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-patch.png"))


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
    # 子页 Notebook 已在顶部；截「文件 patch」这一页（表格 + 详情 + 动作栏最完整）
    app.patch.nb.select(app.patch.files_frame)
    pump(app, 1.0)
    rows = app.patch.tree.get_children()
    if rows:
        app.patch._toggle_key(rows[0])
        app.patch.tree.selection_set(rows[0])
        pump(app, 0.6)
    app.patch.v_dir.set(WIN_DIR)   # 截图显示文档用的安装目录，不出现构建机的样本路径
    pump(app, 0.3)
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT)
finally:
    app.destroy()