# -*- coding: utf-8 -*-
"""伪学生端二级弹窗：沿用教师端同一套自绘主题控件。

对应官方学生端 XML：StuSendMsgWnd / 电子白板 / StudentRankingList /
StuSubmitFileWnd / StuSetConfigWnd 等；均为本地窗口，不改变主连接线程。
"""
from __future__ import annotations

import os
import time
import tkinter as tk
from tkinter import filedialog

from oseasy_toolkit.app.gui.dialog.teacher_dialogs import _BaseDialog, _label
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import (
    ThemeButton, ThemeCheckbox, ThemeEntry, ThemeSelect)
from oseasy_toolkit.app.gui.theme.panels import (
    SectionCard, ThemeText, ThemedLog)
from oseasy_toolkit.features.proto9003 import student as S


def _local_path(path):
    return os.path.abspath(os.path.expanduser(str(path or "").strip()))


class StudentChatDialog(_BaseDialog):
    """收发消息（0x10 UTF-16LE 双向）：历史 + 输入 + Enter/Ctrl+Enter 发送。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "收发消息", min_width=540)
        self.tab = tab
        f = self._family
        card = SectionCard(self.body, "消息记录", family=f)
        card.pack(fill="both", expand=True)
        card.body.columnconfigure(0, weight=1)
        card.body.rowconfigure(0, weight=1)
        self.history = ThemedLog(card.body, height=10, family=f)
        self.history.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        box = SectionCard(self.body, "发送消息", family=f)
        box.pack(fill="x", pady=(8, 0))
        self.txt = ThemeText(box.body, height=4, width=46, wrap="word",
                             family=f, hint_key="消息内容")
        self.txt.pack(fill="x", padx=8, pady=(6, 4))
        row = tk.Frame(box.body, bg=PAL.CARD)
        row.pack(fill="x", padx=8, pady=(0, 6))
        self.v_mode = tk.StringVar(value="按 Enter 发送")
        self.cbo_mode = ThemeSelect(
            row, textvariable=self.v_mode,
            values=("按 Enter 发送", "按 Ctrl+Enter 发送"), width=17,
            family=f, bg=PAL.CARD, hint_key="发送方式")
        self.cbo_mode.pack(side="left")
        ThemeButton(row, "清空", self.clear, variant="secondary",
                    family=f, padx=10, pady=3).pack(side="right")
        self.btn_send = ThemeButton(row, "发送", self.send, variant="primary",
                                    bold=True, family=f, padx=14, pady=3)
        self.btn_send.pack(side="right", padx=(0, 6))
        self.lbl_status = _label(box.body, "", f, bg=PAL.CARD, fg=PAL.MUTED)
        self.lbl_status.pack(anchor="w", padx=8, pady=(0, 6))
        self.txt.bind("<Return>", self._on_return)
        self.txt.bind("<Control-Return>", self._on_ctrl_return)
        self.load_history()
        self.place_near(parent)

    def load_history(self):
        self.history.clear()
        for who, text in list(getattr(self.tab, "chat_history", [])):
            self.history.log("%s：%s" % (who, text),
                             "done" if who == "我" else "info")
        self.lbl_status.config(text="共 %d 条消息" % len(
            getattr(self.tab, "chat_history", [])))

    def append_message(self, who, text):
        self.history.log("%s：%s" % (who, text),
                         "done" if who == "我" else "info")

    def _on_return(self, _event=None):
        if self.v_mode.get().startswith("按 Enter"):
            self.send()
            return "break"
        return None

    def _on_ctrl_return(self, _event=None):
        if self.v_mode.get().startswith("按 Ctrl+Enter"):
            self.send()
            return "break"
        return None

    def send(self):
        text = self.txt.get("1.0", "end").strip()
        if not text:
            self.lbl_status.config(text="消息内容为空")
            return False
        if self.tab.client is None:
            self.lbl_status.config(text="未连接教师端，无法发送")
            return False
        try:
            self.tab.client.send_text(text)
        except Exception as exc:            # noqa: BLE001
            self.lbl_status.config(text="发送失败：%s" % exc)
            return False
        self.tab.record_chat("我", text)
        self.append_message("我", text)
        self.tab._update_msg_count()
        self.txt.delete("1.0", "end")
        self.lbl_status.config(text="已发送（cmd 0x10）")
        return True

    def clear(self):
        self.txt.delete("1.0", "end")
        self.lbl_status.config(text="已清空输入")


class StudentWhiteboardDialog(_BaseDialog):
    """电子白板：本地画布；教师端 cmd 0x71 也可唤起。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "电子白板", min_width=560)
        self.tab = tab
        f = self._family
        card = SectionCard(self.body, "画布", family=f)
        card.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(card.body, width=600, height=380,
                                bg="#ffffff", highlightthickness=1,
                                highlightbackground=PAL.BORDER, bd=0)
        self.canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self._color = "#1f2d3d"
        self._last = None
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        bar = tk.Frame(self.body, bg=PAL.PANEL)
        bar.pack(fill="x", pady=(8, 0))
        for color, name in (("#1f2d3d", "黑"), ("#c53030", "红"),
                            ("#1e8e46", "绿"), ("#2562a8", "蓝")):
            sw = tk.Frame(bar, bg=color, width=20, height=20, cursor="hand2")
            sw.pack(side="left", padx=(0, 6))
            sw.bind("<Button-1>", lambda _e, c=color: setattr(self, "_color", c))
        ThemeButton(bar, "清空", self.clear, variant="secondary",
                    family=f, padx=10, pady=3).pack(side="right")
        ThemeButton(bar, "关闭", self.destroy, variant="primary",
                    family=f, padx=12, pady=3).pack(side="right", padx=(0, 6))
        self.place_near(parent)

    def _press(self, event):
        self._last = (event.x, event.y)

    def _drag(self, event):
        if self._last is None:
            self._last = (event.x, event.y)
            return
        x0, y0 = self._last
        self.canvas.create_line(x0, y0, event.x, event.y, fill=self._color,
                                width=3, capstyle=tk.ROUND, smooth=True)
        self._last = (event.x, event.y)

    def _release(self, _event):
        self._last = None

    def clear(self):
        self.canvas.delete("all")


