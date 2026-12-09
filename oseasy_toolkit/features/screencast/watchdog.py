# -*- coding: utf-8 -*-
"""全局广播探测器：只听「有没有广播」，不负责播放。

为什么单独一层：自动监听要求在**任何页面、窗口是否在前台**都要生效，所以探测不能挂在
「其他」页的收流线程上（那条线程只有点了「开始收流」才存在）。这里只做一件事：

    每隔一会儿 join 一下组播组、收一个包 —— 收到就回调 on_found，然后进冷却。

真正的启动（建 LiveCast、开播放窗口、问要不要修补 ffmpeg）仍由页面自己做，本模块不碰 tk。
探测 socket 是临时的：发现即关闭，避免和正式收流抢同一个 UDP 端口。
"""
from __future__ import annotations

import socket
import threading
import time

#: 每次探测最多等这么久（秒）——够收到教师端 3 秒一次的广播
PROBE_TIMEOUT = 3.0
#: 两次探测之间的间隔（秒）
PROBE_GAP = 1.0
#: 发现一次之后的冷却（秒）：这段时间内不再弹窗，免得刷屏
COOLDOWN = 20.0


def probe_once(group, port, local="", join_group=True, timeout=PROBE_TIMEOUT,
               stop=None, slice_s=0.2):
    """join 组播收一个包；收到返回 (data, addr)，超时或被叫停返回 None。

    join_group=False 时只 bind 端口（测试用回环单播打进来）。

    为什么按 200 ms 分片收：整段 3 秒的 recvfrom 不可中断，取消勾选时要么等满 3 秒、
    要么放弃 join 直接把线程丢在那儿。分片之后 stop 一置位，最多 200 ms 就出来。
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((local or "", int(port)))
        if join_group:
            mreq = (socket.inet_aton(str(group))
                    + socket.inet_aton(local or "0.0.0.0"))
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        remain = max(0.0, float(timeout))
        while True:
            if stop is not None and stop.is_set():
                return None
            if remain <= 0:
                return None
            step = min(slice_s, remain)
            sock.settimeout(step)
            try:
                return sock.recvfrom(65536)
            except socket.timeout:
                remain -= step
            except OSError:
                return None
    except OSError:
        return None
    finally:
        try:
            sock.close()
        except OSError:
            pass


class Watchdog(object):
    """常驻探测线程。resolve_config() 由上层提供，返回 None 表示「还不知道教师在哪儿」。"""

    def __init__(self, resolve_config, on_found, on_log=None,
                 probe_timeout=PROBE_TIMEOUT, gap=PROBE_GAP, cooldown=COOLDOWN):
        self._resolve = resolve_config
        self._on_found = on_found
        self._on_log = on_log or (lambda text, tag="info": None)
        self.probe_timeout = float(probe_timeout)
        self.gap = float(gap)
        self.cooldown = float(cooldown)
        self._stop = threading.Event()
        self._thread = None
        self._cooldown_until = 0.0
        self.probes = 0
        self.hits = 0
        self.last_error = None

    # ---------------------------------------------------------- 生命周期
    @property
    def armed(self):
        # 「还活着」不够：stop() 只置位不等待，正在退出的线程不该再算作监听中
        return (self._thread is not None and self._thread.is_alive()
                and not self._stop.is_set())

    def start(self):
        """开始常驻探测（重复调用无副作用）。

        stop() 之后旧线程最多 200 ms 才退干净；这里不 join 它（那又变成阻塞），
        直接起新线程 —— 旧线程已经是 stop 状态，不会再回调 on_found。
        """
        if self.armed:
            return True
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, args=(self._stop,),
                                        name="cast-watchdog", daemon=True)
        self._thread.start()
        return True

    def stop(self, wait=False, timeout=2.0):
        """叫停探测线程。

        **默认不等待**：这个方法通常在 Tk 主线程被调（取消勾选）。以前它 join 最多 2 秒，
        而探测线程正卡在 3 秒的 recvfrom 上 —— 表现就是「取消勾选后界面冻一下」。
        现在只置位：探测循环按 200 ms 分片检查，最多 0.2 秒自己退。需要确定性收尾的
        场景（测试、退出流程）再显式传 wait=True。
        """
        self._stop.set()
        thread = self._thread
        if wait and thread is not None and thread.is_alive():
            thread.join(timeout)

    def rearm(self, seconds=None):
        """发现之后重新武装：seconds 秒内不再探测。"""
        self._cooldown_until = time.time() + (self.cooldown if seconds is None
                                              else float(seconds))

    def describe(self):
        return "%s（探测 %d 次，命中 %d 次）" % (
            "监听中" if self.armed else "未监听", self.probes, self.hits)

    # ---------------------------------------------------------- 主循环
    def _loop(self, stop):
        first = True
        while not stop.is_set():
            now = time.time()
            if now < self._cooldown_until:
                stop.wait(min(self._cooldown_until - now, 1.0))
                continue
            if stop.is_set():
                break
            cfg = None
            try:
                cfg = self._resolve()
            except Exception as exc:            # noqa: BLE001 - 配置坏了不能把线程带死
                self.last_error = str(exc)
                self._on_log("探测配置无效：%s" % exc, "warn")
            if not cfg:
                if first:
                    self._on_log("还没有教师机 IP：先在 7777 上听一下，听到就自动盯组播", "info")
                    first = False
                stop.wait(self.gap)
                continue
            first = False
            self.probes += 1
            got = probe_once(cfg.get("group"), cfg.get("udp"),
                             local=cfg.get("local") or "",
                             join_group=cfg.get("join_group", True),
                             timeout=self.probe_timeout, stop=stop)
            if stop.is_set():
                break
            if got is None:
                continue
            if stop.is_set():
                break
            data, addr = got
            self.hits += 1
            self.rearm()
            try:
                self._on_found({"group": cfg.get("group"), "udp": cfg.get("udp"),
                                "from": addr[0], "bytes": len(data),
                                "teacher": cfg.get("teacher")})
            except Exception as exc:            # noqa: BLE001
                self.last_error = str(exc)
                self._on_log("处理广播事件失败：%s" % exc, "err")
            stop.wait(self.gap)
