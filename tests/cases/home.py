# -*- coding: utf-8 -*-
"""首页采集层：只吃注入的读取器/运行器，所以在任何平台上都能确定性验证。"""
from __future__ import annotations

import os
import shutil
import tempfile


def _reader(files):
    """假的按路径读字节：files = {路径: bytes}。"""
    def read(path):
        if path not in files:
            raise IOError("no such file: %s" % path)
        return files[path]
    return read


def test_home_version_and_mode():
    """version 文件三种形态都要认；TeaSide.ini 的 Flag 决定角色。"""
    from oseasy_toolkit.features.home import status

    base = "C:" + chr(92) + "OsEasy"
    ver = os.path.join(base, "version")
    # ① 厂商原样：{"version":"V10.9.1.5145"}（带 CRLF）
    out = status.version_of(base, reader=_reader(
        {ver: b'{"version":"V10.9.1.5145"}' + b"\r\n"}))
    assert out["found"] and out["text"] == "V10.9.1.5145", out
    # ② 残破 JSON：正则兜住
    out = status.version_of(base, reader=_reader({ver: b'{"version": "V2.0"'}))
    assert out["found"] and out["text"] == "V2.0", out
    # ③ 纯文本一行
    out = status.version_of(base, reader=_reader({ver: b"V3.1\r\n"}))
    assert out["found"] and out["text"] == "V3.1", out
    # ④ 读不到
    out = status.version_of(base, reader=_reader({}))
    assert out["found"] is False and out["text"] == "", out

    tmp = tempfile.mkdtemp(prefix="oseasy_home_")
    try:
        with open(os.path.join(tmp, "TeaSide.ini"), "wb") as fh:
            fh.write(b"[TeaSide]\r\nFlag=1\r\n")
        assert status.mode_of(tmp)["role"] == "教师端"
        with open(os.path.join(tmp, "TeaSide.ini"), "wb") as fh:
            fh.write(b"[TeaSide]\r\nFlag=0\r\n")
        assert status.mode_of(tmp)["role"] == "学生端"
        os.unlink(os.path.join(tmp, "TeaSide.ini"))
        missing = status.mode_of(tmp)
        assert missing["role"] == "学生端" and missing["flag"] == 0, missing
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_home_channel_and_install():
    """频道解析出 /channel/N/ 与掩码；安装目录要知道哪些文件缺。"""
    from oseasy_toolkit.features.home import status

    tmp = tempfile.mkdtemp(prefix="oseasy_home_")
    try:
        skin = os.path.join(tmp, "skin")
        os.makedirs(skin)
        with open(os.path.join(skin, "core.conf"), "w", encoding="utf-8") as fh:
            fh.write("[/channel/3/]\n[/channel/5/]\n")
        info = status.channel_of(tmp)
        assert info["n"] == 3 and info["mask"] == 8, info
        assert info["indices"] == [3, 5], info
        assert "频道 3" in info["text"], info["text"]

        # 安装目录：core.conf 在 skin/ 下算「有」，根目录的 version/TeaSide.ini 另算
        with open(os.path.join(tmp, "version"), "w", encoding="utf-8") as fh:
            fh.write('{"version":"V9.9"}')
        with open(os.path.join(tmp, "TeaSide.ini"), "w", encoding="utf-8") as fh:
            fh.write("[TeaSide]\nFlag=0\n")
        inst = status.install_of(tmp)
        assert inst["exists"] and inst["core_conf"].endswith("core.conf"), inst
        assert inst["files"]["core.conf"] is True, inst["files"]
        assert inst["files"]["version"] is True, inst["files"]
        assert inst["exe"] and not any(inst["exe"].values()), inst["exe"]

        # 目录不存在时也给完整结构（界面要按字段渲染）
        gone = status.install_of(os.path.join(tmp, "nope"))
        assert gone["exists"] is False and gone["missing"], gone
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_home_processes_and_teachers():
    """tasklist 解析出「在跑/没在跑」；7777 收满窗口才数得对教师机。"""
    from oseasy_toolkit.features.home import status

    csv = ('"MMPC.exe","1234","Console","1","10,000 K"\r\n'
           '"Student.exe","4321","Console","1","20,000 K"\r\n'
           '"chrome.exe","999","Console","1","1 K"\r\n')
    out = status.processes_of(runner=lambda argv: csv)
    if os.name == "nt":
        assert out["supported"] and "MMPC.exe" in out["running"], out
    else:
        # 非 Windows 明确「不支持」，而不是假装什么都没在跑
        assert out["supported"] is False and out["text"], out

    class _Result(object):
        seen = [
            {"teacher_ip": "10.13.0.57", "channel": 4, "src": "10.13.0.57"},
            {"teacher_ip": "10.13.0.58", "channel": 4, "src": "10.13.0.58"},
            {"teacher_ip": "10.13.0.57", "channel": 4, "src": "10.13.0.57"},
        ]
        reason = "ok"
        error = ""

    seen_kwargs = {}

    def fake_listener(**kwargs):
        seen_kwargs.update(kwargs)
        return _Result()

    info = status.teachers_of(timeout=0.1, channel_mask=4, listener=fake_listener)
    assert info["count"] == 2, info          # 同一台重复广播只算一台
    assert info["ips"] == ["10.13.0.57", "10.13.0.58"], info
    # 报文 channel=4 是掩码，换算成频道号 2；原值留在 masks 里
    assert info["channels"] == [2], info
    assert info["masks"] == [4], info
    assert [(one["ip"], one["channels"]) for one in info["items"]] == [
        ("10.13.0.57", [2]), ("10.13.0.58", [2])], info["items"]
    # 统计必须用「收满窗口」模式，否则永远只数到 1
    assert seen_kwargs.get("match_first") is False, seen_kwargs

    # 频道过滤：其它频道的教师广播不能算进当前教师机列表
    class _MixedResult(_Result):
        seen = [
            {"teacher_ip": "10.13.0.58", "channel": 8, "src": "10.13.0.58"},
            {"teacher_ip": "10.13.0.57", "channel": 4, "src": "10.13.0.57"},
        ]

    mixed = status.teachers_of(timeout=0.1, channel_mask=4,
                               listener=lambda **kw: _MixedResult())
    assert mixed["count"] == 1 and mixed["ips"] == ["10.13.0.57"], mixed
    assert mixed["channels"] == [2] and mixed["masks"] == [4], mixed
    # 下拉列表仍保留全部已获取教师机及各自频道；过滤只用于「建议的教师机」
    assert [(one["ip"], one["channels"]) for one in mixed["items"]] == [
        ("10.13.0.58", [3]), ("10.13.0.57", [2])], mixed["items"]

    class _OtherChannel(_Result):
        seen = [{"teacher_ip": "10.13.0.58", "channel": 8, "src": "10.13.0.58"}]

    none = status.teachers_of(timeout=0.1, channel_mask=4,
                              listener=lambda **kw: _OtherChannel())
    assert none["count"] == 0 and none["reason"] == "channel_mismatch", none
    assert none["items"] == [{"ip": "10.13.0.58", "channels": [3],
                              "masks": [8]}], none

    def boom(**kwargs):
        raise OSError("端口被占")

    bad = status.teachers_of(timeout=0.1, listener=boom)
    assert bad["count"] == 0 and "端口被占" in bad["text"], bad


