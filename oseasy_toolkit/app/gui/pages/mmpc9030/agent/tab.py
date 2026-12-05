# -*- coding: utf-8 -*-
"""SYSTEM Agent 页外壳：投放与连接 + 三个子页（命令终端 / 文件浏览 / 会话日志）。

三层结构对应界面三层：

    Mmpc9030Tab          9030 页（Notebook：命令页 + Agent 页）
      AgentPanel         ← 本文件：投放栏 + 进度条 + 子页 Notebook
        命令终端 | 文件浏览 | 会话日志   ← cmd.py / files.py / log.py

本类只做三件事：建投放栏、把三个子页挂进 Notebook、向子页注入 host 接口
（alog / need / run / ask / confirm / 传输进度）。子页不 import 本类，
因此外壳改装配不会波及子页。
"""
from __future__ import annotations

import os
import threading
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import labeled_entry
from oseasy_toolkit.config import agent as agent_cfg
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.cmd import PRESETS, CmdPage
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import FilesPage
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.log import LogPage
from oseasy_toolkit.features.agent import templates_py as AP
from oseasy_toolkit.features.agent.probe import PyProbe, interpret
from oseasy_toolkit.features.udp import mmpc9030 as S
from oseasy_toolkit.features.preferences import settings as prefs


def _stop_with_timeout(label, fn, log, timeout=2.0):
    """在子线程里关服务并限时等待，结果回主线程写日志（R36）。

    退出时既不能冻结界面，也要尽量把 listener / HTTP 服务端关干净；
    session.stop() 内部按 0.5s 轮询，串行关多个服务可能超过 1 秒。
    """
    err = []

    def run():
        try:
            fn()
        except Exception as exc:
            err.append(exc)

    thread = threading.Thread(target=run, name="shutdown-" + label, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        if log is not None:
            log.log("%s 超过 %.1fs 未关闭，已放弃等待" % (label, timeout), "warn")
        return False
    if err:
        if log is not None:
            log.log("%s 关闭失败: %s" % (label, err[0]), "err")
        return False
    return True


class AgentPanel(ttk.Frame):
    """SYSTEM Agent 面板。

    装配层（Mmpc9030Tab）注入三项共享依赖：
      log          9030 命令页的日志面板（投放/连接失败要在主页可见处留痕）
      auth_var     「已获授权」勾选变量（与命令页同一份授权状态，不复制）
      initial_host Agent 页「目标」初值（取命令页「目标/批量」的第一个）
    其余状态（agent/session/文件列表/传输进度）全部由本面板自己持有。
    """

    #: 命令终端的预设命令（外部脚本可能直接读取，保留在类上）
    AGENT_PRESETS = PRESETS

    def __init__(self, parent, app, log, auth_var, initial_host=""):
        ttk.Frame.__init__(self, parent)
        self.app = app
        self.log = log
        self.v_auth = auth_var
        self._initial_host = initial_host
        self._build()

    # ================================================================ 构建
    def _build(self):
        self.agent = None
        self.session = None
        self._deploying = False
        self._watch_stop = threading.Event()
        self._xfer_busy = False
        self._closing = False      # R37：断开/退出进行中，阻止重入
        self._cancelled = False    # R37：投放途中被取消（由 _deploy_sent 回收会话）
        self._xfer_hide_id = None  # 进度条自动收起的 after id
        self._actual_ports = None  # 本次真正用到的端口（自动挑选时与摘要不同）

        self._build_deploy_bar()

        # ---- 主工作区：命令终端 / 文件浏览 ----
        # 「会话日志」不再占一个页签：它是偶尔看一眼的内容，与终端/文件不同级。
        # 改成底部可拖动面板后，日志始终可见，也省掉一次页签切换。
        # 页签工具条：可随时再开一个终端/文件浏览（多目标并行排障时很有用）
        tools = ttk.Frame(self)
        tools.grid(row=3, column=0, sticky="we")
        self.tab_tools = tools
        ttk.Button(tools, text="+ 终端", width=8,
                   command=lambda: self._new_page("cmd")).pack(side="left")
        ttk.Button(tools, text="+ 文件浏览", width=11,
                   command=lambda: self._new_page("files")).pack(side="left",
                                                            padx=(4, 0))
        ttk.Button(tools, text="关闭当前", width=9,
                   command=self._close_current).pack(side="right")
        self.lbl_pages = ttk.Label(tools, text="", foreground="#666666")
        self.lbl_pages.pack(side="left", padx=(10, 0))

        split = ttk.Panedwindow(self, orient="vertical")
        split.grid(row=4, column=0, sticky="nsew", pady=(6, 0))
        self.split = split
        nb = ttk.Notebook(split)
        self.agent_nb = nb
        self._pages = []
        self._seq = {"cmd": 0, "files": 0}
        self.cmd_page = None
        self.files_page = None
        self._new_page("cmd", select=False)
        self._new_page("files", select=False)
        nb.select(0)
        nb.bind("<Button-2>", self._tab_middle_close)
        nb.bind("<Button-3>", self._tab_menu)
        logbox = ttk.Labelframe(split, text="会话日志", padding=(4, 2))
        self.log_page = LogPage(logbox, height=6)
        self.log_page.pack(fill="both", expand=True)
        split.add(nb, weight=3)
        split.add(logbox, weight=1)
        # ttk 的 weight 只在「多余空间」分配时生效，初始位置取决于两个面板的请求高度。
        # 这里显式把分隔条放到 70%，主工作区拿大头；只做一次，之后用户可以自己拖。
        self._sash_done = False
        self.after_idle(self._place_sash)

        # 传输进度按需出现：空闲时整条收起，不占高度
        self.prog = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.prog.grid(row=5, column=0, sticky="we", pady=(4, 0))
        self.lbl_xfer = ttk.Label(self, text="", foreground="#666666")
        self.lbl_xfer.grid(row=6, column=0, sticky="w")
        self.prog.grid_remove()
        self.lbl_xfer.grid_remove()

        self.rowconfigure(4, weight=1)
        self.columnconfigure(0, weight=1)

    def _place_sash(self):
        """首次布局后把「日志」压到下方约 30%（只做一次，不干扰用户拖动）。"""
        if self._sash_done:
            return
        self._sash_tries = getattr(self, "_sash_tries", 0) + 1
        if self._sash_tries > 40:
            # 面板一直没拿到高度（例如这个子页从未被选中）：放弃定位，
            # 不能让 after 变成一个永不停止的重试循环
            self._sash_done = True
            return
        try:
            total = self.split.winfo_height()
            if total < 200:
                self.app.after(80, self._place_sash)   # 还没布局完，稍后再试
                return
            self.split.sashpos(0, int(total * 0.82))
            self._sash_done = True
        except tk.TclError:
            pass

    # ---- 多标签页 ----
    def _new_page(self, kind, select=True):
        """新建一个「命令终端」或「文件浏览」页签。

        为什么要多开：排障时经常一边跑命令一边翻目录，或者同时看两台机器；
        单例页签只能来回切换，位置和滚动条都会被重置。
        """
        nb = self.agent_nb
        self._seq[kind] = self._seq.get(kind, 0) + 1
        seq = self._seq[kind]
        if kind == "cmd":
            page = CmdPage(nb, self)
            label = "命令终端" if seq == 1 else "终端 %d" % seq
        else:
            page = FilesPage(nb, self)
            label = "文件浏览" if seq == 1 else "文件 %d" % seq
        nb.add(page, text=label)
        self._pages.append({"page": page, "kind": kind})
        # 第一个同类页签保留旧属性名：外壳与测试都按它取控件
        if kind == "cmd" and self.cmd_page is None:
            self.cmd_page = page
        if kind == "files" and self.files_page is None:
            self.files_page = page
        if select:
            nb.select(page)
            if kind == "files" and self.agent is not None:
                page.refresh(initial=True)
        self._update_pages_label()
        return page

    def _current_page(self, kind=None):
        """当前选中的页签；指定 kind 时只在该类型的页签里找。"""
        nb = self.agent_nb
        try:
            page = nb.nametowidget(nb.tabs()[nb.index("current")])
        except Exception:            # noqa: BLE001 - 还没有页签
            page = None
        for one in self._pages:
            if one["page"] is page and (kind is None or one["kind"] == kind):
                return page
        if kind is not None:
            for one in self._pages:
                if one["kind"] == kind:
                    return one["page"]
        return None

    def _close_current(self, index=None):
        """关闭当前页签（至少保留一个）。中键点页签也走这里。"""
        nb = self.agent_nb
        if len(self._pages) <= 1:
            self.alog("至少保留一个页签", "warn")
            return
        try:
            i = nb.index("current") if index is None else int(index)
            name = nb.tabs()[i]
            page = nb.nametowidget(name)
        except Exception:            # noqa: BLE001
            return
        entry = next((one for one in self._pages if one["page"] is page), None)
        nb.forget(i)
        try:
            page.destroy()
        except tk.TclError:
            pass
        if entry is not None:
            self._pages.remove(entry)
        if page is self.cmd_page:
            self.cmd_page = next((one["page"] for one in self._pages
                                  if one["kind"] == "cmd"), None)
        if page is self.files_page:
            self.files_page = next((one["page"] for one in self._pages
                                    if one["kind"] == "files"), None)
        self._update_pages_label()

    def _update_pages_label(self):
        if not hasattr(self, "lbl_pages"):
            return
        cmd = len([one for one in self._pages if one["kind"] == "cmd"])
        files = len([one for one in self._pages if one["kind"] == "files"])
        self.lbl_pages.config(text="终端 %d · 文件浏览 %d" % (cmd, files))

    def _tab_middle_close(self, event):
        try:
            index = self.agent_nb.index("@%d,%d" % (event.x, event.y))
        except Exception:            # noqa: BLE001 - 点在空白处
            return
        self._close_current(index)

    def _tab_menu(self, event):
        try:
            index = self.agent_nb.index("@%d,%d" % (event.x, event.y))
        except Exception:            # noqa: BLE001
            return
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="关闭此页",
                         command=lambda: self._close_current(index))
        menu.add_separator()
        menu.add_command(label="新开终端", command=lambda: self._new_page("cmd"))
        menu.add_command(label="新开文件浏览",
                         command=lambda: self._new_page("files"))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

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
        self.btn_bye = ttk.Button(bar, text="断开", width=6,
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
        """折叠区收起时，用一行交代「现在是什么配置」。"""
        if not hasattr(self, "lbl_summary"):
            return
        if self._actual_ports:
            ports = "端口 脚本 %d / 反连 %d（本次）" % self._actual_ports
        elif self.v_auto_port.get():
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

    # ==================================================== 子页注入的 host 接口
    def alog(self, text, tag="info"):
        """写会话日志（子页也用它，保证所有记录落到同一处）。"""
        self.app.bg.post(lambda: self.log_page.log(text, tag))

    def echo(self, text, tag=None):
        """往当前命令终端追加一行（文件操作的结果回显）。"""
        page = self._current_page("cmd") or self.cmd_page
        if page is None:
            return
        self.app.bg.post(lambda: page.append(text, tag))

    def need(self):
        """Agent 是否在线；不在线时自行报错并返回 False。"""
        if self.agent is None or not getattr(self.agent, "alive", True):
            self.log.log("Agent 未连接，请先投放", "err")
            self._agent_state("● 未连接", "#666666")
            return False
        return True

    def run(self, fn, on_done=None, on_error=None):
        """后台执行 + 回主线程（子页所有阻塞调用都走这里）。

        on_error 可选：文件浏览页要自己把失败原因显示在它那一行灰字上，只写会话
        日志用户看不到（日志在另一个子页签里）；不传就退回默认的「写日志」。
        """
        def work():
            return fn()

        def failed(exc):
            self.alog("失败: %s" % exc, "err")
            if on_error is not None:
                on_error(exc)

        self.app.bg.submit(work, on_done=on_done, on_error=failed)

    def ask(self, title, prompt, initial=""):
        """单行输入框。用自绘的 ttk 输入框，simpledialog 的老式方角控件与整页风格不搭。"""
        from oseasy_toolkit.app.gui.common.widgets import ask_text
        return ask_text(self.winfo_toplevel(), title, prompt, initial=initial)

    def confirm(self, text):
        return self.app.confirm(text)

    def xfer_start(self, text):
        self._xfer_busy = True
        self._cancel_xfer_hide()
        self.prog.configure(value=0)
        self.lbl_xfer.config(text=text + " …")
        self.prog.grid()
        self.lbl_xfer.grid()

    def progress(self, done, total):
        pct = 0 if not total else int(done * 100.0 / total)
        text = "%s / %s" % (S.natural_size(done), S.natural_size(total))
        self.app.bg.post(lambda: (self.prog.configure(value=pct),
                                  self.lbl_xfer.config(
                                      text="传输中 %d%%  %s" % (pct, text))))

    def xfer_done(self, text):
        self._xfer_busy = False
        self.prog.configure(value=100)
        self.lbl_xfer.config(text=text)
        self.alog(text, "done")
        self._schedule_xfer_hide()

    def _schedule_xfer_hide(self):
        """完成后延迟收起进度条：立刻消失会让人看不见结果，久留又白占一行。"""
        self._cancel_xfer_hide()
        try:
            from oseasy_toolkit.features.preferences import timing
            delay = timing.get_int("patch.progress_hide_ms")
        except Exception:            # noqa: BLE001 - 偏好读不到就用一个保守值
            delay = 2500
        try:
            self._xfer_hide_id = self.app.after(delay, self._xfer_hide)
        except tk.TclError:
            self._xfer_hide_id = None

    def _cancel_xfer_hide(self):
        if self._xfer_hide_id is not None:
            try:
                self.app.after_cancel(self._xfer_hide_id)
            except Exception:        # noqa: BLE001
                pass
            self._xfer_hide_id = None

    def _xfer_hide(self):
        self._xfer_hide_id = None
        if self._xfer_busy:
            return                   # 又开始了新的传输：别把新进度条收掉
        try:
            self.prog.grid_remove()
            self.lbl_xfer.grid_remove()
        except tk.TclError:
            pass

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
        except Exception as exc:
            self.alog("打开诊断结果窗口失败：%s" % exc, "err")

    def _probe_failed(self, exc):
        self._probe_restore_button()
        self.alog("诊断异常：%s" % exc, "err")

    # ============================================================ 投放与连接
    def _agent_state(self, text, color="#666666"):
        self.lbl_state.config(text=text, foreground=color)

    def deploy(self):
        if not self.v_auth.get():
            self.log.log("投放 Agent 需勾选「已获授权」", "err")
            return
        if self._deploying:
            self.log.log("正在投放中，请等待或点「取消」", "warn")
            return
        host = self.v_ahost.get().strip()
        if not host:
            self.log.log("请先填写目标 IP", "err")
            return
        try:
            wait = max(10, int(self.v_wait.get() or 120))
        except ValueError:
            wait = 120
        auto = self.v_auto_port.get()
        try:
            http = 0 if auto else int(self.v_http.get() or 8080)
            rev = 0 if auto else int(self.v_rev.get() or 4444)
        except ValueError:
            self.log.log("端口必须是整数", "err")
            return
        ip = self.app.local_ip()
        self._deploying = True
        self._cancelled = False
        self.btn_deploy.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self._show_cancel(True)      # 只在投放过程中出现
        self._actual_ports = None
        self._update_summary()
        self._agent_state("● 投放中…", "#b26a00")
        self.alog("本机地址 %s；目标 %s" % (ip, host), "info")

        mode = self._mode()
        interp = self.v_interp.get() or "auto"
        py_exe = self._py_exe()
        if mode == "python":
            self.alog("目标端模式：%s（解释器 %s%s）"
                      % (mode, py_exe or interp,
                         "，绝对路径" if py_exe else ""), "info")
        else:
            self.alog("目标端模式：%s" % mode, "info")
        self._remember_fields(py_exe, interp)

        # R37：旧会话在主线程取出后交给 worker 关，避免主线程阻塞、也避免
        # 投放线程与「断开」交叉写 self.session
        old_session, self.session = self.session, None

        def work():
            if old_session is not None:
                try:
                    old_session.stop()
                except Exception as exc:
                    self.alog("回收上一轮会话失败: %s" % exc, "warn")
            # R55：exfil_port 参数随回传端口功能一起删除（服务端默认 0）
            sess = S.AgentSession(bind="0.0.0.0", http_port=http, rev_port=rev,
                                  accept_timeout=wait,
                                  on_log=self.alog, on_agent=self._agent_ready,
                                  mode=mode, interp=interp, py_exe=py_exe,
                                  ps_fallback=bool(self.v_ps_fallback.get()))
            ports = sess.start(ip)
            cmd3 = sess.cmd3(ip)
            # 把真正下发的命令行写进日志：解释器/路径/兜底是否成型一眼可见，
            # 不必再去翻代码猜「为什么等不到反连」。
            self.alog("下发命令：%s" % cmd3, "dim")
            res = S.deploy_agent_cmd3(host, cmd3)
            return sess, ports, res

        self.app.bg.submit(work, on_done=self._deploy_sent,
                           on_error=self._deploy_failed)

    def _deploy_sent(self, payload):
        sess, ports, res = payload
        if self._cancelled:
            # 取消发生在投放途中：刚建好的服务端立刻回收，不再改界面
            self.app.bg.submit(
                sess.stop, on_done=lambda _r: None,
                on_error=lambda e: self.alog("回收投放服务失败: %s" % e, "err"))
            return
        self.session = sess
        # 自动挑端口时摘要里的数字与真实端口不同，这里记下本次实际值并刷新摘要
        self._actual_ports = (ports["http"], ports["rev"])
        self._update_summary()
        self.alog("killallproc → sent=%s err=%s"
                  % (res.get("sent"), res.get("error")),
                  "warn" if not res.get("sent") else "info")
        if not res.get("sent"):
            self._deploy_failed(IOError(res.get("error") or "UDP 发送失败"))
            return
        self._agent_state("● 等待反连…", "#b26a00")
        self._start_countdown(ports["rev"])

    def _deploy_failed(self, exc):
        self._deploying = False
        self.btn_deploy.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self._show_cancel(False)
        self._agent_state("● 投递失败", "#b00020")
        self.alog("投放失败: %s" % exc, "err")
        self.log.log("Agent 投放失败: %s" % exc, "err")

    def _start_countdown(self, rev_port):
        # Tk 变量必须在主线程读取（工作线程读 StringVar 会偶发假死）
        try:
            limit = max(10, int(self.v_wait.get() or 120))
        except (AttributeError, ValueError):
            limit = 120

        def loop():
            for left in range(limit, 0, -1):
                if self.agent is not None or self.session is None:
                    return
                tag = "#b26a00"
                self.app.bg.post(lambda l=left: self._agent_state(
                    "● 等待反连 %ds（端口 %d）" % (l, rev_port), tag))
                if self._watch_stop.wait(1.0):
                    return
            if self.agent is None:
                self.app.bg.post(self._deploy_timeout)
        self._watch_stop.clear()
        threading.Thread(target=loop, name="agent-countdown", daemon=True).start()

    def _deploy_timeout(self):
        self._deploying = False
        self.btn_deploy.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self._show_cancel(False)
        self._agent_state("● 反连超时", "#b00020")
        self.alog("等待反连超时：检查目标是否能访问本机端口、PowerShell 是否被策略拦截；"
                  "可点「投放 Agent」重试", "err")

    def _agent_ready(self, agent):
        self.agent = agent
        self.app.bg.post(self._on_online)

    def _on_online(self):
        self._deploying = False
        self._watch_stop.set()
        self.btn_deploy.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self._show_cancel(False)
        self.btn_bye.config(state="normal")
        greeting = (self.agent.greeting or "").replace("HELLO ", "")
        self._agent_state("● 已连接 %s" % greeting, "#1e7b34")
        self.alog("Agent 在线: %s" % greeting, "done")
        self.cmd_page.append("[已连接] %s\n" % greeting)
        self._start_watch()
        files = self._current_page("files") or self.files_page
        if files is not None:
            files.refresh(initial=True)

    def _start_watch(self):
        self._watch_stop.clear()

        def loop():
            while not self._watch_stop.wait(5.0):
                agent = self.agent
                if agent is None:
                    return
                if not agent.ping(3.0):
                    self.app.bg.post(self._on_lost)
                    return
        threading.Thread(target=loop, name="agent-watch", daemon=True).start()

    def _on_lost(self):
        self._agent_state("● 连接已断开", "#b00020")
        self.alog("Agent 心跳失败，连接已断开（可重新投放）", "err")
        self.btn_bye.config(state="disabled")
        self.agent = None

    def cancel_deploy(self):
        self._watch_stop.set()
        self._deploying = False
        # 取消途中才建好的会话由 _deploy_sent 回收（R37 竞态）
        self._cancelled = True
        session, self.session = self.session, None
        self.btn_deploy.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self._show_cancel(False)
        self._agent_state("● 已取消", "#666666")
        self.alog("已取消投放并关闭本地服务", "warn")
        if session is not None:
            # session.stop() 是串行关多个服务（0.5s 轮询），不能放主线程
            self.app.bg.submit(
                session.stop, on_done=lambda _r: None,
                on_error=lambda e: self.alog("关闭投放服务失败: %s" % e, "err"))

    def disconnect(self):
        """断开 Agent（R37）。

        串行关 listener + 两个 HTTP 服务端（shutdown 轮询 0.5s）会冻结界面
        0.5-1.5 秒：主线程只收引用并切 UI，真正的关闭丢到后台线程，_closing 防重入，
        也不再和投放线程交叉写 self.session。
        """
        if self._closing:
            return
        self._closing = True
        self._watch_stop.set()
        agent, session = self.agent, self.session
        self.agent = None
        self.session = None
        self.btn_bye.config(state="disabled")
        self.btn_deploy.config(state="normal")
        self._agent_state("● 未连接", "#666666")
        self.alog("已断开 Agent 连接", "info")

        def work():
            if agent is not None:
                try:
                    agent.bye()
                except Exception as exc:
                    self.alog("发送退出指令失败: %s" % exc, "warn")
                try:
                    agent.close()
                except Exception as exc:
                    self.alog("关闭 Agent 连接失败: %s" % exc, "err")
            if session is not None:
                session.stop(close_agent=False)
            return True

        def done(_r):
            self._closing = False

        def failed(exc):
            self._closing = False
            self.alog("断开时回收服务失败: %s" % exc, "err")

        self.app.bg.submit(work, on_done=done, on_error=failed)

    # ================================================================ 退出
    def shutdown(self):
        """退出钩子（R36）：停掉 Agent 连接、会话服务（三个 listener）与心跳线程。"""
        # 还原被换掉的窗口过程（Windows 拖入）；失败无所谓，进程马上就结束了
        try:
            from oseasy_toolkit.platform.win import dropfiles
            for one in self._pages:
                if one["kind"] == "files":
                    dropfiles.disable(one["page"])
        except Exception:            # noqa: BLE001
            pass
        self._closing = True
        self._watch_stop.set()
        self._deploying = False
        agent, session = self.agent, self.session
        self.agent = None
        self.session = None

        if agent is not None:
            def close_agent():
                try:
                    agent.bye()
                finally:
                    agent.close()
            _stop_with_timeout("Agent 连接", close_agent, self.log)
        if session is not None:
            _stop_with_timeout("Agent 会话",
                               lambda: session.stop(close_agent=False), self.log)


__all__ = ["AgentPanel"]