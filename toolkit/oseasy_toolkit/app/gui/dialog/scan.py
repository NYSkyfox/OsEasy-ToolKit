# -*- coding: utf-8 -*-
"""局域网扫描对话框：结果表格 + 手动勾选，回调返回选中 IP。

特性：
  * 扫描结果自动缓存（features/discovery/scan_cache），下次打开直接展示上次结果；
  * 列含「判定 / 依据 / 详情」，详情为中文解释，不需要记命令字；
  * 表头可点击排序，支持 CSV/JSON 导出、复制 IP、清空缓存；
  * 扫描在后台线程 + 队列泵执行，绝不阻塞 Tk 主线程。
"""
from __future__ import annotations

import csv
import ipaddress
import json
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from oseasy_toolkit.features.discovery import facade as D
from oseasy_toolkit.features.discovery import scan_cache

MODE_LABEL_BY_KEY = dict((k, lbl) for k, lbl in D.MODE_LABELS)
MODE_KEY_BY_LABEL = dict((lbl, k) for k, lbl in D.MODE_LABELS)
DEFAULT_MODE = "udp9030"

LEGEND = (
    "【怎么判断一台机器在线】\n"
    "  9030 寻呼：向目标的 9030 端口发一条查询，收到应答即判定在网（推荐，最快）。\n"
    "  8045 寻呼：向 8045 发查询，LissHelper 应答即判定在网。\n"
    "  三重指纹：9030 + 8045 + 9003 都试一次，用于区分终端上的组件类型。\n"
    "  综合：ping + 三重指纹 + ARP 兜底（最全，也最慢）。\n"
    "  仅 ping / 仅 ARP：不发送任何 Os-Easy 协议包。\n"
    "\n【详情里出现的词是什么意思】\n"
    "  9030 应答 vdi      → 目标自报桌面类型是 VDI 虚拟桌面\n"
    "  9030 应答 non-vdi  → 目标自报桌面类型是本地桌面（非 VDI）\n"
    "  8045 应答 failed   → LissHelper 在运行，但这台机器没有加载 LISS SDK（正常现象）\n"
    "  8045 应答 success  → LissHelper 在运行，且 SDK 可用\n"
    "  9003 可连接        → 该端口有服务在监听（教师端主通道）\n"
    "  仅出现在 ARP 缓存   → 目标可能屏蔽了 ICMP 与 UDP 探测\n"
    "\n【判定 / 依据 / 置信度】\n"
    "  依据 = 这次是靠哪几种证据认出它的；置信度：协议应答=高，ICMP=中，仅 ARP=低。\n"
    "\n【两个提醒】\n"
    "  · 9003 探测已自动跳过本机 IP（避免把自己踢下线）；对其它机器走 9030 寻呼最稳妥。\n"
    "  · 扫描结果会自动缓存，下次打开直接显示；只有点「开始扫描」才会重新扫。"
)

#: 勾选列的显示符号（与补丁页一致：☑/☐）。
#: 早先用的是方括号包一个字母 x 的写法，在列表里看着就是个叉，
#: 容易被读成"未选中"或"已排除"，因此统一改成真正的勾选框符号。
SEL_ON = "☑"
SEL_OFF = "☐"

COLUMNS = (
    ("sel", "选", 34, "center"),
    ("ip", "IP", 118, "w"),
    ("mac", "MAC", 132, "w"),
    ("rtt", "延迟ms", 66, "e"),
    ("label", "判定", 122, "w"),
    ("conf", "置信度", 62, "center"),
    # 依据要能放下「ICMP、9030、9003、8045」这一整串：
    # 原来 112px 只显示到「804」，看着就像判定依据不完整
    ("evidence", "依据", 172, "w"),
    ("detail", "详情（中文解释）", 470, "w"),
)


# 置信度排序权重：协议应答(高) > ICMP(中) > 仅 ARP(低)
CONF_RANK = {"高": 0, "中": 1, "低": 2}


