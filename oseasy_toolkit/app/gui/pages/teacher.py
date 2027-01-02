# -*- coding: utf-8 -*-
"""伪教师端页：仿官方教师端布局（顶部功能区 + 底部学生缩略图/列表 + 右侧消息栏/日志）。

布局参考官方 MainInterface.xml：顶部是功能页签与图标按钮，底部是「已连接的学生机」
区域，默认用缩略图卡片网格展示，可切换为列表；右侧是选中学生详情、官方「收发消息」
栏（学生与教师互发文本，cmd 0x10）以及运行日志。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.proto9003 import teacher as T
from oseasy_toolkit.features.proto9003 import policy as POL
from oseasy_toolkit.features.proto9003 import classroom as CLS
from oseasy_toolkit.features.proto9003 import filetransfer as FT
from oseasy_toolkit.features import ffmpeg as FFMPEG
from oseasy_toolkit.app.gui.common.widgets import font_family, save_text_dialog
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.cards import (CARD_H, CARD_W, IMG_H, IMG_W,
                                                ThumbCard)
from oseasy_toolkit.app.gui.theme.controls import (
    SegmentedControl, ThemeButton, ThemeCheckbox, ThemeEntry,
    ThemeMultiSelect, ThemeSelect)
from oseasy_toolkit.app.gui.theme.header import HeaderBar
from oseasy_toolkit.app.gui.theme.notebook import ThemeTabs
from oseasy_toolkit.app.gui.theme.panels import (SectionCard, ThemeText,
                                                 ThemedLog)
from oseasy_toolkit.app.gui.theme.scroll import SlimScrollbar
from oseasy_toolkit.app.gui.theme.table import DataTable
from oseasy_toolkit.app.gui.theme.tiles import TileRow
from oseasy_toolkit.app.gui.dialog.teacher_dialogs import (
    BehaviorControlDialog, LockScreenDialog, RemoteCommandDialog,
    SessionConfigDialog, SettingsDialog)
from oseasy_toolkit.app.gui.dialog.classroom_dialogs import (
    CallSignDialog, DrumDialog, ElectronicAnswerDialog, ExamControlDialog,
    ExamSendDialog, FixedPositionDialog, HomeworkDialog, MusicDialog,
    RemotePowerDialog, RemoteWatchDialog, ScreenBroadcastDialog,
    ScreenPlaybackDialog, ScreenRecordDialog, StudentDemoDialog,
    WhiteboardDialog)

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
    """把界面选中的频道号（1–30，可多选）换算成 7777 报文里的掩码。

    频道默认留空，必须至少选择一个频道才能启动伪教师端；空值按非法处理。
    多选时按位或：频道 1、2 -> 2|4=6。
    """
    raw = str(var.get() if hasattr(var, "get") else var).strip()
    if not raw:
        raise ValueError("请至少选择一个频道（1–30）")
    mask = 0
    for token in re.split(r"[,，、\s]+", raw):
        if not token:
            continue
        try:
            channel = int(token)
        except (TypeError, ValueError):
            raise ValueError("频道号必须是整数，当前是 %r" % (token,))
        if channel < CHANNEL.CHANNEL_OFFICIAL_MIN or channel > CHANNEL.CHANNEL_MAX:
            raise ValueError("频道号必须在 1–30 之间，当前是 %d" % channel)
        mask |= CHANNEL.mask_of(channel)
    if not mask:
        raise ValueError("请至少选择一个频道（1–30）")
    return mask


class TeacherTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.server = None
        self._online = set()
        self._students = {}
        self._msg_targets = {"所有学生": None}
        self._behavior_dialog = None
        self._settings_dialog = None
        self._remote_dialog = None
        self._lock_dialog = None
        self._session_dialog = None
        self._screen_dialog = None
        self._demo_dialog = None
        self._watch_dialog = None
        self._drum_dialog = None
        self._answer_dialog = None
        self._music_dialog = None
        self._sign_dialog = None
        self._fixed_dialog = None
        self._power_dialog = None
        self._hw_dialog = None
        self._exam_dialog = None
        self._exam_send_dialog = None
        self._whiteboard_dialog = None
        self._record_dialog = None
        self._playback_dialog = None
        self._screen_proc = None
        self._screen_mode = None
        self._ft_server = None
        self._hw_result = []
        self._hw_done = threading.Event()
        self._black_job = None
        self.txt_apps = None
        self.lbl_policy_preview = None
        self.cb_preset = None
        self.cb_policy = None
        self.settings_nb = None
        self._apps_cache = ""
        self._build()

    def _init_classroom_vars(self):
        """课堂功能区的官方参数与弹窗控件变量。"""
        self.v_bcast_mode = tk.StringVar(value="全屏")
        self.v_bcast_group = tk.StringVar(value=CLS.broadcast_group())
        self.v_bcast_port = tk.StringVar(value=str(CLS.MULTICAST_PORT))
        self.v_bcast_encoder = tk.StringVar(value="h264")
        self.v_bcast_verity = tk.StringVar(value=str(CLS.SCREEN_VERITY_PORT))
        self.v_bcast_left = tk.StringVar(value="0")
        self.v_bcast_top = tk.StringVar(value="0")
        self.v_bcast_width = tk.StringVar(value="1280")
        self.v_bcast_height = tk.StringVar(value="720")
        self.v_bcast_start_sound = tk.BooleanVar(value=False)
        self.v_bcast_local_sound = tk.BooleanVar(value=False)
        self.v_demo_show = tk.StringVar(value="显示窗口")
        self.v_demo_sound = tk.BooleanVar(value=True)
        self.v_demo_wsize = tk.BooleanVar(value=False)
        self.v_watch_mode = tk.StringVar(value="全部监看")
        self.v_watch_interval = tk.StringVar(value="0")
        self.v_watch_count = tk.StringVar(value="1")
        self.v_drum_skip = tk.BooleanVar(value=False)
        self.v_answer_question = tk.StringVar(value="")
        self.v_music_path = tk.StringVar(value="")
        self.v_hw_path = tk.StringVar(value="")
        self.v_hw_dir = tk.StringVar(value=r"C:\Users\Administrator\Desktop")
        self.v_hw_target = tk.StringVar(value="所有学生")
        self.v_exam_path = tk.StringVar(value="")
        self.v_power_mode = tk.StringVar(value="提示")
        self.v_power_text = tk.StringVar(value="您的机器将在倒计时完成后关闭")
        self.v_power_second = tk.StringVar(value="30")
        self.v_fixed_class = tk.StringVar(value="当前班级")
        self.v_fixed_autosign = tk.StringVar(value="是")
        self.v_fixed_shownum = tk.StringVar(value="学号")
        self.v_sign_num = tk.BooleanVar(value=False)
        self.v_sign_dept = tk.BooleanVar(value=False)
        self.v_playback_mode = tk.StringVar(value="屏幕回放")
        self.v_playback_path = tk.StringVar(value="")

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
        self.v_bch = tk.StringVar(value="")
        self.v_bint = tk.StringVar(value=fmt_interval(timing.get("fake9003.broadcast_s")))
        self.v_pol = tk.StringVar(value="不发送")
        self.v_once = tk.BooleanVar(value=False)
        self.v_msg_target = tk.StringVar(value="所有学生")
        self.v_cmd_path = tk.StringVar(value=r"C:\Windows\System32\cmd.exe")
        self.v_cmd_rename = tk.StringVar(value="")
        self.v_cmd_window = tk.StringVar(value="默认")
        self.v_para = tk.StringVar(value="echo test")
        self.v_black_text = tk.StringVar(value="黑屏肃静")
        self.v_lock_mode = tk.StringVar(value="manual")
        self.v_ontime_h = tk.StringVar(value="14")
        self.v_ontime_m = tk.StringVar(value="34")
        self.v_ontime_s = tk.StringVar(value="15")
        self.v_timing_h = tk.StringVar(value="0")
        self.v_timing_m = tk.StringVar(value="0")
        self.v_timing_s = tk.StringVar(value="0")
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
        self.v_view = tk.StringVar(value="thumb")
        self.v_all = tk.BooleanVar(value=False)
        self._init_classroom_vars()

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self._build_header()
        self._build_functions()
        self._build_students()
        self._apply_view()

    def _build_header(self):
        """顶部深蓝标题栏：左侧标题，右侧教师机IP / 频道 / 启动停止。"""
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
        self.btn_start = ThemeButton(h, "启动", self.start, variant="primary",
                                     width=5, bold=True, family=f, pady=4)
        self.btn_start.configure(state="disabled")   # 频道为空时不能启动
        h.add_right(self.btn_start, padx=2, pady=7)
        h.add_right(ThemeButton(h, "设置", self.open_settings, variant="header",
                                width=4, family=f, pady=4, hint_key="设置"),
                    padx=2, pady=7)
        lbl_bch = tk.Label(h, text="频道", bg=PAL.HEADER_BG,
                           fg=PAL.HEADER_LABEL, font=(f, 9))
        self.e_bch = ThemeMultiSelect(h, textvariable=self.v_bch,
                                      values=[str(n) for n in range(
                                          CHANNEL.CHANNEL_OFFICIAL_MIN,
                                          CHANNEL.CHANNEL_MAX + 1)],
                                      width=10, family=f, hint_key="广播频道",
                                      item_format="%s频道")
        h.add_right(self.e_bch, padx=(2, 8), pady=9)
        h.add_right(lbl_bch, padx=(8, 2), pady=9)
        lbl_ip = tk.Label(h, text="教师机IP", bg=PAL.HEADER_BG,
                          fg=PAL.HEADER_LABEL, font=(f, 9))
        self.e_tip = ThemeEntry(h, textvariable=self.v_tip, width=14, family=f,
                                dark=True, hint_key="教师机IP")
        self.e_tip.configure(disabledbackground="#c8d8ea",
                             disabledforeground="#5c6f86")
        h.add_right(self.e_tip, padx=(2, 8), pady=9)
        h.add_right(lbl_ip, padx=(8, 2), pady=9)
        self.v_bch.trace_add("write", lambda *_a: self._sync_start_enabled())
        self._sync_start_enabled()

    def _sync_start_enabled(self):
        """没有选择合法频道（或已在运行）时，把「启动」按钮置灰。"""
        btn = getattr(self, "btn_start", None)
        if btn is None:
            return
        running = bool(getattr(self, "server", None)
                       and self.server.running)
        valid = False
        try:
            valid = bool(_broadcast_mask(self.v_bch))
        except ValueError:
            valid = False
        try:
            btn.configure(state="normal" if (valid and not running) else "disabled")
        except tk.TclError:
            pass

    def _set_conn_fields_enabled(self, enabled):
        """教师机IP/频道只在启动前可改；启动后禁用置灰，停止后恢复。

        端口已移到设置弹窗：对话框开着时一起联动，未打开则跳过。
        """
        state = "normal" if enabled else "disabled"
        for widget in (getattr(self, "e_tip", None),
                       getattr(self, "e_bch", None),
                       getattr(self, "e_port", None)):
            if widget is None:
                continue
            try:
                if not widget.winfo_exists():
                    continue
                widget.configure(state=state)
            except (tk.TclError, AttributeError):
                pass
        self._sync_start_enabled()

    def _build_functions(self):
        """顶部功能区：6 个官方页签 + 图标式功能按钮；配置由二级弹窗承载。"""
        self.func_area = tk.Frame(self, bg=C_DEEP, height=140)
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
        self.nb.add(common, text="常用功能")
        self.nb.add(broadcast, text="广播教学")
        self.nb.add(interact, text="课堂互动")
        self.nb.add(assist, text="辅助教学")
        self.nb.add(discipline, text="课堂纪律")
        self.nb.add(exam, text="学生考核")
        self._tab_common(common)
        self._tab_broadcast(broadcast)
        self._tab_interact(interact)
        self._tab_assist(assist)
        self._tab_discipline(discipline)
        self._tab_exam(exam)

    def _tile_row(self, parent, items, padx=10):
        """一行官方风格的图标按钮：皮肤图标去底块，白图标按按钮配色着色；cmd 为 None 时置灰。"""
        row = TileRow(parent, items, bg=C_LIGHT, family=self._family,
                      bare_icon=True, tint_by_color=True)
        row.pack(fill="x", padx=padx, pady=(6, 2))
        return row

    def _tab_common(self, parent):
        self._tile_row(parent, [
            ("handshake", "会", "发送握手", self.send_handshake, "#2b6cb0"),
            ("identity", "身", "请求学生身份", self.send_identity_request, "#2f855a"),
            ("enable", "启", "开启功能", self.send_enable, "#2c7a7b"),
            ("session_config", "配", "发送会话配置", self._open_session_config, "#6b46c1"),
            ("behavior", "控", "行为管控", self._open_behavior, "#c53030"),
        ])

    def _tab_broadcast(self, parent):
        self._tile_row(parent, [
            ("screen_broadcast", "屏", "屏幕广播", self._open_screen_broadcast, "#2b6cb0"),
            ("area_broadcast", "域", "区域广播", self._open_area_broadcast, "#2b6cb0"),
            ("media_broadcast", "影", "影音广播", None, "#2b6cb0"),
            ("live_video", "播", "视频直播", None, "#2b6cb0"),
            ("student_demo", "演", "学生演示", lambda: self._open_student_demo("xsys"), "#2b6cb0"),
            ("remote_rebroadcast", "转", "遥控转播", lambda: self._open_student_demo("ykzb"), "#2b6cb0"),
        ])

    def _tab_interact(self, parent):
        self._tile_row(parent, [
            ("remote_watch", "看", "遥控监看", self._open_remote_watch, "#2f855a"),
            ("drum_pass", "花", "击鼓传花", self._open_drum, "#2f855a"),
            ("group_teach", "组", "分组教学", None, "#2f855a"),
            ("quiz_buzzer", "答", "电子抢答", self._open_electronic_answer, "#2f855a"),
            ("online_discuss", "论", "联机讨论", None, "#2f855a"),
            ("music_play", "乐", "音乐播放", self._open_music, "#2f855a"),
        ])

    def _tab_assist(self, parent):
        self._tile_row(parent, [
            ("roll_call", "点", "电子点名", self._open_call_sign, "#6b46c1"),
            ("assign_homework", "发", "下发作业", self._open_homework, "#6b46c1"),
            ("collect_homework", "收", "收取作业", lambda: self.send_collect_homework(), "#6b46c1"),
            ("remote_cmd", "令", "远程命令", self._open_remote_command, "#2b6cb0"),
            ("screen_record", "录", "屏幕录制", self._open_screen_record, "#6b46c1"),
            ("screen_playback", "放", "屏幕回放", self._open_screen_playback, "#6b46c1"),
            ("whiteboard", "板", "电子白板", self._open_whiteboard, "#6b46c1"),
            ("remote_power_on", "开", "远程开机", self.send_remote_power_on, "#6b46c1"),
            ("remote_restart", "重", "远程重启", lambda: self._open_remote_power("restart"), "#6b46c1"),
            ("remote_power_off", "关", "远程关机", lambda: self._open_remote_power("shutdown"), "#6b46c1"),
            ("shutdown_server", "服", "一键关服务器", None, "#6b46c1"),
            ("class_homework", "业", "课堂作业", None, "#6b46c1"),
        ])
    def _tab_discipline(self, parent):
        self._tile_row(parent, [
            ("black_screen", "屏", "黑屏肃静", self._open_lock_screen, "#c53030"),
            ("unlock_screen", "解", "解除黑屏", lambda: self.send_black(False), "#2f855a"),
            ("lock_keyboard", "锁", "锁定键盘", lambda: self.send_keyboard(True), "#b7791f"),
            ("unlock_keyboard", "开", "解锁键盘", lambda: self.send_keyboard(False), "#2b6cb0"),
            ("behavior", "控", "行为管控", self._open_behavior, "#6b46c1"),
            ("fixed_seat", "位", "固定位置上机", self._open_fixed_position, "#c53030"),
            ("seat_manage", "座", "班级座位管理", None, "#c53030"),
        ])

    def _tab_exam(self, parent):
        self._tile_row(parent, [
            ("question_edit", "编", "试题编辑", None, "#2c7a7b"),
            ("online_exam", "考", "在线考试", self._open_exam_control, "#2c7a7b"),
            ("quiz_buzzer", "答", "电子抢答", self._open_electronic_answer, "#2c7a7b"),
            ("issue_paper", "发", "下发试卷", self._open_exam_send, "#2c7a7b"),
            ("collect_paper", "收", "收取试卷", self.send_exam_end, "#c53030"),
            ("paper_query", "查", "试卷查询", None, "#2c7a7b"),
            ("exam_tool", "具", "试题工具下载", None, "#2c7a7b"),
        ])

    def _build_behavior_form(self, parent):
        card = SectionCard(parent, "行为管控策略", family=self._family)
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
        if self._apps_cache:
            self.txt_apps.insert("1.0", self._apps_cache)
        self.txt_apps.grid(row=5, column=0, columnspan=4, sticky="nsew",
                           padx=(12, 12), pady=(2, 4))
        self.txt_apps.bind("<KeyRelease>", self._on_apps_edit)
        lab("网页拦截提示", 6, 0)
        ThemeEntry(pol, textvariable=self.v_tipinfo, width=30,
                   family=self._family, hint_key="网页拦截提示").grid(
            row=6, column=1, columnspan=3, sticky="we", padx=(0, 12), pady=2)
        preview_box = tk.Frame(pol, bg="#eef4fb")
        preview_box.grid(row=7, column=0, columnspan=4, sticky="we",
                         padx=(12, 12), pady=(2, 4))
        self.lbl_policy_preview = tk.Label(
            preview_box, text="", bg="#eef4fb", fg=PAL.HEADER_DARK,
            font=(self._family, 9), wraplength=840, justify="left",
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

    def _build_server_form(self, parent):
        card = SectionCard(parent, "服务端参数", family=self._family)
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
        self.e_port = sfield(1, 2, "端口", self.v_listen_port, 10)
        sfield(2, 0, "持续秒（0=不限）", self.v_dur, 10)
        sfield(2, 2, "握手间隔", self.v_gap, 10)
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
        if self.server and self.server.running:
            self.e_port.configure(state="disabled")

    def _build_custom_form(self, parent):
        card = SectionCard(parent, "自定义帧", family=self._family)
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

    def _open_dialog(self, attr, cls, *args, **kw):
        old = getattr(self, attr, None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
        dlg = cls(self, self, *args, **kw)
        setattr(self, attr, dlg)
        return dlg

    def _open_remote_command(self):
        return self._open_dialog("_remote_dialog", RemoteCommandDialog)

    def _open_lock_screen(self):
        return self._open_dialog("_lock_dialog", LockScreenDialog)

    def _open_session_config(self):
        return self._open_dialog("_session_dialog", SessionConfigDialog)

    def _open_behavior(self):
        return self._open_dialog("_behavior_dialog", BehaviorControlDialog)

    def open_settings(self):
        return self._open_dialog("_settings_dialog", SettingsDialog)

    def _open_screen_broadcast(self):
        return self._open_dialog("_screen_dialog", ScreenBroadcastDialog, "screen")

    def _open_area_broadcast(self):
        return self._open_dialog("_screen_dialog", ScreenBroadcastDialog, "area")

    def _open_student_demo(self, kind="xsys"):
        return self._open_dialog("_demo_dialog", StudentDemoDialog, kind)

    def _open_remote_watch(self):
        return self._open_dialog("_watch_dialog", RemoteWatchDialog)

    def _open_drum(self):
        return self._open_dialog("_drum_dialog", DrumDialog)

    def _open_electronic_answer(self):
        return self._open_dialog("_answer_dialog", ElectronicAnswerDialog)

    def _open_music(self):
        return self._open_dialog("_music_dialog", MusicDialog)

    def _open_call_sign(self):
        return self._open_dialog("_sign_dialog", CallSignDialog)

    def _open_homework(self):
        return self._open_dialog("_hw_dialog", HomeworkDialog)

    def _open_fixed_position(self):
        return self._open_dialog("_fixed_dialog", FixedPositionDialog)

    def _open_remote_power(self, kind="shutdown"):
        return self._open_dialog("_power_dialog", RemotePowerDialog, kind)

    def _open_exam_control(self):
        return self._open_dialog("_exam_dialog", ExamControlDialog)

    def _open_exam_send(self):
        return self._open_dialog("_exam_send_dialog", ExamSendDialog)

    def _open_whiteboard(self):
        return self._open_dialog("_whiteboard_dialog", WhiteboardDialog)

    def _open_screen_record(self):
        return self._open_dialog("_record_dialog", ScreenRecordDialog)

    def _open_screen_playback(self):
        return self._open_dialog("_playback_dialog", ScreenPlaybackDialog)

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
        log_bar = tk.Frame(log_card.body, bg=PAL.CARD)
        log_bar.grid(row=1, column=0, sticky="e", padx=(0, 6), pady=(0, 4))
        ThemeButton(log_bar, "清空", command=self.log.clear,
                    variant="secondary", family=f, padx=12, pady=2).pack(
            side="right")
        ThemeButton(log_bar, "保存", self._save_log,
                    variant="secondary", family=f, padx=12, pady=2).pack(
            side="right", padx=(6, 0))

    def _save_log(self):
        path, err = save_text_dialog(self, self.log.dump(), "teacher.log",
                                     defaultextension=".log", title="保存日志")
        if err:
            self.log.log("保存失败：%s" % err, "err")
        elif path:
            self.log.log("日志已保存到 %s" % path, "done")
        return path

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
        self._sync_start_enabled()
        self.lbl_state.config(text="监听中 %s" % opts.listen, foreground="#9fe6b5")
        self.log.log("教师端已启动 %s" % opts.listen, "done")
        self._cancel_clock()
        self._class_start = time.monotonic()
        self._tick_clock()

    def stop(self):
        self._cancel_clock()
        self._cancel_black_timer()
        if getattr(self, "_screen_proc", None) is not None:
            CLS.stop_process(self._screen_proc)
            self._screen_proc = None
            self._screen_mode = None
        if getattr(self, "_ft_server", None) is not None:
            self._ft_server.stop()
            self._ft_server = None
        self._class_start = None
        if self.server:
            self.server.stop()
            self.server = None
        self._online.clear()
        self._clear_students()
        self._set_conn_fields_enabled(True)
        self._sync_start_enabled()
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
        guard = getattr(self.winfo_toplevel(), "drag_guard", None)
        if guard is not None and getattr(guard, "active", False):
            self._clock_job = self.after(1000, self._tick_clock)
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
        """学生回发消息（cmd 0x10）：按 peer 找学生名后追加到消息栏。"""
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

    def _cancel_black_timer(self):
        if getattr(self, "_black_job", None) is not None:
            try:
                self.after_cancel(self._black_job)
            except Exception:
                pass
            self._black_job = None

    def _auto_unlock_black(self):
        self._black_job = None
        if self.server and self.server.clients:
            self.send_black(False)

    def send_black(self, enable=True, mode=None, message=None,
                   ontime=None, timing=None):
        if not enable:
            self._cancel_black_timer()
            payload = P.black_screen_payload(enable=False)
            return self._send(0x0C, 0, 0, payload, None, "解除黑屏")
        text = (self.v_black_text.get() if message is None else message)
        text = (text or "").strip() or "黑屏肃静"
        mode = mode or self.v_lock_mode.get() or "manual"
        mode_text = {"manual": "手动解锁", "ontime": "按时解锁",
                     "timing": "锁定时常"}.get(mode, "手动解锁")
        payload = P.black_screen_payload(enable=True, unlock_text=mode_text,
                                         message=text)
        ok = self._send(0x0C, 0, 0, payload, None, "黑屏肃静")
        if not ok:
            return False
        self._cancel_black_timer()
        delay = None
        if mode == "timing" and timing:
            h, m, s = timing
            total = h * 3600 + m * 60 + s
            if total > 0:
                delay = total
        elif mode == "ontime" and ontime:
            h, m, s = ontime
            now = time.localtime()
            delta = (h * 3600 + m * 60 + s) - (
                now.tm_hour * 3600 + now.tm_min * 60 + now.tm_sec)
            if delta > 0:
                delay = delta
            else:
                self.log.log("按时解锁时间已过（仅限当天有效）", "warn")
        if delay:
            self._black_job = self.after(int(delay * 1000),
                                         self._auto_unlock_black)
        return True

    def send_keyboard(self, enable=True):
        return self._send(0x70, 0 if enable else 1, 0, b"", None,
                          "锁定键盘" if enable else "解锁键盘")

    def _send_frame(self, frame, label=""):
        cmd, f1, f2, f3, payload = frame
        return self._send(cmd, f1, f2, payload, f3, label)

    def _student_infos(self):
        return [info for _iid, info in list(self._students.items()) if info.get("peer")]

    def start_screen_broadcast(self, kind="screen"):
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return False, "没有学生连接"
        try:
            group = self.v_bcast_group.get().strip() or CLS.broadcast_group(
                self.v_tip.get().strip())
            port = _num(self.v_bcast_port, int, CLS.MULTICAST_PORT, "广播端口")
            verity = _num(self.v_bcast_verity, int, CLS.SCREEN_VERITY_PORT, "校验端口")
            left = _num(self.v_bcast_left, int, 0, "左")
            top = _num(self.v_bcast_top, int, 0, "上")
            width = _num(self.v_bcast_width, int, 1280, "宽")
            height = _num(self.v_bcast_height, int, 720, "高")
        except ValueError as exc:
            self.log.log("参数错误: %s" % exc, "err")
            return False, str(exc)
        encoder = self.v_bcast_encoder.get().strip() or "h264"
        mode = self.v_bcast_mode.get()
        if kind == "area" or mode == "区域":
            mode = "rect"
        elif mode == "窗口":
            mode = "window"
        else:
            mode = "full"
        frame = CLS.screen_broadcast_frame(mode, True, group, port, encoder, verity)
        if not self._send_frame(frame, "屏幕广播" if mode != "rect" else "区域广播"):
            return False, "发送广播控制帧失败"
        if self._screen_proc is not None:
            CLS.stop_process(self._screen_proc)
            self._screen_proc = None
        local = self.v_tip.get().strip() or P.local_ip()
        config = CLS.screen_sender_config(
            remote=group, port=port, local=local, encoder=encoder,
            data_source="display", transfer_type="multicast", verity_port=verity,
            quality=1, mouse=1, outer_port=0, host=local, waitseconds=80,
            extend_string="", left=left, top=top, width=width, height=height)
        proc, err = CLS.launch_screen_sender(config)
        self._screen_proc = proc
        self._screen_mode = mode
        if not proc:
            self.log.log(err, "warn")
            return True, "控制帧已发送；" + err
        self.log.log("已拉起 ScreenSender.exe（%s）" % mode, "done")
        return True, "广播已开始（%s）" % mode

    def stop_screen_broadcast(self):
        proc = self._screen_proc
        self._screen_proc = None
        self._screen_mode = None
        killed = CLS.stop_process(proc)
        ok = False
        if self.server and self.server.clients:
            ok = self._send(0x1D, 1, 0, b"", None, "停止屏幕广播")
        elif proc is None:
            self.log.log("没有学生连接", "warn")
        return bool(ok or killed), "已停止广播" if (ok or killed) else "没有可停止的广播"

    def start_student_demo(self, kind="xsys"):
        frame = CLS.student_demo_frame(kind, True)
        label = "遥控转播" if kind == "ykzb" else "学生演示"
        if not self._send_frame(frame, label):
            return False, "发送失败"
        self._send(0x1F, 1, 0, b"", None, "开始远程控制")
        return True, "已开始" + label

    def stop_student_demo(self):
        ok = self._send_frame(CLS.student_demo_frame("xsys", False), "停止学生演示")
        return ok, "已停止学生演示" if ok else "发送失败"

    def send_remote_watch(self, start=True):
        return self._send_frame(CLS.remote_watch_frame(start),
                                "开始遥控监看" if start else "停止遥控监看")

    def send_drum(self, start=True):
        return self._send_frame(CLS.drum_frame(start),
                                "开始击鼓传花" if start else "停止击鼓传花")

    def send_electronic_answer(self, action="start"):
        cur_name = ""
        if self._selected_peer:
            info = self._students.get(self._selected_peer) or {}
            cur_name = info.get("user") or info.get("pc") or ""
        frame = CLS.electronic_answer_frame(
            action, question=self.v_answer_question.get(), cur_name=cur_name)
        return self._send_frame(frame, "电子抢答")

    def send_music(self, path=None):
        path = self.v_music_path.get().strip() if path is None else str(path).strip()
        if not path:
            return self._send_frame(CLS.music_frame(None), "停止音乐播放")
        return self._send_frame(CLS.music_frame(path), "音乐播放")

    def send_call_sign(self):
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return False
        sent = 0
        for info in self._student_infos():
            frame = CLS.call_sign_frame(info)
            try:
                if self.server.send_to_peer(info.get("peer"), frame[0], frame[1],
                                           frame[2], frame[3], frame[4]):
                    sent += 1
            except Exception as exc:
                self.log.log("点名发送失败: %s" % exc, "warn")
        if sent:
            self.log.log("已向 %d 名学生发送点名" % sent, "done")
        else:
            self.log.log("没有可点名的学生", "warn")
        return sent > 0

    def send_collect_homework(self, auto_path=None):
        frame = CLS.collect_homework_frame(auto_path)
        label = "一键收取作业" if auto_path else "收取作业"
        return self._send_frame(frame, label)

    def send_whiteboard(self, enable=True):
        return self._send_frame(CLS.whiteboard_frame(enable),
                                "开启电子白板" if enable else "关闭电子白板")

    def send_remote_power(self, kind="shutdown", text="", second=0):
        if len(text or "") > 255:
            self.log.log("提示信息过长（最多255字符）", "warn")
            return False
        frame = CLS.remote_power_frame(kind, text, second)
        label = "远程重启" if kind == "restart" else "远程关机"
        return self._send_frame(frame, label)

    def send_remote_power_on(self):
        infos = self._student_infos()
        if not infos:
            self.log.log("没有可远程开机的学生", "warn")
            return False
        sent = 0
        for info in infos:
            try:
                CLS.send_wake_on_lan(info.get("mac"))
                sent += 1
            except Exception as exc:
                self.log.log("远程开机失败: %s" % exc, "warn")
        if sent:
            self.log.log("已向 %d 台学生机发送 Wake-on-LAN" % sent, "done")
        return sent > 0

    def send_fixed_position(self, autosign=False, shownum=True):
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return False
        sent = 0
        for info in self._student_infos():
            frame = CLS.fixed_position_frame(info, shownum=shownum, autosign=autosign)
            try:
                if self.server.send_to_peer(info.get("peer"), frame[0], frame[1],
                                           frame[2], frame[3], frame[4]):
                    sent += 1
            except Exception as exc:
                self.log.log("固定位置发送失败: %s" % exc, "warn")
        if sent:
            self.log.log("已向 %d 名学生下发固定位置" % sent, "done")
        return sent > 0

    def _student_target_label(self, info):
        name = info.get("pc") or info.get("user") or "学生"
        return "%s (%s)" % (name, info.get("ip") or "-")

    def student_target_labels(self):
        labels = ["所有学生"]
        for info in self._student_infos():
            label = self._student_target_label(info)
            if label not in labels:
                labels.append(label)
        return labels

    def _select_targets(self, label):
        infos = self._student_infos()
        if not label or label == "所有学生":
            return infos
        return [info for info in infos
                if self._student_target_label(info) == label]

    def _log_threadsafe(self, text, tag="info"):
        try:
            self.app.bg.post(lambda: self.log.log(text, tag))
        except Exception:  # noqa: BLE001
            pass

    def _ensure_ft_server(self):
        if getattr(self, "_ft_server", None) is not None:
            return self._ft_server
        srv = FT.FileTransferServer(
            on_log=lambda text, tag="info": self._log_threadsafe(text, tag))
        try:
            srv.start()
        except OSError as exc:
            self.log.log("8555 文件控制端启动失败: %s" % exc, "warn")
            return None
        self._ft_server = srv
        return srv

    def send_homework_file(self, path, target_dir=None, target_label="所有学生",
                           notify=True, timeout=6.0, data_port=FT.DATA_PORT,
                           wait_control=1.5):
        """按抓包流程下发文件：0x19 通知 -> 8555 清单 -> 9100 数据。"""
        path = (path or "").strip()
        if not path or not os.path.isfile(path):
            self._log_threadsafe("下发文件不存在: %s" % path, "err")
            return []
        target_dir = (target_dir or self.v_hw_dir.get() or
                      r"C:\Users\Administrator\Desktop").strip()
        targets = self._select_targets(target_label)
        if not targets:
            self._log_threadsafe("没有可下发的学生", "warn")
            return []
        srv = self._ensure_ft_server()
        if notify and self.server and self.server.clients:
            try:
                if len(targets) == 1 and target_label != "所有学生":
                    peer = targets[0].get("peer")
                    self.server.send_to_peer(peer, 0x19, 1, 0, 0, b"")
                else:
                    self.server.send(0x19, 1, 0, 0, b"")
            except Exception as exc:  # noqa: BLE001
                self._log_threadsafe("下发作业通知失败: %s" % exc, "warn")
        results = []
        for info in targets:
            ip = info.get("ip") or ((info.get("peer") or ("", 0))[0])
            if not ip:
                continue
            result = FT.send_file(
                ip, path, server=srv, remote_dir=target_dir,
                data_port=data_port, wait_control=wait_control, timeout=timeout,
                on_log=lambda text, tag="info": self._log_threadsafe(text, tag))
            result["label"] = self._student_target_label(info)
            results.append(result)
        self._hw_result = results
        self._hw_done.set()
        ok_count = sum(1 for item in results if item.get("ok"))
        if ok_count:
            self._log_threadsafe("文件下发完成：%d/%d 成功"
                                 % (ok_count, len(results)), "done")
        else:
            self._log_threadsafe("文件下发失败：0/%d 成功" % len(results), "err")
        return results

    def start_homework_transfer(self, path, target_dir=None,
                                target_label="所有学生", on_done=None):
        self._hw_done.clear()

        def worker():
            results = self.send_homework_file(path, target_dir, target_label)
            if on_done is not None:
                try:
                    self.app.bg.post(lambda: on_done(results))
                except Exception:  # noqa: BLE001
                    pass

        thread = threading.Thread(target=worker, name="homework-send",
                                  daemon=True)
        thread.start()
        return thread

    def send_exam_control(self, action="start"):
        names = {"start": "开始考试", "pause": "暂停考试",
                 "continue": "继续考试", "end": "结束考试"}
        return self._send_frame(CLS.exam_control_frame(action),
                                names.get(action, action))

    def send_exam_file_notify(self):
        return self._send_frame(CLS.exam_file_notify_frame(), "下发试卷通知")

    def send_screen_record(self, start=True):
        if start:
            return self._send(0x6E, 0, 0, b"", None, "开始屏幕录制")
        return self._send(0x75, 0, 0, b"", None, "停止屏幕录制")

    def open_playback(self, path):
        path = (path or "").strip()
        if not path:
            return False, "请选择录屏文件"
        if not os.path.isfile(path):
            return False, "文件不存在"
        try:
            if hasattr(os, "startfile"):
                os.startfile(path)  # noqa: S606
            elif shutil.which("xdg-open"):
                subprocess.Popen(["xdg-open", path])
            else:
                return False, "当前平台无法打开文件"
        except Exception as exc:
            return False, "打开失败: %s" % exc
        self.log.log("打开回放文件: %s" % path, "done")
        return True, "已打开"

    def send_exam_end(self):
        return self._send(0x35, 0, 0, b"", None, "结束考试")

    def send_command(self, path=None, para=None, tag=None):
        para = (self.v_para.get() if para is None else para).strip()
        if not para:
            self.log.log("远程命令为空", "warn")
            return False
        path = (self.v_cmd_path.get() if path is None else path).strip() or \
            r"C:\Windows\System32\cmd.exe"
        if tag is None:
            tag = {"默认": 0, "最大化": 1, "最小化": 2}.get(
                self.v_cmd_window.get(), 0)
        payload = P.remote_command_payload(path=path, para=para, tag=int(tag))
        return self._send(0x0D, 0, 0, payload, None, "远程命令")

    def _apps_text(self):
        widget = getattr(self, "txt_apps", None)
        if widget is not None:
            try:
                self._apps_cache = widget.get("1.0", "end")
                return self._apps_cache
            except tk.TclError:
                pass
        return getattr(self, "_apps_cache", "")

    def _set_apps_text(self, text):
        self._apps_cache = text or ""
        widget = getattr(self, "txt_apps", None)
        if widget is not None:
            try:
                widget.delete("1.0", "end")
                if self._apps_cache:
                    widget.insert("1.0", self._apps_cache)
            except tk.TclError:
                pass

    def _on_apps_edit(self, _event=None):
        self._apps_text()
        self._update_policy_preview()

    def _policy_apps(self):
        if self.v_app_mode.get() not in ("黑名单模式", "白名单模式"):
            return []
        return POL.apps_from_text(self._apps_text(),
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
            apps = POL.apps_from_text(self._apps_text(),
                                      self.v_app_act.get())
            summary += "（%d 个程序）" % len(apps)
        widget = getattr(self, "lbl_policy_preview", None)
        if widget is not None:
            try:
                widget.config(text="当前将下发：" + summary)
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
        if name == "程序黑名单管控" and not self._apps_text().strip():
            self._set_apps_text(POL.DEFAULT_APP)
        self._update_policy_preview()

    def _reset_policy(self):
        self.v_preset.set(POL.PRESETS[0])
        self.v_net.set(POL.NET_MODES[0])
        self.v_app_mode.set(POL.APP_MODES[0])
        self.v_app_act.set(POL.APP_ACTIONS[0])
        self.v_usb.set(POL.USB_MODES[0])
        self.v_fbd.set(POL.FBD_MODES[0])
        self._set_apps_text("")
        self._update_policy_preview()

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
            return self._send(cmd, f1, f2, payload, f3, "自定义帧")
        except Exception as exc:
            self.log.log("自定义帧失败: %s" % exc, "err")
            return False
