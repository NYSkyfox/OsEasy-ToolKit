# -*- coding: utf-8 -*-
"""环境页：按本机网段扫描设备，并复用首页已缓存的教师机信息（不重复探测）。"""
from __future__ import annotations

import ipaddress

from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.features.home import status as HOME
from oseasy_toolkit.features.scan import networks as NET
from oseasy_toolkit.features.scan import scan as SCAN

SCAN_MODE = "auto"
SCAN_TIMEOUT = 0.7
SCAN_WORKERS = 64
#: 超过 /22 的网段收窄到本机所在 /24，避免一次展开几万个地址
SUB_SCAN_MAX_HOSTS = 1022


def _network(cidr, ip=""):
    try:
        net = ipaddress.ip_network(str(cidr or "").strip(), strict=False)
    except ValueError:
        return ""
    if net.version != 4:
        return ""
    if net.num_addresses > SUB_SCAN_MAX_HOSTS + 2:
        if not ip:
            return ""
        try:
            net = ipaddress.ip_network("%s/24" % ip, strict=False)
        except ValueError:
            return ""
    return str(net)


def detect_subnets(local_networks=None):
    """本机所有非回环 IPv4 网段；过大的网段收窄到本机 /24，默认全部扫描。"""
    rows = (local_networks or NET.local_networks)()
    out, seen = [], set()
    for row in rows or []:
        ip = str(row.get("ip") or "").strip()
        cidr = row.get("cidr") or ""
        if not cidr and ip and row.get("prefix"):
            cidr = "%s/%s" % (ip, row.get("prefix"))
        cidr = _network(cidr, ip)
        if cidr and cidr not in seen:
            seen.add(cidr)
            out.append(cidr)
    return out


def normalize_teachers(value):
    """把首页教师机缓存整理为 [{ip, channels, masks}]，不改原缓存。"""
    if not isinstance(value, dict):
        return None
    raw_items = value.get("items")
    if not isinstance(raw_items, list):
        raw_items = []
    if not raw_items:
        raw_items = [{"ip": ip} for ip in (value.get("ips") or [])]
    default_chans = list(value.get("channels") or [])
    default_masks = list(value.get("masks") or [])
    items, seen = [], set()
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        ip = str(raw.get("ip") or "").strip()
        if not ip or ip in seen:
            continue
        seen.add(ip)
        masks = raw.get("masks")
        masks = list(masks) if isinstance(masks, (list, tuple, set)) else list(default_masks)
        chans = raw.get("channels")
        if not isinstance(chans, (list, tuple, set)):
            chans = []
        chans = sorted(int(one) for one in chans if str(one).isdigit())
        if not chans:
            chans = sorted({one for mask in masks for one in CHANNEL.channels_of(mask)})
            if not chans:
                chans = sorted(default_chans)
        items.append({"ip": ip, "channels": chans, "masks": masks})
    return {"items": items, "count": len(items), "at": value.get("at"),
            "text": value.get("text") or "", "raw": value}


def cached_teachers(value=None):
    """只读首页教师机缓存（不触发 7777 重新探测）；无缓存返回 None。"""
    if value is None:
        value = HOME.teachers_cached(HOME.TTL_DISPLAY)
    return normalize_teachers(value)


def teachers_in(cidr, cache):
    if not cache:
        return []
    try:
        net = ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return []
    out = []
    for item in cache.get("items") or []:
        try:
            if ipaddress.ip_address(item.get("ip") or "") in net:
                out.append(item)
        except ValueError:
            continue
    return out


def describe_teachers(cidr, cache):
    """分组标题用：区分“没有缓存”和“缓存里该网段没有教师机”。"""
    if cache is None:
        return "教师机：缓存未取得（请在首页刷新教师机列表，本页不重复探测）"
    items = teachers_in(cidr, cache)
    if not items:
        return "教师机：未发现（来自首页缓存）"
    parts = []
    for item in items:
        chans = item.get("channels") or []
        chan_text = "频道 %s" % "、".join(str(one) for one in chans) if chans else "频道未知"
        parts.append("%s（%s）" % (item.get("ip") or "-", chan_text))
    return "教师机：" + "；".join(parts)


def teacher_for_ip(ip, cache):
    """按 IP 找缓存里的教师机条目；没匹配返回 None。"""
    target = str(ip or "").strip()
    if not target or not cache:
        return None
    for item in cache.get("items") or []:
        if str(item.get("ip") or "").strip() == target:
            return item
    return None


def _ip_key(ip):
    try:
        return (0, tuple(int(part) for part in str(ip or "").split(".")))
    except (TypeError, ValueError):
        return (1, str(ip or ""))


def sort_devices(cidr, devices, cache):
    """组内排序：缓存里的教师机置顶，其余按 IP 升序。"""
    teacher_ips = {item.get("ip") for item in teachers_in(cidr, cache)}
    return sorted(devices or (), key=lambda rec: (
        0 if rec.get("ip") in teacher_ips else 1, _ip_key(rec.get("ip"))))


def scan_subnet(cidr, stop_event=None, on_progress=None, mode=None, timeout=None,
                workers=None):
    """扫描一个网段的在线设备（复用 features.scan 的综合模式）。"""
    return SCAN(cidr=cidr, mode=mode or SCAN_MODE,
                timeout=SCAN_TIMEOUT if timeout is None else timeout,
                workers=SCAN_WORKERS if workers is None else workers,
                stop_event=stop_event, on_progress=on_progress)


def scan_groups(cidrs, scanner=None, stop_event=None, on_group=None,
                on_progress=None):
    """按网段顺序扫描；单个网段失败只记录 error，不拖垮其它网段。"""
    scan_one = scanner or scan_subnet
    groups = []
    for cidr in cidrs or ():
        if stop_event is not None and stop_event.is_set():
            break
        error = ""
        devices = []
        try:
            devices = scan_one(cidr, stop_event=stop_event,
                               on_progress=on_progress) or []
        except Exception as exc:                 # noqa: BLE001 - 一个网段失败不影响其它
            error = str(exc)
        group = {"cidr": cidr, "devices": list(devices), "error": error}
        groups.append(group)
        if on_group is not None:
            on_group(group)
    return groups


__all__ = ["SCAN_MODE", "SCAN_TIMEOUT", "SCAN_WORKERS", "detect_subnets",
           "normalize_teachers", "cached_teachers", "teachers_in",
           "describe_teachers", "teacher_for_ip", "sort_devices",
           "scan_subnet", "scan_groups"]
