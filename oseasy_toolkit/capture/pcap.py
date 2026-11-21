
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OsEasy 教学网抓包分析器  (pcap_oseasy.py)
=========================================
对 Os-Easy 多媒体网络教室现场抓包做协议级解析。只依赖 tshark(>=4.0) 与 Python3 标准库。

用法:
  python3 pcap_oseasy.py analyze <a.pcapng> [b.pcapng ...] -o <outdir>
  python3 pcap_oseasy.py small <in.pcapng> <out.pcapng>     # 生成"控制面"小包文件(去掉媒体与大回环)
  python3 pcap_oseasy.py dissect9003 <pcap>                 # 只解 9003 会话
  python3 pcap_oseasy.py media <pcap>                       # 只统计 7771/7777/7778

产物(outdir):
  summary.json          总体统计
  meta.json             每文件: capinfos/协议树/端点
  9003_frames.jsonl     9003 逐帧(cmd/字段/解码后 payload)
  7777_channels.json    教师发现广播
  7778_streams.json     屏幕数据面流统计 + 包头解析
  local_commands.jsonl  本机控制总线 9030/8454/8045/8055/9040 的解码
  files/                从 TCP 9100 等通道还原出的文件
  arp.json / tls.json
  REPORT.md             人类可读摘要
"""
import argparse, binascii, collections, hashlib, json, os, re, struct, subprocess, sys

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
    for f in fields: args += ["-e", f]
    if dfilter: args += ["-Y", dfilter]
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    try:
        return json.loads(p.stdout.decode("utf-8","replace"))["packets"] if p.stdout.strip() else []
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
def u32(b, o): return struct.unpack_from("<I", b, o)[0]
def u16le(b, o): return struct.unpack_from("<H", b, o)[0]
def u16be(b, o): return struct.unpack_from(">H", b, o)[0]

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
    printable = sum(1 for c in p if 32 <= c < 127 or c in (9,10,13))
    if printable / len(p) > 0.9:
        return ("text", p.decode("utf-8", "replace").strip(), {})
    return ("binary", "", {"head": p[:64].hex()})

def rate(ts):
    ts = [t for t in ts if t is not None]
    if len(ts) < 2: return {"count": len(ts), "interval_ms": None}
    diffs = sorted(round((b-a)*1000, 1) for a, b in zip(ts, ts[1:]))
    return {"count": len(ts), "interval_ms_median": diffs[len(diffs)//2],
            "interval_ms_min": diffs[0], "interval_ms_max": diffs[-1]}


# 9003 命令语义表：以 core.protocol.CMD_NAMES 为唯一基表（原先 pcap 里另存一份，
# 两份会各自漂移）。这里只保留"抓包观测比协议表更精确"的条目做覆盖。
from ..core.protocol import CMD_NAMES as _PROTOCOL_CMD_NAMES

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

# ---------------------------------------------------------------- 9003 解帧
def dissect_9003(pcap, out_jsonl):
    """9003 帧: [u32 frameLen][u32 cmd][u32 f1][u32 f2][u32 f3][payload], frameLen=16+len(payload)"""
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
                        nxt = k; break
                off = nxt if nxt > 0 else off + 1
                continue
            cmd, f1, f2, f3 = u32(b, off+4), u32(b, off+8), u32(b, off+12), u32(b, off+16)
            payload = b[off+20: off+total]
            kind, text, extra = classify_payload(payload)
            t = 0.0
            for a, z, tt in spans:
                if a <= off < z:
                    t = tt; break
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

# ---------------------------------------------------------------- 教师发现 7777
def dissect_7777(pcap):
    rows = tshark(pcap, "udp.dstport==7777 && data.data",
                  ["frame.time_relative", "ip.src", "eth.src", "data.data"])
    out = collections.OrderedDict()
    for r in rows:
        if len(r) < 4 or not r[3]: continue
        try: b = binascii.unhexlify(r[3]); t = float(r[0])
        except Exception: continue
        try: obj = json.loads(b.decode("utf-8", "replace"))
        except Exception: obj = {"_raw": b.decode("utf-8","replace").strip()}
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
        if len(r) < 4: continue
        t, src, dst, ln = r[0], r[1], r[2], r[3]
        try: t=float(t); ln=int(ln)
        except Exception: continue
        key = (src, dst)
        s = streams.setdefault(key, {"src": src, "dst": dst, "times": [], "bytes": 0, "n": 0,
                                     "min_len": 10**9, "max_len": 0, "lens": collections.Counter()})
        s["times"].append(t); s["bytes"] += ln; s["n"] += 1
        s["min_len"]=min(s["min_len"],ln); s["max_len"]=max(s["max_len"],ln)
        s["lens"][ln] += 1
    out = {}
    for (src, dst), s in streams.items():
        dur = s["times"][-1] - s["times"][0] if len(s["times"])>1 else 0
        out[f"{src}->{dst}"] = {
            "src": src, "dst": dst, "packets": s["n"], "bytes": s["bytes"],
            "duration_s": round(dur,2), "rate_KBps": round(s["bytes"]/dur/1024,1) if dur>0 else None,
            "pkt_rate": round(s["n"]/dur,1) if dur>0 else None,
            "len_min": s["min_len"], "len_max": s["max_len"],
            "len_top": s["lens"].most_common(5)}
    return out

def parse_7778_header(sample_rows):
    """sample_rows: [frame_len, data.data] 若干包(已按文件顺序)。返回包头字段统计。"""
    hdrs, nal = [], collections.Counter()
    for r in sample_rows:
        if len(r) < 2 or not r[1]: continue
        try: b = binascii.unhexlify(r[1])
        except Exception: continue
        # 16B 头: magic | frag_idx(BE) | frag_total(LE) | width(LE) | height(LE)
        #          | frame_no(LE) | width(LE) | height(LE); 之后 = H.264 Annex-B 分片
        h = {"magic": b[0:2].hex() if len(b)>=2 else None,
             "frag_idx": u16be(b,2) if len(b)>=4 else None,
             "frag_total": u16le(b,4) if len(b)>=6 else None,
             "width": u16le(b,6) if len(b)>=8 else None,
             "height": u16le(b,8) if len(b)>=10 else None,
             "frame_no": u16le(b,10) if len(b)>=12 else None,
             "width2": u16le(b,12) if len(b)>=14 else None,
             "height2": u16le(b,14) if len(b)>=16 else None,
             "hlen": 16}
        # 找 H.264 Annex-B 起始码(3/4字节)
        pos = b.find(b"\x00\x00\x00\x01")
        pos3 = b.find(b"\x00\x00\x01")
        if pos >= 0:
            h["nal_at"] = pos; h["nal_type"] = b[pos+4] & 0x1f
        elif pos3 >= 0:
            h["nal_at"] = pos3; h["nal_type"] = b[pos3+3] & 0x1f
        else:
            h["nal_at"] = None; h["nal_type"] = None
        hdrs.append(h)
        if h.get("nal_type") is not None: nal[h["nal_type"]] += 1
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
def dissect_local(pcap, out_jsonl):
    f = " || ".join([f"udp.srcport=={p} || udp.dstport=={p}" for p in sorted(LOCAL_PORTS)])
    rows = tshark(pcap, f"({f}) && data.data",
                  ["frame.time_relative", "ip.src", "ip.dst", "udp.srcport", "udp.dstport", "data.data"])
    recs = []
    for r in rows:
        if len(r) < 6 or not r[5]: continue
        try: b = binascii.unhexlify(r[5]); t=float(r[0])
        except Exception: continue
        kind, text, extra = classify_payload(b)
        rec = {"t": round(t,4), "src": r[1], "dst": r[2], "sport": int(r[3]), "dport": int(r[4]),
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
        for rec in recs: fh.write(json.dumps(rec, ensure_ascii=False)+"\n")
    return recs

# ---------------------------------------------------------------- 文件分发 (8555 控制 + 9100 数据)
# core.conf: /FileNodeManagerPort/8555/  /FileTransferPort/9100/
# 两端口共用同一记录分帧: [u32 len][u32 type][len-4 字节 payload]
from ..core.protocol import FILE_TYPES  # noqa: E402  (与 core.protocol 共用同一张表)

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

def dissect_filetransfer(pcap, outdir):
    """解析 8555(FileNodeManager, 控制) 与 9100(FileTransfer, 数据) 上的下发作业/文件传输"""
    out = {"control_8555": [], "data_9100": [], "files": []}
    os.makedirs(os.path.join(outdir, "files"), exist_ok=True)
    for port, key in ((8555, "control_8555"), (9100, "data_9100")):
        rows = tshark(pcap, f"tcp.port=={port} && tcp.len>0",
                      ["frame.time_relative","ip.src","ip.dst","tcp.srcport","tcp.dstport","data.data"])
        groups = collections.OrderedDict()
        for r in rows:
            if len(r) < 6 or not r[5]: continue
            try: b = binascii.unhexlify(r[5]); t = float(r[0])
            except Exception: continue
            g = groups.setdefault((r[1], r[3], r[4]), {"t0": t, "buf": bytearray()})
            g["buf"].extend(b)
        for (src, sport, dport), g in groups.items():
            b = bytes(g["buf"]); recs, consumed = _tlv_records(b)
            item = {"t0": round(g["t0"],4), "src": src, "sport": int(sport), "dport": int(dport),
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
                        fsize = u32(p, 0); nlen = u32(p, 8)
                        if 12 + nlen <= len(p): name = p[12:12+nlen].decode("latin1")
                    elif t == 2 and fsize is not None:
                        data = p[4:]
                        h = hashlib.sha256(data).hexdigest()
                        item.update({"name": name, "declared_size": fsize,
                                     "extracted": len(data), "sha256": h})
                        if name and re.match(r"^[\w.\-]+$", name):
                            fp = os.path.join(outdir, "files", os.path.basename(name))
                            with open(fp, "wb") as fh: fh.write(data)
                            item["saved"] = fp
                        out["files"].append({k: item[k] for k in ("name","declared_size","extracted","sha256","saved") if k in item})
    return out

# ---------------------------------------------------------------- ARP
def dissect_arp(pcap):
    rows = tshark(pcap, "arp",
                  ["frame.time_relative","arp.opcode","arp.src.proto_ipv4","arp.dst.proto_ipv4",
                   "arp.src.hw_mac","arp.dst.hw_mac"])
    req = collections.Counter(); rep = collections.Counter(); senders = collections.Counter()
    unanswered = collections.Counter(); answered = set(); macs = collections.Counter()
    for r in rows:
        if len(r) < 6: continue
        op, sip, dip, smac = r[1], r[2], r[3], r[4]
        if op == "1":
            req[dip] += 1; senders[sip] += 1; macs[smac] += 1
        elif op == "2":
            rep[sip] += 1; answered.add(sip)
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
                 ["frame.time_relative","ip.src","ip.dst","tls.handshake.extensions_server_name"])
    certs = tshark(pcap, "tls.handshake.type==11",
                   ["frame.time_relative","ip.src","ip.dst","x509sat.uTF8String","x509ce.dNSName"])
    out = collections.OrderedDict()
    for r in sni:
        if len(r) < 4: continue
        key = f"{r[1]}->{r[2]}"
        out.setdefault(key, {"sni": set(), "times": []})
        out[key]["sni"].add(r[3]); out[key]["times"].append(float(r[0]))
    res = {}
    for k,v in out.items():
        res[k] = {"sni": sorted(v["sni"]), "count": len(v["times"]),
                  "first_t": round(v["times"][0],2)}
    return res, [r[3] for r in certs if len(r)>3][:50]

# ---------------------------------------------------------------- 主流程
def analyze(pcap, outdir):
    name = os.path.splitext(os.path.basename(pcap))[0]
    od = os.path.join(outdir, name)
    os.makedirs(od, exist_ok=True)
    summary = {"file": os.path.abspath(pcap), "name": name}
    ci = capinfos(pcap); summary["capinfos"] = ci.strip().splitlines()
    summary["protocol_hierarchy"] = proto_hierarchy(pcap)

    # ---- 小包文件(控制面)
    small = os.path.join(od, "_control.pcapng")
    subprocess.run([TSHARK, "-r", pcap, "-Y", "not (udp.dstport==7778) and not (tcp.len>=20000)",
                    "-w", small], capture_output=True)
    summary["control_pcap"] = {"path": small, "bytes": os.path.getsize(small) if os.path.exists(small) else None}

    # ---- 9003
    frames, errs = dissect_9003(small, os.path.join(od, "9003_frames.jsonl"))
    cmds = collections.Counter(f["cmd"] for f in frames)
    summary["9003"] = {"frames": len(frames), "errors": errs[:10],
                       "cmd_top": {hex(k): v for k, v in cmds.most_common(30)},
                       "bytes": {"server->client": sum(f["payload_len"] for f in frames if f["dir"]=="server->client"),
                                 "client->server": sum(f["payload_len"] for f in frames if f["dir"]=="client->server")},
                       "kinds": dict(collections.Counter(f["kind"] for f in frames))}
    # 9003 帧速/JPEG 统计
    jp = [f for f in frames if f["kind"]=="jpeg"]
    if jp:
        summary["9003"]["jpeg"] = {"count": len(jp), "bytes": sum(f["payload_len"] for f in jp),
                                   "size_min": min(f["payload_len"] for f in jp),
                                   "size_max": max(f["payload_len"] for f in jp),
                                   "first_t": jp[0]["t"], "last_t": jp[-1]["t"]}

    # ---- 7777
    ch = dissect_7777(small)
    with open(os.path.join(od, "7777_channels.json"), "w", encoding="utf-8") as fh:
        json.dump(ch, fh, ensure_ascii=False, indent=2)
    summary["channelscan"] = ch

    # ---- 本地控制总线
    loc = dissect_local(small, os.path.join(od, "local_commands.jsonl"))
    summary["local_bus"] = {"packets": len(loc),
                            "types": dict(collections.Counter(
                                (x.get("bus_type") or x["kind"]) for x in loc)),
                            "ports": dict(collections.Counter(f'{x["sport"]}->{x["dport"]}' for x in loc))}

    # ---- 文件分发: 8555 控制 + 9100 数据
    summary["file_transfer"] = dissect_filetransfer(small, od)

    # ---- ARP / TLS
    summary["arp"] = dissect_arp(small)
    summary["tls"], summary["x509_names"] = dissect_tls(small)

    # ---- 媒体统计(大文件直读, 只取元数据)
    media_rows = tshark(pcap, "ip.proto==17 && (udp.dstport==7771 || udp.dstport==7778 || udp.dstport==7777)",
                        ["frame.time_relative","ip.src","ip.dst","frame.len"])
    summary["multicast"] = dissect_multicast(pcap, media_rows)

    # ---- 7778 包头(采样前 400 包 + 中段 200 包)
    samp = tshark(pcap, "udp.dstport==7778",
                  ["frame.number","frame.len","data.data"])
    samp_head = samp[:400] + samp[len(samp)//2: len(samp)//2+200]
    hsum, hdrs = parse_7778_header([[x[1], x[2]] for x in samp_head if len(x) >= 3])
    summary["screen_stream_header"] = hsum
    with open(os.path.join(od, "7778_headers_sample.json"), "w", encoding="utf-8") as fh:
        json.dump(hdrs, fh, ensure_ascii=False, indent=1)

    # ---- 大回环 TCP 流
    lb = tshark(pcap, "frame.len>60000", ["frame.time_relative","tcp.srcport","tcp.dstport","tcp.len","tcp.stream"])
    lstat = {"frames": len(lb), "bytes": sum(int(r[3]) for r in lb if len(r)>3 and r[3].isdigit())}
    con = collections.Counter((r[1], r[2]) for r in lb if len(r) >= 5)
    lstat["connections"] = len(con); lstat["top_pairs"] = con.most_common(5)
    if lb:
        t0, t1 = float(lb[0][0]), float(lb[-1][0])
        lstat["window_s"] = round(t1-t0,1)
        lstat["KBps"] = round(lstat["bytes"]/max(t1-t0,0.1)/1024,1)
    summary["big_loopback_tcp"] = lstat

    json.dump(summary, open(os.path.join(od, "summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    return summary

def make_report(outdir):
    """汇总两机结果生成 REPORT.md"""
    lines = ["# Os-Easy 抓包分析报告 (自动生成)", ""]
    for name in sorted(os.listdir(outdir)):
        p = os.path.join(outdir, name, "summary.json")
        if not os.path.exists(p): continue
        s = json.load(open(p, encoding="utf-8"))
        lines.append(f"## {name}")
        lines.append("")
        cap = {l.split(":",1)[0].strip(): l.split(":",1)[1].strip() for l in s["capinfos"] if ":" in l}
        lines.append(f"- 包数: {cap.get('Number of packets')} / 时长: {cap.get('Capture duration')}")
        st = s.get("9003", {})
        lines.append(f"- 9003: {st.get('frames')} 帧, cmd 分布 {st.get('cmd_top')}")
        if "jpeg" in st: lines.append(f"- 9003 屏幕监看 JPEG: {st['jpeg']}")
        lines.append(f"- 7777 教师: " + ", ".join(f"{k}(ch={v['channel']}, mac={v['mac']})" for k,v in s.get("channelscan",{}).items()))
        if s.get("multicast"):
            lines.append("- 组播流:")
            for k, v in sorted(s["multicast"].items(), key=lambda kv: -kv[1]["bytes"])[:6]:
                lines.append(f"    - {k}: {v['packets']} 包 / {v['bytes']} B / {v['rate_KBps']} KB/s")
        if s.get("screen_stream_header"):
            h = s["screen_stream_header"]
            lines.append(f"- 7778 包头: magic={h.get('magic')}, frag_total={h.get('frag_total_values')}, {h.get('width_values')}x{h.get('height_values')}, frame_no={h.get('frame_no_range')}, NAL={h.get('nal_type_counts')}, nal_off={h.get('nal_offsets')}")
        ft = s.get("file_transfer") or {}
        if ft.get("files"):
            lines.append(f"- 文件分发: {json.dumps(ft['files'], ensure_ascii=False)}")
        if ft.get("control_8555"):
            lines.append(f"- 8555 控制记录: {json.dumps(ft['control_8555'], ensure_ascii=False)[:500]}")
        a = s.get("arp", {})
        lines.append(f"- ARP: req={a.get('requests')} rep={a.get('replies')} 未应答目标={a.get('unanswered_targets')}")
        lines.append(f"- TLS: {json.dumps(s.get('tls',{}), ensure_ascii=False)[:600]}")
        lines.append(f"- 大回环TCP: {s.get('big_loopback_tcp')}")
        lines.append("")
    open(os.path.join(outdir, "REPORT.md"), "w", encoding="utf-8").write("\n".join(lines))

def main(argv=None):
    ap = argparse.ArgumentParser(prog="oseasy pcap")
    ap.add_argument("cmd", choices=["analyze","small","dissect9003","media"])
    ap.add_argument("pcaps", nargs="+")
    ap.add_argument("-o","--outdir", default="outputs/pcap_analysis")
    a = ap.parse_args(argv)
    os.makedirs(a.outdir, exist_ok=True)
    if a.cmd == "analyze":
        for p in a.pcaps:
            print("[*] analyzing", p, flush=True)
            analyze(p, a.outdir)
        make_report(a.outdir)
        print("[+] done ->", a.outdir)
    elif a.cmd == "small":
        subprocess.run([TSHARK,"-r",a.pcaps[0],"-Y","not (udp.dstport==7778) and not (tcp.len>=20000)","-w",a.pcaps[1]],check=True)
        print("[+] control pcap ->", a.pcaps[1])
    elif a.cmd == "dissect9003":
        frames, errs = dissect_9003(a.pcaps[0], os.path.join(a.outdir,"9003_frames.jsonl"))
        print(json.dumps({"frames":len(frames),"errors":errs[:5]}, ensure_ascii=False, indent=2))
    elif a.cmd == "media":
        rows = tshark(a.pcaps[0], "ip.proto==17 && (udp.dstport==7771||udp.dstport==7778||udp.dstport==7777)",
                      ["frame.time_relative","ip.src","ip.dst","frame.len"])
        print(json.dumps(dissect_multicast(a.pcaps[0], rows), ensure_ascii=False, indent=2))

def run(argv=None):
    """Library entry: same as the command line main()."""
    return main(argv)


if __name__ == "__main__":
    main()
