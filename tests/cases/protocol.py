# -*- coding: utf-8 -*-
"""协议层：9003/9030/8045 的帧、回环、回包时序、载荷上限与两个反向通道工具。

从 tests/smoke.py 拆出（1.28.2）：原文件 5027 行塞了 109 个用例，改一处断言
要翻半屏。按主题分开之后单文件只装一个领域的用例，跳转与 review 都变短。
"""
from __future__ import annotations

from __future__ import annotations
import ast
import os
import socket
import subprocess
import sys
import threading
import time

from cases._shared import *  # noqa: F401,F403

def test_protocol():
    from oseasy_toolkit.core import protocol as P
    cases = [(0x18, 0, 0, None, P.enable_payload()),
             (0x1F4, 0, 0, None, P.policy_payload()),
             (0x2D, 0, 0, None, P.config_payload()),
             (0x59, 64, 0, 0, b"")]
    for cmd, f1, f2, f3, payload in cases:
        wire = P.build_frame(cmd, f1, f2, f3, payload)
        frames, rest = P.parse_frames(wire)
        assert not rest
        got = frames[0]
        assert got[0] == cmd and got[4] == payload
        assert len(wire) == 20 + len(payload)
    pol = P.policy_payload(server_ip="192.168.1.200")
    assert len(pol) == 140 and pol.endswith(b"\x00")
    assert len(P.student_identity_payload(ip="1.2.3.4")) > 0
    assert P.jpeg_size(b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x10\x00\x20" + b"\x00" * 4) == (32, 16)

def test_crypto():
    from oseasy_toolkit.features.patch.crypto import Des, decrypt, encrypt
    ct = Des(bytes.fromhex("133457799BBCDFF1")).ecb(bytes.fromhex("0123456789ABCDEF"))
    assert ct.hex().upper() == "85E813540F0AB405"
    pp = "1e7b44beea882d13" * 4
    blob = bytes.fromhex(encrypt(b"12345678", pp))
    assert len(blob) == 48 and decrypt(blob, pp) == b"12345678"

def test_9003_loopback():
    from oseasy_toolkit.core import protocol as P
    from oseasy_toolkit.features.proto9003 import student as S
    from oseasy_toolkit.features.proto9003 import teacher as T
    import tempfile
    jpeg = b"\xff\xd8" + b"tiny-jpeg-fixture" + b"\xff\xd9"
    fd, jpeg_path = tempfile.mkstemp(suffix=".jpg")
    with os.fdopen(fd, "wb") as fh:
        fh.write(jpeg)
    events = {"in": [], "out": []}
    students = []
    thumbs = []
    srv = T.TeacherServer(
        T.TeacherOptions(listen="127.0.0.1:0", handshake=True, handshake_gap=0.0,
                         policy="clear", heartbeat=0, teacher_ip="127.0.0.1"),
        on_frame=lambda d, c, f1, f2, f3, p, note="": events[d].append(c),
        on_log=lambda *_a, **_k: None)
    # 端口 0 不支持，改为固定高位端口
    srv.stop_evt  # noqa: B018
    srv = T.TeacherServer(
        T.TeacherOptions(listen="127.0.0.1:19003", handshake=True, handshake_gap=0.0,
                         policy="clear", heartbeat=0, teacher_ip="127.0.0.1"),
        on_frame=lambda d, c, f1, f2, f3, p, note="": events[d].append(c),
        on_student=lambda info, peer: students.append(info),
        on_thumb=lambda peer, f1, payload: thumbs.append((peer, f1, payload)),
        on_log=lambda *_a, **_k: None)
    srv.start()
    try:
        cli = S.StudentClient(S.StudentOptions(
            server="127.0.0.1:19003", ip="127.0.0.1", user="tester", pc="LAB",
            mac="02:00:00:00:00:01", heartbeat=0, allow_exec=False,
            jpeg_path=jpeg_path),
            on_log=lambda *_a, **_k: None)
        cli.start()
        deadline = time.time() + 8
        while time.time() < deadline and not srv.clients:
            time.sleep(0.05)
        assert srv.clients, "student did not connect"
        deadline = time.time() + 3
        while time.time() < deadline and (not students or 0x1F4 not in cli.seen
                                           or 0x18 not in cli.seen
                                           or 0x5C not in cli.seen):
            time.sleep(0.02)
        assert 0x18 in cli.seen and 0x74 in cli.seen, cli.seen
        assert 0x5C in cli.seen, cli.seen          # 官方学生端靠 0x5C 触发登录帧
        assert 0x1F4 in cli.seen, cli.seen
        assert students, "教师端未收到/解析学生 cmd 0x06 身份"
        assert students[0]["pc"] == "LAB" and students[0]["user"] == "tester", students[0]
        assert students[0]["ip"] == "127.0.0.1", students[0]
        srv.send(0x57, 0, 1, None, P.path_request_payload(r"C:\Windows"))
        deadline = time.time() + 4
        while time.time() < deadline and 0x58 not in events["in"]:
            time.sleep(0.05)
        assert 0x58 in events["in"], events
        # 缩略图请求 0x59 -> 学生回 0x2B -> 教师端 on_thumb 回调带 peer 与 JPEG
        srv.send(0x59, 64, 0, None, b"")
        deadline = time.time() + 4
        while time.time() < deadline and not thumbs:
            time.sleep(0.05)
        assert thumbs, "教师端未收到缩略图 0x2B"
        assert thumbs[0][1] == 64 and thumbs[0][2].startswith(b"\xff\xd8"), thumbs[0][:2]
        assert thumbs[0][2] == jpeg
        cli.stop()
        # R6：学生断开后服务端必须释放连接与线程，clients 不能只增不减
        def _sessions():
            return [t for t in threading.enumerate() if t.name == "session"]

        deadline = time.time() + 6
        while time.time() < deadline and (srv.clients or _sessions()):
            time.sleep(0.05)
        assert not srv.clients, "断开后 clients 未清空: %r" % (srv.clients,)
        assert not _sessions(), "会话线程未退出"
    finally:
        srv.stop()
        try:
            os.unlink(jpeg_path)
        except OSError:
            pass


def test_teacher_policy_and_commands():
    """9003 教师页业务映射：策略位、常用方案、快捷命令修正。"""
    from oseasy_toolkit.domain.commands import commands9003 as Q
    from oseasy_toolkit.features.proto9003 import policy as POL

    ctrl, acts = POL.compose("禁止外网", "黑名单模式", "开启 USB 管控",
                             "开启外设开关")
    assert ctrl == (POL.POLICY_TYPE_BITS | POL.BIT_NET_DISABLE |
                    POL.BIT_APP_BLACK | POL.BIT_APP_LIMIT_ENABLE |
                    POL.BIT_USB_ENABLE | POL.BIT_FBD_ASSETS), hex(ctrl)
    assert acts == ["禁止外网", "程序黑名单", "开启 USB 管控", "外设开关"], acts
    ctrl2, _ = POL.compose("不限制", "停止管控", "停止 USB 管控", "不启用")
    assert ctrl2 == (POL.POLICY_TYPE_BITS | POL.BIT_APP_STOP |
                     POL.BIT_USB_DISABLE), hex(ctrl2)
    assert POL.preset_values("程序黑名单管控") == {"app_mode": "黑名单模式"}
    assert POL.preset_values("全部解除") == {
        "net_mode": "不限制", "app_mode": "不启用", "usb_mode": "不启用",
        "fbd_mode": "不启用"}
    apps = POL.apps_from_text("C:\\a.exe\n C:\\b.exe \n", "允许运行")
    assert apps == [{"app": "C:\\a.exe", "act": "0"},
                    {"app": "C:\\b.exe", "act": "0"}], apps

    # 文本消息是 0x0A（旧页面误写成 0x10 challenge）；身份请求 0x5C；键盘锁 f1=0/1
    assert Q.QUICK_BY_KEY["text-message"][2] == 0x0A
    assert Q.QUICK_BY_KEY["identity-request"][2] == 0x5C
    assert Q.QUICK_BY_KEY["keyboard-lock"][3] == 0
    assert Q.QUICK_BY_KEY["keyboard-unlock"][3] == 1


def test_9003_multi_student():
    """伪教师端允许多个学生同时连接，并分别完成登录身份解析。"""
    from oseasy_toolkit.features.proto9003 import student as S
    from oseasy_toolkit.features.proto9003 import teacher as T
    students = []
    srv = T.TeacherServer(
        T.TeacherOptions(listen="127.0.0.1:19005", handshake=True,
                         handshake_gap=0.0, heartbeat=0,
                         teacher_ip="127.0.0.1"),
        on_student=lambda info, peer: students.append((info, peer)),
        on_log=lambda *_a, **_k: None)
    srv.start()
    cli1 = cli2 = None
    try:
        cli1 = S.StudentClient(S.StudentOptions(
            server="127.0.0.1:19005", ip="127.0.0.1", user="u1", pc="PC-A",
            mac="02:00:00:00:00:0a", seat=1, heartbeat=0),
            on_log=lambda *_a, **_k: None)
        cli2 = S.StudentClient(S.StudentOptions(
            server="127.0.0.1:19005", ip="127.0.0.1", user="u2", pc="PC-B",
            mac="02:00:00:00:00:0b", seat=2, heartbeat=0),
            on_log=lambda *_a, **_k: None)
        cli1.start()
        cli2.start()
        deadline = time.time() + 6
        while time.time() < deadline and (len(srv.clients) < 2 or len(students) < 2):
            time.sleep(0.05)
        assert len(srv.clients) == 2, len(srv.clients)
        names = {one[0].get("pc") for one in students}
        assert names == {"PC-A", "PC-B"}, names
        assert 0x5C in cli1.seen and 0x5C in cli2.seen
        cli1.stop()
        cli2.stop()
        deadline = time.time() + 5
        while time.time() < deadline and srv.clients:
            time.sleep(0.05)
        assert not srv.clients, srv.clients
    finally:
        for one in (cli1, cli2):
            if one is not None:
                one.stop()
        srv.stop()

def test_9030_loopback():
    from oseasy_toolkit.features.udp import mmpc9030 as S
    seen, th = _udp_echo(19030, b"non-vdi")
    res = S.send_one("127.0.0.1", 19030, {"type": "desktop-type"}, timeout=2, want_reply=True, drain=False)
    th.join(6)
    assert seen["data"], "no payload received"
    assert b'"type":"desktop-type"' in seen["data"]
    assert res["replies"] and res["replies"][0]["text"] == "non-vdi"

def test_8045_loopback():
    from oseasy_toolkit.features.udp import lisshelper as LS
    seen, th = _udp_echo(19045, b"success")
    res = LS.send_one("127.0.0.1", 19045, {"type": "check-liss-sdk"}, timeout=2, want_reply=True, drain=False)
    th.join(6)
    assert seen["data"] and b'"type":"check-liss-sdk"' in seen["data"]
    assert res["replies"] and res["replies"][0]["text"] == "success"

def test_reply_early_break():
    """收到回包后不应再空等满超时（旧实现要等满 timeout，GUI 会假死）。"""
    from oseasy_toolkit.features.udp import mmpc9030 as S

    ok, _th = _udp_echo(19038, b"vdi", host="127.0.0.1")
    t0 = time.time()
    res = S.send_one("127.0.0.1", 19038, {"type": "desktop-type"},
                     timeout=1.2, want_reply=True, drain=False)
    fast = time.time() - t0
    assert res["replies"] and res["replies"][0]["text"] == "vdi", res
    assert fast < 0.5, "drain=False 用时 %.2fs，仍然在等满超时" % fast
    assert ok["data"]

    ok2, _th2 = _udp_echo(19039, b"vdi", host="127.0.0.1")
    t0 = time.time()
    res2 = S.send_one("127.0.0.1", 19039, {"type": "desktop-type"},
                      timeout=0.6, want_reply=True, drain=True)
    slow = time.time() - t0
    assert res2["replies"], res2
    assert slow >= 0.5, "drain=True 应保持原来的行为（收满窗口），实测 %.2fs" % slow
    assert ok2["data"]

def test_protocol_library():
    """协议库：工具当前未调用、但抓包验证过的帧构造器（字节级覆盖，防止被当死代码删掉）。"""
    import json as _json
    import struct as _struct

    from oseasy_toolkit.core import protocol as P

    hb = P.heartbeat_frame()
    assert len(hb) == 20 and _struct.unpack_from("<II", hb, 0) == (16, 0x59), hb

    bc = P.broadcast_payload(channel=2, teacher_ip="10.0.0.1", checksum=123456)
    assert bc.startswith(b'{\n "channel" : 2,') and b'"msg_id" : "teacherip"' in bc, bc[:48]
    assert b'"teacher_ip" : "10.0.0.1"' in bc, bc

    si = _json.loads(P.student_info_payload("10.0.0.9", "张三").decode("utf-8"))
    assert set(si) == {"curflowernum", "ip", "name", "totalflowernum"}, si
    assert si["ip"] == "10.0.0.9" and si["name"] == "张三", si

    assert P.file_data_record(b"AB") == (_struct.pack("<II", 10, 2)
                                         + _struct.pack("<I", 2) + b"AB")
    assert P.file_end_record() == _struct.pack("<II", 4, 4)
    resp = P.file_response_payload(1320)
    assert len(resp) == 1320 and _struct.unpack_from("<I", resp, 0)[0] == 3
    assert P.file_data_header_record(1234, name="a.py")[:8] == _struct.pack("<II", 20, 0)
    offer = P.file_offer_payload(name="a.py", path=r"C:\x")
    assert offer.startswith(P.utf16("a.py")) and P.utf16(r"C:\x") in offer

def test_frame_resync():
    """R24：畸形帧必须重同步，且 rest 不能无界增长（否则流里混一个坏字节就永久解不出帧）。"""
    import struct as _struct

    from oseasy_toolkit.core import protocol as P

    good = P.build_frame(0x59, 64, 0, 0)
    frames, rest = P.parse_frames(b"\xde\xad\xbe\xef" + good)
    assert [f[0] for f in frames] == [0x59], (frames, rest)

    garbage = _struct.pack("<I", 0x7FFFFFFF) + b"\x00" * 64
    frames2, rest2 = P.parse_frames(garbage)
    assert frames2 == [] and len(rest2) <= P.MAX_BUFFER, (len(frames2), len(rest2))

    two = good + P.build_frame(0x06, 0, 0, 0, b"x" * 10) + b"\x10\x00\x00"
    frames3, rest3 = P.parse_frames(two)
    assert [f[0] for f in frames3] == [0x59, 0x06], frames3
    assert rest3 == b"\x10\x00\x00", rest3

def test_8045_no_wait_when_no_reply():
    """R51：8045 不收回包时必须立即返回，不能再固定空等 0.35 秒。"""
    from oseasy_toolkit.domain.commands import lisshelper8045 as L
    from oseasy_toolkit.features.udp import lisshelper as LS

    sink = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sink.bind(("127.0.0.1", 0))
    port = sink.getsockname()[1]
    try:
        obj = LS.build_payload(L.get("check-liss-sdk"), {})
        started = time.time()
        res = LS.send_one("127.0.0.1", port, obj, timeout=1.0, want_reply=False)
        cost = time.time() - started
        assert res["sent"] and not res["error"], res
        assert cost < 0.25, "want_reply=False 仍等了 %.2fs" % cost
    finally:
        sink.close()

def test_payload_limits_single_source():
    """报文上限只有一份定义（core/limits.py），且 9030/8045 仍是各自的协议值。"""
    from oseasy_toolkit.core import limits
    from oseasy_toolkit.features.udp import lisshelper as LS, mmpc9030 as M
    from oseasy_toolkit.regress import runner

    assert limits.MMPC9030_MAX_PAYLOAD == 1023
    assert limits.LISSHELPER8045_MAX_PAYLOAD == 1024
    assert M.MAX_PAYLOAD is limits.MMPC9030_MAX_PAYLOAD
    assert runner.MAX_PAYLOAD is limits.MMPC9030_MAX_PAYLOAD
    assert LS.MAX_PAYLOAD is limits.LISSHELPER8045_MAX_PAYLOAD
    # 消息文案保持原样（9030 带"服务端会丢弃"，8045 不带）
    big = {"type": "x", "pad": "A" * 1100}
    ok, size, msg = M.check_payload(big)
    assert not ok and size > 1023 and "服务端会丢弃" in msg, msg
    ok, size, msg = LS.check_payload(big)
    assert not ok and size > 1024 and msg == "报文 %d 字节，超过上限 1024" % size, msg
    # 9030 与 8045 共用同一份序列化
    assert M.serialize is LS.serialize and M.payload_bytes is LS.payload_bytes

def test_port_table():
    """端口表是唯一来源：数量、协议、范围解析、说明齐全。"""
    from oseasy_toolkit.core import ports as P

    assert len(P.PORTS) == 26, len(P.PORTS)
    assert len(P.udp_ports()) + len(P.tcp_ports()) == 26
    assert P.PORTS == [(p, proto, d) for p, proto, d in P.PORTS]
    for port, proto, desc in P.PORTS:
        assert proto in ("udp", "tcp"), (port, proto)
        assert 0 < port <= 65535 and desc, (port, desc)
        assert P.describe(port) == desc and P.proto_of(port) == proto
    assert P.describe(999999) == "" and P.proto_of(999999) == ""
    # 关键端口都在表里
    for port in (7777, 7771, 7778, 8040, 8045, 9003, 9030, 8002, 8555, 9100):
        assert port in P.PORT_SET, port
    # 解析：逗号 + 范围 + 容错 + 空值回退
    assert P.normalize_ports("7777,8040-8042") == {7777, 8040, 8041, 8042}
    assert P.normalize_ports("7777 8040") == {7777, 8040}
    assert P.normalize_ports("abc,,") == set(P.PORT_SET)
    assert P.normalize_ports("") == set(P.PORT_SET)
    assert P.normalize_ports(None) == set(P.PORT_SET)
    assert P.normalize_ports("", default=[1234]) == {1234}
    assert P.normalize_ports([7777]) == {7777}


def test_teacher_heartbeat_cadence():
    """官方缩略图请求节奏：建连后 3s 首拍，之后按心跳周期（默认 5s）重复。"""
    from oseasy_toolkit.features.proto9003 import teacher as T

    class _Stop(object):
        def __init__(self):
            self.calls = []
            self.flag = False

        def is_set(self):
            return self.flag

        def wait(self, timeout):
            self.calls.append(round(float(timeout), 3))
            if len(self.calls) >= 2:
                self.flag = True
                return True
            return False

    class _Srv(T.TeacherServer):
        def __init__(self, opts):
            self.opts = opts
            self.stop_evt = _Stop()
            self.sent = []

        def send_raw(self, conn, wire, note=""):
            self.sent.append((wire, note))

    opts = T.TeacherOptions(heartbeat=5.0, heartbeat_delay=3.0)
    assert abs(opts.heartbeat - 5.0) < 1e-9
    assert abs(opts.heartbeat_delay - 3.0) < 1e-9
    srv = _Srv(opts)
    srv._heartbeat_loop("conn", time.monotonic())
    assert len(srv.sent) == 1, srv.sent
    assert srv.stop_evt.calls[0] > 2.8, srv.stop_evt.calls
    assert abs(srv.stop_evt.calls[1] - 5.0) < 1e-6, srv.stop_evt.calls
    # 小周期时首拍不超过周期，测试与自定义间隔都不会额外等 3 秒
    srv2 = _Srv(T.TeacherOptions(heartbeat=0.2, heartbeat_delay=3.0))
    srv2._heartbeat_loop("conn", time.monotonic())
    assert srv2.stop_evt.calls[0] <= 0.2, srv2.stop_evt.calls
