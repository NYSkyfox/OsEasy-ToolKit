# -*- coding: utf-8 -*-
"""远端执行包：任务描述（task）、部署（deploy）、执行方（executor）。

注意：本包**不做**再导出。executor 依赖 task/deploy，若 __init__ 再导入 executor，
包与子模块之间就会形成循环（arch_check 会直接红）。调用方按子模块取：
    from oseasy_toolkit.features.remote.executor import Executor
"""
from __future__ import annotations

__all__ = []

