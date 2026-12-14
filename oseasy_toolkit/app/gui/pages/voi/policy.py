# -*- coding: utf-8 -*-
"""VOI「策略与补丁」子页：服务端策略地址、抓策略包、ImageManageHelper 补丁。

两件事放一页是因为它们解决同一个问题：让本机改过的还原方式活过下一次策略下发。
抓包用来看清服务端到底下发了什么；补丁负责让下发值落不进 OS 记录。先抓包确认，
再决定要不要打补丁 —— 这个顺序写在按钮的排列上（抓包在上，补丁在下）。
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
    """策略地址 + 抓包 + DLL 补丁。"""

    def __init__(self, parent, app, v_dir, holder):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.v_dir = v_dir
        self.holder = holder
        self._captures = []
        self._build()

    def _build(self):
        addr = ttk.LabelFrame(self, text="服务端策略", padding=6)
        addr.grid(row=0, column=0, sticky="we")
        addr.columnconfigure(1, weight=1)
        ttk.Label(addr, text="serveraddr").grid(row=0, column=0, sticky="w")
        self.lbl_addr = ttk.Label(addr, text="-", justify="left", wraplength=620)
        self.lbl_addr.grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.btn_restore = ttk.Button(addr, text="还原 plugin.json",
                                      command=self.restore_config, state="disabled")
        self.btn_restore.grid(row=0, column=2, padx=(6, 0))
        ttk.Button(addr, text="刷新", command=lambda: self.holder.refresh()).grid(
            row=0, column=3, padx=(6, 0))

        grab = ttk.LabelFrame(self, text="抓策略包（本地 ZMQ 转发）", padding=6)
        grab.grid(row=1, column=0, sticky="we", pady=(6, 0))
        ttk.Label(grab, text="抓取秒数").grid(row=0, column=0, sticky="w")
        self.v_secs = tk.StringVar(value="20")
        ttk.Spinbox(grab, from_=5, to=120, width=5, textvariable=self.v_secs).grid(
            row=0, column=1, sticky="w", padx=(8, 0))
        self.v_restart = tk.BooleanVar(value=True)
        ttk.Checkbutton(grab, text="抓取时重启 VoiClient 服务（让它重新连）",
                        variable=self.v_restart).grid(row=0, column=2, padx=(16, 0))
        ttk.Button(grab, text="开始抓取", command=self.capture).grid(
            row=0, column=3, padx=(16, 0))
        ttk.Button(grab, text="打开抓包目录", command=self.open_captures).grid(
            row=0, column=4, padx=(6, 0))
        ttk.Label(grab,
                  text="抓取期间会把 plugin.json 的 serveraddr 临时指向 127.0.0.1，",
                  foreground="#666666").grid(row=1, column=0, columnspan=5, sticky="w",
                                              pady=(4, 0))
        ttk.Label(grab, text="无论成败都会还原；若中途异常退出，可点上面的「还原 plugin.json」。",
                  foreground="#666666").grid(row=2, column=0, columnspan=5, sticky="w")

        self.txt = tk.Text(self, height=7, wrap="none", state="disabled")
        self.txt.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        self.rowconfigure(2, weight=1)

        files = ttk.LabelFrame(self, text="已抓到的文件", padding=6)
        files.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        files.columnconfigure(0, weight=1)
        self.lst = tk.Listbox(files, height=3, exportselection=False)
        self.lst.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Frame(files)
        bar.grid(row=1, column=0, sticky="we", pady=(4, 0))
        ttk.Button(bar, text="解析选中", command=self.parse_selected).pack(side="left")
        ttk.Button(bar, text="刷新列表", command=self.refresh_captures).pack(
            side="left", padx=(6, 0))

        patch = ttk.LabelFrame(self, text="ImageManageHelper.dll 策略补丁", padding=6)
        patch.grid(row=4, column=0, sticky="nsew", pady=(6, 0))
        patch.columnconfigure(0, weight=1)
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
        """读策略地址、补丁状态、抓包文件列表。"""
        addr = VPOL.server_addr(base)
        if addr.get("ok"):
            self.lbl_addr.config(text="%s（原文 %s）" % (addr["raw"],
                                                  addr["path"] or "plugin.json"))
        else:
            self.lbl_addr.config(text=addr.get("error") or "未配置")
        pending = VPOL.pending_restore(base)
        self.btn_restore.configure(state="normal" if pending else "disabled")
        self._update_patch(base)
        self.refresh_captures()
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

    def refresh_captures(self):
        folder = VPOL.captures_dir()
        self.lst.delete(0, "end")
        self._captures = []
        if not os.path.isdir(folder):
            return []
        for name in sorted(os.listdir(folder), reverse=True):
            if not name.lower().endswith((".bin", ".cap")):
                continue
            path = os.path.join(folder, name)
            try:
                size = os.path.getsize(path)
            except OSError:
                size = 0
            self._captures.append(path)
            self.lst.insert("end", "%s · %d 字节" % (name, size))
        return self._captures

    # ---- 抓包 ----
    def _write_text(self, text):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("end", text)
        self.txt.configure(state="disabled")

    def capture(self):
        """起转发抓一轮；结果异步回填。返回 True 表示已下发。"""
        try:
            secs = max(5, min(120, int(self.v_secs.get())))
        except (TypeError, ValueError):
            secs = 20
        base = self.holder.base()
        restart = "VoiClient" if self.v_restart.get() else None
        self.holder.log("开始抓策略包（%d 秒）…" % secs)
        self._write_text("抓取中：已把 plugin.json 指向本机转发端口，等待客户端连上来。\n"
                         "抓到后会立即还原 plugin.json，并把结果写在这里。")

        def work():
            return VPOL.capture(seconds=secs, base=base, restart=restart)

        def done(result):
            lines = list(result.get("steps") or [])
            if result.get("ok"):
                summary = result.get("summary") or {}
                lines.append("")
                lines.append("抓到 %d 字节 / %d 个连接：%s" % (
                    result.get("bytes", 0), result.get("connections", 0),
                    summary.get("hint", "")))
                zmq = summary.get("zmq") or {}
                lines.append("ZMTP 帧：%d 个（%s）" % (len(zmq.get("frames") or []),
                                                       "完整" if zmq.get("complete")
                                                       else "结构未走完"))
                for hit in summary.get("strategies") or []:
                    lines.append("策略段 @0x%X：%d 条" % (hit["offset"], hit["count"]))
                    for record in hit["records"]:
                        lines.append("    #%d 还原方式=%s（%d） 日期=%d" % (
                            record["index"], record["mode"], record["type"],
                            record["date"]))
                lines.append("文件：%s" % result.get("file"))
                self.holder.log("抓包完成：%s" % result.get("file"), "ok")
            else:
                lines.append("")
                lines.append("失败：%s" % result.get("error"))
                self.holder.log("抓包失败：%s" % result.get("error"), "err")
            self._write_text("\n".join(lines))
            self.refresh_captures()
            self.refresh(self.holder.base())

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.holder.log("抓包异常：%s" % exc, "err"))
        return True

    def parse_selected(self):
        """解析已选中（或最新）的抓包文件。"""
        selection = self.lst.curselection()
        if not selection:
            if not self._captures:
                self.holder.log("没有抓包文件", "warn")
                return None
            path = self._captures[0]
        else:
            path = self._captures[selection[0]]
        summary, err = VPOL.summarize_file(path)
        if summary is None:
            self.holder.log("解析失败：%s" % err, "err")
            return None
        lines = ["文件：%s（%d 字节）" % (os.path.basename(path), summary["size"]),
                 "结论：%s" % summary["hint"], ""]
        for hit in summary.get("strategies") or []:
            lines.append("策略段 @0x%X：%d 条" % (hit["offset"], hit["count"]))
            for record in hit["records"]:
                lines.append("    #%d 还原方式=%s 日期=%d 头部=%s" % (
                    record["index"], record["mode"], record["date"], record["head"]))
        self._write_text("\n".join(lines))
        self.holder.log("已解析 %s" % os.path.basename(path))
        return summary

    def restore_config(self):
        """从 .voi-bak 还原 plugin.json。"""
        ok, msg = VPOL.restore_server_addr(self.holder.base())
        self.holder.log(("plugin.json 已还原：%s" if ok else "还原失败：%s") % msg,
                        "ok" if ok else "err")
        self.refresh(self.holder.base())
        return ok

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
    def _open(self, folder, label):
        if not folder or not os.path.isdir(folder):
            self.holder.log("%s 不存在：%s" % (label, folder or "（空）"), "warn")
            return ""
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:                      # noqa: BLE001
            self.holder.log("打开 %s 失败：%s" % (label, exc), "warn")
        return folder

    def open_captures(self):
        folder = VPOL.captures_dir()
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as exc:
            self.holder.log("建目录失败：%s" % exc, "err")
            return folder
        return self._open(folder, "抓包目录")

    def open_plugins(self):
        from oseasy_toolkit.platform.win import voi_ctl
        return self._open(voi_ctl.plugin_dir(self.holder.base()), "插件目录")

    def shutdown(self):
        pass


__all__ = ["PolicyPage", "SITE_COLUMNS", "STATE_TEXT"]
