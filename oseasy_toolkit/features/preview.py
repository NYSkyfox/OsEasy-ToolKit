# -*- coding: utf-8 -*-
"""预览图解码：优先调用 ffmpeg 把 JPEG/PNG 转成 PPM，供 Tk PhotoImage 直接显示。

不依赖 Pillow。找不到 ffmpeg、输入不是 JPEG/PNG 或 ffmpeg 转码失败时返回 None，
由界面自行回退到 Tk 原生 PhotoImage（PNG/PPM）或占位说明。
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess

from oseasy_toolkit.core import ospaths as OSPATHS

FFMPEG_NAME = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
DEFAULT_TIMEOUT = 3.0
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def find_ffmpeg(explicit=None):
    """找可用的 ffmpeg：显式路径 → OSEASY_FFMPEG → OsEasy 安装目录 → PATH。"""
    for path in (explicit, os.environ.get("OSEASY_FFMPEG")):
        if path and os.path.isfile(path):
            return path
    for base in OSPATHS.DEFAULT_INSTALL_DIRS:
        candidate = os.path.join(base, FFMPEG_NAME)
        if os.path.isfile(candidate):
            return candidate
    return shutil.which(FFMPEG_NAME)


def image_size(data):
    """从 PNG/JPEG 字节头读原图尺寸；认不出返回 (0, 0)。"""
    if not data:
        return 0, 0
    if data[:8] == PNG_SIG and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker == 0xFF:
                i += 1
                continue
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                height = struct.unpack_from(">H", data, i + 5)[0]
                width = struct.unpack_from(">H", data, i + 7)[0]
                return width, height
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if i + 4 > len(data):
                break
            seg = struct.unpack_from(">H", data, i + 2)[0]
            if seg < 2:
                break
            i += 2 + seg
        return 0, 0
    return 0, 0


def fit_size(width, height, max_w, max_h, allow_upscale=True):
    """按最大展示框等比缩放；allow_upscale=False 时只缩小不放大。"""
    if width <= 0 or height <= 0 or max_w <= 0 or max_h <= 0:
        return 0, 0
    scale = min(float(max_w) / width, float(max_h) / height)
    if not allow_upscale:
        scale = min(scale, 1.0)
    return max(1, int(round(width * scale))), max(1, int(round(height * scale)))


def ffmpeg_to_ppm(data, max_w, max_h, allow_upscale=True, exe=None,
                  timeout=DEFAULT_TIMEOUT):
    """用 ffmpeg 把一帧 JPEG/PNG 转成 PPM 字节；失败返回 None。

    PPM 是 Tk 8.6 PhotoImage 原生支持的格式，不需要 Pillow 或 ImageTk。
    """
    if not data:
        return None
    if data[:2] == b"\xff\xd8":
        codec = "mjpeg"
    elif data[:8] == PNG_SIG:
        codec = "png"
    else:
        return None
    exe = exe or find_ffmpeg()
    if not exe:
        return None
    width, height = image_size(data)
    vf = None
    if width > 0 and height > 0:
        tw, th = fit_size(width, height, max_w, max_h, allow_upscale)
        if (tw, th) != (width, height):
            vf = "scale=%d:%d" % (tw, th)
    cmd = [exe, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "image2pipe", "-vcodec", codec, "-i", "-",
           "-frames:v", "1"]
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-f", "image2pipe", "-vcodec", "ppm", "-"]
    kwargs = {"input": data, "stdout": subprocess.PIPE,
              "stderr": subprocess.DEVNULL, "timeout": float(timeout)}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = 0x08000000
    try:
        proc = subprocess.run(cmd, **kwargs)
    except (OSError, subprocess.SubprocessError):
        return None
    out = proc.stdout or b""
    if proc.returncode != 0 or not out.startswith(b"P6"):
        return None
    return out


__all__ = ["FFMPEG_NAME", "DEFAULT_TIMEOUT", "PNG_SIG", "find_ffmpeg",
           "image_size", "fit_size", "ffmpeg_to_ppm"]
