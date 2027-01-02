# -*- coding: utf-8 -*-
"""伪教师端二级弹窗：按官方 skin 对话框字段布局配置各功能。"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import filedialog

from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import (
    SegmentedControl, ThemeButton, ThemeEntry, ThemeSelect)
from oseasy_toolkit.app.gui.theme.notebook import ThemeTabs
from oseasy_toolkit.app.gui.theme.panels import SectionCard


def _label(parent, text, family, **kw):
    kw.setdefault("bg", PAL.PANEL)
    kw.setdefault("fg", PAL.TEXT)
    kw.setdefault("font", (family, 9))
    kw.setdefault("anchor", "w")
    return tk.Label(parent, text=text, **kw)


class _BaseDialog(tk.Toplevel):
    """深蓝标题栏 + 浅色内容区的二级弹窗。"""

    def __init__(self, parent, owner, title, min_width=420):
        tk.Toplevel.__init__(self, parent)
        self._theme_preserve = True      # 自绘弹窗颜色由调色板管理，不随 ttk 主题重刷
        self.owner = owner
        self.title(title)
        self.configure(bg=PAL.PANEL)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        family = getattr(owner, "_family", None) or "TkDefaultFont"
        bar = tk.Frame(self, bg=PAL.HEADER_BG, height=34)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text=title, bg=PAL.HEADER_BG, fg="#ffffff",
                 font=(family, 11, "bold"), anchor="w").pack(
            side="left", padx=12, pady=6)
        ThemeButton(bar, "关闭", self.destroy, variant="header",
                    family=family, padx=10, pady=2).pack(
            side="right", padx=8, pady=5)
        self.body = tk.Frame(self, bg=PAL.PANEL)
        self.body.pack(fill="both", expand=True, padx=12, pady=10)
        self._min_width = min_width
        self._family = family
        self.bind("<Escape>", lambda _e: self.destroy())

    def place_near(self, parent):
        try:
            self.update_idletasks()
            width = max(self._min_width, self.winfo_reqwidth())
            height = max(160, self.winfo_reqheight())
            x = parent.winfo_rootx() + max(

                0, (parent.winfo_width() - width) // 2)
            y = parent.winfo_rooty() + max(

                0, (parent.winfo_height() - height) // 3)
            self.geometry("%dx%d+%d+%d" % (width, height, x, y))
        except tk.TclError:
            pass


class RemoteCommandDialog(_BaseDialog):
    """官方 RemoteCommandDlg.xml：路径 / 重命名 / 参数 / 运行窗口 / 执行。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "远程命令", min_width=560)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "编辑命令", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)

        _label(form, "命令路径:", family).grid(
            row=0, column=0, sticky="e", padx=(10, 6), pady=6)
        self.e_path = ThemeEntry(form, textvariable=tab.v_cmd_path,
                                 width=34, family=family, hint_key="命令路径")
        self.e_path.grid(row=0, column=1, sticky="we", pady=6)
        ThemeButton(form, "浏览...", self._browse, variant="secondary",
                    family=family, padx=8, pady=2).grid(
            row=0, column=2, padx=(6, 10), pady=6)

        _label(form, "命令重命名:", family).grid(
            row=1, column=0, sticky="e", padx=(10, 6), pady=6)
        self.e_rename = ThemeEntry(form, textvariable=tab.v_cmd_rename,
                                   width=34, family=family,
                                   hint_key="命令重命名")
        self.e_rename.grid(row=1, column=1, columnspan=2, sticky="we",
                           padx=(0, 10), pady=6)

        _label(form, "命令参数:", family).grid(
            row=2, column=0, sticky="e", padx=(10, 6), pady=6)
        self.e_para = ThemeEntry(form, textvariable=tab.v_para,
                                 width=34, family=family, hint_key="命令参数")
        self.e_para.grid(row=2, column=1, columnspan=2, sticky="we",
                         padx=(0, 10), pady=6)

        _label(form, "运行窗口:", family).grid(
            row=3, column=0, sticky="e", padx=(10, 6), pady=6)
        self.cbo_window = ThemeSelect(
            form, textvariable=tab.v_cmd_window,
            values=("默认", "最大化", "最小化"), width=18,
            family=family, hint_key="运行窗口")
        self.cbo_window.grid(row=3, column=1, sticky="w", pady=6)

        foot = tk.Frame(self.body, bg=PAL.PANEL)
        foot.pack(fill="x", pady=(8, 0))
        self.lbl_status = _label(foot, "", family, fg=PAL.MUTED)
        self.lbl_status.pack(side="left")
        self.btn_close = ThemeButton(foot, "关闭", self.destroy,
                                     variant="secondary", family=family,
                                     padx=12, pady=4)
        self.btn_close.pack(side="right")
        self.btn_execute = ThemeButton(foot, "执行命令", self.execute,
                                       variant="primary", bold=True,
                                       family=family, padx=16, pady=4)
        self.btn_execute.pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def _browse(self):
        try:
            path = filedialog.askopenfilename(
                parent=self, title="选择命令程序",
                initialdir=r"C:\Windows\System32")
        except tk.TclError:
            path = ""
        if path:
            self.tab.v_cmd_path.set(path)

    def execute(self):
        tag = {"默认": 0, "最大化": 1, "最小化": 2}.get(
            self.tab.v_cmd_window.get(), 0)
        ok = self.tab.send_command(tag=tag)
        if ok:
            self.lbl_status.config(text="已发送到 %s" % (
                self.tab.v_msg_target.get() or "全部学生"))
        return ok


