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
    # 目标盘：C: 到 Z:，空值默认 C:，非法拒绝
    assert N.DEFAULT_TARGET_DRIVE == "C:"
    assert N.TARGET_DRIVE_LETTERS[0] == "C" and N.TARGET_DRIVE_LETTERS[-1] == "Z"
    assert N.normal_target_drive("") == "C:"
    assert N.normal_target_drive("d") == "D:"
    assert N.normal_target_drive("D:" + bs) == "D:"
    assert N.normal_target_drive("A:") == ""
    assert N.normal_target_drive("C$") == ""
    assert N.drive_root("D:") == "D:" + bs
    assert N.drive_root("") == "C:" + bs
    assert N.admin_share_name("C:") == "C$"
    assert N.admin_share_name("d") == "D$"
    assert N.admin_share_name("A:") == ""
    # 远端根：默认随目标盘变，用户子目录保留，完整路径原样
    assert N.remote_root("C:", "") == "C:" + bs
    assert N.remote_root("D:", "") == "D:" + bs
    assert N.remote_root("D:", "data") == "D:" + bs + "data"
    assert N.remote_root("D:", "data" + bs + "sub") == \
        "D:" + bs + "data" + bs + "sub"
    assert N.remote_root("D:", "E:" + bs + "data") == "E:" + bs + "data"
    assert N.remote_root("A:", "data") == ""
    # 切换目标盘时改写输入框：保留子目录，不替用户改其它盘
    assert N.retarget_share_path("C:" + bs, "C:", "D:") == "D:" + bs
    assert N.retarget_share_path("C:" + bs + "data", "C:", "D:") == \
        "D:" + bs + "data"
    assert N.retarget_share_path("data", "C:", "D:") == "data"
    assert N.retarget_share_path("E:" + bs + "data", "C:", "D:") == \
        "E:" + bs + "data"
    assert N.retarget_share_path("", "C:", "D:") == "D:" + bs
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
    # 管理员共享按目标盘取 D$，默认仍是 C$（老调用兼容）
    argv_d, path_d = N.build_net_use("admin_share", "10.13.0.5", "Z:",
                                     target_drive="D:")
    assert path_d == bs * 2 + "10.13.0.5" + bs + "D$", path_d
    assert argv_d[:3] == ["use", "Z:", path_d], argv_d
    assert path == bs * 2 + "10.13.0.5" + bs + "C$", path
    assert N.build_net_use("admin_share", "10.13.0.5", "Z:",
                           target_drive="A:")[0] == []
    # smb_share 建共享路径随目标盘：D:\ 与 D:\data；默认仍是 C:\
    assert N.build_smb_share_create("tmp", target_drive="D:") == \
        "net share tmp=D:" + bs + " /grant:everyone,FULL"
    assert N.build_smb_share_create("tmp", "data", target_drive="D:") == \
        "net share tmp=D:" + bs + "data /grant:everyone,FULL"
    assert N.build_smb_share_create("tmp") == \
        "net share tmp=C:" + bs + " /grant:everyone,FULL"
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
    # 错误翻译：必须带原文（只回人话的话用户复述不出「原话是什么」）
    verdict = N.classify("系统发生 1219 错误。", "admin_share")
    assert verdict["retry"] is True and verdict["code"] == "1219", verdict
    assert "原文" in N.render(verdict) and "1219" in N.render(verdict)
    assert N.classify("系统发生 53 错误。")["retry"] is False
    # 命令构造：口令在前、/user: 在后（官方语法）
    argv2, _p = N.build_net_use("admin_share", "10.13.0.5", "Z:", "Administrator", "pw")
    assert argv2.index("pw") < argv2.index("/user:Administrator"), argv2
    # 断开会话 / 只建会话的命令
    assert N.build_session_delete("10.13.0.5") == [
        "use", bs * 2 + "10.13.0.5" + bs + "IPC$", "/delete", "/y"]
    probe_argv, _u = N.build_share_probe("10.13.0.5", "IPC$", "u", "p")
    assert probe_argv == ["use", bs * 2 + "10.13.0.5" + bs + "IPC$", "p", "/user:u"]

    # net use 输出解析：真实输出带状态列，行首不是盘符
    real = ("状态       本地        远程                      网络" + chr(10) +
            "OK                     " + bs * 2 + "10.13.0.5" + bs + "IPC$" + chr(10) +
            "OK           Z:        " + bs * 2 + "10.13.0.5" + bs + "C$  Microsoft Windows Network" + chr(10) +
            "不可用       Y:        " + bs * 2 + "10.13.0.9" + bs + "C$  Microsoft Windows Network")
    rows = N.parse_net_use(real)
    assert [one["name"] for one in rows] == ["Z:", "Y:"], rows
    assert rows[0]["ok"] is True and rows[1]["ok"] is False, rows
    assert rows[0]["remote"] == bs * 2 + "10.13.0.5" + bs + "C$"
    # 无盘符的 IPC$ 会话只有 parse_sessions 看得见（1219 的元凶就在这）
    assert N.parse_sessions(real) == [
        bs * 2 + "10.13.0.5" + bs + "IPC$", bs * 2 + "10.13.0.5" + bs + "C$",
        bs * 2 + "10.13.0.9" + bs + "C$"], N.parse_sessions(real)
    assert N.parse_sessions(real, "10.13.0.5") == [
        bs * 2 + "10.13.0.5" + bs + "IPC$", bs * 2 + "10.13.0.5" + bs + "C$"]

    # CLI：--target-drive 默认 C:，显式 D: 透传到 MountService.mount
    from oseasy_toolkit.app.cli.parser import build_parser
    parser = build_parser()
    default_args = parser.parse_args(["mount", "--target", "10.13.0.5"])
    assert default_args.target_drive == "C:"
    d_args = parser.parse_args(["mount", "--target", "10.13.0.5",
                                "--target-drive", "D:", "--json"])
    assert d_args.target_drive == "D:"
    import contextlib
    import io
    import oseasy_toolkit.app.cli.mount as CLI_MOUNT
    calls = []

    class _FakeMountService(object):
        def __init__(self, *a, **k):
            pass

        def mount(self, method, target, drive, **kw):
            calls.append((method, target, drive, kw))
            return True, "已挂载"

        def unmount(self):
            return True, "已卸载"

    original_service = CLI_MOUNT.MountService
    CLI_MOUNT.MountService = _FakeMountService
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = CLI_MOUNT.cmd_mount(d_args)
        assert rc == 0 and calls and calls[-1][3].get("target_drive") == "D:", calls
        assert '"target_drive": "D:"' in buf.getvalue(), buf.getvalue()
        calls.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            rc = CLI_MOUNT.cmd_mount(default_args)
        assert rc == 0 and calls[-1][3].get("target_drive") == "C:", calls
    finally:
        CLI_MOUNT.MountService = original_service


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


