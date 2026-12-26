# -*- coding: utf-8 -*-
"""工具页签：实时抓包（取代原来的离线 pcap 解析）。"""
from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.features.capture import live
from oseasy_toolkit.features.capture.uploader import DEFAULT_UPLOAD_URL
from oseasy_toolkit.app.gui.common.collapse import CollapsibleNotes
from oseasy_toolkit.app.gui.common.log_area import LogArea
from oseasy_toolkit.app.gui.common.widgets import labeled_entry

#: 实时表格最多保留多少行（再多就丢最旧的，避免长时间抓包把界面拖死）
MAX_ROWS = 2000
#: 每 200ms 最多刷新多少行（批量插入比逐行 insert 快一个数量级）
FLUSH_BATCH = 200

MODE_LABELS = [("auto（自动）", "auto"), ("raw（管理员，抓全部进出）", "raw"),
               ("listen（免管理员，只收广播/组播）", "listen")]


class CaptureTab(ttk.Frame):
    """实时抓包页：设置 -> 开始/停止 -> 实时包表 + 统计 + 日志。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.cap = None
        self._pending = []
        self._lock = threading.Lock()
        self._flush_id = None
        self._rows = 0

        left = ttk.LabelFrame(self, text="抓包设置", padding=6)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.v_mode = tk.StringVar(value=MODE_LABELS[0][0])
        ttk.Label(left, text="模式").grid(row=0, column=0, sticky="w", pady=2)
        self.cb_mode = ttk.Combobox(left, textvariable=self.v_mode, state="readonly",
                                    values=[label for label, _m in MODE_LABELS], width=28)
        self.cb_mode.grid(row=0, column=1, columnspan=2, sticky="we", pady=2)

        self.v_ports = tk.StringVar(value="")
        labeled_entry(left, "端口过滤", self.v_ports, width=30, row=1)
        ttk.Label(left, text="（空=端口表默认；支持 7777,8040-8045）",
                  foreground="#666666").grid(row=2, column=0, columnspan=3, sticky="w")

        self.v_hosts = tk.StringVar(value="")
        labeled_entry(left, "IP 过滤", self.v_hosts, width=30, row=3)
        ttk.Label(left,
                  text="（空=全部 IP；支持 10.13.0.66 / 10.13.0.0/24 /\n"
                       "  10.13.0.5-20 / !10.13.0.1 排除；任一端命中即抓）",
                  foreground="#666666", justify="left").grid(
            row=4, column=0, columnspan=3, sticky="w")

        self.v_groups = tk.StringVar(value="")
        labeled_entry(left, "组播组", self.v_groups, width=30, row=5)
        ttk.Label(left,
                  text="（listen 用；空=按本机网段自动加入\n"
                       "  229.9/229.1/229.229.<网段>.200）",
                  foreground="#666666", justify="left").grid(
            row=6, column=0, columnspan=3, sticky="w")

        self.v_all = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text="不过滤端口（严格全抓，需 raw）",
                        variable=self.v_all).grid(row=7, column=0, columnspan=3, sticky="w")

        self.v_out = tk.StringVar(value=self._default_out())
        labeled_entry(left, "输出文件", self.v_out, width=30, row=8)
        ttk.Button(left, text="选择…", command=self._pick_out).grid(row=8, column=2)

        up_box = ttk.LabelFrame(left, text="上传（可选）", padding=4)
        up_box.grid(row=9, column=0, columnspan=3, sticky="we", pady=(6, 2))
        self.v_upload = tk.BooleanVar(value=False)
        ttk.Checkbutton(up_box, text="抓到的包批量上传到接收端",
                        variable=self.v_upload).grid(row=0, column=0, columnspan=2, sticky="w")
        self.v_upload_url = tk.StringVar(value=DEFAULT_UPLOAD_URL)
        labeled_entry(up_box, "地址", self.v_upload_url, width=30, row=1)
        self.v_upload_name = tk.StringVar(value="")
        labeled_entry(up_box, "会话名", self.v_upload_name, width=30, row=2)
        ttk.Label(up_box, text="（空=自动 <本机IP>_<时间>_<随机>）",
                  foreground="#666666").grid(row=3, column=0, columnspan=2, sticky="w")
        from oseasy_toolkit.features.preferences import timing
        from oseasy_toolkit.app.gui.common.interval import fmt_interval
        self._timing = timing
        self.v_upload_interval = tk.StringVar(
            value=fmt_interval(timing.get("capture.upload_s")))
        labeled_entry(up_box, "间隔(秒)", self.v_upload_interval, width=8, row=4)

        btns = ttk.Frame(left)
        btns.grid(row=10, column=0, columnspan=3, sticky="we", pady=(6, 2))
        self.btn_start = ttk.Button(btns, text="开始抓包", command=self._start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(btns, text="停止", command=self._stop, state="disabled")
        self.btn_stop.pack(side="left", padx=4)
        ttk.Button(btns, text="端口表", command=self._show_ports).pack(side="left")

        self.lbl_state = ttk.Label(left, text="未开始", foreground="#666666")
        self.lbl_state.grid(row=11, column=0, columnspan=3, sticky="w")
        self.lbl_count = ttk.Label(left, text="已抓 0 包 / 0 B", foreground="#666666")
        self.lbl_count.grid(row=12, column=0, columnspan=3, sticky="w")
        # 四行原理说明默认收起：抓包时真正要盯的是表格和日志（1.38.0）
        self.notes = CollapsibleNotes(
            left, "说明", (
                "raw：Windows 管理员，抓本机进出全部 IP 包并写标准 pcap；",
                "listen：免管理员，只能收广播/组播/发给本机的 UDP。",
                "任何单机方案都抓不到『教师发给别的学生机』的单播（需镜像口）。",
                "上传：填了接收端地址才外发（POST ?name=会话名，纯文本）；留空只存本地。",
            ), wraplength=360)
        self.notes.grid(row=13, column=0, columnspan=3, sticky="we", pady=(6, 0))

        right = ttk.Frame(self)
        right.grid(row=0, column=1, sticky="nsew")
        table_box = ttk.LabelFrame(right, text="实时数据包", padding=4)
        table_box.pack(fill="both", expand=True)
        cols = ("t", "proto", "src", "dst", "len", "note")
        self.tree = ttk.Treeview(table_box, columns=cols, show="headings", height=14)
        for col, title, width in (("t", "时间", 70), ("proto", "协议", 55),
                                  ("src", "源", 160), ("dst", "目的", 160),
                                  ("len", "长度", 60), ("note", "识别", 320)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        bar = ttk.Scrollbar(table_box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")

        self.log = LogArea(right, height=10, initialfile="capture.log")
        self.log.pack(fill="both", expand=False, pady=(6, 0))
        self.log.add_button("打开输出目录", self._open_dir, side="left")
        self.log.add_button("清空表格", self._clear, side="left")

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._schedule_flush()

    # ---------------------------------------------------------------- 工具方法
    @staticmethod
    def _default_out():
        name = time.strftime("capture-%Y%m%d-%H%M%S.pcap")
        return os.path.abspath(os.path.join("captures", name))

    def _pick_out(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".pcap",
            filetypes=[("pcap", "*.pcap"), ("文本日志", "*.log"), ("All", "*.*")],
            initialfile=os.path.basename(self.v_out.get() or "capture.pcap"))
        if path:
            self.v_out.set(path)

    def _open_dir(self):
        path = (self.cap.stats().get("out_path") if self.cap is not None else None) \
            or self.v_out.get().strip()
        folder = os.path.dirname(os.path.abspath(path)) if path else ""
        if folder and os.path.isdir(folder):
            self.log.log("输出目录: %s" % folder, "info")
            if hasattr(os, "startfile"):
                os.startfile(folder)
        else:
            self.log.log("还没有输出目录", "warn")

    def _show_ports(self):
        from oseasy_toolkit.core import ports as PORTS
        self.log.log("端口表：%s" % ", ".join(
            "%d/%s" % (p, proto.upper()) for p, proto, _d in PORTS.PORTS), "info")

    def _clear(self):
        self.tree.delete(*self.tree.get_children())
        self._rows = 0
        self.log.log("已清空表格", "info")

    def _set_running(self, running):
        self.btn_start.configure(state="disabled" if running else "normal")
        self.btn_stop.configure(state="normal" if running else "disabled")
        self.cb_mode.configure(state="disabled" if running else "readonly")

    # ---------------------------------------------------------------- 抓包控制
    def _start(self):
        mode = dict(MODE_LABELS).get(self.v_mode.get(), "auto")
        if self.app.remote_ask('抓包', 'capture --mode %s --time 30' % mode):
            return
        if self.cap is not None and self.cap.running:
            self.log.log("抓包已经在运行", "warn")
            return
        out = self.v_out.get().strip()
        if out and not os.path.isabs(out):
            out = os.path.abspath(out)
            self.v_out.set(out)
        folder = os.path.dirname(out) if out else ""
        if folder:
            try:
                os.makedirs(folder, exist_ok=True)
            except OSError as exc:
                self.log.log("创建输出目录失败: %s" % exc, "err")
                return
        upload_url = None
        if self.v_upload.get():
            upload_url = self.v_upload_url.get().strip() or None
            if upload_url is None:
                self.log.log("未填写接收端地址：本次只保存到本地，不对外发送", "warn")
        try:
            interval = float(self.v_upload_interval.get() or 5)
            self._timing.set_value("capture.upload_s", interval)  # 记住这次用的间隔
        except ValueError:
            interval = 5.0
        try:
            self.cap = live.LiveCapture(
                mode=mode, ports=self.v_ports.get(), all_ports=self.v_all.get(),
                out_path=out or None,
                on_packet=self._on_packet,
                on_event=lambda text: self.app.bg.post(
                    lambda t=text: self.log.log(t, "warn")),
                hosts=self.v_hosts.get(),
            join_groups=self.v_groups.get(),
                upload_url=upload_url,
                upload_name=self.v_upload_name.get().strip() or None,
                upload_interval=interval)
        except ValueError as exc:
            self.log.log(str(exc), "err")
            return
        try:
            info = self.cap.start()
        except live.CaptureError as exc:
            self.cap = None
            self.log.log("抓包无法开始：%s" % exc, "err")
            return
        self._set_running(True)
        self.lbl_state.config(text="运行中（%s）" % info["mode"])
        self.log.log("抓包开始：模式=%s，端口=%s，IP=%s%s" % (
            info["mode"],
            "全部" if info["all_ports"] else "%d 个" % len(info["ports"]),
            info.get("host_filter") or "全部",
            ("，输出 %s" % info["out_path"]) if info["out_path"] else ""), "ok")
        if info["mode"] == "listen":
            self.log.log("listen 模式只有广播/组播/发给本机的包；要全抓请用管理员身份跑 raw", "warn")
            joined = info.get("joined_groups") or []
            if joined:
                self.log.log("已加入 %d 个组播组：%s"
                             % (len(joined), ", ".join(joined[:8])), "info")
            else:
                self.log.log("未加入组播组：229.x 组播可能收不到，"
                             "可在上方「组播组」手动填地址", "warn")

    def _stop(self):
        cap = self.cap
        if cap is None:
            return
        self.lbl_state.config(text="正在停止…")
        # stop() 会 join 抓包线程（socket 超时 0.5s，最多等 3s），放后台避免卡界面
        self.app.bg.submit(cap.stop, on_done=self._stopped,
                           on_error=self._stop_failed)

    def _stopped(self, stats):
        self._set_running(False)
        self.cap = None
        self.lbl_count.config(text="已抓 %d 包 / %s%s" % (
            stats.get("total", self._rows), _human(stats.get("bytes", 0)),
            (" · 过滤掉 %d 包" % stats["filtered"]) if stats.get("filtered") else ""))
        self.lbl_state.config(text="已停止")
        self.log.log("抓包结束：共 %d 包 / %d 字节" % (stats.get("total", 0),
                                                     stats.get("bytes", 0)), "done")
        if stats.get("out_path"):
            self.log.log("输出：%s" % stats["out_path"], "info")
        for note in (stats.get("notes") or [])[-3:]:
            self.log.log("提示：%s" % note, "warn")

    def _stop_failed(self, exc):
        self._set_running(False)
        self.cap = None
        self.lbl_state.config(text="已停止（有异常）")
        self.log.log("停止抓包失败：%s" % exc, "err")

    # ---------------------------------------------------------------- 包 -> 界面
    def _on_packet(self, rec):
        """抓包线程回调：只入队，绝不碰 Tk 控件。"""
        with self._lock:
            if len(self._pending) < 20000:          # 极端情况下丢包也不让内存涨爆
                self._pending.append(rec)

    def _schedule_flush(self):
        try:
            from oseasy_toolkit.features.preferences import timing
            self._flush_id = self.after(timing.get_int("capture.ui_flush_ms"), self._tick)
        except tk.TclError:
            self._flush_id = None

    def _tick(self):
        self._flush_id = None
        guard = getattr(self.winfo_toplevel(), "drag_guard", None)
        if guard is not None and getattr(guard, "active", False):
            self._schedule_flush()
            return
        self._flush()
        self._update_status()      # 即使这一拍没有新行也要刷（全被过滤时也要能看到计数）
        self._schedule_flush()

    def _flush(self):
        with self._lock:
            batch, self._pending = self._pending[:FLUSH_BATCH], self._pending[FLUSH_BATCH:]
        if not batch:
            return
        for rec in batch:
            self.tree.insert("", "end", values=(
                "%.3f" % rec["rel"], rec["proto"],
                "%s:%s" % (rec["src"], rec["sport"]),
                "%s:%s" % (rec["dst"], rec["dport"]),
                rec["length"], rec.get("note") or ""))
            self._rows += 1
        children = self.tree.get_children()
        if len(children) > MAX_ROWS:
            for item in children[:len(children) - MAX_ROWS]:
                self.tree.delete(item)
            children = self.tree.get_children()
        self.tree.yview_moveto(1.0)

    def _update_status(self):
        """单独刷新统计标签：过滤掉全部包时表格没行，也必须让用户看到计数。"""
        stats = self.cap.stats() if self.cap is not None else {}
        text = "已抓 %d 包 / %s" % (self._rows, _human(stats.get("bytes", 0)))
        if stats.get("filtered"):
            text += " · 过滤掉 %d 包" % stats["filtered"]
        up = stats.get("upload") or {}
        if up:
            text += " · 上传 %d 批 / %d 条" % (up.get("batches", 0),
                                              max(0, up.get("records", 0) - up.get("pending", 0)))
            if up.get("failed"):
                text += "（失败 %d）" % up["failed"]
        self.lbl_count.config(text=text)

    # ---------------------------------------------------------------- 退出
    def shutdown(self):
        """退出钩子：停掉抓包线程、取消刷新定时器。"""
        if self._flush_id is not None:
            try:
                self.after_cancel(self._flush_id)
            except Exception:
                pass
            self._flush_id = None
        if self.cap is not None and self.cap.running:
            try:
                self.cap.stop(1.5)
            except Exception:
                pass
        self.cap = None


def _human(size):
    size = float(size or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return ("%.0f %s" % (size, unit)) if unit == "B" else ("%.1f %s" % (size, unit))
        size /= 1024.0
    return "%.1f GB" % size
