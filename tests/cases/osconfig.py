# -*- coding: utf-8 -*-
"""OsEasy 配置：core.conf 11 键、TeaSide.ini 角色、MMPC 服务状态与安装目录。

从 tests/smoke.py 拆出（1.28.2）：原文件 5027 行塞了 109 个用例，改一处断言
要翻半屏。按主题分开之后单文件只装一个领域的用例，跳转与 review 都变短。
"""
from __future__ import annotations

from __future__ import annotations
import ast
import os
import socket
import subprocess
import sys
import threading
import time

from cases._shared import *  # noqa: F401,F403





def test_default_install_dir():
    """默认安装目录：32 位程序装在 Program Files (x86)，且全仓只有一份定义。"""
    from oseasy_toolkit.core import ospaths
    from oseasy_toolkit.features.patch import tables
    from oseasy_toolkit.features.discovery import teacher_finder
    from oseasy_toolkit.features.screencast import player

    dirs = ospaths.DEFAULT_INSTALL_DIRS
    assert dirs[0].startswith("C:\\Program Files (x86)\\"), "首选必须是 Program Files (x86)：%r" % dirs[0]
    assert dirs[0].endswith("os-easy multicast teaching system"), dirs[0]
    assert ospaths.PREFERRED_INSTALL_DIR == dirs[0]
    assert ospaths.default_install_dir() == dirs[0], "默认目录不能返回空"
    # 64 位安装只能是后备候选
    assert dirs.index("C:\\Program Files\\Os-Easy\\os-easy multicast teaching system") > 0
    # 三个消费方必须是同一份对象，防止再写回字面量
    assert tables.DEFAULT_DIRS is dirs, "tables.DEFAULT_DIRS 又写成了字面量"
    assert teacher_finder.INSTALL_DIRS is dirs, "teacher_finder.INSTALL_DIRS 又写成了字面量"
    assert player.INSTALL_DIRS is dirs, "player.INSTALL_DIRS 又写成了字面量"
    # 探测：注入 isdir 才有确定性
    assert ospaths.existing_install_dir(isdir=lambda p: False) == ""
    assert ospaths.existing_install_dir(isdir=lambda p: p == dirs[2]) == dirs[2]
    assert ospaths.existing_install_dir(isdir=lambda p: p == dirs[1]) == dirs[1]




def test_osconfig_schema():
    """OsEasy 配置：11 个键都存在、校验/门控/联动与官方一致、排序能逐字节复现官方文件。"""
    from oseasy_toolkit.features.oseasy_config import CoreConf, apply, schema

    keys = [f.key for f in schema.FIELDS]
    assert keys == ["SearchType", "channel", "RemoteIp", "IpProto", "GeneralEducation",
                    "IpAddressFilter", "Limit", "ShowStuMainDlg", "StuAutoStart",
                    "StuNavPos", "StuNavShow"], keys
    assert len(keys) == 11
    # 官方这些键全在真实 core.conf 里
    conf = CoreConf.load(os.path.join(SAMPLE, "skin", "core.conf"))
    for key in keys:
        assert conf.has(key), "样本里缺 %s" % key
    current = dict(conf.items())

    # 取值域：频道 1–30、IPv4 四段、IpProto 只认 0/6
    good = {f.key: conf.get(f.key) for f in schema.FIELDS}
    assert schema.validate(good) == []
    assert schema.validate(dict(good, channel="31"))
    assert schema.validate(dict(good, channel="0"))
    assert schema.validate(dict(good, RemoteIp="1.2.3"))
    assert schema.validate(dict(good, RemoteIp="1.2.3.256"))
    assert schema.validate(dict(good, IpProto="1"))

    # 官方门控：自动检测只写 channel；手动设置只写 RemoteIp
    auto = [k for k, _v in schema.plan(dict(good, SearchType="1"), current)]
    manual = [k for k, _v in schema.plan(dict(good, SearchType="0"), current)]
    assert "channel" in auto and "RemoteIp" not in auto, auto
    assert "RemoteIp" in manual and "channel" not in manual, manual
    # 联动：主面板关闭 → 开机自启强制 0
    off = dict(schema.plan(dict(good, ShowStuMainDlg="0"), current))
    assert off["StuAutoStart"] == "0", off

    # 官方文件是按 key 的 ASCII 升序写的：排序后必须与原文件逐字节一致
    raw = open(os.path.join(SAMPLE, "skin", "core.conf"), "rb").read()
    conf.sort_keys()
    assert conf.to_bytes() == raw, "排序结果与官方写出的文件不一致"




