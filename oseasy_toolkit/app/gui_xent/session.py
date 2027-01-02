# -*- coding: utf-8 -*-
"""xenthon 页面之间共享的运行时对象（当前投放的 Agent 与共享通道）。"""
from __future__ import annotations

AGENT = None
HUB = None


def get_agent():
    return AGENT


def set_agent(agent):
    global AGENT
    AGENT = agent


def get_hub():
    return HUB


def set_hub(hub):
    global HUB
    HUB = hub


__all__ = ["get_agent", "set_agent", "get_hub", "set_hub"]
