# -*- coding: utf-8 -*-
"""「挂载」页：把被控机挂成本机网络驱动器，三种方案由用户选。

页面只负责收集参数与展示结果，所有流程在 features/mount/service.py。
目标机下拉复用「远程控制」页的在线目标（与顶栏远端执行同一份列表）；
方案 2/3 使用所选目标对应的 Agent，方案 1 不需要。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.log_area import LogArea
from oseasy_toolkit.app.gui.pages.shared import online_views, view_label
from oseasy_toolkit.config import tooltips
from oseasy_toolkit.domain import netdrive
from oseasy_toolkit.features.mount.service import MountService
from oseasy_toolkit.platform.win import netuse, webclient

#: 1327（空口令不许网络登录）时问用户的那句话
BLANK_ASK = ("目标机拒绝了这次登录：系统错误 1327 —— 该账号没有口令，"
             "而 Windows 默认禁止空口令帐户做网络登录。\n\n"
             "Agent 在线，可以经它把目标机的「限制使用空密码的本地帐户只进行"
             "控制台登录」放开（LimitBlankPasswordUse=0），然后重试挂载。\n\n"
             "要现在解掉并重试吗？")


class MountTab(ttk.Frame):
    """挂载页：方案选择 + 参数 + 操作 + 日志。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.service = MountService(agent=None, on_log=self.log)
        self.v_method = tk.StringVar(value="admin_share")
        self.v_target = tk.StringVar(value="")
        self.v_target_pick = tk.StringVar(value="")
        self.v_target_drive = tk.StringVar(value=netdrive.DEFAULT_TARGET_DRIVE)
        self.v_drive = tk.StringVar(value="")
        self.v_user = tk.StringVar(value="Administrator")
        self.v_pass = tk.StringVar(value="")
        self.v_share_path = tk.StringVar(value=netdrive.DEFAULT_SHARE_PATH)
        self._last_target_drive = netdrive.DEFAULT_TARGET_DRIVE
        self._blank_fix_tried = False     # 1327 只自动处理一次，避免死循环
        self._target_map = {}
        self._target_labels = []
        self._targets_job = None
        self.v_readonly = tk.BooleanVar(value=True)
        self._build()
        self.v_target_drive.trace_add("write", self._target_drive_changed)
        self._refresh_drives()
        self._method_changed()
        self._refresh_targets()
        self._targets_job = self.after(1500, self._tick_targets)

    # ---- 装配 ----
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        pick = ttk.LabelFrame(self, text="选方案", padding=6)
        pick.grid(row=0, column=0, sticky="we")
        self._method_buttons = {}
        for index, one in enumerate(netdrive.METHODS):
            btn = ttk.Radiobutton(pick, text="%d. %s" % (index + 1, one["label"]),
                                  value=one["key"], variable=self.v_method,
                                  command=self._method_changed)
            btn.grid(row=0, column=index, sticky="w", padx=(0, 16))
            self._method_buttons[one["key"]] = btn
        self.lbl_desc = ttk.Label(pick, text="", foreground="#666666",
                                  justify="left", wraplength=980)
        self.lbl_desc.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

        form = ttk.LabelFrame(self, text="参数", padding=8)
        form.grid(row=1, column=0, sticky="we", pady=(6, 0))
        form.columnconfigure(1, weight=1)

        # 第一行：目标机（与顶栏远端执行同一份在线列表）+ 目标盘
        ttk.Label(form, text="目标机").grid(row=0, column=0, sticky="w")
        self.cb_target = ttk.Combobox(form, textvariable=self.v_target_pick,
                                      state="readonly", width=32)
        self.cb_target.grid(row=0, column=1, sticky="we", padx=(6, 16))
        self.cb_target.bind("<<ComboboxSelected>>",
                            lambda _e: self._target_picked())
        ttk.Label(form, text="目标盘").grid(row=0, column=2, sticky="e")
        self.cb_target_drive = ttk.Combobox(
            form, textvariable=self.v_target_drive, width=6, state="readonly",
            values=[one + ":" for one in netdrive.TARGET_DRIVE_LETTERS])
        self.cb_target_drive.grid(row=0, column=3, sticky="w", padx=(6, 0))

        # 第二行：本机盘符 + 打开 + 当前状态（状态靠右，不挤在参数中间）
        ttk.Label(form, text="本机盘符").grid(row=1, column=0, sticky="w",
                                             pady=(8, 0))
        row_drive = ttk.Frame(form)
        row_drive.grid(row=1, column=1, columnspan=3, sticky="we",
                       pady=(8, 0), padx=(6, 0))
        self.cb_drive = ttk.Combobox(row_drive, textvariable=self.v_drive,
                                     width=6, state="readonly")
        self.cb_drive.pack(side="left")
        ttk.Button(row_drive, text="刷新盘符", width=9,
                   command=self._refresh_drives).pack(side="left", padx=(6, 0))
        self.btn_open = ttk.Button(row_drive, text="打开", width=6,
                                   command=self.open_drive)
        self.btn_open.pack(side="left", padx=(10, 0))
        self.lbl_state = ttk.Label(row_drive, text="未挂载", foreground="#666666")
        self.lbl_state.pack(side="right")

        # 第三行：凭据与只读
        ttk.Label(form, text="账号").grid(row=2, column=0, sticky="w",
                                          pady=(8, 0))
        row_cred = ttk.Frame(form)
        row_cred.grid(row=2, column=1, columnspan=3, sticky="we",
                      pady=(8, 0), padx=(6, 0))
        self.e_user = ttk.Entry(row_cred, textvariable=self.v_user, width=18)
        self.e_user.pack(side="left")
        ttk.Label(row_cred, text="口令").pack(side="left", padx=(14, 4))
        self.e_pass = ttk.Entry(row_cred, textvariable=self.v_pass, width=18,
                                show="*")
        self.e_pass.pack(side="left")
        self.chk_ro = ttk.Checkbutton(row_cred, text="只读（WebDAV 拒绝写入）",
                                      variable=self.v_readonly)
        self.chk_ro.pack(side="left", padx=(14, 0))

        # 第四行：共享目录（标签按方案变化：不可改 / 子目录 / DAV 根）
        self.lbl_share = ttk.Label(form, text="共享目录")
        self.lbl_share.grid(row=3, column=0, sticky="w", pady=(8, 0))
        row_share = ttk.Frame(form)
        row_share.grid(row=3, column=1, columnspan=3, sticky="we",
                       pady=(8, 0), padx=(6, 0))
        self.e_share = ttk.Entry(row_share, textvariable=self.v_share_path,
                                 width=40)
        self.e_share.pack(side="left")
        self.lbl_share_hint = ttk.Label(form, text="", foreground="#666666",
                                        justify="left", wraplength=980)
        self.lbl_share_hint.grid(row=4, column=0, columnspan=4, sticky="w",
                                 pady=(6, 0))

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, sticky="we", pady=(6, 0))
        self.btn_probe = ttk.Button(btns, text="检测前置条件", command=self.probe)
        self.btn_probe.pack(side="left")
        self.btn_prepare = ttk.Button(btns, text="准备 WebClient",
                                      command=self.prepare_webclient)
        self.btn_prepare.pack(side="left", padx=(6, 0))
        self.btn_mount = ttk.Button(btns, text="挂载", command=self.mount)
        self.btn_mount.pack(side="left", padx=(6, 0))
        self.btn_unmount = ttk.Button(btns, text="卸载", command=self.unmount)
        self.btn_unmount.pack(side="left", padx=(6, 0))
        self.btn_agent = ttk.Button(btns, text="检查 Agent", command=self.check_agent)
        self.btn_agent.pack(side="left", padx=(6, 0))
        self.btn_diag = ttk.Button(btns, text="诊断", command=self.diagnose)
        self.btn_diag.pack(side="left", padx=(12, 0))
        self.btn_copy = ttk.Button(btns, text="复制报告", command=self.copy_report)
        self.btn_copy.pack(side="left", padx=(6, 0))

        # 日志默认收起：挂载成功前它一直是空的，却占掉整页剩下的高度；
        # 有任何一条消息就自动展开（1.39.0）
        self.logbox = LogArea(self, height=12, initialfile="mount.log",
                              collapsible=True, expanded=False,
                              auto_expand=True)
        self.logbox.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        self.v_log_open = self.logbox.v_log_open
        self.btn_log = self.logbox.btn_log
        self.panel = self.logbox.panel

    # ---- 状态 ----
    def log(self, text, tag="info"):
        def show():
            self.logbox.log(text, tag)      # 有消息就展开，收起不吞消息
        self.app.bg.post(show)

    def _toggle_log(self):
        """日志展开/收起：收起时把剩余高度还给上面的参数区。"""
        self.logbox.set_expanded(bool(self.v_log_open.get()))

    def _refresh_drives(self):
        letters = netuse.free_letters() or list(netdrive.DRIVE_LETTERS)
        letters = [one + ":" for one in letters] if letters[0].strip(":").isalpha() \
            and not letters[0].endswith(":") else letters
        self.cb_drive.configure(values=letters)
        if not self.v_drive.get() or self.v_drive.get() not in letters:
            self.v_drive.set(letters[0] if letters else "Z:")

    def _agent(self):
        """方案 2/3 用所选目标对应的在线 Agent（默认取第一个在线目标）。"""
        host = self.v_target.get().strip()
        for view in self._target_map.values():
            if host and (view.host or "").strip() == host:
                agent = getattr(view, "agent", None)
                if agent is not None and getattr(agent, "alive", True):
                    return agent
                return None
        if host:
            return None
        for view in self._target_map.values():
            agent = getattr(view, "agent", None)
            if agent is not None and getattr(agent, "alive", True):
                return agent
        return None

    # ---- 目标机下拉（与顶栏远端执行同一份在线列表） ----
    def _refresh_targets(self):
        views = online_views(self.app)
        labels, mapping = [], {}
        for view in views:
            label = view_label(view)
            if label not in mapping:
                labels.append(label)
                mapping[label] = view
        changed = labels != self._target_labels
        self._target_labels = labels
        self._target_map = mapping
        try:
            if changed:
                self.cb_target.configure(values=labels)
        except tk.TclError:
            return
        host = self.v_target.get().strip()
        matched = ""
        for label, view in mapping.items():
            if host and (view.host or "").strip() == host:
                matched = label
                break
        if matched:
            if self.v_target_pick.get() != matched:
                self.v_target_pick.set(matched)
        elif host:
            if self.v_target_pick.get() not in mapping:
                self.v_target_pick.set("")
        elif labels:
            self.v_target_pick.set(labels[0])
            if (mapping[labels[0]].host or "").strip():
                self.v_target.set(mapping[labels[0]].host or "")
        else:
            self.v_target_pick.set("")

    def _target_picked(self, _event=None):
        view = self._target_map.get(self.v_target_pick.get())
        if view is not None:
            host = (view.host or "").strip()
            if host:
                self.v_target.set(host)
        self._method_changed()

    def select_host(self, host):
        """外部页面（如文件浏览）跳到本页时预选目标。返回是否匹配到在线目标。"""
        host = (host or "").strip()
        if not host:
            return False
        self.v_target.set(host)
        self._refresh_targets()
        for label, view in self._target_map.items():
            if (view.host or "").strip() == host:
                self.v_target_pick.set(label)
                self._method_changed()
                return True
        self._method_changed()
        return False

    def _tick_targets(self):
        self._targets_job = None
        try:
            if not self.winfo_exists():
                return
            self._refresh_targets()
            self._targets_job = self.after(1500, self._tick_targets)
        except tk.TclError:
            return

    def _method_changed(self):
        key = self.v_method.get()
        one = netdrive.method(key) or {}
        needs = "、".join(one.get("needs") or [])
        tip = "%s（需要：%s）" % (one.get("desc", ""), needs)
        remote = (netdrive.normal_target_drive(self.v_target_drive.get())
                  or netdrive.DEFAULT_TARGET_DRIVE)
        root = netdrive.drive_root(remote)
        if key == "admin_share":
            tip += "；按目标盘 %s 连管理员共享 %s" % (
                remote, netdrive.admin_share_name(remote))
        elif key == "smb_share":
            tip += "；临时共享指向 %s（「共享目录」可填目标盘下的子目录）" % root
        elif key == "webdav":
            tip += "；DAV 根目录取「共享目录」（默认 %s，可填子目录或完整路径）" % root
        self.lbl_desc.config(text=tip)
        uses_agent = key in ("smb_share", "webdav")
        uses_creds = key in ("admin_share", "smb_share")
        for widget in (self.e_user, self.e_pass):
            widget.configure(state="normal" if uses_creds else "disabled")
        # 方案 3 的「共享目录」是 DAV 根：必须能改，否则只能靠默认盘根
        self.e_share.configure(state="normal" if key in ("smb_share", "webdav")
                              else "disabled")
        if key == "admin_share":
            self.lbl_share.config(text="共享目录（管理员共享不可改）")
        elif key == "smb_share":
            self.lbl_share.config(text="共享目录（目标盘根或子目录）")
        else:
            self.lbl_share.config(text="DAV 根目录（目标盘根或子目录）")
        self.lbl_share_hint.config(text=self._share_hint_text())
        self.chk_ro.configure(state="normal" if key == "webdav" else "disabled")
        self.btn_prepare.configure(state="normal" if key == "webdav" else "disabled")
        self.btn_agent.configure(state="normal" if uses_agent else "disabled")

    def _share_hint_text(self):
        remote = (netdrive.normal_target_drive(self.v_target_drive.get())
                  or netdrive.DEFAULT_TARGET_DRIVE)
        return ("目标机上的盘符（C:–Z:，默认 C:）：管理员共享连 %s；"
                "SMB / WebDAV 的远端目录默认 %s，也可填目标盘下的子目录（如 data）"
                % (netdrive.admin_share_name(remote), netdrive.drive_root(remote)))

    def _target_drive_changed(self, *_args):
        """目标盘变化：默认远端根跟着换，但保留用户手输的子目录。"""
        drive = netdrive.normal_target_drive(self.v_target_drive.get())
        if not drive:
            drive = netdrive.DEFAULT_TARGET_DRIVE
            self.v_target_drive.set(drive)
        old = getattr(self, "_last_target_drive", netdrive.DEFAULT_TARGET_DRIVE)
        if drive != old:
            self.v_share_path.set(netdrive.retarget_share_path(
                self.v_share_path.get(), old, drive))
            self._last_target_drive = drive
        if hasattr(self, "lbl_desc"):
            self._method_changed()

    # ---- 动作 ----
    def check_agent(self):
        agent = self._agent()
        if agent is None:
            self.log("所选目标没有在线 Agent：先在「远程控制」页投放 Agent，"
                     "或从目标机下拉中选择已在线设备", "err")
            return
        self.log("Agent 在线：%s" % (agent.greeting or "已连接"), "done")

    def prepare_webclient(self):
        def work():
            return self.service.prepare_webclient()

        def done(_res):
            self.log("WebClient 已准备（卸载时会还原 BasicAuthLevel）", "done")

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.log("准备 WebClient 失败：%s" % exc,
                                                         "err"))

    def probe(self):
        key = self.v_method.get()
        self.service.agent = self._agent()
        result = self.service.probe(key, self.v_target.get(),
                                    self.v_target_drive.get())
        for note in result["notes"]:
            self.log(note, "info")
        for problem in result["problems"]:
            self.log("前置条件不满足：%s" % problem, "warn")
        self.log("检测完成：%s" % ("可以挂载" if result["ok"] else "还有问题待处理"),
                 "done" if result["ok"] else "warn")
        return result

    def diagnose(self):
        """一条命令把环境事实打全：端口、会话、WebClient、盘符、Agent。"""
        target = self.v_target.get().strip()
        key = self.v_method.get()
        self.service.agent = self._agent()
        self.log("—— 诊断开始（目标 %s，方案 %s）——" % (target or "未填", key), "head")
        for label, value, ok in self.service.diagnose(target, key):
            self.log("[%s] %s：%s" % ("正常" if ok else "异常", label, value),
                     "done" if ok else "warn")
        self.log("诊断结束：需要排查时把这一屏（或点「复制报告」）贴出来即可", "info")

    def copy_report(self):
        """把日志整段复制到剪贴板：报错原文要能原样贴出去，而不是靠回忆。"""
        text = self.panel.dump().strip()
        if not text:
            self.log("日志是空的：先点「诊断」再复制", "warn")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update_idletasks()
        except Exception as exc:         # noqa: BLE001 - 剪贴板不可用不该崩
            self.log("复制失败：%s" % exc, "err")
            return
        self.log("已复制 %d 行日志到剪贴板" % (text.count(chr(10)) + 1), "done")

    def mount(self):
        key = self.v_method.get()
        target = self.v_target.get().strip()
        if self.app.executor.remote:
            self._mount_remote(key, target)
            return
        self.service.agent = self._agent()
        if key in ("smb_share", "webdav") and self.service.agent is None:
            self.log("方案「%s」需要 Agent：先在「远程控制」页投放并选中目标机" % key,
                     "err")
            return
        self.lbl_state.config(text="挂载中…", foreground="#b26a00")
        target_drive = (netdrive.normal_target_drive(self.v_target_drive.get())
                        or netdrive.DEFAULT_TARGET_DRIVE)
        args = dict(target=target, drive=self.v_drive.get(),
                    user=self.v_user.get().strip(), password=self.v_pass.get(),
                    share_path=self.v_share_path.get(),
                    read_only=bool(self.v_readonly.get()),
                    target_drive=target_drive)

        def work():
            return self.service.mount(key, **args)

        self.app.bg.submit(work, on_done=self._mounted, on_error=self._mount_failed)

    def _mount_remote(self, key, target):
        """远端挂载：只有「管理共享」能在目标机上独立完成（不需要 Agent 通道）。"""
        if not target:
            self.log("先在上方「目标机」下拉里选择一台在线设备", "err")
            return
        if key != "admin_share":
            self.log("方案「%s」要本机 Agent 建临时共享 / 起 WebDAV 端点，是一整套"
                     "本机流程，远端模式下做不了；这一种请在目标机上直接跑工具箱"
                     % key, "err")
            return
        target_drive = (netdrive.normal_target_drive(self.v_target_drive.get())
                        or netdrive.DEFAULT_TARGET_DRIVE)
        argv = ["mount", "--method", key, "--target", target,
                "--drive", self.v_drive.get(),
                "--target-drive", target_drive]
        if self.v_user.get().strip():
            argv += ["--user", self.v_user.get().strip()]
        if self.v_pass.get():
            # 口令会出现在命令窗与本地日志里：明确写出来，别让人以为它是隐藏的。
            argv += ["--password", self.v_pass.get()]
        self.app.remote_ask("挂载管理共享", " ".join(argv), self.log)

    def _mounted(self, payload):
        ok, note = payload
        if not ok:
            return self._mount_failed(RuntimeError(note))
        self.lbl_state.config(text="已挂载 %s" % self.v_drive.get(), foreground="#1e7b34")
        self.log(note, "done")
        self._refresh_drives()

    def _mount_failed(self, exc):
        text = str(exc)
        self.lbl_state.config(text="挂载失败", foreground="#b00020")
        self.log("挂载失败：%s" % text, "err")
        self._maybe_fix_blank_password(text)

    def _maybe_fix_blank_password(self, text):
        """1327 的特殊处理：目标机禁止空口令网络登录，Agent 在线时一键放开再重试。

        为什么值得自动做：这一条在现场几乎必然出现（学生机 Administrator 通常没口令），
        而用户看到的是「用户名或口令不对」之外的另一种 1327，靠自己改策略要摸到
        secpol.msc 里那一项。Agent 本身就是 SYSTEM，一条 reg add 就够了。
        """
        if "1327" not in (text or "") or self._blank_fix_tried:
            return
        agent = self._agent()
        if agent is None:
            self.log("1327 = 目标机禁止空口令经网络登录；Agent 不在线，"
                     "只能到目标机改策略（见上一条「下一步」）", "warn")
            return
        self._blank_fix_tried = True
        if not self.app.confirm(BLANK_ASK):
            self.log("按你的选择不改目标机策略。若仍要挂载，请在目标机给该账号设个口令。",
                     "info")
            return
        self.log("经 Agent 放开空口令网络登录…", "info")

        def work():
            return netuse.fix_blank_password(agent, enable=True)

        def done(payload):
            ok, note = payload
            self.log(note, "done" if ok else "err")
            if ok:
                self.log("策略已放开，重新挂载…", "info")
                self.mount()

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda err: self.log("解除失败：%s" % err, "err"))

    def unmount(self):
        if self.app.executor.remote:
            self.app.remote_ask("卸载网络驱动器", "mount --unmount", self.log)
            return
        def work():
            return self.service.unmount()

        def done(payload):
            ok, note = payload
            self.lbl_state.config(text="未挂载" if ok else "卸载未完全成功",
                                  foreground="#666666" if ok else "#b00020")
            self.log(note, "done" if ok else "warn")
            self._refresh_drives()

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.log("卸载失败：%s" % exc, "err"))

    def open_drive(self):
        letter = netdrive.normal_drive(self.v_drive.get())
        if not letter:
            self.log("盘符不合法", "err")
            return
        if not netuse.mounted_target(letter):
            self.log("%s 还没有挂载，先点「挂载」" % letter, "warn")
            return
        if not netuse.open_in_explorer(letter + chr(92)):
            self.log("打开资源管理器失败（可能不是 Windows）", "warn")

    # ---- 退出 ----
    def shutdown(self):
        if self._targets_job is not None:
            try:
                self.after_cancel(self._targets_job)
            except Exception:        # noqa: BLE001
                pass
            self._targets_job = None
        try:
            self.service.unmount(silent=True)
        except Exception:            # noqa: BLE001 - 退出流程不抛
            pass


__all__ = ["MountTab"]
