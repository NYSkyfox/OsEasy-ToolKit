# -*- coding: utf-8 -*-
"""「OsEasy 配置」容器：安装目录 + 自绘子页签（配置 / 服务）+ 自绘日志。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog

from oseasy_toolkit.app.gui.common.widgets import (
    font_family, save_text_dialog)
from oseasy_toolkit.app.gui.pages.oseasy_config.core_config import CoreConfigPage
from oseasy_toolkit.app.gui.pages.oseasy_config.service import ServicePage
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeButton, ThemeEntry
from oseasy_toolkit.app.gui.theme.notebook import ThemeTabs
from oseasy_toolkit.app.gui.theme.panels import SectionCard, ThemedLog
from oseasy_toolkit.core import ospaths as OSPATHS


class OsConfigTab(tk.Frame):
    """安装目录 + 自绘页签（配置 / 服务）+ 共用自绘日志。"""

    def __init__(self, parent, app):
        tk.Frame.__init__(self, parent, bg=PAL.SURFACE)
        self.app = app
        self._family = font_family(self) or "TkDefaultFont"
        self._closing = False
        self._reload_id = None
        self.v_dir = tk.StringVar(master=self, value=self._guess_dir())
        self._build()

    def _build(self):
        f = self._family
        self.columnconfigure(0, weight=4)
        self.columnconfigure(1, weight=1, minsize=300)
        self.rowconfigure(1, weight=1)

        top = SectionCard(self, "安装目录", family=f)
        top.grid(row=0, column=0, columnspan=2, sticky="we")
        body = top.body
        body.columnconfigure(1, weight=1)
        tk.Label(body, text="目录", bg=PAL.CARD, fg=PAL.MUTED,
                 font=(f, 8)).grid(row=0, column=0, sticky="w",
                                   padx=(10, 6), pady=(8, 4))
        self.e_dir = ThemeEntry(
            body, textvariable=self.v_dir, width=54, family=f,
            hint_key="目录")
        self.e_dir.grid(row=0, column=1, sticky="we", pady=(6, 4))
        ThemeButton(body, "浏览…", self._browse, variant="secondary",
                    family=f, padx=8, pady=4, hint_key="浏览…").grid(
            row=0, column=2, padx=4, pady=(6, 4))
        ThemeButton(body, "打开", self._open_dir, variant="secondary",
                    family=f, padx=8, pady=4, hint_key="打开").grid(
            row=0, column=3, padx=4, pady=(6, 4))
        ThemeButton(body, "读取", self.reload, variant="secondary",
                    family=f, padx=8, pady=4, hint_key="读取").grid(
            row=0, column=4, padx=4, pady=(6, 4))
        self.lbl_state = tk.Label(body, text="", bg=PAL.CARD, fg=PAL.MUTED,
                                  font=(f, 8), anchor="w")
        self.lbl_state.grid(row=0, column=5, sticky="w", padx=(10, 8),
                            pady=(6, 4))
        self.v_dir.trace_add("write", lambda *_a: self._on_dir_changed())

        self._build_log()
        self._build_pages()
        self.reload(silent=True)

    def _guess_dir(self):
        found = OSPATHS.existing_install_dir()
        if found:
            return found
        if os.name == "nt":
            return OSPATHS.default_install_dir()
        return os.getcwd()

    def _browse(self):
        folder = filedialog.askdirectory()
        if folder:
            self.v_dir.set(folder)
            self.reload()

    def _open_dir(self):
        folder = self.v_dir.get()
        if not os.path.isdir(folder):
            self.log.log("目录不存在: %s" % folder, "err")
            return
        try:
            if os.name == "nt":
                os.startfile(folder)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", folder])
        except Exception as exc:
            self.log.log("打开目录失败: %s" % exc, "warn")

    def _on_dir_changed(self):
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

    def _build_log(self):
        f = self._family
        self.log_card = SectionCard(self, "日志", family=f)
        self.log_card.grid(row=1, column=1, sticky="nsew", padx=(4, 0),
                           pady=(4, 0))
        body = self.log_card.body
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)
        self.log = ThemedLog(body, height=5, family=f)
        self.log.grid(row=0, column=0, sticky="nsew", padx=8, pady=(8, 4))
        bar = tk.Frame(body, bg=PAL.CARD)
        bar.grid(row=1, column=0, sticky="we", padx=8, pady=(0, 8))
        ThemeButton(bar, "保存", self._save_log, variant="secondary",
                    family=f, padx=10, pady=4, hint_key="保存").pack(side="right")
        ThemeButton(bar, "清空", self.log.clear, variant="secondary",
                    family=f, padx=10, pady=4, hint_key="清空").pack(
            side="right", padx=(0, 6))

    def _build_pages(self):
        f = self._family
        self.nb = ThemeTabs(self, variant="light", family=f)
        self.nb.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.core = CoreConfigPage(self.nb.stack, self.app, self.v_dir, self.log)
        self.service = ServicePage(self.nb.stack, self.app, self.v_dir, self.log)
        self.nb.add(self.core, text="配置")
        self.nb.add(self.service, text="服务")

    def _save_log(self):
        path, err = save_text_dialog(
            self, self.log.dump(), "oseasy_config.log",
            title="保存 OsEasy 配置日志")
        if err:
            self.log.log("保存日志失败：%s" % err, "err")
        elif path:
            self.log.log("日志已保存：%s" % path, "done")

    # ---- 对外接口（按钮/外部脚本） ---------------------------------------
    def reload(self, silent=False):
        text, color = self.core.load(silent=silent)
        self.lbl_state.config(text=text, fg=color)
        self.service.refresh()

    def save(self):
        ex = getattr(self.app, "executor", None)
        if ex is not None and ex.remote:
            argv = self.core.remote_argv()
            if not argv:
                self.log.log("没有改动（或校验未通过），远端未下发", "warn")
                return
            self.app.remote_ask("写 OsEasy 配置", " ".join(argv), self.log.log)
            return
        state = self.core.save()
        if state:
            self.lbl_state.config(text=state[0], fg=state[1])
            self.service.refresh()

    def shutdown(self):
        self._closing = True
        if self._reload_id is not None:
            try:
                self.after_cancel(self._reload_id)
            except Exception:
                pass
            self._reload_id = None
        svc = getattr(self, "service", None)
        if svc is not None and hasattr(svc, "shutdown"):
            svc.shutdown()


__all__ = ["OsConfigTab"]
