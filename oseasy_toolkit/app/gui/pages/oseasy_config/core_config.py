# -*- coding: utf-8 -*-
"""「OsEasy 配置 ▸ 配置」子页：core.conf 的 11 个键 + 学生端密码（自绘主题）。"""
from __future__ import annotations

import tkinter as tk
import os

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.pages.oseasy_config.form import ConfigForm
from oseasy_toolkit.app.gui.pages.oseasy_config.network import NetworkSection
from oseasy_toolkit.app.gui.pages.oseasy_config.password import PasswordSection
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeButton, ThemeCheckbox
from oseasy_toolkit.app.gui.theme.panels import ScrollFrame, SectionCard
from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.oseasy_config import apply as APPLY
from oseasy_toolkit.features.oseasy_config import schema
from oseasy_toolkit.features.oseasy_config.conf import CoreConf


class CoreConfigPage(tk.Frame):
    """配置子页：网络/协议/场景/管控/界面 + 只读行 + 学生端密码。"""

    def __init__(self, parent, app, v_dir, log):
        tk.Frame.__init__(self, parent, bg=PAL.SURFACE)
        self.app = app
        self._family = font_family(self) or "TkDefaultFont"
        self.v_dir = v_dir
        self.log = log
        self.conf = None
        self.forms = []
        self._build()

    def _build(self):
        f = self._family
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        bar = tk.Frame(self, bg=PAL.SURFACE)
        bar.grid(row=0, column=0, sticky="we")
        tk.Label(bar, text="按键顺序与官方向导一致；只有点「保存」才写盘。",
                 bg=PAL.SURFACE, fg=PAL.MUTED, font=(f, 8)).pack(side="left")
        self.btn_save = ThemeButton(
            bar, "保存（重算 /MD5/）", self.save, variant="primary",
            bold=True, family=f, padx=12, pady=4,
            hint_key="保存（重算 /MD5/）")
        self.btn_save.pack(side="right", padx=(6, 0))
        self.v_teaside = tk.BooleanVar(master=self, value=True)
        self.chk_teaside = ThemeCheckbox(
            bar, "写 TeaSide.ini", variable=self.v_teaside, bg=PAL.SURFACE,
            fg=PAL.TEXT, box_bg=PAL.CARD, border=PAL.BORDER_STRONG,
            accent=PAL.ACCENT, family=f, hint_key="写 TeaSide.ini")
        self.chk_teaside.pack(side="right", padx=(0, 6))

        self.scroll = ScrollFrame(self, bg=PAL.SURFACE)
        self.scroll.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        inner = self.scroll.inner

        net_card = SectionCard(inner, "网络", family=f)
        net_card.pack(fill="x", pady=(0, 6), padx=(0, 4))
        self.network = NetworkSection(net_card.body, self.log)
        self.network.pack(fill="x", padx=8, pady=4)
        for name, fields in schema.groups():
            card = SectionCard(inner, name, family=f)
            card.pack(fill="x", pady=(0, 6), padx=(0, 4))
            form = ConfigForm(card.body, fields, columns=2, family=f)
            form.pack(fill="x", padx=6, pady=4)
            self.forms.append(form)
        self.lbl_md5 = tk.Label(
            inner, text="", bg=PAL.SURFACE, fg=PAL.MUTED, font=(f, 8),
            anchor="w", justify="left")
        self.lbl_md5.pack(fill="x", padx=4, pady=(2, 0))
        self.lbl_warn = tk.Label(
            inner, text="", bg=PAL.SURFACE, fg=PAL.WARN, font=(f, 8),
            anchor="w", justify="left")
        self.lbl_warn.pack(fill="x", padx=4, pady=(2, 0))

        self.password = PasswordSection(inner, self.log, self.v_dir)
        self.password.pack(fill="x", padx=(0, 4), pady=(6, 10))

    # ---- 读写 ----------------------------------------------------------
    def conf_path(self):
        return OSPATHS.core_conf_path(self.v_dir.get())

    def field_values(self):
        out = {}
        for form in self.forms:
            out.update(form.values())
        out.update(self.network.values())
        return out

    def remote_argv(self):
        if self.conf is None:
            self.log.log("没有可写的 core.conf，先点「读取」", "err")
            return []
        current = dict(self.conf.items())
        pairs, errors = APPLY.collect(self.field_values(), current)
        if errors:
            for _key, msg in errors:
                self.log.log("校验失败: %s" % msg, "err")
            return []
        argv = ["osconfig"]
        folder = str(self.v_dir.get() or "").strip()
        if folder:
            argv += ["--dir", folder]
        wrote = 0
        for key, val in pairs:
            if current.get(key) == val:
                continue
            argv += ["--set", "%s=%s" % (key, val)]
            wrote += 1
        if not wrote:
            return []
        if self.v_teaside.get():
            argv.append("--teaside")
        return argv

    def load(self, silent=False):
        path = self.conf_path()
        try:
            self.conf = CoreConf.load(path)
        except Exception as exc:
            self.conf = None
            if not silent:
                self.log.log("读取失败: %s（%s）" % (exc, path), "err")
            return "未找到 core.conf", PAL.DANGER
        for form in self.forms:
            form.load(self.conf)
        self.network.load(self.conf)
        sig = self.conf.signature() or "-"
        self.lbl_md5.config(text="/MD5/ = %s    LogLevel = %s    ChannelSwith = %s"
                            % (sig, self.conf.get("LogLevel", "-"),
                               self.conf.get("ChannelSwith", "-")))
        sw = (self.conf.get("ChannelSwith") or "").strip()
        self.lbl_warn.config(
            text=("提示：频道在当前环境，设置将不生效（/ChannelSwith/=%s）" % sw
                  if sw == "1" else ""))
        self.password.load(silent=True)
        self.log.log("已读取 %s" % path, "info")
        return ("%d 个键，其中 %d 个可改" % (len(self.conf.keys()), len(schema.FIELDS)),
                PAL.MUTED)

    def save(self):
        if self.conf is None:
            self.log.log("没有可写的 core.conf，先点「读取」", "err")
            return None
        vals = self.field_values()
        changes, errors = APPLY.apply_values(self.conf, vals, sort_keys=True)
        for form in self.forms:
            form.mark(errors)
        self.network.mark(errors)
        if errors:
            for _key, msg in errors:
                self.log.log("校验失败: %s" % msg, "err")
            return None
        if not changes:
            self.log.log("没有改动，未写盘", "info")
            return None
        wrote_teaside = False
        try:
            note = ""
            sig = self.conf.save(self.conf_path(), resign=True, backup=True)
            if self.v_teaside.get():
                try:
                    _wrote, note = APPLY.write_teaside(os.path.dirname(
                        os.path.abspath(self.conf_path())))
                    wrote_teaside = bool(_wrote)
                except Exception as exc:
                    note = "TeaSide.ini 写入失败: %s" % exc
        except Exception as exc:
            self.log.log("写入失败: %s" % exc, "err")
            return None
        for key, val in changes:
            self.log.log("已写 %s = %s" % (key, val), "done")
        self.log.log("已重算 /MD5/ = %s（备份 core.conf.bak）" % sig, "done")
        if note:
            self.log.log(note, "info")
        if wrote_teaside:
            self.log.log("角色标记只在 MMPC 服务启动时读取一次：到「服务」子页重启服务才生效",
                         "warn")
        return self.load(silent=True)


__all__ = ["CoreConfigPage"]