def test_osconfig_apply():
    """OsEasy 配置写盘：只改动的那几个键、其余键与顺序保持、/MD5/ 重算自洽。"""
    import shutil
    import tempfile

    from oseasy_toolkit.features.oseasy_config import CoreConf, apply, schema
    from oseasy_toolkit.features.patch import pe

    src = os.path.join(SAMPLE, "skin", "core.conf")
    tmp = tempfile.mkdtemp()
    try:
        path = os.path.join(tmp, "core.conf")
        shutil.copy2(src, path)
        conf = CoreConf.load(path)
        old_sig = conf.signature()
        vals = {f.key: conf.get(f.key) for f in schema.FIELDS}
        vals["channel"] = "7"
        res = apply.save_conf(path, vals)
        assert res["ok"], res
        assert res["changes"] == [("channel", "7")], res["changes"]
        back = CoreConf.load(path)
        assert back.get("channel") == "7"
        assert back.signature() != old_sig
        text = open(path, "rb").read().decode("gbk", "surrogateescape")
        assert back.signature() == pe.recompute_conf_sig(text)
        # 未参与修改的键一个都不能丢
        assert set(back.keys()) == set(CoreConf.load(src).keys())
        assert os.path.exists(path + ".bak")
        # 非法值不落盘
        bad = dict(vals, channel="99")
        res2 = apply.save_conf(path, bad)
        assert not res2["ok"] and res2["errors"]
        assert CoreConf.load(path).get("channel") == "7"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)




def test_osconfig_teaside():
    """TeaSide.ini：官方保存后必写的「本机是学生端」标记，必须幂等且不破坏其它节。"""
    import shutil
    import tempfile

    from oseasy_toolkit.features.oseasy_config import apply

    tmp = tempfile.mkdtemp()
    try:
        wrote, note = apply.write_teaside(tmp)
        assert wrote, note
        path = os.path.join(tmp, "TeaSide.ini")
        assert open(path, "rb").read() == b"[TeaSide]\r\nFlag=0\r\n"
        assert apply.write_teaside(tmp)[0] is False, "已是目标态不应重写"
        # 其它节要保留，只补/改 [TeaSide] Flag
        with open(path, "wb") as fh:
            fh.write(b"[Other]\r\nX=1\r\n")
        apply.write_teaside(tmp)
        data = open(path, "rb").read()
        assert b"[Other]" in data and b"X=1" in data, data
        assert b"[TeaSide]" in data and b"Flag=0" in data, data
    finally:
        shutil.rmtree(tmp, ignore_errors=True)




def test_osconfig_teaside_read():
    """TeaSide.ini 的读取必须按官方 GetPrivateProfileIntW 语义：1=教师端，其余=学生端。

    页面上「本机角色」直接显示这个值，读错会让用户以为改对了（实际没生效）。
    """
    import shutil
    import tempfile

    from oseasy_toolkit.features.oseasy_config import apply

    tmp = tempfile.mkdtemp()
    try:
        # 缺失 → 学生端 + 说明里点出文件
        flag, note = apply.read_teaside(tmp)
        assert flag == 0 and "TeaSide.ini" in note, (flag, note)
        # 写完再读 → 0
        apply.write_teaside(tmp)
        assert apply.read_teaside(tmp)[0] == 0
        # 手工置 1（教师端）→ 1
        with open(os.path.join(tmp, "TeaSide.ini"), "wb") as fh:
            fh.write(b"[TeaSide]\r\nFlag=1\r\n")
        assert apply.read_teaside(tmp)[0] == 1
        # 节名/键名大小写不敏感；值非数字按 0（与 GetPrivateProfileIntW 一致）
        with open(os.path.join(tmp, "TeaSide.ini"), "wb") as fh:
            fh.write(b"[teaside]\r\nflag=2\r\n")
        assert apply.read_teaside(tmp)[0] == 2
        with open(os.path.join(tmp, "TeaSide.ini"), "wb") as fh:
            fh.write(b"[TeaSide]\r\nFlag=abc\r\n")
        assert apply.read_teaside(tmp)[0] == 0
        # 别的节里的 Flag 不算
        with open(os.path.join(tmp, "TeaSide.ini"), "wb") as fh:
            fh.write(b"[Other]\r\nFlag=1\r\n")
        assert apply.read_teaside(tmp)[0] == 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)




