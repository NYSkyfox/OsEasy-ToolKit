# -*- coding: utf-8 -*-
"""Agent 稳定性回归（1.45.3）：PowerShell 投放下发、首连状态竞态、重复脚本互相顶掉。

现场三个症状各自的根因都在这里钉住：

  1. PowerShell 模式连不上：cmd3 用裸 powershell（SYSTEM 的 PATH 可能没有它）且下载器
     不清代理、不指定编码 → 改为 Windows PowerShell 绝对路径 + Proxy=$null + UTF-8；
  2. 首连后立刻跳回「等待回连」：倒计时/超时的排队回调在已经 ONLINE 后执行，把状态写回
     WAITING；另一个来源是 _deploy_sent 晚于 _on_online 执行；
  3. 频繁掉线重连 + 日志刷屏：重复投放多起一个脚本/多个视图，新连接顶掉旧连接，旧脚本
     10 秒后又连回来，两边互相顶掉 → 脚本单实例互斥 + 服务端先探活再决定是否替换。
"""
from __future__ import annotations


class _Bg(object):
    """同步执行的 bg：submit 当场跑 fn，post 直接执行（测试不用等线程）。"""

    def post(self, fn):
        fn()

    def submit(self, fn, on_done=None, on_error=None):
        try:
            fn()
        except Exception:
            pass


class _App(object):
    bg = _Bg()


class _Agent(object):
    """测试用 Agent 替身：只需要路由/去调用到的那几个属性与方法。"""

    def __init__(self, host, ping_ok=True, alive=True, authenticated=True):
        self.host = host
        self.peer = ("10.0.0.9", 50000)
        self.greeting = "HELLO USER|1|" + host
        self.greeting_info = {"host": host, "note": "USER|1|" + host,
                              "version": 3, "user": "USER"}
        self.alive = alive
        self.authenticated = authenticated
        self.ping_ok = ping_ok
        self.pinged = 0
        self.byed = 0
        self.closed = 0

    def ping(self, timeout=0):
        self.pinged += 1
        if not self.ping_ok:
            self.alive = False
        return self.ping_ok

    def bye(self, wait=1.5):
        self.byed += 1
        return True

    def close(self):
        self.closed += 1


class _View(object):
    """TargetView 的最小替身：只保留路由会碰的字段。"""

    def __init__(self, host, agent=None):
        self.host = host
        self.host_name = ""
        self.agent = agent
        self.online_attr = agent is not None
        self.accepts_first_contact = False
        self.attach_log = []

    @property
    def online(self):
        return self.online_attr

    @property
    def busy(self):
        return self.online_attr

    def attach(self, agent):
        self.attach_log.append(agent)
        self.agent = agent
        self.online_attr = True
        return True

    def _set_state(self, *_a, **_k):
        pass


class _Panel(object):
    """HubMixin 宿主替身：不带 Tk，只提供路由会用到的成员。"""

    def __init__(self, view):
        self.app = _App()
        self._targets = [view]
        self.hub = None
        self._view = view
        self.logs = []
        self.confirm_calls = 0

    def alog(self, text, tag="info"):
        self.logs.append((tag, text))

    def note(self, text, tag="info"):
        pass

    def confirm(self, text):
        self.confirm_calls += 1
        return True

    def _new_target(self, host, select=True):
        view = _View(host)
        self._targets.append(view)
        return view

    def _select_target(self, iid, force=False):
        pass

    def _refresh_buttons(self):
        pass


def _hub_panel(view):
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.hubui import HubMixin

    cls = type("FakeHubPanel", (HubMixin, _Panel), {})
    return cls(view)


def test_agent_template_guard():
    """两版脚本的单实例互斥 + PowerShell cmd3 的绝对路径/代理/编码加固。"""
    import ast

    from oseasy_toolkit.features.agent import templates as TPS
    from oseasy_toolkit.features.agent import templates_py as TPY

    ps = TPS.build_agent_script("10.0.0.5", 4444,
                                token="0123456789abcdef").decode("utf-8")
    py = TPY.build_py_script("10.0.0.5", 4444,
                             token="0123456789abcdef").decode("utf-8")
    assert "System.Threading.Mutex" in ps and "WaitOne(0" in ps
    assert "Global\\OsEasyAgent_" in ps
    assert "CreateMutexW" in py and "_claim_single" in py
    assert "if not _claim_single():" in py
    assert "OsEasyAgent_" in py
    ast.parse(py)

    cmd3 = TPS.build_agent_cmd3("10.13.0.57", 8080)
    assert cmd3.startswith(
        "%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe "), cmd3
    assert "-ExecutionPolicy Bypass" in cmd3
    assert "New-Object Net.WebClient" in cmd3
    assert "$w.Proxy=$null" in cmd3
    assert "[Text.Encoding]::UTF8" in cmd3
    assert "DownloadString" in cmd3
    assert cmd3.isascii()
    assert len(cmd3.encode("ascii")) < 900, len(cmd3)


