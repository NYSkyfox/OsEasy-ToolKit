# -*- coding: utf-8 -*-
'''按周期重复执行一批解锁动作。

为什么需要它：学生端会**反复补发**锁定策略（屏幕广播开始、黑屏肃静、策略心跳都会重新加锁），
单次放行顶不住。这里把「循环」从键盘专用提升为「对任意勾选项循环」，所以页面只需要一套执行入口。
'''
from __future__ import annotations

import threading
import time

from oseasy_toolkit.features.unlock.engine import (DEFAULT_INTERVAL_MS,
                                                   MAX_INTERVAL_MS,
                                                   MIN_INTERVAL_MS)

__all__ = ["LoopRunner", "validate_interval"]


def validate_interval(raw):
    '''把输入框里的周期字符串变成合法毫秒；不合法抛 ValueError。'''
    text = str(raw).strip()
    if not text:
        return DEFAULT_INTERVAL_MS
    try:
        value = int(text)
    except (TypeError, ValueError):
        raise ValueError('循环周期要填整数毫秒（%d–%d）' % (MIN_INTERVAL_MS,
                                                         MAX_INTERVAL_MS))
    if value < MIN_INTERVAL_MS or value > MAX_INTERVAL_MS:
        raise ValueError('循环周期超出范围：%d 毫秒（可填 %d–%d）'
                         % (value, MIN_INTERVAL_MS, MAX_INTERVAL_MS))
    return value


class LoopRunner(object):
    '''在后台线程里按周期重复跑 run_many；stop() 后最多等一个周期就退出。'''

    def __init__(self, keys, interval_ms=DEFAULT_INTERVAL_MS, backend=None,
                 on_event=None, max_bad_rounds=5, runner=None):
        self.keys = list(keys)
        self.interval_ms = validate_interval(interval_ms)
        self.backend = backend
        self._on_event = on_event or (lambda kind, data: None)
        self._stop = threading.Event()
        self.max_bad_rounds = max(1, int(max_bad_rounds))
        #: 可注入的执行函数（测试用）；默认在第一次执行时惰性导入，
        #: 避免与 features.unlock.__init__ 形成模块级循环依赖。
        self._runner = runner
        self.rounds = 0
        self.ok = 0
        self.failed = 0
        self.skipped = 0
        self.last_detail = ''

    def _emit(self, kind, data):
        try:
            self._on_event(kind, data)
        except Exception:
            pass

    def _run_round(self):
        runner = self._runner
        if runner is None:
            from oseasy_toolkit.features.unlock.actions import run_many
            runner = run_many
        return runner(self.keys, backend=self.backend)

    def stop(self):
        self._stop.set()

    def stats(self):
        return {'rounds': self.rounds, 'ok': self.ok, 'failed': self.failed,
                'skipped': self.skipped, 'keys': list(self.keys)}

    def run(self):
        started = time.time()
        reason = 'stopped'
        if not self.keys:
            self._emit('log', ('没有勾选任何动作，循环不启动。', 'warn'))
            stats = self.stats()
            stats.update({'seconds': 0.0, 'reason': 'empty'})
            self._emit('done', stats)
            return stats

        self._emit('log', ('开始循环：%d 个动作，每 %d 毫秒一轮。'
                          % (len(self.keys), self.interval_ms), 'head'))
        bad_rounds = 0
        while not self._stop.is_set():
            results = self._run_round()
            good = sum(1 for one in results if one.ok)
            self.rounds += 1
            self.ok = good
            self.failed = len(results) - good
            if results:
                self.last_detail = results[-1].detail
            for one in results:
                if not one.ok:
                    self._emit('log', ('%s 失败：%s' % (one.title, one.detail), 'err'))
            if good:
                bad_rounds = 0
            else:
                bad_rounds += 1
                if bad_rounds >= self.max_bad_rounds:
                    reason = 'giving-up'
                    self._emit('log', ('连续 %d 轮全部失败，循环已停；先解决设备/权限问题。'
                                      % bad_rounds, 'err'))
                    break
            self._emit('tick', self.stats())
            if self._stop.wait(self.interval_ms / 1000.0):
                break

        stats = self.stats()
        stats.update({'seconds': time.time() - started, 'reason': reason})
        self._emit('done', stats)
        return stats
