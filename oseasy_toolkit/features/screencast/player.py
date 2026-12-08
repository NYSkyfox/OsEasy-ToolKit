# -*- coding: utf-8 -*-
"""外部播放器（ffmpeg / ffplay / VLC）的查找与起停。

屏幕广播直连只负责把画面做成 http://127.0.0.1:<port>/live.ts，真正解码显示交给播放器。
学生端安装目录自带一份 ffmpeg.exe（静态链了 SDL，支持 -f sdl），优先用它；
找不到再退到 PATH 里的 ffmpeg。

四种「播放方式」（见 KIND_LABELS）：

    window  自带窗口   工具箱自己画（走 features/screencast/view.py），等比 + 黑边随时可拉伸
    vlc     学生端自带 VLC，真正的播放器，拉扯窗口同样等比加黑边
    ffplay  ffmpeg 套件里的播放器（装了才有）
    ffmpeg  ffmpeg -f sdl，老路子：2016 年那份 ffmpeg 的 SDL 窗口拉大就会花屏，
            所以这一档默认把黑边预先烘进画面、窗口尺寸钉死，只在别的方式都不可用时用

本模块只管进程，不碰界面：起停失败都通过返回值/异常交代，由上层写日志。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.screencast import view as VIEW

FFMPEG_NAME = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"

# 学生端安装目录（与补丁页认定的路径一致）
INSTALL_DIRS = OSPATHS.DEFAULT_INSTALL_DIRS

# 低延迟起播参数。实测：默认参数 6.5 s 才出窗，这组约 1.3 s。
#: 解码参数只有一份：与自带窗口共用（见 features/screencast/view.py 的实测说明）
LOW_LATENCY_ARGS = VIEW.LOW_LATENCY_ARGS

DEFAULT_TITLE = "OsEasy 屏幕广播"

# ---------------------------------------------------------------- 播放方式
KIND_WINDOW = "window"
KIND_VLC = "vlc"
KIND_FFPLAY = "ffplay"
KIND_FFMPEG = "ffmpeg"
KINDS = (KIND_FFMPEG, KIND_WINDOW, KIND_VLC, KIND_FFPLAY)

KIND_LABELS = {
    KIND_FFMPEG: "ffmpeg 原生窗口",
    KIND_WINDOW: "自带窗口（Tk 自绘，推荐）",
    KIND_VLC: "VLC 窗口",
    KIND_FFPLAY: "ffplay（ffmpeg 套件）",
}

#: 每种方式要找的可执行文件（按顺序试）
EXE_NAMES = {
    KIND_WINDOW: (FFMPEG_NAME,),          # 自带窗口只借 ffmpeg 解码，画面自己画
    KIND_FFMPEG: (FFMPEG_NAME,),
    KIND_FFPLAY: ("ffplay.exe", "ffplay"),
    KIND_VLC: ("vlc.exe", "vlc"),
}


def kind_from_label(label):
    """界面里选的是中文标签，换回内部代号（认不出就给推荐档）。"""
    for kind, text in KIND_LABELS.items():
        if text == label:
            return kind
    return KIND_WINDOW


def label_of(kind):
    return KIND_LABELS.get(kind, KIND_LABELS[KIND_WINDOW])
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

def find_exe(kind, explicit="", extra_dirs=()):
    """按播放方式找可执行文件。返回 (路径, 来源)，没有返回 (None, None)。

    来源取值：explicit（手工指定）/ bundled（学生端自带）/ path（系统 PATH）。
    """
    names = EXE_NAMES.get(kind) or (FFMPEG_NAME,)
    explicit = (explicit or "").strip()
    if explicit:
        return (explicit, "explicit") if os.path.isfile(explicit) else (None, None)
    seen = []
    for folder in list(extra_dirs) + list(INSTALL_DIRS):
        if not folder or folder in seen:
            continue
        seen.append(folder)
        for name in names:
            candidate = os.path.join(folder, name)
            if os.path.isfile(candidate):
                return candidate, "bundled"
    for name in names:
        which = shutil.which(name)
        if which:
            return which, "path"
    return (None, None)


def letterbox_filter(width, height):
    """把画面等比缩进 width×height 再把四周用黑补齐（黑边烘进画面）。

    这是给 ffmpeg 的 SDL 窗口那条老路用的：那份 2016 年的 ffmpeg 在窗口尺寸变化
    后不会重建视口，拉扯就花；把黑边预先烘进去、窗口尺寸钉死，至少 1:1 显示时
    画面永远是对的。自带窗口不需要它 —— 那边由窗口自己居中。
    """
    w, h = int(width), int(height)
    return ("scale=%d:%d:force_original_aspect_ratio=decrease,"
            "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black" % (w, h, w, h))


def build_command(exe, url, title=DEFAULT_TITLE, low_latency=True,
                  loglevel="warning", kind=KIND_FFMPEG, window_size=None):
    """拼播放器命令行。kind 决定用哪种播放方式（默认仍是老的 ffmpeg -f sdl）。"""
    exe = str(exe)
    if kind == KIND_VLC:
        # VLC 认 -f 里的 content-type，但强制 ts 解复用更稳（我们的流就是裸 TS）
        # VLC 默认 --network-caching=1000（整整 1 秒！），而且是它自己的时钟在等。
        # 150 ms 足够吸收抖动，再把网络时钟同步关掉：实时流不需要跟发送端对齐墙钟。
        return [exe, "--demux=ts", "--no-video-title-show", "--quiet",
                "--network-caching=150", "--live-caching=150",
                "--clock-jitter=0", "--clock-synchro=0",
                "--drop-late-frames", "--skip-frames", str(url)]
    if kind == KIND_FFPLAY:
        cmd = [exe, "-hide_banner", "-loglevel", loglevel]
        if low_latency:
            cmd.extend(LOW_LATENCY_ARGS)
            # ffplay 自带 5 s 的包队列；framedrop 让它在落后时丢帧而不是越拖越远
            cmd.append("-framedrop")
        if title:
            cmd.extend(["-window_title", str(title)])
        cmd.extend(["-i", str(url)])
        return cmd

    cmd = [exe, "-hide_banner", "-loglevel", loglevel]
    if low_latency:
        cmd.extend(LOW_LATENCY_ARGS)
    cmd.extend(["-i", str(url)])
    if window_size:
        # 黑边烘进画面：老 SDL 直接把纹理铺满整窗也不会变形
        cmd.extend(["-vf", letterbox_filter(*window_size)])
    if sys.platform.startswith("win"):
        cmd.extend(["-f", "sdl"])
        if window_size:
            # 窗口钉死成画面尺寸（1:1 显示，老 SDL 不重算视口也看不出来）
            cmd.extend(["-window_size", "%dx%d" % (int(window_size[0]),
                                                   int(window_size[1]))])
        if title:
            cmd.append(str(title))
    else:
        # 非 Windows 没有 SDL 输出，退回空设备，便于在开发机上冒烟
        cmd.extend(["-an", "-f", "null", "-"])
    return cmd


class Player(object):
    """一个播放器进程。播放器退出（用户关窗/解码失败）后 alive() 返回 False。"""

    def __init__(self, exe, url, title=DEFAULT_TITLE, low_latency=True,
                 kind=KIND_FFMPEG, window_size=None):
        self.exe = str(exe)
        self.url = str(url)
        self.title = title
        self.low_latency = bool(low_latency)
        self.kind = kind if kind in KINDS else KIND_FFMPEG
        self.window_size = tuple(window_size or ()) or None
        self.proc = None
        self.error = None

    @property
    def command(self):
        return build_command(self.exe, self.url, self.title, self.low_latency,
                             kind=self.kind, window_size=self.window_size)

    def describe(self):
        return "%s（%s）" % (label_of(self.kind), os.path.basename(self.exe))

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
