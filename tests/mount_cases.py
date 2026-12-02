# -*- coding: utf-8 -*-
"""挂载三方案的自检：纯逻辑（命令/错误翻译）+ WebDAV 端点端到端。

WebDAV 是三个方案里唯一能在任何平台真跑的部分：它就是一个 HTTP 服务 + 假 Agent。
这里用 urllib 真发 PROPFIND/GET/PUT/MOVE/DELETE/LOCK，验证：
  * 目录列表能给出 Explorer 需要的属性（大小、目录标记）；
  * Range 请求返回 206 与正确的片段；
  * 只读模式下写入被拒（403）；
  * 路径逃逸被挡（400）；
  * Basic 认证生效（401 -> 带凭据 207）。
"""
from __future__ import annotations

import base64
import threading
import urllib.error
import urllib.request


def _fake_agent(files):
    """鸭子类型的 Agent：files = {远端路径: 内容 bytes}，目录按前缀推导。"""
    class FakeAgent(object):
        alive = True
        greeting = "HELLO test"

        def __init__(self):
            self.tree = dict(files)
            self.calls = []

        def _is_dir(self, path):
            prefix = path.rstrip(chr(92)) + chr(92)
            return any(one.startswith(prefix) for one in self.tree)

        def stat(self, path):
            if path in self.tree:
                return {"path": path, "size": len(self.tree[path]), "ticks": 0,
                        "dir": False}
            if self._is_dir(path):
                return {"path": path, "size": 0, "ticks": 0, "dir": True}
            raise IOError("not found: %s" % path)

        def ls(self, path):
            prefix = path.rstrip(chr(92)) + chr(92)
            rows = {}
            for one, data in self.tree.items():
                if not one.startswith(prefix):
                    continue
                rest = one[len(prefix):]
                if chr(92) in rest:
                    name = rest.split(chr(92))[0]
                    rows[name] = {"name": name, "size": 0, "ticks": 0, "dir": True}
                else:
                    rows[rest] = {"name": rest, "size": len(data), "ticks": 0,
                                  "dir": False}
            rows = list(rows.values())
            rows.sort(key=lambda item: (not item["dir"], item["name"].lower()))
            return rows

        def get_chunk(self, path, offset, length):
            data = self.tree.get(path, b"")
            return data[offset:offset + length]

        def put_file(self, local, remote, progress=None, cancel=None):
            with open(local, "rb") as fh:
                self.tree[remote] = fh.read()
            return len(self.tree[remote])

        def op(self, name, *paths):
            self.calls.append((name,) + paths)
            if name == "RM":
                target = paths[0]
                for one in list(self.tree):
                    if one == target or one.startswith(target.rstrip(chr(92)) + chr(92)):
                        del self.tree[one]
                return "OK"
            if name == "MKDIR":
                self.tree[paths[0] + chr(92) + ".keep"] = b""
                return "OK"
            if name == "REN":
                src, dst = paths
                if src in self.tree:
                    self.tree[dst] = self.tree.pop(src)
                return "OK"
            if name == "CP":
                src, dst = paths
                if src in self.tree:
                    self.tree[dst] = self.tree[src]
                return "OK"
            return "OK"

    return FakeAgent()


def _request(url, method="GET", headers=None, body=None, user="", password=""):
    """发一个请求，返回 (状态码, 响应头, 正文)；不跟随重定向。"""
    data = body
    req = urllib.request.Request(url, data=data, method=method)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    if user:
        token = base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
        req.add_header("Authorization", "Basic " + token)
    opener = urllib.request.build_opener(urllib.request.HTTPHandler)
    try:
        with opener.open(req, timeout=15) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers or {}), exc.read()