def test_home_collect_and_cache():
    """collect 逐项回调、可跳过网络、缓存能过期。

    1.34.1 起九项**并行**采集（tasklist / sc query 说不定哪项先回来），所以这里只
    断言「九项齐全、每项都回调过一次」，不再假定固定顺序。
    """
    from oseasy_toolkit.features.home import status

    status.cache_clear()
    keys = []
    base = status.collect(lambda key, value, ms: keys.append(key),
                          install_dir="", teacher_scan=False)
    assert base, base
    assert len(keys) == len(set(keys)) == 10, keys
    assert set(keys) == {"install", "version", "mode", "channel", "device",
                        "disk", "services", "processes", "toolkit", "voi"}, keys
    assert "teachers" not in keys, keys        # 默认不扫网络

    # 有缓存时把广播结果补上（不再绑端口）
    status.cache_put("teachers", {"count": 1, "ips": ["10.0.0.9"], "channels": [3],
                                  "masks": [8], "reason": "ok", "text": "1 台",
                                  "error": ""})
    keys2 = []
    status.collect(lambda key, value, ms: keys2.append(key), install_dir="",
                   teacher_scan=False)
    assert "teachers" in keys2, keys2
    status.cache_clear()

    # TTL：0 秒立即过期
    status.cache_put("x", 1)
    assert status.cache_get("x", 60) == 1
    assert status.cache_get("x", 0) is None


