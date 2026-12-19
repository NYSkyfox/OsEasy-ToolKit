# -*- coding: utf-8 -*-
"""9003 伪教师服务端：握手、策略、脚本/重放、心跳、7777 广播、自定义帧。"""
from __future__ import annotations

import json
import socket
import struct
import threading
import time

from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import protocol as P


def _timing(key, fallback):
    """读「间隔设置」里的值；配置坏了就用兜底常数，不能让伪教师起不来。"""
    try:
        from oseasy_toolkit.features.preferences import timing
        return timing.get(key)
    except Exception:            # noqa: BLE001
        return fallback


class TeacherOptions(object):
    def __init__(self,
                 listen="0.0.0.0:9003", handshake=False, handshake_gap=0.05,
                 handshake_wait=1.5,
                 teacher_ip=None, student_ip=None, student_name=None,
                 controller_port=8040, policy="none", policy_file=None,
                 ctrlcode=-1140850671, script=None, replay=None,
                 replay_interval=None, replay_timed=False, replay_speed=1.0,
                 heartbeat=None, heartbeat_delay=None, duration=0.0, once=False,
                 broadcast_channel=0, broadcast_ip=None, broadcast_port=7777,
                 broadcast_interval=None):
        self.listen = listen
        self.handshake = handshake
        self.handshake_gap = handshake_gap
        self.handshake_wait = float(handshake_wait)
        self.teacher_ip = teacher_ip or P.local_ip()
        self.student_ip = student_ip or "0.0.0.0"
        self.student_name = student_name or "student"
        self.controller_port = int(controller_port)
        self.policy = policy              # none / clear / default
        self.policy_file = policy_file
        self.ctrlcode = int(ctrlcode)
        self.script = script
        self.replay = replay
        # 三个周期都可在「间隔设置」里调；显式传参优先，否则用登记值
        self.replay_interval = replay_interval if replay_interval is not None \
            else _timing("fake9003.replay_s", 0.5)
        self.replay_timed = replay_timed
        self.replay_speed = replay_speed
        self.heartbeat = float(heartbeat if heartbeat is not None
                                else _timing("fake9003.heartbeat_s", 5.0))
        # 官方 V10.9.1.5145 抓包：TCP 建连后约 3.0s 首次 0x59，此后每 5.0s 一次
        self.heartbeat_delay = float(heartbeat_delay if heartbeat_delay is not None
                                     else 3.0)
        self.duration = float(duration)
        self.once = once
        self.broadcast_channel = int(broadcast_channel)
        # broadcast_ip 只写进广播报文里的 teacher_ip 字段；目的地址恒为 255.255.255.255
        #（历史命名如此，改名会波及 cli/zero_file，保守保留）
        self.broadcast_ip = broadcast_ip
        self.broadcast_port = int(broadcast_port)
        self.broadcast_interval = float(broadcast_interval if broadcast_interval is not None
                                        else _timing("fake9003.broadcast_s", 3.0))


# --------------------------------------------------------------------------
# 载荷构造（快捷命令 -> bytes）
# --------------------------------------------------------------------------
def build_payload(kind, **kw):
    if kind == "empty":
        return b""
    if kind == "enable":
        return P.enable_payload()
    if kind == "identity":
        return P.student_identity_payload(
            pc=kw.get("pc"), user=kw.get("user"), ip=kw.get("ip"),
            mac=kw.get("mac"), seat=int(kw.get("seat", 10)))
    if kind == "name_list":
        name = kw.get("name", "student")
        return P.utf16("/1/0/0///0/0/1/%s/1244/" % name)
    if kind == "reward":
        obj = {"curflowernum": 0, "ip": kw.get("ip", "0.0.0.0"),
               "name": kw.get("name", "student"), "totalflowernum": 0}
        return P.json_text(obj).encode("utf-8")
    if kind == "autosign":
        return ('{\n   "autosign" : true,\n   "ip" : "%s",\n   "mac" : "",\n'
                '   "name" : "",\n   "pcname" : "",\n   "shownum" : true,\n'
                '   "stunum" : ""\n}\n' % kw.get("ip", "0.0.0.0")).encode("utf-8")
    if kind == "config":
        return P.config_payload(assist_ip=kw.get("teacher_ip"),
                                controller_port=int(kw.get("controller_port", 8040)))
    if kind == "limit_file":
        return P.limit_file_size_payload(int(kw.get("size", 0)))
    if kind == "policy":
        return P.policy_payload(ctrlcode=int(kw.get("ctrlcode", -1140850671)),
                                server_ip=kw.get("teacher_ip"))
    if kind == "black_screen":
        return P.black_screen_payload(enable=bool(kw.get("enable", True)),
                                      unlock_text=kw.get("text", "手动解锁"))
    if kind == "text":
        return P.text_message_payload(kw.get("text", "test"))
    if kind == "remote_cmd":
        return P.remote_command_payload(
            path=kw.get("path", r"C:\Windows\System32\cmd.exe"),
            para=kw.get("para", "echo test"), tag=int(kw.get("tag", 0)))
    if kind == "keyboard_lock":
        return b""
    if kind == "path_request":
        return P.path_request_payload(kw.get("path", r"C:\Windows"))
    if kind == "heartbeat":
        return b""
    if kind == "raw":
        return bytes(kw.get("payload", b""))
    raise ValueError("unknown payload kind %r" % kind)