def test_netdrive_domain():
    """命令构造与错误翻译：纯函数，任何平台都能跑。"""
    from oseasy_toolkit.domain import netdrive as N

    bs = chr(92)
    assert N.METHOD_KEYS == ("admin_share", "smb_share", "webdav")
    for one in N.METHODS:
        assert one["label"] and one["desc"] and one["needs"], one
    # 盘符归一化
    assert N.normal_drive("z") == "Z:"
    assert N.normal_drive("Z:") == "Z:"
    assert N.normal_drive("Z:" + bs) == "Z:"
    assert N.normal_drive("A:") == ""          # A/B 不在候选里
    assert N.normal_drive("ZZ") == ""
    # 空闲盘符
    free = N.free_letters(["Z:", "Y:"])
    assert "Z:" not in free and "X:" in free, free[:3]
    # 目标机校验
    assert N.valid_host("10.13.0.5") and N.valid_host("lab-pc01")
    for bad in ("", "a" + bs + "b", "host:445", "host/C$", "10.13.0.5/C$"):
        assert not N.valid_host(bad), bad
    # UNC 与共享名
    assert N.unc_path("10.13.0.5", "C$") == bs * 2 + "10.13.0.5" + bs + "C$"
    assert N.share_name_for("10.13.0.5").endswith("_5")
    # net use 命令：口令作为独立参数（不拼 shell 字符串）
    argv, path = N.build_net_use("admin_share", "10.13.0.5", "z", "Administrator",
                                 "p&s|s^")
    assert argv[:3] == ["use", "Z:", path], argv
    assert "/user:Administrator" in argv and "p&s|s^" in argv
    assert "--persistent" not in " ".join(argv) and "/persistent:no" in argv
    # WebDAV 目标用本地 URL
    argv, note = N.build_net_use("webdav", "", "Z:", webdav_port=18080,
                                 webdav_user="u", webdav_password="p")
    assert "http://127.0.0.1:18080/" in argv and note.startswith("http://")
    # 缺端口 = 明确报错，而不是产出一条坏命令
    assert N.build_net_use("webdav", "", "Z:")[0] == []
    # 错误翻译：同一错误码在两种方案下含义不同
    assert "445" in N.explain_error("系统发生 53 错误。", "admin_share")
    assert "WebClient" in N.explain_error("系统发生 67 错误。", "webdav")
    assert "共享名不存在" in N.explain_error("系统发生 67 错误。", "admin_share")
    assert N.explain_error("") .startswith("命令没有任何输出")
    # net use 输出解析
    rows = N.parse_net_use("Z:  " + bs * 2 + "10.13.0.5" + bs + "C$  Microsoft Windows Network")
    assert rows == [{"name": "Z:", "remote": bs * 2 + "10.13.0.5" + bs + "C$",
                     "ok": True}], rows


