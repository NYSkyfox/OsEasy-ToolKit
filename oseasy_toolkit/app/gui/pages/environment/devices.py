# -*- coding: utf-8 -*-
"""环境 → 设备列表：按本机网段分组扫描设备，支持卡片/列表、快捷操作和详情栏。"""
from __future__ import annotations

import threading
import time
import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.pages.shared import auth_var as shared_auth
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import (
    SegmentedControl, ThemeButton, ThemeCheckbox, ThemeEntry,
    ThemeMultiSelect, ThemeSelect)
from oseasy_toolkit.app.gui.theme.panels import ScrollFrame, SectionCard
from oseasy_toolkit.features.discovery import arp as ARP
from oseasy_toolkit.features.environment import actions as ACT
from oseasy_toolkit.features.environment import devices as ENV
from oseasy_toolkit.features.home import status as HOME

#: 列表模式只保留 IP 与 MAC 两列
_COLUMNS = (("ip", "IP", 210), ("mac", "MAC", 280))
#: 卡片模式每行几台设备
_CARD_COLUMNS = 4
_SIDEBAR_W = 360
_REMOTE_POLL_MS = 500


class DeviceListPage(tk.Frame):
    """设备列表：默认卡片视图；点击设备后右侧显示详情、快捷操作和远程连接。"""

    def __init__(self, parent, host, app):
        tk.Frame.__init__(self, parent, bg=PAL.SURFACE)
        self.host = host
        self.app = app
        self._family = font_family(self) or "TkDefaultFont"
        self.v_subnets = tk.StringVar(master=self, value="")
        self.v_view = tk.StringVar(master=self, value="card")
        self.v_cmd = tk.StringVar(master=self, value="")
        self.v_auth = shared_auth(app)
        self._subnets = []
        self._order = []
        self._groups = {}
        self._cache = None
        self._scanning = False
        self._stop_evt = None
        self._selected_ip = ""
        self._selected_cidr = ""
        self._selected_rec = None
        self._local_info_cache = None
        self._local_mmpc_state = "probing"
        self._local_mmpc_reply = None
        self._local_mmpc_at = 0.0
        self._local_probe_busy = False
        self._action_busy = False
        self._action_stop = None
        self._action_text = ""
        self._action_color = PAL.MUTED
        self._lbl_action = None
        self._field_vars = {}
        self._cmd_job = None
        self._remote_job = None
        self._remote_sig = None
        self._build()
        self.v_subnets.trace_add("write", lambda *_a: self._update_actions())
        self.reload_subnets()
        self.reload_teachers()
        self._render_groups()
        self._render_sidebar()
        self._schedule_remote_poll()
        self._probe_local_mmpc()

    # ================================================================ 构建
    def _build(self):
        f = self._family
        self.content = tk.Frame(self, bg=PAL.SURFACE)
        self.content.pack(fill="both", expand=True, padx=4, pady=4)
        self.content.rowconfigure(0, weight=1)
        self.content.columnconfigure(0, weight=1)
        self.content.columnconfigure(1, weight=0, minsize=_SIDEBAR_W)
        left = tk.Frame(self.content, bg=PAL.SURFACE)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        card = SectionCard(left, "扫描范围", family=f)
        card.grid(row=0, column=0, sticky="we", pady=(0, 6))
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
            btns, "停止扫描", self.stop_scan, variant="secondary", state="disabled",
            family=f, padx=10, pady=4, hint_key="停止扫描")
        self.btn_stop.pack(side="left", padx=(6, 0))
        self.btn_reload = ThemeButton(
            btns, "刷新网段", self.reload_subnets, variant="secondary",
            family=f, padx=10, pady=4, hint_key="刷新网段")
        self.btn_reload.pack(side="left", padx=(6, 0))
        tk.Label(body, text="展示方式", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(f, 9)).grid(row=1, column=0, sticky="w",
                                   padx=(10, 6), pady=(2, 6))
        self.view_seg = SegmentedControl(
            body, self.v_view, [("card", "卡片"), ("list", "列表")],
            command=self._on_view_changed, bg=PAL.CARD, active_bg=PAL.CARD,
            active_fg=PAL.PRIMARY, fg=PAL.MUTED, border=PAL.BORDER,
            family=f)
        self.view_seg.hint_key = "展示方式"
        self.view_seg.grid(row=1, column=1, sticky="w", pady=(0, 4))
        self.lbl_teacher = tk.Label(
            body, text="", bg=PAL.CARD, fg=PAL.HEADER_DARK, font=(f, 9),
            anchor="w", justify="left")
        self.lbl_teacher.grid(row=2, column=0, columnspan=3, sticky="we",
                              padx=10, pady=(4, 2))
        self.lbl_state = tk.Label(
            body, text="", bg=PAL.CARD, fg=PAL.MUTED, font=(f, 8),
            anchor="w", justify="left")
        self.lbl_state.grid(row=3, column=0, columnspan=3, sticky="we",
                            padx=10, pady=(0, 8))

        self.scroll = ScrollFrame(left, bg=PAL.SURFACE)
        self.scroll.grid(row=1, column=0, sticky="nsew")
        side = tk.Frame(self.content, bg=PAL.SURFACE, width=_SIDEBAR_W)
        side.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        side.grid_propagate(False)
        self.side_card = SectionCard(side, "本机信息", family=f)
        self.side_card.pack(fill="both", expand=True)
        self.side_scroll = ScrollFrame(self.side_card.body, bg=PAL.CARD)
        self.side_scroll.pack(fill="both", expand=True)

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
        self._render_sidebar()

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

    def _on_view_changed(self):
        self._render_groups()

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
        self._selected_ip = ""
        self._selected_cidr = ""
        self._selected_rec = None
        self._set_state("正在扫描 %d 个网段…" % len(cidrs), PAL.WARN)
        self._render_groups()
        self._render_sidebar()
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
        if not self._alive():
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
        self._render_sidebar()
        self._update_actions()

    def _scan_failed(self, exc):
        if not self._alive():
            return
        self._scanning = False
        self._stop_evt = None
        for group in self._groups.values():
            if group.get("pending"):
                group.update(pending=False, scanned=False, stopped=True)
        self._set_state("扫描失败：%s" % exc, PAL.DANGER)
        self._render_groups()
        self._update_actions()

    # ================================================================ 设备选择
    def _bind_select(self, widget, cidr, rec):
        widget.bind("<Button-1>",
                    lambda _e, c=cidr, r=dict(rec): self._select_device(c, r))

    def _select_device(self, cidr, rec):
        self._selected_cidr = cidr
        self._selected_ip = str(rec.get("ip") or "")
        self._selected_rec = dict(rec)
        self._render_groups()
        self._render_sidebar()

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
            group = self._groups.get(cidr) or {"cidr": cidr}
            group = dict(group)
            group["devices"] = ENV.sort_devices(
                cidr, group.get("devices") or [], self._cache)
            self._group_card(group)

    def _empty_card(self):
        card = SectionCard(self.scroll.inner, "设备列表", family=self._family)
        card.pack(fill="x", padx=6, pady=(4, 6))
        tk.Label(card.body,
                 text="点击「开始扫描」扫描本机全部网段；也可以先在「网段」里取消不想扫描的网段。",
                 bg=PAL.CARD, fg=PAL.MUTED, font=(self._family, 9),
                 anchor="w", justify="left").pack(fill="x", padx=10, pady=10)

    def _group_card(self, group):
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
        if self.v_view.get() == "list":
            self._device_list(body, cidr, devices)
        else:
            self._device_cards(body, cidr, devices)

    def _device_list(self, parent, cidr, devices):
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
            selected = str(rec.get("ip") or "") == self._selected_ip
            bg = PAL.SELECT_BG if selected else (
                PAL.CARD if row_idx % 2 == 0 else "#fbfdff")
            fg = PAL.PRIMARY_PRESS if selected else PAL.TEXT
            for col_idx, (key, _title, _width) in enumerate(_COLUMNS):
                label = tk.Label(
                    table, text=rec.get(key) or "-", bg=bg,
                    fg=fg if key == "ip" else PAL.MUTED,
                    anchor="w", justify="left", padx=8, pady=4,
                    font=(f, 9, "bold" if selected and key == "ip" else "normal"))
                label.grid(row=row_idx, column=col_idx, sticky="we")
                self._bind_select(label, cidr, rec)

    def _device_cards(self, parent, cidr, devices):
        f = self._family
        grid = tk.Frame(parent, bg=PAL.CARD)
        grid.pack(fill="x", padx=10, pady=(2, 10))
        for idx in range(_CARD_COLUMNS):
            grid.columnconfigure(idx, weight=1, uniform="device-card")
        for idx, rec in enumerate(devices):
            selected = str(rec.get("ip") or "") == self._selected_ip
            bg = PAL.SELECT_BG if selected else PAL.CARD
            border = PAL.PRIMARY if selected else PAL.BORDER
            box = tk.Frame(grid, bg=bg, highlightthickness=1,
                           highlightbackground=border, bd=0)
            box.grid(row=idx // _CARD_COLUMNS, column=idx % _CARD_COLUMNS,
                     sticky="we", padx=(0, 6), pady=(0, 6))
            ip_label = tk.Label(
                box, text=rec.get("ip") or "-", bg=bg,
                fg=PAL.PRIMARY_PRESS if selected else PAL.TEXT,
                font=(f, 10, "bold"), anchor="w")
            ip_label.pack(fill="x", padx=10, pady=(7, 0))
            mac_label = tk.Label(
                box, text=rec.get("mac") or "-", bg=bg, fg=PAL.MUTED,
                font=(f, 8), anchor="w")
            mac_label.pack(fill="x", padx=10, pady=(0, 7))
            for widget in (box, ip_label, mac_label):
                self._bind_select(widget, cidr, rec)

    # ================================================================ 侧边栏
    def _alive(self):
        try:
            return bool(self.winfo_exists())
        except tk.TclError:
            return False

    def _local_info(self):
        if self._local_info_cache is not None:
            return self._local_info_cache
        info = HOME.cache_get("device", HOME.TTL_DISPLAY)
        if not info:
            try:
                info = HOME.device_of(ifaces=ARP.ifaces)
            except Exception:            # noqa: BLE001 - 读不到本机信息也要能显示占位
                info = {}
        self._local_info_cache = info or {}
        return self._local_info_cache

    def _local_role(self, info):
        ip = str(info.get("ip") or "")
        teacher = ENV.teacher_for_ip(ip, self._cache)
        if teacher:
            chans = teacher.get("channels") or []
            return "教师机" + ("（频道 %s）" % "、".join(
                str(one) for one in chans) if chans else "")
        mode = HOME.cache_get("mode", HOME.TTL_DISPLAY) or {}
        role = str(mode.get("role") or "")
        return role or "本机"

    def _is_local_teacher(self, ip):
        if ENV.teacher_for_ip(ip, self._cache):
            return True
        mode = HOME.cache_get("mode", HOME.TTL_DISPLAY) or {}
        return str(mode.get("role") or "") == "教师端"

    def _is_teacher(self, ip, local=False):
        if ENV.teacher_for_ip(ip, self._cache):
            return True
        return bool(local and self._is_local_teacher(ip))

    def _active_device(self):
        """当前侧栏对象：选中设备，或未选中时的本机。"""
        if self._selected_rec:
            return self._selected_cidr, dict(self._selected_rec), False
        info = self._local_info()
        ip = str(info.get("ip") or "127.0.0.1")
        reply = self._local_mmpc_reply if self._local_mmpc_state == "done" else None
        return "", {"ip": ip, "mac": info.get("mac") or "-",
                     "mmpc": reply, "local": True}, True

    @staticmethod
    def _mmpc_reachable(rec, local=False, state="done"):
        if local and state != "done":
            return False
        return rec.get("mmpc") is not None

    def _probe_local_mmpc(self):
        if self._local_probe_busy:
            return
        info = self._local_info()
        host = str(info.get("ip") or "127.0.0.1")
        self._local_probe_busy = True

        def done(reply):
            self._local_probe_busy = False
            self._local_mmpc_state = "done"
            self._local_mmpc_reply = reply
            self._local_mmpc_at = time.time()
            if self._alive() and not self._selected_rec:
                self._render_sidebar()

        self.app.bg.submit(lambda: ACT.probe_local(host),
                           on_done=done,
                           on_error=lambda _exc: done(None))

    def _sidebar_rows(self, body, rows, start=0):
        f = self._family
        for offset, item in enumerate(rows):
            label, value = item[0], item[1]
            fg = item[2] if len(item) > 2 else PAL.TEXT
            row = start + offset
            tk.Label(body, text=label, bg=PAL.CARD, fg=PAL.MUTED,
                     font=(f, 8), anchor="nw").grid(
                row=row, column=0, sticky="nw", padx=(12, 8), pady=4)
            tk.Label(body, text=value, bg=PAL.CARD, fg=fg,
                     font=(f, 9, "bold"), anchor="w", justify="left",
                     wraplength=220).grid(row=row, column=1, sticky="w",
                                          padx=(0, 8), pady=4)
        return start + len(rows)

    def _sidebar_note(self, body, text, start=0, color=PAL.MUTED):
        tk.Label(body, text=text, bg=PAL.CARD, fg=color,
                 font=(self._family, 8), anchor="w", justify="left",
                 wraplength=320).grid(row=start, column=0, columnspan=2,
                                       sticky="we", padx=12, pady=(6, 6))
        return start + 1

    def _sidebar_separator(self, body, row):
        tk.Frame(body, bg=PAL.BORDER, height=1).grid(
            row=row, column=0, columnspan=2, sticky="we", padx=12,
            pady=(8, 4))
        return row + 1

    def _sidebar_title(self, body, row, text):
        tk.Label(body, text=text, bg=PAL.CARD, fg=PAL.HEADER_DARK,
                 font=(self._family, 9, "bold"), anchor="w").grid(
            row=row, column=0, columnspan=2, sticky="we", padx=12,
            pady=(2, 2))
        return row + 1

    def _sidebar_quick(self, body, row, _ip, teacher=False, reachable=False):
        row = self._sidebar_separator(body, row)
        row = self._sidebar_title(body, row, "快捷操作")
        self.chk_auth = ThemeCheckbox(
            body, "已获授权", variable=self.v_auth, bg=PAL.CARD,
            fg=PAL.TEXT, box_bg=PAL.CARD, border=PAL.BORDER_STRONG,
            accent=PAL.ACCENT, family=self._family, hint_key="已获授权")
        self.chk_auth.grid(row=row, column=0, columnspan=2, sticky="w",
                           padx=(12, 8), pady=(2, 4))
        row += 1
        box = tk.Frame(body, bg=PAL.CARD)
        box.grid(row=row, column=0, columnspan=2, sticky="we", padx=12,
                 pady=(2, 4))
        box.columnconfigure(0, weight=1)
        box.columnconfigure(1, weight=1)
        actions = ACT.teacher_actions() if teacher else ACT.quick_actions()
        for idx, (key, label) in enumerate(actions):
            enabled = not self._action_busy
            if teacher:
                if key == "exit-teacher":
                    enabled = enabled and reachable
            else:
                enabled = enabled and reachable
            btn = ThemeButton(
                box, label, command=lambda k=key: self._run_quick(k),
                variant="secondary", family=self._family, padx=8, pady=4,
                state="normal" if enabled else "disabled",
                hint_key=label)
            btn.grid(row=idx // 2, column=idx % 2, sticky="we",
                     padx=(0, 4) if idx % 2 == 0 else (4, 0), pady=2)
        row += 1
        if teacher:
            note = ("教师机快捷操作：崩溃连接走崩溃教师端逻辑；"
                    "关闭教师端需 MMPC 运行，未启动时置灰。")
        else:
            note = "快捷操作均为 9030 报文；高危操作需勾选「已获授权」并确认。"
            if not reachable:
                note = "MMPC 服务未运行，学生端快捷操作已置灰。"
        row = self._sidebar_note(body, note, row)
        return row

    def _ensure_field_vars(self, cmd):
        out = {}
        for field in cmd.get("fields") or []:
            key = (cmd["type"], field["name"])
            var = self._field_vars.get(key)
            if var is None:
                if (field.get("type") or "str") == "bool":
                    var = tk.BooleanVar(master=self, value=bool(field.get("default")))
                else:
                    default = field.get("default")
                    value = "" if default is None else str(default)
                    var = tk.StringVar(master=self, value=value)
                self._field_vars[key] = var
            out[field["name"]] = var
        return out

    def _on_cmd_changed(self, _event=None):
        if self._cmd_job is not None:
            try:
                self.after_cancel(self._cmd_job)
            except tk.TclError:
                pass
        self._cmd_job = self.after_idle(self._cmd_changed_idle)

    def _cmd_changed_idle(self):
        self._cmd_job = None
        if self._alive():
            self._render_sidebar()

    def _sidebar_custom(self, body, row, _ip, reachable=False):
        f = self._family
        row = self._sidebar_separator(body, row)
        row = self._sidebar_title(body, row, "自定义 9030 报文")
        types = ACT.command_types()
        if self.v_cmd.get() not in types:
            self.v_cmd.set(types[0])
        tk.Label(body, text="命令", bg=PAL.CARD, fg=PAL.MUTED,
                 font=(f, 8), anchor="w").grid(
            row=row, column=0, sticky="w", padx=(12, 8), pady=3)
        self.cmd_select = ThemeSelect(
            body, textvariable=self.v_cmd, values=types, width=22,
            family=f, bg=PAL.CARD, hint_key="自定义命令")
        self.cmd_select.grid(row=row, column=1, sticky="we", padx=(0, 10),
                            pady=3)
        self.cmd_select.bind("<<ComboboxSelected>>", self._on_cmd_changed)
        row += 1
        cmd = ACT.get_command(self.v_cmd.get())
        if cmd is None:
            return row
        desc = cmd.get("desc") or ""
        if desc:
            row = self._sidebar_note(body, desc, row)
        fields = cmd.get("fields") or []
        vars_ = self._ensure_field_vars(cmd)
        for field in fields:
            name = field["name"]
            kind = field.get("type") or "str"
            label = name + ("*" if field.get("required") else "")
            tk.Label(body, text=label, bg=PAL.CARD, fg=PAL.MUTED,
                     font=(f, 8), anchor="w").grid(
                row=row, column=0, sticky="w", padx=(12, 8), pady=2)
            var = vars_[name]
            if kind == "bool":
                widget = ThemeCheckbox(
                    body, "", variable=var, bg=PAL.CARD, fg=PAL.TEXT,
                    box_bg=PAL.CARD, border=PAL.BORDER_STRONG,
                    accent=PAL.ACCENT, family=f, hint_key=name)
            elif kind == "choice":
                widget = ThemeSelect(
                    body, textvariable=var, values=list(field.get("choices") or []),
                    width=10, family=f, bg=PAL.CARD, hint_key=name)
            else:
                widget = ThemeEntry(
                    body, textvariable=var, width=24, family=f,
                    hint_key=name)
            widget.grid(row=row, column=1, sticky="we", padx=(0, 10),
                        pady=2)
            row += 1
        if not fields:
            row = self._sidebar_note(body, "该命令无参数，直接发送。", row)
        self.btn_custom = ThemeButton(
            body, "发送自定义报文", self._send_custom, variant="primary",
            bold=True, family=f, padx=10, pady=4,
            state="normal" if (not self._action_busy and reachable) else "disabled",
            hint_key="发送自定义报文")
        self.btn_custom.grid(row=row, column=0, columnspan=2, sticky="we",
                             padx=12, pady=(4, 4))
        if not reachable:
            row = self._sidebar_note(
                body, "MMPC 服务未运行，自定义 9030 报文不可发送。", row + 1,
                PAL.WARN)
            return row
        return row + 1

    def _remote_view_for(self, ip):
        remote = self.app.built_page("remote")
        if remote is None:
            return None
        panel = getattr(remote, "agent_panel", None)
        if panel is None:
            return None
        target = str(ip or "").strip()
        for view in getattr(panel, "_targets", None) or []:
            if str(getattr(view, "host", "") or "").strip() == target:
                return view
        return None

    def _remote_state(self, view):
        if view is None:
            return ("未连接", PAL.MUTED)
        return (str(getattr(view, "state_text", "") or "未连接"),
                str(getattr(view, "state_colour", "") or PAL.TEXT))

    def _remote_signature(self):
        _cidr, rec, _local = self._active_device()
        ip = str(rec.get("ip") or "")
        view = self._remote_view_for(ip)
        if view is None:
            return ("none", None)
        return (str(getattr(view, "host", "") or ""),
                str(getattr(view, "state", "") or ""),
                bool(getattr(view, "online", False)),
                bool(getattr(view, "busy", False)),
                str(getattr(view, "state_text", "") or ""))

    def _schedule_remote_poll(self):
        if self._remote_job is None:
            try:
                self._remote_job = self.after(_REMOTE_POLL_MS, self._poll_remote)
            except tk.TclError:
                self._remote_job = None

    def _poll_remote(self):
        self._remote_job = None
        if not self._alive():
            return
        try:
            mapped = self.winfo_ismapped()
            if mapped and self._remote_signature() != self._remote_sig:
                self._render_sidebar()
            if (mapped and not self._selected_rec
                    and not self._local_probe_busy
                    and time.time() - self._local_mmpc_at > 5.0):
                self._probe_local_mmpc()
        except tk.TclError:
            pass
        self._schedule_remote_poll()

    def _sidebar_remote(self, body, row, ip, reachable=False):
        row = self._sidebar_separator(body, row)
        row = self._sidebar_title(body, row, "远程连接")
        view = self._remote_view_for(ip)
        status, color = self._remote_state(view)
        row = self._sidebar_rows(body, [("状态", status, color)], row)
        label = "查看远程控制" if (view is not None and
                                    (getattr(view, "online", False) or
                                     getattr(view, "busy", False))) else "远程连接"
        live = bool(view is not None and (getattr(view, "online", False) or
                                           getattr(view, "busy", False)))
        btn = ThemeButton(
            body, label, self._remote_connect, variant="secondary",
            family=self._family, padx=10, pady=4, hint_key="远程连接",
            state="normal" if (live or reachable) else "disabled")
        btn.grid(row=row, column=0, columnspan=2, sticky="we", padx=12,
                 pady=(2, 2))
        row += 1
        row = self._sidebar_note(
            body, "与远程控制页共用目标与连接状态；投放 Agent 需勾选「已获授权」。",
            row)
        return row

    def _render_sidebar(self):
        body = self.side_scroll.inner
        for child in list(body.winfo_children()):
            child.destroy()
        body.columnconfigure(1, weight=1)
        row = 0
        cidr, rec, local = self._active_device()
        ip = str(rec.get("ip") or "-")
        teacher = self._is_teacher(ip, local)
        mmpc = rec.get("mmpc")
        reachable = self._mmpc_reachable(rec, local, self._local_mmpc_state)
        if self._selected_rec:
            self.side_card.title_label.config(text="设备详情")
            teacher_item = ENV.teacher_for_ip(ip, self._cache)
            if teacher_item:
                chans = teacher_item.get("channels") or []
                role = "教师机" + ("（频道 %s）" % "、".join(
                    str(one) for one in chans) if chans else "")
            else:
                role = "终端设备"
            rows = [("IP", ip), ("MAC", rec.get("mac") or "-"),
                    ("所属网段", cidr or "-"), ("角色", role)]
        else:
            self.side_card.title_label.config(text="本机信息")
            info = self._local_info()
            cpu = str(info.get("cpu") or "-")
            cores = info.get("cores")
            if cores:
                cpu = "%s（%s 核）" % (cpu, cores)
            rows = [
                ("计算机名", info.get("host") or "-"),
                ("当前用户", info.get("user") or "-"),
                ("系统", info.get("system") or "-"),
                ("架构", info.get("arch") or "-"),
                ("处理器", cpu),
                ("内存", info.get("mem") or "-"),
                ("Python", info.get("python") or "-"),
                ("本机 IP", ip),
                ("网卡 MAC", rec.get("mac") or "-"),
                ("权限", info.get("priv") or "-"),
                ("角色", self._local_role(info)),
            ]
        row = self._sidebar_rows(body, rows, row)
        row = self._sidebar_separator(body, row)
        if local and self._local_mmpc_state != "done":
            status_rows = [("9030 端口", "探测中…", PAL.WARN),
                           ("MMPC 服务", "检测中…", PAL.WARN)]
            note = "正在探测本机 MMPC 服务…"
        else:
            status_rows = [
                ("9030 端口", "可达" if reachable else "不可达",
                 PAL.ONLINE if reachable else PAL.DANGER),
                ("MMPC 服务", "运行中" if reachable else "未启动",
                 PAL.ONLINE if reachable else PAL.DANGER),
            ]
            if reachable:
                note = "9030 端口有应答：%s" % (mmpc or "（空响应）")
            else:
                note = "9030 端口未监听，判定 MMPC 服务未启动。"
        row = self._sidebar_rows(body, status_rows, row)
        row = self._sidebar_note(body, note, row)
        if local or teacher or reachable:
            row = self._sidebar_quick(body, row, ip, teacher, reachable)
            row = self._sidebar_custom(body, row, ip, reachable)
            row = self._sidebar_remote(body, row, ip, reachable)
        else:
            row = self._sidebar_note(
                body, "MMPC 服务未启动：快捷操作与远程连接不可用。",
                row, PAL.WARN)
        self._lbl_action = tk.Label(
            body, text=self._action_text, bg=PAL.CARD, fg=self._action_color,
            font=(self._family, 8), anchor="w", justify="left",
            wraplength=320)
        self._lbl_action.grid(row=row, column=0, columnspan=2, sticky="we",
                              padx=12, pady=(6, 10))
        self._remote_sig = self._remote_signature()

    # ================================================================ 快捷动作
    def _guard_action(self, risk):
        if risk in ("高", "极高") and not self.v_auth.get():
            self._set_action_status("高危操作需先勾选「已获授权」", PAL.DANGER)
            return False
        return True

    def _set_action_status(self, text, color=PAL.MUTED):
        self._action_text = text or ""
        self._action_color = color
        lbl = self._lbl_action
        if lbl is not None:
            try:
                lbl.config(text=self._action_text, fg=self._action_color)
            except tk.TclError:
                pass

    def _run_quick(self, key):
        if self._action_busy:
            return
        _cidr, rec, local = self._active_device()
        ip = str(rec.get("ip") or "")
        if not ip:
            return
        reachable = self._mmpc_reachable(rec, local, self._local_mmpc_state)
        if key == "crash-teacher":
            self._run_crash(ip)
            return
        if key == "exit-teacher":
            if not reachable:
                self._set_action_status("MMPC 服务未启动，无法关闭教师端", PAL.DANGER)
                return
            self._run_exit_teacher(ip)
            return
        if not reachable:
            self._set_action_status("MMPC 服务未启动，无法执行快捷操作", PAL.DANGER)
            return
        preset = ACT.quick_preset(key)
        if preset is None:
            return
        if not self._guard_action(preset.get("risk")):
            return
        if preset.get("confirm") and not self.app.confirm(preset["confirm"]):
            return
        self._action_busy = True
        self._action_stop = threading.Event()
        self._set_action_status("正在执行：%s…" % preset["name"], PAL.WARN)
        self._render_sidebar()

        def on_step(idx, step, res):
            self.app.bg.post(lambda i=idx, s=dict(step), r=dict(res):
                             self._quick_step(preset, i, s, r))

        self.app.bg.submit(
            lambda: ACT.run_quick(ip, key, stop_event=self._action_stop,
                                  on_step=on_step),
            on_done=lambda out: self._quick_done(preset, out),
            on_error=lambda exc: self.app.bg.post(
                lambda: self._quick_error(exc)))

    def _run_crash(self, ip):
        if self._action_busy or not ip:
            return
        if not self._guard_action("高"):
            return
        if not self.app.confirm(
                "将向 %s:9003 连续发送崩溃载荷。\n\n"
                "判定成功意味着教师端进程已无响应，通常需要重启教师端。\n"
                "请确认目标是你自有或已获授权的设备。\n\n确定开始？" % ip):
            return
        self._action_busy = True
        self._action_stop = None
        self._set_action_status("崩溃连接：准备发送…", PAL.WARN)
        self._render_sidebar()

        def on_event(kind, data):
            self.app.bg.post(lambda k=kind, d=dict(data): self._crash_event(k, d))

        self.app.bg.submit(
            lambda: ACT.run_crash_teacher(ip, on_event=on_event, auto_source=True),
            on_done=lambda stats: self._crash_done(stats),
            on_error=lambda exc: self.app.bg.post(
                lambda: self._crash_error(exc)))

    def _crash_event(self, kind, data):
        if not self._alive():
            return
        if kind == "log":
            text = str((data or ("", ""))[0])
            if "临时地址" in text or "目标 " in text:
                self._set_action_status("崩溃连接：%s" % text[:80], PAL.WARN)
        elif kind == "round":
            self._set_action_status(
                "崩溃连接：第 %s 轮" % (data or {}).get("index", "?"), PAL.WARN)
        elif kind == "verdict":
            state = (data or {}).get("state")
            color = PAL.ONLINE if state == "crashed" else PAL.WARN
            if state == "error":
                color = PAL.DANGER
            self._set_action_status(
                "崩溃判定：%s" % ((data or {}).get("text") or ""), color)

    def _crash_done(self, stats):
        if not self._alive():
            return
        self._action_busy = False
        self._action_stop = None
        verdict = str((stats or {}).get("verdict") or "unknown")
        color = PAL.ONLINE if verdict == "crashed" else PAL.WARN
        self._set_action_status("崩溃连接结束：%s" % verdict, color)
        self._render_sidebar()

    def _crash_error(self, exc):
        if not self._alive():
            return
        self._action_busy = False
        self._action_stop = None
        self._set_action_status("崩溃连接失败：%s" % exc, PAL.DANGER)
        self._render_sidebar()

    def _run_exit_teacher(self, ip):
        if self._action_busy:
            return
        if not self._guard_action("高"):
            return
        if not self.app.confirm(
                "将向 %s:9030 发送 killallproc 报文（kill3.bat 以 SYSTEM 执行 "
                "taskkill /F /IM Teacher.exe）。\n\n"
                "Teacher.exe 会被强制结束，学生端会掉线；请确认目标是你自有或已获授权的设备。\n\n"
                "确定继续？" % ip):
            return
        self._action_busy = True
        self._action_stop = None
        self._set_action_status("正在发送关闭教师端指令…", PAL.WARN)
        self._render_sidebar()

        def done(pair):
            if not self._alive():
                return
            self._action_busy = False
            self._action_stop = None
            res, note = pair
            if note:
                self._set_action_status("关闭教师端失败：%s" % note, PAL.DANGER)
            elif res.get("error"):
                self._set_action_status("关闭教师端失败：%s" % res["error"], PAL.DANGER)
            else:
                self._set_action_status("关闭教师端指令已发送（Teacher.exe 应已被 SYSTEM 结束）",
                                        PAL.ONLINE)
            self._render_sidebar()

        self.app.bg.submit(lambda: ACT.close_teacher(ip), on_done=done,
                           on_error=lambda exc: self.app.bg.post(
                               lambda: self._quick_error(exc)))

    def _quick_step(self, preset, idx, step, res):
        if not self._alive():
            return
        total = len(preset.get("steps") or [])
        text = "执行中：%s [%d/%d] %s" % (
            preset["name"], idx + 1, total, step.get("type", "?"))
        if res.get("error"):
            text += " 失败"
        self._set_action_status(text, PAL.WARN)

    def _quick_done(self, preset, out):
        if not self._alive():
            return
        self._action_busy = False
        self._action_stop = None
        errors = [res.get("error") for _step, res in out or []
                  if res.get("error")]
        if errors:
            self._set_action_status("失败：%s" % errors[0], PAL.DANGER)
        else:
            self._set_action_status("完成：%s（%d 条报文）"
                                    % (preset["name"], len(out or [])), PAL.ONLINE)
        self._render_sidebar()

    def _quick_error(self, exc):
        if not self._alive():
            return
        self._action_busy = False
        self._action_stop = None
        self._set_action_status("快捷操作失败：%s" % exc, PAL.DANGER)
        self._render_sidebar()

    def _send_custom(self):
        if self._action_busy:
            return
        _cidr, rec, local = self._active_device()
        if not self._mmpc_reachable(rec, local, self._local_mmpc_state):
            self._set_action_status("MMPC 服务未启动，无法发送 9030 报文", PAL.DANGER)
            return
        cmd = ACT.get_command(self.v_cmd.get())
        if cmd is None:
            self._set_action_status("请先选择 9030 报文", PAL.DANGER)
            return
        if not self._guard_action(cmd.get("risk")):
            return
        vars_ = self._ensure_field_vars(cmd)
        values = dict((field["name"], vars_[field["name"]].get())
                      for field in cmd.get("fields") or [])
        ip = str(rec.get("ip") or "")
        if not ip:
            return
        self._action_busy = True
        self._action_stop = threading.Event()
        self._set_action_status("正在发送：%s…" % cmd["type"], PAL.WARN)
        self._render_sidebar()
        label = cmd["type"]

        def done(res):
            if not self._alive():
                return
            self._action_busy = False
            self._action_stop = None
            if res.get("error"):
                self._set_action_status("失败：%s" % res["error"], PAL.DANGER)
            else:
                replies = res.get("replies") or []
                if replies:
                    text = "%s 回复：%s" % (label, replies[0].get("text") or "")
                else:
                    text = "已发送：%s" % label
                self._set_action_status(text, PAL.ONLINE)
            self._render_sidebar()

        self.app.bg.submit(lambda: ACT.send_custom(ip, label, values),
                           on_done=done,
                           on_error=lambda exc: self.app.bg.post(
                               lambda: self._custom_error(exc)))

    def _custom_error(self, exc):
        if not self._alive():
            return
        self._action_busy = False
        self._action_stop = None
        self._set_action_status("发送失败：%s" % exc, PAL.DANGER)
        self._render_sidebar()

    # ================================================================ 远程连接
    def _remote_connect(self):
        _cidr, rec, local = self._active_device()
        ip = str(rec.get("ip") or "")
        if not ip:
            return
        if not self._mmpc_reachable(rec, local, self._local_mmpc_state):
            view = self._remote_view_for(ip)
            live = bool(view is not None and (getattr(view, "online", False) or
                                               getattr(view, "busy", False)))
            if not live:
                self._set_action_status("MMPC 服务未启动，无法远程连接", PAL.DANGER)
                return
        try:
            remote = self.app.materialize("remote")
        except Exception as exc:            # noqa: BLE001 - 建页失败不应卡住环境页
            self._set_action_status("打开远程控制失败：%s" % exc, PAL.DANGER)
            return
        panel = getattr(remote, "agent_panel", None)
        if panel is None:
            return
        view = self._remote_view_for(ip)
        if view is not None and (getattr(view, "online", False) or
                                 getattr(view, "busy", False)):
            iid = getattr(view, "iid", "")
            if iid and hasattr(panel, "_select_target"):
                panel._select_target(iid)
            self.app.nb.select(remote)
            return
        panel.v_ahost.set(ip)
        if not panel.v_auth.get():
            self._set_action_status("远程连接需先勾选「已获授权」", PAL.DANGER)
            self.app.nb.select(remote)
            return
        panel.deploy()
        self.app.nb.select(remote)

    # ================================================================ 退出
    def shutdown(self):
        if self._stop_evt is not None:
            self._stop_evt.set()
        if self._action_stop is not None:
            self._action_stop.set()
        for attr in ("_remote_job", "_cmd_job"):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        self._scanning = False
        self._stop_evt = None
        self._action_busy = False
        self._action_stop = None


__all__ = ["DeviceListPage"]
