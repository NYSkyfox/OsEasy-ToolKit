# -*- coding: utf-8 -*-
"""「OsEasy 配置」页：改学生端配置（对齐官方配置工具）。

两个子页：
  * **配置** —— core.conf 的 11 个键 + 学生端密码；
  * **服务** —— MMPC 服务状态与重启、结束学生端进程（这些不是配置，是运行时动作）。

为什么单独一页：这些操作改的都是**配置**（core.conf 的键值），不是程序字节；补丁页负责
「改 exe/dll 的写入点」。学生端密码本来就是 core.conf 的一个字段，因此从补丁页搬来。

照官方工具的逻辑：11 个键 → 按键 ASCII 升序 → 重算 /MD5/ → 原子写回；
但不复刻它的危险副作用（静默装 KB 补丁、无条件杀进程、Limit 装组件），
杀进程与重启服务都做成需要用户点的按钮。
"""
from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel, labeled_entry
from oseasy_toolkit.app.gui.pages.oseasy_config.form import ConfigForm
from oseasy_toolkit.app.gui.pages.oseasy_config.network import NetworkSection
from oseasy_toolkit.app.gui.pages.oseasy_config.password import PasswordSection
from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.oseasy_config import apply as APPLY
from oseasy_toolkit.features.oseasy_config import schema, service as SERVICE
from oseasy_toolkit.features.oseasy_config.conf import CoreConf
from oseasy_toolkit.features.patch import procwatch

#: 官方保存后会结束这些进程让学生端重载配置（见逆向报告 §3）；这里做成显式按钮
STUDENT_PROCS = (
    "FileTransferClient.exe", "DeviceControl_x64.exe", "DeviceControl_x86.exe",
    "MultiClient.exe", "MacRender.exe", "AudioRender.exe", "AudioRecordSender.exe",
    "AudioPlayRender.exe", "MultiRender.exe", "ScreenSender.exe", "SharedDesktop.exe",
    "student.exe", "StudentScreenHelper.exe", "ScreenRender.exe", "OePainter.exe",
    "Barrage.exe",
)