def _read_file(path):
    """整读一个文件（用 with，避免 Windows 上句柄泄漏/文件被锁）。"""
    with open(path, "rb") as fh:
        return fh.read()


def _iter_lines(path):
    """逐行流式读（文件用完即关，不整读进内存）。"""
    with open(path, "rb") as fh:
        for line in fh:
            yield line


def _policy_frame(payload):
    """cmd 500 策略帧：f3 恒为 payload 长度减 1，且不得为负。"""
    return P.build_frame(0x1F4, 0, 0, max(0, len(payload) - 1), payload)


def handshake_hello_frames(opts):
    """建连后的首段（0x18 / 0x74 / 0x5C）：官方学生端收到 0x5C 才回 0x06 身份。"""
    name = opts.student_name
    frames = [P.build_frame(0x18, 0, 0, 0, P.enable_payload())]
    p116 = ('{\n   "curflowernum" : 0,\n   "ip" : "%s",\n   "name" : "%s",\n'
            '   "totalflowernum" : 0\n}\n' % (opts.student_ip, name)).encode("utf-8")
    frames.append(P.build_frame(0x74, 0, 0, len(p116), p116))
    frames.append(P.build_frame(0x5C, 0, 0, 0, b""))
    return frames


def handshake_setup_frames(opts):
    """学生回复身份后的配置段（0x2D / 策略 0x1F4 / 0x1C）。"""
    frames = []
    p45 = P.config_payload(assist_ip=opts.teacher_ip,
                           controller_port=opts.controller_port)
    frames.append(P.build_frame(0x2D, 0, 0, len(p45), p45))
    if opts.policy != "none":
        if opts.policy == "clear":
            pol = P.policy_payload(ctrlcode=0xBC000000, server_ip=opts.teacher_ip)
        else:
            pol = P.policy_payload(server_ip=opts.teacher_ip)
        frames.append(_policy_frame(pol))
    frames.append(P.build_frame(0x1C, 0, 0, 0, P.limit_file_size_payload(0)))
    return frames


def handshake_frames(opts):
    """完整握手序列：首段 + 配置段（用于手动重发握手）。"""
    return handshake_hello_frames(opts) + handshake_setup_frames(opts)


def load_script(path):
    """plan.json: [{delay, cmd, f1, f2, f3, payload_hex|payload_text|payload_utf16|payload_json|payload_file}]"""
    with open(path, "rb") as f:
        plan = json.loads(f.read().decode("utf-8"))
    out = []
    for item in plan:
        if "payload_hex" in item:
            payload = bytes.fromhex(item["payload_hex"])
        elif "payload_text" in item:
            payload = item["payload_text"].encode("utf-8")
        elif "payload_utf16" in item:
            payload = item["payload_utf16"].encode("utf-16-le")
        elif "payload_json" in item:
            payload = json.dumps(item["payload_json"], indent=3,
                                 ensure_ascii=False).encode("utf-8")
        elif "payload_file" in item:
            payload = _read_file(item["payload_file"])
        else:
            payload = b""
        out.append((float(item.get("delay", 0.0)), int(item["cmd"]),
                    int(item.get("f1", 0)), int(item.get("f2", 0)),
                    int(item.get("f3", 0)), payload))
    return out


