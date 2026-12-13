# -*- coding: utf-8 -*-
"""局域网扫描对话框：结果表格 + 批量勾选，回调返回选中 IP（1.31.0 重做界面）。

对外契约（不要改）：ScanDialog(parent, on_use, title=..., defaults=...)；
结果行 rec 与 features.discovery.facade 的 finalize 结构一致；SEL_ON/SEL_OFF 是
勾选列的两个符号；load_demo()/列 _use() 供回归测试与截图脚本用。

这一版的改动都在「看得见的地方」：
  * 参数区收进 Labelframe，一行放得下，不再和按钮抢宽度；
  * 新增搜索过滤（IP/MAC/判定/详情）、「仅 9030 在线」、反选、清空；
  * 表格加斑马纹、勾选行高亮、表头排序箭头（▲/▼），一眼看得出当前排序；
  * 状态栏拆三段：进度 / 统计 / 已选，互不覆盖；
  * 快捷键：Ctrl+F 搜索、Ctrl+A 全选（可见项）、Delete 清空、Esc 关闭、回车=主操作；
  * 主操作按钮文案可配（use_label）：9030 页用「使用选中」，批量连接用「连接选中」。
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
    "  · 扫描结果会自动缓存，下次打开直接显示；只有点「开始扫描」才会重新扫。\n"
    "  · 勾选「不显示教师机」后，已知的教师机地址不参与扫描，也不出现在结果表里。"
)

#: 勾选列的显示符号（与补丁页一致：☑/☐）
SEL_ON = "☑"
SEL_OFF = "☐"

COLUMNS = (
    ("sel", "选", 34, "center"),
    ("ip", "IP", 118, "w"),
    ("mac", "MAC", 132, "w"),
    ("rtt", "延迟ms", 66, "e"),
    ("label", "判定", 122, "w"),
    ("conf", "置信度", 62, "center"),
    ("evidence", "依据", 210, "w"),
    ("detail", "详情（中文解释）", 470, "w"),
)

#: 排序箭头：表头文字后面追加，看得出当前按哪列、哪个方向
ARROW_UP = " ▲"
ARROW_DOWN = " ▼"

#: 置信度排序权重：协议应答(高) > ICMP(中) > 仅 ARP(低)
CONF_RANK = {"高": 0, "中": 1, "低": 2}

#: 斑马纹与勾选行高亮
TAG_ODD = "odd"
TAG_EVEN = "even"
TAG_PICKED = "picked"


def rtt_text(rtt):
    """"延迟"列的文字（同网段 "<1ms" 解析成 0.0，这里写 "<1"，不伪装成精确值）。"""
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
    def __init__(self, parent, on_use, title="扫描局域网", defaults=None,
                 use_label="使用选中"):
        tk.Toplevel.__init__(self, parent)
        self.title(title)
        self.minsize(960, 560)
        self._center(parent, 1120, 700)
        self.transient(parent)
        self._grab_state = "held"
        self._parent_binds = []
        self.grab_set()
        self._guard_grab(parent)
        self.on_use = on_use
        self.use_label = use_label
        self.q = queue.Queue()
        self.stop_event = None
        self.rows = {}
        self.order = []
        self.selected = set()
        self._poll_id = None
        self._help_win = None
        self._t0 = None
        self._stop_req = False
        #: 默认排序 = 先 Os-Easy 后其它、IP 升序。原来是 ["rank", True]：
        #: 加上 reverse 之后变成「IP 倒序 + Os-Easy 排最后」，与意图正好相反
        self._sort = ["rank", False]
        self._demo = (defaults or {}).get("demo_rows")

        cached = scan_cache.load() or {}
        saved = scan_cache.settings()
        mode_key = str((defaults or {}).get("mode") or saved.get("mode") or DEFAULT_MODE)
        if mode_key not in MODE_LABEL_BY_KEY:
            mode_key = DEFAULT_MODE
        cidr = str((defaults or {}).get("cidr") or saved.get("cidr") or D.auto_cidr() or "")

        self.v_cidr = tk.StringVar(value=cidr)
        self.v_mode = tk.StringVar(value=MODE_LABEL_BY_KEY[mode_key])
        self.v_timeout = tk.StringVar(
            value=str((defaults or {}).get("timeout") or saved.get("timeout") or "0.5"))
        self.v_workers = tk.StringVar(
            value=str((defaults or {}).get("workers") or saved.get("workers") or "64"))
        # 授权是全局姿态（9030 页 / 远程控制页绑定同一个变量）：对话框不再自建一个，
        # 否则页面上勾过授权，点「批量连接」还会被要求再勾一次（1.34.2）
        try:
            from oseasy_toolkit.app.gui.pages.shared import auth_var
            owner = getattr(parent, "app", None) or parent
            self.v_auth = auth_var(owner)
        except Exception:            # noqa: BLE001 - 取不到就退回本地变量
            self.v_auth = tk.BooleanVar(value=False)
        self.v_status = tk.StringVar(value="填写网段后开始扫描")
        self.v_stat = tk.StringVar(value="尚未扫描")
        self.v_sel = tk.StringVar(value="已选 0")
        self.v_filter = tk.StringVar(value="")
        self.v_only_mppc = tk.BooleanVar(value=False)
        #: 不显示教师机：勾上后扫描跳过已知教师机地址，结果表里也隐藏它们（1.44.2）
        self.v_hide_teacher = tk.BooleanVar(value=False)
        self._teachers = set()
        self._refresh_teachers()       # 打开就取一次，勾上过滤时立刻生效
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._poll()
        if cached.get("rows"):
            self._restore(cached)
        self._update_mode_hint()
        self._bind_keys()

    # ---- 构建 ----------------------------------------------------------
    def _center(self, parent, w, h):
        try:
            parent.update_idletasks()
            x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
            y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 2)
            self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        except Exception:
            self.geometry("%dx%d" % (w, h))

    # ---- 模态 grab 的护栏（父窗最小化时放掉 grab，否则主窗点不动也关不掉）----
    def _guard_grab(self, parent):
        try:
            self._parent_binds.append(
                parent.bind("<Unmap>", self._on_parent_unmap, add="+"))
            self._parent_binds.append(
                parent.bind("<Map>", self._on_parent_map, add="+"))
        except Exception:
            pass

    def _release_grab_for_minimize(self):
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
        # ---- 参数区：一行放得下，收进 Labelframe，与按钮区分开 ----
        box = ttk.Labelframe(self, text="扫描参数", padding=(8, 4))
        box.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(box, text="网段").grid(row=0, column=0, sticky="w")
        e_cidr = ttk.Entry(box, textvariable=self.v_cidr, width=20)
        e_cidr.grid(row=0, column=1, padx=(4, 2), sticky="w")
        e_cidr.bind("<Return>", lambda _e: self._start())
        ttk.Button(box, text="本机网段", width=9,
                   command=self._fill_local).grid(row=0, column=2, padx=2)
        ttk.Label(box, text="方式").grid(row=0, column=3, padx=(12, 0))
        self.cb_mode = ttk.Combobox(box, textvariable=self.v_mode, width=18,
                                    state="readonly",
                                    values=[lbl for _k, lbl in D.MODE_LABELS])
        self.cb_mode.grid(row=0, column=4, padx=4)
        self.cb_mode.bind("<<ComboboxSelected>>", lambda _e: self._update_mode_hint())
        ttk.Label(box, text="超时(s)").grid(row=0, column=5, padx=(12, 0))
        ttk.Entry(box, textvariable=self.v_timeout, width=5).grid(row=0, column=6, padx=4)
        ttk.Label(box, text="并发").grid(row=0, column=7, padx=(8, 0))
        ttk.Entry(box, textvariable=self.v_workers, width=5).grid(row=0, column=8, padx=4)
        ttk.Checkbutton(box, text="仅扫描已授权网段",
                        variable=self.v_auth).grid(row=0, column=9, padx=(14, 4))
        ttk.Button(box, text="说明", width=6,
                   command=self._show_help).grid(row=0, column=10, padx=(4, 0))
        self.lbl_hint = ttk.Label(box, text="", foreground="#666666")
        self.lbl_hint.grid(row=1, column=0, columnspan=10, sticky="w", pady=(2, 0))
        box.columnconfigure(10, weight=1)

        # ---- 操作区：扫描 / 选择 / 输出 三段，各管各的 ----
        bar = ttk.Frame(self, padding=(8, 2))
        bar.pack(fill="x")
        self.btn_start = ttk.Button(bar, text="开始扫描", width=10, command=self._start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(bar, text="停止", width=6, command=self._stop,
                                   state="disabled")
        self.btn_stop.pack(side="left", padx=(4, 0))

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        ttk.Label(bar, text="搜索").pack(side="left")
        self.e_filter = ttk.Entry(bar, textvariable=self.v_filter, width=18)
        self.e_filter.pack(side="left", padx=(4, 6))
        self.v_filter.trace_add("write", lambda *_a: self._apply_filter())
        ttk.Checkbutton(bar, text="仅 9030 在线", variable=self.v_only_mppc,
                        command=self._apply_filter).pack(side="left")
        ttk.Checkbutton(bar, text="不显示教师机", variable=self.v_hide_teacher,
                        command=self._apply_filter).pack(side="left", padx=(6, 0))

        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=8)
        for text, cmd, width in (("全选", lambda: self._select_all(True), 5),
                                 ("反选", self._invert, 5),
                                 ("清空", lambda: self._select_all(False), 5),
                                 ("仅 9030", self._select_mppc, 7),
                                 ("仅 Os-Easy", self._select_os_easy, 10)):
            ttk.Button(bar, text=text, width=width, command=cmd).pack(side="left", padx=1)

        self.btn_use = ttk.Button(bar, text="%s (0)" % self.use_label,
                                  command=self._use, state="disabled")
        self.btn_use.pack(side="right")
        ttk.Button(bar, text="关闭", width=6, command=self._close).pack(
            side="right", padx=(0, 4))
        # 右侧这一组按钮文字要短：窗口 1120 宽时，长文案会把「使用选中」挤出可见区
        for text, cmd, width in (("清缓存", self._clear_cache, 7),
                                 ("导出", self._export, 6),
                                 ("复制", self._copy_ips, 6)):
            ttk.Button(bar, text=text, width=width,
                       command=cmd).pack(side="right", padx=2)

        # ---- 表格 ----
        mid = ttk.Frame(self, padding=(8, 4))
        mid.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(mid, columns=[c[0] for c in COLUMNS], show="headings",
                                 selectmode="browse")
        for key, text, width, anchor in COLUMNS:
            self.tree.heading(key, text=text, command=lambda k=key: self._sort_by(k))
            self.tree.column(key, width=width, anchor=anchor, stretch=(key == "detail"))
        # 注意顺序：Tk 里**先定义的 tag 优先**。勾选高亮必须先定义，
        # 否则会被斑马纹的底色盖掉（看起来像没选中）。
        self.tree.tag_configure(TAG_PICKED, background="#c9e0ff", foreground="#0b2e5c")
        self.tree.tag_configure(TAG_ODD, background="#f7f9fb")
        self.tree.tag_configure(TAG_EVEN, background="#ffffff")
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

        # ---- 状态栏：进度 / 统计 / 已选 三段，互不覆盖 ----
        bottom = ttk.Frame(self, padding=(8, 0, 8, 8))
        bottom.pack(fill="x")
        self.progress = ttk.Progressbar(bottom, mode="determinate", maximum=100,
                                        length=200)
        self.progress.pack(side="left")
        ttk.Label(bottom, textvariable=self.v_status,
                  foreground="#555555").pack(side="left", padx=(10, 0))
        ttk.Label(bottom, textvariable=self.v_sel, foreground="#1f4e79",
                  font=("Microsoft YaHei", 9, "bold")).pack(side="right")
        ttk.Label(bottom, textvariable=self.v_stat,
                  foreground="#555555").pack(side="right", padx=12)

    def _bind_keys(self):
        """快捷键：只绑不影响输入的组合（输入框里的按键照常工作）。"""
        self.bind("<Control-a>", lambda _e: (self._select_all(True), "break")[1])
        self.bind("<Control-f>", lambda _e: (self._focus_search(), "break")[1])
        self.bind("<Escape>", lambda _e: self._close())
        self.bind("<Delete>", lambda _e: (self._select_all(False), "break")[1])
        self.bind("<Return>", lambda _e: self._on_return())

    def _on_return(self):
        """回车 = 主操作：有选中就直接用，没有就先扫描。"""
        if self.selected:
            self._use()
        else:
            self._start()

    def _focus_search(self):
        try:
            self.e_filter.focus_set()
            self.e_filter.select_range(0, "end")
        except tk.TclError:
            pass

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
        self.lbl_hint.configure(text=D.MODE_HINTS.get(self._mode(), ""))

    def _mode(self):
        return MODE_KEY_BY_LABEL.get(self.v_mode.get(), DEFAULT_MODE)

    # ---- 过滤 ----------------------------------------------------------
    def _teacher_ips(self):
        """已知的教师机地址：取自首页扫描缓存，不在这里重新扫 7777。"""
        try:
            from oseasy_toolkit.features.home import status
            cached = status.teachers_cached() or {}
        except Exception:                # noqa: BLE001 - 取不到就当没有教师机
            return set()
        return set(str(one).strip() for one in (cached.get("ips") or []) if one)

    def _refresh_teachers(self):
        """刷新教师机集合；返回它（缓存过期了就自动变空，不做额外探测）。"""
        self._teachers = self._teacher_ips()
        return self._teachers

    def _skip_teachers(self, targets):
        """把教师机地址从扫描目标里去掉；没勾选时原样返回。

        为什么在目标层跳过而不是扫描后丢弃：三重指纹会向 9003 发探测，而对教师机
        做 9003 探测会顶掉它已有的会话 —— 干脆不碰它（与「9003 跳过本机」同一考虑）。
        """
        if not self.v_hide_teacher.get():
            return list(targets)
        skip = self._refresh_teachers()
        if not skip:
            return list(targets)
        return [ip for ip in targets if str(ip) not in skip]

    def _hit_filter(self, rec):
        """一行是否通过当前过滤条件（搜索串 + 仅 9030 在线 + 不显示教师机）。"""
        if self.v_hide_teacher.get() and str(rec.get("ip")) in self._teachers:
            return False
        if self.v_only_mppc.get() and "mmpc" not in (rec.get("evidence") or []):
            # 老缓存里可能没有 evidence 列表，退回看 mmpc 字段
            if not rec.get("mmpc"):
                return False
        needle = (self.v_filter.get() or "").strip().lower()
        if not needle:
            return True
        hay = " ".join([str(rec.get("ip") or ""), str(rec.get("mac") or ""),
                        str(rec.get("label") or ""), str(rec.get("detail") or ""),
                        D.evidence_text(rec) or ""]).lower()
        return needle in hay

    def _visible_ips(self):
        return [ip for ip in self.order if self._hit_filter(self.rows[ip])]

    def _apply_filter(self):
        self._refresh_teachers()
        self._rebuild_tree()

    # ---- 缓存 ----------------------------------------------------------
    def _restore(self, data):
        self.rows = {}
        self.order = []
        for rec in data.get("rows") or []:
            self._add_row(rec, pump=False)
        self._sort_rows()
        self._rebuild_tree()
        summary = D.summarize(list(self.rows.values()))
        self.v_status.set("已载入上次结果｜点「开始扫描」重新扫描")
        self.v_stat.set("共 %d 台｜Os-Easy %d" % (summary["total"], summary["os-easy"]))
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
        # 重入保护：上一轮还在跑就拒绝开新的一轮。否则旧 worker 仍在往队列里塞
        # 命中行与 done，新表里会混进上一轮的机器，_finish 还会按旧统计写缓存。
        if self.stop_event is not None and not self.stop_event.is_set():
            messagebox.showinfo("提示", "扫描还在进行：先点「停止」再开始新的扫描。",
                                parent=self)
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
            raw_total = len(targets)
            targets = self._skip_teachers(targets)
            skipped = raw_total - len(targets)
        except Exception as exc:
            messagebox.showerror("网段错误", str(exc), parent=self)
            return
        self._reset()
        self._t0 = time.time()
        self.progress.configure(maximum=len(targets), value=0)
        mode = self._mode()
        note = "，已跳过 %d 个教师机地址" % skipped if skipped else ""
        self.v_status.set("正在用「%s」扫描 %d 个地址…%s"
                          % (self.v_mode.get(), len(targets), note))
        self.v_stat.set("扫描中…")
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.btn_use.configure(state="disabled")
        self.stop_event = threading.Event()
        self._stop_req = False
        # 每轮一个新队列：旧 worker 闭包里抓的是旧队列，消息不会串到新表里
        q = self.q = queue.Queue()

        def worker():
            try:
                rows = D.scan(targets=targets, mode=mode, timeout=timeout,
                              workers=workers, stop_event=self.stop_event,
                              on_progress=lambda d, t: q.put(("p", d, t)),
                              on_host=lambda r: q.put(("h", r)))
                q.put(("done", (rows, cidr, mode, timeout, workers)))
            except Exception as exc:
                q.put(("err", exc))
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
                    self._finish([], self.v_cidr.get().strip(), self._mode(), 0, 0,
                                 ok=False)
                    messagebox.showerror("扫描失败", str(msg[1]), parent=self)
        except queue.Empty:
            pass
        self._flush_tree()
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
        self.v_status.set("已扫描 %d/%d%s" % (done, total, rate))
        self.v_stat.set("命中 %d 台" % len(self.order))

    def _reset(self):
        self._tree_dirty = False
        self.rows.clear()
        self.order = []
        self.selected.clear()
        self.tree.delete(*self.tree.get_children())
        self._refresh_use()
        self.v_sel.set("已选 0")

    def _add_row(self, rec, pump=True):
        rec = D.finalize(dict(rec))
        ip = rec["ip"]
        if ip in self.rows:
            return
        self.rows[ip] = rec
        self.order.append(ip)
        if pump and self._hit_filter(rec):
            self.tree.insert("", "end", iid=ip, values=self._values(rec),
                             tags=self._tags(ip, len(self.order)))
        elif pump:
            # 有一条没过过滤（开着搜索框 / 勾了「仅 9030 在线」）就要重排整表；
            # 原来每条记录都重建一次 = O(n²)，/16 网段下界面直接无响应。
            # 改成打标记，由 _poll 每轮最多重建一次（1.34.0）。
            self._tree_dirty = True

    def _tags(self, ip, index):
        base = TAG_ODD if index % 2 else TAG_EVEN
        return (TAG_PICKED,) if ip in self.selected else (base,)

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

    def _heading(self, key, text):
        """表头文字 + 当前排序列的箭头（看不出排序方向时用户会反复点同一列）。"""
        # rank 没有独立表头（次键是 IP 升序），把箭头画在 IP 列上，
        # 否则默认排序在界面上完全没有提示
        column = "ip" if self._sort[0] == "rank" else self._sort[0]
        if column != key:
            return text
        # _sort[1]=True 表示 reverse（降序），箭头必须跟它一致；原来写反了
        return text + (ARROW_DOWN if self._sort[1] else ARROW_UP)

    def _flush_tree(self):
        """把本轮攒下的「需要重排」一次性做掉（每轮最多一次）。"""
        if not getattr(self, "_tree_dirty", False):
            return
        self._tree_dirty = False
        self._rebuild_tree()

    def _rebuild_tree(self):
        self._tree_dirty = False
        self.tree.delete(*self.tree.get_children())
        for key, text, _w, _a in COLUMNS:
            try:
                self.tree.heading(key, text=self._heading(key, text))
            except tk.TclError:
                pass
        visible = self._visible_ips()
        for index, ip in enumerate(visible):
            rec = self.rows.get(ip)
            if rec is not None:
                self.tree.insert("", "end", iid=ip, values=self._values(rec),
                                 tags=self._tags(ip, index))
        self._update_status(len(visible))

    def _finish(self, rows, cidr, mode, timeout, workers, ok=True, stopped=False):
        """收尾：ok=False（扫描抛异常）时不写缓存，保留上次的好数据。"""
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
        self.v_status.set("扫描完成%s｜结果已缓存" % tail)
        self.v_stat.set("共 %d 台｜Os-Easy %d｜未识别 %d｜仅 ARP %d" % (
            summary["total"], summary["os-easy"], summary["online"], summary["arp"]))
        try:
            scan_cache.save(list(self.rows.values()), cidr=cidr, mode=mode,
                            timeout=timeout, workers=workers)
        except Exception:
            self.v_status.set(self.v_status.get().replace("｜结果已缓存", "｜缓存写入失败"))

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
        self._repaint_row(ip)
        self._update_status()
        self._refresh_use()

    def _repaint_row(self, ip):
        """只重画一行：整表重建会让滚动位置跳走。"""
        try:
            index = self._visible_ips().index(ip)
        except ValueError:
            return
        try:
            self.tree.item(ip, values=self._values(self.rows[ip]),
                           tags=self._tags(ip, index))
        except tk.TclError:
            pass

    def _repaint_all(self):
        for index, ip in enumerate(self._visible_ips()):
            try:
                self.tree.item(ip, values=self._values(self.rows[ip]),
                               tags=self._tags(ip, index))
            except tk.TclError:
                pass

    def _select_all(self, on):
        """全选/清空**只作用于当前过滤后的可见项**：过滤了还全选整张表会很意外。"""
        visible = set(self._visible_ips())
        if on:
            self.selected |= visible
        else:
            self.selected -= visible
        self._repaint_all()
        self._update_status()
        self._refresh_use()

    def _invert(self):
        visible = set(self._visible_ips())
        self.selected ^= visible
        self._repaint_all()
        self._update_status()
        self._refresh_use()

    def _select_mppc(self):
        """只选「9030 有应答」的机器：投放 Agent 唯一真正可用的子集。"""
        self.selected = set(ip for ip, r in self.rows.items()
                            if "mmpc" in (r.get("evidence") or []) or r.get("mmpc"))
        self._repaint_all()
        self._update_status()
        self._refresh_use()

    def _select_os_easy(self):
        self.selected = set(ip for ip, r in self.rows.items()
                            if (r.get("kind") == "os-easy"
                                or r.get("label") == "Os-Easy 终端"))
        self._repaint_all()
        self._update_status()
        self._refresh_use()

    def _update_status(self, visible=None):
        summary = D.summarize(list(self.rows.values()))
        if visible is None:
            visible = len(self._visible_ips())
        shown = "" if visible == summary["total"] else "｜显示 %d" % visible
        self.v_stat.set("共 %d 台｜Os-Easy %d｜未识别 %d｜仅 ARP %d%s" % (
            summary["total"], summary["os-easy"], summary["online"],
            summary["arp"], shown))
        self.v_sel.set("已选 %d" % len(self.selected))

    def _refresh_use(self):
        n = len(self.selected)
        self.btn_use.configure(text="%s (%d)" % (self.use_label, n),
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

