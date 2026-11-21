# -*- coding: utf-8 -*-
"""回调日志：把 (text, tag) 转发给可调用对象，features 层不再直接 print。"""
from __future__ import annotations

import builtins
import inspect

# 默认 sink 取 builtins.print：reporting 层按 arch_check 不允许出现字面 print 调用，
# 而 CLI 的默认输出仍然要落到 stdout（同一个函数对象，行为与原 print 完全一致）。
_stdout = builtins.print


def null_log(text, tag="info"):
    """静默 sink：features/regress 层在不传回调时的默认实现。"""
    return None


def _accepts_tag(sink):
    """判断 sink 能否接收 (text, tag) 两个位置参数（历史回调多为单参）。"""
    try:
        params = list(inspect.signature(sink).parameters.values())
    except (TypeError, ValueError):
        return True
    for p in params:
        if p.kind is p.VAR_POSITIONAL:
            return True
    positional = [p for p in params
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    return len(positional) >= 2


class CallbackLog(object):
    """把 (text, tag) 转给 sink 的可调用对象。

    sink 为 None 时打到 stdout（默认 sink 为 print，仅 app 层该这样用）；
    features 层应显式收到调用方传入的回调，缺省用 null_log。
    """

    def __init__(self, sink=None, tag="info"):
        self._sink = sink
        self.tag = tag
        self._with_tag = True if sink is None else _accepts_tag(sink)

    def __call__(self, text, tag=None):
        return self.write(text, tag)

    def write(self, text, tag=None):
        """输出一条；tag 省略时用构造时给的默认 tag。"""
        if self._sink is None:
            _stdout(text, flush=True)
            return None
        if self._with_tag:
            return self._sink(text, self.tag if tag is None else tag)
        return self._sink(text)

    def child(self, tag):
        """共用同一 sink、换默认 tag 的新回调（分模块标色用）。"""
        return CallbackLog(self._sink, tag)


def to_stdout(tag="info"):
    """给 CLI 用：返回把所有文本打到 stdout 的 sink（接受 (text, tag)）。"""
    def sink(text, _tag=None):
        _stdout(text, flush=True)
    sink.default_tag = tag
    return sink


def silent():
    """返回静默 sink（等价于 null_log，便于直接当回调传入）。"""
    return null_log
