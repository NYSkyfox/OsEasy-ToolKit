# -*- coding: utf-8 -*-
"""生成伪教师端全部子页面截图（需 DISPLAY / xvfb-run）。

覆盖：常用功能、广播教学、课堂互动、辅助教学、课堂纪律、学生考核、高级设置
（行为管控 / 服务端参数 / 自定义帧）以及学生列表视图；只塞演示学生，不启动服务。
"""
import io
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.core import ospaths as OSPATHS
from shot_util import grab

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def seed_teacher_demo(tab):
    """给教师页塞 4 台演示学生与缩略图，仅用于截图展示页面内容。"""
    from PIL import Image, ImageDraw

    def make_jpeg(label, accent):
        im = Image.new("RGB", (160, 90), (28, 44, 68))
        d = ImageDraw.Draw(im)
        d.rectangle((8, 7, 151, 82), fill=(246, 249, 253), outline=(180, 194, 214))
        d.rectangle((8, 7, 151, 21), fill=accent)
        d.text((13, 10), label, fill=(255, 255, 255))
        d.rectangle((16, 30, 92, 72), fill=(226, 234, 244), outline=(190, 201, 218))
        for idx, w in enumerate((48, 36, 42)):
            d.rectangle((102, 32 + idx * 12, 102 + w, 36 + idx * 12),
                        fill=(150, 166, 190))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        return buf.getvalue()

    class _DemoServer(object):
        running = True
        clients = []

        def send(self, *args, **kwargs):
            return b""

        def stop(self):
            pass

    students = [
        ("192.168.1.21", "LAB-01", "seat01", "10", "#2b6cb0"),
        ("192.168.1.22", "LAB-02", "seat02", "11", "#2f855a"),
        ("192.168.1.23", "LAB-03", "seat03", "12", "#6b46c1"),
        ("192.168.1.24", "LAB-04", "seat04", "13", "#c05621"),
    ]
    old_server = tab.server
    tab.server = _DemoServer()
    tab.server.clients = [object() for _ in students]
    peers = []
    for ip, pc, user, seat, accent in students:
        peer = (ip, 50000 + int(seat))
        peers.append(peer)
        tab._on_session(peer, True)
        tab._on_student({
            "pc": pc, "user": user, "ip": ip, "seat": seat,
            "mac": "02:00:00:00:00:%02x" % int(seat),
            "time": "09:0%d:12" % (int(seat) - 9),
            "raw": "",
        }, peer)
        tab._on_thumb(peer, 64, make_jpeg(pc, accent))
    tab._select_peer(tab._peer_id(peers[1]))
    tab._append_chat("教师端 → 所有学生", "请同学们打开示例程序。", "teacher")
    tab._append_chat("学生 LAB-02 (192.168.1.22)", "老师，已打开。", "student")
    tab.server = old_server


IMAGES = os.path.join(ROOT, "docs", "assets", "images")


def shot(app, name):
    pump(app, 0.45)
    os.makedirs(IMAGES, exist_ok=True)
    grab(app, os.path.join(IMAGES, name))
    print("saved", name)


def dialog_shot(app, tab, name, opener, tab_index=None):
    if tab_index is not None:
        tab.nb.select(tab_index)
        pump(app, 0.05)
    dlg = opener()
    shot(app, name)
    try:
        dlg.destroy()
    except Exception:
        pass
    pump(app, 0.05)


app = ToolKitApp()
try:
    # 首页后台刷新会把安装目录缓存写成空（Linux 无 C:\Program Files），
    # 先禁用刷新并指定样本目录，避免教师端图标回退成汉字字牌。
    app.home.refresh = lambda *a, **k: None
    if os.path.isdir(os.path.join(SAMPLE, "skin")):
        OSPATHS.remember_install_dir(SAMPLE, "截图样本")
        app.home.set_install_dir(SAMPLE)
    app.nb.select(app.teacher)
    tab = app.teacher
    seed_teacher_demo(tab)

    # ---- 外层 6 个功能页签 ----
    for idx, name in ((0, "screenshot-teacher.png"),
                      (1, "screenshot-teacher-broadcast.png"),
                      (2, "screenshot-teacher-interact.png"),
                      (3, "screenshot-teacher-assist.png"),
                      (4, "screenshot-teacher-discipline.png"),
                      (5, "screenshot-teacher-exam.png")):
        tab.nb.select(idx)
        shot(app, name)

    # ---- 二级弹窗：全部功能逐张截图 ----
    tab.v_answer_question.set("1 + 1 = ?")
    tab.v_music_path.set(r"C:\Users\Administrator\Desktop\music.mp3")
    tab.v_hw_path.set(r"C:\Users\Administrator\Desktop\作业样例.docx")
    tab.v_hw_dir.set(r"C:\Users\Administrator\Desktop")
    tab.v_exam_path.set(r"C:\Users\Administrator\Desktop\期中试卷.exam")
    tab.v_playback_path.set(r"C:\Users\Administrator\Desktop\录屏.mp4")
    dialog_shot(app, tab, "screenshot-teacher-dialog-remote-command.png",
                tab._open_remote_command, 3)
    dialog_shot(app, tab, "screenshot-teacher-dialog-lock.png",
                tab._open_lock_screen, 4)
    dialog_shot(app, tab, "screenshot-teacher-dialog-session.png",
                tab._open_session_config, 0)
    dialog_shot(app, tab, "screenshot-teacher-advanced-policy.png",
                tab._open_behavior, 0)
    tab.nb.select(0)
    pump(app, 0.05)
    dlg = tab.open_settings()
    shot(app, "screenshot-teacher-advanced-server.png")
    dlg.nb.select(1)
    shot(app, "screenshot-teacher-advanced-custom.png")
    dlg.destroy()
    pump(app, 0.05)
    dialog_shot(app, tab, "screenshot-teacher-dialog-broadcast.png",
                tab._open_screen_broadcast, 1)
    dialog_shot(app, tab, "screenshot-teacher-dialog-area.png",
                tab._open_area_broadcast, 1)
    dialog_shot(app, tab, "screenshot-teacher-dialog-demo.png",
                lambda: tab._open_student_demo("xsys"), 1)
    dialog_shot(app, tab, "screenshot-teacher-dialog-rebroadcast.png",
                lambda: tab._open_student_demo("ykzb"), 1)
    dialog_shot(app, tab, "screenshot-teacher-dialog-watch.png",
                tab._open_remote_watch, 2)
    dialog_shot(app, tab, "screenshot-teacher-dialog-drum.png",
                tab._open_drum, 2)
    dialog_shot(app, tab, "screenshot-teacher-dialog-answer.png",
                tab._open_electronic_answer, 2)
    dialog_shot(app, tab, "screenshot-teacher-dialog-music.png",
                tab._open_music, 2)
    dialog_shot(app, tab, "screenshot-teacher-dialog-callsign.png",
                tab._open_call_sign, 3)
    dialog_shot(app, tab, "screenshot-teacher-dialog-fixed.png",
                tab._open_fixed_position, 4)
    dialog_shot(app, tab, "screenshot-teacher-dialog-shutdown.png",
                lambda: tab._open_remote_power("shutdown"), 3)
    dialog_shot(app, tab, "screenshot-teacher-dialog-restart.png",
                lambda: tab._open_remote_power("restart"), 3)
    dialog_shot(app, tab, "screenshot-teacher-dialog-homework.png",
                tab._open_homework, 3)
    dialog_shot(app, tab, "screenshot-teacher-dialog-exam.png",
                tab._open_exam_control, 5)
    dialog_shot(app, tab, "screenshot-teacher-dialog-exam-send.png",
                tab._open_exam_send, 5)
    dialog_shot(app, tab, "screenshot-teacher-dialog-whiteboard.png",
                tab._open_whiteboard, 3)
    dialog_shot(app, tab, "screenshot-teacher-dialog-record.png",
                tab._open_screen_record, 3)
    dialog_shot(app, tab, "screenshot-teacher-dialog-playback.png",
                tab._open_screen_playback, 3)

    # ---- 学生列表视图 ----
    tab.nb.select(0)
    tab.v_view.set("list")
    tab._apply_view()
    shot(app, "screenshot-teacher-list.png")
finally:
    app.destroy()
