# -*- coding: utf-8 -*-
"""「其他」页：广播画面直连 + 本机 IP 配置。

页面分两块：上面「广播画面直连」占满主区域（可自动监听并拉起播放器），
下面「本机 IP」压成紧凑几行（座位号→IP→掩码/网关/DNS，改 IP 用）。右侧日志纵贯两行。

广播那块自己做「加组播 → 重组 H.264 分片」，之后有两种交法（见 SCHEME_*）：
「直连」把整帧裸 H.264 直接喂给解码器（默认，路径接近官方 ScreenRender.exe）；
「TS」再封成 MPEG-TS 走本地 HTTP（兼容外部播放器）。播放交给 ffmpeg
（优先学生端自带的那份）。键盘鼠标被锁、桌面被切发生在 MultiClient 侧，与本页无关。
"""
from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.picker import TeacherIpPicker
from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.log_area import LogArea
from oseasy_toolkit.app.gui import cast_window as CASTWIN
from oseasy_toolkit.domain import netplan as NETPLAN
from oseasy_toolkit.features.screencast import live as LIVECAST
from oseasy_toolkit.features.screencast import player as PLAYER
from oseasy_toolkit.features.screencast import view as CASTVIEW
from oseasy_toolkit.features.screencast import watchdog as WATCHDOG
from oseasy_toolkit.features.patch import ffmpeg_sdl as FFPATCH
from oseasy_toolkit.app.gui.common import notice as NOTICE
from oseasy_toolkit.platform.win import netcfg as NETCFG

# 画面停多久算「广播结束」（秒）——兜底值，实际取「间隔设置」里的 cast.stall_s

from oseasy_toolkit.app.gui.pages.other.cast import CastMixin
from oseasy_toolkit.app.gui.pages.other.net import NetMixin
from oseasy_toolkit.app.gui.pages.other.common import *  # noqa: F401,F403


class OtherTab(CastMixin, NetMixin, ttk.Frame):
    """其他工具：广播画面直连（CastMixin）+ 本机 IP（NetMixin），这里只装配。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self._adapters = []
        self._loading = False
        self.cast = None
        self.player = None
        self._watch_thread = None
        self._watch_stop = threading.Event()
        self._last_frames = 0
        self._last_progress = 0.0
        self._fps = 0.0
        self._fps_t = 0.0
        self._fps_frames = 0
        self._auto_pending = False     # 等教师机 IP 到手后再武装探测器
        self._suppress_auto = False    # 用户刚关掉播放窗口：广播还在也别立刻再开
        self._watch_cfg_cache = None   # 给 watchdog 线程读的配置快照（线程里不碰 tk）
        self._preview_job = None
        self._preview_active = False
        self._preview_size = None
        self._cast_tab = None
        self._build()
        # 全局探测：与页面是否可见无关，窗口不在前台也能发现广播
        self.watchdog = WATCHDOG.Watchdog(
            self._watch_config,
            lambda info: self.app.bg.post(lambda: self._watch_found(info)),
            on_log=lambda text, tag="info": self.app.bg.post(
                lambda: self._log(text, tag)))
        self.after(600, self._arm_if_enabled)
        self._preview_job = self.after(250, self._preview_tick)
    def _build(self):
        # 两件互不相干的事（投屏 / 改本机 IP）原来竖排堆在同一列，
        # 一屏塞两套表单再加右侧日志，谁也看不全。改成子页签（1.37.0）。
        self.sub = ttk.Notebook(self)
        self.sub.grid(row=0, column=0, sticky="nsew")
        cast_tab = ttk.Frame(self.sub, padding=(4, 6))
        net_tab = ttk.Frame(self.sub, padding=(4, 6))
        for holder in (cast_tab, net_tab):
            holder.columnconfigure(0, weight=1)
            holder.rowconfigure(0, weight=1)
        self._cast_tab = cast_tab
        self._build_cast(cast_tab)
        self._build_net(net_tab, row=0)
        self.sub.add(cast_tab, text="屏幕广播")
        self.sub.add(net_tab, text="本机 IP")

        self.log = LogArea(self, height=20, initialfile="other.log")
        self.log.grid(row=0, column=1, sticky="nsew")


        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)
        self._check_env()
        self._refresh_player_hint()
    def on_teachers_refreshed(self, result=None):
        """顶部刷新教师机列表后，把新 IP 同步到投屏区块的教师机输入框。"""
        try:
            self.picker.refresh_from_cache(result, announce=True)
        except Exception:            # noqa: BLE001 - 页面刷新失败不影响顶部按钮
            pass
    def _log(self, text, tag="info"):
        try:
            self.log.log(text, tag)
        except tk.TclError:
            pass
    def _save_log(self):
        return self.log.save()
    def _check_env(self):
        if not NETCFG.IS_WINDOWS:
            self._log("当前不是 Windows：本页只能预览 IP 命令，不能真正设置 IP", "warn")
            return
        if not NETCFG.is_admin():
            self._log("当前不是管理员：可以预览，但「应用」会被系统拒绝"
                      "（请右键以管理员身份运行）", "warn")
        else:
            self._log("已以管理员身份运行，可以直接应用 IP 设置", "info")
    def shutdown(self):
        """退出钩子：停监听、关播放器、停收流、恢复按钮状态。"""
        if self._preview_job is not None:
            try:
                self.after_cancel(self._preview_job)
            except Exception:            # noqa: BLE001
                pass
            self._preview_job = None
        try:
            self.watchdog.stop()
        except Exception:                 # noqa: BLE001 - 退出优先
            pass
        self._stop_watch()
        self._stop_player("程序退出")
        self._stop_preview()
        try:
            self.cast_preview.close()
        except Exception:                 # noqa: BLE001
            pass
        if self.cast is not None:
            try:
                self.cast.stop()
            except Exception:
                pass
            self.cast = None
        try:
            self.picker.shutdown()
        except Exception:
            pass
        self._cast_set_idle()
        self._set_busy(False)
