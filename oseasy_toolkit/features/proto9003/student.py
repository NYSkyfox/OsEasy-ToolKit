# -*- coding: utf-8 -*-
"""9003 伪学生客户端：身份、心跳、自动应答、屏幕 JPEG、策略接收、9100 文件接收。"""
from __future__ import annotations

import collections
import os
import socket
import struct
import subprocess
import threading
import time

from oseasy_toolkit.core import protocol as P

# 9100 单条 TLV 记录长度上限（8 MiB）：畸形长度不能把内存拖爆
MAX_FRAME = 8 << 20
# 策略帧本地保留条数上限（GUI 只显示条数，不需要无限累积）
POLICY_KEEP = 200


class StudentOptions(object):
    def __init__(self, server="127.0.0.1:9003", ip=None, user=None, pc=None,
                 mac=None, seat=10, heartbeat=0.0, jpeg_path=None,
                 allow_exec=False, exec_timeout=30.0, send_identity=True,
                 forward_policy=False, policy_8454=("127.0.0.1", 8454),
                 file_dir=None, src_ip=None):
        self.server = server
        self.ip = ip or P.local_ip()
        self.user = user or P.local_user()
        self.pc = pc or P.local_hostname()
        self.mac = mac or P.local_mac()
        self.seat = int(seat)
        self.heartbeat = float(heartbeat)
        self.jpeg_path = jpeg_path
        self.allow_exec = allow_exec
        self.exec_timeout = float(exec_timeout)
        self.send_identity = send_identity
        self.forward_policy = forward_policy
        self.policy_8454 = policy_8454
        self.file_dir = file_dir
        #: 本连接绑定的源地址（空 = 系统默认出口）。给一个临时第二 IP 时，教师端会把
        #: 这条会话记在那个 IP 上，本机原本的会话不会被「同 IP 再上线」踢掉
        self.src_ip = (src_ip or "").strip()


