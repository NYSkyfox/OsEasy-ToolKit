# -*- coding: utf-8 -*-
"""「OsEasy 配置 ▸ 服务」子页：MMPC 服务与进程控制。

这些不是 core.conf 的键，而是「让配置生效」的运行时动作，所以单独一个子页、单独一个文件：
  * 本机角色（TeaSide.ini Flag）与 Limit 只在 **MMPC 服务启动时**被读一次 → 要重启服务；
  * 结束学生端进程只对 core.conf 那些「进程启动时读」的键有效，且会被 MMPC 守护重拉。

注意命名：本文件是 GUI 子页；服务控制的底层逻辑在 features/oseasy_config/service.py
（`sc query/stop/start` 与状态解析），这里只做界面与二次确认。
"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox, ttk

from oseasy_toolkit.features.oseasy_config import apply as APPLY
from oseasy_toolkit.features.oseasy_config import service as mmpc_svc
from oseasy_toolkit.features.patch import procwatch

#: 官方保存后会结束这些进程让学生端重载配置（见逆向报告 §3）；这里做成显式按钮
STUDENT_PROCS = (
    "FileTransferClient.exe", "DeviceControl_x64.exe", "DeviceControl_x86.exe",
    "MultiClient.exe", "MacRender.exe", "AudioRender.exe", "AudioRecordSender.exe",
    "AudioPlayRender.exe", "MultiRender.exe", "ScreenSender.exe", "SharedDesktop.exe",
    "student.exe", "StudentScreenHelper.exe", "ScreenRender.exe", "OePainter.exe",
    "Barrage.exe",
)


class ServicePage(ttk.Frame):
    """MMPC 服务状态/重启 + 结束学生端进程 + 本机角色。"""

    def __init__(self, parent, app, v_dir, log):
        ttk.Frame.__init__(self, parent, padding=8)
        self.app = app
        self.v_dir = v_dir
        self.log = log
        self._build()

    def _build(self):
        self.columnconfigure(0, weight=1)

        info = ttk.LabelFrame(self, text="MMPC 服务", padding=8)
        info.grid(row=0, column=0, sticky="we")
        info.columnconfigure(0, weight=1)
        self.lbl_svc = ttk.Label(info, text="服务状态：-", foreground="#666666")
        self.lbl_svc.grid(row=0, column=0, sticky="w")
        bar = ttk.Frame(info)
        bar.grid(row=1, column=0, sticky="we", pady=(8, 0))
        self.btn_svc = ttk.Button(bar, text="重启 MMPC 服务", command=self._restart_service)
        self.btn_svc.pack(side="left")
        self.btn_kill = ttk.Button(bar, text="结束学生端进程", command=self._kill_student)
        self.btn_kill.pack(side="left", padx=(8, 0))
        if sys.platform != "win32":
            # 服务控制与 taskkill 都只在 Windows 上有意义；在开发机（Linux）上置灰免得误导
            self.btn_svc.config(state="disabled")
            self.btn_kill.config(state="disabled")

        role = ttk.LabelFrame(self, text="本机角色", padding=8)
        role.grid(row=1, column=0, sticky="we", pady=(8, 0))
        role.columnconfigure(0, weight=1)
        self.lbl_role = ttk.Label(role, text="当前标记：-", foreground="#666666")
        self.lbl_role.grid(row=0, column=0, sticky="w")
        ttk.Label(role, foreground="#888888", justify="left", wraplength=900, text=(
            "角色写在 <安装目录>/TeaSide.ini 的 [TeaSide] Flag：1 = 教师端，其余 = 学生端。"
            "MMPC 只在服务启动时读它一次，所以改完必须重启服务，结束进程不会让角色改变。"
        )).grid(row=1, column=0, sticky="w", pady=(6, 0))

        why = ttk.LabelFrame(self, text="为什么这样才生效", padding=8)
        why.grid(row=2, column=0, sticky="we", pady=(8, 0))
        why.columnconfigure(0, weight=1)
        ttk.Label(why, foreground="#888888", justify="left", wraplength=1100, text=(
            "core.conf 的 11 个键由学生端各进程在自身启动时读取 → 「结束学生端进程」对它们有效；"
            "而本机角色与 Limit 只在 MMPC 服务启动时被读一次 → 必须「重启 MMPC 服务」。"
            "另外这些进程由 MMPC 守护，强行结束后可能被立刻重新拉起，所以优先用重启服务。"
            "两个操作都需要管理员权限，且会中断正在进行的课堂。"
        )).grid(row=0, column=0, sticky="w")

    # ---- 刷新 ----------------------------------------------------------
    def refresh(self):
        """重读 TeaSide.ini 与 `sc query MMPC`（目录变化、服务重启后都要刷）。"""
        flag, _src = APPLY.read_teaside(self.v_dir.get())
        role = "教师端" if flag == 1 else "学生端"
        self.lbl_role.config(text="当前标记：%s（Flag=%d）" % (role, flag))
        code, note = mmpc_svc.status()
        bad = (sys.platform == "win32" and code is None)
        self.lbl_svc.config(text="服务状态：%s" % note,
                            foreground="#b00020" if bad else "#666666")

    # ---- 动作 ----------------------------------------------------------
    def _kill_student(self):
        if not messagebox.askyesno(
                "结束学生端进程",
                "按名结束 16 个学生端进程（不含 MMPC 服务）。\n\n"
                "两个限制请先知道：\n"
                "1) 这些进程由 MMPC 守护，可能被立刻重新拉起；\n"
                "2) 本机角色（TeaSide.ini Flag）与 Limit 要重启 MMPC 服务才重读。\n\n"
                "要让改动彻底生效，请改用「重启 MMPC 服务」。\n"
                "学生机正在上课时请勿操作。继续？", parent=self.winfo_toplevel()):
            return
        done = 0
        for name in STUDENT_PROCS:
            ok, msg = procwatch.kill(name, log=None)
            if ok:
                done += 1
                self.log.log("已结束 %s" % name, "done")
            elif "not found" not in msg.lower() and "找不到" not in msg:
                self.log.log("%s: %s" % (name, msg), "warn")
        self.log.log("结束进程完成：%d 个" % done, "done" if done else "warn")

    def _restart_service(self):
        """sc stop MMPC → 等停止 → sc start MMPC。

        这是让 TeaSide.ini 角色与 core.conf 里服务启动期读取的键生效的唯一正确方式：
        服务停止会带走它凭据下运行的子进程，所以比逐个 taskkill 更彻底、也更危险。
        """
        if not messagebox.askyesno(
                "重启 MMPC 服务",
                "将执行 sc stop MMPC → sc start MMPC。\n\n"
                "这是让本机角色（TeaSide.ini）与 core.conf 生效的正确方式。\n"
                "服务停止会中断课堂，并带走 MultiClient / DeviceControl 等子进程。\n\n"
                "需要管理员权限。继续？", parent=self.winfo_toplevel()):
            return
        ok, note = mmpc_svc.restart()
        self.log.log(note, "done" if ok else "err")
        self.refresh()


__all__ = ["ServicePage", "STUDENT_PROCS"]