def test_agent_route_dedupe():
    """在线时又来一条回连：现有连接健康就让新连接退出，死了才替换。"""
    old = _Agent("PC-OLD", ping_ok=True)
    view = _View("10.0.0.9", old)
    panel = _hub_panel(view)

    # ① 现有连接健康：新来的重复连接被辞退（BYE），当前连接保留
    dup = _Agent("PC-OLD", ping_ok=True)
    panel._route_agent(dup)
    assert view.agent is old, "健康连接被新连接顶掉了"
    assert old.pinged == 1 and old.byed == 0 and old.closed == 0
    assert dup.byed == 1, "重复连接没有收到 BYE"
    assert any("重复脚本" in text for _tag, text in panel.logs), panel.logs

    # ② 现有连接不回 PONG：换上新连接
    old.ping_ok = False
    fresh = _Agent("PC-OLD", ping_ok=True)
    panel._route_agent(fresh)
    assert view.agent is fresh, "旧连接已死却没有接上新连接"
    assert view.attach_log == [fresh], view.attach_log
    assert fresh.byed == 0

    # ③ 未认证的连接永远不能顶替在线连接
    rogue = _Agent("PC-OLD", authenticated=False)
    panel._route_agent(rogue)
    assert view.agent is fresh
    assert rogue.byed == 1, "未认证连接没有被辞退"


def test_agent_duplicate_deploy_guard():
    """同地址已有视图就复用；已在线时 deploy 直接拒绝，绝不派发第二个脚本。"""
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.tab import AgentPanel
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.targetview import TargetView

    class _Row(object):
        def __init__(self, host, busy=False):
            self.host = host
            self.busy = busy

    class _Tab(object):
        def __init__(self, view, targets):
            self._view = view
            self._targets = targets
            self.new = []
            self.synced = []

        def _new_target(self, host, select=True):
            row = _Row(host)
            self.new.append(host)
            self._targets.append(row)
            return row

        def _sync_row(self, view):
            self.synced.append(view)

    # 同地址在线：复用该视图，不再新建第二个（两个视图会抢同一条回连）
    online = _Row("10.0.0.9", busy=True)
    tab = _Tab(online, [online])
    assert AgentPanel._pick_deploy_target(tab, "10.0.0.9") is online
    assert not tab.new

    # 同地址空闲：复用
    idle = _Row("10.0.0.9", busy=False)
    tab = _Tab(idle, [idle])
    assert AgentPanel._pick_deploy_target(tab, "10.0.0.9") is idle

    # 没地址的占位视图：填上地址复用
    placeholder = _Row("", busy=False)
    tab = _Tab(placeholder, [placeholder])
    got = AgentPanel._pick_deploy_target(tab, "10.0.0.9")
    assert got is placeholder and placeholder.host == "10.0.0.9"

    # 别的地址：新建
    other = _Row("10.0.0.7", busy=False)
    tab = _Tab(other, [other])
    got = AgentPanel._pick_deploy_target(tab, "10.0.0.9")
    assert got is not other and tab.new == ["10.0.0.9"]

    # 已在线的视图：deploy() 直接拒绝，不改状态、不派发
    class _DeployView(object):
        def __init__(self):
            self._deploying = False
            self.host = "10.0.0.9"
            self.logs = []

        @property
        def online(self):
            return True

        def alog(self, text, tag="info"):
            self.logs.append(text)

    view = _DeployView()
    ok = TargetView.deploy(view, {"host": "10.0.0.9", "ip": "10.0.0.1",
                                  "mode": "powershell", "interp": "auto",
                                  "py_exe": "", "ps_fallback": False})
    assert ok is False
    assert "已在线" in view.logs[-1], view.logs
    assert view._deploying is False


