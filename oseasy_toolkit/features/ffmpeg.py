# -*- coding: utf-8 -*-
"""ffmpeg 调用的统一入口：查找、预览解码、抓屏与共享参数。

查找顺序：显式路径（不存在即失败，不再回落）→ OSEASY_FFMPEG → 额外目录 /

启动时缓存的 OsEasy 安装目录 / 默认安装目录 → PATH。首页启动采集检测到的
OsEasy 目录通过 core.ospaths.remember_install_dir() 缓存，本模块直接复用。

这里只负责「渲染 / 抓取」相关的 ffmpeg；补丁页给旧版 ffmpeg 打 SDL 整窗刷补丁的
逻辑仍在 features/patch/ffmpeg_sdl.py，不属于本模块。
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess

from oseasy_toolkit.core import ospaths as OSPATHS

FFMPEG_NAME = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
DEFAULT_TIMEOUT = 3.0
CAPTURE_TIMEOUT = 10.0
PNG_SIG = b"\x89PNG\r\n\x1a\n"

#: 与外部播放器/自带窗口共用的一组低延迟参数（见 screencast/view.py 实测说明）
LOW_LATENCY_ARGS = ("-fflags", "nobuffer", "-flags", "low_delay",
                    "-avioflags", "direct", "-probesize", "32",
                    "-analyzeduration", "0", "-max_delay", "0",
                    "-threads", "1")


def candidate_dirs(extra_dirs=()):
    """按优先级列出可能放着 ffmpeg 的目录（含启动时缓存的 OsEasy 安装目录）。"""
    seen = []
    out = []
    cached = OSPATHS.cached_install_dir()
    dirs = list(extra_dirs or ())
    if cached:
        dirs.append(cached)
    dirs.extend(OSPATHS.DEFAULT_INSTALL_DIRS)
    for folder in dirs:
        folder = str(folder or "").strip()
        if not folder:
            continue
        key = os.path.normcase(os.path.abspath(folder))
        if key in seen:
            continue
        seen.append(key)
        out.append(folder)
    return out


def find_ffmpeg_with_source(explicit="", extra_dirs=()):
    """找 ffmpeg 并说明来源：explicit / env / bundled / path。"""
    explicit = (explicit or "").strip()
    if explicit:
        return (explicit, "explicit") if os.path.isfile(explicit) else (None, None)
    env = (os.environ.get("OSEASY_FFMPEG") or "").strip()
    if env and os.path.isfile(env):
        return env, "env"
    for folder in candidate_dirs(extra_dirs):
        candidate = os.path.join(folder, FFMPEG_NAME)
        if os.path.isfile(candidate):
            return candidate, "bundled"
    which = shutil.which("ffmpeg")
    return (which, "path") if which else (None, None)


def find_ffmpeg(explicit="", extra_dirs=()):
    """找一个可用的 ffmpeg；找不到返回 None。"""
    return find_ffmpeg_with_source(explicit=explicit, extra_dirs=extra_dirs)[0]


def find_bundled_ffmpeg(extra_dirs=()):
    """只在额外目录 / 缓存的 OsEasy 目录 / 默认安装目录里找（不查 PATH）。"""
    for folder in candidate_dirs(extra_dirs):
        candidate = os.path.join(folder, FFMPEG_NAME)
        if os.path.isfile(candidate):
            return candidate
    return None


def run_bytes(args, timeout=DEFAULT_TIMEOUT, input_data=None):
    """执行一次性 ffmpeg 命令并取 stdout；失败、超时或非零退出返回 None。"""
    kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL,
              "timeout": float(timeout)}
    if input_data is None:
        kwargs["stdin"] = subprocess.DEVNULL
    else:
        kwargs["input"] = input_data
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = 0x08000000
    try:
        proc = subprocess.run(list(args), **kwargs)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout or b""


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


def image_to_ppm(data, max_w, max_h, allow_upscale=True, exe=None,
                 timeout=DEFAULT_TIMEOUT):
    """用 ffmpeg 把一帧 JPEG/PNG 转成 PPM 字节；失败返回 None。

    PPM 是 Tk 8.6 PhotoImage 原生支持的格式，不依赖 Pillow 或 ImageTk。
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
    out = run_bytes(cmd, timeout=timeout, input_data=data)
    if not out or not out.startswith(b"P6"):
        return None
    return out


def capture_desktop_jpeg(exe=None, width=64, timeout=CAPTURE_TIMEOUT):
    """用 ffmpeg 的 gdigrab 抓一帧桌面并压成 JPEG；失败返回 None。"""
    if os.name != "nt":
        return None
    exe = exe or find_ffmpeg()
    if not exe:
        return None
    cmd = [exe, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "gdigrab", "-i", "desktop", "-frames:v", "1",
           "-vf", "scale=%d:%d" % (int(width), int(width)), "-q:v", "9",
           "-f", "mjpeg", "-"]
    out = run_bytes(cmd, timeout=timeout)
    if out and out[:2] == b"\xff\xd8":
        return out
    return None


__all__ = ["FFMPEG_NAME", "DEFAULT_TIMEOUT", "CAPTURE_TIMEOUT", "PNG_SIG",
           "LOW_LATENCY_ARGS", "candidate_dirs", "find_ffmpeg_with_source",
           "find_ffmpeg", "find_bundled_ffmpeg", "run_bytes", "image_size",
           "fit_size", "image_to_ppm", "capture_desktop_jpeg"]
