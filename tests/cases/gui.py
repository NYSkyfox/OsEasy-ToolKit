# -*- coding: utf-8 -*-
"""界面与外壳：菜单、快捷键、DPI、悬停说明、CLI 表面、网络规划与可调间隔。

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





def _import_alias_map(scope, ast_mod, importlib_mod, pkg):
    """收集 scope 内 from-import 绑定：{本地名: (kind, module)}。"""
    alias = {}
    for node in _own_nodes(scope, ast_mod):
        if not isinstance(node, ast_mod.ImportFrom):
            continue
        mod = node.module or ""
        if node.level:
            parts = pkg.split(".")
            keep = len(parts) - (node.level - 1)
            full = ".".join(parts[:keep] + ([mod] if mod else []))
        else:
            full = mod
        for a in node.names:
            local = a.asname or a.name
            try:
                alias[local] = ("mod", importlib_mod.import_module(full + "." + a.name))
                continue
            except Exception:
                pass
            try:
                alias[local] = ("attr", importlib_mod.import_module(full))
            except Exception:
                alias[local] = ("?", None)
    return alias




def test_timing_settings():
    """可调间隔：登记表自洽、存取/校验/回退正确，且各消费方真的读它。"""
    import tempfile
    from oseasy_toolkit.features.preferences import settings, timing

    keys = [s.key for s in timing.all_specs()]
    assert len(keys) >= 12, keys
    assert len(keys) == len(set(keys)), "间隔键有重复"
    for spec in timing.all_specs():
        assert spec.unit in ("ms", "s"), spec
        assert spec.lo < spec.default < spec.hi, (spec.key, spec.lo, spec.default, spec.hi)
        # 键名单位后缀必须和 unit 一致，避免 ms/s 混用
        assert spec.key.endswith("_ms") == (spec.unit == "ms"), spec.key

    old = os.environ.get("OSEASY_CACHE_DIR")
    tmp = tempfile.mkdtemp()
    os.environ["OSEASY_CACHE_DIR"] = tmp
    try:
        timing.reset_all()
        assert timing.get("patch.watch_ms") == 2000, timing.get("patch.watch_ms")
        assert timing.get("agent.shot_s") == 0.5, timing.get("agent.shot_s")
        # 合法值：立刻生效并落盘
        ok, _msg = timing.set_value("patch.watch_ms", 750)
        assert ok and timing.get("patch.watch_ms") == 750, timing.get("patch.watch_ms")
        assert settings.load().get("timing", {}).get("patch.watch_ms") == 750.0
        # 越界 / 非数字 / 布尔：一律拒绝，且不破坏原值
        for bad in (10, 999999, "abc", None, True):
            ok, msg = timing.set_value("patch.watch_ms", bad)
            assert not ok and msg, (bad, ok, msg)
            assert timing.get("patch.watch_ms") == 750
        # 存档被写坏时回退默认值，不抛异常
        settings.put("timing", {"patch.watch_ms": 999999, "cast.watch_s": "x"})
        assert timing.get("patch.watch_ms") == 2000
        assert timing.get("cast.watch_s") == 1.0
        # 恢复单条 / 全部
        timing.set_value("patch.watch_ms", 900)
        assert timing.reset("patch.watch_ms") == 2000
        timing.set_value("cast.watch_s", 2.5)
        timing.reset_all()
        assert timing.get("cast.watch_s") == 1.0
        assert set(timing.snapshot()) == set(keys)
        assert timing.get_int("pump.tick_ms") == int(round(timing.get("pump.tick_ms")))

        # ---- 消费方必须真的读登记值（改了就生效）----
        from oseasy_toolkit.app.gui.pages.patch.tab import PatchTab
        timing.set_value("patch.watch_ms", 1234)
        assert PatchTab._watch_ms() == 1234, PatchTab._watch_ms()

        from oseasy_toolkit.app.gui.common.widgets import Background
        timing.set_value("pump.tick_ms", 77)
        assert Background._pump_ms() == 77

        from oseasy_toolkit.features.discovery import teacher_finder
        timing.set_value("teacher_finder.poll_s", 0.25)
        assert abs(teacher_finder._poll_timeout() - 0.25) < 1e-9

        from oseasy_toolkit.app.gui.pages import other as other_page
        timing.set_value("cast.watch_s", 3.5)
        assert abs(other_page._cast_timing("cast.watch_s", 1.0) - 3.5) < 1e-9

        from oseasy_toolkit.features.proto9003 import teacher as t9003
        timing.set_value("fake9003.broadcast_s", 7.0)
        timing.set_value("fake9003.heartbeat_s", 11.0)
        opts = t9003.TeacherOptions(listen="127.0.0.1:0")
        assert abs(opts.broadcast_interval - 7.0) < 1e-9, opts.broadcast_interval
        assert abs(opts.heartbeat - 11.0) < 1e-9, opts.heartbeat
        # 显式传参优先于登记值
        opts2 = t9003.TeacherOptions(listen="127.0.0.1:0", broadcast_interval=1.5)
        assert abs(opts2.broadcast_interval - 1.5) < 1e-9

        from oseasy_toolkit.features.capture.uploader import BatchUploader
        timing.set_value("capture.upload_s", 9.0)
        up = BatchUploader("http://127.0.0.1:1/up")
        assert abs(up.interval - 9.0) < 1e-9, up.interval
        up.close()
    finally:
        timing.reset_all()
        if old is None:
            os.environ.pop("OSEASY_CACHE_DIR", None)
        else:
            os.environ["OSEASY_CACHE_DIR"] = old



def test_no_cross_mark_checkboxes():
    """勾选符号统一：GUI 里不允许再用 "[x]"/"[ ]"（看着像叉），必须 ☑/☐。"""
    import glob
    root = os.path.join(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))),
                        "oseasy_toolkit", "app", "gui")
    bad = []
    for path in glob.glob(os.path.join(root, "**", "*.py"), recursive=True):
        text = open(path, encoding="utf-8").read()
        for token in ("[x]", "[X]", "[ ]"):
            if token in text:
                bad.append((os.path.relpath(path, root), token))
    assert not bad, "仍在用方括号勾选（看着像叉）: %s" % bad

    from oseasy_toolkit.app.gui.dialog import scan as SCAN
    assert SCAN.SEL_ON == "\u2611" and SCAN.SEL_OFF == "\u2610", (SCAN.SEL_ON, SCAN.SEL_OFF)
    assert SCAN.SEL_ON != SCAN.SEL_OFF




def test_gui_cli_api_surface():
    """GUI/CLI 调用的模块属性必须真实存在（防止 mem_patch_full 这类缺失）。"""
    import importlib
    from oseasy_toolkit.features.patch import memory

    for name in ("mem_patch_full", "mem_patch_all", "_mem_patch"):
        assert hasattr(memory, name), "patch.memory 缺少 " + name

    # 结构重排后：CLI 是 app/cli/ 包，页签在 app/gui/ 下
    gui_dir = os.path.join(ROOT, "oseasy_toolkit", "app", "gui")
    cli_dir = os.path.join(ROOT, "oseasy_toolkit", "app", "cli")
    targets = ["app/cli/" + f for f in sorted(os.listdir(cli_dir)) if f.endswith(".py")]
    targets += ["app/gui/" + f for f in sorted(os.listdir(gui_dir))
                if f.startswith("tabs_") and f.endswith(".py")]
    missing = []
    for rel in targets:
        path = os.path.join(ROOT, "oseasy_toolkit", rel)
        pkg = "oseasy_toolkit" + ("." + os.path.dirname(rel).replace("/", ".") if os.path.dirname(rel) else "")
        tree = ast.parse(open(path, encoding="utf-8").read(), path)
        # 按作用域解析：同一别名可在不同函数里指向不同模块（如 cli.py 的 S）。
        global_map = _import_alias_map(tree, ast, importlib, pkg)
        scopes = [(dict(global_map), tree)]
        for fn in ast.walk(tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                local = _import_alias_map(fn, ast, importlib, pkg)
                merged = dict(global_map)
                merged.update(local)
                scopes.append((merged, fn))
        for name_map, scope in scopes:
            for node in _own_nodes(scope, ast):
                if not isinstance(node, ast.Attribute) or not isinstance(node.value, ast.Name):
                    continue
                info = name_map.get(node.value.id)
                if not info or info[0] != "mod":
                    continue
                if not hasattr(info[1], node.attr):
                    missing.append("%s:%d %s.%s" % (rel, node.lineno,
                                                    info[1].__name__, node.attr))
    if missing:
        raise AssertionError("; ".join(missing))




def test_cli_guards_and_exit_codes():
    """--cidr/--targets 真正互斥；capture 子命令存在且能列端口表。"""
    from oseasy_toolkit.app.cli import build_parser, main

    # 互斥：argparse 直接拒绝（SystemExit 2）
    try:
        build_parser().parse_args(["scan", "--cidr", "10.0.0.0/24", "--targets", "1.2.3.4"])
        raise AssertionError("--cidr 与 --targets 应互斥")
    except SystemExit as exc:
        assert exc.code == 2, exc.code
    # 单独给出时仍可用
    assert build_parser().parse_args(["scan", "--cidr", "10.0.0.0/24"]).cidr
    assert build_parser().parse_args(["scan"]).cidr == ""

    # 抓包子命令：--list-ports 只打印端口表并返回 0
    assert main(["capture", "--list-ports"]) == 0
    # 旧 pcap 子命令已移除（离线解析整块删掉）
    try:
        build_parser().parse_args(["pcap", "analyze", "x.pcapng"])
        raise AssertionError("pcap 子命令应已移除")
    except SystemExit as exc:
        assert exc.code == 2, exc.code




def test_cli_end_to_end():
    """CLI 真实执行路径（不只参数守卫）：patch 读样本、mmpc 真发包、密码可脚本化读写。

    cli 的实现在 app/cli/ 包里（不是页面），所以这些断言能脱离 tkinter 跑。
    """
    import contextlib
    import io as _io

    from oseasy_toolkit.app.cli import main

    # patch --list：真的读样本目录并打印目标表
    buf = _io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = main(["patch", "--dir", SAMPLE, "--list"])
    out = buf.getvalue()
    assert rc == 0, rc
    assert "max_connect" in out and "Student.exe" in out, out[:200]

    # mmpc --preset probe：真的往指定端口发 UDP（本地收包验证）
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        srv.settimeout(0.2)
        buf = _io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["mmpc", "--preset", "probe", "--host", "127.0.0.1",
                       "--port", str(port), "--timeout", "0.2"])
        assert rc == 0, rc
        got = []
        try:
            while True:
                data, _addr = srv.recvfrom(4096)
                got.append(data)
        except socket.timeout:
            pass
    finally:
        srv.close()
    assert got, "mmpc --preset probe 没有向指定端口发出报文"
    assert any(b'"type"' in d for d in got), [d[:40] for d in got]

    # 学生端密码读写已下沉到 features，CLI/脚本可直接调用（不需要开界面）
    from oseasy_toolkit.features.oseasy_config import passwd
    text, _src = passwd.read_plain(os.path.join(SAMPLE, "skin", "core.conf"),
                                   os.path.join(SAMPLE, "Student.exe"))
    assert text == "OSeasy", text




def test_netplan_and_netcfg():
    """本机 IP 页的纯逻辑：掩码换算、座位号、推荐、校验、netsh 命令与解析。"""
    from oseasy_toolkit.core import net as NET
    from oseasy_toolkit.domain import netplan as NP
    from oseasy_toolkit.platform.win import netcfg as NC

    # 掩码 / 前缀
    assert NET.prefix_to_mask(24) == "255.255.255.0"
    assert NET.mask_to_prefix("255.255.252.0") == 22
    assert NET.network_address("192.168.1.23", 24) == "192.168.1.0"
    assert NET.usable_hosts(24) == 254 and NET.usable_hosts(32) == 1
    assert NET.same_subnet("192.168.1.1", "192.168.1.200", 24)
    assert not NET.same_subnet("192.168.1.1", "192.168.2.1", 24)
    for bad in ("255.255.0.255", "abc"):
        try:
            NET.mask_to_prefix(bad)
            raise AssertionError("非法掩码应报错: %r" % (bad,))
        except ValueError:
            pass

    # 座位号 -> IP（学校惯例：1 号机 = 192.168.1.1）
    assert NP.ip_for_seat(1) == "192.168.1.1"
    assert NP.ip_for_seat(23) == "192.168.1.23"
    assert NP.ip_for_seat(5, "10.13.0") == "10.13.0.5"
    for bad in (0, 255, "abc"):
        try:
            NP.ip_for_seat(bad)
            raise AssertionError("非法座位号应报错: %r" % (bad,))
        except ValueError:
            pass

    # 推荐：掩码 / 网关 / DNS 都推出来，且不与自己冲突
    plan = NP.plan("192.168.1.23")
    assert plan["mask"] == "255.255.255.0" and plan["prefix"] == 24, plan
    assert plan["gateway"] == "192.168.1.254" and plan["dns"] == ["192.168.1.254"], plan
    assert plan["ready"] and not plan["problems"], plan
    assert NP.plan("192.168.1.254")["gateway"] == "192.168.1.1"
    assert NP.plan("192.168.1.0")["problems"]
    assert NP.plan("192.168.1.255")["problems"]
    assert NP.plan("192.168.1.23", gateway="192.168.1.23")["problems"]
    assert NP.plan("192.168.1.23", gateway="10.0.0.1")["warnings"]
    assert "子网掩码" in NP.describe(plan)

    # netsh 命令构造（纯函数，Linux 上也能测）
    cmds = NC.static_commands("以太网", "192.168.1.23", "255.255.255.0",
                              gateway="192.168.1.254",
                              dns=["192.168.1.254", "114.114.114.114"])
    assert len(cmds) == 3, cmds
    assert cmds[0][:5] == ["netsh", "interface", "ipv4", "set", "address"]
    assert "address=192.168.1.23" in cmds[0] and "mask=255.255.255.0" in cmds[0]
    assert "gateway=192.168.1.254" in cmds[0]
    assert "index=2" in cmds[2]
    assert "gateway=none" in NC.static_commands("eth0", "10.0.0.5", "255.255.255.0")[0]
    assert NC.dhcp_commands("以太网")[0][-1] == "source=dhcp"
    assert NC.format_commands([["netsh", "x", "name=以太网 2"]])[0].count('"') == 2
    for bad in ("", "a\r\nb"):
        try:
            NC.dhcp_commands(bad)
            raise AssertionError("非法网卡名应报错: %r" % (bad,))
        except ValueError:
            pass

    # netsh 输出解析（中英文两种）
    cn_if = "\n".join([
        "Idx     Met         MTU          状态           名称",
        "---  ----------  ----------  ------------  ----------",
        "  1          75  4294967295  connected     Loopback Pseudo-Interface 1",
        " 12          25        1500  connected     以太网",
        " 13          25        1500  disconnected  以太网 2",
    ])
    rows = NC.parse_interfaces(cn_if)
    assert [r["name"] for r in rows][-1] == "以太网 2", rows
    assert rows[1]["connected"] and not rows[2]["connected"], rows

    cn_cfg = "\n".join([
        '接口 "以太网" 的配置',
        "    DHCP 已启用:                          否",
        "    IP 地址:                           192.168.1.23",
        "    子网前缀:                        192.168.1.0/24 (掩码 255.255.255.0)",
        "    默认网关:                       192.168.1.254",
    ])
    conf = NC.parse_config(cn_cfg)
    assert conf["dhcp"] is False and conf["ip"] == "192.168.1.23", conf
    assert conf["mask"] == "255.255.255.0" and conf["gateway"] == "192.168.1.254", conf
    en_cfg = "\n".join([
        'Configuration for interface "Ethernet"',
        "    DHCP enabled:                         Yes",
        "    IP Address:                           192.168.1.77",
        "    Subnet Prefix:                        192.168.1.0/24 (mask 255.255.255.0)",
    ])
    assert NC.parse_config(en_cfg)["dhcp"] is True
    dns, dns_dhcp = NC.parse_dns("\n".join([
        '以太网" 的 DNS 配置:',
        "    通过 DHCP 配置的 DNS 服务器:          否",
        "    静态配置的 DNS 服务器:                 192.168.1.254",
        "                                        114.114.114.114",
    ]))
    assert dns == ["192.168.1.254", "114.114.114.114"] and dns_dhcp is False, (dns, dns_dhcp)

    # CLI：干跑不落盘、任何系统都能预览；非法输入返回 2
    import contextlib
    import io
    from oseasy_toolkit.app.cli import main as cli_main
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli_main(["netcfg", "--adapter", "以太网", "--seat", "23", "--dry-run"])
    out = buf.getvalue()
    assert rc == 0, (rc, out[-300:])
    assert "netsh interface ipv4 set address" in out and "192.168.1.23" in out, out[-400:]
    assert "DNS" in out
    with contextlib.redirect_stdout(io.StringIO()):
        assert cli_main(["netcfg", "--adapter", "以太网", "--set", "192.168.1.0",
                         "--dry-run"]) == 2
        assert cli_main(["netcfg", "--adapter", "以太网", "--dhcp", "--dry-run"]) == 0
        assert cli_main(["netcfg", "--adapter", "以太网", "--dry-run"]) == 2
    if not NC.IS_WINDOWS:
        try:
            NC.list_adapters()
            raise AssertionError("非 Windows 上应抛 NetcfgError")
        except NC.NetcfgError:
            pass




def test_gui_menu_and_diagnose():
    """菜单与诊断信息：条目齐、快捷键表可用、报告含关键字段（纯逻辑部分）。"""
    from oseasy_toolkit.app.gui import constants
    from oseasy_toolkit.app.gui.shell import diagnose

    keys = [one[0] for one in constants.SHORTCUTS]
    actions = [one[1] for one in constants.SHORTCUTS]
    assert len(keys) == len(set(keys)) == len(constants.SHORTCUTS) >= 5, keys
    for key, action in constants.SHORTCUTS:
        assert key.strip() and action.strip(), (key, action)
    assert 'Ctrl+S' in keys and 'Ctrl+Q' in keys and 'F5' in keys, keys

    # 日志目录固定以 logs 结尾，且建目录函数不抛
    assert diagnose.log_dir().endswith('logs'), diagnose.log_dir()

    info = diagnose.collect_info()
    for field, _label in diagnose.FIELDS:
        assert field in info, field
        assert str(info[field]).strip(), field

    text = diagnose.format_report(info)
    assert 'OsEasy-ToolKit' in text and '版本:' in text, text[:200]
    assert info['version'] in text

    rows = [('kbd_release', '键盘放行一次', True, '通道 ok'),
            ('net_clear', '网络限制整块清零', False, '非 Windows')]
    rich = diagnose.format_report(info, rows)
    assert '可用' in rich and '不可用' in rich, rich
    assert '键盘放行一次' in rich and '网络限制整块清零' in rich
    assert '非 Windows' in rich
    assert rich.count('\n') > text.count('\n'), '带体检行时应更长'

    # 中文按两列补齐，否则报告对不齐
    padded = diagnose.pad('版本:', 10)
    width = sum(2 if ord(ch) > 0x2E80 else 1 for ch in padded)
    assert width == 10, (padded, width)
    assert len(diagnose.pad('', 6)) == 6




def test_dpi_awareness():
    """DPI 感知：非 Windows 不宣称成功、缩放换算正确、开关可关。"""
    import os

    from oseasy_toolkit.platform.win import dpi

    ok, note = dpi.enable()
    assert ok is False, (ok, note)
    assert '非 Windows' in note or '关闭' in note, note

    assert abs(dpi.scaling_for(96) - 4.0 / 3.0) < 1e-9
    assert abs(dpi.scaling_for(144) - 2.0) < 1e-9
    assert abs(dpi.scaling_for(0) - 4.0 / 3.0) < 1e-9, '非法 DPI 要回落到 96'
    assert abs(dpi.scaling_for('abc') - 4.0 / 3.0) < 1e-9

    # 未启用感知时绝不能去动 Tk 的 scaling（否则会双重放大）
    class _Root(object):
        def __init__(self):
            self.calls = []

        class _Tk(object):
            def __init__(self, outer):
                self.outer = outer

            def call(self, *args):
                self.outer.calls.append(args)

        @property
        def tk(self):
            return _Root._Tk(self)

    root = _Root()
    assert dpi.apply_scaling(root) is None
    assert root.calls == [], root.calls

    # 开关只影响 Windows 分支，但属性必须存在
    assert dpi.ENV_SWITCH == 'OSEASY_NO_DPI'
    assert hasattr(dpi, 'PER_MONITOR_AWARE_V2')
    old = os.environ.get(dpi.ENV_SWITCH)
    try:
        os.environ[dpi.ENV_SWITCH] = '1'
        ok2, note2 = dpi.enable()
        assert ok2 is False, note2
    finally:
        if old is None:
            os.environ.pop(dpi.ENV_SWITCH, None)
        else:
            os.environ[dpi.ENV_SWITCH] = old


def test_preview_ffmpeg_render():
    """预览渲染：ffmpeg 优先转 PPM，尺寸/缩放正确；预览路径不再引入 Pillow。"""
    import base64
    import os

    from fixtures.fake_agent import TINY_PNG
    from oseasy_toolkit.features import ffmpeg as FF

    assert FF.image_size(TINY_PNG) == (1, 1)
    jpeg = base64.b64decode(
        "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
        "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIy"
        "MjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAMABADASIAAh"
        "EBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQA"
        "AAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3"
        "ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWm"
        "p6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEA"
        "AwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSEx"
        "BhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElK"
        "U1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3"
        "uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDz2iii"
        "vojxD//Z")
    assert FF.image_size(jpeg) == (16, 12)
    assert FF.fit_size(1920, 1080, 480, 280, allow_upscale=False) == (480, 270)
    assert FF.fit_size(64, 64, 190, 106, allow_upscale=True) == (106, 106)

    # ffmpeg 不可用时返回 None，由界面回退 Tk；有 ffmpeg 时转成 P6 PPM
    old_find = FF.find_ffmpeg
    FF.find_ffmpeg = lambda *a, **k: None
    try:
        assert FF.image_to_ppm(TINY_PNG, 480, 280) is None
    finally:
        FF.find_ffmpeg = old_find
    exe = FF.find_ffmpeg()
    if exe:
        ppm = FF.image_to_ppm(TINY_PNG, 480, 280, allow_upscale=False, exe=exe)
        assert ppm and ppm.startswith(b"P6\n1 1\n255\n"), ppm[:20] if ppm else None
        ppm2 = FF.image_to_ppm(jpeg, 190, 106, allow_upscale=True, exe=exe)
        assert ppm2 and ppm2.startswith(b"P6\n141 106\n255\n"), \
            ppm2[:20] if ppm2 else None

    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for rel in ("oseasy_toolkit/features/ffmpeg.py",
                "oseasy_toolkit/app/gui/pages/teacher.py",
                "oseasy_toolkit/app/gui/pages/mmpc9030/agent/shotview.py"):
        with open(os.path.join(root, rel), encoding="utf-8") as fh:
            text = fh.read()
        assert "from PIL" not in text and "import PIL" not in text, rel
        assert "ImageTk.PhotoImage" not in text, rel


def test_ffmpeg_shared_lookup():
    """ffmpeg 查找统一走启动缓存的 OsEasy 目录；教师/远程/学生/广播共用一套。"""
    import os
    import tempfile

    from oseasy_toolkit.core import ospaths as OSPATHS
    from oseasy_toolkit.features import ffmpeg as FF
    from oseasy_toolkit.features.proto9003 import student as STUDENT
    from oseasy_toolkit.features.screencast import player as PLAYER
    from oseasy_toolkit.features.screencast import view as VIEW

    old_env = os.environ.pop("OSEASY_FFMPEG", None)
    OSPATHS.clear_install_cache()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, FF.FFMPEG_NAME)
            with open(fake, "wb") as fh:
                fh.write(b"")
            OSPATHS.remember_install_dir(tmp, "测试定位")
            assert OSPATHS.cached_install_dir() == tmp
            assert OSPATHS.install_dir_source() == "测试定位"
            assert FF.find_ffmpeg() == fake
            assert FF.find_bundled_ffmpeg() == fake
            assert PLAYER.find_ffmpeg() == fake
            assert STUDENT.find_ffmpeg() == fake
            assert VIEW.LOW_LATENCY_ARGS == FF.LOW_LATENCY_ARGS
            assert PLAYER.LOW_LATENCY_ARGS == FF.LOW_LATENCY_ARGS
            assert PLAYER.FFMPEG_NAME == FF.FFMPEG_NAME
    finally:
        OSPATHS.clear_install_cache()
        if old_env is not None:
            os.environ["OSEASY_FFMPEG"] = old_env


def test_theme_widgets_shared():
    """自绘控件集中在 app/gui/theme；教师页与远程页签条复用主题目录。"""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    theme = os.path.join(root, "oseasy_toolkit", "app", "gui", "theme")
    for name in ("__init__.py", "palette.py", "header.py", "tiles.py",
                 "cards.py", "tabs.py", "controls.py", "notebook.py",
                 "panels.py", "scroll.py", "table.py", "icons.py", "tab_anim.py"):
        assert os.path.isfile(os.path.join(theme, name)), name
    assert not os.path.isdir(os.path.join(theme, "icons")), \
        "图标不应内置进工具箱"
    import tempfile
    from oseasy_toolkit.app.gui.theme import icons as TI
    with tempfile.TemporaryDirectory() as tmp:
        skin = os.path.join(tmp, "skin")
        os.makedirs(skin)
        with open(os.path.join(skin, "pmgb.png"), "wb") as fh:
            fh.write(b"x")
        assert TI.resolve_skin_dir(tmp) == skin
        assert TI.icon_path("screen_broadcast", tmp) == \
            os.path.join(skin, "pmgb.png")
        assert TI.icon_path("not_there", tmp) == ""
        assert TI.resolve_skin_dir(os.path.join(tmp, "missing")) == ""

    def read(*parts):
        with open(os.path.join(*parts), encoding="utf-8") as fh:
            return fh.read()

    icons_code = read(theme, "icons.py")
    assert "ICON_SOURCES" in icons_code and "cached_install_dir" in icons_code
    teacher = read(root, "oseasy_toolkit", "app", "gui", "pages", "teacher.py")
    for token in ("HeaderBar(", "TileRow(", "ThumbCard(", "ThemeTabs(",
                  "ThemeButton(", "ThemeEntry(", "ThemeSelect(",
                  "ThemeCheckbox(", "SegmentedControl(", "SectionCard(",
                  "ThemeText(", "ThemedLog(", "SlimScrollbar(", "DataTable("):
        assert token in teacher, "教师页应复用主题控件 %s" % token
    for token in ("class HeaderBar", "class IconTile", "class ThumbCard",
                  "def _draw_thumb_placeholder"):
        assert token not in teacher, "教师页不应再内联自绘控件实现: %s" % token
    for token in ("handshake", "screen_broadcast", "online_exam"):
        assert token in teacher, "教师页应使用官方功能图标: %s" % token
    assert '("handshake", "会", "发送握手"' in teacher, \
        "图标读取失败时应回退汉字字牌"
    assert "load_icon(" in read(theme, "tiles.py"), "IconTile 应加载主题图标"
    for token in ("ttk.Button", "ttk.Entry", "ttk.Combobox",
                  "ttk.Checkbutton", "ttk.Radiobutton", "ttk.Notebook",
                  "ttk.Treeview", "ttk.LabelFrame", "ttk.Scrollbar"):
        assert token not in teacher, "教师页仍混用原生控件: %s" % token

    oc_dir = os.path.join(root, "oseasy_toolkit", "app", "gui", "pages",
                          "oseasy_config")
    oc_names = ("tab.py", "core_config.py", "form.py", "network.py",
                "password.py", "service.py")
    oc_srcs = {name: open(os.path.join(oc_dir, name), encoding="utf-8").read()
               for name in oc_names}
    # OsEasy 配置页已改回标准 ttk 控件，外观跟随全局自绘/原生主题；不再单独套用自绘卡片控件
    for token in ("ttk.Frame(", "ttk.LabelFrame(", "ttk.Button(", "ttk.Entry(",
                  "ttk.Combobox(", "ttk.Checkbutton(", "ttk.Radiobutton(",
                  "ttk.Spinbox(", "ttk.Notebook("):
        assert any(token in src for src in oc_srcs.values()), \
            "OsEasy 配置页应使用标准 ttk 控件 %s" % token
    for name, src in oc_srcs.items():
        for token in ("ThemeTabs(", "SectionCard(", "ThemeButton(", "ThemeEntry(",
                      "ThemeSelect(", "ThemeCheckbox(", "SegmentedControl(",
                      "ThemeSpinbox(", "ThemedLog(", "ScrollFrame("):
            assert token not in src, \
                "OsEasy 配置页不应再单独套自绘控件: %s %s" % (name, token)

    # 全界面 ttk 主题：页面继续使用 ttk.Button/ttk.Entry 等标准控件，由 oseasy 主题统一接管
    style_theme = read(root, "oseasy_toolkit", "app", "gui", "style", "theme.py")
    for token in ("CUSTOM_THEME = \"oseasy\"", "theme_create(", "theme_use(",
                  "option_add(", "MODE_CUSTOM", "MODE_NATIVE", "def apply(",
                  "TButton", "TEntry", "TCombobox", "TCheckbutton",
                  "TRadiobutton", "TNotebook", "Treeview", "TScrollbar",
                  "TSpinbox", "TProgressbar", "TLabelframe", "TLabelframe.Label",
                  "Oseasy.TabAccent", "_AccentedLabelframe"):
        assert token in style_theme, "自绘 ttk 主题缺少 %s" % token
    globalbar = read(root, "oseasy_toolkit", "app", "gui", "shell", "globalbar.py")
    assert "cb_theme" in globalbar and "_theme_changed" in globalbar, \
        "顶栏应提供自绘/原生主题切换"
    window_src = read(root, "oseasy_toolkit", "app", "gui", "shell", "window.py")
    assert "def set_theme(" in window_src and "theme_mode" in window_src
    status_src = read(root, "oseasy_toolkit", "app", "gui", "shell", "statusbar.py")
    assert "def sync_theme(" in status_src

    old = os.path.join(root, "oseasy_toolkit", "app", "gui", "pages",
                       "mmpc9030", "agent", "pagetabs.py")
    assert not os.path.exists(old), "旧页签条文件应已迁到 app/gui/theme/tabs.py"
    target = read(root, "oseasy_toolkit", "app", "gui", "pages",
                  "mmpc9030", "agent", "targetview.py")
    assert "from oseasy_toolkit.app.gui.theme.tabs import" in target
    assert "menu_items=MENU_NEW" in target
    tabs = read(theme, "tabs.py")
    assert "MENU_NEW" not in tabs and "新建终端" not in tabs, \
        "PageTabs 应保持通用，不绑定具体页面菜单"


def test_teacher_ui_simplified():
    """伪教师端精简：固定监听 0.0.0.0、无收起按钮、无手动缩略图请求入口。"""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.path.join(root, "oseasy_toolkit", "app", "gui", "pages", "teacher.py")
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    assert "v_listen_port" in src and '"教师机IP"' in src and '"端口"' in src
    assert "ThemeMultiSelect" in src and "v_bch" in src
    assert 'self.v_bch = tk.StringVar(value="")' in src, "频道默认应为空"
    assert "btn_start" in src and "频道" in src
    assert "self.v_listen =" not in src, "顶部不应再有监听地址输入框"
    assert "send_thumbnail" not in src and "请求缩略图" not in src
    assert "刷新缩略图" not in src and "缩略图刷新（秒）" not in src
    assert "_btn_hide" not in src and "_toggle_right" not in src
    assert "收起" not in src and "展开" not in src
    assert "v_hs" not in src and "连接后自动握手" not in src
    assert "handshake=True" in src and "_set_conn_fields_enabled" in src
    assert "v_text" not in src and "v_path" not in src
    assert "文本消息" not in src and "查询目录" not in src
    assert "高级设置" not in src and "inner_nb" not in src
    for token in ("RemoteCommandDialog", "LockScreenDialog",
                  "BehaviorControlDialog", "SessionConfigDialog",
                  "SettingsDialog", "open_settings", "ScreenBroadcastDialog",
                  "StudentDemoDialog", "CallSignDialog", "ExamControlDialog",
                  "RemotePowerDialog", "WhiteboardDialog"):
        assert token in src, "教师页缺少二级弹窗入口: %s" % token
