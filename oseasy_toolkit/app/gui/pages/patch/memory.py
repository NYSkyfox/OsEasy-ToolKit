# -*- coding: utf-8 -*-
"""补丁页的「内存 patch」子页：补丁清单、进程状态、勾选即启用/取消即还原。

交互约定（1.13.0 起）
--------------------
* **勾选列 = 启用开关**：勾上立刻打，取消立刻还原，不再有「启用选中」按钮。
* **自动列 = 跨启停保持**：进程跑过又退出时，没勾自动的行会被撤销勾选（避免下次
  悄悄改一个用户已经不在意的进程）；勾了自动的行会一直保持，进程每次启动都重新打，
  直到用户自己取消勾选。
* **进程列**：每 2 秒刷新一次运行状态（由 PatchTab 的看门狗统一驱动，本页只消费快照）。
"""
from __future__ import annotations

import sys

from tkinter import ttk

from oseasy_toolkit.features.patch import memory, procwatch, tables

#: 表格列（编号列已移除；proc = 进程名，pstate = 进程是否在跑，auto = 自动 Patch）
COLS = ("sel", "title", "proc", "pstate", "auto", "module", "offset", "anchor",
        "state", "run")
COL_SPEC = (("sel", "☑", 30), ("title", "名称", 196), ("proc", "进程", 104),
            ("pstate", "进程状态", 76), ("auto", "自动", 44), ("module", "模块", 124),
            ("offset", "文件偏移", 84), ("anchor", "锚点命中", 72), ("state", "状态", 96),
            ("run", "补丁", 116))

USE_HINT = ("勾选即启用、取消即还原；勾「自动」可在进程退出再启动后继续自动 Patch。"
            "需 Windows + 管理员。")


