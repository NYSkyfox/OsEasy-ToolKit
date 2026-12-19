# -*- coding: utf-8 -*-
"""伪教师端页：仿官方教师端布局（顶部功能区 + 底部学生缩略图/列表 + 右侧日志）。

布局参考官方 MainInterface.xml：顶部是功能页签与图标按钮，底部是「已连接的学生机」
区域，默认用缩略图卡片网格展示，可切换为列表；右侧保留选中学生详情与运行日志。
"""
from __future__ import annotations

import base64
import io
import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.domain.commands import commands9003 as Q
from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.proto9003 import teacher as T
from oseasy_toolkit.features.proto9003 import policy as POL
from oseasy_toolkit.app.gui.common.widgets import LogPanel, font_family, labeled_entry

POLICY_CHOICES = {"不发送": "none", "解除行为管控": "clear", "默认策略": "default"}

# ---- 仿官方教师端配色 ----------------------------------------------------
C_DEEP = "#174a8b"
C_DARK = "#103a70"
C_MID = "#2562a8"
C_LIGHT = "#eaf1fb"
C_PANEL = "#e5ecf6"
C_CARD = "#ffffff"
C_BORDER = "#c4d4ea"
C_SELECT = "#fb712d"
C_TEXT = "#1f2d3d"
C_MUTED = "#6b7c93"
C_ONLINE = "#1e8e46"
C_WARN = "#b7791f"

#: 学生缩略图卡片的固定尺寸（卡片 / 预览区）
CARD_W = 210
CARD_H = 176
IMG_W = 190
IMG_H = 106


