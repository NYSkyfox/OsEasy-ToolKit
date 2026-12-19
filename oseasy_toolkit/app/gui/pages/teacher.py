# -*- coding: utf-8 -*-
"""9003 教师页：伪教师服务端 + 面向业务的常用功能/行为管控/高级自定义帧。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.domain.commands import commands9003 as Q
from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.proto9003 import teacher as T
from oseasy_toolkit.features.proto9003 import policy as POL
from oseasy_toolkit.app.gui.common.widgets import LogPanel, labeled_entry

POLICY_CHOICES = {"不发送": "none", "解除行为管控": "clear", "默认策略": "default"}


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
        self._student_labels = {}
        self._build()

    # ================================================================ 构建
    def _build(self):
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
        self.v_para = tk.StringVar(value="echo test")
        self.v_black_text = tk.StringVar(value="手动解锁")
        # 行为管控业务字段
        self.v_preset = tk.StringVar(value=POL.PRESETS[0])
        self.v_net = tk.StringVar(value=POL.NET_MODES[0])
        self.v_app_mode = tk.StringVar(value=POL.APP_MODES[0])
        self.v_app_act = tk.StringVar(value=POL.APP_ACTIONS[0])
        self.v_usb = tk.StringVar(value=POL.USB_MODES[0])
        self.v_fbd = tk.StringVar(value=POL.FBD_MODES[0])
        self.v_tipinfo = tk.StringVar(value=POL.DEFAULT_TIP)
        # 高级自定义帧
        self.v_ccmd = tk.StringVar(value="0x18")
        self.v_f1 = tk.StringVar(value="0")
        self.v_f2 = tk.StringVar(value="0")
        self.v_f3 = tk.StringVar(value="")
        self.v_mode = tk.StringVar(value="utf16")
        self.v_payload = tk.StringVar(value="")
        # 兼容旧脚本/测试的快捷命令变量（界面上不暴露原始命令号）
        self.v_cmd = tk.StringVar(value=Q.QUICK_COMMANDS[0][1])

        self.columnconfigure(1, weight=1)
        self.columnconfigure(2, weight=2)
        self.rowconfigure(0, weight=1)

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 6))
        srv = ttk.LabelFrame(left, text="连接与监听", padding=8)
        srv.pack(fill="x")
        labeled_entry(srv, "监听地址", self.v_listen, width=18, row=0)
        labeled_entry(srv, "教师 IP", self.v_tip, width=18, row=1)
        ttk.Checkbutton(srv, text="连接后自动握手", variable=self.v_hs).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(4, 2))
        btns = ttk.Frame(srv)
        btns.grid(row=3, column=0, columnspan=2, sticky="we", pady=(4, 0))
        ttk.Button(btns, text="启动", command=self.start).pack(side="left")
        ttk.Button(btns, text="停止", command=self.stop).pack(side="left", padx=(4, 0))
        self.lbl_state = ttk.Label(srv, text="未启动", foreground="#666666")
        self.lbl_state.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))

        stu = ttk.LabelFrame(left, text="在线学生", padding=8)
        stu.pack(fill="x", pady=(8, 0))
        stu.columnconfigure(1, weight=1)
        self.lbl_student_state = ttk.Label(stu, text="等待学生连接",
                                           foreground="#666666")
        self.lbl_student_state.grid(row=0, column=0, columnspan=2, sticky="w",
                                    pady=(0, 4))
        fields = (("主机名", "pc"), ("用户", "user"), ("IP", "ip"),
                  ("MAC", "mac"), ("座位", "seat"), ("登录时间", "time"))
        for idx, (title, key) in enumerate(fields, start=1):
            ttk.Label(stu, text=title).grid(row=idx, column=0, sticky="w", pady=1)
            lbl = ttk.Label(stu, text="-")
            lbl.grid(row=idx, column=1, sticky="w", padx=(8, 0), pady=1)
            self._student_labels[key] = lbl

        center = ttk.Notebook(self)
        center.grid(row=0, column=1, sticky="nsew", padx=(0, 6))
        self.nb = center
        common = ttk.Frame(center, padding=8)
        control = ttk.Frame(center, padding=8)
        advanced = ttk.Frame(center, padding=8)
        center.add(common, text="常用功能")
        center.add(control, text="行为管控")
        center.add(advanced, text="高级 / 自定义帧")

        # ---- 常用功能：会话控制 ----
        conn = ttk.LabelFrame(common, text="会话控制", padding=8)
        conn.pack(fill="x")
        for col in range(4):
            conn.columnconfigure(col, weight=1)
        conn_btns = (("发送握手", self.send_handshake),
                     ("请求学生身份", self.send_identity_request),
                     ("开启功能", self.send_enable),
                     ("发送会话配置", self.send_config))
        for idx, (text, cb) in enumerate(conn_btns):
            ttk.Button(conn, text=text, command=cb).grid(
                row=0, column=idx, sticky="we", padx=2, pady=2)

        # ---- 常用功能：屏幕与课堂 ----
        screen = ttk.LabelFrame(common, text="屏幕与课堂", padding=8)
        screen.pack(fill="x", pady=(8, 0))
        for col in range(3):
            screen.columnconfigure(col, weight=1)
        screen_btns = (("请求缩略图", self.send_thumbnail),
                       ("黑屏肃静", lambda: self.send_black(True)),
                       ("解除黑屏", lambda: self.send_black(False)),
                       ("锁定键盘", lambda: self.send_keyboard(True)),
                       ("解锁键盘", lambda: self.send_keyboard(False)),
                       ("结束考试", self.send_exam_end))
        for idx, (text, cb) in enumerate(screen_btns):
            ttk.Button(screen, text=text, command=cb).grid(
                row=idx // 3, column=idx % 3, sticky="we", padx=2, pady=2)
        labeled_entry(screen, "黑屏提示语", self.v_black_text, width=24, row=2)

        # ---- 常用功能：消息与命令 ----
        msg = ttk.LabelFrame(common, text="消息与命令", padding=8)
        msg.pack(fill="x", pady=(8, 0))
        msg.columnconfigure(1, weight=1)
        ttk.Label(msg, text="文本消息").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(msg, textvariable=self.v_text).grid(row=0, column=1, sticky="we",
                                                     padx=(0, 6), pady=2)
        ttk.Button(msg, text="发送消息", command=self.send_text).grid(
            row=0, column=2, pady=2)
        ttk.Label(msg, text="远程命令").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(msg, textvariable=self.v_para).grid(row=1, column=1, sticky="we",
                                                     padx=(0, 6), pady=2)
        ttk.Button(msg, text="执行命令", command=self.send_command).grid(
            row=1, column=2, pady=2)
        ttk.Label(msg, text="目录查询").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(msg, textvariable=self.v_path).grid(row=2, column=1, sticky="we",
                                                     padx=(0, 6), pady=2)
        ttk.Button(msg, text="查询目录", command=self.send_path_query).grid(
            row=2, column=2, pady=2)

        # ---- 行为管控 ----
        pol = ttk.LabelFrame(control, text="行为管控策略", padding=8)
        pol.pack(fill="both", expand=True)
        pol.columnconfigure(1, weight=1)
        pol.rowconfigure(5, weight=1)
        ttk.Label(pol, text="常用方案").grid(row=0, column=0, sticky="w", pady=2)
        self.cb_preset = ttk.Combobox(pol, textvariable=self.v_preset,
                                      values=list(POL.PRESETS), state="readonly",
                                      width=20)
        self.cb_preset.grid(row=0, column=1, sticky="w", pady=2)
        self.cb_preset.bind("<<ComboboxSelected>>", lambda _e: self._apply_preset())
        ttk.Button(pol, text="重置", command=self._reset_policy).grid(
            row=0, column=3, sticky="e", pady=2)
        ttk.Label(pol, text="网络管控").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Combobox(pol, textvariable=self.v_net, values=list(POL.NET_MODES),
                     state="readonly", width=18).grid(row=1, column=1, sticky="w", pady=2)
        ttk.Label(pol, text="程序管控").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Combobox(pol, textvariable=self.v_app_mode, values=list(POL.APP_MODES),
                     state="readonly", width=14).grid(row=2, column=1, sticky="w", pady=2)
        ttk.Label(pol, text="程序动作").grid(row=2, column=2, sticky="w", padx=(8, 4), pady=2)
        ttk.Combobox(pol, textvariable=self.v_app_act, values=list(POL.APP_ACTIONS),
                     state="readonly", width=10).grid(row=2, column=3, sticky="w", pady=2)
        ttk.Label(pol, text="USB 管控").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Combobox(pol, textvariable=self.v_usb, values=list(POL.USB_MODES),
                     state="readonly", width=14).grid(row=3, column=1, sticky="w", pady=2)
        ttk.Label(pol, text="外设开关").grid(row=3, column=2, sticky="w", padx=(8, 4), pady=2)
        ttk.Combobox(pol, textvariable=self.v_fbd, values=list(POL.FBD_MODES),
                     state="readonly", width=10).grid(row=3, column=3, sticky="w", pady=2)
        ttk.Label(pol, text="程序限制列表（每行一个程序路径）").grid(
            row=4, column=0, columnspan=4, sticky="w", pady=(6, 2))
        self.txt_apps = tk.Text(pol, height=4, wrap="none")
        self.txt_apps.grid(row=5, column=0, columnspan=4, sticky="nsew")
        self.txt_apps.bind("<KeyRelease>", lambda _e: self._update_policy_preview())
        ttk.Label(pol, text="网页拦截提示").grid(row=6, column=0, sticky="w", pady=2)
        ttk.Entry(pol, textvariable=self.v_tipinfo).grid(
            row=6, column=1, columnspan=3, sticky="we", pady=2)
        self.lbl_policy_preview = ttk.Label(pol, text="", foreground="#1f4e79",
                                            wraplength=520, justify="left")
        self.lbl_policy_preview.grid(row=7, column=0, columnspan=4, sticky="w",
                                     pady=(6, 4))
        pol_btns = ttk.Frame(pol)
        pol_btns.grid(row=8, column=0, columnspan=4, sticky="e", pady=(0, 2))
        ttk.Button(pol_btns, text="发送行为管控策略",
                   command=self.send_policy).pack(side="right")
        for _var in (self.v_net, self.v_app_mode, self.v_app_act, self.v_usb,
                     self.v_fbd):
            _var.trace_add("write", lambda *_a: self._update_policy_preview())
        self._update_policy_preview()

        # ---- 高级 / 自定义帧 ----
        srvf = ttk.LabelFrame(advanced, text="服务端参数", padding=8)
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

        custom = ttk.LabelFrame(advanced, text="自定义帧", padding=8)
        custom.pack(fill="x", pady=(8, 0))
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

        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=2, sticky="nsew")
        self.log = LogPanel(right)
        self.log.pack(fill="both", expand=True)
        ttk.Button(right, text="清空", command=self.log.clear).pack(anchor="e", pady=2)

    # ================================================================ 控制
    def _policy_mode(self):
        raw = (self.v_pol.get() or "").strip()
        return POLICY_CHOICES.get(raw, raw or "none")

    def start(self):
        if self.app.remote_ask('9003 教师端', 'teacher --listen 0.0.0.0:9003'):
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
        self._reset_student_labels()
        self.server = T.TeacherServer(
            opts,
            on_log=lambda text, tag="info": self.app.bg.post(lambda: self.log.log(text, tag)),
            on_frame=self._on_frame,
            on_session=lambda peer, up: self.app.bg.post(
                lambda: self._on_session(peer, up)),
            on_student=lambda info, peer: self.app.bg.post(
                lambda: self._on_student(info, peer)),
        )
        try:
            self.server.start()
        except Exception as exc:
            self.log.log("启动失败: %s" % exc, "err")
            self.server = None
            return
        self.lbl_state.config(text="监听中 %s" % opts.listen, foreground="#1e7b34")
        self.log.log("教师端已启动 %s" % opts.listen, "done")

    def stop(self):
        if self.server:
            self.server.stop()
            self.server = None
        self._online.clear()
        self._reset_student_labels()
        self.lbl_state.config(text="已停止", foreground="#666666")
        self.log.log("已停止", "info")

    def shutdown(self):
        """退出钩子（R36）：停掉教师端服务端与广播/会话线程。"""
        self.stop()

    def _reset_student_labels(self):
        for key in self._student_labels:
            self._student_labels[key].config(text="-")
        if hasattr(self, "lbl_student_state"):
            self.lbl_student_state.config(text="等待学生连接", foreground="#666666")

    def _on_session(self, peer, up):
        if up:
            self._online.add(peer)
            self.lbl_student_state.config(
                text="已连接 %d 台学生" % len(self._online), foreground="#1e7b34")
        else:
            self._online.discard(peer)
            if self._online:
                self.lbl_student_state.config(
                    text="已连接 %d 台学生" % len(self._online),
                    foreground="#1e7b34")
            else:
                self._reset_student_labels()

    def _on_student(self, info, peer):
        for key in ("pc", "user", "ip", "mac", "seat", "time"):
            self._student_labels[key].config(text=info.get(key) or "-")
        name = info.get("pc") or info.get("ip") or "未知"
        self.lbl_student_state.config(text="学生已登录：%s" % name,
                                      foreground="#1e7b34")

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
        payload = P.remote_command_payload(
            path=r"C:\Windows\System32\cmd.exe", para=para, tag=0)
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
