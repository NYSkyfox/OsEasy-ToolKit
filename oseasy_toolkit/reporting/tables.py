# -*- coding: utf-8 -*-
"""表格渲染：扫描结果 → 等宽文本表格与短依据串（纯展示，不含探测与判定逻辑）。"""
from __future__ import annotations

# 证据键 → 展示标签（顺序即表格"依据"列的显示顺序）
EVIDENCE_LABEL = [
    ("icmp", "ICMP"),
    ("mmpc", "9030"),
    ("liss", "8045"),
    ("9003", "9003"),
    ("arp", "ARP"),
]


def evidence_text(rec):
    """短依据串，例如 "ICMP、9030"。"""
    ev = rec.get("evidence") or []
    labels = []
    for key, label in EVIDENCE_LABEL:
        if key in ev:
            labels.append(label)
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