class OsConfigTab(ttk.Frame):
    """安装目录 + 子页（配置 / 服务）+ 共用日志。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self._closing = False
        self.conf = None
        self.forms = []
        self._reload_id = None      # 目录输入防抖定时器
        self._build()

    def _build(self):
        self._build_dir()
        self._build_log()          # 先建日志：两个子页的操作结果都写进去
        self._build_pages()
        self.rowconfigure(1, weight=4)
        self.rowconfigure(2, weight=2)
        self.columnconfigure(0, weight=1)
        self.reload(silent=True)   # 首次装配还没选目录，读不到不报错

    # ---- 安装目录（两个子页共用） ---------------------------------------
    def _build_dir(self):
        top = ttk.LabelFrame(self, text="安装目录", padding=4)
        top.grid(row=0, column=0, sticky="we")
        self.v_dir = tk.StringVar(value=self._guess_dir())
        labeled_entry(top, "目录", self.v_dir, width=54, row=0)
        ttk.Button(top, text="浏览…", command=self._browse).grid(row=0, column=2, padx=4)
        ttk.Button(top, text="打开", command=self._open_dir).grid(row=0, column=3)
        ttk.Button(top, text="读取", command=self.reload).grid(row=0, column=4, padx=4)
        self.lbl_state = ttk.Label(top, text="", foreground="#666666")
        self.lbl_state.grid(row=0, column=5, sticky="w", padx=(12, 0))
        self.v_dir.trace_add("write", lambda *_a: self._on_dir_changed())

    def _guess_dir(self):
        found = OSPATHS.existing_install_dir()
        if found:
            return found
        if os.name == "nt":
            return OSPATHS.default_install_dir()
        return os.getcwd()

    def _browse(self):
        d = filedialog.askdirectory()
        if d:
            self.v_dir.set(d)
            self.reload()

    def _open_dir(self):
        d = self.v_dir.get()
        if not os.path.isdir(d):
            self.log.log("目录不存在: %s" % d, "err")
            return
        try:
            if os.name == "nt":
                os.startfile(d)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", d])
        except Exception as exc:
            self.log.log("打开目录失败: %s" % exc, "warn")

    def _on_dir_changed(self):
        """目录文字变化：防抖 400 ms 后自动读一次。

        防抖是必要的：StringVar 每敲一个字符就触发，直接 reload 会刷满日志；
        但完全不自动读又会让用户改完路径以为没生效。
        """
        if getattr(self, "password", None) is not None:
            self.password.sync_paths()
        if self._reload_id is not None:
            try:
                self.after_cancel(self._reload_id)
            except Exception:
                pass
        self._reload_id = self.after(400, self._debounced_reload)

    def _debounced_reload(self):
        self._reload_id = None
        if not self._closing:
            self.reload(silent=True)

    def _conf_path(self):
        return OSPATHS.core_conf_path(self.v_dir.get())

    # ---- 子页 ----------------------------------------------------------
    def _build_pages(self):
        self.nb = ttk.Notebook(self)
        self.nb.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.page_conf = ttk.Frame(self.nb, padding=4)
        self.page_svc = ttk.Frame(self.nb, padding=8)
        self.nb.add(self.page_conf, text="配置")
        self.nb.add(self.page_svc, text="服务")
        self._build_conf_page()
        self._build_svc_page()

    # ---- 子页：配置 ----------------------------------------------------
    def _build_conf_page(self):
        page = self.page_conf
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)

        bar = ttk.Frame(page)
        bar.grid(row=0, column=0, sticky="we")
        ttk.Label(bar, text="按键顺序与官方向导一致；只有点「保存」才写盘。",
                  foreground="#666666").pack(side="left")
        self.btn_save = ttk.Button(bar, text="保存（重算 /MD5/）", command=self.save)
        self.btn_save.pack(side="right", padx=6)
        # 官方保存后一定写 TeaSide.ini 的 Flag=0（标记本机为学生端）；给个可关的勾选
        self.v_teaside = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="写 TeaSide.ini", variable=self.v_teaside).pack(
            side="right", padx=(0, 6))

        box = ttk.Frame(page)
        box.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        box.columnconfigure(0, weight=1)
        row = 0
        # 网络：自动检测 / 手动设置 是互斥单选，官方只写被选中那一半 → 不能平铺成表单
        net = ttk.LabelFrame(box, text="网络", padding=4)
        net.grid(row=row, column=0, sticky="we", pady=(0, 4))
        self.network = NetworkSection(net, self.log)
        self.network.pack(fill="x")
        row += 1
        for name, fields in schema.groups():
            frame = ttk.LabelFrame(box, text=name, padding=4)
            frame.grid(row=row, column=0, sticky="we", pady=(0, 4))
            form = ConfigForm(frame, fields, columns=2)
            form.pack(fill="x")
            self.forms.append(form)
            row += 1
        self.lbl_md5 = ttk.Label(box, text="", foreground="#666666")
        self.lbl_md5.grid(row=row, column=0, sticky="w", pady=(2, 0))
        # ChannelSwith=1 时官方会在频道项旁提示「设置将不生效」；模仿它，免得用户白改
        self.lbl_warn = ttk.Label(box, text="", foreground="#b06f00")
        self.lbl_warn.grid(row=row + 1, column=0, sticky="w")

        self.password = PasswordSection(page, self.log, self.v_dir)
        self.password.grid(row=2, column=0, sticky="we", pady=(6, 0))

    # ---- 子页：服务 ----------------------------------------------------
    def _build_svc_page(self):
        """MMPC 服务与进程控制。

        这些不是 core.conf 的键，而是「让配置生效」的运行时动作：角色（TeaSide.ini Flag）
        与 Limit 只在 MMPC 服务启动时被读一次，所以重启服务才是正确做法。
        """
        page = self.page_svc
        page.columnconfigure(0, weight=1)

        info = ttk.LabelFrame(page, text="MMPC 服务", padding=8)
        info.grid(row=0, column=0, sticky="we")
        info.columnconfigure(0, weight=1)
        self.lbl_svc = ttk.Label(info, text="MMPC 服务：-", foreground="#666666")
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

        role = ttk.LabelFrame(page, text="本机角色", padding=8)
        role.grid(row=1, column=0, sticky="we", pady=(8, 0))
        role.columnconfigure(0, weight=1)
        self.lbl_role = ttk.Label(role, text="本机角色：-", foreground="#666666")
        self.lbl_role.grid(row=0, column=0, sticky="w")
        ttk.Label(role, foreground="#888888", justify="left", wraplength=900, text=(
            "角色写在 <安装目录>/TeaSide.ini 的 [TeaSide] Flag：1 = 教师端，其余 = 学生端。"
            "MMPC 只在服务启动时读它一次，所以改完必须重启服务，结束进程不会让角色改变。"
        )).grid(row=1, column=0, sticky="w", pady=(6, 0))

        why = ttk.LabelFrame(page, text="为什么这样才生效", padding=8)
        why.grid(row=2, column=0, sticky="we", pady=(8, 0))
        why.columnconfigure(0, weight=1)
        ttk.Label(why, foreground="#888888", justify="left", wraplength=1100, text=(
            "core.conf 的 11 个键由学生端各进程在自身启动时读取 → 「结束学生端进程」对它们有效；"
            "而本机角色与 Limit 只在 MMPC 服务启动时被读一次 → 必须「重启 MMPC 服务」。"
            "另外这些进程由 MMPC 守护，强行结束后可能被立刻重新拉起，所以优先用重启服务。"
            "两个操作都需要管理员权限，且会中断正在进行的课堂。"
        )).grid(row=0, column=0, sticky="w")

    def _field_values(self):
        out = {}
        for form in self.forms:
            out.update(form.values())
        out.update(self.network.values())
        return out

    def reload(self, silent=False):
        """从磁盘读一遍配置填进控件（读不到就提示，不抛）。

        silent=True 用于首次装配：那时用户还没选目录，报错只会吓人。
        """
        path = self._conf_path()
        try:
            self.conf = CoreConf.load(path)
        except Exception as exc:
            self.conf = None
            self.lbl_state.config(text="未找到 core.conf", foreground="#b00020")
            if not silent and getattr(self, "log", None) is not None:
                self.log.log("读取失败: %s（%s）" % (exc, path), "err")
            self._refresh_side()          # 服务状态与 core.conf 无关，仍应显示
            return
        for form in self.forms:
            form.load(self.conf)
        self.network.load(self.conf)
        sig = self.conf.signature() or "-"
        self.lbl_md5.config(text="/MD5/ = %s    LogLevel = %s    ChannelSwith = %s"
                            % (sig, self.conf.get("LogLevel", "-"),
                               self.conf.get("ChannelSwith", "-")))
        self.lbl_state.config(
            text="%d 个键，其中 %d 个可改" % (len(self.conf.keys()), len(schema.FIELDS)),
            foreground="#666666")
        sw = (self.conf.get("ChannelSwith") or "").strip()
        self.lbl_warn.config(
            text=("提示：频道在当前环境，设置将不生效（/ChannelSwith/=%s）" % sw
                  if sw == "1" else ""))
        self.password.load(silent=True)   # 密码随配置一起自动读，不再需要按钮
        self._refresh_side()
        self.log.log("已读取 %s" % path, "info")

    def _refresh_side(self):
        """刷新「MMPC 服务状态」与「本机角色」（读文件 + sc query）。"""
        if getattr(self, "lbl_role", None) is None:
            return
        flag, _src = APPLY.read_teaside(self.v_dir.get())
        role = "教师端" if flag == 1 else "学生端"
        self.lbl_role.config(text="当前标记：%s（Flag=%d）" % (role, flag))
        code, note = SERVICE.status()
        bad = (sys.platform == "win32" and code is None)
        self.lbl_svc.config(text="服务状态：%s" % note,
                            foreground="#b00020" if bad else "#666666")

    # ---- 保存 ---------------------------------------------------------
    def save(self):
        if self.conf is None:
            self.log.log("没有可写的 core.conf，先点「读取」", "err")
            return
        vals = self._field_values()
        changes, errors = APPLY.apply_values(self.conf, vals, sort_keys=True)
        for form in self.forms:
            form.mark(errors)
        self.network.mark(errors)
        if errors:
            for _key, msg in errors:
                self.log.log("校验失败: %s" % msg, "err")
            return
        if not changes:
            self.log.log("没有改动，未写盘", "info")
            return
        wrote_teaside = False
        try:
            note = ""
            sig = self.conf.save(self._conf_path(), resign=True, backup=True)
            if self.v_teaside.get():
                try:
                    _wrote, note = APPLY.write_teaside(os.path.dirname(
                        os.path.abspath(self._conf_path())))
                    wrote_teaside = bool(_wrote)
                except Exception as exc:      # noqa: BLE001 - 只影响标记文件
                    note = "TeaSide.ini 写入失败: %s" % exc
        except Exception as exc:
            self.log.log("写入失败: %s" % exc, "err")
            return
        for key, val in changes:
            self.log.log("已写 %s = %s" % (key, val), "done")
        self.log.log("已重算 /MD5/ = %s（备份 core.conf.bak）" % sig, "done")
        if note:
            self.log.log(note, "info")
        if wrote_teaside:
            self.log.log("角色标记只在 MMPC 服务启动时读取一次：到「服务」子页重启服务才生效", "warn")
        self.reload()

    # ---- 服务动作 ------------------------------------------------------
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
        ok, note = SERVICE.restart()
        self.log.log(note, "done" if ok else "err")
        self._refresh_side()

    # ---- 日志 ----------------------------------------------------------
    def _build_log(self):
        logf = ttk.LabelFrame(self, text="日志", padding=4)
        logf.grid(row=2, column=0, sticky="nsew", pady=(4, 0))
        self.log = LogPanel(logf, height=7)
        self.log.pack(fill="both", expand=True)
        bar = ttk.Frame(logf)
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="清空", command=self.log.clear).pack(side="right")

    def shutdown(self):
        self._closing = True
        if self._reload_id is not None:
            try:
                self.after_cancel(self._reload_id)
            except Exception:
                pass
            self._reload_id = None


__all__ = ["OsConfigTab", "STUDENT_PROCS"]
