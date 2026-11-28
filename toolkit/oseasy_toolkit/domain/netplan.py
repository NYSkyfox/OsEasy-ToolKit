# -*- coding: utf-8 -*-
"""本机 IP 配置的推荐与校验（纯逻辑，无 IO）：给出 IP 就能推掩码/网关/DNS。

机房场景：学校把每台机器设成手动 IP（1 号机 192.168.1.1、2 号机 192.168.1.2 …），
但 Windows 改成手动时要一次性填 IP / 子网掩码 / 默认网关 / DNS，多数人不知道填什么。
本模块把这些「惯例值」推出来，并在明显冲突时给出可读的警告。

只依赖 core.net 的 IP 数学，不碰任何系统接口（真正的设置动作在 platform/win/netcfg.py）。
"""
from __future__ import annotations

from oseasy_toolkit.core import net as NET

#: 机房最常用的前缀长度（255.255.255.0，一个网段 254 台可用）
DEFAULT_PREFIX = 24

#: 常见网关末段候选（按顺序尝试，跳过与目标 IP 冲突的）
GATEWAY_SUFFIX_CANDIDATES = (254, 1, 253, 250)

#: 座位号可用范围
SEAT_RANGE = (1, 254)


def ip_for_seat(seat, base="192.168.1"):
    """座位号 -> IP：ip_for_seat(23) -> '192.168.1.23'。

    base 可以是前三段（192.168.1）或任何一段起始地址（会取它的前三段）。
    """
    try:
        seat = int(seat)
    except (TypeError, ValueError):
        raise ValueError("座位号必须是数字：%r" % (seat,))
    low, high = SEAT_RANGE
    if not low <= seat <= high:
        raise ValueError("座位号需在 %d..%d：%r" % (low, high, seat))
    text = (base or "").strip()
    if "/" in text:
        text = text.split("/", 1)[0]
    parts = [p for p in text.split(".") if p != ""]
    if len(parts) < 3:
        raise ValueError("网段前缀需要前三段，如 192.168.1：%r" % (base,))
    head = ".".join(parts[:3])
    if NET.ipv4_to_int(head + ".0") is None:
        raise ValueError("网段前缀不是合法 IPv4：%r" % (base,))
    return "%s.%d" % (head, seat)


def suggest_gateway(ip, prefix=DEFAULT_PREFIX):
    """给一个 IP，推荐默认网关（跳过与它冲突的末段）。"""
    value = NET.ipv4_to_int(ip)
    if value is None:
        raise ValueError("无效的 IP：%r" % (ip,))
    head = ".".join(str((value >> s) & 0xFF) for s in (24, 16, 8))
    used = value & 0xFF
    for suffix in GATEWAY_SUFFIX_CANDIDATES:
        if suffix != used:
            return "%s.%d" % (head, suffix)
    return ""


def plan(ip, mask=None, gateway=None, dns=None, prefix=None):
    """生成一份可读的配置建议：返回 dict（含 notes/warnings/ready）。

    参数都尽量宽容：只给 ip 就能推其余三项；给了 mask 就按 mask 反推前缀。
    dns 可以是字符串（逗号分隔）或列表。
    """
    text = (ip or "").strip()
    if NET.ipv4_to_int(text) is None:
        raise ValueError("无效的 IP 地址：%r" % (ip,))

    notes = []
    problems = []
    warnings = []

    # ---- 前缀 / 掩码
    if mask:
        bits = NET.mask_to_prefix(str(mask).strip())
    elif prefix is not None:
        bits = int(prefix)
    else:
        bits = DEFAULT_PREFIX
    mask_text = NET.prefix_to_mask(bits)
    network = NET.network_address(text, bits)
    broadcast = NET.broadcast_address(text, bits)
    usable = NET.usable_hosts(bits)

    # ---- 网关
    given_gateway = (gateway or "").strip()
    gateway_from_suggestion = False
    if given_gateway:
        gw = given_gateway
    else:
        gw = suggest_gateway(text, bits)
        gateway_from_suggestion = bool(gw)

    # ---- DNS
    if isinstance(dns, (list, tuple)):
        dns_list = [str(d).strip() for d in dns if str(d).strip()]
    else:
        dns_list = [d.strip() for d in str(dns or "").replace(";", ",").split(",")
                    if d.strip()]
    if not dns_list and gw:
        dns_list = [gw]
        notes.append("DNS 默认填网关（多数学校机房就是这台机器兼做 DNS）")

    # ---- 校验
    last = NET.ipv4_to_int(text) & 0xFF
    if last == 0:
        problems.append("末段 .0 是网络地址，不能分配给机器（请用 .1 ~ .254）")
    if last == 255:
        problems.append("末段 .255 是广播地址，不能分配给机器（请用 .1 ~ .254）")
    if not NET.is_private_ipv4(text):
        warnings.append("%s 不是私网地址（10.x / 172.16-31.x / 192.168.x），机房内网请确认" % text)
    if gw:
        if NET.ipv4_to_int(gw) is None:
            problems.append("默认网关不是合法 IP：%r" % (gw,))
        elif gw == text:
            problems.append("默认网关不能和自己的 IP 相同（%s）" % gw)
        elif not NET.same_subnet(text, gw, bits):
            warnings.append("默认网关 %s 与本机不在同一网段（/%d），按此设置可能上不了网"
                            % (gw, bits))
    for one in dns_list:
        if NET.ipv4_to_int(one) is None:
            problems.append("DNS 不是合法 IP：%r" % (one,))

    notes.append("掩码 %s（/%d）= 同网段最多 %d 台可用，%s ~ %s"
                 % (mask_text, bits, usable, network, broadcast))
    if gateway_from_suggestion:
        notes.append("网关 %s 是按常见惯例推的（机房出口常见 .254 / .1），"
                     "不确定就看同屋另一台能上网的机器" % gw)

    return {
        "ip": text, "mask": mask_text, "prefix": bits,
        "network": network, "broadcast": broadcast, "usable": usable,
        "gateway": gw, "gateway_suggested": gateway_from_suggestion,
        "dns": dns_list,
        "notes": notes, "warnings": warnings, "problems": problems,
        "ready": not problems,
    }


def describe(plan_dict):
    """把 plan() 的结果整理成一段中文（CLI/日志用）。"""
    p = plan_dict
    lines = [
        "IP 地址   : %s" % p["ip"],
        "子网掩码 : %s  (/%d，%d 台可用)" % (p["mask"], p["prefix"], p["usable"]),
        "默认网关 : %s%s" % (p["gateway"] or "（不填）",
                             "  ← 推荐值" if p.get("gateway_suggested") else ""),
        "DNS      : %s" % (", ".join(p["dns"]) or "（不填）"),
        "网段     : %s ~ %s" % (p["network"], p["broadcast"]),
    ]
    for note in p.get("notes") or []:
        lines.append("说明: %s" % note)
    for warn in p.get("warnings") or []:
        lines.append("注意: %s" % warn)
    for prob in p.get("problems") or []:
        lines.append("错误: %s" % prob)
    return "\n".join(lines)


__all__ = ["DEFAULT_PREFIX", "GATEWAY_SUFFIX_CANDIDATES", "SEAT_RANGE",
           "ip_for_seat", "suggest_gateway", "plan", "describe"]