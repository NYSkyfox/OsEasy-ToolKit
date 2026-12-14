# -*- coding: utf-8 -*-
"""VOI「组件与日志」子页：服务重启 + 日志查看。

改完还原方式或打完补丁都需要重启 `VoiClient` 才生效，所以把服务表放在这一页最上面；
日志是核对结果的唯一证据，尤其是 `VoiClient.log` 的
`Image[i]: ImgType[..] RestoreType[..] RestoreDate[..]` 与 `ImageManage.log` 的
`Request %s strategy from server`。默认只读尾部，避免几十 MB 的 `vp_log.log` 卡住界面。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.features.voi import logs as VLOGS
from oseasy_toolkit.platform.win import voi_ctl

#: 服务表列
SERVICE_COLUMNS = (("name", "服务", 140), ("exists", "存在", 60),
                   ("running", "在跑", 60), ("state", "状态", 220))

#: 日志筛选方式：标签 -> 关键词集合（None 表示不筛）
FILTERS = (("全部", None), ("还原相关", VLOGS.RESTORE_KEYS),
           ("策略相关", VLOGS.POLICY_KEYS))


class ToolsPage(ttk.Frame):
    """服务状态/重启 + 日志尾读。"""

    def __init__(self, parent, app, v_dir, holder):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.v_dir = v_dir
        self.holder = holder
        self._files = []
        self._build()

    def _build(self):
        svc = ttk.LabelFrame(self, text="组件服务", padding=6)
        svc.grid(row=0, column=0, sticky="nsew")
        svc.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(svc, columns=[one[0] for one in SERVICE_COLUMNS],
                                 show="headings", height=3)
        for key, title, width in SERVICE_COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Frame(svc)
        bar.grid(row=1, column=0, sticky="we", pady=(4, 0))
        ttk.Button(bar, text="重启选中", command=self.restart_selected).pack(side="left")
        ttk.Button(bar, text="重启 VoiClient",
                   command=lambda: self.restart("VoiClient")).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="刷新", command=lambda: self.holder.refresh()).pack(
            side="left", padx=(6, 0))
        self.lbl_state = ttk.Label(bar, text="", foreground="#666666")
        self.lbl_state.pack(side="left", padx=(12, 0))

        log = ttk.LabelFrame(self, text="日志", padding=6)
        log.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        log.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        pick = ttk.Frame(log)
        pick.grid(row=0, column=0, sticky="we")
        self.v_file = tk.StringVar(value="VoiClient.log")
        self.cb_file = ttk.Combobox(pick, textvariable=self.v_file, state="readonly",
                                    width=26, values=[])
        self.cb_file.pack(side="left")
        ttk.Label(pick, text="行数").pack(side="left", padx=(10, 0))
        self.v_lines = tk.StringVar(value="200")
        ttk.Spinbox(pick, from_=20, to=2000, width=6,
                    textvariable=self.v_lines).pack(side="left", padx=(6, 0))
        ttk.Label(pick, text="筛选").pack(side="left", padx=(10, 0))
        self.v_filter = tk.StringVar(value=FILTERS[0][0])
        ttk.Combobox(pick, textvariable=self.v_filter, state="readonly", width=12,
                     values=[one[0] for one in FILTERS]).pack(side="left", padx=(6, 0))
        ttk.Button(pick, text="读取", command=self.load_log).pack(side="left", padx=(10, 0))
        ttk.Button(pick, text="打开日志目录", command=self.open_logs).pack(
            side="left", padx=(6, 0))
        self.txt = tk.Text(log, height=12, wrap="none", state="disabled")
        self.txt.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        scroll = ttk.Scrollbar(log, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=scroll.set)
        scroll.grid(row=1, column=1, sticky="ns")

    # ---- 刷新 ----
    def refresh(self, base=""):
        """刷新服务表与日志文件下拉。"""
        states = voi_ctl.service_states()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for name, exists, running, note in states:
            self.tree.insert("", "end", values=(name, "是" if exists else "否",
                                                  "是" if running else "否",
                                                  note or ""))
        self._files = VLOGS.log_files(base)
        names = [one[0] for one in self._files]
        self.cb_file.configure(values=names)
        if names and self.v_file.get() not in names:
            preferred = "VoiClient.log" if "VoiClient.log" in names else names[0]
            self.v_file.set(preferred)
        return states

    # ---- 服务 ----
    def restart_selected(self):
        selection = self.tree.selection()
        if not selection:
            self.holder.log("没有选中服务", "warn")
            return False
        name = self.tree.item(selection[0], "values")[0]
        return self.restart(name)

    def restart(self, name):
        """重启一个组件服务（后台执行，结果写日志）。"""

        def work():
            return voi_ctl.restart_service(name)

        def done(result):
            ok, msg = result
            self.holder.log("重启 %s：%s" % (name, msg), "ok" if ok else "err")
            self.lbl_state.config(text="%s %s" % (name, "已重启" if ok else "重启失败"),
                                  foreground="#1e7b34" if ok else "#b00020")
            self.holder.refresh()

        self.holder.log("正在重启 %s…" % name)
        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.holder.log("重启异常：%s" % exc, "err"))
        return True

    # ---- 日志 ----
    def _write_text(self, text):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("end", text)
        self.txt.configure(state="disabled")

    def load_log(self):
        """读选中日志的尾部，按筛选条件过滤。"""
        name = self.v_file.get()
        try:
            lines = max(20, min(2000, int(self.v_lines.get())))
        except (TypeError, ValueError):
            lines = 200
        text, err = VLOGS.tail(name, base=self.holder.base(), limit=lines)
        if err:
            self._write_text(err)
            self.holder.log(err, "warn")
            return ""
        keys = None
        for label, words in FILTERS:
            if label == self.v_filter.get():
                keys = words
                break
        shown = text
        if keys is not None:
            picked = VLOGS.grep(text, keys)
            shown = "\n".join(picked) if picked else "（没有匹配的行）"
        self._write_text(shown)
        return shown

    def open_logs(self):
        folder = VLOGS.log_dir(self.holder.base())
        if not folder or not os.path.isdir(folder):
            self.holder.log("日志目录不存在：%s" % (folder or "（空）"), "warn")
            return ""
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:                      # noqa: BLE001
            self.holder.log("打开日志目录失败：%s" % exc, "warn")
        return folder

    def shutdown(self):
        pass


__all__ = ["ToolsPage", "SERVICE_COLUMNS", "FILTERS"]
