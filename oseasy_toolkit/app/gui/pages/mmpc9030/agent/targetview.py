# -*- coding: utf-8 -*-
"""单个目标的工作区：投放、连接、心跳、页签、会话日志与传输进度。

为什么要按目标拆一层：

  1. 服务端事实：AgentListener._accept 只接第一个反连就退出线程。要让两台机器
     同时在线，就必须每个目标各有一份「脚本 HTTP 服务 + 反连监听」，这两样不
     可共享；
  2. 子页已经解耦：命令终端 / 文件浏览只通过注入的 host 接口（alog / need /
     run / agent / xfer_*）访问连接。把 host 从「整个 Agent 面板」换成「单个
     目标」，cmd.py 与 files.py 一行都不用改；
  3. 状态必须分开：在线/等待/超时、页签集合、日志、进度条、心跳线程都属于某
     一个目标，混在一个面板里就没法并存，切换时还会互相重置。

分工：AgentPanel 负责「投放哪一个、显示哪一个、何时断开」，本类负责「这一个
目标的全部生命周期」。两者通过 panel 上四个回调通信：
_sync_row / _on_view_state / _refresh_buttons / note。
"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.agent.cmd import CmdPage
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import FilesPage
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.log import LogPage
from oseasy_toolkit.features.udp import mmpc9030 as S


#: 单个目标的状态机；左侧目标列表按它显示文字与颜色
STATE_IDLE = "idle"
STATE_DEPLOYING = "deploying"
STATE_WAITING = "waiting"
STATE_ONLINE = "online"
STATE_LOST = "lost"
STATE_TIMEOUT = "timeout"
STATE_CANCELLED = "cancelled"
STATE_FAILED = "failed"

STATE_TEXT = {
    STATE_IDLE: "未连接",
    STATE_DEPLOYING: "投放中…",
    STATE_WAITING: "等待反连",
    STATE_ONLINE: "已连接",
    STATE_LOST: "已断开",
    STATE_TIMEOUT: "反连超时",
    STATE_CANCELLED: "已取消",
    STATE_FAILED: "投递失败",
}

COLOUR_GREY = "#666666"
COLOUR_WAIT = "#b26a00"
COLOUR_OK = "#1e7b34"
COLOUR_BAD = "#b00020"

STATE_COLOUR = {
    STATE_IDLE: COLOUR_GREY,
    STATE_DEPLOYING: COLOUR_WAIT,
    STATE_WAITING: COLOUR_WAIT,
    STATE_ONLINE: COLOUR_OK,
    STATE_LOST: COLOUR_BAD,
    STATE_TIMEOUT: COLOUR_BAD,
    STATE_CANCELLED: COLOUR_GREY,
    STATE_FAILED: COLOUR_BAD,
}


def stop_with_timeout(label, fn, log, timeout=2.0):
    """在子线程里关服务并限时等待，结果写日志（R36）。

    退出时既不能冻结界面，也要尽量把 listener / HTTP 服务端关干净；
    session.stop() 内部按 0.5s 轮询，多目标串行关会明显变慢。
    """
    err = []

    def run():
        try:
            fn()
        except Exception as exc:      # noqa: BLE001 - 关闭失败只记录
            err.append(exc)

    thread = threading.Thread(target=run, name="shutdown-" + label, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        if log is not None:
            log("%s 超过 %.1fs 未关闭，已放弃等待" % (label, timeout), "warn")
        return False
    if err:
        if log is not None:
            log("%s 关闭失败: %s" % (label, err[0]), "err")
        return False
    return True


class TargetView(ttk.Frame):
    """一个目标的完整工作区（页签 + 日志 + 进度 + 连接）。

    对上面（AgentPanel）暴露：
      host / state / state_text / state_colour / iid
      online / busy / label() / ports_text()
      deploy(plan) / cancel_deploy() / disconnect() / shutdown()
    对下面（子页）暴露 host 接口，签名与原 AgentPanel 完全一致：
      alog / echo / need / run / ask / confirm / xfer_start / progress /
      xfer_done / agent
    """

    def __init__(self, parent, panel, host=""):
        ttk.Frame.__init__(self, parent)
        self.panel = panel
        self.app = panel.app
        self.host = host or ""
        self.agent = None
        self.session = None
        self.iid = ""
        self.state = STATE_IDLE
        self.state_text = "● 未连接"
        self.state_colour = COLOUR_GREY
        self._deploying = False
        self._watch_stop = threading.Event()
        self._xfer_busy = False
        self._closing = False      # R37：断开/退出进行中，阻止重入
        self._cancelled = False    # R37：投放途中被取消（由 _deploy_sent 回收会话）
        self._xfer_hide_id = None  # 进度条自动收起的 after id
        self._actual_ports = None  # 本次真正用到的端口（自动挑选时与配置不同）
        self._pages = []
        self._seq = {"cmd": 0, "files": 0}
        self._sash_done = False
        self._sash_tries = 0
        self.cmd_page = None
        self.files_page = None
        self.log_page = None
        self._build()

    # ============================================================ 状态与标签
    def label(self):
        return self.host or "（未投放）"

    def ports_text(self):
        if not self._actual_ports:
            return "—"
        return "%d / %d" % self._actual_ports

    @property
    def online(self):
        return self.agent is not None and getattr(self.agent, "alive", True)

    @property
    def busy(self):
        """是否占用着一份连接或一次投放（用于「还能不能投下一个」的判断）。"""
        if self._deploying or self.online:
            return True
        return self.session is not None and bool(self.session.running)

    def _set_state(self, state, text=None, colour=None):
        self.state = state
        self.state_text = text if text is not None else (
            "● " + STATE_TEXT.get(state, state))
        self.state_colour = colour or STATE_COLOUR.get(state, COLOUR_GREY)
        self.panel._sync_row(self)

    # ================================================================ 构建
    def _build(self):
        # 页签工具条：可随时再开一个终端/文件浏览（同一目标下多窗口排障）
        tools = ttk.Frame(self)
        tools.grid(row=0, column=0, sticky="we")
        self.tab_tools = tools
        ttk.Button(tools, text="+ 终端", width=8,
                   command=lambda: self._new_page("cmd")).pack(side="left")
        ttk.Button(tools, text="+ 文件浏览", width=11,
                   command=lambda: self._new_page("files")).pack(side="left",
                                                                padx=(4, 0))
        ttk.Button(tools, text="关闭当前", width=9,
                   command=self._close_current).pack(side="right")
        self.lbl_pages = ttk.Label(tools, text="", foreground=COLOUR_GREY)
        self.lbl_pages.pack(side="left", padx=(10, 0))

        split = ttk.Panedwindow(self, orient="vertical")
        split.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self.split = split
        nb = ttk.Notebook(split)
        self.agent_nb = nb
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
        # ttk 的 weight 只在「多余空间」分配时生效，初始位置取决于两个面板的请求
        # 高度。这里显式把分隔条放到 82%，主工作区拿大头；只做一次。
        self.after_idle(self._place_sash)

        # 传输进度按需出现：空闲时整条收起，不占高度
        self.prog = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.prog.grid(row=2, column=0, sticky="we", pady=(4, 0))
        self.lbl_xfer = ttk.Label(self, text="", foreground=COLOUR_GREY)
        self.lbl_xfer.grid(row=3, column=0, sticky="w")
        self.prog.grid_remove()
        self.lbl_xfer.grid_remove()

        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    def _place_sash(self):
        """首次布局后把「会话日志」压到下方约 18%（只做一次，不干扰用户拖动）。"""
        if self._sash_done:
            return
        self._sash_tries += 1
        if self._sash_tries > 40:
            # 面板一直没拿到高度（例如这个目标从未被选中）：放弃定位，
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
        """新建一个「命令终端」或「文件浏览」页签（同一目标内可开多个）。"""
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

    # ================================================== 子页注入的 host 接口
    def alog(self, text, tag="info"):
        """写本目标的会话日志（子页也用它，所有记录落到同一处）。"""
        self.app.bg.post(lambda: self._log_direct(text, tag))

    def _log_direct(self, text, tag="info"):
        """主线程直写；控件已销毁时静默（后台线程的回调可能迟到）。"""
        try:
            self.log_page.log(text, tag)
        except Exception:            # noqa: BLE001
            pass

    def echo(self, text, tag=None):
        """往当前命令终端追加一行（文件操作的结果回显）。"""
        page = self._current_page("cmd") or self.cmd_page
        if page is None:
            return
        self.app.bg.post(lambda: self._echo_direct(page, text, tag))

    @staticmethod
    def _echo_direct(page, text, tag):
        try:
            page.append(text, tag)
        except tk.TclError:
            pass

    def need(self):
        """Agent 是否在线；不在线时自行报错并返回 False。"""
        if not self.online:
            self.alog("目标 %s 未连接，请先投放" % self.label(), "err")
            self.panel.note("目标 %s 未连接，请先投放 Agent" % self.label(), "err")
            return False
        return True

    def run(self, fn, on_done=None, on_error=None):
        """后台执行 + 回主线程（子页所有阻塞调用都走这里）。

        on_error 可选：文件浏览页要自己把失败原因显示在它那一行灰字上，只写会话
        日志用户看不到；不传就退回默认的「写日志」。
        """
        def failed(exc):
            self.alog("失败: %s" % exc, "err")
            if on_error is not None:
                on_error(exc)

        self.app.bg.submit(fn, on_done=on_done, on_error=failed)

    def ask(self, title, prompt, initial=""):
        return self.panel.ask(title, prompt, initial=initial)

    def confirm(self, text):
        return self.panel.confirm(text)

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

    # ============================================================ 投放与连接
    def deploy(self, plan):
        """按面板给的 plan 起服务端并下发 UDP 投放命令。

        plan 的键：host / ip / http / rev / wait / mode / interp / py_exe /
        ps_fallback。端口 0 表示自动挑选。
        """
        if self._deploying:
            self.alog("正在投放中，请等待或点「取消」", "warn")
            return False
        self.host = plan["host"]
        self._deploying = True
        self._cancelled = False
        self._actual_ports = None
        self._set_state(STATE_DEPLOYING, "● 投放中…", COLOUR_WAIT)
        self.alog("本机地址 %s；目标 %s" % (plan["ip"], plan["host"]), "info")
        if plan["mode"] == "python":
            self.alog("目标端模式：python（解释器 %s%s）"
                      % (plan["py_exe"] or plan["interp"],
                         "，绝对路径" if plan["py_exe"] else ""), "info")
        else:
            self.alog("目标端模式：powershell", "info")

        def work():
            sess = S.AgentSession(bind="0.0.0.0", http_port=plan["http"],
                                  rev_port=plan["rev"],
                                  accept_timeout=plan["wait"],
                                  on_log=self.alog, on_agent=self._agent_ready,
                                  mode=plan["mode"], interp=plan["interp"],
                                  py_exe=plan["py_exe"],
                                  ps_fallback=bool(plan["ps_fallback"]))
            ports = sess.start(plan["ip"])
            cmd3 = sess.cmd3(plan["ip"])
            # 把真正下发的命令行写进日志：解释器/路径/兜底是否成型一眼可见
            self.alog("下发命令：%s" % cmd3, "dim")
            res = S.deploy_agent_cmd3(plan["host"], cmd3)
            return sess, ports, res, plan

        self.app.bg.submit(work, on_done=self._deploy_sent,
                           on_error=self._deploy_failed)
        return True

    def _deploy_sent(self, payload):
        sess, ports, res, plan = payload
        if self._cancelled:
            # 取消发生在投放途中：刚建好的服务端立刻回收，不再改界面
            self.app.bg.submit(
                sess.stop, on_done=lambda _r: None,
                on_error=lambda e: self.alog("回收投放服务失败: %s" % e, "err"))
            return
        self.session = sess
        # 同步连接的固定端口若被别的目标占着，free_port 会静默换一个；这里明说，
        # 否则用户会以为「我填了 8080，为什么目标是去连 39411」。
        for key, name in (("http", "脚本 HTTP"), ("rev", "反连")):
            want = int(plan.get(key) or 0)
            if want and want != ports[key]:
                self.alog("%s 端口 %d 已被占用，本次改用 %d"
                          % (name, want, ports[key]), "warn")
        self._actual_ports = (ports["http"], ports["rev"])
        self._deploying = False
        self.panel._sync_row(self)
        self.alog("服务就绪：脚本 HTTP %d / 反连 %d；等待目标回连…"
                  % (ports["http"], ports["rev"]), "info")
        self.panel.note("目标 %s killallproc → sent=%s"
                        % (self.host, res.get("sent")),
                        "warn" if not res.get("sent") else "info")
        if not res.get("sent"):
            self._deploy_failed(IOError(res.get("error") or "UDP 发送失败"))
            return
        self._set_state(STATE_WAITING, "● 等待反连…", COLOUR_WAIT)
        self.panel._refresh_buttons()
        self._start_countdown(ports["rev"], plan["wait"])

    def _deploy_failed(self, exc):
        self._deploying = False
        self._set_state(STATE_FAILED, "● 投递失败", COLOUR_BAD)
        self.alog("投放失败: %s" % exc, "err")
        self.panel.note("目标 %s 投放失败: %s" % (self.label(), exc), "err")
        self.panel._refresh_buttons()

    def _start_countdown(self, rev_port, limit):
        """倒计时线程：目标回连成功或超时就退出（常驻 1s 轮询，不占 CPU）。"""
        limit = max(10, int(limit or 120))

        def loop():
            for left in range(limit, 0, -1):
                if self.agent is not None or self.session is None:
                    return
                self.app.bg.post(lambda l=left: self._set_state(
                    STATE_WAITING, "● 等待反连 %ds（端口 %d）" % (l, rev_port),
                    COLOUR_WAIT))
                if self._watch_stop.wait(1.0):
                    return
            if self.agent is None:
                self.app.bg.post(self._deploy_timeout)

        self._watch_stop.clear()
        threading.Thread(target=loop, name="agent-countdown", daemon=True).start()

    def _deploy_timeout(self):
        self._deploying = False
        self._set_state(STATE_TIMEOUT, "● 反连超时", COLOUR_BAD)
        self.alog("等待反连超时：检查目标是否能访问本机端口、PowerShell 是否被策略拦截；"
                  "可选中该目标再点「投放 Agent」重试", "err")
        self.panel.note("目标 %s 等待反连超时" % self.label(), "err")
        self.panel._refresh_buttons()

    def _agent_ready(self, agent):
        """反连成功（listener 线程回调）：切回主线程再动界面。"""
        self.agent = agent
        self.app.bg.post(self._on_online)

    def _on_online(self):
        self._deploying = False
        self._watch_stop.set()
        greeting = (self.agent.greeting or "").replace("HELLO ", "")
        self._set_state(STATE_ONLINE, "● 已连接 %s" % greeting, COLOUR_OK)
        self.alog("Agent 在线: %s" % greeting, "done")
        self.panel.note("目标 %s 已上线（%s）" % (self.label(), greeting), "done")
        self.cmd_page.append("[已连接] %s\n" % greeting)
        self._start_watch()
        files = self._current_page("files") or self.files_page
        if files is not None:
            files.refresh(initial=True)
        self.panel._refresh_buttons()

    def _start_watch(self):
        """心跳线程：5 秒一次 PING，失败即判定掉线（每目标一条，互不影响）。"""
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
        self._set_state(STATE_LOST, "● 连接已断开", COLOUR_BAD)
        self.alog("Agent 心跳失败，连接已断开（可重新投放）", "err")
        self.panel.note("目标 %s 心跳失败，连接已断开" % self.label(), "warn")
        self.agent = None
        self.panel._refresh_buttons()

    def cancel_deploy(self):
        """取消投放：停倒计时、标记取消，服务端由 _deploy_sent 或这里回收。"""
        self._watch_stop.set()
        self._deploying = False
        # 取消途中才建好的会话由 _deploy_sent 回收（R37 竞态）
        self._cancelled = True
        session, self.session = self.session, None
        self._set_state(STATE_CANCELLED, "● 已取消", COLOUR_GREY)
        self.alog("已取消投放并关闭本地服务", "warn")
        self.panel._refresh_buttons()
        if session is not None:
            # session.stop() 是串行关多个服务（0.5s 轮询），不能放主线程
            self.app.bg.submit(
                session.stop, on_done=lambda _r: None,
                on_error=lambda e: self.alog("关闭投放服务失败: %s" % e, "err"))

    def disconnect(self):
        """断开这个目标（R37）。

        串行关 listener + 两个 HTTP 服务端（shutdown 轮询 0.5s）会冻结界面
        0.5-1.5 秒：主线程只收引用并切 UI，真正的关闭丢到后台线程，_closing 防
        重入，也不再和投放线程交叉写 self.session。
        """
        if self._closing:
            return
        self._closing = True
        self._watch_stop.set()
        agent, session = self.agent, self.session
        self.agent = None
        self.session = None
        self._deploying = False
        self._actual_ports = None
        self._set_state(STATE_IDLE, "● 未连接", COLOUR_GREY)
        self.alog("已断开目标 %s" % self.label(), "info")

        def work():
            if agent is not None:
                try:
                    agent.bye()
                except Exception as exc:      # noqa: BLE001
                    self.alog("发送退出指令失败: %s" % exc, "warn")
                try:
                    agent.close()
                except Exception as exc:      # noqa: BLE001
                    self.alog("关闭 Agent 连接失败: %s" % exc, "err")
            if session is not None:
                session.stop(close_agent=False)
            return True

        def done(_r):
            self._closing = False
            self.panel._refresh_buttons()

        def failed(exc):
            self._closing = False
            self.alog("断开时回收服务失败: %s" % exc, "err")
            self.panel._refresh_buttons()

        self.app.bg.submit(work, on_done=done, on_error=failed)

    def shutdown(self):
        """退出钩子：停连接、会话服务、心跳线程，并还原 Windows 拖入的窗口过程。"""
        try:
            from oseasy_toolkit.platform.win import dropfiles
            for one in self._pages:
                if one["kind"] == "files":
                    dropfiles.disable(one["page"])
        except Exception:            # noqa: BLE001 - 非 Windows / 未挂钩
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
            stop_with_timeout("目标 %s 的连接" % self.label(), close_agent,
                              self._log_direct)
        if session is not None:
            stop_with_timeout("目标 %s 的会话" % self.label(),
                              lambda: session.stop(close_agent=False),
                              self._log_direct)


__all__ = ["TargetView", "STATE_TEXT", "STATE_COLOUR", "STATE_IDLE",
           "STATE_DEPLOYING", "STATE_WAITING", "STATE_ONLINE", "STATE_LOST",
           "STATE_TIMEOUT", "STATE_CANCELLED", "STATE_FAILED",
           "stop_with_timeout", "COLOUR_GREY", "COLOUR_WAIT", "COLOUR_OK",
           "COLOUR_BAD"]
