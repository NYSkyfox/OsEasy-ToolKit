# -*- coding: utf-8 -*-
"""伪学生端页：按本机频道建议教师机，连接后扮演学生机（自绘主题版）。

布局对齐官方 StudentMainDlg 功能并复用伪教师端同一套 theme 控件：
  * 顶部深蓝标题栏：连接/断开与状态；
  * 左列：连接教师机、本机身份（含学号/姓名/签到/红花）、高级设置；
  * 中列：学生端功能按钮（收发消息/电子举手/电子白板/提交作业/打开接收作业/
    打开接收目录/奖励排行榜/屏幕录制/访问因特网/签到应答/设置/关于）与消息提示；
  * 右列：上部策略（已收命令计数 + 最近策略预览），下部日志（保存/清空）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import webbrowser
import tkinter as tk
from tkinter import filedialog

from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.preferences import timing
from oseasy_toolkit.features.proto9003 import student as S
from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.widgets import font_family, save_text_dialog
from oseasy_toolkit.app.gui.dialog.student_dialogs import (
    StudentAboutDialog, StudentChatDialog, StudentRankingDialog,
    StudentRecordDialog, StudentSettingsDialog, StudentSubmitDialog,
    StudentWhiteboardDialog)
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import (
    ThemeButton, ThemeCheckbox, ThemeEntry, ThemeSelect)
from oseasy_toolkit.app.gui.theme.header import HeaderBar
from oseasy_toolkit.app.gui.theme.panels import SectionCard, ThemeText, ThemedLog
from oseasy_toolkit.app.gui.theme.scroll import SlimScrollbar
from oseasy_toolkit.app.gui.theme.table import DataTable
from oseasy_toolkit.app.gui.theme.tiles import IconTile

#: 9003 教师端默认端口（在高级设置里修改）
TEACHER_PORT = 9003


def _num(var, cast, default, name):
    """安全解析数字输入：空串取默认值，非法输入抛 ValueError（带中文说明）。"""
    raw = (var.get() or "").strip()
    if not raw:
        return default
    try:
        return cast(raw)
    except (TypeError, ValueError):
        raise ValueError("%s 需要%s，当前是 %r" % (
            name, "整数" if cast is int else "数字", raw))


def _normalize_ip(text, what="教师机地址"):
    """校验 IPv4（端口单独填写，不再拼在地址里）。"""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("%s为空" % what)
    if ":" in raw:
        raise ValueError("%s请填写 IPv4；端口请在「教师机端口」中修改" % what)
    parts = raw.split(".")
    if len(parts) != 4 or any(not one.isdigit() or not 0 <= int(one) <= 255
                              for one in parts):
        raise ValueError("%s不是合法的 IPv4：%r" % (what, raw))
    return raw


def _normalize_server(text, port=TEACHER_PORT):
    """把 IPv4 + 端口规范成 StudentOptions 需要的 host:port。"""
    host = _normalize_ip(text)
    try:
        port = int(port)
    except (TypeError, ValueError):
        raise ValueError("教师机端口需要 1–65535 的整数")
    if not 1 <= port <= 65535:
        raise ValueError("教师机端口需要 1–65535 的整数")
    return "%s:%d" % (host, port)


def _teacher_display(item):
    """下拉条目文字：频道 x · 教师机IP x。"""
    chans = "/".join(str(one) for one in (item.get("channels") or []))
    return "频道 %s · 教师机IP %s" % (chans or "未知", item.get("ip") or "")


class StudentTab(tk.Frame):
    def __init__(self, parent, app):
        tk.Frame.__init__(self, parent, bg=PAL.SURFACE)
        self.app = app
        self._family = font_family(self) or "TkDefaultFont"
        self.client = None
        self.receiver = None
        self.ft_control = None
        self._connecting = False
        self._refresh_pending = False
        self._suggested_ip = ""
        self._auto_info = {}
        self._teacher_entries = []
        self._teacher_displays = []
        self._teacher_map = {}
        self._teacher_user_selected = False
        self._connected_host = ""
        self._rx_port = 9100
        self._closing = False
        self.chat_history = []
        self.hint_history = []
        self.unread = 0
        self.last_received = ""
        self.last_submit_path = ""
        self.submit_status = ""
        self.profile = {}
        self.chat_dialog = None
        self.whiteboard_dialog = None
        self.ranking_dialog = None
        self.submit_dialog = None
        self.record_dialog = None
        self.settings_dialog = None
        self.about_dialog = None
        self._build()
        self.refresh_auto()

    # ================================================================ 构建
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._build_header()
        body = tk.Frame(self, bg=PAL.SURFACE)
        body.grid(row=1, column=0, sticky="nsew", padx=8, pady=(4, 8))
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=0)
        body.columnconfigure(1, weight=0)
        body.columnconfigure(2, weight=1)
        self._build_left(body)
        self._build_middle(body)
        self._build_right(body)

    def _build_header(self):
        f = self._family
        h = HeaderBar(self, "伪学生端", "Os-Easy 9003 学生端 · 课堂客户端",
                      height=44, family=f)
        h.grid(row=0, column=0, sticky="we")
        self.lbl_state = tk.Label(h, text="● 未连接", bg=PAL.HEADER_BG,
                                  fg=PAL.HEADER_STATE, font=(f, 9))
        h.add_right(self.lbl_state, padx=(6, 12))
        self.btn_disconnect = ThemeButton(
            h, "断开", self.disconnect, variant="header", width=5,
            state="disabled", family=f, pady=4)
        h.add_right(self.btn_disconnect, padx=2, pady=7)
        self.btn_connect = ThemeButton(
            h, "连接", self.connect, variant="primary", bold=True,
            width=5, family=f, pady=4)
        h.add_right(self.btn_connect, padx=2, pady=7)
        h.add_right(ThemeButton(h, "设置", self.open_settings, variant="header",
                                width=4, family=f, pady=4), padx=2, pady=7)

    def _build_left(self, body):
        f = self._family
        # 本机身份参数由系统自动提供，不在主界面要求手填；保留变量供测试/截图注入。
        self.v_pc = tk.StringVar(value=P.local_hostname())
        self.v_user = tk.StringVar(value=P.local_user())
        self.v_ip = tk.StringVar(value=P.local_ip())
        self.v_mac = tk.StringVar(value=P.local_mac())
        self.v_seat = tk.StringVar(value="10")
        self.v_jpeg = tk.StringVar(value="")
        self.v_use_jpeg = tk.BooleanVar(value=False)
        self.v_rxdir = tk.StringVar(value=os.path.abspath("received"))
        self.v_exec = tk.BooleanVar(value=False)
        self.v_manual = tk.BooleanVar(value=False)
        self.v_manual_target = tk.StringVar(value="")
        self.v_adv = tk.BooleanVar(value=False)
        self.v_teacher = tk.StringVar(value="")
        self.v_port = tk.StringVar(value=str(TEACHER_PORT))

        left = tk.Frame(body, bg=PAL.SURFACE)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 8))
        left.columnconfigure(0, weight=1)

        # ---- 连接教师机（自动读取缓存） ----
        conn = SectionCard(left, "连接教师机", family=f)
        conn.grid(row=0, column=0, sticky="we")
        cb = conn.body
        cb.columnconfigure(1, weight=1)
        tk.Label(cb, text="本机频道", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(f, 9)).grid(row=0, column=0, sticky="w",
                                   padx=(10, 6), pady=(6, 2))
        self.lbl_channel = tk.Label(cb, text="-", bg=PAL.CARD,
                                    fg=PAL.HEADER_DARK, font=(f, 9, "bold"))
        self.lbl_channel.grid(row=0, column=1, sticky="w", pady=(6, 2))
        self.lbl_suggest = tk.Label(cb, text="建议的教师机：未发现", bg=PAL.CARD,
                                    fg=PAL.WARN, font=(f, 9), anchor="w")
        self.lbl_suggest.grid(row=1, column=0, columnspan=2, sticky="w",
                              padx=10, pady=(0, 4))
        tk.Label(cb, text="教师机", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(f, 9)).grid(row=2, column=0, sticky="w",
                                   padx=(10, 6), pady=2)
        self.cbo_teacher = ThemeSelect(
            cb, textvariable=self.v_teacher, state="readonly", width=25,
            family=f, bg=PAL.CARD, hint_key="教师机")
        self.cbo_teacher.grid(row=2, column=1, sticky="we", padx=(0, 10), pady=2)
        self.cbo_teacher.bind("<<ComboboxSelected>>", self._on_teacher_selected)
        tk.Label(cb, text="下拉列表来自启动扫描结果；默认选中当前频道的教师机，"
                        "可在高级设置中改端口或手动指定。", bg=PAL.CARD,
                 fg=PAL.MUTED, font=(f, 8), wraplength=290, justify="left",
                 anchor="w").grid(row=3, column=0, columnspan=2, sticky="w",
                                   padx=10, pady=(2, 8))

        # ---- 本机身份（只读） ----
        ident = SectionCard(left, "本机身份", family=f)
        ident.grid(row=1, column=0, sticky="we", pady=(8, 0))
        ib = ident.body
        ib.columnconfigure(1, weight=1)
        rows = (("机器名", self.v_pc), ("用户", self.v_user),
                ("IP", self.v_ip), ("MAC", self.v_mac), ("座位", self.v_seat))
        for idx, (title, var) in enumerate(rows):
            tk.Label(ib, text=title, bg=PAL.CARD, fg=PAL.MUTED,
                     font=(f, 9)).grid(row=idx, column=0, sticky="w",
                                       padx=(10, 6), pady=1)
            tk.Label(ib, textvariable=var, bg=PAL.CARD, fg=PAL.TEXT,
                     font=(f, 9)).grid(row=idx, column=1, sticky="w", pady=1)
        self.lbl_name = tk.Label(ib, text="姓名：-", bg=PAL.CARD, fg=PAL.TEXT,
                                 font=(f, 9))
        self.lbl_name.grid(row=5, column=0, columnspan=2, sticky="w",
                           padx=10, pady=(4, 1))
        self.lbl_signin = tk.Label(ib, text="签到：未签到", bg=PAL.CARD,
                                   fg=PAL.WARN, font=(f, 9))
        self.lbl_signin.grid(row=6, column=0, sticky="w", padx=10, pady=1)
        self.lbl_flower = tk.Label(ib, text="红花：0（累计 0）", bg=PAL.CARD,
                                   fg=PAL.WARN, font=(f, 9))
        self.lbl_flower.grid(row=6, column=1, sticky="w", pady=1)
        tk.Label(ib, text="自动读取本机系统信息，无需手动填写。", bg=PAL.CARD,
                 fg=PAL.MUTED, font=(f, 8)).grid(row=7, column=0, columnspan=2,
                                                 sticky="w", padx=10,
                                                 pady=(2, 6))

        # ---- 高级设置（默认收起） ----
        self.chk_adv = ThemeCheckbox(left, "高级设置", variable=self.v_adv,
                                     command=self._sync_adv, bg=PAL.SURFACE,
                                     family=f)
        self.chk_adv.grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.adv = tk.Frame(left, bg=PAL.CARD, highlightbackground=PAL.BORDER,
                            highlightthickness=1, bd=0)
        self.adv.grid(row=3, column=0, sticky="we", pady=(4, 0))
        self.adv.columnconfigure(1, weight=1)
        self._label("座位").grid(row=0, column=0, sticky="w", padx=(8, 6), pady=2)
        ThemeEntry(self.adv, textvariable=self.v_seat, width=7, family=f,
                   hint_key="座位").grid(row=0, column=1, sticky="w", pady=2)
        self._label("教师机端口").grid(row=1, column=0, sticky="w", padx=(8, 6), pady=2)
        ThemeEntry(self.adv, textvariable=self.v_port, width=7, family=f,
                   hint_key="教师机端口").grid(row=1, column=1, sticky="w", pady=2)
        self.chk_manual = ThemeCheckbox(
            self.adv, "手动指定教师机", variable=self.v_manual,
            command=self._sync_manual, bg=PAL.CARD, family=f)
        self.chk_manual.grid(row=2, column=0, columnspan=3, sticky="w",
                             padx=8, pady=3)
        self.row_manual = tk.Frame(self.adv, bg=PAL.CARD)
        self.row_manual.grid(row=3, column=0, columnspan=3, sticky="we",
                             padx=8, pady=2)
        tk.Label(self.row_manual, text="教师机地址", bg=PAL.CARD, fg=PAL.TEXT,
                 font=(f, 9)).pack(side="left")
        self.e_manual = ThemeEntry(self.row_manual,
                                   textvariable=self.v_manual_target, width=18,
                                   family=f, hint_key="教师机地址")
        self.e_manual.pack(side="left", fill="x", expand=True, padx=(6, 0))
        self.row_manual.grid_remove()
        self.chk_jpeg = ThemeCheckbox(
            self.adv, "启用固定缩略图", variable=self.v_use_jpeg,
            command=self._sync_jpeg, bg=PAL.CARD, family=f)
        self.chk_jpeg.grid(row=4, column=0, columnspan=3, sticky="w",
                           padx=8, pady=3)
        self._label("固定缩略图 JPEG").grid(row=5, column=0, sticky="w",
                                           padx=(8, 6), pady=2)
        self.e_jpeg = ThemeEntry(self.adv, textvariable=self.v_jpeg, width=16,
                                 family=f, hint_key="固定缩略图 JPEG")
        self.e_jpeg.grid(row=5, column=1, sticky="we", pady=2)
        self.btn_jpeg = ThemeButton(self.adv, "浏览…", self._pick_jpeg,
                                    variant="secondary", family=f,
                                    padx=8, pady=2)
        self.btn_jpeg.grid(row=5, column=2, padx=(4, 8), pady=2)
        self._label("9100 接收目录").grid(row=6, column=0, sticky="w",
                                         padx=(8, 6), pady=2)
        self.e_rxdir = ThemeEntry(self.adv, textvariable=self.v_rxdir, width=16,
                                  family=f, hint_key="9100 接收目录")
        self.e_rxdir.grid(row=6, column=1, sticky="we", pady=2)
        self.btn_rxdir = ThemeButton(self.adv, "选择目录…", self._pick_rxdir,
                                     variant="secondary", family=f,
                                     padx=8, pady=2)
        self.btn_rxdir.grid(row=6, column=2, padx=(4, 8), pady=2)
        self.interval = IntervalField(self.adv, "student.reconnect_ms",
                                      label="重连",
                                      on_error=lambda m: self.log.log(m, "warn"))
        self.interval.grid(row=7, column=0, columnspan=3, sticky="w",
                           padx=8, pady=2)
        self.chk_exec = ThemeCheckbox(
            self.adv, "允许执行 0x0D 命令（危险）", variable=self.v_exec,
            bg=PAL.CARD, family=f)
        self.chk_exec.grid(row=8, column=0, columnspan=3, sticky="w",
                           padx=8, pady=2)
        rx_bar = tk.Frame(self.adv, bg=PAL.CARD)
        rx_bar.grid(row=9, column=0, columnspan=3, sticky="we",
                    padx=8, pady=(4, 8))
        self.btn_rx_start = ThemeButton(rx_bar, "启动文件接收", self.start_receiver,
                                        variant="secondary", family=f,
                                        padx=10, pady=2)
        self.btn_rx_start.pack(side="left")
        self.btn_rx_stop = ThemeButton(rx_bar, "停止接收", self.stop_receiver,
                                       variant="secondary", state="disabled",
                                       family=f, padx=10, pady=2)
        self.btn_rx_stop.pack(side="left", padx=(4, 0))
        self.adv.grid_remove()
        self._sync_jpeg()
        self._sync_manual()

    def _label(self, text):
        return tk.Label(self.adv, text=text, bg=PAL.CARD, fg=PAL.TEXT,
                        font=(self._family, 9), anchor="w")

    def _build_middle(self, body):
        f = self._family
        mid = tk.Frame(body, bg=PAL.SURFACE)
        mid.grid(row=0, column=1, sticky="nsw", padx=(0, 8))
        mid.columnconfigure(0, weight=1)
        card = SectionCard(mid, "学生端功能", family=f)
        card.grid(row=0, column=0, sticky="we")
        grid = tk.Frame(card.body, bg=PAL.CARD)
        grid.pack(fill="x", padx=6, pady=6)
        grid.columnconfigure(0, weight=1, uniform="stu")
        grid.columnconfigure(1, weight=1, uniform="stu")
        items = (
            ("student_message", "消", "收发消息", self.open_chat, PAL.PRIMARY),
            ("student_hand_up", "举", "电子举手", self.do_hand_up, PAL.ACCENT),
            ("student_whiteboard", "板", "电子白板", self.open_whiteboard, PAL.ONLINE),
            ("student_submit", "交", "提交作业", self.open_submit, PAL.PRIMARY),
            ("student_receive_homework", "收", "打开接收作业",
             self.open_received_homework, PAL.ONLINE),
            ("student_receive_dir", "夹", "打开接收目录",
             self.open_receive_dir, PAL.PRIMARY),
            ("student_ranking", "榜", "奖励排行榜", self.open_ranking, PAL.WARN),
            ("student_screen_record", "录", "屏幕录制", self.open_record, PAL.DANGER),
            ("student_internet", "网", "访问因特网", self.open_internet, PAL.PRIMARY),
            ("student_sign_in", "签", "签到应答", self.do_sign_in, PAL.ONLINE),
            ("student_settings", "设", "设置", self.open_settings, PAL.MUTED),
            ("student_about", "关", "关于", self.open_about, PAL.MUTED),
        )
        self.tiles = {}
        for idx, (icon, glyph, text, cmd, color) in enumerate(items):
            tile = IconTile(grid, icon=icon, text=text, command=cmd,
                            color=color, bg=PAL.CARD, family=f,
                            button_width=None, glyph=glyph, bare_icon=True)
            tile.grid(row=idx // 2, column=idx % 2, sticky="nsew",
                      padx=3, pady=2)
            self.tiles[text] = tile
        msg = SectionCard(mid, "消息提示", family=f)
        msg.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        mid.rowconfigure(1, weight=1)
        mb = msg.body
        mb.columnconfigure(0, weight=1)
        mb.rowconfigure(0, weight=1)
        self.msg_text = ThemeText(mb, height=9, width=25, wrap="word",
                                  family=f, state="disabled")
        self.msg_text.grid(row=0, column=0, sticky="nsew", padx=(8, 4),
                           pady=(6, 4))
        sb = SlimScrollbar(mb, command=self.msg_text.yview, bg=PAL.CARD)
        sb.grid(row=0, column=1, sticky="ns", pady=(6, 4), padx=(0, 4))
        self.msg_text.configure(yscrollcommand=sb.set)
        bar = tk.Frame(mb, bg=PAL.CARD)
        bar.grid(row=1, column=0, columnspan=2, sticky="we", padx=8,
                 pady=(0, 6))
        self.lbl_msg_count = tk.Label(bar, text="消息 0 条 / 未读 0",
                                      bg=PAL.CARD, fg=PAL.MUTED,
                                      font=(f, 8))
        self.lbl_msg_count.pack(side="left")
        ThemeButton(bar, "打开消息", self.open_chat, variant="secondary",
                    family=f, padx=8, pady=1).pack(side="right")

    def _build_right(self, body):
        f = self._family
        right = tk.Frame(body, bg=PAL.SURFACE)
        right.grid(row=0, column=2, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=3)
        right.rowconfigure(1, weight=2)

        policy = SectionCard(right, "策略", family=f)
        policy.grid(row=0, column=0, sticky="nsew")
        pb = policy.body
        pb.columnconfigure(0, weight=1)
        pb.rowconfigure(1, weight=1)
        self.seen = tk.StringVar(value="策略 0 帧 / 命令执行 0 次 / 缩略图 0 次")
        tk.Label(pb, textvariable=self.seen, bg=PAL.CARD, fg=PAL.PRIMARY,
                 font=(f, 9, "bold"), anchor="w").grid(
            row=0, column=0, sticky="w", padx=8, pady=(6, 4))
        self.tree = DataTable(
            pb, columns=(("cmd", "命令", 80), ("name", "名称", 220),
                         ("count", "次数", 60)), height=7, family=f,
            hint_key="策略列表")
        self.tree.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 4))
        self.policy_text = ThemeText(pb, height=4, width=30, wrap="word",
                                     family=f, state="disabled")
        self.policy_text.grid(row=2, column=0, sticky="we", padx=8,
                              pady=(0, 8))

        log_card = SectionCard(right, "日志", family=f)
        log_card.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        lb = log_card.body
        lb.columnconfigure(0, weight=1)
        lb.rowconfigure(0, weight=1)
        self.log = ThemedLog(lb, height=8, family=f)
        self.log.grid(row=0, column=0, sticky="nsew", padx=(8, 4),
                      pady=(6, 2))
        bar = tk.Frame(lb, bg=PAL.CARD)
        bar.grid(row=1, column=0, sticky="e", padx=(0, 6), pady=(0, 6))
        self.log_clear = ThemeButton(bar, "清空", self.clear_log,
                                     variant="secondary", family=f,
                                     padx=10, pady=2)
        self.log_clear.pack(side="right")
        self.log_save = ThemeButton(bar, "保存", self._save_log,
                                    variant="secondary", family=f,
                                    padx=10, pady=2)
        self.log_save.pack(side="right", padx=(6, 0))

    # ================================================================ 自动缓存
    @staticmethod
    def _entries_from_data(data):
        """把扫描缓存（新 items 或旧 ips/channels）整理成 [{ip, channels}]。"""
        out = []
        if not isinstance(data, dict):
            return out
        items = data.get("items")
        if isinstance(items, list):
            for one in items:
                if not isinstance(one, dict):
                    continue
                ip = (one.get("ip") or "").strip()
                if not ip:
                    continue
                chans = []
                for ch in one.get("channels") or []:
                    try:
                        chans.append(int(ch))
                    except (TypeError, ValueError):
                        pass
                out.append({"ip": ip, "channels": sorted(set(chans))})
            return out
        chans = []
        for one in data.get("channels") or []:
            try:
                chans.append(int(one))
            except (TypeError, ValueError):
                pass
        chans = sorted(set(chans))
        for ip in data.get("ips") or []:
            ip = (ip or "").strip()
            if ip:
                out.append({"ip": ip, "channels": list(chans)})
        return out

    def _cached_teacher_entries(self, result=None):
        from oseasy_toolkit.features.home import status as HOME
        try:
            cached = HOME.teachers_cached(3600) or {}
        except Exception:                # noqa: BLE001 - 缓存异常也不能让页面崩
            cached = {}
        entries = self._entries_from_data(cached)
        if not entries and isinstance(result, dict):
            entries = self._entries_from_data(result)
        return entries

    def _teacher_display_for_ip(self, ip, channel):
        candidates = [one for one in self._teacher_entries if one["ip"] == ip]
        if not candidates:
            return ""
        chosen = candidates[0]
        if channel is not None:
            for one in candidates:
                if channel in one["channels"]:
                    chosen = one
                    break
        return _teacher_display(chosen)

    def refresh_auto(self, result=None):
        """从启动扫描缓存读取频道与教师机列表，不触发新的扫描。"""
        from oseasy_toolkit.features.home import status as HOME
        try:
            info = HOME.current_teacher() or {}
        except Exception as exc:            # noqa: BLE001 - 缓存异常也不能让页面崩
            info = {"ip": "", "channel": None, "error": str(exc)}
        if result and not (info.get("ip") or "").strip():
            ips = (result.get("ips") or []) if isinstance(result, dict) else []
            if ips:
                info = dict(info, ip=ips[0])
        self._auto_info = info
        suggested_ip = (info.get("ip") or "").strip()
        self._suggested_ip = suggested_ip
        channel = info.get("channel")
        chan_text = ("频道 %s" % channel) if channel is not None else \
            "未读到（可在 OsEasy 配置页设置频道）"
        entries = self._cached_teacher_entries(result)
        if suggested_ip and not any(one["ip"] == suggested_ip for one in entries):
            entries.insert(0, {"ip": suggested_ip,
                               "channels": [channel] if channel is not None else []})
        self._teacher_entries = entries
        displays = []
        mapping = {}
        for one in entries:
            text = _teacher_display(one)
            if text in mapping:
                continue
            displays.append(text)
            mapping[text] = one["ip"]
        self._teacher_displays = displays
        self._teacher_map = mapping
        try:
            self.cbo_teacher.config(values=displays)
        except tk.TclError:
            pass
        current = (self.v_teacher.get() or "").strip()
        if not (self._teacher_user_selected and current in mapping):
            self._teacher_user_selected = False
            chosen = (self._teacher_display_for_ip(suggested_ip, channel)
                      if suggested_ip else "")
            self.v_teacher.set(chosen)
        try:
            self.lbl_channel.config(text=chan_text)
            self.lbl_suggest.config(
                text="建议的教师机：%s" % (suggested_ip or "未发现"),
                fg=PAL.PRIMARY if suggested_ip else PAL.WARN)
        except tk.TclError:
            pass
        if self.v_manual.get() and not self.v_manual_target.get().strip():
            fill = self._selected_teacher_ip() or suggested_ip
            if fill:
                self.v_manual_target.set(fill)
        return suggested_ip

    def on_teachers_refreshed(self, result=None):
        """首页扫描/顶部刷新教师机列表完成后调用：只刷新显示，不重扫。"""
        self.refresh_auto(result)

    def _on_teacher_selected(self, event=None):
        if (self.v_teacher.get() or "").strip() in self._teacher_map:
            self._teacher_user_selected = True

    def _selected_teacher_ip(self):
        text = (self.v_teacher.get() or "").strip()
        if text in self._teacher_map:
            return self._teacher_map[text]
        parts = text.split(".")
        if len(parts) == 4 and all(one.isdigit() and 0 <= int(one) <= 255
                                   for one in parts):
            return text
        return ""

    def _sync_manual(self):
        if self.v_manual.get():
            if not self.v_manual_target.get().strip():
                fill = self._selected_teacher_ip() or self._suggested_ip
                if fill:
                    self.v_manual_target.set(fill)
            self.row_manual.grid()
            self.cbo_teacher.config(state="disabled")
        else:
            self.row_manual.grid_remove()
            self.cbo_teacher.config(state="readonly")

    def _sync_adv(self):
        if self.v_adv.get():
            self.adv.grid()
        else:
            self.adv.grid_remove()

    def _sync_jpeg(self):
        state = "normal" if self.v_use_jpeg.get() else "disabled"
        self.e_jpeg.config(state=state)
        self.btn_jpeg.config(state=state)

    def _pick_jpeg(self):
        if not self.v_use_jpeg.get():
            return
        path = filedialog.askopenfilename(filetypes=[("JPEG", "*.jpg *.jpeg"),
                                                     ("All", "*.*")])
        if path:
            self.v_jpeg.set(path)

    def _pick_rxdir(self):
        try:
            path = filedialog.askdirectory(initialdir=self.v_rxdir.get() or ".")
        except Exception:            # noqa: BLE001
            path = ""
        if path:
            self.v_rxdir.set(path)

    # ================================================================ 连接
    def _teacher_port(self):
        raw = (self.v_port.get() or "").strip()
        if not raw:
            return TEACHER_PORT
        try:
            port = int(raw)
        except (TypeError, ValueError):
            raise ValueError("教师机端口需要 1–65535 的整数")
        if not 1 <= port <= 65535:
            raise ValueError("教师机端口需要 1–65535 的整数")
        return port

    def _effective_server(self):
        port = self._teacher_port()
        if self.v_manual.get():
            return _normalize_server(self.v_manual_target.get(), port)
        self.refresh_auto()
        ip = self._selected_teacher_ip()
        if not ip:
            raise ValueError("未从启动缓存找到可连接的教师机：请确认教师端在线/频道，"
                             "点顶部「刷新教师机列表」，或在高级设置中手动指定教师机")
        return "%s:%d" % (ip, port)

    def _build_options(self):
        seat = _num(self.v_seat, int, 10, "座位")
        if seat < 0:
            raise ValueError("座位不能为负数")
        jpeg_path = None
        if self.v_use_jpeg.get():
            jpeg_path = self.v_jpeg.get().strip()
            if not jpeg_path:
                raise ValueError("已启用固定缩略图，请选择 JPEG 文件")
            if not os.path.isfile(jpeg_path):
                raise ValueError("固定缩略图文件不存在：%s" % jpeg_path)
            try:
                with open(jpeg_path, "rb") as fh:
                    magic = fh.read(2)
            except OSError as exc:
                raise ValueError("固定缩略图无法读取：%s" % exc)
            if magic != b"\xff\xd8":
                raise ValueError("固定缩略图不是 JPEG 文件：%s" % jpeg_path)
        return S.StudentOptions(
            server=self._effective_server(),
            ip=self.v_ip.get().strip() or P.local_ip(),
            user=self.v_user.get().strip() or P.local_user(),
            pc=self.v_pc.get().strip() or P.local_hostname(),
            mac=self.v_mac.get().strip() or P.local_mac(),
            seat=seat,
            heartbeat=0,
            jpeg_path=jpeg_path,
            allow_exec=bool(self.v_exec.get()),
            reconnect_ms=timing.get_int("student.reconnect_ms"),
        )

    def connect(self):
        if self.client or self._connecting:
            self.log.log("已连接" if self.client else "正在连接中…", "warn")
            return
        try:
            opts = self._build_options()
        except ValueError as exc:
            self.log.log("无法连接: %s" % exc, "err")
            return
        if self.app.remote_ask("伪学生端", "student --server %s" % opts.server):
            return
        client = S.StudentClient(
            opts,
            on_log=lambda text, tag="info": self.app.bg.post(
                lambda: self.log.log(text, tag)),
            on_frame=self._on_frame,
            on_state=lambda **kw: self.app.bg.post(
                lambda: self._set_state(**kw)),
            on_message=lambda cmd, text: self.app.bg.post(
                lambda: self._on_message(cmd, text)),
            on_profile=lambda profile: self.app.bg.post(
                lambda: self._handle_profile(profile)),
            on_event=lambda kind, data=None: self.app.bg.post(
                lambda: self._handle_event(kind, data)),
        )
        self.client = client
        self._connecting = True
        self.tree.delete(*self.tree.get_children())
        self.seen.set("策略 0 帧 / 命令执行 0 次 / 缩略图 0 次")
        host = opts.server.rsplit(":", 1)[0]
        self.lbl_state.config(text="● 连接中… %s" % host, foreground="#ffd48a")
        self.btn_connect.config(state="disabled")
        self.btn_disconnect.config(state="normal")
        self.log.log("正在连接 %s …" % host, "info")
        self.app.bg.submit(client.start,
                           on_done=lambda _c: self._connected(client, opts),
                           on_error=lambda exc: self._connect_failed(client, exc))

    def _connected(self, client, opts):
        self._connecting = False
        if self.client is not client:
            self.app.bg.submit(client.stop, on_done=lambda _r: None,
                               on_error=lambda e: self.log.log("回收连接失败: %s" % e, "err"))
            return
        host = opts.server.rsplit(":", 1)[0]
        self._connected_host = host
        self._set_state(True, host)
        self.log.log("已连接 %s" % host, "done")
        self.start_receiver(retry=False)

    def _connect_failed(self, client, exc):
        self._connecting = False
        if self.client is client:
            self.client = None
        self.btn_connect.config(state="normal")
        self.btn_disconnect.config(state="disabled")
        self._set_state(False)
        self.log.log("连接失败: %s" % exc, "err")

    def _set_state(self, connected=False, server=None):
        if connected:
            host = (server or "").rsplit(":", 1)[0]
            text = "● 已连接 %s" % host if host else "● 已连接"
            color = "#8ef0b0"
        elif self._connecting:
            text, color = "● 连接中…", "#ffd48a"
        elif self.client is not None:
            text, color = "● 已断开，自动重连中…", "#ffd48a"
        else:
            text, color = "● 未连接", PAL.HEADER_STATE
        try:
            self.lbl_state.config(text=text, foreground=color)
        except tk.TclError:
            pass

    def disconnect(self):
        self._connecting = False
        client, self.client = self.client, None
        if client is not None:
            try:
                client.stop()
            except Exception as exc:
                self.log.log("断开失败: %s" % exc, "err")
        self.stop_receiver()
        self.btn_connect.config(state="normal")
        self.btn_disconnect.config(state="disabled")
        self._set_state(False)

    def shutdown(self):
        self._closing = True
        self.disconnect()
        for attr in ("chat_dialog", "whiteboard_dialog", "ranking_dialog",
                     "submit_dialog", "record_dialog", "settings_dialog",
                     "about_dialog"):
            dlg = getattr(self, attr, None)
            if dlg is not None:
                try:
                    dlg.destroy()
                except Exception:
                    pass
                setattr(self, attr, None)

    # ================================================================ 帧与统计
    def _on_frame(self, direction, cmd, f1, f2, f3, payload, note=""):
        line = P.frame_line("<<" if direction == "in" else ">>", cmd, f1, f2, f3, payload)
        self.app.bg.post(lambda: self.log.log(line, "info"))
        if self._refresh_pending:
            return
        self._refresh_pending = True
        self.app.bg.post(self._flush_seen)

    def _flush_seen(self):
        self._refresh_pending = False
        self._refresh_seen()

    def _refresh_seen(self):
        if not self.client:
            return
        seen = self.client.seen
        self.tree.delete(*self.tree.get_children())
        for cmd, count in sorted(seen.items()):
            self.tree.insert("", "end", values=("0x%x" % cmd, P.cmd_name(cmd), count))
        self.seen.set("策略 %d 帧 / 命令执行 %d 次 / 缩略图 %d 次" % (
            len(self.client.policies), len(self.client.exec_results),
            getattr(self.client, "thumb_count", 0)))
        try:
            self.policy_text.configure(state="normal")
            self.policy_text.delete("1.0", "end")
            if self.client.policies:
                last = self.client.policies[-1]
                payload = bytes(last.get("payload") or b"")
                text = S._decode_event_text(payload) or payload.hex()
                self.policy_text.insert("1.0", "最近策略（%d B）：\n%s" % (
                    len(payload), text[:600]))
            else:
                self.policy_text.insert("1.0", "尚未收到 0x1F4 策略帧")
            self.policy_text.configure(state="disabled")
        except tk.TclError:
            pass

    # ================================================================ 消息/事件
    def _append_hint(self, line):
        self.hint_history.append(line)
        self.hint_history = self.hint_history[-200:]
        try:
            self.msg_text.configure(state="normal")
            self.msg_text.insert("end", line + "\n")
            self.msg_text.see("end")
            self.msg_text.configure(state="disabled")
        except tk.TclError:
            pass

    def _on_message(self, cmd, text):
        self.record_chat("教师", text)
        self._append_hint("[%s] 教师：%s" % (time.strftime("%H:%M:%S"), text))
        self.unread += 1
        self._update_msg_count()
        dlg = self._live_dialog("chat_dialog")
        if dlg is not None:
            dlg.append_message("教师", text)
            self.unread = 0
            self._update_msg_count()

    def record_chat(self, who, text):
        self.chat_history.append((who, text))
        self.chat_history = self.chat_history[-300:]

    def _update_msg_count(self):
        try:
            self.lbl_msg_count.config(text="消息 %d 条 / 未读 %d" % (
                len(self.chat_history), self.unread))
        except tk.TclError:
            pass

    def _handle_profile(self, profile):
        if not isinstance(profile, dict):
            return
        self.profile.update(profile)
        name = profile.get("name") or self.v_user.get() or "-"
        cur = profile.get("curflowernum", profile.get("cur", 0))
        total = profile.get("totalflowernum", profile.get("total", 0))
        try:
            self.lbl_name.config(text="姓名：%s" % name)
            self.lbl_flower.config(text="红花：%s（累计 %s）" % (cur, total))
        except tk.TclError:
            pass
        self._append_hint("[%s] 学生信息/红花：%s（当前 %s / 累计 %s）" % (
            time.strftime("%H:%M:%S"), name, cur, total))

    def _handle_event(self, kind, data=None):
        stamp = time.strftime("%H:%M:%S")
        if kind == "whiteboard":
            info = data if isinstance(data, dict) else {"open": bool(data)}
            if info.get("open"):
                self.open_whiteboard(auto=True)
                self._append_hint("[%s] 教师打开了电子白板" % stamp)
            else:
                dlg = self._live_dialog("whiteboard_dialog")
                if dlg is not None:
                    dlg.destroy()
                self._append_hint("[%s] 教师关闭了电子白板" % stamp)
        elif kind == "ranking":
            self._append_hint("[%s] 收到奖励排行榜" % stamp)
            dlg = self._live_dialog("ranking_dialog")
            if dlg is not None:
                dlg.refresh()
        elif kind == "flower":
            self._append_hint("[%s] 学生信息/红花更新" % stamp)
        elif kind == "signin":
            self._mark_signed()
        elif kind == "answer":
            self._append_hint("[%s] 电子答题：%s" % (stamp, data or ""))
        elif kind == "music":
            self._append_hint("[%s] 音乐播放：%s" % (stamp, data or ""))
        elif kind == "record_start":
            self._append_hint("[%s] 教师开始屏幕录制" % stamp)
        elif kind == "record_stop":
            self._append_hint("[%s] 教师停止屏幕录制" % stamp)
        elif kind == "black_screen":
            self._append_hint("[%s] 黑屏肃静：%s" % (stamp, data or ""))
        elif kind == "keyboard_lock":
            self._append_hint("[%s] 键盘锁：%s" % (stamp, "锁定" if data else "解锁"))
        elif kind in ("submit_accept", "submit_auto"):
            self.submit_status = "教师已接受提交请求" if kind == "submit_accept" else "教师已自动提交"
            self._append_hint("[%s] %s" % (stamp, self.submit_status))
        elif kind == "exam_notice":
            self._append_hint("[%s] 考试通知：%s" % (stamp, data or ""))

    def _mark_signed(self):
        try:
            self.lbl_signin.config(text="签到：已签到", fg=PAL.ONLINE)
        except tk.TclError:
            pass

    # ================================================================ 日志
    def clear_log(self):
        self.log.clear()

    def _save_log(self):
        path, err = save_text_dialog(self, self.log.dump(), "student.log",
                                     defaultextension=".log", title="保存日志")
        if err:
            self.log.log("保存失败：%s" % err, "err")
        elif path:
            self.log.log("日志已保存到 %s" % path, "done")
        return path

    # ================================================================ 学生功能按钮
    def _live_dialog(self, attr):
        dlg = getattr(self, attr, None)
        if dlg is None:
            return None
        try:
            if dlg.winfo_exists():
                return dlg
        except tk.TclError:
            pass
        setattr(self, attr, None)
        return None

    def _show_dialog(self, attr, factory):
        dlg = self._live_dialog(attr)
        if dlg is not None:
            try:
                dlg.lift()
                dlg.focus_set()
            except tk.TclError:
                pass
            return dlg
        dlg = factory(self, self)
        setattr(self, attr, dlg)
        return dlg

    def open_chat(self):
        dlg = self._show_dialog("chat_dialog", StudentChatDialog)
        self.unread = 0
        self._update_msg_count()
        return dlg

    def open_whiteboard(self, auto=False):
        return self._show_dialog("whiteboard_dialog", StudentWhiteboardDialog)

    def open_ranking(self):
        return self._show_dialog("ranking_dialog", StudentRankingDialog)

    def open_submit(self):
        return self._show_dialog("submit_dialog", StudentSubmitDialog)

    def open_record(self):
        return self._show_dialog("record_dialog", StudentRecordDialog)

    def open_settings(self):
        return self._show_dialog("settings_dialog", StudentSettingsDialog)

    def open_about(self):
        return self._show_dialog("about_dialog", StudentAboutDialog)

    def ranking_text(self):
        profile = dict(getattr(self.client, "profile", {}) or self.profile or {})
        name = profile.get("name") or self.v_user.get() or "-"
        cur = profile.get("curflowernum", profile.get("cur", 0))
        total = profile.get("totalflowernum", profile.get("total", 0))
        lines = ["姓名：%s" % name,
                 "当前红花：%s（累计 %s）" % (cur, total), ""]
        ranking = getattr(self.client, "ranking", "") if self.client else ""
        if ranking:
            lines.append("排行榜数据（cmd 0x73）：")
            lines.append(ranking)
        else:
            lines.append("尚未收到教师端 0x73 排行榜数据。")
            lines.append("教师端发布排行榜或奖励红花(0x74)后会自动更新。")
        return "\n".join(lines)

    def do_hand_up(self):
        if self.client is None:
            self.log.log("未连接教师端，无法举手", "warn")
            self._append_hint("[%s] 未连接，无法举手" % time.strftime("%H:%M:%S"))
            return False
        try:
            self.client.send_hand_up()
        except Exception as exc:            # noqa: BLE001
            self.log.log("举手失败：%s" % exc, "err")
            return False
        self._append_hint("[%s] 已举手（cmd 0x11）" % time.strftime("%H:%M:%S"))
        return True

    def do_sign_in(self):
        if self.client is None:
            self.log.log("未连接教师端，无法签到应答", "warn")
            return False
        try:
            self.client.respond_sign_in()
        except Exception as exc:            # noqa: BLE001
            self.log.log("签到应答失败：%s" % exc, "err")
            return False
        self._mark_signed()
        return True

    def _open_path(self, path):
        try:
            if os.name == "nt":
                os.startfile(path)
            else:
                subprocess.Popen(["xdg-open", path])
            return True
        except Exception as exc:            # noqa: BLE001
            self.log.log("打开失败 %s: %s" % (path, exc), "warn")
            return False

    def _rx_dir(self):
        return os.path.abspath(self.v_rxdir.get().strip() or "received")

    def open_received_homework(self):
        path = self.last_received if self.last_received and os.path.isfile(self.last_received) else ""
        if not path:
            folder = self._rx_dir()
            try:
                files = [os.path.join(folder, name) for name in os.listdir(folder)
                         if os.path.isfile(os.path.join(folder, name))] if os.path.isdir(folder) else []
                files.sort(key=os.path.getmtime, reverse=True)
            except OSError:
                files = []
            path = files[0] if files else ""
        if not path:
            self.log.log("接收目录还没有作业文件：%s" % self._rx_dir(), "warn")
            return False
        return self._open_path(path)

    def open_receive_dir(self):
        folder = self._rx_dir()
        if not os.path.isdir(folder):
            self.log.log("接收目录不存在：%s" % folder, "warn")
            return False
        return self._open_path(folder)

    def open_internet(self):
        url = "http://www.baidu.com"
        try:
            ok = webbrowser.open(url)
        except Exception:              # noqa: BLE001
            ok = False
        if ok:
            self.log.log("已打开浏览器：%s" % url, "info")
        else:
            self.log.log("无法打开浏览器：%s" % url, "warn")
        return ok

    def note_submit(self, path, status):
        self.last_submit_path = str(path or "")
        self.submit_status = status
        self.log.log("提交作业：%s（%s）" % (status, self.last_submit_path), "done")
        self._append_hint("[%s] %s：%s" % (
            time.strftime("%H:%M:%S"), status, os.path.basename(self.last_submit_path)))

    # ================================================================ 9100/8555 文件接收
    def start_receiver(self, retry=True):
        if self.receiver:
            self.log.log("接收端已启动", "warn")
            return
        rx = S.FileReceiver(
            port=self._rx_port, out_dir=self._rx_dir(),
            on_log=lambda text, tag="info": self.app.bg.post(
                lambda: self.log.log(text, tag)),
            on_done=self._on_file_done)
        try:
            rx.start()
        except OSError as exc:
            if retry:
                self.log.log("9100 尚未释放（%s），0.6s 后自动重试一次" % exc, "warn")
                self.after(timing.get_int("student.reconnect_ms"),
                           lambda: self.start_receiver(retry=False))
                return
            self.log.log("9100 启动失败: %s" % exc, "err")
            return
        except Exception as exc:
            self.log.log("9100 启动失败: %s" % exc, "err")
            return
        self.receiver = rx
        self.btn_rx_start.config(state="disabled")
        self.btn_rx_stop.config(state="normal")
        host = self._connected_host or self._selected_teacher_ip() or self._suggested_ip
        if host and self.ft_control is None:
            self.ft_control = S.FileControlClient(
                host, on_offer=self._on_file_offer,
                on_log=lambda text, tag="info": self.app.bg.post(
                    lambda: self.log.log(text, tag)))
            self.ft_control.start()

    def stop_receiver(self):
        rx, self.receiver = self.receiver, None
        if rx is not None:
            try:
                rx.stop()
            except Exception as exc:
                self.log.log("停止接收失败: %s" % exc, "err")
            self.log.log("9100 接收端已停止", "info")
        ctl, self.ft_control = self.ft_control, None
        if ctl is not None:
            try:
                ctl.stop()
            except Exception:
                pass
        self.btn_rx_start.config(state="normal")
        self.btn_rx_stop.config(state="disabled")

    def _on_file_offer(self, name, payload):
        self.app.bg.post(lambda: (
            self._append_hint("[%s] 教师准备下发文件：%s" % (
                time.strftime("%H:%M:%S"), name or "未知")),
            self.log.log("收到教师文件清单：%s" % (name or "未知"), "info")))

    def _on_file_done(self, path):
        def show():
            self.last_received = path
            self._append_hint("[%s] 收到文件：%s" % (
                time.strftime("%H:%M:%S"), os.path.basename(path)))
            if self.ft_control is not None:
                self.ft_control.send_response(3)
        self.app.bg.post(show)


__all__ = ["StudentTab", "TEACHER_PORT"]
