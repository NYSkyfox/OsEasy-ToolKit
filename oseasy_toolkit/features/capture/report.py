# -*- coding: utf-8 -*-
"""抓包分析的编排与报告：analyze/summary 组装、markdown/jsonl 落盘、命令行入口 main()。"""
from __future__ import annotations

import argparse
import collections
import json
import os
import subprocess

from oseasy_toolkit.reporting.log import CallbackLog, null_log
from oseasy_toolkit.features.capture.pcap_io import TSHARK, capinfos, proto_hierarchy, tshark
from oseasy_toolkit.features.capture.dissect9003 import dissect_9003
from oseasy_toolkit.features.capture.dissect_tlv import (
    dissect_7777,
    dissect_arp,
    dissect_filetransfer,
    dissect_local,
    dissect_multicast,
    dissect_tls,
    parse_7778_header,
)


# ---------------------------------------------------------------- 主流程
def analyze(pcap, outdir, log=None):
    """解析单个抓包并落盘 summary/各协议 jsonl；log 只作透传（保持既有输出文案）。"""
    log = log or null_log
    name = os.path.splitext(os.path.basename(pcap))[0]
    od = os.path.join(outdir, name)
    os.makedirs(od, exist_ok=True)
    summary = {"file": os.path.abspath(pcap), "name": name}
    ci = capinfos(pcap)
    summary["capinfos"] = ci.strip().splitlines()
    summary["protocol_hierarchy"] = proto_hierarchy(pcap)

    # ---- 小包文件(控制面)
    small = os.path.join(od, "_control.pcapng")
    subprocess.run([TSHARK, "-r", pcap, "-Y", "not (udp.dstport==7778) and not (tcp.len>=20000)",
                    "-w", small], capture_output=True)
    summary["control_pcap"] = {"path": small, "bytes": os.path.getsize(small) if os.path.exists(small) else None}

    # ---- 9003
    frames, errs = dissect_9003(small, os.path.join(od, "9003_frames.jsonl"), log)
    cmds = collections.Counter(f["cmd"] for f in frames)
    summary["9003"] = {"frames": len(frames), "errors": errs[:10],
                       "cmd_top": {hex(k): v for k, v in cmds.most_common(30)},
                       "bytes": {"server->client": sum(f["payload_len"] for f in frames if f["dir"] == "server->client"),
                                 "client->server": sum(f["payload_len"] for f in frames if f["dir"] == "client->server")},
                       "kinds": dict(collections.Counter(f["kind"] for f in frames))}
    # 9003 帧速/JPEG 统计
    jp = [f for f in frames if f["kind"] == "jpeg"]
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
    loc = dissect_local(small, os.path.join(od, "local_commands.jsonl"), log)
    summary["local_bus"] = {"packets": len(loc),
                            "types": dict(collections.Counter(
                                (x.get("bus_type") or x["kind"]) for x in loc)),
                            "ports": dict(collections.Counter(f'{x["sport"]}->{x["dport"]}' for x in loc))}

    # ---- 文件分发: 8555 控制 + 9100 数据
    summary["file_transfer"] = dissect_filetransfer(small, od, log)

    # ---- ARP / TLS
    summary["arp"] = dissect_arp(small)
    summary["tls"], summary["x509_names"] = dissect_tls(small)

    # ---- 媒体统计(大文件直读, 只取元数据)
    media_rows = tshark(pcap, "ip.proto==17 && (udp.dstport==7771 || udp.dstport==7778 || udp.dstport==7777)",
                        ["frame.time_relative", "ip.src", "ip.dst", "frame.len"])
    summary["multicast"] = dissect_multicast(pcap, media_rows)

    # ---- 7778 包头(采样前 400 包 + 中段 200 包)
    samp = tshark(pcap, "udp.dstport==7778",
                  ["frame.number", "frame.len", "data.data"])
    samp_head = samp[:400] + samp[len(samp)//2: len(samp)//2+200]
    hsum, hdrs = parse_7778_header([[x[1], x[2]] for x in samp_head if len(x) >= 3])
    summary["screen_stream_header"] = hsum
    with open(os.path.join(od, "7778_headers_sample.json"), "w", encoding="utf-8") as fh:
        json.dump(hdrs, fh, ensure_ascii=False, indent=1)

    # ---- 大回环 TCP 流
    lb = tshark(pcap, "frame.len>60000", ["frame.time_relative", "tcp.srcport", "tcp.dstport", "tcp.len", "tcp.stream"])
    lstat = {"frames": len(lb), "bytes": sum(int(r[3]) for r in lb if len(r) > 3 and r[3].isdigit())}
    con = collections.Counter((r[1], r[2]) for r in lb if len(r) >= 5)
    lstat["connections"] = len(con)
    lstat["top_pairs"] = con.most_common(5)
    if lb:
        t0, t1 = float(lb[0][0]), float(lb[-1][0])
        lstat["window_s"] = round(t1-t0, 1)
        lstat["KBps"] = round(lstat["bytes"]/max(t1-t0, 0.1)/1024, 1)
    summary["big_loopback_tcp"] = lstat

    json.dump(summary, open(os.path.join(od, "summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    return summary


def make_report(outdir, log=None):
    """汇总两机结果生成 REPORT.md（log 预留透传，当前不产生输出）。"""
    log = log or null_log
    lines = ["# Os-Easy 抓包分析报告 (自动生成)", ""]
    for name in sorted(os.listdir(outdir)):
        p = os.path.join(outdir, name, "summary.json")
        if not os.path.exists(p):
            continue
        s = json.load(open(p, encoding="utf-8"))
        lines.append(f"## {name}")
        lines.append("")
        cap = {l.split(":", 1)[0].strip(): l.split(":", 1)[1].strip() for l in s["capinfos"] if ":" in l}
        lines.append(f"- 包数: {cap.get('Number of packets')} / 时长: {cap.get('Capture duration')}")
        st = s.get("9003", {})
        lines.append(f"- 9003: {st.get('frames')} 帧, cmd 分布 {st.get('cmd_top')}")
        if "jpeg" in st:
            lines.append(f"- 9003 屏幕监看 JPEG: {st['jpeg']}")
        lines.append(f"- 7777 教师: " + ", ".join(f"{k}(ch={v['channel']}, mac={v['mac']})" for k, v in s.get("channelscan", {}).items()))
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
        lines.append(f"- TLS: {json.dumps(s.get('tls', {}), ensure_ascii=False)[:600]}")
        lines.append(f"- 大回环TCP: {s.get('big_loopback_tcp')}")
        lines.append("")
    open(os.path.join(outdir, "REPORT.md"), "w", encoding="utf-8").write("\n".join(lines))


def main(argv=None, log=None):
    """命令行入口：返回进程退出码（0=成功，2=输入不合法）。

    log 缺省打到 stdout（CLI 文案与拆分前逐字一致）。输入文件不存在时以前会
    一路跑到底最终返回 None（被上层当成 0，脚本以为分析成功），现在先校验。
    """
    log = log if log is not None else CallbackLog()
    ap = argparse.ArgumentParser(prog="oseasy pcap")
    ap.add_argument("cmd", choices=["analyze", "small", "dissect9003", "media"])
    ap.add_argument("pcaps", nargs="+")
    ap.add_argument("-o", "--outdir", default="outputs/pcap_analysis")
    a = ap.parse_args(argv)

    missing = [p for p in a.pcaps if not os.path.exists(p)]
    if missing:
        log("[!] 输入文件不存在: %s" % "、".join(missing))
        return 2
    if a.cmd == "small" and len(a.pcaps) != 2:
        log("[!] small 需要两个文件: <输入.pcapng> <输出.pcapng>")
        return 2

    os.makedirs(a.outdir, exist_ok=True)
    if a.cmd == "analyze":
        for p in a.pcaps:
            log("[*] analyzing %s" % p)
            analyze(p, a.outdir, log)
        make_report(a.outdir, log)
        log("[+] done -> %s" % a.outdir)
    elif a.cmd == "small":
        subprocess.run([TSHARK, "-r", a.pcaps[0], "-Y", "not (udp.dstport==7778) and not (tcp.len>=20000)", "-w", a.pcaps[1]], check=True)
        log("[+] control pcap -> %s" % a.pcaps[1])
    elif a.cmd == "dissect9003":
        frames, errs = dissect_9003(a.pcaps[0], os.path.join(a.outdir, "9003_frames.jsonl"), log)
        log(json.dumps({"frames": len(frames), "errors": errs[:5]}, ensure_ascii=False, indent=2))
    elif a.cmd == "media":
        rows = tshark(a.pcaps[0], "ip.proto==17 && (udp.dstport==7771||udp.dstport==7778||udp.dstport==7777)",
                      ["frame.time_relative", "ip.src", "ip.dst", "frame.len"])
        log(json.dumps(dissect_multicast(a.pcaps[0], rows), ensure_ascii=False, indent=2))
    return 0


def run(argv=None, log=None):
    """Library entry: same as the command line main()."""
    return main(argv, log)
