# -*- coding: utf-8 -*-
"""8045 LissHelper 网络页签：共用三栏 UDP 页 + 一键探测回包。"""
from __future__ import annotations

import os
from tkinter import ttk

from oseasy_toolkit.domain.commands import lisshelper8045 as L
from oseasy_toolkit.features.udp import lisshelper as LS
from oseasy_toolkit.app.gui.pages.base_udp import UdpBatchTab


class Liss8045Tab(UdpBatchTab):
    """8045 LissHelper 页：共用三栏 + 「一键探测回包」（R54 与 9030 合并）。"""

    def __init__(self, parent, app):
        UdpBatchTab.__init__(self, parent, app, port=8045,
                             catalog=L, payload_api=LS, kind_label="8045")
        # 8045 链路响应比 9030 更短，超时沿用旧界面的 1.2s
        self.timeout = 1.2

    def _build_preset_area(self, parent):
        """发送区下方：本机探针一键回包（8045 独有）。"""
        line2 = ttk.Frame(parent)
        line2.pack(fill="x", pady=(3, 0))
        self.btn_probe = ttk.Button(line2, text="一键探测回包", command=self.probe)
        self.btn_probe.pack(side="left")
        ttk.Label(line2, text="本机探针 → probe8045_output/", foreground="#666666",
                  wraplength=240, justify="left").pack(side="left", padx=(6, 0))

    def probe(self):
        host = self._first_target("探针")
        if host is None:
            return

        def work():
            return LS.probe(out_dir=os.path.abspath("probe8045_output"),
                            host=host, on_log=None)
        self.app.bg.submit(work, on_done=self._probe_done,
                           on_error=lambda e: self.log.log("探针失败: %s" % e, "err"))

    def _probe_done(self, result):
        """C3：probe() 改为返回 dict；过渡期兼容旧的 int 退出码（0=成功）。"""
        if isinstance(result, dict):
            status = result.get("status") or "未知"
            violations = result.get("violations")
            out_dir = result.get("out_dir") or "probe8045_output"
            extra = "" if violations is None else "，违规 %d 项" % violations
            self.log.log("探针完成: %s%s（详见 %s/summary.md）" % (status, extra, out_dir),
                         "done")
            return
        if isinstance(result, int):
            ok = result == 0
            self.log.log("探针完成: %s（退出码 %d）" % ("成功" if ok else "有违规", result),
                         "done" if ok else "warn")
            return
        self.log.log("探针完成: %r" % (result,), "done")