def rtt_text(rtt):
    """"延迟"列的文字。

    同网段 ping 的原始输出是「<1ms」，解析出来是 0.0；直接印 0.0 会被当成
    「没测到」。这里统一写成 "<1"，其余保留一位小数。
    """
    if rtt is None:
        return "-"
    try:
        value = float(rtt)
    except (TypeError, ValueError):
        return "-"
    if value < 1.0:
        return "<1"
    return "%.1f" % value


class ScanDialog(tk.Toplevel):
    def __init__(self, parent, on_use, title="扫描局域网", defaults=None):
        tk.Toplevel.__init__(self, parent)
        self.title(title)
        self.minsize(900, 520)
        self._center(parent, 1080, 660)
        self.transient(parent)
        self._grab_state = "held"
        self._parent_binds = []
        self.grab_set()
        self._guard_grab(parent)
        self.on_use = on_use
        self.q = queue.Queue()
        self.stop_event = None
        self.rows = {}
        self.order = []
        self.selected = set()
        self._poll_id = None
        self._help_win = None
        self._t0 = None
        # 「停止」请求标志：原来靠 len(rows) < 1 猜，恒为假（R22）
        self._stop_req = False
        self._sort = ["rank", True]
        self._demo = (defaults or {}).get("demo_rows")

        cached = scan_cache.load() or {}
        saved = scan_cache.settings()
        mode_key = str((defaults or {}).get("mode") or saved.get("mode") or DEFAULT_MODE)
        if mode_key not in MODE_LABEL_BY_KEY:
            mode_key = DEFAULT_MODE
        cidr = str((defaults or {}).get("cidr") or saved.get("cidr") or D.auto_cidr() or "")

        self.v_cidr = tk.StringVar(value=cidr)
        self.v_mode = tk.StringVar(value=MODE_LABEL_BY_KEY[mode_key])
        self.v_timeout = tk.StringVar(value=str((defaults or {}).get("timeout") or saved.get("timeout") or "0.5"))
        self.v_workers = tk.StringVar(value=str((defaults or {}).get("workers") or saved.get("workers") or "64"))
        self.v_auth = tk.BooleanVar(value=False)
        self.v_status = tk.StringVar(value="填写网段后开始扫描")

        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._poll()
        if cached.get("rows"):
            self._restore(cached)
        self._update_mode_hint()

    # ---- 构建 ----------------------------------------------------------
    def _center(self, parent, w, h):
        try:
            parent.update_idletasks()
            x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
            y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 2)
            self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        except Exception:
            self.geometry("%dx%d" % (w, h))

    # ---- 模态 grab 的护栏 ----------------------------------------------
    # 本对话框是 grab_set() 的应用内模态。Windows 上「父窗口被最小化」时，
    # transient 子窗一起被隐藏，但 Tk 的本地 grab 仍然生效且没有任何窗口能
    # 接收点击 —— 表现就是主窗口既还原不了、任务栏关闭也无效，只能杀进程。
    # 所以父窗口 Unmap 时主动放掉 grab，Map 回来再补上。
    def _guard_grab(self, parent):
        try:
            self._parent_binds.append(
                parent.bind("<Unmap>", self._on_parent_unmap, add="+"))
            self._parent_binds.append(
                parent.bind("<Map>", self._on_parent_map, add="+"))
        except Exception:
            pass

    def _release_grab_for_minimize(self):
        """放掉 grab 并把自己一起最小化（父窗被最小化时调用）。"""
        if self._grab_state == "held":
            try:
                self.grab_release()
            except Exception:
                pass
            self._grab_state = "released"
        try:
            self.iconify()
        except Exception:
            pass

    def _restore_grab(self):
        """父窗还原：把自己叫回来并重新握住 grab。"""
        try:
            if not self.winfo_exists():
                return
            self.deiconify()
            if self._grab_state == "released":
                self.grab_set()
                self._grab_state = "held"
        except Exception:
            pass

    def _on_parent_unmap(self, _event=None):
        try:
            iconic = self.master.winfo_toplevel().state() == "iconic"
        except Exception:
            iconic = True
        if not iconic:
            return
        self._release_grab_for_minimize()

    def _on_parent_map(self, _event=None):
        try:
            if self.master.winfo_toplevel().state() == "iconic":
                return
        except Exception:
            return
        self._restore_grab()

    def _drop_grab_guard(self):
        parent = self.master
        for seq in self._parent_binds:
            try:
                parent.unbind("<Unmap>", seq)
                parent.unbind("<Map>", seq)
            except Exception:
                pass
        self._parent_binds = []

    def _build(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="网段").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.v_cidr, width=20).grid(row=0, column=1, padx=4)
        ttk.Button(top, text="本机网段", command=self._fill_local).grid(row=0, column=2, padx=2)
        ttk.Label(top, text="扫描方式").grid(row=0, column=3, padx=(10, 0))
        self.cb_mode = ttk.Combobox(top, textvariable=self.v_mode, width=18, state="readonly",
                                    values=[lbl for _k, lbl in D.MODE_LABELS])
        self.cb_mode.grid(row=0, column=4, padx=4)
        self.cb_mode.bind("<<ComboboxSelected>>", lambda _e: self._update_mode_hint())
        ttk.Label(top, text="超时(s)").grid(row=0, column=5, padx=(10, 0))
        ttk.Entry(top, textvariable=self.v_timeout, width=5).grid(row=0, column=6, padx=4)
        ttk.Label(top, text="并发").grid(row=0, column=7, padx=(10, 0))
        ttk.Entry(top, textvariable=self.v_workers, width=5).grid(row=0, column=8, padx=4)
        ttk.Button(top, text="说明", command=self._show_help).grid(row=0, column=9, padx=(10, 0))

        line2 = ttk.Frame(self, padding=(8, 0))
        line2.pack(fill="x")
        ttk.Checkbutton(line2, text="仅扫描已授权网段", variable=self.v_auth).pack(side="left")
        self.lbl_hint = ttk.Label(line2, text="", foreground="#666666")
        self.lbl_hint.pack(side="left", padx=8)

        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(fill="x")
        self.btn_start = ttk.Button(bar, text="开始扫描", command=self._start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(bar, text="停止", command=self._stop, state="disabled")
        self.btn_stop.pack(side="left", padx=4)
        for text, cmd in (("全选", lambda: self._select_all(True)),
                          ("清空选择", lambda: self._select_all(False)),
                          ("仅 Os-Easy", self._select_os_easy),
                          ("复制 IP", self._copy_ips),
                          ("导出…", self._export)):
            ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=2)
        self.btn_use = ttk.Button(bar, text="使用选中 (0)", command=self._use, state="disabled")
        self.btn_use.pack(side="right")
        ttk.Button(bar, text="关闭", command=self._close).pack(side="right", padx=4)
        ttk.Button(bar, text="清除缓存", command=self._clear_cache).pack(side="right", padx=2)

        mid = ttk.Frame(self, padding=(8, 0))
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=[c[0] for c in COLUMNS], show="headings",
                                 selectmode="browse")
        for key, text, width, anchor in COLUMNS:
            self.tree.heading(key, text=text, command=lambda k=key: self._sort_by(k))
            self.tree.column(key, width=width, anchor=anchor, stretch=(key == "detail"))
        ysb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        xsb = ttk.Scrollbar(mid, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ysb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="we")
        mid.rowconfigure(0, weight=1)
        mid.columnconfigure(0, weight=1)
        self.tree.bind("<Button-1>", self._maybe_toggle)
        self.tree.bind("<Double-1>", lambda _e: self._toggle_selected())
        self.tree.bind("<Control-a>", lambda _e: self._select_all(True))

        bottom = ttk.Frame(self, padding=8)
        bottom.pack(fill="x")
        self.progress = ttk.Progressbar(bottom, mode="determinate", maximum=100)
        self.progress.pack(fill="x", side="left", expand=True)
        ttk.Label(bottom, textvariable=self.v_status, foreground="#555555").pack(side="left", padx=8)

    # ---- 说明 ----------------------------------------------------------
    def _show_help(self):
        if self._help_win is not None and self._help_win.winfo_exists():
            self._help_win.lift()
            return
        win = tk.Toplevel(self)
        win.title("扫描说明")
        win.geometry("720x520")
        win.transient(self)
        text = tk.Text(win, wrap="word", font=("Microsoft YaHei", 9))
        text.pack(fill="both", expand=True)
        text.insert("1.0", LEGEND)
        text.configure(state="disabled")
        self._help_win = win

    def _update_mode_hint(self):
        key = self._mode()
        self.lbl_hint.configure(text=D.MODE_HINTS.get(key, ""))

    def _mode(self):
        return MODE_KEY_BY_LABEL.get(self.v_mode.get(), DEFAULT_MODE)

    # ---- 缓存 ----------------------------------------------------------
    def _restore(self, data):
        self.rows = {}
        self.order = []
        for rec in data.get("rows") or []:
            self._add_row(rec, pump=False)
        self._sort_rows()
        self._rebuild_tree()
        summary = D.summarize(list(self.rows.values()))
        self.v_status.set("已载入上次结果：%s ｜ %d 台（Os-Easy %d）｜ 点「开始扫描」重新扫描" % (
            data.get("saved_at") or "?", summary["total"], summary["os-easy"]))
        if data.get("cidr") and not self.v_cidr.get().strip():
            self.v_cidr.set(data["cidr"])

    def _clear_cache(self):
        if not scan_cache.clear():
            messagebox.showinfo("提示", "当前没有缓存文件。", parent=self)
            return
        self._reset()
        self.v_status.set("已清除缓存（只影响本地记录，不影响扫描）")

    # ---- 扫描控制 ------------------------------------------------------
    def _fill_local(self):
        cidr = D.auto_cidr()
        if cidr:
            self.v_cidr.set(cidr)
        else:
            messagebox.showwarning("提示", "未能识别本机网段，请手动填写。", parent=self)

    def _start(self):
        if not self.v_auth.get():
            messagebox.showwarning("授权确认", "请先勾选「仅扫描已授权网段」。", parent=self)
            return
        try:
            timeout = float(self.v_timeout.get())
            workers = int(self.v_workers.get())
        except ValueError:
            messagebox.showerror("参数错误", "超时/并发必须是数字。", parent=self)
            return
        if timeout <= 0 or workers <= 0:
            messagebox.showerror("参数错误", "超时/并发必须大于 0。", parent=self)
            return
        cidr = self.v_cidr.get().strip()
        try:
            targets = D.scan_targets(cidr=cidr)
        except Exception as exc:
            messagebox.showerror("网段错误", str(exc), parent=self)
            return
        self._reset()
        self._t0 = time.time()
        self.progress.configure(maximum=len(targets), value=0)
        mode = self._mode()
        self.v_status.set("正在用「%s」扫描 %d 个地址…" % (self.v_mode.get(), len(targets)))
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.stop_event = threading.Event()
        self._stop_req = False

        def worker():
            try:
                rows = D.scan(targets=targets, mode=mode, timeout=timeout,
                              workers=workers, stop_event=self.stop_event,
                              on_progress=lambda d, t: self.q.put(("p", d, t)),
                              on_host=lambda r: self.q.put(("h", r)))
                self.q.put(("done", (rows, cidr, mode, timeout, workers)))
            except Exception as exc:
                self.q.put(("err", exc))
        threading.Thread(target=worker, daemon=True).start()

    def _stop(self):
        self._stop_req = True
        if self.stop_event:
            self.stop_event.set()
        self.v_status.set("停止中…")

    def _close(self):
        if self.stop_event:
            self.stop_event.set()
        if self._poll_id:
            try:
                self.after_cancel(self._poll_id)
            except Exception:
                pass
        self._drop_grab_guard()
        try:
            self.grab_release()
        except Exception:
            pass
        self._grab_state = "released"
        self.destroy()

    # ---- 队列泵 --------------------------------------------------------
    def _poll(self):
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "h":
                    self._add_row(msg[1])
                elif kind == "p":
                    self._on_progress(msg[1], msg[2])
                elif kind == "done":
                    self._finish(*msg[1], stopped=self._stop_req)
                elif kind == "err":
                    # 异常分支不写缓存：否则空结果会覆盖上次的好数据（R23）
                    self._finish([], self.v_cidr.get().strip(), self._mode(), 0, 0,
                                 ok=False)
                    messagebox.showerror("扫描失败", str(msg[1]), parent=self)
        except queue.Empty:
            pass
        try:
            from oseasy_toolkit.features.preferences import timing
            self._poll_id = self.after(timing.get_int("scan.ui_poll_ms"), self._poll)
        except Exception:
            pass

    def _on_progress(self, done, total):
        self.progress.configure(value=done)
        rate = ""
        if self._t0 and done:
            elapsed = max(0.001, time.time() - self._t0)
            speed = done / elapsed
            if speed > 0 and done < total:
                rate = "，剩约 %.1f s" % ((total - done) / speed)
        self.v_status.set("已扫描 %d/%d，命中 %d 台%s" % (done, total, len(self.order), rate))

    def _reset(self):
        self.rows.clear()
        self.order = []
        self.selected.clear()
        self.tree.delete(*self.tree.get_children())
        self._refresh_use()

    def _add_row(self, rec, pump=True):
        rec = D.finalize(dict(rec))
        ip = rec["ip"]
        if ip in self.rows:
            return
        self.rows[ip] = rec
        self.order.append(ip)
        if pump:
            self.tree.insert("", "end", iid=ip, values=self._values(rec))

    def _values(self, rec):
        return (SEL_ON if rec["ip"] in self.selected else SEL_OFF,
                rec["ip"], rec.get("mac") or "-",
                rtt_text(rec.get("rtt_ms")),
                rec.get("label") or "-",
                rec.get("confidence") or "-",
                D.evidence_text(rec) or "-",
                rec.get("detail") or "")

    # ---- 排序 ----------------------------------------------------------
    def _sort_key(self, rec):
        key = self._sort[0]
        if key == "rank":
            return (0 if rec.get("kind") == "os-easy" else 1, _ip_int(rec["ip"]))
        if key == "ip":
            return (_ip_int(rec["ip"]),)
        if key == "rtt":
            return (rec.get("rtt_ms") is None, rec.get("rtt_ms") or 0)
        if key == "mac":
            return (rec.get("mac") or "zz")
        if key == "label":
            return (rec.get("label") or "")
        if key == "conf":
            return (CONF_RANK.get(rec.get("confidence") or "", 9), _ip_int(rec["ip"]))
        if key == "evidence":
            return (D.evidence_text(rec),)
        return (_ip_int(rec["ip"]),)

    def _sort_by(self, key):
        if self._sort[0] == key:
            self._sort[1] = not self._sort[1]
        else:
            self._sort = [key, True]
        self._sort_rows()
        self._rebuild_tree()

    def _sort_rows(self):
        reverse = not self._sort[1] if self._sort[0] in ("rtt",) else self._sort[1]
        recs = [self.rows[ip] for ip in self.order if ip in self.rows]
        recs.sort(key=self._sort_key, reverse=reverse)
        self.order = [r["ip"] for r in recs]

    def _rebuild_tree(self):
        self.tree.delete(*self.tree.get_children())
        for ip in self.order:
            rec = self.rows.get(ip)
            if rec is not None:
                self.tree.insert("", "end", iid=ip, values=self._values(rec))
        self._update_status()

    def _finish(self, rows, cidr, mode, timeout, workers, ok=True, stopped=False):
        """收尾。

        ok=False 表示扫描抛异常：只复位按钮与状态，不写缓存（R23）；
        stopped 由 _stop() 置位后传进来，用于在状态栏标「已停止」（R22）。
        """
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        self.stop_event = None
        self._sort_rows()
        self._rebuild_tree()
        self._refresh_use()
        self._t0 = None
        stop_req = self._stop_req
        self._stop_req = False
        if not ok:
            self.v_status.set("扫描失败：未更新缓存（保留上次结果）")
            return
        summary = D.summarize(list(self.rows.values()))
        tail = "（已停止）" if (stopped or stop_req) else ""
        self.v_status.set("扫描完成：%d 台（Os-Easy %d，未识别 %d，仅 ARP %d）%s ｜ 结果已缓存" % (
            summary["total"], summary["os-easy"], summary["online"], summary["arp"], tail))
        try:
            scan_cache.save(list(self.rows.values()), cidr=cidr, mode=mode,
                            timeout=timeout, workers=workers)
        except Exception:
            self.v_status.set(self.v_status.get().replace("｜ 结果已缓存", "｜ 缓存写入失败"))

    # ---- 勾选 ----------------------------------------------------------
    def _maybe_toggle(self, event):
        row = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if row and col == "#1":
            self._toggle(row)

    def _toggle_selected(self):
        sel = self.tree.selection()
        if sel:
            self._toggle(sel[0])

    def _toggle(self, ip):
        if ip not in self.rows:
            return
        if ip in self.selected:
            self.selected.discard(ip)
        else:
            self.selected.add(ip)
        self.tree.item(ip, values=self._values(self.rows[ip]))
        self._update_status()
        self._refresh_use()

    def _select_all(self, on):
        self.selected = set(self.rows) if on else set()
        for ip in self.rows:
            self.tree.item(ip, values=self._values(self.rows[ip]))
        self._update_status()
        self._refresh_use()

    def _select_os_easy(self):
        self.selected = set(ip for ip, r in self.rows.items()
                            if (r.get("kind") == "os-easy" or r.get("label") == "Os-Easy 终端"))
        for ip in self.rows:
            self.tree.item(ip, values=self._values(self.rows[ip]))
        self._update_status()
        self._refresh_use()

    def _update_status(self):
        summary = D.summarize(list(self.rows.values()))
        self.v_status.set("共 %d 台 ｜ Os-Easy %d ｜ 未识别 %d ｜ 仅 ARP %d ｜ 已选 %d" % (
            summary["total"], summary["os-easy"], summary["online"],
            summary["arp"], len(self.selected)))

    def _refresh_use(self):
        n = len(self.selected)
        self.btn_use.configure(text="使用选中 (%d)" % n,
                               state="normal" if n else "disabled")

    # ---- 导出 / 复制 ---------------------------------------------------
    def _copy_ips(self):
        ips = self._sorted_selected() or [self.rows[ip]["ip"] for ip in self.order]
        if not ips:
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(", ".join(ips))
            self.v_status.set("已复制 %d 个 IP 到剪贴板" % len(ips))
        except Exception:
            pass

    def _export(self):
        if not self.rows:
            messagebox.showinfo("提示", "当前没有结果可导出。", parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self, title="导出扫描结果", defaultextension=".csv",
            initialfile="lan_scan.csv",
            filetypes=[("CSV 表格", "*.csv"), ("JSON", "*.json")])
        if not path:
            return
        recs = [self.rows[ip] for ip in self.order if ip in self.rows]
        try:
            if path.lower().endswith(".json"):
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(recs, fh, ensure_ascii=False, indent=1)
            else:
                with open(path, "w", encoding="utf-8-sig", newline="") as fh:
                    writer = csv.writer(fh)
                    writer.writerow(["IP", "MAC", "延迟ms", "判定", "依据", "置信度", "详情"])
                    for rec in recs:
                        writer.writerow([rec["ip"], rec.get("mac") or "",
                                         "" if rec.get("rtt_ms") is None else "%.1f" % rec["rtt_ms"],
                                         rec.get("label") or "", D.evidence_text(rec),
                                         rec.get("confidence") or "", rec.get("detail") or ""])
            self.v_status.set("已导出 %d 条到 %s" % (len(recs), os.path.basename(path)))
        except OSError as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)

    def _sorted_selected(self):
        return sorted(self.selected, key=_ip_int)

    def _use(self):
        if not self.selected:
            return
        hosts = self._sorted_selected()
        self.on_use(hosts)
        self._close()

    # ---- 供测试/演示 ----------------------------------------------------
    def load_demo(self, rows):
        for rec in rows:
            self._add_row(rec, pump=False)
        self.order = sorted(self.rows, key=_ip_int)
        self._rebuild_tree()
        self._refresh_use()


def _ip_int(ip):
    try:
        return int(ipaddress.ip_address(ip))
    except Exception:
        return 0
