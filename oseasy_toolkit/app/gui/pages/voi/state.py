# -*- coding: utf-8 -*-
"""VOI「概览」子页：驱动/权限/OS 信息/逐盘还原方式，外加 dump 导出与退出编辑模式。

这一页是只读的（除「退出编辑模式」），因为改还原方式有风险，单独放在「还原模式」子页，
让人先看清当前值再动手。导出 dump 是排障的关键：拿到 0x87D6 原文才能离线核对偏移，
也是万一写坏时最快的对照物。
"""
from __future__ import annotations

import os
import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.domain import voi_os
from oseasy_toolkit.features.voi import logs
from oseasy_toolkit.features.voi import restore
from oseasy_toolkit.features.voi import state as VSTATE
from oseasy_toolkit.platform.win import voi_ctl

#: 概览里「键 - 值」的行，顺序即显示顺序
ROWS = (
    ("client", "客户端目录"),
    ("privilege", "当前权限"),
    ("device", "控制设备 \\\\.\\VOiKernel"),
    ("read", "OS 信息"),
    ("desktop", "桌面模式"),
    ("edit", "编辑模式"),
    ("addr", "服务端策略地址"),
    ("patch", "策略补丁"),
    ("logdir", "日志目录"),
)

#: 磁盘表列
DISK_COLUMNS = (("index", "盘", 46), ("mode", "还原方式", 150),
                ("type", "类型值", 70), ("date", "日期", 60),
                ("flag", "扩展标志", 80), ("offset", "类型偏移", 90))


