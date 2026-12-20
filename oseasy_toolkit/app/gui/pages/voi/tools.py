# -*- coding: utf-8 -*-
"""VOI「组件与日志」子页：服务重启 + 日志查看。

改完还原方式或打完补丁后可能需要重启 `VoiClient`，所以把服务表与「重启 VOI 客户端」放在
这一页最上面（现场 `sc stop` 报 1061、`sc start` 报 1058，重启走的是进程树方案）；
日志是核对结果的唯一证据，尤其是 `VoiClient.log` 的
`Image[i]: ImgType[..] RestoreType[..] RestoreDate[..]` 与 `ImageManage.log` 的
`Request %s strategy from server`。默认只读尾部，避免几十 MB 的 `vp_log.log` 卡住界面。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel, save_text_dialog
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
        self.columnconfigure(0, weight=1)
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
        self.btn_restart = ttk.Button(bar, text="重启 VOI 客户端",
                                      command=self.restart_client)
        self.btn_restart.pack(side="left")
        self.v_config = tk.BooleanVar(value=False)
        self.chk_config = ttk.Checkbutton(bar, text="服务被禁用时先改成「手动」",
                                          variable=self.v_config)
        self.chk_config.pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="刷新", command=lambda: self.holder.refresh()).pack(
            side="left", padx=(6, 0))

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
        self.panel = LogPanel(log, height=12)
        self.panel.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(4, 0))
        self.txt = self.panel.text
        self.txt.configure(wrap="none")
        bar = ttk.Frame(log)
        bar.grid(row=2, column=0, columnspan=2, sticky="e", pady=(4, 0))
        ttk.Button(bar, text="清空", command=self.clear_log).pack(side="right")
        ttk.Button(bar, text="保存", command=self.save_log).pack(side="right", padx=(0, 4))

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

    # ---- 重启客户端 ----
    def restart_client(self):
        """重启 VOI 客户端；勾选时允许把被禁用的服务改成手动启动。"""
        return self.holder.restart_client(allow_config=bool(self.v_config.get()))

    # ---- 日志 ----
    def _write_text(self, text):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("end", text)
        self.txt.configure(state="disabled")

    def clear_log(self):
        self._write_text("")

    def save_log(self):
        path, err = save_text_dialog(
            self, self.txt.get("1.0", "end"), self.v_file.get() or "VOI.log",
            defaultextension=".log", title="保存日志")
        if err:
            self.holder.log("保存失败：%s" % err, "warn")
        elif path:
            self.holder.log("日志已保存到 %s" % path, "done")
        return path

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
