# -*- coding: utf-8 -*-
"""兼容门面：局域网发现/扫描的公开入口；实体已迁到 features.scan 与 reporting.tables。

现存调用点（app/cli.py、app/gui/dialog/scan.py、tests/smoke.py）仍按
"from oseasy_toolkit.features.discovery import facade as D" 取名字，这里逐一 re-export，
名字、签名、返回结构完全不变。
"""
from __future__ import annotations

# —— 网段识别（features/scan/networks.py）——
from oseasy_toolkit.features.scan.networks import (IPV4_RE, MAX_HOSTS,
                                                   _NET_CACHE_TTL,
                                                   _expand_target_token,
                                                   _linux_networks, _net_cache,
                                                   _windows_networks, auto_cidr,
                                                   expand_cidr, local_ipv4,
                                                   local_networks, scan_targets)
# —— 探测原语与证据分级（features/scan/probe.py）——
from oseasy_toolkit.features.scan.probe import (DEFAULT_TIMEOUT, DEFAULT_WORKERS,
                                                LISS_MEANING, MMPC_MEANING,
                                                arp_table, build_detail,
                                                confidence_of, derive_evidence,
                                                TEACHER_EVIDENCE,
                                                explain_liss, explain_mmpc,
                                                finalize, label_of, ping,
                                                probe_liss, probe_mmpc,
                                                teacher_ports, tcp_open)
# —— 编排、模式矩阵与统计（features/scan/scan.py）——
from oseasy_toolkit.features.scan.scan import (MODE_HINTS, MODE_LABELS, MODES,
                                               _new_rec, scan, summarize)
# —— 表格渲染（reporting/tables.py，表现层）——
from oseasy_toolkit.reporting.tables import (EVIDENCE_LABEL, evidence_text,
                                             format_table)
# —— 兼容：原模块曾以别名导入这两个协议模块，保留以免 D.LISS / D.MMPC 消失 ——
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
]
