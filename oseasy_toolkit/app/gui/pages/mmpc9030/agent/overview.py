# -*- coding: utf-8 -*-
"""信息概览页：每个目标的第一个页签，固定存在、不可关闭。

它替代了旧版「右侧默认开一个黑底命令终端」的做法：还没连上时先给一屏说明，连上
之后把目标机的身份事实摆在一处，而不是先给一片空终端让人自己敲 whoami。

三块内容：

    左列：设备信息 ← INFO（whoami | 会话ID | 主机名 | OS）+ PWD
          本次连接 ← 本地已知：目标地址、两个端口、本机地址、上线时刻
    右列：桌面预览 ← SHOT，实拍缩略图 + 自动截图 + 另存当前帧（逻辑在 shotview.py）

前两块要过网络，所以走 host.run 丢到后台线程取，回来再填控件——主线程只碰界面。
连接、投放、断开三个时刻由 TargetView 通知本页（set_pending / set_online /
set_offline），本页不知道连接是怎么建立的。

1.28.5 把「桌面预览」那一整块（定时器、抓取、保存、缩放）拆进 shotview.py：拆之前
本文件 458 行，抓取逻辑与身份展示互相挤在一起，改一半得先翻过另一半。
"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.agent.shotview import ShotView
from oseasy_toolkit.config import ui

#: 设备信息（来自 INFO / PWD）
INFO_ROWS = (
    ("hostname", "主机名"),
    ("user", "登录身份"),
    ("sid", "会话 ID"),
    ("os", "操作系统"),
    ("pwd", "当前目录"),
)

#: 本次连接（本地就能给出，不必问目标机）
LINK_ROWS = (
    ("target", "目标地址"),
    ("ports", "服务端口"),
    ("local", "本机地址"),
    ("online_at", "上线时间"),
)

COLOUR_OK = "#1e7b34"


class OverviewPage(ttk.Frame):
    """信息概览：状态行 + 两张键值表 + 远程桌面。

    对上面（TargetView）暴露：
      set_pending(text) / set_online(greeting) / set_offline(text)
      set_link(target=, ports=, local=, online_at=)
      refresh()      重新向目标机要一次 INFO/PWD（未连接时只更新提示语）
      grab_shot()    让目标机截一张屏并显示（转发到 ShotView）
      values()       当前展示的键值（测试与截图脚本用）
    """

    def __init__(self, parent, host):
        ttk.Frame.__init__(self, parent, padding=(6, 4))
        self.host = host            # TargetView：要 agent / run() / alog()
        self._labels = {}
        self._values = {}
        self._busy = False
        self._session_warned = False
        self._build()
        self._render()

    # ================================================================ 构建
    def _build(self):
        head = ttk.Frame(self)
        head.pack(side="top", fill="x")
        self.lbl_state = ttk.Label(head, text="● 未连接",
                                   foreground=ui.COLOR_MUTED)
        self.lbl_state.pack(side="left")
        self.btn_refresh = ttk.Button(head, text="刷新信息", width=9,
                                      command=self.refresh)
        self.btn_refresh.pack(side="right")
        self.lbl_msg = ttk.Label(head, text="", foreground=ui.COLOR_MUTED)
        self.lbl_msg.pack(side="left", padx=(12, 0))

        self.hint = ttk.Label(self, text="", foreground=ui.COLOR_MUTED,
                              wraplength=880, justify="left")
        self.hint.pack(side="top", fill="x", pady=(8, 0))

        body = ttk.Frame(self)
        # 两列：左列上下放设备信息 + 本次连接，右列整块留给桌面预览。
        # uniform 固定 2:3 比例，右侧预览不会因左侧文字长度而左右晃动。
        body.pack(side="top", fill="both", expand=True, pady=(10, 0))
        body.columnconfigure(0, weight=2, uniform="overview")
        body.columnconfigure(1, weight=3, uniform="overview")
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nsew")
        left.columnconfigure(0, weight=1)
        self.box_info = ttk.Labelframe(left, text="设备信息", padding=(10, 6))
        self.box_info.grid(row=0, column=0, sticky="we")
        self.box_link = ttk.Labelframe(left, text="本次连接", padding=(10, 6))
        self.box_link.grid(row=1, column=0, sticky="we", pady=(10, 0))
        self._rows(self.box_info, INFO_ROWS)
        self._rows(self.box_link, LINK_ROWS)
        self._build_shot(body)
        # 不再另加一行常驻说明：hint 已经承担「信息来源 / 怎么刷新」这两句，
        # 两处写同一件事只会在页尾多出一段永远不更新的灰字。

    def _rows(self, box, rows):
        for idx, (key, title) in enumerate(rows):
            ttk.Label(box, text=title + "：",
                      foreground=ui.COLOR_MUTED).grid(row=idx, column=0,
                                                      sticky="nw", pady=3)
            lab = ttk.Label(box, text="—", wraplength=320, justify="left")
            lab.grid(row=idx, column=1, sticky="w", padx=(8, 0), pady=3)
            self._labels[key] = lab
        box.columnconfigure(1, weight=1)

    def _build_shot(self, body):
        """右列：桌面预览（自己管定时器与保存，本页只负责摆位置）。"""
        self.shot = ShotView(body, self.host)
        self.shot.grid(row=0, column=1, sticky="nsew", padx=(10, 0))

    # ================================================================ 状态
    def _set_status(self, text, colour):
        try:
            self.lbl_state.config(text=text, foreground=colour)
        except tk.TclError:
            pass

    def set_pending(self, text="投放中…"):
        self._set_status("● " + text, ui.COLOR_NOTICE)
        self._msg("正在建立连接…")
        self.shot.stop()
        self.shot.set_placeholder("连接后自动显示桌面预览")

    def set_online(self, greeting=""):
        label = "● 已连接"
        if greeting:
            label += "  " + greeting
        self._set_status(label, COLOUR_OK)
        self._msg("正在读取设备信息…")
        self.shot.start()          # 实时截图：只有本页可见时才会真的发命令

    def set_offline(self, text="未连接"):
        self._set_status("● " + text, ui.COLOR_MUTED)
        self._msg("下面是最后一次读到的信息" if self._values else "")
        self.shot.stop()
        self.shot.set_placeholder("已断开：下面是最后一次抓到的画面")

    def set_link(self, target=None, ports=None, local=None, online_at=None):
        """本次连接的事实（目标地址 / 端口 / 本机地址 / 上线时间）。"""
        for key, value in (("target", target), ("ports", ports),
                           ("local", local), ("online_at", online_at)):
            if value:
                self._values[key] = value
        self._render()

    def values(self):
        return dict(self._values)

    def _msg(self, text):
        try:
            self.lbl_msg.config(text=text)
        except tk.TclError:
            pass

    # ============================================ 桌面预览（转发到 ShotView）
    # 外壳、回归测试与截图脚本一直按概览页上的名字取这些控件，转发保留。
    box_shot = property(lambda self: self.shot)
    lbl_shot = property(lambda self: self.shot.lbl_shot)
    btn_save = property(lambda self: self.shot.btn_save)
    chk_live = property(lambda self: self.shot.chk_live)
    e_interval = property(lambda self: self.shot.e_interval)
    v_live = property(lambda self: self.shot.v_live)
    v_interval = property(lambda self: self.shot.v_interval)
    _shot_img = property(lambda self: self.shot.image)
    _shot_raw = property(lambda self: self.shot.raw)

    def grab_shot(self, *args, **kwargs):
        return self.shot.grab(*args, **kwargs)

    def save_shot(self, *args, **kwargs):
        return self.shot.save(*args, **kwargs)

    def start_live(self):
        self.shot.start()

    def stop_live(self):
        self.shot.stop()

    def interval_seconds(self):
        return self.shot.interval_seconds()

    def _on_interval_change(self, event=None):
        return self.shot._on_interval_change(event)

    # ================================================================ 读取
    def refresh(self, *_args, **_kwargs):
        agent = getattr(self.host, "agent", None)
        if agent is None:
            self._msg("尚未连接：先在左侧选中目标并点「投放 Agent」")
            return False
        if self._busy:
            return False
        self._busy = True
        self._refresh_state(False)
        self._msg("正在读取设备信息…")
        self.host.run(self._fetch, on_done=self._filled, on_error=self._failed)
        return True

    def _refresh_state(self, able):
        try:
            self.btn_refresh.config(state="normal" if able else "disabled")
        except tk.TclError:
            pass

    def _fetch(self):
        """后台线程：问目标机要 INFO 与 PWD，返回要显示的键值。"""
        agent = self.host.agent
        info = list(agent.info() or [])
        pwd = ""
        try:
            pwd = agent.pwd() or ""
        except Exception:            # noqa: BLE001 - 老 Agent 没有 PWD：留空即可
            pwd = ""
        return {
            "user": info[0] if len(info) > 0 else "",
            "sid": info[1] if len(info) > 1 else "",
            "hostname": info[2] if len(info) > 2 else "",
            "os": info[3] if len(info) > 3 else "",
            "pwd": pwd,
        }

    def _filled(self, data):
        self._busy = False
        self._refresh_state(True)
        if isinstance(data, dict):
            self._values.update({k: v for k, v in data.items() if v})
        self._render()
        self._msg("上次读取 " + time.strftime("%H:%M:%S"))
        # 会话 0 = MMPC 服务会话：Agent 自己没有交互桌面，但 1.46.0 起截图会转到
        # 当前登录用户会话里执行（WTSQueryUserToken + CreateProcessAsUser），所以不再
        # 关掉实时截图，只提示一句；没有用户登录时会截失败并报错。
        sid = str(self._values.get("sid") or "").strip()
        if sid == "0" and not self._session_warned:
            self._session_warned = True
            self.host.alog("目标机的 Agent 在会话 0（服务会话）：截图会转到当前登录用户"
                           "会话里执行；没有已登录用户时截图会失败", "info")

    def _failed(self, exc):
        self._busy = False
        self._refresh_state(True)
        self._msg("读取设备信息失败：%s" % (exc,))

    # ================================================================ 显示
    def _render(self):
        for key, lab in self._labels.items():
            value = self._values.get(key) or ""
            try:
                lab.configure(text=value or "—")
            except tk.TclError:
                return
        known = self._values.get("hostname") or self._values.get("user")
        text = ("以上是目标机自报的身份与目录；命令终端与文件窗格各自独立，"
                "从页签末尾的 ＋ 打开。" if known else
                "尚未取到设备信息：点上方「投放 Agent」连接目标（连上会自动读取），"
                "也可连上后点右上「刷新」。")
        try:
            self.hint.config(text=text)
        except tk.TclError:
            pass


__all__ = ["OverviewPage", "INFO_ROWS", "LINK_ROWS"]
