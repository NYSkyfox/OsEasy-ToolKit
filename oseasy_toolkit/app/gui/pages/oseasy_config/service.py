# -*- coding: utf-8 -*-
"""「OsEasy 配置 ▸ 服务」子页：MMPC 服务控制与进程控制（标准 ttk，跟随全局主题）。

服务状态由 features/oseasy_config/service.py 的 query() 检测：
  运行中 → 停止/重新启动/停止并删除可点，启动与创建置灰；
  已停止 → 启动/重新启动/停止并删除可点，停止与创建置灰；
  不存在 → 仅「创建服务」可点（在安装目录内查找 MMPC.exe 后 sc create）；
  非 Windows / 检测失败 → 全部置灰，避免误操作。
"""
from __future__ import annotations

import queue
import sys
import threading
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
    """MMPC 服务状态/创建/启停/重启/删除 + 结束学生端进程 + 本机角色。"""

    def __init__(self, parent, app, v_dir, log):
        ttk.Frame.__init__(self, parent, padding=8)
        self.app = app
        self.v_dir = v_dir
        self.log = log
        self._state = "unknown"
        self._busy = False
        self._closing = False
        self._queue = queue.Queue()
        self._build()

    def _build(self):
        self.columnconfigure(0, weight=1)

        info = ttk.LabelFrame(self, text="MMPC 服务", padding=8)
        info.grid(row=0, column=0, sticky="we")
        info.columnconfigure(1, weight=1)
        ttk.Label(info, text="服务状态").grid(row=0, column=0, sticky="w",
                                              padx=(0, 10), pady=(4, 3))
        self.lbl_svc = ttk.Label(info, text="-", foreground="#666666")
        self.lbl_svc.grid(row=0, column=1, sticky="w", pady=(4, 3))
        self.lbl_exe = ttk.Label(info, text="MMPC.exe：-", foreground="#666666")
        self.lbl_exe.grid(row=1, column=0, columnspan=2, sticky="w", pady=2)
        self.lbl_hint = ttk.Label(info, text="", foreground="#666666",
                                  justify="left")
        self.lbl_hint.grid(row=2, column=0, columnspan=2, sticky="w", pady=2)
        self.lbl_msg = ttk.Label(info, text="等待操作", foreground="#666666",
                                 justify="left")
        self.lbl_msg.grid(row=3, column=0, columnspan=2, sticky="w", pady=2)
        bar = ttk.Frame(info)
        bar.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 4))
        self.btn_start = ttk.Button(bar, text="启动", command=self._start_service)
        self.btn_stop = ttk.Button(bar, text="停止", command=self._stop_service)
        self.btn_restart = ttk.Button(bar, text="重新启动", command=self._restart_service)
        self.btn_delete = ttk.Button(bar, text="停止并删除", command=self._delete_service)
        self.btn_create = ttk.Button(bar, text="创建服务", command=self._create_service)
        self.btn_refresh = ttk.Button(bar, text="刷新状态", command=self.refresh)
        for btn in (self.btn_start, self.btn_stop, self.btn_restart,
                    self.btn_delete, self.btn_create, self.btn_refresh):
            btn.pack(side="left", padx=(0, 6))
        self._set_buttons({})

        role = ttk.LabelFrame(self, text="本机角色", padding=8)
        role.grid(row=1, column=0, sticky="we", pady=(8, 0))
        role.columnconfigure(0, weight=1)
        self.lbl_role = ttk.Label(role, text="当前标记：-")
        self.lbl_role.grid(row=0, column=0, sticky="w", pady=(0, 4))
        ttk.Label(role, foreground="#666666", justify="left", wraplength=900, text=(
            "角色写在 <安装目录>/TeaSide.ini 的 [TeaSide] Flag：1 = 教师端，其余 = 学生端。"
            "MMPC 只在服务启动时读它一次，所以改完必须重新启动服务，结束进程不会让角色改变。"
        )).grid(row=1, column=0, sticky="w")

        proc = ttk.LabelFrame(self, text="进程控制", padding=8)
        proc.grid(row=2, column=0, sticky="we", pady=(8, 0))
        self.btn_kill = ttk.Button(proc, text="结束学生端进程", command=self._kill_student)
        self.btn_kill.pack(side="left", padx=(0, 8))
        ttk.Label(proc, foreground="#666666", justify="left", wraplength=900, text=(
            "按名结束 16 个学生端进程（不含 MMPC 服务）。这些进程由 MMPC 守护，"
            "可能被立刻重新拉起；core.conf 的键在进程启动时读取，所以结束进程对它们有效。"
        )).pack(side="left", fill="x", expand=True)
        if sys.platform != "win32":
            self.btn_kill.configure(state="disabled")

        why = ttk.LabelFrame(self, text="为什么这样才生效", padding=8)
        why.grid(row=3, column=0, sticky="we", pady=(8, 0))
        why.columnconfigure(0, weight=1)
        ttk.Label(why, foreground="#666666", justify="left", wraplength=1100, text=(
            "core.conf 的 11 个键由学生端各进程在自身启动时读取 → 「结束学生端进程」对它们有效；"
            "而本机角色与 Limit 只在 MMPC 服务启动时被读一次 → 必须「重新启动」。"
            "服务停止会带走 MultiClient / DeviceControl 等子进程；创建、启停与删除都需要管理员权限，"
            "且停止/重启会中断正在进行的课堂。"
        )).grid(row=0, column=0, sticky="w", pady=(0, 4))

    # ---- 刷新 ----------------------------------------------------------
    def refresh(self, info=None):
        """重读 TeaSide.ini 与 MMPC 服务状态；按状态点亮/置灰控制按钮。"""
        flag, _src = APPLY.read_teaside(self.v_dir.get())
        role = "教师端" if flag == 1 else "学生端"
        self.lbl_role.config(text="当前标记：%s（Flag=%d）" % (role, flag))
        if info is None:
            info = mmpc_svc.query()
        state = info.get("state", "unknown")
        self._state = state
        if state == "running":
            text, color = "运行中", "#1e8e46"
        elif state == "stopped":
            text, color = "已停止", "#b7791f"
        elif state == "absent":
            text, color = "不存在（未创建）", "#666666"
        elif state == "unsupported":
            text, color = "仅支持 Windows", "#666666"
        elif state in ("start_pending", "stop_pending"):
            text, color = (info.get("text") or state), "#2562a8"
        else:
            text = "检测失败（%s）" % (info.get("text") or "未知")
            color = "#b00020"
        self.lbl_svc.config(text=text, foreground=color)
        exe = mmpc_svc.find_mmpc_exe(self.v_dir.get())
        if exe:
            self.lbl_exe.config(text="MMPC.exe：已在安装目录内找到", foreground="#1e8e46")
        else:
            self.lbl_exe.config(text="MMPC.exe：安装目录内未找到", foreground="#b7791f")
        hints = {
            "running": "服务正在运行：可停止、重新启动，或停止并删除。",
            "stopped": "服务已停止：可启动或重新启动；如不再使用可停止并删除。",
            "absent": "服务不存在：点「创建服务」在安装目录查找 MMPC.exe 并注册服务。",
            "unsupported": "MMPC 服务控制仅在 Windows 目标机可用。",
            "unknown": "无法确认服务状态：请检查管理员权限或 sc 输出。",
            "start_pending": "服务正在启动，请稍后刷新状态。",
            "stop_pending": "服务正在停止，请稍后刷新状态。",
        }
        self.lbl_hint.config(text=hints.get(state, ""))
        if self._busy:
            self._set_buttons({})
        else:
            self._set_buttons(mmpc_svc.action_states(state))
            self.btn_refresh.configure(state="normal")
            self.btn_kill.configure(
                state="normal" if sys.platform == "win32" else "disabled")

    def _set_buttons(self, states):
        mapping = {"start": self.btn_start, "stop": self.btn_stop,
                   "restart": self.btn_restart, "delete": self.btn_delete,
                   "create": self.btn_create}
        for key, btn in mapping.items():
            btn.configure(state="normal" if states.get(key) else "disabled")
        if self._busy:
            self.btn_refresh.configure(state="disabled")
            self.btn_kill.configure(state="disabled")

    # ---- 动作 ----------------------------------------------------------
    def _run_action(self, title, func, confirm=None):
        if self._busy:
            return False
        if confirm:
            parent = self.winfo_toplevel()
            if not messagebox.askyesno(title, confirm, parent=parent):
                return False
        self._busy = True
        self._set_buttons({})
        self.lbl_msg.config(text="%s：正在执行…" % title, foreground="#2562a8")

        def worker():
            try:
                ok, msg = func()
            except Exception as exc:                 # noqa: BLE001 - 后台失败要回界面
                ok, msg = False, "%s 异常：%s" % (title, exc)
            self._queue.put((title, bool(ok), str(msg)))

        threading.Thread(target=worker, daemon=True).start()
        self.after(80, self._poll_action)
        return True

    def _poll_action(self):
        if self._closing:
            return
        try:
            title, ok, msg = self._queue.get_nowait()
        except queue.Empty:
            if self._busy:
                self.after(80, self._poll_action)
            return
        self._busy = False
        self.log.log(msg, "done" if ok else "err")
        self.lbl_msg.config(text="%s：%s" % (title, msg),
                            foreground="#1e8e46" if ok else "#b00020")
        self.refresh()

    def _start_service(self):
        return self._run_action("启动 MMPC 服务", mmpc_svc.start)

    def _stop_service(self):
        return self._run_action(
            "停止 MMPC 服务", mmpc_svc.stop,
            "将执行 sc stop MMPC。\n\n"
            "服务停止会中断正在进行的课堂，并带走 MultiClient / DeviceControl 等子进程。\n\n"
            "需要管理员权限。继续？")

    def _restart_service(self):
        """sc stop MMPC → 等停止 → sc start MMPC。"""
        return self._run_action(
            "重新启动 MMPC 服务", mmpc_svc.restart,
            "将执行 sc stop MMPC → sc start MMPC。\n\n"
            "这是让本机角色（TeaSide.ini）与 core.conf 生效的正确方式。\n"
            "服务停止会中断课堂，并带走 MultiClient / DeviceControl 等子进程。\n\n"
            "需要管理员权限。继续？")

    def _delete_service(self):
        return self._run_action(
            "停止并删除 MMPC 服务", mmpc_svc.delete,
            "将先停止 MMPC 服务，再执行 sc delete MMPC。\n\n"
            "删除后服务不再自动启动，相关子进程会被结束；之后可用「创建服务」重新注册。\n\n"
            "需要管理员权限。继续？")

    def _create_service(self):
        exe = mmpc_svc.find_mmpc_exe(self.v_dir.get())
        if not exe:
            msg = "安装目录内未找到 MMPC.exe：%s" % (
                str(self.v_dir.get() or "").strip() or "（未填写）")
            self.log.log(msg, "err")
            self.lbl_msg.config(text=msg, foreground="#b00020")
            return False
        confirm = ("将在本机创建 MMPC 服务：\n\n"
                   "binpath= %s\nstart= auto\n\n"
                   "复用的是顶部「安装目录」（学生端安装路径）。\n"
                   "需要管理员权限。继续？" % exe)
        return self._run_action("创建 MMPC 服务",
                                lambda: mmpc_svc.create(self.v_dir.get()),
                                confirm)

    def _kill_student(self):
        if not messagebox.askyesno(
                "结束学生端进程",
                "按名结束 16 个学生端进程（不含 MMPC 服务）。\n\n"
                "两个限制请先知道：\n"
                "1) 这些进程由 MMPC 守护，可能被立刻重新拉起；\n"
                "2) 本机角色（TeaSide.ini Flag）与 Limit 要重启 MMPC 服务才重读。\n\n"
                "学生机正在上课时请勿操作。继续？",
                parent=self.winfo_toplevel()):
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

    def shutdown(self):
        self._closing = True


__all__ = ["ServicePage", "STUDENT_PROCS"]