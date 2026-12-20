# -*- coding: utf-8 -*-
"""教师端二级弹窗：按官方 skin XML 建模，调用 classroom 报文与启动器。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog

from oseasy_toolkit.app.gui.dialog.teacher_dialogs import _BaseDialog, _label
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import (
    SegmentedControl, ThemeButton, ThemeCheckbox, ThemeEntry, ThemeSelect)
from oseasy_toolkit.app.gui.theme.panels import SectionCard, ThemeText


def _row(parent, text, family, row, hint=None):
    _label(parent, text, family).grid(row=row, column=0, sticky="e",
                                      padx=(12, 6), pady=5)
    return ThemeEntry(parent, width=24, family=family,
                      hint_key=hint or text)


def _foot(dialog, primary_text, primary_cmd, family):
    foot = tk.Frame(dialog.body, bg=PAL.PANEL)
    foot.pack(fill="x", pady=(10, 0))
    dialog.lbl_status = _label(foot, "", family, fg=PAL.MUTED)
    dialog.lbl_status.pack(side="left")
    ThemeButton(foot, "关闭", dialog.destroy, variant="secondary",
                family=family, padx=12, pady=4).pack(side="right")
    if primary_text:
        dialog.btn_primary = ThemeButton(
            foot, primary_text, primary_cmd, variant="primary",
            bold=True, family=family, padx=16, pady=4)
        dialog.btn_primary.pack(side="right", padx=(0, 8))
    return foot


class ScreenBroadcastDialog(_BaseDialog):
    """官方 BroadCast.xml / BroadCastRect.xml + MainLogic 屏幕广播三模式。"""

    def __init__(self, parent, tab, kind="screen"):
        title = "区域广播" if kind == "area" else "屏幕广播"
        _BaseDialog.__init__(self, parent, tab, title, min_width=520)
        self.tab = tab
        self.kind = kind
        family = self._family
        card = SectionCard(self.body, "广播设置", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)
        if kind != "area":
            _label(form, "广播范围", family).grid(
                row=0, column=0, sticky="e", padx=(12, 6), pady=5)
            self.seg_mode = SegmentedControl(
                form, tab.v_bcast_mode,
                [("全屏", "全屏"), ("窗口", "窗口"), ("区域", "区域")],
                command=self._mode_changed, family=family)
            self.seg_mode.grid(row=0, column=1, columnspan=3, sticky="w", pady=5)
        _label(form, "组播组", family).grid(
            row=1, column=0, sticky="e", padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_bcast_group, width=18,
                   family=family, hint_key="组播组").grid(
            row=1, column=1, sticky="w", pady=5)
        _label(form, "端口", family).grid(
            row=1, column=2, sticky="e", padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_bcast_port, width=8,
                   family=family, hint_key="端口").grid(
            row=1, column=3, sticky="w", pady=5)
        _label(form, "编码器", family).grid(
            row=2, column=0, sticky="e", padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_bcast_encoder, width=18,
                   family=family, hint_key="编码器").grid(
            row=2, column=1, sticky="w", pady=5)
        _label(form, "校验端口", family).grid(
            row=2, column=2, sticky="e", padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_bcast_verity, width=8,
                   family=family, hint_key="校验端口").grid(
            row=2, column=3, sticky="w", pady=5)
        if kind == "area" or True:
            _label(form, "区域矩形（左 / 上 / 宽 / 高）", family).grid(
                row=3, column=0, sticky="e", padx=(12, 6), pady=5)
            box = tk.Frame(form, bg=PAL.CARD)
            box.grid(row=3, column=1, columnspan=3, sticky="w", pady=5)
            for var, key in ((tab.v_bcast_left, "左"),
                             (tab.v_bcast_top, "上"),
                             (tab.v_bcast_width, "宽"),
                             (tab.v_bcast_height, "高")):
                ThemeEntry(box, textvariable=var, width=7, family=family,
                           hint_key=key).pack(side="left", padx=(0, 6))
        ThemeCheckbox(form, "实时语音", variable=tab.v_bcast_start_sound,
                      bg=PAL.CARD, family=family,
                      hint_key="实时语音").grid(row=4, column=1, sticky="w", pady=4)
        ThemeCheckbox(form, "本地音频", variable=tab.v_bcast_local_sound,
                      bg=PAL.CARD, family=family,
                      hint_key="本地音频").grid(row=4, column=2, sticky="w", pady=4)
        _foot(self, "开始广播", self.start, family)
        self.btn_stop = ThemeButton(self.lbl_status.master, "停止广播",
                                    self.stop, variant="danger",
                                    family=family, padx=12, pady=4)
        self.btn_stop.pack(side="right", padx=(0, 8))
        self._mode_changed()
        self.place_near(parent)

    def _mode_changed(self):
        if self.kind == "area":
            self.tab.v_bcast_mode.set("区域")

    def start(self):
        self.lbl_status.config(text="正在启动…")
        ok, msg = self.tab.start_screen_broadcast(self.kind)
        self.lbl_status.config(text=msg, fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def stop(self):
        ok, msg = self.tab.stop_screen_broadcast()
        self.lbl_status.config(text=msg, fg=PAL.ONLINE if ok else PAL.WARN)
        return ok

    def destroy(self):
        self.tab._screen_dialog = None
        _BaseDialog.destroy(self)


class StudentDemoDialog(_BaseDialog):
    """官方 DemoFromStu.xml / DemoRemoteControl.xml：学生演示/遥控转播控制条。"""

    def __init__(self, parent, tab, kind="xsys"):
        title = "遥控转播" if kind == "ykzb" else "学生演示"
        _BaseDialog.__init__(self, parent, tab, title, min_width=430)
        self.tab = tab
        self.kind = kind
        family = self._family
        card = SectionCard(self.body, "演示选项", family=family)
        card.pack(fill="x")
        form = card.body
        SegmentedControl(form, tab.v_demo_show, [("显示窗口", "显示窗口"),
                                                  ("隐藏窗口", "隐藏窗口")],
                         family=family).grid(row=0, column=0, sticky="w",
                                             padx=12, pady=6)
        ThemeCheckbox(form, "学生声音", variable=tab.v_demo_sound,
                      bg=PAL.CARD, family=family,
                      hint_key="学生声音").grid(row=1, column=0, sticky="w",
                                                 padx=12, pady=4)
        ThemeCheckbox(form, "窗口广播", variable=tab.v_demo_wsize,
                      bg=PAL.CARD, family=family,
                      hint_key="窗口广播").grid(row=2, column=0, sticky="w",
                                                 padx=12, pady=4)
        _foot(self, "开始演示", self.start, family)
        self.btn_stop = ThemeButton(self.lbl_status.master, "停止演示",
                                    self.stop, variant="danger",
                                    family=family, padx=12, pady=4)
        self.btn_stop.pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def start(self):
        ok, msg = self.tab.start_student_demo(self.kind)
        self.lbl_status.config(text=msg, fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def stop(self):
        ok, msg = self.tab.stop_student_demo()
        self.lbl_status.config(text=msg, fg=PAL.ONLINE if ok else PAL.WARN)
        return ok

    def destroy(self):
        self.tab._demo_dialog = None
        _BaseDialog.destroy(self)


class RemoteWatchDialog(_BaseDialog):
    """官方 RemoteWatch.xml + RemoteSetDlg.xml：遥控监看设置。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "遥控监看", min_width=460)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "监看设置", family=family)
        card.pack(fill="x")
        form = card.body
        SegmentedControl(form, tab.v_watch_mode,
                         [("单人监看", "单人监看"), ("全部监看", "全部监看")],
                         family=family).grid(row=0, column=0, columnspan=2,
                                             sticky="w", padx=12, pady=6)
        _label(form, "轮循时间（秒）", family).grid(row=1, column=0, sticky="e",
                                                  padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_watch_interval, width=8,
                   family=family, hint_key="轮循时间").grid(
            row=1, column=1, sticky="w", pady=5)
        _label(form, "监看数量", family).grid(row=2, column=0, sticky="e",
                                              padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_watch_count, width=8,
                   family=family, hint_key="监看数量").grid(
            row=2, column=1, sticky="w", pady=5)
        _foot(self, "开始监看", self.start, family)
        self.btn_stop = ThemeButton(self.lbl_status.master, "停止监看",
                                    self.stop, variant="danger",
                                    family=family, padx=12, pady=4)
        self.btn_stop.pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def start(self):
        ok = self.tab.send_remote_watch(True)
        self.lbl_status.config(text="已发送监看请求" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def stop(self):
        ok = self.tab.send_remote_watch(False)
        self.lbl_status.config(text="已停止监看" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.WARN)
        return ok

    def destroy(self):
        self.tab._watch_dialog = None
        _BaseDialog.destroy(self)


class DrumDialog(_BaseDialog):
    """官方 TeaMusicalWnd.xml：击鼓传花。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "击鼓传花", min_width=460)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "击鼓传花", family=family)
        card.pack(fill="x")
        form = card.body
        _label(form, "已就绪！", family, font=(family, 10, "bold")).pack(
            anchor="w", padx=12, pady=(8, 4))
        ThemeCheckbox(form, "跳过未签到且未定义学生", variable=tab.v_drum_skip,
                      bg=PAL.CARD, family=family,
                      hint_key="跳过未签到且未定义学生").pack(anchor="w",
                                                             padx=12, pady=4)
        _foot(self, "开始", self.start, family)
        self.btn_stop = ThemeButton(self.lbl_status.master, "停止",
                                    self.stop, variant="danger",
                                    family=family, padx=12, pady=4)
        self.btn_stop.pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def start(self):
        ok = self.tab.send_drum(True)
        self.lbl_status.config(text="击鼓传花已开始" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def stop(self):
        ok = self.tab.send_drum(False)
        self.lbl_status.config(text="击鼓传花已停止" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.WARN)
        return ok

    def destroy(self):
        self.tab._drum_dialog = None
        _BaseDialog.destroy(self)


class ElectronicAnswerDialog(_BaseDialog):
    """官方 TeaElectronicAnswerWnd.xml：电子抢答。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "电子抢答", min_width=520)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "电子抢答", family=family)
        card.pack(fill="x")
        form = card.body
        _label(form, "输入题目:", family).grid(row=0, column=0, sticky="e",
                                             padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_answer_question, width=40,
                   family=family, hint_key="输入题目").grid(
            row=0, column=1, sticky="we", pady=5, padx=(0, 12))
        _label(form, "抢答状态", family).grid(row=1, column=0, sticky="e",
                                             padx=(12, 6), pady=5)
        _label(form, "准备中......", family, name="lbl_answer_state").grid(
            row=1, column=1, sticky="w", pady=5)
        row = tk.Frame(form, bg=PAL.CARD)
        row.grid(row=2, column=0, columnspan=2, sticky="w", padx=12, pady=8)
        ThemeButton(row, "开始", lambda: self._send("start"),
                    variant="primary", bold=True, family=family,
                    padx=16, pady=4).pack(side="left")
        ThemeButton(row, "停止", lambda: self._send("stop"),
                    variant="danger", family=family,
                    padx=16, pady=4).pack(side="left", padx=(8, 0))
        ThemeButton(row, "对", lambda: self._send("yes"),
                    variant="secondary", family=family,
                    padx=16, pady=4).pack(side="left", padx=(8, 0))
        ThemeButton(row, "错", lambda: self._send("no"),
                    variant="secondary", family=family,
                    padx=16, pady=4).pack(side="left", padx=(8, 0))
        _foot(self, None, None, family)
        self.place_near(parent)

    def _send(self, action):
        ok = self.tab.send_electronic_answer(action)
        self.lbl_status.config(text="已发送：%s" % action if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def destroy(self):
        self.tab._answer_dialog = None
        _BaseDialog.destroy(self)


class MusicDialog(_BaseDialog):
    """音乐播放：文件路径 + 播放/停止（StartingMusical 0x51）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "音乐播放", min_width=520)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "音乐文件", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)
        _label(form, "文件路径:", family).grid(row=0, column=0, sticky="e",
                                              padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_music_path, width=34,
                   family=family, hint_key="音乐文件路径").grid(
            row=0, column=1, sticky="we", pady=5)
        ThemeButton(form, "浏览...", self._browse, variant="secondary",
                    family=family, padx=8, pady=2).grid(
            row=0, column=2, padx=(6, 12), pady=5)
        _foot(self, "播放", self.play, family)
        self.btn_stop = ThemeButton(self.lbl_status.master, "停止",
                                    self.stop, variant="danger",
                                    family=family, padx=12, pady=4)
        self.btn_stop.pack(side="right", padx=(0, 8))
        self.place_near(parent)

    def _browse(self):
        path = filedialog.askopenfilename(
            parent=self, title="选择音乐文件",
            filetypes=[("音频文件", "*.mp3 *.wav *.wma *.m4a"), ("所有文件", "*.*")])
        if path:
            self.tab.v_music_path.set(path)

    def play(self):
        ok = self.tab.send_music(self.tab.v_music_path.get())
        self.lbl_status.config(text="已开始播放" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def stop(self):
        ok = self.tab.send_music("")
        self.lbl_status.config(text="已停止播放" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.WARN)
        return ok

    def destroy(self):
        self.tab._music_dialog = None
        _BaseDialog.destroy(self)


class CallSignDialog(_BaseDialog):
    """官方 CallSignWnd.xml：电子点名。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "电子点名", min_width=600)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "学生签到", family=family)
        card.pack(fill="both", expand=True)
        form = card.body
        self.txt_list = ThemeText(form, height=7, wrap="none", family=family,
                                  hint_key="学生签到列表")
        self.txt_list.pack(fill="both", expand=True, padx=12, pady=(4, 8))
        self._refresh()
        opts = tk.Frame(form, bg=PAL.CARD)
        opts.pack(fill="x", padx=12, pady=2)
        ThemeCheckbox(opts, "学号必填", variable=tab.v_sign_num,
                      bg=PAL.CARD, family=family, hint_key="学号必填").pack(
            side="left")
        ThemeCheckbox(opts, "院系必填", variable=tab.v_sign_dept,
                      bg=PAL.CARD, family=family, hint_key="院系必填").pack(
            side="left", padx=(12, 0))
        _foot(self, "开始点名", self.start, family)
        self.place_near(parent)

    def _refresh(self):
        rows = ["签到状态        学号        姓名        计算机        登录时间"]
        for _iid, info in sorted(self.tab._students.items()):
            rows.append("未签到          %-8s    %-8s    %-10s    %s" % (
                info.get("seat") or "-", info.get("user") or "-",
                info.get("pc") or "-", info.get("time") or "-"))
        try:
            self.txt_list.configure(state="normal")
            self.txt_list.delete("1.0", "end")
            self.txt_list.insert("1.0", "\n".join(rows))
            self.txt_list.configure(state="disabled")
        except tk.TclError:
            pass

    def start(self):
        ok = self.tab.send_call_sign()
        self.lbl_status.config(text="已开始点名" if ok else "没有可点名的学生",
                               fg=PAL.ONLINE if ok else PAL.WARN)
        self._refresh()
        return ok

    def destroy(self):
        self.tab._sign_dialog = None
        _BaseDialog.destroy(self)


