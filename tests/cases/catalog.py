# -*- coding: utf-8 -*-
"""命令目录与并发：命令目录、预设组合、批量目标、网段发现与并发节奏。

从 tests/smoke.py 拆出（1.28.2）：原文件 5027 行塞了 109 个用例，改一处断言
要翻半屏。按主题分开之后单文件只装一个领域的用例，跳转与 review 都变短。
"""
from __future__ import annotations

from __future__ import annotations
import ast
import os
import socket
import subprocess
import sys
import threading
import time

from cases._shared import *  # noqa: F401,F403





def _udp_collect(port, count, host="127.0.0.1"):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    sock.settimeout(6)
    out = {"datas": []}

    def run():
        try:
            while len(out["datas"]) < count:
                data, _peer = sock.recvfrom(8192)
                out["datas"].append(data)
        except OSError:
            pass
        finally:
            sock.close()
    th = threading.Thread(target=run, daemon=True)
    th.start()
    return out, th




def test_catalogs():
    from oseasy_toolkit.domain.commands import lisshelper8045 as L
    from oseasy_toolkit.domain.commands import mmpc9030 as M
    from oseasy_toolkit.features.udp import lisshelper as LS
    from oseasy_toolkit.features.udp import mmpc9030 as S
    assert len(M.COMMANDS) == 19 and len(L.COMMANDS) == 6
    allowed = ("str", "int", "bool", "choice")
    for cmd in M.COMMANDS:
        for f in cmd["fields"]:
            # 字段 schema 已统一为 dict（R65）；这里同时守住结构约束
            assert isinstance(f, dict), (cmd["type"], f)
            assert f["name"] and f["type"] in allowed, (cmd["type"], f)
            assert "default" in f and "hint" in f and "required" in f, (cmd["type"], f)
            if f["type"] == "choice":
                assert f.get("choices") and f["default"] in f["choices"], (cmd["type"], f)
            if f["type"] == "int":
                assert isinstance(f["default"], int) or f["default"] is None, (cmd["type"], f)
        obj = S.build_payload(cmd, {f["name"]: f["default"] for f in cmd["fields"]
                                    if f.get("default") is not None})
        ok, size, _msg = S.check_payload(obj)
        assert ok and size <= S.MAX_PAYLOAD
    for cmd in L.COMMANDS:
        for f in cmd["fields"]:
            assert isinstance(f, dict) and f["type"] in allowed, (cmd["type"], f)
        obj = LS.build_payload(cmd, {})
        assert obj["type"] == cmd["type"]