def _decode_image(payload, width, height, master):
    """把学生回传的 JPEG 转成 Tk 可显示的 PhotoImage；缺少 Pillow 时返回 None。

    Pillow 的 ImageTk 不是所有发行版都装（Linux 常见只有 PIL 本体），所以这里用
    PIL 解码/缩放后转成 PPM 字节，再交给 Tk 8.6 的 PhotoImage 显示。
    """
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(payload))
        im.load()
        im = im.convert("RGB")
        try:
            im.thumbnail((width, height), getattr(Image, "LANCZOS", Image.BICUBIC))
        except Exception:
            im.thumbnail((width, height))
        if im.width < width // 2 and im.height < height // 2:
            # 64×64 缩略图在 190×106 预览区里太小，等比放大到能看清
            scale = min(width / im.width, height / im.height, 2.0)
            if scale > 1.0:
                im = im.resize((max(1, int(im.width * scale)),
                                max(1, int(im.height * scale))), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "PPM")
        return tk.PhotoImage(data=buf.getvalue(), master=master)
    except Exception:
        pass
    try:
        return tk.PhotoImage(data=base64.b64encode(payload).decode("ascii"),
                             master=master)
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
        self._right_visible = True
        self._thumb_width = 900
        self.v_listen = tk.StringVar(value="0.0.0.0:9003")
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
        self.v_hs = tk.BooleanVar(value=True)
        self.v_pol = tk.StringVar(value="不发送")
        self.v_once = tk.BooleanVar(value=False)
        self.v_text = tk.StringVar(value="hello")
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
        """顶部深蓝标题栏：左侧标题，右侧监听地址 / 教师 IP / 启动停止。"""
        h = tk.Frame(self, bg=C_DEEP, height=44)
        h.grid(row=0, column=0, sticky="we")
        h.grid_propagate(False)
        h.pack_propagate(False)
        f = self._family
        tk.Label(h, text="伪教师端", bg=C_DEEP, fg="#ffffff",
                 font=(f, 13, "bold")).pack(side="left", padx=(12, 8))
        tk.Label(h, text="Os-Easy 9003 教师端 · 课堂控制台", bg=C_DEEP,
                 fg="#b9d2f2", font=(f, 9)).pack(side="left")
        self.lbl_state = tk.Label(h, text="未启动", bg=C_DEEP, fg="#c8d8ef",
                                  font=(f, 9))
        self.lbl_state.pack(side="right", padx=(6, 12))
        ttk.Button(h, text="停止", command=self.stop, width=5).pack(
            side="right", padx=2, pady=7)
        ttk.Button(h, text="启动", command=self.start, width=5).pack(
            side="right", padx=2, pady=7)
        ttk.Checkbutton(h, text="连接后自动握手", variable=self.v_hs).pack(
            side="right", padx=(6, 8), pady=7)
        lbl_ip = tk.Label(h, text="教师 IP", bg=C_DEEP, fg="#dbe9fb",
                          font=(f, 9))
        e_ip = ttk.Entry(h, textvariable=self.v_tip, width=14)
        e_ip.pack(side="right", padx=(2, 8), pady=9)
        lbl_ip.pack(side="right", padx=(8, 2), pady=9)
        lbl_listen = tk.Label(h, text="监听", bg=C_DEEP, fg="#dbe9fb",
                              font=(f, 9))
        e_listen = ttk.Entry(h, textvariable=self.v_listen, width=15)
        e_listen.pack(side="right", padx=2, pady=9)
        lbl_listen.pack(side="right", padx=(8, 2), pady=9)

    def _build_functions(self):
        """顶部功能区：6 个官方页签 + 高级设置，图标式按钮 + 表单。"""
        self.func_area = tk.Frame(self, bg=C_DEEP, height=168)
        self.func_area.grid(row=1, column=0, sticky="we")
        self.func_area.grid_propagate(False)
        self.func_area.pack_propagate(False)
        style = ttk.Style(self)
        self._style = style
        try:
            style.configure("Teacher.TNotebook", background=C_DEEP,
                            borderwidth=0, tabmargins=(6, 4, 0, 0))
            style.configure("Teacher.TNotebook.Tab", padding=(14, 5),
                            background=C_MID, foreground="#dce9fb")
            style.map("Teacher.TNotebook.Tab",
                      background=[("selected", C_LIGHT), ("active", "#2e6fbd")],
                      foreground=[("selected", C_DARK), ("active", "#ffffff")])
            style.configure("Segment.TRadiobutton", padding=(8, 2))
            style.map("Segment.TRadiobutton",
                      background=[("selected", C_SELECT)],
                      foreground=[("selected", "#ffffff")])
            style.configure("Tile.TButton", padding=(6, 2))
        except tk.TclError:
            pass
        self.nb = ttk.Notebook(self.func_area, style="Teacher.TNotebook")
        self.nb.pack(fill="both", expand=True, padx=6, pady=(2, 6))
        common = tk.Frame(self.nb, bg=C_LIGHT)
        broadcast = tk.Frame(self.nb, bg=C_LIGHT)
        interact = tk.Frame(self.nb, bg=C_LIGHT)
        assist = tk.Frame(self.nb, bg=C_LIGHT)
        discipline = tk.Frame(self.nb, bg=C_LIGHT)
        exam = tk.Frame(self.nb, bg=C_LIGHT)
        advanced = tk.Frame(self.nb, bg=C_LIGHT)
        self.nb.add(common, text="常用功能")
        self.nb.add(broadcast, text="广播教学")
        self.nb.add(interact, text="课堂互动")
        self.nb.add(assist, text="辅助教学")
        self.nb.add(discipline, text="课堂纪律")
        self.nb.add(exam, text="学生考核")
        self.nb.add(advanced, text="高级设置")
        self._advanced_tab = advanced
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self._tab_common(common)
        self._tab_broadcast(broadcast)
        self._tab_interact(interact)
        self._tab_assist(assist)
        self._tab_discipline(discipline)
        self._tab_exam(exam)
        self._tab_advanced(advanced)

    def _tile_row(self, parent, items, padx=8):
        """一行官方风格的图标按钮：彩色字牌 + 文本按钮；cmd 为 None 时置灰。"""
        row = tk.Frame(parent, bg=C_LIGHT)
        row.pack(fill="x", padx=padx, pady=(4, 1))
        for glyph, label, cmd, color in items:
            enabled = cmd is not None
            tile = tk.Frame(row, bg=C_CARD, highlightbackground=C_BORDER,
                            highlightthickness=1)
            tile.pack(side="left", padx=3, pady=1)
            badge = tk.Label(tile, text=glyph, width=2, height=1,
                             bg=(color if enabled else "#b7c4d6"), fg="#ffffff",
                             font=(self._family, 11, "bold"))
            badge.pack(side="top", pady=(4, 0))
            btn = ttk.Button(tile, text=label, width=10, style="Tile.TButton",
                             command=cmd, state=("normal" if enabled else "disabled"))
            btn.pack(side="top", padx=4, pady=(2, 4))
            if enabled:
                tile.configure(cursor="hand2")
                badge.configure(cursor="hand2")
                tile.bind("<Button-1>", lambda _e, c=cmd: c())
                badge.bind("<Button-1>", lambda _e, c=cmd: c())
        return row

    def _form_label(self, parent, text):
        tk.Label(parent, text=text, bg=C_LIGHT, fg=C_TEXT,
                 font=(self._family, 9)).pack(side="left", padx=(0, 4))

    def _tab_common(self, parent):
        self._tile_row(parent, [
            ("会", "发送握手", self.send_handshake, "#2b6cb0"),
            ("身", "请求学生身份", self.send_identity_request, "#2f855a"),
            ("启", "开启功能", self.send_enable, "#2c7a7b"),
            ("配", "发送会话配置", self.send_config, "#6b46c1"),
            ("图", "请求缩略图", self.send_thumbnail, "#dd6b20"),
            ("控", "行为管控", self._open_behavior, "#c53030"),
        ])
        form = tk.Frame(parent, bg=C_LIGHT)
        form.pack(fill="x", padx=12, pady=(4, 0))
        self._form_label(form, "文本消息")
        ttk.Entry(form, textvariable=self.v_text, width=26).pack(side="left", padx=(0, 4))
        ttk.Button(form, text="发送消息", command=self.send_text).pack(side="left", padx=(0, 14))
        self._form_label(form, "目录查询")
        ttk.Entry(form, textvariable=self.v_path, width=26).pack(side="left", padx=(0, 4))
        ttk.Button(form, text="查询目录", command=self.send_path_query).pack(side="left")
        tk.Label(form, text="操作会广播给全部已连接学生", bg=C_LIGHT, fg=C_MUTED,
                 font=(self._family, 8)).pack(side="right")

    def _tab_broadcast(self, parent):
        self._tile_row(parent, [
            ("屏", "屏幕广播", None, "#2b6cb0"),
            ("域", "区域广播", None, "#2b6cb0"),
            ("影", "影音广播", None, "#2b6cb0"),
            ("播", "视频直播", None, "#2b6cb0"),
            ("演", "学生演示", None, "#2b6cb0"),
            ("转", "遥控转播", None, "#2b6cb0"),
        ])
        tk.Label(parent, text="官方广播教学功能；当前伪教师端已接入 9003 控制面，广播数据面尚未接入。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 9)).pack(
            anchor="w", padx=12, pady=(6, 0))

    def _tab_interact(self, parent):
        self._tile_row(parent, [
            ("看", "遥控监看", None, "#2f855a"),
            ("花", "击鼓传花", None, "#2f855a"),
            ("组", "分组教学", None, "#2f855a"),
            ("答", "电子抢答", None, "#2f855a"),
            ("论", "联机讨论", None, "#2f855a"),
            ("乐", "音乐播放", None, "#2f855a"),
        ])
        tk.Label(parent, text="官方课堂互动功能；当前版本尚未接入这些互动协议。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 9)).pack(
            anchor="w", padx=12, pady=(6, 0))

    def _tab_assist(self, parent):
        self._tile_row(parent, [
            ("点", "电子点名", None, "#6b46c1"),
            ("发", "下发作业", None, "#6b46c1"),
            ("收", "收取作业", None, "#6b46c1"),
            ("令", "远程命令", self._focus_remote, "#2b6cb0"),
            ("录", "屏幕录制", None, "#6b46c1"),
            ("放", "屏幕回放", None, "#6b46c1"),
            ("板", "电子白板", None, "#6b46c1"),
            ("开", "远程开机", None, "#6b46c1"),
            ("重", "远程重启", None, "#6b46c1"),
            ("关", "远程关机", None, "#6b46c1"),
            ("服", "一键关服务器", None, "#6b46c1"),
            ("业", "课堂作业", None, "#6b46c1"),
        ])
        form = tk.Frame(parent, bg=C_LIGHT)
        form.pack(fill="x", padx=12, pady=(4, 0))
        self._form_label(form, "命令路径")
        self.e_cmd_path = ttk.Entry(form, textvariable=self.v_cmd_path, width=28)
        self.e_cmd_path.pack(side="left", padx=(0, 8))
        self._form_label(form, "命令参数")
        self.e_para = ttk.Entry(form, textvariable=self.v_para, width=28)
        self.e_para.pack(side="left", padx=(0, 8))
        ttk.Button(form, text="执行命令", command=self.send_command).pack(side="left")

    def _focus_remote(self):
        try:
            self.e_cmd_path.focus_set()
        except Exception:
            pass

    def _tab_discipline(self, parent):
        self._tile_row(parent, [
            ("屏", "黑屏肃静", lambda: self.send_black(True), "#c53030"),
            ("解", "解除黑屏", lambda: self.send_black(False), "#2f855a"),
            ("锁", "锁定键盘", lambda: self.send_keyboard(True), "#b7791f"),
            ("开", "解锁键盘", lambda: self.send_keyboard(False), "#2b6cb0"),
            ("控", "行为管控", self._open_behavior, "#6b46c1"),
            ("位", "固定位置上机", None, "#c53030"),
            ("座", "班级座位管理", None, "#c53030"),
        ])
        form = tk.Frame(parent, bg=C_LIGHT)
        form.pack(fill="x", padx=12, pady=(4, 0))
        self._form_label(form, "黑屏提示语")
        ttk.Entry(form, textvariable=self.v_black_text, width=26).pack(side="left")
        tk.Label(form, text="固定位置上机与班级座位管理尚未接入；行为管控在「高级设置」页配置。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 8)).pack(side="left", padx=(12, 0))

    def _tab_exam(self, parent):
        self._tile_row(parent, [
            ("编", "试题编辑", None, "#2c7a7b"),
            ("考", "在线考试", None, "#2c7a7b"),
            ("答", "电子抢答", None, "#2c7a7b"),
            ("发", "下发试卷", None, "#2c7a7b"),
            ("收", "收取试卷", self.send_exam_end, "#c53030"),
            ("查", "试卷查询", None, "#2c7a7b"),
            ("具", "试题工具下载", None, "#2c7a7b"),
        ])
        tk.Label(parent, text="「收取试卷」使用 cmd 0x35 结束考试；其余考核功能尚未接入。",
                 bg=C_LIGHT, fg=C_MUTED, font=(self._family, 9)).pack(
            anchor="w", padx=12, pady=(6, 0))

    def _tab_advanced(self, parent):
        inner = ttk.Notebook(parent)
        inner.pack(fill="both", expand=True, padx=4, pady=2)
        self.inner_nb = inner
        pol_tab = ttk.Frame(inner, padding=4)
        srv_tab = ttk.Frame(inner, padding=4)
        cust_tab = ttk.Frame(inner, padding=4)
        inner.add(pol_tab, text="行为管控")
        inner.add(srv_tab, text="服务端参数")
        inner.add(cust_tab, text="自定义帧")

        pol = ttk.LabelFrame(pol_tab, text="行为管控策略", padding=4)
        pol.pack(fill="both", expand=True)
        pol.columnconfigure(1, weight=1)
        pol.rowconfigure(5, weight=1)
        ttk.Label(pol, text="常用方案").grid(row=0, column=0, sticky="w", pady=1)
        self.cb_preset = ttk.Combobox(pol, textvariable=self.v_preset,
                                      values=list(POL.PRESETS), state="readonly",
                                      width=20)
        self.cb_preset.grid(row=0, column=1, sticky="w", pady=1)
        self.cb_preset.bind("<<ComboboxSelected>>", lambda _e: self._apply_preset())
        ttk.Button(pol, text="重置", command=self._reset_policy).grid(
            row=0, column=3, sticky="e", pady=1)
        ttk.Label(pol, text="网络管控").grid(row=1, column=0, sticky="w", pady=1)
        ttk.Combobox(pol, textvariable=self.v_net, values=list(POL.NET_MODES),
                     state="readonly", width=18).grid(row=1, column=1, sticky="w", pady=1)
        ttk.Label(pol, text="程序管控").grid(row=2, column=0, sticky="w", pady=1)
        ttk.Combobox(pol, textvariable=self.v_app_mode, values=list(POL.APP_MODES),
                     state="readonly", width=14).grid(row=2, column=1, sticky="w", pady=1)
        ttk.Label(pol, text="程序动作").grid(row=2, column=2, sticky="w", padx=(8, 4), pady=1)
        ttk.Combobox(pol, textvariable=self.v_app_act, values=list(POL.APP_ACTIONS),
                     state="readonly", width=10).grid(row=2, column=3, sticky="w", pady=1)
        ttk.Label(pol, text="USB 管控").grid(row=3, column=0, sticky="w", pady=1)
        ttk.Combobox(pol, textvariable=self.v_usb, values=list(POL.USB_MODES),
                     state="readonly", width=14).grid(row=3, column=1, sticky="w", pady=1)
        ttk.Label(pol, text="外设开关").grid(row=3, column=2, sticky="w", padx=(8, 4), pady=1)
        ttk.Combobox(pol, textvariable=self.v_fbd, values=list(POL.FBD_MODES),
                     state="readonly", width=10).grid(row=3, column=3, sticky="w", pady=1)
        ttk.Label(pol, text="程序限制列表（每行一个程序路径）").grid(
            row=4, column=0, columnspan=4, sticky="w", pady=(2, 1))
        self.txt_apps = tk.Text(pol, height=3, wrap="none")
        self.txt_apps.grid(row=5, column=0, columnspan=4, sticky="nsew")
        self.txt_apps.bind("<KeyRelease>", lambda _e: self._update_policy_preview())
        ttk.Label(pol, text="网页拦截提示").grid(row=6, column=0, sticky="w", pady=1)
        ttk.Entry(pol, textvariable=self.v_tipinfo).grid(
            row=6, column=1, columnspan=3, sticky="we", pady=1)
        self.lbl_policy_preview = ttk.Label(pol, text="", foreground="#1f4e79",
                                            wraplength=520, justify="left")
        self.lbl_policy_preview.grid(row=7, column=0, columnspan=4, sticky="w",
                                     pady=(2, 2))
        pol_btns = ttk.Frame(pol)
        pol_btns.grid(row=8, column=0, columnspan=4, sticky="e", pady=(0, 1))
        ttk.Button(pol_btns, text="发送行为管控策略",
                   command=self.send_policy).pack(side="right")
        for _var in (self.v_net, self.v_app_mode, self.v_app_act, self.v_usb,
                     self.v_fbd):
            _var.trace_add("write", lambda *_a: self._update_policy_preview())
        self._update_policy_preview()

        srvf = ttk.LabelFrame(srv_tab, text="服务端参数", padding=6)
        srvf.pack(fill="x")
        labeled_entry(srvf, "学生 IP", self.v_sip, width=20, row=0)
        labeled_entry(srvf, "学生名", self.v_sname, width=20, row=1)
        labeled_entry(srvf, "控制端口", self.v_port, width=8, row=2)
        labeled_entry(srvf, "缩略图刷新（秒）", self.v_hb, width=8, row=3)
        labeled_entry(srvf, "持续秒（0=不限）", self.v_dur, width=8, row=4)
        labeled_entry(srvf, "握手间隔", self.v_gap, width=8, row=5)
        labeled_entry(srvf, "广播频道（0=关）", self.v_bch, width=8, row=6)
        labeled_entry(srvf, "广播间隔", self.v_bint, width=8, row=7)
        ttk.Label(srvf, text="启动时策略").grid(row=8, column=0, sticky="w", pady=2)
        self.cb_policy = ttk.Combobox(srvf, textvariable=self.v_pol,
                                      values=list(POLICY_CHOICES), state="readonly",
                                      width=18)
        self.cb_policy.grid(row=8, column=1, sticky="w", pady=2)
        ttk.Checkbutton(srvf, text="单会话后退出", variable=self.v_once).grid(
            row=9, column=0, columnspan=2, sticky="w", pady=2)

        custom = ttk.LabelFrame(cust_tab, text="自定义帧", padding=6)
        custom.pack(fill="x")
        custom.columnconfigure(1, weight=1)
        labeled_entry(custom, "cmd", self.v_ccmd, width=8, row=0)
        labeled_entry(custom, "f1", self.v_f1, width=8, row=1)
        labeled_entry(custom, "f2", self.v_f2, width=8, row=2)
        labeled_entry(custom, "f3(空=长度)", self.v_f3, width=8, row=3)
        ttk.Label(custom, text="载荷编码").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Combobox(custom, textvariable=self.v_mode,
                     values=["utf16", "utf8", "hex"], state="readonly",
                     width=8).grid(row=4, column=1, sticky="w", pady=2)
        labeled_entry(custom, "载荷", self.v_payload, width=24, row=5)
        ttk.Button(custom, text="发送自定义帧", command=self.send_custom).grid(
            row=6, column=0, columnspan=2, sticky="we", pady=4)

    def _on_tab_changed(self, _event=None):
        """切到高级设置时把功能区拉高，保证行为管控/参数/自定义帧完整可见。"""
        try:
            idx = self.nb.index(self.nb.select())
        except tk.TclError:
            return
        try:
            self.func_area.configure(height=(350 if idx == 6 else 168))
        except tk.TclError:
            pass

    # ================================================================ 学生区
    def _build_students(self):
        bottom = tk.Frame(self, bg=C_PANEL)
        bottom.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        bottom.rowconfigure(0, weight=1)
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, weight=0)
        bottom.columnconfigure(2, minsize=272, weight=0)
        self._bottom = bottom
        self._btn_hide = ttk.Button(bottom, text="收起", width=4,
                                    command=self._toggle_right)
        self._btn_hide.grid(row=0, column=1, sticky="n", padx=2, pady=10)
        f = self._family

        stu = tk.Frame(bottom, bg=C_PANEL)
        stu.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=4)
        stu.rowconfigure(1, weight=1)
        stu.columnconfigure(0, weight=1)
        bar = tk.Frame(stu, bg=C_PANEL)
        bar.grid(row=0, column=0, sticky="we", pady=(0, 4))
        tk.Label(bar, text="频道 :", bg=C_PANEL, fg=C_TEXT,
                 font=(f, 9)).pack(side="left", padx=(0, 4))
        self.cbo_channel = ttk.Combobox(bar, values=("全部频道",),
                                        state="disabled", width=10)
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
        self.lbl_student_state = ttk.Label(bar, text="等待学生连接",
                                           foreground="#666666")
        self.lbl_student_state.pack(side="left", padx=(12, 0))
        ttk.Checkbutton(bar, text="全选/取消", variable=self.v_all,
                        command=self._toggle_select_all).pack(side="left", padx=(10, 0))
        ttk.Button(bar, text="刷新缩略图", command=self.send_thumbnail).pack(
            side="right", padx=(6, 0))
        ttk.Radiobutton(bar, text="列表", variable=self.v_view, value="list",
                        command=self._apply_view,
                        style="Segment.TRadiobutton").pack(side="right", padx=2)
        ttk.Radiobutton(bar, text="缩略图", variable=self.v_view, value="thumb",
                        command=self._apply_view,
                        style="Segment.TRadiobutton").pack(side="right", padx=2)

        self.stu_stack = tk.Frame(stu, bg="#ffffff", highlightbackground=C_BORDER,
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
        sb = ttk.Scrollbar(self.thumb_frame, orient="vertical",
                           command=self.thumb_canvas.yview)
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

        self.list_frame = tk.Frame(self.stu_stack, bg="#ffffff")
        self.list_frame.grid(row=0, column=0, sticky="nsew")
        self.list_frame.rowconfigure(0, weight=1)
        self.list_frame.columnconfigure(0, weight=1)
        self.stu_tree = ttk.Treeview(
            self.list_frame,
            columns=("pc", "ip", "seat", "state", "user", "time"),
            show="headings", height=8)
        for col, title, width in (("pc", "主机名", 130), ("ip", "IP", 120),
                                  ("seat", "座位", 60), ("state", "状态", 70),
                                  ("user", "用户", 110), ("time", "登录时间", 140)):
            self.stu_tree.heading(col, text=title)
            self.stu_tree.column(col, width=width, anchor="w", stretch=True)
        self.stu_tree.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(self.list_frame, orient="vertical",
                            command=self.stu_tree.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.stu_tree.configure(yscrollcommand=sb2.set)
        self.stu_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        foot = tk.Frame(stu, bg=C_PANEL)
        foot.grid(row=2, column=0, sticky="we", pady=(4, 0))
        tk.Label(foot, text="● 在线状态    ○ 离线状态    ■ 黑屏肃静",
                 bg=C_PANEL, fg=C_MUTED, font=(f, 9)).pack(side="left")
        self.lbl_clock = tk.Label(foot, text="已上课时间 : 00:00",
                                  bg=C_PANEL, fg=C_TEXT, font=(f, 9))
        self.lbl_clock.pack(side="right")

        right = tk.Frame(bottom, bg=C_PANEL)
        right.grid(row=0, column=2, sticky="nsew", padx=(2, 8), pady=4)
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        self._right_panel = right
        sel = ttk.LabelFrame(right, text="选中学生", padding=6)
        sel.grid(row=0, column=0, sticky="we")
        self.lbl_student_detail = ttk.Label(
            sel, text="用户：-  MAC：-\n登录时间：-", wraplength=240,
            justify="left")
        self.lbl_student_detail.pack(anchor="w")
        logf = ttk.LabelFrame(right, text="日志", padding=4)
        logf.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        logf.rowconfigure(0, weight=1)
        logf.columnconfigure(0, weight=1)
        self.log = LogPanel(logf)
        self.log.grid(row=0, column=0, sticky="nsew")
        ttk.Button(logf, text="清空", command=self.log.clear).grid(
            row=1, column=0, sticky="e", pady=(2, 0))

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

    def _toggle_right(self):
        self._right_visible = not self._right_visible
        if self._right_visible:
            self._right_panel.grid()
            self._bottom.columnconfigure(2, minsize=272)
            self._btn_hide.configure(text="收起")
        else:
            self._right_panel.grid_remove()
            self._bottom.columnconfigure(2, minsize=0)
            self._btn_hide.configure(text="展开")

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
            rec = self._cards.get(iid)
            if not rec:
                continue
            row, col = divmod(idx, cols)
            rec["frame"].grid(row=row, column=col, padx=7, pady=7, sticky="nw")

    def _draw_thumb_placeholder(self, cv, text):
        cv.delete("all")
        w = int(cv.cget("width"))
        h = int(cv.cget("height"))
        cx, cy = w // 2, h // 2
        cv.create_rectangle(cx - 28, cy - 22, cx + 28, cy + 18,
                            outline="#3d5a80", width=2)
        cv.create_line(cx - 10, cy + 18, cx + 10, cy + 18,
                       fill="#3d5a80", width=2)
        cv.create_line(cx, cy + 18, cx, cy + 24, fill="#3d5a80", width=2)
        cv.create_line(cx - 14, cy + 24, cx + 14, cy + 24,
                       fill="#3d5a80", width=2)
        cv.create_text(cx, cy - 3, text=text, fill="#9db8d9",
                       font=(self._family, 8), justify="center")

    def _ensure_card(self, iid):
        if iid in self._cards:
            return self._cards[iid]
        f = self._family
        card = tk.Frame(self.thumb_inner, bg=C_CARD, width=CARD_W, height=CARD_H,
                        highlightthickness=2, highlightbackground=C_BORDER, bd=0)
        card.grid_propagate(False)
        card.pack_propagate(False)
        hdr = tk.Frame(card, bg=C_CARD, height=24)
        hdr.pack(fill="x", padx=6, pady=(4, 0))
        hdr.pack_propagate(False)
        title = tk.Label(hdr, text="等待登录…", bg=C_CARD, fg=C_TEXT,
                         font=(f, 10, "bold"), anchor="w")
        title.pack(side="left", fill="x", expand=True)
        seat = tk.Label(hdr, text="", bg=C_CARD, fg=C_MUTED, font=(f, 8))
        seat.pack(side="right")
        cv = tk.Canvas(card, width=IMG_W, height=IMG_H, bg="#12233d",
                       highlightthickness=0, bd=0)
        cv.pack(padx=8, pady=(2, 2))
        self._draw_thumb_placeholder(cv, "等待缩略图")
        info = tk.Label(card, text="", bg=C_CARD, fg=C_MUTED, font=(f, 8),
                        anchor="w")
        info.pack(fill="x", padx=8)
        state = tk.Label(card, text="已连接", bg=C_CARD, fg=C_WARN,
                         font=(f, 8), anchor="w")
        state.pack(fill="x", padx=8)
        rec = {"frame": card, "hdr": hdr, "title": title, "seat": seat,
               "canvas": cv, "info": info, "state": state, "photo": None}
        self._cards[iid] = rec
        self._card_order.append(iid)
        for w in (card, hdr, title, seat, cv, info, state):
            w.bind("<Button-1>", lambda _e, p=iid: self._select_peer(p))
        return rec

    def _update_card(self, iid):
        rec = self._cards.get(iid)
        info = self._students.get(iid) or {}
        if not rec:
            return
        rec["title"].configure(text=info.get("pc") or "等待登录…")
        seat = info.get("seat")
        rec["seat"].configure(text=("座位 %s" % seat) if seat else "")
        rec["info"].configure(text="%s · %s" % (info.get("ip") or "-",
                                                   info.get("user") or "-"))
        if info.get("pc"):
            text = "● 在线 · 已登录"
            fg = C_ONLINE
        else:
            text = "● 已连接 · 等待登录"
            fg = C_WARN
        if info.get("thumb_time"):
            text += " · 缩略图 " + info["thumb_time"]
        rec["state"].configure(text=text, fg=fg)
        selected = iid in self._selected
        bg = "#fff4ea" if selected else C_CARD
        rec["frame"].configure(highlightbackground=(C_SELECT if selected else C_BORDER),
                               bg=bg)
        for key in ("hdr", "title", "seat", "info", "state"):
            rec[key].configure(bg=bg)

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
        """兼容旧调用：按官方功能名生成灰色未接入按钮。"""
        for col in range(columns):
            parent.columnconfigure(col, weight=1)
        for idx, text in enumerate(labels):
            ttk.Button(parent, text=text, state="disabled").grid(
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

    def start(self):
        if self.app.remote_ask('伪教师端', 'teacher --listen 0.0.0.0:9003'):
            return
        if self.server and self.server.running:
            self.log.log("已在运行", "warn")
            return
        try:
            opts = T.TeacherOptions(
                listen=self.v_listen.get().strip(),
                handshake=bool(self.v_hs.get()),
                handshake_gap=_num(self.v_gap, float, 0.05, "握手间隔"),
                teacher_ip=self.v_tip.get().strip() or None,
                student_ip=self.v_sip.get().strip() or None,
                student_name=self.v_sname.get().strip() or None,
                controller_port=_num(self.v_port, int, 8040, "控制端口"),
                policy=self._policy_mode(),
                heartbeat=_num(self.v_hb, float, 0, "缩略图刷新间隔"),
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
        )
        try:
            self.server.start()
        except Exception as exc:
            self.log.log("启动失败: %s" % exc, "err")
            self.server = None
            return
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
                    rec["frame"].destroy()
                except tk.TclError:
                    pass
        self._cards.clear()
        self._card_order.clear()
        if hasattr(self, "stu_tree"):
            for iid in list(self.stu_tree.get_children()):
                self.stu_tree.delete(iid)
        if hasattr(self, "lbl_student_state"):
            self.lbl_student_state.config(text="等待学生连接", foreground="#666666")
        if hasattr(self, "lbl_student_detail"):
            self.lbl_student_detail.config(text="用户：-  MAC：-\n登录时间：-")
        if hasattr(self, "lbl_total"):
            self.lbl_total.config(text="<0>")
        if hasattr(self, "lbl_online"):
            self.lbl_online.config(text="<0>")
        if hasattr(self, "lbl_empty"):
            self._reflow_cards()

    def _update_student_summary(self):
        total = len(self._online)
        logged = sum(1 for info in self._students.values() if info.get("pc"))
        if hasattr(self, "lbl_total"):
            self.lbl_total.config(text="<%d>" % total)
        if hasattr(self, "lbl_online"):
            self.lbl_online.config(text="<%d>" % logged)
        if not total:
            self.lbl_student_state.config(text="等待学生连接", foreground="#666666")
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
                    rec["frame"].destroy()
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

    def _on_student(self, info, peer):
        if self.server is None:
            return
        iid = self._peer_id(peer)
        old = self._students.get(iid) or {}
        merged = dict(info)
        merged["ip"] = merged.get("ip") or peer[0]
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
        # 默认缩略图视图：学生一登录就主动请求一张缩略图
        if self.server and self.server.clients:
            self.send_thumbnail()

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
            rec["photo"] = photo
            cv = rec["canvas"]
            cv.delete("all")
            cv.create_image(IMG_W // 2, IMG_H // 2, image=photo)
        else:
            rec["photo"] = None
            self._draw_thumb_placeholder(
                rec["canvas"], "已收到缩略图\n%.1f KB" % (len(data) / 1024.0))
        self._reflow_cards()
        self._update_card(iid)

    def _on_frame(self, direction, cmd, f1, f2, f3, payload, note=""):
        line = P.frame_line(">>" if direction == "out" else "<<", cmd, f1, f2, f3, payload)
        if note:
            line += " [" + note + "]"
        self.app.bg.post(lambda: self.log.log(line, "info"))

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

    def send_thumbnail(self):
        return self._send(0x59, 64, 0, b"", None, "请求缩略图（64×64）")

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
