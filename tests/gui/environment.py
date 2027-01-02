# -*- coding: utf-8 -*-
"""环境页：第二个顶层页、设备列表子页、默认全选网段、教师机缓存复用。"""
from __future__ import annotations

import time

from oseasy_toolkit.features.environment import devices as ENV
from oseasy_toolkit.features.home import status as HOME
from gui._util import pump, pump_until


def run(app):
    from oseasy_toolkit.app.gui.theme.controls import ThemeMultiSelect
    from oseasy_toolkit.app.gui.theme.header import HeaderBar
    from oseasy_toolkit.app.gui.theme.panels import SectionCard

    old_detect = ENV.detect_subnets
    old_scan = ENV.scan_subnet
    saved_cache = dict(HOME._cache)
    ENV.detect_subnets = lambda *a, **k: [
        "192.168.1.0/24", "10.2.3.0/24"]
    HOME.cache_put("teachers", {
        "count": 1, "ips": ["192.168.1.200"], "channels": [2],
        "masks": [4], "at": time.time(), "text": "1 台教师机",
        "items": [{"ip": "192.168.1.200", "channels": [2], "masks": [4]}],
    })

    def fake_scan(cidr, stop_event=None, on_progress=None, **kw):
        if cidr == "192.168.1.0/24":
            return [
                {"ip": "192.168.1.200", "mac": "02:00:00:00:00:01",
                 "rtt_ms": 0.0, "label": "Os-Easy 终端", "detail": "9030 应答 vdi"},
                {"ip": "192.168.1.21", "mac": "02:00:00:00:00:02",
                 "rtt_ms": 1.2, "label": "在线（未识别）", "detail": "icmp"},
            ]
        return [{"ip": "10.2.3.4", "mac": "", "rtt_ms": 2.0,
                 "label": "在线（未识别）", "detail": "icmp"}]

    ENV.scan_subnet = fake_scan
    try:
        env = app.environment
        app.nb.select(env)
        pump(app, 0.1)
        assert app.nb.index(env) == 1, app.nb.index(env)
        assert app.nb.tab(1, "text") == "环境", app.nb.tab(1, "text")
        assert any(isinstance(child, HeaderBar) for child in env.winfo_children())
        assert env.tabs.count() == 1 and env.tabs.tab(0, "text") == "设备列表"
        page = env.devices
        assert isinstance(page.e_subnets, ThemeMultiSelect)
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
        assert "192.168.1.200" in ENV.describe_teachers(
            "192.168.1.0/24", page._cache)
        cards = [child for child in page.scroll.inner.winfo_children()
                 if isinstance(child, SectionCard)]
        assert len(cards) == 2, [card.section_title for card in cards]
        assert any("192.168.1.0/24" in card.section_title for card in cards)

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
        HOME._cache.clear()
        HOME._cache.update(saved_cache)


__all__ = ["run"]
