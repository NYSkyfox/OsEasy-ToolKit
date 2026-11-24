# -*- coding: utf-8 -*-
"""外部播放器（ffmpeg）的查找与起停。

屏幕广播直连只负责把画面做成 http://127.0.0.1:<port>/live.ts，真正解码显示交给播放器。
学生端安装目录自带一份 ffmpeg.exe（静态链了 SDL，支持 -f sdl），优先用它；
找不到再退到 PATH 里的 ffmpeg。

本模块只管进程，不碰界面：起停失败都通过返回值/异常交代，由上层写日志。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

FFMPEG_NAME = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"

# 学生端安装目录（与补丁页认定的路径一致）
INSTALL_DIRS = (
    r"C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system",
    r"C:\Program Files\Os-Easy\os-easy multicast teaching system",
    r"D:\Os-Easy\os-easy multicast teaching system",
)

# 低延迟起播参数。实测：默认参数 6.5 s 才出窗，这组约 1.3 s。
LOW_LATENCY_ARGS = ("-fflags", "nobuffer",
                    "-analyzeduration", "300000", "-probesize", "100000")

DEFAULT_TITLE = "OsEasy 屏幕广播"


def find_ffmpeg_with_source(explicit="", extra_dirs=()):
    """找 ffmpeg 并说明来源。返回 (路径, 来源)，找不到返回 (None, None)。

    来源取值："explicit"（用户手工指定）/ "bundled"（学生端自带）/ "path"（系统 PATH）。
    界面靠它显示「学生端自带」还是「系统 PATH」——比事后比较字符串可靠。
    """
    explicit = (explicit or "").strip()
    if explicit:
        return (explicit, "explicit") if os.path.isfile(explicit) else (None, None)
    seen = []
    for folder in list(extra_dirs) + list(INSTALL_DIRS):
        if not folder or folder in seen:
            continue
        seen.append(folder)
        candidate = os.path.join(folder, FFMPEG_NAME)
        if os.path.isfile(candidate):
            return candidate, "bundled"
    which = shutil.which("ffmpeg")
    return (which, "path") if which else (None, None)


def find_ffmpeg(extra_dirs=(), explicit=""):
    """找一个可用的 ffmpeg。explicit 优先，其次安装目录，最后 PATH。都没有返回 None。"""
    return find_ffmpeg_with_source(explicit=explicit, extra_dirs=extra_dirs)[0]


def find_bundled_ffmpeg(extra_dirs=()):
    """只在安装目录里找（用于区分「自带」与「系统 PATH」）。"""
    for folder in list(extra_dirs) + list(INSTALL_DIRS):
        candidate = os.path.join(folder, FFMPEG_NAME)
        if os.path.isfile(candidate):
            return candidate
    return None


def build_command(exe, url, title=DEFAULT_TITLE, low_latency=True,
                  loglevel="warning"):
    """拼 ffmpeg 命令行：把 live.ts 解出来丢给 SDL 窗口。"""
    cmd = [str(exe), "-hide_banner", "-loglevel", loglevel]
    if low_latency:
        cmd.extend(LOW_LATENCY_ARGS)
    cmd.extend(["-i", str(url)])
    if sys.platform.startswith("win"):
        cmd.extend(["-f", "sdl"])
        if title:
            cmd.append(str(title))
    else:
        # 非 Windows 没有 SDL 输出，退回默认显示设备，便于在开发机上冒烟
        cmd.extend(["-an", "-f", "null", "-"])
    return cmd


class Player(object):
    """一个播放器进程。播放器退出（用户关窗/解码失败）后 alive() 返回 False。"""

    def __init__(self, exe, url, title=DEFAULT_TITLE, low_latency=True):
        self.exe = str(exe)
        self.url = str(url)
        self.title = title
        self.low_latency = bool(low_latency)
        self.proc = None
        self.error = None

    @property
    def command(self):
        return build_command(self.exe, self.url, self.title, self.low_latency)

    def start(self):
        """启动播放器。返回 (ok, 说明)。"""
        if self.alive():
            return True, "已在播放"
        if not self.exe or not os.path.isfile(self.exe):
            self.error = "找不到播放器：%s" % (self.exe or "（空）",)
            return False, self.error
        try:
            kwargs = {}
            if os.name == "nt":
                kwargs["creationflags"] = 0
            self.proc = subprocess.Popen(
                self.command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                cwd=os.path.dirname(self.exe) or None,
                **kwargs)
        except OSError as exc:
            self.error = "启动播放器失败：%s" % exc
            return False, self.error
        self.error = None
        return True, "已启动播放器（pid %d）" % self.proc.pid

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self, timeout=4.0):
        """结束播放器。返回 True 表示确实发过结束请求。"""
        if self.proc is None:
            return False
        proc, self.proc = self.proc, None
        if proc.poll() is not None:
            return False
        try:
            proc.terminate()
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
            except OSError:
                pass
        except OSError:
            pass
        return True