# -*- coding: utf-8 -*-
"""补丁页：体检表（勾选/筛选/详情）、应用与还原（进度+汇总）、备份管理、运行时工具。"""
from __future__ import annotations

import json
import os
import time
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from ..patch import (broadcast, crypto, engine, memory, runtime_unlock,
                     shellcode, tables, verify)
from .widgets import LogPanel, labeled_entry

FILTERS = ("全部", "未修改", "已修改", "文件缺失", "异常")
ROW_TAGS = {"err": "err", "done": "done", "ok": "ok", "info": "info"}


def _read_bytes(path):
    """读整份文件并立即关句柄（R33）。

    Windows 上 open(...).read() 不关句柄，随后写回同一文件会撞
    PermissionError: 另一个程序正在使用。
    """
    with open(path, "rb") as fh:
        return fh.read()


class PatchTab(ttk.Frame):
    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.selected = set()
        self.rows = []
        self._row_by_key = {}
        self._report = None
        self._filter = tk.StringVar(value="全部")
        self._search = tk.StringVar(value="")
        # 体检是后台任务（R32）：记录在跑/待办状态，避免重复排队
        self._refreshing = False
        self._refresh_pending = False
        self._refreshing_dir = None
        self._closing = False
        self._action_buttons = []
        self._build()

    def _build(self):
        self._build_dir()
        self._build_actions()
        self._build_main()
        self._build_tools()
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)
        self.refresh()

    def _build_dir(self):
        top = ttk.LabelFrame(self, text="安装目录", padding=4)
        top.grid(row=0, column=0, sticky="we")
        self.v_dir = tk.StringVar(value=self._guess_dir())
        labeled_entry(top, "目录", self.v_dir, width=58, row=0)
        ttk.Button(top, text="浏览…", command=self._browse).grid(row=0, column=2, padx=4)
        ttk.Button(top, text="打开", command=self._open_dir).grid(row=0, column=3)
        self.btn_check = ttk.Button(top, text="检测状态", command=self.refresh)
        self.btn_check.grid(row=0, column=4, padx=4)
        self.lbl_summary = ttk.Label(top, text="", foreground="#666666")
        self.lbl_summary.grid(row=1, column=0, columnspan=5, sticky="w", pady=(4, 0))
        self.v_dir.trace_add("write", self._sync_paths)

    def _build_actions(self):
        bar = ttk.Frame(self)
        bar.grid(row=1, column=0, sticky="we", pady=(4, 0))
        ttk.Label(bar, text="筛选").pack(side="left")
        cb = ttk.Combobox(bar, textvariable=self._filter, values=FILTERS,
                          state="readonly", width=9)
        cb.pack(side="left", padx=(2, 8))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._render())
        ttk.Label(bar, text="搜索").pack(side="left")
        ent = ttk.Entry(bar, textvariable=self._search, width=16)
        ent.pack(side="left", padx=(2, 8))
        self._search.trace_add("write", lambda *_a: self._render())
        for text, cmd in (("全选可应用", self._select_applicable),
                          ("全不选", lambda: self._select_all(False)),
                          ("应用选中", self.apply_selected),
                          ("还原选中", self.restore_selected),
                          ("备份全部回滚", self.rollback_all),
                          ("导出报告", self.export_report)):
            btn = ttk.Button(bar, text=text, command=cmd)
            btn.pack(side="left", padx=(8, 2) if text == "应用选中" else 2)
            self._action_buttons.append(btn)
        self.prog = ttk.Progressbar(bar, mode="determinate", maximum=100, length=120)
        self.prog.pack(side="right", padx=(6, 0))
        self.lbl_prog = ttk.Label(bar, text="", foreground="#666666")
        self.lbl_prog.pack(side="right")

    def _build_main(self):
        paned = ttk.Panedwindow(self, orient="horizontal")
        paned.grid(row=2, column=0, sticky="nsew", pady=4)
        left = ttk.Frame(paned)
        paned.add(left, weight=3)
        cols = ("sel", "state", "name", "kind", "files", "note")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", height=12)
        for col, title, width in (("sel", "☑", 30), ("state", "状态", 88),
                                  ("name", "名称", 236), ("kind", "类型", 76),
                                  ("files", "目标文件", 168), ("note", "备注", 150)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="w",
                             stretch=(col in ("name", "files", "note")))
        self.tree.tag_configure("err", foreground="#b00020")
        self.tree.tag_configure("done", foreground="#1e7b34")
        self.tree.tag_configure("ok", foreground="#1f4e79")
        self.tree.tag_configure("info", foreground="#666666")
        tbar = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        tbar.grid(row=0, column=1, sticky="ns")
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<space>", lambda _e: self._toggle_current())
        self.lbl_hint = ttk.Label(
            left, text="点行任意位置切换勾选；双击查看详情；空格切换当前行。",
            foreground="#666666")
        self.lbl_hint.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))

        right = ttk.Panedwindow(paned, orient="vertical")
        paned.add(right, weight=2)
        det = ttk.LabelFrame(right, text="详情", padding=4)
        right.add(det, weight=2)
        self.detail = tk.Text(det, height=9, wrap="word", font=("Consolas", 9),
                              background="#fbfbfb")
        dbar = ttk.Scrollbar(det, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=dbar.set, state="disabled")
        self.detail.grid(row=0, column=0, sticky="nsew")
        dbar.grid(row=0, column=1, sticky="ns")
        det.rowconfigure(0, weight=1)
        det.columnconfigure(0, weight=1)
        logf = ttk.LabelFrame(right, text="日志", padding=4)
        right.add(logf, weight=3)
        self.log = LogPanel(logf, height=10)
        self.log.pack(fill="both", expand=True)
        btns = ttk.Frame(logf)
        btns.pack(fill="x", pady=(2, 0))
        ttk.Button(btns, text="清空", command=self.log.clear).pack(side="right")
        ttk.Button(btns, text="保存", command=self._save_log).pack(side="right", padx=4)

    def _build_tools(self):
        tools = ttk.Notebook(self)
        tools.grid(row=3, column=0, sticky="nsew")
        self.tools = tools
        self._tab_memory(tools)
        self._tab_backup(tools)
        self._tab_password(tools)
        self._tab_unlock(tools)
        self._tab_fake_screen(tools)
        self._tab_broadcast(tools)

    def _guess_dir(self):
        for d in tables.DEFAULT_DIRS:
            if os.path.isdir(d):
                return d
        return os.getcwd()

    def _browse(self):
        d = filedialog.askdirectory()
        if d:
            self.v_dir.set(d)

    def _open_dir(self):
        d = self.v_dir.get()
        if not os.path.isdir(d):
            self.log.log("目录不存在: %s" % d, "err")
            return
        try:
            if os.name == "nt":
                os.startfile(d)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", d])
        except Exception as exc:
            self.log.log("打开目录失败: %s" % exc, "warn")

    def _log_cb(self, text, tag="info"):
        self.app.bg.post(lambda: self.log.log(text, tag))

    def _save_log(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                            initialfile="patch_log.txt")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.log.dump())
        self.log.log("日志已保存 %s" % path, "done")

    # ---- 报告与渲染 ----------------------------------------------------
    def refresh(self, sync=False):
        """重新检测状态（verify 带缓存，文件未变时几乎不耗磁盘）。

        R32：未命中缓存时要逐个目标读几十 MB 算 MD5，放主线程会让界面白屏一下，
        所以默认丢到后台线程；sync=True 保留同步语义，供 --dir 启动分支与
        自动化测试使用（那种场景没有人盯着界面）。
        """
        if self._closing:
            return
        d = self.v_dir.get()
        if not os.path.isdir(d):
            self.log.log("目录不存在: %s" % d, "err")
            self.lbl_summary.config(text="目录不存在", foreground="#b00020")
            return
        if sync:
            try:
                self._apply_report(verify.report(d))
            except Exception as exc:
                self._refresh_error(exc)
            return
        if self._refreshing:
            # 已有一次检测在跑：只记一个待办，等它结束再补一次，不排队几十次
            self._refresh_pending = True
            return
        self._refreshing = True
        self._refreshing_dir = d
        self._set_refbusy(True)
        self.lbl_summary.config(text="正在检测状态…", foreground="#666666")
        self.app.bg.submit(lambda: verify.report(d),
                           on_done=self._refresh_done,
                           on_error=self._refresh_error)

    def _set_refbusy(self, busy):
        """检测期间禁用相关按钮，避免重复点（按钮本身也是防重入的一层）。"""
        state = "disabled" if busy else "normal"
        for btn in [self.btn_check] + list(self._action_buttons):
            try:
                btn.configure(state=state)
            except tk.TclError:
                pass

    def _refresh_done(self, rep):
        self._refreshing = False
        self._set_refbusy(False)
        _pending, self._refresh_pending = self._refresh_pending, False
        # 期间换过目录：这份结果已经过期，直接丢掉重跑。
        # 若照旧渲染，会先闪一屏"文件缺失"再纠正（启动时默认目录的那次检测最常撞上）。
        if not self._closing and self.v_dir.get() != self._refreshing_dir:
            self.refresh()
            return
        self._apply_report(rep)

    def _refresh_error(self, exc):
        self._refreshing = False
        self._refresh_pending = False
        self._set_refbusy(False)
        self.lbl_summary.config(text="状态检测失败", foreground="#b00020")
        self.log.log("状态检测失败: %s" % exc, "err")

    def _apply_report(self, rep):
        """把一份体检报告渲染到界面（主线程调用）。"""
        self._report = rep
        self.rows = self._collect_rows(rep)
        self._row_by_key = dict((r["key"], r) for r in self.rows)
        self._render()
        stat = verify.summary(rep)
        self.lbl_summary.config(
            text="共 %d 项 · 可应用 %d · 已修改 %d · 文件缺失 %d · 异常 %d"
                 % (stat["total"], stat["apply"], stat["applied"],
                    stat["missing"], stat["bad"]),
            foreground="#666666")
        self.log.log("状态检测完成：%d 项（可应用 %d）"
                     % (stat["total"], stat["apply"]), "info")
        self._mem_fill()
        self._backup_refresh(silent=True)

    def _collect_rows(self, rep):
        rows = []
        for r in rep["solutions"]:
            rows.append({
                "key": r["key"], "kind": "文件方案", "name": r["name"],
                "files": r.get("files") or [r.get("target", "")],
                "state": r.get("state", "-"), "tag": r.get("tag", "info"),
                "desc": r.get("desc", ""), "tag_text": r.get("tag_text", ""),
                "backup": r.get("backup", False), "needs_stop": False,
                "md5": r.get("md5"), "md5_match": r.get("md5_match"),
                "size": r.get("size"), "size_match": r.get("size_match"),
                "note": "重启进程/系统后生效",
            })
        for r in rep["extra"]:
            rows.append({
                "key": r["key"], "kind": "扩展目标", "name": r["name"],
                "files": r.get("files") or [],
                "state": r.get("state", "-"), "tag": r.get("tag", "info"),
                "desc": r.get("desc", ""), "tag_text": r.get("tag_text", ""),
                "backup": r.get("backup", False), "needs_stop": False,
                "note": "重启进程/系统后生效",
            })
        m = rep.get("mmpc") or {}
        rows.append({
            "key": "mmpc_file", "kind": "MMPC 文件", "name": "禁用行为管控（文件 patch）",
            "files": m.get("files") or ["MMPC.exe"],
            "state": m.get("state", "-"), "tag": m.get("tag", "info"),
            "desc": "把 MMPC.exe 行为管控分发函数入口改成 return 0；对断网/USB/应用限制生效。",
            "tag_text": "[文件·需停服务]", "backup": m.get("backup", False),
            "needs_stop": True, "md5": m.get("md5"), "md5_match": m.get("md5_match"),
            "size": m.get("size"), "size_match": m.get("size_match"),
            "note": "需先停 MMPC 服务",
        })
        return rows

    def _visible_rows(self):
        flt = self._filter.get()
        text = (self._search.get() or "").strip().lower()
        out = []
        for row in self.rows:
            state = row["state"]
            if flt == "未修改" and state != "未修改":
                continue
            if flt == "已修改" and not state.startswith("已修改"):
                continue
            if flt == "文件缺失" and state != "文件缺失":
                continue
            if flt == "异常" and row["tag"] != "err":
                continue
            if text:
                hay = " ".join([row["name"], row["key"], row["kind"],
                                " ".join(row["files"]), row["state"],
                                row["tag_text"], row["desc"]]).lower()
                if text not in hay:
                    continue
            out.append(row)
        return out

    def _render(self):
        self.tree.delete(*self.tree.get_children())
        for row in self._visible_rows():
            self._insert_row(row)
        n = len(self.tree.get_children())
        self.lbl_hint.config(
            text="显示 %d 项 · 点行任意位置切换勾选，双击看详情" % n)

    def _insert_row(self, row):
        mark = "☑" if row["key"] in self.selected else "☐"
        self.tree.insert("", "end", iid=row["key"],
                         tags=(ROW_TAGS.get(row["tag"], "info"),),
                         values=(mark, row["state"], row["name"], row["kind"],
                                 ", ".join(row["files"]), row["note"]))

    def _mark_row(self, key, state=None, tag=None, ok=None):
        if key not in self._row_by_key:
            return
        row = self._row_by_key[key]
        if state:
            row["state"] = state
        if tag:
            row["tag"] = tag
        if self.tree.exists(key):
            self.tree.item(key, tags=(ROW_TAGS.get(row["tag"], "info"),))
            values = list(self.tree.item(key, "values"))
            values[0] = "☑" if key in self.selected else "☐"
            if state:
                values[1] = state
            self.tree.item(key, values=values)

    # ---- 选择 ----------------------------------------------------------
    def _toggle_key(self, key):
        if key in self.selected:
            self.selected.discard(key)
        else:
            self.selected.add(key)
        self._mark_row(key)
        if key in self._row_by_key:
            self._show_detail(self._row_by_key[key])

    def _toggle_current(self):
        sel = self.tree.selection()
        if sel:
            self._toggle_key(sel[0])

    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        row = self.tree.identify_row(event.y)
        if row:
            self._toggle_key(row)
            return "break"

    def _on_double(self, event):
        row = self.tree.identify_row(event.y)
        if row and row in self._row_by_key:
            self._show_detail(self._row_by_key[row])

    def _on_select(self, _event=None):
        sel = self.tree.selection()
        if sel and sel[0] in self._row_by_key:
            self._show_detail(self._row_by_key[sel[0]])

    def _select_all(self, on):
        self.selected = set(r["key"] for r in self._visible_rows()) if on else set()
        self._render()

    def _select_applicable(self):
        keys = set()
        for row in self._visible_rows():
            if row["state"] == "未修改" and row["tag"] != "err":
                keys.add(row["key"])
        self.selected = keys
        self._render()
        self.log.log("已选中 %d 项可应用目标（已修改/缺失项不选）" % len(keys), "info")

    def _show_detail(self, row):
        lines = ["名称: %s" % row["name"],
                 "类型: %s %s" % (row["kind"], row.get("tag_text") or ""),
                 "状态: %s" % row["state"],
                 "文件: %s" % ", ".join(row["files"]),
                 "备份: %s" % ("有（.bak）" if row.get("backup") else "无"),
                 "前置: %s" % ("需先停 MMPC 服务" if row.get("needs_stop") else "无"),
                 ""]
        if row.get("md5"):
            lines.append("MD5: %s%s" % (
                row["md5"],
                "  [与样本不符]" if row.get("md5_match") is False else ""))
        if row.get("size") is not None:
            lines.append("大小: %s 字节%s" % (
                row["size"],
                "  [与样本不符]" if row.get("size_match") is False else ""))
        lines.append("")
        lines.append(row.get("desc") or "（数据表未提供说明）")
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", "\n".join(lines))
        self.detail.configure(state="disabled")

    # ---- 批量执行（进度 + 汇总） ---------------------------------------
    def _prog_start(self, text, total):
        self.prog.configure(value=0, maximum=max(1, total))
        self.lbl_prog.config(text=text)
        self.log.log(text, "head")

    def _batch_step(self, key, ok, msg, idx, total):
        self.prog.configure(value=idx + 1)
        self.lbl_prog.config(text="%d/%d" % (idx + 1, total))
        self._mark_row(key, state="已修改" if ok else "失败",
                       tag="done" if ok else "err")
        self.log.log("%s: %s %s" % (key, "OK" if ok else "FAIL", msg),
                     "done" if ok else "err")

    def _batch_done(self, results, title):
        ok_n = sum(1 for _k, ok, _m in results if ok)
        fail = [k for k, ok, _m in results if not ok]
        self.prog.configure(value=len(results), maximum=max(1, len(results)))
        self.lbl_prog.config(text="完成 %d/%d" % (ok_n, len(results)))
        self.log.log("%s 完成：成功 %d，失败 %d%s"
                     % (title, ok_n, len(fail),
                        "（%s）" % ", ".join(fail) if fail else ""),
                     "done" if not fail else "warn")
        self.refresh()

    def _batch_error(self, exc):
        self.lbl_prog.config(text="失败")
        self.log.log("执行异常: %s" % exc, "err")
        self.refresh()

    def _run_batch(self, items, title):
        total = len(items)
        self._prog_start("%s（%d 项）" % (title, total), total)

        def work():
            results = []
            for idx, (key, fn) in enumerate(items):
                try:
                    ok, msg = fn()
                except Exception as exc:
                    ok, msg = False, "%s: %s" % (type(exc).__name__, exc)
                results.append((key, ok, msg))
                self.app.bg.post(lambda k=key, o=ok, m=msg, i=idx:
                                 self._batch_step(k, o, m, i, total))
            return results
        self.app.bg.submit(work, on_done=lambda res: self._batch_done(res, title),
                           on_error=self._batch_error)

    # ---- 应用 / 还原 / 回滚 / 导出 -------------------------------------
    def _apply_items(self, keys):
        d = self.v_dir.get()
        items = []
        for sol in tables.SOLUTIONS:
            if sol["key"] in keys:
                items.append((sol["key"], lambda s=sol: engine.apply_solution(d, s)))
        for tgt in tables.EXTRA_TARGETS:
            if tgt["key"] in keys:
                items.append((tgt["key"],
                              lambda t=tgt: (engine.apply_target(d, t, self._log_cb),
                                             "完成")))
        if "mmpc_file" in keys:
            items.append(("mmpc_file",
                          lambda: (engine.mmpc_file_patch(d, self._log_cb), "完成")))
        return items

    def apply_selected(self):
        keys = [r["key"] for r in self.rows if r["key"] in self.selected]
        if not keys:
            self.log.log("未选中任何项", "warn")
            return
        preview = ["%s · %s" % (self._row_by_key[k]["name"],
                                ", ".join(self._row_by_key[k]["files"]))
                   for k in keys[:12]]
        if len(keys) > 12:
            preview.append("… 另外 %d 项" % (len(keys) - 12))
        need_stop = [k for k in keys if self._row_by_key[k].get("needs_stop")]
        msg = ("将修改 %d 个目标（自动备份 .bak）：\n\n%s\n\n%s继续？"
               % (len(keys), "\n".join(preview),
                  "警告：含需先停 MMPC 服务的项，请确认服务已停止。\n\n"
                  if need_stop else ""))
        if not self.app.confirm(msg):
            return
        self._run_batch(self._apply_items(keys), "应用补丁")

    def restore_selected(self):
        keys = [r["key"] for r in self.rows if r["key"] in self.selected]
        if not keys:
            self.log.log("未选中任何项", "warn")
            return
        no_bak = [k for k in keys if not self._row_by_key[k].get("backup")]
        d = self.v_dir.get()
        items = []
        for sol in tables.SOLUTIONS:
            if sol["key"] in keys:
                items.append((sol["key"], lambda s=sol: engine.restore_solution(d, s)))
        for tgt in tables.EXTRA_TARGETS:
            if tgt["key"] in keys:
                items.append((tgt["key"],
                              lambda t=tgt: (engine.restore_target(d, t, self._log_cb),
                                             "完成")))
        if "mmpc_file" in keys:
            items.append(("mmpc_file",
                          lambda: (engine.mmpc_file_restore(d, self._log_cb), "完成")))
        extra = ("\n\n其中 %d 项没有备份，会被跳过。" % len(no_bak)) if no_bak else ""
        if not self.app.confirm("从 .bak 还原 %d 个目标？%s" % (len(items), extra)):
            return
        self._run_batch(items, "还原补丁")

    def rollback_all(self):
        files = verify.backup_files(self.v_dir.get())
        if not files:
            self.log.log("该目录没有备份文件（.bak）", "warn")
            return
        if not self.app.confirm("发现 %d 个备份文件，全部回滚到备份内容？" % len(files)):
            return
        items = [(f["name"], lambda p=f["path"], t=f["original"]:
                  verify.restore_backup(p, t)) for f in files]
        self._run_batch(items, "备份回滚")

    def export_report(self):
        rep = self._report
        if rep is None:
            # 体检已改后台线程：无报告时不要在导出按钮里同步跑一遍（R32）
            self.log.log("状态检测尚未完成，请稍候再导出", "warn")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json", initialfile="patch_report.json",
            filetypes=[("JSON", "*.json"), ("Markdown", "*.md")])
        if not path:
            return
        try:
            if path.lower().endswith(".md"):
                fence = chr(96) * 3
                lines = ["# 补丁体检报告", "", "目录: %s" % self.v_dir.get(), "",
                         fence, verify.format_report(rep), fence, ""]
                for row in self.rows:
                    lines.append("## %s（%s）" % (row["name"], row["kind"]))
                    lines.append("")
                    lines.append("- 状态: %s" % row["state"])
                    lines.append("- 文件: %s" % ", ".join(row["files"]))
                    lines.append("- 说明: %s" % (row["desc"] or "-"))
                    lines.append("")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write("\n".join(lines))
            else:
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump({"dir": self.v_dir.get(),
                               "summary": verify.summary(rep),
                               "report": rep}, fh, ensure_ascii=False,
                              indent=1, default=str)
            self.log.log("报告已导出 %s" % path, "done")
        except Exception as exc:
            self.log.log("导出失败: %s" % exc, "err")

    def shutdown(self):
        """退出钩子（R36）：本页不持有长驻服务，只阻止后台结果再回写界面。"""
        self._closing = True
        self._refresh_pending = False
        if self._refreshing:
            self.log.log("退出时仍有状态检测在后台运行，结果将被丢弃", "warn")

    # ---- 内存 patch ----------------------------------------------------
    def _tab_memory(self, nb):
        f = ttk.Frame(nb, padding=4)
        nb.add(f, text="内存 patch")
        ttk.Label(f, text="运行时生效，重启丢失；需 Windows + 管理员。勾选后批量启用/还原。",
                  foreground="#666666").grid(row=0, column=0, columnspan=3, sticky="w")
        cols = ("sel", "num", "title", "proc", "module", "offset", "anchor", "state")
        self.mem_tree = ttk.Treeview(f, columns=cols, show="headings", height=7)
        for col, title, width in (("sel", "☑", 30), ("num", "编号", 44),
                                  ("title", "名称", 190), ("proc", "进程", 110),
                                  ("module", "模块", 130), ("offset", "文件偏移", 90),
                                  ("anchor", "锚点", 60), ("state", "状态", 96)):
            self.mem_tree.heading(col, text=title)
            self.mem_tree.column(col, width=width, anchor="w",
                                 stretch=(col in ("title", "proc", "module")))
        self.mem_tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=4)
        mbar = ttk.Scrollbar(f, orient="vertical", command=self.mem_tree.yview)
        mbar.grid(row=1, column=2, sticky="ns")
        self.mem_tree.configure(yscrollcommand=mbar.set)
        self.mem_tree.tag_configure("ok", foreground="#1f4e79")
        self.mem_tree.tag_configure("err", foreground="#b00020")
        self.mem_tree.bind("<Button-1>", self._mem_click)
        self.mem_tree.bind("<<TreeviewSelect>>", self._mem_select)
        self.mem_selected = set()
        side = ttk.Frame(f)
        side.grid(row=2, column=0, columnspan=3, sticky="we")
        ttk.Button(side, text="启用选中", command=lambda: self._mem_run(True)).pack(side="left")
        ttk.Button(side, text="还原选中",
                   command=lambda: self._mem_run(False)).pack(side="left", padx=4)
        ttk.Button(side, text="全选",
                   command=lambda: self._mem_select_all(True)).pack(side="left")
        ttk.Button(side, text="全不选",
                   command=lambda: self._mem_select_all(False)).pack(side="left", padx=4)
        self.lbl_mem = ttk.Label(f, text="", foreground="#666666")
        self.lbl_mem.grid(row=3, column=0, columnspan=3, sticky="w")
        f.rowconfigure(1, weight=1)
        f.columnconfigure(0, weight=1)
        self._mem_fill()

    def _mem_fill(self):
        rep = self._report if self._report else {"mem": []}
        self.mem_tree.delete(*self.mem_tree.get_children())
        for row in rep.get("mem", []):
            sites = row.get("sites") or []
            offset = row.get("file_offset")
            anchors = row.get("anchor_count")
            state = self._mem_state(sites)
            self.mem_tree.insert("", "end", iid=row["num"], values=(
                "☑" if row["num"] in self.mem_selected else "☐",
                row["num"], row["title"], row.get("proc", ""), row["module"],
                ("0x%X" % offset) if offset is not None else "-",
                ("%d 次" % anchors) if anchors is not None else "-",
                state),
                tags=("ok" if not state.startswith(("不可", "模块")) else "err",))

    @staticmethod
    def _mem_state(site_infos):
        """按写入点汇总可定位状态；多点补丁显示 ×N。"""
        if not site_infos:
            return "模块缺失"
        total = len(site_infos)
        good = 0
        for site in site_infos:
            if site.get("anchor_count") is None:
                continue
            if site["anchor_count"] and site.get("file_offset") is not None:
                good += 1
        if good == total:
            return "可定位" if total == 1 else "可定位 ×%d" % total
        if good == 0:
            return "不可定位"
        return "部分可定位 %d/%d" % (good, total)

    def _mem_click(self, event):
        if self.mem_tree.identify_region(event.x, event.y) != "cell":
            return
        row = self.mem_tree.identify_row(event.y)
        if row:
            self._mem_toggle(row)
            return "break"

    def _mem_toggle(self, num):
        if num in self.mem_selected:
            self.mem_selected.discard(num)
        else:
            self.mem_selected.add(num)
        self._mem_mark(num)

    def _mem_mark(self, num):
        if self.mem_tree.exists(num):
            values = list(self.mem_tree.item(num, "values"))
            values[0] = "☑" if num in self.mem_selected else "☐"
            self.mem_tree.item(num, values=values)

    def _mem_select_all(self, on):
        self.mem_selected = set(s["num"] for s in tables.MEM_PATCHES) if on else set()
        for spec in tables.MEM_PATCHES:
            self._mem_mark(spec["num"])

    def _mem_select(self, _event=None):
        sel = self.mem_tree.selection()
        if not sel:
            return
        num = sel[0]
        spec = next((s for s in tables.MEM_PATCHES if s["num"] == num), None)
        if spec:
            sites = memory.sites_of(spec)
            where = "；".join("0x%X %s" % (s["rva"], s["label"]) for s in sites)
            self.lbl_mem.config(text="%s %s · 写入点 %d 处：%s · 效果: %s"
                                % (spec["num"], spec["title"], len(sites), where,
                                   spec.get("effect", "")))

    def _mem_specs_selected(self):
        return [s for s in tables.MEM_PATCHES if s["num"] in self.mem_selected]

    def _mem_run(self, enable):
        specs = self._mem_specs_selected()
        if not specs:
            self.log.log("未选择内存 patch（在表里勾选）", "warn")
            return
        verb = "启用" if enable else "还原"
        if not self.app.confirm("对 %d 条内存 patch 执行%s？" % (len(specs), verb)):
            return
        total = len(specs)
        self._prog_start("内存 patch %s（%d 条）" % (verb, total), total)

        def work():
            results = []
            for idx, spec in enumerate(specs):
                ok = memory.mem_patch_full(spec, self._log_cb, enable=enable)
                results.append((spec["num"], ok, "完成"))
                self.app.bg.post(lambda n=spec["num"], o=ok, i=idx:
                                 self._batch_step(n, o, "完成", i, total))
            return results
        self.app.bg.submit(work, on_done=lambda res: self._mem_done(res, verb),
                           on_error=self._batch_error)

    def _mem_done(self, results, verb):
        ok_n = sum(1 for _n, ok, _m in results if ok)
        self.lbl_prog.config(text="内存 %s %d/%d" % (verb, ok_n, len(results)))
        self.log.log("内存 patch %s：成功 %d / %d" % (verb, ok_n, len(results)),
                     "done" if ok_n == len(results) else "warn")

    # ---- 备份管理 ------------------------------------------------------
    def _tab_backup(self, nb):
        f = ttk.Frame(nb, padding=4)
        nb.add(f, text="备份管理")
        ttk.Label(f, text="目录下的 .bak 备份；回滚 = 用备份覆盖原文件（备份本身保留）。",
                  foreground="#666666").grid(row=0, column=0, columnspan=2, sticky="w")
        cols = ("name", "size", "mtime", "orig")
        self.bak_tree = ttk.Treeview(f, columns=cols, show="headings", height=6)
        for col, title, width in (("name", "备份文件", 260), ("size", "大小", 90),
                                  ("mtime", "时间", 150), ("orig", "原文件", 120)):
            self.bak_tree.heading(col, text=title)
            self.bak_tree.column(col, width=width, anchor="w")
        self.bak_tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=4)
        bbar = ttk.Scrollbar(f, orient="vertical", command=self.bak_tree.yview)
        bbar.grid(row=1, column=2, sticky="ns")
        self.bak_tree.configure(yscrollcommand=bbar.set)
        side = ttk.Frame(f)
        side.grid(row=2, column=0, columnspan=3, sticky="we")
        ttk.Button(side, text="刷新", command=self._backup_refresh).pack(side="left")
        ttk.Button(side, text="回滚选中",
                   command=self._backup_restore_selected).pack(side="left", padx=4)
        ttk.Button(side, text="删除选中备份",
                   command=self._backup_delete_selected).pack(side="left")
        self.lbl_bak = ttk.Label(f, text="", foreground="#666666")
        self.lbl_bak.grid(row=3, column=0, columnspan=3, sticky="w")
        f.rowconfigure(1, weight=1)
        f.columnconfigure(0, weight=1)

    def _backup_refresh(self, silent=False):
        # bak_tree 在 _build_tools 里建好之后才会有人调到这里（R49 的恒真守卫已删）
        files = verify.backup_files(self.v_dir.get())
        self.bak_tree.delete(*self.bak_tree.get_children())
        self._bak_items = {}
        for idx, item in enumerate(files):
            iid = "b%d" % idx
            self._bak_items[iid] = item
            self.bak_tree.insert("", "end", iid=iid, values=(
                item["name"],
                ("%d B" % item["size"]) if item["size"] is not None else "-",
                time.strftime("%Y-%m-%d %H:%M:%S",
                              time.localtime(item["mtime"])) if item["mtime"] else "-",
                "存在" if item["original_exists"] else "缺失"))
        self.lbl_bak.config(text="共 %d 个备份文件" % len(files))
        if not silent:
            self.log.log("备份列表已刷新：%d 个" % len(files), "info")

    def _bak_selected(self):
        items = getattr(self, "_bak_items", {})
        return [items[iid] for iid in self.bak_tree.selection() if iid in items]

    def _backup_restore_selected(self):
        items = self._bak_selected()
        if not items:
            self.log.log("未选择备份文件", "warn")
            return
        if not self.app.confirm("用 %d 个备份覆盖对应原文件？" % len(items)):
            return
        self._run_batch([(it["name"], lambda i=it: verify.restore_backup(i["path"],
                                                                       i["original"]))
                         for it in items], "备份回滚")

    def _backup_delete_selected(self):
        items = self._bak_selected()
        if not items:
            self.log.log("未选择备份文件", "warn")
            return
        if not self.app.confirm("删除 %d 个备份文件？删除后无法再回滚。" % len(items)):
            return

        def work():
            results = []
            for it in items:
                try:
                    os.remove(it["path"])
                    results.append((it["name"], True, "已删除"))
                except OSError as exc:
                    results.append((it["name"], False, str(exc)))
            return results
        self._prog_start("删除备份（%d 个）" % len(items), len(items))
        self.app.bg.submit(work, on_done=self._bak_delete_done,
                           on_error=self._batch_error)

    def _bak_delete_done(self, results):
        for name, ok, msg in results:
            self.log.log("%s: %s %s" % (name, "OK" if ok else "FAIL", msg),
                         "done" if ok else "err")
        self._backup_refresh()

    # ---- 密码 ----------------------------------------------------------
    def _tab_password(self, nb):
        f = ttk.Frame(nb, padding=6)
        nb.add(f, text="core.conf 密码")
        self.v_conf = tk.StringVar(value=self._derive("core.conf"))
        self.v_stu = tk.StringVar(value=self._derive("Student.exe"))
        labeled_entry(f, "core.conf", self.v_conf, width=52, row=0)
        labeled_entry(f, "Student.exe", self.v_stu, width=52, row=1)
        ttk.Button(f, text="读取明文密码",
                   command=self.read_pw).grid(row=2, column=0, sticky="w", pady=4)
        ttk.Button(f, text="设置新密码",
                   command=self.set_pw).grid(row=2, column=1, sticky="w")
        ttk.Label(f, text="算法: Crypto++ Mash + DES-EDE2-CBC + HMAC-SHA1；"
                          "写回时自动重算 /MD5/ 签名；路径跟随安装目录自动更新。",
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def _sync_paths(self, *_args):
        """安装目录变化时同步各子页默认路径（修掉此前路径不跟随的问题）。"""
        if hasattr(self, "v_conf"):
            self.v_conf.set(self._derive("core.conf"))
        if hasattr(self, "v_stu"):
            self.v_stu.set(self._derive("Student.exe"))
        if hasattr(self, "v_bin"):
            self.v_bin.set(self._derive("MultiClient.exe"))
            self.v_bout.set(os.path.join(self.v_dir.get(), "MultiClient.patched.exe"))

    def _pp(self):
        try:
            return crypto.passphrase(self.v_stu.get().strip() or None,
                                     self.v_conf.get().strip())
        except Exception as exc:
            self.log.log("passphrase 获取失败: %s" % exc, "err")
            return None, None

    def read_pw(self):
        pp, src = self._pp()
        if not pp:
            return
        try:
            raw = _read_bytes(self.v_conf.get())
            blob = bytes.fromhex(crypto.conf_field(raw))
            text = crypto.decrypt(blob, pp).decode("utf-8", "replace")
            self.log.log("passphrase 来源: %s" % src, "info")
            self.log.log("明文密码: %r" % text, "done")
        except Exception as exc:
            self.log.log("读取失败: %s" % exc, "err")

    def set_pw(self):
        new = simpledialog.askstring("设置密码", "新的退出密码（≤8 字节）", show="*",
                                     parent=self.winfo_toplevel())
        if not new:
            return
        pp, _src = self._pp()
        if not pp:
            return
        try:
            blob = crypto.encrypt(new.encode("utf-8"), pp)
            sig = crypto.conf_write(self.v_conf.get(), blob, resign=True)
            self.log.log("已写入新密码（签名 %s）" % sig, "done")
        except Exception as exc:
            self.log.log("写入失败: %s" % exc, "err")

    # ---- 解锁 ----------------------------------------------------------
    def _tab_unlock(self, nb):
        f = ttk.Frame(nb, padding=6)
        nb.add(f, text="USB/网络解锁")
        ttk.Button(f, text="USB 解锁（StopWorking + 重枚举）",
                   command=lambda: self._bg(runtime_unlock.usb_unlock_full)
                   ).pack(anchor="w", pady=3)
        ttk.Button(f, text="解除 OeNetLimit 网络限制",
                   command=lambda: self._bg(runtime_unlock.net_enable_full)).pack(anchor="w")
        ttk.Label(f, text="仅修改运行时状态，不改文件；需 Windows + 管理员。",
                  foreground="#666666").pack(anchor="w", pady=6)

    def _bg(self, fn):
        self.app.bg.submit(lambda: fn(self._log_cb),
                           on_done=lambda r: self.log.log("完成: %s" % (r,), "done"),
                           on_error=lambda e: self.log.log(str(e), "err"))

    # ---- 假截图 --------------------------------------------------------
    def _tab_fake_screen(self, nb):
        f = ttk.Frame(nb, padding=6)
        nb.add(f, text="假截图")
        self.v_bmp = tk.StringVar(value="")
        labeled_entry(f, "BMP(32bpp)", self.v_bmp, width=48, row=0)
        ttk.Button(f, text="选择…", command=self._pick_bmp).grid(row=0, column=2, padx=4)
        ttk.Button(f, text="应用到文件（StudentLogic.dll）",
                   command=self._fake_file).grid(row=1, column=0, sticky="w", pady=4)
        ttk.Button(f, text="应用到运行中进程",
                   command=self._fake_mem).grid(row=1, column=1, sticky="w")
        ttk.Label(f, text="把 FUN_1008CB70 函数体替换为读取本地 BMP 的 shellcode；"
                          "文件模式会先备份。", foreground="#666666").grid(
            row=2, column=0, columnspan=3, sticky="w")

    def _pick_bmp(self):
        p = filedialog.askopenfilename(filetypes=[("BMP", "*.bmp")])
        if p:
            self.v_bmp.set(p)

    def _fake_file(self):
        # R7：Tk 变量只能在主线程读；worker 里只接收普通字符串
        bmp = self.v_bmp.get().strip()
        d = self.v_dir.get().strip()
        if not bmp or not os.path.isfile(bmp):
            self.log.log("请先选择 BMP 文件", "warn")
            return
        tgt = engine.target_for("screencap_fake")
        if not tgt:
            self.log.log("数据表缺少 screencap_fake 目标", "err")
            return
        self.app.bg.submit(
            lambda: shellcode.apply_fake_screen(d, tgt, bmp, self._log_cb),
            on_done=lambda _r: self.log.log("假截图 patch 完成", "done"),
            on_error=lambda e: self.log.log(str(e), "err"))

    def _fake_mem(self):
        # R7：同上，后台线程不碰 Tk
        bmp = self.v_bmp.get().strip()
        if not bmp or not os.path.isfile(bmp):
            self.log.log("请先选择 BMP 文件", "warn")
            return
        self.app.bg.submit(
            lambda: shellcode.apply_fake_screen_mem(self._log_cb, bmp),
            on_done=lambda r: self.log.log("完成: %s" % (r,), "done"),
            on_error=lambda e: self.log.log(str(e), "err"))

    # ---- 广播窗口化 ----------------------------------------------------
    def _tab_broadcast(self, nb):
        f = ttk.Frame(nb, padding=6)
        nb.add(f, text="广播窗口化")
        self.v_bin = tk.StringVar(value=self._derive("MultiClient.exe"))
        self.v_bout = tk.StringVar(value=os.path.join(self.v_dir.get(),
                                                      "MultiClient.patched.exe"))
        labeled_entry(f, "输入", self.v_bin, width=48, row=0)
        labeled_entry(f, "输出", self.v_bout, width=48, row=1)
        ttk.Button(f, text="选择…", command=self._pick_input).grid(row=0, column=2, padx=4)
        self.v_scheme = tk.StringVar(value="E")
        ttk.Label(f, text="方案").grid(row=2, column=0, sticky="w")
        ttk.Combobox(f, textvariable=self.v_scheme, values=sorted(broadcast.SCHEMES),
                     state="readonly", width=6).grid(row=2, column=1, sticky="w")
        ttk.Label(f, text="；".join("%s: %s" % (k, v)
                                   for k, v in broadcast.SCHEME_DESC.items()),
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")
        ttk.Button(f, text="应用",
                   command=self._bc_apply).grid(row=4, column=0, sticky="w", pady=4)
        ttk.Button(f, text="仅校验(dry)",
                   command=self._bc_dry).grid(row=4, column=1, sticky="w")
        ttk.Button(f, text="回滚校验",
                   command=self._bc_revert).grid(row=4, column=2, sticky="w")

    def _pick_input(self):
        p = filedialog.askopenfilename(filetypes=[("可执行文件", "*.exe"), ("全部", "*.*")])
        if p:
            self.v_bin.set(p)

    def _bc_apply(self):
        src, dst = self.v_bin.get(), self.v_bout.get()
        if not os.path.isfile(src):
            self.log.log("输入不存在: %s" % src, "err")
            return

        scheme = self.v_scheme.get()

        def work():
            ok, digest, size = broadcast.check_identity(src)
            if not ok:
                return False, "非预期样本 SHA256=%s size=%d" % (digest, size)
            data = bytearray(_read_bytes(src))
            points = broadcast.SCHEMES[scheme]
            errs = broadcast.verify_points(data, points)
            if errs:
                return False, "; ".join(errs)
            applied = broadcast.apply_points(data, points)
            with open(dst, "wb") as fh:
                fh.write(bytes(data))
            return True, "写入 %s（改动 %d 处）" % (dst, len(applied))

        self.app.bg.submit(
            work,
            on_done=lambda r: self.log.log(("OK: " if r[0] else "FAIL: ") + r[1],
                                           "done" if r[0] else "err"),
            on_error=lambda e: self.log.log(str(e), "err"))

    def _bc_dry(self):
        src = self.v_bin.get()
        if not os.path.isfile(src):
            self.log.log("输入不存在", "err")
            return
        points = broadcast.SCHEMES[self.v_scheme.get()]

        def work():
            return broadcast.verify_points(bytearray(_read_bytes(src)), points)
        self.app.bg.submit(work, on_done=self._bc_dry_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _bc_dry_done(self, errs):
        self.log.log("校验通过" if not errs else "校验失败: %s" % errs,
                     "done" if not errs else "err")

    def _bc_revert(self):
        src = self.v_bin.get()
        orig = filedialog.askopenfilename(title="选择原始 MultiClient.exe")
        if not orig:
            return
        points = broadcast.SCHEMES[self.v_scheme.get()]

        def work():
            return broadcast.revert_report(points, _read_bytes(src), _read_bytes(orig))
        self.app.bg.submit(work, on_done=self._bc_revert_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _bc_revert_done(self, rows):
        for name, status in rows:
            self.log.log("%s: %s" % (name, status), "info")
