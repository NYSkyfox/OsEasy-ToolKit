# -*- coding: utf-8 -*-
"""反向通道：Liss 载荷、崩溃引擎、教师机发现、直播协议与播放器。

这些都是「另一条通道」的协议，与 9003/9030/8045 的主帧格式不是一回事，
失败时的排查手段也不同，所以单独一块。
"""
from __future__ import annotations

import ast
import os
import socket
import subprocess
import sys
import threading
import time
from cases._shared import *  # noqa: F401,F403

from cases._shared import *  # noqa: F401,F403





def test_liss_build_payload_matches_legacy():
    """8045 构造器统一到 domain.payloads 后，除"纯空白 str 视为未填"外与旧实现等价。"""
    import itertools
    from oseasy_toolkit.domain.commands import lisshelper8045 as L
    from oseasy_toolkit.features.udp import lisshelper as LS

    def legacy(cmd, values):
        def as_bool(raw, name):
            if raw is None:
                return False
            if isinstance(raw, bool):
                return raw
            if isinstance(raw, (int, float)):
                return bool(raw)
            text = str(raw).strip().lower()
            if text in ("1", "true", "yes", "on"):
                return True
            if text in ("", "0", "false", "no", "off"):
                return False
            raise ValueError("字段 %s 需要布尔值，得到 %r" % (name, raw))
        obj = {"type": cmd["type"]}
        for f in cmd["fields"]:
            name = f["name"]
            kind = f.get("type") or f.get("kind") or "str"
            raw = values.get(name, f.get("default"))
            if kind == "bool":
                obj[name] = as_bool(raw, name)
            elif kind == "int":
                try:
                    obj[name] = int(str(raw).strip(), 0)
                except (TypeError, ValueError):
                    raise ValueError("字段 %s 需要整数，得到 %r" % (name, raw))
            elif kind == "choice":
                text = "" if raw is None else str(raw)
                choices = list(f.get("choices") or [])
                if choices and text not in choices:
                    raise ValueError("字段 %s 必须是 %s 之一，得到 %r"
                                     % (name, "/".join(choices), text))
                obj[name] = text
            else:
                obj[name] = "" if raw is None else str(raw)
        return obj

    def outcome(fn, cmd, values):
        try:
            got = fn(cmd, values)
            # 唯一刻意统一的规则：纯空白字符串按"未填"处理（旧实现会把空格发出去）
            return ("ok", tuple(sorted((k, "" if isinstance(v, str) and not v.strip() else v)
                                       for k, v in got.items())))
        except Exception as exc:                                  # noqa: BLE001
            return ("err", str(exc))

    grid = [None, "", "  ", 0, 1, True, False, "5", "0x10", "TRUE", "off", "abc"]
    cases = 0
    for cmd in L.COMMANDS:
        names = [f["name"] for f in cmd["fields"]]
        combos = (itertools.product(grid, repeat=len(names)) if len(names) <= 2
                  else [tuple([v] * len(names)) for v in grid])
        for combo in combos:
            values = dict(zip(names, combo))
            cases += 1
            a, b = outcome(legacy, cmd, values), outcome(LS.build_payload, cmd, values)
            assert a == b, (cmd["type"], values, a, b)
    assert cases > 100, cases
    # 未填的 choice 仍然要报错（不能静默发出空枚举值）
    bad = {"type": "send-broadcast-type", "fields": [
        {"name": "broadcasttype", "type": "choice", "choices": ["a"], "default": None}]}
    try:
        LS.build_payload(bad, {})
        raise AssertionError("blank choice should raise")
    except ValueError as exc:
        assert "必须是" in str(exc), exc





