# -*- coding: utf-8 -*-
"""远端分流：执行方切到远端后，页面动作必须发 CLI、绝不静默在本机执行（1.32.0）。

从 agent_connect 拆出来（那个场景 733 行触发了结构约束）：本场景只关心
「顶部执行方=远端」时各页动作的去向，与连接/文件/页签无关，单独一份更容易读。

覆盖三件事：
  1. 9030 单发 → mmpc --host … --type …
  2. 解锁执行 → unlock --run …
  3. 参数复杂的页面（ARP 投毒）→ 必须弹远端命令确认窗
"""
from __future__ import annotations

from gui._util import pump  # noqa: F401


def run(app):
    """见模块说明。"""
    atab = app.mmpc
    # ---- 远端模式：页面动作必须发 CLI，绝不静默在本机执行（1.32.0）----
    class _FakeEx(object):
        remote = True
        label = "FAKE"

        def __init__(self):
            self.calls = []

        def describe(self):
            return "远端：FAKE"

        def run_async(self, argv, on_done=None, on_log=None, timeout_s=None):
            self.calls.append(list(argv))
            return True

        def clear(self):
            pass

        def set_remote(self, agent, label=""):
            return self

    _fake = _FakeEx()
    _saved_ex = app.__dict__.get("_executor")
    app.__dict__["_executor"] = _fake
    try:
        # 9030 单发：应翻译成 mmpc --host … --type …
        atab.v_auth.set(True)
        atab.v_target.set("10.5.5.5")
        atab._select_cmd("desktop-type")
        _fake.calls.clear()
        atab.send_current()
        pump(app, 0.1)
        assert _fake.calls and _fake.calls[0][0] == "mmpc", _fake.calls
        assert "--host" in _fake.calls[0] and "10.5.5.5" in _fake.calls[0], _fake.calls
        # 解锁：执行选中项应发 unlock --run …
        unlock = app.unlock
        _key = [k for k, v in unlock.available.items() if v][0]
        unlock.available[_key] = True
        unlock.vars[_key].set(True)
        _fake.calls.clear()
        unlock.run_selected()
        pump(app, 0.1)
        assert _fake.calls and _fake.calls[0][0] == "unlock", _fake.calls
        assert "--run" in _fake.calls[0] and _key in _fake.calls[0], _fake.calls
        unlock.vars[_key].set(False)      # 还原默认勾选，别影响后面的解锁场景
        # 参数复杂的页面：远端模式下必须弹确认窗，而不是直接在本机执行
        _asked = []
        _saved_ask = app.remote_ask
        app.remote_ask = lambda title, argv, on_log=None: (_asked.append(title) or True)
        try:
            app.arp.start()
            assert _asked, "远端模式下 ARP 投毒没有走确认窗"
        finally:
            app.remote_ask = _saved_ask
    finally:
        if _saved_ex is None:
            app.__dict__.pop("_executor", None)
        else:
            app.__dict__["_executor"] = _saved_ex

