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
import struct
import tkinter as tk
import zlib

from oseasy_toolkit.core import png as _PNG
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
    # 学生端功能列：前 9 个取自官方 StudentMainDlg 的 element/func_list.png
    # 雪碧图（ICON_CROPS 指定 48x48 单元），其余取 skin 中对应小图标
    "student_message": "element/func_list.png",
    "student_hand_up": "element/func_list.png",
    "student_submit": "element/func_list.png",
    "student_screen_record": "element/func_list.png",
    "student_whiteboard": "element/func_list.png",
    "student_internet": "element/func_list.png",
    "student_receive_homework": "element/func_list.png",
    "student_receive_dir": "element/func_list.png",
    "student_ranking": "element/func_list.png",
    "student_sign_in": "dzdm.png",
    "student_settings": "set1.png",
    "student_about": "about1.png",
}

#: 需要从雪碧图裁出的图标：主题图标名 -> (x1, y1, x2, y2) 像素矩形
#: 与官方 StudentMainDlg.xml 的 source 坐标一致（每格 48x48）。
ICON_CROPS = {
    "student_message": (0, 0, 48, 48),          # sendmsg
    "student_hand_up": (96, 0, 144, 48),        # handsup
    "student_submit": (192, 0, 240, 48),        # submitfile
    "student_screen_record": (288, 0, 336, 48), # screen
    "student_whiteboard": (384, 0, 432, 48),    # Whiteboard
    "student_internet": (480, 0, 528, 48),      # surfInternet
    "student_receive_homework": (576, 0, 624, 48),  # openfile
    "student_receive_dir": (768, 0, 816, 48),   # openfloder
    "student_ranking": (864, 0, 912, 48),       # rewardRanking
}

#: 需要重新着色的白色图标：主题图标名 -> 目标颜色
#: dzdm.png 是白色实心方块 + 镂空手势，直接显示在白卡片上不可见
ICON_TINTS = {
    "student_sign_in": "#1e8e46",
}

#: 需要把实心/白色图形转成轮廓线稿再着色的图标（dzdm.png 实心块改线条）
ICON_OUTLINES = {"student_sign_in"}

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


def _crop_photo(photo, box, master=None):
    """从雪碧图裁出 box=(x1,y1,x2,y2) 子图；失败时返回原图。"""
    x1, y1, x2, y2 = box
    width = max(1, x2 - x1)
    height = max(1, y2 - y1)
    try:
        out = tk.PhotoImage(master=master, width=width, height=height)
        out.tk.call(str(out), "copy", str(photo), "-from", x1, y1, x2, y2,
                    "-to", 0, 0)
        return out
    except tk.TclError:
        return photo


def _decode_png_8bit(data):
    """解码 8 位非隔行 PNG 为 (width, height, RGBA bytearray)。"""
    if data[:8] != _PNG.SIGNATURE:
        raise ValueError("不是 PNG")
    pos = 8
    width = height = depth = color_type = interlace = 0
    plte = trns = b""
    idat = []
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, color_type, _c, _f, interlace = \
                struct.unpack(">IIBBBBB", payload[:13])
        elif kind == b"PLTE":
            plte = payload
        elif kind == b"tRNS":
            trns = payload
        elif kind == b"IDAT":
            idat.append(payload)
        elif kind == b"IEND":
            break
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type)
    if depth != 8 or interlace != 0 or not channels or width <= 0 or height <= 0:
        raise ValueError("不支持的 PNG 格式")
    raw = zlib.decompress(b"".join(idat))
    stride = width * channels
    rows = []
    prev = bytearray(stride)
    off = 0
    for _y in range(height):
        ft = raw[off]
        off += 1
        line = bytearray(raw[off:off + stride])
        off += stride
        if ft == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif ft != 0:
            raise ValueError("未知 PNG filter")
        rows.append(line)
        prev = line
    out = bytearray(width * height * 4)
    idx = 0
    for y in range(height):
        line = rows[y]
        for col in range(width):
            if color_type == 6:
                r, g, b, a = line[col * 4:col * 4 + 4]
            elif color_type == 2:
                r, g, b = line[col * 3:col * 3 + 3]
                a = 255
            elif color_type == 3:
                at = line[col] * 3
                r, g, b = plte[at:at + 3] if at + 3 <= len(plte) else (0, 0, 0)
                a = trns[line[col]] if line[col] < len(trns) else 255
            elif color_type == 4:
                r = g = b = line[col * 2]
                a = line[col * 2 + 1]
            else:
                r = g = b = line[col]
                a = 255
            out[idx:idx + 4] = bytes((r, g, b, a))
            idx += 4
    return width, height, out


