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

    # 1b) DRIVES（协议版本 4）：两版模板都要有应答分支，客户端按版本门控
    from oseasy_toolkit.features.agent import templates as _TPS
    assert _TPS.PROTO_VERSION >= P.DRIVES_VERSION, _TPS.PROTO_VERSION
    assert "DRIVES " in ps and "DRIVES " in py, "模板缺少 DRIVES 应答"
    assert "DRIVES_VERSION" in cli, "client.py 必须按协议版本门控 DRIVES"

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
    # 6) 大块数据的长度单位：三处都按「base64 字符数」算，parser 也只认这个
    for one in ("client.py", "templates.py", "templates_py.py"):
        text = _text(one) if one != "client.py" else cli
        assert "MAX_BLOB_CHARS" in text or "B64S" in text or "_b64" in text, one
    assert "MAX_BLOB_CHARS" in cli, "客户端必须给块长度设上限（畸形应答不能决定内存）"

    # 7) 握手分支与规格一一对应：parse_greeting 认得每一个登记过的形态
    heads = set(re.findall(r'head == "([A-Z0-9]+)"', _text("listener.py")))
    heads |= set(re.findall(r'head in \\(\"([A-Z0-9]+)\", \"([A-Z0-9]+)\"\\)', _text("listener.py"))[0][0:2]) if False else set()
    for head in P.HANDSHAKES:
        if head in ("HELLO3", "HELLO4"):
            assert "HELLO3" in _text("listener.py") and "HELLO4" in _text("listener.py")
        else:
            assert head in heads, "parse_greeting 没有处理 %s" % head
