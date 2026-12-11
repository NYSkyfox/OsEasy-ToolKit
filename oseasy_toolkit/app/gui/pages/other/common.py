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
from oseasy_toolkit.app.gui.common.widgets import LogPanel, save_text_dialog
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


STALL_SECONDS = 8.0

#: 三个画面方案各自的一句取舍说明（界面里显示在单选下面）
KIND_TIPS = {
    PLAYER.KIND_FFMPEG: "ffmpeg 原生窗口：窗口是 ffmpeg 自己开的，拉大会花屏，"
                        "启动时会问要不要顺手打「整窗刷」补丁（16 字节）",
    PLAYER.KIND_WINDOW: "自带窗口：黑底画布自己贴图，窗口拉成什么形状都等比居中、四周加黑边",
    PLAYER.KIND_VLC: "VLC 窗口：用学生端安装目录里那份 vlc.exe，真正的播放器，同样支持拉伸",
}

#: 「收流方案」下拉：两条管线二选一（画面样式仍由下面三个单选决定）
#:   direct —— 收流端重组出整帧 H.264 后**直接**喂给解码器（裸流走 stdin）
#:   ts     —— 整帧封成 MPEG-TS，经本地 HTTP 交给播放器（兼容外部播放器/PotPlayer）
SCHEME_DIRECT = "direct"
SCHEME_TS = "ts"
SCHEME_LABELS = {
    SCHEME_DIRECT: "新方案：直连 H.264（低延迟，推荐）",
    SCHEME_TS: "现有方案：TS + 本地 HTTP（兼容外部播放器）",
}

#: 选了「ffmpeg 原生窗口」但那份 ffmpeg 还没打补丁时，启动前的询问文案
PATCH_ASK = (
    "当前方案是「ffmpeg 原生窗口」，但学生端自带的那份 ffmpeg 还没打过「整窗刷」补丁。\n\n"
    "为什么建议修补：它的 SDL 输出设备每帧只把「画面矩形」推到屏幕，刷黑的四周上不去 —— "
    "一旦把播放窗口拉大，就会出现画面错位、旧帧残留（花屏）。\n\n"
    "修补只改 16 个字节，写前自动备份成 ffmpeg.exe.bak，随时可还原；"
    "补丁页里也能单独打/还原。\n\n"
    "点「是」= 现在修补（推荐）；点「否」= 先不修补，照样启动，只是拉大窗口会花屏。"
)


def _exe_hint(kind):
    """按播放方式给出「该填哪个可执行文件」的提示名。"""
    names = PLAYER.EXE_NAMES.get(kind) or ("ffmpeg.exe",)
    return names[0] if os.name == "nt" else names[-1]


def _brief(text, lines=2, width=110):
    """把多行说明压到前几行：界面只给结论，细节留在日志里。"""
    kept = []
    for line in str(text).splitlines():
        line = line.strip()
        if not line:
            continue
        kept.append(line if len(line) <= width else line[:width - 1] + "…")
        if len(kept) >= lines:
            break
    return "\n".join(kept) or "（无）"
# 自动监听轮询间隔（秒）——兜底值，实际取「间隔设置」里的 cast.watch_s
WATCH_INTERVAL = 1.0


def _cast_timing(key, fallback):
    """读「可调间隔」；配置坏了就用兜底常数，保证广播直连仍能跑。"""
    try:
        from oseasy_toolkit.features.preferences import timing
        return timing.get(key)
    except Exception:            # noqa: BLE001
        return fallback
