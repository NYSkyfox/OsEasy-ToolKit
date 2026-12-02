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

        self._build_deploy_bar()

        # ---- 三个子页 ----
        nb = ttk.Notebook(self)
        nb.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self.agent_nb = nb
        self.cmd_page = CmdPage(nb, self)
        self.files_page = FilesPage(nb, self)
        self.log_page = LogPage(nb)
        nb.add(self.cmd_page, text="命令终端")
        nb.add(self.files_page, text="文件浏览")
        nb.add(self.log_page, text="会话日志")

        self.prog = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.prog.grid(row=2, column=0, sticky="we", pady=(4, 0))
        self.lbl_xfer = ttk.Label(self, text="", foreground="#666666")
        self.lbl_xfer.grid(row=3, column=0, sticky="w")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    def _build_deploy_bar(self):
        """投放与连接区：目标 / 端口 / 模式 / 解释器 / 授权。"""
        top = ttk.LabelFrame(self, text="投放与连接", padding=6)
        top.grid(row=0, column=0, sticky="we")
        # 「目标/批量」可能是列表，Agent 页初值只取第一个（装配层已算好传入）
        self.v_ahost = tk.StringVar(value=self._initial_host)
        labeled_entry(top, "目标", self.v_ahost, width=16, row=0)
        self.btn_deploy = ttk.Button(top, text="投放 Agent", command=self.deploy)
        self.btn_deploy.grid(row=0, column=2, padx=(6, 2))
        self.btn_cancel = ttk.Button(top, text="取消", width=6,
                                     command=self.cancel_deploy, state="disabled")
        self.btn_cancel.grid(row=0, column=3, padx=2)
        self.btn_bye = ttk.Button(top, text="断开", width=6,
                                  command=self.disconnect, state="disabled")
        self.btn_bye.grid(row=0, column=4, padx=2)
        self.lbl_state = ttk.Label(top, text="● 未连接", foreground="#666666")
        self.lbl_state.grid(row=0, column=5, padx=(10, 4))
        ttk.Checkbutton(top, text="已获授权", variable=self.v_auth).grid(
            row=0, column=6, padx=(4, 0))

        adv = ttk.Frame(top)
        adv.grid(row=1, column=0, columnspan=7, sticky="we", pady=(4, 0))
        self.v_auto_port = tk.BooleanVar(value=True)
        ttk.Checkbutton(adv, text="自动端口", variable=self.v_auto_port,
                        command=self._toggle_ports).grid(row=0, column=0, sticky="w")
        # 出厂默认值在 config/agent.py；用户改过的值存 prefs.json，prefs 优先
        self.v_http = tk.StringVar(
            value=str(prefs.get("http_port", "") or agent_cfg.HTTP_PORT_DEFAULT))
        self.v_rev = tk.StringVar(
            value=str(prefs.get("rev_port", "") or agent_cfg.REV_PORT_DEFAULT))
        self.v_wait = tk.StringVar(
            value=str(prefs.get("wait_s", "") or agent_cfg.WAIT_S_DEFAULT))
        # R55：「回传端口」(exfil) 是幽灵功能——Agent 脚本与 AgentSession 都没用它，
        # 输入框与端口展示一并删除，只留脚本端口/反连端口。
        ttk.Label(adv, text="脚本HTTP").grid(row=0, column=1, padx=(8, 2))
        self.e_http = ttk.Entry(adv, textvariable=self.v_http, width=6)
        self.e_http.grid(row=0, column=2)
        ttk.Label(adv, text="反连").grid(row=0, column=3, padx=(8, 2))
        self.e_rev = ttk.Entry(adv, textvariable=self.v_rev, width=6)
        self.e_rev.grid(row=0, column=4)
        ttk.Label(adv, text="等待(秒)").grid(row=0, column=5, padx=(8, 2))
        self.e_wait = ttk.Entry(adv, textvariable=self.v_wait, width=5)
        self.e_wait.grid(row=0, column=6)
        self.lbl_ports = ttk.Label(adv, text="端口: 自动挑选", foreground="#666666")
        self.lbl_ports.grid(row=0, column=7, padx=(10, 0))

        ttk.Label(adv, text="目标端模式").grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.v_mode = tk.StringVar(
            value=str(prefs.get("mode", "") or agent_cfg.TARGET_MODE_DEFAULT))
        self.cb_mode = ttk.Combobox(adv, textvariable=self.v_mode,
                                    values=list(agent_cfg.MODE_CHOICES),
                                    state="readonly", width=11)
        self.cb_mode.grid(row=2, column=1, columnspan=2, sticky="w", pady=(4, 0))
        self.cb_mode.bind("<<ComboboxSelected>>", self._mode_changed)
        ttk.Label(adv, text="解释器").grid(row=2, column=3, padx=(8, 2), pady=(4, 0))
        self.v_interp = tk.StringVar(
            value=str(prefs.get("interp", "") or agent_cfg.INTERP_DEFAULT))
        self.cb_interp = ttk.Combobox(adv, textvariable=self.v_interp,
                                      values=list(AP.PY_INTERPS), state="disabled",
                                      width=9)
        self.cb_interp.grid(row=2, column=4, sticky="w", pady=(4, 0))
        self.lbl_mode_hint = ttk.Label(
            adv, text="PowerShell：IEX 内存执行，兼容性最好",
            foreground="#666666")
        self.lbl_mode_hint.grid(row=2, column=5, columnspan=5,
                                sticky="w", padx=(8, 0), pady=(4, 0))

        # 目标机 python 的绝对路径。PY 模式在 SYSTEM 里解析不到 PATH 上的
        # python 时（机房里 python 常装在某个用户的 LocalAppData 下），
        # 填一次绝对路径即可，所有配置相同的机器通用。
        # 单开一行 Frame 而不是继续往 adv 的 grid 里塞：路径约 80 个字符，塞在 grid
        # 的固定列宽里会被截断成「...\Python\Pyth」，看不出填的对不对。
        # 默认给机房镜像里 Python 3.8 的绝对路径：SYSTEM 账户解析不到用户目录、
        # 也不一定继承 PATH，留空时 PY 模式几乎必然失败（见 config/agent.py）。
        self.v_py_exe = tk.StringVar(
            value=str(prefs.get("py_exe", "") or agent_cfg.PY_EXE_DEFAULT))
        exe_row = ttk.Frame(adv)
        exe_row.grid(row=3, column=0, columnspan=8, sticky="we", pady=(4, 0))
        ttk.Label(exe_row, text="解释器路径").pack(side="left")
        self.e_py_exe = ttk.Entry(exe_row, textvariable=self.v_py_exe)
        self.e_py_exe.pack(side="left", fill="x", expand=True, padx=(6, 4))
        self.btn_probe = ttk.Button(exe_row, text="探测", width=6,
                                    command=self.probe_python)
        self.btn_probe.pack(side="left")
        self.lbl_exe_hint = ttk.Label(adv, text="", foreground="#666666")
        self.lbl_exe_hint.grid(row=4, column=0, columnspan=8, sticky="w",
                               pady=(2, 0))
        # 没有提示时把这一行整个撤掉：留一个空 Label 会在「解释器路径」和下面的勾选框
        # 之间撑出一条空白带（ttk.Label 即使 text="" 也占一行高度）。
        self.lbl_exe_hint.grid_remove()
        # 默认关：换 Python 模式就是为了绕开 powershell 报毒，兜底里带 powershell
        # 会把同样的拦截请回来。需要时再手动勾。
        self.v_ps_fallback = tk.BooleanVar(
            value=bool(prefs.get("ps_fallback", agent_cfg.PS_FALLBACK_DEFAULT)))
        self.chk_ps_fallback = ttk.Checkbutton(
            adv, text="失败时回退 PowerShell（会重新引入 powershell 进程，可能被杀软拦截）",
            variable=self.v_ps_fallback)
        self.chk_ps_fallback.grid(row=5, column=0, columnspan=8, sticky="w",
                                  pady=(2, 0))
        self._toggle_ports()
        self._mode_changed()

    # ==================================================== 子页注入的 host 接口
    def alog(self, text, tag="info"):
        """写会话日志（子页也用它，保证所有记录落到同一处）。"""
        self.app.bg.post(lambda: self.log_page.log(text, tag))

    def echo(self, text, tag=None):
        """往命令终端追加一行（文件操作的结果回显）。"""
        self.app.bg.post(lambda: self.cmd_page.append(text, tag))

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
        self.prog.configure(value=0)
        self.lbl_xfer.config(text=text + " …")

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
        if py:
            self.lbl_mode_hint.config(
                text="Python：不依赖执行策略；auto 依次尝试 py -3 / python3 / python，"
                     "全都不行时回退 PowerShell")
            tip = ("SYSTEM 找不到 python 时先点「探测」；仍不行就填 python.exe "
                   "的绝对路径") if not self.v_py_exe.get().strip() else ""
            self._exe_hint(tip)
        else:
            self.lbl_mode_hint.config(
                text="PowerShell：IEX 内存执行，兼容性最好")
            self._exe_hint("")

    def _exe_hint(self, tip, color="#b26a00"):
        """更新「解释器路径」下面的提示；空提示就整行撤掉。

        空 Label 也会占一行高度，一直 grid 着会在路径与下面的勾选框之间撑出一条
        空白带（1.23.1 beta 的截图里就有）。
        """
        self.lbl_exe_hint.config(text=tip or "", foreground=color)
        if tip:
            self.lbl_exe_hint.grid()
        else:
            self.lbl_exe_hint.grid_remove()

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
        # R55：只显示脚本端口 / 反连端口（回传端口已随幽灵功能删除）
        self.lbl_ports.config(text="端口: 脚本 %d / 反连 %d · %s"
                              % (ports["http"], ports["rev"],
                                 "Python" if self._mode() == "python" else "PowerShell"))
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
        self.btn_bye.config(state="normal")
        greeting = (self.agent.greeting or "").replace("HELLO ", "")
        self._agent_state("● 已连接 %s" % greeting, "#1e7b34")
        self.alog("Agent 在线: %s" % greeting, "done")
        self.cmd_page.append("[已连接] %s\n" % greeting)
        self._start_watch()
        self.files_page.refresh(initial=True)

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