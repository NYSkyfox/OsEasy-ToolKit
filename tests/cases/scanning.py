# -*- coding: utf-8 -*-
"""扫描与抓包：局域网扫描缓存/模式、抓包解码/过滤/上传与组播加入。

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







def test_scan_cache():
    import shutil
    import tempfile
    from oseasy_toolkit.features.discovery import scan_cache

    old = os.environ.get("OSEASY_CACHE_DIR")
    tmp = tempfile.mkdtemp(prefix="oseasy_cache_")
    os.environ["OSEASY_CACHE_DIR"] = tmp
    try:
        assert scan_cache.load() is None
        rows = [{"ip": "10.1.1.1", "mac": "aa:bb:cc:dd:ee:ff", "rtt_ms": 1.5,
                 "kind": "os-easy", "label": "Os-Easy 终端", "confidence": "高",
                 "evidence": ["mmpc"], "mmpc": "non-vdi", "liss": None,
                 "ports": {}, "detail": "9030 应答 non-vdi（本地桌面（非 VDI））"}]
        path = scan_cache.save(rows, cidr="10.1.1.0/24", mode="udp9030",
                               timeout=0.5, workers=64)
        assert os.path.isfile(path)
        data = scan_cache.load()
        assert data and data["count"] == 1 and data["cidr"] == "10.1.1.0/24"
        assert data["rows"][0]["ip"] == "10.1.1.1"
        got = scan_cache.settings()
        assert got.get("mode") == "udp9030" and got.get("cidr") == "10.1.1.0/24", got
        assert "10.1.1.0/24" in scan_cache.describe(data)
        # 损坏文件不应抛异常
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{ not json")
        assert scan_cache.load() is None
        assert scan_cache.settings() == {}
        scan_cache.save(rows, cidr="10.1.1.0/24", mode="udp9030")
        assert scan_cache.clear() is True
        assert scan_cache.load() is None
    finally:
        if old is None:
            os.environ.pop("OSEASY_CACHE_DIR", None)
        else:
            os.environ["OSEASY_CACHE_DIR"] = old
        shutil.rmtree(tmp, ignore_errors=True)




def test_scan_modes():
    """9030/8045 单探测模式：只靠协议应答判定在线，且详情可读。"""
    from oseasy_toolkit.features.discovery import facade as D

    assert "udp9030" in D.MODES and "udp8045" in D.MODES
    assert D.explain_mmpc("vdi") == "9030 应答 vdi（VDI 虚拟桌面）"
    assert D.explain_liss("failed").startswith("8045 应答 failed")
    assert "LissHelper" in D.explain_liss("failed")

    seen, _th = _udp_echo(19033, b"non-vdi", host="127.0.0.2")
    rows = D.scan(targets=["127.0.0.2"], mode="udp9030", timeout=1.0, workers=2,
                  mmpc_port=19033)
    assert rows and rows[0]["ip"] == "127.0.0.2", rows
    rec = rows[0]
    assert rec["evidence"] == ["mmpc"], rec
    assert rec["rtt_ms"] is None, "9030 模式不应发 ICMP"
    assert rec["label"] == "Os-Easy 终端" and rec["confidence"] == "高", rec
    assert "9030 应答 non-vdi" in rec["detail"] and "VDI" in rec["detail"], rec
    assert D.evidence_text(rec) == "9030"
    assert D.summarize(rows)["os-easy"] == 1
    text = D.format_table(rows)
    assert "Os-Easy 终端" in text and "9030" in text and "127.0.0.2" in text, text
    assert seen["data"]

    # 未知模式必须报错，避免静默使用错误模式
    try:
        D.scan(targets=["127.0.0.2"], mode="nope")
        raise AssertionError("bad mode should raise")
    except ValueError:
        pass




def test_scan_cache_clear_semantics():
    """R21：没有缓存文件时 clear() 也应返回 True（语义是"保证没有缓存"）。"""
    import shutil
    import tempfile

    from oseasy_toolkit.features.discovery import scan_cache

    old = os.environ.get("OSEASY_CACHE_DIR")
    tmp = tempfile.mkdtemp(prefix="oseasy_cache_")
    try:
        os.environ["OSEASY_CACHE_DIR"] = tmp
        assert scan_cache.load() is None
        assert scan_cache.clear() is True, "无缓存时 clear() 应返回 True"
        scan_cache.save([{"ip": "10.0.0.1"}])
        assert scan_cache.load() is not None
        assert scan_cache.clear() is True
        assert scan_cache.load() is None
    finally:
        if old is None:
            os.environ.pop("OSEASY_CACHE_DIR", None)
        else:
            os.environ["OSEASY_CACHE_DIR"] = old
        shutil.rmtree(tmp, ignore_errors=True)




def test_scan_custom_teacher_port():
    """教师端端口可配置：证据链与说明里的端口号必须跟着参数走，不能写死 9003。"""
    from oseasy_toolkit.features.discovery import facade as D

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.2", 19051))
    srv.listen(8)
    try:
        rows = D.scan(targets=["127.0.0.2"], mode="os-easy", timeout=0.3, workers=2,
                      teacher_port=19051)
        assert rows, "自定义教师端端口未识别"
        rec = rows[0]
        assert rec["evidence"] == ["teacher"], rec
        assert rec["ports"] == {"19051": "open"}, rec
        assert "19051 可连接" in rec["detail"], rec
        assert D.evidence_text(rec) == "19051", D.evidence_text(rec)
        assert "19051" in D.format_table(rows)
        # 旧缓存里固定键 "9003" 的记录仍要能显示
        legacy = {"ip": "10.0.0.9", "evidence": ["9003"], "ports": {"9003": "open"}}
        assert D.evidence_text(legacy) == "9003"
        # 默认端口下标签仍显示 9003
        default = {"ip": "10.0.0.9", "evidence": ["teacher"], "ports": {"9003": "open"}}
        assert D.evidence_text(default) == "9003"
    finally:
        srv.close()




def test_capture_decoders():
    """载荷识别：7777/8040/7778/8555-9100/9003 都要认得出关键字段。"""
    import struct
    from oseasy_toolkit.features.capture import decoders as D

    note = D.decode_7777(b'{"msg_id":"teacherip","channel":2,"teacher_ip":"10.0.0.5"}')
    assert "channel=2" in note and "teacher_ip=10.0.0.5" in note, note
    # 掩码 2 = 频道 1：解码串带上换算结果，别让人把掩码当频道念
    assert "频道 1" in note, note
    assert D.decode_7771(b"teacher 229.9.1.1") .startswith("7771")
    body = b'{"cmd":1}'
    note = D.decode_8040(struct.pack("<IIII", 500, 7, 8, len(body)) + body)
    assert "cmdType=500" in note and '{"cmd": 1}' in note, note
    # 7778 屏幕帧：16B 头 + Annex-B 起始码 + NAL 类型
    hdr = (b"\xAA\xBB" + struct.pack(">H", 0)
           + struct.pack("<HHHH", 3, 1920, 1080, 42)
           + struct.pack("<HH", 1920, 1080))
    assert len(hdr) == 16
    frame = hdr + b"\x00\x00\x00\x01\x65PAYLOAD"
    note = D.decode_7778(frame)
    assert "1920x1080" in note and "帧号=42" in note and "NAL=5" in note, note
    note = D.decode_8555_9100(struct.pack("<II", 12, 2) + b"abcd")
    assert "type=2" in note and "file-data" in note, note
    assert D.decode_http(b"GET /channel_register HTTP/1.1\r\n") == "HTTP GET /channel_register HTTP/1.1"
    # 9003 帧在流里解出命令名
    from oseasy_toolkit.core import protocol as PROTO
    frame = PROTO.build_frame(0x0E, 1, 2, None, b"hello")
    notes, rest = D.code_9003_frames(frame)
    assert notes and "cmd=0x0E" in notes[0] and rest == b"", (notes, rest)
    # 端口分派
    assert D.analyze("UDP", 1234, 7777, b'{"msg_id":"teacherip"}').startswith("7777")
    assert D.analyze("TCP", 1234, 8002, b"POST /match HTTP/1.1\r\n").startswith("HTTP")




def test_capture_ip_parse_and_pcap():
    """IP/UDP 解析 + pcap 写盘（含全局头与每包记录头）。"""
    import struct
    from oseasy_toolkit.features.capture import live

    # 手工拼一个 IPv4/UDP 包
    payload = b'{"msg_id":"teacherip"}'
    udp = struct.pack("!HHHH", 5555, 7777, 8 + len(payload), 0) + payload
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0,
                     socket.inet_aton("10.0.0.5"), socket.inet_aton("255.255.255.255")) + udp
    info = live.parse_ip_packet(ip)
    assert info["proto"] == "UDP" and info["src"] == "10.0.0.5"
    assert info["sport"] == 5555 and info["dport"] == 7777
    assert info["payload"] == payload, info["payload"]
    assert live.parse_ip_packet(b"\x00" * 10) is None
    assert live.parse_ip_packet(b"\x65" + b"\x00" * 30) is None       # 非 IPv4

    import tempfile
    tmp = tempfile.mkdtemp(prefix="oseasy_pcap_")
    path = os.path.join(tmp, "out.pcap")
    writer = live.PcapWriter(path)
    writer.write(1700000000.5, ip)
    writer.write(1700000001.25, ip)
    writer.close()
    raw = open(path, "rb").read()
    magic, vmaj, vmin, _tz, _sig, snap, link = struct.unpack("<IHHIIII", raw[:24])
    assert magic == 0xA1B2C3D4 and (vmaj, vmin) == (2, 4) and link == 101, (magic, link)
    assert snap == 65535
    off = 24
    recs = []
    while off < len(raw):
        sec, usec, incl, orig = struct.unpack("<IIII", raw[off:off + 16])
        recs.append((sec, usec, incl, orig))
        off += 16 + incl
    assert recs == [(1700000000, 500000, len(ip), len(ip)),
                    (1700000001, 250000, len(ip), len(ip))], recs
    assert off == len(raw)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)




def test_capture_engine_listen():
    """listen 模式真实收包：逐包回调、端口统计、文本日志落盘。"""
    import shutil
    import tempfile
    from oseasy_toolkit.features.capture import live

    got, events = [], []
    tmp = tempfile.mkdtemp(prefix="oseasy_cap_")
    path = os.path.join(tmp, "cap.log")
    cap = live.LiveCapture(mode="listen", ports="19077", out_path=path,
                           on_packet=got.append, on_event=events.append)
    info = cap.start()
    try:
        assert info["mode"] == "listen" and info["ports"] == [19077], info
        tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            tx.sendto(b'{"msg_id":"teacherip"}', ("127.0.0.1", 19077))
            tx.sendto(b"hello", ("127.0.0.1", 19077))
        finally:
            tx.close()
        deadline = time.time() + 3
        while len(got) < 2 and time.time() < deadline:
            time.sleep(0.05)
    finally:
        stats = cap.stop()
    assert len(got) == 2, got
    assert got[0]["proto"] == "UDP" and got[0]["dport"] == 19077
    assert stats["total"] == 2 and stats["bytes"] == len(b'{"msg_id":"teacherip"}') + 5, stats
    assert stats["by_port"] == {"UDP/19077": 2}, stats["by_port"]
    assert stats["out_path"] == path and os.path.isfile(path)
    text = open(path, encoding="utf-8").read()
    assert "UDP" in text and "HEX:" in text and "19077" in text, text[:200]
    assert any("19077" in e for e in events), events
    assert not cap.running
    shutil.rmtree(tmp, ignore_errors=True)




def test_capture_mode_guards():
    """raw 模式在非 Windows 上必须明确报错（而不是静默抓到 0 个包）。"""
    from oseasy_toolkit.features.capture import live

    assert "auto" in live.MODES and "raw" in live.MODES and "listen" in live.MODES
    try:
        live.LiveCapture(mode="nope")
        raise AssertionError("未知模式应报错")
    except ValueError:
        pass
    if not live.is_windows():
        cap = live.LiveCapture(mode="raw")
        try:
            cap.start()
            raise AssertionError("非 Windows 上 raw 模式应报错")
        except live.CaptureError as exc:
            assert "Windows" in str(exc), exc
        # auto 在非 Windows 上应退化为 listen，并在 notes 里说明
        cap2 = live.LiveCapture(mode="auto", ports="19078")
        info = cap2.start()
        try:
            assert info["mode"] == "listen", info
            assert any("listen" in n for n in info["notes"]), info["notes"]
        finally:
            cap2.stop()




def test_capture_no_default_endpoint():
    """抓包上传不许内置接收端地址：默认空串、源码无写死地址、空地址不得创建上传器（1.28.15）。"""
    import io
    import re as _re
    from oseasy_toolkit.features.capture import uploader

    assert uploader.DEFAULT_UPLOAD_URL == "", uploader.DEFAULT_UPLOAD_URL
    src = io.open(os.path.join(ROOT, "oseasy_toolkit", "features", "capture", "uploader.py"),
                  encoding="utf-8").read()
    assert not _re.search(r"https?://\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", src), \
        "uploader.py 里不该出现写死的 http 地址"
    try:
        uploader.BatchUploader("", "s")
    except ValueError:
        pass
    else:
        raise AssertionError("空地址必须拒绝创建上传器")


def test_capture_uploader():
    """批量上传：攒批、会话名进 query、含 hex、失败整批留队重试。"""
    import tempfile as _tf
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from oseasy_toolkit.features.capture import live
    from oseasy_toolkit.features.capture.uploader import (BatchUploader,
                                                          build_url,
                                                          format_record)

    # URL 拼接：保留原有 query
    assert build_url("http://h:8091/upload", "s1").endswith("/upload?name=s1")
    assert "a=1" in build_url("http://h:8091/upload?a=1", "s1")
    assert "name=s1" in build_url("http://h:8091/upload?a=1", "s1")
    # 记录格式
    rec = {"ts": 1700000000.25, "rel": 1.5, "proto": "UDP", "src": "10.0.0.5",
           "sport": 7777, "dst": "255.255.255.255", "dport": 7777, "length": 3,
           "note": "7777 频道广播 channel=2"}
    text = format_record(rec, b"{}")
    assert "UDP 10.0.0.5:7777" in text and "HEX: 7b7d" in text, text
    assert "7777 频道广播" in text, text
    # hex 截断
    long_text = format_record(rec, b"A" * 100, hex_cap=10)
    assert "截断 90 B" in long_text, long_text

    posts = []

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            posts.append((self.path, self.rfile.read(n).decode("utf-8", "replace")))
            if H.fail_first:
                H.fail_first -= 1
                self.send_response(500)
            else:
                self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

    H.fail_first = 1
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=lambda: srv.serve_forever(poll_interval=0.05), daemon=True).start()
    url = "http://127.0.0.1:%d/upload" % port
    try:
        up = BatchUploader(url, name="selftest", interval=0.05).start()
        for i in range(3):
            up.enqueue(dict(rec, rel=i * 0.1), b"{}")
        deadline = time.time() + 6
        while time.time() < deadline and len(posts) < 2:
            time.sleep(0.05)
        stats = up.close()
        assert "name=selftest" in posts[0][0], posts[0]
        # 第一次 500 -> 整批留队重试，第二次成功（内容不丢、不重复丢行）
        assert stats["failed"] == 1, stats
        assert stats["batches"] >= 1, stats
        bodies = "".join(body for _p, body in posts)
        assert bodies.count("UDP 10.0.0.5:7777") >= 3, bodies
        assert stats["pending"] == 0, stats
        # 非法地址必须早失败
        for bad in ("", "ftp://x/y", "not-a-url"):
            try:
                BatchUploader(bad)
                raise AssertionError("非法地址应报错: %r" % (bad,))
            except ValueError:
                pass
    finally:
        srv.shutdown()
        srv.server_close()

    # 引擎层：不给 upload_url 就不应该创建上传器（默认不外发）
    cap = live.LiveCapture(mode="listen", ports="19081")
    assert cap.upload_url is None
    info = cap.start()
    try:
        assert info.get("upload_url") is None and info.get("upload_name") is None, info
        assert cap.stats().get("upload") is None
    finally:
        cap.stop()




def test_ip_filter():
    """IP 过滤：单 IP / CIDR / 范围 / 排除语义 + 引擎实测 + CLI 参数。"""
    import socket as _sock
    from oseasy_toolkit.core.net import IpFilter, int_to_ipv4, ipv4_to_int
    from oseasy_toolkit.features.capture import live

    assert ipv4_to_int("10.13.0.66") == 0x0A0D0042
    assert int_to_ipv4(0x0A0D0042) == "10.13.0.66"
    assert ipv4_to_int("10.13.0.256") is None and ipv4_to_int("x") is None

    # 单端 match：是否"在这个范围里"
    cases = [("10.13.0.66", "10.13.0.66", True), ("10.13.0.66", "10.13.0.67", False),
             ("10.13.0.0/24", "10.13.0.200", True), ("10.13.0.0/24", "10.13.1.1", False),
             ("10.13.0.0/0", "8.8.8.8", True),
             ("10.0.0.5-20", "10.0.0.20", True), ("10.0.0.5-20", "10.0.0.21", False),
             ("10.0.0.5-10.0.0.9", "10.0.0.7", True),
             ("!10.13.0.1", "10.13.0.1", False), ("!10.13.0.1", "10.13.0.2", True),
             ("10.13.0.0/24,!10.13.0.1", "10.13.0.9", True),
             ("10.13.0.0/24,!10.13.0.1", "10.13.0.1", False)]
    for spec, ip, want in cases:
        assert IpFilter(spec).match(ip) is want, (spec, ip)
    assert bool(IpFilter("")) is False and IpFilter("").match("1.2.3.4") is True

    # 双端 matches：排除优先（任一端被排除即丢），允许任一端命中即可
    deny = IpFilter("!127.0.0.1")
    assert deny.matches("127.0.0.1", "45.0.0.1") is False
    assert deny.matches("45.0.0.1", "127.0.0.1") is False
    assert deny.matches("127.0.0.2", "45.0.0.1") is True
    allow = IpFilter("127.0.0.2")
    assert allow.matches("127.0.0.2", "127.0.0.1") is True
    assert allow.matches("127.0.0.1", "127.0.0.1") is False
    assert allow.matches("127.0.0.1", "127.0.0.2") is True
    assert IpFilter("10.13.0.0/24, !10.13.0.1").describe() == "10.13.0.0/24, !10.13.0.1"

    # 非法规则必须报错（不能静默当成"全都抓"）
    for bad in ("abc", "10.13.0.0/33", "10.0.0.300", "10.13.0.0/"):
        try:
            IpFilter(bad)
            raise AssertionError("非法规则应报错: %r" % (bad,))
        except ValueError:
            pass

    # 引擎实测：排除 127.0.0.1，只应抓到来自 127.0.0.2 的包，且计数增加
    got = []
    cap = live.LiveCapture(mode="listen", ports="19097", hosts="!127.0.0.1",
                           on_packet=got.append)
    assert cap.describe().endswith("IP=!127.0.0.1"), cap.describe()
    info = cap.start()
    assert info["hosts"] == "!127.0.0.1" and info["host_filter"] == "!127.0.0.1", info
    try:
        s1 = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        s1.sendto(b"blocked", ("127.0.0.1", 19097))
        s2 = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        s2.bind(("127.0.0.2", 0))
        s2.sendto(b"kept", ("127.0.0.1", 19097))
        s1.close()
        s2.close()
        deadline = time.time() + 3
        while time.time() < deadline and not got:
            time.sleep(0.05)
        time.sleep(0.3)
    finally:
        stats = cap.stop()
    assert len(got) == 1 and got[0]["src"] == "127.0.0.2", got
    assert stats["filtered"] >= 1, stats
    assert stats["total"] == 1, stats

    # 引擎：非法规则在构造时就要抛 ValueError（GUI/CLI 靠它提示）
    try:
        live.LiveCapture(mode="listen", hosts="bogus")
        raise AssertionError("非法 IP 规则应抛 ValueError")
    except ValueError:
        pass

    # CLI 参数存在且能解析
    from oseasy_toolkit.app.cli import build_parser
    ns = build_parser().parse_args(["capture", "--hosts", "10.13.0.0/24,!10.13.0.1"])
    assert ns.hosts == "10.13.0.0/24,!10.13.0.1"
    assert build_parser().parse_args(["capture"]).hosts == ""




def test_capture_multicast_join():
    """listen 模式必须真正加入组播组，否则 229.x 的屏幕广播收不到。"""
    import socket as _sock
    from oseasy_toolkit.features.capture import live

    # 组地址展开：显式指定 / 按网段推导
    assert live.expand_join_groups("239.255.42.9,239.255.42.10") == \
        ["239.255.42.9", "239.255.42.10"]
    derived = live.expand_join_groups(None, octets=[7])
    assert "229.9.7.200" in derived and "229.1.7.200" in derived, derived
    assert "229.229.7.200" in derived, derived
    for bad in ("not-an-ip", "229.9.1.999"):
        try:
            live.expand_join_groups(bad)
            raise AssertionError("非法组地址应报错: %r" % (bad,))
        except ValueError:
            pass

    # 真实收包：用回环网卡加入组播组并发送，必须能收到
    got = []
    cap = live.LiveCapture(mode="listen", ports="19099", join_groups="239.255.42.103",
                           join_iface="127.0.0.1", on_packet=got.append)
    info = cap.start()
    assert info["joined_groups"] == ["239.255.42.103"], info
    try:
        tx = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        try:
            tx.setsockopt(_sock.IPPROTO_IP, _sock.IP_MULTICAST_IF,
                          _sock.inet_aton("127.0.0.1"))
            tx.setsockopt(_sock.IPPROTO_IP, _sock.IP_MULTICAST_LOOP, 1)
            tx.sendto(b"multicast-payload", ("239.255.42.103", 19099))
        finally:
            tx.close()
        deadline = time.time() + 3
        while time.time() < deadline and not got:
            time.sleep(0.05)
    finally:
        stats = cap.stop()
    assert got, "加入组播组后仍未收到组播包"
    assert got[0]["length"] == len(b"multicast-payload"), got[0]
    assert stats["joined_groups"] == ["239.255.42.103"], stats

    # 关闭组播时不加入（--no-multicast 的语义）
    cap2 = live.LiveCapture(mode="listen", ports="19100", join_multicast=False)
    info2 = cap2.start()
    try:
        assert info2["joined_groups"] == [], info2
    finally:
        cap2.stop()


def test_environment_device_groups():
    """环境页设备扫描：本机多网段、过大网段收窄、教师机缓存复用与分组。"""
    from oseasy_toolkit.features.environment import devices as E

    rows = [
        {"ip": "192.168.1.23", "prefix": 24, "cidr": "192.168.1.0/24"},
        {"ip": "10.2.3.4", "prefix": 16, "cidr": "10.2.0.0/16"},
        {"ip": "192.168.1.50", "prefix": 24, "cidr": "192.168.1.0/24"},
    ]
    assert E.detect_subnets(lambda: rows) == ["192.168.1.0/24", "10.2.3.0/24"]

    # 只读首页缓存：不能触发 teachers_of / refresh_teachers 重新探测
    called = []
    orig = E.HOME.teachers_cached
    E.HOME.teachers_cached = lambda ttl=None: called.append(ttl) or {
        "items": [{"ip": "192.168.1.200", "channels": [2], "masks": [4]}],
        "count": 1, "at": 1.0, "text": "1 台教师机"}
    try:
        cache = E.cached_teachers()
    finally:
        E.HOME.teachers_cached = orig
    assert called == [E.HOME.TTL_DISPLAY]
    assert cache["count"] == 1
    assert "192.168.1.200（频道 2）" in E.describe_teachers("192.168.1.0/24", cache)
    assert "未发现" in E.describe_teachers("192.168.9.0/24", cache)
    assert "缓存未取得" in E.describe_teachers("192.168.1.0/24", None)
    # 旧缓存只有 ips/channels 时也能回填频道
    cache2 = E.normalize_teachers({"ips": ["192.168.1.201"],
                                   "channels": [5], "masks": [32]})
    assert E.teachers_in("192.168.1.0/24", cache2)[0]["channels"] == [5]
    assert E.teacher_for_ip("192.168.1.200", cache)["channels"] == [2]
    assert E.teacher_for_ip("192.168.1.99", cache) is None
    ordered = E.sort_devices("192.168.1.0/24", [
        {"ip": "192.168.1.21"}, {"ip": "192.168.1.200"},
        {"ip": "192.168.1.5"}], cache)
    assert [row["ip"] for row in ordered] == [
        "192.168.1.200", "192.168.1.5", "192.168.1.21"]

    seen, events = [], []

    def fake(cidr, **kw):
        seen.append(cidr)
        if cidr.startswith("10."):
            raise RuntimeError("网段不可达")
        return [{"ip": "192.168.1.200", "label": "Os-Easy 终端"}]

    groups = E.scan_groups(["192.168.1.0/24", "10.2.3.0/24"], scanner=fake,
                           on_group=lambda g: events.append(g["cidr"]))
    assert seen == ["192.168.1.0/24", "10.2.3.0/24"]
    assert [g["cidr"] for g in groups] == seen
    assert groups[0]["devices"][0]["ip"] == "192.168.1.200" and not groups[0]["error"]
    assert groups[1]["devices"] == [] and groups[1]["error"] == "网段不可达"
    assert events == seen

    stop = threading.Event()
    def one(cidr, **kw):
        stop.set()
        return []
    assert len(E.scan_groups(["192.168.1.0/24", "10.2.3.0/24"],
                             scanner=one, stop_event=stop)) == 1

    # ---- 环境页快捷操作 / 自定义 9030 报文 ----
    from oseasy_toolkit.features.environment import actions as A

    assert [label for _key, label in A.QUICK_ACTIONS] == [
        "退出学生端", "重启学生端", "停止网络管控", "停止移除屏幕广播"]
    restart = A.quick_preset("restart-student")
    assert [step["type"] for step in restart["steps"]] == [
        "quit-daemon", "kill-student", "daemon"]
    stop_cast = A.quick_preset("stop-screen-cast")
    assert [step["type"] for step in stop_cast["steps"]] == [
        "quit-daemon", "killallproc"]
    cmd3 = stop_cast["steps"][1]["cmd3"]
    for token in ("for /L %%i", "taskkill /F /IM MultiClient.exe",
                  "move /Y MultiClient.exe MultiClient.exe.bak",
                  "if not exist MultiClient.exe exit /B 0",
                  "taskkill /F /IM ScreenRender.exe"):
        assert token in cmd3, token
    assert A.quick_preset("exit-student")["steps"][0]["type"] == "quit-daemon"
    assert A.quick_preset("stop-net-control")["steps"][-1]["type"] == "killallproc"
    assert len(A.command_types()) == 19 and "killallproc" in A.command_types()
    assert [f["name"] for f in A.get_command("killallproc")["fields"]] == [
        "cmd3", "cmd1"]

    seen = {}
    orig_run = A.S.run_preset
    A.S.run_preset = lambda preset, host, **kw: seen.update(
        preset=preset, host=host) or []
    try:
        assert A.run_quick("192.168.1.200", "restart-student") == []
    finally:
        A.S.run_preset = orig_run
    assert seen["host"] == "192.168.1.200"
    assert seen["preset"]["key"] == "restart-student"

    seen = {}
    orig_send = A.S.send_one
    def fake_send(host, port, obj, **kw):
        seen.update(host=host, port=port, obj=obj, want_reply=kw.get("want_reply"))
        return {"error": "", "replies": []}
    A.S.send_one = fake_send
    try:
        A.send_custom("192.168.1.200", "killallproc", {"cmd3": "echo test"})
    finally:
        A.S.send_one = orig_send
    assert seen["host"] == "192.168.1.200" and seen["port"] == 9030
    assert seen["obj"]["type"] == "killallproc"
    assert seen["obj"]["cmd3"] == "echo test"
