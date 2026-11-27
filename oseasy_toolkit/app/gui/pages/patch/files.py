# -*- coding: utf-8 -*-
"""补丁页的文件方案区：体检行模型、勾选与详情、应用/还原/回滚。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.features.patch import engine, procwatch, tables, verify

FILTERS = ("全部", "未修改", "已修改", "文件缺失", "异常")
ROW_TAGS = {"err": "err", "done": "done", "ok": "ok", "info": "info"}


class FilesPage(ttk.Frame):
    """左栏体检表（文件方案 / 扩展目标 / MMPC 文件）+ 详情渲染 + 批量应用。

    依赖由 PatchTab 装配时注入，子页不反向依赖外壳：
      app       后台任务泵与确认框
      v_dir     安装目录变量（应用/还原/回滚的目标目录）
      log       日志面板
      detail    右侧「详情」文本控件（行详情写在它上面）
      log_cb    工作线程写日志的回调（engine 的进度输出要回主线程）
      run_batch 批量执行入口（进度条 + 汇总 + 完成后整体刷新）
    """

    def __init__(self, parent, app, v_dir, log, detail, log_cb, run_batch,
                 on_change=None):
        ttk.Frame.__init__(self, parent)
        self.app = app
        self.v_dir = v_dir
        self.log = log
        self.detail = detail
        self._log_cb = log_cb
        self._run_batch = run_batch
        self._on_change = on_change      # 勾选变化时通知外壳刷新按钮上的计数
        self.selected = set()
        self.rows = []
        self._row_by_key = {}
        self.procs = {}          # 最近一次进程快照（由 PatchTab 看门狗喂进来）
        self.filter_var = tk.StringVar(value="全部")
        self.search_var = tk.StringVar(value="")
        self._build()

    # ---- 构建 ----------------------------------------------------------
    def _build(self):
        # 列数从 7 压到 5：去掉「类型」（并入名称前缀）和「备注」（每行都是同一句
        # "重启进程/系统后生效"，纯噪音，改在详情面板里说明）。
        cols = ("sel", "state", "pstate", "name", "files")
        # 行高只能通过 Style 改（Treeview 没有 rowheight 构造参数），中文行距松一点更好读
        style = ttk.Style(self)
        style.configure("Patch.Treeview", rowheight=22)
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=12,
                                 style="Patch.Treeview")
        for col, title, width in (("sel", "☑", 32), ("state", "状态", 80),
                                  ("pstate", "进程状态", 86),
                                  ("name", "目标（类型 · 名称）", 340),
                                  ("files", "涉及文件", 150)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, anchor="w",
                             stretch=(col in ("name", "files")))
        self.tree.tag_configure("err", foreground="#b00020")
        self.tree.tag_configure("done", foreground="#1e7b34")
        self.tree.tag_configure("ok", foreground="#1f4e79")
        self.tree.tag_configure("info", foreground="#666666")
        tbar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        tbar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<space>", lambda _e: self.toggle_current())
        self.lbl_hint = ttk.Label(
            self, text="点行切换勾选；双击看详情；空格切换当前行。",
            foreground="#666666")
        self.lbl_hint.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))

    # ---- 行模型 --------------------------------------------------------
    def build_rows(self, rep):
        """把体检报告展开成表格行（文件方案 / 扩展目标 / MMPC 文件）。"""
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
        self.rows = rows
        self._row_by_key = dict((r["key"], r) for r in rows)
        return rows

    def visible_rows(self):
        """套用筛选/搜索后要显示的行。"""
        flt = self.filter_var.get()
        text = (self.search_var.get() or "").strip().lower()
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

    def render(self):
        self.tree.delete(*self.tree.get_children())
        for row in self.visible_rows():
            self._insert_row(row)
        n = len(self.tree.get_children())
        self.lbl_hint.config(
            text="显示 %d 项 · 点行切换勾选（勾了才能批量应用）· 选中一行可在右侧直接应用到这一条" % n)
        self._notify()

    #: 类型前缀：把「类型」列省掉又不丢信息
    KIND_PREFIX = {"文件方案": "文件", "扩展目标": "扩展", "MMPC 文件": "服务"}

    def _display_name(self, row):
        return "[%s] %s" % (self.KIND_PREFIX.get(row["kind"], row["kind"]), row["name"])

    @staticmethod
    def _files_text(row):
        """涉及文件只显示第一个 + 其余数量，完整清单看右侧详情。
        （'Teacher.exe, Student.exe' 这种在窄列里只会被截成半截，反而误导。）"""
        files = row["files"] or []
        if not files:
            return "-"
        if len(files) == 1:
            return files[0]
        return "%s +%d" % (files[0], len(files) - 1)

    def _insert_row(self, row):
        mark = "☑" if row["key"] in self.selected else "☐"
        self.tree.insert("", "end", iid=row["key"],
                         tags=(ROW_TAGS.get(row["tag"], "info"),),
                         values=(mark, row["state"], self._pstate(row),
                                 self._display_name(row), self._files_text(row)))

    # ---- 进程状态 ------------------------------------------------------
    def _pstate(self, row):
        """该行涉及的目标进程当前是否在运行（多个进程时取摘要）。"""
        procs = procwatch.procs_for_names(row.get("files") or [])
        if not procs:
            return "-"
        states = [procwatch.status_of(p, self.procs)[0] for p in procs]
        if procwatch.UNKNOWN in states and len(set(states)) == 1:
            return procwatch.UNKNOWN
        running = [p for p, s in zip(procs, states) if s == procwatch.RUNNING]
        if not running:
            return procwatch.STOPPED
        if len(running) == len(procs):
            return "运行中" if len(procs) == 1 else "运行中 ×%d" % len(procs)
        return "部分运行 %d/%d" % (len(running), len(procs))

    def tick(self, procs):
        """消费一次进程快照，只刷新"进程"列（不重建表格，保持选中与滚动位置）。"""
        self.procs = procs or {}
        for key, row in self._row_by_key.items():
            if not self.tree.exists(key):
                continue
            values = list(self.tree.item(key, "values"))
            if len(values) > 2:
                values[2] = self._pstate(row)
                self.tree.item(key, values=values)

    def _notify(self):
        """勾选/渲染变化后通知外壳（按钮上的计数要跟着变）。"""
        if self._on_change is not None:
            try:
                self._on_change()
            except Exception:            # noqa: BLE001 - 刷新按钮不该影响主流程
                pass

    def current_key(self):
        """表格里当前选中的行（不勾选也能对单条操作）。"""
        sel = self.tree.selection()
        return sel[0] if sel else None

    def mark_row(self, key, state=None, tag=None, ok=None):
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
    def toggle_key(self, key):
        if key in self.selected:
            self.selected.discard(key)
        else:
            self.selected.add(key)
        self.mark_row(key)
        self._notify()
        if key in self._row_by_key:
            self.show_detail(self._row_by_key[key])

    def toggle_current(self):
        sel = self.tree.selection()
        if sel:
            self.toggle_key(sel[0])

    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        row = self.tree.identify_row(event.y)
        if row:
            self.toggle_key(row)
            return "break"

    def _on_double(self, event):
        row = self.tree.identify_row(event.y)
        if row and row in self._row_by_key:
            self.show_detail(self._row_by_key[row])

    def _on_select(self, _event=None):
        sel = self.tree.selection()
        if sel and sel[0] in self._row_by_key:
            self.show_detail(self._row_by_key[sel[0]])
        self._notify()

    def select_all(self, on):
        self.selected = set(r["key"] for r in self.visible_rows()) if on else set()
        self.render()
        self._notify()

    def toggle_all(self):
        """全选/反选（一个按钮）：可见行已全选则清空，否则全选。

        取"两态切换"而不是真·取反：部分勾选时点它，用户要的是"一键全选"，
        真取反会得到补集（只剩没勾的那些），与「全选可应用/全不选」合并后的预期不符。
        """
        vis = [r["key"] for r in self.visible_rows()]
        if not vis:
            return
        if all(k in self.selected for k in vis):
            self.selected -= set(vis)
            self.log.log("已取消 %d 项勾选" % len(vis), "info")
        else:
            self.selected |= set(vis)
            self.log.log("已勾选 %d 项" % len(vis), "info")
        self.render()

    #: 兼容旧名字（外部脚本可能还在用 invert）
    invert = toggle_all

    def select_applicable(self):
        keys = set()
        for row in self.visible_rows():
            if row["state"] == "未修改" and row["tag"] != "err":
                keys.add(row["key"])
        self.selected = keys
        self.render()
        self._notify()
        self.log.log("已选中 %d 项可应用目标（已修改/缺失项不选）" % len(keys), "info")

    def show_detail(self, row):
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

    # ---- 应用 / 还原 / 回滚 --------------------------------------------
    def apply_items(self, keys):
        """把勾选的 key 变成批量任务列表（文件方案 / 扩展目标 / MMPC 文件）。"""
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

    def _handle_running(self, keys, verb):
        """执行前提示：目标进程在跑就问一句要不要先结束（非硬约束，拒绝也照常执行）。"""
        names = []
        for key in keys:
            row = self._row_by_key.get(key) or {}
            for proc in procwatch.procs_for_names(row.get("files") or []):
                if proc not in names:
                    names.append(proc)
        running = procwatch.running_of(names, self.procs or None)
        if not running:
            return True
        choice = self.app.ask_kill(running, "目标进程正在运行：%s" % verb)
        if choice is None:
            self.log.log("%s 已取消（未处理运行中的进程）" % verb, "info")
            return False
        if choice:
            for proc in running:
                ok, detail = procwatch.kill(proc)
                self.log.log("%s 结束 %s：%s" % (verb, proc, "成功" if ok else detail),
                             "done" if ok else "warn")
        else:
            self.log.log("目标进程未结束，继续执行；文件补丁在进程重启后完全生效", "warn")
        return True

    def selected_keys(self):
        """按表格顺序返回已勾选的 key。"""
        return [r["key"] for r in self.rows if r["key"] in self.selected]

    def apply_keys(self, keys):
        """对给定 key 列表应用补丁（工具栏批量与「应用此条」共用一条路径）。"""
        keys = [k for k in keys if k in self._row_by_key]
        if not keys:
            self.log.log("未选中任何项", "warn")
            return
        if not self._handle_running(keys, "应用补丁"):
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
        self._run_batch(self.apply_items(keys), "应用补丁")

    def apply_selected(self):
        """工具栏「应用选中」：作用于所有勾选行。"""
        return self.apply_keys(self.selected_keys())

    def restore_keys(self, keys):
        """对给定 key 列表从 .bak 还原（工具栏批量与「还原此条」共用）。"""
        keys = [k for k in keys if k in self._row_by_key]
        if not keys:
            self.log.log("未选中任何项", "warn")
            return
        if not self._handle_running(keys, "还原补丁"):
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

    def restore_selected(self):
        """工具栏「还原选中」：作用于所有勾选行。"""
        return self.restore_keys(self.selected_keys())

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
