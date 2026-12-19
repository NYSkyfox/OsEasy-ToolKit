# -*- coding: utf-8 -*-
"""伪学生端页：按本机频道自动建议教师机，并从已获取的教师机列表中选择连接。

页面从启动扫描缓存读取频道与教师机列表：顶部显示当前频道建议的教师机，教师机行是
只读下拉（频道 + 教师机IP），默认选中当前频道对应的教师机。端口与手动指定教师机收在
「高级设置」里；身份参数自动取本机系统信息（机器名/用户/IP/MAC）。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features.preferences import timing
from oseasy_toolkit.features.proto9003 import student as S
from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.widgets import LogPanel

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


class StudentTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.client = None
        self.receiver = None
        self._connecting = False
        self._refresh_pending = False
        self._suggested_ip = ""
        self._auto_info = {}
        self._teacher_entries = []
        self._teacher_displays = []
        self._teacher_map = {}
        self._teacher_user_selected = False
        self._build()
        self.refresh_auto()

    # ================================================================ 构建
    def _build(self):
        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        # 本机身份参数由系统自动提供，不在主界面要求手填；仍保留变量供测试/截图注入。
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

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="nsw", padx=(0, 8))
        left.columnconfigure(0, weight=1)

        # ---- 连接教师机（自动读取缓存） ----
        conn = ttk.LabelFrame(left, text="连接教师机", padding=10)
        conn.grid(row=0, column=0, sticky="we")
        conn.columnconfigure(1, weight=1)
        ttk.Label(conn, text="本机频道").grid(row=0, column=0, sticky="w", pady=2)
        self.lbl_channel = ttk.Label(conn, text="-")
        self.lbl_channel.grid(row=0, column=1, sticky="w", padx=(8, 0), pady=2)
        self.lbl_suggest = ttk.Label(conn, text="建议的教师机：未发现",
                                     foreground="#b26a00")
        self.lbl_suggest.grid(row=0, column=2, sticky="e", padx=(12, 0), pady=2)
        ttk.Label(conn, text="教师机").grid(row=1, column=0, sticky="w", pady=2)
        self.cbo_teacher = ttk.Combobox(conn, textvariable=self.v_teacher,
                                        state="readonly", width=28)
        self.cbo_teacher.grid(row=1, column=1, columnspan=2, sticky="we",
                              padx=(8, 0), pady=2)
        self.cbo_teacher.bind("<<ComboboxSelected>>", self._on_teacher_selected)
        ttk.Label(conn, text="下拉列表来自启动扫描结果；默认选中当前频道的教师机，可在高级设置中改端口或手动指定。",
                  foreground="#666666", wraplength=360, justify="left").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(4, 4))

        btns = ttk.Frame(conn)
        btns.grid(row=3, column=0, columnspan=3, sticky="we", pady=(10, 0))
        self.btn_connect = ttk.Button(btns, text="连接教师端", command=self.connect)
        self.btn_connect.pack(side="left")
        self.btn_disconnect = ttk.Button(btns, text="断开", command=self.disconnect,
                                         state="disabled")
        self.btn_disconnect.pack(side="left", padx=(6, 0))
        self.lbl_state = ttk.Label(conn, text="● 未连接", foreground="#666666")
        self.lbl_state.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))

        # ---- 本机身份（只读） ----
        ident = ttk.LabelFrame(left, text="本机身份", padding=10)
        ident.grid(row=1, column=0, sticky="we", pady=(8, 0))
        ident.columnconfigure(1, weight=1)
        for idx, (title, var) in enumerate((("机器名", self.v_pc),
                                            ("用户", self.v_user),
                                            ("IP", self.v_ip),
                                            ("MAC", self.v_mac),
                                            ("座位", self.v_seat))):
            ttk.Label(ident, text=title).grid(row=idx, column=0, sticky="w", pady=2)
            ttk.Label(ident, textvariable=var).grid(row=idx, column=1, sticky="w",
                                                    padx=(8, 0), pady=2)
        ttk.Label(ident, text="自动读取本机系统信息，无需手动填写。",
                  foreground="#666666").grid(row=5, column=0, columnspan=2,
                                              sticky="w", pady=(4, 0))

        # ---- 高级设置（默认收起） ----
        self.chk_adv = ttk.Checkbutton(left, text="高级设置", variable=self.v_adv,
                                       command=self._sync_adv)
        self.chk_adv.grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.adv = ttk.Frame(left)
        self.adv.grid(row=3, column=0, sticky="we", pady=(4, 0))
        self.adv.columnconfigure(1, weight=1)
        ttk.Label(self.adv, text="座位").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(self.adv, textvariable=self.v_seat, width=6).grid(
            row=0, column=1, sticky="w", padx=(8, 0), pady=2)
        ttk.Label(self.adv, text="教师机端口").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(self.adv, textvariable=self.v_port, width=6).grid(
            row=1, column=1, sticky="w", padx=(8, 0), pady=2)
        self.chk_manual = ttk.Checkbutton(self.adv, text="手动指定教师机",
                                          variable=self.v_manual,
                                          command=self._sync_manual)
        self.chk_manual.grid(row=2, column=0, columnspan=3, sticky="w", pady=2)
        self.row_manual = ttk.Frame(self.adv)
        self.row_manual.grid(row=3, column=0, columnspan=3, sticky="we", pady=(2, 2))
        ttk.Label(self.row_manual, text="教师机地址").pack(side="left")
        self.e_manual = ttk.Entry(self.row_manual, textvariable=self.v_manual_target,
                                  width=20)
        self.e_manual.pack(side="left", fill="x", expand=True, padx=(6, 0))
        self.row_manual.grid_remove()
        self.chk_jpeg = ttk.Checkbutton(self.adv, text="启用固定缩略图",
                                        variable=self.v_use_jpeg,
                                        command=self._sync_jpeg)
        self.chk_jpeg.grid(row=4, column=0, columnspan=3, sticky="w", pady=2)
        ttk.Label(self.adv, text="固定缩略图 JPEG").grid(row=5, column=0, sticky="w", pady=2)
        self.e_jpeg = ttk.Entry(self.adv, textvariable=self.v_jpeg, width=20)
        self.e_jpeg.grid(row=5, column=1, sticky="we", padx=(8, 0), pady=2)
        self.btn_jpeg = ttk.Button(self.adv, text="浏览…", command=self._pick_jpeg)
        self.btn_jpeg.grid(row=5, column=2, padx=(4, 0), pady=2)
        ttk.Label(self.adv, text="9100 接收目录").grid(row=6, column=0, sticky="w", pady=2)
        self.e_rxdir = ttk.Entry(self.adv, textvariable=self.v_rxdir, width=20)
        self.e_rxdir.grid(row=6, column=1, sticky="we", padx=(8, 0), pady=2)
        self.btn_rxdir = ttk.Button(self.adv, text="选择目录…", command=self._pick_rxdir)
        self.btn_rxdir.grid(row=6, column=2, padx=(4, 0), pady=2)
        self.interval = IntervalField(self.adv, "student.reconnect_ms", label="重连",
                                      on_error=lambda m: self.log.log(m, "warn"))
        self.interval.grid(row=7, column=0, columnspan=3, sticky="w", pady=2)
        ttk.Checkbutton(self.adv, text="允许执行 0x0D 命令（危险）",
                        variable=self.v_exec).grid(row=8, column=0, columnspan=3,
                                                   sticky="w", pady=2)
        rx_bar = ttk.Frame(self.adv)
        rx_bar.grid(row=9, column=0, columnspan=3, sticky="we", pady=2)
        self.btn_rx_start = ttk.Button(rx_bar, text="启动文件接收", command=self.start_receiver)
        self.btn_rx_start.pack(side="left")
        self.btn_rx_stop = ttk.Button(rx_bar, text="停止接收", command=self.stop_receiver,
                                      state="disabled")
        self.btn_rx_stop.pack(side="left", padx=(4, 0))
        self.adv.grid_remove()
        self._sync_jpeg()
        self._sync_manual()

        # ---- 右侧：运行摘要 + 已收命令 + 日志 ----
        right = ttk.Frame(self)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        summary = ttk.LabelFrame(right, text="运行摘要", padding=8)
        summary.grid(row=0, column=0, sticky="we", pady=(0, 6))
        self.seen = tk.StringVar(value="策略 0 帧 / 命令执行 0 次 / 缩略图 0 次")
        ttk.Label(summary, textvariable=self.seen, foreground="#1f4e79").pack(
            side="left")
        panes = ttk.Frame(right)
        panes.grid(row=1, column=0, sticky="nsew")
        panes.rowconfigure(0, weight=1)
        panes.columnconfigure(0, weight=1, uniform="student")
        panes.columnconfigure(1, weight=1, uniform="student")
        mid = ttk.LabelFrame(panes, text="已收命令", padding=6)
        mid.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.tree = ttk.Treeview(mid, columns=("cmd", "name", "count"),
                                 show="headings", height=16)
        for col, title, width in (("cmd", "命令", 80), ("name", "名称", 230),
                                  ("count", "次数", 70)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True)
        right_log = ttk.LabelFrame(panes, text="日志", padding=4)
        right_log.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.log = LogPanel(right_log)
        self.log.pack(fill="both", expand=True)
        bar = ttk.Frame(right_log)
        bar.pack(fill="x", pady=(2, 0))
        ttk.Button(bar, text="清空", command=self.log.clear).pack(side="right")

    # ================================================================ 自动缓存
    @staticmethod
    def _entries_from_data(data):
        """把扫描缓存（新 items 或旧 ips/channels）整理成 [{ip, channels}]。"""
        out = []
        if not isinstance(data, dict):
            return out
        raw_items = data.get("items")
        if isinstance(raw_items, list) and raw_items:
            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                ip = (item.get("ip") or "").strip()
                if not ip:
                    continue
                chans = []
                for one in item.get("channels") or []:
                    try:
                        chans.append(int(one))
                    except (TypeError, ValueError):
                        pass
                out.append({"ip": ip, "channels": sorted(set(chans))})
            return out
        # 旧缓存/手工夹具没有 items：用汇总字段兜底（每个 IP 显示全部已知频道）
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
                foreground="#1f4e79" if suggested_ip else "#b26a00")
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
        # 兼容脚本/测试直接往变量里写纯 IPv4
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
        except Exception:            # noqa: BLE001 - 对话框失败不影响手动输入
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
            on_log=lambda text, tag="info": self.app.bg.post(lambda: self.log.log(text, tag)),
            on_frame=self._on_frame,
            on_state=lambda **kw: self.app.bg.post(lambda: self._set_state(**kw)),
        )
        self.client = client
        self._connecting = True
        self.tree.delete(*self.tree.get_children())
        self.seen.set("策略 0 帧 / 命令执行 0 次 / 缩略图 0 次")
        host = opts.server.rsplit(":", 1)[0]
        self.lbl_state.config(text="● 连接中… %s" % host, foreground="#b26a00")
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
        self._set_state(True, host)
        self.log.log("已连接 %s" % host, "done")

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
            color = "#1e7b34"
        elif self._connecting:
            text, color = "● 连接中…", "#b26a00"
        elif self.client is not None:
            text, color = "● 已断开，自动重连中…", "#b26a00"
        else:
            text, color = "● 未连接", "#666666"
        try:
            self.lbl_state.config(text=text, foreground=color)
        except tk.TclError:
            pass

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

    # ================================================================ 9100 文件接收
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
