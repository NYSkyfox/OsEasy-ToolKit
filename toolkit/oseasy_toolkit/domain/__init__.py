# -*- coding: utf-8 -*-
"""业务模型层：命令元数据与字段转换（无 IO、无打印、不依赖上层）。"""

from . import commands, payloads  # noqa: F401

__all__ = ["commands", "payloads"]
