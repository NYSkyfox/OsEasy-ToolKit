# -*- coding: utf-8 -*-
"""9003 伪学生端：登录帧、缩略图应答、目录响应与断线自动重连。"""
from __future__ import annotations

import os
import socket
import tempfile
import threading
import time

from cases._shared import *  # noqa: F401,F403


def _recv_frames(conn, pred, timeout=4.0):
    from oseasy_toolkit.core import protocol as P
    buf = b""
    frames = []
    conn.settimeout(0.2)
    end = time.time() + timeout
    while time.time() < end:
        try:
            chunk = conn.recv(65536)
        except socket.timeout:
            continue
        except OSError:
            break
        if not chunk:
            break
        buf += chunk
        got, buf = P.parse_frames(buf)
        frames.extend(got)
        if pred(frames):
            break
    return frames


def test_student_9003_client():
    from oseasy_toolkit.core import protocol as P
    from oseasy_toolkit.features.proto9003 import student as S

    # 登录帧字段：10 段 /名/用户/时间//座位/0/0/MAC/IP/，f3 必须是 body 字节数
    ident = P.student_identity_payload(pc="LAB-PC010", user="student",
                                       ip="10.0.0.10",
                                       mac="02:00:00:00:00:10", seat=10)
    text = ident.decode("utf-16-le")
    assert text.startswith("/LAB-PC010/student/") and text.endswith(
        "/10/0/0/02:00:00:00:00:10/10.0.0.10/"), text
    # cmd 88 响应：0x285b0 字节，路径位于 0x283a8 偏移
    body = P.path_response_payload(r"C:\Users\student\Desktop")
    assert len(body) == P.PATH_RESPONSE_SIZE == 0x285B0
    assert body[:4] == b"\x00" * 4 and body[0x28304:0x28308] == b"\x00" * 4
    want = (r"C:\Users\student\Desktop" + "\0").encode("utf-16-le")
    assert body[P.PATH_RESPONSE_PATH_OFFSET:P.PATH_RESPONSE_PATH_OFFSET + len(want)] == want

    # 0x0D 远程命令 JSON：真实抓包为 UTF-16LE，旧版 UTF-8 也兼容
    obj = {"Path": r"C:\Windows\System32\cmd.exe", "Para": "echo test", "Tag": 0}
    raw = P.pretty_json(obj)
    assert S.decode_command_json(P.utf16(raw))["Para"] == "echo test"
    assert S.decode_command_json(raw.encode("utf-8"))["Para"] == "echo test"
    try:
        S.decode_command_json(b"")
        raise AssertionError("empty command payload should fail")
    except ValueError:
        pass

    # 本地 TCP 模拟教师端：读登录 -> 请求缩略图（f1=0x100 与 64）-> 请求目录
    tmp = tempfile.NamedTemporaryFile(delete=False)
    jpeg = b"\xff\xd8\xff\xe0" + b"J" * 128 + b"\xff\xd9"
    tmp.write(jpeg)
    tmp.close()
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(2)
    port = srv.getsockname()[1]
    seen = {}
    path = r"C:\Users\student\Desktop"

    def teacher():
        try:
            conn, _peer = srv.accept()
            try:
                conn.sendall(P.build_frame(0x5C, 0, 0, 0))
                login = _recv_frames(conn, lambda fs: any(f[0] == 6 for f in fs))
                seen["login"] = login
                conn.sendall(P.build_frame(0x59, 0x100, 0, 0))
                seen["thumb100"] = _recv_frames(
                    conn, lambda fs: any(f[0] == 0x2B for f in fs))
                conn.sendall(P.build_frame(0x59, 64, 0, 0))
                seen["thumb64"] = _recv_frames(
                    conn, lambda fs: any(f[0] == 0x2B for f in fs))
                conn.sendall(P.build_frame(0x57, 0, 1, len(P.utf16(path)),
                                           P.utf16(path)))
                seen["dir"] = _recv_frames(
                    conn, lambda fs: any(f[0] == 0x58 for f in fs))
            finally:
                conn.close()
        finally:
            srv.close()

    th = threading.Thread(target=teacher, daemon=True)
    th.start()
    cli = S.StudentClient(S.StudentOptions(
        server="127.0.0.1:%d" % port, ip="10.0.0.10", user="student",
        pc="LAB-PC010", mac="02:00:00:00:00:10", seat=10, heartbeat=0,
        jpeg_path=tmp.name, reconnect_ms=0), on_log=lambda *_a, **_k: None)
    cli.start()
    try:
        th.join(6.0)
        assert not th.is_alive(), "fake teacher did not finish"
    finally:
        cli.stop()
        try:
            os.unlink(tmp.name)
        except OSError:
            pass

    login = seen.get("login") or []
    assert [f[0] for f in login] == [6], [hex(f[0]) for f in login]
    _, _f1, _f2, f3, payload = login[0]
    assert f3 == len(payload) == len(ident), (f3, len(payload))
    assert payload.decode("utf-16-le") == text
    for key, kind in (("thumb100", 0x100), ("thumb64", 64)):
        frames = seen.get(key) or []
        assert len(frames) == 1 and frames[0][0] == 0x2B, frames
        _cmd, f1, f2, f3, data = frames[0]
        assert (f1, f2, f3) == (kind, 0, len(jpeg)), (f1, f2, f3)
        assert data == jpeg
    dirs = seen.get("dir") or []
    assert dirs and dirs[0][0] == 0x58
    _cmd, f1, f2, f3, data = dirs[0]
    assert (f1, f2) == (0, 0) and f3 == len(data) == 0x285B0
    assert data[0x283A8:0x283A8 + len(P.utf16(path))] == P.utf16(path)
    assert cli.thumb_count == 2, cli.thumb_count

    # ---- 学生主动功能 + 教师事件回调（举手/消息/提交/签到 + 0x74/73/71）----
    import json
    srv2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv2.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv2.bind(("127.0.0.1", 0))
    srv2.listen(2)
    port2 = srv2.getsockname()[1]
    got = {"active": []}

    def teacher2():
        try:
            conn, _peer = srv2.accept()
            try:
                conn.sendall(P.build_frame(0x5C, 0, 0, 0))
                _recv_frames(conn, lambda fs: any(f[0] == 6 for f in fs))
                msg = P.utf16("你好")
                conn.sendall(P.build_frame(0x10, 0, 0, len(msg), msg))
                prof = json.dumps({"name": "小明", "curflowernum": 3,
                                   "totalflowernum": 9}).encode("utf-8")
                conn.sendall(P.build_frame(0x74, 0, 0, len(prof), prof))
                rank = P.utf16("1 小明 3")
                conn.sendall(P.build_frame(0x73, 0, 0, len(rank), rank))
                conn.sendall(P.build_frame(0x71, 1, 0, 0))
                got["active"] = _recv_frames(
                    conn, lambda fs: {0x11, 0x10, 0x60, 0x0B} <= {f[0] for f in fs},
                    6.0)
            finally:
                conn.close()
        finally:
            srv2.close()

    events, profiles, messages = [], [], []
    th2 = threading.Thread(target=teacher2, daemon=True)
    th2.start()
    cli2 = S.StudentClient(S.StudentOptions(
        server="127.0.0.1:%d" % port2, ip="10.0.0.10", user="student",
        pc="LAB-PC010", mac="02:00:00:00:00:10", seat=10, heartbeat=0,
        reconnect_ms=0),
        on_log=lambda *_a, **_k: None,
        on_message=lambda cmd, text: messages.append((cmd, text)),
        on_profile=lambda p: profiles.append(dict(p)),
        on_event=lambda kind, data=None: events.append((kind, data)))
    cli2.start()
    try:
        deadline = time.time() + 5.0
        while time.time() < deadline and not profiles:
            time.sleep(0.05)
        cli2.send_hand_up()
        cli2.send_message("hi")
        cli2.request_submit_file(r"C:\hw\a.txt")
        cli2.respond_sign_in()
        th2.join(6.0)
        assert not th2.is_alive(), "fake teacher(2) did not finish"
    finally:
        cli2.stop()
    assert any(cmd == 0x10 and text == "你好" for cmd, text in messages), messages
    assert profiles and profiles[0].get("name") == "小明" \
        and profiles[0].get("curflowernum") == 3, profiles
    kinds = [k for k, _d in events]
    assert "flower" in kinds and "ranking" in kinds and "whiteboard" in kinds, kinds
    assert any(k == "whiteboard" and d.get("open") for k, d in events), events
    active = got.get("active") or []
    by_cmd = {f[0]: f for f in active}
    assert set(by_cmd) >= {0x11, 0x10, 0x60, 0x0B}, [hex(c) for c in by_cmd]
    assert by_cmd[0x11][3] == 0 and by_cmd[0x11][4] == b"", by_cmd[0x11]
    assert by_cmd[0x10][4] == P.utf16("hi"), by_cmd[0x10]
    assert by_cmd[0x60][4] == P.utf16(r"C:\hw\a.txt"), by_cmd[0x60]
    assert by_cmd[0x0B][4] == P.utf16("$1234$1244$$$AUTO$"), by_cmd[0x0B]
    assert cli2.hand_up_count == 1 and cli2.signed_in is True

    # 学生端功能列图标：与教师端同走 skin/，支持 func_list.png 雪碧图裁剪
    def _read(*parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
            return fh.read()

    icons_code = _read("oseasy_toolkit", "app", "gui", "theme", "icons.py")
    assert "ICON_CROPS" in icons_code and "element/func_list.png" in icons_code
    assert "ICON_TINTS" in icons_code and "ICON_OUTLINES" in icons_code
    assert "student_sign_in" in icons_code
    keys = ("student_message", "student_hand_up", "student_submit",
            "student_screen_record", "student_whiteboard",
            "student_internet", "student_receive_homework",
            "student_receive_dir", "student_ranking",
            "student_sign_in", "student_settings", "student_about")
    for key in keys:
        assert key in icons_code, "缺少学生端图标映射: %s" % key
    student = _read("oseasy_toolkit", "app", "gui", "pages", "student.py")
    for key in keys:
        assert key in student, "学生页应使用皮肤图标: %s" % key
    assert '("student_message", "消", "收发消息"' in student, \
        "学生端图标读取失败时应回退汉字字牌"


def test_student_9003_reconnect():
    from oseasy_toolkit.core import protocol as P
    from oseasy_toolkit.features.proto9003 import student as S

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)
    port = srv.getsockname()[1]
    logins = []
    ready = threading.Event()

    def teacher():
        try:
            for _ in range(2):
                conn, _peer = srv.accept()
                conn.sendall(P.build_frame(0x5C, 0, 0, 0))
                fs = _recv_frames(conn, lambda xs: any(f[0] == 6 for f in xs), 3.0)
                logins.append([f for f in fs if f[0] == 6])
                if len(logins) == 1:
                    conn.close()          # 第一次直接断开，触发客户端重连
                else:
                    ready.set()
                    time.sleep(0.3)
                    conn.close()
        finally:
            srv.close()

    th = threading.Thread(target=teacher, daemon=True)
    th.start()
    cli = S.StudentClient(S.StudentOptions(
        server="127.0.0.1:%d" % port, ip="10.0.0.11", user="u", pc="P",
        mac="02:00:00:00:00:11", seat=11, send_identity=True, reconnect_ms=100),
        on_log=lambda *_a, **_k: None)
    cli.start()
    try:
        assert ready.wait(5.0), "client did not reconnect"
    finally:
        cli.stop()
    th.join(2.0)
    assert len(logins) == 2 and all(len(x) == 1 for x in logins), logins
    assert logins[0][0][3] == len(logins[0][0][4]) > 0
    assert logins[1][0][3] == len(logins[1][0][4]) > 0
    for item in logins:
        parts = item[0][4].decode("utf-16-le").split("/")
        assert parts[1:3] == ["P", "u"], parts
        assert parts[5:10] == ["11", "0", "0", "02:00:00:00:00:11", "10.0.0.11"], parts


