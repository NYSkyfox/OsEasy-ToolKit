# -*- coding: utf-8 -*-
"""局域网发现：网段识别、ICMP/协议探测、ARP 补全、并发扫描。

探测手段（可按模式单选）：
  * UDP 9030 desktop-type  —— 收到应答即判定在网（最快，推荐）
  * UDP 8045 check-liss-sdk —— LissHelper 应答即在网
  * TCP 9003               —— 教师端主通道是否监听
  * ICMP（系统 ping 命令）  —— 不需要 root
  * ARP 缓存               —— 只读，MAC 补全 / 兜底
"""
from __future__ import annotations

import concurrent.futures
import ipaddress
import os
import re
import socket
import subprocess
import threading
import time

from . import lisshelper as LISS
from . import mmpc9030 as MMPC

MAX_HOSTS = 1024
DEFAULT_TIMEOUT = 0.7
DEFAULT_WORKERS = 64

IPV4_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")


# --------------------------------------------------------------------------
# 本机网段
# --------------------------------------------------------------------------
def local_ipv4():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _linux_networks():
    out = []
    try:
        txt = subprocess.check_output(["ip", "-4", "-o", "addr", "show"],
                                      stderr=subprocess.DEVNULL).decode("utf-8", "replace")
    except Exception:
        return out
    for line in txt.splitlines():
        m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)/(\d+)", line)
        if not m:
            continue
        ip, prefix = m.group(1), int(m.group(2))
        if ip.startswith("127.") or ip.startswith("169.254."):
            continue
        out.append({"ip": ip, "prefix": prefix})
    return out


def _windows_networks():
    """按适配器块解析 ipconfig（块内取 IPv4 及其后的子网掩码）。

    旧实现用两个全局正则各自收集再 zip：多网卡、某块缺掩码时会整体错位配对。
    这里按空行切块逐块解析，并过滤 127.* 与 169.254.*（链路本地）。
    """
    out = []
    try:
        txt = subprocess.check_output(["ipconfig"], stderr=subprocess.DEVNULL).decode("gbk", "replace")
    except Exception:
        try:
            txt = subprocess.check_output(["ipconfig"], stderr=subprocess.DEVNULL).decode("utf-8", "replace")
        except Exception:
            return out
    for block in re.split(r"\r?\n\s*\r?\n", txt):
        m_ip = re.search(r"(?:IPv4|IP Address)[^\d]*(\d+\.\d+\.\d+\.\d+)", block, re.I)
        if not m_ip:
            continue
        ip = m_ip.group(1)
        if ip.startswith("127.") or ip.startswith("169.254."):
            continue
        # 掩码只在本 IPv4 之后找，避免取到上一行的残留
        m_mask = re.search(r"(?:Subnet Mask|子网掩码)[^\d]*(\d+\.\d+\.\d+\.\d+)",
                           block[m_ip.end():], re.I)
        mask = m_mask.group(1) if m_mask else "255.255.255.0"
        try:
            prefix = ipaddress.IPv4Network("0.0.0.0/" + mask).prefixlen
        except Exception:
            prefix = 24
        out.append({"ip": ip, "prefix": prefix})
    return out


# 网段探测结果短缓存：Windows 上 ipconfig 要几十到几百毫秒，scan 内会连续调两次
_NET_CACHE_TTL = 5.0
_net_cache = {"at": 0.0, "rows": None}


def local_networks():
    """返回本机非回环 IPv4 网段 [{'ip','prefix','cidr'}]（几秒内复用同一份结果）。"""
    now = time.time()
    cached = _net_cache["rows"]
    if cached is not None and now - _net_cache["at"] < _NET_CACHE_TTL:
        return [dict(item) for item in cached]
    found = _linux_networks() if os.name != "nt" else _windows_networks()
    if not found:
        ip = local_ipv4()
        if not ip.startswith("127."):
            found = [{"ip": ip, "prefix": 24}]
    for item in found:
        item["cidr"] = str(ipaddress.ip_network("%s/%d" % (item["ip"], item["prefix"]), strict=False))
    _net_cache["rows"] = [dict(item) for item in found]
    _net_cache["at"] = now
    return found


def auto_cidr():
    """选一个可直接扫描的网段；优先与本机 IPv4 同 /24 的条目。

    前缀小于 /24 时收敛为包含本机 IP 的 /24（与旧行为一致）。
    """
    nets = local_networks()
    if not nets:
        return None
    local = local_ipv4()
    item = None
    if local and not local.startswith("127."):
        want_prefix = local.rsplit(".", 1)[0]
        for candidate in nets:
            if candidate["ip"].rsplit(".", 1)[0] == want_prefix:
                item = candidate
                break
    if item is None:
        item = nets[0]
    if item["prefix"] < 24:
        base = ipaddress.ip_network(item["ip"] + "/24", strict=False)
        return str(base)
    return item["cidr"]


def expand_cidr(cidr, max_hosts=MAX_HOSTS):
    """展开 CIDR 为主机地址（排除网络/广播地址）。"""
    net = ipaddress.ip_network(cidr, strict=False)
    if net.num_addresses > max_hosts + 2:
        raise ValueError("网段 %s 有 %d 个地址，超过上限 %d；请缩小范围（如 /24）"
                         % (cidr, net.num_addresses, max_hosts + 2))
    out = []
    for addr in net.hosts():
        out.append(str(addr))
        if len(out) >= max_hosts:
            break
    return out


def scan_targets(cidr=None, targets=None, max_hosts=MAX_HOSTS):
    if targets:
        out = []
        for t in targets:
            out.extend(_expand_target_token(t))
        seen, uniq = set(), []
        for ip in out:
            if ip not in seen:
                seen.add(ip)
                uniq.append(ip)
        return uniq[:max_hosts]
    cidr = cidr or auto_cidr()
    if not cidr:
        raise ValueError("无法自动识别网段，请显式指定 CIDR")
    return expand_cidr(cidr, max_hosts)


def _expand_target_token(token):
    token = token.strip()
    if not token:
        return []
    if "/" in token:
        return expand_cidr(token)
    if "-" in token and "." in token:
        head, _, tail = token.rpartition("-")
        if tail.isdigit() and head.count(".") == 3:
            start, end = int(head.rsplit(".", 1)[1]), int(tail)
            if start > end:
                start, end = end, start
            prefix = head.rsplit(".", 1)[0]
            return ["%s.%d" % (prefix, i) for i in range(start, end + 1)]
    return [token]


# --------------------------------------------------------------------------
# 探测原语
# --------------------------------------------------------------------------
def ping(host, timeout=DEFAULT_TIMEOUT):
    """系统 ping，返回 RTT 毫秒或 None。"""
    if os.name == "nt":
        cmd = ["ping", "-n", "1", "-w", str(max(200, int(timeout * 1000))), host]
    else:
        cmd = ["ping", "-c", "1", "-W", str(max(1, int(round(timeout)))), host]
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=timeout + 1.5)
    except Exception:
        return None
    if p.returncode != 0:
        return None
    text = p.stdout.decode("utf-8", "replace")
    m = re.search(r"time[=<]\s*([\d.]+)\s*ms", text, re.I)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            pass
    return 0.0 if re.search(r"TTL[=:]\s*\d+", text, re.I) else None


def tcp_open(host, port, timeout=0.4):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, int(port)))
        return True
    except Exception:
        return False
    finally:
        try:
            s.close()
        except OSError:
            pass


def probe_mmpc(host, port=9030, timeout=0.45, on_error=None):
    """9030 探 desktop-type；有回包返回文本，否则 None。

    on_error(str) 可选：发包失败（权限/网卡/广播未开等）时回调，
    让调用方能区分「发包失败」与「目标不在网」。
    """
    res = MMPC.send_one(host, port, {"type": "desktop-type"},
                        timeout=timeout, want_reply=True, drain=False)
    if res["replies"]:
        return res["replies"][0]["text"].strip()
    if res.get("error") and on_error is not None:
        try:
            on_error(res["error"])
        except Exception:                                     # noqa: BLE001
            pass
    return None


def probe_liss(host, port=8045, timeout=0.45, on_error=None):
    """8045 探 check-liss-sdk；语义同 probe_mmpc（含 on_error 回调）。"""
    res = LISS.send_one(host, port, {"type": "check-liss-sdk"},
                        timeout=timeout, want_reply=True, drain=False)
    if res["replies"]:
        return res["replies"][0]["text"].strip()
    if res.get("error") and on_error is not None:
        try:
            on_error(res["error"])
        except Exception:                                     # noqa: BLE001
            pass
    return None


# --------------------------------------------------------------------------
# ARP 缓存
# --------------------------------------------------------------------------
def arp_table():
    table = {}
    if os.name == "nt":
        try:
            txt = subprocess.check_output(["arp", "-a"], stderr=subprocess.DEVNULL).decode("gbk", "replace")
        except Exception:
            return table
        for line in txt.splitlines():
            m = re.search(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]{11,17})\s+\w+", line)
            if m:
                table[m.group(1)] = m.group(2).upper().replace("-", ":")
        return table
    path = "/proc/net/arp"
    if os.path.isfile(path):
        with open(path, "r", errors="replace") as f:
            next(f, None)
            for line in f:
                parts = line.split()
                if len(parts) >= 6 and parts[3] != "00:00:00:00:00:00":
                    table[parts[0]] = parts[3].upper()
        return table
    try:
        txt = subprocess.check_output(["arp", "-an"], stderr=subprocess.DEVNULL).decode("utf-8", "replace")
    except Exception:
        return table
    for line in txt.splitlines():
        m = re.search(r"\((\d+\.\d+\.\d+\.\d+)\) at ([0-9a-f:]{17})", line)
        if m:
            table[m.group(1)] = m.group(2).upper()
    return table


# --------------------------------------------------------------------------
# 扫描
# --------------------------------------------------------------------------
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

MMPC_MEANING = {
    "vdi": "VDI 虚拟桌面",
    "non-vdi": "本地桌面（非 VDI）",
}

LISS_MEANING = {
    "success": "LissHelper 在运行，且能加载 LISS SDK",
    "failed": "LissHelper 在运行，但未加载 LISS SDK",
}

EVIDENCE_LABEL = [
    ("icmp", "ICMP"),
    ("mmpc", "9030"),
    ("liss", "8045"),
    ("9003", "9003"),
    ("arp", "ARP"),
]


def explain_mmpc(text):
    """把 9030 回包内容翻成一句人话。"""
    text = (text or "").strip()
    if not text:
        return "9030 有应答"
    meaning = MMPC_MEANING.get(text.lower())
    if meaning:
        return "9030 应答 %s（%s）" % (text, meaning)
    return "9030 应答 %s（未收录的含义，原样保留）" % text


def explain_liss(text):
    """把 8045 回包内容翻成一句人话。"""
    text = (text or "").strip()
    if not text:
        return "8045 有应答"
    meaning = LISS_MEANING.get(text.lower())
    if meaning:
        return "8045 应答 %s（%s）" % (text, meaning)
    return "8045 应答 %s（未收录的含义，原样保留）" % text


def evidence_text(rec):
    """短依据串，例如 "ICMP、9030"。"""
    ev = rec.get("evidence") or []
    labels = []
    for key, label in EVIDENCE_LABEL:
        if key in ev:
            labels.append(label)
    return "、".join(labels)


def build_detail(rec):
    """把一条结果翻成可直接展示的中文说明。"""
    bits = []
    ev = rec.get("evidence") or []
    if "icmp" in ev:
        rtt = rec.get("rtt_ms")
        bits.append("ICMP 可达 %.1f ms" % rtt if rtt else "ICMP 可达")
    if rec.get("mmpc"):
        bits.append(explain_mmpc(rec["mmpc"]))
    if rec.get("liss"):
        bits.append(explain_liss(rec["liss"]))
    if (rec.get("ports") or {}).get("9003"):
        bits.append("9003 可连接（该端口有服务在监听：教师端主通道）")
    if not bits and "arp" in ev:
        bits.append("仅出现在本机 ARP 缓存里（目标可能屏蔽了 ICMP 与 UDP 探测）")
    if rec.get("probe_error"):
        # 部分探测发包失败：必须显式说明，别让人误判成「目标不在网」
        bits.append(rec["probe_error"])
    return " ｜ ".join(bits)


def label_of(rec):
    """人话类型标签。"""
    if rec.get("mmpc") or rec.get("liss") or (rec.get("ports") or {}):
        return "Os-Easy 终端"
    if "arp" in (rec.get("evidence") or []) and not (
            rec.get("mmpc") or rec.get("liss") or ("icmp" in (rec.get("evidence") or []))):
        return "仅 ARP"
    return "在线（未识别）"


def confidence_of(rec):
    if rec.get("mmpc") or rec.get("liss") or (rec.get("ports") or {}):
        return "高"
    if "icmp" in (rec.get("evidence") or []):
        return "中"
    return "低"


def derive_evidence(rec):
    """依据字段缺失时，从已有结果反推证据链（兼容旧缓存/外部构造的记录）。"""
    ev = []
    if rec.get("kind") == "arp":
        return ["arp"]
    if rec.get("mmpc"):
        ev.append("mmpc")
    if rec.get("liss"):
        ev.append("liss")
    if (rec.get("ports") or {}).get("9003"):
        ev.append("9003")
    if rec.get("rtt_ms") is not None:
        ev.append("icmp")
    if not ev and (rec.get("detail") or "").strip():
        ev.append("icmp")
    return ev


def finalize(rec):
    """补齐 label / confidence / evidence / detail 派生字段。"""
    rec["evidence"] = list(rec.get("evidence") or derive_evidence(rec))
    rec["label"] = label_of(rec)
    rec["confidence"] = confidence_of(rec)
    rec["detail"] = build_detail(rec)
    return rec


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
            evidence.append("9003")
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


def format_table(rows):
    lines = ["IP                MAC               延迟      判定            依据          详情",
             "-" * 118]
    for r in rows:
        lines.append("%-17s %-17s %-9s %-15s %-13s %s" % (
            r["ip"], r.get("mac") or "-",
            ("%.1fms" % r["rtt_ms"]) if r.get("rtt_ms") is not None else "-",
            r.get("label") or r.get("kind") or "-",
            evidence_text(r) or "-",
            r.get("detail") or ""))
    return "\n".join(lines)