class MemoryPage(ttk.Frame):
    """内存补丁子页：表格 + 进程状态 + 勾选即生效。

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
        self.mem_selected = set()      # 勾选 = 启用意图
        self.mem_auto = set()          # 自动 Patch 意图（跨启停保持）
        self._applied = set()          # 当前确实已写进内存的
        self._seen = set()             # 历次快照里见过运行过的
        self._busy = set()             # 后台处理中的编号（防重入）
        self._run_text = {}            # 编号 -> 「补丁」列文字（已启用/未启用/待启动…）
        self._procs = {}
        self._build()
        self.fill(None)

    # ---- 构建 ----------------------------------------------------------
    def _build(self):
        ttk.Label(self, text=USE_HINT, foreground="#666666",
                  wraplength=760, justify="left").grid(
            row=0, column=0, columnspan=3, sticky="w")
        self.mem_tree = ttk.Treeview(self, columns=COLS, show="headings", height=7)
        for col, title, width in COL_SPEC:
            self.mem_tree.heading(col, text=title)
            self.mem_tree.column(col, width=width, anchor="w",
                                 stretch=(col in ("title", "module")))
        self.mem_tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=4)
        mbar = ttk.Scrollbar(self, orient="vertical", command=self.mem_tree.yview)
        mbar.grid(row=1, column=2, sticky="ns")
        self.mem_tree.configure(yscrollcommand=mbar.set)
        self.mem_tree.tag_configure("ok", foreground="#1f4e79")
        self.mem_tree.tag_configure("err", foreground="#b00020")
        self.mem_tree.tag_configure("on", foreground="#1e7b34")
        self.mem_tree.bind("<Button-1>", self._on_click)
        self.mem_tree.bind("<<TreeviewSelect>>", self._on_select)
        side = ttk.Frame(self)
        side.grid(row=2, column=0, columnspan=3, sticky="we")
        ttk.Button(side, text="全选/反选", command=self.toggle_all).pack(side="left")
        ttk.Button(side, text="全部还原", command=self.restore_all).pack(side="left", padx=4)
        ttk.Button(side, text="刷新状态", command=self.refresh_status).pack(side="left")
        self.lbl_mem = ttk.Label(self, text="", foreground="#666666",
                                 wraplength=760, justify="left")
        self.lbl_mem.grid(row=3, column=0, columnspan=3, sticky="w")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    # ---- 填充 ----------------------------------------------------------
    def fill(self, rep):
        """按体检报告填充内存 patch 表（报告为空时清空）。"""
        self._procs = procwatch.snapshot()
        rep = rep if rep else {"mem": []}
        self.mem_tree.delete(*self.mem_tree.get_children())
        live = set(row.get("num") for row in rep.get("mem", []))
        # 报告里没有的方案：勾选状态留着没意义，清掉意图
        self.mem_selected &= live
        self.mem_auto &= live
        self._applied &= live
        for row in rep.get("mem", []):
            num = row["num"]
            sites = row.get("sites") or []
            offset = row.get("file_offset")
            anchors = row.get("anchor_count")
            proc = row.get("proc") or procwatch.proc_of_spec(
                next((s for s in tables.MEM_PATCHES if s["num"] == num), {}))
            pstate, _pids = procwatch.status_of(proc, self._procs)
            loc_state = self._state(sites)
            run_state = self._run_text.get(num) or (
                "已启用" if num in self._applied else "未启用")
            self.mem_tree.insert("", "end", iid=num, values=(
                "☑" if num in self.mem_selected else "☐",
                row["title"], proc, pstate,
                "☑" if num in self.mem_auto else "☐",
                row["module"],
                ("0x%X" % offset) if offset is not None else "-",
                ("%d 次" % anchors) if anchors is not None else "-",
                loc_state, run_state),
                tags=self._tags(num, pstate, loc_state))

    def _tags(self, num, pstate, loc_state):
        """行颜色：定位/执行失败=红，已启用=绿，其余按可定位=蓝。"""
        run_state = self._run_text.get(num) or ""
        if loc_state.startswith(("不可", "模块")) or run_state.startswith("失败"):
            return ("err",)
        if num in self._applied or run_state == "已启用":
            return ("on",)
        return ("ok",)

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

    # ---- 进程状态（由 PatchTab 看门狗驱动）------------------------------
    def refresh_status(self):
        """立刻取一次快照并刷新（按钮/首次显示用）。"""
        self.tick(procwatch.snapshot())

    def tick(self, procs):
        """消费一次进程快照：刷进程列、推进自动 Patch 状态机。"""
        self._procs = procs or {}
        status = {}
        for spec in tables.MEM_PATCHES:
            num = spec["num"]
            if not self.mem_tree.exists(num):
                continue
            st, _pids = procwatch.status_of(procwatch.proc_of_spec(spec), self._procs)
            status[num] = st
            if st == procwatch.RUNNING:
                self._seen.add(num)
            self._set_cell(num, 3, st)
        if not status:
            return
        to_apply, to_restore, gone, dropped = procwatch.plan_tick(
            self.mem_selected, self.mem_auto, self._applied, self._seen, self._procs)
        for num in gone:
            self._applied.discard(num)
            self._set_state(num, "进程已退出, patch 已失效")
        for num in dropped:
            self.mem_selected.discard(num)
            self.mem_auto.discard(num)
            self._mark(num)
            self._set_state(num, "进程未运行, 已撤销勾选")
            self.log.log("内存 patch「%s」：进程已退出且未勾自动，撤销勾选" % self._title(num),
                         "info")
        for num in to_apply:
            self._submit(num, True)
        for num in to_restore:
            self._submit(num, False)

    # ---- 勾选 ----------------------------------------------------------
    def _on_click(self, event):
        if self.mem_tree.identify_region(event.x, event.y) != "cell":
            return
        row = self.mem_tree.identify_row(event.y)
        if not row:
            return
        col = self.mem_tree.identify_column(event.x)
        if col == "#1":
            self.toggle(row)
        elif col == "#5":
            self.toggle_auto(row)
        else:
            return
        return "break"

    def toggle(self, num):
        """勾选列：开 = 启用，关 = 还原。"""
        if num in self.mem_selected:
            self._disable(num)
        else:
            self._enable(num)

    def toggle_auto(self, num):
        """自动列：登记/取消「跨启停保持」。"""
        if num in self.mem_auto:
            self.mem_auto.discard(num)
            self.log.log("已取消自动 Patch：「%s」退出后不再自动重打" % self._title(num), "info")
            self._mark(num)
            return
        self.mem_auto.add(num)
        self.mem_selected.add(num)
        self._mark(num)
        self.log.log("已登记自动 Patch：「%s」进程启动后自动应用，直到取消勾选"
                     % self._title(num), "info")
        proc = self._proc(num)
        if procwatch.status_of(proc, self._procs)[0] == procwatch.RUNNING:
            self._submit(num, True)
        else:
            self._set_state(num, "待进程启动")

    def _enable(self, num):
        self.mem_selected.add(num)
        self._mark(num)
        proc = self._proc(num)
        st, _pids = procwatch.status_of(proc, self._procs)
        if st == procwatch.RUNNING:
            self._submit(num, True)
        elif st == procwatch.UNKNOWN:
            self._set_state(num, "仅支持 Windows")
            self.log.log("内存 patch 仅支持 Windows（当前平台跳过）", "warn")
        else:
            self._set_state(num, "待进程启动")
            self.log.log("「%s」进程未运行（%s）：已登记，进程启动后自动 Patch；"
                         "勾「自动」可跨多次启停保持" % (self._title(num), proc), "warn")

    def _disable(self, num):
        self.mem_selected.discard(num)
        self.mem_auto.discard(num)
        self._mark(num)
        if num in self._applied:
            self._submit(num, False)
        else:
            self._set_state(num, "未启用")

    def _mark(self, num):
        """刷新勾选列与自动列。"""
        if self.mem_tree.exists(num):
            values = list(self.mem_tree.item(num, "values"))
            values[0] = "☑" if num in self.mem_selected else "☐"
            values[4] = "☑" if num in self.mem_auto else "☐"
            self.mem_tree.item(num, values=values)
            self.mem_tree.item(num, tags=self._tags(
                num, values[3], values[8]))  # 3=进程状态 8=定位状态

    def _set_cell(self, num, index, text):
        if not self.mem_tree.exists(num):
            return
        values = list(self.mem_tree.item(num, "values"))
        if len(values) <= index:
            return
        values[index] = text
        self.mem_tree.item(num, values=values)

    def _set_state(self, num, text):
        """写「补丁」列（最后一列）的运行状态。"""
        self._run_text[num] = text
        self._set_cell(num, 9, text)
        if self.mem_tree.exists(num):
            values = list(self.mem_tree.item(num, "values"))
            self.mem_tree.item(num, tags=self._tags(num, values[3], values[8]))

    # ---- 批量 ----------------------------------------------------------
    def toggle_all(self):
        """全选/反选（一个按钮）：已全部勾选则全部还原，否则全部启用。"""
        nums = [s["num"] for s in tables.MEM_PATCHES if self.mem_tree.exists(s["num"])]
        if not nums:
            return
        all_on = all(n in self.mem_selected for n in nums)
        for num in nums:
            if all_on:
                self._disable(num)
            elif num not in self.mem_selected:
                self._enable(num)
        self.log.log("内存 patch：%s %d 项" % ("已还原" if all_on else "已启用", len(nums)),
                     "info")

    #: 兼容旧名字
    invert = toggle_all

    def select_all(self, on):
        """全选 / 全不选（保留旧入口，供旧脚本与测试调用）。"""
        for spec in tables.MEM_PATCHES:
            num = spec["num"]
            if not self.mem_tree.exists(num):
                continue
            if on and num not in self.mem_selected:
                self._enable(num)
            elif not on and num in self.mem_selected:
                self._disable(num)

    def restore_all(self):
        """全部还原（同时清掉自动意图）。"""
        n = len(self.mem_selected) + len(self.mem_auto)
        for spec in tables.MEM_PATCHES:
            num = spec["num"]
            if num in self.mem_selected or num in self.mem_auto:
                self._disable(num)
        if n:
            self.log.log("已取消全部内存 patch 勾选与自动意图", "info")

    def _specs(self):
        return dict((s["num"], s) for s in tables.MEM_PATCHES)

    def _spec(self, num):
        return self._specs().get(num)

    def _title(self, num):
        spec = self._spec(num)
        return spec["title"] if spec else num

    def _proc(self, num):
        spec = self._spec(num) or {}
        return procwatch.proc_of_spec(spec)

    def specs_selected(self):
        return [s for s in tables.MEM_PATCHES if s["num"] in self.mem_selected]

    # ---- 单条执行 ------------------------------------------------------
    def _submit(self, num, enable):
        spec = self._spec(num)
        if not spec or num in self._busy:
            return
        if sys.platform != "win32":
            self._set_state(num, "仅支持 Windows")
            self.log.log("内存 patch 仅支持 Windows（当前平台跳过）", "warn")
            return
        self._busy.add(num)
        self._set_state(num, "启用中…" if enable else "还原中…")

        def work():
            return memory.mem_patch_full(spec, self._log_cb, enable=enable)

        def done(ok):
            self._busy.discard(num)
            if enable:
                if ok:
                    self._applied.add(num)
                    self._set_state(num, "已启用")
                else:
                    self._applied.discard(num)
                    self._set_state(num, "失败（进程未运行/权限不足）")
                self.log.log("内存 patch「%s」启用%s" % (spec["title"], "成功" if ok else "失败"),
                             "done" if ok else "warn")
            else:
                self._applied.discard(num)
                self._set_state(num, "未启用")
                self.log.log("内存 patch「%s」还原%s" % (spec["title"], "成功" if ok else "失败"),
                             "done" if ok else "warn")

        self.app.bg.submit(work, on_done=done, on_error=self._on_error(num))

    def _on_error(self, num):
        def handler(exc):
            self._busy.discard(num)
            self._applied.discard(num)
            self._set_state(num, "失败")
            self._batch_error(exc)
        return handler

    # ---- 兼容旧入口：批量启用/还原 --------------------------------------
    def run(self, enable):
        """批量启用 / 还原（旧入口，等价于逐行切换；保留给脚本调用）。"""
        if enable:
            self.select_all(True)
        else:
            self.select_all(False)

    def done(self, results, verb):
        """旧批量流程的收尾回调（现在单条执行自带收尾，这里只做汇总日志）。"""
        ok_n = sum(1 for _n, ok, _m in results if ok)
        self._prog_text("内存 %s %d/%d" % (verb, ok_n, len(results)))
        self.log.log("内存 patch %s：成功 %d / %d" % (verb, ok_n, len(results)),
                     "done" if ok_n == len(results) else "warn")

    # ---- 详情 ----------------------------------------------------------
    def _on_select(self, _event=None):
        sel = self.mem_tree.selection()
        if not sel:
            return
        num = sel[0]
        spec = self._spec(num)
        if spec:
            sites = memory.sites_of(spec)
            where = "；".join("0x%X %s" % (s["rva"], s["label"]) for s in sites)
            self.lbl_mem.config(
                text="%s · %s · 进程 %s（%s）· 写入点 %d 处：%s · 效果: %s"
                     % (spec["title"], spec["module"], self._proc(num),
                        procwatch.status_of(self._proc(num), self._procs)[0],
                        len(sites), where, spec.get("effect", "")))
