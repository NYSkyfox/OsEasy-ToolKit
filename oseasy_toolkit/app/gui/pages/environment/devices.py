# -*- coding: utf-8 -*-
"""环境 → 设备列表：按本机网段分组扫描设备，并复用首页教师机缓存。"""
from __future__ import annotations

import threading
import time
import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeButton, ThemeMultiSelect
from oseasy_toolkit.app.gui.theme.panels import ScrollFrame, SectionCard
from oseasy_toolkit.features.environment import devices as ENV

#: (字段, 列标题, 最小宽度)；最后一列自动吃满剩余宽度
_COLUMNS = (("label", "类型", 150), ("ip", "IP", 130),
            ("mac", "MAC", 170), ("rtt", "延迟", 80),
            ("detail", "说明", 420))


class DeviceListPage(tk.Frame):
    """设备列表：默认扫描全部本机网段；教师机信息只读首页缓存。"""

    def __init__(self, parent, host, app):
        tk.Frame.__init__(self, parent, bg=PAL.SURFACE)
        self.host = host
        self.app = app
        self._family = font_family(self) or "TkDefaultFont"
        self.v_subnets = tk.StringVar(master=self, value="")
        self._subnets = []
        self._order = []
        self._groups = {}
        self._cache = None
        self._scanning = False
        self._stop_evt = None
        self._build()
        self.v_subnets.trace_add("write", lambda *_a: self._update_actions())
        self.reload_subnets()
        self.reload_teachers()
        self._render_groups()

    # ================================================================ 构建
    def _build(self):
        f = self._family
        card = SectionCard(self, "扫描范围", family=f)
        card.pack(fill="x", padx=4, pady=(4, 6))
        body = card.body
        body.columnconfigure(1, weight=1)
        tk.Label(body, text="网段", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(f, 9)).grid(row=0, column=0, sticky="w",
                                   padx=(10, 6), pady=(8, 2))
        self.e_subnets = ThemeMultiSelect(
            body, textvariable=self.v_subnets, values=(), width=34,
            family=f, hint_key="网段")
        self.e_subnets.grid(row=0, column=1, sticky="w", pady=(6, 2))
        btns = tk.Frame(body, bg=PAL.CARD)
        btns.grid(row=0, column=2, sticky="e", padx=(8, 10), pady=(6, 2))
        self.btn_scan = ThemeButton(
            btns, "开始扫描", self.start_scan, variant="primary", bold=True,
            family=f, padx=14, pady=4, hint_key="开始扫描")
        self.btn_scan.pack(side="left")
        self.btn_stop = ThemeButton(
            btns, "停止", self.stop_scan, variant="secondary", state="disabled",
            family=f, padx=10, pady=4, hint_key="停止")
        self.btn_stop.pack(side="left", padx=(6, 0))
        self.btn_reload = ThemeButton(
            btns, "刷新网段", self.reload_subnets, variant="secondary",
            family=f, padx=10, pady=4, hint_key="刷新网段")
        self.btn_reload.pack(side="left", padx=(6, 0))
        self.lbl_teacher = tk.Label(
            body, text="", bg=PAL.CARD, fg=PAL.HEADER_DARK, font=(f, 9),
            anchor="w", justify="left")
        self.lbl_teacher.grid(row=1, column=0, columnspan=3, sticky="we",
                              padx=10, pady=(4, 2))
        self.lbl_state = tk.Label(
            body, text="", bg=PAL.CARD, fg=PAL.MUTED, font=(f, 8),
            anchor="w", justify="left")
        self.lbl_state.grid(row=2, column=0, columnspan=3, sticky="we",
                            padx=10, pady=(0, 8))
        self.scroll = ScrollFrame(self, bg=PAL.SURFACE)
        self.scroll.pack(fill="both", expand=True, padx=0, pady=0)

    # ================================================================ 数据
    def reload_subnets(self, *_args):
        if self._scanning:
            return
        self._subnets = ENV.detect_subnets()
        self.e_subnets.set_values(self._subnets)
        self.e_subnets.set_selected(self._subnets)
        if self._subnets:
            self._set_state("已识别 %d 个网段，默认全部扫描" % len(self._subnets),
                            PAL.MUTED)
        else:
            self._set_state("未识别到本机 IPv4 网段", PAL.DANGER)
        self._update_actions()

    def reload_teachers(self, value=None):
        self._cache = ENV.cached_teachers(value)
        self.lbl_teacher.config(text=self._teacher_cache_text())

    def on_teachers_refreshed(self, value=None):
        self._cache = ENV.cached_teachers(value)
        self.lbl_teacher.config(text=self._teacher_cache_text())
        self._render_groups()

    def _teacher_cache_text(self):
        if self._cache is None:
            return "教师机缓存：未取得（请在首页刷新教师机列表；本页不重复探测）"
        stamp = ""
        at = self._cache.get("at")
        if at:
            try:
                stamp = " · 缓存时间 %s" % time.strftime("%H:%M:%S",
                                                       time.localtime(float(at)))
            except (TypeError, ValueError, OSError):
                stamp = ""
        return "教师机缓存：%d 台%s · 仅复用缓存，不重复探测" % (
            self._cache.get("count") or 0, stamp)

    def _set_state(self, text, color=PAL.MUTED):
        try:
            self.lbl_state.config(text=text, fg=color)
        except tk.TclError:
            pass

    def _update_actions(self):
        selected = self.e_subnets.get_selected()
        scanning = self._scanning
        try:
            self.btn_scan.configure(
                state="normal" if (selected and not scanning) else "disabled")
            self.btn_stop.configure(state="normal" if scanning else "disabled")
            self.btn_reload.configure(state="disabled" if scanning else "normal")
            self.e_subnets.configure(state="disabled" if scanning else "normal")
        except tk.TclError:
            pass

    # ================================================================ 扫描
    def start_scan(self):
        if self._scanning:
            return
        cidrs = self.e_subnets.get_selected()
        if not cidrs:
            self._set_state("请至少选择一个网段", PAL.DANGER)
            return
        self._scanning = True
        evt = threading.Event()
        self._stop_evt = evt
        self._order = list(cidrs)
        self._groups = {cidr: {"cidr": cidr, "devices": [], "error": "",
                              "pending": True, "scanned": False, "stopped": False}
                        for cidr in cidrs}
        self._set_state("正在扫描 %d 个网段…" % len(cidrs), PAL.WARN)
        self._render_groups()
        self._update_actions()

        def on_group(group):
            self.app.bg.post(lambda g=dict(group): self._group_done(g))

        def work():
            return ENV.scan_groups(
                list(cidrs),
                scanner=lambda cidr, **_kw: ENV.scan_subnet(cidr, stop_event=evt),
                stop_event=evt, on_group=on_group)

        self.app.bg.submit(work, on_done=self._scan_done,
                           on_error=lambda exc: self.app.bg.post(
                               lambda: self._scan_failed(exc)))

    def stop_scan(self):
        if not self._scanning or self._stop_evt is None:
            return
        self._stop_evt.set()
        self._set_state("正在停止扫描…", PAL.WARN)

    def _group_done(self, group):
        cidr = group.get("cidr") or ""
        if cidr not in self._groups:
            self._order.append(cidr)
        current = dict(self._groups.get(cidr) or {"cidr": cidr})
        current.update(group)
        current.update(pending=False, scanned=True, stopped=False)
        self._groups[cidr] = current
        self._render_groups()

    def _scan_done(self, _result=None):
        if not self.winfo_exists():
            return
        was_stopped = bool(self._stop_evt and self._stop_evt.is_set())
        self._scanning = False
        self._stop_evt = None
        if was_stopped:
            for cidr in self._order:
                group = self._groups.get(cidr)
                if group and group.get("pending"):
                    group.update(pending=False, stopped=True, scanned=False)
            self._set_state("已停止扫描", PAL.WARN)
        else:
            total = sum(len(group.get("devices") or [])
                        for group in self._groups.values())
            self._set_state("扫描完成：%d 个网段，共 %d 台设备"
                            % (len(self._order), total), PAL.ONLINE)
        self._render_groups()
        self._update_actions()

    def _scan_failed(self, exc):
        if not self.winfo_exists():
            return
        self._scanning = False
        self._stop_evt = None
        for group in self._groups.values():
            if group.get("pending"):
                group.update(pending=False, scanned=False, stopped=True)
        self._set_state("扫描失败：%s" % exc, PAL.DANGER)
        self._render_groups()
        self._update_actions()

    # ================================================================ 渲染
    def _render_groups(self):
        try:
            inner = self.scroll.inner
            if not inner.winfo_exists():
                return
        except tk.TclError:
            return
        for child in list(inner.winfo_children()):
            child.destroy()
        if not self._order:
            self._empty_card()
            return
        for cidr in self._order:
            self._group_card(self._groups.get(cidr) or {"cidr": cidr})

    def _empty_card(self):
        card = SectionCard(self.scroll.inner, "设备列表", family=self._family)
        card.pack(fill="x", padx=6, pady=(4, 6))
        tk.Label(card.body,
                 text="点击「开始扫描」扫描本机全部网段；也可以先在「网段」里取消不想扫描的网段。",
                 bg=PAL.CARD, fg=PAL.MUTED, font=(self._family, 9),
                 anchor="w", justify="left").pack(fill="x", padx=10, pady=10)

    def _group_card(self, group, _note=""):
        f = self._family
        cidr = group.get("cidr") or ""
        devices = list(group.get("devices") or [])
        title = "%s · %d 台设备" % (cidr, len(devices))
        card = SectionCard(self.scroll.inner, title, family=f)
        card.pack(fill="x", padx=6, pady=(4, 6))
        body = card.body
        tk.Label(body, text=ENV.describe_teachers(cidr, self._cache),
                 bg=PAL.CARD, fg=PAL.HEADER_DARK, font=(f, 9, "bold"),
                 anchor="w", justify="left").pack(fill="x", padx=10,
                                                   pady=(6, 3))
        error = group.get("error") or ""
        if error:
            tk.Label(body, text="扫描失败：%s" % error, bg=PAL.CARD,
                     fg=PAL.DANGER, font=(f, 8), anchor="w").pack(
                fill="x", padx=10, pady=(0, 2))
        if not devices:
            if group.get("pending"):
                text = "扫描中…"
            elif group.get("stopped"):
                text = "已停止扫描"
            elif group.get("scanned"):
                text = "该网段未发现设备"
            else:
                text = "尚未扫描"
            tk.Label(body, text=text, bg=PAL.CARD, fg=PAL.MUTED,
                     font=(f, 8), anchor="w").pack(fill="x", padx=10,
                                                   pady=(2, 8))
            return
        self._device_table(body, devices)

    def _device_table(self, parent, devices):
        f = self._family
        table = tk.Frame(parent, bg=PAL.CARD)
        table.pack(fill="x", padx=10, pady=(2, 10))
        for idx, (_key, _title, width) in enumerate(_COLUMNS):
            table.columnconfigure(idx, minsize=width,
                                  weight=1 if idx == len(_COLUMNS) - 1 else 0)
        for idx, (_key, title, _width) in enumerate(_COLUMNS):
            tk.Label(table, text=title, bg=PAL.PANEL_HEADER,
                     fg=PAL.HEADER_DARK, anchor="w", padx=8, pady=4,
                     font=(f, 8, "bold")).grid(row=0, column=idx,
                                               sticky="we")
        tk.Frame(table, bg=PAL.BORDER, height=1).grid(
            row=1, column=0, columnspan=len(_COLUMNS), sticky="we")
        for row_idx, rec in enumerate(devices, start=2):
            bg = PAL.CARD if row_idx % 2 == 0 else "#fbfdff"
            values = self._device_values(rec)
            for col_idx, (key, _title, _width) in enumerate(_COLUMNS):
                opts = {}
                if key == "detail":
                    opts["wraplength"] = 460
                tk.Label(table, text=values.get(key, "-"), bg=bg,
                         fg=PAL.MUTED if key == "detail" else PAL.TEXT,
                         anchor="w", justify="left", padx=8, pady=3,
                         font=(f, 8), **opts).grid(
                    row=row_idx, column=col_idx, sticky="we")

    @staticmethod
    def _device_values(rec):
        rtt = rec.get("rtt_ms")
        if rtt is None:
            rtt_text = "-"
        elif float(rtt) <= 0:
            rtt_text = "<1 ms"
        else:
            rtt_text = "%.1f ms" % float(rtt)
        detail = rec.get("detail") or ""
        if not detail:
            detail = "；".join(rec.get("evidence") or []) or "-"
        return {
            "label": rec.get("label") or rec.get("kind") or "未知",
            "ip": rec.get("ip") or "-",
            "mac": rec.get("mac") or "-",
            "rtt": rtt_text,
            "detail": detail,
        }

    # ================================================================ 退出
    def shutdown(self):
        if self._stop_evt is not None:
            self._stop_evt.set()
        self._scanning = False
        self._stop_evt = None


__all__ = ["DeviceListPage"]