class StudentRankingDialog(_BaseDialog):
    """奖励排行榜 / 红花：显示教师 0x73 / 0x74 数据。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "奖励排行榜", min_width=480)
        self.tab = tab
        f = self._family
        card = SectionCard(self.body, "排行榜与红花", family=f)
        card.pack(fill="both", expand=True)
        self.txt = ThemeText(card.body, height=12, width=52, wrap="word",
                             family=f, state="disabled")
        self.txt.pack(fill="both", expand=True, padx=8, pady=8)
        bar = tk.Frame(self.body, bg=PAL.PANEL)
        bar.pack(fill="x", pady=(8, 0))
        ThemeButton(bar, "刷新", self.refresh, variant="secondary",
                    family=f, padx=10, pady=3).pack(side="right")
        ThemeButton(bar, "关闭", self.destroy, variant="primary",
                    family=f, padx=12, pady=3).pack(side="right", padx=(0, 6))
        self.refresh()
        self.place_near(parent)

    def refresh(self):
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", self.tab.ranking_text())
        self.txt.configure(state="disabled")


class StudentSubmitDialog(_BaseDialog):
    """提交作业：选择文件，发送 cmd 0x60（可选附带 0x2F 文件内容）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "提交作业", min_width=540)
        self.tab = tab
        f = self._family
        self.v_path = tk.StringVar(value=getattr(tab, "last_submit_path", ""))
        card = SectionCard(self.body, "选择作业文件", family=f)
        card.pack(fill="x")
        row = card.body
        self.e_path = ThemeEntry(row, textvariable=self.v_path, width=38,
                                 family=f, hint_key="作业文件")
        self.e_path.grid(row=0, column=0, sticky="we", padx=(10, 6), pady=8)
        ThemeButton(row, "浏览…", self._browse, variant="secondary",
                    family=f, padx=10, pady=3).grid(row=0, column=1, padx=(0, 10))
        row.columnconfigure(0, weight=1)
        self.v_with_file = tk.BooleanVar(value=False)
        self.chk_with_file = ThemeCheckbox(
            card.body, "同时发送文件内容（cmd 0x2F）",
            variable=self.v_with_file, bg=PAL.CARD, family=f)
        self.chk_with_file.grid(row=1, column=0, columnspan=2, sticky="w",
                                padx=10, pady=(0, 8))
        self.lbl_status = _label(self.body, getattr(tab, "submit_status", ""),
                                 f, bg=PAL.PANEL, fg=PAL.MUTED)
        self.lbl_status.pack(anchor="w", pady=(6, 0))
        foot = tk.Frame(self.body, bg=PAL.PANEL)
        foot.pack(fill="x", pady=(8, 0))
        ThemeButton(foot, "关闭", self.destroy, variant="secondary",
                    family=f, padx=12, pady=4).pack(side="right")
        self.btn_submit = ThemeButton(foot, "提交", self.submit,
                                      variant="primary", bold=True,
                                      family=f, padx=16, pady=4)
        self.btn_submit.pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def _browse(self):
        path = filedialog.askopenfilename(parent=self, title="选择要提交的作业")
        if path:
            self.v_path.set(path)

    def submit(self):
        path = _local_path(self.v_path.get())
        if not path:
            self.lbl_status.config(text="请选择作业文件")
            return False
        if not os.path.isfile(path):
            self.lbl_status.config(text="文件不存在：%s" % path)
            return False
        if self.tab.client is None:
            self.lbl_status.config(text="未连接教师端，无法提交")
            return False
        try:
            self.tab.client.request_submit_file(path)
            if self.v_with_file.get():
                with open(path, "rb") as fh:
                    self.tab.client.send_file_bytes(fh.read())
        except Exception as exc:            # noqa: BLE001
            self.lbl_status.config(text="提交失败：%s" % exc)
            return False
        self.tab.note_submit(path, "已发送提交请求" +
                             (" + 文件内容" if self.v_with_file.get() else ""))
        self.lbl_status.config(text=self.tab.submit_status)
        return True


