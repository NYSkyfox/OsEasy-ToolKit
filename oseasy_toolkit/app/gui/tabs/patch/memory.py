# -*- coding: utf-8 -*-
"""补丁页的「内存 patch」子页：补丁清单、勾选与批量启用/还原。"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.features.patch import memory, tables


class MemoryPage(ttk.Frame):
    """内存补丁子页：表格 + 勾选 + 批量启用/还原（需 Windows + 管理员）。

    依赖由 PatchTab 装配时注入：
      app              后台任务泵与确认框
      log              日志面板
      log_cb           工作线程写日志的回调（memory 的进度输出要回主线程）
      prog_start       批量进度开始（PatchTab._prog_start）
      batch_step       单条进度（PatchTab._batch_step）
      batch_error      批量异常（PatchTab._batch_error）
      prog_text        写最终进度文字（PatchTab._prog_text）
    """

    def __init__(self, parent, app, log, log_cb,
                 prog_start, batch_step, batch_error, prog_text):
        ttk.Frame.__init__(self, parent, padding=4)
        parent.add(self, text="内存 patch")
        self.app = app
        self.log = log
        self._log_cb = log_cb
        self._prog_start = prog_start
        self._batch_step = batch_step
        self._batch_error = batch_error
        self._prog_text = prog_text
        self.mem_selected = set()
        self._build()
        self.fill(None)

    # ---- 构建 ----------------------------------------------------------
    def _build(self):
        ttk.Label(self, text="运行时生效，重启丢失；需 Windows + 管理员。勾选后批量启用/还原。",
                  foreground="#666666").grid(row=0, column=0, columnspan=3, sticky="w")
        cols = ("sel", "num", "title", "proc", "module", "offset", "anchor", "state")
        self.mem_tree = ttk.Treeview(self, columns=cols, show="headings", height=7)
        for col, title, width in (("sel", "☑", 30), ("num", "编号", 44),
                                  ("title", "名称", 190), ("proc", "进程", 110),
                                  ("module", "模块", 130), ("offset", "文件偏移", 90),
                                  ("anchor", "锚点", 60), ("state", "状态", 96)):
            self.mem_tree.heading(col, text=title)
            self.mem_tree.column(col, width=width, anchor="w",
                                 stretch=(col in ("title", "proc", "module")))
        self.mem_tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=4)
        mbar = ttk.Scrollbar(self, orient="vertical", command=self.mem_tree.yview)
        mbar.grid(row=1, column=2, sticky="ns")
        self.mem_tree.configure(yscrollcommand=mbar.set)
        self.mem_tree.tag_configure("ok", foreground="#1f4e79")
        self.mem_tree.tag_configure("err", foreground="#b00020")
        self.mem_tree.bind("<Button-1>", self._on_click)
        self.mem_tree.bind("<<TreeviewSelect>>", self._on_select)
        side = ttk.Frame(self)
        side.grid(row=2, column=0, columnspan=3, sticky="we")
        ttk.Button(side, text="启用选中", command=lambda: self.run(True)).pack(side="left")
        ttk.Button(side, text="还原选中",
                   command=lambda: self.run(False)).pack(side="left", padx=4)
        ttk.Button(side, text="全选",
                   command=lambda: self.select_all(True)).pack(side="left")
        ttk.Button(side, text="全不选",
                   command=lambda: self.select_all(False)).pack(side="left", padx=4)
        self.lbl_mem = ttk.Label(self, text="", foreground="#666666")
        self.lbl_mem.grid(row=3, column=0, columnspan=3, sticky="w")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    # ---- 填充 ----------------------------------------------------------
    def fill(self, rep):
        """按体检报告填充内存 patch 表（报告为空时清空）。"""
        rep = rep if rep else {"mem": []}
        self.mem_tree.delete(*self.mem_tree.get_children())
        for row in rep.get("mem", []):
            sites = row.get("sites") or []
            offset = row.get("file_offset")
            anchors = row.get("anchor_count")
            state = self._state(sites)
            self.mem_tree.insert("", "end", iid=row["num"], values=(
                "☑" if row["num"] in self.mem_selected else "☐",
                row["num"], row["title"], row.get("proc", ""), row["module"],
                ("0x%X" % offset) if offset is not None else "-",
                ("%d 次" % anchors) if anchors is not None else "-",
                state),
                tags=("ok" if not state.startswith(("不可", "模块")) else "err",))

    @staticmethod
    def _state(site_infos):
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

    # ---- 勾选 ----------------------------------------------------------
    def _on_click(self, event):
        if self.mem_tree.identify_region(event.x, event.y) != "cell":
            return
        row = self.mem_tree.identify_row(event.y)
        if row:
            self._toggle(row)
            return "break"

    def _toggle(self, num):
        if num in self.mem_selected:
            self.mem_selected.discard(num)
        else:
            self.mem_selected.add(num)
        self._mark(num)

    def _mark(self, num):
        if self.mem_tree.exists(num):
            values = list(self.mem_tree.item(num, "values"))
            values[0] = "☑" if num in self.mem_selected else "☐"
            self.mem_tree.item(num, values=values)

    def select_all(self, on):
        self.mem_selected = set(s["num"] for s in tables.MEM_PATCHES) if on else set()
        for spec in tables.MEM_PATCHES:
            self._mark(spec["num"])

    def _on_select(self, _event=None):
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

    def specs_selected(self):
        return [s for s in tables.MEM_PATCHES if s["num"] in self.mem_selected]

    # ---- 批量启用/还原 --------------------------------------------------
    def run(self, enable):
        specs = self.specs_selected()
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
        self.app.bg.submit(work, on_done=lambda res: self.done(res, verb),
                           on_error=self._batch_error)

    def done(self, results, verb):
        ok_n = sum(1 for _n, ok, _m in results if ok)
        self._prog_text("内存 %s %d/%d" % (verb, ok_n, len(results)))
        self.log.log("内存 patch %s：成功 %d / %d" % (verb, ok_n, len(results)),
                     "done" if ok_n == len(results) else "warn")
