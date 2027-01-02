# -*- coding: utf-8 -*-
"""xenthon 页面共用的日志与表单小工具。"""
from __future__ import annotations

from ..xent import get as get_xt

#: 每个页面保留的日志行数
LOG_LIMIT = 200


def append_log(log, text, limit=LOG_LIMIT):
    """返回追加一行后的新日志元组，保留最近 limit 行。"""
    text = str(text)
    if not text:
        return tuple(log)
    lines = tuple(log) + (text,)
    if limit > 0:
        lines = lines[-limit:]
    return lines


def kv_row(label, value, label_w=96):
    """一行「标签 | 值」，供卡片内展示状态。"""
    xt = get_xt()
    return xt.row(
        xt.text(str(label), fontsize=12, w=label_w),
        xt.text(str(value), fontsize=12, selectable=True, textwrap=True, grow=1),
        gap=10, items="start", fill=True,
    )


def log_view(log, height=160, key=None):
    """日志卡片：只渲染最近 120 行，放进可滚动区域。"""
    xt = get_xt()
    lines = list(tuple(log)[-120:]) or ["（暂无日志）"]
    rows = [xt.text(line, fontsize=11, fontfamily="Consolas",
                    selectable=True, textwrap=True) for line in lines]
    return xt.column(
        xt.text("日志", fontsize=14, fontweight="semi_bold"),
        xt.scroll(
            xt.column(*rows, gap=1, items="stretch"),
            h=height, grow=1, fill=True, items="stretch",
            vbar="auto", hbar="auto",
        ),
        gap=4, items="stretch", key=key,
    )


def card(title, children, width=460):
    """带标题的 Fluent 卡片；children 可以是元素或元素列表。"""
    xt = get_xt()
    if children is None:
        items = []
    elif isinstance(children, (list, tuple)):
        items = list(children)
    else:
        items = [children]
    return xt.card(
        xt.text(str(title), fontsize=15, fontweight="semi_bold"),
        *items,
        w=width, gap=8, items="stretch",
    )


#: 卡片默认宽度：1040 宽的窗口里单卡可读，1485 宽时可两列并排
CARD_WIDTH = 470


def wrap_row(*items, **kwargs):
    """把固定宽度卡片排成一行；窗口不够宽时自动换行。"""
    xt = get_xt()
    gap = kwargs.get("gap", 12)
    children = [item for item in items if item is not None]
    return xt.row(*children, gap=gap, items="start", wrap="wrap", fill=True)


def log_card(log, height=180, key=None, width=CARD_WIDTH):
    """独立日志卡片（固定宽度，避免在换行布局里被压窄）。"""
    xt = get_xt()
    return xt.card(
        log_view(log, height=height, key=key),
        w=width, gap=8, items="stretch",
    )


def page(title, subtitle, blocks, gap=12, p=20):
    """页面外壳：标题 + 副标题 + 可纵向滚动的卡片区。"""
    xt = get_xt()
    parts = [xt.text(str(title), fontsize=24, fontweight="semi_bold")]
    if subtitle:
        parts.append(xt.text(str(subtitle), fontsize=12, textwrap=True))
    for block in blocks:
        if block is not None:
            parts.append(block)
    content = xt.column(*parts, gap=gap, items="stretch", p=p)
    return xt.scroll(content, grow=1, fill=True, items="stretch",
                     vbar="auto", hbar="auto")


__all__ = ["LOG_LIMIT", "CARD_WIDTH", "append_log", "kv_row", "log_view",
           "card", "wrap_row", "log_card", "page"]
