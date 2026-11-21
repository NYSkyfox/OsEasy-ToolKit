# -*- coding: utf-8 -*-
"""Agent 脚本的 HTTP 分发服务：把脚本按固定路径暴露给目标机下载。"""
from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _ScriptHandler(BaseHTTPRequestHandler):
    """响应脚本下载：脚本内容与路径前缀由 ScriptServer 挂在 server 上。"""

    script = b""
    path_prefix = "/agent.ps1"

    def do_GET(self):  # noqa: N802
        script = getattr(self.server, "script", self.script)
        prefix = getattr(self.server, "path_prefix", self.path_prefix)
        if self.path.startswith(prefix):
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(script)))
            self.end_headers()
            self.wfile.write(script)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *a):
        pass


class ScriptServer(object):
    """把 Agent 脚本通过 HTTP 暴露给目标机（端口冲突时抛 OSError）。"""

    def __init__(self, host, port, script, path="/agent.ps1"):
        self._script = script
        self._path = path or "/agent.ps1"
        # handler 直接读 self.server 上的配置，不必再动态造子类
        self.httpd = ThreadingHTTPServer((host, int(port)), _ScriptHandler)
        self.httpd.script = script
        self.httpd.path_prefix = self._path
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def port(self):
        return self.httpd.server_address[1]

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:
            pass
