# -*- coding: utf-8 -*-
"""伪学生端页：用 9003 协议连接教师端（上报身份、回传缩略图、接收 9100 文件）。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.proto9003 import student as S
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


class StudentTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.client = None
        self.receiver = None
        self._connecting = False
        self._refresh_pending = False
        self._build()

    def _build(self):
        left = ttk.LabelFrame(self, text="连接", padding=6)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 6))
        self.v_server = tk.StringVar(value="127.0.0.1:9003")
        self.v_ip = tk.StringVar(value=P.local_ip())
        self.v_user = tk.StringVar(value=P.local_user())
        self.v_pc = tk.StringVar(value=P.local_hostname())
        self.v_mac = tk.StringVar(value=P.local_mac())
        self.v_seat = tk.StringVar(value="10")
        self.v_hb = tk.StringVar(value="0")
        self.v_jpeg = tk.StringVar(value="")
        for i, (label, var) in enumerate([("服务器", self.v_server), ("IP", self.v_ip),
                                          ("用户", self.v_user), ("机器名", self.v_pc),
                                          ("MAC", self.v_mac), ("座位", self.v_seat),
                                          ("心跳秒(0=关)", self.v_hb), ("JPEG 路径", self.v_jpeg)]):
            labeled_entry(left, label, var, width=22, row=i)
        ttk.Button(left, text="浏览…", command=self._pick_jpeg).grid(row=7, column=2, padx=4)
        self.v_exec = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text="允许执行 0x0D 命令（危险）", variable=self.v_exec).grid(
            row=8, column=0, columnspan=3, sticky="w", pady=2)
        btns = ttk.Frame(left)
        btns.grid(row=9, column=0, columnspan=3, sticky="we", pady=4)
        self.btn_connect = ttk.Button(btns, text="连接", command=self.connect)
        self.btn_connect.pack(side="left")
        self.btn_disconnect = ttk.Button(btns, text="断开", command=self.disconnect,
                                         state="disabled")
        self.btn_disconnect.pack(side="left", padx=4)
        self.lbl_state = ttk.Label(left, text="未连接", foreground="#666666")
        self.lbl_state.grid(row=10, column=0, columnspan=3, sticky="w")
        self.v_rxdir = tk.StringVar(value=os.path.abspath("received"))
        ttk.Label(left, text="9100 接收目录").grid(row=11, column=0, sticky="w")
        ttk.Entry(left, textvariable=self.v_rxdir, width=22).grid(row=11, column=1, columnspan=2, sticky="we")
        # R17：启动/停止成对出现，否则 9100 被占住后只能重启程序
        rx_bar = ttk.Frame(left)
        rx_bar.grid(row=12, column=0, columnspan=3, sticky="we", pady=2)
        self.btn_rx_start = ttk.Button(rx_bar, text="启动文件接收", command=self.start_receiver)
        self.btn_rx_start.pack(side="left")
        self.btn_rx_stop = ttk.Button(rx_bar, text="停止接收", command=self.stop_receiver,
                                      state="disabled")
        self.btn_rx_stop.pack(side="left", padx=4)
        # 自动重连的等待时间：就摆在接收按钮旁边
        from oseasy_toolkit.app.gui.common.interval import IntervalField
        IntervalField(rx_bar, "student.reconnect_ms", label="重连",
                      on_error=lambda m: self.log.log(m, "warn")).pack(side="left", padx=(8, 0))

        mid = ttk.LabelFrame(self, text="状态", padding=6)
        mid.grid(row=0, column=1, sticky="nsew", padx=(0, 6))
        self.seen = tk.StringVar(value="")
        ttk.Label(mid, text="已收命令").pack(anchor="w")
        self.tree = ttk.Treeview(mid, columns=("cmd", "name", "count"), show="headings", height=12)
        for col, w in (("cmd", 70), ("name", 240), ("count", 60)):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=w, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=4)
        ttk.Label(mid, textvariable=self.seen, foreground="#1f4e79").pack(anchor="w")

        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=2, sticky="nsew")
        self.log = LogPanel(right)
        self.log.pack(fill="both", expand=True)
        ttk.Button(right, text="清空", command=self.log.clear).pack(anchor="e", pady=2)

        self.rowconfigure(0, weight=1)
        # 状态表（已收命令）比日志重要：原来只有日志列拉伸，空日志占了 40% 宽度
        self.columnconfigure(1, weight=2)
        self.columnconfigure(2, weight=1)

    def _pick_jpeg(self):
        path = filedialog.askopenfilename(filetypes=[("JPEG", "*.jpg *.jpeg"), ("All", "*.*")])
        if path:
            self.v_jpeg.set(path)

    # ---- 连接 ----------------------------------------------------------
    def connect(self):
        if self.app.remote_ask('伪学生端', 'student --server 127.0.0.1:9003'):
            return
        if self.client or self._connecting:
            self.log.log("已连接" if self.client else "正在连接中…", "warn")
            return
        from oseasy_toolkit.features.preferences import timing
        try:
            opts = S.StudentOptions(
                server=self.v_server.get().strip(),
                ip=self.v_ip.get().strip(), user=self.v_user.get().strip(),
                pc=self.v_pc.get().strip(), mac=self.v_mac.get().strip(),
                seat=_num(self.v_seat, int, 10, "座位"),
                heartbeat=_num(self.v_hb, float, 0, "心跳秒"),
                jpeg_path=self.v_jpeg.get().strip() or None,
                allow_exec=bool(self.v_exec.get()),
                reconnect_ms=timing.get_int("student.reconnect_ms"),
            )
        except ValueError as exc:
            self.log.log("参数错误: %s" % exc, "err")
            return
        client = S.StudentClient(
            opts,
            on_log=lambda text, tag="info": self.app.bg.post(lambda: self.log.log(text, tag)),
            on_frame=self._on_frame,
            on_state=lambda **kw: self.app.bg.post(lambda: self._set_state(**kw)),
        )
        self.client = client
        self._connecting = True
        # R15：StudentClient.start() 内部 create_connection(timeout=5)，目标不可达时
        # 主线程会假死 5 秒（Windows 标「未响应」）。改后台线程 + 回主线程切状态。
        self.lbl_state.config(text="连接中… %s" % opts.server, foreground="#b26a00")
        self.btn_connect.config(state="disabled")
        self.btn_disconnect.config(state="normal")
        self.log.log("正在连接 %s …" % opts.server, "info")
        self.app.bg.submit(client.start,
                           on_done=lambda _c: self._connected(client, opts),
                           on_error=lambda exc: self._connect_failed(client, exc))

    def _connected(self, client, opts):
        self._connecting = False
        if self.client is not client:
            # 连接期间用户点了「断开」：立刻回收这个连接，不再改界面状态
            self.app.bg.submit(client.stop, on_done=lambda _r: None,
                               on_error=lambda e: self.log.log("回收连接失败: %s" % e, "err"))
            return
        self._set_state(True, opts.server)
        self.log.log("已连接 %s" % opts.server, "done")

    def _connect_failed(self, client, exc):
        self._connecting = False
        if self.client is client:
            self.client = None
        self.btn_connect.config(state="normal")
        self.btn_disconnect.config(state="disabled")
        self._set_state(False)
        self.log.log("连接失败: %s" % exc, "err")

    def _set_state(self, connected=False, server=None):
        text = "已连接"
        if connected and server:
            text = "已连接 %s" % server
        self.lbl_state.config(text=text if connected else "已断开",
                              foreground="#1e7b34" if connected else "#666666")

    def disconnect(self):
        self._connecting = False
        client, self.client = self.client, None
        if client is not None:
            try:
                client.stop()          # 只置事件 + 关 socket，不等待，可在主线程调用
            except Exception as exc:
                self.log.log("断开失败: %s" % exc, "err")
        self.stop_receiver()
        self.btn_connect.config(state="normal")
        self.btn_disconnect.config(state="disabled")
        self._set_state(False)

    def shutdown(self):
        """退出钩子（R36）：断开学生端连接并停掉 9100 文件接收端。"""
        self.disconnect()

    # ---- 帧与刷新 ------------------------------------------------------
    def _on_frame(self, direction, cmd, f1, f2, f3, payload, note=""):
        line = P.frame_line("<<" if direction == "in" else ">>", cmd, f1, f2, f3, payload)
        self.app.bg.post(lambda: self.log.log(line, "info"))
        # R18：脏标记合并。每帧都排一次全表 delete+insert 会把自己拖慢，仅在
        # 没有挂起刷新时排一次。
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

    # ---- 9100 文件接收 -------------------------------------------------
    def start_receiver(self, retry=True):
        if self.receiver:
            self.log.log("接收端已启动", "warn")
            return
        rx = S.FileReceiver(
            port=9100, out_dir=self.v_rxdir.get().strip() or "received",
            on_log=lambda text, tag="info": self.app.bg.post(lambda: self.log.log(text, tag)))
        try:
            rx.start()
        except OSError as exc:
            # 服务层 stop() 之后，accept 线程最多还要 0.5s 才退出监听（它有 0.5s 超时），
            # 这段时间端口仍被占。自动重试一次，用户「停止→立刻启动」不会直接报错。
            if retry:
                self.log.log("9100 尚未释放（%s），0.6s 后自动重试一次" % exc, "warn")
                from oseasy_toolkit.features.preferences import timing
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

    def stop_receiver(self):
        rx, self.receiver = self.receiver, None
        if rx is not None:
            try:
                rx.stop()
            except Exception as exc:
                self.log.log("停止接收失败: %s" % exc, "err")
            self.log.log("9100 接收端已停止", "info")
        self.btn_rx_start.config(state="normal")
        self.btn_rx_stop.config(state="disabled")
