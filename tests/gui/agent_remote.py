# -*- coding: utf-8 -*-
"""远端分流：执行方切到远端后，页面动作必须发 CLI、绝不静默在本机执行（1.32.0）。

从 agent_connect 拆出来（那个场景 733 行触发了结构约束）：本场景只关心
「顶部执行方=远端」时各页动作的去向，与连接/文件/页签无关，单独一份更容易读。

覆盖三件事：
  1. 9030 单发 → mmpc --host … --type …
  2. 解锁执行 → unlock --run …
  3. ARP 投毒 → 直接用**计划生成的精确 argv** 下发（1.33.0 起不再手改模板）
  4. 挂载（管理共享）→ 仍走远端命令确认窗（参数取自表单，方案要人确认）
"""
from __future__ import annotations

from gui._util import pump  # noqa: F401


def run(app):
    """见模块说明。"""
    atab = app.mmpc

    # ---- 执行方决定远端控件可用性（1.42.2）----
    bar = getattr(app, "globalbar", None)
    assert bar is not None, "缺少顶部执行方栏"
    _saved_labels = bar._labels
    _saved_map = bar._map
    # 本机模式：远端设备下拉不可用；顶部已无手动刷新按钮与管理员按钮
    assert not hasattr(bar, "btn_refresh"), "执行方不该再有刷新按钮"
    assert not hasattr(bar, "btn_admin"), "管理员提权入口在文件菜单，不在顶部栏"
    bar.v_mode.set("local")
    bar._changed()
    assert str(bar.cb.cget("state")) == "disabled", bar.cb.cget("state")
    # 教师机列表刷新是本机广播能力，不随执行方本机/远端置灰
    assert str(bar.btn_teachers.cget("state")) == "normal", \
        bar.btn_teachers.cget("state")
    # 选了远端却没有在线目标：回落本机，控件同样置灰（不能停在假的远端态）
    bar._labels = []
    bar._map = {}
    bar.v_mode.set("remote")
    bar._changed()
    assert bar.v_mode.get() == "local", bar.v_mode.get()
    assert str(bar.cb.cget("state")) == "disabled", bar.cb.cget("state")
    # 有在线目标时：下拉可选
    bar._labels = ["10.9.9.9（8080/4444）"]
    bar.v_mode.set("remote")
    bar._sync_dev()
    assert str(bar.cb.cget("state")) == "readonly", bar.cb.cget("state")
    # 还原，免得影响后面的分流断言
    bar._labels = _saved_labels
    bar._map = _saved_map
    bar.v_mode.set("local")
    bar._changed()
    # 下拉主机列表实时同步远程控制页已连接目标：增删/上下线由面板主动通知
    remote_page = app.built_page("remote")
    panel = getattr(remote_page, "agent_panel", None) if remote_page else None
    assert panel is not None, "远程控制页未建或缺少 AgentPanel"
    _saved_views = panel._targets

    class _OnlineView(object):
        host = "10.9.9.9"
        online = True

        def ports_text(self):
            return "8080/4444"

    class _OfflineView(object):
        host = "10.9.9.8"
        online = False

        def ports_text(self):
            return "-"

    try:
        panel._targets = [_OnlineView(), _OfflineView()]
        panel._notify_bar()
        assert bar._labels == ["10.9.9.9（8080/4444）"], bar._labels
    finally:
        panel._targets = _saved_views
        panel._notify_bar()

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
        # ARP 投毒：远端模式下下发精确 argv（场景/受害机/网卡全部取自计划）
        arp = app.arp
        _saved_ctx, _saved_iface = arp.target.context, arp.target.iface
        arp.target.context = lambda: {"gateway_ip": "10.5.5.1",
                                      "gateway_mac": "aa:bb:cc:dd:ee:ff"}
        arp.target.iface = lambda: {"device": "eth0",
                                    "mac": "aa:bb:cc:dd:ee:00"}
        try:
            _plan = {"ok": True, "dirs": [{"victim_ip": "10.5.5.9",
                                           "victim_mac": "aa:bb:cc:00:00:01",
                                           "spoof_ip": "10.5.5.1",
                                           "real_mac": "aa:bb:cc:dd:ee:ff",
                                           "role": "forward"}]}
            _argv = arp._remote_poison_argv(_plan)
            assert _argv[:3] == ["arp", "poison", "--scene"], _argv
            assert "--victim" in _argv and "10.5.5.9" in _argv, _argv
            assert "--iface" in _argv and "eth0" in _argv, _argv
            assert _argv[-1] == "--yes", _argv
            _fake.calls.clear()
            _saved_confirm = app.confirm
            app.confirm = lambda *_a, **_k: True
            arp._plan = _plan
            try:
                arp.start()
            finally:
                app.confirm = _saved_confirm
            pump(app, 0.1)
            assert _fake.calls and _fake.calls[0][:2] == ["arp", "poison"], \
                _fake.calls
        finally:
            arp.target.context, arp.target.iface = _saved_ctx, _saved_iface
        # 挂载（管理共享）：远端模式下仍弹确认窗，命令来自表单
        _asked = []
        _saved_ask = app.remote_ask
        app.remote_ask = lambda title, argv, on_log=None: (_asked.append(argv) or True)
        try:
            mt = app.mount
            mt.v_method.set("admin_share")
            mt.v_target.set("10.5.5.5")
            mt.mount()
            assert _asked, "远端模式下挂载没有走确认窗"
            assert _asked[0].startswith("mount "), _asked
            assert "--target 10.5.5.5" in _asked[0], _asked
        finally:
            app.remote_ask = _saved_ask
    finally:
        if _saved_ex is None:
            app.__dict__.pop("_executor", None)
        else:
            app.__dict__["_executor"] = _saved_ex