def test_mount_service_webdav():
    """端点自检 + 诊断：把「根路径读不到」与「WebClient 策略太严」分开。

    这是三种方案全失败那次的直接教训：net use 对 WebDAV 只会回一个 67，而 67 至少
    有三个完全不同的原因（服务没起/策略太严/根路径不可读）。挂载前自己先问一次端点，
    就能在日志里指出到底是哪一个。
    """
    from oseasy_toolkit.features.mount.service import MountService
    from oseasy_toolkit.features.mount.webdav import DavBackend, DavServer

    root = "C:" + chr(92) + "data"
    agent = _fake_agent({root + chr(92) + "a.txt": b"hi"})
    backend = DavBackend(agent, root=root, on_log=lambda *_a, **_k: None)
    server = DavServer(backend, user="u", password="p").start()
    try:
        ok, note = MountService._dav_selftest(server.port, "u", "p", root)
        assert ok, note
        assert "通过" in note and root in note, note
        # 口令不对：401（不是 207），也要能分辨
        wrong_ok, wrong = MountService._dav_selftest(server.port, "u", "zzz", root)
        assert not wrong_ok and "401" in wrong, wrong
    finally:
        server.stop()

    # 根目录不存在：端点答 404，自检必须说「根目录读不到」，不许甩给 WebClient
    doomed = "D:" + chr(92) + "nope"
    bad = DavServer(DavBackend(agent, root=doomed,
                               on_log=lambda *_a, **_k: None),
                    user="u", password="p").start()
    try:
        bad_ok, bad_note = MountService._dav_selftest(bad.port, "u", "p", doomed)
        assert not bad_ok and "404" in bad_note and "根目录" in bad_note, bad_note
    finally:
        bad.stop()

    # 诊断：只报当场测得到的事实，任何平台都不抛
    service = MountService(agent=agent, on_log=lambda *_a, **_k: None)
    rows = service.diagnose("127.0.0.1", "webdav")
    labels = [one[0] for one in rows]
    assert "本机平台" in labels and "管理员权限" in labels, labels
    assert any("Agent" in one for one in labels), labels
    assert all(len(one) == 3 for one in rows), rows
    # 没有 Agent 时，方案 2/3 的那一行必须是异常（而不是假装正常）
    no_agent = MountService(agent=None, on_log=lambda *_a, **_k: None)
    row = [one for one in no_agent.diagnose("", "webdav") if one[0] == "Agent"]
    assert row and row[0][2] is False, row
    assert no_agent.diagnose("", "")[0][1] == __import__("sys").platform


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
    # 目标盘不合法在体检里就报出来；WebDAV 默认根提示随目标盘
    bad_drive = service.probe("admin_share", "10.13.0.5", "A:")
    assert not bad_drive["ok"] and any(
        "目标盘" in one for one in bad_drive["problems"]), bad_drive
    notes = service.probe("webdav", "10.13.0.5", "D:")["notes"]
    assert any("D:" + chr(92) in one for one in notes), notes
    # 卸载空会话不报错（退出流程会调）
    assert service.unmount()[0] is True

    # 目标盘贯通：admin_share 用 D$（默认仍 C$），smb_share 默认根随目标盘变
    from oseasy_toolkit.domain import netdrive as N
    from oseasy_toolkit.features.mount import service as SERVICE
    saved = (SERVICE.netuse.mount, SERVICE.netuse.create_share,
             SERVICE.netuse.delete_share, SERVICE.netuse.used_letters,
             SERVICE.netuse.unmount)
    mounts, shares = [], []
    try:
        SERVICE.netuse.used_letters = lambda: []
        SERVICE.netuse.unmount = lambda drive: (True, "已卸载")
        SERVICE.netuse.mount = lambda *a, **k: (
            mounts.append((a, k)), (True, "已挂载"))[1]
        SERVICE.netuse.create_share = lambda agent, share, path, **k: (
            shares.append((share, path)), (True, "已创建"))[1]
        SERVICE.netuse.delete_share = lambda agent, share: (True, "已删除")
        svc = SERVICE.MountService(agent=None, on_log=lambda *a, **k: None)
        ok, note = svc.mount("admin_share", "10.13.0.5", "Z:", target_drive="D:")
        assert ok and "D$" in svc.session.uri and "D$" in note, (ok, note)
        assert mounts[-1][1].get("share") == "D$", mounts[-1]
        assert mounts[-1][1].get("target_drive") == "D:", mounts[-1]
        # 老调用不传 target_drive：仍是 C$
        ok, note = svc.mount("admin_share", "10.13.0.5", "Y:")
        assert ok and svc.session.uri.endswith(N.BS + "C$"), (ok, note)
        assert mounts[-1][1].get("share") == "C$", mounts[-1]
        # 非法目标盘明确拒绝，不产生挂载调用
        before = len(mounts)
        ok, note = svc.mount("admin_share", "10.13.0.5", "X:", target_drive="A:")
        assert not ok and "目标盘" in note and len(mounts) == before, (ok, note)
        # smb_share：目标盘 D: 默认共享根 D:\；手输子目录保留
        ok, note = svc.mount("smb_share", "10.13.0.5", "W:", target_drive="D:")
        assert ok and shares[-1][1] == "D:" + N.BS, (ok, note, shares[-1])
        ok, note = svc.mount("smb_share", "10.13.0.5", "V:",
                             target_drive="D:", share_path="data")
        assert ok and shares[-1][1] == "D:" + N.BS + "data", (ok, shares[-1])
        ok, note = svc.mount("smb_share", "10.13.0.5", "U:")
        assert ok and shares[-1][1] == "C:" + N.BS, (ok, shares[-1])
        svc.unmount(silent=True)
    finally:
        (SERVICE.netuse.mount, SERVICE.netuse.create_share,
         SERVICE.netuse.delete_share, SERVICE.netuse.used_letters,
         SERVICE.netuse.unmount) = saved