def _tint_png(path, color, outline=False):
    """给 PNG 图标着色（返回 PNG 字节）。

    outline=False：把近白的可见像素改写成 color（保留原 alpha）；
    outline=True：只保留可见图形与透明区的边界像素并着成 color，得到线条图标。
    """
    with open(path, "rb") as fh:
        data = fh.read()
    width, height, rgba = _decode_png_8bit(data)
    color = color.lstrip("#")
    tr, tg, tb = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    if outline:
        out = bytearray(len(rgba))
        for y in range(height):
            for x in range(width):
                idx = (y * width + x) * 4
                if not rgba[idx + 3]:
                    continue
                edge = False
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if nx < 0 or ny < 0 or nx >= width or ny >= height:
                        edge = True
                        break
                    if rgba[(ny * width + nx) * 4 + 3] < 64:
                        edge = True
                        break
                if edge:
                    out[idx:idx + 4] = bytes((tr, tg, tb, 255))
        return _PNG.encode_rgba(width, height, bytes(out))
    out = bytearray(rgba)
    for i in range(0, len(out), 4):
        if out[i + 3] and out[i] >= 200 and out[i + 1] >= 200 and out[i + 2] >= 200:
            out[i:i + 3] = bytes((tr, tg, tb))
    return _PNG.encode_rgba(width, height, bytes(out))


def _rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _colorize_png(path, tile_color):
    """按图标自身颜色情况着色（返回 PNG 字节；None 表示保留原图）。

    - 纯白剪影（如教师端大部分图标）：用按钮配色整体着色；
    - 白底为主但自带少量彩色高光（behavior / remote_restart）：沿用图标自身主色；
    - 本身已有完整颜色（online_exam）：返回 None，保持原图。
    """
    with open(path, "rb") as fh:
        data = fh.read()
    width, height, rgba = _decode_png_8bit(data)
    visible = []
    white = 0
    own = {}
    for i in range(0, len(rgba), 4):
        a = rgba[i + 3]
        if not a:
            continue
        r, g, b = rgba[i], rgba[i + 1], rgba[i + 2]
        visible.append((i, a))
        if r >= 200 and g >= 200 and b >= 200:
            white += 1
        elif a >= 128:
            own[(r, g, b)] = own.get((r, g, b), 0) + 1
    if not visible:
        return None
    frac = white / float(len(visible))
    if frac >= 0.97:
        tr, tg, tb = _rgb(tile_color)
    elif frac >= 0.5:
        if own:
            tr, tg, tb = max(own.items(), key=lambda kv: kv[1])[0]
        else:
            tr, tg, tb = _rgb(tile_color)
    else:
        return None
    out = bytearray(len(rgba))
    for i, a in visible:
        out[i:i + 4] = bytes((tr, tg, tb, a))
    return _PNG.encode_rgba(width, height, bytes(out))


def load_icon(name, master=None, install_dir=None, tint_color=None):
    """从 OsEasy skin 读取图标并缩放到约 24px；任何失败返回 None。"""
    path = icon_path(name, install_dir)
    if not path:
        return None
    try:
        if tint_color:
            data = _colorize_png(path, tint_color)
            if data is None:
                photo = tk.PhotoImage(master=master, file=path)
            else:
                photo = tk.PhotoImage(master=master, data=data)
        elif ICON_TINTS.get(name):
            tint = ICON_TINTS[name]
            photo = tk.PhotoImage(master=master, data=_tint_png(
                path, tint, outline=(name in ICON_OUTLINES)))
        else:
            photo = tk.PhotoImage(master=master, file=path)
    except (OSError, ValueError, KeyError, struct.error, zlib.error, tk.TclError):
        return None
    box = ICON_CROPS.get(name)
    if box:
        photo = _crop_photo(photo, box, master)
    return _fit_photo(photo)


__all__ = ["ICON_SOURCES", "ICON_CROPS", "ICON_TINTS", "ICON_OUTLINES",
           "ICON_SIZE", "resolve_skin_dir", "icon_path", "load_icon"]
