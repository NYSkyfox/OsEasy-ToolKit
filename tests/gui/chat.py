# -*- coding: utf-8 -*-
"""伪教师端右侧「收发消息」栏：发送、学生回发、定向发送与清空。"""
from __future__ import annotations

from oseasy_toolkit.features.proto9003 import student as S

from gui._util import pump, pump_until


class _Enter(object):
    def __init__(self, state=0):
        self.state = state


def run(app):
    app.nb.select(app.teacher)
    tab = app.teacher
    tab.nb.select(0)          # 回到常用功能页签，恢复功能区高度
    tab._on_tab_changed()
    pump(app, 0.2)
    assert hasattr(tab, "txt_chat") and hasattr(tab, "txt_msg_chat")
    assert hasattr(tab, "cbo_msg_target")
    assert tab.txt_chat.winfo_ismapped(), "右侧收发消息历史区未显示"
    assert tab.txt_chat.winfo_height() >= 40, tab.txt_chat.winfo_geometry()
    assert str(tab.txt_chat.cget("state")) == "disabled"
    assert tab.cbo_msg_target.cget("values") == ("所有学生",)

    tab.v_listen_port.set("19007")
    tab.v_hb.set("0")
    tab.v_gap.set("0")
    tab.start()
    assert tab.server and tab.server.running
    frames = {1: [], 2: []}

    def make(pc, user, seat, slot):
        return S.StudentClient(
            S.StudentOptions(server="127.0.0.1:19007", ip="127.0.0.1",
                             user=user, pc=pc,
                             mac="02:00:00:00:00:%02x" % seat,
                             seat=seat, heartbeat=0),
            on_log=lambda *_a, **_k: None,
            on_frame=lambda d, cmd, f1, f2, f3, payload, note="":
                frames[slot].append((d, cmd, f1, f2, f3, bytes(payload))))

    cli1 = cli2 = None
    try:
        cli1 = make("LAB-CHAT", "chat", 21, 1)
        cli1.start()
        assert pump_until(app, lambda: any(
            "LAB-CHAT" in str(v)
            for v in tab.cbo_msg_target.cget("values"))), \
            tab.cbo_msg_target.cget("values")
        assert "chat" in str(tab.lbl_student_detail.cget("text"))

        # 默认发给所有学生：cmd 0x10，f3=0，UTF-16LE
        tab.v_msg_target.set("所有学生")
        tab.txt_msg_chat.delete("1.0", "end")
        tab.txt_msg_chat.insert("1.0", "教师消息测试")
        assert tab.send_chat_message()
        assert pump_until(app, lambda: any(
            m["text"] == "教师消息测试" for m in cli1.messages)), cli1.messages
        assert cli1.messages[-1]["cmd"] == 0x10
        sent = [f for f in frames[1] if f[0] == "in" and f[1] == 0x10]
        assert sent and sent[-1][2:5] == (0, 0, 0), sent[-1:]
        hist = tab.txt_chat.get("1.0", "end")
        assert "教师端 → 所有学生" in hist and "教师消息测试" in hist, hist

        # 学生回发：右侧消息栏显示发送者与正文
        cli1.send_text("学生回应测试")
        assert pump_until(app, lambda: "学生回应测试" in tab.txt_chat.get(
            "1.0", "end")), tab.txt_chat.get("1.0", "end")
        hist = tab.txt_chat.get("1.0", "end")
        assert "学生 LAB-CHAT" in hist and "127.0.0.1" in hist, hist

        # 第二台学生接入后，「发送到」出现两台；定向只发给选中那台
        cli2 = make("LAB-CHAT2", "chat2", 22, 2)
        cli2.start()
        assert pump_until(app, lambda: any(
            "LAB-CHAT2" in str(v)
            for v in tab.cbo_msg_target.cget("values"))), \
            tab.cbo_msg_target.cget("values")
        labels = list(tab.cbo_msg_target.cget("values"))
        label2 = [v for v in labels if "LAB-CHAT2" in v][0]
        tab.v_msg_target.set(label2)
        tab.txt_msg_chat.delete("1.0", "end")
        tab.txt_msg_chat.insert("1.0", "定向消息测试")
        assert tab.send_chat_message()
        assert pump_until(app, lambda: any(
            m["text"] == "定向消息测试" for m in cli2.messages)), cli2.messages
        assert not any(m["text"] == "定向消息测试"
                       for m in cli1.messages), cli1.messages
        assert "教师端 → LAB-CHAT2" in tab.txt_chat.get("1.0", "end")

        # Enter 发送 / Shift+Enter 换行
        tab.v_msg_target.set("所有学生")
        tab.txt_msg_chat.delete("1.0", "end")
        tab.txt_msg_chat.insert("1.0", "回车发送测试")
        assert tab._on_msg_return(_Enter(0)) == "break"
        assert pump_until(app, lambda: any(
            m["text"] == "回车发送测试" for m in cli1.messages))
        tab.txt_msg_chat.delete("1.0", "end")
        tab.txt_msg_chat.insert("1.0", "第一行")
        assert tab._on_msg_return(_Enter(1)) == "break"
        assert tab.txt_msg_chat.get("1.0", "end-1c") == "第一行\n"

        tab.clear_chat()
        assert tab.txt_chat.get("1.0", "end").strip() == ""
    finally:
        for cli in (cli1, cli2):
            if cli is not None:
                cli.stop()
        tab.stop()
    pump(app, 0.1)
    assert tab.v_msg_target.get() == "所有学生"
    assert tab.cbo_msg_target.cget("values") == ("所有学生",)