class FixedPositionDialog(_BaseDialog):
    """官方 FixedPosition.xml：学生固定位置上机。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "学生固定位置上机", min_width=520)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "固定位置上机", family=family)
        card.pack(fill="x")
        form = card.body
        _label(form, "班级座位模型:", family).grid(row=0, column=0, sticky="e",
                                                padx=(12, 6), pady=5)
        ThemeSelect(form, textvariable=tab.v_fixed_class,
                    values=("当前班级",), width=20, family=family,
                    hint_key="班级座位模型").grid(row=0, column=1, sticky="w",
                                                pady=5)
        _label(form, "学生登录自动完成电子点名:", family).grid(
            row=1, column=0, sticky="e", padx=(12, 6), pady=5)
        SegmentedControl(form, tab.v_fixed_autosign,
                         [("是", "是"), ("否", "否")],
                         family=family).grid(row=1, column=1, sticky="w", pady=5)
        _label(form, "学生机登录界面字段:", family).grid(
            row=2, column=0, sticky="e", padx=(12, 6), pady=5)
        SegmentedControl(form, tab.v_fixed_shownum,
                         [("学号", "学号"), ("考号", "考号")],
                         family=family).grid(row=2, column=1, sticky="w", pady=5)
        _label(form, "说明：设置后教师机重启需重新设置；座位模型未更新请先重启教师机。",
               family, fg=PAL.MUTED, wraplength=440, justify="left").grid(
            row=3, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 4))
        _foot(self, "确定", self.confirm, family)
        self.place_near(parent)

    def confirm(self):
        ok = self.tab.send_fixed_position(
            autosign=self.tab.v_fixed_autosign.get() == "是",
            shownum=self.tab.v_fixed_shownum.get() == "学号")
        self.lbl_status.config(text="已下发固定位置" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        if ok:
            self.destroy()
        return ok

    def destroy(self):
        self.tab._fixed_dialog = None
        _BaseDialog.destroy(self)


class RemotePowerDialog(_BaseDialog):
    """官方 RemoteShutDownWnd.xml：远程关机 / 远程重启。"""

    def __init__(self, parent, tab, kind="shutdown"):
        title = "远程重启" if kind == "restart" else "远程关机"
        _BaseDialog.__init__(self, parent, tab, title, min_width=560)
        self.tab = tab
        self.kind = kind
        family = self._family
        card = SectionCard(self.body, "关机提示", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)
        SegmentedControl(form, tab.v_power_mode,
                         [("提示", "提示"), ("立即", "立即")],
                         family=family).grid(row=0, column=0, columnspan=2,
                                             sticky="w", padx=12, pady=6)
        _label(form, "提示信息（最多255字符）", family).grid(
            row=1, column=0, sticky="e", padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_power_text, width=40,
                   family=family, hint_key="提示信息").grid(
            row=1, column=1, sticky="we", pady=5, padx=(0, 12))
        _label(form, "显示该消息时长（秒）", family).grid(
            row=2, column=0, sticky="e", padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_power_second, width=8,
                   family=family, hint_key="显示该消息时长").grid(
            row=2, column=1, sticky="w", pady=5)
        _foot(self, "确定", self.confirm, family)
        self.place_near(parent)

    def confirm(self):
        immediate = self.tab.v_power_mode.get() == "立即"
        text = "" if immediate else self.tab.v_power_text.get().strip()
        try:
            second = 0 if immediate else int(self.tab.v_power_second.get() or 0)
        except ValueError:
            self.lbl_status.config(text="时长需要整数", fg=PAL.DANGER)
            return False
        ok = self.tab.send_remote_power(self.kind, text, second)
        self.lbl_status.config(text="已发送" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        if ok:
            self.destroy()
        return ok

    def destroy(self):
        self.tab._power_dialog = None
        _BaseDialog.destroy(self)


class HomeworkDialog(_BaseDialog):
    """官方 FileTransfer.xml：选择文件/目标/存放路径后走 8555/9100 下发。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "下发作业", min_width=600)
        self.tab = tab
        self._busy = False
        family = self._family
        card = SectionCard(self.body, "文件下发", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)
        _label(form, "作业文件:", family).grid(row=0, column=0, sticky="e",
                                              padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_hw_path, width=38,
                   family=family, hint_key="作业文件").grid(
            row=0, column=1, sticky="we", pady=5)
        ThemeButton(form, "浏览...", self._browse, variant="secondary",
                    family=family, padx=8, pady=2).grid(
            row=0, column=2, padx=(6, 12), pady=5)
        _label(form, "接收对象:", family).grid(row=1, column=0, sticky="e",
                                              padx=(12, 6), pady=5)
        labels = tab.student_target_labels()
        if tab.v_hw_target.get() not in labels:
            tab.v_hw_target.set("所有学生")
        self.cbo_target = ThemeSelect(
            form, textvariable=tab.v_hw_target, values=tuple(labels),
            width=26, family=family, hint_key="接收对象")
        self.cbo_target.grid(row=1, column=1, columnspan=2, sticky="w", pady=5)
        _label(form, "存放路径:", family).grid(row=2, column=0, sticky="e",
                                              padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_hw_dir, width=38,
                   family=family, hint_key="存放路径").grid(
            row=2, column=1, columnspan=2, sticky="we", pady=5,
            padx=(0, 12))
        _label(form, "流程：0x19 通知 -> 学生连 8555 收文件清单 -> 教师连 9100 推送数据。",
               family, fg=PAL.MUTED, wraplength=540, justify="left").grid(
            row=3, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 4))
        _foot(self, "开始下发", self.confirm, family)
        self.place_near(parent)

    def _browse(self):
        path = filedialog.askopenfilename(parent=self, title="选择要下发的文件")
        if path:
            self.tab.v_hw_path.set(path)

    def confirm(self):
        path = self.tab.v_hw_path.get().strip()
        if not path or not os.path.isfile(path):
            self.lbl_status.config(text="请选择存在的文件", fg=PAL.DANGER)
            return False
        if self._busy:
            return False
        self._busy = True
        self.lbl_status.config(text="正在下发 %s…" % os.path.basename(path),
                               fg=PAL.MUTED)
        target = self.tab.v_hw_target.get() or "所有学生"
        self.tab.start_homework_transfer(
            path, self.tab.v_hw_dir.get(), target, on_done=self._done)
        return True

    def _done(self, results):
        self._busy = False
        if not self.winfo_exists():
            return
        ok = sum(1 for item in results if item.get("ok"))
        total = len(results)
        if total and ok == total:
            text, color = "下发完成：%d/%d" % (ok, total), PAL.ONLINE
        elif ok:
            text, color = "部分成功：%d/%d" % (ok, total), PAL.WARN
        else:
            text, color = "下发失败：0/%d" % total, PAL.DANGER
        self.lbl_status.config(text=text, fg=color)

    def destroy(self):
        self.tab._hw_dialog = None
        _BaseDialog.destroy(self)


