# -*- coding: utf-8 -*-
"""抓包 IO：tshark/capinfos 子进程调用、字段行解析与通用字节/载荷工具。"""
from __future__ import annotations

import binascii
import json
import os
import struct
import subprocess
import sys

TSHARK = os.environ.get("TSHARK_BIN", "tshark")


# ---------------------------------------------------------------- tshark 封装
def tshark(pcap, dfilter=None, fields=None, extra=None, timeout=900, text=True):
    args = [TSHARK, "-r", pcap, "-T", "fields"]
    for f in (fields or []):
        args += ["-e", f]
    if dfilter:
        args += ["-Y", dfilter]
    if extra:
        args += extra
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    if p.returncode != 0 and b"Running as user" not in p.stderr:
        sys.stderr.write(p.stderr.decode("utf-8", "replace")[:2000])
    out = p.stdout.decode("utf-8", "replace") if text else p.stdout
    rows = []
    for line in out.splitlines():
        if not line.strip():
            continue
        rows.append(line.split("\t"))
    return rows


def tshark_json(pcap, dfilter, fields, timeout=900):
    """-T json 输出(用于需要精确类型的场景)"""
    args = [TSHARK, "-r", pcap, "-T", "json"]
    for f in fields:
        args += ["-e", f]
    if dfilter:
        args += ["-Y", dfilter]
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    try:
        return json.loads(p.stdout.decode("utf-8", "replace"))["packets"] if p.stdout.strip() else []
    except Exception:
        return []


def capinfos(pcap):
    p = subprocess.run(["capinfos", "-c", "-M", "-a", "-e", "-d", "-u", "-i", "-t", "-F", "-E", pcap],
                       capture_output=True, text=True)
    return p.stdout


def proto_hierarchy(pcap):
    p = subprocess.run([TSHARK, "-r", pcap, "-q", "-z", "io,phs"], capture_output=True, text=True,
                       timeout=900)
    return p.stdout


# ---------------------------------------------------------------- 通用小工具
def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def u16le(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u16be(b, o):
    return struct.unpack_from(">H", b, o)[0]


def hexrows_to_bytes(rows):
    return binascii.unhexlify("".join(r[0] for r in rows if r and r[0]))


def classify_payload(p):
    """返回 (kind, decoded_text, extra)"""
    if not p:
        return ("empty", "", {})
    if p[:3] == b"\xff\xd8\xff":
        return ("jpeg", "", {"size": len(p), "marker": p[:4].hex()})
    if p[:2] == b"PK":
        return ("zip", "", {"size": len(p)})
    if p[:8] == b"\x89PNG\r\n\x1a\n":
        return ("png", "", {"size": len(p)})
    # UTF-16LE: 常见于 OsEasy 的控制字段
    if len(p) >= 4 and p[1::2].count(0) >= len(p)//2 - 1 and p[0] in (0x7b, 0x7d, 0x2f, 0x5b):
        try:
            return ("json16" if p[:2] in (b"{\x00", b"[\x00") else "utf16le",
                    p.decode("utf-16-le", "replace").rstrip("\x00"), {})
        except Exception:
            pass
    if p[:1] in (b"{", b"["):
        for enc in ("utf-8", "gbk"):
            try:
                t = p.decode(enc)
                if t.rstrip().endswith(("}", "]")):
                    return ("json", t, {"encoding": enc})
            except Exception:
                continue
        return ("json_truncated", p.decode("utf-8", "replace"), {})
    # 可打印文本
    printable = sum(1 for c in p if 32 <= c < 127 or c in (9, 10, 13))
    if printable / len(p) > 0.9:
        return ("text", p.decode("utf-8", "replace").strip(), {})
    return ("binary", "", {"head": p[:64].hex()})


def rate(ts):
    ts = [t for t in ts if t is not None]
    if len(ts) < 2:
        return {"count": len(ts), "interval_ms": None}
    diffs = sorted(round((b-a)*1000, 1) for a, b in zip(ts, ts[1:]))
    return {"count": len(ts), "interval_ms_median": diffs[len(diffs)//2],
            "interval_ms_min": diffs[0], "interval_ms_max": diffs[-1]}
