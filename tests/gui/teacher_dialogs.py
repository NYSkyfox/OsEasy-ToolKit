# -*- coding: utf-8 -*-
"""伪教师端二级弹窗：远程命令三窗口、黑屏三模式、行为管控、会话配置与设置。"""
from __future__ import annotations

import json

from oseasy_toolkit.features.proto9003 import policy as POL
from oseasy_toolkit.features.proto9003 import student as S

from gui._util import pump, pump_until


def _take(frames, cmd, count=1):
    return [f for f in frames if f[1] == cmd][-count:]


def run(app):
    app.nb.select(app.teacher)
    pump(app, 0.2)
    tab = app.teacher
    assert tab.nb.count() == 6, [tab.nb.tab(i, "text") for i in range(tab.nb.count())]
    assert not hasattr(tab, "v_text") and not hasattr(tab, "v_path")
    assert not hasattr(tab, "e_cmd_path") and not hasattr(tab, "e_para")
    tab.v_listen_port.set("19008")
    tab.v_bch.set("1,2")
    tab.v_hb.set("0")
    tab.v_gap.set("0")
    tab.start()
    assert tab.server and tab.server.running
    assert tab.server.opts.broadcast_channel == ((1 << 1) | (1 << 2))
    frames = []
    cli = S.StudentClient(
        S.StudentOptions(server="127.0.0.1:19008", ip="127.0.0.1",
                         user="dlg", pc="LAB-DLG",
                         mac="02:00:00:00:00:31", seat=31, heartbeat=0),
        on_log=lambda *_a, **_k: None,
        on_frame=lambda d, cmd, f1, f2, f3, payload, note="":
            frames.append((d, cmd, f1, f2, f3, bytes(payload))))
    try:
        cli.start()
        assert pump_until(app, lambda: bool(tab.server and tab.server.clients))
        pump(app, 0.2)

        # ---- 远程命令弹窗：官方窗口方式 默认/最大化/最小化 -> Tag 0/1/2
        dlg = tab._open_remote_command()
        pump(app, 0.1)
        assert dlg.winfo_exists() and "远程命令" in dlg.title()
        assert dlg.cbo_window.cget("values") == ("默认", "最大化", "最小化")
        assert tab.v_cmd_path.get().endswith("cmd.exe")
        tab.v_cmd_path.set(r"C:\Windows\System32\cmd.exe")
        tab.v_para.set("echo mode")
        for mode, want_tag in (("默认", 0), ("最大化", 1), ("最小化", 2)):
            tab.v_cmd_window.set(mode)
            frames[:] = []
            assert dlg.execute()
            assert pump_until(app, lambda: bool(_take(frames, 0x0D))), frames
            fr = _take(frames, 0x0D)[-1]
            obj = json.loads(fr[5].decode("utf-16-le"))
            assert obj["Tag"] == want_tag and obj["Para"] == "echo mode", (mode, obj)
        dlg.destroy()
        pump(app, 0.1)

        # ---- 黑屏肃静弹窗：官方三种解锁模式载荷
        expected = (("manual", "/1/黑屏肃静，解锁方式：手动解锁/"),
                    ("ontime", "/1/黑屏肃静，解锁方式：按时解锁/"),
                    ("timing", "/1/黑屏肃静，解锁方式：锁定时常/"))
        for mode, want in expected:
            tab.v_black_text.set("黑屏肃静")
            tab.v_lock_mode.set(mode)
            tab.v_ontime_h.set("23"); tab.v_ontime_m.set("59")
            tab.v_ontime_s.set("59")
            tab.v_timing_h.set("0"); tab.v_timing_m.set("0")
            tab.v_timing_s.set("0")
            dlg = tab._open_lock_screen()
            pump(app, 0.1)
            assert dlg.winfo_exists() and "黑屏肃静" in dlg.title()
            frames[:] = []
            assert dlg.confirm()
            assert pump_until(app, lambda: bool(_take(frames, 0x0C))), frames
            fr = _take(frames, 0x0C)[-1]
            assert fr[5].decode("utf-16-le") == want, (mode, fr[5])
            tab._cancel_black_timer()
            pump(app, 0.05)
        assert tab.send_black(False)
        pump(app, 0.1)
        assert _take(frames, 0x0C)[-1][5].decode("utf-16-le") == "/0//"

        # ---- 行为管控弹窗
        dlg = tab._open_behavior()
        pump(app, 0.1)
        assert dlg.winfo_exists() and "行为管控" in dlg.title()
        assert tab.txt_apps is not None and tab.lbl_policy_preview is not None
        tab.v_net.set("禁止外网")
        tab.v_app_mode.set("黑名单模式")
        tab.v_app_act.set("阻止运行")
        tab._set_apps_text("notepad.exe")
        tab._update_policy_preview()
        assert "禁止外网" in tab.lbl_policy_preview.cget("text")
        frames[:] = []
        assert tab.send_policy()
        assert pump_until(app, lambda: bool(_take(frames, 0x1F4))), frames
        dlg.destroy()
        pump(app, 0.1)
        assert tab.txt_apps is None
        tab._update_policy_preview()

        # ---- 会话配置弹窗
        tab.v_tip.set("127.0.0.1")
        tab.v_port.set("8041")
        dlg = tab._open_session_config()
        pump(app, 0.1)
        frames[:] = []
        assert dlg._send()
        assert pump_until(app, lambda: bool(_take(frames, 0x2D))), frames
        obj = json.loads(_take(frames, 0x2D)[-1][5].decode("utf-8"))
        assert obj["assist_ip"] == "127.0.0.1" and obj["controller_port"] == 8041, obj
        pump(app, 0.1)
        assert not dlg.winfo_exists()

        # ---- 设置弹窗：服务端参数 + 自定义帧
        dlg = tab.open_settings()
        pump(app, 0.1)
        assert dlg.nb.tab(0, "text") == "服务端参数"
        assert dlg.nb.tab(1, "text") == "自定义帧"
        assert tab.e_port is not None and tab.v_listen_port.get() == "19008"
        assert str(tab.e_port.cget("state")) == "disabled", \
            "运行中端口输入框应禁用"
        dlg.nb.select(1)
        pump(app, 0.1)
        tab.v_ccmd.set("0x18")
        tab.v_f1.set("0"); tab.v_f2.set("0"); tab.v_f3.set("")
        tab.v_mode.set("utf16"); tab.v_payload.set("abc")
        frames[:] = []
        assert tab.send_custom()
        assert pump_until(app, lambda: any(f[1] == 0x18 for f in frames)), frames
        dlg.destroy()
        pump(app, 0.1)
        assert tab.settings_nb is None
        assert tab.e_port is None
        # 仍需保留策略常量约束
        assert tab.v_net.get() in POL.NET_MODES
    finally:
        try:
            cli.stop()
        except Exception:
            pass
        tab.stop()
        pump(app, 0.1)
