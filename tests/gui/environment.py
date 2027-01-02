# -*- coding: utf-8 -*-
"""环境页：设备列表、本机完整信息、9030 快捷操作、教师机动作与远程同步。"""
from __future__ import annotations

import time
import tkinter as tk

from oseasy_toolkit.features.environment import actions as ACT
from oseasy_toolkit.features.environment import devices as ENV
from oseasy_toolkit.features.home import status as HOME
from gui._util import pump, pump_until


def _texts(widget):
    found = []

    def walk(node):
        try:
            text = node.cget("text")
        except Exception:
            text = None
        if text:
            found.append(str(text))
        for child in node.winfo_children():
            walk(child)

    walk(widget)
    return found


def _find_label(widget, value):
    try:
        if isinstance(widget, tk.Label) and str(widget.cget("text")) == value:
            return widget
    except Exception:
        pass
    for child in widget.winfo_children():
        hit = _find_label(child, value)
        if hit is not None:
            return hit
    return None


def _find_button(widget, text):
    from oseasy_toolkit.app.gui.theme.controls import ThemeButton

    try:
        if isinstance(widget, ThemeButton) and str(widget.cget("text")) == text:
            return widget
    except Exception:
        pass
    for child in widget.winfo_children():
        hit = _find_button(child, text)
        if hit is not None:
            return hit
    return None


