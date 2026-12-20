# -*- coding: utf-8 -*-
"""备份管理子页：.bak 清单、刷新、回滚选中、删除选中。"""
from __future__ import annotations

import os
import time
from tkinter import ttk

from oseasy_toolkit.app.gui.common.log_area import LogArea
from oseasy_toolkit.features.patch import verify


class BackupPage(ttk.Frame):
    """备份管理子页。

    依赖由 PatchTab 注入：
      app        后台任务泵与确认框
      log        日志面板
      v_dir      安装目录变量（备份就在它下面）
      prog_start 批量进度开始（PatchTab._prog_start）
      batch_error 批量异常（PatchTab._batch_error）
      run_batch  批量执行入口（PatchTab._run_batch）
    """

    def __init__(self, parent, app, log, v_dir, prog_start, batch_error, run_batch):
        ttk.Frame.__init__(self, parent, padding=4)
        parent.add(self, text="备份管理")
        self.app = app
        self.log = log
        self.v_dir = v_dir
        self._prog_start = prog_start
        self._batch_error = batch_error
        self._run_batch = run_batch
        self._bak_items = {}
        self._build()

    # ---- 构建 ----------------------------------------------------------
    def _build(self):
        ttk.Label(self, text="目录下的 .bak 备份；回滚 = 用备份覆盖原文件（备份本身保留）。",
                  foreground="#666666").grid(row=0, column=0, columnspan=2, sticky="w")
        cols = ("name", "size", "mtime", "orig")
        self.bak_tree = ttk.Treeview(self, columns=cols, show="headings", height=6)
        for col, title, width in (("name", "备份文件", 260), ("size", "大小", 90),
                                  ("mtime", "时间", 150), ("orig", "原文件", 120)):
            self.bak_tree.heading(col, text=title)
            self.bak_tree.column(col, width=width, anchor="w")
        self.bak_tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=4)
        bbar = ttk.Scrollbar(self, orient="vertical", command=self.bak_tree.yview)
        bbar.grid(row=1, column=2, sticky="ns")
        self.bak_tree.configure(yscrollcommand=bbar.set)
        side = ttk.Frame(self)
        side.grid(row=2, column=0, columnspan=3, sticky="we")
        ttk.Button(side, text="刷新", command=self.refresh).pack(side="left")
        ttk.Button(side, text="回滚选中",
                   command=self.restore_selected).pack(side="left", padx=4)
        ttk.Button(side, text="删除选中备份",
                   command=self.delete_selected).pack(side="left")
        self.lbl_bak = ttk.Label(self, text="", foreground="#666666")
        self.lbl_bak.grid(row=3, column=0, columnspan=3, sticky="w")
        # 回滚/删除的结果走 fanout，本页也要能看到
        self.log_area = LogArea(self, log=self.log, height=8,
                                initialfile="patch_backup.log")
        self.log_area.grid(row=4, column=0, columnspan=3, sticky="nsew", pady=(6, 0))
        self.log_panel = self.log_area.panel
        self.rowconfigure(1, weight=1)
        self.rowconfigure(4, weight=1)
        self.columnconfigure(0, weight=1)

    # ---- 列表 ----------------------------------------------------------
    def refresh(self, silent=False):
        # bak_tree 在 _build 里建好之后才会有人调到这里（R49 的恒真守卫已删）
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

    def _selected(self):
        items = getattr(self, "_bak_items", {})
        return [items[iid] for iid in self.bak_tree.selection() if iid in items]

    # ---- 回滚 / 删除 ----------------------------------------------------
    def restore_selected(self):
        items = self._selected()
        if not items:
            self.log.log("未选择备份文件", "warn")
            return
        if not self.app.confirm("用 %d 个备份覆盖对应原文件？" % len(items)):
            return
        self._run_batch([(it["name"], lambda i=it: verify.restore_backup(i["path"],
                                                                       i["original"]))
                         for it in items], "备份回滚")

    def delete_selected(self):
        items = self._selected()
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
        self.app.bg.submit(work, on_done=self._delete_done,
                           on_error=self._batch_error)

    def _delete_done(self, results):
        for name, ok, msg in results:
            self.log.log("%s: %s %s" % (name, "OK" if ok else "FAIL", msg),
                         "done" if ok else "err")
        self.refresh()


__all__ = ["BackupPage"]