def test_batch_targets():
    from oseasy_toolkit.core.net import parse_targets
    assert parse_targets("10.0.0.1-3, 10.0.0.2") == ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
    assert parse_targets("10.0.0.9-7") == ["10.0.0.7", "10.0.0.8", "10.0.0.9"]
    assert parse_targets("10.0.0.1-10.0.0.3; 10.0.0.2") == ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
    assert parse_targets("pc-01 10.0.0.1") == ["pc-01", "10.0.0.1"]
    assert parse_targets("10.0.0.1,10.0.0.1") == ["10.0.0.1"]

    from oseasy_toolkit.features.udp import mmpc9030 as S
    ok1, _t1 = _udp_echo(19031, b"ok", host="127.0.0.1")
    ok2, _t2 = _udp_echo(19031, b"ok", host="127.0.0.2")
    rows = S.send_targets(["127.0.0.1", "127.0.0.2"], {"type": "desktop-type"},
                          timeout=2, want_reply=True, port=19031, drain=False)
    assert all(r["replies"] and r["replies"][0]["text"] == "ok" for _h, r in rows), rows
    assert ok1["data"] and ok2["data"]

    ok3, _t3 = _udp_echo(19032, b"ok", host="127.0.0.1")
    ok4, _t4 = _udp_echo(19032, b"ok", host="127.0.0.2")
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT
    proc = subprocess.run(
        [sys.executable, "-m", "oseasy_toolkit", "mmpc", "--targets",
         "127.0.0.1,127.0.0.2", "--port", "19032", "--type", "desktop-type",
         "--reply", "--timeout", "0.3"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, (proc.returncode, proc.stdout, proc.stderr)
    assert "汇总: 2 个目标" in proc.stdout, proc.stdout
    assert ok3["data"] and ok4["data"]




def test_discovery():
    from oseasy_toolkit.features.discovery import facade as D
    assert D.expand_cidr("192.168.9.0/30") == ["192.168.9.1", "192.168.9.2"]
    try:
        D.expand_cidr("10.0.0.0/16")
        raise AssertionError("should reject oversized CIDR")
    except ValueError:
        pass
    ok, _t = _udp_echo(19033, b"non-vdi", host="127.0.0.2")
    rows = D.scan(targets=["127.0.0.2"], mode="os-easy", timeout=1.0, workers=2,
                  mmpc_port=19033, liss_port=19046, teacher_port=19004)
    assert ok["data"], "probe not received"
    assert rows and rows[0]["ip"] == "127.0.0.2", rows
    assert rows[0]["kind"] == "os-easy" and "9030" in rows[0]["detail"], rows
    text = D.format_table(rows)
    assert "127.0.0.2" in text and "Os-Easy" in text and "9030" in text




def test_presets():
    from oseasy_toolkit.domain.commands import mmpc9030 as M
    from oseasy_toolkit.features.udp import mmpc9030 as S
    assert len(M.PRESETS) == 5
    keys = [p["key"] for p in M.PRESETS]
    assert keys == ["probe", "exit-student", "restore", "verify-system", "stop-net-control"]
    stop = M.preset("stop-net-control")
    assert [s["type"] for s in stop["steps"]] == [
        "quit-daemon", "kill-deviceControl", "killallproc"]
    assert stop["steps"][2]["cmd3"] == "sc stop oenetlimit"
    for p in M.PRESETS:
        for step in p["steps"]:
            assert M.get(step["type"]) is not None, step

    sink, th = _udp_collect(19034, 3)
    rows = S.run_preset(stop, "127.0.0.1", port=19034, timeout=0.5, gap=0.05)
    th.join(7)
    assert len(rows) == 3 and len(sink["datas"]) == 3, (rows, sink)
    import json as _json
    seen = [_json.loads(d.decode("utf-8"))["type"] for d in sink["datas"]]
    assert seen == ["quit-daemon", "kill-deviceControl", "killallproc"], seen
    last = _json.loads(sink["datas"][2].decode("utf-8"))
    assert last["cmd3"] == "sc stop oenetlimit", last




def test_mmpc_command_senders():
    """9030 命令目录要带「发送方 / 触发条件」，且不违反逆向结论（教师端不发 9030）。"""
    from oseasy_toolkit.domain.commands import mmpc9030 as M

    assert len(M.COMMANDS) == 19
    for cmd in M.COMMANDS:
        assert cmd.get("senders"), "缺发送方: %s" % cmd["type"]
        assert cmd.get("trigger"), "缺触发条件: %s" % cmd["type"]
    # 关键归属（05 报告 §3.2）
    assert "Student.exe" in M.get("start-teacher")["senders"]
    assert "UnInstall.exe" in M.get("kill-student")["senders"]
    assert M.get("quit")["senders"] == ["MMPC.exe（自连）"]
    mc = M.get("multi-config")
    assert "SYSTEM" in mc["desc"] and "非登录用户" in mc["desc"]
    assert "SYSTEM" in mc["warn"] and "sw_hide" in mc["warn"].lower()
    assert "btn_config" in mc["trigger"] and "FUN_004a2980" in mc["trigger"]
    # 教师端/MainLogic 不是 9030 发送方，别写回目录里
    for cmd in M.COMMANDS:
        assert "Teacher.exe" not in cmd["senders"], cmd["type"]
        assert "MainLogic.dll" not in cmd["senders"], cmd["type"]
    # 角色开关只升不降：目录里不存在写 Flag=0 的命令
    assert not any(c.get("writes_flag") == 0 for c in M.COMMANDS)




def test_batch_concurrency():
    """并发批量：结果顺序与输入一致，同一目标内步骤仍严格按序。"""
    from oseasy_toolkit.features.udp import mmpc9030 as S

    hosts = ["127.0.0.1", "127.0.0.2", "127.0.0.3"]
    for h in hosts:
        _udp_echo(19034, b"ok", host=h)
    rows = S.send_many(hosts, {"type": "desktop-type"}, port=19034, timeout=1.5,
                       want_reply=True, workers=1, drain=False)
    assert [h for h, _r in rows] == hosts, rows
    assert all(r["replies"] and r["replies"][0]["text"] == "ok" for _h, r in rows), rows

    for h in hosts:
        _udp_echo(19035, b"ok", host=h)
    rows2 = S.send_many(hosts, {"type": "desktop-type"}, port=19035, timeout=1.5,
                        want_reply=True, workers=8, drain=False)
    assert [h for h, _r in rows2] == hosts, rows2
    assert all(r["replies"] for _h, r in rows2), rows2

    # 空目标 / 已停止事件
    assert S.send_many([], {"type": "desktop-type"}) == []
    ev = threading.Event()
    ev.set()
    assert S.send_many(hosts, {"type": "desktop-type"}, port=19035,
                       stop_event=ev) == []




def test_preset_concurrency():
    from oseasy_toolkit.features.udp import mmpc9030 as S

    preset = {"key": "t", "name": "t", "risk": "低", "gap": 0.0,
              "steps": [{"type": "desktop-type"}, {"type": "terminal-mac"}]}
    for h in ("127.0.0.1", "127.0.0.2"):
        _udp_echo(19037, b"ok", host=h)
    order = []
    out = S.run_preset_many(
        preset, ["127.0.0.1", "127.0.0.2"], port=19037, timeout=0.2, workers=4,
        on_step=lambda host, idx, step, res: order.append((host, idx)))
    assert [h for h, _r in out] == ["127.0.0.1", "127.0.0.2"], out
    for _host, rows in out:
        assert [s["type"] for s, _r in rows] == ["desktop-type", "terminal-mac"], rows
    per = {}
    for host, idx in order:
        per.setdefault(host, []).append(idx)
    assert per == {"127.0.0.1": [0, 1], "127.0.0.2": [0, 1]}, per

    ev = threading.Event()
    ev.set()
    assert S.run_preset_many(preset, ["127.0.0.1"], port=19037, stop_event=ev) == []
