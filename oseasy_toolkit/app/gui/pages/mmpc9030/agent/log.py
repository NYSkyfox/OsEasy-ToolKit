# -*- coding: utf-8 -*-
"""Agent「会话日志」子页：投放/连接/传输/操作记录的统一落点（统一 LogArea）。"""
from __future__ import annotations

from oseasy_toolkit.app.gui.common.log_area import LogArea


class LogPage(LogArea):
    """会话日志子页：统一日志区（标题 + 日志面板 + 保存/清空）。"""

    def __init__(self, parent, height=14, title="会话日志", **kw):
        # height 是「请求高度」，放在可拖动面板里时由调用方给一个小值，
        # 否则默认 14 行会跟主工作区平分空间。
        LogArea.__init__(self, parent, height=height, title=title,
                         initialfile="agent_session.log", **kw)


__all__ = ["LogPage"]