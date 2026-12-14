# -*- coding: utf-8 -*-
"""服务端策略包：地址读取、抓取（本地 ZMQ 转发）、解析。

为什么用「本地转发」而不是抓网卡：客户端与 `serveraddr` 之间是明文 ZeroMQ（`uribinder.dll`
内嵌 ZMTP over TCP），把 `plugin.json` 的地址临时指到本机监听端口、由本机把字节原样转给
真服务端，就能同时拿到请求与响应，不需要 Npcap，也不受驱动/加密影响。

安全边界：

1. 改配置前把 `plugin.json` 复制成 `plugin.json.voi-bak`，抓完**无论成败**都还原；
2. 进程崩在抓包中途时，下次打开页面能通过 `pending_restore()` 发现并一键还原；
3. 转发全程只做字节搬运与落盘，不改写、不注入、不伪造响应。
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import threading
import time

from oseasy_toolkit.config import paths
from oseasy_toolkit.domain import voi_policy
from oseasy_toolkit.platform.win import voi_ctl

__all__ = ["DEFAULT_PORT", "CAPTURE_LIMIT", "config_path", "server_addr",
           "set_server_addr", "restore_server_addr", "pending_restore",
           "captures_dir", "Relay", "capture", "summarize_file"]

#: 管理端 ZMQ 端口（样本 plugin.json: 192.168.3.241:678）
DEFAULT_PORT = 678

#: 单次抓包落盘上限（防止把几十 GB 的镜像流量吞进内存）
CAPTURE_LIMIT = 8 * 1024 * 1024

BACKUP_SUFFIX = ".voi-bak"


def config_path(base=""):
    """`<客户端>/plugin.json`。"""
    return voi_ctl.client_file("plugin.json", base)


def captures_dir():
    """抓包落盘目录 <程序目录>/captures。"""
    return os.path.join(paths.base_dir(), paths.CAPTURE_DIRNAME)


def server_addr(base=""):
    """读 `plugin.json` 的 serveraddr。返回 dict(ok/host/port/raw/path/error)。

    `UriBinder` 把它拼成 `tcp://<serveraddr>` 后 `zmq_connect`；只接受 `host:port`，
    出现协议前缀一律去掉，避免把 `tcp://` 当主机名转出去。
    """
    out = {"ok": False, "host": "", "port": DEFAULT_PORT, "raw": "",
           "path": config_path(base), "error": ""}
    path = out["path"]
    if not path:
        out["error"] = "没找到 plugin.json（VOI 客户端目录未知）"
        return out
    data, err = voi_ctl.read_json(path)
    if data is None:
        out["error"] = err
        return out
    raw = str((data or {}).get("serveraddr") or "").strip()
    out["raw"] = raw
    if not raw:
        out["error"] = "plugin.json 里没有 serveraddr"
        return out
    text = raw
    for prefix in ("tcp://", "udp://", "ipc://"):
        if text.lower().startswith(prefix):
            text = text[len(prefix):]
    host, _, port = text.rpartition(":")
    if not host:
        host, port = text, str(DEFAULT_PORT)
    try:
        out["port"] = int(port)
    except (TypeError, ValueError):
        out["port"] = DEFAULT_PORT
    out["host"] = host
    out["ok"] = bool(host)
    if not out["ok"]:
        out["error"] = "serveraddr 解析失败：%s" % raw
    return out


def set_server_addr(address, base=""):
    """把 serveraddr 改成 address（先备份原件）。返回 (ok, 备份路径/错误)。"""
    path = config_path(base)
    if not path:
        return False, "没找到 plugin.json"
    backup = path + BACKUP_SUFFIX
    try:
        if not os.path.isfile(backup):
            shutil.copy2(path, backup)
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            data = json.load(handle)
        data["serveraddr"] = address
        temp = path + ".voi-tmp"
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False)
        os.replace(temp, path)
    except Exception as exc:                          # noqa: BLE001 - 配置解析/权限
        return False, "%s: %s" % (type(exc).__name__, exc)
    return True, backup


def restore_server_addr(base=""):
    """从备份还原 `plugin.json`。返回 (ok, 说明)。"""
    path = config_path(base)
    backup = path + BACKUP_SUFFIX if path else ""
    if not backup or not os.path.isfile(backup):
        return False, "没有备份（%s）" % (backup or "路径未知")
    try:
        shutil.copy2(backup, path)
    except Exception as exc:                          # noqa: BLE001
        return False, "%s: %s" % (type(exc).__name__, exc)
    return True, "已还原 %s" % os.path.basename(path)


def pending_restore(base=""):
    """备份还在、且当前配置与备份不同 —— 说明上次抓包没还原干净。"""
    path = config_path(base)
    backup = path + BACKUP_SUFFIX if path else ""
    if not backup or not os.path.isfile(backup):
        return False
    try:
        return open(path, "rb").read() != open(backup, "rb").read()
    except OSError:
        return False


class Relay(object):
    """单向透明转发 + 双向落盘。

    只用标准库：真机上不保证有第三方包。每个连接两条泵线程，读到就写、写不了就关，
    不缓冲不重排 —— ZeroMQ 自己会处理重连。
    """

    def __init__(self, host, port, listen_port=0, limit=CAPTURE_LIMIT):
        self.host = host
        self.port = int(port)
        self.listen_port = int(listen_port)
        self.limit = int(limit)
        self._server = None
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._chunks = []
        self._size = 0
        self.connections = 0
        self.error = ""

    # -- 生命周期 --
    def start(self):
        """开始监听。返回 (ok, 说明)。"""
        try:
            server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(("127.0.0.1", self.listen_port))
            server.listen(8)
            server.settimeout(0.5)
        except OSError as exc:
            self.error = "%s: %s" % (type(exc).__name__, exc)
            return False, self.error
        self._server = server
        self.listen_port = server.getsockname()[1]
        self._thread = threading.Thread(target=self._accept_loop, name="voi-relay",
                                        daemon=True)
        self._thread.start()
        return True, self.address

    @property
    def address(self):
        """监听地址（写回 plugin.json 用）。"""
        return "127.0.0.1:%d" % self.listen_port

    def stop(self):
        """停止监听并等清理（幂等）。"""
        self._stop.set()
        server, self._server = self._server, None
        if server is not None:
            try:
                server.close()
            except OSError:
                pass
        thread, self._thread = self._thread, None
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    # -- 数据 --
    def _append(self, data):
        if not data:
            return
        with self._lock:
            if self._size >= self.limit:
                return
            room = self.limit - self._size
            piece = data[:room]
            self._chunks.append(piece)
            self._size += len(piece)

    def captured(self):
        """已抓到的字节（按到达顺序拼接）。"""
        with self._lock:
            return b"".join(self._chunks)

    def _accept_loop(self):
        while not self._stop.is_set():
            server = self._server
            if server is None:
                break
            try:
                client, _addr = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self.connections += 1
            threading.Thread(target=self._handle, args=(client,), name="voi-relay-conn",
                             daemon=True).start()

    def _handle(self, client):
        try:
            upstream = socket.create_connection((self.host, self.port), timeout=5.0)
        except OSError as exc:
            self.error = "连服务端失败：%s: %s" % (type(exc).__name__, exc)
            try:
                client.close()
            except OSError:
                pass
            return
        upstream.settimeout(0.5)
        client.settimeout(0.5)
        pumps = [
            threading.Thread(target=self._pump, args=(client, upstream, "up"),
                             daemon=True),
            threading.Thread(target=self._pump, args=(upstream, client, "down"),
                             daemon=True),
        ]
        for one in pumps:
            one.start()
        for one in pumps:
            one.join(timeout=600.0)
        for sock in (client, upstream):
            try:
                sock.close()
            except OSError:
                pass

    def _pump(self, src, dst, _direction):
        while not self._stop.is_set():
            try:
                data = src.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                return
            if not data:
                return
            self._append(data)
            try:
                dst.sendall(data)
            except OSError:
                return


def capture(seconds=20.0, base="", host="", port=0, restart=None, wait=1.0):
    """抓一轮策略包。返回 dict（ok/error/address/file/summary/steps）。

    流程：读原地址 → 起转发 → 改 plugin.json 指向本机 → （可选）重启客户端服务 →
    等 seconds 秒 → 还原 plugin.json → 停转发 → 落盘 → 解析。还原放在 finally 里，
    中途抛异常也不会把客户端留在坏配置上。
    """
    out = {"ok": False, "error": "", "address": "", "file": "",
           "summary": None, "steps": [], "bytes": 0, "connections": 0}
    info = server_addr(base)
    if not info["ok"]:
        out["error"] = info["error"]
        return out
    target_host = host or info["host"]
    target_port = int(port or info["port"])
    relay = Relay(target_host, target_port)
    ok, msg = relay.start()
    if not ok:
        out["error"] = "起转发失败：%s" % msg
        return out
    out["address"] = relay.address
    out["steps"].append("转发 %s -> %s:%d" % (relay.address, target_host, target_port))
    changed, backup = set_server_addr(relay.address, base)
    if not changed:
        relay.stop()
        out["error"] = "改 plugin.json 失败：%s" % backup
        return out
    out["steps"].append("plugin.json 已指向本机（备份 %s）" % os.path.basename(backup))
    try:
        if restart:
            from oseasy_toolkit.platform.win import voi_ctl as _ctl
            done, why = _ctl.restart_service(restart)
            out["steps"].append("重启服务 %s：%s" % (restart, why))
        time.sleep(max(0.0, float(wait)))
        deadline = time.time() + max(1.0, float(seconds))
        while time.time() < deadline and not relay._stop.is_set():
            time.sleep(0.2)
    finally:
        done, why = restore_server_addr(base)
        out["steps"].append("还原 plugin.json：%s" % ("成功" if done else why))
        relay.stop()
    blob = relay.captured()
    out["bytes"] = len(blob)
    out["connections"] = relay.connections
    if not blob:
        out["error"] = (relay.error or
                        "没抓到数据：客户端没有重新连接（需要重启 VoiClient 服务或重新登录）")
        return out
    folder = captures_dir()
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as exc:
        out["error"] = "建抓包目录失败：%s: %s" % (type(exc).__name__, exc)
        return out
    name = "VOI-policy-%s.bin" % time.strftime("%Y%m%d-%H%M%S")
    path = os.path.join(folder, name)
    try:
        with open(path, "wb") as handle:
            handle.write(blob)
    except OSError as exc:
        out["error"] = "写抓包文件失败：%s: %s" % (type(exc).__name__, exc)
        return out
    out["file"] = path
    out["summary"] = voi_policy.summarize(blob)
    out["ok"] = True
    return out


def summarize_file(path):
    """解析已落盘的抓包文件。返回 (summary, 错误)。"""
    if not path or not os.path.isfile(path):
        return None, "文件不存在：%s" % (path or "（空）")
    try:
        with open(path, "rb") as handle:
            blob = handle.read(CAPTURE_LIMIT)
    except OSError as exc:
        return None, "%s: %s" % (type(exc).__name__, exc)
    return voi_policy.summarize(blob), ""
