# -*- coding: utf-8 -*-
"""VOI「还原模式」子页：选盘、选方式、预览、写入、备份回滚。

两条硬规矩体现在界面上：

1. 写入按钮在预览成功之前一直是灰的 —— 逼着人先看清「会改哪几个字节」；
2. 每次写入前自动落备份，写入后显示回读结果；页面下部常驻备份列表，
   一旦状态窗/日志对不上，就地回滚，不用去找文件。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.domain import voi_os
from oseasy_toolkit.features.voi import restore

#: 下拉项顺序与 domain 一致：完全开放 -> 每次 -> 每周 -> 每月 -> 每天
MODE_CHOICES = tuple((value, text) for value, _key, text in voi_os.MODES)


class ModePage(ttk.Frame):
    """改还原方式：预览 -> 确认 -> 写入 -> 回读校验，附备份回滚。"""

    def __init__(self, parent, app, v_dir, holder):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.v_dir = v_dir
        self.holder = holder
        self._raw = b""
        self._info = {}
        self._plan = None
        self._backups = []
        self._build()

    def _build(self):
        self.columnconfigure(0, weight=1)
        top = ttk.LabelFrame(self, text="目标", padding=6)
        top.grid(row=0, column=0, sticky="we")
        top.columnconfigure(4, weight=1)
        ttk.Label(top, text="还原方式").grid(row=0, column=0, sticky="w")
        self.v_mode = tk.StringVar(value=MODE_CHOICES[1][1])
        self.cb_mode = ttk.Combobox(top, textvariable=self.v_mode, state="readonly",
                                    width=22,
                                    values=[text for _value, text in MODE_CHOICES])
        self.cb_mode.grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.cb_mode.bind("<<ComboboxSelected>>", lambda _e: self._on_change())
        ttk.Label(top, text="还原日期").grid(row=0, column=2, sticky="w", padx=(18, 0))
        self.v_date = tk.StringVar(value="1")
        self.sp_date = ttk.Spinbox(top, from_=0, to=31, width=5, textvariable=self.v_date)
        self.sp_date.grid(row=0, column=3, sticky="w", padx=(8, 0))
        ttk.Label(top, text="完全开放/每次 用 0；每周 1-7 / 每月 1-31",
                  foreground="#666666").grid(row=0, column=4, sticky="w", padx=(10, 0))

        pick = ttk.LabelFrame(self, text="作用范围：勾选要改的磁盘记录", padding=6)
        pick.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        pick.columnconfigure(0, weight=1)
        self.lst = tk.Listbox(pick, selectmode="extended", height=4, exportselection=False)
        self.lst.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Frame(pick)
        bar.grid(row=1, column=0, sticky="we", pady=(4, 0))
        ttk.Button(bar, text="全选", command=self.select_all).pack(side="left")
        ttk.Button(bar, text="只选系统盘", command=self.select_system).pack(
            side="left", padx=(6, 0))
        ttk.Button(bar, text="预览改动", command=self.preview).pack(side="left", padx=(6, 0))
        self.btn_apply = ttk.Button(bar, text="写入驱动", command=self.write,
                                    state="disabled")
        self.btn_apply.pack(side="left", padx=(6, 0))
        self.lbl_state = ttk.Label(bar, text="", foreground="#666666")
        self.lbl_state.pack(side="left", padx=(12, 0))

        self.txt = tk.Text(self, height=7, wrap="none", state="disabled")
        self.txt.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        self.rowconfigure(2, weight=1)

        backups = ttk.LabelFrame(self, text="备份与回滚", padding=6)
        backups.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        backups.columnconfigure(0, weight=1)
        self.lst_bak = tk.Listbox(backups, height=3, exportselection=False)
        self.lst_bak.grid(row=0, column=0, sticky="nsew")
        bar2 = ttk.Frame(backups)
        bar2.grid(row=1, column=0, sticky="we", pady=(4, 0))
        ttk.Button(bar2, text="刷新备份", command=self.refresh_backups).pack(side="left")
        ttk.Button(bar2, text="回滚到选中备份", command=self.rollback).pack(
            side="left", padx=(6, 0))
        ttk.Button(bar2, text="打开备份目录", command=self.open_backups).pack(
            side="left", padx=(6, 0))

    # ---- 取值 ----
    def refresh(self, base=""):
        """重新读 OS 信息与备份列表；读不到就禁用写入。"""
        info = restore.read(base)
        self._raw = info["raw"]
        self._info = info["info"]
        self._plan = None
        self.lst.delete(0, "end")
        if info["ok"]:
            for disk in info["info"].get("disks") or []:
                self.lst.insert("end", "盘%d · %s · 类型=%d 日期=%d" % (
                    disk["index"], disk["text"], disk["type"], disk["date"]))
            self.lst.selection_set(0)
            current = (info["info"].get("disks") or [{}])[0].get("type", 1)
            self.v_mode.set(self._text_of(current))
            self.lbl_state.config(text="已读取，可预览后写入", foreground="#1e7b34")
        else:
            self.lbl_state.config(text="读不到：%s" % (info["error"] or "驱动未就绪"),
                                  foreground="#b26a00")
        self.btn_apply.configure(state="disabled")
        self._write_text(self._idle_text())
        self.refresh_backups()

    def _idle_text(self):
        if self._info.get("ok"):
            return ("当前：%s\n\n"
                    "写入前请先「预览改动」：预览只做本地比对，不碰驱动。\n"
                    "写入时自动备份原始 OS 信息到 outputs/voi，写完立即回读比对，"
                    "对不上自动回灌备份。") % voi_os.describe(self._info)
        return "未读到 OS 信息：%s" % (self._info.get("reason") or "驱动未就绪")

    def _text_of(self, value):
        for mode_value, text in MODE_CHOICES:
            if mode_value == int(value):
                return text
        return MODE_CHOICES[1][1]

    def _mode_value(self):
        text = self.v_mode.get()
        for value, label in MODE_CHOICES:
            if label == text:
                return value
        return 1

    def _date_value(self):
        try:
            return max(0, min(31, int(self.v_date.get())))
        except (TypeError, ValueError):
            return restore.default_date(self._mode_value())

    def selected(self):
        """已选磁盘序号列表。"""
        return list(self.lst.curselection())

    # ---- 选择 ----
    def select_all(self):
        if self.lst.size():
            self.lst.selection_set(0, "end")
        self._on_change()

    def select_system(self):
        self.lst.selection_clear(0, "end")
        if self.lst.size():
            self.lst.selection_set(0)
        self._on_change()

    def _on_change(self, reset_date=True):
        """改方式/日期/选盘之后旧预览作废（避免对着过期预览点写入）。"""
        if reset_date:
            self.v_date.set(str(restore.default_date(self._mode_value())))
        self._plan = None
        self.btn_apply.configure(state="disabled")

    # ---- 预览 ----
    def preview(self):
        """本地算一遍 diff，不碰驱动。返回 plan dict。"""
        indexes = self.selected()
        plan = restore.plan(self._raw, indexes, self._mode_value(), self._date_value())
        self._plan = plan if plan["ok"] else None
        if not plan["ok"]:
            self._write_text("预览失败：\n  " + "\n  ".join(plan["problems"]))
            self.btn_apply.configure(state="disabled")
            return plan
        if not plan["diff_count"]:
            self._write_text("已是目标状态，无需写入（0 个字节会变）。")
            self.btn_apply.configure(state="disabled")
            return plan
        lines = ["将改 %d 条磁盘记录，共 %d 个字节：" % (len(plan["indexes"]),
                                                        plan["diff_count"]),
                 ""]
        for index in plan["indexes"]:
            lines.append("  盘%d：类型 0x%X %d -> %d，日期 0x%X -> %d" % (
                index, voi_os.type_offset(index), self._type_of(index), plan["mode"],
                voi_os.date_offset(index), plan["date"]))
        lines.append("")
        lines.append("逐字节差异：" + "，".join(
            "0x%X:%02X->%02X" % one for one in plan["diff"][:20]))
        if len(plan["diff"]) > 20:
            lines.append("（其余 %d 个字节同规律：扩展位清零）" % (len(plan["diff"]) - 20))
        self._write_text("\n".join(lines))
        self.btn_apply.configure(state="normal")
        return plan

    def _type_of(self, index):
        disks = self._info.get("disks") or []
        if 0 <= index < len(disks):
            return disks[index]["type"]
        return -1

    def _write_text(self, text):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("end", text)
        self.txt.configure(state="disabled")

    # ---- 写入 ----
    def write(self):
        """确认后写驱动。返回 True 表示已下发（结果异步回填）。"""
        plan = self._plan or self.preview()
        if not plan:
            self.holder.log("预览未通过，拒绝写入", "err")
            return False
        from oseasy_toolkit.app.gui.common import notice
        text = ("即将把 %d 条磁盘记录的还原方式改为「%s」，日期 %d。\n\n"
                "写入前自动备份原始 OS 信息；写入后立即回读校验，对不上自动回滚。\n"
                "这一步直接改驱动维护的磁盘元数据，请确认目标机就是要改的那一台。"
                % (len(plan["indexes"]), self.v_mode.get(), plan["date"]))
        if not notice.ask_yes_no(self.app, "写入还原方式", text):
            return False
        base = self.holder.base()
        raw = self._raw
        indexes = list(plan["indexes"])
        mode = plan["mode"]
        date = plan["date"]
        self.btn_apply.configure(state="disabled")
        self.holder.log("正在写入：%s / 日期 %d / %d 条" % (self.v_mode.get(), date,
                                                            len(indexes)))

        def work():
            return restore.apply(raw, indexes, mode, date, base=base)

        def done(result):
            if result.get("ok"):
                self.holder.log("写入成功，回读一致。备份：%s" % result.get("backup"), "ok")
                self.lbl_state.config(text="写入成功，已回读校验", foreground="#1e7b34")
                self._write_text("写入成功。\n\n回读已确认每一条磁盘记录的还原方式与日期。\n"
                                 "备份：%s" % result.get("backup"))
            else:
                self.holder.log("写入失败：%s" % result.get("error"), "err")
                self.lbl_state.config(text="写入失败", foreground="#b00020")
                extra = "\n\n已自动回滚" if result.get("rolled_back") else ""
                self._write_text("写入失败：%s%s\n\n备份：%s" % (
                    result.get("error"), extra, result.get("backup") or "（未生成）"))
            self.holder.refresh()

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.holder.log("写入异常：%s" % exc, "err"))
        return True

    # ---- 备份 ----
    def refresh_backups(self):
        self.lst_bak.delete(0, "end")
        self._backups = restore.list_backups()
        for one in self._backups:
            self.lst_bak.insert("end", "%s · %s · %d 字节" % (
                os.path.basename(one["bin"]), one["created"] or "", one["size"]))
        return self._backups

    def rollback(self):
        """把选中备份原样写回驱动。"""
        selection = self.lst_bak.curselection()
        if not selection:
            self.holder.log("没有选中备份", "warn")
            return False
        one = self._backups[selection[0]]
        from oseasy_toolkit.app.gui.common import notice
        if not notice.ask_yes_no(self.app, "回滚还原方式",
                                 "用 %s 覆盖当前 OS 信息？\n\n备份说明：%s" % (
                                     os.path.basename(one["bin"]),
                                     one.get("note") or "（无）")):
            return False
        base = self.holder.base()
        path = one["bin"]

        def work():
            return restore.rollback(path, base=base)

        def done(result):
            if result.get("ok"):
                self.holder.log("已回滚到 %s" % os.path.basename(path), "ok")
            else:
                self.holder.log("回滚失败：%s" % result.get("error"), "err")
            self.holder.refresh()

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.holder.log("回滚异常：%s" % exc, "err"))
        return True

    def open_backups(self):
        folder = restore.backup_dir()
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as exc:
            self.holder.log("建目录失败：%s" % exc, "err")
            return folder
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:                      # noqa: BLE001
            self.holder.log("打开目录失败：%s" % exc, "warn")
        return folder

    def shutdown(self):
        pass


__all__ = ["ModePage", "MODE_CHOICES"]