class StudentRecordDialog(_BaseDialog):
    """屏幕录制：本地逐帧采集桌面为 JPEG 序列（官方按钮 screen）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "屏幕录制", min_width=520)
        self.tab = tab
        f = self._family
        self._after = None
        self._running = False
        self._count = 0
        self._dir = ""
        card = SectionCard(self.body, "录制设置", family=f)
        card.pack(fill="x")
        body = card.body
        body.columnconfigure(1, weight=1)
        _label(body, "输出目录", f, bg=PAL.CARD).grid(
            row=0, column=0, sticky="e", padx=(10, 6), pady=6)
        self.v_dir = tk.StringVar(value=os.path.join(
            tab.v_rxdir.get().strip() or "received", "recordings"))
        self.e_dir = ThemeEntry(body, textvariable=self.v_dir, width=32,
                                family=f, hint_key="录制目录")
        self.e_dir.grid(row=0, column=1, sticky="we", pady=6)
        ThemeButton(body, "选择…", self._browse, variant="secondary",
                    family=f, padx=8, pady=2).grid(row=0, column=2, padx=(6, 10))
        _label(body, "间隔（秒）", f, bg=PAL.CARD).grid(
            row=1, column=0, sticky="e", padx=(10, 6), pady=6)
        self.v_interval = tk.StringVar(value="1.0")
        self.e_interval = ThemeEntry(body, textvariable=self.v_interval,
                                     width=8, family=f, hint_key="录制间隔")
        self.e_interval.grid(row=1, column=1, sticky="w", pady=6)
        self.lbl_count = _label(body, "已录 0 帧", f, bg=PAL.CARD, fg=PAL.MUTED)
        self.lbl_count.grid(row=2, column=0, columnspan=3, sticky="w",
                            padx=10, pady=(0, 8))
        foot = tk.Frame(self.body, bg=PAL.PANEL)
        foot.pack(fill="x", pady=(8, 0))
        self.lbl_status = _label(foot, "未开始", f, fg=PAL.MUTED)
        self.lbl_status.pack(side="left")
        ThemeButton(foot, "关闭", self._close, variant="secondary",
                    family=f, padx=12, pady=4).pack(side="right")
        self.btn_stop = ThemeButton(foot, "停止", self.stop, variant="secondary",
                                    family=f, padx=12, pady=4, state="disabled")
        self.btn_stop.pack(side="right", padx=(0, 6))
        self.btn_start = ThemeButton(foot, "开始录制", self.start,
                                     variant="primary", bold=True,
                                     family=f, padx=14, pady=4)
        self.btn_start.pack(side="right", padx=(0, 6))
        self.place_near(parent)

    def _browse(self):
        path = filedialog.askdirectory(parent=self, title="选择录制输出目录")
        if path:
            self.v_dir.set(path)

    def start(self):
        if self._running:
            return False
        try:
            interval = max(0.2, float(self.v_interval.get() or "1.0"))
        except ValueError:
            self.lbl_status.config(text="间隔必须是数字")
            return False
        base = _local_path(self.v_dir.get())
        if not base:
            self.lbl_status.config(text="请填写输出目录")
            return False
        try:
            os.makedirs(base, exist_ok=True)
        except OSError as exc:
            self.lbl_status.config(text="创建目录失败：%s" % exc)
            return False
        self._dir = os.path.join(base, time.strftime("rec_%Y%m%d-%H%M%S"))
        os.makedirs(self._dir, exist_ok=True)
        self._interval_ms = int(interval * 1000)
        self._running = True
        self._count = 0
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.lbl_status.config(text="录制中：%s" % self._dir)
        self.tab.log.log("屏幕录制开始 -> %s" % self._dir, "info")
        self.after(0, self._tick)
        return True

    def _tick(self):
        if not self._running:
            return
        data = S.capture_pil(1280, 80)
        if not data:
            try:
                from oseasy_toolkit.features.proto9003.screen_win import (
                    capture_desktop_jpeg)
                data = capture_desktop_jpeg(1280)
            except Exception:
                data = None
        if data:
            self._count += 1
            path = os.path.join(self._dir, "%06d.jpg" % self._count)
            try:
                with open(path, "wb") as fh:
                    fh.write(data)
            except OSError as exc:
                self.lbl_status.config(text="写帧失败：%s" % exc)
        self.lbl_count.config(text="已录 %d 帧" % self._count)
        if self._running:
            self._after = self.after(self._interval_ms, self._tick)

    def stop(self):
        if not self._running:
            return
        self._running = False
        if self._after is not None:
            try:
                self.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        self.lbl_status.config(text="已停止，共 %d 帧" % self._count)
        self.tab.log.log("屏幕录制结束：%d 帧 -> %s" % (self._count, self._dir),
                         "done")

    def _close(self):
        self.stop()
        self.destroy()

    def destroy(self):
        self.stop()
        _BaseDialog.destroy(self)


class StudentSettingsDialog(_BaseDialog):
    """学生端本地设置（座位 / 端口 / 手动教师机 / 接收目录）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "学生端设置", min_width=480)
        self.tab = tab
        f = self._family
        self.v_seat = tk.StringVar(value=tab.v_seat.get())
        self.v_port = tk.StringVar(value=tab.v_port.get())
        self.v_rxdir = tk.StringVar(value=tab.v_rxdir.get())
        self.v_manual = tk.BooleanVar(value=tab.v_manual.get())
        self.v_target = tk.StringVar(value=tab.v_manual_target.get())
        card = SectionCard(self.body, "连接参数", family=f)
        card.pack(fill="x")
        body = card.body
        body.columnconfigure(1, weight=1)
        _label(body, "座位", f, bg=PAL.CARD).grid(
            row=0, column=0, sticky="e", padx=(10, 6), pady=5)
        ThemeEntry(body, textvariable=self.v_seat, width=8, family=f,
                   hint_key="座位").grid(row=0, column=1, sticky="w", pady=5)
        _label(body, "教师机端口", f, bg=PAL.CARD).grid(
            row=1, column=0, sticky="e", padx=(10, 6), pady=5)
        ThemeEntry(body, textvariable=self.v_port, width=8, family=f,
                   hint_key="教师机端口").grid(row=1, column=1, sticky="w", pady=5)
        _label(body, "9100 接收目录", f, bg=PAL.CARD).grid(
            row=2, column=0, sticky="e", padx=(10, 6), pady=5)
        ThemeEntry(body, textvariable=self.v_rxdir, width=28, family=f,
                   hint_key="9100 接收目录").grid(row=2, column=1, sticky="we", pady=5)
        ThemeButton(body, "选择…", self._browse, variant="secondary",
                    family=f, padx=8, pady=2).grid(row=2, column=2, padx=(6, 10))
        ThemeCheckbox(body, "手动指定教师机", variable=self.v_manual,
                      bg=PAL.CARD, family=f).grid(row=3, column=0, columnspan=3,
                                                  sticky="w", padx=10, pady=4)
        ThemeEntry(body, textvariable=self.v_target, width=24, family=f,
                   hint_key="教师机地址").grid(row=4, column=0, columnspan=3,
                                              sticky="we", padx=10, pady=5)
        foot = tk.Frame(self.body, bg=PAL.PANEL)
        foot.pack(fill="x", pady=(8, 0))
        ThemeButton(foot, "取消", self.destroy, variant="secondary",
                    family=f, padx=12, pady=4).pack(side="right")
        ThemeButton(foot, "应用", self.apply, variant="primary", bold=True,
                    family=f, padx=16, pady=4).pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def _browse(self):
        path = filedialog.askdirectory(parent=self, title="选择接收目录")
        if path:
            self.v_rxdir.set(path)

    def apply(self):
        self.tab.v_seat.set(self.v_seat.get().strip() or "10")
        self.tab.v_port.set(self.v_port.get().strip() or "9003")
        self.tab.v_rxdir.set(self.v_rxdir.get().strip() or "received")
        self.tab.v_manual.set(bool(self.v_manual.get()))
        if self.v_target.get().strip():
            self.tab.v_manual_target.set(self.v_target.get().strip())
        self.tab._sync_manual()
        self.tab.log.log("学生端设置已应用", "done")
        self.destroy()


