# -*- coding: utf-8 -*-
"""局域网扫描子包：网段识别、探测原语、编排与证据分级；对外导出与 features.discovery 相同的公开名字。"""
from __future__ import annotations

# —— 网段识别（networks.py）——
from oseasy_toolkit.features.scan.networks import (IPV4_RE, MAX_HOSTS,
                                                   _NET_CACHE_TTL,
                                                   _expand_target_token,
                                                   _linux_networks, _net_cache,
                                                   _windows_networks, auto_cidr,
                                                   expand_cidr, local_ipv4,
                                                   local_networks, scan_targets)
# —— 探测原语与证据分级（probe.py）——
from oseasy_toolkit.features.scan.probe import (DEFAULT_TIMEOUT, DEFAULT_WORKERS,
                                                LISS_MEANING, MMPC_MEANING,
                                                arp_table, build_detail,
                                                confidence_of, derive_evidence,
                                                TEACHER_EVIDENCE,
                                                explain_liss, explain_mmpc,
                                                finalize, label_of, ping,
                                                probe_liss, probe_mmpc,
                                                teacher_ports, tcp_open)
# —— 编排、模式矩阵与统计（scan.py）——
from oseasy_toolkit.features.scan.scan import (MODE_HINTS, MODE_LABELS, MODES,
                                               _new_rec, scan, summarize)
# —— 表格渲染（reporting/tables.py，表现层）——
from oseasy_toolkit.reporting.tables import (EVIDENCE_LABEL, evidence_text,
                                             format_table)
# —— 兼容：原 features.discovery 曾以别名导入这两个协议模块 ——
from oseasy_toolkit.features.udp import lisshelper as LISS
from oseasy_toolkit.features.udp import mmpc9030 as MMPC

__all__ = [
    # 网段
    "MAX_HOSTS", "IPV4_RE", "local_ipv4", "local_networks", "auto_cidr",
    "expand_cidr", "scan_targets",
    # 探测与证据
    "DEFAULT_TIMEOUT", "DEFAULT_WORKERS", "ping", "tcp_open", "probe_mmpc",
    "probe_liss", "arp_table", "MMPC_MEANING", "LISS_MEANING", "explain_mmpc",
    "explain_liss", "build_detail", "label_of", "confidence_of",
    "derive_evidence", "finalize", "TEACHER_EVIDENCE", "teacher_ports",
    # 编排
    "MODES", "MODE_LABELS", "MODE_HINTS", "summarize", "scan",
    # 表现
    "EVIDENCE_LABEL", "evidence_text", "format_table",
    # 兼容别名
    "LISS", "MMPC",
]
