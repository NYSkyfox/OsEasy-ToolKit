# -*- coding: utf-8 -*-
"""Python 版 Agent 门面：目标端 Python 模板已搬到 features/agent/templates_py.py，这里逐名 re-export。"""
from __future__ import annotations

# 模板本身运行在目标机，内容原样保留在 features/agent/templates_py.py；本模块只为
# 保持 "from oseasy_toolkit.features import agent_py as AP" 这类既有调用点零改动。
from oseasy_toolkit.features.agent.templates_py import *  # noqa: F401,F403
from oseasy_toolkit.features.agent.templates_py import _py_code  # noqa: F401
