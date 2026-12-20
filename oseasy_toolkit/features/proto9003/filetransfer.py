# -*- coding: utf-8 -*-
"""8555 文件控制 / 9100 文件数据推送（按现场抓包还原）。

抓包实测顺序（教师机 192.168.1.57，学生机 192.168.1.58）：
1. 学生连教师 TCP 8555，发送 TLV `ready(type=6)`、`ack(type=7)`；
2. 教师在同一 8555 连接回 `file-offer(type=3, 774B)`；
3. 教师连学生 TCP 9100，发送 `file-offer(type=0)` + `file-data(type=2)`；
4. 学生回 4 字节 `01 00 00 00`，教师发 `file-end(type=4)`，学生回 `02 00 00 00`；
5. 学生经 8555 回 `response(type=5, 1320B, 首 u32=3)`。

TLV 记录格式：[u32 len][u32 type][len-4 字节 payload]。
"""
from __future__ import annotations

import os
import socket
import struct
import threading
import time

from oseasy_toolkit.core import protocol as P

CONTROL_PORT = 8555
DATA_PORT = 9100
TYPE_FILE_OFFER = 0
TYPE_FILE_DATA = 2
TYPE_FILE_OFFER_CTRL = 3
TYPE_FILE_END = 4
TYPE_RESPONSE = 5
TYPE_READY = 6
TYPE_ACK = 7

MAX_RECORD = 8 * 1024 * 1024


def parse_records(buf):
    """从字节流解出 TLV 记录，返回 ([(type, payload)], rest)。"""
    records = []
    off = 0
    n = len(buf)
    while n - off >= 8:
        rlen, rtype = struct.unpack_from("<II", buf, off)
        if rlen < 4 or rlen > MAX_RECORD:
            break
        total = 4 + rlen
        if n - off < total:
            break
        payload = bytes(buf[off + 8:off + total])
        records.append((rtype, payload))
        off += total
    return records, bytes(buf[off:])


def response_status(payload):
    """8555 response(type=5) 的首 u32；空载荷返回 None。"""
    if len(payload) < 4:
        return None
    return struct.unpack_from("<I", payload, 0)[0]


def _recv_u32_ack(sock, timeout, expected):
    """读取 9100 的 4 字节确认；超时/无回包返回 None，不阻塞主流程。"""
    end = time.monotonic() + max(0.0, float(timeout))
    buf = b""
    while len(buf) < 4 and time.monotonic() < end:
        left = max(0.05, end - time.monotonic())
        sock.settimeout(left)
        try:
            chunk = sock.recv(4 - len(buf))
        except socket.timeout:
            break
        except OSError:
            break
        if not chunk:
            break
        buf += chunk
    if len(buf) != 4:
        return None
    value = struct.unpack("<I", buf)[0]
    return value == int(expected)


def send_data_file(ip, file_path, data_port=DATA_PORT, timeout=6.0,
                   chunk_size=65536, on_log=None):
    """只执行 9100 数据面：file-offer(0) + file-data(2) + ack + file-end(4)。"""
    log = on_log or (lambda text, tag="info": None)
    path = os.path.abspath(file_path)
    if not os.path.isfile(path):
        return {"ip": ip, "ok": False, "error": "文件不存在: %s" % path,
                "sent": 0, "size": 0}
    size = os.path.getsize(path)
    name = os.path.basename(path)
    sock = None
    try:
        sock = socket.create_connection((ip, int(data_port)), timeout=timeout)
        sock.settimeout(timeout)
        sock.sendall(P.file_data_header_record(size, name=name, encoding="utf-8"))
        sent = 0
        with open(path, "rb") as fh:
            while True:
                chunk = fh.read(max(1, int(chunk_size)))
                if not chunk:
                    break
                sock.sendall(P.file_data_record(chunk))
                sent += len(chunk)
        ready = _recv_u32_ack(sock, min(1.0, timeout), 1)
        sock.sendall(P.file_end_record())
        done = _recv_u32_ack(sock, min(1.0, timeout), 2)
        log("文件推送完成 %s -> %s:%d（%d B）" % (name, ip, data_port, sent), "done")
        if ready is False:
            log("9100 未收到学生 01 确认（继续发送 file-end）", "warn")
        if done is False:
            log("9100 未收到学生 02 完成确认", "warn")
        return {"ip": ip, "ok": sent == size, "sent": sent, "size": size,
                "ready": ready, "done": done, "error": ""}
    except Exception as exc:  # noqa: BLE001
        log("文件推送失败 %s -> %s: %s" % (name, ip, exc), "err")
        return {"ip": ip, "ok": False, "sent": 0, "size": size,
                "error": str(exc)}
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


