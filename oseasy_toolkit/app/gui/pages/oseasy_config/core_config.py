# -*- coding: utf-8 -*-
"""「OsEasy 配置 ▸ 配置」子页：core.conf 的 11 个键 + 学生端密码（自绘主题版）。

一个子页一个文件：本文件只管这一页的内容，不碰 Notebook、不碰安装目录行、不碰日志面板 ——
那些是外层 OsConfigTab 的职责（它通过构造参数把 v_dir / log 注入进来）。

官方逻辑：11 键 → 按键 ASCII 升序 → 重算 /MD5/ → 原子写回；但不复刻它的危险副作用
（静默装 KB 补丁、无条件杀进程、Limit 装组件），那些在 service 子页做成需要用户点的按钮。
"""
from __future__ import annotations

import os
import tkinter as tk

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
        self.v_dir = v_dir
        self.log = log
        self.conf = None
        self.forms = []
        self.family = font_family(self) or "TkDefaultFont"
        self._loaded_once = False
        self._build()

    # ---- 装配 ----------------------------------------------------------
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        bar = SectionCard(self, "配置写入", family=self.family)
        bar.grid(row=0, column=0, sticky="we", padx=8, pady=(8, 0))
        top = bar.body
        top.columnconfigure(0, weight=1)
        tk.Label(top, text="按键顺序与官方向导一致；只有点「保存」才写盘。",
                 bg=PAL.CARD, fg=PAL.MUTED, font=(self.family, 9),
                 anchor="w").grid(row=0, column=0, sticky="w", padx=(10, 6),
                                   pady=7)
        right = tk.Frame(top, bg=PAL.CARD)
        right.grid(row=0, column=1, sticky="e", padx=(0, 8), pady=5)
        # 官方保存后一定写 TeaSide.ini 的 Flag=0（标记本机为学生端）；给个可关的勾选
        self.v_teaside = tk.BooleanVar(value=True)
        self.chk_teaside = ThemeCheckbox(
            right, "写 TeaSide.ini", variable=self.v_teaside, bg=PAL.CARD,
            family=self.family, hint_key="写 TeaSide.ini")
        self.chk_teaside.pack(side="left", padx=(0, 8))
        self.btn_save = ThemeButton(
            right, "保存（重算 /MD5/）", self.save, variant="primary",
            bold=True, family=self.family, padx=14, pady=4)
        self.btn_save.pack(side="left")

        self.scroll = ScrollFrame(self, bg=PAL.SURFACE)
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=(4, 0))
        box = self.scroll.inner
        box.columnconfigure(0, weight=1)

        # 网络：自动检测 / 手动设置 是互斥选择，官方只写被选中那一半 → 不能平铺成表单
        net_card = SectionCard(box, "网络", family=self.family)
        net_card.pack(fill="x", padx=(0, 6), pady=(4, 0))
        self.network = NetworkSection(net_card.body, self.log)
        self.network.pack(fill="x")

        for name, fields in schema.groups():
            card = SectionCard(box, name, family=self.family)
            card.pack(fill="x", padx=(0, 6), pady=(6, 0))
            form = ConfigForm(card.body, fields, columns=2)
            form.pack(fill="x")
            self.forms.append(form)

        meta = tk.Frame(box, bg=PAL.SURFACE)
        meta.pack(fill="x", padx=(2, 8), pady=(6, 0))
        self.lbl_md5 = tk.Label(meta, text="", bg=PAL.SURFACE, fg=PAL.MUTED,
                                font=(self.family, 9), anchor="w")
        self.lbl_md5.pack(side="left")
        # ChannelSwith=1 时官方会在频道项旁提示「设置将不生效」；模仿它，免得用户白改
        self.lbl_warn = tk.Label(meta, text="", bg=PAL.SURFACE, fg=PAL.WARN,
                                 font=(self.family, 9), anchor="w")
        self.lbl_warn.pack(side="left", padx=(12, 0))

        self.password = PasswordSection(box, self.log, self.v_dir)
        self.password.pack(fill="x", padx=(0, 6), pady=(6, 8))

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
        """把「和盘上不一样的键」翻成 osconfig 参数（远端执行用）；没有改动返回 []。"""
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
        """从磁盘读一遍并回填控件。返回 (状态文字, 颜色) 供外层显示在安装目录行。"""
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
        self.password.load(silent=True)   # 密码随配置一起自动读，不再需要按钮
        self.log.log("已读取 %s" % path, "info")
        if not self._loaded_once:
            self._loaded_once = True
            self.scroll.scroll_to_top()
        return ("%d 个键，其中 %d 个可改" % (len(self.conf.keys()), len(schema.FIELDS)),
                PAL.MUTED)

    def save(self):
        """校验 → 写盘 → 重签 → 可选写 TeaSide.ini。返回新的 (状态文字, 颜色) 或 None。"""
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
                except Exception as exc:      # noqa: BLE001 - 只影响标记文件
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