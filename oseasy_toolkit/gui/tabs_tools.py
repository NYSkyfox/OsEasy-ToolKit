# -*- coding: utf-8 -*-
"""工具页签：抓包解析 / 反编译产物查询 / REA 会话。"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, ttk

from ..analysis import index_decompiled, make_catalog, pc2, q, rea
from ..capture import pcap
from .widgets import LogPanel, labeled_entry


class CaptureTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        left = ttk.LabelFrame(self, text="输入", padding=6)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.v_pcap = tk.StringVar(value="")
        self.v_out = tk.StringVar(value=os.path.abspath("pcap_out"))
        labeled_entry(left, "pcap", self.v_pcap, width=40, row=0)
        ttk.Button(left, text="选择…", command=self._pick).grid(row=0, column=2)
        labeled_entry(left, "输出目录", self.v_out, width=40, row=1)
        ttk.Button(left, text="浏览…", command=self._pick_out).grid(row=1, column=2)
        for i, (text, cmd, argv) in enumerate([
            ("分析(analyze)", "analyze", ["analyze"]),
            ("只解 9003", "dissect9003", ["dissect9003"]),
            ("媒体统计", "media", ["media"]),
        ], start=2):
            ttk.Button(left, text=text, command=lambda a=argv: self._run(a)).grid(
                row=i, column=0, sticky="we", pady=2)
        ttk.Label(left, text="依赖 tshark 4.x / capinfos", foreground="#666666").grid(
            row=6, column=0, columnspan=3, sticky="w")

        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=1, sticky="nsew")
        self.log = LogPanel(right, height=22)
        self.log.pack(fill="both", expand=True)
        btns = ttk.Frame(right)
        btns.pack(fill="x")
        ttk.Button(btns, text="打开报告", command=self._open_report).pack(side="left")
        ttk.Button(btns, text="清空", command=self.log.clear).pack(side="right")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)

    def _pick(self):
        p = filedialog.askopenfilename(filetypes=[("pcap", "*.pcap *.pcapng"), ("All", "*.*")])
        if p:
            self.v_pcap.set(p)

    def _pick_out(self):
        d = filedialog.askdirectory()
        if d:
            self.v_out.set(d)

    def _run(self, argv):
        src = self.v_pcap.get().strip()
        if not src:
            self.log.log("请选择 pcap", "err")
            return
        out = self.v_out.get().strip() or "pcap_out"
        args = list(argv) + [src, "-o", out]
        def work():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                pcap.main(args)
            return buf.getvalue()
        self.app.bg.submit(work, on_done=lambda text: self.log.log(text.strip() or "完成", "done"),
                           on_error=lambda e: self.log.log("失败: %s" % e, "err"))

    def _open_report(self):
        path = os.path.join(self.v_out.get().strip(), "REPORT.md")
        if os.path.isfile(path):
            os.startfile(path) if hasattr(os, "startfile") else None
            self.log.log("报告: %s" % path, "info")
        else:
            self.log.log("尚无报告文件", "warn")


class AnalysisTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.off = ttk.Frame(self.nb, padding=6)
        self.rea = ttk.Frame(self.nb, padding=6)
        self.nb.add(self.off, text="反编译产物")
        self.nb.add(self.rea, text="REA 会话")
        self._build_offline()
        self._build_rea()

    # ---------------- 离线 ----------------
    def _build_offline(self):
        f = self.off
        self.v_jsonl = tk.StringVar(value="")
        self.v_strings = tk.StringVar(value="")
        labeled_entry(f, "decompiled.jsonl", self.v_jsonl, width=48, row=0)
        ttk.Button(f, text="…", command=lambda: self._pick(self.v_jsonl)).grid(row=0, column=2)
        labeled_entry(f, "strings.txt(可空)", self.v_strings, width=48, row=1)
        ttk.Button(f, text="…", command=lambda: self._pick(self.v_strings)).grid(row=1, column=2)
        self.v_query = tk.StringVar(value="")
        labeled_entry(f, "查询(地址/名称/正则)", self.v_query, width=26, row=2)
        btns = ttk.Frame(f)
        btns.grid(row=3, column=0, columnspan=3, sticky="we", pady=4)
        for text, fn in (("统计", self.stat), ("显示", self.show), ("搜索", self.grep),
                         ("调用", self.calls), ("建索引", self.index), ("生成目录", self.catalog)):
            ttk.Button(btns, text=text, command=fn).pack(side="left", padx=2)
        self.out = tk.Text(f, height=18, wrap="word", font=("Consolas", 9))
        self.out.grid(row=4, column=0, columnspan=3, sticky="nsew", pady=4)
        f.rowconfigure(4, weight=1)
        f.columnconfigure(1, weight=1)

    def _pick(self, var):
        p = filedialog.askopenfilename()
        if p:
            var.set(p)

    def _records(self):
        path = self.v_jsonl.get().strip()
        if not path or not os.path.isfile(path):
            self.out.insert("end", "请选择有效的 decompiled.jsonl\n")
            return None
        return pc2.load(path)

    def _emit(self, text):
        self.out.insert("end", text + "\n")
        self.out.see("end")

    def stat(self):
        recs = self._records()
        if recs is None:
            return
        sizes = sorted(len(r.get("pseudocode") or "") for r in recs)
        empty = sum(1 for s in sizes if s == 0)
        self._emit("records %d  empty %d  bytes %d  median %d  max %d" % (
            len(recs), empty, sum(sizes), sizes[len(sizes) // 2] if sizes else 0,
            sizes[-1] if sizes else 0))

    def show(self):
        recs = self._records()
        if recs is None:
            return
        key = self.v_query.get().strip()
        hits = [r for r in recs if str(r.get("address")) == key] or \
               [r for r in recs if key.lower() in (r.get("name") or "").lower()]
        for r in hits[:8]:
            self._emit("=" * 70)
            self._emit("ADDR %s NAME %s STATUS %s" % (r.get("address"), r.get("name"), r.get("status")))
            self._emit(r.get("pseudocode") or "(empty)")
        self._emit("# %d hit(s)" % len(hits))

    def grep(self):
        recs = self._records()
        if recs is None:
            return
        import re
        try:
            rx = re.compile(self.v_query.get())
        except re.error as exc:
            self._emit("正则错误: %s" % exc)
            return
        n = 0
        for r in recs:
            body = r.get("pseudocode") or ""
            if rx.search(body):
                n += 1
                self._emit("--- %s %s" % (r.get("address"), r.get("name")))
                for i, line in enumerate(body.splitlines()):
                    if rx.search(line):
                        self._emit("  %5d: %s" % (i, line.strip()[:200]))
        self._emit("# %d function(s) matched" % n)

    def calls(self):
        recs = self._records()
        if recs is None:
            return
        key = self.v_query.get().strip()
        hits = [r for r in recs if str(r.get("address")) == key] or \
               [r for r in recs if key.lower() in (r.get("name") or "").lower()]
        import re
        for r in hits[:4]:
            body = r.get("pseudocode") or ""
            tg = sorted(set(re.findall(r"\b(FUN_[0-9a-f]+)\s*\(", body)))
            self._emit("%s %s  FUN_ targets %d" % (r.get("address"), r.get("name"), len(tg)))
            self._emit("  " + " ".join(tg))

    def index(self):
        recs = self._records()
        if recs is None:
            return
        outdir = filedialog.askdirectory(title="索引输出目录")
        if not outdir:
            return
        jsonl = self.v_jsonl.get()
        strings = self.v_strings.get().strip() or None

        def work():
            stats = index_decompiled.build(jsonl, strings, outdir, os.path.basename(jsonl))
            return json.dumps(stats, ensure_ascii=False)
        self.app.bg.submit(work, on_done=self._emit, on_error=lambda e: self._emit("失败: %s" % e))

    def catalog(self):
        recs = self._records()
        if recs is None:
            return
        out = filedialog.asksaveasfilename(defaultextension=".md")
        if not out:
            return
        make_catalog.build(os.path.dirname(self.v_jsonl.get()), out, "函数目录",
                           os.path.basename(self.v_jsonl.get()))
        self._emit("目录已写入 %s" % out)

    # ---------------- REA ----------------
    def _build_rea(self):
        f = self.rea
        self.v_target = tk.StringVar(value="")
        self.v_work = tk.StringVar(value=os.path.abspath("rea_work"))
        labeled_entry(f, "目标文件", self.v_target, width=44, row=0)
        ttk.Button(f, text="…", command=lambda: self._pick(self.v_target)).grid(row=0, column=2)
        labeled_entry(f, "工作目录", self.v_work, width=44, row=1)
        row = ttk.Frame(f)
        row.grid(row=2, column=0, columnspan=3, sticky="we", pady=4)
        ttk.Button(row, text="启动 daemon", command=self._start_daemon).pack(side="left")
        ttk.Button(row, text="停止 daemon", command=self._stop_daemon).pack(side="left", padx=4)
        self.lbl_d = ttk.Label(row, text="未启动", foreground="#666666")
        self.lbl_d.pack(side="left", padx=6)
        self.v_tool = tk.StringVar(value="list_procedures")
        labeled_entry(f, "工具", self.v_tool, width=24, row=3)
        self.v_args = tk.StringVar(value="{}")
        labeled_entry(f, "参数 JSON", self.v_args, width=40, row=4)
        ttk.Button(f, text="调用", command=self._call).grid(row=5, column=0, sticky="w", pady=4)
        self.out2 = tk.Text(f, height=14, wrap="word", font=("Consolas", 9))
        self.out2.grid(row=6, column=0, columnspan=3, sticky="nsew", pady=4)
        f.rowconfigure(6, weight=1)
        f.columnconfigure(1, weight=1)
        self.daemon = None

    def _start_daemon(self):
        target = self.v_target.get().strip()
        if not target or not os.path.isfile(target):
            self.out2.insert("end", "请选择有效的目标文件\n")
            return
        work = self.v_work.get().strip()
        os.makedirs(work, exist_ok=True)
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = dict(os.environ)
        env["PYTHONPATH"] = os.path.dirname(root) + os.pathsep + env.get("PYTHONPATH", "")
        self.daemon = subprocess.Popen(
            [sys.executable, "-c",
             "from oseasy_toolkit.analysis.rea import run_daemon; run_daemon(%r, %r)" % (target, work)],
            cwd=os.path.dirname(root), env=env)
        self.lbl_d.config(text="已启动 pid=%d" % self.daemon.pid, foreground="#1e7b34")

    def _stop_daemon(self):
        if self.daemon:
            self.daemon.terminate()
            self.daemon = None
        self.lbl_d.config(text="已停止", foreground="#666666")

    def _call(self):
        work = self.v_work.get().strip()
        try:
            args = json.loads(self.v_args.get() or "{}")
        except ValueError as exc:
            self.out2.insert("end", "参数不是合法 JSON: %s\n" % exc)
            return
        tool = self.v_tool.get().strip()

        def do():
            return rea.call_via_daemon(work, tool, args, timeout=1800)
        self.app.bg.submit(do, on_done=lambda r: self.out2.insert(
            "end", json.dumps(r, ensure_ascii=False, indent=1)[:20000] + "\n"),
            on_error=lambda e: self.out2.insert("end", "失败: %s\n" % e))
