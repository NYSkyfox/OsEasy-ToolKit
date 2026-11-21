# -*- coding: utf-8 -*-
"""CLI 抓包子命令：转调 features/capture/pcap.py 的离线分析入口。"""
from __future__ import annotations


def cmd_pcap(args):
    from oseasy_toolkit.features.capture import pcap
    return pcap.main([args.action] + args.pcaps + ["-o", args.outdir])