def test_mmpc_service_parse():
    """sc query 的状态解析：sc 输出随系统语言变，只能认 STATE 行里的状态码。

    这个码决定「重启 MMPC 服务」要不要等停止、以及界面上显示的运行状态。
    """
    from oseasy_toolkit.features.oseasy_config import service

    running = ("SERVICE_NAME: MMPC \r\n"
               "        TYPE               : 10  WIN32_OWN_PROCESS\r\n"
               "        STATE              : 4  RUNNING\r\n"
               "                                (STOPPABLE, NOT_PAUSABLE)\r\n")
    assert service.parse_query(running) == 4
    stopped_cn = "SERVICE_NAME: MMPC \r\n\u72b6\u6001           : 1  STOPPED\r\n"
    assert service.parse_query(stopped_cn) == 1
    assert service.parse_query("") is None
    assert service.parse_query("[SC] OpenService FAILED 1060:\r\n") is None
    assert service.STATE_TEXT[service.STATE_RUNNING] == "\u8fd0\u884c\u4e2d"
    # 非 Windows 上必须给出明确说明而不是抛异常（界面要照常显示）
    code, note = service.status()
    assert isinstance(note, str) and note, note
    if sys.platform != "win32":
        assert code is None and "Windows" in note, (code, note)




def test_core_conf_model():
    """core.conf 键值模型：往返逐字节一致、改一个键只动那行、未知键与 CRLF 都要保住。"""
    import shutil
    import tempfile

    from oseasy_toolkit.features.oseasy_config import CoreConf
    from oseasy_toolkit.features.patch import pe

    path = os.path.join(SAMPLE, "skin", "core.conf")
    raw = open(path, "rb").read()
    conf = CoreConf.load(path)
    assert conf.to_bytes() == raw, "原样回写必须逐字节一致"
    assert conf.newline == "\r\n" and conf.trailing_newline
    # 复算签名必须与文件里存的一致（算法与官方文件同源）
    assert conf.resign() == conf.signature()
    assert len(conf.keys()) >= 80, len(conf.keys())

    # 改一个键：只动它自己和 /MD5/，其它行逐行不变
    tmp = tempfile.mkdtemp()
    try:
        copy = os.path.join(tmp, "core.conf")
        shutil.copy2(path, copy)
        conf = CoreConf.load(copy)
        old_md5 = conf.signature()
        assert conf.set("channel", conf.get("channel")) is False, "同值写入应报未改动"
        assert conf.set("channel", "4") is True
        conf.set("SmokeUnknownKey", "abc")
        conf.save()
        back = CoreConf.load(copy)
        assert back.get("channel") == "4"
        assert back.get("SmokeUnknownKey") == "abc", "未知键必须写进去（官方工具也是缺就补）"
        assert back.signature() != old_md5, "改值后必须重签"
        text = open(copy, "rb").read().decode("gbk", "surrogateescape")
        assert back.signature() == pe.recompute_conf_sig(text), "落盘后的签名要自洽"
        assert open(copy, "rb").read().count(b"\r\n") >= 80, "CRLF 必须保留"
        assert os.path.exists(copy + ".bak"), "写盘前要留备份"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)




def test_core_conf_path():
    """core.conf 在 <安装目录>/skin/ 下：默认路径必须指向那里，否则真机读不到。"""
    from oseasy_toolkit.core import ospaths as O

    base = "/opt/x/os-easy multicast teaching system"
    c0, c1 = O.core_conf_candidates(base)
    assert c0 == os.path.join(base, "skin", "core.conf"), c0
    assert c1 == os.path.join(base, "core.conf"), c1
    # 都存在时优先 skin/；只有根目录那份时退到它；都不存在时给首选（skin/）
    assert O.core_conf_path(base, isfile=lambda p: True) == c0
    assert O.core_conf_path(base, isfile=lambda p: p == c1) == c1
    assert O.core_conf_path(base, isfile=lambda p: p == c0) == c0
    assert O.core_conf_path(base, isfile=lambda p: False) == c0
    # 空目录不编造路径；结尾分隔符不产生双斜杠
    assert O.core_conf_candidates("") == ()
    assert O.core_conf_candidates(base + "/")[0] == c0
    # Windows 默认目录（反斜杠）也要拼进去，不能丢掉层级
    win = "C:\\Program Files (x86)\\Os-Easy\\os-easy multicast teaching system"
    w0 = O.core_conf_candidates(win)[0]
    assert w0.startswith(win), w0
    assert w0.endswith(os.path.join("skin", "core.conf")), w0
