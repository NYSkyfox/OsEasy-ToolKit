# -*- coding: utf-8 -*-
"""Agent 脚本的 HTTP 分发服务：把脚本按固定路径暴露给目标机下载。

支持一次挂多个路径：Python 模式要同时暴露 /agent.py 与 /agent.ps1——启动命令
链的最后一条是 PowerShell 兜底，目标机解释器不对时它需要能取到 PS 版脚本。
每次下载都会回调 on_log，日志里能直接看到目标机实际取的是哪一份脚本。
"""
from __future__ import annotations

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _ScriptHTTPServer(ThreadingHTTPServer):
    """Windows 上必须关掉 allow_reuse_address。

    ThreadingHTTPServer 默认 allow_reuse_address=1（= SO_REUSEADDR）。在 Windows 上
    那等于「允许两个服务绑同一个端口」—— 多台设备同时投放时，第二台的脚本服务会抢走
    第一台的端口，两边的目标机就都下不到脚本。POSIX 上 REUSEADDR 是重启服务的必需
    品、抢不了占用中的端口，所以按平台区分。
    """
    allow_reuse_address = (os.name != "nt")


class _ScriptHandler(BaseHTTPRequestHandler):
    """响应脚本下载：路径 → 脚本体由 ScriptServer 挂在 server 上。"""

    script = b""
    path_prefix = "/agent.ps1"

    def do_GET(self):  # noqa: N802
        routes = getattr(self.server, "routes", None) or {}
        hit = None
        for prefix in routes:
            if self.path.split("?")[0] == prefix:
                hit = prefix
                break
        if hit is None:
            self.send_response(404)
            self.end_headers()
            self._notify("目标请求了未知路径 %s（已回 404）" % self.path, "warn")
            return
        body = routes[hit]
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self._notify("目标机已下载 %s（%d 字节）" % (hit, len(body)), "info")

    def _notify(self, text, tag):
        cb = getattr(self.server, "on_log", None)
        if cb is None:
            return
        try:
            cb(text, tag)
        except Exception:
            pass

    def log_message(self, fmt, *a):
        pass


class ScriptServer(object):
    """把 Agent 脚本通过 HTTP 暴露给目标机（端口冲突时抛 OSError）。

    参数兼容旧用法：ScriptServer(host, port, script, path="/agent.ps1")。
    extra_paths 追加更多「路径 → 脚本体」，on_log(text, tag) 用于回报下载。
    """

    def __init__(self, host, port, script, path="/agent.ps1", extra_paths=None,
                 on_log=None):
        self._script = script
        self._path = path or "/agent.ps1"
        routes = {self._path: script}
        routes.update(dict(extra_paths or {}))
        # handler 直接读 self.server 上的配置，不必再动态造子类
        self.httpd = _ScriptHTTPServer((host, int(port)), _ScriptHandler)
        self.httpd.script = script
        self.httpd.path_prefix = self._path
        self.httpd.routes = routes
        self.httpd.on_log = on_log
        self.thread = threading.Thread(
            target=lambda: self.httpd.serve_forever(poll_interval=0.05), daemon=True)

    @property
    def port(self):
        return self.httpd.server_address[1]

    @property
    def routes(self):
        return dict(self.httpd.routes)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass
