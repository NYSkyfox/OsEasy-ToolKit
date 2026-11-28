# -*- coding: utf-8 -*-
"""本机网段识别：IPv4 探测、Windows ipconfig 块解析、Linux ip 命令、短缓存与 CIDR 展开。"""
from __future__ import annotations

import ipaddress
import os
import re
import socket
import subprocess
import time

MAX_HOSTS = 1024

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
