# -*- coding: utf-8 -*-
"""把 live.ts 解成裸像素，交给工具箱自带的播放窗口。

Why：学生端自带的是 FFmpeg N-77953（2016 年初的快照），它的 ``sdl`` 输出设备在
窗口尺寸变化后不会重建渲染视口 —— 只把纹理照旧铺进老视口，于是画面错位、边上
留着上一帧，也就是「花屏」。与其去猜那份 ffmpeg.exe 的窗口脾气，不如把职责拆开：
ffmpeg 只负责「按目标尺寸解码成 rawvideo」，等比、居中、黑边交给上层窗口。
窗口怎么拉都只是换一个解码尺寸，画面永远对。

本模块只依赖标准库；tkinter 在 app/gui/cast_window.py，不在这里。
"""
from __future__ import annotations

import os
import queue
import subprocess
import threading

#: 缩放插值：屏幕文字用 bicubic 比默认 bilinear 清楚，代价可以忽略
SCALE_FLAGS = "bicubic"
#: 像素格式：rgb24 三通道，tk 的 PPM 贴图直接吃
PIX_FMT = "rgb24"
BYTES_PER_PIXEL = 3
#: 再小就没法看，也避免窗口被拖到 0 时算出负数
MIN_SIDE = 16
#: 与外部播放器共用的一组低延迟参数。
#:
#: 1.28.31 实测（用抓包样本按原始节奏重放，量「写出一帧 → ffmpeg 吐出这帧」）：
#:   * 默认参数：6.5 s 才出画面；
#:   * 只有 -fflags nobuffer + 300ms/100KB 探测：固定延迟 1300 ms；
#:   * 下面这组：固定延迟 1080 ms（-max_delay/low_delay/avioflags/direct 合计省 ~220 ms）。
#: 剩下的 ~1 s 是 H.264 解码重排 + 发送端每 5 帧一个 223 KB 关键帧的突发，播放端动不了。
LOW_LATENCY_ARGS = ("-fflags", "nobuffer", "-flags", "low_delay",
                    "-avioflags", "direct", "-probesize", "32",
                    "-analyzeduration", "0", "-max_delay", "0",
                    "-threads", "1")
#: 拿不到真实分辨率时的兜底画面尺寸（4:3，教室广播最常见）
FALLBACK_SIZE = (1024, 768)


def fit_inner(video_w, video_h, box_w, box_h):
    """把画面等比塞进 box，返回实际像素尺寸。

    宽高都取偶数：yuv→rgb 缩放和贴图都在偶数边上更干净；不小于 MIN_SIDE，
    免得窗口被拖成一条缝时算出 0 或负数。等比是这里的全部意义 ——
    宁可四周留黑，也不拉伸。
    """
    vw = max(int(video_w or 0), 1)
    vh = max(int(video_h or 0), 1)
    bw = max(int(box_w or 0), MIN_SIDE)
    bh = max(int(box_h or 0), MIN_SIDE)
    scale = min(float(bw) / vw, float(bh) / vh)
    w = max(MIN_SIDE, int(round(vw * scale)))
    h = max(MIN_SIDE, int(round(vh * scale)))
    return w - (w % 2), h - (h % 2)


def ppm_header(width, height):
    """裸帧前面要加的 PPM 头：tk 的 PhotoImage 认这个格式。"""
    return b"P6\n%d %d\n255\n" % (int(width), int(height))


def build_command(exe, url, width, height, low_latency=True, feed=False):
    """拼解码命令行：只解码 + 缩放，输出裸 rgb24 到 stdout。

    feed=True 时输入不是 URL，而是**从 stdin 读裸 H.264**（Annex-B）—— 直连方案：
    收流端已经重组出整帧，不必再封 TS、也不必起本地 HTTP。
    """
    cmd = [str(exe), "-hide_banner", "-loglevel", "error"]
    if not feed:
        # -nostdin 只在「输入不是 stdin」时加：喂管道时加了它就等于把输入关掉
        cmd.append("-nostdin")
    if low_latency:
        cmd.extend(LOW_LATENCY_ARGS)
    if feed:
        cmd.extend(["-f", "h264", "-i", "pipe:0"])
    else:
        cmd.extend(["-i", str(url)])
    cmd.extend(["-an", "-sn", "-dn"])
    cmd.extend(["-vf", "scale=%d:%d:flags=%s" % (int(width), int(height), SCALE_FLAGS)])
    # -vsync 0：来一帧出一帧，别为了凑帧率复制或丢帧（老版本只认这个写法）
    cmd.extend(["-vsync", "0", "-f", "rawvideo", "-pix_fmt", PIX_FMT, "-"])
    return cmd