def parse_replay(path):
    """解析 tshark follow,tcp,raw 导出；制表符起始行属于 node1（教师侧）。"""
    bufs = {0: b"", 1: b""}
    frames = {0: [], 1: []}
    for line in _iter_lines(path):
        line = line.rstrip(b"\r\n")
        if not line:
            continue
        if line.startswith(b"\t"):
            node, data = 1, line[1:]
        elif all(c in b"0123456789abcdefABCDEF" for c in line):
            node, data = 0, line
        else:
            continue
        bufs[node] += bytes.fromhex(data.decode("ascii"))
        while True:
            b = bufs[node]
            if len(b) < 4:
                break
            flen = struct.unpack_from("<I", b, 0)[0]
            if flen < 16 or len(b) < 4 + flen:
                break
            body = b[4:4 + flen]
            cmd, f1, f2, f3 = struct.unpack("<IIII", body[:16])
            frames[node].append((cmd, f1, f2, f3, body[16:]))
            bufs[node] = b[4 + flen:]
    return frames


# --------------------------------------------------------------------------
# 服务端
# --------------------------------------------------------------------------
class TeacherServer(object):
    def __init__(self, opts, on_log=None, on_frame=None, on_session=None,
                 on_student=None, on_thumb=None, on_message=None):
        self.opts = opts
        self.on_log = on_log or (lambda text, tag="info": None)
        self.on_frame = on_frame or (lambda *a, **k: None)
        self.on_session = on_session or (lambda *a, **k: None)
        self.on_student = on_student or (lambda *a, **k: None)
        self.on_thumb = on_thumb or (lambda *a, **k: None)
        #: 收到学生文本消息（cmd 0x10 / 0x0A）：on_message(peer, text)
        self.on_message = on_message or (lambda *a, **k: None)
        self.lock = threading.Lock()
        self.clients = []
        self.frames_out = 0
        self.frames_in = 0
        self.stop_evt = threading.Event()
        self._srv = None
        self._thread = None
        self.script = load_script(opts.script) if opts.script else []
        self.replay = parse_replay(opts.replay)[1] if opts.replay else None
        self._bcast_stop = threading.Event()

    # ---- 生命周期 --------------------------------------------------------
    def start(self):
        """绑定并启动后台 accept 线程；绑定失败直接抛异常。"""
        host, port = self.opts.listen.rsplit(":", 1)
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((host, int(port)))
        srv.listen(5)
        srv.settimeout(0.5)
        self.bound = srv.getsockname()
        self._srv = srv
        self.stop_evt.clear()
        self._thread = threading.Thread(target=self._serve, name="teacher", daemon=True)
        self._thread.start()
        if self.opts.broadcast_channel:
            threading.Thread(target=self._broadcast_loop, daemon=True).start()
        if self.opts.duration:
            threading.Thread(target=self._duration_stop, daemon=True).start()
        self.on_log("listening on %s:%s" % (host, port), "info")
        return self

    def _duration_stop(self):
        self.stop_evt.wait(self.opts.duration)
        self.stop()

    def stop(self):
        self.stop_evt.set()
        self._bcast_stop.set()
        for conn in list(self.clients):
            # 统一走 _drop_client：关连接 + 从 clients 移除（幂等）
            self._drop_client(conn)
        if self._srv is not None:
            # shutdown 先唤醒阻塞在 accept() 的线程，再 close 释放监听端口
            try:
                self._srv.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self._srv.close()
            except OSError:
                pass
            self._srv = None
        if self._thread is not None:
            # 等 accept 线程真正退出，stop() 返回后端口/资源才确实释放
            self._thread.join(1.0)
        self.on_log("stopped", "info")

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    # ---- 发送 ------------------------------------------------------------
    def send_raw(self, conn, wire, note=""):
        with self.lock:
            conn.sendall(wire)
        self.frames_out += 1
        cmd, f1, f2, f3 = struct.unpack_from("<IIII", wire, 4)
        payload = wire[20:]
        self.on_frame("out", cmd, f1, f2, f3, payload, note)
        return wire

    def _drop_client(self, conn):
        """关闭连接并从 clients 移除；返回是否是本次真正移除。

        幂等：reader 线程与 _handle/stop() 都可能来收尾，重复调用不会出错。
        返回值用于调用方「同一连接只记一次日志」。
        """
        with self.lock:
            if conn in self.clients:
                self.clients.remove(conn)
                first = True
            else:
                first = False
        try:
            conn.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            conn.close()
        except OSError:
            pass
        return first

    def send(self, cmd, f1=0, f2=0, f3=None, payload=b""):
        if not self.clients:
            raise RuntimeError("没有已连接的学生")
        wire = P.build_frame(cmd, f1, f2, f3, payload)
        for conn in list(self.clients):
            try:
                self.send_raw(conn, wire)
            except OSError as exc:
                # 单个死连接不能中断整轮发送：移除它，后面的学生继续收
                if self._drop_client(conn):
                    self.on_log("发送失败，已移除连接: %s" % exc, "warn")
        return wire

    def send_to_peer(self, peer, cmd, f1=0, f2=0, f3=None, payload=b""):
        """只发给指定 peer（ip, port）的单个连接；找不到返回 False。"""
        if not self.clients:
            raise RuntimeError("没有已连接的学生")
        wire = P.build_frame(cmd, f1, f2, f3, payload)
        peer = tuple(peer) if peer is not None else None
        for conn in list(self.clients):
            try:
                if conn.getpeername() != peer:
                    continue
                self.send_raw(conn, wire)
                return True
            except OSError as exc:
                if self._drop_client(conn):
                    self.on_log("发送失败，已移除连接: %s" % exc, "warn")
        return False

    def send_handshake(self):
        """手动重发一整套握手帧；按握手间隔逐帧发给所有在线学生。"""
        if not self.clients:
            raise RuntimeError("没有已连接的学生")
        sent = 0
        for wire in handshake_frames(self.opts):
            for conn in list(self.clients):
                try:
                    self.send_raw(conn, wire, "handshake")
                    sent += 1
                except OSError:
                    self._drop_client(conn)
            if self.opts.handshake_gap > 0:
                time.sleep(self.opts.handshake_gap)
        return sent

    def send_remote_command(self, para, tag=0, path="cmd.exe", f3_mode="len"):
        obj = json.dumps({"Path": path, "Para": para, "Tag": tag},
                         separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        f3 = len(obj) if f3_mode == "len" else 0
        return self.send(0x0D, 0, 0, f3, obj)

    # ---- accept / session ------------------------------------------------
    def _serve(self):
        while not self.stop_evt.is_set():
            try:
                conn, peer = self._srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self.on_session(peer, True)
            with self.lock:
                self.clients.append(conn)
            threading.Thread(target=self._handle, args=(conn, peer),
                             name="session", daemon=True).start()
            if self.opts.once:
                # 等待该会话结束（reader 收到 EOF 会把自己从 clients 移除）
                while self.clients and not self.stop_evt.wait(0.1):
                    pass
                break

    def _handle(self, conn, peer):
        started = time.monotonic()
        self.on_log("student connected from %s:%d" % (peer[0], peer[1]), "done")
        login_evt = threading.Event()
        reader = threading.Thread(target=self._reader, args=(conn, peer, login_evt),
                                  name="session-rx", daemon=True)
        reader.start()
        try:
            if self.opts.handshake:
                for wire in handshake_hello_frames(self.opts):
                    self.send_raw(conn, wire, "handshake")
                    time.sleep(self.opts.handshake_gap)
                # 官方学生端收到 0x5C 才回 0x06 身份帧；等到再发配置段，
                # 超时也继续发，兼容立即发身份或旧版客户端。
                if not login_evt.wait(self.opts.handshake_wait):
                    self.on_log("未收到学生登录帧 (0x06)，继续发送配置", "warn")
                for wire in handshake_setup_frames(self.opts):
                    self.send_raw(conn, wire, "handshake")
                    time.sleep(self.opts.handshake_gap)
                self.on_log("handshake sent", "info")
            if self.opts.policy_file:
                self.send_raw(conn, _policy_frame(_read_file(self.opts.policy_file)),
                              "policy-file")
            if self.script:
                threading.Thread(target=self._script_loop, args=(conn,), daemon=True).start()
            if self.replay:
                threading.Thread(target=self._replay_loop, args=(conn,), daemon=True).start()
            if self.opts.heartbeat > 0:
                threading.Thread(target=self._heartbeat_loop, args=(conn, started),
                                 daemon=True).start()
            # 会话何时结束由 reader 决定（收到 EOF / 对端关闭 / stop()），这里只等它
            reader.join()
        except OSError:
            pass
        finally:
            # 幂等收尾：reader 正常退出时这里已经移除并关闭过，不会重复关
            self._drop_client(conn)
            reader.join(1.0)      # 异常路径下确保 reader 已经退出
            self.on_session(peer, False)
            self.on_log("student disconnected (out=%d in=%d)"
                        % (self.frames_out, self.frames_in), "info")

    def _reader(self, conn, peer=None, login_evt=None):
        buf = b""
        try:
            conn.settimeout(0.5)
            while not self.stop_evt.is_set():
                try:
                    chunk = conn.recv(65536)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                frames, buf = P.parse_frames(buf)
                if len(buf) > P.MAX_BUFFER:
                    # 兜底：parse_frames 已保证 rest 不超上限，这里防御其它来源的堆积
                    self.on_log("接收缓冲超过 %d 字节，截断保留尾部" % P.MAX_BUFFER, "warn")
                    buf = buf[-P.MAX_BUFFER:]
                for cmd, f1, f2, f3, payload in frames:
                    self.frames_in += 1
                    if cmd == 0x06:
                        info = P.parse_student_identity(payload)
                        if info is not None:
                            self.on_student(info, peer)
                        if login_evt is not None:
                            login_evt.set()
                    elif cmd == 0x2B and payload:
                        # 学生回传的桌面缩略图（f1=请求边长），交给界面按连接归档
                        self.on_thumb(peer, f1, payload)
                    elif cmd in (0x10, 0x0A):
                        # 官方收发消息：cmd 0x10（UTF-16LE）；0x0A 为旧文本消息
                        self.on_message(peer, P.decode_text_message(payload))
                    self.on_frame("in", cmd, f1, f2, f3, payload)
        finally:
            # EOF / 对端关闭 / stop() 都从这条路径收尾：关连接 + 从 clients 移除
            self._drop_client(conn)

    def _heartbeat_loop(self, conn, started=None):
        # 官方 V10.9.1.5145：建连后 3.0s 首拍，此后每 5.0s 一次；f1 固定 64。
        base = time.monotonic() if started is None else started
        delay = min(self.opts.heartbeat_delay, self.opts.heartbeat)
        remain = base + delay - time.monotonic()
        if remain > 0 and self.stop_evt.wait(remain):
            return
        while not self.stop_evt.is_set():
            try:
                self.send_raw(conn, P.build_frame(0x59, 64, 0, 0), "heartbeat")
            except OSError:
                break
            if self.stop_evt.wait(self.opts.heartbeat):
                break

    def _script_loop(self, conn):
        for delay, cmd, f1, f2, f3, payload in self.script:
            if self.stop_evt.wait(delay):
                return
            try:
                self.send_raw(conn, P.build_frame(cmd, f1, f2, f3, payload), "script")
            except OSError:
                return

    def _replay_loop(self, conn):
        for cmd, f1, f2, f3, payload in self.replay:
            if not self.opts.replay_timed and self.stop_evt.wait(self.opts.replay_interval):
                return
            try:
                self.send_raw(conn, P.build_frame(cmd, f1, f2, f3, payload), "replay")
            except OSError:
                return

    # ---- 7777 广播 -------------------------------------------------------
    def _broadcast_loop(self):
        # 校验码统一用 core.protocol 的实现（6 位奇偶交替，与抓包一致）
        # broadcast_ip 只是报文里的 teacher_ip 内容；目的地址恒为 255.255.255.255
        ip = self.opts.broadcast_ip or "127.0.0.1"
        port = self.opts.broadcast_port
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sent = 0
            while not self._bcast_stop.wait(self.opts.broadcast_interval):
                sent += 1
                msg = ('{\n "channel" : %d,\n "checksum" : %d,\n "msg_id" : "teacherip",\n'
                       ' "teacher_ip" : "%s"\n}' % (self.opts.broadcast_channel,
                                                     P.channel_checksum(), ip))
                try:
                    s.sendto(msg.encode("utf-8"), ("255.255.255.255", port))
                except OSError as exc:
                    self.on_log("broadcast failed: %s" % exc, "err")
                    break
                # 每 3 秒一条太吵：只在第 1 次与每 100 次输出 info，其余静默
                if sent == 1 or sent % 100 == 0:
                    # 报文里发的是掩码，日志补上频道号（对抓包时看括注里的原值）
                    self.on_log("7777 broadcast channel=%d（%s）(#%d)"
                                % (self.opts.broadcast_channel,
                                   CHANNEL.describe(self.opts.broadcast_channel,
                                                    with_mask=False), sent),
                                "info")
        finally:
            s.close()
