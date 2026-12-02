# -*- coding: utf-8 -*-
"""下载站 HTTP 服务：动态渲染 Material 3 列表页 + 直发 dist/ 里的发布包。

为什么要一个服务而不是让 nginx 直接读目录：
  * 目录里是 80+ 个 zip，nginx 只能给出裸目录索引，或者靠构建时生成的静态页；
    服务端渲染则"包一落地，刷新就能看到"，不需要任何重新生成步骤；
  * 同一套 URL 既能走 IP:port 直连，也能被 nginx 反向代理（部署时两条路都通，
    域名出问题时还能用 IP 应急）；
  * 只读、无状态、无数据库，挂了重启即可，最复杂的东西是 HTTP 本身。

只用标准库：机房里 pip 源未必通，这个服务不该有任何第三方依赖。

用法::

    python3 scripts/dl_server.py --root <dist> --bind 0.0.0.0 --port 8092
    python3 scripts/dl_server.py --self-test        # 不监听，自检渲染与路由
"""
from __future__ import annotations

import argparse
import io
import os
import posixpath
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import site_render as R  # noqa: E402  - 先补 sys.path 再导入

ROOT = os.path.dirname(HERE)
DEFAULT_ROOT = os.path.join(ROOT, "dist")
DEFAULT_TEMPLATE = os.path.join(HERE, "site", "template.html")

#: 允许下载的文件名：只放行「字母数字 + ._-」且以 .zip/.sha256 结尾，
#: 从协议层就杜绝 ../ 与盘符逃逸，而不是靠后面的 realpath 兜底
ALLOW_RE = re.compile(r"^/[A-Za-z0-9._\-]+\.(?:zip|sha256)$")
#: 页面缓存有效期：目录 mtime 变化就立刻失效，否则最多缓存这么久
PAGE_TTL = 2.0


class PageCache(object):
    """渲染结果缓存 + 线程安全。渲染 80 个包要算哈希，不能每个请求都算一遍。"""

    def __init__(self, root, template_path):
        self.root = root
        self.template_path = template_path
        self._lock = threading.Lock()
        self._html = ""
        self._stamp = None
        self._built = 0.0
        self._hashes = {}

    def _signature(self):
        """目录签名：条目数 + 最新 mtime，够用且极便宜。"""
        try:
            names = [n for n in os.listdir(self.root) if n.endswith(".zip")]
            newest = max([os.path.getmtime(os.path.join(self.root, n)) for n in names]
                         or [0])
            return (len(names), round(newest, 3))
        except OSError:
            return (0, 0)

    def get(self):
        """返回 (html, 是否命中缓存)。"""
        with self._lock:
            stamp = self._signature()
            fresh = (stamp == self._stamp and self._html
                     and (time.time() - self._built) < PAGE_TTL)
            if fresh:
                return self._html, True
            try:
                tpl = R.load_template(self.template_path)
                self._html = R.render(self.root, tpl, self._hashes)
            except Exception as exc:            # noqa: BLE001
                # 渲染失败绝不能让站点 500：退回一句能看懂的错误，服务继续活着
                self._html = ("<!doctype html><meta charset=\"utf-8\">"
                              "<h1>页面渲染失败</h1><p>%s</p>" % R.human_size and
                              "<!doctype html><meta charset=\"utf-8\">"
                              "<h1>页面渲染失败</h1><pre>%s</pre>"
                              % str(exc).replace("<", "&lt;"))
            self._stamp = stamp
            self._built = time.time()
            return self._html, False


class Handler(BaseHTTPRequestHandler):
    server_version = "OsEasyDL/1.0"

    # ---- 路由 ----
    def do_HEAD(self):            # noqa: N802 - BaseHTTPRequestHandler 约定
        self._serve(body=False)

    def do_GET(self):             # noqa: N802
        self._serve(body=True)

    def _serve(self, body=True):
        path = self.path.split("?")[0].split("#")[0]
        if path in ("/", "/index.html"):
            return self._serve_page(body)
        if ALLOW_RE.match(path):
            return self._serve_file(path.lstrip("/"), body)
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        self._not_found(body)

    def _serve_page(self, body):
        html, hit = self.server.page_cache.get()
        data = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        # 让 nginx / 浏览器都别缓存页面：包里一有新版本就该立刻看到
        self.send_header("Cache-Control", "no-cache, must-revalidate")
        self.send_header("X-Page-Cache", "hit" if hit else "miss")
        self.end_headers()
        if body:
            self.wfile.write(data)

    def _serve_file(self, name, body):
        safe = posixpath.basename(name)
        if safe != name or name.startswith(".."):
            return self._not_found(body)
        path = os.path.join(self.server.root, safe)
        if not os.path.isfile(path):
            return self._not_found(body)
        try:
            stat = os.stat(path)
            fh = open(path, "rb")
        except OSError:
            return self._not_found(body)
        with fh:
            self.send_response(200)
            ctype = ("text/plain; charset=utf-8" if safe.endswith(".sha256")
                     else "application/zip")
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(stat.st_size))
            self.send_header("Last-Modified",
                             self.date_time_string(stat.st_mtime))
            # 带版本号的文件不会变；-latest.zip 会，所以统一短缓存
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Disposition",
                             'attachment; filename="%s"' % safe)
            self.end_headers()
            if not body:
                return
            sent = 0
            while True:
                chunk = fh.read(256 * 1024)
                if not chunk:
                    break
                self.wfile.write(chunk)
                sent += len(chunk)
        self.log_download(safe, sent)

    def _not_found(self, body):
        data = "<!doctype html><meta charset=\"utf-8\"><h1>404</h1>".encode("utf-8")
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if body:
            self.wfile.write(data)

    # ---- 日志 ----
    def client_ip(self):
        """反代过来时优先用 nginx 给的 X-Real-IP，日志里才是真实来源。"""
        real = self.headers.get("X-Real-IP")
        if real:
            return real.strip()
        return self.client_address[0] if self.client_address else "-"

    def log_download(self, name, size):
        sys.stdout.write("%s %s %s %s\n" % (
            time.strftime("%Y-%m-%d %H:%M:%S"), self.client_ip(), name,
            R.human_size(size)))
        sys.stdout.flush()

    def log_message(self, fmt, *args):
        """默认实现会给每个请求往 stderr 打一行，只保留我们的下载日志。"""
        pass


def make_server(root, template, bind="0.0.0.0", port=8092):
    """构造（未启动的）HTTP 服务器；便于测试直接拿端口。"""
    httpd = ThreadingHTTPServer((bind, int(port)), Handler)
    httpd.daemon_threads = True
    httpd.root = root
    httpd.page_cache = PageCache(root, template)
    return httpd


def main(argv=None):
    ap = argparse.ArgumentParser(description="OsEasy-ToolKit 下载站")
    ap.add_argument("--root", default=DEFAULT_ROOT, help="发布包目录（默认 dist/）")
    ap.add_argument("--template", default=DEFAULT_TEMPLATE, help="页面模板")
    ap.add_argument("--bind", default="0.0.0.0", help="监听地址")
    ap.add_argument("--port", type=int, default=8092, help="监听端口")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print("目录不存在: %s" % root, file=sys.stderr)
        return 2
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    httpd = make_server(root, args.template, args.bind, args.port)
    print("serving %s on http://%s:%d/  (Ctrl+C 结束)"
          % (root, args.bind, httpd.server_address[1]))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("bye")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
