# -*- coding: utf-8 -*-
"""生成「伪学生端」页与二级弹窗截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time
import tkinter as tk

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.core import ospaths as OSPATHS

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")
IMAGES = os.path.join(ROOT, "docs", "assets", "images")


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def grab(path):
    from shot_util import grab as _grab
    _grab(app, path)
    print("saved", path)


def shot(app, name):
    pump(app, 0.45)
    grab(os.path.join(IMAGES, name))


def dialog_shot(app, name, opener):
    dlg = opener()
    shot(app, name)
    try:
        dlg.destroy()
    except Exception:
        pass
    pump(app, 0.05)


class _DemoClient(object):
    """截图用假客户端：只提供排行榜/学生信息数据，不发任何报文。"""

    def __init__(self):
        self.profile = {"name": "王小明", "curflowernum": 3,
                        "totalflowernum": 8}
        self.ranking = ("1. 王小明  红花 8\n"
                        "2. 李小红  红花 6\n"
                        "3. 张小刚  红花 5")


app = ToolKitApp()
try:
    if os.path.isdir(os.path.join(SAMPLE, "skin")):
        OSPATHS.remember_install_dir(SAMPLE, "截图样本")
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
    # 截图展示一组代表性状态（不建立真实连接）
    stu = app.student
    stu._handle_profile({"name": "王小明", "curflowernum": 3, "totalflowernum": 8})
    stu._mark_signed()
    stu._set_state(True, "10.13.0.57")
    stu.btn_connect.config(state="disabled")
    stu.btn_disconnect.config(state="normal")
    stu.seen.set("策略 3 帧 / 命令执行 1 次 / 缩略图 8 次")
    for _cmd, _name, _count in ((0x5C, "身份请求", 1), (0x59, "缩略图请求", 8),
                                (0x1F4, "策略下发", 3), (0x10, "文本消息", 1)):
        stu.tree.insert("", "end", values=("0x%x" % _cmd, _name, _count))
    stu.policy_text.configure(state="normal")
    stu.policy_text.delete("1.0", "end")
    stu.policy_text.insert("1.0", "最近策略（259 B）：\n{\"net_limit\": 0, "
                           "\"usb\": 0, \"app_limit\": 0, \"site_limit\": 0}")
    stu.policy_text.configure(state="disabled")
    stu._on_message(0x10, "请同学们打开课本第 12 页。")
    stu._append_hint("[09:30:05] 教师打开了电子白板")
    stu.log.log("已连接 10.13.0.57", "done")
    stu.log.log("identity frame sent", "info")
    stu.log.log("文件控制已连接 10.13.0.57:8555（8555 ready/ack）", "info")
    app.globalbar.sync_info()
    shot(app, "screenshot-student.png")

    # ---- 二级弹窗（按功能顺序；无弹窗的功能直接执行，不硬截）----
    stu.record_chat("我", "老师，已收到。")
    stu._update_msg_count()
    dlg = stu.open_chat()
    dlg.txt.insert("1.0", "老师，这道题我会。")
    shot(app, "screenshot-student-dialog-chat.png")
    dlg.destroy()
    pump(app, 0.05)

    dlg = stu.open_whiteboard()
    dlg.canvas.create_line(90, 130, 220, 70, 300, 160, fill="#2562a8",
                           width=3, capstyle=tk.ROUND, smooth=True)
    dlg.canvas.create_line(180, 150, 340, 120, fill="#c53030",
                           width=3, capstyle=tk.ROUND, smooth=True)
    dlg.canvas.create_text(330, 60, text="y = kx + b", fill="#1f2d3d",
                           font=("TkDefaultFont", 14))
    shot(app, "screenshot-student-dialog-whiteboard.png")
    dlg.destroy()
    pump(app, 0.05)

    stu.last_submit_path = r"C:\Users\student\Desktop\作业样例.docx"
    dlg = stu.open_submit()
    dlg.lbl_status.config(text="已选择作业文件，点击提交发送 cmd 0x60")
    shot(app, "screenshot-student-dialog-submit.png")
    dlg.destroy()
    pump(app, 0.05)

    demo_client = _DemoClient()
    stu.client = demo_client
    dlg = stu.open_ranking()
    shot(app, "screenshot-student-dialog-ranking.png")
    dlg.destroy()
    stu.client = None
    pump(app, 0.05)

    dlg = stu.open_record()
    dlg.v_dir.set(r"C:\Users\student\Desktop\recordings")
    shot(app, "screenshot-student-dialog-record.png")
    dlg.destroy()
    pump(app, 0.05)

    dlg = stu.open_settings()
    shot(app, "screenshot-student-dialog-settings.png")
    dlg.destroy()
    pump(app, 0.05)

    dlg = stu.open_about()
    shot(app, "screenshot-student-dialog-about.png")
    dlg.destroy()
    pump(app, 0.05)
finally:
    app.destroy()
