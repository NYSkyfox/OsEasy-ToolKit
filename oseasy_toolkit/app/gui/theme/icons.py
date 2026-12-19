# -*- coding: utf-8 -*-
"""官方教师端功能图标：运行时从本机 OsEasy 安装目录的 skin/ 读取。

图标不再随工具箱分发；由 core.ospaths 缓存里的安装目录（首页启动检测、
服务/进程定位或候选目录）拼接 <安装目录>/skin/<官方文件名>。读取失败
（未安装、skin 缺失、文件不存在或 PNG 损坏）时返回 None，由 IconTile 回退
到原来的汉字字牌。

主题图标名 -> 官方 skin 相对路径：
"""
from __future__ import annotations

import os
import tkinter as tk

from oseasy_toolkit.core import ospaths as OSPATHS

#: 主题图标名 -> 官方 skin 里的相对路径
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

#: 图标显示尺寸目标（像素，徽章 30x30 内居中）
ICON_SIZE = 24


def resolve_skin_dir(install_dir=None):
    """返回 OsEasy 的 skin 目录；未定位到安装目录或目录不存在时返回空串。"""
    base = install_dir if install_dir is not None         else OSPATHS.cached_install_dir()
    if not base:
        return ""
    skin = os.path.join(base, OSPATHS.SKIN_DIRNAME)
    return skin if os.path.isdir(skin) else ""


def icon_path(name, install_dir=None):
    """返回某个主题图标对应的实际 PNG 路径；缺失时返回空串。"""
    rel = ICON_SOURCES.get(name)
    if not rel:
        return ""
    skin = resolve_skin_dir(install_dir)
    if not skin:
        return ""
    path = os.path.join(skin, *rel.split("/"))
    return path if os.path.isfile(path) else ""


def _fit_photo(photo, target=ICON_SIZE):
    """用 Tk 原生 zoom/subsample 把图标缩到约 target 像素（整数比例尺）。"""
    size = max(photo.width(), photo.height())
    if size <= 0:
        return photo
    best = (1, 1)
    best_err = abs(size - target)
    for zoom in range(1, 5):
        for sub in range(1, 17):
            err = abs(size * zoom / float(sub) - target)
            if err < best_err - 1e-9:
                best = (zoom, sub)
                best_err = err
    zoom, sub = best
    try:
        img = photo
        if zoom > 1:
            img = img.zoom(zoom, zoom)
        if sub > 1:
            img = img.subsample(sub, sub)
        return img
    except tk.TclError:
        return photo


def load_icon(name, master=None, install_dir=None):
    """从 OsEasy skin 读取图标并缩放到约 24px；任何失败返回 None。"""
    path = icon_path(name, install_dir)
    if not path:
        return None
    try:
        photo = tk.PhotoImage(master=master, file=path)
    except tk.TclError:
        return None
    return _fit_photo(photo)


__all__ = ["ICON_SOURCES", "ICON_SIZE", "resolve_skin_dir", "icon_path",
           "load_icon"]
