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
import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.agent.cmd import CmdPage
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.heartbeat import start as watch_start
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import FilesPage
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.log import LogPage
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.overview import OverviewPage
from oseasy_toolkit.app.gui.theme.tabs import BG_BAR, PageTabs
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.shutdownall import stop_with_timeout
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.xfer import XferMixin
from oseasy_toolkit.config import ui
from oseasy_toolkit.features.agent.templates import RECONNECT_S
from oseasy_toolkit.features.udp import mmpc9030 as S

#: 日志里提示「脚本多久回来一次」，与目标端脚本里的常量保持同一来源
RECONNECT_HINT = RECONNECT_S

#: 工作区页签栏末尾「＋」下拉菜单的两项（顺序即建页顺序；测试按这两句断言）
MENU_NEW = (("cmd", "新建终端"), ("files", "新建文件窗格"))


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


class TargetView(XferMixin, ttk.Frame):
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
        self._local_ip = ""        # 本次投放用的本机地址（概览页展示）
        self._online_at = ""       # 本次上线时刻（概览页展示）
        self._connected_ts = time.time()   # 排序用的连接时间戳
        self._pages = []
        self._loaded_files = set()  # 已经自动列过一次目录的文件浏览页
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

    sort_time = property(lambda self: self._connected_ts)   # 列表排序用

    @property
    def online(self):
        return self.agent is not None and getattr(self.agent, "alive", True)

    @property
    def accepts_first_contact(self):
        """还在等本次投放的首次回连（这时静默接上，不弹窗）。"""
        return bool(getattr(self, "_expect_agent", False)) and (
            self._deploying or self.state in (STATE_DEPLOYING, STATE_WAITING))

    @property
    def busy(self):
        """是否占用着一份连接或一次投放（用于「还能不能投下一个」的判断）。

        1.29.0 起 session 指向**共享通道**（所有目标同一个），它的 running 不能
        代表「这个目标被占用」，所以只按本目标的投放/在线状态判断。
        """
        return bool(self._deploying or self.online)

    def _set_state(self, state, text=None, colour=None):
        self.state = state
        self.state_text = text if text is not None else (
            "● " + STATE_TEXT.get(state, state))
        self.state_colour = colour or STATE_COLOUR.get(state, COLOUR_GREY)
        self.panel._sync_row(self)

    # ================================================================ 构建
    def _build(self):
        split = ttk.Panedwindow(self, orient="vertical")
        split.grid(row=0, column=0, sticky="nsew")
        self.split = split
        # 1.28.3：页签条自绘（每页一个 ✕、末尾一个 ＋），默认只开「信息概览」。
        # 默认不再替用户开命令终端 / 文件浏览：黑底空终端对首次使用者没有信息量。
        self.page_tabs = PageTabs(split, on_new=self._new_page,
                                  on_close=self._close_page,
                                  on_select=self._on_page_selected,
                                  menu_items=MENU_NEW)
        # 兼容名：9030 外壳、回归测试与截图脚本都按 agent_nb 取页签
        self.agent_nb = self.page_tabs
        self.overview_page = OverviewPage(self.page_tabs.stack, self)
        self.page_tabs.add(self.overview_page, "信息概览", closable=False)
        # 概览页也进 _pages：它是页签顺序的第 0 项，关别的页时靠它兜底（不能空）
        self._pages.append({"page": self.overview_page, "kind": "overview",
                            "title": "信息概览", "closable": False})
        self.lbl_pages = tk.Label(self.page_tabs.trailing, text="",
                                  bg=BG_BAR, fg=ui.COLOR_MUTED)
        self.lbl_pages.pack(side="right", padx=(10, 0))
        self.log_page = LogPage(split, height=6, title="会话日志", padding=(4, 2))
        split.add(self.page_tabs, weight=3)
        split.add(self.log_page, weight=1)
        # ttk 的 weight 只在「多余空间」分配时生效，初始位置取决于两个面板的请求
        # 高度。这里显式把分隔条放到 82%，主工作区拿大头；只做一次。

        # 传输进度按需出现：空闲时整条收起，不占高度
        self.prog = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.prog.grid(row=1, column=0, sticky="we", pady=(4, 0))
        self.lbl_xfer = ttk.Label(self, text="", foreground=COLOUR_GREY)
        self.lbl_xfer.grid(row=2, column=0, sticky="w")
        self.prog.grid_remove()
        self.lbl_xfer.grid_remove()

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self._update_pages_label()
        self.overview_page.set_link(target=self.host)

    def _place_sash(self):
        """首次布局后把「会话日志」压到下方约 18%（只做一次，不干扰用户拖动）。"""
        if self._sash_done:
            return
        # 批量连接创建的隐藏目标不要排 40 次定时器；选中时由 AgentPanel 重新排。
        if self.panel._view is not self:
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
        """新建一个「命令终端」或「文件浏览」页签（同一目标内可开多个）。

        「信息概览」不在此列：它由 _build 直接挂上，固定第一个、不可关闭。
        """
        if kind not in ("cmd", "files"):
            self.alog("不支持再开一个「%s」页签" % (kind,), "warn")
            return None
        self._seq[kind] = self._seq.get(kind, 0) + 1
        seq = self._seq[kind]
        if kind == "cmd":
            page = CmdPage(self.page_tabs.stack, self)
            title = "命令终端" if seq == 1 else "终端 %d" % seq
        else:
            page = FilesPage(self.page_tabs.stack, self)
            title = "文件浏览" if seq == 1 else "文件 %d" % seq
        self.page_tabs.add(page, title, closable=True, select=False)
        self._pages.append({"page": page, "kind": kind, "title": title,
                            "closable": True})
        # 第一个同类页签保留旧属性名：外壳与测试都按它取控件
        if kind == "cmd" and self.cmd_page is None:
            self.cmd_page = page
        if kind == "files" and self.files_page is None:
            self.files_page = page
        if select:
            self.page_tabs.select(page)
        self._update_pages_label()
        return page

    def ensure_page(self, kind):
        """取该类页签的第一个；一个都没有就补一个。

        外部脚本与回归测试按老名字取「命令终端 / 文件浏览」（9030 页那一层还会
        转发 out_text / v_cmd / v_remote_path 之类），1.28.3 起这两页默认不开，
        所以由这里补出来——取一次控件就多一个页签，比抛 AttributeError 好。
        """
        page = self.cmd_page if kind == "cmd" else self.files_page
        if page is not None:
            # 页在、但还没列过目录（例如上线前就开着或刚被清空）：补一次，
            # 否则调用方取到的是一个空白列表。已列过的页由 _loaded_files 挡住。
            if kind == "files":
                self._on_page_selected(page)
            return page
        return self._new_page(kind)

    def _on_page_selected(self, page):
        """切到某个页签：文件浏览第一次露脸时自动列一次目录。"""
        entry = next((one for one in self._pages if one["page"] is page), None)
        if entry is None or entry["kind"] != "files":
            return
        if page in self._loaded_files or not self.online:
            return
        self._loaded_files.add(page)
        page.refresh(initial=True)

    def _current_page(self, kind=None):
        """当前选中的页签；指定 kind 时只在该类型的页签里找。"""
        page = self.page_tabs.current_page()
        entry = next((one for one in self._pages if one["page"] is page), None)
        if entry is not None and (kind is None or entry["kind"] == kind):
            return page
        if kind is not None:
            for one in self._pages:
                if one["kind"] == kind:
                    return one["page"]
            return None
        return page

    def _close_page(self, page):
        """关掉一个页签；固定页（信息概览）拒绝关闭并说明原因。"""
        entry = next((one for one in self._pages if one["page"] is page), None)
        if entry is None:
            if page is self.overview_page:
                self.alog("「信息概览」是固定页签，不能关闭", "warn")
            return False
        if not entry["closable"]:
            self.alog("「%s」是固定页签，不能关闭" % entry["title"], "warn")
            return False
        idx = self._pages.index(entry)
        # 先让页面自己收尾（文件页要摘拖放钩子：挂钩按顶层窗口共用）
        closer = getattr(page, "shutdown", None)
        if callable(closer):
            try:
                closer()
            except Exception:        # noqa: BLE001 - 关页失败不该挡住关闭
                pass
        self.page_tabs.forget(page)
        try:
            page.destroy()
        except tk.TclError:
            pass
        self._pages.remove(entry)
        self._loaded_files.discard(page)
        if page is self.cmd_page:
            self.cmd_page = next((one["page"] for one in self._pages
                                  if one["kind"] == "cmd"), None)
        if page is self.files_page:
            self.files_page = next((one["page"] for one in self._pages
                                    if one["kind"] == "files"), None)
        # 接替者：优先原位置右边那一页，否则左边，最后回到概览
        nxt = self._pages[min(idx, len(self._pages) - 1)]
        self.page_tabs.select(nxt["page"])
        self._update_pages_label()
        return True

    def _close_current(self, index=None):
        """关闭当前页签（或指定序号的页签）；固定页会被拒绝并返回 False。"""
        page = (self.page_tabs.current_page() if index is None
                else self.page_tabs.page_of(index))
        if page is None:
            return False
        return self._close_page(page)

    def _update_pages_label(self):
        if not hasattr(self, "lbl_pages"):
            return
        cmd = len([one for one in self._pages if one["kind"] == "cmd"])
        files = len([one for one in self._pages if one["kind"] == "files"])
        try:
            self.lbl_pages.config(text="终端 %d · 文件浏览 %d" % (cmd, files))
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
            # 1.28.3：默认不开终端。没人开终端时，回显不能悄悄丢掉，落到会话日志。
            self.alog(text, tag or "info")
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
        self._busy_ops = getattr(self, "_busy_ops", 0) + 1

        def finished(result=None, error=None):
            self._busy_ops = max(0, getattr(self, "_busy_ops", 1) - 1)
            if error is not None:
                failed(error)
                return
            if on_done is not None:
                on_done(result)

        def failed(exc):
            self.alog("失败: %s" % exc, "err")
            if on_error is not None:
                on_error(exc)

        self.app.bg.submit(fn, on_done=finished,
                           on_error=lambda exc: finished(None, exc))

    def ask(self, title, prompt, initial=""):
        return self.panel.ask(title, prompt, initial=initial)

    def confirm(self, text):
        return self.panel.confirm(text)

    # ============================================================ 投放与连接
    def deploy(self, plan):
        """投放：向目标机 9030 发 killallproc，让它把共享通道的脚本跑起来。

        plan 的键：host / ip / wait / mode / interp / py_exe / ps_fallback。
        端口不在这里挑了：1.29.0 起所有目标共用一个脚本服务与一个反连端口
        （见 features/agent/hub.py）——否则脚本重连的地址每次都不同，「断线后自己
        回来」就永远等不到。
        """
        if self._deploying:
            self.alog("正在投放中，请等待或点「取消」", "warn")
            return False
        if self.online:
            # 同一台机器已经在线：再投一次只会多跑一个脚本（两个脚本互相顶掉连接、
            # 日志刷屏）。要重连请先断开，或直接对当前连接继续操作（1.45.3）。
            self.alog("目标 %s 已在线，无需重复投放；要重连请先断开再投放"
                      % (plan.get("host") or self.host), "warn")
            return False
        self.host = plan["host"]
        self._local_ip = plan["ip"]
        self._deploying = True
        self._cancelled = False
        #: 本次投放还在等「第一次回连」。首次回连必须静默接上，不能弹窗 ——
        #: 弹窗只属于「异常断开之后目标机自己敲门」（1.30.2 修）。
        self._expect_agent = True
        self._actual_ports = None
        self._set_state(STATE_DEPLOYING, "● 投放中…", COLOUR_WAIT)
        self.overview_page.set_pending("投放中…")
        self.alog("本机地址 %s；目标 %s" % (plan["ip"], plan["host"]), "info")
        if plan["mode"] == "python":
            self.alog("目标端模式：python（解释器 %s%s）"
                      % (plan["py_exe"] or plan["interp"],
                         "，绝对路径" if plan["py_exe"] else ""), "info")
        else:
            self.alog("目标端模式：powershell", "info")

        # 共享通道必须在**主线程**里取：ensure_hub 要读端口配置（Tk 变量）。
        # 后台线程只负责起服务与发 UDP，不碰任何 Tk 对象。
        try:
            hub = self.panel.ensure_hub()
        except Exception as exc:          # noqa: BLE001 - 起不来就按投放失败处理
            self._deploy_failed(exc)
            return False

        def work():
            ports = hub.start(plan["ip"])
            cmd3 = hub.cmd3(plan["ip"], mode=plan["mode"],
                            interp=plan["interp"], py_exe=plan["py_exe"],
                            ps_fallback=bool(plan["ps_fallback"]))
            # 把真正下发的命令行写进日志：解释器/路径/兜底是否成型一眼可见
            self.alog("下发命令：%s" % cmd3, "dim")
            res = S.deploy_agent_cmd3(plan["host"], cmd3)
            return ports, res, plan

        self.app.bg.submit(work, on_done=self._deploy_sent,
                           on_error=self._deploy_error)
        return True

    def _deploy_sent(self, payload):
        ports, res, plan = payload
        if self._cancelled:
            self.alog("投放已取消：共享通道仍在监听，目标机脚本回来时不会被自动接入",
                      "warn")
            return
        self.session = self.panel.hub
        self._actual_ports = (ports["http"], ports["rev"])
        self.alog("共享通道：脚本 HTTP %d / 反连 %d（所有目标共用）"
                  % (ports["http"], ports["rev"]), "info")
        # 发送侧的结论：目标 9030 没监听 / 目标不可达时，反连永远不会来，
        # 这里立刻判失败。必须和「等待超时」分开——超时要等满 max(10, wait)
        # 秒才有结论，而这种情况是**确定的**，等再久也不会有反连。
        blocker = S.deploy_blocker(self.host, res)
        if blocker:
            kind = res.get("kind") or ""
            short = {"refused": "9030 未监听",
                     "unreach": "目标不可达"}.get(kind, "投递失败")
            self._deploy_failed(blocker, short=short)
            return
        self._deploying = False
        self.panel._sync_row(self)
        self.overview_page.set_link(target=self.host, ports=self.ports_text(),
                                    local=self._local_ip)
        if self.online:
            # 目标机抢在 UDP 调用返回前就连上了：_on_online 已把状态切到已连接，
            # 这里不能再写「等待反连」——那正是「刚连上就跳回等待」的来源之一。
            self.alog("killallproc 已发出（sent=%s）；目标机已回连"
                      % (res.get("sent"),), "info")
            self.overview_page.set_link(target=self.host, ports=self.ports_text(),
                                        local=self._local_ip,
                                        online_at=self._online_at)
            self.panel._refresh_buttons()
            return
        self.overview_page.set_pending("等待反连…")
        self.alog("killallproc 已发出（sent=%s）；等待目标回连…"
                  % (res.get("sent"),), "info")
        self._set_state(STATE_WAITING, "● 等待反连…", COLOUR_WAIT)
        self.panel._refresh_buttons()
        self._start_countdown(ports["rev"], plan["wait"])

    def _deploy_error(self, exc):
        """投放链路上抛出的异常（起共享通道失败、生成命令失败…）：判失败。"""
        self._deploy_failed(exc)

    def _deploy_failed(self, exc, short="投递失败"):
        """投放失败：立刻收尾，绝不再等反连（等待只在「确实发出去了」时才成立）。

        注意不要停共享通道：它是所有目标共用的，停掉等于把所有在线目标的监听一起拔了。
        目标端脚本连不上时会自己保活重试，与这里的失败互不影响。
        """
        self._deploying = False
        self._expect_agent = False
        self._watch_stop.set()          # 万一起了倒计时：立刻停
        self._actual_ports = None
        self._set_state(STATE_FAILED, "● " + short, COLOUR_BAD)
        self.overview_page.set_offline(short)
        self.alog("投放失败: %s" % exc, "err")
        self.panel.note("目标 %s %s" % (self.label(), exc), "err")
        self.panel._refresh_buttons()

    def _start_countdown(self, rev_port, limit):
        """倒计时线程：目标回连成功或超时就退出（常驻 1s 轮询，不占 CPU）。"""
        limit = max(10, int(limit or 120))

        def loop():
            for left in range(limit, 0, -1):
                if self.agent is not None or self.session is None:
                    return
                self.app.bg.post(lambda l=left: self._tick_waiting(l, rev_port))
                if self._watch_stop.wait(1.0):
                    return
            if self.agent is None:
                self.app.bg.post(self._deploy_timeout)

        self._watch_stop.clear()
        threading.Thread(target=loop, name="agent-countdown", daemon=True).start()

    def _tick_waiting(self, left, rev_port):
        """倒计时文案（主线程）：执行时再核对状态，排队期间已连上的就是过期回调。"""
        if self.agent is not None or self.state != STATE_WAITING:
            return
        self._set_state(STATE_WAITING,
                        "● 等待反连 %ds（端口 %d）" % (left, rev_port),
                        COLOUR_WAIT)

    def _deploy_timeout(self):
        if self.agent is not None or self.state != STATE_WAITING:
            return                       # 最后一刻连上了 / 已取消：这条超时是迟到回调
        self._deploying = False
        self._expect_agent = False
        self._set_state(STATE_TIMEOUT, "● 反连超时", COLOUR_BAD)
        self.overview_page.set_offline("反连超时")
        self.alog("等待反连超时：检查目标是否能访问本机端口、PowerShell 是否被策略拦截；"
                  "目标端脚本若已跑起来，它会每 %ds 重试一次，连上会自动弹窗" % RECONNECT_HINT,
                  "err")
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
        # 概览页：先落状态与本次连接的事实，再去目标机取 INFO / PWD（后台线程）
        self._online_at = time.strftime("%H:%M:%S")
        self._connected_ts = time.time()
        self.overview_page.set_online(greeting)
        self.overview_page.set_link(target=self.host, ports=self.ports_text(),
                                    local=self._local_ip,
                                    online_at=self._online_at)
        self.overview_page.refresh()
        # 连上就抓一张远程桌面：概览页的第一屏应该看得见对方，而不是只有文字
        self.overview_page.grab_shot()
        # 已经开着的终端/文件页也要跟着这次上线动：终端补一行握手记录，
        # 文件页标记成「未列过」——重连后目录内容可能变了。
        restore_files = []
        for one in self._pages:
            if one["kind"] == "cmd":
                try:
                    one["page"].append("[已连接] %s\n" % greeting)
                except tk.TclError:
                    pass
            elif one["kind"] == "files":
                page = one["page"]
                if page in self._loaded_files and getattr(page, "_cur_path", ""):
                    restore_files.append(page)   # 重连后回到原目录，不重置成 system32
                self._loaded_files.discard(page)
        self._on_page_selected(self.page_tabs.current_page())
        for page in restore_files:
            self.app.bg.post(lambda p=page: p.restore_after_reconnect())
        self._start_watch()
        self.panel._refresh_buttons()

    def _start_watch(self):
        """心跳：每目标一条线程，5 秒 PING 一次（实现见 agent/heartbeat.py）。"""
        self._watch_stop.clear()
        watch_start(self, self._watch_stop)

    def _on_lost(self, agent=None, gen=None):
        """心跳失败：**不撤监听、不发 BYE**，目标端脚本会自己重连回来。

        这是「异常断开」与「主动断开」的分界：异常断开时脚本必须继续活着，
        否则目标关机/工具箱闪退之后就再也没有人能发起恢复。
        """
        if gen is not None and gen != getattr(self, "_watch_gen", gen):
            return                       # 旧心跳线程的迟到回调，忽略
        if agent is not None and self.agent is not None and agent is not self.agent:
            return                       # 判死的不是当前这条连接
        if agent is not None and self.agent is None:
            return                       # 已经掉线过了：重复的判死回调只处理一次
        self._set_state(STATE_LOST, "● 已断开（等待脚本重连）", COLOUR_BAD)
        self.overview_page.set_offline("已断开（等待重连）")
        self._expect_agent = False
        self.alog("连接断开：目标端脚本仍在运行，会每 %ds 自动重连；"
                  "重连上会弹窗询问是否恢复。若要彻底清理，点「断开」发退出指令"
                  % RECONNECT_HINT, "warn")
        self.panel.note("目标 %s 连接断开，等待脚本自己回来" % self.label(), "warn")
        self.agent = None
        self.panel._refresh_buttons()

    def attach(self, agent):
        """把一条（可能来自恢复的）连接接到本目标上，并沿用原有状态栏。"""
        if agent is None:
            return False
        self._expect_agent = False
        # 目标机自报的计算机名留一份：它下次用主机名敲门时也认得出（IP 变了也不丢）
        name = (getattr(agent, "host", "") or "").strip()
        if name:
            self.host_name = name
        old = self.agent
        self.agent = agent
        self.session = self.panel.hub
        if old is not None and old is not agent:
            try:
                old.close()             # 旧连接可能只是半死：直接关，不发 BYE
            except Exception:
                pass
        self._on_online()
        return True

    def cancel_deploy(self):
        """取消投放：停倒计时、标记取消，服务端由 _deploy_sent 或这里回收。"""
        self._watch_stop.set()
        self._deploying = False
        # 取消途中才建好的会话由 _deploy_sent 回收（R37 竞态）
        self._cancelled = True
        self._expect_agent = False
        self.session = None
        self._set_state(STATE_CANCELLED, "● 已取消", COLOUR_GREY)
        self.overview_page.set_offline("已取消")
        # 共享通道是所有目标共用的，取消一次投放不能把它关掉
        self.alog("已取消本次投放（共享通道保持监听）", "warn")
        self.panel._refresh_buttons()

    def disconnect(self):
        """主动断开（1.29.0）：发 BYE 让目标端脚本清理痕迹并退出。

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
        self.overview_page.set_offline("未连接")
        self.alog("已断开目标 %s" % self.label(), "info")

        def work():
            if agent is not None:
                # BYE = 主动断开：目标端脚本回 BYEOK 后清理自身痕迹并退出
                ok = False
                try:
                    ok = agent.bye()
                except Exception as exc:      # noqa: BLE001
                    self.alog("发送退出指令失败: %s" % exc, "warn")
                try:
                    agent.close()
                except Exception as exc:      # noqa: BLE001
                    self.alog("关闭 Agent 连接失败: %s" % exc, "err")
                return ok
            return None

        def done(replied):
            self._closing = False
            if replied:
                self.alog("目标端已确认退出并清理脚本", "done")
            elif replied is not None:
                self.alog("目标端没有回 BYEOK（老版本脚本）：连接已关闭，但脚本可能仍在"
                          "目标机重连。若它回来，可以再点「断开」或直接忽略", "warn")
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
        agent = self.agent
        self.agent = None
        self.session = None

        if agent is not None:
            def close_agent():
                # 正常关闭工具箱 = 主动断开：发 BYE，脚本清理后退出；
                # 异常退出（任务管理器结束/闪退）根本走不到这里，脚本会保活重连。
                try:
                    agent.bye(wait=1.0)
                finally:
                    agent.close()
            stop_with_timeout("目标 %s 的连接" % self.label(), close_agent,
                              self._log_direct)


__all__ = ["TargetView", "STATE_TEXT", "STATE_COLOUR", "STATE_IDLE",
           "STATE_DEPLOYING", "STATE_WAITING", "STATE_ONLINE", "STATE_LOST",
           "STATE_TIMEOUT", "STATE_CANCELLED", "STATE_FAILED",
           "stop_with_timeout", "COLOUR_GREY", "COLOUR_WAIT", "COLOUR_OK",
           "COLOUR_BAD"]