def test_student_9003_capture_priority():
    """默认内置 GDI/GDI+ 抓屏；仅在启用固定 JPEG 时覆盖，失败回退 ffmpeg/Pillow。"""
    from oseasy_toolkit.features.proto9003 import student as S

    if os.name != "nt":
        assert S.capture_desktop_jpeg(64) is None

    tmp = tempfile.NamedTemporaryFile(delete=False)
    jpeg_fixed = b"\xff\xd8\xff\xe0" + b"F" * 32 + b"\xff\xd9"
    tmp.write(jpeg_fixed)
    tmp.close()
    calls = []
    orig = (S.capture_desktop_jpeg, S.capture_ffmpeg, S.capture_pil)
    try:
        S.capture_desktop_jpeg = (
            lambda w: calls.append(("gdi", w)) or b"\xff\xd8gdi")
        S.capture_ffmpeg = (
            lambda exe, w: calls.append(("ffmpeg", w)) or b"\xff\xd8ff")
        S.capture_pil = (
            lambda w: calls.append(("pil", w)) or b"\xff\xd8pil")

        cli = S.StudentClient(S.StudentOptions(
            server="127.0.0.1:1", jpeg_path=None, ffmpeg_path=None,
            reconnect_ms=0), on_log=lambda *_a, **_k: None)
        cli._ffmpeg = "/fake/ffmpeg"
        try:
            assert cli.screen_jpeg(64) == b"\xff\xd8gdi"
            assert calls[-1] == ("gdi", 64), calls

            S.capture_desktop_jpeg = lambda w: calls.append(("gdi", w)) and None
            assert cli.screen_jpeg(256) == b"\xff\xd8ff"
            assert calls[-2:] == [("gdi", 256), ("ffmpeg", 256)], calls

            S.capture_ffmpeg = lambda exe, w: calls.append(("ffmpeg", w)) and None
            assert cli.screen_jpeg(64) == b"\xff\xd8pil"
            assert calls[-3:] == [("gdi", 64), ("ffmpeg", 64), ("pil", 64)], calls

            calls[:] = []
            cli.opts.jpeg_path = tmp.name
            assert cli.screen_jpeg(64) == jpeg_fixed
            assert calls == [], calls
        finally:
            cli.stop()
    finally:
        S.capture_desktop_jpeg, S.capture_ffmpeg, S.capture_pil = orig
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def test_9003_chat_messages():
    """9003 收发消息：cmd 0x10 UTF-16LE，教师 f3=0、学生 f3=长度，支持定向发送。"""
    from oseasy_toolkit.core import protocol as P
    from oseasy_toolkit.features.proto9003 import student as S
    from oseasy_toolkit.features.proto9003 import teacher as T

    body = "教师端，对所有学生发送消息测试"
    assert P.decode_text_message(P.text_message_payload(body)) == body
    assert P.decode_text_message(P.utf16("带NUL") + b"\x00\x00") == "带NUL"
    assert P.decode_text_message(b"") == ""
    assert P.cmd_name(0x10) == "chat-message"

    peers = []
    got_msgs = []
    frames_in = []
    cframes = {1: [], 2: []}

    def on_frame(direction, cmd, f1, f2, f3, payload, note=""):
        if direction == "in":
            frames_in.append((cmd, f1, f2, f3, bytes(payload)))

    srv = T.TeacherServer(
        T.TeacherOptions(listen="127.0.0.1:0", handshake=True,
                         handshake_gap=0.0, handshake_wait=0.2, heartbeat=0,
                         teacher_ip="127.0.0.1"),
        on_log=lambda *_a, **_k: None,
        on_frame=on_frame,
        on_session=lambda peer, up: peers.append(peer) if up else None,
        on_message=lambda peer, text: got_msgs.append((peer, text)))
    srv.start()
    port = srv.bound[1]
    cli1 = cli2 = None
    try:
        def make(pc, user, seat, slot):
            return S.StudentClient(
                S.StudentOptions(server="127.0.0.1:%d" % port, ip="127.0.0.1",
                                 user=user, pc=pc,
                                 mac="02:00:00:00:00:%02x" % seat,
                                 seat=seat, heartbeat=0),
                on_log=lambda *_a, **_k: None,
                on_frame=lambda d, cmd, f1, f2, f3, payload, note="":
                    cframes[slot].append((d, cmd, f1, f2, f3, bytes(payload))))

        cli1 = make("CHAT-A", "s1", 21, 1)
        cli2 = make("CHAT-B", "s2", 22, 2)
        cli1.start()
        cli2.start()
        deadline = time.time() + 5
        while time.time() < deadline and len(srv.clients) < 2:
            time.sleep(0.05)
        assert len(srv.clients) == 2, len(srv.clients)

        # 教师 -> 全体：cmd 0x10，f3=0，UTF-16LE 正文
        srv.send(0x10, 0, 0, 0, P.text_message_payload(body))
        deadline = time.time() + 4
        while time.time() < deadline and not (cli1.messages and cli2.messages):
            time.sleep(0.05)
        assert cli1.messages and cli2.messages, (cli1.messages, cli2.messages)
        assert cli1.messages[-1]["text"] == body
        assert cli2.messages[-1]["text"] == body
        sent = [f for f in cframes[1] if f[0] == "in" and f[1] == 0x10]
        assert sent and sent[-1][2:5] == (0, 0, 0), sent[-1:]
        assert P.decode_text_message(sent[-1][5]) == body

        # 学生 -> 教师：学生回 0x10，f3=载荷长度
        reply = "学生端：回应消息测试"
        cli1.send_text(reply)
        deadline = time.time() + 4
        while time.time() < deadline and not any(t == reply for _p, t in got_msgs):
            time.sleep(0.05)
        assert any(t == reply for _p, t in got_msgs), got_msgs
        rf = [f for f in frames_in if f[0] == 0x10
              and P.decode_text_message(f[4]) == reply]
        assert rf, frames_in[-5:]
        _cmd, f1, f2, f3, payload = rf[-1]
        assert (f1, f2) == (0, 0) and f3 == len(payload), (f1, f2, f3, len(payload))

        # 定向发送：只发指定 peer（cli1 的连接），cli2 收不到
        peer1 = cli1.sock.getsockname()
        only = "只发给 CHAT-A 的消息"
        before2 = len([m for m in cli2.messages if m["text"] == only])
        assert srv.send_to_peer(peer1, 0x10, 0, 0, 0,
                               P.text_message_payload(only))
        deadline = time.time() + 4
        while time.time() < deadline and not any(
                m["text"] == only for m in cli1.messages):
            time.sleep(0.05)
        assert any(m["text"] == only for m in cli1.messages), cli1.messages[-3:]
        time.sleep(0.25)
        assert len([m for m in cli2.messages if m["text"] == only]) == before2
        assert srv.send_to_peer(("127.0.0.1", 1), 0x10, 0, 0, 0,
                                P.text_message_payload("x")) is False
    finally:
        for cli in (cli1, cli2):
            if cli is not None:
                cli.stop()
        srv.stop()


