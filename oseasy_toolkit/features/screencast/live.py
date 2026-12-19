# -*- coding: utf-8 -*-
"""广播画面直连：收教师机组播 → 重组 H.264 → 本地 HTTP 出 MPEG-TS。

Why：官方 ScreenRender.exe 只做「加组播 + 解码 + 画窗」三件事。把它拆开，
我们用标准库收流、把裸 H.264 封成 TS，再把 URL 交给任意播放器（ffmpeg / VLC /
potplayer）。这样即使 ScreenRender.exe 本身坏了（导入表被掏空这类），也照样能看画面。

注意这不是「跳过锁键鼠」：锁定与切桌面发生在 MultiClient 侧，与本模块无关。
"""
from __future__ import annotations

import ipaddress
import queue
import select
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from oseasy_toolkit.domain import castproto

MULTICAST_PREFIX = "229.1"
DEFAULT_UDP_PORT = 7778
DEFAULT_HTTP_PORT = 17778
DEFAULT_VERIFY_PORT = 7788
MAX_CLIENTS = 4
#: 每个播放端最多积压几帧。/ 多少字节。
#:
#: 1.28.31 之前是 64 帧 / 8 MB —— 30 fps 下 64 帧正好 ≈ 2.1 秒，和现场反馈的
#: 「比 ScreenRender 慢 2 秒」是同一个量级。队列只是给抖动留的余量，不是缓冲器：
#: 满了就丢最旧的帧（播放器最多花一帧时间等下一个关键帧），绝不能越积越久。
CLIENT_QUEUE_FRAMES = 3
CLIENT_MAX_BYTES = 1024 * 1024
SOCKET_RCVBUF = 4 * 1024 * 1024
RECV_TIMEOUT = 0.2


def group_for_teacher(teacher_ip, override=None):
    """组播组：默认 229.1.<教师 IP 第 3 段>.<第 4 段>；override 优先。"""
    if override:
        text = str(override).strip()
        try:
            addr = int(ipaddress.ip_address(text))
        except ValueError:
            raise ValueError("组播组不是合法 IPv4：%r" % (text,))
        if not 0xE0000000 <= addr <= 0xEFFFFFFF:
            raise ValueError("组播组不在 224.0.0.0~239.255.255.255 内：%s" % text)
        return str(ipaddress.ip_address(addr))
    try:
        octets = ipaddress.IPv4Address(str(teacher_ip).strip()).packed
    except ValueError:
        raise ValueError("教师机 IP 不合法：%r" % (teacher_ip,))
    return "%s.%d.%d" % (MULTICAST_PREFIX, octets[2], octets[3])


def _local_address(text):
    """绑定地址：留空或 0.0.0.0 表示所有网卡。"""
    text = (text or "").strip()
    if not text:
        return "0.0.0.0"
    try:
        return str(ipaddress.IPv4Address(text))
    except ValueError:
        raise ValueError("本机地址不合法：%r" % (text,))


class _Client(object):
    """一个 HTTP 播放端：有界队列，卡住就断开，避免把内存吃光。"""

    def __init__(self):
        self.ready = False
        self.queue = queue.Queue(maxsize=CLIENT_QUEUE_FRAMES)
        self.dead = threading.Event()
        self.buffered = 0
        self.dropped = 0        # 因队列满丢掉的帧数（诊断「越看越慢」用）
        self.lock = threading.Lock()

    def offer(self, data, key):
        if self.dead.is_set() or (not self.ready and not key):
            return
        self.ready = True
        with self.lock:
            if len(data) > CLIENT_MAX_BYTES:      # 单帧就超上限：这个客户端没法要
                self.dead.set()
                return
            for _attempt in range(3):       # 丢了最旧的还塞不进就放弃这一帧
                try:
                    self.queue.put_nowait(data)
                    self.buffered += len(data)
                    return
                except queue.Full:
                    # 丢最旧的：宁可少一帧，也不要让延迟无上限地长上去
                    try:
                        old = self.queue.get_nowait()
                        self.buffered -= len(old)
                        self.dropped += 1
                    except queue.Empty:
                        break
            self.dropped += 1


