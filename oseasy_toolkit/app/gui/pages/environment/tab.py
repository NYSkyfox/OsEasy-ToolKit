# -*- coding: utf-8 -*-
"""环境页：局域网环境与设备。第一版先挂「设备列表」子页。"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.pages.environment.devices import DeviceListPage
from oseasy_toolkit.app.gui.pages.oseasy_config import OsConfigTab
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.header import HeaderBar
from oseasy_toolkit.app.gui.theme.notebook import ThemeTabs


class EnvironmentTab(tk.Frame):
    """环境页：标题栏 + 自绘子页签，子页面全部使用同一套自绘主题控件。"""

    def __init__(self, parent, app):
        tk.Frame.__init__(self, parent, bg=PAL.SURFACE)
        self.app = app
        self._family = font_family(self) or "TkDefaultFont"
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        HeaderBar(self, "环境", "局域网网络段与设备", height=44,
                  family=self._family).grid(row=0, column=0, sticky="we")
        self.tabs = ThemeTabs(self, variant="light", family=self._family)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=8, pady=(4, 8))
        self.devices = DeviceListPage(self.tabs.stack, self, app)
        self.tabs.add(self.devices, text="设备列表")
        self.osconfig = OsConfigTab(self.tabs.stack, app)
        self.tabs.add(self.osconfig, text="OsEasy 配置")
        self.panel = self.osconfig.log

    def on_teachers_refreshed(self, value=None):
        """首页刷新教师机列表后同步分组里的教师机信息（不重新探测）。"""
        self.devices.on_teachers_refreshed(value)

    def shutdown(self):
        self.devices.shutdown()
        self.osconfig.shutdown()


__all__ = ["EnvironmentTab"]
