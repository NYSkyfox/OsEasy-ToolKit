# -*- coding: utf-8 -*-
"""信息概览页：每个目标的第一个页签，固定存在、不可关闭。

它替代了旧版「右侧默认开一个黑底命令终端」的做法：还没连上时先给一屏说明，连上
之后把目标机的身份事实摆在一处，而不是先给一片空终端让人自己敲 whoami。

事实来源全部是 Agent 行协议已有的应答，不新增通道：

    INFO  → whoami | 会话ID | 主机名 | OS   （PowerShell 与 Python 两版 Agent 都有）
    PWD   → 远端当前目录                  （老 Agent 没有就留空，不报错）
    SHOT  → 目标机整屏 PNG                （连上后自动抓一张，也可点「抓屏」重抓）

前两者都要过网络，所以走 host.run 丢到后台线程取，回来再填控件——主线程只碰界面。
连接、投放、断开三个时刻由 TargetView 通知本页（set_pending / set_online /
set_offline），本页不知道连接是怎么建立的。

截图只存在内存里（PhotoImage），不写临时文件：用户要的是「看一眼对方屏幕」，
落盘由文件窗格的「截图」按钮负责，两者职责不重叠。
"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.config import ui
from oseasy_toolkit.features.udp import mmpc9030 as S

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

#: 缩略图的最大显示尺寸（像素）：超过就整数倍缩小，避免把整屏原图塞进页签
SHOT_MAX_W = 300
SHOT_MAX_H = 200


class OverviewPage(ttk.Frame):
    """信息概览：状态行 + 两张键值表 + 远程桌面缩略图。

    对上面（TargetView）暴露：
      set_pending(text) / set_online(greeting) / set_offline(text)
      set_link(target=, ports=, local=, online_at=)
      refresh()      重新向目标机要一次 INFO/PWD（未连接时只更新提示语）
      grab_shot()    让目标机截一张屏并显示（未连接时只提示，不发请求）
      values()       当前展示的键值（测试与截图脚本用）
    """

    def __init__(self, parent, host):
        ttk.Frame.__init__(self, parent, padding=(6, 4))
        self.host = host            # TargetView：要 agent / run() / alog()
        self._labels = {}
        self._values = {}
        self._busy = False
        self._shot_busy = False
        self._shot_img = None       # 必须留引用：PhotoImage 被回收后控件会变空白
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
        # 只横向铺满：三组内容贴着自身高度，下面的空白留给背景，
        # 而不是把空盒子拉到整页高（1.28.3 截图对比后定的）。
        body.pack(side="top", fill="x", pady=(10, 0))
        self.box_info = ttk.Labelframe(body, text="设备信息", padding=(10, 6))
        self.box_info.pack(side="left", fill="both", expand=True)
        self.box_link = ttk.Labelframe(body, text="本次连接", padding=(10, 6))
        self.box_link.pack(side="left", fill="both", expand=True,
                           padx=(10, 0))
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
            lab = ttk.Label(box, text="—", wraplength=380, justify="left")
            lab.grid(row=idx, column=1, sticky="w", padx=(8, 0), pady=3)
            self._labels[key] = lab
        box.columnconfigure(1, weight=1)

    def _build_shot(self, body):
        """远程桌面：目标机的实拍缩略图（走 Agent 的 SHOT，不落盘）。"""
        box = ttk.Labelframe(body, text="远程桌面", padding=(10, 6))
        box.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.box_shot = box
        head = ttk.Frame(box)
        head.pack(side="top", fill="x")
        self.btn_shot = ttk.Button(head, text="抓屏", width=6,
                                   command=self.grab_shot)
        self.btn_shot.pack(side="right")
        self.lbl_shot_info = ttk.Label(head, text="", foreground=ui.COLOR_MUTED)
        self.lbl_shot_info.pack(side="left")
        bg = ui.LOG_BACKGROUND
        try:
            bg = ttk.Style(self).lookup("TFrame", "background") or bg
        except tk.TclError:
            pass
        self.lbl_shot = tk.Label(box,
                                 text="连上目标后自动抓一张\n（也可以点右上「抓屏」重抓）",
                                 bg=bg, fg=ui.COLOR_MUTED, justify="center",
                                 width=30, height=8, bd=0)
        self.lbl_shot.pack(side="top", fill="both", expand=True, pady=(6, 0))

    # ================================================================ 状态
    def _set_status(self, text, colour):
        try:
            self.lbl_state.config(text=text, foreground=colour)
        except tk.TclError:
            pass

    def set_pending(self, text="投放中…"):
        self._set_status("● " + text, ui.COLOR_NOTICE)
        self._msg("正在建立连接…")
        self._shot_placeholder("连接建立后自动抓一张")

    def set_online(self, greeting=""):
        label = "● 已连接"
        if greeting:
            label += "  " + greeting
        self._set_status(label, COLOUR_OK)
        self._msg("正在读取设备信息…")

    def set_offline(self, text="未连接"):
        self._set_status("● " + text, ui.COLOR_MUTED)
        self._msg("下面是最后一次读到的信息" if self._values else "")
        self._shot_placeholder("已断开：下面是最后一次抓到的画面")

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

    # ============================================================ 远程桌面
    def _shot_placeholder(self, text):
        """没有截图时显示一句说明；已有截图就保持不动（断线后仍看得到最后一帧）。"""
        if self._shot_img is not None:
            return
        try:
            self.lbl_shot.config(image="", text=text)
            self.lbl_shot_info.config(text="")
        except tk.TclError:
            pass

    def _shot_state(self, able):
        try:
            self.btn_shot.config(state="normal" if able else "disabled")
        except tk.TclError:
            pass

    def grab_shot(self, *_args, **_kwargs):
        """让目标机截一张屏并显示在「远程桌面」里（数据只在内存，不落盘）。"""
        agent = getattr(self.host, "agent", None)
        if agent is None:
            self._msg("尚未连接：先在左侧选中目标并点「投放 Agent」")
            return False
        if self._shot_busy:
            return False
        self._shot_busy = True
        self._shot_state(False)
        try:
            self.lbl_shot_info.config(text="正在抓屏…")
        except tk.TclError:
            pass
        self.host.run(lambda: self.host.agent.shot(),
                      on_done=self._shot_done, on_error=self._shot_failed)
        return True

    def _shot_done(self, data):
        self._shot_busy = False
        self._shot_state(True)
        if not data:
            self._shot_failed(IOError("目标机返回了空数据"))
            return
        try:
            img = tk.PhotoImage(data=data)      # Tk 8.6 直接认 PNG
        except tk.TclError as exc:
            self._shot_failed(exc)
            return
        raw_w, raw_h = img.width(), img.height()
        factor = max(1, -(-raw_w // SHOT_MAX_W), -(-raw_h // SHOT_MAX_H))
        if factor > 1:
            img = img.subsample(factor, factor)
        self._shot_img = img
        try:
            self.lbl_shot.config(image=img, text="")
            self.lbl_shot_info.config(text="%dx%d · %s（缩到 1/%d）"
                                           % (raw_w, raw_h,
                                              S.natural_size(len(data)), factor))
        except tk.TclError:
            return
        self.host.alog("远程桌面截图已更新（%dx%d）" % (raw_w, raw_h), "done")

    def _shot_failed(self, exc):
        self._shot_busy = False
        self._shot_state(True)
        message = "抓屏失败：%s" % (exc,)
        try:
            self.lbl_shot.config(image="", text=message)
            self.lbl_shot_info.config(text="")
        except tk.TclError:
            return
        self.host.alog(message, "err")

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


__all__ = ["OverviewPage", "INFO_ROWS", "LINK_ROWS", "SHOT_MAX_W",
           "SHOT_MAX_H"]