def test_teacher_cache_shared():
    """教师机结果进缓存供全局复用；主动扫描必须真扫（1.43.0）。"""
    from oseasy_toolkit.features.home import status

    status.cache_clear()
    assert status.teacher_ip() == "", "空缓存不该编出教师机"
    assert status.current_teacher()["channel_text"] in ("未读到", "未知频道")

    status.cache_put("channel", {"n": 3, "mask": 8, "text": "频道 3（掩码 8）"})
    status.cache_put("device", {"ip": "10.1.2.3"})
    status.cache_put("teachers", {"count": 1, "ips": ["10.0.0.9"], "channels": [2],
                                  "masks": [4], "reason": "ok", "text": "1 台",
                                  "at": 123.0, "error": ""})
    now = status.current_teacher()
    assert now["ip"] == "10.0.0.9", now
    assert now["channel"] == 3, now            # 本机频道优先
    assert now["count"] == 1, now
    assert status.teacher_ip() == "10.0.0.9"
    # 有 items 时优先取与当前频道匹配的那台，而不是 ips 的第一个
    status.cache_put("teachers", {
        "count": 2, "ips": ["10.0.0.9"], "channels": [3], "masks": [8],
        "reason": "ok", "text": "2 台", "at": 123.0, "error": "",
        "items": [{"ip": "10.0.0.8", "channels": [2], "masks": [4]},
                  {"ip": "10.0.0.9", "channels": [3], "masks": [8]}]})
    assert status.current_teacher()["ip"] == "10.0.0.9"
    assert status.current_local_ip() == "10.1.2.3"

    # 主动扫描：缓存里已有结果也要真扫一次，不能把旧结果当刚扫完
    calls = []
    original = status.teachers_of
    status.teachers_of = lambda **kw: calls.append(kw) or {
        "count": 0, "ips": [], "channels": [], "masks": [], "reason": "timeout",
        "text": "", "at": 1.0, "error": ""}
    try:
        status.collect(lambda key, value, ms: None, install_dir="",
                       teacher_scan=True)
    finally:
        status.teachers_of = original
    assert calls, "teacher_scan=True 必须真正扫描"

    # 顶部「刷新教师机列表」：先清掉旧列表缓存，再按本机频道掩码重新扫描并写回
    calls2 = []
    status.cache_put("channel", {"n": 3, "mask": 8, "text": "频道 3（掩码 8）"})
    status.cache_put("teachers", {"count": 9, "ips": ["10.9.9.9"], "channels": [2],
                                  "masks": [4], "reason": "ok", "text": "旧",
                                  "at": 1.0, "error": ""})

    def fake_rescan(**kwargs):
        calls2.append(kwargs)
        assert status.cache_get("teachers", 999) is None, "刷新前应先清掉旧教师机列表缓存"
        return {"count": 1, "ips": ["10.0.0.7"], "channels": [3], "masks": [8],
                "reason": "ok", "text": "1 台", "at": 2.0, "error": ""}

    status.teachers_of = fake_rescan
    try:
        fresh = status.refresh_teachers(timeout=0.1)
    finally:
        status.teachers_of = original
        status.cache_clear()
    assert fresh["ips"] == ["10.0.0.7"], fresh
    assert calls2 and calls2[-1].get("timeout") == 0.1, calls2
    assert calls2[-1].get("channel_mask") == 8, calls2


def test_install_locate_and_broadcast():
    """安装目录三级定位、权限标签、屏幕广播探测（1.43.1）。"""
    from oseasy_toolkit.features.oseasy_config import locate as L
    from oseasy_toolkit.features.home import status

    # 可执行文件路径解析：引号、\\??\\ 前缀、启动参数都要能剥掉
    assert L.dir_of_exe('"C:/oe/bin/MMPC.exe" -k run') == "C:/oe/bin"
    assert L.dir_of_exe("C:/oe/bin/Student.exe") == "C:/oe/bin"
    assert L.dir_of_exe("") == ""

    # 服务优先：MMPC 查得到就用它，不再看进程
    assert L.locate(sc_query=lambda name: "C:/a/MMPC.exe",
                    image_paths=lambda: {1: "C:/b/Student.exe"})["source"] == "服务 MMPC"
    # 服务全查不到才退到进程
    got = L.locate(sc_query=lambda name: "",
                   image_paths=lambda: {7: "C:/b/Student.exe"})
    assert got["dir"] == "C:/b" and got["source"] == "进程 Student.exe", got
    # 两样都没有 = 未知
    assert L.locate(sc_query=lambda name: "", image_paths=lambda: {}) == {
        "dir": "", "source": L.UNKNOWN}

    # 权限标签：SYSTEM / TrustedInstaller / 管理员 / 普通用户
    from oseasy_toolkit.platform.win import elevate as E
    assert E.privilege(whoami="nt authority\\system", admin=False, windows=True) == E.PRIV_SYSTEM
    assert E.privilege(whoami="nt service\\trustedinstaller", admin=False,
                       windows=True) == E.PRIV_TI
    assert E.privilege(whoami="corp\\stu", admin=True, windows=True) == E.PRIV_ADMIN
    assert E.privilege(whoami="corp\\stu", admin=False, windows=True) == E.PRIV_PLAIN

    # 安装目录：固定目录不存在时按服务/进程定位；都没有就写未知
    status.cache_clear()
    base = status.collect(lambda key, value, ms: None, install_dir="/nonexistent-oe",
                          locate=lambda: {"dir": "/tmp", "source": "服务 MMPC"})
    assert base == "/tmp", base
    base = status.collect(lambda key, value, ms: None, install_dir="/nonexistent-oe",
                          locate=lambda: {"dir": "", "source": L.UNKNOWN})
    assert base and not os.path.isdir(base), base

    # 屏幕广播：没有教师机地址就不猜；有地址但收不到 = 无；收到 = 有
    status.cache_clear()
    assert "未探测" in status.broadcast_of(teacher="")["text"]
    none = status.broadcast_of(teacher="10.0.0.5", timeout=0.1,
                               prober=lambda group, port, timeout=0: None)
    assert none["found"] is False and none["group"] == "229.1.0.5", none
    hit = status.broadcast_of(teacher="10.0.0.5", prober=lambda g, p, timeout=0: (b"x" * 32, ("10.0.0.5", 7778)))
    assert hit["found"] is True and hit["bytes"] == 32, hit
    assert hit["group"] == "229.1.0.5" and hit["port"] == 7778, hit
    status.cache_clear()
