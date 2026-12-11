# -*- coding: utf-8 -*-
"""9030 页：只剩命令页（1.29.1 起 SYSTEM Agent 拆到独立的「远程控制」页）。

为什么拆：Agent 已经不是「9030 命令的附属功能」了 —— 它有自己的共享通道、多目标
编排、断线恢复，后续还要给工具箱**所有**功能提供「在远端执行」的能力。挂在 9030
的子页签里既不好找，也让两条互不相干的链路互相拖累（拆开后 9030 页不再 import
整个 agent 包，启动更快）。

本类保留全部旧名字做转发：gui_smoke 与 tools/dev/ 的截图脚本按 app.mmpc.agent_panel
这类路径取控件，所以 nb 指向**顶层** notebook、agent_tab 指向「远程控制」页 ——
老写法 tab.nb.select(tab.agent_tab) 仍然表示「切到 Agent 页」。
"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.forward import ForwardMixin
from oseasy_toolkit.app.gui.pages.mmpc9030.pane import _Mmpc9030Pane


class _LazyAgentPresets(object):
    """AGENT_PRESETS 的惰性描述符：9030 页不再为了它 import 整个 agent 包。"""

    def __get__(self, obj, owner=None):
        from oseasy_toolkit.app.gui.pages.mmpc9030.agent.cmd import PRESETS
        return PRESETS


class Mmpc9030Tab(ForwardMixin, ttk.Frame):
    """9030 命令页 + 旧名字转发（Agent 相关的一切转发到「远程控制」页）。"""

    # 命令终端的预设命令（gui_smoke 直接读 atab.AGENT_PRESETS）
    AGENT_PRESETS = _LazyAgentPresets()

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.pane = _Mmpc9030Pane(self, app)
        self.pane.pack(fill="both", expand=True)

    # ---- 兼容层：顶层 notebook 与「远程控制」页 ----------------------------
    @property
    def nb(self):
        """顶层 notebook。旧代码把它当内层用：nb.select(agent_tab) 语义不变。"""
        return self.app.nb

    @property
    def agent_tab(self):
        """「远程控制」顶级页（访问即建页，与 app.remote 同一个对象）。"""
        return self.app.materialize("remote")

    @property
    def agent_panel(self):
        """Agent 面板（在「远程控制」页里）。"""
        return self.agent_tab.agent_panel

    def shutdown(self):
        """退出钩子：先停命令页的预设组合，再停远程控制页（若已建）。"""
        self.pane.shutdown()
        remote = self.app.built_page("remote")
        if remote is not None:
            remote.shutdown()

    # ================= 命令页属性（转发到 pane） =================
    # 显式 property 取代原来的别名表与 setattr 复制：静态可查、IDE 可跳转、可单点修改。
    v_target = property(lambda self: self.pane.v_target)          # 目标/批量（同一变量）
    v_batch = property(lambda self: self.pane.v_batch)            # 旧名：批量目标
    v_host = property(lambda self: self.pane.v_host)              # 旧名：单发目标
    v_workers = property(lambda self: self.pane.v_workers)        # 批量并发
    v_auth = property(lambda self: self.pane.v_auth)              # 「已获授权」
    v_want = property(lambda self: self.pane.v_want)              # 「等待回包」
    e_target = property(lambda self: self.pane.e_target)
    e_workers = property(lambda self: self.pane.e_workers)
    lbl_batch = property(lambda self: self.pane.lbl_batch)
    table = property(lambda self: self.pane.table)
    form_holder = property(lambda self: self.pane.form_holder)
    preview = property(lambda self: self.pane.preview)
    v_preview = property(lambda self: self.pane.v_preview)
    lbl_size = property(lambda self: self.pane.lbl_size)
    log = property(lambda self: self.pane.log)
    preset_buttons = property(lambda self: self.pane.preset_buttons)
    btn_preset_stop = property(lambda self: self.pane.btn_preset_stop)

    @property
    def form(self):
        """当前命令的表单容器（每次选命令都会重建，所以用属性代理）。"""
        return self.pane.form

    @property
    def current(self):
        """当前命令（同上，随选择变化）。"""
        return self.pane.current

    # ================= Agent 面板属性（转发到 AgentPanel） =================
    agent_nb = property(lambda self: self.agent_panel.agent_nb)
    # 1.28.3：工作区页签栏（自绘）。page_tabs 是本名，agent_nb 是兼容名
    page_tabs = property(lambda self: self.agent_panel.page_tabs)
    overview_page = property(lambda self: self.agent_panel.overview_page)
    lbl_pages = property(lambda self: self.agent_panel.lbl_pages)
    v_ahost = property(lambda self: self.agent_panel.v_ahost)
    v_mode = property(lambda self: self.agent_panel.v_mode)
    cb_mode = property(lambda self: self.agent_panel.cb_mode)
    v_interp = property(lambda self: self.agent_panel.v_interp)
    cb_interp = property(lambda self: self.agent_panel.cb_interp)
    # 目标机 python 的绝对路径与探测（PY 模式在 SYSTEM 里常找不到 PATH 上的 python）
    v_py_exe = property(lambda self: self.agent_panel.v_py_exe)
    e_py_exe = property(lambda self: self.agent_panel.e_py_exe)
    btn_probe = property(lambda self: self.agent_panel.btn_probe)
    lbl_exe_hint = property(lambda self: self.agent_panel.lbl_exe_hint)
    v_ps_fallback = property(lambda self: self.agent_panel.v_ps_fallback)
    chk_ps_fallback = property(lambda self: self.agent_panel.chk_ps_fallback)
    v_auto_port = property(lambda self: self.agent_panel.v_auto_port)
    v_http = property(lambda self: self.agent_panel.v_http)
    v_rev = property(lambda self: self.agent_panel.v_rev)
    v_wait = property(lambda self: self.agent_panel.v_wait)
    # 1.26.0：端口信息改成折叠区的摘要行（不再单独占一个 label）
    lbl_summary = property(lambda self: self.agent_panel.lbl_summary)
    chk_adv = property(lambda self: self.agent_panel.chk_adv)
    adv = property(lambda self: self.agent_panel.adv)
    v_adv = property(lambda self: self.agent_panel.v_adv)
    split = property(lambda self: self.agent_panel.split)
    e_ahost = property(lambda self: self.agent_panel.e_ahost)
    btn_deploy = property(lambda self: self.agent_panel.btn_deploy)
    btn_cancel = property(lambda self: self.agent_panel.btn_cancel)
    btn_bye = property(lambda self: self.agent_panel.btn_bye)
    lbl_state = property(lambda self: self.agent_panel.lbl_state)
    out_text = property(lambda self: self.agent_panel.ensure_page("cmd").out_text)
    tree_files = property(lambda self: self.agent_panel.ensure_page("files").tree)
    e_path = property(lambda self: self.agent_panel.ensure_page("files").e_path)
    v_remote_path = property(lambda self: self.agent_panel.ensure_page("files").v_remote_path)
    lbl_files = property(lambda self: self.agent_panel.ensure_page("files").lbl)
    alog = property(lambda self: self.agent_panel.alog)
    prog = property(lambda self: self.agent_panel.prog)
    lbl_xfer = property(lambda self: self.agent_panel.lbl_xfer)
    v_preset = property(lambda self: self.agent_panel.ensure_page("cmd").v_preset)
    cb_preset = property(lambda self: self.agent_panel.ensure_page("cmd").cb_preset)
    v_cmd = property(lambda self: self.agent_panel.ensure_page("cmd").v_cmd)
    e_cmd = property(lambda self: self.agent_panel.ensure_page("cmd").e_cmd)
    e_http = property(lambda self: self.agent_panel.e_http)
    e_rev = property(lambda self: self.agent_panel.e_rev)
    e_wait = property(lambda self: self.agent_panel.e_wait)
    # ---- 多目标（1.28.0）：左侧目标列表与当前目标的工作区 ----
    tree_targets = property(lambda self: self.agent_panel.tree_targets)
    btn_all_bye = property(lambda self: self.agent_panel.btn_all_bye)
    btn_close_target = property(lambda self: self.agent_panel.btn_close_target)
    outer = property(lambda self: self.agent_panel.outer)
    log_page = property(lambda self: self.agent_panel.log_page)
    targets = property(lambda self: self.agent_panel._targets)
    agent_files_tab = property(lambda self: self.agent_panel.files_page)
    _hist = property(lambda self: self.agent_panel.ensure_page("cmd")._hist)
    _entries = property(lambda self: self.agent_panel.ensure_page("files")._entries)
    _cur_path = property(lambda self: self.agent_panel.ensure_page("files")._cur_path)

    @property
    def agent(self):
        """当前在线的 Agent 连接（由 Agent 面板持有）。"""
        return self.agent_panel.agent

    @agent.setter
    def agent(self, value):
        self.agent_panel.agent = value

    @property
    def session(self):
        """投放用的 AgentSession（由 Agent 面板持有）。"""
        return self.agent_panel.session

    @session.setter
    def session(self, value):
        self.agent_panel.session = value

    @property
    def _ask(self):
        """输入框对话框（外部脚本会整体替换它，所以必须可写）。

        实际实现是 AgentPanel.ask()；赋值时整体换掉那个方法，
        子页通过 host.ask(...) 调用，因此替换对所有子页同时生效。
        """
        return self.agent_panel.ask

    @_ask.setter
    def _ask(self, value):
        self.agent_panel.ask = value



    # ================= 命令页方法（转发到 pane） =================

















    # ================= Agent 面板方法（转发到 AgentPanel） =================








    # ---- 多目标（1.28.0）----
    @property
    def current_target(self):
        """左侧选中的目标（TargetView）；没有目标时返回 None。"""
        return self.agent_panel._view





    # ---- 文件浏览（实现在 AgentPanel.files_page）----
    # 拆分后文件操作搬到了 files_page，AgentPanel 上不再有这些方法。
    # 这一层是兼容门面：旧调用点（外部脚本、回归测试）按 9030 页取名字，
    # 必须继续可用，所以逐条转发到真正持有实现的子页。











    # ---- 命令终端（实现在 AgentPanel.cmd_page）----