def run(app):
    from oseasy_toolkit.app.gui.theme.controls import ThemeMultiSelect
    from oseasy_toolkit.app.gui.theme.header import HeaderBar
    from oseasy_toolkit.app.gui.theme.panels import SectionCard

    old_detect = ENV.detect_subnets
    old_scan = ENV.scan_subnet
    old_probe = ACT.probe_local
    saved_cache = dict(HOME._cache)
    ENV.detect_subnets = lambda *a, **k: [
        "192.168.1.0/24", "10.2.3.0/24"]
    ACT.probe_local = lambda host, timeout=0.4: "vdi"
    HOME.cache_put("teachers", {
        "count": 1, "ips": ["192.168.1.200"], "channels": [2],
        "masks": [4], "at": time.time(), "text": "1 台教师机",
        "items": [{"ip": "192.168.1.200", "channels": [2], "masks": [4]}],
    })

    def fake_scan(cidr, stop_event=None, on_progress=None, **kw):
        if cidr == "192.168.1.0/24":
            return [
                {"ip": "192.168.1.21", "mac": "02:00:00:00:00:21",
                 "label": "在线（未识别）", "detail": "icmp"},
                {"ip": "192.168.1.200", "mac": "02:00:00:00:00:C8",
                 "label": "Os-Easy 终端", "detail": "9030 应答 non-vdi",
                 "mmpc": "non-vdi"},
            ]
        return [{"ip": "10.2.3.4", "mac": "02:00:00:00:00:04",
                 "label": "在线（未识别）", "detail": "icmp"}]

    ENV.scan_subnet = fake_scan
    try:
        env = app.environment
        app.nb.select(env)
        pump(app, 0.1)
        assert app.nb.index(env) == 1, app.nb.index(env)
        assert app.nb.tab(1, "text") == "环境", app.nb.tab(1, "text")
        assert any(isinstance(child, HeaderBar) for child in env.winfo_children())
        assert env.tabs.count() == 2
        assert [env.tabs.tab(i, "text") for i in (0, 1)] == [
            "设备列表", "OsEasy 配置"]
        page = env.devices
        assert isinstance(page.e_subnets, ThemeMultiSelect)
        assert str(page.v_view.get()) == "card", "默认应使用卡片视图"
        assert pump_until(app, lambda: page._local_mmpc_state == "done")
        pump(app, 0.1)
        assert page.side_card.title_label.cget("text") == "本机信息"
        local_texts = _texts(page.side_card.body)
        for token in ("计算机名", "处理器", "内存", "角色", "快捷操作",
                      "自定义 9030 报文", "远程连接"):
            assert token in local_texts, token
        assert set(page.e_subnets.get_selected()) == {
            "192.168.1.0/24", "10.2.3.0/24"}, page.e_subnets.get_selected()
        assert "1 台" in page.lbl_teacher.cget("text")
        assert "仅复用缓存" in page.lbl_teacher.cget("text")

        page.start_scan()
        assert pump_until(app, lambda: not page._scanning
                          and "扫描完成" in page.lbl_state.cget("text")), \
            page.lbl_state.cget("text")
        assert len(page._order) == 2, page._order
        assert len(page._groups["192.168.1.0/24"]["devices"]) == 2
        assert page._groups["192.168.1.0/24"]["error"] == ""
        cards = [child for child in page.scroll.inner.winfo_children()
                 if isinstance(child, SectionCard)]
        assert len(cards) == 2, [card.section_title for card in cards]
        card_texts = _texts(page.scroll.inner)
        for gone in ("类型", "说明", "延迟"):
            assert gone not in card_texts, gone
        assert card_texts.index("192.168.1.200") < card_texts.index("192.168.1.21")

        # 点击教师机卡片：右侧显示设备详情和教师机专属快捷操作
        label = _find_label(page.scroll.inner, "192.168.1.200")
        assert label is not None, "卡片中的 IP 应可点击"
        label.event_generate("<Button-1>")
        pump(app, 0.05)
        assert page.side_card.title_label.cget("text") == "设备详情"
        side = _texts(page.side_card.body)
        assert "9030 端口" in side and "可达" in side, side
        assert "MMPC 服务" in side and "运行中" in side, side
        assert _find_button(page.side_card.body, "崩溃连接") is not None
        assert _find_button(page.side_card.body, "关闭教师端") is not None
        assert _find_button(page.side_card.body, "重启学生端") is None

        old_confirm = app.confirm
        old_auth = page.v_auth.get()
        old_run_quick = ACT.run_quick
        old_send_custom = ACT.send_custom
        old_run_crash = ACT.run_crash_teacher
        old_close_teacher = ACT.close_teacher
        app.confirm = lambda _text: True
        page.v_auth.set(True)
        crash_seen = {}
        close_seen = {}
        ACT.run_crash_teacher = lambda host, **kw: crash_seen.update(
            host=host) or {"verdict": "crashed"}
        ACT.close_teacher = lambda host: (close_seen.update(host=host) or {
            "error": "", "sent": True}, "")

        btn = _find_button(page.side_card.body, "崩溃连接")
        btn.invoke()
        assert pump_until(app, lambda: not page._action_busy), page._action_text
        assert crash_seen.get("host") == "192.168.1.200", crash_seen

        btn = _find_button(page.side_card.body, "关闭教师端")
        btn.invoke()
        assert pump_until(app, lambda: not page._action_busy), page._action_text
        assert close_seen.get("host") == "192.168.1.200", close_seen

        # MMPC 未启动时：关闭教师端置灰，崩溃连接仍可点
        saved_rec = dict(page._selected_rec)
        page._selected_rec = dict(saved_rec, mmpc=None)
        page._render_sidebar()
        pump(app, 0.05)
        assert str(_find_button(page.side_card.body, "关闭教师端")
                   .cget("state")) == "disabled"
        assert str(_find_button(page.side_card.body, "崩溃连接")
                   .cget("state")) == "normal"
        page._selected_rec = saved_rec
        page._render_sidebar()
        pump(app, 0.05)

        # 自定义报文：下拉列出 19 条，killallproc 保留 cmd3/cmd1 自定义输入
        page.v_cmd.set("killallproc")
        page._on_cmd_changed()
        pump(app, 0.05)
        assert page._field_vars[("killallproc", "cmd3")].get(), \
            "killallproc 的 cmd3 应有可编辑默认值"
        assert ("killallproc", "cmd1") in page._field_vars
        page._field_vars[("killallproc", "cmd3")].set("echo CUSTOM")
        custom_seen = {}
        ACT.send_custom = lambda host, cmd, values: custom_seen.update(
            host=host, cmd=cmd, values=values) or {"error": "", "replies": []}
        btn = _find_button(page.side_card.body, "发送自定义报文")
        assert btn is not None, "缺少「发送自定义报文」按钮"
        btn.invoke()
        assert pump_until(app, lambda: not page._action_busy), page._action_text
        assert custom_seen.get("host") == "192.168.1.200", custom_seen
        assert custom_seen.get("cmd") == "killallproc", custom_seen
        assert custom_seen.get("values", {}).get("cmd3") == "echo CUSTOM", custom_seen

        # 远程连接：复用远程控制页的 AgentPanel，投放同一个目标
        class _HostBox(object):
            def __init__(self):
                self.value = ""

            def set(self, value):
                self.value = value

            def get(self):
                return self.value

        class _FakePanel(object):
            def __init__(self):
                self.v_ahost = _HostBox()
                self.v_auth = page.v_auth
                self._targets = []
                self.deployed = []

            def deploy(self):
                self.deployed.append(self.v_ahost.get())

        class _FakeRemote(object):
            def __init__(self):
                self.agent_panel = _FakePanel()

        fake_remote = _FakeRemote()
        fake_panel = fake_remote.agent_panel
        orig_built = app.built_page
        orig_mat = app.materialize
        orig_select = app.nb.select
        selected = []
        app.built_page = lambda attr: fake_remote if attr == "remote" else orig_built(attr)
        app.materialize = lambda attr: fake_remote if attr == "remote" else orig_mat(attr)
        def _select(page=None):
            if page is None:
                return orig_select()
            selected.append(page)
            return None
        app.nb.select = _select
        try:
            page._remote_connect()
            assert fake_panel.deployed == ["192.168.1.200"], fake_panel.deployed
            assert selected and selected[-1] is fake_remote, selected
            class _FakeView(object):
                host = "192.168.1.200"
                state = "online"
                online = True
                busy = False
                state_text = "● 已连接"
                state_colour = "#1e7b34"
                iid = "fake"
            fake_view = _FakeView()
            fake_panel._targets.append(fake_view)
            try:
                page._render_sidebar()
                assert "● 已连接" in _texts(page.side_card.body)
            finally:
                fake_panel._targets.remove(fake_view)
        finally:
            app.built_page = orig_built
            app.materialize = orig_mat
            app.nb.select = orig_select
            pump(app, 0.05)
        app.confirm = old_confirm
        page.v_auth.set(old_auth)
        ACT.run_quick = old_run_quick
        ACT.send_custom = old_send_custom
        ACT.run_crash_teacher = old_run_crash
        ACT.close_teacher = old_close_teacher

        # 切换到列表模式：仍只有 IP/MAC，并且教师机置顶
        page.v_view.set("list")
        page._on_view_changed()
        pump(app, 0.05)
        list_texts = _texts(page.scroll.inner)
        assert "IP" in list_texts and "MAC" in list_texts
        for gone in ("类型", "说明", "延迟"):
            assert gone not in list_texts, gone
        assert list_texts.index("192.168.1.200") < list_texts.index("192.168.1.21")

        # 列表模式下点击普通设备：9030 不可达时判 MMPC 未启动
        label = _find_label(page.scroll.inner, "192.168.1.21")
        assert label is not None, "列表中的 IP 应可点击"
        label.event_generate("<Button-1>")
        pump(app, 0.05)
        side = _texts(page.side_card.body)
        assert "不可达" in side and "未启动" in side, side
        assert "快捷操作" not in side, "普通设备 MMPC 未启动时不显示快捷操作"

        env.on_teachers_refreshed({
            "count": 2, "at": time.time(), "text": "2 台教师机",
            "items": [{"ip": "192.168.1.200", "channels": [2]},
                      {"ip": "10.2.3.200", "channels": [3]}],
        })
        assert "2 台" in page.lbl_teacher.cget("text")
        assert "10.2.3.200" in ENV.describe_teachers(
            "10.2.3.0/24", page._cache)

        page.e_subnets.set_selected([])
        pump(app, 0.05)
        assert str(page.btn_scan.cget("state")) == "disabled"
        page.e_subnets.set_selected(["192.168.1.0/24"])
        pump(app, 0.05)
        assert str(page.btn_scan.cget("state")) == "normal"
    finally:
        ENV.detect_subnets = old_detect
        ENV.scan_subnet = old_scan
        ACT.probe_local = old_probe
        HOME._cache.clear()
        HOME._cache.update(saved_cache)


__all__ = ["run"]