class FramePump(object):
    """一路「URL → 裸帧」的解码管道，尺寸变了就重开一路。"""

    def __init__(self, exe, url, on_frame, on_log=None, low_latency=True,
                 feed=False):
        self.exe = str(exe or "")
        self.url = str(url or "")
        #: 直连：整帧 H.264 走 stdin，不用 URL（见 features/screencast/live.DirectCast）
        self.feed_mode = bool(feed)
        self._feed_q = queue.Queue(maxsize=2)
        self._writer = None
        self.fed_frames = 0
        self.fed_dropped = 0
        self._on_frame = on_frame
        self._on_log = on_log or (lambda text, level="info": None)
        self.low_latency = bool(low_latency)
        self._proc = None
        self._thread = None
        self._stop = threading.Event()
        self.size = None          # 当前解码尺寸
        self.frames = 0
        self.error = None

    # ---------------------------------------------------------- 信息
    def command_for(self, width, height):
        return build_command(self.exe, self.url, width, height, self.low_latency,
                             feed=self.feed_mode)

    def feed(self, data):
        """直连：把一整帧 H.264 推进解码器。队列只留最新两帧，慢了就丢旧的。"""
        if not self.feed_mode or not data:
            return
        for _attempt in range(2):
            try:
                self._feed_q.put_nowait(data)
                self.fed_frames += 1
                return
            except queue.Full:
                try:
                    self._feed_q.get_nowait()
                    self.fed_dropped += 1
                except queue.Empty:
                    break
        self.fed_dropped += 1

    def alive(self):
        return self._proc is not None and self._proc.poll() is None

    def describe(self):
        if not self.size:
            return "未开始"
        return "%dx%d，%d 帧" % (self.size[0], self.size[1], self.frames)

    # ---------------------------------------------------------- 起停
    def start(self, width, height):
        """按给定尺寸起解码。返回 (ok, 说明)。"""
        width, height = int(width), int(height)
        self.stop()
        if not self.exe or not os.path.isfile(self.exe):
            self.error = "找不到解码用的 ffmpeg：%s" % (self.exe or "（空）",)
            return False, self.error
        cmd = self.command_for(width, height)
        self._feed_q = queue.Queue(maxsize=2)
        try:
            self._proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                stdin=subprocess.PIPE if self.feed_mode else subprocess.DEVNULL)
        except OSError as exc:
            self.error = "起解码进程失败：%s" % exc
            return False, self.error
        self.size = (width, height)
        self.error = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop,
                                        args=(self._proc, width, height, self._stop),
                                        name="cast-frame", daemon=True)
        self._thread.start()
        if self.feed_mode:
            self._writer = threading.Thread(target=self._write_loop,
                                            args=(self._proc, self._stop),
                                            name="cast-feed", daemon=True)
            self._writer.start()
        return True, "按 %dx%d 解码%s" % (width, height,
                                          "（直连：裸 H.264 → stdin）"
                                          if self.feed_mode else "")

    def _write_loop(self, proc, stop):
        """把 feed() 推来的整帧写进解码进程的 stdin。"""
        stream = proc.stdin
        if stream is None:
            return
        while not stop.is_set():
            try:
                data = self._feed_q.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                stream.write(data)
                stream.flush()
            except (OSError, ValueError):
                break

    def retarget(self, width, height):
        """尺寸变了才重开；没变就当无事发生，避免拖动窗口时反复重启。"""
        if self.alive() and self.size == (int(width), int(height)):
            return True, "尺寸未变"
        return self.start(width, height)

    def stop(self, timeout=3.0):
        """停掉解码。返回 True 表示确实关过进程。"""
        proc, self._proc = self._proc, None
        self._stop.set()
        thread, self._thread = self._thread, None
        if proc is not None and proc.poll() is None:
            try:
                if proc.stdin is not None:
                    proc.stdin.close()      # 直连：关 stdin 让解码器自然收尾
            except OSError:
                pass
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
        if thread is not None and thread.is_alive():
            thread.join(1.0)
        if proc is not None:
            try:
                if proc.stdout is not None:
                    proc.stdout.close()
            except OSError:
                pass
            return True
        return False

    # ---------------------------------------------------------- 读帧
    def _loop(self, proc, width, height, stop):
        need = width * height * BYTES_PER_PIXEL
        stream = proc.stdout
        if stream is None:
            return
        try:
            while not stop.is_set():
                chunk = stream.read(need)
                if not chunk or len(chunk) < need:
                    if not stop.is_set():
                        self.error = "解码进程退出（返回码 %s）" % (proc.poll(),)
                        self._on_log("解码中断：%s" % self.error, "warn")
                    break
                self.frames += 1
                try:
                    self._on_frame(width, height, chunk)
                except Exception:          # noqa: BLE001 - 贴图端出错就停，别吞死循环
                    break
        except (OSError, ValueError):
            pass
        finally:
            try:
                stream.close()
            except OSError:
                pass
