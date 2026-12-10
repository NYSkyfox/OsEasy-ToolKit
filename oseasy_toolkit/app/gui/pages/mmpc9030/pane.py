# -*- coding: utf-8 -*-
"""9030 命令子页：三栏 UDP 表单 + 预设组合。"""
from __future__ import annotations

import threading
import time
from tkinter import ttk

from oseasy_toolkit.domain.commands import mmpc9030 as M
from oseasy_toolkit.features.udp import mmpc9030 as S
from oseasy_toolkit.app.gui.pages.base_udp import UdpBatchTab


class _Mmpc9030Pane(UdpBatchTab):
    """9030 命令页：共用三栏 + 「预设组合」区域（R54 之前是 Mmpc9030Tab 的一部分）。"""

    PRESET_LABELS = (("probe", "安全探测"), ("exit-student", "学生端退出"),
                     ("restore", "恢复守护"), ("verify-system", "SYSTEM 验证"),
                     ("stop-net-control", "停止网络管控"))

    def __init__(self, parent, app):
        # 预设运行状态要先于基类 _build（子类钩子会被基类构造过程调用）
        self._preset_busy = False
        self._preset_stop = threading.Event()
        self._preset_t0 = None
        # 端口来自服务层（catalog 只有命令目录，没有 UDP_PORT）；
        # 预设执行走 S.run_preset_many(port=S.UDP_PORT)，仍与旧行为一致。
        UdpBatchTab.__init__(self, parent, app, port=S.UDP_PORT,
                             catalog=M, payload_api=S, kind_label="9030")
        self.timeout = 1.5

    def _build_center_extra(self, mid, row):
        """预设组合置顶：一键组合优先于单条参数。返回占用的行数。"""
        preset_box = ttk.LabelFrame(mid, text="预设组合", padding=4)
        preset_box.grid(row=row, column=0, sticky="we")
        self.preset_buttons = {}
        for i, (key, label) in enumerate(self.PRESET_LABELS):
            btn = ttk.Button(preset_box, text=label,
                             command=lambda k=key: self.run_preset(k))
            btn.grid(row=i // 3, column=i % 3, sticky="we", padx=2, pady=1)
            self.preset_buttons[key] = btn
        self.btn_preset_stop = ttk.Button(preset_box, text="停止预设",
                                          command=self.stop_preset, state="disabled")
        self.btn_preset_stop.grid(row=1, column=2, sticky="we", padx=2, pady=1)
        for col in range(3):
            preset_box.columnconfigure(col, weight=1)
        return 1

    def shutdown(self):
        """退出钩子（R36）：通知预设组合的循环停下。"""
        self._preset_stop.set()
        UdpBatchTab.shutdown(self)

    # ---- 预设组合 ------------------------------------------------------
    def run_preset(self, key):
        # 远端模式：预设组合在目标机上跑同一份 CLI（1.32.0）
        if getattr(self.app, "executor", None) is not None and self.app.executor.remote:
            targets = self._targets()
            if targets and self.app.run_remote(
                    ["mmpc", "--targets", ",".join(targets), "--preset", key,
                     "--yes"], on_log=self.log.log,
                    label="预设组合 %s → %d 台" % (key, len(targets))):
                return
        preset = M.preset(key)
        if preset is None:
            self.log.log("未知预设: %s" % key, "err")
            return
        if self._preset_busy:
            self.log.log("上一组预设仍在执行，请先等待或点“停止预设”", "warn")
            return
        if not self._guard(preset.get("risk", "中")):
            return
        if preset.get("confirm") and not self.app.confirm(preset["confirm"]):
            return
        targets = self._batch_targets()
        if not targets:
            self.log.log("没有目标（填写上方目标或批量）", "err")
            return
        self._preset_busy = True
        self._preset_stop.clear()
        for b in self.preset_buttons.values():
            b.state(["disabled"])
        self.btn_preset_stop.state(["!disabled"])
        self.log.log("预设「%s」开始：%d 个目标，%d 个步骤" % (
            preset["name"], len(targets), len(preset["steps"])), "head")

        workers = self._batch_workers()
        nsteps = len(preset["steps"])
        self._preset_t0 = time.time()
        self.log.log("并发 %d（同机步骤仍严格按序）" % workers, "info")

        def work():
            return S.run_preset_many(
                preset, targets, port=S.UDP_PORT, timeout=1.5, workers=workers,
                stop_event=self._preset_stop,
                on_step=lambda host, idx, step, res:
                self._preset_step(host, idx, nsteps, step, res),
                on_progress=lambda d, t: self._preset_progress(preset, d, t))
        self.app.bg.submit(work, on_done=lambda out: self._preset_done(preset, out),
                           on_error=lambda exc: self._preset_error(exc))

    def _preset_progress(self, preset, done, total):
        def show():
            try:
                self.lbl_batch.config(text="预设「%s」已完成 %d/%d 台" % (
                    preset["name"], done, total))
            except Exception:
                pass
        self.app.bg.post(show)

    def _preset_step(self, host, idx, n, step, res):
        head = "  → %s [%d/%d] %s" % (host, idx + 1, n, step["type"])
        if res["error"]:
            self.app.bg.post(lambda: self.log.log(head + "  失败: " + res["error"], "err"))
            return
        self.app.bg.post(lambda: self.log.log(head, "info"))
        for rep in res["replies"]:
            text = "     ← %s %r" % (rep["from"], rep["text"])
            self.app.bg.post(lambda t=text: self.log.log(t, "done"))

    def _preset_done(self, preset, out):
        stopped = self._preset_stop.is_set()
        self._preset_busy = False
        self._preset_stop.clear()
        for b in self.preset_buttons.values():
            b.state(["!disabled"])
        self.btn_preset_stop.state(["disabled"])
        hosts = len(out)
        steps = sum(len(rows) for _h, rows in out)
        fails = sum(1 for _h, rows in out for _s, r in rows if r["error"])
        cost = ""
        if getattr(self, "_preset_t0", None):
            cost = "，耗时 %.1f s" % (time.time() - self._preset_t0)
            self._preset_t0 = None
        self.log.log("预设「%s」完成：%d 台，%d 条报文，失败 %d%s%s" % (
            preset["name"], hosts, steps, fails, cost,
            "（已停止）" if stopped else ""),
            "done" if not fails else "warn")

    def _preset_error(self, exc):
        self._preset_busy = False
        for b in self.preset_buttons.values():
            b.state(["!disabled"])
        self.btn_preset_stop.state(["disabled"])
        self.log.log("预设执行失败: %s" % exc, "err")

    def stop_preset(self):
        self._preset_stop.set()
        self.log.log("已请求停止预设…", "warn")



