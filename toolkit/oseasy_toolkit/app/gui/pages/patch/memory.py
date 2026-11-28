# -*- coding: utf-8 -*-
"""补丁页的「内存 patch」子页：补丁清单、进程状态、勾选即启用/取消即还原。

交互约定（1.13.0 起）
--------------------
* 勾选列 = 启用开关：勾上立刻打，取消立刻还原，不再有「启用选中」按钮。
* 自动 Patch（全局勾选框）：放在「刷新状态」右边，勾上即对所有内存补丁生效。
  作用只有一个——进程跑过又退出后，勾选不会被撤销，进程每次启动都重新打，
  直到用户自己取消勾选；没勾时进程退出即撤销勾选（避免下次悄悄改一个你已经不在意
  的进程）。
* 进程状态列：每 2 秒刷新一次（由 PatchTab 的看门狗统一驱动，本页只消费快照）。
"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.widgets import LogPanel
from oseasy_toolkit.features.patch import memory, procwatch, tables

#: 表格列（编号列已移除；proc = 进程名，pstate = 进程是否在跑，run = 运行时状态）
COLS = ("sel", "title", "proc", "pstate", "module", "offset", "anchor", "state", "run")
COL_SPEC = (("sel", "☑", 30), ("title", "名称", 208), ("proc", "进程", 104),
            ("pstate", "进程状态", 82), ("module", "模块", 128),
            ("offset", "文件偏移", 84), ("anchor", "锚点命中", 74),
            ("state", "状态", 96), ("run", "补丁", 120))

USE_HINT = ("勾选即启用、取消即还原；勾「自动 Patch」可在进程退出再启动后继续自动 Patch。"
            "需 Windows + 管理员。")


class MemoryPage(ttk.Frame):
    """内存补丁子页：表格 + 进程状态 + 勾选即生效 + 全局自动 Patch。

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
                 prog_start, batch_step, batch_error, prog_text, save_log=None):
        ttk.Frame.__init__(self, parent, padding=4)
        parent.add(self, text="内存 patch")
        self.app = app
        self.log = log
        self._log_cb = log_cb
        self._prog_start = prog_start
        self._batch_step = batch_step
        self._batch_error = batch_error
        self._prog_text = prog_text
        self._save_log = save_log      # 与文件页同一个「保存日志」动作
        self.detail = None             # 右侧详情（_build 里建）
        self.log_panel = None          # 本页自己的日志面板
        self.mem_selected = set()      # 勾选 = 启用意图
        self.v_auto = tk.BooleanVar(value=False)   # 全局「自动 Patch」开关
        self._applied = set()          # 当前确实已写进内存的
        self._seen = set()             # 历次快照里见过运行过的
        self._busy = set()             # 后台处理中的编号（防重入）
        self._run_text = {}            # 编号 -> 「补丁」列文字
        self._procs = {}
        self._build()
        self.fill(None)

    # ---- 自动 Patch（全局）---------------------------------------------
    @property
    def mem_auto(self):
        """自动 Patch 生效的集合：全局勾选时 = 全部方案，否则为空。

        只影响一件事——进程退出后要不要保住勾选。逐条的『要不要打』仍由
        mem_selected 决定，所以这里不需要（也不允许）逐条登记。
        """
        if not self.v_auto.get():
            return set()
        return set(spec["num"] for spec in tables.MEM_PATCHES)

    def _on_auto(self):
        """全局自动 Patch 勾选框回调：只记日志并立刻推进一次状态机。"""
        if self.v_auto.get():
            self.log.log("已开启「自动 Patch」：所有内存补丁在进程退出后仍保留勾选，"
                         "进程每次启动都会自动应用，直到取消勾选", "info")
        else:
            self.log.log("已关闭「自动 Patch」：进程退出后对应行的勾选会被撤销", "info")
        self.tick(self._procs)

    # ---- 构建 ----------------------------------------------------------
    def _build(self):
        # 版面与「文件 patch」对齐：左边表格 + 工具条，右边「详情 / 日志」。
        # （拆分页签时这里曾只剩一张裸表，日志和详情都留在文件页，用起来很割裂。）
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        ttk.Label(left, text=USE_HINT, foreground="#666666",
                  wraplength=700, justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w")
        self.mem_tree = ttk.Treeview(left, columns=COLS, show="headings", height=9)
        for col, title, width in COL_SPEC:
            self.mem_tree.heading(col, text=title)
            self.mem_tree.column(col, width=width, anchor="w",
                                 stretch=(col in ("title", "module")))
        self.mem_tree.grid(row=1, column=0, sticky="nsew", pady=4)
        mbar = ttk.Scrollbar(left, orient="vertical", command=self.mem_tree.yview)
        mbar.grid(row=1, column=1, sticky="ns")
        self.mem_tree.configure(yscrollcommand=mbar.set)
        self.mem_tree.tag_configure("ok", foreground="#1f4e79")
        self.mem_tree.tag_configure("err", foreground="#b00020")
        self.mem_tree.tag_configure("on", foreground="#1e7b34")
        self.mem_tree.bind("<Button-1>", self._on_click)
        self.mem_tree.bind("<<TreeviewSelect>>", self._on_select)
        side = ttk.Frame(left)
        side.grid(row=2, column=0, columnspan=2, sticky="we")
        # 左组：勾选类；右组：刷新/间隔/自动。两类不再挤成一排
        ttk.Button(side, text="全选/反选", command=self.toggle_all).pack(side="left")
        ttk.Button(side, text="全部还原", command=self.restore_all).pack(side="left", padx=4)
        self.chk_auto = ttk.Checkbutton(side, text="自动 Patch（全部内存补丁）",
                                        variable=self.v_auto, command=self._on_auto)
        self.chk_auto.pack(side="right", padx=(0, 2))
        # 进程状态多久看一次：就在「刷新状态」旁边，改完下一轮按新间隔跑
        self.fld_watch = IntervalField(side, "patch.watch_ms", label="刷新间隔",
                                       on_error=lambda m: self.log.log(m, "warn"))
        self.fld_watch.pack(side="right", padx=(0, 12))
        ttk.Button(side, text="刷新状态", command=self.refresh_status).pack(side="right")
        self.lbl_mem = ttk.Label(left, text="", foreground="#666666",
                                 wraplength=700, justify="left")
        self.lbl_mem.grid(row=3, column=0, columnspan=2, sticky="w")

        right = ttk.Panedwindow(self, orient="vertical")
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        det = ttk.LabelFrame(right, text="详情", padding=4)
        right.add(det, weight=1)
        self.detail = tk.Text(det, height=9, wrap="word", font=("Consolas", 9),
                              background="#fbfbfb")
        dbar = ttk.Scrollbar(det, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=dbar.set, state="disabled")
        self.detail.grid(row=0, column=0, sticky="nsew")
        dbar.grid(row=0, column=1, sticky="ns")
        det.rowconfigure(0, weight=1)
        det.columnconfigure(0, weight=1)

        logf = ttk.LabelFrame(right, text="日志", padding=4)
        right.add(logf, weight=2)
        btns = ttk.Frame(logf)
        btns.pack(side="bottom", fill="x", pady=(2, 0))
        ttk.Button(btns, text="清空", command=self._clear_log).pack(side="right")
        if self._save_log is not None:
            ttk.Button(btns, text="保存", command=self._save_log).pack(side="right", padx=4)
        self.log_panel = LogPanel(logf, height=8)
        self.log_panel.pack(fill="both", expand=True)

    # ---- 填充 ----------------------------------------------------------
    def fill(self, rep):
        """按体检报告填充内存 patch 表（报告为空时清空）。"""
        self._procs = procwatch.snapshot()
        rep = rep if rep else {"mem": []}
        self.mem_tree.delete(*self.mem_tree.get_children())
        live = set(row.get("num") for row in rep.get("mem", []))
        # 报告里没有的方案：勾选状态留着没意义，清掉意图
        self.mem_selected &= live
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
                row["title"], proc, pstate, row["module"],
                ("0x%X" % offset) if offset is not None else "-",
                ("%d 次" % anchors) if anchors is not None else "-",
                loc_state, run_state),
                tags=self._tags(num, loc_state))

    def _tags(self, num, loc_state):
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
            self._mark(num)
            self._set_state(num, "进程未运行, 已撤销勾选")
            self.log.log("内存 patch「%s」：进程已退出且未开自动 Patch，撤销勾选"
                         % self._title(num), "info")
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
        if self.mem_tree.identify_column(event.x) != "#1":
            return
        self.toggle(row)
        return "break"

    def toggle(self, num):
        """勾选列：开 = 启用，关 = 还原。"""
        if num in self.mem_selected:
            self._disable(num)
        else:
            self._enable(num)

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
                         "勾「自动 Patch」可跨多次启停保持"
                         % (self._title(num), proc), "warn")

    def _disable(self, num):
        self.mem_selected.discard(num)
        self._mark(num)
        if num in self._applied:
            self._submit(num, False)
        else:
            self._set_state(num, "未启用")

    def _mark(self, num):
        """刷新勾选列。"""
        if self.mem_tree.exists(num):
            values = list(self.mem_tree.item(num, "values"))
            values[0] = "☑" if num in self.mem_selected else "☐"
            self.mem_tree.item(num, values=values)
            self.mem_tree.item(num, tags=self._tags(num, values[7]))

    def _set_cell(self, num, index, text):
        if not self.mem_tree.exists(num):
            return
        values = list(self.mem_tree.item(num, "values"))
        if len(values) <= index:
            return
        values[index] = text
        self.mem_tree.item(num, values=values)
        if index == 3:
            self.mem_tree.item(num, tags=self._tags(num, values[7]))

    def _set_state(self, num, text):
        """写「补丁」列（最后一列）的运行状态。"""
        self._run_text[num] = text
        self._set_cell(num, 8, text)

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
        """全部还原（勾选全部取消）。"""
        n = len(self.mem_selected)
        for spec in tables.MEM_PATCHES:
            num = spec["num"]
            if num in self.mem_selected:
                self._disable(num)
        if n:
            self.log.log("已取消全部内存 patch 勾选（%d 项）" % n, "info")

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
        self.select_all(bool(enable))

    def done(self, results, verb):
        """旧批量流程的收尾回调（现在单条执行自带收尾，这里只做汇总日志）。"""
        ok_n = sum(1 for _n, ok, _m in results if ok)
        self._prog_text("内存 %s %d/%d" % (verb, ok_n, len(results)))
        self.log.log("内存 patch %s：成功 %d / %d" % (verb, ok_n, len(results)),
                     "done" if ok_n == len(results) else "warn")

    # ---- 详情 / 日志 ----------------------------------------------------
    def _clear_log(self):
        """清空日志：有共享日志就一起清，保证两页内容始终一致。"""
        target = self.log if hasattr(self.log, "clear") else self.log_panel
        try:
            target.clear()
        except Exception:            # noqa: BLE001 - 清日志失败不该影响操作
            pass

    def _set_detail(self, text):
        if self.detail is None:
            return
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", text)
        self.detail.configure(state="disabled")

    def _show_detail(self, num):
        """右侧详情：把这条内存补丁的写入点、字节、效果、当前状态摊开。"""
        spec = self._spec(num)
        if not spec:
            self._set_detail("（未选中）")
            return
        proc = procwatch.proc_of_spec(spec)
        state, pids = procwatch.status_of(proc, self._procs)
        sites = memory.sites_of(spec)
        lines = [
            "名称: %s" % spec["title"],
            "进程: %s（%s%s）" % (proc, state, ("，PID " + ",".join(str(p) for p in pids))
                                if pids else ""),
            "模块: %s" % spec["module"],
            "编号: %s" % spec.get("num", "-"),
            "当前: %s%s" % (self._run_text.get(num) or "未启用",
                          "（自动 Patch 已开）" if num in self.mem_auto else ""),
            "",
            "写入点 %d 处：" % len(sites),
        ]
        for site in sites:
            lines.append("  RVA 0x%06X  %s" % (site["rva"], site["label"]))
            lines.append("      原字节 %s → 新字节 %s"
                         % (site["orig"].hex(" "), site["new"].hex(" ")))
        lines.append("")
        lines.append("效果: %s" % (spec.get("effect") or "-"))
        lines.append("注意: %s" % (spec.get("note") or "-"))
        if spec.get("miss"):
            lines.append("失败时: %s" % spec["miss"])
        self._set_detail(chr(10).join(lines))

    def _on_select(self, _event=None):
        sel = self.mem_tree.selection()
        if not sel:
            return
        num = sel[0]
        spec = self._spec(num)
        self._show_detail(num)
        if spec:
            sites = memory.sites_of(spec)
            where = "；".join("0x%X %s" % (s["rva"], s["label"]) for s in sites)
            self.lbl_mem.config(
                text="%s · %s · 进程 %s（%s）· 写入点 %d 处：%s"
                     % (spec["title"], spec["module"], self._proc(num),
                        procwatch.status_of(self._proc(num), self._procs)[0],
                        len(sites), where))