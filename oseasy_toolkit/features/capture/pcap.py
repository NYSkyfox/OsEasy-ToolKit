# -*- coding: utf-8 -*-
"""OsEasy 教学网抓包分析器（facade）：实现已拆到 pcap_io / dissect9003 / dissect_tlv / report。

本模块只做 re-export，保持 features.capture.pcap 的历史导入路径与 main() 入口可用
（app/cli/pcap.py 与 app/gui/tabs_tools.py 都按 pcap.main(...) 调用）。

用法:
  python3 pcap_oseasy.py analyze <a.pcapng> [b.pcapng ...] -o <outdir>
  python3 pcap_oseasy.py small <in.pcapng> <out.pcapng>     # 生成"控制面"小包文件(去掉媒体与大回环)
  python3 pcap_oseasy.py dissect9003 <pcap>                 # 只解 9003 会话
  python3 pcap_oseasy.py media <pcap>                       # 只统计 7771/7777/7778

产物(outdir):
  summary.json          总体统计
  meta.json             每文件: capinfos/协议树/端点
  9003_frames.jsonl     9003 逐帧(cmd/字段/解码后 payload)
  7777_channels.json    教师发现广播
  7778_streams.json     屏幕数据面流统计 + 包头解析
  local_commands.jsonl  本机控制总线 9030/8454/8045/8055/9040 的解码
  files/                从 TCP 9100 等通道还原出的文件
  arp.json / tls.json
  REPORT.md             人类可读摘要
"""
from __future__ import annotations

import sys

from oseasy_toolkit.features.capture.pcap_io import (        # noqa: F401
    TSHARK,
    capinfos,
    classify_payload,
    hexrows_to_bytes,
    proto_hierarchy,
    rate,
    tshark,
    tshark_json,
    u16be,
    u16le,
    u32,
)
from oseasy_toolkit.features.capture.dissect9003 import (   # noqa: F401
    CMD_NAMES,
    cmd_name,
    dissect_9003,
)
from oseasy_toolkit.core.protocol import FILE_TYPES          # noqa: F401  (历史 pcap.FILE_TYPES 兼容)
from oseasy_toolkit.features.capture.dissect_tlv import (   # noqa: F401
    LOCAL_PORTS,
    dissect_7777,
    dissect_arp,
    dissect_filetransfer,
    dissect_local,
    dissect_multicast,
    dissect_tls,
    parse_7778_header,
)
from oseasy_toolkit.features.capture.report import (        # noqa: F401
    analyze,
    main,
    make_report,
    run,
)

__all__ = [
    # IO
    "TSHARK", "tshark", "tshark_json", "capinfos", "proto_hierarchy",
    "u32", "u16le", "u16be", "hexrows_to_bytes", "classify_payload", "rate",
    # 9003
    "CMD_NAMES", "cmd_name", "dissect_9003",
    # 其它协议 / 端点
    "FILE_TYPES", "LOCAL_PORTS", "dissect_7777", "dissect_multicast", "parse_7778_header",
    "dissect_local", "dissect_filetransfer", "dissect_arp", "dissect_tls",
    # 编排与入口
    "analyze", "make_report", "main", "run",
]


if __name__ == "__main__":
    sys.exit(main())