# --------------------------------------------------------------------------
# 高级页：崩溃载荷 / 崩溃引擎 / 教师机 IP 发现
# --------------------------------------------------------------------------
def test_teacher_finder():
    """教师机 IP 发现：报文解析、频道过滤、core.conf、真实 UDP 回环。"""
    import json as _json
    import socket as _s
    import tempfile
    import threading as _t
    import time as _time
    from oseasy_toolkit.features.discovery import teacher_finder as F

    ok = '{"channel":8,"checksum":1,"msg_id":"teacherip","teacher_ip":"192.168.1.200"}'
    assert F.parse_teacherip(ok)["teacher_ip"] == "192.168.1.200"
    assert F.parse_teacherip(ok.encode("utf-8"), expected_channel=8) is not None
    assert F.parse_teacherip(ok, expected_channel=4) is None       # 频道不匹配
    assert F.parse_teacherip('{"msg_id":"other","teacher_ip":"1.2.3.4"}') is None
    assert F.parse_teacherip('{"msg_id":"teacherip"}') is None
    assert F.parse_teacherip("not json") is None
    assert F.parse_teacherip(
        '{"msg_id":"teacherip","teacher_ip":"1.2.3.4"}', expected_channel=8
    )["teacher_ip"] == "1.2.3.4"      # 报文没有 channel 字段时不过滤
    # 报文里的 channel 是掩码：8 -> 频道 3（1.42.0 起解析结果一并给出频道号）
    parsed = F.parse_teacherip(ok)
    assert parsed["channel"] == 8 and parsed["channel_no"] == 3, parsed
    assert "频道 3" in parsed["channel_text"], parsed

    assert F.is_lan_ip("192.168.1.5") and F.is_lan_ip("10.1.2.3")
    assert F.is_lan_ip("172.20.1.1") and F.is_lan_ip("169.254.1.1")
    assert not F.is_lan_ip("127.0.0.1") and not F.is_lan_ip("8.8.8.8")
    assert not F.is_lan_ip("172.32.1.1") and not F.is_lan_ip("") and not F.is_lan_ip("1.2.3")

    tmp = tempfile.mkdtemp(prefix="oseasy_conf_")
    os.makedirs(os.path.join(tmp, "skin"))
    with open(os.path.join(tmp, "skin", "core.conf"), "w", encoding="utf-8") as fh:
        fh.write("xxx/channel/3/yyy")
    found = F.read_channel(tmp)
    assert found and found["n"] == 3 and found["mask"] == 8, found
    expected, text = F.resolve_channel("auto", student_dir=tmp)
    assert expected == 8 and "8" in text, (expected, text)
    assert F.resolve_channel("off")[0] is None
    assert F.resolve_channel("mask", "4")[0] == 4            # 掩码原值（调试用）
    assert F.resolve_channel("channel", "3")[0] == 8         # 界面填的是频道号
    assert "频道 3" in F.resolve_channel("channel", "3")[1]
    for bad in ("abc", "", "31", "-1"):
        try:
            F.resolve_channel("channel", bad)
        except ValueError:
            pass
        else:
            raise AssertionError("非法频道号未被拒：%r" % (bad,))

    # 掩码 ⇄ 频道号：7777 报文里的 channel 是 2 的频道次方（频道 2 就是 4）
    from oseasy_toolkit.core import channel as CH
    assert [CH.mask_of(n) for n in (1, 2, 3, 4)] == [2, 4, 8, 16]
    assert CH.channels_of(4) == [2] and CH.channels_of(12) == [2, 3]
    assert CH.channels_of(0) == [] and CH.channels_of(None) == []
    assert CH.channel_of(8) == 3 and CH.channel_of(12) is None
    assert CH.describe(4) == "频道 2（掩码 4）"
    assert CH.describe(4, with_mask=False) == "频道 2"
    assert CH.describe(0).startswith("未指定") and CH.describe(None) == "未知频道"
    assert CH.parse_channel(" 频道 3 ") == 3 and CH.parse_channel("3") == 3
    try:
        CH.mask_of(31)
    except ValueError:
        pass
    else:
        raise AssertionError("频道号 31 越界未被拒")
    try:
        F.resolve_channel("mask", "abc")
    except ValueError:
        pass
    else:
        raise AssertionError("非法频道掩码未被拒")

    # 真实 UDP 回环：模拟教师端往本机临时端口发 teacherip 广播
    probe = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    msg = _json.dumps({"channel": 8, "checksum": 100, "msg_id": "teacherip",
                       "teacher_ip": "192.168.1.200"})

    def sender():
        _time.sleep(0.1)
        s = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
        try:
            for _ in range(6):
                try:
                    s.sendto(msg.encode("utf-8"), ("127.0.0.1", port))
                except OSError:
                    pass
                _time.sleep(0.1)
        finally:
            s.close()

    _t.Thread(target=sender, daemon=True).start()
    res = F.find_teacher(timeout=2.0, port=port, require_lan=False)
    assert res.ok and res.ip == "192.168.1.200", res.to_dict()
    assert res.reason == F.REASON_OK and res.channel == 8
    assert "教师机" in res.describe()

    # 频道不匹配：不能只说"超时"，要能说清"听到了但频道不对"
    _t.Thread(target=sender, daemon=True).start()
    res2 = F.find_teacher(timeout=0.6, port=port, expected_channel=4,
                          require_lan=False)
    assert not res2.ok and res2.reason == F.REASON_MISMATCH, res2.to_dict()
    assert res2.seen and res2.seen[0]["channel"] == 8, res2.seen
    assert "频道" in res2.describe()

    # 可中断：stop_evt 置位后立刻返回
    import threading as _th
    stop_evt = _th.Event()
    stop_evt.set()
    res3 = F.find_teacher(timeout=5.0, port=port, require_lan=False, stop_evt=stop_evt)
    assert not res3.ok and res3.reason == F.REASON_STOPPED, res3.to_dict()
    assert res3.elapsed < 1.0, res3.elapsed




