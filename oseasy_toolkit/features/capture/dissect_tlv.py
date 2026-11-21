# -*- coding: utf-8 -*-
"""非 9003 面的解析器：8555/9100 TLV 文件传输、7777 教师广播、7771/7778 媒体、本机控制总线、ARP/TLS 端点。

ARP/TLS 与 TLV 无关，但同属"非 9003 协议的解析"，放在本模块以免再加第六个文件；
report.py 只做渲染与落盘，不放解析逻辑。
"""
from __future__ import annotations

import binascii
import collections
import hashlib
import json
import os
import re

from oseasy_toolkit.reporting.log import null_log
from oseasy_toolkit.features.capture.pcap_io import classify_payload, rate, tshark, u16be, u16le, u32

# 8555(FileNodeManager 控制) 与 9100(FileTransfer 数据) 共用同一记录分帧:
# core.conf: /FileNodeManagerPort/8555/  /FileTransferPort/9100/
# [u32 len][u32 type][len-4 字节 payload]
from oseasy_toolkit.core.protocol import FILE_TYPES


# ---------------------------------------------------------------- 教师发现 7777
def dissect_7777(pcap):
    rows = tshark(pcap, "udp.dstport==7777 && data.data",
                  ["frame.time_relative", "ip.src", "eth.src", "data.data"])
    out = collections.OrderedDict()
    for r in rows:
        if len(r) < 4 or not r[3]:
            continue
        try:
            b = binascii.unhexlify(r[3])
            t = float(r[0])
        except Exception:
            continue
        try:
            obj = json.loads(b.decode("utf-8", "replace"))
        except Exception:
            obj = {"_raw": b.decode("utf-8", "replace").strip()}
        key = r[1]
        rec = out.setdefault(key, {"src": key, "mac": r[2], "times": [], "objs": []})
        rec["times"].append(t)
        rec["objs"].append(obj)
    res = {}
    for ip, rec in out.items():
        chans = collections.Counter(o.get("channel") for o in rec["objs"])
        cks = [o.get("checksum") for o in rec["objs"] if isinstance(o.get("checksum"), int)]
        res[ip] = {"mac": rec["mac"], "packets": len(rec["times"]), "channel": dict(chans),
                   "first_t": round(rec["times"][0], 3), "last_t": round(rec["times"][-1], 3),
                   "interval": rate(rec["times"]),
                   "checksum_min": min(cks) if cks else None, "checksum_max": max(cks) if cks else None,
                   "sample": rec["objs"][0]}
    return res


# ---------------------------------------------------------------- 7771 / 7778 媒体面
def dissect_multicast(pcap, media_meta_rows):
    """media_meta_rows: tshark 已抽好的 [t, src, dst, frame_len] 行(大文件用)"""
    streams = collections.OrderedDict()
    for r in media_meta_rows:
        if len(r) < 4:
            continue
        t, src, dst, ln = r[0], r[1], r[2], r[3]
        try:
            t = float(t)
            ln = int(ln)
        except Exception:
            continue
        key = (src, dst)
        s = streams.setdefault(key, {"src": src, "dst": dst, "times": [], "bytes": 0, "n": 0,
                                     "min_len": 10**9, "max_len": 0, "lens": collections.Counter()})
        s["times"].append(t)
        s["bytes"] += ln
        s["n"] += 1
        s["min_len"] = min(s["min_len"], ln)
        s["max_len"] = max(s["max_len"], ln)
        s["lens"][ln] += 1
    out = {}
    for (src, dst), s in streams.items():
        dur = s["times"][-1] - s["times"][0] if len(s["times"]) > 1 else 0
        out[f"{src}->{dst}"] = {
            "src": src, "dst": dst, "packets": s["n"], "bytes": s["bytes"],
            "duration_s": round(dur, 2), "rate_KBps": round(s["bytes"]/dur/1024, 1) if dur > 0 else None,
            "pkt_rate": round(s["n"]/dur, 1) if dur > 0 else None,
            "len_min": s["min_len"], "len_max": s["max_len"],
            "len_top": s["lens"].most_common(5)}
    return out