class ExamControlDialog(_BaseDialog):
    """在线考试：开始/暂停/继续/结束（0x32-0x35）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "在线考试", min_width=520)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "考试控制", family=family)
        card.pack(fill="x")
        row = card.body
        for text, action, variant in (("开始考试", "start", "primary"),
                                      ("暂停考试", "pause", "secondary"),
                                      ("继续考试", "continue", "secondary"),
                                      ("结束考试", "end", "danger")):
            ThemeButton(row, text, lambda a=action: self._send(a),
                        variant=variant, family=family, padx=12, pady=4).pack(
                side="left", padx=6, pady=10)
        _foot(self, None, None, family)
        self.place_near(parent)

    def _send(self, action):
        ok = self.tab.send_exam_control(action)
        self.lbl_status.config(text="已发送：%s" % action if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def destroy(self):
        self.tab._exam_dialog = None
        _BaseDialog.destroy(self)


class ExamSendDialog(_BaseDialog):
    """官方 ExamSendExaminationWnd.xml：下发试卷（文件 + 开始考试）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "下发试卷", min_width=560)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "下发试卷", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)
        _label(form, "试卷文件:", family).grid(row=0, column=0, sticky="e",
                                              padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_exam_path, width=36,
                   family=family, hint_key="试卷文件").grid(
            row=0, column=1, sticky="we", pady=5)
        ThemeButton(form, "导入试卷", self._browse, variant="secondary",
                    family=family, padx=8, pady=2).grid(
            row=0, column=2, padx=(6, 12), pady=5)
        _label(form, "说明：先发送 0x68 通知学生进入考试状态；文件数据面后续版本接入。",
               family, fg=PAL.MUTED, wraplength=490, justify="left").grid(
            row=1, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 4))
        _foot(self, "开始考试", self.confirm, family)
        self.place_near(parent)

    def _browse(self):
        path = filedialog.askopenfilename(parent=self, title="导入试卷")
        if path:
            self.tab.v_exam_path.set(path)

    def confirm(self):
        ok = self.tab.send_exam_file_notify()
        self.lbl_status.config(text="已发送下发通知" if ok else "发送失败",
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        if ok:
            self.destroy()
        return ok

    def destroy(self):
        self.tab._exam_send_dialog = None
        _BaseDialog.destroy(self)


class WhiteboardDialog(_BaseDialog):
    """电子白板：0x71 开启/关闭（SwitchOnWhiteboard）。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "电子白板", min_width=380)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "电子白板", family=family)
        card.pack(fill="x")
        row = card.body
        ThemeButton(row, "开启白板", lambda: self._send(True),
                    variant="primary", bold=True, family=family,
                    padx=16, pady=4).pack(side="left", padx=12, pady=10)
        ThemeButton(row, "关闭白板", lambda: self._send(False),
                    variant="danger", family=family,
                    padx=16, pady=4).pack(side="left", pady=10)
        _foot(self, None, None, family)
        self.place_near(parent)

    def _send(self, enable):
        ok = self.tab.send_whiteboard(enable)
        self.lbl_status.config(text="已开启白板" if ok and enable else
                               ("已关闭白板" if ok else "发送失败"),
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def destroy(self):
        self.tab._whiteboard_dialog = None
        _BaseDialog.destroy(self)


class ScreenRecordDialog(_BaseDialog):
    """屏幕录制：0x6E 开始 / 0x75 停止。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "屏幕录制", min_width=380)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "屏幕录制", family=family)
        card.pack(fill="x")
        row = card.body
        ThemeButton(row, "开始录制", lambda: self._send(True),
                    variant="primary", bold=True, family=family,
                    padx=16, pady=4).pack(side="left", padx=12, pady=10)
        ThemeButton(row, "停止录制", lambda: self._send(False),
                    variant="danger", family=family,
                    padx=16, pady=4).pack(side="left", pady=10)
        _foot(self, None, None, family)
        self.place_near(parent)

    def _send(self, start):
        ok = self.tab.send_screen_record(start)
        self.lbl_status.config(text="已开始录制" if ok and start else
                               ("已停止录制" if ok else "发送失败"),
                               fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def destroy(self):
        self.tab._record_dialog = None
        _BaseDialog.destroy(self)


class ScreenPlaybackDialog(_BaseDialog):
    """官方 ScreenRecordPlayback.xml：屏幕回放/录屏管理。"""

    def __init__(self, parent, tab):
        _BaseDialog.__init__(self, parent, tab, "屏幕回放", min_width=520)
        self.tab = tab
        family = self._family
        card = SectionCard(self.body, "录屏管理", family=family)
        card.pack(fill="x")
        form = card.body
        form.columnconfigure(1, weight=1)
        SegmentedControl(form, tab.v_playback_mode,
                         [("屏幕回放", "屏幕回放"), ("文件备份", "文件备份"),
                          ("文件导入", "文件导入")],
                         family=family).grid(row=0, column=0, columnspan=3,
                                             sticky="w", padx=12, pady=6)
        _label(form, "文件路径:", family).grid(row=1, column=0, sticky="e",
                                              padx=(12, 6), pady=5)
        ThemeEntry(form, textvariable=tab.v_playback_path, width=36,
                   family=family, hint_key="回放文件路径").grid(
            row=1, column=1, sticky="we", pady=5)
        ThemeButton(form, "浏览...", self._browse, variant="secondary",
                    family=family, padx=8, pady=2).grid(
            row=1, column=2, padx=(6, 12), pady=5)
        _foot(self, "打开", self.open, family)
        self.place_near(parent)

    def _browse(self):
        path = filedialog.askopenfilename(parent=self, title="选择录屏文件")
        if path:
            self.tab.v_playback_path.set(path)

    def open(self):
        ok, msg = self.tab.open_playback(self.tab.v_playback_path.get())
        self.lbl_status.config(text=msg, fg=PAL.ONLINE if ok else PAL.DANGER)
        return ok

    def destroy(self):
        self.tab._playback_dialog = None
        _BaseDialog.destroy(self)


__all__ = [
    "ScreenBroadcastDialog", "StudentDemoDialog", "RemoteWatchDialog",
    "DrumDialog", "ElectronicAnswerDialog", "MusicDialog", "CallSignDialog",
    "FixedPositionDialog", "RemotePowerDialog", "HomeworkDialog",
    "ExamControlDialog", "ExamSendDialog", "WhiteboardDialog", "ScreenRecordDialog",
    "ScreenPlaybackDialog"
]
