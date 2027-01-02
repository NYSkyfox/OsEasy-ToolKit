# -*- coding: utf-8 -*-
"""「OsEasy 配置 ▸ 服务」子页：MMPC 服务/进程/角色（自绘主题）。"""
from __future__ import annotations

import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeButton
from oseasy_toolkit.app.gui.theme.panels import ScrollFrame, SectionCard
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


class ServicePage(tk.Frame):
    """MMPC 服务状态/创建/启停/重启/删除 + 结束学生端进程 + 本机角色。"""

    def __init__(self, parent, app, v_dir, log):
        tk.Frame.__init__(self, parent, bg=PAL.SURFACE)
        self.app = app
        self._family = font_family(self) or "TkDefaultFont"
        self.v_dir = v_dir
        self.log = log
        self._state = "unknown"
        self._busy = False
        self._closing = False
        self._queue = queue.Queue()
        self._build()

    def _card(self, title):
        card = SectionCard(self.scroll.inner, title, family=self._family)
        card.pack(fill="x", pady=(0, 6), padx=(0, 4))
        return card

    def _build(self):
        f = self._family
        self.scroll = ScrollFrame(self, bg=PAL.SURFACE)
        self.scroll.pack(fill="both", expand=True)

        info = self._card("MMPC 服务")
        body = info.body
        body.columnconfigure(1, weight=1)
        tk.Label(body, text="服务状态", bg=PAL.CARD, fg=PAL.MUTED,
                 font=(f, 8)).grid(row=0, column=0, sticky="w",
                                   padx=(10, 10), pady=(8, 3))
        self.lbl_svc = tk.Label(body, text="-", bg=PAL.CARD, fg=PAL.MUTED,
                                font=(f, 9, "bold"), anchor="w")
        self.lbl_svc.grid(row=0, column=1, sticky="w", pady=(8, 3))
        self.lbl_exe = tk.Label(body, text="MMPC.exe：-", bg=PAL.CARD,
                                fg=PAL.MUTED, font=(f, 8), anchor="w")
        self.lbl_exe.grid(row=1, column=0, columnspan=2, sticky="w",
                          padx=10, pady=2)
        self.lbl_hint = tk.Label(body, text="", bg=PAL.CARD, fg=PAL.MUTED,
                                 font=(f, 8), justify="left", anchor="w",
                                 wraplength=900)
        self.lbl_hint.grid(row=2, column=0, columnspan=2, sticky="w",
                           padx=10, pady=2)
        self.lbl_msg = tk.Label(body, text="等待操作", bg=PAL.CARD,
                                fg=PAL.MUTED, font=(f, 8), justify="left",
                                anchor="w", wraplength=900)
        self.lbl_msg.grid(row=3, column=0, columnspan=2, sticky="w",
                          padx=10, pady=2)
        bar = tk.Frame(body, bg=PAL.CARD)
        bar.grid(row=4, column=0, columnspan=2, sticky="w", padx=10,
                 pady=(8, 6))
        self.btn_start = ThemeButton(bar, "启动", self._start_service,
                                     variant="secondary", family=f, padx=8,
                                     pady=4, hint_key="启动")
        self.btn_stop = ThemeButton(bar, "停止", self._stop_service,
                                    variant="secondary", family=f, padx=8,
                                    pady=4, hint_key="停止")
        self.btn_restart = ThemeButton(bar, "重新启动", self._restart_service,
                                       variant="secondary", family=f, padx=8,
                                       pady=4, hint_key="重新启动")
        self.btn_delete = ThemeButton(bar, "停止并删除", self._delete_service,
                                      variant="secondary", family=f, padx=8,
                                      pady=4, hint_key="停止并删除")
        self.btn_create = ThemeButton(bar, "创建服务", self._create_service,
                                      variant="secondary", family=f, padx=8,
                                      pady=4, hint_key="创建服务")
        self.btn_refresh = ThemeButton(bar, "刷新状态", self.refresh,
                                       variant="secondary", family=f, padx=8,
                                       pady=4, hint_key="刷新状态")
        for btn in (self.btn_start, self.btn_stop, self.btn_restart,
                    self.btn_delete, self.btn_create, self.btn_refresh):
            btn.pack(side="left", padx=(0, 6))
        self._set_buttons({})

        role = self._card("本机角色")
        body = role.body
        body.columnconfigure(0, weight=1)
        self.lbl_role = tk.Label(body, text="当前标记：-", bg=PAL.CARD,
                                 fg=PAL.TEXT, font=(f, 9), anchor="w")
        self.lbl_role.grid(row=0, column=0, sticky="w", padx=10,
                           pady=(8, 4))
        tk.Label(body, fg=PAL.MUTED, justify="left", wraplength=900,
                 bg=PAL.CARD, font=(f, 8), text=(
                     "角色写在 <安装目录>/TeaSide.ini 的 [TeaSide] Flag：1 = 教师端，其余 = 学生端。"
                     "MMPC 只在服务启动时读它一次，所以改完必须重新启动服务，结束进程不会让角色改变。"
                 )).grid(row=1, column=0, sticky="w", padx=10, pady=(0, 8))

        proc = self._card("进程控制")
        body = proc.body
        self.btn_kill = ThemeButton(
            body, "结束学生端进程", self._kill_student, variant="secondary",
            state="normal" if sys.platform == "win32" else "disabled",
            family=f, padx=10, pady=4, hint_key="结束学生端进程")
        self.btn_kill.pack(side="left", padx=10, pady=8)
        tk.Label(body, fg=PAL.MUTED, justify="left", wraplength=700,
                 bg=PAL.CARD, font=(f, 8), text=(
                     "按名结束 16 个学生端进程（不含 MMPC 服务）。这些进程由 MMPC 守护，"
                     "可能被立刻重新拉起；core.conf 的键在进程启动时读取，所以结束进程对它们有效。"
                 )).pack(side="left", fill="x", expand=True, padx=(0, 10),
                          pady=8)

        why = self._card("为什么这样才生效")
        body = why.body
        body.columnconfigure(0, weight=1)
        tk.Label(body, fg=PAL.MUTED, justify="left", wraplength=1100,
                 bg=PAL.CARD, font=(f, 8), text=(
                     "core.conf 的 11 个键由学生端各进程在自身启动时读取 → 「结束学生端进程」对它们有效；"
                     "而本机角色与 Limit 只在 MMPC 服务启动时被读一次 → 必须「重新启动」。"
                     "服务停止会带走 MultiClient / DeviceControl 等子进程；创建、启停与删除都需要管理员权限，"
                     "且停止/重启会中断正在进行的课堂。"
                 )).grid(row=0, column=0, sticky="w", padx=10, pady=8)

    # ---- 刷新 ----------------------------------------------------------
    def refresh(self, info=None):
        flag, _src = APPLY.read_teaside(self.v_dir.get())
        role = "教师端" if flag == 1 else "学生端"
        self.lbl_role.config(text="当前标记：%s（Flag=%d）" % (role, flag))
        if info is None:
            info = mmpc_svc.query()
        state = info.get("state", "unknown")
        self._state = state
        if state == "running":
            text, color = "运行中", PAL.ONLINE
        elif state == "stopped":
            text, color = "已停止", PAL.WARN
        elif state == "absent":
            text, color = "不存在（未创建）", PAL.MUTED
        elif state == "unsupported":
            text, color = "仅支持 Windows", PAL.MUTED
        elif state in ("start_pending", "stop_pending"):
            text, color = (info.get("text") or state), PAL.PRIMARY
        else:
            text = "检测失败（%s）" % (info.get("text") or "未知")
            color = PAL.DANGER
        self.lbl_svc.config(text=text, fg=color)
        exe = mmpc_svc.find_mmpc_exe(self.v_dir.get())
        if exe:
            self.lbl_exe.config(text="MMPC.exe：已在安装目录内找到", fg=PAL.ONLINE)
        else:
            self.lbl_exe.config(text="MMPC.exe：安装目录内未找到", fg=PAL.WARN)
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
        self.lbl_msg.config(text="%s：正在执行…" % title, fg=PAL.PRIMARY)

        def worker():
            try:
                ok, msg = func()
            except Exception as exc:                 # noqa: BLE001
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
                            fg=PAL.ONLINE if ok else PAL.DANGER)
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
            self.lbl_msg.config(text=msg, fg=PAL.DANGER)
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
