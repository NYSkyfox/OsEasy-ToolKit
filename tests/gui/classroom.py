# -*- coding: utf-8 -*-
"""伪教师端课堂功能区：官方二级弹窗 + 0x1D/0x13/0x51/0x52/0x28 等实际发送。"""
from __future__ import annotations

import json
import os
import tempfile

from oseasy_toolkit.features.proto9003 import classroom as CLS
from oseasy_toolkit.features.proto9003 import student as S

from gui._util import pump, pump_until


def _take(frames, cmd, count=1):
    return [f for f in frames if f[0] == "in" and f[1] == cmd][-count:]


class _FakeProc(object):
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


def run(app):
    app.nb.select(app.teacher)
    pump(app, 0.2)
    tab = app.teacher
    assert not hasattr(tab, "v_text") and hasattr(tab, "v_bcast_mode")
    tab.v_listen_port.set("19009")
    tab.v_bch.set("1")
    tab.v_hb.set("0")
    tab.v_gap.set("0")
    tab.start()
    assert tab.server and tab.server.running
    frames = []
    cli = S.StudentClient(
        S.StudentOptions(server="127.0.0.1:19009", ip="127.0.0.1",
                         user="cls", pc="LAB-CLS",
                         mac="02:00:00:00:00:41", seat=41, heartbeat=0),
        on_log=lambda *_a, **_k: None,
        on_frame=lambda d, cmd, f1, f2, f3, payload, note="":
            frames.append((d, cmd, f1, f2, f3, bytes(payload))))
    old_launch = CLS.launch_screen_sender
    old_wol = CLS.send_wake_on_lan
    procs = []
    wol = []

    def fake_launch(config, **_kw):
        proc = _FakeProc()
        proc.config = config
        procs.append(proc)
        return proc, ""

    def fake_wol(mac, **_kw):
        wol.append(mac)
        return 102

    CLS.launch_screen_sender = fake_launch
    CLS.send_wake_on_lan = fake_wol
    try:
        cli.start()
        assert pump_until(app, lambda: bool(tab.server and tab.server.clients))
        assert pump_until(app, lambda: any(
            info.get("pc") for info in tab._students.values()))
        pump(app, 0.2)

        # ---- 屏幕广播：全屏模式 0x1D + ScreenSender.exe 17 键 JSON
        tab.v_bcast_group.set("229.1.1.57")
        tab.v_bcast_port.set("7778")
        tab.v_bcast_encoder.set("h264")
        tab.v_bcast_verity.set("7788")
        tab.v_bcast_mode.set("全屏")
        dlg = tab._open_screen_broadcast()
        pump(app, 0.1)
        assert dlg.winfo_exists() and "屏幕广播" in dlg.title()
        frames[:] = []
        assert dlg.start()
        assert pump_until(app, lambda: bool(_take(frames, 0x1D))), frames
        fr = _take(frames, 0x1D)[-1]
        assert fr[2] == 0 and fr[3] == 1, fr[:5]
        assert fr[5] == b"/229.1.1.57/7778/h264/7788", fr[5]
        assert procs and procs[-1].config["remote"] == "229.1.1.57"
        assert procs[-1].config["port"] == 7778
        assert procs[-1].config["verfityPort"] == 7788
        frames[:] = []
        assert dlg.stop()
        assert pump_until(app, lambda: bool(_take(frames, 0x1D))), frames
        fr = _take(frames, 0x1D)[-1]
        assert fr[2] == 1 and fr[3] == 0, fr[:5]
        assert procs[-1].terminated
        dlg.destroy()
        pump(app, 0.1)

        # ---- 区域广播：f1=3 + 矩形写入 Sender JSON
        tab.v_bcast_left.set("10")
        tab.v_bcast_top.set("20")
        tab.v_bcast_width.set("640")
        tab.v_bcast_height.set("480")
        dlg = tab._open_area_broadcast()
        pump(app, 0.1)
        assert dlg.winfo_exists() and "区域广播" in dlg.title()
        frames[:] = []
        assert dlg.start()
        assert pump_until(app, lambda: bool(_take(frames, 0x1D))), frames
        fr = _take(frames, 0x1D)[-1]
        assert fr[2] == 3 and fr[3] == 1, fr[:5]
        cfg = procs[-1].config
        assert (cfg["left"], cfg["top"], cfg["width"], cfg["height"]) == (10, 20, 640, 480)
        dlg.stop()
        dlg.destroy()
        pump(app, 0.1)

        # ---- 学生演示 / 遥控转播：0x13 + 0x1F
        dlg = tab._open_student_demo("ykzb")
        pump(app, 0.1)
        assert "遥控转播" in dlg.title()
        frames[:] = []
        assert dlg.start()
        assert pump_until(app, lambda: bool(_take(frames, 0x13))), frames
        fr = _take(frames, 0x13)[-1]
        assert fr[2] == 1 and fr[3] == 2, fr[:5]
        assert _take(frames, 0x1F), frames
        frames[:] = []
        assert dlg.stop()
        assert pump_until(app, lambda: bool(_take(frames, 0x13))), frames
        fr = _take(frames, 0x13)[-1]
        assert fr[2] == 1 and fr[3] == 1, fr[:5]
        dlg.destroy()
        pump(app, 0.1)

        # ---- 遥控监看
        dlg = tab._open_remote_watch()
        pump(app, 0.1)
        frames[:] = []
        assert dlg.start()
        assert pump_until(app, lambda: bool(_take(frames, 0x7B))), frames
        assert _take(frames, 0x7B)[-1][2] == 1
        frames[:] = []
        assert dlg.stop()
        assert pump_until(app, lambda: bool(_take(frames, 0x7B))), frames
        assert _take(frames, 0x7B)[-1][2] == 2
        dlg.destroy()
        pump(app, 0.1)

        # ---- 击鼓传花 / 音乐播放：0x51
        dlg = tab._open_drum()
        pump(app, 0.1)
        frames[:] = []
        assert dlg.start()
        assert pump_until(app, lambda: bool(_take(frames, 0x51))), frames
        fr = _take(frames, 0x51)[-1]
        assert fr[2] == 1 and fr[3] == 1, fr[:5]
        frames[:] = []
        assert dlg.stop()
        assert pump_until(app, lambda: bool(_take(frames, 0x51))), frames
        assert _take(frames, 0x51)[-1][3] == 0
        dlg.destroy()
        tab.v_music_path.set(r"C:\music\a.mp3")
        frames[:] = []
        assert tab.send_music()
        assert pump_until(app, lambda: bool(_take(frames, 0x51))), frames
        fr = _take(frames, 0x51)[-1]
        assert fr[2] == 0 and fr[3] == 0
        assert fr[5].decode("utf-16-le") == r"/C:\music\a.mp3/"
        frames[:] = []
        assert tab.send_music("")
        assert pump_until(app, lambda: bool(_take(frames, 0x51))), frames
        assert _take(frames, 0x51)[-1][2] == 1

        # ---- 电子抢答：0x52 JSON
        dlg = tab._open_electronic_answer()
        pump(app, 0.1)
        tab.v_answer_question.set("1+1=? ")
        frames[:] = []
        assert dlg._send("start")
        assert pump_until(app, lambda: bool(_take(frames, 0x52))), frames
        fr = _take(frames, 0x52)[-1]
        obj = json.loads(fr[5].decode("utf-8"))
        assert obj["ElectronicAnswer"] == "ElectronicAnswer-Begin"
        assert obj["Question"].strip() == "1+1=?"
        frames[:] = []
        assert dlg._send("stop")
        assert pump_until(app, lambda: bool(_take(frames, 0x52))), frames
        obj = json.loads(_take(frames, 0x52)[-1][5].decode("utf-8"))
        assert obj["ElectronicAnswer"] == "ElectronicAnswer-Close"
        dlg.destroy()
        pump(app, 0.1)

        # ---- 电子点名 / 固定位置 / 作业 / 白板 / 录制 / 考试
        dlg = tab._open_call_sign()
        pump(app, 0.1)
        frames[:] = []
        assert dlg.start()
        assert pump_until(app, lambda: bool(_take(frames, 0x0B))), frames
        fr = _take(frames, 0x0B)[-1]
        assert fr[2] == 1 and fr[3] == 0
        assert fr[5].decode("utf-16-le").startswith("/LAB-CLS/cls/41/")
        dlg.destroy()
        pump(app, 0.1)
        tab.v_fixed_autosign.set("否")
        tab.v_fixed_shownum.set("考号")
        dlg = tab._open_fixed_position()
        pump(app, 0.1)
        frames[:] = []
        assert dlg.confirm()
        assert pump_until(app, lambda: bool(_take(frames, 0x6F))), frames
        obj = json.loads(_take(frames, 0x6F)[-1][5].decode("utf-8"))
        assert obj["pcname"] == "LAB-CLS" and obj["autosign"] is False
        assert obj["shownum"] is False
        frames[:] = []
        assert tab.send_collect_homework()
        assert pump_until(app, lambda: bool(_take(frames, 0x61))), frames
        frames[:] = []
        assert tab.send_exam_file_notify()
        assert pump_until(app, lambda: bool(_take(frames, 0x68))), frames
        assert _take(frames, 0x68)[-1][2] == 1
        for action, cmd in (("start", 0x32), ("pause", 0x33),
                            ("continue", 0x34), ("end", 0x35)):
            frames[:] = []
            assert tab.send_exam_control(action)
            assert pump_until(app, lambda c=cmd: bool(_take(frames, c))), frames
        for enable, want in ((True, 1), (False, 0)):
            frames[:] = []
            assert tab.send_whiteboard(enable)
            assert pump_until(app, lambda: bool(_take(frames, 0x71))), frames
            assert _take(frames, 0x71)[-1][2] == want
        frames[:] = []
        assert tab.send_screen_record(True)
        assert pump_until(app, lambda: bool(_take(frames, 0x6E))), frames
        frames[:] = []
        assert tab.send_screen_record(False)
        assert pump_until(app, lambda: bool(_take(frames, 0x75))), frames

        # ---- 远程关机/重启：0x28/0x29 + f1=秒 + UTF-16LE JSON
        tab.v_power_mode.set("提示")
        tab.v_power_text.set("即将关机")
        tab.v_power_second.set("30")
        dlg = tab._open_remote_power("shutdown")
        pump(app, 0.1)
        frames[:] = []
        assert dlg.confirm()
        assert pump_until(app, lambda: bool(_take(frames, 0x28))), frames
        fr = _take(frames, 0x28)[-1]
        assert fr[2] == 30
        obj = json.loads(fr[5].decode("utf-16-le"))
        assert obj == {"text": "即将关机", "second": 30}
        frames[:] = []
        assert tab.send_remote_power("restart", "", 0)
        assert pump_until(app, lambda: bool(_take(frames, 0x29))), frames
        assert _take(frames, 0x29)[-1][2] == 0

        # ---- 文件下发：0x19 通知 + 9100 数据面 + 弹窗
        tmp = tempfile.mkdtemp(prefix="oseasy_gui_ft_")
        src = os.path.join(tmp, "作业样例.txt")
        data = ("gui-file-transfer\n" * 400).encode("utf-8")
        with open(src, "wb") as fh:
            fh.write(data)
        rx = S.FileReceiver(port=19100, out_dir=os.path.join(tmp, "rx"))
        rx.start()
        try:
            tab.v_hw_path.set(src)
            tab.v_hw_dir.set(r"C:\Users\Administrator\Desktop")
            tab.v_hw_target.set("所有学生")
            dlg = tab._open_homework()
            pump(app, 0.1)
            assert dlg.winfo_exists() and "下发作业" in dlg.title()
            assert "所有学生" in dlg.cbo_target.cget("values")
            frames[:] = []
            results = tab.send_homework_file(
                src, tab.v_hw_dir.get(), "所有学生",
                data_port=19100, wait_control=0.0)
            assert results and results[0]["ok"], results
            assert pump_until(app, lambda: bool(_take(frames, 0x19))), frames
            dest = os.path.join(tmp, "rx", "作业样例.txt")
            assert pump_until(app, lambda: os.path.isfile(dest) and
                              os.path.getsize(dest) == len(data))
            with open(dest, "rb") as fh:
                assert fh.read() == data
            dlg.destroy()
            pump(app, 0.1)
        finally:
            rx.stop()

        # ---- 远程开机：WOL 使用登录帧 MAC
        assert tab.send_remote_power_on() and wol
        assert wol[-1] == "02:00:00:00:00:41", wol
    finally:
        CLS.launch_screen_sender = old_launch
        CLS.send_wake_on_lan = old_wol
        try:
            cli.stop()
        except Exception:
            pass
        tab.stop()
        pump(app, 0.1)

    assert tab._screen_proc is None
    for proc in procs:
        assert proc.terminated or proc.killed
