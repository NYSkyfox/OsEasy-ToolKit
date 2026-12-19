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
