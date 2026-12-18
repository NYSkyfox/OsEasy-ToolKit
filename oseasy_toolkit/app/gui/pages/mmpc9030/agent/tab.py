# -*- coding: utf-8 -*-
"""SYSTEM Agent 页外壳：动作栏 + 投放配置 + 目标列表 + 每个目标一套工作区。

四层结构对应界面四层：

    Mmpc9030Tab      9030 页（Notebook：命令页 + Agent 页）
      AgentPanel     ← 本文件：动作栏 + 目标编排（投给谁 / 显示谁 / 断开谁）
        DeployForm   ← deployform.py：端口 / 模式 / 解释器 / 等待（默认收起）
        TargetList   ← targetlist.py：左侧「已连接目标」
        TargetView   ← targetview.py：一个目标的页签 / 日志 / 进度 / 连接
          命令终端 | 文件浏览             ← cmd.py / files.py

本类只做四件事：

  1. 装配：动作栏、配置条、目标列表、工作区栈；
  2. 目标编排：新建 / 切换 / 状态回写 / 移除；
  3. 投放：取一次 DeployForm.profile()，交给选中的 TargetView 去连；
  4. 当门面：把子页接口与「当前目标」的成员按老名字暴露出去
     （CurrentTargetFacade / ProbeMixin 两个 mixin，见各自文件）。

为什么拆：1.28.0 时本类一度有 764 行，六件事挤在一起——建栏、存偏好、管列表、
编排投放、做 PY 探测、当门面，改任何一处都得在一屏里先找位置。现在每个文件只回答
一个问题；回归测试与截图脚本仍按老名字取控件，转发都留在这里（见「配置控件转发」）。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.config import limits
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.cmd import PRESETS
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.deployform import DeployForm
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.elevui import ElevMixin
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.hubui import HubMixin
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.facade import CurrentTargetFacade
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.probeui import ProbeMixin
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.shutdownall import shutdown_targets
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.targetlist import TargetList
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.targetview import (
    STATE_CANCELLED, STATE_TEXT, TargetView)
#: 只做为替换点 re-export：回归测试把 tab.PyProbe 换成「立刻返回」的替身，
#: ProbeMixin 通过 _probe_factory() 取实现，因此替换继续生效。
from oseasy_toolkit.features.agent.probe import PyProbe  # noqa: F401
from oseasy_toolkit.features.agent.hub import AgentHub
from oseasy_toolkit.features.scan import scan as scan_lan
from oseasy_toolkit.config import agent as agent_cfg


class AgentPanel(HubMixin, ElevMixin, CurrentTargetFacade, ProbeMixin,
                 ttk.Frame):
    """SYSTEM Agent 面板：可以同时投多个目标，列表里点一行切换工作区。

    装配层（Mmpc9030Tab）注入三项共享依赖：
      log          9030 命令页的日志面板（关键事件在主页也留痕）
      auth_var     「已获授权」勾选变量（与命令页同一份授权状态，不复制）
      initial_host Agent 页「目标」初值（取命令页「目标/批量」的第一个）
    全局配置在 DeployForm 上；每目标的连接状态、页签、日志、进度条在各自 TargetView 里。
    """

    #: 命令终端的预设命令（外部脚本可能直接读取，保留在类上）
    AGENT_PRESETS = PRESETS

    def __init__(self, parent, app, log, auth_var, initial_host=""):
        ttk.Frame.__init__(self, parent)
        self.app = app
        self.log = log
        self.v_auth = auth_var
        self._initial_host = initial_host
        self._targets = []          # [TargetView]，按创建顺序
        self._seq = 0
        self._view = None           # 当前显示的目标
        #: 共享投放通道（1.29.0）：所有目标共用一个脚本服务与一个反连端口
        self.hub = None
        self._batch_active = False
        self._build()

    # ================================================================ 装配
    def _build(self):
        self._build_action_bar()
        self.form = DeployForm(self, self.app, on_probe=self.probe_python,
                               on_log=self.alog)
        self.form.grid(row=1, column=0, sticky="we", pady=(4, 0))
        self._build_workspace()
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)

    def _build_action_bar(self):
        """一行只放「每次都要用」的东西：目标、投放、取消、断开、状态、授权。

        端口 / 模式 / 解释器这类「配一次就不动」的收在 DeployForm 里，默认收起。
        """
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="we")
        self.bar = bar
        ttk.Label(bar, text="目标").grid(row=0, column=0, sticky="w", padx=(0, 4))
        self.v_ahost = tk.StringVar(value=self._initial_host)
        self.e_ahost = ttk.Entry(bar, textvariable=self.v_ahost, width=16)
        self.e_ahost.grid(row=0, column=1, sticky="w")
        self.e_ahost.bind("<Return>", lambda _e: self.deploy())
        self.btn_deploy = ttk.Button(bar, text="投放 Agent", command=self.deploy)
        self.btn_deploy.grid(row=0, column=2, padx=(6, 0))
        # 批量连接：打开扫描对话框，勾选要连的设备（1.31.0，取代「一键全部」）
        self.btn_deploy_all = ttk.Button(bar, text="批量连接", width=10,
                                         command=self.batch_connect)
        self.btn_deploy_all.grid(row=0, column=3, padx=(4, 0))
        self.btn_cancel = ttk.Button(bar, text="取消", width=6,
                                     command=self.cancel_deploy, state="disabled")
        self.btn_cancel.grid(row=0, column=4, padx=(4, 0))
        self.btn_bye = ttk.Button(bar, text="断开当前", width=9,
                                  command=self.disconnect, state="disabled")
        self.btn_bye.grid(row=0, column=5, padx=(4, 0))
        self.btn_cancel.grid_remove()      # 平时不占位
        # 提权自检：只读地取身份/管理员/SYSTEM/构建号，并给出 CVE-2026-69451 判定
        self.btn_elev = ttk.Button(bar, text="提权自检", width=10,
                                   command=self.elev_check)
        self.btn_elev.grid(row=0, column=6, padx=(4, 0))
        # 借 CVE-2026-69451 的 PoC 把一条命令提到 SYSTEM（需要 tools/payloads/ 里有 PoC）
        self.btn_elev_run = ttk.Button(bar, text="SYSTEM 执行", width=11,
                                       command=self.elev_run)
        self.btn_elev_run.grid(row=0, column=7, padx=(4, 0))
        self.lbl_state = ttk.Label(bar, text="● 未连接", foreground="#666666")
        self.lbl_state.grid(row=0, column=8, padx=(12, 0), sticky="w")
        ttk.Checkbutton(bar, text="已获授权", variable=self.v_auth).grid(
            row=0, column=9, padx=(12, 0))
        bar.columnconfigure(8, weight=1)

    def _build_workspace(self):
        """主区：左侧目标列表 + 右侧工作区栈（每目标一个 TargetView）。"""
        outer = ttk.Panedwindow(self, orient="horizontal")
        outer.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        self.outer = outer
        self.target_list = TargetList(outer, on_pick=self._on_pick_target,
                                      on_disconnect=self.disconnect,
                                      on_close=self.close_current,
                                      on_disconnect_all=self.disconnect_all)
        right = ttk.Frame(outer)
        self.stack = right
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)
        outer.add(self.target_list, weight=0)
        outer.add(right, weight=1)
        self._new_target()

    # ============================================================ 目标列表
    def _new_target(self, host=""):
        """新建一个目标条目并切过去（每次投放都可能有新目标）。"""
        self._seq += 1
        iid = "t%d" % self._seq
        view = TargetView(self.stack, self, host=host)
        view.iid = iid
        view.grid(row=0, column=0, sticky="nsew")
        self._targets.append(view)
        self.target_list.add(iid, view.label(), STATE_TEXT[view.state], "")
        self._select_target(iid, force=True)
        self._notify_bar()
        return view

    def _find(self, iid):
        return next((one for one in self._targets if one.iid == iid), None)

    def _select_target(self, iid, force=False):
        """切换右侧显示的目标（其余 TargetView 收起但不销毁，状态全部保留）。"""
        view = self._find(iid)
        if view is None:
            return
        if self._view is view and not force:
            self._on_view_state(view)
            return
        self._view = view
        for one in self._targets:
            if one is view:
                one.grid()
            else:
                one.grid_remove()
        self.target_list.select(iid)
        self._on_view_state(view)

    def _on_pick_target(self, iid):
        self._select_target(iid)

    def _sync_row(self, view):
        """把某个目标的状态写回列表行（状态文字 + 实际端口）。"""
        if not view.iid:
            return
        self.target_list.update_row(view.iid, view.label(),
                                    STATE_TEXT.get(view.state, ""),
                                    view.ports_text())
        self._on_view_state(view)
        self._notify_bar()

    def _on_view_state(self, view):
        """目标状态变化：当前目标的文字同步到顶部栏，按钮按需启用。"""
        if view is not self._view:
            return
        self._refresh_buttons()
        try:
            self.lbl_state.config(text=view.state_text,
                                  foreground=view.state_colour)
        except tk.TclError:
            pass

    def _refresh_buttons(self):
        view = self._view
        deploying = bool(view is not None and view._deploying)
        # session 现在指向共享通道（所有目标同一个），不能再用它代表「这个目标已连」
        connected = bool(view is not None and (view.online or view._deploying))
        self._show_cancel(deploying)
        try:
            self.btn_cancel.config(state="normal" if deploying else "disabled")
            self.btn_bye.config(state="normal" if connected else "disabled")
            self.btn_deploy_all.config(
                state="disabled" if self._batch_active else "normal")
        except tk.TclError:
            pass

    def _show_cancel(self, flag):
        """取消按钮只在投放过程中出现（不占常驻宽度）。"""
        try:
            if flag:
                self.btn_cancel.grid()
            else:
                self.btn_cancel.grid_remove()
        except tk.TclError:
            pass

    def _remove_target(self, view):
        idx = self._targets.index(view)
        self.target_list.remove(view.iid)
        self._targets.remove(view)
        view.shutdown()
        try:
            view.destroy()
        except tk.TclError:
            pass
        if not self._targets:
            self._new_target()      # 列表不能空：门面属性都挂在当前目标上
            return
        nxt = self._targets[min(idx, len(self._targets) - 1)]
        self._view = None           # 强制走一次真正的切换
        self._select_target(nxt.iid, force=True)
        self._notify_bar()

    # ============================================================ 投放编排
    def _pick_deploy_target(self, host):
        """决定这次投放落到哪个目标：同地址复用已有视图，避免两个视图抢一条连接。

        规则：

          1. 已有同地址的空闲视图 → 复用它（保留页签与历史）；
          2. 已有同地址的在线/在投视图 → 也复用它（deploy 会提示「已在线」并拒绝，
             不再为同一台机器再建第二个视图——两个视图匹配同一条回连会互相顶掉）；
          3. 当前目标是「还没填地址」的空闲占位 → 改填地址后复用；
          4. 否则新建。
        """
        target = (host or "").strip()
        for one in self._targets:
            if (one.host or "").strip() == target and not one.busy:
                return one
        for one in self._targets:
            if (one.host or "").strip() == target:
                return one
        view = self._view
        if view is not None and not view.busy and not (view.host or "").strip():
            if view.host != host:
                view.host = host
                self._sync_row(view)
            return view
        return self._new_target(host)

    def deploy(self):
        if not self.v_auth.get():
            self.log.log("投放 Agent 需勾选「已获授权」", "err")
            return
        host = self.v_ahost.get().strip()
        if not host:
            self.log.log("请先填写目标 IP", "err")
            return
        ports = self.form.ports()
        if ports is None:
            self.log.log("端口必须是整数", "err")
            return
        limit = limits.AGENT_MAX_TARGETS
        if len([one for one in self._targets if one.busy]) >= limit:
            self.log.log("同时在线的目标已达上限 %d 个，请先断开一个再投"
                         % limit, "warn")
            return
        self.form.remember()
        plan = self.form.profile()
        plan.update(ports)
        plan["host"] = host
        plan["ip"] = self.app.local_ip()
        self._pick_deploy_target(host).deploy(plan)
        self._refresh_buttons()

    def cancel_deploy(self):
        if self._view is not None:
            self._view.cancel_deploy()

    def disconnect(self):
        """断开当前选中的目标（其余目标的会话不受影响）。"""
        if self._view is not None:
            self._view.disconnect()

    def disconnect_all(self):
        """断开全部目标，但保留列表里的条目（方便再点投放重连）。"""
        for view in list(self._targets):
            if view.busy or view.agent is not None:
                view.disconnect()
        self._refresh_buttons()

    def close_current(self):
        """关闭当前目标：先断开，再把它的页签 / 日志 / 服务全部收掉。"""
        view = self._view
        if view is None:
            return
        if view.busy or view.agent is not None or view.session is not None:
            view.disconnect()
        self._remove_target(view)

    def _agent_ready(self, agent):
        """外部（截图脚本 / 回归测试）把一条已建立的连接塞进当前目标。"""
        if self._view is not None:
            self._view._agent_ready(agent)

    def _probe_factory(self):
        """PY 探测用哪个实现（回归测试替换 tab.PyProbe 即可生效）。"""
        return PyProbe

    # ==================================================== 子页注入的 host 接口
    def alog(self, text, tag="info"):
        """面板级日志：落到当前目标的会话日志；没有目标时落到 9030 页日志。"""
        if self._view is not None:
            self._view.alog(text, tag)
        else:
            self.log.log(text, tag)

    def note(self, text, tag="info"):
        """关键事件也写进 9030 命令页日志（页面不在前台时仍能事后翻到）。"""
        try:
            self.log.log(text, tag)
        except Exception:            # noqa: BLE001
            pass

    def ask(self, title, prompt, initial=""):
        """单行输入框。用自绘的 ttk 输入框，simpledialog 的老式方角控件与整页风格不搭。

        外部脚本会整体替换本方法（mmpc9030/tab.py 的 _ask setter），子页通过
        TargetView.ask 转发到这里，因此替换对所有目标同时生效。
        """
        from oseasy_toolkit.app.gui.common.widgets import ask_text
        return ask_text(self.winfo_toplevel(), title, prompt, initial=initial)

    def confirm(self, text):
        return self.app.confirm(text)

    # ============================================ 配置控件转发（在 DeployForm 上）
    # 外壳（mmpc9030/tab.py）与回归测试按 AgentPanel 上的老名字取控件，这里统一转发。
    v_adv = property(lambda self: self.form.v_adv)
    chk_adv = property(lambda self: self.form.chk_adv)
    adv = property(lambda self: self.form.adv)
    lbl_summary = property(lambda self: self.form.lbl_summary)
    v_auto_port = property(lambda self: self.form.v_auto_port)
    v_http = property(lambda self: self.form.v_http)
    v_rev = property(lambda self: self.form.v_rev)
    v_wait = property(lambda self: self.form.v_wait)
    e_http = property(lambda self: self.form.e_http)
    e_rev = property(lambda self: self.form.e_rev)
    e_wait = property(lambda self: self.form.e_wait)
    v_mode = property(lambda self: self.form.v_mode)
    cb_mode = property(lambda self: self.form.cb_mode)
    v_interp = property(lambda self: self.form.v_interp)
    cb_interp = property(lambda self: self.form.cb_interp)
    v_py_exe = property(lambda self: self.form.v_py_exe)
    e_py_exe = property(lambda self: self.form.e_py_exe)
    btn_probe = property(lambda self: self.form.btn_probe)
    v_ps_fallback = property(lambda self: self.form.v_ps_fallback)
    chk_ps_fallback = property(lambda self: self.form.chk_ps_fallback)
    lbl_exe_hint = property(lambda self: self.form.lbl_exe_hint)
    # 目标列表控件（mmpc9030 的 tree_targets / btn_all_bye / btn_close_target）
    tree_targets = property(lambda self: self.target_list.tree)
    btn_all_bye = property(lambda self: self.target_list.button_all_bye)
    btn_close_target = property(lambda self: self.target_list.button_close)

    def _toggle_adv(self):
        self.form._toggle_adv()

    def _update_summary(self):
        self.form._update_summary()

    def _mode_changed(self, _evt=None):
        self.form._mode_changed(_evt)

    def _mode(self):
        return self.form.mode()

    def _py_exe(self):
        return self.form.py_exe()

    def _toggle_ports(self):
        self.form._toggle_ports()

    # ================================================================ 退出
    def shutdown(self):
        """退出钩子：先让每个目标发 BYE（脚本清理退出），再关共享通道。

        正常关闭工具箱走这里：目标端脚本收到 BYE 后会删掉自己（内存执行则直接退出）。
        异常退出（任务管理器结束/闪退）根本走不到这里，脚本保活并继续重连，
        下次打开工具箱时由它主动敲门。
        """
        # 并发关闭：串行关 100 台要等 100×2 秒（实现见 shutdownall.py）
        shutdown_targets(self._targets, self.alog, limits.SHUTDOWN_BUDGET_S)
        if self.hub is not None:
            try:
                self.hub.stop()
            except Exception:          # noqa: BLE001
                pass
            self.hub = None


__all__ = ["AgentPanel"]
