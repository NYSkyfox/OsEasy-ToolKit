# -*- coding: utf-8 -*-
"""方案 3：把 Agent 通道包装成一个本机 WebDAV 端点，供 Windows 映射网络驱动器。

为什么值得做：SMB 方案要么依赖 445 与口令（方案 1），要么在被控机留共享（方案 2）。
WebDAV 方案让「被控机完全不动」——请求全部经已有的反连 TCP 通道转发，代价是吞吐。

实现边界（都是刻意的）：
  * 只做 Explorer / Office 实际会用到的方法：OPTIONS、PROPFIND、GET、HEAD、PUT、
    DELETE、MKCOL、MOVE、COPY、LOCK、UNLOCK、PROPPATCH；
  * PROPFIND 返回 Win32FileAttributes 与 getcontentlength，否则 Explorer 显示不出
    大小与「文件夹」图标；
  * LOCK/UNLOCK 是**假实现**（发一个固定 token，不真的加锁）：Explorer 需要它才肯
    允许写，Office 保存时会先 LOCK。真锁会让「两个窗口同时打开」变成一堆 423；
  * 后端只依赖鸭子类型的 Agent（ls/stat/get_chunk/put_file/op），便于用假对象测试。
"""
from __future__ import annotations

import base64
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape

#: Office/Explorer 会写/读的属性，原样回显即可（本实现不存属性）
DAV_NS = "DAV:"
LOCK_TOKEN = "opaquelocktoken:oseasy-" + "%d" % int(time.time())

#: Windows 文件属性位：FILE_ATTRIBUTE_DIRECTORY=0x10，NORMAL=0x80
ATTR_DIR = 16
ATTR_NORMAL = 128


def _modified(ticks):
    """FILETIME(100ns) -> HTTP 日期（RFC 1123）。取不到就用当前时间。"""
    try:
        seconds = int(ticks) / 10000000.0 - 11644473600
        if seconds <= 0:
            seconds = time.time()
    except (TypeError, ValueError):
        seconds = time.time()
    return time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime(seconds))


class DavBackend(object):
    """把 Agent 的能力收敛成 WebDAV 需要的最小接口。

    Agent 的方法都在 features/agent/client.py；这里只做「路径归一 + 目录判断」这类
    胶水，避免 HTTPHandler 里散落远程调用细节。
    """

    def __init__(self, agent, root="", read_only=False, on_log=None):
        self.agent = agent
        self.root = root or ""
        self.read_only = bool(read_only)
        self.on_log = on_log or (lambda text, tag="info": None)

    # ---- 路径 ----
    def path_of(self, url_path):
        """URL 路径 -> 远端路径。'/' 映射到 root；拒绝 .. 逃逸。"""
        rel = urllib.parse.unquote(url_path.split("?")[0])
        parts = [one for one in rel.replace(chr(92), "/").split("/") if one]
        if any(one in (".", "..") for one in parts):
            raise ValueError("非法路径")
        base = (self.root or "").rstrip(chr(92))
        if not parts:
            return base or chr(92)
        joined = base + chr(92) + chr(92).join(parts) if base else chr(92).join(parts)
        return joined

    def rel_url(self, remote, prefix=""):
        """远端路径 -> URL 路径（PROPFIND 里要给 href，带挂载前缀）。"""
        base = (self.root or "").rstrip(chr(92))
        path = remote or ""
        if base and path.lower().startswith(base.lower()):
            path = path[len(base):]
        pieces = [one for one in path.replace(chr(92), "/").split("/") if one]
        return (prefix or "") + "/" + "/".join(
            p for p in (urllib.parse.quote(x) for x in pieces))

    # ---- 读 ----
    def stat(self, remote):
        return self.agent.stat(remote)

    def listdir(self, remote):
        return self.agent.ls(remote)

    def read_range(self, remote, offset, length):
        return self.agent.get_chunk(remote, offset, length)

    # ---- 写 ----
    def put(self, local_path, remote, progress=None):
        return self.agent.put_file(local_path, remote, progress=progress)

    def remove(self, remote):
        return self.agent.op("RM", remote)

    def mkdir(self, remote):
        return self.agent.op("MKDIR", remote)

    def move(self, src, dst):
        return self.agent.op("REN", src, dst)

    def copy(self, src, dst):
        return self.agent.op("CP", src, dst)