class FileTransferServer(object):
    """教师侧 8555 控制服务端：登记学生连接、发 file-offer(3)、转发文件。"""

    def __init__(self, host="0.0.0.0", port=CONTROL_PORT, on_log=None):
        self.host = host
        self.port = int(port)
        self.on_log = on_log or (lambda text, tag="info": None)
        self.stop_evt = threading.Event()
        self._srv = None
        self._clients = {}       # ip -> [conn]
        self._ready = set()      # 已发 ready/ack 的 ip
        self._cond = threading.Condition()
        self.records = []        # [(ip, type, payload)]

    def start(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(16)
        srv.settimeout(0.5)
        self._srv = srv
        threading.Thread(target=self._accept, name="ft-8555",
                         daemon=True).start()
        self.on_log("文件控制端监听 %s:%d" % (self.host, self.port), "info")
        return self

    def stop(self):
        self.stop_evt.set()
        if self._srv is not None:
            try:
                self._srv.close()
            except OSError:
                pass
            self._srv = None
        with self._cond:
            clients = [c for group in self._clients.values() for c in group]
            self._clients.clear()
            self._ready.clear()
            self._cond.notify_all()
        for conn in clients:
            try:
                conn.close()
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
            conn.settimeout(0.5)
            ip = peer[0]
            with self._cond:
                self._clients.setdefault(ip, []).append(conn)
                self._cond.notify_all()
            threading.Thread(target=self._reader, args=(conn, peer),
                             name="ft-8555-rx", daemon=True).start()

    def _reader(self, conn, peer):
        ip = peer[0]
        buf = b""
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
            recs, buf = parse_records(buf)
            for rtype, payload in recs:
                with self._cond:
                    self.records.append((ip, rtype, payload))
                    if rtype in (TYPE_READY, TYPE_ACK):
                        self._ready.add(ip)
                        self._cond.notify_all()
                if rtype in (TYPE_READY, TYPE_ACK):
                    self.on_log("学生 %s 文件控制就绪(type=%d)" % (ip, rtype),
                                "info")
                elif rtype == TYPE_RESPONSE:
                    self.on_log("学生 %s 文件接收回执 status=%s"
                                % (ip, response_status(payload)), "info")
        with self._cond:
            group = self._clients.get(ip) or []
            if conn in group:
                group.remove(conn)
            if not group:
                self._clients.pop(ip, None)
                self._ready.discard(ip)
            self._cond.notify_all()
        try:
            conn.close()
        except OSError:
            pass

    def wait_for_client(self, ip, timeout=1.5):
        """等待指定 IP 在 8555 发来 ready/ack。"""
        end = time.monotonic() + max(0.0, float(timeout))
        with self._cond:
            while time.monotonic() < end:
                if ip in self._ready:
                    return True
                self._cond.wait(min(0.1, max(0.0, end - time.monotonic())))
            return ip in self._ready

    def send_offer(self, ip, file_path, remote_dir=None):
        """经 8555 向指定学生发送 file-offer(type=3)。"""
        with self._cond:
            group = list(self._clients.get(ip) or [])
        if not group:
            return False
        name = os.path.basename(file_path)
        target_dir = remote_dir or r"C:\Users\Administrator\Desktop"
        wire = P.tlv_record(TYPE_FILE_OFFER_CTRL,
                            P.file_offer_payload(name=name, path=target_dir))
        try:
            group[0].sendall(wire)
        except OSError as exc:
            self.on_log("发送文件清单失败 %s: %s" % (ip, exc), "warn")
            return False
        self.on_log("已向 %s 发送文件清单 %s" % (ip, name), "done")
        return True

    def send_file(self, ip, file_path, remote_dir=None, data_port=DATA_PORT,
                  wait_control=1.5, timeout=6.0, on_log=None):
        """8555 发清单 + 9100 推数据；学生未连 8555 时仍尝试 9100。"""
        log = on_log or self.on_log
        has_ctrl = self.wait_for_client(ip, wait_control)
        offered = self.send_offer(ip, file_path, remote_dir) if has_ctrl else False
        if not offered:
            log("学生 %s 未建立 8555 控制连接，直接尝试 9100 数据面" % ip,
                "warn")
        result = send_data_file(ip, file_path, data_port=data_port,
                                timeout=timeout, on_log=log)
        result["control"] = bool(offered)
        return result


def send_file(ip, file_path, server=None, remote_dir=None, data_port=DATA_PORT,
              wait_control=1.5, timeout=6.0, on_log=None):
    """模块级入口：有 FileTransferServer 时先走 8555，再走 9100。"""
    if server is not None:
        return server.send_file(ip, file_path, remote_dir=remote_dir,
                                data_port=data_port, wait_control=wait_control,
                                timeout=timeout, on_log=on_log)
    return send_data_file(ip, file_path, data_port=data_port, timeout=timeout,
                          on_log=on_log)


__all__ = [
    "CONTROL_PORT", "DATA_PORT", "TYPE_FILE_OFFER", "TYPE_FILE_DATA",
    "TYPE_FILE_OFFER_CTRL", "TYPE_FILE_END", "TYPE_RESPONSE", "TYPE_READY",
    "TYPE_ACK", "parse_records", "response_status", "send_data_file",
    "FileTransferServer", "send_file"
]
