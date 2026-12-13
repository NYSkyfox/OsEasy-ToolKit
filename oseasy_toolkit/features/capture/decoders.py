# -*- coding: utf-8 -*-
"""抓包载荷识别：把一帧的 UDP/TCP 载荷翻成一句人话（不含 IO、不含抓包）。

只做"看一眼能认出来"的浅解码——完整解析仍交给 Wireshark / 逆向报告。
每个解码器都是纯函数（payload bytes -> str），便于单独测试。
"""
from __future__ import annotations

import binascii
import json
import struct

from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import ports as PORTS
from oseasy_toolkit.core import protocol as PROTO

#: 8040 管控报文的 cmdType 提示（来自逆向报告，仅作提示，不作结论）
CMDTYPE_HINT = {
    500: "行为管控(网络限制/应用/USB/键盘)",
    0x13: "新学生上线补发-管控",
    0x19: "补发类",
    0x1c: "发送学生参数配置 StuSet",
    0x42: "更新学生标识",
    0x0b: "向新学生发呼叫",
    0x1d: "屏幕广播相关",
}

#: 判断"像文本"的阈值：可打印字节占比
_TEXT_RATIO = 0.85


def _preview_text(data, limit=120):
    """可打印文本预览；不可打印字节用 . 代替（与 Wireshark 观感一致）。"""
    out = []
    for byte in data[:limit]:
        out.append(chr(byte) if 32 <= byte < 127 else ".")
    text = "".join(out)
    return text + ("…" if len(data) > limit else "")


def _is_text(data):
    if not data:
        return False
    sample = data[:256]
    printable = sum(1 for b in sample if 32 <= b < 127 or b in (9, 10, 13))
    return printable >= len(sample) * _TEXT_RATIO


def decode_7777(payload):
    """7777 频道广播：JSON。"""
    if not payload or payload[:1] != b"{":
        return "7777 非 JSON 载荷 prefix=%s" % payload[:8].hex()
    try:
        obj = json.loads(payload.decode("utf-8", "replace"))
    except Exception:
        return "7777 JSON 解析失败 前缀=%s" % _preview_text(payload, 60)
    if isinstance(obj, dict) and obj.get("msg_id") == "teacherip":
        # channel 是掩码不是频道号：原值照抄（对抓包），后面补换算结果
        return "7777 频道广播 channel=%s（%s） teacher_ip=%s" % (
            obj.get("channel"),
            CHANNEL.describe(obj.get("channel"), with_mask=False),
            obj.get("teacher_ip"))
    return "7777 JSON=%s" % json.dumps(obj, ensure_ascii=False)[:160]


def decode_7771(payload):
    """7771 频道扫描/上线通告。"""
    head = payload[:32]
    if b"teacher" in head.lower():
        return "7771 上线通告（含 teacher 标记）payload=%s" % _preview_text(payload, 48)
    return "7771 通告 payload=%s" % _preview_text(payload, 48)


def decode_8040(payload):
    """8040 管控主通道：16B 头（cmdType, f1, f2, len）+ JSON。"""
    if len(payload) < 16:
        return "8040 短包 len=%d" % len(payload)
    cmd_type, f1, f2, plen = struct.unpack("<IIII", payload[:16])
    body = payload[16:16 + plen] if plen else payload[16:]
    note = "8040 cmdType=%d(%s) f1=%d f2=%d" % (
        cmd_type, CMDTYPE_HINT.get(cmd_type, "?"), f1, f2)
    try:
        obj = json.loads(body.decode("utf-8", "replace"))
        return note + " JSON=" + json.dumps(obj, ensure_ascii=False)[:200]
    except Exception:
        return note + " 载荷=%s" % (_preview_text(body, 80) or binascii.hexlify(body[:8]).decode())


