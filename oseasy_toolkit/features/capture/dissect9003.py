# -*- coding: utf-8 -*-
"""9003 帧解帧与命令语义表（帧头五元组 + payload 分类）。"""
from __future__ import annotations

import binascii
import collections
import json

from oseasy_toolkit.reporting.log import null_log
from oseasy_toolkit.features.capture.pcap_io import classify_payload, tshark, u32

# 9003 命令语义表：以 core.protocol.CMD_NAMES 为唯一基表（原先 pcap 里另存一份，
# 两份会各自漂移）。这里只保留"抓包观测比协议表更精确"的条目做覆盖。
from oseasy_toolkit.core.protocol import CMD_NAMES as _PROTOCOL_CMD_NAMES

_CMD_NAME_OVERRIDES = {
    0x06: "student-register",        # C->S  UTF-16 "机器名/用户名/时间//.../MAC/IP/"
    0x0c: "black-screen",            # S->C  NetTeachingBlackDesktop
    0x0d: "remote-command",          # S->C  {"Para":"echo test","Path":"cmd.exe","Tag":0}
    0x10: "challenge",               # 双向 20/30 B 随机二进制
    0x18: "enable",                  # S->C  UTF-16 {"enable":1}
    0x19: "notify",                  # S->C  空
    0x1c: "limit-file-size",         # S->C  UTF-16 {"LimitFileSize":0}
    0x1f4: "policy",                 # S->C  CtrlCode/apps/keys/tipInfo 策略 JSON (cmd 500)
    0x2b: "screen-jpeg",             # C->S  学生屏幕 JPEG (屏幕监看)
    0x2d: "session-config",          # S->C  assist_ip/controller_port/fileTransferPort/MultiCastPort/...
    0x57: "path-request",            # S->C  UTF-16 路径
    0x58: "path-response",           # C->S  定长 165296: [u32][UTF-16 path]+零填充(目录/文件信息)
    0x59: "heartbeat",               # S->C  空, 5 s
    0x5c: "accept",                  # S->C  空
    0x74: "student-info",            # S->C  {curflowernum,ip,name,totalflowernum}
}

# 0x10 命名存在歧义：协议表记为 text-message，抓包实测是 20/30 B 随机二进制
# （更像 challenge/握手）。暂按抓包观测命名，待补一次带业务上下文的抓包定论后统一。
_CMD_NAME_OVERRIDES.setdefault(0x10, "challenge")

CMD_NAMES = dict(_PROTOCOL_CMD_NAMES)
CMD_NAMES.update(_CMD_NAME_OVERRIDES)


def cmd_name(c):
    return CMD_NAMES.get(c, "cmd_%d" % c)


def dissect_9003(pcap, out_jsonl, log=None):
    """9003 帧: [u32 frameLen][u32 cmd][u32 f1][u32 f2][u32 f3][payload], frameLen=16+len(payload)

    log：进度回调，本函数保持静默（输出文案与拆分前一致），只做透传/预留。
    """
    log = log or null_log
    rows = tshark(pcap, "tcp.port==9003 && tcp.len>0",
                  ["frame.time_relative", "tcp.stream", "ip.src", "tcp.srcport", "tcp.dstport", "data.data"])
    streams = collections.OrderedDict()
    for r in rows:
        if len(r) < 6 or not r[5]:
            continue
        t, st, ip, sp, dp, data = r[0], r[1], r[2], r[3], r[4], r[5]
        try:
            raw = binascii.unhexlify(data.replace(":", ""))
            t = float(t)
        except Exception:
            continue
        d = "server->client" if sp == "9003" else "client->server"
        s = streams.setdefault((st, d, ip), {"bytes": bytearray(), "spans": []})
        s["spans"].append((len(s["bytes"]), len(s["bytes"]) + len(raw), t))
        s["bytes"].extend(raw)
    frames, errors = [], []
    order = 0
    for (st, d, ip), s in streams.items():
        b, spans, off = bytes(s["bytes"]), s["spans"], 0
        while off + 4 <= len(b):
            fl = u32(b, off)
            total = 4 + fl
            if fl < 16 or fl > 0x100000 or off + total > len(b):
                errors.append({"stream": st, "dir": d, "offset": off, "frameLen": fl,
                               "remaining": len(b) - off})
                # 尝试向前找下一个合理帧头
                nxt = -1
                for k in range(off + 1, min(off + 4096, len(b) - 4)):
                    f2 = u32(b, k)
                    if 16 <= f2 <= 0x100000 and k + 4 + f2 <= len(b):
                        nxt = k
                        break
                off = nxt if nxt > 0 else off + 1
                continue
            cmd, f1, f2, f3 = u32(b, off+4), u32(b, off+8), u32(b, off+12), u32(b, off+16)
            payload = b[off+20: off+total]
            kind, text, extra = classify_payload(payload)
            t = 0.0
            for a, z, tt in spans:
                if a <= off < z:
                    t = tt
                    break
            rec = {"idx": order, "t": round(t, 4), "stream": st, "dir": d, "peer_ip": ip,
                   "frame_len": fl, "cmd": cmd, "cmd_hex": hex(cmd), "cmd_name": cmd_name(cmd),
                   "f1": f1, "f2": f2, "f3": f3,
                   "payload_len": len(payload), "kind": kind}
            if text:
                rec["text"] = text[:4000]
            rec.update(extra)
            if kind in ("binary", "jpeg", "png", "zip"):
                rec["head_hex"] = payload[:32].hex()
            frames.append(rec)
            order += 1
            off += total
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for rec in frames:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return frames, errors