class StudentAboutDialog(_BaseDialog):
    """关于伪学生端。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "关于伪学生端", min_width=440)
        f = self._family
        card = SectionCard(self.body, "OsEasy 9003 学生端", family=f)
        card.pack(fill="both", expand=True)
        from oseasy_toolkit.config import app_info
        lines = (
            "版本：%s" % app_info.VERSION,
            "协议：9003 会话 / 8555 文件控制 / 9100 文件数据",
            "身份：cmd 0x06；缩略图：0x59 → 0x2B；消息：0x10；举手：0x11",
            "签到：0x0B；提交作业：0x60；发文件：0x2F",
            "白板/排行/红花/答题：0x71 / 0x73 / 0x74 / 0x52",
        )
        tk.Label(card.body, text="\n".join(lines), bg=PAL.CARD,
                 fg=PAL.TEXT, justify="left", anchor="w",
                 font=(f, 9)).pack(fill="both", expand=True, padx=10, pady=10)
        ThemeButton(self.body, "关闭", self.destroy, variant="primary",
                    family=f, padx=12, pady=4).pack(side="right", pady=(8, 0))
        self.place_near(parent)


__all__ = ["StudentChatDialog", "StudentWhiteboardDialog",
           "StudentRankingDialog", "StudentSubmitDialog",
           "StudentRecordDialog", "StudentSettingsDialog",
           "StudentAboutDialog"]