def parse_7778_header(sample_rows):
    """sample_rows: [frame_len, data.data] 若干包(已按文件顺序)。返回包头字段统计。"""
    hdrs, nal = [], collections.Counter()
    for r in sample_rows:
        if len(r) < 2 or not r[1]:
            continue
        try:
            b = binascii.unhexlify(r[1])
        except Exception:
            continue
        # 16B 头: magic | frag_idx(BE) | frag_total(LE) | width(LE) | height(LE)
        #          | frame_no(LE) | width(LE) | height(LE); 之后 = H.264 Annex-B 分片
        h = {"magic": b[0:2].hex() if len(b) >= 2 else None,
             "frag_idx": u16be(b, 2) if len(b) >= 4 else None,
             "frag_total": u16le(b, 4) if len(b) >= 6 else None,
             "width": u16le(b, 6) if len(b) >= 8 else None,
             "height": u16le(b, 8) if len(b) >= 10 else None,
             "frame_no": u16le(b, 10) if len(b) >= 12 else None,
             "width2": u16le(b, 12) if len(b) >= 14 else None,
             "height2": u16le(b, 14) if len(b) >= 16 else None,
             "hlen": 16}
        # 找 H.264 Annex-B 起始码(3/4字节)
        pos = b.find(b"\x00\x00\x00\x01")
        pos3 = b.find(b"\x00\x00\x01")
        if pos >= 0:
            h["nal_at"] = pos
            h["nal_type"] = b[pos+4] & 0x1f
        elif pos3 >= 0:
            h["nal_at"] = pos3
            h["nal_type"] = b[pos3+3] & 0x1f
        else:
            h["nal_at"] = None
            h["nal_type"] = None
        hdrs.append(h)
        if h.get("nal_type") is not None:
            nal[h["nal_type"]] += 1
    summ = {}
    if hdrs:
        frames = [h for h in hdrs if h.get("frag_idx") == 0]
        summ = {"samples": len(hdrs), "frames_seen_in_sample": len(frames),
                "magic": dict(collections.Counter(str(h["magic"]) for h in hdrs)),
                "frag_total_values": dict(collections.Counter(h["frag_total"] for h in hdrs).most_common(8)),
                "width_values": dict(collections.Counter(h["width"] for h in hdrs).most_common(6)),
                "height_values": dict(collections.Counter(h["height"] for h in hdrs).most_common(6)),
                "frame_no_range": [min(h["frame_no"] for h in hdrs), max(h["frame_no"] for h in hdrs)] if hdrs else None,
                "nal_type_counts": {str(k): v for k, v in nal.items()},
                "nal_offsets": dict(collections.Counter(h.get("nal_at") for h in hdrs if h.get("nal_at") is not None).most_common(5))}
    return summ, hdrs


# ---------------------------------------------------------------- 本机控制总线
LOCAL_PORTS = {9030, 8454, 8045, 8055, 9040, 8040, 8041}


def dissect_local(pcap, out_jsonl, log=None):
    log = log or null_log
    f = " || ".join([f"udp.srcport=={p} || udp.dstport=={p}" for p in sorted(LOCAL_PORTS)])
    rows = tshark(pcap, f"({f}) && data.data",
                  ["frame.time_relative", "ip.src", "ip.dst", "udp.srcport", "udp.dstport", "data.data"])
    recs = []
    for r in rows:
        if len(r) < 6 or not r[5]:
            continue
        try:
            b = binascii.unhexlify(r[5])
            t = float(r[0])
        except Exception:
            continue
        kind, text, extra = classify_payload(b)
        rec = {"t": round(t, 4), "src": r[1], "dst": r[2], "sport": int(r[3]), "dport": int(r[4]),
               "kind": kind, "len": len(b)}
        if text:
            rec["text"] = text[:2000]
            if kind == "json":
                # 文本已截断，后续不能再 json.loads；这里一次解析留下总线 type
                try:
                    parsed = json.loads(text)
                except ValueError:
                    parsed = None
                if isinstance(parsed, dict):
                    rec["bus_type"] = parsed.get("type") or ""
        rec.update(extra)
        recs.append(rec)
    with open(out_jsonl, "w", encoding="utf-8") as fh:
        for rec in recs:
            fh.write(json.dumps(rec, ensure_ascii=False)+"\n")
    return recs


# ---------------------------------------------------------------- 文件分发 (8555 控制 + 9100 数据)
def _tlv_records(b):
    recs, o = [], 0
    while o + 8 <= len(b):
        ln = u32(b, o)
        if ln < 4 or o + 4 + ln > len(b):
            break
        typ = u32(b, o + 4)
        recs.append((typ, b[o+8:o+4+ln]))
        o += 4 + ln
    return recs, o