def test_teacher_broadcast_logs_every_send():
    """7777 广播：每次发送都写一条日志，多选频道发按位或掩码。"""
    import json
    import types
    from oseasy_toolkit.features.proto9003 import teacher as T

    logs = []
    sent = []

    class _FakeSock(object):
        def setsockopt(self, *args):
            pass

        def sendto(self, data, addr):
            sent.append(json.loads(data.decode("utf-8")))

        def close(self):
            pass

    orig = T.socket
    T.socket = types.SimpleNamespace(
        socket=lambda *a, **k: _FakeSock(), AF_INET=orig.AF_INET,
        SOCK_DGRAM=orig.SOCK_DGRAM, SOL_SOCKET=orig.SOL_SOCKET,
        SO_BROADCAST=orig.SO_BROADCAST)
    try:
        opts = T.TeacherOptions(
            broadcast_channel=(1 << 1) | (1 << 2), broadcast_ip="10.0.0.5",
            broadcast_interval=0.01)
        srv = T.TeacherServer(
            opts, on_log=lambda text, tag="info": logs.append(text))
        worker = threading.Thread(target=srv._broadcast_loop, daemon=True)
        worker.start()
        deadline = time.time() + 2.0
        while len(logs) < 3 and time.time() < deadline:
            time.sleep(0.01)
        srv._bcast_stop.set()
        worker.join(2.0)
    finally:
        T.socket = orig
    assert len(logs) >= 3, logs
    assert sent and all(item["channel"] == 6 for item in sent), sent[:3]
    assert "channel=6（频道 1、2）(#1)" in logs[0], logs[0]
    assert "channel=6（频道 1、2）(#2)" in logs[1], logs[1]
    assert "channel=6（频道 1、2）(#3)" in logs[2], logs[2]

    from oseasy_toolkit.app.gui.pages.teacher import _broadcast_mask

    class _Var(object):
        def __init__(self, value):
            self.value = value

        def get(self):
            return self.value

    try:
        _broadcast_mask(_Var(""))
        raise AssertionError("空频道应被拒绝")
    except ValueError:
        pass
    assert _broadcast_mask(_Var("1,2")) == 6
    assert _broadcast_mask(_Var("1、2")) == 6