class LiveCast(object):
    """收流 + 转封装 + 本地 HTTP 服务。start() 之后可读 url。"""

    def __init__(self, teacher, group=None, udp_port=DEFAULT_UDP_PORT,
                 http_port=DEFAULT_HTTP_PORT, local="", join_group=True,
                 on_event=None, http=True, on_frame=None):
        self.teacher = str(teacher or "").strip()
        self.group = group_for_teacher(self.teacher, group)
        self.local = _local_address(local)
        self.udp_port = int(udp_port)
        self.http_port = int(http_port)
        self.join_group = bool(join_group)
        self._on_event = on_event or (lambda kind, data: None)

        self.reassembler = castproto.Reassembler()
        self.muxer = castproto.TsMuxer()
        self.clients = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        #: 直连方案：不封 TS、不起 HTTP，只把整帧交给 on_frame（见 DirectCast）
        self._http = bool(http)
        self.on_frame = on_frame
        self._udp = None
        self._server = None
        self._udp_thread = None
        self._http_thread = None

        self.packets = 0
        self.frames = 0
        self.keyframes = 0
        self.dropped_foreign = 0
        self.first_size = None

    # ------------------------------------------------------------ 信息
    @property
    def url(self):
        if not self._http:
            return ""
        return "http://127.0.0.1:%d/live.ts" % self.http_port

    @property
    def running(self):
        return self._udp_thread is not None and self._udp_thread.is_alive()

    def stats(self):
        return {"packets": self.packets, "frames": self.frames,
                "keyframes": self.keyframes, "lost": self.reassembler.lost,
                "invalid": self.reassembler.invalid,
                "duplicates": self.reassembler.duplicates,
                "skipped": self.reassembler.skipped,
                "keyless": self.reassembler.keyless,
                "foreign": self.dropped_foreign,
                "clients": len(self.clients), "url": self.url, "http": self._http,
                "group": self.group}

    def _emit(self, kind, data):
        try:
            self._on_event(kind, data)
        except Exception:
            pass

    # ------------------------------------------------------------ 起停
    def start(self):
        if self.running:
            return self.url
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, SOCKET_RCVBUF)
            except OSError:
                pass
            sock.bind((self.local, self.udp_port))
            if self.join_group:
                mreq = socket.inet_aton(self.group) + socket.inet_aton(self.local)
                try:
                    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
                except OSError as exc:
                    # 加入失败不致命：单播/已加入时仍能收，但要让人看到
                    self._emit("log", ("加入组播 %s 失败：%s（仍继续收包，"
                                       "可能是网卡选错或组播未启用）" % (self.group, exc),
                                       "warn"))
            sock.settimeout(RECV_TIMEOUT)
        except OSError:
            sock.close()
            raise

        if self._http:
            try:
                self._server = ThreadingHTTPServer(("127.0.0.1", self.http_port),
                                                   self._handler())
                self._server.daemon_threads = True
            except OSError:
                sock.close()
                raise

        self._stop.clear()
        self._udp = sock
        self._udp_thread = threading.Thread(target=self._recv_loop, name="livecast-udp",
                                            daemon=True)
        self._udp_thread.start()
        if self._http:
            self._http_thread = threading.Thread(target=lambda: self._server.serve_forever(poll_interval=0.05),
                                                 name="livecast-http", daemon=True)
            self._http_thread.start()
        if self._http:
            self._emit("log", ("已开始收流：组播 %s，本机 %s:%d；播放地址 %s"
                               % (self.group, self.local, self.udp_port, self.url), "head"))
        else:
            self._emit("log", ("已开始收流（直连）：组播 %s，本机 %s:%d；"
                               "整帧直接交给解码器，不封 TS、不起 HTTP"
                               % (self.group, self.local, self.udp_port), "head"))
        return self.url

    def stop(self):
        self._stop.set()
        if self._udp is not None:
            try:
                self._udp.close()
            except OSError:
                pass
            self._udp = None
        if self._udp_thread is not None:
            self._udp_thread.join(3)
            self._udp_thread = None
        if self._server is not None:
            try:
                self._server.shutdown()
            except Exception:
                pass
            try:
                self._server.server_close()
            except Exception:
                pass
            self._server = None
        if self._http_thread is not None:
            self._http_thread.join(3)
            self._http_thread = None
        with self._lock:
            for client in self.clients:
                client.dead.set()
            self.clients = []
        self._emit("done", self.stats())

    # ------------------------------------------------------------ 收流
    def _recv_loop(self):
        reassembler = self.reassembler
        try:
            while not self._stop.is_set():
                try:
                    packet, address = self._udp.recvfrom(65536)
                except socket.timeout:
                    for frame in reassembler.drain():
                        self._publish(frame)
                    continue
                except OSError:
                    break
                if address[0] != self.teacher:
                    self.dropped_foreign += 1
                    continue
                self.packets += 1
                for frame in reassembler.push(packet):
                    self._publish(frame)
                if self.packets == 1:
                    self._emit("log", ("收到第一包，来源 %s；等关键帧中…" % address[0], "info"))
        except Exception as exc:
            self._emit("log", ("收流出错：%s" % exc, "err"))
        finally:
            self._stop.set()

    def _publish(self, frame):
        if self.first_size is None:
            self.first_size = (frame.width, frame.height)
            self._emit("log", ("出画：%dx%d，已锁定教师机流" % (frame.width, frame.height),
                               "done"))
        self.frames += 1
        if frame.key:
            self.keyframes += 1
        if self.on_frame is not None:
            # 直连方案：整帧 H.264（Annex-B）原样交出去，不经过任何容器
            try:
                self.on_frame(frame.data)
            except Exception:        # noqa: BLE001 - 下游断了不该杀掉收流
                pass
        if self._http:
            ts = self.muxer.mux(frame)
            with self._lock:
                clients = list(self.clients)
            for client in clients:
                client.offer(ts, frame.key)
        self._emit("tick", self.stats())

    # ------------------------------------------------------------ HTTP
    def _handler(self):
        state = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path != "/live.ts":
                    self.send_error(404)
                    return
                client = _Client()
                with state._lock:
                    if len(state.clients) >= MAX_CLIENTS:
                        self.send_error(503, "too many players")
                        return
                    state.clients.append(client)
                try:
                    self.connection.settimeout(3)
                    self.send_response(200)
                    self.send_header("Content-Type", "video/mp2t")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    while not state._stop.is_set() and not client.dead.is_set():
                        try:
                            data = client.queue.get(timeout=0.5)
                        except queue.Empty:
                            readable, _, _ = select.select([self.connection], [], [], 0)
                            if readable and not self.connection.recv(1, socket.MSG_PEEK):
                                break
                            continue
                        with client.lock:
                            client.buffered -= len(data)
                        self.wfile.write(data)
                except OSError:
                    pass
                finally:
                    client.dead.set()
                    with state._lock:
                        if client in state.clients:
                            state.clients.remove(client)

        return Handler


class DirectCast(LiveCast):
    """直连方案：收流 + 重组，把整帧 H.264 交给 on_frame，不做 TS、不起 HTTP。

    为什么更快：官方 ScreenRender.exe 就是这条路径（收分片 → avcodec_decode_video2 →
    SDL 纹理直传），中间没有容器也没有本地回环。这里照抄它的数据流：解码仍交给 ffmpeg，
    但省掉「TS 复用 + HTTP + ffmpeg 解复用」三段。
    """

    def __init__(self, teacher, group=None, udp_port=DEFAULT_UDP_PORT, local="",
                 join_group=True, on_event=None, on_frame=None):
        LiveCast.__init__(self, teacher, group=group, udp_port=udp_port,
                          local=local, join_group=join_group, on_event=on_event,
                          http=False, on_frame=on_frame)

    @property
    def url(self):
        return ""

    def start(self):
        LiveCast.start(self)
        return ""
