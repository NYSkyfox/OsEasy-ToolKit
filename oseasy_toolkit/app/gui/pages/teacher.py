# -*- coding: utf-8 -*-
"""9003 教师页：伪教师服务端（监听 9003 + 广播 + 快捷/自定义帧发送）。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.domain.commands import commands9003 as Q
from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.proto9003 import teacher as T
from oseasy_toolkit.app.gui.common.widgets import LogPanel, labeled_entry


def _num(var, cast, default, name):
    """安全解析数字输入：空串取默认值，非法输入抛 ValueError（带中文说明）。

    R16：原来 float()/int() 裸解析，输错一个字符就抛 ValueError，Tk 只在控制台留
    traceback，用户点「启动 / 连接」毫无反应。现在统一报错到日志。
    """
    raw = (var.get() or "").strip()
    if not raw:
        return default
    try:
        return cast(raw)
    except (TypeError, ValueError):
        raise ValueError("%s 需要%s，当前是 %r" % (
            name, "整数" if cast is int else "数字", raw))


def _broadcast_mask(var):
    """「广播频道」填的是**频道号**（0=关）；7777 报文里的 channel 是掩码 1<<N。"""
    channel = _num(var, int, 0, "广播频道")
    if channel <= 0:
        return 0                    # 0 = 不发广播，别换算成 1<<0 = 1
    try:
        return CHANNEL.mask_of(channel)
    except ValueError as exc:
        raise ValueError("广播频道：%s" % exc)


class TeacherTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.server = None
        self._build()

    def _build(self):
        left = ttk.LabelFrame(self, text="服务端", padding=6)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 6))
        self.v_listen = tk.StringVar(value="0.0.0.0:9003")
        self.v_tip = tk.StringVar(value=P.local_ip())
        self.v_sip = tk.StringVar(value="0.0.0.0")
        self.v_sname = tk.StringVar(value="student")
        self.v_port = tk.StringVar(value="8040")
        # 三个周期都从「上次用的值」起（存于 prefs.json 的 timing 段）
        from oseasy_toolkit.features.preferences import timing
        self._timing = timing
        from oseasy_toolkit.app.gui.common.interval import fmt_interval
        self._fmt = fmt_interval
        self.v_hb = tk.StringVar(value=fmt_interval(timing.get("fake9003.heartbeat_s")))
        self.v_dur = tk.StringVar(value="0")
        self.v_gap = tk.StringVar(value=fmt_interval(timing.get("fake9003.handshake_s")))
        self.v_bch = tk.StringVar(value="0")
        self.v_bint = tk.StringVar(value=fmt_interval(timing.get("fake9003.broadcast_s")))
        rows = [("监听", self.v_listen), ("教师 IP", self.v_tip), ("学生 IP", self.v_sip),
                ("学生名", self.v_sname), ("控制端口", self.v_port),
                ("心跳秒", self.v_hb), ("持续秒(0=不限)", self.v_dur),
                ("握手间隔", self.v_gap), ("广播频道(0=关)", self.v_bch),
                ("广播间隔", self.v_bint)]
        for i, (label, var) in enumerate(rows):
            labeled_entry(left, label, var, width=18, row=i)
        self.v_hs = tk.BooleanVar(value=True)
        self.v_pol = tk.StringVar(value="none")
        self.v_once = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text="启动时握手", variable=self.v_hs).grid(row=len(rows), column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(left, text="策略").grid(row=len(rows) + 1, column=0, sticky="w")
        ttk.Combobox(left, textvariable=self.v_pol, values=["none", "clear", "default"],
                     state="readonly", width=8).grid(row=len(rows) + 1, column=1, sticky="w")
        ttk.Checkbutton(left, text="单会话后退出", variable=self.v_once).grid(row=len(rows) + 2, column=0, columnspan=2, sticky="w")
        btns = ttk.Frame(left)
        btns.grid(row=len(rows) + 3, column=0, columnspan=2, sticky="we", pady=(6, 0))
        ttk.Button(btns, text="启动", command=self.start).pack(side="left")
        ttk.Button(btns, text="停止", command=self.stop).pack(side="left", padx=4)
        self.lbl_state = ttk.Label(left, text="未启动", foreground="#666666")
        self.lbl_state.grid(row=len(rows) + 4, column=0, columnspan=2, sticky="w")

        mid = ttk.LabelFrame(self, text="发送", padding=6)
        mid.grid(row=0, column=1, sticky="nsew", padx=(0, 6))
        self.v_cmd = tk.StringVar(value=Q.QUICK_COMMANDS[0][1])
        ttk.Label(mid, text="快捷命令").grid(row=0, column=0, sticky="w")
        self.cb_cmd = ttk.Combobox(mid, textvariable=self.v_cmd, state="readonly", width=28,
                                   values=[q[1] for q in Q.QUICK_COMMANDS])
        self.cb_cmd.grid(row=0, column=1, sticky="we", pady=2)
        self.v_text = tk.StringVar(value="hello")
        self.v_path = tk.StringVar(value=r"C:\Windows")
        self.v_para = tk.StringVar(value="echo test")
        labeled_entry(mid, "文本", self.v_text, width=26, row=1)
        labeled_entry(mid, "路径", self.v_path, width=26, row=2)
        labeled_entry(mid, "命令参数", self.v_para, width=26, row=3)
        ttk.Button(mid, text="发送快捷帧", command=self.send_quick).grid(row=4, column=0, columnspan=2, sticky="we", pady=4)

        custom = ttk.LabelFrame(mid, text="自定义帧", padding=6)
        custom.grid(row=5, column=0, columnspan=2, sticky="we", pady=(6, 0))
        self.v_ccmd = tk.StringVar(value="0x18")
        self.v_f1 = tk.StringVar(value="0")
        self.v_f2 = tk.StringVar(value="0")
        self.v_f3 = tk.StringVar(value="")
        labeled_entry(custom, "cmd", self.v_ccmd, width=8, row=0)
        labeled_entry(custom, "f1", self.v_f1, width=6, row=1)
        labeled_entry(custom, "f2", self.v_f2, width=6, row=2)
        labeled_entry(custom, "f3(空=长度)", self.v_f3, width=6, row=3)
        self.v_mode = tk.StringVar(value="utf16")
        ttk.Combobox(custom, textvariable=self.v_mode, values=["utf16", "utf8", "hex"],
                     state="readonly", width=8).grid(row=4, column=1, sticky="w")
        self.v_payload = tk.StringVar(value="")
        labeled_entry(custom, "载荷", self.v_payload, width=24, row=5)
        ttk.Button(custom, text="发送自定义帧", command=self.send_custom).grid(row=6, column=0, columnspan=2, sticky="we", pady=4)

        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=2, sticky="nsew")
        self.log = LogPanel(right)
        self.log.pack(fill="both", expand=True)
        ttk.Button(right, text="清空", command=self.log.clear).pack(anchor="e", pady=2)

        self.rowconfigure(0, weight=1)
        # 中间列也给权重：原来只有日志列拉伸，日志独占一半宽度、两张表单被挤在左侧
        self.columnconfigure(1, weight=1)
        self.columnconfigure(2, weight=2)

    # ---- 控制 ----------------------------------------------------------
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
                policy=self.v_pol.get(),
                heartbeat=_num(self.v_hb, float, 0, "心跳秒"),
                duration=_num(self.v_dur, float, 0, "持续秒"),
                once=bool(self.v_once.get()),
                broadcast_channel=_broadcast_mask(self.v_bch),
                broadcast_interval=_num(self.v_bint, float, 3, "广播间隔"),
            )
            # 记成默认值：下次打开这一页还是同样的周期
            self._timing.set_value("fake9003.heartbeat_s", opts.heartbeat)
            self._timing.set_value("fake9003.handshake_s", opts.handshake_gap)
            self._timing.set_value("fake9003.broadcast_s", opts.broadcast_interval)
        except ValueError as exc:
            self.log.log("参数错误: %s" % exc, "err")
            return
        self.server = T.TeacherServer(
            opts,
            on_log=lambda text, tag="info": self.app.bg.post(lambda: self.log.log(text, tag)),
            on_frame=self._on_frame,
            on_session=lambda peer, up: self.app.bg.post(
                lambda: self.lbl_state.config(text="学生 %s:%d %s" % (peer[0], peer[1], "在线" if up else "离线"))),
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
        self.lbl_state.config(text="已停止", foreground="#666666")
        self.log.log("已停止", "info")

    def shutdown(self):
        """退出钩子（R36）：停掉教师端服务端与广播/会话线程。"""
        self.stop()

    def _on_frame(self, direction, cmd, f1, f2, f3, payload, note=""):
        line = P.frame_line(">>" if direction == "out" else "<<", cmd, f1, f2, f3, payload)
        if note:
            line += " [" + note + "]"
        self.app.bg.post(lambda: self.log.log(line, "info"))

    # ---- 发送 ----------------------------------------------------------
    def send_quick(self):
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return
        key = Q.QUICK_BY_KEY.get(self._quick_key())
        if key is None:
            return
        _k, label, cmd, f1, f2, builder = key
        try:
            payload = T.build_payload(builder, text=self.v_text.get(), path=self.v_path.get(),
                                      para=self.v_para.get(), teacher_ip=self.v_tip.get(),
                                      ip=self.v_sip.get(), name=self.v_sname.get(),
                                      controller_port=_num(self.v_port, int, 8040, "控制端口"))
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
        if not (self.server and self.server.clients):
            self.log.log("没有学生连接", "err")
            return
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
            self.server.send(cmd, f1, f2, f3, payload)
        except Exception as exc:
            self.log.log("自定义帧失败: %s" % exc, "err")

