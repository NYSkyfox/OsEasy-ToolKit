# -*- coding: utf-8 -*-
"""Agent 通道包：脚本模板与分发、反连监听、行协议客户端、投放会话；逐名 re-export 原 agent 模块的 API。"""
from __future__ import annotations

from oseasy_toolkit.features.agent.client import (CHUNK, UP_CHUNK, Agent, AgentError,
                                                  _remove_quiet)
from oseasy_toolkit.features.agent.listener import (AgentListener, _decode_greeting,
                                                    free_port, pick_ports)
from oseasy_toolkit.features.agent.paths import (natural_size, remote_join, remote_parent,
                                                 split_path, ticks_to_str)
from oseasy_toolkit.features.agent.script_server import ScriptServer, _ScriptHandler
from oseasy_toolkit.features.agent.session import (SESSION_CLOSED, SESSION_IDLE,
                                                    SESSION_ONLINE, SESSION_WAITING,
                                                    AgentSession)
from oseasy_toolkit.features.agent.templates import (AGENT_PS, build_agent_cmd3,
                                                     build_agent_script)
from oseasy_toolkit.features.agent.templates_py import AGENT_PY, PY_INTERPS

# 兼容旧 agent.py 顶层导入留下的属性：agent.agent_py 仍可解析（旧模块有该名字）。
# 放最后导入：门面自身会导入 templates_py，最后一步可避免门面先于包完成初始化。
from oseasy_toolkit.features import agent_py  # noqa: F401

__all__ = [
    "AGENT_PS",
    "AGENT_PY",
    "Agent",
    "AgentError",
    "AgentListener",
    "AgentSession",
    "ScriptServer",
    "build_agent_cmd3",
    "build_agent_script",
    "free_port",
    "pick_ports",
    "natural_size",
    "split_path",
    "remote_join",
    "remote_parent",
    "ticks_to_str",
]