class LockScreenDialog(_BaseDialog):
    """官方 LockStuDlg.xml：屏幕信息 + 手动/按时/锁定时长解锁。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "黑屏肃静", min_width=430)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "设置屏幕信息", family=family)
        card.pack(fill="x")
        row = card.body
        _label(row, "屏幕信息:", family).pack(side="left", padx=(10, 6), pady=8)
        self.e_message = ThemeEntry(row, textvariable=tab.v_black_text,
                                    width=30, family=family,
                                    hint_key="屏幕信息")
        self.e_message.pack(side="left", fill="x", expand=True,
                            padx=(0, 10), pady=8)

        card2 = SectionCard(self.body, "选择解锁方式", family=family)
        card2.pack(fill="x", pady=(8, 0))
        mode = card2.body
        self.seg_mode = SegmentedControl(
            mode, tab.v_lock_mode,
            (("manual", "手动解锁"), ("ontime", "按时解锁"),
             ("timing", "锁定时长")),
            command=self._mode_changed, family=family, bg=PAL.CARD)
        self.seg_mode.pack(anchor="w", padx=10, pady=(8, 4))
        self.lbl_mode_desc = _label(mode, "", family, bg=PAL.CARD,
                                    fg=PAL.MUTED, wraplength=390)
        self.lbl_mode_desc.pack(anchor="w", padx=10, pady=(0, 4))

        self.frame_ontime = tk.Frame(mode, bg=PAL.CARD)
        self.frame_ontime.pack(fill="x", padx=10, pady=(2, 4))
        _label(self.frame_ontime, "按时解锁时间（仅限当天有效）:",
               family, bg=PAL.CARD).pack(side="left", padx=(0, 6))
        self._hms_row(self.frame_ontime, tab.v_ontime_h,
                      tab.v_ontime_m, tab.v_ontime_s, family)

        self.frame_timing = tk.Frame(mode, bg=PAL.CARD)
        self.frame_timing.pack(fill="x", padx=10, pady=(2, 8))
        _label(self.frame_timing, "锁定时长:", family,
               bg=PAL.CARD).pack(side="left", padx=(0, 6))
        self._hms_row(self.frame_timing, tab.v_timing_h,
                      tab.v_timing_m, tab.v_timing_s, family)

        foot = tk.Frame(self.body, bg=PAL.PANEL)
        foot.pack(fill="x", pady=(10, 0))
        self.btn_cancel = ThemeButton(foot, "取消", self.destroy,
                                      variant="secondary", family=family,
                                      padx=14, pady=4)
        self.btn_cancel.pack(side="right")
        self.btn_ok = ThemeButton(foot, "确定", self.confirm,
                                  variant="primary", bold=True,
                                  family=family, padx=16, pady=4)
        self.btn_ok.pack(side="right", padx=(0, 8))
        self._mode_changed()
        self.place_near(parent)

    def _hms_row(self, parent, vh, vm, vs, family):
        for var, unit in ((vh, "时"), (vm, "分"), (vs, "秒")):
            ThemeEntry(parent, textvariable=var, width=4,
                       family=family, hint_key="解锁时间").pack(
                side="left", padx=(0, 2))
            _label(parent, unit, family, bg=PAL.CARD).pack(
                side="left", padx=(0, 6))

    def _mode_changed(self):
        mode = self.tab.v_lock_mode.get()
        desc = {
            "manual": "手动解锁 - 学生机始终锁定，直到老师手动解锁",
            "ontime": "按时解锁 - 学生机到设定时间自动解锁",
            "timing": "锁定时长 - 学生机经过设定时长自动解锁",
        }.get(mode, "")
        text = desc
        if mode == "manual":
            text += "；按时/锁定时长字段不使用"
        self.lbl_mode_desc.config(text=text)

    @staticmethod
    def _parse_hms(vh, vm, vs, max_hour=99):
        try:
            h = int(vh.get())
            m = int(vm.get())
            s = int(vs.get())
        except (TypeError, ValueError):
            raise ValueError("解锁时间需要整数")
        if not (0 <= h <= max_hour and 0 <= m <= 59 and 0 <= s <= 59):
            raise ValueError("解锁时间超出范围")
        return h, m, s

    def confirm(self):
        mode = self.tab.v_lock_mode.get()
        try:
            if mode == "ontime":
                ontime = self._parse_hms(self.tab.v_ontime_h,
                                         self.tab.v_ontime_m,
                                         self.tab.v_ontime_s, 23)
            else:
                ontime = None
            if mode == "timing":
                timing = self._parse_hms(self.tab.v_timing_h,
                                         self.tab.v_timing_m,
                                         self.tab.v_timing_s, 99)
            else:
                timing = None
        except ValueError as exc:
            self.tab.log.log("黑屏肃静参数错误: %s" % exc, "warn")
            return False
        ok = self.tab.send_black(True, mode=mode,
                                 ontime=ontime, timing=timing)
        if ok:
            self.destroy()
        return ok


class SessionConfigDialog(_BaseDialog):
    """发送会话配置：教师机IP + 控制端口。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "会话配置", min_width=420)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "会话配置", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)
        _label(form, "教师机IP:", family).grid(
            row=0, column=0, sticky="e", padx=(10, 6), pady=6)
        ThemeEntry(form, textvariable=tab.v_tip, width=24,
                   family=family, hint_key="教师机IP").grid(
            row=0, column=1, sticky="we", padx=(0, 10), pady=6)
        _label(form, "控制端口:", family).grid(
            row=1, column=0, sticky="e", padx=(10, 6), pady=6)
        ThemeEntry(form, textvariable=tab.v_port, width=12,
                   family=family, hint_key="控制端口").grid(
            row=1, column=1, sticky="w", pady=6)
        foot = tk.Frame(self.body, bg=PAL.PANEL)
        foot.pack(fill="x", pady=(10, 0))
        ThemeButton(foot, "取消", self.destroy, variant="secondary",
                    family=family, padx=14, pady=4).pack(side="right")
        self.btn_send = ThemeButton(foot, "发送", self._send,
                                    variant="primary", bold=True,
                                    family=family, padx=16, pady=4)
        self.btn_send.pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def _send(self):
        if self.tab.send_config():
            self.destroy()
            return True
        return False


