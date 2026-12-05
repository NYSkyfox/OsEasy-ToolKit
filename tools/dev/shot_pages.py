# -*- coding: utf-8 -*-
"""生成 9003 教师 / 9030 命令 / 8045 LissHelper 三页截图（需 DISPLAY / xvfb-run）。

这三页早期是从别处截的，没有脚本；这里统一成同一套：选中页签 → 选中一条示例命令
（让参数与报文正文有内容）→ 截整个屏幕。不发任何真实报文，不启动任何服务。
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp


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


def select_command(page, type_name):
    """按命令 type 选中一条（同时让表格高亮），页面自己会把参数/正文填好。"""
    try:
        page._select_cmd(type_name)
    except Exception as exc:              # noqa: BLE001 - 截图脚本不该因此中断
        print("select_command(%s) failed: %s" % (type_name, exc))
    tree = getattr(getattr(page, "table", None), "tree", None)
    if tree is not None:
        for iid in tree.get_children():
            if str(tree.item(iid, "values")[0]) == type_name:
                tree.selection_set(iid)
                tree.focus(iid)
                break


app = ToolKitApp()
try:
    # ---- 9003 教师：只拉界面（未启动状态）
    app.nb.select(app.teacher)
    pump(app, 0.8)
    grab(os.path.join(ROOT, "docs", "screenshot-teacher.png"))

    # ---- 9030 命令：选 daemon
    app.nb.select(app.mmpc)
    pane = app.mmpc
    if hasattr(app.mmpc, "nb") and hasattr(app.mmpc, "cmd_tab"):
        app.mmpc.nb.select(app.mmpc.cmd_tab)
        pane = app.mmpc.pane
    pump(app, 0.5)
    select_command(pane, "daemon")
    pump(app, 0.8)
    grab(os.path.join(ROOT, "docs", "screenshot-9030.png"))

    # ---- 8045：选 support-use-device-control（报文正文最长，能体现实质）
    app.nb.select(app.liss)
    pump(app, 0.5)
    select_command(app.liss, "support-use-device-control")
    pump(app, 0.8)
    grab(os.path.join(ROOT, "docs", "screenshot-8045.png"))
finally:
    app.destroy()