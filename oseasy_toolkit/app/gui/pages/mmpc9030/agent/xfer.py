# -*- coding: utf-8 -*-
"""传输进度条（GUI 侧 mixin）：起、更新、收尾、延迟收起。

为什么单独一层：进度条只关心「一次传输的寿命」，与连接状态、页签、投放都无关；
放在 TargetView 里会让那个类继续长，而它已经是全页最长的一个文件。
宿主提供 prog / lbl_xfer / _xfer_busy / _xfer_hide_id / app.after 即可。
"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.features.udp import mmpc9030 as S


class XferMixin(object):
    """传输进度：进度条按需出现，完成后延迟收起。"""

    def xfer_start(self, text):
        self._xfer_busy = True
        self._cancel_xfer_hide()
        self.prog.configure(value=0)
        self.lbl_xfer.config(text=text + " …")
        self.prog.grid()
        self.lbl_xfer.grid()

    def progress(self, done, total):
        pct = 0 if not total else int(done * 100.0 / total)
        text = "%s / %s" % (S.natural_size(done), S.natural_size(total))
        self.app.bg.post(lambda: (self.prog.configure(value=pct),
                                  self.lbl_xfer.config(
                                      text="传输中 %d%%  %s" % (pct, text))))

    def xfer_done(self, text):
        self._xfer_busy = False
        self.prog.configure(value=100)
        self.lbl_xfer.config(text=text)
        self.alog(text, "done")
        self._schedule_xfer_hide()

    def _schedule_xfer_hide(self):
        """完成后延迟收起进度条：立刻消失会让人看不见结果，久留又白占一行。"""
        self._cancel_xfer_hide()
        try:
            from oseasy_toolkit.features.preferences import timing
            delay = timing.get_int("patch.progress_hide_ms")
        except Exception:            # noqa: BLE001 - 偏好读不到就用一个保守值
            delay = 2500
        try:
            self._xfer_hide_id = self.app.after(delay, self._xfer_hide)
        except tk.TclError:
            self._xfer_hide_id = None

    def _cancel_xfer_hide(self):
        if self._xfer_hide_id is not None:
            try:
                self.app.after_cancel(self._xfer_hide_id)
            except Exception:        # noqa: BLE001
                pass
            self._xfer_hide_id = None

    def _xfer_hide(self):
        self._xfer_hide_id = None
        if self._xfer_busy:
            return                   # 又开始了新的传输：别把新进度条收掉
        try:
            self.prog.grid_remove()
            self.lbl_xfer.grid_remove()
        except tk.TclError:
            pass

