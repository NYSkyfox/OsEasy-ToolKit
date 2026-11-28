# -*- coding: utf-8 -*-
"""表格渲染：扫描结果 → 等宽文本表格与短依据串（纯展示，不含探测与判定逻辑）。"""
from __future__ import annotations

# 证据键 → 展示标签（顺序即表格"依据"列的显示顺序）。
# 标签为 None 表示"动态标签"：由 rec["ports"] 里的实际端口号生成，
# 这样 --teacher-port 换成别的端口时，"依据"列显示的仍是真实端口。
EVIDENCE_LABEL = [
    ("icmp", "ICMP"),
    ("mmpc", "9030"),
    ("liss", "8045"),
    ("teacher", None),
    ("9003", "9003"),   # 兼容旧版本缓存里的固定证据键
    ("arp", "ARP"),
]


def _dynamic_label(rec):
    """teacher 证据的标签：已开放的端口号，如 "9003" 或 "9001/9003"。"""
    ports = []
    for key in (rec.get("ports") or {}):
        try:
            ports.append(int(key))
        except (TypeError, ValueError):
            continue
    return "/".join(str(p) for p in sorted(ports)) or "TCP"


def evidence_text(rec):
    """短依据串，例如 "ICMP、9030"。"""
    ev = rec.get("evidence") or []
    labels = []
    for key, label in EVIDENCE_LABEL:
        if key in ev:
            labels.append(label if label is not None else _dynamic_label(rec))
    return "、".join(labels)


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