def run_remote_command(para, timeout=30.0):
    """按真实学生端行为执行 cmd 0x0D 的 Para。"""
    t0 = time.time()
    if os.name == "nt":
        argv = ["cmd.exe", "/d", "/c", para]
        p = subprocess.Popen(para, shell=True, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
    else:
        argv = ["sh", "-c", para]
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        try:
            out, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            out, _ = p.communicate()
            return {"argv": argv, "rc": None, "out": out.decode("utf-8", "replace"),
                    "timeout": True, "seconds": round(time.time() - t0, 3)}
        return {"argv": argv, "rc": p.returncode,
                "out": out.decode("utf-8", "replace"), "timeout": False,
                "seconds": round(time.time() - t0, 3)}
    except OSError as exc:
        return {"argv": argv, "rc": None, "out": "", "error": str(exc), "seconds": 0.0}


class StudentClient(object):
    def __init__(self, opts, on_log=None, on_frame=None, on_state=None):
        self.opts = opts
        self.on_log = on_log or (lambda text, tag="info": None)
        self.on_frame = on_frame or (lambda *a, **k: None)
        self.on_state = on_state or (lambda **k: None)
        self.sock = None
        self.stop_evt = threading.Event()
        self.seen = {}
        # 策略帧按时间保留最近若干条，避免长时间运行无界增长
        self.policies = collections.deque(maxlen=POLICY_KEEP)
        self.exec_results = []
        # 8454 转发复用同一个 socket（构造时建、stop 时关），不每帧新建
        self._policy_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._thread = None

    # ---- 连接 ------------------------------------------------------------
    def start(self):
        host, port = self.opts.server.rsplit(":", 1)
        if self.opts.src_ip:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                sock.bind((self.opts.src_ip, 0))
                sock.settimeout(5.0)
                sock.connect((host, int(port)))
            except OSError:
                sock.close()
                raise
            self.sock = sock
        else:
            self.sock = socket.create_connection((host, int(port)), timeout=5.0)
        self.sock.settimeout(0.5)
        self.on_log("connected to %s:%s" % (host, port), "done")
        self.on_state(connected=True)
        self._thread = threading.Thread(target=self._loop, name="student", daemon=True)
        self._thread.start()
        return self

    def _close_sock(self):
        """关闭主连接（幂等；_loop 的 finally 与 stop() 都会调用）。"""
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def stop(self):
        self.stop_evt.set()
        self._close_sock()
        try:
            self._policy_sock.close()
        except OSError:
            pass
        self.on_state(connected=False)

    def send(self, cmd, f1=0, f2=0, f3=None, payload=b""):
        wire = P.build_frame(cmd, f1, f2, f3, payload)
        sock = self.sock
        if sock is not None:
            try:
                sock.sendall(wire)
            except OSError as exc:
                # 发送失败只记日志，不把异常抛给调用方（心跳/应答线程不应因此死掉）
                self.on_log("发送失败: %s" % exc, "err")
                return wire
        self.on_frame("out", cmd, f1, f2, f3, bytes(payload), "local")
        return wire

    # ---- 主循环 ----------------------------------------------------------
    def _loop(self):
        try:
            if self.opts.send_identity:
                self.send(0x06, 0, 0, 0, P.student_identity_payload(
                    pc=self.opts.pc, user=self.opts.user, ip=self.opts.ip,
                    mac=self.opts.mac, seat=self.opts.seat))
                self.send(0x0B, 0, 0, 0, P.utf16("$1234$1244$$$AUTO$"))
                self.on_log("identity frames sent", "info")
            buf = b""
            hb_at = time.time() + self.opts.heartbeat if self.opts.heartbeat > 0 else None
            while not self.stop_evt.is_set():
                sock = self.sock
                if sock is None:
                    break
                if hb_at and time.time() >= hb_at:
                    self.send(0x59, 64, 0, 0)
                    hb_at = time.time() + self.opts.heartbeat
                try:
                    chunk = sock.recv(65536)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not chunk:
                    self.on_log("teacher closed the connection", "err")
                    break
                buf += chunk
                frames, buf = P.parse_frames(buf)
                if len(buf) > P.MAX_BUFFER:
                    self.on_log("接收缓冲超过 %d 字节，截断保留尾部" % P.MAX_BUFFER, "warn")
                    buf = buf[-P.MAX_BUFFER:]
                for cmd, f1, f2, f3, payload in frames:
                    self.seen[cmd] = self.seen.get(cmd, 0) + 1
                    self.on_frame("in", cmd, f1, f2, f3, payload, "teacher")
                    self._handle(cmd, f1, f2, f3, payload)
        finally:
            # 任何退出路径（含身份帧发送异常）都置为断开并关 socket，避免线程静默死亡
            self.on_state(connected=False)
            self._close_sock()

    def _handle(self, cmd, f1, f2, f3, payload):
        if cmd == 0x59:                     # 心跳 -> 上报屏幕 JPEG
            jpeg = self.screen_jpeg()
            if jpeg:
                try:
                    self.send(0x2B, 0, 0, len(jpeg), jpeg)
                except OSError:
                    pass
            else:
                self.on_log("heartbeat: 无可用屏幕源（安装 PIL 或指定 --jpeg）", "err")
        elif cmd == 0x57:                   # 路径查询 -> 定长响应
            try:
                path = payload.decode("utf-16-le", "replace")
            except Exception:
                path = r"C:\Windows"
            try:
                self.send(0x58, 0, 0, 0, P.path_response_payload(path))
            except OSError:
                pass
        elif cmd == 0x1F4:                  # 策略
            self.policies.append({"f1": f1, "f2": f2, "f3": f3,
                                  "len": len(payload), "payload": payload})
            if self.opts.forward_policy:
                # 复用 self._policy_sock（stop() 统一关闭），不再每帧新建 socket
                try:
                    self._policy_sock.sendto(payload, self.opts.policy_8454)
                except OSError as exc:
                    self.on_log("8454 forward failed: %s" % exc, "err")
        elif cmd == 0x0D:                   # 远程命令
            if not self.opts.allow_exec:
                self.on_log("收到 0x0D 远程命令（未启用执行；用 --allow-exec 打开）", "warn")
                return
            try:
                obj = __import__("json").loads(payload.decode("utf-8"))
                para = obj.get("Para", "")
                self.on_log("执行 Para=%r" % para, "warn")
                r = run_remote_command(para, self.opts.exec_timeout)
                r["Tag"] = obj.get("Tag")
                self.exec_results.append(r)
                self.on_log("rc=%s out=%s" % (r.get("rc"), (r.get("out") or "")[:400]), "info")
            except Exception as exc:
                self.on_log("0x0D parse/exec failed: %s" % exc, "err")

    # ---- 屏幕源 ----------------------------------------------------------
    def screen_jpeg(self):
        if self.opts.jpeg_path and os.path.isfile(self.opts.jpeg_path):
            # 心跳每次都要读：必须 with 打开，否则 Windows 上句柄泄漏还会锁文件
            with open(self.opts.jpeg_path, "rb") as fh:
                return fh.read()
        try:
            from PIL import ImageGrab
            import io
            img = ImageGrab.grab()
            buf = io.BytesIO()
            img.convert("RGB").save(buf, "JPEG", quality=60)
            return buf.getvalue()
        except Exception:
            return None


# --------------------------------------------------------------------------
# 9100 文件接收（TLV: [u32 len][u32 type][payload]）
# --------------------------------------------------------------------------
def _decode_name(raw):
    """文件名解码：先试 UTF-8，失败回退 GBK。

    折中方案：协议本身没带编码标记，GBK 中文名按 latin1 解会乱码，
    因此两种都试一次；都不行时用 latin1 兜底保证不出异常。
    """
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin1", "replace")


class FileReceiver(object):
    def __init__(self, port=9100, out_dir="received", on_log=None):
        self.port = int(port)
        self.out_dir = out_dir
        self.on_log = on_log or (lambda text, tag="info": None)
        self.stop_evt = threading.Event()
        self._srv = None
        self.files = []

    def start(self):
        os.makedirs(self.out_dir, exist_ok=True)
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", self.port))
        srv.listen(2)
        srv.settimeout(0.5)
        self._srv = srv
        threading.Thread(target=self._accept, name="file-rx", daemon=True).start()
        self.on_log("文件接收端监听 0.0.0.0:%d -> %s" % (self.port, self.out_dir), "info")
        return self

    def stop(self):
        self.stop_evt.set()
        if self._srv is not None:
            try:
                self._srv.close()
            except OSError:
                pass

    def _accept(self):
        while not self.stop_evt.is_set():
            try:
                conn, peer = self._srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self.on_log("file peer %s:%d" % peer, "done")
            threading.Thread(target=self._session, args=(conn,), daemon=True).start()

    def _session(self, conn):
        buf = b""
        name = None
        fh = None
        expect = 0        # 文件头里声明的总长度
        written = 0       # 实际写入的字节数（用于和 expected 比对）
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
            if len(buf) > P.MAX_BUFFER:
                # 记录长度异常时缓冲会只增不减：截断保留尾部，避免内存无界增长
                self.on_log("接收缓冲超过 %d 字节，截断保留尾部" % P.MAX_BUFFER, "warn")
                buf = buf[-P.MAX_BUFFER:]
            while len(buf) >= 8:
                rlen, rtype = struct.unpack_from("<II", buf, 0)
                if rlen < 4:
                    break
                if rlen > MAX_FRAME:
                    # 畸形记录长度：后续字节已无法定位，丢弃整段缓冲等新数据
                    self.on_log("记录长度 %d 超过上限 %d，丢弃接收缓冲"
                                % (rlen, MAX_FRAME), "err")
                    buf = b""
                    break
                if len(buf) < 4 + rlen:
                    break
                payload = buf[8:4 + rlen]
                buf = buf[4 + rlen:]
                if rtype == 0 and len(payload) >= 12:
                    size, _zero, nlen = struct.unpack_from("<III", payload, 0)
                    name = _decode_name(payload[12:12 + nlen])
                    if fh is not None:
                        # 新文件头到来时上一个文件还没收到结束帧：先关掉，别泄漏句柄
                        fh.close()
                        fh = None
                        self.on_log("上一个文件未收到结束帧，已按已收字节关闭", "warn")
                    safe = "".join(c for c in os.path.basename(name) if c not in '\\/:*?"<>|')
                    path = os.path.join(self.out_dir, safe or "received.bin")
                    fh = open(path, "wb")
                    expect = size
                    written = 0
                    self.files.append(path)
                    self.on_log("接收文件 %s (%d B)" % (name, size), "info")
                elif rtype == 2 and fh is not None and len(payload) >= 4:
                    size = struct.unpack_from("<I", payload, 0)[0]
                    data = payload[4:4 + size]
                    fh.write(data)
                    written += len(data)
                elif rtype == 4:
                    if fh:
                        fh.close()
                        fh = None
                        if written != expect:
                            self.on_log("文件结束但字节数不符：期望 %d，实际 %d"
                                        % (expect, written), "err")
                        else:
                            self.on_log("文件接收完成（%d B）" % written, "done")
        if fh:
            fh.close()
        try:
            conn.close()
        except OSError:
            pass