def test_livecast_protocol():
    """广播画面直连：分片解析/重组/TS 封装 + 本地 HTTP 出流（全在回环完成）。"""
    import struct
    import urllib.request
    from oseasy_toolkit.domain import castproto
    from oseasy_toolkit.features.screencast import live as livecast

    # 组播组推导与校验
    assert livecast.group_for_teacher("192.168.1.200") == "229.1.1.200"
    # 与现场抓包实到数据对齐（192.168.0.200 的视频组就是 229.1.0.200:7778）
    assert livecast.group_for_teacher("192.168.0.200") == "229.1.0.200"
    assert livecast.DEFAULT_UDP_PORT == 7778, livecast.DEFAULT_UDP_PORT
    assert livecast.group_for_teacher("10.69.46.23") == "229.1.46.23"
    assert livecast.group_for_teacher("10.1.2.3", "229.9.61.65") == "229.9.61.65"
    for bad in ("", "1.2.3", "300.1.1.1"):
        try:
            livecast.group_for_teacher(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("非法教师 IP 未被拒: %r" % (bad,))
    try:
        livecast.group_for_teacher("10.1.2.3", "8.8.8.8")
    except ValueError:
        pass
    else:
        raise AssertionError("非组播地址未被拒")

    # 分片解析
    body = b"payload"
    # 头 = magic/index/count/width/height/seq/disp_w/disp_h（+12/+14 是显示宽高，不是保留位）
    head = struct.pack("<8H", castproto.MAGIC, 1, 3, 640, 480, 7, 800, 600)
    piece = castproto.parse_fragment(head + body)
    assert piece and piece["index"] == 1 and piece["count"] == 3, piece
    assert piece["width"] == 640 and piece["seq"] == 7 and piece["body"] == body, piece
    assert piece["disp_width"] == 800 and piece["disp_height"] == 600, piece
    assert castproto.FRAGMENT_BYTES == 1400, castproto.FRAGMENT_BYTES
    for bad in (b"", b"\x00" * 8, struct.pack("<8H", 0x1234, 0, 1, 640, 480, 0, 0, 0) + b"x",
                struct.pack("<8H", castproto.MAGIC, 5, 3, 640, 480, 0, 0, 0) + b"x"):
        assert castproto.parse_fragment(bad) is None, bad

    def make_frame(payload, seq, width=640, height=480, chunk=castproto.FRAGMENT_BYTES):
        """把一帧切成若干分片（分片上限照样本的 1400）。"""
        parts = [payload[i:i + chunk] for i in range(0, len(payload), chunk)] or [b""]
        packets = [struct.pack("<8H", castproto.MAGIC, index, len(parts), width, height,
                               seq & 0xFFFF, width, height) + part
                   for index, part in enumerate(parts)]
        return packets

    sps = b"\x00\x00\x00\x01\x67\x42\x00\x1e"
    pps = b"\x00\x00\x00\x01\x68\xce\x3c\x80"
    idr = b"\x00\x00\x00\x01\x65" + bytes(range(60)) * 40
    key_frame = sps + pps + idr
    p_frame = b"\x00\x00\x00\x01\x41" + bytes(range(30)) * 20

    # 重组：关键帧之前的帧必须被丢掉
    reasm = castproto.Reassembler()
    got = []
    for packet in make_frame(p_frame, 1):
        got.extend(reasm.push(packet))
    assert got == [], "关键帧之前的帧不应吐出"
    assert reasm.skipped >= 1, reasm.skipped
    for packet in make_frame(key_frame, 2):
        got.extend(reasm.push(packet))
    assert len(got) == 1 and got[0].key, got
    assert got[0].width == 640 and got[0].data == key_frame, got[0]
    for packet in make_frame(p_frame, 3):
        got.extend(reasm.push(packet))
    assert len(got) == 2 and not got[1].key, got

    # 关键帧逃生：一直没有关键帧，等够 KEY_WAIT_LIMIT 后也要放行（否则新会话会干等）
    late = castproto.Reassembler()
    clock = [0.0]
    out = []
    for index in range(6):
        stamp = clock[0]
        for packet in make_frame(p_frame, 100 + index):
            out.extend(late.push(packet, now=stamp))
        clock[0] += castproto.KEY_WAIT_LIMIT / 2.0
    assert out, "等够时间后应当放行非关键帧"
    assert late.keyless >= 1, late.keyless
    assert late.skipped >= 1, late.skipped

    # 序号回绕与跳变
    reasm2 = castproto.Reassembler()
    seq = 0xFFFF
    for packet in make_frame(key_frame, seq):
        reasm2.push(packet)
    for packet in make_frame(p_frame, 0):
        out = reasm2.push(packet)
    assert len(out) == 1 and out[0].data == p_frame, out
    # 坏包计数
    assert reasm2.push(b"\x00" * 4) == []
    assert reasm2.invalid == 1, reasm2.invalid

    # TS 封装：188 字节对齐、以 0x47 开头、含 PAT/PMT 与 PES
    muxer = castproto.TsMuxer()
    ts = muxer.mux(castproto.Frame(key_frame, True, 640, 480, 1.0))
    assert len(ts) % 188 == 0, len(ts)
    assert ts[0] == 0x47 and ts[188] == 0x47, ts[:2]
    assert b"\x00\x00\x01\xe0" in ts, "缺 PES 起始码"
    assert castproto.mpeg_crc(bytes.fromhex("00b00d0001c100000001f000")) == 0x2AB104B2
    ts2 = muxer.mux(castproto.Frame(p_frame, False, 640, 480, 1.1))
    assert len(ts2) % 188 == 0 and ts2[0] == 0x47

    # 本地出流：回环发分片，HTTP 客户端能读到 TS
    def free_port(kind=socket.SOCK_DGRAM):
        with socket.socket(socket.AF_INET, kind) as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    udp_port = free_port(socket.SOCK_DGRAM)
    http_port = free_port(socket.SOCK_STREAM)
    events = []
    cast = livecast.LiveCast("127.0.0.1", group="239.255.0.1", udp_port=udp_port,
                             http_port=http_port, join_group=False,
                             on_event=lambda k, d: events.append(k))
    url = cast.start()
    assert url.endswith("/live.ts"), url
    try:
        sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sender.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            # 先发一帧关键帧（此时没有播放端，队列会丢弃，但可以推进会话）
            for packet in make_frame(key_frame, 1):
                sender.sendto(packet, ("127.0.0.1", udp_port))
            deadline = time.time() + 5
            while time.time() < deadline and cast.frames == 0:
                time.sleep(0.02)
            assert cast.frames >= 1, cast.stats()

            resp = urllib.request.urlopen(url, timeout=5)
            try:
                payload = b""
                seq = 2
                deadline = time.time() + 6
                while time.time() < deadline and len(payload) < 188 * 2:
                    for packet in make_frame(key_frame if seq % 2 == 0 else p_frame, seq):
                        sender.sendto(packet, ("127.0.0.1", udp_port))
                    seq += 1
                    time.sleep(0.05)
                    try:
                        payload += resp.read(188)
                    except Exception:
                        break
                assert payload[:1] == b"\x47", payload[:8]
                assert len(payload) % 188 == 0, len(payload)
            finally:
                resp.close()
        finally:
            sender.close()
    finally:
        stats = cast.stats()
        cast.stop()
    assert stats["packets"] >= 2, stats
    assert not cast.running, "收流线程没有退出"
    assert "log" in events or "tick" in events, events




def test_player_module():
    """播放器：命令拼装、ffmpeg 查找、起停（找不到可执行文件时必须安全失败）。"""
    import os as _os
    import shutil
    from oseasy_toolkit.features.screencast import player as PLAYER

    cmd = PLAYER.build_command("ffmpeg", "http://127.0.0.1:17778/live.ts", "标题")
    assert cmd[0] == "ffmpeg", cmd
    assert "-i" in cmd and "http://127.0.0.1:17778/live.ts" in cmd, cmd
    # 低延迟参数必须在 -i 之前（放在后面不生效）
    assert cmd.index("-fflags") < cmd.index("-i"), cmd
    assert cmd.index("-probesize") < cmd.index("-i"), cmd
    plain = PLAYER.build_command("ffmpeg", "u", low_latency=False)
    assert "-fflags" not in plain, plain
    assert PLAYER.LOW_LATENCY_ARGS[0] == "-fflags"

    # explicit 不存在时必须返回 None，而不是把路径原样返回
    assert PLAYER.find_ffmpeg(explicit="/definitely/not/here") is None
    assert PLAYER.find_ffmpeg_with_source(explicit="/definitely/not/here") == (None, None)

    # 来源必须能区分：临时目录里放一个假 ffmpeg，报 bundled；显式指定报 explicit
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        fake = _os.path.join(tmp, PLAYER.FFMPEG_NAME)
        open(fake, "wb").close()
        path, source = PLAYER.find_ffmpeg_with_source(extra_dirs=(tmp,))
        assert path == fake and source == "bundled", (path, source)
        path, source = PLAYER.find_ffmpeg_with_source(explicit=fake)
        assert path == fake and source == "explicit", (path, source)
        assert PLAYER.find_ffmpeg(extra_dirs=(tmp,)) == fake
    bundled = PLAYER.find_bundled_ffmpeg()
    assert bundled is None or _os.path.isfile(bundled), bundled

    # 起停：可执行文件不存在 → 返回 False 并给说明
    bad = PLAYER.Player("/definitely/not/here/ffmpeg", "http://127.0.0.1:1/live.ts")
    ok, msg = bad.start()
    assert ok is False and msg, (ok, msg)
    assert bad.alive() is False
    assert bad.stop() is False, "没跑起来的播放器 stop 应返回 False"

    # 用一个立刻退出的程序验证 alive() 生命周期
    exe = shutil.which("true") or "/bin/true"
    if exe and _os.path.isfile(exe):
        quick = PLAYER.Player(exe, "u")
        ok, msg = quick.start()
        assert ok is True, msg
        deadline = time.time() + 5
        while time.time() < deadline and quick.alive():
            time.sleep(0.02)
        assert quick.alive() is False, "立刻退出的进程应判定为不在运行"





def test_cast_view_pipeline():
    """自带窗口的解码管道：等比矩形、PPM 头、解码命令、四种播放方式的命令行。"""
    from oseasy_toolkit.features.screencast import player as PLAYER
    from oseasy_toolkit.features.screencast import view as VIEW

    # 等比：宽窗口按高度贴、竖窗口按宽度贴，一律偶数边长
    assert VIEW.fit_inner(1024, 768, 1400, 420) == (560, 420)
    assert VIEW.fit_inner(1024, 768, 520, 900) == (520, 390)
    assert VIEW.fit_inner(1024, 768, 1024, 768) == (1024, 768)
    # 窗口被拖成一条缝时不许出 0 或负数
    assert VIEW.fit_inner(1024, 768, 0, 0) == (VIEW.MIN_SIDE, VIEW.MIN_SIDE)
    assert VIEW.fit_inner(1024, 768, 5, 5) == (VIEW.MIN_SIDE, VIEW.MIN_SIDE)
    # 分辨率未知（0）也不许炸：给个偶数且不超出 box 的结果就行
    w, h = VIEW.fit_inner(0, 0, 640, 480)
    assert w % 2 == 0 and h % 2 == 0 and 0 < w <= 640 and 0 < h <= 480, (w, h)

    assert VIEW.ppm_header(3, 2) == b"P6\n3 2\n255\n", VIEW.ppm_header(3, 2)

    cmd = VIEW.build_command("ffmpeg", "http://127.0.0.1:1/live.ts", 640, 480)
    vf = cmd[cmd.index("-vf") + 1]
    assert vf == "scale=640:480:flags=%s" % VIEW.SCALE_FLAGS, vf
    assert cmd[-1] == "-" and "rawvideo" in cmd, cmd
    assert cmd[cmd.index("-pix_fmt") + 1] == "rgb24", cmd
    assert cmd.index("-fflags") < cmd.index("-i"), "低延迟参数必须放在 -i 之前"

    # 播放方式：三个外部播放器各有各的参数，别串味
    vlc = PLAYER.build_command("vlc.exe", "u", kind=PLAYER.KIND_VLC)
    assert "--demux=ts" in vlc and vlc[-1] == "u", vlc
    fl = PLAYER.build_command("ffplay", "u", kind=PLAYER.KIND_FFPLAY)
    assert "-window_title" in fl and fl[-1] == "u", fl
    sdl = PLAYER.build_command("ffmpeg", "u", kind=PLAYER.KIND_FFMPEG,
                              window_size=(1280, 960))
    assert any("pad=1280:960" in arg for arg in sdl), sdl
    assert PLAYER.letterbox_filter(640, 480) == (
        "scale=640:480:force_original_aspect_ratio=decrease,"
        "pad=640:480:(ow-iw)/2:(oh-ih)/2:color=black")

    # 标签 <-> 代号：界面存标签，逻辑要代号；认不出的给推荐档
    assert PLAYER.kind_from_label(PLAYER.KIND_LABELS[PLAYER.KIND_VLC]) == PLAYER.KIND_VLC
    assert PLAYER.kind_from_label("不认识的写法") == PLAYER.KIND_WINDOW
    assert PLAYER.label_of(PLAYER.KIND_WINDOW) == PLAYER.KIND_LABELS[PLAYER.KIND_WINDOW]
    for kind in PLAYER.KINDS:
        assert PLAYER.label_of(kind) and kind in PLAYER.EXE_NAMES, kind

    # FramePump：找不到解码器时必须安全失败（不抛异常、不启动线程）
    pump = VIEW.FramePump("/definitely/not/here/ffmpeg", "u",
                          on_frame=lambda *a: None)
    ok, msg = pump.start(64, 48)
    assert ok is False and "找不到" in msg, (ok, msg)
    assert pump.alive() is False
    assert pump.stop() is False, "没起来的管道 stop 应返回 False"
    assert pump.retarget(32, 32)[0] is False, "找不到解码器时 retarget 也必须失败"
def test_ping_rtt_parsing():
    """中文 Windows 的 ping 输出必须能取出 RTT。

    旧正则写死 time=，而中文版输出是「时间<1ms」「时间=3ms」，于是延迟列
    恒为 0.0。这里用 GBK 字节 + 假 subprocess 复现两种语言。
    """
    from oseasy_toolkit.features.scan import probe as P

    class _Done(object):
        def __init__(self, code, out):
            self.returncode = code
            self.stdout = out

    orig_run = P.subprocess.run
    orig_name = P.os.name
    try:
        P.os.name = "nt"
        cn = ("正在 Ping 192.168.1.1 具有 32 字节的数据:\r\n"
              "来自 192.168.1.1 的回复: 字节=32 时间<1ms TTL=64\r\n").encode("gbk")
        P.subprocess.run = lambda *a, **k: _Done(0, cn)
        assert P.ping("192.168.1.1", 0.5) == 0.0
        # GBK 解码成功：文本里不该出现替换符
        assert "\ufffd" not in P._ping_text(cn)

        cn2 = ("来自 192.168.1.2 的回复: 字节=32 时间=3ms TTL=64\r\n").encode("gbk")
        P.subprocess.run = lambda *a, **k: _Done(0, cn2)
        assert P.ping("192.168.1.2", 0.5) == 3.0

        en = b"Reply from 10.0.0.1: bytes=32 time=12ms TTL=64"
        P.subprocess.run = lambda *a, **k: _Done(0, en)
        assert P.ping("10.0.0.1", 0.5) == 12.0

        en2 = b"Reply from 10.0.0.2: bytes=32 time<1ms TTL=64"
        P.subprocess.run = lambda *a, **k: _Done(0, en2)
        assert P.ping("10.0.0.2", 0.5) == 0.0

        # 只有 TTL（精简版 ping 不打印时延）也要算可达
        P.subprocess.run = lambda *a, **k: _Done(0, b"TTL=64")
        assert P.ping("10.0.0.3", 0.5) == 0.0

        P.subprocess.run = lambda *a, **k: _Done(1, b"")
        assert P.ping("10.0.0.4", 0.5) is None
    finally:
        P.subprocess.run = orig_run
        P.os.name = orig_name
    # 展示层：亚毫秒写 "<1"，未知写 "-"
    from oseasy_toolkit.app.gui.dialog.scan import rtt_text
    assert rtt_text(0.0) == "<1" and rtt_text(None) == "-"
    assert rtt_text(3.0) == "3.0" and rtt_text(0.4) == "<1"



def test_all_cmd3_are_ascii():
    """凡是要写进 kill3.bat 的命令必须**纯 ASCII**。

    学校机器的控制台是 GBK，bat 里无论如何改编码中文都会乱码（校方要求全英文）。
    这里把工具箱能生成的所有 cmd3 形态过一遍，防止以后有人往命令里加中文提示。
    """
    from oseasy_toolkit.features.agent import probe as PR
    from oseasy_toolkit.features.agent import templates as PT
    from oseasy_toolkit.features.agent import templates_py as AP

    exe = r"C:\Program Files\Python39\python.exe"
    candidates = [
        ("ps-agent", PT.build_agent_cmd3("10.13.0.57", 8080)),
        ("py-auto", AP.build_py_cmd3("10.13.0.57", 8080)),
        ("py-exe", AP.build_py_cmd3("10.13.0.57", 8080, "python", "/agent.py", exe=exe)),
        ("py-fallback", AP.build_py_cmd3("10.13.0.57", 8080, "python", "/agent.py",
                                         ps_path="/agent.ps1")),
        ("probe", PR.build_probe_cmd3("10.13.0.57", 8080)),
    ]
    for name, cmd3 in candidates:
        bad = [ch for ch in cmd3 if ord(ch) > 127]
        assert not bad, "%s 的 cmd3 含非 ASCII 字符: %r" % (name, bad[:5])
    script = PR.build_probe_script("http://10.13.0.57:9000/pyprobe/report")
    assert script.isascii(), [b for b in script if b > 127][:5]
    # 真实炸过：拼接分隔符时多写了一个双引号，PowerShell 解析整段失败——
    # 脚本照常被下载、却一条结果都不回传，排查成本极高。
    text = script.decode("ascii")
    assert "';\"" not in text, "单引号字符串里混进了双引号"
    assert text.count("'") % 2 == 0, "单引号数量不是偶数，说明有未闭合字符串"



def test_cast_latency_tuning():
    """屏幕广播的低延迟三件套：解码参数、播放器缓存、我们自己的队列。

    实机反馈「比 ScreenRender 慢 2 秒」。用抓包样本按原始节奏重放量出来的账：
      * 默认参数：6.5 s 才出画面；
      * 只加 -fflags nobuffer：固定延迟 1300 ms；
      * 加满 low_delay/avioflags/max_delay/probesize/analyzeduration：1080 ms；
      * 我们自己的每客户端队列原来是 64 帧 —— 30 fps 下正好 ≈ 2.1 s。
    """
    from oseasy_toolkit.domain import castproto
    from oseasy_toolkit.features.screencast import live, player, view

    # ① 解码参数：同一份，view 与 player 共用
    cmd = view.build_command("ffmpeg", "http://x/s.ts", 640, 360)
    joined = " ".join(cmd)
    for flag in ("-fflags nobuffer", "-flags low_delay", "-avioflags direct",
                 "-max_delay 0", "-probesize 32", "-analyzeduration 0"):
        assert flag in joined, (flag, joined)
    assert player.LOW_LATENCY_ARGS is view.LOW_LATENCY_ARGS, "参数应只有一份"

    # ② VLC 的缓存从默认 1000ms 压到 150ms，并关掉网络时钟同步
    vlc = " ".join(player.build_command("vlc", "http://x/s.ts", kind=player.KIND_VLC))
    assert "--network-caching=150" in vlc and "--clock-synchro=0" in vlc, vlc
    assert "--network-caching=300" not in vlc, vlc

    # ③ ffplay：落后就丢帧，而不是越拖越远
    ffplay = " ".join(player.build_command("ffplay", "http://x/s.ts",
                                           kind=player.KIND_FFPLAY))
    assert "-framedrop" in ffplay, ffplay

    # ④ 首帧 PTS 只留 0.1 s 余量（原来整整 1 s）
    nal = bytes((0, 0, 0, 1, 9, 0xf0))          # 一个 AU 分隔符，够 mux 用
    muxer = castproto.TsMuxer()
    out = muxer.mux(castproto.Frame(nal, True, 16, 16, 500.0))
    pos = out.find(bytes((0, 0, 1, 0xe0)))
    stamp = out[pos + 9:pos + 14]
    pts = ((((stamp[0] >> 1) & 7) << 30) | (stamp[1] << 22)
           | ((stamp[2] >> 1) << 15) | (stamp[3] << 7) | (stamp[4] >> 1))
    assert pts == castproto.PTS_BASE, (pts, castproto.PTS_BASE)
    assert pts <= 9000, "首帧 PTS 不该超过 0.1 s"

    # ⑤ 每客户端队列：容量个位数，满了丢最旧而不是断开客户端
    assert live.CLIENT_QUEUE_FRAMES <= 4, live.CLIENT_QUEUE_FRAMES
    client = live._Client()
    client.ready = True
    for index in range(live.CLIENT_QUEUE_FRAMES + 3):
        client.offer(bytes((index,)) * 8, True)
    assert not client.dead.is_set(), "满了应该丢帧，不是把客户端判死"
    assert client.queue.qsize() == live.CLIENT_QUEUE_FRAMES
    assert client.dropped >= 3, client.dropped
    newest = client.queue.queue[-1]
    assert newest == bytes((live.CLIENT_QUEUE_FRAMES + 2,)) * 8, newest


def test_cast_direct_pipeline():
    """直连方案：整帧 H.264 走 stdin，不封 TS、不起 HTTP。

    这条对着官方 ScreenRender.exe 的路径（收分片 → 解码 → SDL 直传）：我们的解码仍交给
    ffmpeg，但省掉「TS 复用 + 本地 HTTP + 解复用」三段。
    """
    import socket
    import struct
    import time

    from oseasy_toolkit.features.screencast import live, player, view

    # ① 命令：直连时输入是 pipe，且不能带 -nostdin（那会把输入关掉）
    cmd = view.build_command("ffmpeg", "", 640, 360, feed=True)
    joined = " ".join(cmd)
    assert "-f h264 -i pipe:0" in joined, joined
    assert "-nostdin" not in joined, joined
    # 旧方案（有 URL）仍然带 -nostdin
    assert "-nostdin" in " ".join(view.build_command("ffmpeg", "http://x/s.ts", 64, 64))

    # ② 三种画面样式：ffmpeg / ffplay 能直连；VLC 不行（它要容器）
    ff = " ".join(player.build_command("ffmpeg", "", feed=True,
                                       kind=player.KIND_FFMPEG))
    # Windows 上是 -f sdl（真窗口），开发机上退回 -f null 冒烟
    assert "pipe:0" in ff and ("-f sdl" in ff or "-f null" in ff), ff
    fp = " ".join(player.build_command("ffplay", "", feed=True,
                                       kind=player.KIND_FFPLAY))
    assert "pipe:0" in fp, fp
    assert player.build_command("vlc", "", feed=True, kind=player.KIND_VLC) == []

    # ③ DirectCast：收 3 个分片 → 3 帧交给 on_frame；没有 HTTP、没有地址
    frames = []
    cast = live.DirectCast("127.0.0.1", group="239.255.9.9", udp_port=28761,
                           join_group=False, on_frame=frames.append)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        cast.start()
        assert cast._http is False and cast.url == ""
        body = (bytes((0, 0, 1, 0x67, 0x42, 0x00, 0x1e))
                + bytes((0, 0, 1, 0x68, 0xce, 0x3c, 0x80))
                + bytes((0, 0, 1, 0x65)) + b"\x88" * 64)
        deadline = time.time() + 6
        for seq in range(3):
            header = struct.pack("<8H", 0xFFFF, 0, 1, 320, 240, seq, 320, 240)
            while time.time() < deadline and len(frames) <= seq:
                sock.sendto(header + body, ("127.0.0.1", 28761))
                time.sleep(0.05)
        assert len(frames) == 3, frames
        assert cast.stats()["http"] is False
    finally:
        sock.close()
        cast.stop()
