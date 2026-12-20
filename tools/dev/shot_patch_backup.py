# -*- coding: utf-8 -*-
"""生成「备份管理」子页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
WIN_DIR = r"C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system"  # 截图显示的安装目录

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-patch-backup.png"))

def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def grab(path):
    app.patch.v_dir.set(WIN_DIR)   # 不把构建机路径印进截图
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, path)
    print("saved", path)

import shutil
import tempfile

app = ToolKitApp()
# 固定演示路径（随机 tmp 名出现在 README 里既难看也不好讲）
tmp = "/tmp/oseasy-demo"
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp)
try:
    work = os.path.join(tmp, "os-easy")
    # 拷一份样例目录再造假 .bak：README 图里要看到「有备份可回滚」的真实表格
    shutil.copytree(SAMPLE, work)
    for name in ("MultiClient.exe", "Teacher.exe", "Student.exe", "MainLogic.dll"):
        src = os.path.join(work, name)
        if os.path.isfile(src):
            shutil.copy2(src, src + ".bak")
    app.nb.select(app.patch)
    app.patch.v_dir.set(work)
    app.patch.refresh(sync=True)
    app.patch.nb.select(app.patch.backup)
    pump(app, 0.8)
    rows = app.patch.bak_tree.get_children()
    if rows:
        app.patch.bak_tree.selection_set(rows[0])
        app.patch.bak_tree.focus(rows[0])
    pump(app, 0.8)
    grab(OUT)
finally:
    app.destroy()
    shutil.rmtree(tmp, ignore_errors=True)