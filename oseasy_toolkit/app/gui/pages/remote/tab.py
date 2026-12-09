# -*- coding: utf-8 -*-
"""「远程控制」页：SYSTEM Agent 的唯一入口（1.29.1 从 9030 子页拆出）。

为什么单独成页：Agent 已经不是一个「执行命令/浏览文件」的小功能了 —— 它有共享
反连通道、多目标编排、断线恢复，后续版本还要给工具箱**所有**功能提供「在远端
执行」的能力。挂在 9030 的子页签里既不好找，也让两条互不相干的链路互相拖累。

本页只做三件事：摆 AgentPanel、给它一个页级日志落点、与 9030 页共用授权勾选。
"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.agent import AgentPanel
from oseasy_toolkit.app.gui.pages.shared import auth_var as shared_auth


class _PageLog(object):
    """AgentPanel 要的 log 接口（只用 .log(text, tag)）。

    AgentPanel 的关键事件除了进「会话日志」，还要在页面上留一份。拆页之后它不再
    天然拥有一块页面日志，所以这里转发给：9030 命令页日志（已建则共用）→ 当前
    目标的会话日志 → 丢弃。任何一步失败都不该影响主流程。
    """

    def __init__(self, tab):
        self.tab = tab

    def log(self, text, tag="info"):
        return self.tab._log(text, tag)

    def dump(self):
        return ""

    def clear(self):
        pass


class RemoteTab(ttk.Frame):
    """远程控制页：投放、连接、多目标工作区、断线恢复、一键连接全部。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.v_auth = shared_auth(app)      # 与 9030 命令页同一个「已获授权」
        self.agent_panel = AgentPanel(self, app, _PageLog(self),
                                      auth_var=self.v_auth,
                                      initial_host=self._initial_host())
        self.agent_panel.pack(fill="both", expand=True)

    # ------------------------------------------------------------------ 依赖
    def _initial_host(self):
        """「目标」初值：9030 命令页里填过的第一个目标（没建过页就留空）。"""
        pane = self.app.built_page("mmpc")
        if pane is None:
            return ""
        try:
            return (pane._targets() or [""])[0]
        except Exception:                # noqa: BLE001 - 只是初值，取不到就算了
            return ""

    def _log(self, text, tag="info"):
        """页级日志落点：优先 9030 命令页日志（用户已习惯在那里翻），其次会话日志。"""
        pane = self.app.built_page("mmpc")
        logger = getattr(getattr(pane, "pane", None), "log", None)
        if logger is not None:
            try:
                logger.log(text, tag)
                return
            except Exception:            # noqa: BLE001
                pass
        view = getattr(self.agent_panel, "_view", None)
        if view is not None:
            try:
                view.alog(text, tag)
            except Exception:            # noqa: BLE001
                pass

    # ---------------------------------------------------------------- 生命周期
    def shutdown(self):
        """退出钩子：让 AgentPanel 收掉连接（发 BYE）与共享通道。"""
        self.agent_panel.shutdown()


__all__ = ["RemoteTab"]

