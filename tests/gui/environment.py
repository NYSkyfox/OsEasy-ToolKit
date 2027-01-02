# -*- coding: utf-8 -*-
"""环境页：第二页签、设备列表卡片/列表、教师机置顶与右侧详情栏。"""
from __future__ import annotations

import time
import tkinter as tk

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
        assert env.tabs.count() == 1 and env.tabs.tab(0, "text") == "设备列表"
        page = env.devices
        assert isinstance(page.e_subnets, ThemeMultiSelect)
        assert str(page.v_view.get()) == "card", "默认应使用卡片视图"
        assert page.side_card.title_label.cget("text") == "本机信息"
        assert "计算机名" in _texts(page.side_card.body)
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
        # 卡片模式只显示 IP/MAC，且教师机排在普通设备前面
        card_texts = _texts(page.scroll.inner)
        for gone in ("类型", "说明", "延迟"):
            assert gone not in card_texts, gone
        assert card_texts.index("192.168.1.200") < card_texts.index("192.168.1.21")

        # 点击卡片：右侧切换为设备详情，并给出 9030/MMPC 状态
        label = _find_label(page.scroll.inner, "192.168.1.200")
        assert label is not None, "卡片中的 IP 应可点击"
        label.event_generate("<Button-1>")
        pump(app, 0.05)
        assert page.side_card.title_label.cget("text") == "设备详情"
        side = _texts(page.side_card.body)
        assert "9030 端口" in side and "可达" in side, side
        assert "MMPC 服务" in side and "运行中" in side, side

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