def test_agent_first_contact_state_race():
    """首连状态竞态：过期的倒计时/超时/部署回调都不能把 ONLINE 改回等待或超时。"""
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.targetview import (
        STATE_ONLINE, STATE_TIMEOUT, STATE_WAITING, TargetView)

    class _MiniOverview(object):
        def __init__(self):
            self.links = []
            self.pending = []
            self.offline = []

        def set_link(self, **kw):
            self.links.append(kw)

        def set_pending(self, text):
            self.pending.append(text)

        def set_offline(self, text):
            self.offline.append(text)

    class _MiniPanel(object):
        def __init__(self):
            self.hub = "hub"
            self.notes = []
            self.refreshed = 0

        def _sync_row(self, _view):
            pass

        def _refresh_buttons(self):
            self.refreshed += 1

        def note(self, text, tag="info"):
            self.notes.append((tag, text))

    class _StateView(object):
        def __init__(self, state, agent=None, online=False):
            self.state = state
            self.agent = agent
            self.online = online
            self.calls = []
            self.logs = []
            self._deploying = True
            self._expect_agent = True
            self._cancelled = False
            self.session = "hub"
            self.host = "10.0.0.9"
            self._local_ip = "10.0.0.1"
            self._online_at = "12:00:00"
            self._actual_ports = None
            self.panel = _MiniPanel()
            self.overview_page = _MiniOverview()
            self.started = []

        def _set_state(self, state, text=None, colour=None):
            self.calls.append((state, text))
            self.state = state

        def alog(self, text, tag="info"):
            self.logs.append((tag, text))

        def ports_text(self):
            return "8080 / 4444"

        def _start_countdown(self, port, limit):
            self.started.append((port, limit))

        def label(self):
            return self.host

    # ① 倒计时回调在 ONLINE 之后才轮到执行：不许把状态改回等待
    view = _StateView(STATE_ONLINE, agent=_Agent("PC"), online=True)
    TargetView._tick_waiting(view, 5, 4444)
    assert not view.calls, view.calls

    # ② 正常等待中：照常显示倒计时
    view = _StateView(STATE_WAITING)
    TargetView._tick_waiting(view, 5, 4444)
    assert view.calls and view.calls[-1][0] == STATE_WAITING
    assert "5s" in (view.calls[-1][1] or ""), view.calls

    # ③ 超时回调晚于上线：不判超时
    view = _StateView(STATE_ONLINE, agent=_Agent("PC"), online=True)
    TargetView._deploy_timeout(view)
    assert not view.calls, view.calls

    # ④ 正常超时：落到 TIMEOUT
    view = _StateView(STATE_WAITING)
    TargetView._deploy_timeout(view)
    assert view.calls and view.calls[-1][0] == STATE_TIMEOUT, view.calls
    assert view.overview_page.offline == ["反连超时"]

    # ⑤ _deploy_sent 晚于 _on_online：已在线时不能再写等待、不能再起倒计时
    view = _StateView(STATE_ONLINE, agent=_Agent("PC"), online=True)
    payload = ({"http": 8080, "rev": 4444}, {"sent": True, "kind": ""},
               {"wait": 120})
    TargetView._deploy_sent(view, payload)
    assert view.state == STATE_ONLINE and not view.calls, view.calls
    assert view.started == [], view.started
    assert view.overview_page.pending == [], view.overview_page.pending
    assert view._deploying is False

    # ⑥ 未在线：正常进入 WAITING 并起倒计时
    view = _StateView(STATE_WAITING)
    TargetView._deploy_sent(view, payload)
    assert view.state == STATE_WAITING
    assert view.calls and view.calls[-1][0] == STATE_WAITING
    assert view.started == [(4444, 120)], view.started

    # ⑦ 同一条掉线回调重复到达：第二次不再重复写状态与日志
    view = _StateView(STATE_ONLINE, agent=_Agent("PC"), online=True)
    dead = view.agent
    TargetView._on_lost(view, dead, None)
    assert view.state == "lost" and view.agent is None
    count = len(view.calls)
    TargetView._on_lost(view, dead, None)
    assert len(view.calls) == count, view.calls


def test_agent_user_session_shot():
    """会话 0 截图：两版脚本都走「活动用户令牌 + 用户会话 worker」链路。"""
    import ast

    from oseasy_toolkit.features.agent import templates as PS
    from oseasy_toolkit.features.agent import templates_py as AP

    py = AP.build_py_script("127.0.0.1", 4444).decode("utf-8")
    tree = ast.parse(py, feature_version=(3, 8))
    for token in ("_shot_via_user_session", "WTSQueryUserToken",
                  "WTSEnumerateSessionsW", "DuplicateTokenEx",
                  "CreateProcessAsUserW", "SeTcbPrivilege",
                  "SeAssignPrimaryTokenPrivilege", "winsta0",
                  "_SHOT_WORKER_SRC", "_capture_desktop_png",
                  "if _session_id() == 0:"):
        assert token in py, "Python 模板缺用户会话截图链路：%s" % token
    worker = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", "") == "_SHOT_WORKER_SRC" for t in node.targets):
            worker = ast.literal_eval(node.value)
    assert worker, "找不到 _SHOT_WORKER_SRC"
    ast.parse(worker)
    ns = {}
    exec(worker, ns)
    assert callable(ns.get("_capture_desktop_png"))
    for token in ("BitBlt", "GetDIBits", "SM_XVIRTUALSCREEN",
                  "GetSystemMetrics(78)"):
        assert token in worker, token

    ps = PS.build_agent_script("127.0.0.1", 4444).decode("utf-8")
    for token in ("OeUserShot", "WTSQueryUserToken", "CreateProcessAsUserW",
                  "DuplicateTokenEx", "SeTcbPrivilege",
                  "SeAssignPrimaryTokenPrivilege", "Get-UserSessionShot",
                  "-EncodedCommand",
                  "winsta0", "lpDesktop", "CopyFromScreen"):
        assert token in ps, "PowerShell 模板缺用户会话截图链路：%s" % token
    assert ps.count("{") == ps.count("}"), "PowerShell 脚本花括号不配对"
