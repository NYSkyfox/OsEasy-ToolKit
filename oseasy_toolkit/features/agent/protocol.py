# -*- coding: utf-8 -*-
"""目标端 Agent 的**协议规格**（1.35.0）：一份数据，三处实现对账。

行协议现在有三个实现：PowerShell 模板（templates.py）、Python 模板
（templates_py.py）、母机客户端（client.py）。任何一边加指令，另外两边都得手工跟上，
而没有东西会提醒你漏了。这份文件只描述「协议长什么样」，不含实现：

  * COMMANDS   —— 母机可以发、目标端必须认的指令名；
  * REPLIES    —— 目标端可能回的应答头；
  * HANDSHAKES —— 首包形态（HELLO4 起带通道口令）；
  * BLOB_TAGS  —— 大块数据：`<tag>B <n>`（n 是 base64 字符数）+ `<tag>E`。

约定：不在这里登记的指令，谁都不许发。tests/cases/agent_contract.py 会同时检查
两份模板与 client.py，任何漂移都会红。
"""
from __future__ import annotations

COMMANDS = (
    "PING", "VER", "INFO", "PWD", "DRIVES", "STAT", "LS", "GETB", "PUTB",
    "SHOT", "EXEC", "ELEV", "DONE", "MKDIR", "RM", "REN", "CP", "BYE",
)

REPLIES = (
    "PONG", "VER", "INFO", "PWD", "DRIVES", "STAT", "LSB", "E",
    "GETB", "PUTB", "DB", "XB", "LSE",
    "OK", "ERR", "BYEOK", "READY", "DONE",
)

HANDSHAKES = ("HELLO", "HELLO64", "HELLO3", "HELLO4")

BLOB_TAGS = ("GETB", "PUTB", "DB", "XB")

LINE_TERMINATOR = chr(10)

#: 协议版本 4 起目标端支持 DRIVES（列可用磁盘根）；老脚本按 1 处理
DRIVES_VERSION = 4


def is_command(word):
    """这个词是不是合法指令（大小写敏感：协议全大写）。"""
    return word in COMMANDS


__all__ = ["BLOB_TAGS", "COMMANDS", "DRIVES_VERSION", "HANDSHAKES",
           "LINE_TERMINATOR", "REPLIES", "is_command"]
