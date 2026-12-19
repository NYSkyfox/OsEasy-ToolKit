# -*- coding: utf-8 -*-
"""官方教师端功能图标：从厂商 skin 目录提取并统一成 24x24 白色透明 PNG。

图标按功能语义命名，保存在同目录的 icons/ 下；单个 24x24 PNG 体积很小，
随主题一起分发，运行时不依赖本机是否安装 OsEasy。来源（官方 skin 文件）：

    handshake <- StuWndHandBtn.png        identity <- element/pc_stu.png
    enable <- kslz.png                    session_config <- jiankanshezhi.png
    thumbnail <- screenshot.png           behavior <- xwgk.png
    screen_broadcast <- pmgb.png          area_broadcast <- qygb.png
    media_broadcast <- yygb.png           live_video <- spzb.png
    student_demo <- xsys.png              remote_rebroadcast <- ykzb.png
    remote_watch <- ykjk.png              drum_pass <- jgch.png
    group_teach <- fenzjx.png             quiz_buzzer <- dzqd.png
    online_discuss <- ljtl.png            music_play <- yylm.png
    roll_call <- dzdm.png                 assign_homework <- wjcs.png
    collect_homework <- sqwj.png          remote_cmd <- ycml.png
    screen_record <- pmlz.png             screen_playback <- pmhf.png
    whiteboard <- dzbb.png                remote_power_on <- yckj.png
    remote_restart <- yccq.png            remote_power_off <- ycgj.png
    shutdown_server <- yjgfwq.png         class_homework <- ktzy.png
    black_screen <- hpsj.png              unlock_screen <- Showwnd.png
    lock_keyboard <- MouseLock.png        unlock_keyboard <- auth1.png
    fixed_seat <- gdsj.png                seat_manage <- zwgl.png
    question_edit <- stbj.png             online_exam <- zxks1.png
    issue_paper <- xfsj.png               collect_paper <- ksjk.png
    paper_query <- lsjl.png               exam_tool <- examedittool.png
"""
from __future__ import annotations

import os
import tkinter as tk

ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")

#: 主题图标名 -> 官方 skin 里的来源文件（供追溯与重新提取）
ICON_SOURCES = {
    "handshake": "StuWndHandBtn.png",
    "identity": "element/pc_stu.png",
    "enable": "kslz.png",
    "session_config": "jiankanshezhi.png",
    "thumbnail": "screenshot.png",
    "behavior": "xwgk.png",
    "screen_broadcast": "pmgb.png",
    "area_broadcast": "qygb.png",
    "media_broadcast": "yygb.png",
    "live_video": "spzb.png",
    "student_demo": "xsys.png",
    "remote_rebroadcast": "ykzb.png",
    "remote_watch": "ykjk.png",
    "drum_pass": "jgch.png",
    "group_teach": "fenzjx.png",
    "quiz_buzzer": "dzqd.png",
    "online_discuss": "ljtl.png",
    "music_play": "yylm.png",
    "roll_call": "dzdm.png",
    "assign_homework": "wjcs.png",
    "collect_homework": "sqwj.png",
    "remote_cmd": "ycml.png",
    "screen_record": "pmlz.png",
    "screen_playback": "pmhf.png",
    "whiteboard": "dzbb.png",
    "remote_power_on": "yckj.png",
    "remote_restart": "yccq.png",
    "remote_power_off": "ycgj.png",
    "shutdown_server": "yjgfwq.png",
    "class_homework": "ktzy.png",
    "black_screen": "hpsj.png",
    "unlock_screen": "Showwnd.png",
    "lock_keyboard": "MouseLock.png",
    "unlock_keyboard": "auth1.png",
    "fixed_seat": "gdsj.png",
    "seat_manage": "zwgl.png",
    "question_edit": "stbj.png",
    "online_exam": "zxks1.png",
    "issue_paper": "xfsj.png",
    "collect_paper": "ksjk.png",
    "paper_query": "lsjl.png",
    "exam_tool": "examedittool.png",
}


def icon_path(name):
    """返回图标文件的绝对路径（不检查存在）。"""
    return os.path.join(ICON_DIR, "%s.png" % name)


def load_icon(name, master=None):
    """加载图标为 Tk PhotoImage；文件缺失或 PNG 损坏时返回 None。"""
    path = icon_path(name)
    if not os.path.isfile(path):
        return None
    try:
        return tk.PhotoImage(master=master, file=path)
    except tk.TclError:
        return None


__all__ = ["ICON_DIR", "ICON_SOURCES", "icon_path", "load_icon"]
