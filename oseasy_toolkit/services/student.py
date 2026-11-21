# -*- coding: utf-8 -*-
"""9003 伪学生客户端：身份、心跳、自动应答、屏幕 JPEG、策略接收、9100 文件接收。"""
from __future__ import annotations

import os
import socket
import struct
import subprocess
import threading
import time

from ..core import protocol as P


class StudentOptions(object):
    def __init__(self, server="127.0.0.1:9003", ip=None, user=None, pc=None,
                 mac=None, seat=10, heartbeat=0.0, jpeg_path=None,
                 allow_exec=False, exec_timeout=30.0, send_identity=True,
                 forward_policy=False, policy_8454=("127.0.0.1", 8454),
                 file_dir=None):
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
        self.policies = []
        self.exec_results = []
        self._thread = None

    # ---- 连接 ------------------------------------------------------------
    def start(self):
        host, port = self.opts.server.rsplit(":", 1)
        self.sock = socket.create_connection((host, int(port)), timeout=5.0)
        self.sock.settimeout(0.5)
        self.on_log("connected to %s:%s" % (host, port), "done")
        self.on_state(connected=True)
        self._thread = threading.Thread(target=self._loop, name="student", daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self.stop_evt.set()
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.on_state(connected=False)

    def send(self, cmd, f1=0, f2=0, f3=None, payload=b""):
        wire = P.build_frame(cmd, f1, f2, f3, payload)
        self.sock.sendall(wire)
        self.on_frame("out", cmd, f1, f2, f3, bytes(payload), "local")
        return wire

    # ---- 主循环 ----------------------------------------------------------
    def _loop(self):
        if self.opts.send_identity:
            self.send(0x06, 0, 0, 0, P.student_identity_payload(
                pc=self.opts.pc, user=self.opts.user, ip=self.opts.ip,
                mac=self.opts.mac, seat=self.opts.seat))
            self.send(0x0B, 0, 0, 0, P.utf16("$1234$1244$$$AUTO$"))
            self.on_log("identity frames sent", "info")
        buf = b""
        hb_at = time.time() + self.opts.heartbeat if self.opts.heartbeat > 0 else None
        while not self.stop_evt.is_set():
            if hb_at and time.time() >= hb_at:
                try:
                    self.send(0x59, 64, 0, 0)
                except OSError:
                    break
                hb_at = time.time() + self.opts.heartbeat
            try:
                chunk = self.sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                self.on_log("teacher closed the connection", "err")
                break
            buf += chunk
            frames, buf = P.parse_frames(buf)
            for cmd, f1, f2, f3, payload in frames:
                self.seen[cmd] = self.seen.get(cmd, 0) + 1
                self.on_frame("in", cmd, f1, f2, f3, payload, "teacher")
                self._handle(cmd, f1, f2, f3, payload)
        self.on_state(connected=False)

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
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    s.sendto(payload, self.opts.policy_8454)
                    s.close()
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
            return open(self.opts.jpeg_path, "rb").read()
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
            while len(buf) >= 8:
                rlen, rtype = struct.unpack_from("<II", buf, 0)
                if rlen < 4 or len(buf) < 4 + rlen:
                    break
                payload = buf[8:4 + rlen]
                buf = buf[4 + rlen:]
                if rtype == 0 and len(payload) >= 12:
                    size, _zero, nlen = struct.unpack_from("<III", payload, 0)
                    name = payload[12:12 + nlen].decode("latin1", "replace")
                    safe = "".join(c for c in os.path.basename(name) if c not in '\\/:*?"<>|')
                    path = os.path.join(self.out_dir, safe or "received.bin")
                    fh = open(path, "wb")
                    self.files.append(path)
                    self.on_log("接收文件 %s (%d B)" % (name, size), "info")
                elif rtype == 2 and fh is not None and len(payload) >= 4:
                    size = struct.unpack_from("<I", payload, 0)[0]
                    fh.write(payload[4:4 + size])
                elif rtype == 4:
                    if fh:
                        fh.close()
                        fh = None
                        self.on_log("文件接收完成", "done")
        if fh:
            fh.close()
        try:
            conn.close()
        except OSError:
            pass
