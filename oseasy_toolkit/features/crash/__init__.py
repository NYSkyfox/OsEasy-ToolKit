# -*- coding: utf-8 -*-
"""远程崩溃引擎（按 oseasycrasher.exe 的原始逻辑实现）。"""
from oseasy_toolkit.features.crash.source import SourceAddress
from oseasy_toolkit.features.crash.viasession import SessionSender
from oseasy_toolkit.features.crash.engine import (VERDICT_ALIVE, VERDICT_CONNECT,
                                                 VERDICT_CRASHED,
                                                 VERDICT_DRY_RUN, VERDICT_ERROR,
                                                 VERDICT_LIMIT, VERDICT_STOPPED,
                                                 CrashEngine, CrashOptions,
                                                 validate_target)

__all__ = ["CrashEngine", "CrashOptions", "validate_target",
           "SourceAddress", "SessionSender",
           "VERDICT_CRASHED", "VERDICT_ALIVE", "VERDICT_CONNECT",
           "VERDICT_STOPPED", "VERDICT_LIMIT", "VERDICT_DRY_RUN", "VERDICT_ERROR"]
