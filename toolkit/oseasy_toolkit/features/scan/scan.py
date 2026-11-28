# -*- coding: utf-8 -*-
"""扫描编排：模式矩阵与说明文案、并发调度、ARP 回填、结果排序与汇总统计。"""
from __future__ import annotations

import concurrent.futures
import ipaddress
import threading

from oseasy_toolkit.features.scan.networks import (MAX_HOSTS, local_networks,
                                                   scan_targets)
from oseasy_toolkit.features.scan.probe import (DEFAULT_TIMEOUT, DEFAULT_WORKERS,
                                                arp_table, finalize, label_of, ping,
                                                probe_liss, probe_mmpc, tcp_open)

# --------------------------------------------------------------------------
# 模式与语义说明
# --------------------------------------------------------------------------
MODES = ("udp9030", "udp8045", "os-easy", "auto", "icmp", "arp")

MODE_LABELS = [
    ("udp9030", "9030 寻呼（推荐）"),
    ("udp8045", "8045 寻呼"),
    ("os-easy", "Os-Easy 三重指纹"),
    ("auto", "综合（ping+指纹+ARP）"),
    ("icmp", "仅 ping"),
    ("arp", "仅 ARP 缓存"),
]

MODE_HINTS = {
    "udp9030": "只向 9030 发一条查询，收到应答即判定在网 —— 最快、最省，不产生额外副作用",
    "udp8045": "只向 8045 发一条查询，LissHelper 应答即判定在网",
    "os-easy": "9030 + 8045 + 9003 三重指纹，用于区分 Os-Easy 组件与服务类型",
    "auto": "ping + 三重指纹 + ARP 兜底，最全但最慢",
    "icmp": "只发 ICMP（系统 ping），适合只判断是否在线",
    "arp": "只读本机 ARP 缓存，不发包",
}


def summarize(rows):
    """统计各类型数量，供状态栏使用。"""
    out = {"total": len(rows), "os-easy": 0, "online": 0, "arp": 0}
    for rec in rows:
        label = rec.get("label") or label_of(rec)
        if label == "Os-Easy 终端":
            out["os-easy"] += 1
        elif label == "仅 ARP":
            out["arp"] += 1
        else:
            out["online"] += 1
    return out


# --------------------------------------------------------------------------
# 扫描
# --------------------------------------------------------------------------
def _new_rec(host):
    return {"ip": host, "mac": None, "rtt_ms": None, "kind": "online",
            "label": "", "confidence": "", "evidence": [],
            "mmpc": None, "liss": None, "ports": {}, "detail": ""}


def scan(cidr=None, targets=None, mode="auto", timeout=DEFAULT_TIMEOUT,
         workers=DEFAULT_WORKERS, mmpc_port=9030, liss_port=8045,
         teacher_port=9003, stop_event=None, on_progress=None, on_host=None,
         max_hosts=MAX_HOSTS, on_error=None):
    """并发扫描并返回在线主机列表（Os-Easy 优先、IP 升序）。

    on_error(host, message) 可选：某次探测「发包失败」（权限/网卡/广播未开等）
    时回调，用来区分发包失败与目标不在网；有其它证据的主机会把首个错误写进
    detail。

    mode:
      udp9030  只发 9030 查询，收到应答即在网（默认推荐，最快）
      udp8045  只发 8045 查询
      os-easy  9030 + 8045 + 9003 三重指纹
      auto     ping + 三重指纹 + ARP 兜底
      icmp     只 ping
      arp      只读 ARP 缓存
    """
    if mode not in MODES:
        raise ValueError("未知扫描模式 %r（可选：%s）" % (mode, "、".join(MODES)))
    stop_event = stop_event or threading.Event()
    hosts = scan_targets(cidr, targets, max_hosts=max_hosts)
    total = len(hosts)
    found = []
    done = {"n": 0}
    lock = threading.Lock()

    probe_icmp = mode in ("auto", "icmp")
    probe_9030 = mode in ("auto", "os-easy", "udp9030")
    probe_8045 = mode in ("auto", "os-easy", "udp8045")
    probe_9003 = mode in ("auto", "os-easy")
    want_arp_backfill = mode in ("auto", "arp")
    # 本机 IP 不做 9003 探测：教师端按"对端 IP"记节点，同 IP 再连一次会把本机已有
    # 会话踢掉（约 1~2 秒掉线）。跳过自身即可避免这个自伤路径。
    try:
        self_ips = set(item["ip"] for item in local_networks())
    except Exception:
        self_ips = set()
    udp_only = mode in ("udp9030", "udp8045")
    udp_timeout = min(0.8, max(0.25, timeout)) if udp_only else min(0.5, timeout)

    def task(host):
        if stop_event.is_set():
            return None
        rec = _new_rec(host)
        evidence = rec["evidence"]
        errors = []

        def note_error(message, _host=host):
            """记录首个发包错误，并回调给上层（不打断其它探测）。"""
            if not errors:
                errors.append(message)
            if on_error is not None:
                try:
                    on_error(_host, message)
                except Exception:                             # noqa: BLE001
                    pass

        if probe_icmp:
            rtt = ping(host, timeout)
            if rtt is not None:
                rec["rtt_ms"] = rtt
                evidence.append("icmp")
        if probe_9030:
            reply = probe_mmpc(host, mmpc_port, udp_timeout, on_error=note_error)
            if reply is not None:
                rec["mmpc"] = reply
                evidence.append("mmpc")
        if probe_8045:
            reply = probe_liss(host, liss_port, udp_timeout, on_error=note_error)
            if reply is not None:
                rec["liss"] = reply
                evidence.append("liss")
        if probe_9003 and host not in self_ips and tcp_open(host, teacher_port, min(0.4, timeout)):
            rec["ports"][str(teacher_port)] = "open"
            evidence.append("teacher")   # 端口号在 rec["ports"] 里，键与端口解耦
        if not evidence:
            return None
        if errors:
            rec["probe_error"] = "部分探测发包失败：%s" % errors[0]
        rec["kind"] = "os-easy" if (rec["mmpc"] or rec["liss"] or rec["ports"]) else "online"
        return finalize(rec)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [pool.submit(task, h) for h in hosts]
        for fut in concurrent.futures.as_completed(futures):
            with lock:
                done["n"] += 1
                if on_progress:
                    on_progress(done["n"], total)
            try:
                rec = fut.result()
            except Exception:
                rec = None
            if rec:
                found.append(rec)
                if on_host:
                    on_host(rec)

    table = arp_table()
    if table:
        # MAC 只作补充，不参与"在线"判定；ARP 回填按模式在下面单独处理
        for rec in found:
            rec["mac"] = table.get(rec["ip"])
        if want_arp_backfill:
            known = set(r["ip"] for r in found)
            target_set = set(hosts)
            for ip, mac in table.items():
                if stop_event.is_set():
                    break
                if ip in known or ip not in target_set:
                    continue
                rec = _new_rec(ip)
                rec["mac"] = mac
                rec["kind"] = "arp"
                rec["evidence"] = ["arp"]
                found.append(finalize(rec))
                if on_host:
                    on_host(rec)

    def sort_key(rec):
        try:
            ip_int = int(ipaddress.ip_address(rec["ip"]))
        except Exception:
            ip_int = 0
        return (0 if rec.get("kind") == "os-easy" else 1, ip_int)

    found.sort(key=sort_key)
    return found
