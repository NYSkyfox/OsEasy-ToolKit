# -*- coding: utf-8 -*-
"""「OsEasy 配置 ▸ 配置」子页：core.conf 的 11 个键 + 学生端密码。

一个子页一个文件：本文件只管这一页的内容，不碰 Notebook、不碰安装目录行、不碰日志面板 ——
那些是外层 OsConfigTab 的职责（它通过构造参数把 v_dir / log 注入进来）。

官方逻辑：11 键 → 按键 ASCII 升序 → 重算 /MD5/ → 原子写回；但不复刻它的危险副作用
（静默装 KB 补丁、无条件杀进程、Limit 装组件），那些在 service 子页做成需要用户点的按钮。
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.pages.oseasy_config.form import ConfigForm
from oseasy_toolkit.app.gui.pages.oseasy_config.network import NetworkSection
from oseasy_toolkit.app.gui.pages.oseasy_config.password import PasswordSection
from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.oseasy_config import apply as APPLY
from oseasy_toolkit.features.oseasy_config import schema
from oseasy_toolkit.features.oseasy_config.conf import CoreConf


class CoreConfigPage(ttk.Frame):
    """配置子页：网络/协议/场景/管控/界面 + 只读行 + 学生端密码。"""

    def __init__(self, parent, app, v_dir, log):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.v_dir = v_dir
        self.log = log
        self.conf = None
        self.forms = []
        self._build()

    # ---- 装配 ----------------------------------------------------------
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="we")
        ttk.Label(bar, text="按键顺序与官方向导一致；只有点「保存」才写盘。",
                  foreground="#666666").pack(side="left")
        self.btn_save = ttk.Button(bar, text="保存（重算 /MD5/）", command=self.save)
        self.btn_save.pack(side="right", padx=6)
        # 官方保存后一定写 TeaSide.ini 的 Flag=0（标记本机为学生端）；给个可关的勾选
        self.v_teaside = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="写 TeaSide.ini", variable=self.v_teaside).pack(
            side="right", padx=(0, 6))

        box = ttk.Frame(self)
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

        self.password = PasswordSection(self, self.log, self.v_dir)
        self.password.grid(row=2, column=0, sticky="we", pady=(6, 0))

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
            return "未找到 core.conf", "#b00020"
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
        return ("%d 个键，其中 %d 个可改" % (len(self.conf.keys()), len(schema.FIELDS)),
                "#666666")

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