class DavHandler(BaseHTTPRequestHandler):
    """WebDAV 方法分发。所有远程调用都由 backend 完成。"""
    server_version = "OsEasyDav/1.0"
    protocol_version = "HTTP/1.1"

    # ---- 工具 ----
    @property
    def backend(self):
        return self.server.backend

    def log_message(self, fmt, *args):
        pass

    def _path(self):
        """请求路径去掉挂载前缀。

        为什么要有前缀：Windows 的 WebDAV 重定向器**不肯映射服务器根**
        （net use Z: http://host:port/ 会回 67「找不到网络名」），必须给一个子目录。
        所以我们把整棵树同时挂在 /dav/ 下：映射子目录、协议仍照旧。
        """
        prefix = getattr(self.server, "url_prefix", "") or ""
        raw = (self.path or "/").split("?")[0]
        if prefix and raw.lower().startswith(prefix.lower()):
            raw = raw[len(prefix):] or "/"
        return raw or "/"

    def _auth_ok(self):
        user = self.server.dav_user
        password = self.server.dav_password
        if not user:
            return True
        head = self.headers.get("Authorization", "")
        if not head.lower().startswith("basic "):
            return False
        try:
            raw = base64.b64decode(head.split(None, 1)[1]).decode("utf-8", "replace")
        except Exception:        # noqa: BLE001
            return False
        return raw == "%s:%s" % (user, password)

    def _deny(self, code=401):
        self.send_response(code)
        if code == 401:
            self.send_header("WWW-Authenticate", 'Basic realm="OsEasyDav"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def _send_xml(self, code, text):
        data = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", 'text/xml; charset="utf-8"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ---- OPTIONS ----
    def do_OPTIONS(self):        # noqa: N802
        self.send_response(200)
        self.send_header("DAV", "1,2")
        self.send_header("MS-Author-Via", "DAV")
        self.send_header("Allow", "OPTIONS, GET, HEAD, PUT, DELETE, PROPFIND, "
                                  "PROPPATCH, MKCOL, MOVE, COPY, LOCK, UNLOCK")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---- PROPFIND ----
    def do_PROPFIND(self):       # noqa: N802
        if not self._auth_ok():
            return self._deny()
        depth = (self.headers.get("Depth") or "1").strip().lower()
        body = self._read_body()       # 请求体里可能有 <prop> 列表，本实现对全量属性回 200
        try:
            remote = self.backend.path_of(self._path())
        except ValueError:
            return self._deny(400)
        try:
            info = self.backend.stat(remote)
        except Exception:            # noqa: BLE001 - 远端不存在/无权限
            return self._deny(404)
        entries = [info]
        if info.get("dir") and depth != "0":
            try:
                for entry in self.backend.listdir(remote):
                    base = remote.rstrip(chr(92))
                    entries.append({
                        "path": base + chr(92) + entry["name"],
                        "size": entry["size"], "ticks": entry["ticks"],
                        "dir": entry["dir"],
                    })
            except Exception:        # noqa: BLE001 - 目录读不到就只回自己
                pass
        self._send_xml(207, self._multistatus(entries, body))

    def _multistatus(self, entries, request_body=b""):
        props = b"" if not request_body else request_body
        names = []
        for tag in ("getcontentlength", "getlastmodified", "getcontenttype",
                    "resourcetype", "displayname", "getetag", "creationdate",
                    "Win32FileAttributes", "supportedlock", "lockdiscovery"):
            names.append(tag)
        out = ['<?xml version="1.0" encoding="utf-8"?>',
               '<D:multistatus xmlns:D="DAV:">']
        for entry in entries:
            href = self.backend.rel_url(entry.get("path") or "", getattr(self.server, "url_prefix", "") or "")
            size = int(entry.get("size") or 0)
            is_dir = bool(entry.get("dir"))
            shown = href.rstrip("/")
            if is_dir:
                shown += "/"
            out.append("  <D:response>")
            out.append("    <D:href>%s</D:href>" % escape(shown or "/"))
            out.append("    <D:propstat><D:prop>")
            for name in names:
                if name == "getcontentlength":
                    out.append("      <D:getcontentlength>%d</D:getcontentlength>" % size)
                elif name == "getlastmodified":
                    out.append("      <D:getlastmodified>%s</D:getlastmodified>"
                               % _modified(entry.get("ticks")))
                elif name == "creationdate":
                    out.append("      <D:creationdate>%s</D:creationdate>"
                               % time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                               time.gmtime(time.time())))
                elif name == "getcontenttype":
                    out.append("      <D:getcontenttype>%s</D:getcontenttype>"
                               % ("httpd/unix-directory" if is_dir
                                  else "application/octet-stream"))
                elif name == "resourcetype":
                    out.append("      <D:resourcetype>%s</D:resourcetype>"
                               % ("<D:collection/>" if is_dir else ""))
                elif name == "displayname":
                    tail = (entry.get("path") or "").replace("/", chr(92)).split(chr(92))
                    out.append("      <D:displayname>%s</D:displayname>"
                               % escape(tail[-1] if tail else "/"))
                elif name == "getetag":
                    out.append('      <D:getetag>"%d-%d"</D:getetag>'
                               % (size, int(entry.get("ticks") or 0)))
                elif name == "Win32FileAttributes":
                    out.append("      <D:Win32FileAttributes>%08X</D:Win32FileAttributes>"
                               % (ATTR_DIR if is_dir else ATTR_NORMAL))
                elif name == "supportedlock":
                    out.append("      <D:supportedlock><D:lockentry>"
                               "<D:lockscope><D:exclusive/></D:lockscope>"
                               "<D:locktype><D:write/></D:locktype>"
                               "</D:lockentry></D:supportedlock>")
                elif name == "lockdiscovery":
                    out.append("      <D:lockdiscovery/>")
            out.append("    </D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat>")
            out.append("  </D:response>")
        out.append("</D:multistatus>")
        return "\n".join(out)

    # ---- GET / HEAD ----
    def do_HEAD(self):           # noqa: N802
        return self._get(head_only=True)

    def do_GET(self):            # noqa: N802
        return self._get(head_only=False)

    def _get(self, head_only):
        if not self._auth_ok():
            return self._deny()
        try:
            remote = self.backend.path_of(self._path())
            info = self.backend.stat(remote)
        except ValueError:
            return self._deny(400)
        except Exception:            # noqa: BLE001
            return self._deny(404)
        if info.get("dir"):
            return self._send_xml(200, self._multistatus([info]))   # 目录给个列表
        size = int(info.get("size") or 0)
        start, end = 0, max(size - 1, 0)
        code = 200
        rng = self.headers.get("Range") or ""
        if rng.startswith("bytes="):
            one = rng[6:].split(",")[0].strip()
            try:
                if one.startswith("-"):
                    start = max(0, size - int(one[1:]))
                elif "-" in one:
                    left, right = one.split("-", 1)
                    start = int(left or 0)
                    if right:
                        end = min(int(right), size - 1)
                code = 206
            except ValueError:
                start, end, code = 0, max(size - 1, 0), 200
        length = max(0, end - start + 1)
        self.send_response(code)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("ETag", '"%d-%d"' % (size, int(info.get("ticks") or 0)))
        self.send_header("Last-Modified", _modified(info.get("ticks")))
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if head_only or length <= 0:
            return
        offset, remaining = start, length
        while remaining > 0:
            want = min(262144, remaining)
            chunk = self.backend.read_range(remote, offset, want)
            if not chunk:
                break
            self.wfile.write(chunk)
            offset += len(chunk)
            remaining -= len(chunk)

    # ---- PUT ----
    def do_PUT(self):            # noqa: N802
        if not self._auth_ok():
            return self._deny()
        if self.backend.read_only:
            return self._deny(403)
        data = self._read_body()
        try:
            remote = self.backend.path_of(self._path())
        except ValueError:
            return self._deny(400)
        import os
        import tempfile
        handle, temp = tempfile.mkstemp(prefix="oseasy_dav_")
        try:
            with os.fdopen(handle, "wb") as fh:
                fh.write(data)
            self.backend.put(temp, remote)
        except Exception as exc:     # noqa: BLE001
            try:
                os.unlink(temp)
            except OSError:
                pass
            self.backend.on_log("PUT 失败 %s：%s" % (remote, exc), "err")
            return self._deny(500)
        try:
            os.unlink(temp)
        except OSError:
            pass
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---- DELETE / MKCOL / MOVE / COPY ----
    def do_DELETE(self):         # noqa: N802
        if not self._auth_ok():
            return self._deny()
        if self.backend.read_only:
            return self._deny(403)
        try:
            remote = self.backend.path_of(self._path())
            self.backend.remove(remote)
        except Exception as exc:     # noqa: BLE001
            self.backend.on_log("DELETE 失败 %s：%s" % (self._path(), exc), "err")
            return self._deny(409)
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_MKCOL(self):          # noqa: N802
        if not self._auth_ok():
            return self._deny()
        if self.backend.read_only:
            return self._deny(403)
        try:
            remote = self.backend.path_of(self._path())
            self.backend.mkdir(remote)
        except Exception as exc:     # noqa: BLE001
            self.backend.on_log("MKCOL 失败 %s：%s" % (self._path(), exc), "err")
            return self._deny(409)
        self.send_response(201)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _destination(self):
        raw = self.headers.get("Destination") or ""
        if not raw:
            return ""
        parsed = urllib.parse.urlparse(raw)
        path = parsed.path or raw
        prefix = getattr(self.server, "url_prefix", "") or ""
        if prefix and path.lower().startswith(prefix.lower()):
            path = path[len(prefix):] or "/"
        return self.backend.path_of(path)

    def do_MOVE(self):           # noqa: N802
        return self._transfer("REN")

    def do_COPY(self):           # noqa: N802
        return self._transfer("CP")

    def _transfer(self, op):
        if not self._auth_ok():
            return self._deny()
        if self.backend.read_only:
            return self._deny(403)
        try:
            src = self.backend.path_of(self._path())
            dst = self._destination()
            if not dst:
                return self._deny(400)
            if getattr(self.backend.agent, "alive", True) is False:
                return self._deny(503)
            if op == "REN":
                self.backend.move(src, dst)
            else:
                self.backend.copy(src, dst)
        except Exception as exc:     # noqa: BLE001
            self.backend.on_log("%s 失败 %s：%s" % (op, self._path(), exc), "err")
            return self._deny(409)
        self.send_response(201)
        self.send_header("Content-Length", "0")
        self.end_headers()

    # ---- LOCK / UNLOCK / PROPPATCH ----
    def do_LOCK(self):           # noqa: N802
        if not self._auth_ok():
            return self._deny()
        self._read_body()
        body = ('<?xml version="1.0" encoding="utf-8"?>'
                '<D:prop xmlns:D="DAV:"><D:lockdiscovery><D:activelock>'
                '<D:locktype><D:write/></D:locktype>'
                '<D:lockscope><D:exclusive/></D:lockscope>'
                '<D:depth>infinity</D:depth>'
                '<D:timeout>Second-3600</D:timeout>'
                '<D:locktoken><D:href>%s</D:href></D:locktoken>'
                '</D:activelock></D:lockdiscovery></D:prop>' % LOCK_TOKEN)
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", 'text/xml; charset="utf-8"')
        self.send_header("Lock-Token", "<%s>" % LOCK_TOKEN)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_UNLOCK(self):         # noqa: N802
        if not self._auth_ok():
            return self._deny()
        self._read_body()
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_PROPPATCH(self):      # noqa: N802
        if not self._auth_ok():
            return self._deny()
        self._read_body()
        try:
            info = self.backend.stat(self.backend.path_of(self.path))
        except Exception:            # noqa: BLE001
            return self._deny(404)
        self._send_xml(207, self._multistatus([info]))