class _FakeAgent(object):
    """只实现 exec_cmd 的鸭子对象：1327 策略是经 Agent 执行的。"""

    alive = True
    greeting = "HELLO test"

    def __init__(self, output="", raise_exc=None):
        self.output = output
        self.raise_exc = raise_exc
        self.commands = []

    def exec_cmd(self, cmd):
        self.commands.append(cmd)
        if self.raise_exc is not None:
            raise self.raise_exc
        return self.output


def test_mount_webclient_and_policy():
    """真机三连的回归：BasicAuthLevel 解析、ready() 三元组、1327 策略命令。

    实机日志原文：
      * BasicAuthLevel：None（需要 >= 2）  —— reg query 打的是 0x2，旧解析只认十进制
      * 挂载失败：too many values to unpack (expected 2) —— 把 ready() 的三元组当二元组解
      * 挂载失败：发生系统错误 1327 …… 空口令不许网络登录
    """
    from oseasy_toolkit.domain import netdrive as N
    from oseasy_toolkit.features.mount import service as SERVICE
    from oseasy_toolkit.platform.win import netuse, webclient

    # ① 注册表行的两种写法都要认（真机是 0x2）
    assert webclient.parse_dword("    BasicAuthLevel    REG_DWORD    0x2") == 2
    assert webclient.parse_dword("    BasicAuthLevel    REG_DWORD    0x0") == 0
    assert webclient.parse_dword("    BasicAuthLevel    REG_DWORD    1") == 1
    assert webclient.parse_dword("") is None
    assert webclient.parse_dword("BasicAuthLevel REG_SZ abc") is None

    # basic_auth_level 走 _run：用假输出验证整条链，而不是只测解析
    original_run = webclient._run
    webclient._run = lambda args, timeout=25: (
        True, "HKEY_LOCAL_MACHINE" + chr(92) + "x" + chr(10) +
        "    BasicAuthLevel    REG_DWORD    0x2" + chr(10))
    try:
        assert webclient.basic_auth_level() == 2
    finally:
        webclient._run = original_run

    # 读不到时 ready() 必须当「未就绪」，不能当成没问题。
    # 平台与两个探测都打桩，测试才与宿主机无关（Linux 上也走 win32 分支）。
    class _SysStub(object):
        platform = "win32"

    saved = (webclient.sys, webclient.basic_auth_level, webclient.service_state)
    try:
        webclient.sys = _SysStub()
        webclient.basic_auth_level = lambda: None
        webclient.service_state = lambda: "running"
        ok, note, todo = webclient.ready()
        assert not ok and "basic_auth" in todo, (ok, note, todo)
        assert "读不到" in note, note
        webclient.basic_auth_level = lambda: 2
        assert webclient.ready()[0] is True
    finally:
        (webclient.sys, webclient.basic_auth_level,
         webclient.service_state) = saved

    # ② ready() 是三元组：闸门必须收敛成两个值（上一版就在这炸的）
    original_ready = SERVICE.webclient.ready
    SERVICE.webclient.ready = lambda: (True, "就绪", "")
    try:
        assert SERVICE.MountService._webclient_gate() == (True, "就绪")
    finally:
        SERVICE.webclient.ready = original_ready

    # ③ 1327 的开关：AllowBlank=0 / 恢复=1，且命令带 Lsa 键
    allow = N.build_blank_password_policy(True)
    deny = N.build_blank_password_policy(False)
    assert "LimitBlankPasswordUse" in allow and "/d 0" in allow, allow
    assert "/d 1" in deny, deny
    assert "Lsa" in allow, allow

    # ④ 经 Agent 执行：成功/被拒/异常三条分支
    good = _FakeAgent("命令成功完成。")
    ok, note = netuse.fix_blank_password(good)
    assert ok and "LimitBlankPasswordUse=0" in note, (ok, note)
    assert good.commands and "LimitBlankPasswordUse" in good.commands[0]

    denied = _FakeAgent("拒绝访问。")
    ok, note = netuse.fix_blank_password(denied)
    assert not ok and "拒绝" in note, (ok, note)

    boom = _FakeAgent(raise_exc=IOError("连接已断"))
    ok, note = netuse.fix_blank_password(boom)
    assert not ok and "连接已断" in note, (ok, note)