def dissect_filetransfer(pcap, outdir, log=None):
    """解析 8555(FileNodeManager, 控制) 与 9100(FileTransfer, 数据) 上的下发作业/文件传输"""
    log = log or null_log
    out = {"control_8555": [], "data_9100": [], "files": []}
    os.makedirs(os.path.join(outdir, "files"), exist_ok=True)
    for port, key in ((8555, "control_8555"), (9100, "data_9100")):
        rows = tshark(pcap, f"tcp.port=={port} && tcp.len>0",
                      ["frame.time_relative", "ip.src", "ip.dst", "tcp.srcport", "tcp.dstport", "data.data"])
        groups = collections.OrderedDict()
        for r in rows:
            if len(r) < 6 or not r[5]:
                continue
            try:
                b = binascii.unhexlify(r[5])
                t = float(r[0])
            except Exception:
                continue
            g = groups.setdefault((r[1], r[3], r[4]), {"t0": t, "buf": bytearray()})
            g["buf"].extend(b)
        for (src, sport, dport), g in groups.items():
            b = bytes(g["buf"])
            recs, consumed = _tlv_records(b)
            item = {"t0": round(g["t0"], 4), "src": src, "sport": int(sport), "dport": int(dport),
                    "bytes": len(b), "records": [
                        {"type": t, "type_name": FILE_TYPES.get(t, "?"), "len": len(p),
                         "preview": p[:48].hex()} for t, p in recs]}
            out[key].append(item)
            # 9100: type0 = 文件头(size+name)，type2 = 文件数据
            if port == 9100:
                name, fsize = None, None
                for t, p in recs:
                    if t == 0 and len(p) >= 12:
                        # payload = [u32 filesize][u32 0][u32 namelen][name]
                        fsize = u32(p, 0)
                        nlen = u32(p, 8)
                        if 12 + nlen <= len(p):
                            name = p[12:12+nlen].decode("latin1")
                    elif t == 2 and fsize is not None:
                        data = p[4:]
                        h = hashlib.sha256(data).hexdigest()
                        item.update({"name": name, "declared_size": fsize,
                                     "extracted": len(data), "sha256": h})
                        if name and re.match(r"^[\w.\-]+$", name):
                            fp = os.path.join(outdir, "files", os.path.basename(name))
                            with open(fp, "wb") as fh:
                                fh.write(data)
                            item["saved"] = fp
                        out["files"].append({k: item[k] for k in ("name", "declared_size", "extracted", "sha256", "saved") if k in item})
    return out


# ---------------------------------------------------------------- ARP
def dissect_arp(pcap):
    rows = tshark(pcap, "arp",
                  ["frame.time_relative", "arp.opcode", "arp.src.proto_ipv4", "arp.dst.proto_ipv4",
                   "arp.src.hw_mac", "arp.dst.hw_mac"])
    req = collections.Counter()
    rep = collections.Counter()
    senders = collections.Counter()
    unanswered = collections.Counter()
    answered = set()
    macs = collections.Counter()
    for r in rows:
        if len(r) < 6:
            continue
        op, sip, dip, smac = r[1], r[2], r[3], r[4]
        if op == "1":
            req[dip] += 1
            senders[sip] += 1
            macs[smac] += 1
        elif op == "2":
            rep[sip] += 1
            answered.add(sip)
    un = {ip: c for ip, c in req.items() if ip not in answered}
    return {"total": len(rows),
            "requests": sum(req.values()), "replies": sum(rep.values()),
            "unique_requesters": len(senders), "unique_targets": len(req),
            "top_targets": req.most_common(10),
            "unanswered_targets": sorted(un.items(), key=lambda x: -x[1])[:10],
            "top_requesters": senders.most_common(10),
            "top_src_macs": macs.most_common(10)}


# ---------------------------------------------------------------- TLS / 外部端点
def dissect_tls(pcap):
    sni = tshark(pcap, "tls.handshake.extensions_server_name",
                 ["frame.time_relative", "ip.src", "ip.dst", "tls.handshake.extensions_server_name"])
    certs = tshark(pcap, "tls.handshake.type==11",
                   ["frame.time_relative", "ip.src", "ip.dst", "x509sat.uTF8String", "x509ce.dNSName"])
    out = collections.OrderedDict()
    for r in sni:
        if len(r) < 4:
            continue
        key = f"{r[1]}->{r[2]}"
        out.setdefault(key, {"sni": set(), "times": []})
        out[key]["sni"].add(r[3])
        out[key]["times"].append(float(r[0]))
    res = {}
    for k, v in out.items():
        res[k] = {"sni": sorted(v["sni"]), "count": len(v["times"]),
                  "first_t": round(v["times"][0], 2)}
    return res, [r[3] for r in certs if len(r) > 3][:50]
