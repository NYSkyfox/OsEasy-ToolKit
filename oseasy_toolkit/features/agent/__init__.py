# -*- coding: utf-8 -*-
"""Agent 通道包：脚本模板与分发、反连监听、行协议客户端、投放会话。

    client.py        行协议客户端（命令/文件/截图/心跳）
    listener.py      反连监听（HELLO 握手、端口挑选）
    session.py       投放会话（HTTP 脚本服务 + 反连 + 生命周期）
    script_server.py 脚本分发的 HTTP 服务端
    templates.py     PowerShell 版目标端脚本
    templates_py.py  Python 版目标端脚本
    paths.py         远端路径与字节数格式化

本包逐名 re-export 各子模块的公共 API，调用方既可以
`from oseasy_toolkit.features.agent import AgentSession`，
也可以直接按子模块导入。
"""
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
from oseasy_toolkit.features.agent.templates_py import (AGENT_PY, PY_INTERPS,
                                                        build_py_cmd3, build_py_script)

__all__ = [
    "AGENT_PS",
    "AGENT_PY",
    "PY_INTERPS",
    "CHUNK",
    "UP_CHUNK",
    "SESSION_CLOSED",
    "SESSION_IDLE",
    "SESSION_ONLINE",
    "SESSION_WAITING",
    "Agent",
    "AgentError",
    "AgentListener",
    "AgentSession",
    "ScriptServer",
    "build_agent_cmd3",
    "build_agent_script",
    "build_py_cmd3",
    "build_py_script",
    "free_port",
    "pick_ports",
    "natural_size",
    "split_path",
    "remote_join",
    "remote_parent",
    "ticks_to_str",
]
