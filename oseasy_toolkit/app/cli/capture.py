# -*- coding: utf-8 -*-
"""CLI 实时抓包子命令：前台抓包 + 实时解码行 + 结束统计。"""
from __future__ import annotations

import sys
import time

from oseasy_toolkit.app.cli.shared import _log


def _print_ports():
    from oseasy_toolkit.core import ports as PORTS
    print("%-6s %-5s %s" % ("端口", "协议", "说明"))
    print("-" * 74)
    for port, proto, desc in PORTS.PORTS:
        print("%-6d %-5s %s" % (port, proto.upper(), desc))
    print("-" * 74)
    print("共 %d 个端口（UDP %d / TCP %d）"
          % (len(PORTS.PORTS), len(PORTS.udp_ports()), len(PORTS.tcp_ports())))


def cmd_capture(args):
    """实时抓包：raw(需管理员) / listen(免管理员) / auto。返回进程退出码。"""
    from oseasy_toolkit.features.capture import live

    if args.list_ports:
        _print_ports()
        return 0

    out = args.out or None
    if out and args.mode != "listen" and not out.lower().endswith((".pcap", ".pcapng")):
        _log("提示：raw 模式输出的是 pcap，建议扩展名用 .pcap", "warn")

    def on_event(text):
        _log(text, "warn")

    def on_packet(rec):
        if args.quiet:
            return
        note = ("  " + rec["note"]) if rec.get("note") else ""
        print("[%8.3f] %-3s %s:%s -> %s:%s len=%d%s"
              % (rec["rel"], rec["proto"], rec["src"], rec["sport"],
                 rec["dst"], rec["dport"], rec["length"], note))

    cap = live.LiveCapture(mode=args.mode, ports=args.ports, all_ports=args.all,
                           out_path=out, on_packet=on_packet, on_event=on_event,
                           capture_ip=args.ip or None)
    try:
        info = cap.start()
    except live.CaptureError as exc:
        _log("抓包无法开始：%s" % exc, "err")
        return 2

    _log("抓包开始：模式=%s，%s%s" % (
        info["mode"],
        "全部端口" if info["all_ports"] else ("%d 个端口" % len(info["ports"])),
        ("，输出 %s" % info["out_path"]) if info["out_path"] else ""), "ok")
    if info["mode"] == "listen":
        _log("listen 模式只能收到广播/组播/发给本机的包；要抓全部进出流量请用管理员跑 --mode raw", "warn")

    started = time.time()
    try:
        while cap.running:
            if args.time and (time.time() - started) >= args.time:
                break
            time.sleep(0.2)
    except KeyboardInterrupt:
        _log("收到 Ctrl-C，正在停止…", "warn")
    finally:
        stats = cap.stop()

    print("")
    print("=" * 66)
    print("抓包结束：共 %d 包 / %d 字节，用时 %.1fs"
          % (stats["total"], stats["bytes"], (stats.get("elapsed") or 0)))
    by_port = stats.get("by_port") or {}
    if by_port:
        print("端口分布：")
        for key in sorted(by_port, key=lambda k: -by_port[k])[:12]:
            print("  %-12s %d" % (key, by_port[key]))
    if stats.get("out_path"):
        print("输出：%s" % stats["out_path"])
    for note in (stats.get("notes") or [])[-5:]:
        print("提示：%s" % note)
    return 0
