# -*- coding: utf-8 -*-
"""键盘解锁循环：只管节奏与错误策略，真正的 IOCTL 由注入的后端负责。

后端只需要两个方法：

    release_once()      -> (ok: bool, msg: str)   下发一次放行
    clear_spec_mask()   -> (ok: bool, msg: str)   清空特殊键掩码（可选调用）

这样 GUI 用 platform.win.keyboard_unlock，测试用假后端，两边都不碰 ctypes。
"""
from __future__ import annotations

import threading
import time

DEFAULT_INTERVAL_MS = 400
MIN_INTERVAL_MS = 50
MAX_INTERVAL_MS = 60000
SLOW_INTERVAL_MS = 2000
MAX_CONSECUTIVE_FAILURES = 10

__all__ = ["DEFAULT_INTERVAL_MS", "MIN_INTERVAL_MS", "MAX_INTERVAL_MS",
           "SLOW_INTERVAL_MS", "MAX_CONSECUTIVE_FAILURES", "UnlockOptions",
           "KeyboardUnlocker"]


class UnlockOptions(object):
    """循环参数。validated() 会就地规范化并返回自身。"""

    def __init__(self, interval_ms=DEFAULT_INTERVAL_MS, clear_spec=False,
                 single_shot=False, slow_interval_ms=SLOW_INTERVAL_MS):
        self.interval_ms = interval_ms
        self.clear_spec = bool(clear_spec)
        self.single_shot = bool(single_shot)
        self.slow_interval_ms = slow_interval_ms

    def validated(self):
        raw = self.interval_ms
        try:
            iv = int(str(raw).strip())
        except (TypeError, ValueError):
            raise ValueError("循环周期要填整数毫秒（%d–%d）"
                             % (MIN_INTERVAL_MS, MAX_INTERVAL_MS))
        if iv < MIN_INTERVAL_MS or iv > MAX_INTERVAL_MS:
            raise ValueError("循环周期超出范围：%d 毫秒（可填 %d–%d）"
                             % (iv, MIN_INTERVAL_MS, MAX_INTERVAL_MS))
        self.interval_ms = iv
        try:
            slow = int(str(self.slow_interval_ms).strip())
        except (TypeError, ValueError):
            slow = SLOW_INTERVAL_MS
        self.slow_interval_ms = max(slow, iv)
        return self


class KeyboardUnlocker(object):
    """在后台线程里循环下发解锁；stop() 后最多等一个周期就退出。"""

    def __init__(self, backend, opts, on_event=None):
        self.backend = backend
        self.opts = opts
        self._on_event = on_event or (lambda kind, data: None)
        self._stop = threading.Event()
        self.attempts = 0
        self.ok = 0
        self.failed = 0
        self.cleared = False
        self.last_msg = ""

    # ------------------------------------------------------------ 基础
    def _emit(self, kind, data):
        try:
            self._on_event(kind, data)
        except Exception:
            pass

    def stop(self):
        self._stop.set()

    def reset(self):
        self._stop = threading.Event()
        self.attempts = 0
        self.ok = 0
        self.failed = 0
        self.cleared = False
        self.last_msg = ""

    def stats(self):
        return {"attempts": self.attempts, "ok": self.ok, "failed": self.failed,
                "cleared": self.cleared, "last_msg": self.last_msg}

    # ------------------------------------------------------------ 单次
    def once(self):
        """只下发一次，不进入循环。返回 (ok, 说明)。"""
        ok, msg = self.backend.release_once()
        self.attempts += 1
        self.last_msg = msg
        if ok:
            self.ok += 1
            self._emit("log", ("已下发一次解锁：驱动已放行。", "done"))
        else:
            self.failed += 1
            self._emit("log", ("解锁失败：%s" % msg, "err"))
        self._emit("tick", self.stats())
        return ok, msg

    # ------------------------------------------------------------ 循环
    def run(self):
        opts = self.opts
        started = time.time()
        reason = "stopped"

        if getattr(opts, "clear_spec", False):
            ok, msg = self.backend.clear_spec_mask()
            self.cleared = bool(ok)
            if ok:
                self._emit("log", ("已清空特殊键掩码（0x000B2048）。", "done"))
            else:
                self._emit("log", ("清空特殊键掩码失败：%s" % msg, "warn"))

        if opts.single_shot:
            self.once()
            stats = self.stats()
            stats.update({"seconds": time.time() - started, "reason": "single"})
            self._emit("done", stats)
            return stats

        self._emit("log", ("开始循环解锁，每 %d 毫秒下发一次。" % opts.interval_ms, "head"))
        consecutive = 0
        while not self._stop.is_set():
            ok, msg = self.backend.release_once()
            self.attempts += 1
            self.last_msg = msg
            if ok:
                if self.ok == 0:
                    self._emit("log", ("解锁成功：键盘过滤驱动已放行。", "done"))
                self.ok += 1
                consecutive = 0
            else:
                self.failed += 1
                consecutive += 1
                if consecutive == 1:
                    self._emit("log", ("解锁失败：%s" % msg, "err"))
                if consecutive >= MAX_CONSECUTIVE_FAILURES:
                    reason = "giving-up"
                    self._emit("log", ("连续 %d 次失败，已停止循环；请确认驱动是否加载、"
                                       "是否以管理员身份运行。" % consecutive, "err"))
                    break
            self._emit("tick", self.stats())
            wait_ms = opts.interval_ms
            if consecutive:
                wait_ms = max(opts.interval_ms, getattr(opts, "slow_interval_ms",
                                                        SLOW_INTERVAL_MS))
            if self._stop.wait(wait_ms / 1000.0):
                break

        stats = self.stats()
        stats.update({"seconds": time.time() - started, "reason": reason})
        self._emit("done", stats)
        return stats
