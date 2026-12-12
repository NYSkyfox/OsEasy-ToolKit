# -*- coding: utf-8 -*-
"""Agent 协议契约（1.35.0）：两份目标端模板 + 母机客户端必须说同一种话。

行协议有三个实现（PowerShell 模板、Python 模板、client.py），以前只靠人工同步。
这里对着 features/agent/protocol.py 的规格逐条对账：哪边漏了指令、改了握手形态，
都会在这里红。
"""
from __future__ import annotations

import io
import os
import re

from cases._shared import ROOT  # noqa: F401

PKG = os.path.join(ROOT, "oseasy_toolkit", "features", "agent")


def _text(name):
    with io.open(os.path.join(PKG, name), encoding="utf-8") as fh:
        return fh.read()


def test_agent_protocol_contract():
    """指令集 / 握手形态 / 大块数据标记：三处实现与规格一致。"""
    from oseasy_toolkit.features.agent import protocol as P
    from oseasy_toolkit.features.agent.listener import parse_greeting

    ps = _text("templates.py")
    py = _text("templates_py.py")
    cli = _text("client.py")

    # 1) 每条指令两份模板都必须认（目标端才是「必须认」的那一端）
    for name in P.COMMANDS:
        quoted_ps = chr(39) + name + chr(39)          # PowerShell 里用单引号
        quoted_py = chr(34) + name + chr(34)          # Python 里用双引号
        assert quoted_ps in ps, "PowerShell 模板缺少指令 %s" % name
        assert quoted_py in py, "Python 模板缺少指令 %s" % name

    # 2) 母机客户端只许发规格里的指令
    pat = "self[.]_send[(]\\s*[\"]([A-Z][A-Z0-9]*)"
    sent = set(re.findall(pat, cli))
    unknown = sorted(sent - set(P.COMMANDS))
    assert not unknown, "client.py 发了规格外的指令：%s" % unknown
    assert len(sent) >= 5, "只匹配到 %d 个发送点，正则可能失效：%s" % (len(sent), sent)

    # 3) 握手：两份模板都发 HELLO3/HELLO4，解析端四种都认
    for head in ("HELLO3", "HELLO4"):
        assert head in ps and head in py, "模板缺少握手 %s" % head
    for head in P.HANDSHAKES:
        raw = (head + " " + "eHx1fHNpZHxIT1NUeHRr").encode("utf-8")
        info = parse_greeting(raw)
        assert info["raw"].startswith(head), (head, info)

    # 4) 大块数据：起止标记都在（少一个就是死锁或读到脏行）
    for tag in P.BLOB_TAGS:
        assert tag in ps and tag in py, "模板缺少大块数据标记 %s" % tag

    # 5) 指令名全大写、不含空格（行首词解析的前提）
    for name in P.COMMANDS:
        assert name.isupper() and " " not in name, name
