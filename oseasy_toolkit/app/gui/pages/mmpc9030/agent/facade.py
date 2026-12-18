# -*- coding: utf-8 -*-
"""门面：把「当前目标」的成员按旧名字暴露在 AgentPanel 上（mixin）。

为什么需要这一层：Agent 面板从「一个目标」变成「多目标 + 列表」之后，外壳
（mmpc9030/tab.py）、回归测试（tests/gui_smoke.py）与截图脚本
（tools/dev/shot_agent.py）仍然按 AgentPanel 上的老名字取控件与页签——
_pages / agent_nb / cmd_page / files_page / log_page / lbl_pages / split /
prog / lbl_xfer / agent / session，以及 _new_page / _close_current / xfer_*。

这些名字必须有落点，但它们既不属于「目标管理」也不属于「投放编排」，塞在
AgentPanel 里只会让那个类继续膨胀，所以单独做成 mixin。

约定：宿主必须保证 self._view 是当前的 TargetView。面板启动时就会建一个空目标
（列表不能为空，门面属性都挂在当前目标上），所以这里只在极端时序（正在销毁）
读不到目标，遇到就返回 None 或什么都不做。
"""


class CurrentTargetFacade(object):
    """把子页与连接相关的成员转发到当前目标。"""

    # ---- 页签与容器 ----
    @property
    def _pages(self):
        return self._view._pages if self._view is not None else []

    @property
    def agent_nb(self):
        return self._view.agent_nb if self._view is not None else None

    @property
    def page_tabs(self):
        """自绘页签条（1.28.3 起取代 ttk.Notebook；agent_nb 是它的兼容名）。"""
        return self._view.page_tabs if self._view is not None else None

    @property
    def overview_page(self):
        """信息概览页（固定第一个页签，不可关闭）。"""
        return self._view.overview_page if self._view is not None else None

    @property
    def cmd_page(self):
        return self._view.cmd_page if self._view is not None else None

    @property
    def files_page(self):
        return self._view.files_page if self._view is not None else None

    @property
    def log_page(self):
        return self._view.log_page if self._view is not None else None

    @property
    def lbl_pages(self):
        return self._view.lbl_pages if self._view is not None else None

    @property
    def split(self):
        return self._view.split if self._view is not None else None

    # ---- 顶部执行方主机列表 ----
    def _notify_bar(self):
        """顶部执行方的远端主机下拉实时同步远程控制页的已连接目标。"""
        bar = getattr(self.app, "globalbar", None)
        if bar is not None:
            try:
                bar.refresh()
            except Exception:            # noqa: BLE001 - 顶部栏同步失败不该影响连接
                pass

    # ---- 传输进度 ----
    @property
    def prog(self):
        return self._view.prog if self._view is not None else None

    @property
    def lbl_xfer(self):
        return self._view.lbl_xfer if self._view is not None else None

    @property
    def _xfer_hide_id(self):
        return self._view._xfer_hide_id if self._view is not None else None

    # ---- 连接 ----
    @property
    def agent(self):
        return self._view.agent if self._view is not None else None

    @agent.setter
    def agent(self, value):
        if self._view is not None:
            self._view.agent = value

    @property
    def session(self):
        return self._view.session if self._view is not None else None

    @session.setter
    def session(self, value):
        if self._view is not None:
            self._view.session = value

    # ---- 子页装配相关的方法 ----
    def _new_page(self, kind, select=True):
        if self._view is not None:
            return self._view._new_page(kind, select=select)
        return None

    def _current_page(self, kind=None):
        if self._view is not None:
            return self._view._current_page(kind)
        return None

    def _close_current(self, index=None):
        if self._view is not None:
            return self._view._close_current(index)
        return False

    def ensure_page(self, kind):
        """取该类页签的第一个，没有就补一个（外壳按老名字取终端/文件页）。"""
        if self._view is not None:
            return self._view.ensure_page(kind)
        return None

    def xfer_start(self, text):
        if self._view is not None:
            self._view.xfer_start(text)

    def xfer_done(self, text):
        if self._view is not None:
            self._view.xfer_done(text)

    def progress(self, done, total):
        if self._view is not None:
            self._view.progress(done, total)

    def _cancel_xfer_hide(self):
        if self._view is not None:
            self._view._cancel_xfer_hide()

    def _xfer_hide(self):
        if self._view is not None:
            self._view._xfer_hide()


__all__ = ["CurrentTargetFacade"]
