# -*- coding: utf-8 -*-
"""教师端课堂功能：0x1D 屏幕广播、0x13 演示、0x51 音乐/击鼓、0x52 抢答、0x28/0x29 电源等。"""
from __future__ import annotations

import json
import struct


def test_classroom_protocol():
    from oseasy_toolkit.features.proto9003 import classroom as C

    assert C.broadcast_group("192.168.1.57") == "229.1.1.57"
    assert C.screen_broadcast_payload("229.1.1.57") == b"/229.1.1.57/7778/h264/7788"
    cfg = C.screen_sender_config(remote="229.1.1.57", local="192.168.1.57",
                                 left=10, top=20, width=300, height=200)
    assert set(cfg) == {
        "remote", "port", "local", "encoderType", "dataSource",
        "transferType", "verfityPort", "quality", "mouse", "outer_port",
        "host", "waitseconds", "extendString", "left", "top", "width",
        "height"}
    raw = C.screen_sender_json(cfg)
    assert " " not in raw and json.loads(raw) == cfg
    assert C.screen_broadcast_frame("full") == (
        0x1D, 0, 1, 0, b"/229.1.0.1/7778/h264/7788")
    assert C.screen_broadcast_frame("rect") == (
        0x1D, 3, 1, 0, b"/229.1.0.1/7778/h264/7788")
    assert C.screen_broadcast_frame("full", False) == (0x1D, 1, 0, 0, b"")
    assert C.student_demo_frame("xsys") == (0x13, 1, 0, 0, b"")
    assert C.student_demo_frame("ykzb") == (0x13, 1, 2, 0, b"")
    assert C.student_demo_frame("xsys", False) == (0x13, 1, 1, 0, b"")
    assert C.remote_watch_frame(True) == (0x7B, 1, 0, 0, b"")
    assert C.remote_watch_frame(False) == (0x7B, 2, 0, 0, b"")
    assert C.drum_frame(True) == (0x51, 1, 1, 0, b"")
    assert C.drum_frame(False) == (0x51, 1, 0, 0, b"")
    play = C.music_frame(r"C:\a.mp3")
    assert play[:4] == (0x51, 0, 0, 0)
    assert play[4].decode("utf-16-le") == r"/C:\a.mp3/"
    assert C.music_frame(None) == (0x51, 1, 0, 0, b"")
    ans = C.electronic_answer_frame("start", "Q", "A", "stu")
    assert ans[:3] == (0x52, 1, 1) and ans[3] == len(ans[4])
    obj = json.loads(ans[4].decode("utf-8"))
    assert obj["ElectronicAnswer"] == "ElectronicAnswer-Begin"
    assert obj["Question"] == "Q" and obj["CurName"] == "stu"
    assert C.remote_power_frame("shutdown", "msg", 30)[:4] == (0x28, 30, 0, 0)
    assert C.remote_power_frame("restart", "", 0)[:4] == (0x29, 0, 0, 0)
    pobj = json.loads(C.remote_power_frame("shutdown", "msg", 30)[4].decode("utf-16-le"))
    assert pobj == {"text": "msg", "second": 30}
    assert C.whiteboard_frame(True) == (0x71, 1, 0, 0, b"")
    assert C.whiteboard_frame(False) == (0x71, 0, 0, 0, b"")
    assert C.collect_homework_frame() == (0x61, 0, 0, 0, b"")
    auto = C.collect_homework_frame(r"C:\hw")
    assert auto[0] == 0x67 and auto[4].decode("utf-16-le") == r"C:\hw"
    assert C.homework_notify_frame() == (0x19, 1, 0, 0, b"")
    assert C.exam_file_notify_frame() == (0x68, 1, 0, 0, b"")
    assert [C.exam_control_frame(x)[0] for x in ("start", "pause", "continue", "end")] == [
        0x32, 0x33, 0x34, 0x35]
    assert len(C.wake_on_lan_packet("02:00:00:00:00:31")) == 102
    try:
        C.wake_on_lan_packet("bad")
    except ValueError:
        pass
    else:
        raise AssertionError("非法 MAC 应报错")
    student = {"pc": "PC-A", "user": "u1", "seat": "7", "time": "t",
               "mac": "02:00:00:00:00:31", "ip": "127.0.0.1"}
    assert C.call_sign_frame(student)[:4] == (0x0B, 1, 0, 0)
    text = C.call_sign_frame(student)[4].decode("utf-16-le")
    assert text.startswith("/PC-A/u1/7/t/02:00:00:00:00:31/127.0.0.1/"), text
    fp = C.fixed_position_frame(student, shownum=True, autosign=False)
    assert fp[:4] == (0x6F, 0, 0, 0)
    fobj = json.loads(fp[4].decode("utf-8"))
    assert fobj["ip"] == "127.0.0.1" and fobj["pcname"] == "PC-A"
    assert fobj["shownum"] is True and fobj["autosign"] is False


def test_classroom_launch():
    from oseasy_toolkit.features.proto9003 import classroom as C

    calls = []

    class _Proc(object):
        def __init__(self):
            self.terminated = False
            self.killed = False
        def poll(self):
            return 1 if (self.terminated or self.killed) else None
        def terminate(self):
            self.terminated = True
        def kill(self):
            self.killed = True
        def wait(self, timeout=None):
            return 0

    def fake_popen(args, cwd=None):
        calls.append((args, cwd))
        return _Proc()

    cfg = C.screen_sender_config(remote="229.1.1.57")
    proc, err = C.launch_screen_sender(
        cfg, popen=fake_popen, finder=lambda name: "/opt/OsEasy/" + name)
    assert proc is not None and err == "", err
    assert calls[0][0][0] == "/opt/OsEasy/ScreenSender.exe"
    assert json.loads(calls[0][0][1]) == cfg
    assert C.stop_process(proc) and proc.terminated
    proc2, err2 = C.launch_screen_sender(cfg, finder=lambda name: "")
    assert proc2 is None and "ScreenSender.exe" in err2