class DavServer(object):
    """把 DavServer 起在 127.0.0.1 的随机端口上；卸载时 stop()。"""

    def __init__(self, backend, bind="127.0.0.1", port=0, user="", password="",
                 url_prefix="/dav"):
        self.httpd = ThreadingHTTPServer((bind, int(port)), DavHandler)
        self.httpd.daemon_threads = True
        self.httpd.backend = backend
        self.httpd.dav_user = user
        self.httpd.dav_password = password
        #: 挂载前缀：Windows 只肯映射子目录（根路径回 67），默认 /dav
        self.url_prefix = (url_prefix or "").rstrip("/")
        self.httpd.url_prefix = self.url_prefix
        self.thread = None

    @property
    def url(self):
        """给 net use 用的完整 URL（带前缀、带结尾斜杠）。"""
        return "http://127.0.0.1:%d%s/" % (self.port, self.url_prefix or "")

    @property
    def port(self):
        return self.httpd.server_address[1]

    def start(self):
        self.thread = threading.Thread(
            target=lambda: self.httpd.serve_forever(poll_interval=0.05),
            name="oseasy-dav", daemon=True)
        self.thread.start()
        return self

    def stop(self):
        try:
            self.httpd.shutdown()
        except Exception:            # noqa: BLE001
            pass
        try:
            self.httpd.server_close()
        except Exception:            # noqa: BLE001
            pass


__all__ = ["DavBackend", "DavHandler", "DavServer", "LOCK_TOKEN", "ATTR_DIR",
           "ATTR_NORMAL", "_modified"]

