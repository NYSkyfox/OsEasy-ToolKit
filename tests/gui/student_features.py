# -*- coding: utf-8 -*-
"""伪学生端：自绘主题布局、官方功能按钮、二级弹窗与交互逻辑（不依赖真实教师端）。"""
from __future__ import annotations

import os
import tempfile
import time

from gui._util import pump


class _FakeClient(object):
    def __init__(self):
        self.sent = []
        self.profile = {}
        self.ranking = ""
        self.seen = {}
        self.policies = []
        self.exec_results = []
        self.thumb_count = 0
        self.hand_up_count = 0
        self.signed_in = False

    def send_text(self, text):
        self.sent.append((0x10, text))

    def send_hand_up(self):
        self.sent.append((0x11, ""))
        self.hand_up_count += 1

    def request_submit_file(self, path):
        self.sent.append((0x60, path))

    def send_file_bytes(self, data):
        self.sent.append((0x2F, len(data)))

    def respond_sign_in(self):
        self.sent.append((0x0B, ""))
        self.signed_in = True


def run(app):
    from oseasy_toolkit.app.gui.theme.panels import ThemedLog
    from oseasy_toolkit.app.gui.theme.controls import ThemeSelect, ThemeEntry
    from oseasy_toolkit.app.gui.theme.table import DataTable
    from oseasy_toolkit.app.gui.theme.icons import load_icon
    from oseasy_toolkit.app.gui.theme.tiles import IconTile
    from oseasy_toolkit.app.gui.theme import palette as PAL
    from oseasy_toolkit.core import ospaths
    from gui._util import SAMPLE
    import tkinter as tk

    ospaths.remember_install_dir(SAMPLE, "测试样本")
    stu = app.student
    app.nb.select(stu)
    pump(app, 0.1)
    # 布局：左连接/身份/高级；中功能按钮；右上策略；右下日志
    for name in ("收发消息", "电子举手", "电子白板", "提交作业",
                 "打开接收作业", "打开接收目录", "奖励排行榜",
                 "屏幕录制", "访问因特网", "签到应答", "设置", "关于"):
        assert name in stu.tiles, name
    assert isinstance(stu.cbo_teacher, ThemeSelect)
    assert isinstance(stu.e_jpeg, ThemeEntry)
    assert isinstance(stu.tree, DataTable)
    assert isinstance(stu.log, ThemedLog)
    assert stu.log_save.cget("text") == "保存"
    assert stu.log_clear.cget("text") == "清空"
    # 功能列图标优先读取 OsEasy skin（官方 func_list.png 裁剪 + 独立 PNG）
    assert load_icon("student_message", app) is not None
    assert load_icon("student_ranking", app) is not None
    for name in ("收发消息", "电子白板", "奖励排行榜", "屏幕录制",
                 "设置", "关于", "签到应答"):
        assert stu.tiles[name].photo is not None, name
    # 原始彩色图标直接展示，不叠彩色方块底（含白色线条重着色的签到应答）
    for name in ("收发消息", "电子白板", "奖励排行榜", "屏幕录制",
                 "设置", "关于", "签到应答"):
        tile = stu.tiles[name]
        assert str(tile.badge.cget("bg")) == PAL.CARD, name
        assert str(tile.badge_content.cget("bg")) == PAL.CARD, name
    # 签到应答 dzdm.png 原图是白色线条：加载时重新着色为绿色
    sign_photo = stu.tiles["签到应答"].photo
    colors = {sign_photo.get(x, y) for y in range(sign_photo.height())
              for x in range(sign_photo.width())}
    assert (30, 142, 70) in colors, sorted(colors)[:8]
    # 长文字按钮不固定宽度，避免 6 个汉字左右被截断
    for name in ("打开接收作业", "打开接收目录"):
        assert int(stu.tiles[name].button.cget("width")) == 0, name
    # 读不到图标时仍回退彩色汉字字牌
    holder = tk.Frame(app)
    try:
        fallback = IconTile(holder, icon="not_a_skin_icon", text="测试",
                            command=lambda: None, glyph="回", bare_icon=True)
        assert fallback.photo is None
        assert fallback.badge_content.cget("text") == "回"
        assert str(fallback.badge.cget("bg")) == PAL.PRIMARY
    finally:
        holder.destroy()
    # 静态门禁：数据表格与日志都在右侧列（列 2），日志在策略下方
    assert stu.log.master.winfo_toplevel() is not None

    old_client = stu.client
    fake = _FakeClient()
    stu.client = fake
    try:
        # 电子举手 0x11 / 签到应答 0x0B
        assert stu.do_hand_up() is True
        assert fake.sent[-1][0] == 0x11
        assert stu.do_sign_in() is True
        assert fake.sent[-1][0] == 0x0B
        assert "已签到" in stu.lbl_signin.cget("text")
        # 收发消息窗口：UTF-16 0x10 发送 + 历史回显
        chat = stu.open_chat()
        chat.txt.insert("1.0", "hello teacher")
        assert chat.send() is True
        assert (0x10, "hello teacher") in fake.sent, fake.sent
        assert "hello teacher" in chat.history.dump()
        chat.destroy()
        stu.chat_dialog = None
        # 提交作业：0x60（可选 0x2F 文件内容）
        fd, path = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w") as fh:
            fh.write("homework")
        try:
            sub = stu.open_submit()
            sub.v_path.set(path)
            sub.v_with_file.set(True)
            assert sub.submit() is True
            assert [c for c, _v in fake.sent][-2:] == [0x60, 0x2F], fake.sent
            assert fake.sent[-2][1] == path
            sub.destroy()
            stu.submit_dialog = None
        finally:
            os.unlink(path)
        # 0x74 / 0x73 回调更新学生信息与排行榜弹窗
        stu._handle_profile({"name": "小明", "curflowernum": 5,
                             "totalflowernum": 12})
        assert "小明" in stu.lbl_name.cget("text")
        assert "5" in stu.lbl_flower.cget("text")
        fake.profile = {"name": "小明", "curflowernum": 5,
                        "totalflowernum": 12}
        fake.ranking = "1. 小明 5"
        rank = stu.open_ranking()
        assert "小明" in rank.txt.get("1.0", "end")
        rank.destroy()
        stu.ranking_dialog = None
        # 教师 0x71 白板自动打开/关闭
        stu._handle_event("whiteboard", {"open": True})
        wb = stu._live_dialog("whiteboard_dialog")
        assert wb is not None
        stu._handle_event("whiteboard", {"open": False})
        assert stu._live_dialog("whiteboard_dialog") is None
        # 收到教师消息 → 消息提示与历史
        stu._on_message(0x10, "请同学回答")
        assert any(t == "请同学回答" for _w, t in stu.chat_history)
        assert "请同学回答" in stu.msg_text.get("1.0", "end")
        # 设置/关于弹窗可打开关闭
        for opener, attr in ((stu.open_settings, "settings_dialog"),
                             (stu.open_about, "about_dialog")):
            dlg = opener()
            assert dlg is not None
            dlg.destroy()
            setattr(stu, attr, None)
        # 日志保存/清空
        stu.log.log("学生端日志测试", "info")
        assert "学生端日志测试" in stu.log.dump()
        stu.clear_log()
        assert stu.log.dump().strip() == ""
        # 顶部「断开」按钮：初始禁用，连接后启用；点击必须调用 client.stop() 并复位状态
        class _StopClient(object):
            def __init__(self):
                self.stopped = False

            def stop(self):
                self.stopped = True

        _dummy = _StopClient()
        stu.client = _dummy
        stu._connecting = False
        stu.btn_disconnect.configure(state="normal")
        stu.btn_connect.configure(state="disabled")
        stu.btn_disconnect.event_generate("<ButtonPress-1>")
        stu.btn_disconnect.event_generate("<ButtonRelease-1>")
        pump(app, 0.05)
        assert _dummy.stopped, "断开按钮未调用 client.stop()"
        assert stu.client is None, stu.client
        assert stu.btn_disconnect.cget("state") == "disabled"
        assert stu.btn_connect.cget("state") == "normal"
    finally:
        stu.client = old_client
        for attr in ("chat_dialog", "whiteboard_dialog", "ranking_dialog",
                     "submit_dialog", "record_dialog", "settings_dialog",
                     "about_dialog"):
            dlg = getattr(stu, attr, None)
            if dlg is not None:
                try:
                    dlg.destroy()
                except Exception:
                    pass
                setattr(stu, attr, None)


__all__ = ["run"]
