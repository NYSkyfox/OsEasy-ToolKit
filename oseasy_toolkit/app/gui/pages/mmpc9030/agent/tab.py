# -*- coding: utf-8 -*-
"""SYSTEM Agent 页外壳：投放栏 + 已连接目标列表 + 每个目标一套工作区。

三层结构对应界面三层：

    Mmpc9030Tab        9030 页（Notebook：命令页 + Agent 页）
      AgentPanel       ← 本文件：全局投放栏 + 目标列表 + 工作区栈
        TargetView     ← targetview.py：一个目标的页签 / 日志 / 进度 / 连接
          命令终端 | 文件浏览                ← cmd.py / files.py

为什么这样分：一个 AgentListener 只接第一个反连（见 listener._accept），所以
「同时连多台」必须是每台一份「脚本 HTTP 服务 + 反连监听」，那是 TargetView 的
事；本类只决定「投给谁、显示谁、断开谁」，并把全局配置（端口 / 模式 / 解释器）
集中在一处，避免每个目标各填一遍。

本类同时是子页与旧调用路径的门面：子页拿到的是 TargetView（host 接口一致），
而 mmpc9030/tab.py、gui_smoke、tools/dev/shot_agent.py 仍按 AgentPanel 上的
属性名取控件——那些属性在这里统一代理到「当前选中的目标」。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.config import agent as agent_cfg
from oseasy_toolkit.config import limits
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.cmd import PRESETS
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.targetview import (
    STATE_TEXT, TargetView)
from oseasy_toolkit.features.agent import templates_py as AP
from oseasy_toolkit.features.agent.probe import PyProbe, interpret
from oseasy_toolkit.features.udp import mmpc9030 as S
from oseasy_toolkit.features.preferences import settings as prefs


class AgentPanel(ttk.Frame):
    """SYSTEM Agent 面板：可以同时投多个目标，列表里点一行切换工作区。

    装配层（Mmpc9030Tab）注入三项共享依赖：
      log          9030 命令页的日志面板（关键事件在主页也留痕）
      auth_var     「已获授权」勾选变量（与命令页同一份授权状态，不复制）
      initial_host Agent 页「目标」初值（取命令页「目标/批量」的第一个）
    全局配置（端口/模式/解释器/等待）留在这里；每目标的连接状态、页签、日志、
    进度条都在各自的 TargetView 里。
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
        self._build()

    # ================================================================ 构建
    def _build(self):
        self._build_deploy_bar()
        self._build_workspace()
        self.rowconfigure(3, weight=1)
        self.columnconfigure(0, weight=1)

    def _build_workspace(self):
        """主区：左侧目标列表 + 右侧工作区栈（每目标一个 TargetView）。"""
        outer = ttk.Panedwindow(self, orient="horizontal")
        outer.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        self.outer = outer

        left = ttk.Labelframe(outer, text="已连接目标", padding=(4, 2))
        self.left_box = left
        tree = ttk.Treeview(left, columns=("state", "ports"),
                            show="tree headings", selectmode="browse", height=8)
        tree.heading("#0", text="目标")
        tree.heading("state", text="状态")
        tree.heading("ports", text="端口 脚本/反连")
        tree.column("#0", width=104, stretch=True)
        tree.column("state", width=84, stretch=False, anchor="w")
        tree.column("ports", width=116, stretch=False, anchor="w")
        tree.pack(fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", self._on_pick_target)
        tree.bind("<Button-3>", self._target_menu)
        self.tree_targets = tree

        btns = ttk.Frame(left)
        btns.pack(fill="x", pady=(4, 0))
        self.btn_all_bye = ttk.Button(btns, text="全部断开", width=9,
                                      command=self.disconnect_all)
        self.btn_all_bye.pack(side="left")
        self.btn_close_target = ttk.Button(btns, text="关闭目标", width=9,
                                           command=self.close_current)
        self.btn_close_target.pack(side="right")

        right = ttk.Frame(outer)
        self.stack = right
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)
        outer.add(left, weight=0)
        outer.add(right, weight=1)
        self._new_target()

    def _build_deploy_bar(self):
        """顶部命令栏 + 可折叠的高级设置。

        布局原则：
          * 一行只放「每次都要用」的东西：目标、投放、断开、状态、授权；
          * 端口/模式/解释器这类「配一次就不动」的收进折叠区，默认收起，
            收起时用一行摘要交代现状，不让人猜现在是什么配置；
          * 「取消」只在投放过程中出现，平时不占位；
          * 长说明（IEX 兼容性、端口挑选规则）交给底部提示条，不在界面上常驻。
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
        self.btn_cancel = ttk.Button(bar, text="取消", width=6,
                                     command=self.cancel_deploy, state="disabled")
        self.btn_cancel.grid(row=0, column=3, padx=(4, 0))
        self.btn_bye = ttk.Button(bar, text="断开当前", width=9,
                                  command=self.disconnect, state="disabled")
        self.btn_bye.grid(row=0, column=4, padx=(4, 0))
        self.btn_cancel.grid_remove()      # 平时不占位
        self.lbl_state = ttk.Label(bar, text="● 未连接", foreground="#666666")
        self.lbl_state.grid(row=0, column=5, padx=(12, 0), sticky="w")
        ttk.Checkbutton(bar, text="已获授权", variable=self.v_auth).grid(
            row=0, column=6, padx=(12, 0))
        bar.columnconfigure(5, weight=1)

        # ---- 折叠开关 + 摘要 ----
        head = ttk.Frame(self)
        head.grid(row=1, column=0, sticky="we", pady=(4, 0))
        self.v_adv = tk.BooleanVar(value=False)
        self.chk_adv = ttk.Checkbutton(head, text="高级设置", variable=self.v_adv,
                                       command=self._toggle_adv)
        self.chk_adv.pack(side="left")
        self.lbl_summary = ttk.Label(head, text="", foreground="#666666")
        self.lbl_summary.pack(side="left", padx=(10, 0))

        # ---- 折叠区：端口 / 模式 / 解释器 ----
        adv = ttk.Frame(self)
        adv.grid(row=2, column=0, sticky="we", pady=(4, 0))
        self.adv = adv

        line1 = ttk.Frame(adv)
        line1.pack(fill="x")
        self.v_auto_port = tk.BooleanVar(value=True)
        ttk.Checkbutton(line1, text="自动端口", variable=self.v_auto_port,
                        command=self._toggle_ports).pack(side="left")
        # 出厂默认值在 config/agent.py；用户改过的值存 prefs.json，prefs 优先
        self.v_http = tk.StringVar(
            value=str(prefs.get("http_port", "") or agent_cfg.HTTP_PORT_DEFAULT))
        self.v_rev = tk.StringVar(
            value=str(prefs.get("rev_port", "") or agent_cfg.REV_PORT_DEFAULT))
        self.v_wait = tk.StringVar(
            value=str(prefs.get("wait_s", "") or agent_cfg.WAIT_S_DEFAULT))
        ttk.Label(line1, text="脚本HTTP").pack(side="left", padx=(12, 2))
        self.e_http = ttk.Entry(line1, textvariable=self.v_http, width=6)
        self.e_http.pack(side="left")
        ttk.Label(line1, text="反连").pack(side="left", padx=(10, 2))
        self.e_rev = ttk.Entry(line1, textvariable=self.v_rev, width=6)
        self.e_rev.pack(side="left")
        ttk.Label(line1, text="等待(秒)").pack(side="left", padx=(10, 2))
        self.e_wait = ttk.Entry(line1, textvariable=self.v_wait, width=5)
        self.e_wait.pack(side="left")

        line2 = ttk.Frame(adv)
        line2.pack(fill="x", pady=(4, 0))
        ttk.Label(line2, text="目标端模式").pack(side="left", padx=(0, 4))
        self.v_mode = tk.StringVar(
            value=str(prefs.get("mode", "") or agent_cfg.TARGET_MODE_DEFAULT))
        self.cb_mode = ttk.Combobox(line2, textvariable=self.v_mode,
                                    values=list(agent_cfg.MODE_CHOICES),
                                    state="readonly", width=11)
        self.cb_mode.pack(side="left")
        self.cb_mode.bind("<<ComboboxSelected>>", self._mode_changed)
        ttk.Label(line2, text="解释器").pack(side="left", padx=(10, 4))
        self.v_interp = tk.StringVar(
            value=str(prefs.get("interp", "") or agent_cfg.INTERP_DEFAULT))
        self.cb_interp = ttk.Combobox(line2, textvariable=self.v_interp,
                                      values=list(AP.PY_INTERPS), state="disabled",
                                      width=9)
        self.cb_interp.pack(side="left")
        ttk.Label(line2, text="解释器路径").pack(side="left", padx=(10, 4))
        # 默认给机房镜像里 Python 3.8 的绝对路径：SYSTEM 账户解析不到用户目录、
        # 也不一定继承 PATH，留空时 PY 模式几乎必然失败（见 config/agent.py）。
        self.v_py_exe = tk.StringVar(
            value=str(prefs.get("py_exe", "") or agent_cfg.PY_EXE_DEFAULT))
        self.e_py_exe = ttk.Entry(line2, textvariable=self.v_py_exe)
        self.e_py_exe.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.btn_probe = ttk.Button(line2, text="探测", width=6,
                                    command=self.probe_python)
        self.btn_probe.pack(side="left")

        line3 = ttk.Frame(adv)
        line3.pack(fill="x", pady=(4, 0))
        # 默认关：换 Python 模式就是为了绕开 powershell 报毒，兜底里带 powershell
        # 会把同样的拦截请回来。需要时再手动勾。
        self.v_ps_fallback = tk.BooleanVar(
            value=bool(prefs.get("ps_fallback", agent_cfg.PS_FALLBACK_DEFAULT)))
        self.chk_ps_fallback = ttk.Checkbutton(
            line3, text="失败时回退 PowerShell（会重新引入 powershell 进程）",
            variable=self.v_ps_fallback)
        self.chk_ps_fallback.pack(side="left")
        self.lbl_exe_hint = ttk.Label(line3, text="", foreground="#666666")
        self.lbl_exe_hint.pack(side="left", padx=(10, 0))
        self.lbl_exe_hint.pack_forget()

        adv.grid_remove()                  # 默认收起
        for var in (self.v_http, self.v_rev, self.v_wait, self.v_auto_port,
                    self.v_interp, self.v_py_exe):
            var.trace_add("write", lambda *_a: self._update_summary())
        self._toggle_ports()
        self._mode_changed()

    # ---- 折叠与摘要 ----
    def _toggle_adv(self):
        if self.v_adv.get():
            self.adv.grid()
        else:
            self.adv.grid_remove()

    def _update_summary(self):
        """折叠区收起时，用一行交代「下一台投放会用什么配置」。

        实际端口属于每个目标（左侧列表的「端口」列），这里只讲配置本身，
        免得把「本次」和「下次」混成一句话。
        """
        if not hasattr(self, "lbl_summary"):
            return
        if self.v_auto_port.get():
            ports = "端口 自动"
        else:
            ports = "端口 脚本 %s / 反连 %s" % (self.v_http.get() or "?",
                                              self.v_rev.get() or "?")
        if self._mode() == "python":
            exe = self._py_exe()
            # 远端是 Windows，路径用反斜杠；os.path.basename 在 Linux 上只认 /，
            # 会把整条路径原样返回，摘要就被撑成一行长路径。
            name = (exe.replace(chr(92), "/").rsplit("/", 1)[-1] if exe
                    else (self.v_interp.get() or "auto"))
            detail = "Python · 解释器 %s" % name
        else:
            detail = "PowerShell"
        self.lbl_summary.config(
            text="%s · %s · 等待 %s 秒" % (ports, detail, self.v_wait.get() or "?"))

    def _show_cancel(self, flag):
        """取消按钮只在投放过程中出现（不占常驻宽度）。"""
        try:
            if flag:
                self.btn_cancel.grid()
            else:
                self.btn_cancel.grid_remove()
        except tk.TclError:
            pass

    # ============================================================ 目标列表
    def _new_target(self, host=""):
        """新建一个目标条目并切过去（每次投放都可能有新目标）。"""
        self._seq += 1
        iid = "t%d" % self._seq
        view = TargetView(self.stack, self, host=host)
        view.iid = iid
        view.grid(row=0, column=0, sticky="nsew")
        self._targets.append(view)
        self.tree_targets.insert("", "end", iid=iid, text=view.label(),
                                 values=(STATE_TEXT[view.state], ""))
        self._select_target(iid, force=True)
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
        try:
            if self.tree_targets.selection() != (iid,):
                self.tree_targets.selection_set(iid)
            self.tree_targets.focus(iid)
        except tk.TclError:
            pass
        self._on_view_state(view)

    def _on_pick_target(self, _event=None):
        sel = self.tree_targets.selection()
        if sel:
            self._select_target(sel[0])

    def _target_menu(self, event):
        """目标列表右键：断开 / 关闭 / 全部断开。"""
        try:
            iid = self.tree_targets.identify_row(event.y)
        except tk.TclError:
            return
        if not iid:
            return
        self._select_target(iid, force=True)
        view = self._find(iid)
        if view is None:
            return
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="断开此目标", command=self.disconnect)
        menu.add_separator()
        menu.add_command(label="关闭此目标", command=self.close_current)
        menu.add_command(label="全部断开", command=self.disconnect_all)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def _sync_row(self, view):
        """把某个目标的状态写回列表行（状态文字 + 实际端口）。"""
        if not view.iid:
            return
        try:
            self.tree_targets.item(view.iid, text=view.label(),
                                   values=(STATE_TEXT.get(view.state, ""),
                                           view.ports_text()))
        except tk.TclError:
            return
        self._on_view_state(view)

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
        connected = bool(view is not None
                         and (view.online or view.session is not None))
        self._show_cancel(deploying)
        try:
            self.btn_cancel.config(state="normal" if deploying else "disabled")
            self.btn_bye.config(state="normal" if connected else "disabled")
        except tk.TclError:
            pass

    # ============================================ 当前目标的门面（子页/测试用）
    @property
    def _pages(self):
        return self._view._pages if self._view is not None else []

    @property
    def agent_nb(self):
        return self._view.agent_nb if self._view is not None else None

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

    @property
    def prog(self):
        return self._view.prog if self._view is not None else None

    @property
    def lbl_xfer(self):
        return self._view.lbl_xfer if self._view is not None else None

    @property
    def _xfer_hide_id(self):
        return self._view._xfer_hide_id if self._view is not None else None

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

    # ---- 子页装配相关的方法：全部代理到当前目标 ----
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
            self._view._close_current(index)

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

    # ================================================================ 模式
    def _mode_changed(self, _evt=None):
        py = self.v_mode.get() == "Python"
        self.cb_interp.configure(state="readonly" if py else "disabled")
        for w in (getattr(self, "e_py_exe", None), getattr(self, "btn_probe", None),
                  getattr(self, "chk_ps_fallback", None)):
            if w is not None:
                try:
                    w.configure(state="normal" if py else "disabled")
                except tk.TclError:
                    pass
        # 长说明（IEX 兼容性、auto 的尝试顺序）已进 config/tooltips.py 的悬停说明，
        # 界面上只留状态摘要，不再常驻两行文字。
        if py:
            tip = ("SYSTEM 找不到 python 时先点「探测」；仍不行就填 python.exe "
                   "的绝对路径") if not self.v_py_exe.get().strip() else ""
            self._exe_hint(tip)
        else:
            self._exe_hint("")
        self._update_summary()

    def _exe_hint(self, tip, color="#b26a00"):
        """更新「解释器路径」下面的提示；空提示就整行撤掉。

        空 Label 也会占一行高度，一直 grid 着会在路径与下面的勾选框之间撑出一条
        空白带（1.23.1 beta 的截图里就有）。
        """
        self.lbl_exe_hint.config(text=tip or "", foreground=color)
        if tip:
            self.lbl_exe_hint.pack(side="left", padx=(10, 0))
        else:
            self.lbl_exe_hint.pack_forget()

    def _remember_fields(self, py_exe, interp):
        """把这一栏的输入记进 prefs，下次打开原样带回。

        以前这段写在「Python 模式」分支里，于是 PowerShell 模式下改的端口/等待从不保存；
        而且每次投放都无脑写 7 个键（每个键一次读改写盘）。现在两种模式都记，且只写
        真正变了的项。
        """
        wanted = {
            "mode": self.v_mode.get(),
            "interp": interp,
            "py_exe": py_exe,
            "ps_fallback": bool(self.v_ps_fallback.get()),
            "http_port": self.v_http.get(),
            "rev_port": self.v_rev.get(),
            "wait_s": self.v_wait.get(),
        }
        stored = prefs.load()
        changed = dict((key, value) for key, value in wanted.items()
                       if stored.get(key) != value)
        if not changed:
            return
        stored.update(changed)
        if not prefs.save(stored):
            self.alog("保存投放设置失败（偏好文件不可写？）：%s"
                      % "、".join(sorted(changed)), "warn")

    def _py_exe(self):
        return self.v_py_exe.get().strip()

    def _mode(self):
        return "python" if self.v_mode.get() == "Python" else "powershell"

    def _toggle_ports(self):
        state = "disabled" if self.v_auto_port.get() else "normal"
        for w in (self.e_http, self.e_rev):
            w.configure(state=state)

    # ============================================================ 投放与连接
    def _plan_ports(self):
        """把端口输入框读成 (http, rev)；0 表示自动。非法输入已由调用方拦下。"""
        if self.v_auto_port.get():
            return {"http": 0, "rev": 0}
        try:
            return {"http": int(self.v_http.get() or 8080),
                    "rev": int(self.v_rev.get() or 4444)}
        except ValueError:
            return {"http": 0, "rev": 0}

    def _pick_deploy_target(self, host):
        """决定这次投放落到哪个目标：复用空闲的当前目标，或新建一个。

        规则：当前目标「未连接且目标地址相同」就复用它（保留它的页签与历史，
        这就是「重连刚才那台」）；否则新建——多台并存靠这一步。
        """
        view = self._view
        if view is None:
            return self._new_target(host)
        if not view.busy and (not view.host or view.host == host):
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
        try:
            wait = max(10, int(self.v_wait.get() or 120))
        except ValueError:
            wait = 120
        if not self.v_auto_port.get():
            try:
                int(self.v_http.get() or 8080)
                int(self.v_rev.get() or 4444)
            except ValueError:
                self.log.log("端口必须是整数", "err")
                return
        limit = limits.AGENT_MAX_TARGETS
        if len([one for one in self._targets if one.busy]) >= limit:
            self.log.log("同时在线的目标已达上限 %d 个，请先断开一个再投"
                         % limit, "warn")
            return
        ip = self.app.local_ip()
        mode = self._mode()
        interp = self.v_interp.get() or "auto"
        py_exe = self._py_exe()
        self._remember_fields(py_exe, interp)

        view = self._pick_deploy_target(host)
        plan = {"host": host, "ip": ip, "wait": wait, "mode": mode,
                "interp": interp, "py_exe": py_exe,
                "ps_fallback": bool(self.v_ps_fallback.get())}
        plan.update(self._plan_ports())
        view.deploy(plan)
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

    def _remove_target(self, view):
        idx = self._targets.index(view)
        try:
            self.tree_targets.delete(view.iid)
        except tk.TclError:
            pass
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

    def _agent_ready(self, agent):
        """外部（截图脚本 / 回归测试）把一条已建立的连接塞进当前目标。"""
        if self._view is not None:
            self._view._agent_ready(agent)

    # ============================================================ 探测（全局）
    def probe_python(self):
        """诊断目标机的 python 环境，**结果自动回传**并给出判读。

        为什么不用脚本写文件：机房里不可能去每台机器上翻 txt。
        这里由本机 HTTP 分发一段 PowerShell 探测脚本（复用 ScriptServer），
        目标机执行完把 KEY=value 报告 base64 后 POST 回本机的收集端口，
        本机转成结论弹窗显示，会话日志里也留一份。

        探测用 PowerShell 而不是 python：要查的正是 python 为什么跑不起来，
        不能依赖它；而 PS 模式在这些机器上已验证可用。
        """
        if not self.v_auth.get():
            self.log.log("探测目标机需勾选「已获授权」", "err")
            return
        host = self.v_ahost.get().strip()
        if not host:
            self.log.log("请先填写目标 IP", "err")
            return
        ip = self.app.local_ip()
        self.btn_probe.configure(state="disabled")
        self.alog("开始诊断目标机 python（%s）…" % host, "info")

        def work():
            probe = PyProbe(bind="0.0.0.0", on_log=self.alog)
            try:
                probe.start(ip)
                cmd3 = probe.cmd3(ip)
                self.alog("诊断命令：%s" % cmd3, "dim")
                res = S.deploy_agent_cmd3(host, cmd3)
                if not res.get("sent"):
                    return {"ok": False, "host": host, "report": "",
                            "error": res.get("error") or "UDP 发送失败"}
                got = probe.wait()
                return {"ok": got, "host": host,
                        "report": probe.report or "",
                        "error": "" if got else "等待目标机回传超时",
                        "hint": "" if got else probe.failure_hint()}
            finally:
                probe.stop()

        self.app.bg.submit(work, on_done=self._probe_done,
                           on_error=self._probe_failed)

    def _probe_restore_button(self):
        try:
            self.btn_probe.configure(
                state="normal" if self._mode() == "python" else "disabled")
        except tk.TclError:
            pass

    def _probe_done(self, payload):
        self._probe_restore_button()
        host = payload.get("host") or ""
        if not payload.get("ok"):
            self.alog("诊断失败：%s" % (payload.get("error") or "未知原因"), "err")
            hint = payload.get("hint") or ""
            if hint:
                self.alog(hint, "warn")
            self.log.log("诊断未收到回传：%s" % (hint or "检查本机端口与目标机是否可达"),
                         "err")
            return
        report = payload.get("report") or ""
        findings = interpret(report)
        for item in findings:
            self.alog("判读：%s" % item.get("title", ""), "done")
            if item.get("advice"):
                self.alog("建议：%s" % item["advice"], "info")
        try:
            from oseasy_toolkit.app.gui.dialog.probe import ProbeReportDialog
            ProbeReportDialog(self.winfo_toplevel(), report, findings, target=host)
        except Exception as exc:      # noqa: BLE001
            self.alog("打开诊断结果窗口失败：%s" % exc, "err")

    def _probe_failed(self, exc):
        self._probe_restore_button()
        self.alog("诊断异常：%s" % exc, "err")

    # ================================================================ 退出
    def shutdown(self):
        """退出钩子（R36）：逐个停掉目标的连接、会话服务与心跳线程。"""
        for one in list(self._targets):
            try:
                one.shutdown()
            except Exception:          # noqa: BLE001 - 退出流程不因单点失败中断
                pass


__all__ = ["AgentPanel"]