def test_webdav_endpoint():
    """WebDAV 端点端到端：Explorer/Office 需要的方法都走一遍。"""
    from oseasy_toolkit.features.mount.webdav import DavBackend, DavServer

    root = "C:" + chr(92) + "data"
    agent = _fake_agent({
        # 不要把根目录自己也塞成文件：假 Agent 的 stat 会先命中「文件」分支，
        # 于是它被当成普通文件、Depth 1 列不出子项（真实 Agent 的 STAT 不会这样）
        root + chr(92) + "a.txt": b"hello world",
        root + chr(92) + "sub" + chr(92) + "b.bin": b"0123456789",
    })
    backend = DavBackend(agent, root=root, on_log=lambda *_a, **_k: None)
    server = DavServer(backend, user="u", password="p").start()
    base = "http://127.0.0.1:%d" % server.port
    try:
        # ① 未带凭据：401 且带 WWW-Authenticate（否则 Explorer 不会弹/不会重试）
        code, headers, _body = _request(base + "/", "PROPFIND",
                                        {"Depth": "0"})
        assert code == 401, code
        assert "Basic" in (headers.get("WWW-Authenticate") or ""), headers

        # ② OPTIONS 声明 DAV 能力
        code, headers, _ = _request(base + "/", "OPTIONS", user="u", password="p")
        assert code == 200 and "1" in headers.get("DAV", ""), headers
        assert "PROPFIND" in headers.get("Allow", "")

        # ③ PROPFIND Depth 1：要有大小、目录标记、href
        body = ('<?xml version="1.0"?><D:propfind xmlns:D="DAV:"><D:prop>'
                '<D:getcontentlength/></D:prop></D:propfind>').encode()
        code, headers, data = _request(base + "/", "PROPFIND", {"Depth": "1"},
                                       body, "u", "p")
        assert code == 207, code
        text = data.decode("utf-8")
        assert "<D:multistatus" in text and "a.txt" in text, text[:200]
        assert "<D:getcontentlength>11</D:getcontentlength>" in text, text[:400]
        assert "<D:collection/>" in text, "目录标记缺失，Explorer 会显示成文件"
        assert "Win32FileAttributes" in text

        # ④ GET 全文 + Range
        code, headers, data = _request(base + "/a.txt", user="u", password="p")
        assert code == 200 and data == b"hello world", (code, data)
        code, headers, data = _request(base + "/a.txt", headers={"Range": "bytes=6-10"},
                                       user="u", password="p")
        assert code == 206 and data == b"world", (code, data)
        assert headers.get("Content-Range", "").startswith("bytes 6-10/11")

        # ⑤ PUT 写回（走 agent.put_file）
        code, headers, _ = _request(base + "/new.txt", "PUT", body=b"abc",
                                    user="u", password="p")
        assert code == 204, code
        assert agent.tree.get(root + chr(92) + "new.txt") == b"abc"

        # ⑥ MKCOL / MOVE / COPY / DELETE
        assert _request(base + "/dir1", "MKCOL", user="u", password="p")[0] == 201
        assert _request(base + "/a.txt", "COPY",
                        {"Destination": base + "/a-copy.txt"}, user="u",
                        password="p")[0] == 201
        assert agent.tree.get(root + chr(92) + "a-copy.txt") == b"hello world"
        assert _request(base + "/a-copy.txt", "MOVE",
                        {"Destination": base + "/a-moved.txt"}, user="u",
                        password="p")[0] == 201
        assert _request(base + "/a-moved.txt", "DELETE", user="u",
                        password="p")[0] == 204

        # ⑦ LOCK/UNLOCK：Office 保存前会 LOCK，必须给出 token
        code, headers, data = _request(base + "/a.txt", "LOCK", body=b"",
                                       user="u", password="p")
        assert code == 200 and "Lock-Token" in headers, headers
        assert "locktoken" in data.decode("utf-8")
        assert _request(base + "/a.txt", "UNLOCK", body=b"", user="u",
                        password="p")[0] == 204

        # ⑧ 路径逃逸被挡
        code, _h, _d = _request(base + "/../etc/passwd", user="u", password="p")
        assert code in (400, 404), code

        # ⑨ 只读模式：写入 403，读取照常
        ro_backend = DavBackend(agent, root=root, read_only=True,
                                on_log=lambda *_a, **_k: None)
        ro = DavServer(ro_backend, user="u", password="p").start()
        try:
            ro_base = "http://127.0.0.1:%d" % ro.port
            assert _request(ro_base + "/x.txt", "PUT", body=b"x", user="u",
                            password="p")[0] == 403
            assert _request(ro_base + "/a.txt", user="u", password="p")[0] == 200
            assert _request(ro_base + "/a.txt", "DELETE", user="u",
                            password="p")[0] == 403
        finally:
            ro.stop()
    finally:
        server.stop()


def test_mount_service_probe():
    """三方案体检：缺 Agent / 缺 WebClient 都要说清楚，而不是到挂载时才失败。"""
    from oseasy_toolkit.features.mount.service import MountService

    service = MountService(agent=None, on_log=lambda *_a, **_k: None)
    # 方案 1 只要求目标合法
    result = service.probe("admin_share", "10.13.0.5")
    assert result["ok"], result
    assert not service.probe("admin_share", "")["ok"]
    # 方案 2/3 依赖 Agent
    for key in ("smb_share", "webdav"):
        blocked = service.probe(key, "10.13.0.5")
        assert not blocked["ok"], key
        assert any("Agent" in one for one in blocked["problems"]), blocked
    # 非 Windows 上 WebDAV 还要报客户端不可用
    if not __import__("sys").platform == "win32":
        assert any("WebClient" in one for one in blocked["problems"]), blocked
    # 未知方案
    assert not service.probe("nope")["ok"]
    # 卸载空会话不报错（退出流程会调）
    assert service.unmount()[0] is True

