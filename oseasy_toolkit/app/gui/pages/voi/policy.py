# -*- coding: utf-8 -*-
"""VOI「策略与补丁」子页：服务端策略地址（只读）与 ImageManageHelper 补丁。

原来的「抓策略包」已移除（实测抓不到，改还原方式本身已成功；要抓包直接用「抓包」页）。
这里只留两件事：看客户端连的是哪个管理端，以及是否给策略写入点打补丁 —— 让本机改过的
还原方式活过下一次策略下发。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.features.voi import patch as VPATCH
from oseasy_toolkit.features.voi import policy as VPOL

#: 补丁站点表列
SITE_COLUMNS = (("label", "站点", 150), ("offset", "文件偏移", 90),
                ("state", "状态", 80), ("current", "当前字节", 190))

#: 状态文字
STATE_TEXT = {"intact": "原文", "patched": "已补", "unknown": "不可识别"}


class PolicyPage(ttk.Frame):
    """服务端策略地址 + ImageManageHelper 补丁。"""

    def __init__(self, parent, app, v_dir, holder):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.v_dir = v_dir
        self.holder = holder
        self._build()

    def _build(self):
        self.columnconfigure(0, weight=1)
        addr = ttk.LabelFrame(self, text="服务端策略", padding=6)
        addr.grid(row=0, column=0, sticky="we")
        addr.columnconfigure(1, weight=1)
        ttk.Label(addr, text="serveraddr").grid(row=0, column=0, sticky="w")
        self.lbl_addr = ttk.Label(addr, text="-", justify="left", wraplength=620)
        self.lbl_addr.grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Button(addr, text="刷新", command=lambda: self.holder.refresh()).grid(
            row=0, column=2, padx=(6, 0))
        ttk.Label(addr, text="只读：客户端按这个地址连管理端拉策略；抓包请到「抓包」页。",
                  foreground="#666666").grid(row=1, column=0, columnspan=3,
                                              sticky="w", pady=(4, 0))

        patch = ttk.LabelFrame(self, text="ImageManageHelper.dll 策略补丁", padding=6)
        patch.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        patch.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.lbl_patch = ttk.Label(patch, text="-", justify="left", wraplength=760)
        self.lbl_patch.grid(row=0, column=0, sticky="w")
        self.tree = ttk.Treeview(patch, columns=[one[0] for one in SITE_COLUMNS],
                                 show="headings", height=6)
        for key, title, width in SITE_COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        self.tree.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        bar2 = ttk.Frame(patch)
        bar2.grid(row=2, column=0, sticky="we", pady=(4, 0))
        self.btn_patch = ttk.Button(bar2, text="打补丁", command=self.apply_patch)
        self.btn_patch.pack(side="left")
        self.btn_unpatch = ttk.Button(bar2, text="从备份还原", command=self.revert_patch)
        self.btn_unpatch.pack(side="left", padx=(6, 0))
        ttk.Button(bar2, text="打开插件目录", command=self.open_plugins).pack(
            side="left", padx=(6, 0))

    # ---- 刷新 ----
    def refresh(self, base=""):
        """读策略地址与补丁状态。"""
        addr = VPOL.server_addr(base)
        if addr.get("ok"):
            self.lbl_addr.config(text="%s（原文 %s）" % (addr["raw"],
                                                  addr["path"] or "plugin.json"))
        else:
            self.lbl_addr.config(text=addr.get("error") or "未配置")
        self._update_patch(base)
        return addr

    def _update_patch(self, base):
        info = VPATCH.status(VPATCH.default_path(base))
        if not info["exists"]:
            self.lbl_patch.config(text="没有 ImageManageHelper.dll：%s" %
                                  (info["error"] or "路径未知"))
        elif info["ok"]:
            self.lbl_patch.config(text="已打补丁（6/6 站点为 NOP）：策略仍会拉取，"
                                  "但写不进 OS 记录。重启 VoiClient 后生效。")
        elif info["unknown"]:
            self.lbl_patch.config(text="%d 处站点字节与原版不符 —— 版本可能不同，"
                                  "禁止按偏移修改（哈希 %s）" % (info["unknown"],
                                                                 info["sha256"][:16]))
        else:
            self.lbl_patch.config(text="未打补丁（6/6 站点为原文）：服务端策略会覆盖"
                                  "本机还原方式。哈希 %s" % info["sha256"][:16])
        for item in self.tree.get_children():
            self.tree.delete(item)
        for site in info["sites"]:
            self.tree.insert("", "end", values=(site["label"], site["offset_hex"],
                                                  STATE_TEXT.get(site["state"],
                                                                 site["state"]),
                                                  site["current"]))
        self.btn_patch.configure(state="normal" if info["intact"] else "disabled")
        self.btn_unpatch.configure(
            state="normal" if (info["patched"] or info["unknown"]) else "disabled")
        return info

    # ---- 补丁 ----
    def apply_patch(self):
        """打补丁（先备份，再写 6 处 NOP）。"""
        from oseasy_toolkit.app.gui.common import notice
        if not notice.ask_yes_no(self.app, "打补丁",
                                 "将把 ImageManageHelper.dll 里 6 处策略写入点改成 NOP，"
                                 "使服务端策略不再覆盖本机还原方式。\n\n"
                                 "会先备份为 .voi-bak；改完需要重启 VoiClient 才生效。"):
            return False
        base = self.holder.base()
        path = VPATCH.default_path(base)

        def work():
            return VPATCH.apply(path)

        def done(result):
            if result.get("ok"):
                self.holder.log("补丁完成（%d 处）：%s" % (result.get("changed"),
                                                            result.get("backup")), "ok")
            else:
                self.holder.log("补丁失败：%s" % result.get("error"), "err")
            self.refresh(base)

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.holder.log("补丁异常：%s" % exc, "err"))
        return True

    def revert_patch(self):
        """从 .voi-bak 还原 DLL。"""
        base = self.holder.base()
        path = VPATCH.default_path(base)

        def work():
            return VPATCH.revert(path)

        def done(result):
            if result.get("ok"):
                self.holder.log("已还原 DLL：%s" % result.get("source"), "ok")
            else:
                self.holder.log("还原失败：%s" % result.get("error"), "err")
            self.refresh(base)

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.holder.log("还原异常：%s" % exc, "err"))
        return True

    # ---- 目录 ----
    def open_plugins(self):
        from oseasy_toolkit.platform.win import voi_ctl
        folder = voi_ctl.plugin_dir(self.holder.base())
        if not folder or not os.path.isdir(folder):
            self.holder.log("插件目录不存在：%s" % (folder or "（空）"), "warn")
            return ""
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:                      # noqa: BLE001
            self.holder.log("打开插件目录失败：%s" % exc, "warn")
        return folder

    def shutdown(self):
        pass


__all__ = ["PolicyPage", "SITE_COLUMNS", "STATE_TEXT"]