def decode_7778(payload):
    """7778 屏幕广播：16B 头（magic/分片/分辨率/帧号）+ H.264 Annex-B。"""
    if len(payload) < 16:
        return "7778 短包 len=%d" % len(payload)
    magic = payload[0:2].hex()
    frag_idx = struct.unpack(">H", payload[2:4])[0]
    frag_total, width, height, frame_no = struct.unpack("<HHHH", payload[4:12])
    note = "7778 屏幕帧 magic=%s 分片=%d/%d %dx%d 帧号=%d" % (
        magic, frag_idx, frag_total, width, height, frame_no)
    nal = _nal_type(payload[16:])
    if nal is not None:
        note += " NAL=%d" % nal
    return note


def _nal_type(data):
    """在 Annex-B 里找起始码并返回 nal_unit_type；找不到返回 None。"""
    pos = data.find(b"\x00\x00\x00\x01")
    skip = 4
    if pos < 0:
        pos = data.find(b"\x00\x00\x01")
        skip = 3
    if pos < 0 or pos + skip >= len(data):
        return None
    return data[pos + skip] & 0x1F


def decode_http(payload):
    """8002/8003：明文 HTTP（通道注册 / 注册服务器）。"""
    text = payload.decode("latin1", "replace")
    for line in text.splitlines():
        if line.startswith(("GET ", "POST ", "PUT ", "HEAD ", "HTTP/")):
            return "HTTP %s" % line.strip()[:120]
    return ""


def decode_8555_9100(payload):
    """8555 控制 / 9100 数据：TLV [u32 len][u32 type][payload]。"""
    if len(payload) < 8:
        return ""
    total, rec_type = struct.unpack("<II", payload[:8])
    name = PROTO.FILE_TYPES.get(rec_type, "未知")
    return "文件传输 len=%d type=%d(%s)" % (total, rec_type, name)


def code_9003_frames(buf):
    """从 TCP 流缓冲里解出 9003 帧，返回 (描述列表, 剩余缓冲)。"""
    frames, rest = PROTO.parse_frames(buf)
    notes = []
    for cmd, f1, f2, f3, payload in frames:
        notes.append("9003 cmd=0x%02X(%s) f1=%d f2=%d len=%d" % (
            cmd, PROTO.cmd_name(cmd), f1, f2, len(payload)))
    return notes, rest


def analyze(proto, sport, dport, payload, direction_port=None):
    """识别一帧载荷，返回一句中文描述（识别不出返回空串）。

    direction_port 用于 9003 这类"按端口判断协议"的流：方向由解码器上层处理。
    proto 取 "UDP" / "TCP"（大小写不敏感）。
    """
    proto = (proto or "").upper()
    port = direction_port if direction_port is not None else dport
    data = payload or b""
    if proto == "UDP":
        if port == 7777:
            return decode_7777(data)
        if port == 7771:
            return decode_7771(data)
        if port == 7778:
            return decode_7778(data)
        if port == 8040:
            return decode_8040(data)
        if port in PORTS.LOCAL_ONLY:
            if b"{" in data[:4]:
                return "本机 IPC JSON=%s" % _preview_text(data, 120)
            return "本机 IPC 载荷=%s" % _preview_text(data, 80)
    else:
        if port in (8002, 8003):
            note = decode_http(data)
            if note:
                return note
        if port in (8555, 9100):
            note = decode_8555_9100(data)
            if note:
                return note
        if port in (9003, 9002, 10118):
            # 帧级解码在 live.py 里按流重组后做；这里只给个包头预判
            if len(data) >= 20:
                flen, cmd = struct.unpack("<II", data[:8])
                if 16 <= flen <= PROTO.MAX_FRAME_BYTES:
                    return "9003 帧长=%d cmd=0x%02X(%s)" % (
                        flen, cmd, PROTO.cmd_name(cmd))
    if _is_text(data):
        return "文本=%s" % _preview_text(data, 100)
    if data:
        return "二进制 %d B 头=%s" % (len(data), data[:8].hex())
    return ""


__all__ = ["CMDTYPE_HINT", "analyze", "code_9003_frames", "decode_7777",
           "decode_7771", "decode_7778", "decode_8040", "decode_http",
           "decode_8555_9100"]