class BehaviorControlDialog(_BaseDialog):
    """官方 BehaviorControl / NPDControl 风格的行为管控配置弹窗。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "行为管控", min_width=900)
        self.tab = tab
        tab._build_behavior_form(self.body)
        tab._update_policy_preview()
        self.place_near(parent)

    def destroy(self):
        tab = getattr(self, "tab", None)
        try:
            _BaseDialog.destroy(self)
        finally:
            if tab is not None and getattr(tab, "_behavior_dialog", None) is self:
                tab._behavior_dialog = None
                tab.txt_apps = None
                tab.lbl_policy_preview = None
                tab.cb_preset = None


class SettingsDialog(_BaseDialog):
    """设置弹窗：服务端参数 + 自定义帧（原高级设置页内容）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "设置", min_width=860)
        self.tab = tab
        family = self._family
        tabs = ThemeTabs(self.body, variant="light", family=family)
        tabs.pack(fill="both", expand=True)
        srv = tk.Frame(tabs.stack, bg=PAL.PANEL)
        cust = tk.Frame(tabs.stack, bg=PAL.PANEL)
        tabs.add(srv, text="服务端参数")
        tabs.add(cust, text="自定义帧")
        self.nb = tabs
        tab._build_server_form(srv)
        tab._build_custom_form(cust)
        self.place_near(parent)

    def destroy(self):
        tab = getattr(self, "tab", None)
        try:
            _BaseDialog.destroy(self)
        finally:
            if tab is not None and getattr(tab, "_settings_dialog", None) is self:
                tab._settings_dialog = None
                tab.settings_nb = None
                tab.cb_policy = None
                tab.e_port = None


__all__ = ["RemoteCommandDialog", "LockScreenDialog", "SessionConfigDialog",
           "BehaviorControlDialog", "SettingsDialog"]
