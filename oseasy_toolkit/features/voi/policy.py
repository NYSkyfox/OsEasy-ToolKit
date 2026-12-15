# -*- coding: utf-8 -*-
"""服务端策略地址（只读）：从 plugin.json 读 serveraddr。

1.45.2 起抓策略包已移除（现场抓不到，且改还原方式本身已成功；要抓包用「抓包」页）。
这里只回答一件事：客户端在连哪个管理端 —— 用来核对还原方式被策略覆盖时来自哪里。
"""
from __future__ import annotations

from oseasy_toolkit.platform.win import voi_ctl

__all__ = ["DEFAULT_PORT", "config_path", "server_addr"]

#: 管理端 ZMQ 端口（样本 plugin.json: 192.168.3.241:678）
DEFAULT_PORT = 678


def config_path(base=""):
    """`<客户端>/plugin.json`。"""
    return voi_ctl.client_file("plugin.json", base)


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