class StatePage(ttk.Frame):
    """只读概览 + 导出 dump + 退出编辑模式。"""

    def __init__(self, parent, app, v_dir, holder):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.v_dir = v_dir
        self.holder = holder
        self._info = {}
        self._snapshot = {}
        self._labels = {}
        self._build()

    # ---- 装配 ----
    def _build(self):
        self.columnconfigure(0, weight=1)
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="we")
        ttk.Button(bar, text="刷新", command=lambda: self.holder.refresh()).pack(side="left")
        self.btn_dump = ttk.Button(bar, text="导出 OS 信息 dump",
                                   command=self.dump)
        self.btn_dump.pack(side="left", padx=(6, 0))
        self.btn_edit = ttk.Button(bar, text="退出编辑模式", command=self.cancel_edit)
        self.btn_edit.pack(side="left", padx=(6, 0))
        self.btn_restart = ttk.Button(bar, text="重启 VOI 客户端",
                                      command=lambda: self.holder.restart_client())
        self.btn_restart.pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="复制摘要", command=self.copy).pack(side="left", padx=(6, 0))
        self.lbl_time = ttk.Label(bar, text="尚未读取", foreground="#666666")
        self.lbl_time.pack(side="left", padx=(12, 0))

        info = ttk.LabelFrame(self, text="状态", padding=6)
        info.grid(row=1, column=0, sticky="we", pady=(6, 0))
        info.columnconfigure(1, weight=1)
        for row, (key, label) in enumerate(ROWS):
            ttk.Label(info, text=label, foreground="#666666").grid(
                row=row, column=0, sticky="w", pady=1)
            value = ttk.Label(info, text="-", justify="left", wraplength=760)
            value.grid(row=row, column=1, sticky="w", padx=(10, 0), pady=1)
            self._labels[key] = value

        disks = ttk.LabelFrame(self, text="磁盘记录（每条 0xC91 字节，末尾 9 字节扩展）",
                               padding=6)
        disks.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        disks.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.tree = ttk.Treeview(disks, columns=[one[0] for one in DISK_COLUMNS],
                                 show="headings", height=6)
        for key, title, width in DISK_COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(disks, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=0, column=1, sticky="ns")

    # ---- 取值 ----
    def load(self, base="", silent=False):
        """读一遍并回填。返回 (状态文字, 颜色)。"""
        snap = VSTATE.snapshot(base)
        self._snapshot = snap
        info = snap.get("info") or {}
        self._info = info
        device = snap.get("device") or {}
        flag = "可打开" if device.get("ok") else (device.get("msg") or "不可用")
        self._set("client", snap.get("base") or "未找到（点「浏览…」指定）")
        self._set("privilege", snap.get("privilege") or "-")
        self._set("device", flag)
        if info.get("ok"):
            self._set("read", "%d 字节，%d 条磁盘记录（%s）" % (
                voi_os.OS_SIZE, info.get("count", 0),
                info.get("computer") or info.get("name") or "无名称"))
        else:
            self._set("read", "读不到：%s" % (info.get("reason") or "驱动未就绪"))
        mode = info.get("desktop_mode", 0)
        self._set("desktop", {1: "普通桌面（1）", 2: "3V 桌面（2）"}.get(
            mode, "未知（%s）" % mode) if info.get("ok") else "-")
        self._set("edit", "是（此时状态窗优先显示编辑模式）" if info.get("edit_mode")
                  else ("否" if info.get("ok") else "-"))
        addr = (snap.get("policy") or {}).get("addr") or {}
        self._set("addr", ("%s:%s（%s）" % (addr.get("host"), addr.get("port"),
                            addr.get("raw"))) if addr.get("ok") else
                  (addr.get("error") or "未配置"))
        patch = snap.get("patch") or {}
        if patch.get("ok"):
            self._set("patch", "已打（6/6 站点为 NOP）")
        elif patch.get("unknown"):
            self._set("patch", "不可识别（%d 处字节与原版不符）" % patch.get("unknown"))
        elif patch.get("exists"):
            self._set("patch", "未打（6/6 站点为原文）")
        else:
            self._set("patch", "没有 ImageManageHelper.dll")
        folder = logs.log_dir(snap.get("base") or "")
        self._set("logdir", folder if folder and os.path.isdir(folder) else "未找到")
        self._fill_disks(info)
        self.btn_edit.configure(state="normal" if info.get("edit_mode") else "disabled")
        self.btn_dump.configure(state="normal" if info.get("ok") else "disabled")
        self.lbl_time.config(text="上次读取 %s" % time.strftime("%H:%M:%S"))
        if info.get("ok"):
            return "已读取：%s" % voi_os.describe(info), "#1e7b34"
        if not silent:
            return "读不到 OS 信息：%s" % (info.get("reason") or "驱动未就绪"), "#b26a00"
        return "未就绪", "#666666"

    def _set(self, key, text):
        label = self._labels.get(key)
        if label is not None:
            label.config(text=text)

    def _fill_disks(self, info):
        for item in self.tree.get_children():
            self.tree.delete(item)
        if not info.get("ok"):
            return
        for disk in info.get("disks") or []:
            self.tree.insert("", "end", values=(
                disk["index"], disk["text"], disk["type"], disk["date"],
                disk["flag"], "0x%X" % voi_os.type_offset(disk["index"])))

    # ---- 动作 ----
    def dump(self):
        """把当前 OS 信息原文存到 outputs/voi（不带抖动地整块落盘）。"""
        info = restore.read(self.holder.base())
        if not info["ok"]:
            self.holder.log("导出失败：%s" % info["error"], "err")
            return ""
        folder = restore.backup_dir()
        try:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "VoiOsInfo-dump-%s.bin" % time.strftime(
                "%Y%m%d-%H%M%S"))
            with open(path, "wb") as handle:
                handle.write(info["raw"])
        except OSError as exc:
            self.holder.log("导出失败：%s: %s" % (type(exc).__name__, exc), "err")
            return ""
        self.holder.log("已导出 %s（%d 字节）" % (path, len(info["raw"])), "ok")
        return path

    def cancel_edit(self):
        """退出编辑模式（走 VH_CancelCurOsEditMode，不写还原类型）。"""
        from oseasy_toolkit.app.gui.common import notice
        if not notice.ask_yes_no(self.app, "退出编辑模式",
                                 "当前处于编辑模式（写入不还原）。\n\n现在退出吗？"):
            return False
        base = self.holder.base()

        def work():
            return voi_ctl.cancel_edit_mode(base)

        def done(result):
            ok, err = result
            if ok:
                self.holder.log("已退出编辑模式", "ok")
            else:
                self.holder.log("退出编辑模式失败：%s" % err, "err")
            self.holder.refresh()

        self.holder.log("正在退出编辑模式…")
        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.holder.log("退出失败：%s" % exc, "err"))
        return True

    def copy(self):
        """把概览摘要复制到剪贴板（发给别人排障用）。"""
        info = self._info or {}
        lines = ["%s: %s" % (label, self._labels[key].cget("text"))
                 for key, label in ROWS]
        if info.get("ok"):
            lines.append("还原方式：%s" % voi_os.describe(info))
        text = "\n".join(lines)
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
        except tk.TclError:
            pass
        self.holder.log("摘要已复制到剪贴板")
        return text

    def shutdown(self):
        pass


__all__ = ["StatePage", "ROWS", "DISK_COLUMNS"]