def test_mount_webdav_prefix_and_proxy():
    """WebDAV 走 67 的两个经典成因：**不能映射服务器根** 与 **系统代理**。

    实机现象：端点自检通过、BasicAuthLevel=2、WebClient 在跑，net use 仍回
    「系统发生错误 67。找不到网络名。」 —— 说明问题在重定向器，不在我们的服务。
    """
    from oseasy_toolkit.domain import netdrive as N
    from oseasy_toolkit.features.mount import service as SERVICE
    from oseasy_toolkit.platform.win import webclient

    root = "C:" + chr(92) + "data"
    agent = _fake_agent({root + chr(92) + "a.txt": b"hi"})
    backend = SERVICE.DavBackend(agent, root=root, on_log=lambda *a, **k: None)
    server = SERVICE.DavServer(backend, user="u", password="p").start()
    base = "http://127.0.0.1:%d" % server.port
    try:
        # ① 子目录可读，且 href 带前缀（Windows 只肯映射子目录）
        code, _h, data = _request(server.url, "PROPFIND", {"Depth": "1"},
                                  user="u", password="p")
        assert code == 207, code
        text = data.decode("utf-8")
        assert "/dav/" in text and "a.txt" in text, text[:300]
        assert _request(server.url + "a.txt", user="u", password="p")[2] == b"hi"
        # ② 根路径仍然可用（回退路径与 CLI 的旧用法都靠它）
        assert _request(base + "/a.txt", user="u", password="p")[0] == 200
        assert server.url.endswith("/dav/"), server.url
    finally:
        server.stop()

    # ③ URL 拼装：webdav_path 要进 net use 命令
    argv, note = N.build_net_use("webdav", "", "Z:", webdav_port=18080,
                                 webdav_user="u", webdav_password="p",
                                 webdav_path="/dav/")
    assert "http://127.0.0.1:18080/dav/" in argv and note.endswith("/dav/"), (argv, note)

    # ④ 代理探测：直接访问 / 有代理 / 有代理但有绕过
    original_run = webclient._run
    try:
        webclient._run = lambda args, timeout=25: (True, "直接访问(没有代理服务器)。")
        assert webclient.winhttp_proxy() == (False, "", "")

        webclient._run = lambda args, timeout=25: (
            True, "当前的 WinHTTP 代理设置:" + chr(10) + chr(10) +
            "    代理服务器:      proxy.lan:8080" + chr(10) +
            "    绕过列表:        *.local" + chr(10))
        has_proxy, box, bypass = webclient.winhttp_proxy()
        assert has_proxy and box == "proxy.lan:8080", (has_proxy, box, bypass)
        assert "127.0.0.1" not in bypass

        webclient._run = lambda args, timeout=25: (
            True, "代理服务器: proxy.lan:8080" + chr(10) +
            "绕过列表: 127.0.0.1;localhost" + chr(10))
        assert "127.0.0.1" in webclient.winhttp_proxy()[2]
    finally:
        webclient._run = original_run

    # ⑤ 67 时回退根路径重试一次，两次都失败要附上代理提示
    saved = (SERVICE.netuse.mount, SERVICE.webclient.ready,
             SERVICE.webclient.basic_auth_level, SERVICE.webclient.service_state,
             SERVICE.webclient.winhttp_proxy, SERVICE.webclient.start_service)
    attempts = []
    try:
        SERVICE.webclient.ready = lambda: (True, "就绪", "")
        SERVICE.webclient.basic_auth_level = lambda: 2
        SERVICE.webclient.service_state = lambda: "running"
        SERVICE.webclient.start_service = lambda: (True, "已在运行")
        SERVICE.webclient.winhttp_proxy = lambda: (True, "proxy.lan:8080", "*.local")
        SERVICE.netuse.mount = lambda *a, **k: (
            attempts.append(k.get("webdav_path")),
            (True, "已挂载") if len(attempts) == 2 else (False, "原文：发生系统错误 67。"))[1]
        svc = SERVICE.MountService(agent=agent, on_log=lambda *a, **k: None)
        ok, note = svc.mount("webdav", "", "Z:", share_path=root)
        assert ok, note
        assert attempts == ["/dav/", "/"], attempts

        attempts.clear()
        SERVICE.netuse.mount = lambda *a, **k: (
            attempts.append(k.get("webdav_path")), (False, "原文：发生系统错误 67。"))[1]
        svc2 = SERVICE.MountService(agent=agent, on_log=lambda *a, **k: None)
        ok, note = svc2.mount("webdav", "", "Z:", share_path=root)
        assert not ok and len(attempts) == 2, (ok, attempts)
        assert "WinHTTP 代理" in note and "127.0.0.1" in note, note
        svc2.unmount()
    finally:
        (SERVICE.netuse.mount, SERVICE.webclient.ready,
         SERVICE.webclient.basic_auth_level, SERVICE.webclient.service_state,
         SERVICE.webclient.winhttp_proxy, SERVICE.webclient.start_service) = saved
        SERVICE.webclient.cache_clear() if hasattr(SERVICE.webclient, "cache_clear") else None

    # ⑥ 目标盘 D:：WebDAV 默认根取 D:\，手输子目录保留；老调用默认 C:\
    droot = "D:" + chr(92) + "data"
    dagent = _fake_agent({droot + chr(92) + "a.txt": b"hi",
                          "C:" + chr(92) + "a.txt": b"hi"})
    saved2 = (SERVICE.netuse.mount, SERVICE.netuse.unmount,
              SERVICE.webclient.ready, SERVICE.webclient.basic_auth_level,
              SERVICE.webclient.service_state, SERVICE.webclient.start_service)
    try:
        SERVICE.webclient.ready = lambda: (True, "就绪", "")
        SERVICE.webclient.basic_auth_level = lambda: 2
        SERVICE.webclient.service_state = lambda: "running"
        SERVICE.webclient.start_service = lambda: (True, "已在运行")
        SERVICE.netuse.unmount = lambda drive: (True, "已卸载")
        SERVICE.netuse.mount = lambda *a, **k: (True, "已挂载")
        svc = SERVICE.MountService(agent=dagent, on_log=lambda *a, **k: None)
        ok, note = svc.mount("webdav", "", "Z:", target_drive="D:",
                             share_path="data")
        assert ok and svc.session.root == droot, (ok, note, svc.session.root)
        assert droot in note, note
        svc.unmount(silent=True)
        # 不传 share_path：默认根随目标盘 = D:\
        ok, note = svc.mount("webdav", "", "Y:", target_drive="D:")
        assert ok and svc.session.root == "D:" + chr(92), \
            (ok, note, svc.session.root)
        svc.unmount(silent=True)
        # 老调用不传 target_drive：仍是 C:\
        ok, note = svc.mount("webdav", "", "X:")
        assert ok and svc.session.root == "C:" + chr(92), \
            (ok, note, svc.session.root)
        svc.unmount(silent=True)
    finally:
        (SERVICE.netuse.mount, SERVICE.netuse.unmount,
         SERVICE.webclient.ready, SERVICE.webclient.basic_auth_level,
         SERVICE.webclient.service_state, SERVICE.webclient.start_service) = saved2
