# -*- coding: utf-8 -*-
"""伪教师端页：仿官方教师端布局（顶部功能区 + 底部学生缩略图/列表 + 右侧消息栏/日志）。

布局参考官方 MainInterface.xml：顶部是功能页签与图标按钮，底部是「已连接的学生机」
区域，默认用缩略图卡片网格展示，可切换为列表；右侧是选中学生详情、官方「收发消息」
栏（学生与教师互发文本，cmd 0x10）以及运行日志。
"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.domain.commands import commands9003 as Q
from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.proto9003 import teacher as T
from oseasy_toolkit.features.proto9003 import policy as POL
from oseasy_toolkit.features import ffmpeg as FFMPEG
from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.cards import (CARD_H, CARD_W, IMG_H, IMG_W,
                                                ThumbCard)
from oseasy_toolkit.app.gui.theme.controls import (
    SegmentedControl, ThemeButton, ThemeCheckbox, ThemeEntry, ThemeSelect)
from oseasy_toolkit.app.gui.theme.header import HeaderBar
from oseasy_toolkit.app.gui.theme.notebook import ThemeTabs
from oseasy_toolkit.app.gui.theme.panels import (SectionCard, ThemeText,
                                                 ThemedLog)
from oseasy_toolkit.app.gui.theme.scroll import SlimScrollbar
from oseasy_toolkit.app.gui.theme.table import DataTable
from oseasy_toolkit.app.gui.theme.tiles import TileRow

POLICY_CHOICES = {"不发送": "none", "解除行为管控": "clear", "默认策略": "default"}

# 页面配色统一来自 app/gui/theme/palette.py；保留短名给本页排版用
C_DEEP = PAL.HEADER_BG
C_DARK = PAL.HEADER_DARK
C_MID = PAL.HEADER_MID
C_LIGHT = PAL.SURFACE
C_PANEL = PAL.PANEL
C_CARD = PAL.CARD
C_BORDER = PAL.BORDER
C_SELECT = PAL.ACCENT
C_TEXT = PAL.TEXT
C_MUTED = PAL.MUTED
C_ONLINE = PAL.ONLINE
C_WARN = PAL.WARN


def _decode_image(payload, width, height, master):
    """把学生回传的 JPEG 转成 Tk 可显示的 PhotoImage。

    默认优先用 ffmpeg 转成 PPM；找不到 ffmpeg 或转码失败时退回 Tk 原生
    PhotoImage（PNG/PPM 可直接显示，JPEG 会失败并由调用方显示占位说明）。
    """
    ppm = FFMPEG.image_to_ppm(payload, width, height, allow_upscale=True)
    if ppm:
        try:
            return tk.PhotoImage(data=ppm, master=master)
        except tk.TclError:
            pass
    try:
        return tk.PhotoImage(data=payload, master=master)
    except Exception:
        return None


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


def _broadcast_mask(var):
    """「广播频道」填的是频道号（0=关）；7777 报文里是掩码 1<<N。"""
    channel = _num(var, int, 0, "广播频道")
    if channel <= 0:
        return 0
    try:
        return CHANNEL.mask_of(channel)
    except ValueError as exc:
        raise ValueError("广播频道：%s" % exc)


class TeacherTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.server = None
        self._online = set()
        self._students = {}
        self._msg_targets = {"所有学生": None}
        self._build()

    # ================================================================ 构建
    def _build(self):
        self._family = font_family(self) or "TkDefaultFont"
        self._selected = set()
        self._selected_peer = None
        self._cards = {}
        self._card_order = []
        self._view = "thumb"
        self._class_start = None
        self._clock_job = None
        self._thumb_width = 900
        self.v_listen_port = tk.StringVar(value="9003")
        self.v_tip = tk.StringVar(value=P.local_ip())
        self.v_sip = tk.StringVar(value="0.0.0.0")
        self.v_sname = tk.StringVar(value="student")
        self.v_port = tk.StringVar(value="8040")
        from oseasy_toolkit.features.preferences import timing
        self._timing = timing
        from oseasy_toolkit.app.gui.common.interval import fmt_interval
        self._fmt = fmt_interval
        self.v_hb = tk.StringVar(value=fmt_interval(timing.get("fake9003.heartbeat_s")))
        self.v_dur = tk.StringVar(value="0")
        self.v_gap = tk.StringVar(value=fmt_interval(timing.get("fake9003.handshake_s")))
        self.v_bch = tk.StringVar(value="0")
        self.v_bint = tk.StringVar(value=fmt_interval(timing.get("fake9003.broadcast_s")))
        self.v_pol = tk.StringVar(value="不发送")
        self.v_once = tk.BooleanVar(value=False)
        self.v_text = tk.StringVar(value="hello")
        self.v_msg_target = tk.StringVar(value="所有学生")
        self.v_path = tk.StringVar(value=r"C:\Windows")
        self.v_cmd_path = tk.StringVar(value=r"C:\Windows\System32\cmd.exe")
        self.v_para = tk.StringVar(value="echo test")
        self.v_black_text = tk.StringVar(value="手动解锁")
        self.v_preset = tk.StringVar(value=POL.PRESETS[0])
        self.v_net = tk.StringVar(value=POL.NET_MODES[0])
        self.v_app_mode = tk.StringVar(value=POL.APP_MODES[0])
        self.v_app_act = tk.StringVar(value=POL.APP_ACTIONS[0])
        self.v_usb = tk.StringVar(value=POL.USB_MODES[0])
        self.v_fbd = tk.StringVar(value=POL.FBD_MODES[0])
        self.v_tipinfo = tk.StringVar(value=POL.DEFAULT_TIP)
        self.v_ccmd = tk.StringVar(value="0x18")
        self.v_f1 = tk.StringVar(value="0")
        self.v_f2 = tk.StringVar(value="0")
        self.v_f3 = tk.StringVar(value="")
        self.v_mode = tk.StringVar(value="utf16")
        self.v_payload = tk.StringVar(value="")
        self.v_cmd = tk.StringVar(value=Q.QUICK_COMMANDS[0][1])
        self.v_view = tk.StringVar(value="thumb")
        self.v_all = tk.BooleanVar(value=False)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self._build_header()
        self._build_functions()
        self._build_students()
        self._apply_view()

    def _build_header(self):
        """顶部深蓝标题栏：左侧标题，右侧教师机IP / 端口 / 启动停止。"""
        h = HeaderBar(self, "伪教师端", "Os-Easy 9003 教师端 · 课堂控制台",
                      height=44, family=self._family)
        h.grid(row=0, column=0, sticky="we")
        f = self._family
        self.lbl_state = tk.Label(h, text="未启动", bg=PAL.HEADER_BG,
                                  fg=PAL.HEADER_STATE, font=(f, 9))
        h.add_right(self.lbl_state, padx=(6, 12))
        h.add_right(ThemeButton(h, "停止", self.stop, variant="header",
                                width=5, family=f, pady=4),
                    padx=2, pady=7)
        h.add_right(ThemeButton(h, "启动", self.start, variant="primary",
                                width=5, bold=True, family=f, pady=4),
                    padx=2, pady=7)
        lbl_port = tk.Label(h, text="端口", bg=PAL.HEADER_BG,
                            fg=PAL.HEADER_LABEL, font=(f, 9))
        self.e_port = ThemeEntry(h, textvariable=self.v_listen_port, width=6,
                                 family=f, dark=True, hint_key="端口")
        self.e_port.configure(disabledbackground="#c8d8ea",
                              disabledforeground="#5c6f86")
        h.add_right(self.e_port, padx=(2, 8), pady=9)
        h.add_right(lbl_port, padx=(8, 2), pady=9)
        lbl_ip = tk.Label(h, text="教师机IP", bg=PAL.HEADER_BG,
                          fg=PAL.HEADER_LABEL, font=(f, 9))
        self.e_tip = ThemeEntry(h, textvariable=self.v_tip, width=14, family=f,
                                dark=True, hint_key="教师机IP")
        self.e_tip.configure(disabledbackground="#c8d8ea",
                             disabledforeground="#5c6f86")
        h.add_right(self.e_tip, padx=(2, 8), pady=9)
        h.add_right(lbl_ip, padx=(8, 2), pady=9)

    def _set_conn_fields_enabled(self, enabled):
        """教师机IP/端口只在启动前可改；启动后禁用置灰，停止后恢复。"""
        state = "normal" if enabled else "disabled"
        for widget in (getattr(self, "e_tip", None),
                       getattr(self, "e_port", None)):
            if widget is None:
                continue
            try:
                widget.configure(state=state)
            except tk.TclError:
                pass

    def _build_functions(self):
        """顶部功能区：6 个官方页签 + 高级设置，图标式按钮 + 表单。"""
        self.func_area = tk.Frame(self, bg=C_DEEP, height=178)
        self.func_area.grid(row=1, column=0, sticky="we")
        self.func_area.grid_propagate(False)
        self.func_area.pack_propagate(False)
        self.nb = ThemeTabs(self.func_area, variant="header",
                            family=self._family)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(2, 6))
        common = tk.Frame(self.nb.stack, bg=C_LIGHT)
        broadcast = tk.Frame(self.nb.stack, bg=C_LIGHT)
        interact = tk.Frame(self.nb.stack, bg=C_LIGHT)
        assist = tk.Frame(self.nb.stack, bg=C_LIGHT)
        discipline = tk.Frame(self.nb.stack, bg=C_LIGHT)
        exam = tk.Frame(self.nb.stack, bg=C_LIGHT)
        advanced = tk.Frame(self.nb.stack, bg=C_LIGHT)
        self.nb.add(common, text="常用功能")
        self.nb.add(broadcast, text="广播教学")
        self.nb.add(interact, text="课堂互动")
        self.nb.add(assist, text="辅助教学")
        self.nb.add(discipline, text="课堂纪律")
        self.nb.add(exam, text="学生考核")
        self.nb.add(advanced, text="高级设置")
        self._advanced_tab = advanced
        self._tab_common(common)
        self._tab_broadcast(broadcast)
        self._tab_interact(interact)
        self._tab_assist(assist)
        self._tab_discipline(discipline)
        self._tab_exam(exam)
        self._tab_advanced(advanced)
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _tile_row(self, parent, items, padx=10):
        """一行官方风格的图标按钮：彩色字牌 + 文本按钮；cmd 为 None 时置灰。"""
        row = TileRow(parent, items, bg=C_LIGHT, family=self._family)
        row.pack(fill="x", padx=padx, pady=(6, 2))
        return row

    def _form_label(self, parent, text):
        tk.Label(parent, text=text, bg=C_LIGHT, fg=C_TEXT,
                 font=(self._family, 9)).pack(side="left", padx=(0, 6))

    def _tab_common(self, parent):
        self._tile_row(parent, [
            ("handshake", "会", "发送握手", self.send_handshake, "#2b6cb0"),
            ("identity", "身", "请求学生身份", self.send_identity_request, "#2f855a"),
            ("enable", "启", "开启功能", self.send_enable, "#2c7a7b"),
            ("session_config", "配", "发送会话配置", self.send_config, "#6b46c1"),
            ("behavior", "控", "行为管控", self._open_behavior, "#c53030"),
        ])
        form = tk.Frame(parent, bg=C_LIGHT)
        form.pack(fill="x", padx=12, pady=(4, 4))
        self._form_label(form, "文本消息")
        ThemeEntry(form, textvariable=self.v_text, width=24,
                   family=self._family, hint_key="文本消息").pack(
            side="left", padx=(0, 6))
        ThemeButton(form, "发送消息", self.send_text, variant="secondary",
                    family=self._family, padx=12, pady=3).pack(
            side="left", padx=(0, 16))
        self._form_label(form, "目录查询")
        ThemeEntry(form, textvariable=self.v_path, width=24,
                   family=self._family, hint_key="目录查询").pack(
            side="left", padx=(0, 6))
        ThemeButton(form, "查询目录", self.send_path_query,
                    variant="secondary", family=self._family, padx=12,
                    pady=3).pack(side="left")
        tk.Label(form, text="操作会广播给全部已连接学生", bg=C_LIGHT,
                 fg=C_MUTED, font=(self._family, 8)).pack(side="right")

    def _tab_broadcast(self, parent):
        self._tile_row(parent, [
            ("screen_broadcast", "屏", "屏幕广播", None, "#2b6cb0"),
            ("area_broadcast", "域", "区域广播", None, "#2b6cb0"),
            ("media_broadcast", "影", "影音广播", None, "#2b6cb0"),
            ("live_video", "播", "视频直播", None, "#2b6cb0"),
            ("student_demo", "演", "学生演示", None, "#2b6cb0"),
            ("remote_rebroadcast", "转", "遥控转播", None, "#2b6cb0"),
        ])
        tk.Label(parent, text="官方广播教学功能；当前伪教师端已接入 9003 控制面，广播数据面尚未接入。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 9)).pack(
            anchor="w", padx=12, pady=(4, 0))

    def _tab_interact(self, parent):
        self._tile_row(parent, [
            ("remote_watch", "看", "遥控监看", None, "#2f855a"),
            ("drum_pass", "花", "击鼓传花", None, "#2f855a"),
            ("group_teach", "组", "分组教学", None, "#2f855a"),
            ("quiz_buzzer", "答", "电子抢答", None, "#2f855a"),
            ("online_discuss", "论", "联机讨论", None, "#2f855a"),
            ("music_play", "乐", "音乐播放", None, "#2f855a"),
        ])
        tk.Label(parent, text="官方课堂互动功能；当前版本尚未接入这些互动协议。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 9)).pack(
            anchor="w", padx=12, pady=(4, 0))

    def _tab_assist(self, parent):
        self._tile_row(parent, [
            ("roll_call", "点", "电子点名", None, "#6b46c1"),
            ("assign_homework", "发", "下发作业", None, "#6b46c1"),
            ("collect_homework", "收", "收取作业", None, "#6b46c1"),
            ("remote_cmd", "令", "远程命令", self._focus_remote, "#2b6cb0"),
            ("screen_record", "录", "屏幕录制", None, "#6b46c1"),
            ("screen_playback", "放", "屏幕回放", None, "#6b46c1"),
            ("whiteboard", "板", "电子白板", None, "#6b46c1"),
            ("remote_power_on", "开", "远程开机", None, "#6b46c1"),
            ("remote_restart", "重", "远程重启", None, "#6b46c1"),
            ("remote_power_off", "关", "远程关机", None, "#6b46c1"),
            ("shutdown_server", "服", "一键关服务器", None, "#6b46c1"),
            ("class_homework", "业", "课堂作业", None, "#6b46c1"),
        ])
        form = tk.Frame(parent, bg=C_LIGHT)
        form.pack(fill="x", padx=12, pady=(4, 4))
        self._form_label(form, "命令路径")
        self.e_cmd_path = ThemeEntry(form, textvariable=self.v_cmd_path,
                                     width=28, family=self._family,
                                     hint_key="命令路径")
        self.e_cmd_path.pack(side="left", padx=(0, 10))
        self._form_label(form, "命令参数")
        self.e_para = ThemeEntry(form, textvariable=self.v_para, width=28,
                                 family=self._family, hint_key="命令参数")
        self.e_para.pack(side="left", padx=(0, 10))
        ThemeButton(form, "执行命令", self.send_command, variant="secondary",
                    family=self._family, padx=12, pady=3).pack(side="left")

    def _focus_remote(self):
        try:
            self.e_cmd_path.focus_set()
        except Exception:
            pass

    def _tab_discipline(self, parent):
        self._tile_row(parent, [
            ("black_screen", "屏", "黑屏肃静", lambda: self.send_black(True), "#c53030"),
            ("unlock_screen", "解", "解除黑屏", lambda: self.send_black(False), "#2f855a"),
            ("lock_keyboard", "锁", "锁定键盘", lambda: self.send_keyboard(True), "#b7791f"),
            ("unlock_keyboard", "开", "解锁键盘", lambda: self.send_keyboard(False), "#2b6cb0"),
            ("behavior", "控", "行为管控", self._open_behavior, "#6b46c1"),
            ("fixed_seat", "位", "固定位置上机", None, "#c53030"),
            ("seat_manage", "座", "班级座位管理", None, "#c53030"),
        ])
        form = tk.Frame(parent, bg=C_LIGHT)
        form.pack(fill="x", padx=12, pady=(4, 4))
        self._form_label(form, "黑屏提示语")
        ThemeEntry(form, textvariable=self.v_black_text, width=26,
                   family=self._family, hint_key="黑屏提示语").pack(side="left")
        tk.Label(form, text="固定位置上机与班级座位管理尚未接入；行为管控在「高级设置」页配置。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 8)).pack(
            side="left", padx=(12, 0))

    def _tab_exam(self, parent):
        self._tile_row(parent, [
            ("question_edit", "编", "试题编辑", None, "#2c7a7b"),
            ("online_exam", "考", "在线考试", None, "#2c7a7b"),
            ("quiz_buzzer", "答", "电子抢答", None, "#2c7a7b"),
            ("issue_paper", "发", "下发试卷", None, "#2c7a7b"),
            ("collect_paper", "收", "收取试卷", self.send_exam_end, "#c53030"),
            ("paper_query", "查", "试卷查询", None, "#2c7a7b"),
            ("exam_tool", "具", "试题工具下载", None, "#2c7a7b"),
        ])
        tk.Label(parent, text="「收取试卷」使用 cmd 0x35 结束考试；其余考核功能尚未接入。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 9)).pack(
            anchor="w", padx=12, pady=(4, 0))

    def _tab_advanced(self, parent):
        inner = ThemeTabs(parent, variant="light", family=self._family)
        inner.pack(fill="both", expand=True, padx=2, pady=(2, 0))
        self.inner_nb = inner
        pol_tab = tk.Frame(inner.stack, bg=C_LIGHT)
        srv_tab = tk.Frame(inner.stack, bg=C_LIGHT)
        cust_tab = tk.Frame(inner.stack, bg=C_LIGHT)
        inner.add(pol_tab, text="行为管控")
        inner.add(srv_tab, text="服务端参数")
        inner.add(cust_tab, text="自定义帧")
        inner.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        card = SectionCard(pol_tab, "行为管控策略", family=self._family)
        card.pack(fill="both", expand=True, padx=4, pady=(4, 2))
        pol = card.body
        pol.columnconfigure(1, weight=1)
        pol.columnconfigure(3, weight=1)
        pol.rowconfigure(5, weight=1)

        def lab(text, row, col, px=(12, 6), **kw):
            tk.Label(pol, text=text, bg=PAL.CARD, fg=C_TEXT,
                     font=(self._family, 9), anchor="w").grid(
                row=row, column=col, sticky="w", padx=px, pady=2, **kw)

        lab("常用方案", 0, 0)
        self.cb_preset = ThemeSelect(pol, textvariable=self.v_preset,
                                     values=list(POL.PRESETS), width=20,
                                     family=self._family, hint_key="常用方案")
        self.cb_preset.grid(row=0, column=1, sticky="w", padx=(0, 10), pady=2)
        self.cb_preset.bind("<<ComboboxSelected>>",
                            lambda _e: self._apply_preset())
        ThemeButton(pol, "重置", self._reset_policy, variant="secondary",
                    family=self._family, padx=12, pady=3).grid(
            row=0, column=3, sticky="e", padx=(0, 12), pady=2)
        lab("网络管控", 1, 0)
        ThemeSelect(pol, textvariable=self.v_net, values=list(POL.NET_MODES),
                    width=18, family=self._family,
                    hint_key="网络管控").grid(
            row=1, column=1, sticky="w", padx=(0, 10), pady=2)
        lab("程序管控", 2, 0)
        ThemeSelect(pol, textvariable=self.v_app_mode,
                    values=list(POL.APP_MODES), width=14,
                    family=self._family, hint_key="程序管控").grid(
            row=2, column=1, sticky="w", padx=(0, 10), pady=2)
        lab("程序动作", 2, 2, px=(14, 6))
        ThemeSelect(pol, textvariable=self.v_app_act,
                    values=list(POL.APP_ACTIONS), width=10,
                    family=self._family, hint_key="程序动作").grid(
            row=2, column=3, sticky="w", padx=(0, 10), pady=2)
        lab("USB 管控", 3, 0)
        ThemeSelect(pol, textvariable=self.v_usb, values=list(POL.USB_MODES),
                    width=14, family=self._family,
                    hint_key="USB 管控").grid(
            row=3, column=1, sticky="w", padx=(0, 10), pady=2)
        lab("外设开关", 3, 2, px=(14, 6))
        ThemeSelect(pol, textvariable=self.v_fbd, values=list(POL.FBD_MODES),
                    width=10, family=self._family,
                    hint_key="外设开关").grid(
            row=3, column=3, sticky="w", padx=(0, 10), pady=2)
        lab("程序限制列表（每行一个程序路径）", 4, 0, columnspan=4)
        self.txt_apps = ThemeText(
            pol, height=3, wrap="none", family=self._family,
            hint_key="程序限制列表（每行一个程序路径）")
        self.txt_apps.grid(row=5, column=0, columnspan=4, sticky="nsew",
                           padx=(12, 12), pady=(2, 4))
        self.txt_apps.bind("<KeyRelease>",
                           lambda _e: self._update_policy_preview())
        lab("网页拦截提示", 6, 0)
        ThemeEntry(pol, textvariable=self.v_tipinfo, width=30,
                   family=self._family, hint_key="网页拦截提示").grid(
            row=6, column=1, columnspan=3, sticky="we", padx=(0, 12), pady=2)
        preview_box = tk.Frame(pol, bg="#eef4fb")
        preview_box.grid(row=7, column=0, columnspan=4, sticky="we",
                         padx=(12, 12), pady=(2, 4))
        self.lbl_policy_preview = tk.Label(
            preview_box, text="", bg="#eef4fb", fg=PAL.HEADER_DARK,
            font=(self._family, 9), wraplength=980, justify="left",
            anchor="w")
        self.lbl_policy_preview.pack(fill="x", padx=8, pady=4)
        pol_btns = tk.Frame(pol, bg=PAL.CARD)
        pol_btns.grid(row=8, column=0, columnspan=4, sticky="e",
                      padx=(0, 12), pady=(0, 6))
        ThemeButton(pol_btns, "发送行为管控策略", self.send_policy,
                    variant="primary", bold=True, family=self._family,
                    padx=16, pady=4).pack(side="right")
        for _var in (self.v_net, self.v_app_mode, self.v_app_act, self.v_usb,
                     self.v_fbd):
            _var.trace_add("write", lambda *_a: self._update_policy_preview())
        self._update_policy_preview()

        card = SectionCard(srv_tab, "服务端参数", family=self._family)
        card.pack(fill="both", expand=True, padx=4, pady=(4, 2))
        srvf = card.body
        srvf.columnconfigure(1, weight=1)
        srvf.columnconfigure(3, weight=1)

        def sfield(row, col, text, var, width=18):
            tk.Label(srvf, text=text, bg=PAL.CARD, fg=C_TEXT,
                     font=(self._family, 9), anchor="w").grid(
                row=row, column=col, sticky="w",
                padx=(12 if col == 0 else 16, 6), pady=3)
            entry = ThemeEntry(srvf, textvariable=var, width=width,
                               family=self._family, hint_key=text)
            entry.grid(row=row, column=col + 1, sticky="w",
                       padx=(0, 12), pady=3)
            return entry

        sfield(0, 0, "学生 IP", self.v_sip, 20)
        sfield(0, 2, "学生名", self.v_sname, 20)
        sfield(1, 0, "控制端口", self.v_port, 10)
        sfield(1, 2, "持续秒（0=不限）", self.v_dur, 10)
        sfield(2, 0, "握手间隔", self.v_gap, 10)
        sfield(2, 2, "广播频道（0=关）", self.v_bch, 10)
        sfield(3, 0, "广播间隔", self.v_bint, 10)
        tk.Label(srvf, text="启动时策略", bg=PAL.CARD, fg=C_TEXT,
                 font=(self._family, 9), anchor="w").grid(
            row=4, column=0, sticky="w", padx=(12, 6), pady=3)
        self.cb_policy = ThemeSelect(srvf, textvariable=self.v_pol,
                                     values=list(POLICY_CHOICES), width=18,
                                     family=self._family,
                                     hint_key="启动时策略")
        self.cb_policy.grid(row=4, column=1, sticky="w", padx=(0, 12), pady=3)
        ThemeCheckbox(srvf, "单会话后退出", variable=self.v_once,
                      bg=PAL.CARD, fg=C_TEXT, box_bg=PAL.CARD,
                      border=PAL.BORDER_STRONG, accent=PAL.ACCENT,
                      family=self._family).grid(
            row=4, column=2, columnspan=2, sticky="w", padx=(16, 6), pady=3)

        card = SectionCard(cust_tab, "自定义帧", family=self._family)
        card.pack(fill="x", padx=4, pady=(4, 2))
        cust = card.body
        cust.columnconfigure(1, weight=1)
        cust.columnconfigure(3, weight=1)

        def cfield(row, col, text, var, width=10):
            tk.Label(cust, text=text, bg=PAL.CARD, fg=C_TEXT,
                     font=(self._family, 9), anchor="w").grid(
                row=row, column=col, sticky="w",
                padx=(12 if col == 0 else 16, 6), pady=4)
            entry = ThemeEntry(cust, textvariable=var, width=width,
                               family=self._family, hint_key=text)
            entry.grid(row=row, column=col + 1, sticky="w",
                       padx=(0, 12), pady=4)
            return entry

        cfield(0, 0, "cmd", self.v_ccmd, 10)
        cfield(0, 2, "f1", self.v_f1, 10)
        cfield(1, 0, "f2", self.v_f2, 10)
        cfield(1, 2, "f3(空=长度)", self.v_f3, 10)
        tk.Label(cust, text="载荷编码", bg=PAL.CARD, fg=C_TEXT,
                 font=(self._family, 9), anchor="w").grid(
            row=2, column=0, sticky="w", padx=(12, 6), pady=4)
        ThemeSelect(cust, textvariable=self.v_mode,
                    values=["utf16", "utf8", "hex"], width=10,
                    family=self._family, hint_key="载荷编码").grid(
            row=2, column=1, sticky="w", padx=(0, 12), pady=4)
        cfield(2, 2, "载荷", self.v_payload, 24)
        ThemeButton(cust, "发送自定义帧", self.send_custom,
                    variant="primary", bold=True, family=self._family,
                    padx=16, pady=4).grid(
            row=3, column=0, columnspan=4, sticky="w", padx=(12, 0),
            pady=(8, 10))

    def _on_tab_changed(self, _event=None):
        """切到高级设置时把功能区拉高，并按内层页签收紧多余空白。"""
        try:
            idx = self.nb.index(self.nb.select())
        except Exception:
            return
        if idx == 6:
            try:
                inner_idx = self.inner_nb.index(self.inner_nb.select())
            except Exception:
                inner_idx = 0
            height = (390, 312, 300)[inner_idx] if 0 <= inner_idx < 3 else 390
        else:
            height = 178
        try:
            self.func_area.configure(height=height)
        except tk.TclError:
            pass

    # ================================================================ 学生区
    def _build_students(self):
        bottom = tk.Frame(self, bg=C_PANEL)
        bottom.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        bottom.rowconfigure(0, weight=1)
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, minsize=309, weight=0)
        f = self._family

        stu = tk.Frame(bottom, bg=C_PANEL)
        stu.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=4)
        stu.rowconfigure(1, weight=1)
        stu.columnconfigure(0, weight=1)
        bar = tk.Frame(stu, bg=C_PANEL)
        bar.grid(row=0, column=0, sticky="we", pady=(0, 6))
        tk.Label(bar, text="频道 :", bg=C_PANEL, fg=C_TEXT,
                 font=(f, 9)).pack(side="left", padx=(0, 4))
        self.cbo_channel = ThemeSelect(bar, values=("全部频道",), width=10,
                                       state="disabled", family=f,
                                       hint_key="频道")
        self.cbo_channel.set("全部频道")
        self.cbo_channel.pack(side="left")
        tk.Label(bar, text="总人数 :", bg=C_PANEL, fg=C_TEXT,
                 font=(f, 9)).pack(side="left", padx=(14, 2))
        self.lbl_total = tk.Label(bar, text="<0>", bg=C_PANEL, fg=C_SELECT,
                                  font=(f, 10, "bold"))
        self.lbl_total.pack(side="left")
        tk.Label(bar, text="在线人数 :", bg=C_PANEL, fg=C_TEXT,
                 font=(f, 9)).pack(side="left", padx=(10, 2))
        self.lbl_online = tk.Label(bar, text="<0>", bg=C_PANEL, fg=C_SELECT,
                                   font=(f, 10, "bold"))
        self.lbl_online.pack(side="left")
        self.lbl_student_state = tk.Label(bar, text="等待学生连接",
                                          bg=C_PANEL, fg=C_MUTED,
                                          font=(f, 9))
        self.lbl_student_state.pack(side="left", padx=(12, 0))
        ThemeCheckbox(bar, "全选/取消", variable=self.v_all,
                      command=self._toggle_select_all, bg=C_PANEL,
                      fg=C_TEXT, box_bg=PAL.CARD,
                      border=PAL.BORDER_STRONG, accent=PAL.ACCENT,
                      family=f).pack(side="left", padx=(10, 0))
        SegmentedControl(bar, self.v_view,
                         (("thumb", "缩略图"), ("list", "列表")),
                         command=self._apply_view, family=f).pack(
            side="right", padx=2)

        self.stu_stack = tk.Frame(stu, bg=C_CARD,
                                  highlightbackground=C_BORDER,
                                  highlightthickness=1)
        self.stu_stack.grid(row=1, column=0, sticky="nsew")
        self.stu_stack.rowconfigure(0, weight=1)
        self.stu_stack.columnconfigure(0, weight=1)
        self.thumb_frame = tk.Frame(self.stu_stack, bg="#f7faff")
        self.thumb_frame.grid(row=0, column=0, sticky="nsew")
        self.thumb_frame.rowconfigure(0, weight=1)
        self.thumb_frame.columnconfigure(0, weight=1)
        self.thumb_canvas = tk.Canvas(self.thumb_frame, bg="#f7faff",
                                      highlightthickness=0, bd=0)
        self.thumb_canvas.grid(row=0, column=0, sticky="nsew")
        sb = SlimScrollbar(self.thumb_frame, orient="vertical",
                           command=self.thumb_canvas.yview,
                           bg="#f7faff", width=10)
        sb.grid(row=0, column=1, sticky="ns")
        self.thumb_canvas.configure(yscrollcommand=sb.set)
        self.thumb_inner = tk.Frame(self.thumb_canvas, bg="#f7faff")
        self._thumb_win = self.thumb_canvas.create_window((0, 0),
                                                          window=self.thumb_inner,
                                                          anchor="nw")
        self.thumb_inner.bind("<Configure>", lambda _e: self.thumb_canvas.configure(
            scrollregion=self.thumb_canvas.bbox("all")))
        self.thumb_canvas.bind("<Configure>", self._on_thumb_canvas_configure)
        self.lbl_empty = tk.Label(
            self.thumb_inner,
            text="暂无学生连接\n启动服务后，学生机将在此处以缩略图展示",
            bg="#f7faff", fg=C_MUTED, font=(f, 11), justify="center")
        self.lbl_empty.grid(row=0, column=0, padx=80, pady=100)

        self.list_frame = tk.Frame(self.stu_stack, bg=C_CARD)
        self.list_frame.grid(row=0, column=0, sticky="nsew")
        self.list_frame.rowconfigure(0, weight=1)
        self.list_frame.columnconfigure(0, weight=1)
        self.stu_tree = DataTable(
            self.list_frame,
            columns=(("pc", "主机名", 130), ("ip", "IP", 120),
                     ("seat", "座位", 60), ("state", "状态", 70),
                     ("user", "用户", 110), ("time", "登录时间", 140)),
            height=8, family=f, hint_key="学生列表")
        self.stu_tree.grid(row=0, column=0, sticky="nsew")
        self.stu_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        foot = tk.Frame(stu, bg=C_PANEL)
        foot.grid(row=2, column=0, sticky="we", pady=(5, 0))
        legend = tk.Frame(foot, bg=C_PANEL)
        legend.pack(side="left")
        for text, color in (("● 在线状态", C_ONLINE),
                            ("○ 离线状态", C_MUTED),
                            ("■ 黑屏肃静", C_TEXT)):
            tk.Label(legend, text=text, bg=C_PANEL, fg=color,
                     font=(f, 9)).pack(side="left", padx=(0, 12))
        self.lbl_clock = tk.Label(foot, text="已上课时间 : 00:00",
                                  bg=C_PANEL, fg=C_TEXT, font=(f, 9))
        self.lbl_clock.pack(side="right")

        right = tk.Frame(bottom, bg=C_PANEL)
        right.grid(row=0, column=1, sticky="nsew", padx=(2, 8), pady=4)
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        self._right_panel = right
        sel_card = SectionCard(right, "选中学生", family=f)
        sel_card.grid(row=0, column=0, sticky="we")
        self.lbl_student_detail = tk.Label(
            sel_card.body, text="用户：-  MAC：-\n登录时间：-",
            bg=PAL.CARD, fg=C_TEXT, font=(f, 9), wraplength=228,
            justify="left", anchor="w")
        self.lbl_student_detail.pack(fill="x", padx=10, pady=5)

        # 官方 MainInterface.xml 右侧 State 面板的「收发消息」栏：上方历史、
        # 下方「发送到 / 消息内容 / 发送 / 清空」，文本互发走 cmd 0x10。
        chat_card = SectionCard(right, "收发消息", family=f)
        chat_card.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self._build_chat(chat_card.body)

        log_card = SectionCard(right, "日志", family=f)
        log_card.grid(row=2, column=0, sticky="nwe", pady=(6, 0))
        log_card.body.columnconfigure(0, weight=1)
        self.log = ThemedLog(log_card.body, height=4, family=f)
        self.log.configure(height=96)
        self.log.grid_propagate(False)
        self.log.grid(row=0, column=0, sticky="ew", padx=(6, 4), pady=(4, 2))
        ThemeButton(log_card.body, "清空", command=self.log.clear,
                    variant="secondary", family=f, padx=12, pady=2).grid(
            row=1, column=0, sticky="e", padx=(0, 6), pady=(0, 4))

    def _build_chat(self, parent):
        """右侧「收发消息」页：消息历史 + 发送到 + 消息内容 + 发送/清空。"""
        f = self._family
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        hist = tk.Frame(parent, bg=PAL.CARD)
        hist.grid(row=0, column=0, sticky="nsew", padx=6, pady=(6, 4))
        hist.rowconfigure(0, weight=1)
        hist.columnconfigure(0, weight=1)
        self.txt_chat = ThemeText(
            hist, height=5, width=26, wrap="word", family=f,
            hint_key="消息记录", state="disabled")
        self.txt_chat.grid(row=0, column=0, sticky="nsew")
        sb = SlimScrollbar(hist, orient="vertical", command=self.txt_chat.yview,
                           bg=PAL.CARD, width=10, height=20)
        sb.grid(row=0, column=1, sticky="ns")
        self.txt_chat.configure(yscrollcommand=sb.set)
        self.txt_chat.tag_configure("meta", foreground=C_MUTED, font=(f, 8))
        self.txt_chat.tag_configure("teacher", foreground=PAL.PRIMARY,
                                    font=(f, 9, "bold"))
        self.txt_chat.tag_configure("student", foreground=C_ONLINE,
                                    font=(f, 9, "bold"))
        self.txt_chat.tag_configure("body", foreground=C_TEXT, font=(f, 9))

        send = tk.Frame(parent, bg=C_PANEL)
        send.grid(row=1, column=0, sticky="we")
        send.columnconfigure(1, weight=1)
        tk.Label(send, text="发送到：", bg=C_PANEL, fg=C_TEXT,
                 font=(f, 9)).grid(row=0, column=0, sticky="w",
                                   padx=(8, 4), pady=(6, 3))
        self.cbo_msg_target = ThemeSelect(
            send, textvariable=self.v_msg_target, values=("所有学生",),
            width=19, family=f, hint_key="发送到")
        self.cbo_msg_target.grid(row=0, column=1, columnspan=2, sticky="we",
                                 padx=(0, 8), pady=(6, 3))
        tk.Label(send, text="消息内容：", bg=C_PANEL, fg=C_TEXT,
                 font=(f, 9)).grid(row=1, column=0, sticky="nw",
                                   padx=(8, 4), pady=(3, 4))
        self.txt_msg_chat = ThemeText(
            send, height=3, width=14, wrap="word", family=f,
            hint_key="消息内容")
        self.txt_msg_chat.grid(row=1, column=1, sticky="nsew", pady=(3, 4))
        self.txt_msg_chat.bind("<Return>", self._on_msg_return)
        self.txt_msg_chat.bind("<Control-Return>", self._on_msg_return)
        btns = tk.Frame(send, bg=C_PANEL)
        btns.grid(row=1, column=2, sticky="nsew", padx=(4, 8), pady=(3, 4))
        ThemeButton(btns, "发送", self.send_chat_message, variant="primary",
                    bold=True, family=f, padx=10, pady=3,
                    hint_key="发送").pack(fill="x", pady=(0, 3))
        ThemeButton(btns, "清空消息", self.clear_chat, variant="secondary",
                    family=f, padx=4, pady=3,
                    hint_key="清空消息").pack(fill="x")
        tk.Label(send, text="Enter 发送 · Shift+Enter 换行", bg=C_PANEL,
                 fg=C_MUTED, font=(f, 8)).grid(
            row=2, column=1, columnspan=2, sticky="w", padx=(0, 6),
            pady=(0, 5))

    def _apply_view(self):
        """切换底部学生区视图：缩略图卡片（默认）或列表。"""
        if self.v_view.get() == "list":
            self._view = "list"
            self.thumb_frame.grid_remove()
            self.list_frame.grid()
        else:
            self._view = "thumb"
            self.list_frame.grid_remove()
            self.thumb_frame.grid()
            self._reflow_cards()

    def _on_thumb_canvas_configure(self, event):
        self._thumb_width = max(1, int(event.width))
        try:
            self.thumb_canvas.itemconfigure(self._thumb_win, width=event.width)
        except tk.TclError:
            pass
        self._reflow_cards()

    def _reflow_cards(self):
        cards = [iid for iid in self._card_order if iid in self._cards]
        width = self._thumb_width or 900
        cols = max(1, width // (CARD_W + 14))
        if not cards:
            try:
                self.lbl_empty.grid(row=0, column=0, columnspan=cols,
                                    padx=max(40, (width - 280) // 2), pady=80)
            except tk.TclError:
                pass
            return
        try:
            self.lbl_empty.grid_remove()
        except tk.TclError:
            pass
        for idx, iid in enumerate(cards):
            card = self._cards.get(iid)
            if not card:
                continue
            row, col = divmod(idx, cols)
            card.grid(row=row, column=col, padx=7, pady=7, sticky="nw")

    def _ensure_card(self, iid):
        if iid in self._cards:
            return self._cards[iid]
        card = ThumbCard(self.thumb_inner, family=self._family)
        self._cards[iid] = card
        self._card_order.append(iid)
        card.bind_click(lambda p=iid: self._select_peer(p))
        return card

    def _update_card(self, iid):
        card = self._cards.get(iid)
        info = self._students.get(iid) or {}
        if not card:
            return
        card.set_title(info.get("pc") or "等待登录…")
        seat = info.get("seat")
        card.set_seat(("座位 %s" % seat) if seat else "")
        card.set_info("%s · %s" % (info.get("ip") or "-",
                                     info.get("user") or "-"))
        if info.get("pc"):
            text = "● 在线 · 已登录"
            fg = C_ONLINE
        else:
            text = "● 已连接 · 等待登录"
            fg = C_WARN
        if info.get("thumb_time"):
            text += " · 缩略图 " + info["thumb_time"]
        card.set_state(text, fg)
        card.set_selected(iid in self._selected)

    def _refresh_selection(self):
        for iid in list(self._cards):
            self._update_card(iid)
        try:
            keep = tuple(iid for iid in self._selected if self.stu_tree.exists(iid))
            if keep:
                self.stu_tree.selection_set(keep)
            else:
                self.stu_tree.selection_remove(self.stu_tree.selection())
        except tk.TclError:
            pass

    def _select_peer(self, iid):
        if iid not in self._students:
            return
        self._selected = {iid}
        self._selected_peer = iid
        self.v_all.set(len(self._selected) == len(self._students) and bool(self._students))
        self._refresh_selection()
        try:
            if self.stu_tree.exists(iid):
                self.stu_tree.selection_set(iid)
                self.stu_tree.focus(iid)
        except tk.TclError:
            pass
        self._show_student_detail()

    def _on_tree_select(self, _event=None):
        sel = self.stu_tree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid == self._selected_peer and self._selected == {iid}:
            return
        self._select_peer(iid)

    def _toggle_select_all(self):
        if self.v_all.get():
            self._selected = set(self._students.keys())
            if self._selected and not self._selected_peer:
                self._selected_peer = next(iter(self._students.keys()))
        else:
            self._selected.clear()
            self._selected_peer = None
        self._refresh_selection()
        self._show_student_detail()

    # ================================================================ 内部
    def _official_buttons(self, parent, labels, columns):
        """兼容旧调用：按官方功能名生成未接入按钮（主题禁用态）。"""
        for col in range(columns):
            parent.columnconfigure(col, weight=1)
        for idx, text in enumerate(labels):
            ThemeButton(parent, text=text, variant="secondary",
                        state="disabled", family=self._family).grid(
                row=idx // columns, column=idx % columns, sticky="we",
                padx=2, pady=2)

    def _open_behavior(self):
        """点击官方「行为管控」按钮：切到行为管控配置页。"""
        try:
            self.nb.select(self._advanced_tab)
            self.inner_nb.select(0)
            self._on_tab_changed()
            self.txt_apps.focus_set()
        except Exception:
            pass

    # ================================================================ 控制
    def _policy_mode(self):
        raw = (self.v_pol.get() or "").strip()
        return POLICY_CHOICES.get(raw, raw or "none")

    def _listen_addr(self):
        """官方行为：始终监听 0.0.0.0，端口默认 9003。"""
        port = _num(self.v_listen_port, int, 9003, "端口")
        if port < 1 or port > 65535:
            raise ValueError("端口需要 1–65535，当前是 %d" % port)
        return "0.0.0.0:%d" % port

    def start(self):
        if self.app.remote_ask('伪教师端', 'teacher --listen 0.0.0.0:9003'):
            return
        if self.server and self.server.running:
            self._set_conn_fields_enabled(False)
            self.log.log("已在运行", "warn")
            return
        try:
            listen = self._listen_addr()
            opts = T.TeacherOptions(
                listen=listen,
                handshake=True,   # 官方固定行为：建连后自动握手，不提供界面开关
                handshake_gap=_num(self.v_gap, float, 0.05, "握手间隔"),
                teacher_ip=self.v_tip.get().strip() or None,
                student_ip=self.v_sip.get().strip() or None,
                student_name=self.v_sname.get().strip() or None,
                controller_port=_num(self.v_port, int, 8040, "控制端口"),
                policy=self._policy_mode(),
                heartbeat=_num(self.v_hb, float, 0, "心跳间隔"),
                duration=_num(self.v_dur, float, 0, "持续秒"),
                once=bool(self.v_once.get()),
                broadcast_channel=_broadcast_mask(self.v_bch),
                broadcast_interval=_num(self.v_bint, float, 3, "广播间隔"),
            )
            self._timing.set_value("fake9003.heartbeat_s", opts.heartbeat)
            self._timing.set_value("fake9003.handshake_s", opts.handshake_gap)
            self._timing.set_value("fake9003.broadcast_s", opts.broadcast_interval)
        except ValueError as exc:
            self.log.log("参数错误: %s" % exc, "err")
            return
        self._online.clear()
        self._clear_students()
        self.clear_chat()
        self.server = T.TeacherServer(
            opts,
            on_log=lambda text, tag="info": self.app.bg.post(lambda: self.log.log(text, tag)),
            on_frame=self._on_frame,
            on_session=lambda peer, up: self.app.bg.post(
                lambda: self._on_session(peer, up)),
            on_student=lambda info, peer: self.app.bg.post(
                lambda: self._on_student(info, peer)),
            on_thumb=lambda peer, f1, payload: self.app.bg.post(
                lambda p=peer, s=f1, d=payload: self._on_thumb(p, s, d)),
            on_message=lambda peer, text: self.app.bg.post(
                lambda p=peer, t=text: self._on_chat(p, t)),
        )
        try:
            self.server.start()
        except Exception as exc:
            self.log.log("启动失败: %s" % exc, "err")
            self.server = None
            return
        self._set_conn_fields_enabled(False)
        self.lbl_state.config(text="监听中 %s" % opts.listen, foreground="#9fe6b5")
        self.log.log("教师端已启动 %s" % opts.listen, "done")
        self._cancel_clock()
        self._class_start = time.monotonic()
        self._tick_clock()

    def stop(self):
        self._cancel_clock()
        self._class_start = None
        if self.server:
            self.server.stop()
            self.server = None
        self._online.clear()
        self._clear_students()
        self._set_conn_fields_enabled(True)
        self.lbl_state.config(text="已停止", foreground="#c8d8ef")
        try:
            self.lbl_clock.config(text="已上课时间 : 00:00")
        except tk.TclError:
            pass
        self.log.log("已停止", "info")

    def shutdown(self):
        """退出钩子（R36）：停掉教师端服务端与广播/会话线程。"""
        self.stop()

    def _cancel_clock(self):
        if self._clock_job is not None:
            try:
                self.after_cancel(self._clock_job)
            except Exception:
                pass
            self._clock_job = None

    def _tick_clock(self):
        self._clock_job = None
        if self._class_start is None:
            return
        if self.server is not None and not self.server.running:
            self.server = None
            self._class_start = None
            self._set_conn_fields_enabled(True)
            try:
                self.lbl_state.config(text="已停止", foreground="#c8d8ef")
                self.lbl_clock.config(text="已上课时间 : 00:00")
            except tk.TclError:
                pass
            return
        elapsed = int(time.monotonic() - self._class_start)
        try:
            self.lbl_clock.config(text="已上课时间 : %02d:%02d" % (
                elapsed // 60, elapsed % 60))
        except tk.TclError:
            return
        self._clock_job = self.after(1000, self._tick_clock)

    @staticmethod
    def _peer_id(peer):
        try:
            return "%s:%s" % (peer[0], peer[1])
        except Exception:
            return str(peer)

    def _clear_students(self):
        self._students.clear()
        self._selected.clear()
        self._selected_peer = None
        try:
            self.v_all.set(False)
        except Exception:
            pass
        for iid in list(self._card_order):
            rec = self._cards.pop(iid, None)
            if rec:
                try:
                    rec.destroy()
                except tk.TclError:
                    pass
        self._cards.clear()
        self._card_order.clear()
        if hasattr(self, "stu_tree"):
            for iid in list(self.stu_tree.get_children()):
                self.stu_tree.delete(iid)
        if hasattr(self, "lbl_student_state"):
            self.lbl_student_state.config(text="等待学生连接", foreground=C_MUTED)
        if hasattr(self, "lbl_student_detail"):
            self.lbl_student_detail.config(text="用户：-  MAC：-\n登录时间：-")
        if hasattr(self, "lbl_total"):
            self.lbl_total.config(text="<0>")
        if hasattr(self, "lbl_online"):
            self.lbl_online.config(text="<0>")
        if hasattr(self, "lbl_empty"):
            self._reflow_cards()
        self._update_msg_targets()

    def _update_student_summary(self):
        total = len(self._online)
        logged = sum(1 for info in self._students.values() if info.get("pc"))
        if hasattr(self, "lbl_total"):
            self.lbl_total.config(text="<%d>" % total)
        if hasattr(self, "lbl_online"):
            self.lbl_online.config(text="<%d>" % logged)
        if not total:
            self.lbl_student_state.config(text="等待学生连接", foreground=C_MUTED)
            return
        text = "已连接 %d 台学生" % total
        if logged != total:
            text += "（%d 台已登录）" % logged
        self.lbl_student_state.config(text=text, foreground=C_ONLINE)

    def _show_student_detail(self):
        info = self._students.get(self._selected_peer) if self._selected_peer else None
        if not info:
            self.lbl_student_detail.config(text="用户：-  MAC：-\n登录时间：-")
            return
        self.lbl_student_detail.config(
            text="用户：%s  MAC：%s\n登录时间：%s" % (
                info.get("user") or "-", info.get("mac") or "-",
                info.get("time") or "-"))

    def _on_session(self, peer, up):
        if self.server is None:
            return
        iid = self._peer_id(peer)
        if up:
            self._online.add(peer)
            if iid not in self._students:
                self._students[iid] = {"ip": peer[0]}
            self._students[iid]["peer"] = peer
            if not self.stu_tree.exists(iid):
                self.stu_tree.insert("", "end", iid=iid,
                                     values=("等待登录…", peer[0], "-", "已连接",
                                             "-", "-"))
            self._ensure_card(iid)
            self._update_card(iid)
            self._reflow_cards()
        else:
            self._online.discard(peer)
            if self.stu_tree.exists(iid):
                self.stu_tree.delete(iid)
            self._students.pop(iid, None)
            rec = self._cards.pop(iid, None)
            if rec:
                try:
                    rec.destroy()
                except tk.TclError:
                    pass
            if iid in self._card_order:
                self._card_order.remove(iid)
            self._selected.discard(iid)
            if self._selected_peer == iid:
                self._selected_peer = next(iter(self._selected), None)
            self._reflow_cards()
            self._refresh_selection()
        self._update_student_summary()
        self._show_student_detail()
        self._update_msg_targets()

    def _on_student(self, info, peer):
        if self.server is None:
            return
        iid = self._peer_id(peer)
        old = self._students.get(iid) or {}
        merged = dict(info)
        merged["ip"] = merged.get("ip") or peer[0]
        merged["peer"] = old.get("peer", peer)
        for key in ("thumb", "thumb_time"):
            if key in old and key not in merged:
                merged[key] = old[key]
        self._students[iid] = merged
        if not self.stu_tree.exists(iid):
            self.stu_tree.insert("", "end", iid=iid,
                                 values=("-", merged.get("ip") or peer[0],
                                         "-", "在线", "-", "-"))
        self.stu_tree.item(iid, values=(
            merged.get("pc") or "-", merged.get("ip") or peer[0],
            merged.get("seat") or "-", "在线",
            merged.get("user") or "-", merged.get("time") or "-"))
        self._ensure_card(iid)
        self._update_card(iid)
        self._reflow_cards()
        self._select_peer(iid)
        self._update_student_summary()
        self._update_msg_targets()

    def _on_thumb(self, peer, f1, payload):
        if self.server is None:
            return
        iid = self._peer_id(peer)
        info = self._students.get(iid)
        if info is None:
            info = {"ip": peer[0]}
            self._students[iid] = info
        data = bytes(payload)
        info["thumb"] = data
        info["thumb_time"] = time.strftime("%H:%M:%S")
        rec = self._ensure_card(iid)
        photo = _decode_image(data, IMG_W, IMG_H, self)
        if photo is not None:
            rec.set_photo(photo)
        else:
            rec.set_placeholder(
                "已收到缩略图\n%.1f KB" % (len(data) / 1024.0))
        self._reflow_cards()
        self._update_card(iid)

    def _on_frame(self, direction, cmd, f1, f2, f3, payload, note=""):
        line = P.frame_line(">>" if direction == "out" else "<<", cmd, f1, f2, f3, payload)
        if note:
            line += " [" + note + "]"
        self.app.bg.post(lambda: self.log.log(line, "info"))

    # ================================================================ 收发消息
    def _on_msg_return(self, event=None):
        """Enter 发送；Shift+Enter 换行。"""
        if event is not None and (int(getattr(event, "state", 0)) & 0x0001):
            try:
                self.txt_msg_chat.insert("insert", "\n")
            except tk.TclError:
                pass
            return "break"
        self.send_chat_message()
        return "break"

    def _append_chat(self, who, text, tag):
        try:
            self.txt_chat.configure(state="normal")
            self.txt_chat.insert("end", time.strftime("[%H:%M:%S] "), "meta")
            self.txt_chat.insert("end", who + "\n", tag)
            self.txt_chat.insert("end", text + "\n\n", "body")
            self.txt_chat.see("end")
            self.txt_chat.configure(state="disabled")
        except (AttributeError, tk.TclError):
            pass

    def clear_chat(self):
        """清空右侧收发消息历史。"""
        try:
            self.txt_chat.configure(state="normal")
            self.txt_chat.delete("1.0", "end")
            self.txt_chat.configure(state="disabled")
        except (AttributeError, tk.TclError):
            pass

    def send_chat_message(self):
        """按官方收发消息发文本：cmd 0x10，UTF-16LE，教师端 f3=0。"""
        text = self.txt_msg_chat.get("1.0", "end-1c").strip()
        if not text:
            self.log.log("消息内容为空", "warn")
            return False
        label = self.v_msg_target.get() or "所有学生"
        if label not in self._msg_targets:
            self.log.log("发送目标无效，已切回所有学生", "warn")
            label = "所有学生"
            self.v_msg_target.set(label)
        iid = self._msg_targets.get(label)
        info = self._students.get(iid) if iid else None
        peer = info.get("peer") if info else None
        if iid is not None and peer is None:
            self.log.log("目标学生已断开", "warn")
            return False
        payload = P.text_message_payload(text)
        if peer is None:
            if not self._send(0x10, 0, 0, payload, 0, "收发消息"):
                return False
            target_text = "所有学生"
        else:
            if not (self.server and self.server.clients):
                self.log.log("没有学生连接", "err")
                return False
            try:
                sent = self.server.send_to_peer(
                    peer, 0x10, 0, 0, 0, payload)
            except Exception as exc:
                self.log.log("发送失败: %s" % exc, "err")
                return False
            if not sent:
                self.log.log("发送失败: 目标学生已断开", "warn")
                return False
            target_text = label
        self._append_chat("教师端 → %s" % target_text, text, "teacher")
        self.log.log("已发送消息：%s" % target_text, "done")
        try:
            self.txt_msg_chat.delete("1.0", "end")
        except tk.TclError:
            pass
        return True

    def _on_chat(self, peer, text):
        """学生回发文本消息（cmd 0x10）：按 peer 找学生名后追加到消息栏。"""
        if self.server is None:
            return
        iid = self._peer_id(peer)
        info = self._students.get(iid) or {}
        name = info.get("pc") or info.get("user") or "学生"
        ip = info.get("ip") or (peer[0] if peer else "-")
        who = "学生 %s (%s)" % (name, ip)
        self._append_chat(who, text, "student")
        self.log.log("收到学生消息 %s: %s" % (name, text), "info")

    def _update_msg_targets(self):
        """刷新「发送到」下拉：所有学生 + 每个已连接学生（保持当前选择）。"""
        if not hasattr(self, "cbo_msg_target"):
            return
        try:
            cur_label = self.v_msg_target.get()
        except tk.TclError:
            cur_label = "所有学生"
        cur_iid = self._msg_targets.get(cur_label)
        mapping = {"所有学生": None}
        labels = ["所有学生"]
        for iid, info in self._students.items():
            name = info.get("pc") or info.get("user") or "等待登录"
            seat = info.get("seat")
            base = "%s%s (%s)" % (
                name, (" 座" + str(seat)) if seat else "",
                info.get("ip") or "-")
            label = base
            n = 2
            while label in mapping:
                label = "%s #%d" % (base, n)
                n += 1
            mapping[label] = iid
            labels.append(label)
        self._msg_targets = mapping
        try:
            self.cbo_msg_target.set_values(tuple(labels))
        except tk.TclError:
            return
        chosen = "所有学生"
        if cur_iid:
            for label, iid in mapping.items():
                if iid == cur_iid:
                    chosen = label
                    break
        try:
            self.v_msg_target.set(chosen)
        except tk.TclError:
            pass

    # ================================================================ 发送
    def _send(self, cmd, f1=0, f2=0, payload=b"", f3=None, label=""):
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return False
        try:
            self.server.send(cmd, f1, f2, f3, payload)
            if label:
                self.log.log("已发送：%s" % label, "done")
            return True
        except Exception as exc:
            self.log.log("发送失败: %s" % exc, "err")
            return False

    def send_handshake(self):
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return False
        try:
            sent = self.server.send_handshake()
            self.log.log("已重发握手序列（%d 帧）" % sent, "done")
            return True
        except Exception as exc:
            self.log.log("握手失败: %s" % exc, "err")
            return False

    def send_identity_request(self):
        return self._send(0x5C, 0, 0, b"", None, "请求学生身份 (0x5C)")

    def send_enable(self):
        return self._send(0x18, 0, 0, P.enable_payload(), None, "开启功能")

    def send_config(self):
        try:
            port = _num(self.v_port, int, 8040, "控制端口")
        except ValueError as exc:
            self.log.log("参数错误: %s" % exc, "err")
            return False
        payload = P.config_payload(assist_ip=self.v_tip.get().strip() or None,
                                   controller_port=port)
        return self._send(0x2D, 0, 0, payload, None, "会话配置")

    def send_black(self, enable=True):
        text = self.v_black_text.get().strip() or "手动解锁"
        payload = P.black_screen_payload(enable=enable, unlock_text=text)
        return self._send(0x0C, 0, 0, payload, None,
                          "黑屏肃静" if enable else "解除黑屏")

    def send_keyboard(self, enable=True):
        return self._send(0x70, 0 if enable else 1, 0, b"", None,
                          "锁定键盘" if enable else "解锁键盘")

    def send_exam_end(self):
        return self._send(0x35, 0, 0, b"", None, "结束考试")

    def send_text(self):
        text = self.v_text.get()
        if not text.strip():
            self.log.log("文本消息为空", "warn")
            return False
        payload = P.text_message_payload(text)
        return self._send(0x0A, 0, 0, payload, None, "文本消息")

    def send_command(self):
        para = self.v_para.get().strip()
        if not para:
            self.log.log("远程命令为空", "warn")
            return False
        path = self.v_cmd_path.get().strip() or r"C:\Windows\System32\cmd.exe"
        payload = P.remote_command_payload(path=path, para=para, tag=0)
        return self._send(0x0D, 0, 0, payload, None, "远程命令")

    def send_path_query(self):
        path = self.v_path.get().strip() or r"C:\Windows"
        payload = P.path_request_payload(path)
        return self._send(0x57, 0, 1, payload, None, "目录查询")

    def _policy_apps(self):
        if self.v_app_mode.get() not in ("黑名单模式", "白名单模式"):
            return []
        return POL.apps_from_text(self.txt_apps.get("1.0", "end"),
                                  self.v_app_act.get())

    def send_policy(self):
        ctrl, _acts = POL.compose(net_mode=self.v_net.get(),
                                  app_mode=self.v_app_mode.get(),
                                  usb_mode=self.v_usb.get(),
                                  fbd_mode=self.v_fbd.get())
        apps = self._policy_apps()
        if self.v_app_mode.get() in ("黑名单模式", "白名单模式") and not apps:
            self.log.log("程序限制列表为空：黑/白名单模式没有指定程序", "warn")
        payload = P.policy_payload(
            ctrlcode=POL.signed32(ctrl),
            server_ip=self.v_tip.get().strip() or None,
            tip=self.v_tipinfo.get().strip() or POL.DEFAULT_TIP,
            apps=apps)
        return self._send(0x1F4, 0, 0, payload, len(payload) - 1, "行为管控策略")

    def _update_policy_preview(self):
        ctrl, acts = POL.compose(net_mode=self.v_net.get(),
                                 app_mode=self.v_app_mode.get(),
                                 usb_mode=self.v_usb.get(),
                                 fbd_mode=self.v_fbd.get())
        if acts:
            summary = "、".join(acts)
        else:
            summary = "仅策略类型位（不附加管控动作）"
        if self.v_app_mode.get() in ("黑名单模式", "白名单模式"):
            apps = POL.apps_from_text(self.txt_apps.get("1.0", "end"),
                                      self.v_app_act.get())
            summary += "（%d 个程序）" % len(apps)
        try:
            self.lbl_policy_preview.config(text="当前将下发：" + summary)
        except tk.TclError:
            pass

    def _apply_preset(self):
        name = self.v_preset.get()
        vals = POL.preset_values(name)
        if "net_mode" in vals:
            self.v_net.set(vals["net_mode"])
        if "app_mode" in vals:
            self.v_app_mode.set(vals["app_mode"])
        if "usb_mode" in vals:
            self.v_usb.set(vals["usb_mode"])
        if "fbd_mode" in vals:
            self.v_fbd.set(vals["fbd_mode"])
        if name == "程序黑名单管控" and not self.txt_apps.get("1.0", "end").strip():
            self.txt_apps.insert("1.0", POL.DEFAULT_APP)
        self._update_policy_preview()

    def _reset_policy(self):
        self.v_preset.set(POL.PRESETS[0])
        self.v_net.set(POL.NET_MODES[0])
        self.v_app_mode.set(POL.APP_MODES[0])
        self.v_app_act.set(POL.APP_ACTIONS[0])
        self.v_usb.set(POL.USB_MODES[0])
        self.v_fbd.set(POL.FBD_MODES[0])
        self.txt_apps.delete("1.0", "end")
        self._update_policy_preview()

    def send_quick(self):
        """兼容旧快捷命令入口：默认发送第一项「开启功能 (0x18)」。"""
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return
        key = Q.QUICK_BY_KEY.get(self._quick_key())
        if key is None:
            return
        _k, label, cmd, f1, f2, builder = key
        try:
            payload = T.build_payload(builder, text=self.v_text.get(),
                                      path=self.v_path.get(), para=self.v_para.get(),
                                      teacher_ip=self.v_tip.get(),
                                      ip=self.v_sip.get(), name=self.v_sname.get(),
                                      controller_port=_num(self.v_port, int, 8040,
                                                           "控制端口"))
            self.server.send(cmd, f1, f2, None, payload)
            self.log.log("发送 %s (%d B)" % (label, len(payload)), "done")
        except Exception as exc:
            self.log.log("发送失败: %s" % exc, "err")

    def _quick_key(self):
        for q in Q.QUICK_COMMANDS:
            if q[1] == self.v_cmd.get():
                return q[0]
        return Q.QUICK_COMMANDS[0][0]

    def send_custom(self):
        try:
            cmd = int(self.v_ccmd.get(), 0)
            f1 = int(self.v_f1.get() or 0)
            f2 = int(self.v_f2.get() or 0)
            f3 = int(self.v_f3.get(), 0) if self.v_f3.get().strip() else None
            mode = self.v_mode.get()
            raw = self.v_payload.get()
            if mode == "hex":
                payload = bytes.fromhex(raw)
            elif mode == "utf16":
                payload = P.utf16(raw)
            else:
                payload = raw.encode("utf-8")
            self._send(cmd, f1, f2, payload, f3, "自定义帧")
        except Exception as exc:
            self.log.log("自定义帧失败: %s" % exc, "err")
