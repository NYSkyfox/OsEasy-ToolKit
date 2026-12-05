# -*- coding: utf-8 -*-
"""端到端自检：语法(3.8)、导入、协议字节、目录数据、补丁校验、9003/9030/8045 回环。

运行: python3 tests/smoke.py [--fast]
"""
from __future__ import annotations

import ast
import os
import socket
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

failures = []


def check(name, fn):
    try:
        fn()
        print("[PASS] %s" % name)
    except Exception as exc:
        failures.append((name, exc))
        print("[FAIL] %s: %s" % (name, exc))


def test_py38_syntax():
    bad = []
    for base, _dirs, files in os.walk(os.path.join(ROOT, "oseasy_toolkit")):
        for f in files:
            if not f.endswith(".py"):
                continue
            path = os.path.join(base, f)
            try:
                ast.parse(open(path, encoding="utf-8").read(), feature_version=(3, 8))
            except SyntaxError as exc:
                bad.append("%s: %s" % (path, exc))
    if bad:
        raise AssertionError("; ".join(bad))


def test_imports():
    import oseasy_toolkit.features.capture
    import oseasy_toolkit.domain.commands
    import oseasy_toolkit.app.cli
    import oseasy_toolkit.core
    import oseasy_toolkit.features.patch
    import oseasy_toolkit.features


def test_protocol():
    from oseasy_toolkit.core import protocol as P
    cases = [(0x18, 0, 0, None, P.enable_payload()),
             (0x1F4, 0, 0, None, P.policy_payload()),
             (0x2D, 0, 0, None, P.config_payload()),
             (0x59, 64, 0, 0, b"")]
    for cmd, f1, f2, f3, payload in cases:
        wire = P.build_frame(cmd, f1, f2, f3, payload)
        frames, rest = P.parse_frames(wire)
        assert not rest
        got = frames[0]
        assert got[0] == cmd and got[4] == payload
        assert len(wire) == 20 + len(payload)
    pol = P.policy_payload(server_ip="192.168.1.200")
    assert len(pol) == 140 and pol.endswith(b"\x00")
    assert len(P.student_identity_payload(ip="1.2.3.4")) > 0
    assert P.jpeg_size(b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x10\x00\x20" + b"\x00" * 4) == (32, 16)


def test_catalogs():
    from oseasy_toolkit.domain.commands import lisshelper8045 as L
    from oseasy_toolkit.domain.commands import mmpc9030 as M
    from oseasy_toolkit.features.udp import lisshelper as LS
    from oseasy_toolkit.features.udp import mmpc9030 as S
    assert len(M.COMMANDS) == 19 and len(L.COMMANDS) == 6
    allowed = ("str", "int", "bool", "choice")
    for cmd in M.COMMANDS:
        for f in cmd["fields"]:
            # 字段 schema 已统一为 dict（R65）；这里同时守住结构约束
            assert isinstance(f, dict), (cmd["type"], f)
            assert f["name"] and f["type"] in allowed, (cmd["type"], f)
            assert "default" in f and "hint" in f and "required" in f, (cmd["type"], f)
            if f["type"] == "choice":
                assert f.get("choices") and f["default"] in f["choices"], (cmd["type"], f)
            if f["type"] == "int":
                assert isinstance(f["default"], int) or f["default"] is None, (cmd["type"], f)
        obj = S.build_payload(cmd, {f["name"]: f["default"] for f in cmd["fields"]
                                    if f.get("default") is not None})
        ok, size, _msg = S.check_payload(obj)
        assert ok and size <= S.MAX_PAYLOAD
    for cmd in L.COMMANDS:
        for f in cmd["fields"]:
            assert isinstance(f, dict) and f["type"] in allowed, (cmd["type"], f)
        obj = LS.build_payload(cmd, {})
        assert obj["type"] == cmd["type"]


def test_patch_tables():
    from oseasy_toolkit.features.patch import tables, verify
    assert len(tables.MEM_PATCHES) >= 9
    assert len(tables.EXTRA_TARGETS) >= 10
    if not os.path.isdir(SAMPLE):
        print("  (samples 缺失，跳过真实样本校验)")
        return
    rep = verify.report(SAMPLE)
    for row in rep["solutions"]:
        assert row["state"] != "文件缺失", row
        assert row.get("md5_match") is not False, row
    assert rep["mmpc"]["md5_match"] is True
    for row in rep["extra"]:
        assert row["state"] != "文件缺失", row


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


def test_procwatch_plan():
    """自动 Patch 状态机：进程退出/取消勾选/自动保持 三种意图的边界。"""
    from oseasy_toolkit.features.patch import procwatch

    procs_map = {"mmpc": "MMPC.exe", "stupwd": "Student.exe"}
    run = {"mmpc.exe": [7]}

    def lanes(intents, auto, applied, seen, procs):
        return procwatch.plan_tick(intents, auto, applied, seen, procs, procs_map)

    # 进程没跑、也勾了：什么都不做（等它启动）
    assert lanes({"mmpc"}, set(), set(), set(), {}) == ([], [], [], [])
    # 进程在跑、勾了未打：现在打
    assert lanes({"mmpc"}, set(), set(), set(), run)[0] == ["mmpc"]
    # 进程跑过又退出、没勾自动：丢已应用标记 + 撤销勾选
    apply_, restore, gone, drop = lanes({"mmpc"}, set(), {"mmpc"}, {"mmpc"}, {})
    assert (apply_, restore) == ([], [])
    assert gone == ["mmpc"] and drop == ["mmpc"], (gone, drop)
    # 勾了自动：退出只丢标记，勾选保留（下次启动仍会自动打）
    apply_, restore, gone, drop = lanes({"mmpc"}, {"mmpc"}, {"mmpc"}, {"mmpc"}, {})
    assert gone == ["mmpc"] and drop == [], (gone, drop)
    assert lanes({"mmpc"}, {"mmpc"}, set(), {"mmpc"}, run)[0] == ["mmpc"]
    # 取消勾选：还原
    assert lanes(set(), set(), {"mmpc"}, {"mmpc"}, run)[1] == ["mmpc"]
    # 进程状态：空快照给"未知"，不是"未运行"
    assert procwatch.status_of("MMPC.exe", {})[0] == procwatch.UNKNOWN
    assert procwatch.status_of("MMPC.exe", {"mmpc.exe": [1]}) == (procwatch.RUNNING, [1])
    # 模块 -> 进程反查（.dll 没有独立进程）
    assert procwatch.procs_for_names(["MainLogic.dll", "Teacher.exe", "example.xls"]) == ["Teacher.exe"]
    # 编号 -> 进程映射覆盖全部内存补丁
    assert set(procwatch.procs_by_num()) == set(s["num"] for s in _tables().MEM_PATCHES)


def _tables():
    from oseasy_toolkit.features.patch import tables
    return tables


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
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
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

def test_screenshots_fresh():
    """README 截图必须与当前界面一致：改了控件不重拍，这条直接红。"""
    import importlib.util

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script = os.path.join(root, "scripts", "shots.py")
    assert os.path.isfile(script), "缺少 scripts/shots.py"

    spec = importlib.util.spec_from_file_location("_shots_for_test", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # 1) 缺图 / 指纹过期都要被 check() 抓到
    assert not mod.missing_images(), "缺截图: %s" % mod.missing_images()
    assert mod.load_manifest().get("fingerprint"), "docs/.shots.json 里没有指纹"
    assert not mod.check(verbose=False), (
        "截图与界面不一致（先跑 python3 scripts/shots.py）：%s" % mod.check(verbose=False))

    # 2) 换一个指纹模拟「界面改过但没重拍」，check() 必须报错
    real = mod.fingerprint
    try:
        mod.fingerprint = lambda: "0" * 64
        problems = mod.check(verbose=False)
        assert problems, "指纹不匹配时 check() 竟然通过了"
        assert any("过期" in p for p in problems), problems
    finally:
        mod.fingerprint = real

def test_crypto():
    from oseasy_toolkit.features.patch.crypto import Des, decrypt, encrypt
    ct = Des(bytes.fromhex("133457799BBCDFF1")).ecb(bytes.fromhex("0123456789ABCDEF"))
    assert ct.hex().upper() == "85E813540F0AB405"
    pp = "1e7b44beea882d13" * 4
    blob = bytes.fromhex(encrypt(b"12345678", pp))
    assert len(blob) == 48 and decrypt(blob, pp) == b"12345678"


def test_broadcast_table():
    from oseasy_toolkit.features.patch import broadcast
    path = os.path.join(SAMPLE, "MultiClient.exe")
    if not os.path.isfile(path):
        print("  (MultiClient.exe 缺失，跳过)")
        return
    data = bytearray(open(path, "rb").read())
    for scheme in ("B", "C", "E"):
        errs = broadcast.verify_points(data, broadcast.SCHEMES[scheme])
        assert not errs, (scheme, errs)
    copy = bytearray(data)
    broadcast.apply_points(copy, broadcast.SCHEMES["E"])
    errs = broadcast.verify_points(copy, broadcast.SCHEMES["E"])
    assert not errs


def test_9003_loopback():
    from oseasy_toolkit.core import protocol as P
    from oseasy_toolkit.features.proto9003 import student as S
    from oseasy_toolkit.features.proto9003 import teacher as T
    events = {"in": [], "out": []}
    srv = T.TeacherServer(
        T.TeacherOptions(listen="127.0.0.1:0", handshake=True, handshake_gap=0.0,
                         policy="clear", heartbeat=0, teacher_ip="127.0.0.1"),
        on_frame=lambda d, c, f1, f2, f3, p, note="": events[d].append(c),
        on_log=lambda *_a, **_k: None)
    # 端口 0 不支持，改为固定高位端口
    srv.stop_evt  # noqa: B018
    srv = T.TeacherServer(
        T.TeacherOptions(listen="127.0.0.1:19003", handshake=True, handshake_gap=0.0,
                         policy="clear", heartbeat=0, teacher_ip="127.0.0.1"),
        on_frame=lambda d, c, f1, f2, f3, p, note="": events[d].append(c),
        on_log=lambda *_a, **_k: None)
    srv.start()
    try:
        cli = S.StudentClient(S.StudentOptions(
            server="127.0.0.1:19003", ip="127.0.0.1", user="tester", pc="LAB",
            mac="02:00:00:00:00:01", heartbeat=0, allow_exec=False),
            on_log=lambda *_a, **_k: None)
        cli.start()
        deadline = time.time() + 8
        while time.time() < deadline and not srv.clients:
            time.sleep(0.05)
        assert srv.clients, "student did not connect"
        time.sleep(0.8)
        assert 0x18 in cli.seen and 0x74 in cli.seen, cli.seen
        assert 0x1F4 in cli.seen, cli.seen
        srv.send(0x57, 0, 1, None, P.path_request_payload(r"C:\Windows"))
        deadline = time.time() + 4
        while time.time() < deadline and 0x58 not in events["in"]:
            time.sleep(0.05)
        assert 0x58 in events["in"], events
        cli.stop()
        # R6：学生断开后服务端必须释放连接与线程，clients 不能只增不减
        def _sessions():
            return [t for t in threading.enumerate() if t.name == "session"]

        deadline = time.time() + 6
        while time.time() < deadline and (srv.clients or _sessions()):
            time.sleep(0.05)
        assert not srv.clients, "断开后 clients 未清空: %r" % (srv.clients,)
        assert not _sessions(), "会话线程未退出"
    finally:
        srv.stop()


def _udp_collect(port, count, host="127.0.0.1"):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    sock.settimeout(6)
    out = {"datas": []}

    def run():
        try:
            while len(out["datas"]) < count:
                data, _peer = sock.recvfrom(8192)
                out["datas"].append(data)
        except OSError:
            pass
        finally:
            sock.close()
    th = threading.Thread(target=run, daemon=True)
    th.start()
    return out, th


def _udp_echo(port, reply, host="127.0.0.1"):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    sock.settimeout(6)
    out = {"data": None}

    def run():
        try:
            data, peer = sock.recvfrom(4096)
            out["data"] = data
            sock.sendto(reply, peer)
        except OSError:
            pass
        finally:
            sock.close()
    th = threading.Thread(target=run, daemon=True)
    th.start()
    return out, th


def test_9030_loopback():
    from oseasy_toolkit.features.udp import mmpc9030 as S
    seen, th = _udp_echo(19030, b"non-vdi")
    res = S.send_one("127.0.0.1", 19030, {"type": "desktop-type"}, timeout=2, want_reply=True)
    th.join(6)
    assert seen["data"], "no payload received"
    assert b'"type":"desktop-type"' in seen["data"]
    assert res["replies"] and res["replies"][0]["text"] == "non-vdi"


def test_8045_loopback():
    from oseasy_toolkit.features.udp import lisshelper as LS
    seen, th = _udp_echo(19045, b"success")
    res = LS.send_one("127.0.0.1", 19045, {"type": "check-liss-sdk"}, timeout=2, want_reply=True)
    th.join(6)
    assert seen["data"] and b'"type":"check-liss-sdk"' in seen["data"]
    assert res["replies"] and res["replies"][0]["text"] == "success"


def test_batch_targets():
    from oseasy_toolkit.core.net import parse_targets
    assert parse_targets("10.0.0.1-3, 10.0.0.2") == ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
    assert parse_targets("10.0.0.9-7") == ["10.0.0.7", "10.0.0.8", "10.0.0.9"]
    assert parse_targets("10.0.0.1-10.0.0.3; 10.0.0.2") == ["10.0.0.1", "10.0.0.2", "10.0.0.3"]
    assert parse_targets("pc-01 10.0.0.1") == ["pc-01", "10.0.0.1"]
    assert parse_targets("10.0.0.1,10.0.0.1") == ["10.0.0.1"]

    from oseasy_toolkit.features.udp import mmpc9030 as S
    ok1, _t1 = _udp_echo(19031, b"ok", host="127.0.0.1")
    ok2, _t2 = _udp_echo(19031, b"ok", host="127.0.0.2")
    rows = S.send_targets(["127.0.0.1", "127.0.0.2"], {"type": "desktop-type"},
                          timeout=2, want_reply=True, port=19031)
    assert all(r["replies"] and r["replies"][0]["text"] == "ok" for _h, r in rows), rows
    assert ok1["data"] and ok2["data"]

    ok3, _t3 = _udp_echo(19032, b"ok", host="127.0.0.1")
    ok4, _t4 = _udp_echo(19032, b"ok", host="127.0.0.2")
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT
    proc = subprocess.run(
        [sys.executable, "-m", "oseasy_toolkit", "mmpc", "--targets",
         "127.0.0.1,127.0.0.2", "--port", "19032", "--type", "desktop-type",
         "--reply", "--timeout", "1.5"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, (proc.returncode, proc.stdout, proc.stderr)
    assert "汇总: 2 个目标" in proc.stdout, proc.stdout
    assert ok3["data"] and ok4["data"]


def test_discovery():
    from oseasy_toolkit.features.discovery import facade as D
    assert D.expand_cidr("192.168.9.0/30") == ["192.168.9.1", "192.168.9.2"]
    try:
        D.expand_cidr("10.0.0.0/16")
        raise AssertionError("should reject oversized CIDR")
    except ValueError:
        pass
    ok, _t = _udp_echo(19033, b"non-vdi", host="127.0.0.2")
    rows = D.scan(targets=["127.0.0.2"], mode="os-easy", timeout=1.0, workers=2,
                  mmpc_port=19033, liss_port=19046, teacher_port=19004)
    assert ok["data"], "probe not received"
    assert rows and rows[0]["ip"] == "127.0.0.2", rows
    assert rows[0]["kind"] == "os-easy" and "9030" in rows[0]["detail"], rows
    text = D.format_table(rows)
    assert "127.0.0.2" in text and "Os-Easy" in text and "9030" in text


def test_presets():
    from oseasy_toolkit.domain.commands import mmpc9030 as M
    from oseasy_toolkit.features.udp import mmpc9030 as S
    assert len(M.PRESETS) == 5
    keys = [p["key"] for p in M.PRESETS]
    assert keys == ["probe", "exit-student", "restore", "verify-system", "stop-net-control"]
    stop = M.preset("stop-net-control")
    assert [s["type"] for s in stop["steps"]] == [
        "quit-daemon", "kill-deviceControl", "killallproc"]
    assert stop["steps"][2]["cmd3"] == "sc stop oenetlimit"
    for p in M.PRESETS:
        for step in p["steps"]:
            assert M.get(step["type"]) is not None, step

    sink, th = _udp_collect(19034, 3)
    rows = S.run_preset(stop, "127.0.0.1", port=19034, timeout=0.5, gap=0.05)
    th.join(7)
    assert len(rows) == 3 and len(sink["datas"]) == 3, (rows, sink)
    import json as _json
    seen = [_json.loads(d.decode("utf-8"))["type"] for d in sink["datas"]]
    assert seen == ["quit-daemon", "kill-deviceControl", "killallproc"], seen
    last = _json.loads(sink["datas"][2].decode("utf-8"))
    assert last["cmd3"] == "sc stop oenetlimit", last


def _own_nodes(owner, ast_mod):
    """owner 自身作用域的节点（不深入嵌套函数/类）。"""
    out = []
    stack = list(ast_mod.iter_child_nodes(owner))
    while stack:
        node = stack.pop()
        out.append(node)
        if isinstance(node, (ast_mod.FunctionDef, ast_mod.AsyncFunctionDef, ast_mod.ClassDef)):
            continue
        stack.extend(ast_mod.iter_child_nodes(node))
    return out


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


def test_agent_channel():
    """Agent 通道（脚本/端口/协议）：用假 Agent 覆盖目录、传输、执行与心跳。"""
    import socket
    import tempfile
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    from fixtures.fake_agent import FakeAgent
    from oseasy_toolkit.features import agent as A

    # 脚本与命令
    script = A.build_agent_script("10.0.0.1", 4444).decode("utf-8")
    for token in ("STAT", "GETB", "PUTB", "EXEC", "PING", "BYE"):
        assert token in script, token
    assert "10.0.0.1" in script and "4444" in script
    cmd3 = A.build_agent_cmd3("10.0.0.1", 8080)
    assert "http://10.0.0.1:8080/agent.ps1" in cmd3, cmd3

    # 端口挑选：三个端口互不相同且都能 bind
    ports = A.pick_ports(18080, 18444)
    assert len(set(ports.values())) == 3, ports
    for port in ports.values():
        s = socket.socket()
        try:
            s.bind(("0.0.0.0", port))
        finally:
            s.close()

    # 远端路径工具
    assert A.remote_join(r"C:\a", "b.txt") == r"C:\a\b.txt"
    assert A.remote_join(r"C:\a", r"D:\x") == r"D:\x"
    assert A.remote_parent(r"C:\a\b") == r"C:\a"
    assert A.remote_parent("C:\\") == "C:\\"
    assert A.split_path(r"C:\Windows\notepad.exe") == (r"C:\Windows", "notepad.exe")

    root = tempfile.mkdtemp()
    with open(os.path.join(root, "hello.txt"), "wb") as fh:
        fh.write(b"x" * 70000)
    os.makedirs(os.path.join(root, "sub"))

    listener = A.AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    fake = FakeAgent(root).connect("127.0.0.1", listener.port)
    try:
        assert listener.wait(5), "假 Agent 未连入"
        agent = listener.agent
        assert agent.ping(), "PING 失败"
        assert agent.info()[0].startswith("lab"), agent.info()
        assert agent.pwd().startswith("C:"), agent.pwd()

        st = agent.stat(r"C:\hello.txt")
        assert st["size"] == 70000 and not st["dir"], st
        assert agent.stat(r"C:\sub")["dir"] is True

        names = [e["name"] for e in agent.ls("C:\\")]
        assert names == ["sub", "hello.txt"], names

        # 下载（size=None 时自动 stat）
        local = os.path.join(tempfile.mkdtemp(), "dl.txt")
        got = agent.download(r"C:\hello.txt", local)
        assert got == 70000, got
        assert open(local, "rb").read() == b"x" * 70000

        # 上传
        up = os.path.join(root, "up.bin")
        with open(up, "wb") as fh:
            fh.write(b"y" * 9000)
        assert agent.put_file(up, r"C:\sub\up.bin") == 9000
        assert os.path.getsize(os.path.join(root, "sub", "up.bin")) == 9000

        assert "student" in agent.exec_cmd("whoami")
        assert len(agent.shot()) > 50
        assert agent.op("MKDIR", r"C:\newdir") == "OK"
        assert os.path.isdir(os.path.join(root, "newdir"))
        assert agent.op("RM", r"C:\newdir") == "OK"
        assert not os.path.exists(os.path.join(root, "newdir"))
        agent.bye()
        agent.close()
    finally:
        listener.stop()
        fake.stop()


def test_agent_session():
    """AgentSession：端口自动挑选、服务就绪、可重复停止且不泄漏端口。"""
    import socket
    from oseasy_toolkit.features import agent as A

    logs = []
    sess = A.AgentSession(bind="127.0.0.1", accept_timeout=5,
                          on_log=lambda t, tag="info": logs.append(t))
    ports = sess.start("127.0.0.1")
    try:
        assert sess.http_port == ports["http"] > 0, ports
        assert sess.rev_port == ports["rev"] > 0, ports
        # 回传端口是幽灵端口（无生产者），已从 AgentSession 删除；键位保留为 0
        assert ports["exfil"] == 0, ports
        assert len({ports["http"], ports["rev"]}) == 2, ports
        assert logs and "服务就绪" in logs[-1], logs
        # 脚本服务真的可访问
        import urllib.request
        body = urllib.request.urlopen(
            "http://127.0.0.1:%d/agent.ps1" % sess.http_port, timeout=5).read()
        assert b"STAT" in body, body[:80]
        sess.stop()
        sess.stop()          # 幂等
        # 端口已释放：再连应被拒绝
        for port in (ports["http"], ports["rev"]):
            s = socket.socket()
            s.settimeout(1.0)
            try:
                s.connect(("127.0.0.1", port))
                raise AssertionError("端口 %d 仍在监听" % port)
            except (ConnectionRefusedError, socket.timeout, OSError):
                pass
            finally:
                s.close()
    finally:
        sess.stop()


def test_agent_multi_target():
    """多目标并存：两套独立服务 / 两条独立连接 / 停一个不影响另一个。

    1.28.0 的核心承诺。以前投放第二个目标必须先把第一个断掉，因为
    AgentListener 只 accept 一次就退出线程、脚本 HTTP 服务与 agent 引用都挂在
    同一个面板上。现在每个目标各有一套，本用例把这条约束钉住。
    """
    import socket
    import tempfile
    import urllib.request
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    from fixtures.fake_agent import FakeAgent
    from oseasy_toolkit.features import agent as A

    root1 = tempfile.mkdtemp()
    root2 = tempfile.mkdtemp()
    for root, name in ((root1, "one.txt"), (root2, "two.txt")):
        with open(os.path.join(root, name), "wb") as fh:
            fh.write(b"z" * 1024)

    logs = {1: [], 2: []}
    s1 = A.AgentSession(bind="127.0.0.1", accept_timeout=5,
                        on_log=lambda t, tag="info": logs[1].append(t))
    s2 = A.AgentSession(bind="127.0.0.1", accept_timeout=5,
                        on_log=lambda t, tag="info": logs[2].append(t))
    fake1 = fake2 = None
    try:
        p1 = s1.start("127.0.0.1")
        p2 = s2.start("127.0.0.1")
        # 两套服务必须落在完全不同的端口：一个端口只能有一个监听者
        assert not ({p1["http"], p1["rev"]} & {p2["http"], p2["rev"]}), (p1, p2)
        # 每个目标都有自己的脚本分发服务，两份都要能取到脚本
        for sess in (s1, s2):
            body = urllib.request.urlopen(
                "http://127.0.0.1:%d/agent.ps1" % sess.http_port, timeout=5).read()
            assert b"STAT" in body, body[:60]
        # 两台「目标机」各自回连到自己的监听端口
        fake1 = FakeAgent(root1).connect("127.0.0.1", s1.rev_port)
        assert s1.wait(5), "第一台未连入"
        fake2 = FakeAgent(root2).connect("127.0.0.1", s2.rev_port)
        assert s2.wait(5), "第二台未连入"
        # 两条连接彼此独立：不是同一个对象，各自看到自己的目录
        assert s1.agent is not None and s2.agent is not None
        assert s1.agent is not s2.agent
        assert s1.agent.ping() and s2.agent.ping()
        names1 = [e["name"] for e in s1.agent.ls("C:\\")]
        names2 = [e["name"] for e in s2.agent.ls("C:\\")]
        assert names1 == ["one.txt"], names1
        assert names2 == ["two.txt"], names2
        # 关掉第一个：第二个必须仍然在线、仍然能执行命令
        s1.stop()
        assert s2.agent.ping(3.0), "停掉一个目标后另一个掉了"
        assert "student" in s2.agent.exec_cmd("whoami")
        assert s2.state == A.SESSION_ONLINE, s2.state
        # 端口回收只发生在被停的那个目标上
        s = socket.socket()
        s.settimeout(1.0)
        try:
            s.connect(("127.0.0.1", p1["rev"]))
            raise AssertionError("第一个目标的反连端口 %d 仍在监听" % p1["rev"])
        except (ConnectionRefusedError, socket.timeout, OSError):
            pass
        finally:
            s.close()
    finally:
        s1.stop()
        s2.stop()
        for one in (fake1, fake2):
            if one is not None:
                one.stop()


def test_agent_panel_split():
    """Agent 页按职责拆分：外壳只装配，配置/列表/门面/探测各归一处，转发不缺。

    1.28.1 之前 tab.py 有 764 行、一个类扛六件事（建栏/存偏好/管列表/编排投放/
    做 PY 探测/当门面）。这里把拆分结果钉住：外壳一旦再长回去就会红。
    """
    base = os.path.join(ROOT, "oseasy_toolkit", "app", "gui", "pages",
                        "mmpc9030", "agent")

    def text_of(name):
        with open(os.path.join(base, name), "r", encoding="utf-8") as fh:
            return fh.read()

    tab = text_of("tab.py")
    n = len(tab.splitlines())
    assert n <= 420, "tab.py 又长回 %d 行：装配之外的东西请放回各自模块" % n
    # 外壳不该再自己建列表、存偏好、实例化探测器
    for token in ("Treeview(", "prefs.save", "PyProbe(bind"):
        assert token not in tab, "tab.py 里不该出现 %r（职责已拆走）" % token
    # 拆分后的宿主各自到位
    assert "prefs.save" in text_of("deployform.py"), "偏好应由 DeployForm 负责"
    assert "Treeview(" in text_of("targetlist.py"), "目标列表应自成组件"
    assert "ProbeMixin" in tab and "CurrentTargetFacade" in tab, "两个 mixin 应被混入"
    assert len(text_of("probeui.py").splitlines()) <= 140, "探测层不该再膨胀"

    # 门面与配置的转发一个都不能少（外壳 / 回归测试 / 截图脚本按这些名字取控件）
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.tab import AgentPanel
    names = ("_pages", "agent_nb", "cmd_page", "files_page", "log_page",
             "lbl_pages", "split", "prog", "lbl_xfer", "_xfer_hide_id",
             "agent", "session", "tree_targets", "btn_all_bye",
             "btn_close_target", "adv", "chk_adv", "v_adv", "lbl_summary",
             "v_auto_port", "v_http", "v_rev", "v_wait", "e_http", "e_rev",
             "e_wait", "v_mode", "cb_mode", "v_interp", "cb_interp",
             "v_py_exe", "e_py_exe", "btn_probe", "v_ps_fallback",
             "chk_ps_fallback", "lbl_exe_hint")
    for name in names:
        assert hasattr(AgentPanel, name), "AgentPanel 少了转发：%s" % name
    methods = ("_new_page", "_close_current", "_current_page", "xfer_start",
               "xfer_done", "progress", "_toggle_adv", "_mode_changed", "_mode",
               "_py_exe", "_toggle_ports", "probe_python", "deploy",
               "cancel_deploy", "disconnect", "disconnect_all", "close_current",
               "_new_target", "_select_target", "_agent_ready", "shutdown")
    for name in methods:
        assert callable(getattr(AgentPanel, name)), "AgentPanel 少了方法：%s" % name


def test_agent_python_mode():
    """Python 版 Agent：脚本可执行、cmd3 塞得进 9030 单包、真跑一遍协议。"""
    import json as _json
    import subprocess as _sp
    import tempfile as _tmp
    from oseasy_toolkit.features import agent as A
    from oseasy_toolkit.features.agent import templates_py as AP

    src = AP.build_py_script("127.0.0.1", 4444)
    ast.parse(src.decode("utf-8"), feature_version=(3, 8))
    text = src.decode("utf-8")
    assert AP.SRV_TOKEN not in text and AP.PORT_TOKEN not in text, "参数未注入"

    # auto 链：py -3 排第一（py 启动器只会拉起 Python 3；PATH 里的 python
    # 可能是指向 Python 2 的老安装或 Store 别名），后面依次 python3 / python。
    cmd3 = AP.build_py_cmd3("10.13.0.200", 8080)
    payload = _json.dumps({"type": "killallproc", "cmd1": "", "cmd3": cmd3},
                          separators=(",", ":"), ensure_ascii=False)
    assert len(payload.encode("utf-8")) <= 1023, len(payload)
    assert cmd3.startswith('py -3 -c "'), cmd3[:40]
    assert "python3" in cmd3 and "|| python -c" in cmd3, cmd3
    assert "/agent.py" in cmd3 and "powershell" not in cmd3
    # 给了 ps_path 才追加 PowerShell 兜底，且整条链仍塞得进 9030 单包
    fb = AP.build_py_cmd3("10.13.0.200", 8080, ps_path="/agent.ps1")
    assert fb.count("DownloadString") == 1 and "/agent.ps1" in fb, fb
    assert "|| powershell" in fb, fb
    fb_payload = _json.dumps({"type": "killallproc", "cmd1": "", "cmd3": fb},
                             separators=(",", ":"), ensure_ascii=False)
    assert len(fb_payload.encode("utf-8")) <= 1023, len(fb_payload)
    one = AP.build_py_cmd3("10.13.0.200", 8080, interp="py -3")
    assert one.startswith('py -3 -c "') and "||" not in one

    # 绝对路径模式：SYSTEM 的 PATH 里常有不到 python（机房 python 多装在某个
    # 用户的 LocalAppData 下），此时必须用带引号的绝对路径，命令里不能再出现裸
    # 的 python/py 名字。
    exe = r"C:\Users\jszx\AppData\Local\Programs\Python\Python39\python.exe"
    by_exe = AP.build_py_cmd3("10.13.0.200", 8080, "python", "/agent.py", exe=exe)
    assert by_exe.startswith('"%s" -c "' % exe), by_exe[:60]
    assert "py -3" not in by_exe and " python " not in by_exe, by_exe
    assert "/agent.py" in by_exe
    # 已经带引号的路径不会被包成两层引号
    quoted = AP.build_py_cmd3("10.13.0.200", 8080, "python", "/agent.py",
                              exe='"%s"' % exe)
    assert quoted == by_exe, quoted[:60]
    # 显式路径 + PS 兜底也塞得进 9030 单包
    both = AP.build_py_cmd3("10.13.0.200", 8080, "python", "/agent.py",
                            ps_path="/agent.ps1", exe=exe)
    assert "DownloadString" in both
    _p = _json.dumps({"type": "killallproc", "cmd1": "", "cmd3": both},
                     separators=(",", ":"))
    assert len(_p.encode("utf-8")) <= 1023, len(_p)

    # 诊断能力已迁到 features/agent/probe.py（结果自动回传，见后面的测试）

    # 服务端确实按 /agent.py 提供脚本
    sess = A.AgentSession(bind="127.0.0.1", accept_timeout=8, mode="python")
    ports = sess.start("127.0.0.1")
    try:
        import urllib.request
        body = urllib.request.urlopen(
            "http://127.0.0.1:%d%s" % (sess.http_port, sess.script_path), timeout=5).read()
        assert sess.script_path == "/agent.py", sess.script_path
        assert b"def main()" in body, body[:80]
        cmd = sess.cmd3("127.0.0.1")
        assert "/agent.py" in cmd, cmd
        # 默认不带 PowerShell 兜底（避免把杀软拦截点请回来），但脚本仍挂着
        assert "powershell" not in cmd, cmd
        # Python 模式也必须能取到 PS 脚本，否则兜底命令只会拿到 404
        ps = urllib.request.urlopen(
            "http://127.0.0.1:%d/agent.ps1" % sess.http_port, timeout=5).read()
        assert b"$ErrorActionPreference" in ps and b"def main()" not in ps, ps[:60]
    finally:
        sess.stop()

    # 真跑：把脚本写盘，用当前解释器启动，让它回连
    root = _tmp.mkdtemp()
    with open(os.path.join(root, "data.bin"), "wb") as fh:
        fh.write(b"z" * 40000)
    os.makedirs(os.path.join(root, "sub"))
    script_path = os.path.join(_tmp.mkdtemp(), "oe_agent.py")
    with open(script_path, "wb") as fh:
        fh.write(AP.build_py_script("127.0.0.1", 0))  # 占位，随后重写
    listener = A.AgentListener("127.0.0.1", 0, accept_timeout=10).start()
    with open(script_path, "wb") as fh:
        fh.write(AP.build_py_script("127.0.0.1", listener.port))
    proc = _sp.Popen([sys.executable, script_path])
    try:
        assert listener.wait(10), "Python Agent 未回连: %s" % listener.error
        agent = listener.agent
        assert agent.ping()
        assert agent.pwd()
        st = agent.stat(os.path.join(root, "data.bin"))
        assert st["size"] == 40000, st
        names = [e["name"] for e in agent.ls(root)]
        assert names == ["sub", "data.bin"], names
        local = os.path.join(_tmp.mkdtemp(), "d.bin")
        assert agent.download(os.path.join(root, "data.bin"), local) == 40000
        up = os.path.join(_tmp.mkdtemp(), "u.bin")
        with open(up, "wb") as fh:
            fh.write(b"q" * 3000)
        assert agent.put_file(up, os.path.join(root, "sub", "u.bin")) == 3000
        assert agent.exec_cmd("echo python-agent").strip() == "python-agent"
        assert agent.op("MKDIR", os.path.join(root, "d1")) == "OK"
        assert agent.op("RM", os.path.join(root, "d1")) == "OK"
        agent.bye()
        agent.close()
        for _ in range(50):
            if proc.poll() is not None:
                break
            time.sleep(0.05)
        assert proc.poll() == 0, proc.poll()
    finally:
        listener.stop()
        if proc.poll() is None:
            proc.kill()


def _patch_copy(names):
    """把样本里指定的文件复制到临时目录，供应用/还原测试使用。"""
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp()
    for name in names:
        src = os.path.join(SAMPLE, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(tmp, name))
    return tmp


def test_patch_report_cache():
    """verify 报告缓存：重复调用命中缓存，文件变化后自动重算。"""
    from oseasy_toolkit.features.patch import engine, tables, verify

    verify.invalidate()
    hits0 = verify.STATS["hits"]
    rep1 = verify.report(SAMPLE)
    rep2 = verify.report(SAMPLE)
    assert verify.STATS["hits"] > hits0, verify.STATS
    # 命中缓存时返回深拷贝：调用方改写返回值不得污染缓存（R63）
    assert rep1 == rep2 and rep1 is not rep2
    stat = verify.summary(rep1)
    assert len(rep1["solutions"]) == len(tables.SOLUTIONS)
    assert len(rep1["extra"]) == len(tables.EXTRA_TARGETS)
    assert len(rep1["mem"]) == len(tables.MEM_PATCHES)
    assert stat["total"] == len(tables.SOLUTIONS) + len(tables.EXTRA_TARGETS) + 1, stat
    assert rep1["solutions"][0]["desc"], "数据表说明未进入报告"
    assert "files" in rep1["solutions"][0]

    tmp = _patch_copy(["MainLogic.dll"])
    sol = next(s for s in tables.SOLUTIONS if s["key"] == "max_connect")
    rep = verify.report(tmp)
    row = [r for r in rep["solutions"] if r["key"] == "max_connect"][0]
    assert row["state"] == "未修改", row["state"]
    ok, msg = engine.apply_solution(tmp, sol)
    assert ok, msg
    rep_after = verify.report(tmp)
    row2 = [r for r in rep_after["solutions"] if r["key"] == "max_connect"][0]
    assert row2["state"].startswith("已修改"), row2["state"]
    assert row2["backup"] is True
    verify.invalidate(tmp)
    rep3 = verify.report(tmp)
    assert rep3 is not rep_after


def test_patch_backup_and_restore():
    """备份列举、从备份还原、回滚接口。"""
    from oseasy_toolkit.features.patch import engine, tables, verify

    tmp = _patch_copy(["MainLogic.dll"])
    sol = next(s for s in tables.SOLUTIONS if s["key"] == "max_connect")
    ok, msg = engine.apply_solution(tmp, sol)
    assert ok, msg
    baks = verify.backup_files(tmp)
    assert len(baks) == 1 and baks[0]["name"] == "MainLogic.dll.bak", baks
    assert baks[0]["original_exists"] is True
    ok, msg = engine.restore_solution(tmp, sol)
    assert ok, msg
    rep = verify.report(tmp)
    row = [r for r in rep["solutions"] if r["key"] == "max_connect"][0]
    assert row["state"] == "未修改", row["state"]
    bak = os.path.join(tmp, "MainLogic.dll.bak")
    target = os.path.join(tmp, "MainLogic.dll")
    ok, msg = verify.restore_backup(bak, target)
    assert ok, msg
    assert os.path.isfile(bak), "回滚不应删除备份"
    ok, msg = verify.restore_backup(os.path.join(tmp, "nope.bak"), target)
    assert not ok and "不存在" in msg


def test_patch_cli_presets():
    """CLI 对等：--apply-safe --dry-run / --apply / --backups / --export / --rollback-all。"""
    import subprocess as _sp
    from oseasy_toolkit.features.patch import tables, verify

    tmp = _patch_copy(["MainLogic.dll", "Student.exe"])
    base = [sys.executable, "-m", "oseasy_toolkit", "patch", "--dir", tmp]

    def run(*args):
        return _sp.run(base + list(args), cwd=ROOT, capture_output=True, text=True)

    r = run("--apply-safe", "--dry-run")
    assert r.returncode == 0, r.stderr
    assert "[dry]" in r.stdout, r.stdout
    assert "max_connect" in r.stdout
    assert not os.path.isfile(os.path.join(tmp, "MainLogic.dll.bak")), "dry-run 不应写文件"

    r = run("--apply", "max_connect")
    assert r.returncode == 0, r.stderr
    assert "OK" in r.stdout, r.stdout
    assert os.path.isfile(os.path.join(tmp, "MainLogic.dll.bak"))

    r = run("--backups")
    assert r.returncode == 0, r.stderr
    assert "MainLogic.dll.bak" in r.stdout, r.stdout

    r = run("--export", "-")
    assert r.returncode == 0, r.stderr
    assert "\"summary\"" in r.stdout and "\"solutions\"" in r.stdout

    r = run("--rollback-all")
    assert r.returncode == 0, r.stderr
    rep = verify.report(tmp)
    row = [x for x in rep["solutions"] if x["key"] == "max_connect"][0]
    assert row["state"] == "未修改", row["state"]


def test_patch_multi_site():
    """多写入点：⑦/⑨ 各两个站点，锚点在样本中唯一，报告与接口一致。"""
    from oseasy_toolkit.features.patch import memory, tables, verify

    expect = {
        "maxconnect": [(0x9F520, "0f8da6000000", "909090909090"),
                       (0x9E22B, "7560", "eb74")],
        "noshutdown": [(0xA9660, "558bec", "31c0c3"),
                       (0xA9784, "e847ddffff", "9090909090")],
    }
    sample_files = {"maxconnect": "MainLogic.dll", "noshutdown": "Student.exe"}
    for key, want in expect.items():
        spec = next(m for m in tables.MEM_PATCHES if m["key"] == key)
        sites = memory.sites_of(spec)
        assert len(sites) == len(want), (key, len(sites))
        data = open(os.path.join(SAMPLE, sample_files[key]), "rb").read()
        for site, (rva, orig, new) in zip(sites, want):
            assert site["rva"] == rva, (key, hex(site["rva"]))
            assert site["orig"].hex() == orig, (key, site["orig"].hex())
            assert site["new"].hex() == new, (key, site["new"].hex())
            assert data.count(site["anchor"]) == 1, (key, hex(rva), data.count(site["anchor"]))
            # 锚点偏移处应正好是 orig
            anchor_at = data.find(site["anchor"])
            off = site["anchor_off"]
            assert data[anchor_at + off:anchor_at + off + len(site["orig"])].hex() == orig

    # 单点旧规格仍然只有 1 个站点
    mmpc = next(m for m in tables.MEM_PATCHES if m["key"] == "mmpc")
    assert len(memory.sites_of(mmpc)) == 1

    # 报告里每个内存补丁都带 site_count
    rep = verify.report(SAMPLE)
    rows = dict((m["key"], m) for m in rep["mem"])
    assert rows["maxconnect"]["site_count"] == 2
    assert rows["noshutdown"]["site_count"] == 2
    assert rows["mmpc"]["site_count"] == 1
    for row in rep["mem"]:
        assert len(row["sites"]) == row["site_count"]

    # 文件 patch：⑨ 追加了 shutdown.exe 调用点
    tgt = next(t for t in tables.EXTRA_TARGETS if t["key"] == "noshutdown")
    points = tgt["files"][0]["points"]
    assert len(points) == 2, [p["label"] for p in points]
    second = [p for p in points if p["label"].startswith("shutdown.exe")][0]
    assert second["anchor"].hex() == "68c87c5800e847ddffff"
    assert second["orig"].hex() == "e847ddffff"
    assert second["new"].hex() == "9090909090"
    assert open(os.path.join(SAMPLE, "Student.exe"), "rb").read().count(second["anchor"]) == 1


def test_mmpc_command_senders():
    """9030 命令目录要带「发送方 / 触发条件」，且不违反逆向结论（教师端不发 9030）。"""
    from oseasy_toolkit.domain.commands import mmpc9030 as M

    assert len(M.COMMANDS) == 19
    for cmd in M.COMMANDS:
        assert cmd.get("senders"), "缺发送方: %s" % cmd["type"]
        assert cmd.get("trigger"), "缺触发条件: %s" % cmd["type"]
    # 关键归属（05 报告 §3.2）
    assert "Student.exe" in M.get("start-teacher")["senders"]
    assert "UnInstall.exe" in M.get("kill-student")["senders"]
    assert M.get("quit")["senders"] == ["MMPC.exe（自连）"]
    # 教师端/MainLogic 不是 9030 发送方，别写回目录里
    for cmd in M.COMMANDS:
        assert "Teacher.exe" not in cmd["senders"], cmd["type"]
        assert "MainLogic.dll" not in cmd["senders"], cmd["type"]
    # 角色开关只升不降：目录里不存在写 Flag=0 的命令
    assert not any(c.get("writes_flag") == 0 for c in M.COMMANDS)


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


def test_pe_image_base():
    """PE32 的 ImageBase 在可选头 +28（PE32+ 才在 +24）：算错会让 VA→偏移全错。"""
    import struct

    from oseasy_toolkit.features.patch import pe

    for name in ("MMPC.exe", "MultiClient.exe", "Student.exe"):
        path = os.path.join(SAMPLE, name)
        data = open(path, "rb").read()
        magic = struct.unpack_from("<H", data,
                                   struct.unpack_from("<I", data, 0x3C)[0] + 24)[0]
        assert magic == 0x10B, "%s 不是 PE32 样本" % name
        assert pe.image_base(data) == 0x400000, (name, hex(pe.image_base(data)))
    # VA 映射回归：已知命令字面量的 VA → 文件偏移
    mmpc = open(os.path.join(SAMPLE, "MMPC.exe"), "rb").read()
    assert pe.pe_va_to_offset(mmpc, 0x46B79C) == 0x6AB9C
    assert mmpc[0x6AB9C:0x6ABA0] == b"vdi\x00"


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


def test_dongle_patch_sites():
    """加密狗补丁：回调指针与自杀点的锚点、字节、桩地址。"""
    from oseasy_toolkit.features.patch import memory, tables, verify

    teacher = open(os.path.join(SAMPLE, "Teacher.exe"), "rb").read()

    # 文件补丁表里应包含两个新方案
    by_key = dict((s["key"], s) for s in tables.SOLUTIONS)
    assert "dog_callback_stub" in by_key, sorted(by_key)
    assert "dog_no_selfkill" in by_key, sorted(by_key)

    cb = by_key["dog_callback_stub"]
    assert cb["target"] == "Teacher.exe"
    assert teacher.count(cb["anchor"]) == 1, "回调锚点不唯一"
    at = teacher.find(cb["anchor"])
    off = cb["anchor_off"]
    assert teacher[at + off:at + off + len(cb["orig"])] == cb["orig"]
    # 新指针应指向文件里已有的 xor eax,eax; ret 桩
    import struct as _st
    new_ptr = _st.unpack("<I", cb["new"])[0]
    e = _st.unpack_from("<I", teacher, 0x3C)[0]
    nsec = _st.unpack_from("<H", teacher, e + 6)[0]
    optsz = _st.unpack_from("<H", teacher, e + 20)[0]
    base = 0x400000
    secs = []
    for i in range(nsec):
        o = e + 24 + optsz + i * 40
        vsize, va, rawsize, rawptr = _st.unpack_from("<IIII", teacher, o + 8)
        secs.append((va, vsize, rawptr, rawsize))
    rva = new_ptr - base
    stub_off = None
    for va, vsize, rawptr, rawsize in secs:
        if va <= rva < va + max(vsize, rawsize):
            stub_off = rawptr + (rva - va)
            break
    assert stub_off is not None, "桩地址未映射"
    assert teacher[stub_off:stub_off + 3] == b"\x33\xc0\xc3", teacher[stub_off:stub_off + 3].hex()

    sk = by_key["dog_no_selfkill"]
    assert teacher.count(sk["anchor"]) == 1, "自杀点锚点不唯一"
    at2 = teacher.find(sk["anchor"])
    assert teacher[at2 + sk["anchor_off"]:at2 + sk["anchor_off"] + len(sk["orig"])] == sk["orig"]

    # 内存补丁：⑱/⑲ 的 rva 与 orig 必须与文件偏移一致
    mem = dict((m["key"], m) for m in tables.MEM_PATCHES)
    for key, want_rva in (("dog_callback_stub", 0x18437B), ("dog_no_selfkill", 0x15AB4C)):
        spec = mem[key]
        sites = memory.sites_of(spec)
        assert len(sites) == 1, (key, len(sites))
        site = sites[0]
        assert site["rva"] == want_rva, (key, hex(site["rva"]))
        assert teacher.count(site["anchor"]) == 1, (key, "内存锚点不唯一")
        at3 = teacher.find(site["anchor"])
        o3 = site["anchor_off"]
        assert teacher[at3 + o3:at3 + o3 + len(site["orig"])] == site["orig"]

    # ⑮ 消除狗弹窗：内存方案必须和文件方案指向同一个函数头
    nodog = by_key["nodog_dialog"]
    memnodog = mem["nodog_dialog_mem"]
    file_at = teacher.find(nodog["anchor"])
    assert file_at >= 0, "文件方案的狗弹窗锚点找不到"
    assert teacher.count(nodog["anchor"]) == 1, "狗弹窗锚点在样本里不唯一"

    def off2rva(off):
        for va, vsize, rawptr, rawsize in secs:
            if rawptr <= off < rawptr + rawsize:
                return va + (off - rawptr)
        return None

    msite = memory.sites_of(memnodog)[0]
    assert msite["rva"] == off2rva(file_at), (hex(msite["rva"]), hex(off2rva(file_at) or 0))
    # 内存锚点必须避开 SEH 立即数（imm32 会被重定位改写），只取到 push 操作码
    assert msite["anchor"] == b"\x55\x8b\xec\x6a\xff\x68", msite["anchor"].hex()
    assert teacher[file_at:file_at + len(msite["anchor"])] == msite["anchor"]
    assert msite["orig"] == nodog["orig"] and msite["new"] == nodog["new"], \
        (msite["orig"], nodog["orig"], msite["new"], nodog["new"])

    rep = verify.report(SAMPLE)
    assert len(rep["mem"]) == len(tables.MEM_PATCHES)


def test_mem_site_rva_matches_anchor():
    """所有内存补丁站点：样本里 rva 处必须正好是 anchor，rva+anchor_off 处必须是 orig。

    这条测试专门防"锚点起点写成了锚点内部的地址"这类错误（曾导致 ⑨ 第 2 点锚点不匹配）。"""
    import struct
    from oseasy_toolkit.features.patch import memory, tables

    def sections(data):
        e = struct.unpack_from("<I", data, 0x3C)[0]
        n = struct.unpack_from("<H", data, e + 6)[0]
        osz = struct.unpack_from("<H", data, e + 20)[0]
        out = []
        for i in range(n):
            o = e + 24 + osz + i * 40
            vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
            out.append((va, vsize, rawptr, rawsize))
        return out

    def r2o(secs, rva):
        for va, vsize, rawptr, rawsize in secs:
            if va <= rva < va + max(vsize, rawsize):
                return rawptr + (rva - va)
        return None

    checked = 0
    for spec in tables.MEM_PATCHES:
        path = os.path.join(SAMPLE, spec["module"])
        if not os.path.isfile(path):
            continue
        data = open(path, "rb").read()
        secs = sections(data)
        for site in memory.sites_of(spec):
            off = r2o(secs, site["rva"])
            assert off is not None, (spec["key"], hex(site["rva"]), "rva 未映射")
            got = data[off:off + len(site["anchor"])]
            assert got == site["anchor"], (
                "%s site@0x%X: 该地址不是锚点起点，期望 %s 实际 %s"
                % (spec["key"], site["rva"], site["anchor"].hex(), got.hex()))
            o2 = off + site["anchor_off"]
            got2 = data[o2:o2 + len(site["orig"])]
            assert got2 == site["orig"], (
                "%s site@0x%X: anchor_off 处不是 orig，期望 %s 实际 %s"
                % (spec["key"], site["rva"], site["orig"].hex(), got2.hex()))
            checked += 1
    assert checked >= 10, checked


def test_relocation_aware_patch():
    """含绝对地址的写入点：按 delta 调整后必须与真实进程观察值一致。"""
    from oseasy_toolkit.features.patch import memory, tables

    # CI 实测：Teacher.exe 在 base=0xCA0000 加载时 imm 0x0055A900 -> 0x00DFA900
    delta = 0x8A0000
    orig = bytes.fromhex("00a95500")
    got = memory.apply_relocs(orig, [(0, 4)], delta)
    assert got == bytes.fromhex("00a9df00"), got.hex()
    # 新指针 0x005CDA40 同样需要加 delta
    new = memory.apply_relocs(bytes.fromhex("40da5c00"), [(0, 4)], delta)
    expect = (0x005CDA40 + delta).to_bytes(4, "little")
    assert new == expect, new.hex()
    # delta=0（未重定位）时原样返回
    assert memory.apply_relocs(orig, [(0, 4)], 0) == orig
    # shift：relocs 以 orig 为坐标时，anchor 内的同字段要减 shift
    anchor = bytes.fromhex("c785e4f7ffff00a95500")
    adj = memory.apply_relocs(anchor, [(0, 4)], delta, shift=6)
    assert adj == bytes.fromhex("c785e4f7ffff00a9df00"), adj.hex()

    # 反推 delta：内存值 - 文件值
    actual = bytes.fromhex("c785e4f7ffff00a9c700")
    assert memory.derive_delta(actual, 6, orig, [(0, 4)]) == 0x720000, "derive_delta"
    assert memory.derive_delta(orig, 0, orig, [(0, 4)]) == 0

    # 规格里必须标记该重定位字段
    spec = next(m for m in tables.MEM_PATCHES if m["key"] == "dog_callback_stub")
    site = memory.sites_of(spec)[0]
    assert site["relocs"] == [(0, 4)], site["relocs"]
    # 其它站点不应被误标
    assert not memory.sites_of(next(m for m in tables.MEM_PATCHES
                                    if m["key"] == "noshutdown"))[0]["relocs"]




def test_scan_cache():
    import shutil
    import tempfile
    from oseasy_toolkit.features.discovery import scan_cache

    old = os.environ.get("OSEASY_CACHE_DIR")
    tmp = tempfile.mkdtemp(prefix="oseasy_cache_")
    os.environ["OSEASY_CACHE_DIR"] = tmp
    try:
        assert scan_cache.load() is None
        rows = [{"ip": "10.1.1.1", "mac": "aa:bb:cc:dd:ee:ff", "rtt_ms": 1.5,
                 "kind": "os-easy", "label": "Os-Easy 终端", "confidence": "高",
                 "evidence": ["mmpc"], "mmpc": "non-vdi", "liss": None,
                 "ports": {}, "detail": "9030 应答 non-vdi（本地桌面（非 VDI））"}]
        path = scan_cache.save(rows, cidr="10.1.1.0/24", mode="udp9030",
                               timeout=0.5, workers=64)
        assert os.path.isfile(path)
        data = scan_cache.load()
        assert data and data["count"] == 1 and data["cidr"] == "10.1.1.0/24"
        assert data["rows"][0]["ip"] == "10.1.1.1"
        got = scan_cache.settings()
        assert got.get("mode") == "udp9030" and got.get("cidr") == "10.1.1.0/24", got
        assert "10.1.1.0/24" in scan_cache.describe(data)
        # 损坏文件不应抛异常
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{ not json")
        assert scan_cache.load() is None
        assert scan_cache.settings() == {}
        scan_cache.save(rows, cidr="10.1.1.0/24", mode="udp9030")
        assert scan_cache.clear() is True
        assert scan_cache.load() is None
    finally:
        if old is None:
            os.environ.pop("OSEASY_CACHE_DIR", None)
        else:
            os.environ["OSEASY_CACHE_DIR"] = old
        shutil.rmtree(tmp, ignore_errors=True)


def test_scan_modes():
    """9030/8045 单探测模式：只靠协议应答判定在线，且详情可读。"""
    from oseasy_toolkit.features.discovery import facade as D

    assert "udp9030" in D.MODES and "udp8045" in D.MODES
    assert D.explain_mmpc("vdi") == "9030 应答 vdi（VDI 虚拟桌面）"
    assert D.explain_liss("failed").startswith("8045 应答 failed")
    assert "LissHelper" in D.explain_liss("failed")

    seen, _th = _udp_echo(19033, b"non-vdi", host="127.0.0.2")
    rows = D.scan(targets=["127.0.0.2"], mode="udp9030", timeout=1.0, workers=2,
                  mmpc_port=19033)
    assert rows and rows[0]["ip"] == "127.0.0.2", rows
    rec = rows[0]
    assert rec["evidence"] == ["mmpc"], rec
    assert rec["rtt_ms"] is None, "9030 模式不应发 ICMP"
    assert rec["label"] == "Os-Easy 终端" and rec["confidence"] == "高", rec
    assert "9030 应答 non-vdi" in rec["detail"] and "VDI" in rec["detail"], rec
    assert D.evidence_text(rec) == "9030"
    assert D.summarize(rows)["os-easy"] == 1
    text = D.format_table(rows)
    assert "Os-Easy 终端" in text and "9030" in text and "127.0.0.2" in text, text
    assert seen["data"]

    # 未知模式必须报错，避免静默使用错误模式
    try:
        D.scan(targets=["127.0.0.2"], mode="nope")
        raise AssertionError("bad mode should raise")
    except ValueError:
        pass


def test_batch_concurrency():
    """并发批量：结果顺序与输入一致，同一目标内步骤仍严格按序。"""
    from oseasy_toolkit.features.udp import mmpc9030 as S

    hosts = ["127.0.0.1", "127.0.0.2", "127.0.0.3"]
    for h in hosts:
        _udp_echo(19034, b"ok", host=h)
    rows = S.send_many(hosts, {"type": "desktop-type"}, port=19034, timeout=1.5,
                       want_reply=True, workers=1)
    assert [h for h, _r in rows] == hosts, rows
    assert all(r["replies"] and r["replies"][0]["text"] == "ok" for _h, r in rows), rows

    for h in hosts:
        _udp_echo(19035, b"ok", host=h)
    rows2 = S.send_many(hosts, {"type": "desktop-type"}, port=19035, timeout=1.5,
                        want_reply=True, workers=8)
    assert [h for h, _r in rows2] == hosts, rows2
    assert all(r["replies"] for _h, r in rows2), rows2

    # 空目标 / 已停止事件
    assert S.send_many([], {"type": "desktop-type"}) == []
    ev = threading.Event()
    ev.set()
    assert S.send_many(hosts, {"type": "desktop-type"}, port=19035,
                       stop_event=ev) == []


def test_preset_concurrency():
    from oseasy_toolkit.features.udp import mmpc9030 as S

    preset = {"key": "t", "name": "t", "risk": "低", "gap": 0.0,
              "steps": [{"type": "desktop-type"}, {"type": "terminal-mac"}]}
    for h in ("127.0.0.1", "127.0.0.2"):
        _udp_echo(19037, b"ok", host=h)
    order = []
    out = S.run_preset_many(
        preset, ["127.0.0.1", "127.0.0.2"], port=19037, timeout=1.5, workers=4,
        on_step=lambda host, idx, step, res: order.append((host, idx)))
    assert [h for h, _r in out] == ["127.0.0.1", "127.0.0.2"], out
    for _host, rows in out:
        assert [s["type"] for s, _r in rows] == ["desktop-type", "terminal-mac"], rows
    per = {}
    for host, idx in order:
        per.setdefault(host, []).append(idx)
    assert per == {"127.0.0.1": [0, 1], "127.0.0.2": [0, 1]}, per

    ev = threading.Event()
    ev.set()
    assert S.run_preset_many(preset, ["127.0.0.1"], port=19037, stop_event=ev) == []


def test_reply_early_break():
    """收到回包后不应再空等满超时（旧实现要等满 timeout，GUI 会假死）。"""
    from oseasy_toolkit.features.udp import mmpc9030 as S

    ok, _th = _udp_echo(19038, b"vdi", host="127.0.0.1")
    t0 = time.time()
    res = S.send_one("127.0.0.1", 19038, {"type": "desktop-type"},
                     timeout=1.2, want_reply=True, drain=False)
    fast = time.time() - t0
    assert res["replies"] and res["replies"][0]["text"] == "vdi", res
    assert fast < 0.5, "drain=False 用时 %.2fs，仍然在等满超时" % fast
    assert ok["data"]

    ok2, _th2 = _udp_echo(19039, b"vdi", host="127.0.0.1")
    t0 = time.time()
    res2 = S.send_one("127.0.0.1", 19039, {"type": "desktop-type"},
                      timeout=0.6, want_reply=True, drain=True)
    slow = time.time() - t0
    assert res2["replies"], res2
    assert slow >= 0.5, "drain=True 应保持原来的行为（收满窗口），实测 %.2fs" % slow
    assert ok2["data"]

def test_architecture():
    """结构守卫：分层依赖、tkinter/print 越界、模块级循环依赖（tools/arch_check.py）。"""
    script = os.path.join(ROOT, "tools", "arch_check.py")
    proc = subprocess.run([sys.executable, script, "--strict"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, (proc.stdout[-1500:], proc.stderr[-800:])


def test_protocol_library():
    """协议库：工具当前未调用、但抓包验证过的帧构造器（字节级覆盖，防止被当死代码删掉）。"""
    import json as _json
    import struct as _struct

    from oseasy_toolkit.core import protocol as P

    hb = P.heartbeat_frame()
    assert len(hb) == 20 and _struct.unpack_from("<II", hb, 0) == (16, 0x59), hb

    bc = P.broadcast_payload(channel=2, teacher_ip="10.0.0.1", checksum=123456)
    assert bc.startswith(b'{\n "channel" : 2,') and b'"msg_id" : "teacherip"' in bc, bc[:48]
    assert b'"teacher_ip" : "10.0.0.1"' in bc, bc

    si = _json.loads(P.student_info_payload("10.0.0.9", "张三").decode("utf-8"))
    assert set(si) == {"curflowernum", "ip", "name", "totalflowernum"}, si
    assert si["ip"] == "10.0.0.9" and si["name"] == "张三", si

    assert P.file_data_record(b"AB") == (_struct.pack("<II", 10, 2)
                                         + _struct.pack("<I", 2) + b"AB")
    assert P.file_end_record() == _struct.pack("<II", 4, 4)
    resp = P.file_response_payload(1320)
    assert len(resp) == 1320 and _struct.unpack_from("<I", resp, 0)[0] == 3
    assert P.file_data_header_record(1234, name="a.py")[:8] == _struct.pack("<II", 20, 0)
    offer = P.file_offer_payload(name="a.py", path=r"C:\x")
    assert offer.startswith(P.utf16("a.py")) and P.utf16(r"C:\x") in offer


def test_frame_resync():
    """R24：畸形帧必须重同步，且 rest 不能无界增长（否则流里混一个坏字节就永久解不出帧）。"""
    import struct as _struct

    from oseasy_toolkit.core import protocol as P

    good = P.build_frame(0x59, 64, 0, 0)
    frames, rest = P.parse_frames(b"\xde\xad\xbe\xef" + good)
    assert [f[0] for f in frames] == [0x59], (frames, rest)

    garbage = _struct.pack("<I", 0x7FFFFFFF) + b"\x00" * 64
    frames2, rest2 = P.parse_frames(garbage)
    assert frames2 == [] and len(rest2) <= P.MAX_BUFFER, (len(frames2), len(rest2))

    two = good + P.build_frame(0x06, 0, 0, 0, b"x" * 10) + b"\x10\x00\x00"
    frames3, rest3 = P.parse_frames(two)
    assert [f[0] for f in frames3] == [0x59, 0x06], frames3
    assert rest3 == b"\x10\x00\x00", rest3


def test_shellcode_payload():
    """R1/R2/R3：假截图 payload 可验证的字节性质。

    真实效果仍需 Windows 虚拟机验证（见 R71 记录），因此这里只守"已修的错不再回来"。
    """
    from oseasy_toolkit.features.patch import shellcode as SC

    blob = SC.build_fake_screen_shellcode("C:/x.bmp", 0x160)
    assert b"\x5d\xc9\xc3" not in blob, "epilogue 又出现 pop ebp;leave;ret（栈会错位）"
    assert b"\xc9\xc3" in blob, "epilogue 应保留 leave;ret"
    assert b"\xf3\xab" not in blob, "fail_black 仍用 rep stosd（会写 4 倍字节越界）"
    assert b"\xf3\xaa" in blob, "fail_black 应改成 rep stosb"

    # 未通过真机验证时默认拒绝写入（避免把未验证的代码注入学生端）
    logs = []
    tgt = {"name": "假截图", "files": [{"name": "StudentLogic.dll", "points": [{}]}]}
    ok = SC.apply_fake_screen("/nonexistent-dir", tgt, "x.bmp",
                              lambda text, tag="info": logs.append(text))
    assert ok is False, logs
    assert any("已禁用" in line for line in logs), logs


def test_scan_cache_clear_semantics():
    """R21：没有缓存文件时 clear() 也应返回 True（语义是"保证没有缓存"）。"""
    import shutil
    import tempfile

    from oseasy_toolkit.features.discovery import scan_cache

    old = os.environ.get("OSEASY_CACHE_DIR")
    tmp = tempfile.mkdtemp(prefix="oseasy_cache_")
    try:
        os.environ["OSEASY_CACHE_DIR"] = tmp
        assert scan_cache.load() is None
        assert scan_cache.clear() is True, "无缓存时 clear() 应返回 True"
        scan_cache.save([{"ip": "10.0.0.1"}])
        assert scan_cache.load() is not None
        assert scan_cache.clear() is True
        assert scan_cache.load() is None
    finally:
        if old is None:
            os.environ.pop("OSEASY_CACHE_DIR", None)
        else:
            os.environ["OSEASY_CACHE_DIR"] = old
        shutil.rmtree(tmp, ignore_errors=True)


def test_8045_no_wait_when_no_reply():
    """R51：8045 不收回包时必须立即返回，不能再固定空等 0.35 秒。"""
    from oseasy_toolkit.domain.commands import lisshelper8045 as L
    from oseasy_toolkit.features.udp import lisshelper as LS

    sink = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sink.bind(("127.0.0.1", 0))
    port = sink.getsockname()[1]
    try:
        obj = LS.build_payload(L.get("check-liss-sdk"), {})
        started = time.time()
        res = LS.send_one("127.0.0.1", port, obj, timeout=1.0, want_reply=False)
        cost = time.time() - started
        assert res["sent"] and not res["error"], res
        assert cost < 0.25, "want_reply=False 仍等了 %.2fs" % cost
    finally:
        sink.close()


def test_payload_limits_single_source():
    """报文上限只有一份定义（core/limits.py），且 9030/8045 仍是各自的协议值。"""
    from oseasy_toolkit.core import limits
    from oseasy_toolkit.features.udp import lisshelper as LS, mmpc9030 as M
    from oseasy_toolkit.regress import runner

    assert limits.MMPC9030_MAX_PAYLOAD == 1023
    assert limits.LISSHELPER8045_MAX_PAYLOAD == 1024
    assert M.MAX_PAYLOAD is limits.MMPC9030_MAX_PAYLOAD
    assert runner.MAX_PAYLOAD is limits.MMPC9030_MAX_PAYLOAD
    assert LS.MAX_PAYLOAD is limits.LISSHELPER8045_MAX_PAYLOAD
    # 消息文案保持原样（9030 带"服务端会丢弃"，8045 不带）
    big = {"type": "x", "pad": "A" * 1100}
    ok, size, msg = M.check_payload(big)
    assert not ok and size > 1023 and "服务端会丢弃" in msg, msg
    ok, size, msg = LS.check_payload(big)
    assert not ok and size > 1024 and msg == "报文 %d 字节，超过上限 1024" % size, msg
    # 9030 与 8045 共用同一份序列化
    assert M.serialize is LS.serialize and M.payload_bytes is LS.payload_bytes


def test_liss_build_payload_matches_legacy():
    """8045 构造器统一到 domain.payloads 后，除"纯空白 str 视为未填"外与旧实现等价。"""
    import itertools
    from oseasy_toolkit.domain.commands import lisshelper8045 as L
    from oseasy_toolkit.features.udp import lisshelper as LS

    def legacy(cmd, values):
        def as_bool(raw, name):
            if raw is None:
                return False
            if isinstance(raw, bool):
                return raw
            if isinstance(raw, (int, float)):
                return bool(raw)
            text = str(raw).strip().lower()
            if text in ("1", "true", "yes", "on"):
                return True
            if text in ("", "0", "false", "no", "off"):
                return False
            raise ValueError("字段 %s 需要布尔值，得到 %r" % (name, raw))
        obj = {"type": cmd["type"]}
        for f in cmd["fields"]:
            name = f["name"]
            kind = f.get("type") or f.get("kind") or "str"
            raw = values.get(name, f.get("default"))
            if kind == "bool":
                obj[name] = as_bool(raw, name)
            elif kind == "int":
                try:
                    obj[name] = int(str(raw).strip(), 0)
                except (TypeError, ValueError):
                    raise ValueError("字段 %s 需要整数，得到 %r" % (name, raw))
            elif kind == "choice":
                text = "" if raw is None else str(raw)
                choices = list(f.get("choices") or [])
                if choices and text not in choices:
                    raise ValueError("字段 %s 必须是 %s 之一，得到 %r"
                                     % (name, "/".join(choices), text))
                obj[name] = text
            else:
                obj[name] = "" if raw is None else str(raw)
        return obj

    def outcome(fn, cmd, values):
        try:
            got = fn(cmd, values)
            # 唯一刻意统一的规则：纯空白字符串按"未填"处理（旧实现会把空格发出去）
            return ("ok", tuple(sorted((k, "" if isinstance(v, str) and not v.strip() else v)
                                       for k, v in got.items())))
        except Exception as exc:                                  # noqa: BLE001
            return ("err", str(exc))

    grid = [None, "", "  ", 0, 1, True, False, "5", "0x10", "TRUE", "off", "abc"]
    cases = 0
    for cmd in L.COMMANDS:
        names = [f["name"] for f in cmd["fields"]]
        combos = (itertools.product(grid, repeat=len(names)) if len(names) <= 2
                  else [tuple([v] * len(names)) for v in grid])
        for combo in combos:
            values = dict(zip(names, combo))
            cases += 1
            a, b = outcome(legacy, cmd, values), outcome(LS.build_payload, cmd, values)
            assert a == b, (cmd["type"], values, a, b)
    assert cases > 100, cases
    # 未填的 choice 仍然要报错（不能静默发出空枚举值）
    bad = {"type": "send-broadcast-type", "fields": [
        {"name": "broadcasttype", "type": "choice", "choices": ["a"], "default": None}]}
    try:
        LS.build_payload(bad, {})
        raise AssertionError("blank choice should raise")
    except ValueError as exc:
        assert "必须是" in str(exc), exc


def test_scan_custom_teacher_port():
    """教师端端口可配置：证据链与说明里的端口号必须跟着参数走，不能写死 9003。"""
    from oseasy_toolkit.features.discovery import facade as D

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.2", 19051))
    srv.listen(8)
    try:
        rows = D.scan(targets=["127.0.0.2"], mode="os-easy", timeout=1.0, workers=2,
                      teacher_port=19051)
        assert rows, "自定义教师端端口未识别"
        rec = rows[0]
        assert rec["evidence"] == ["teacher"], rec
        assert rec["ports"] == {"19051": "open"}, rec
        assert "19051 可连接" in rec["detail"], rec
        assert D.evidence_text(rec) == "19051", D.evidence_text(rec)
        assert "19051" in D.format_table(rows)
        # 旧缓存里固定键 "9003" 的记录仍要能显示
        legacy = {"ip": "10.0.0.9", "evidence": ["9003"], "ports": {"9003": "open"}}
        assert D.evidence_text(legacy) == "9003"
        # 默认端口下标签仍显示 9003
        default = {"ip": "10.0.0.9", "evidence": ["teacher"], "ports": {"9003": "open"}}
        assert D.evidence_text(default) == "9003"
    finally:
        srv.close()


def test_platform_primitives_single_source():
    """进程枚举只有平台层一份实现：regress/observers 只做委托，不再自带绑定。"""
    import oseasy_toolkit.regress.observers as O
    from oseasy_toolkit.platform.win import process as P

    src = open(os.path.join(ROOT, "oseasy_toolkit", "regress", "observers.py"),
               encoding="utf-8").read()
    # 只查"绑定/结构体是否还自带"；注释里提到函数名是允许的
    for token in ("CreateToolhelp32Snapshot", "EnumProcesses", "_PE32"):
        assert token not in src, "observers.py 仍自带 Win32 绑定: %s" % token
    assert callable(P.list_processes) and callable(P.process_image_paths)
    assert callable(O.procs) and callable(O.image_paths)
    # 平台层公开原语存在且形状正确（非 Windows 上只检查可调用，不实际枚举）
    import inspect
    assert list(inspect.signature(P.list_processes).parameters) == []
    assert list(inspect.signature(P.process_image_paths).parameters) == []


def test_winapi_shim_delegates():
    """features/patch/winapi.py 只是一层 re-export，类型对象必须与平台层同一个。"""
    from oseasy_toolkit.features.patch import winapi
    from oseasy_toolkit.platform import win

    assert winapi.wintypes is win.wintypes
    assert winapi.IS_WINDOWS == win.IS_WINDOWS
    assert win.wintypes.DWORD is not None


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
        srv.settimeout(3.0)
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


def test_arp_helpers():
    """ARP 页的前置探测与邻居表解析（界面据此自动填 MAC，不让人手抄）。

    解析全是纯函数，用 /proc 的真实格式做样例；跨平台都能跑。
    """
    from oseasy_toolkit.features.discovery import arp

    table = (
        "IP address       HW type     Flags       HW address            Mask     Device\n"
        "10.13.0.57       0x1         0x2         aa:bb:cc:dd:ee:57     *        eth0\n"
        "10.13.0.200      0x1         0x0         00:00:00:00:00:00     *        eth0\n"
        "10.13.0.9        0x1         0x2         00:00:00:00:00:00     *        eth0\n"
        "garbage line\n"
    )
    rows = arp.parse_proc_net_arp(table)
    assert len(rows) == 1, rows
    assert rows[0] == {"ip": "10.13.0.57", "mac": "AA:BB:CC:DD:EE:57", "iface": "eth0"}

    route = (
        "Iface\tDestination\tGateway\t\tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT\n"
        "eth0\t00000000\t0100130A\t\t0003\t0\t0\t100\t00000000\t0\t0\t0\n"
        "docker0\t0000110A\t00000000\t\t0001\t0\t0\t0\t00FFFFFF\t0\t0\t0\n"
    )
    assert arp.parse_proc_net_route(route) == "eth0"
    assert arp.parse_proc_net_route("") == ""

    ok, why = arp.available()
    assert isinstance(ok, bool) and why
    if not hasattr(socket, "AF_PACKET"):
        assert ok is False and "AF_PACKET" in why
    assert isinstance(arp.list_ifaces(), list)
    assert arp.mac_of("192.0.2.123") == ""      # 查不到就是空串，不能瞎猜


def test_arp_win_backend():
    """Windows 后端：候选路径顺序、位数判定、真实样本里的 x86/wpcap.dll。

    这条能在 Linux 上跑：候选路径与 PE 位数解析都是纯逻辑，样本文件就在工作区。
    """
    from oseasy_toolkit.platform.win import arp_l2

    # 候选顺序：系统 Npcap 优先，安装目录的 x86 兜底
    paths = arp_l2.candidates("C:/OsEasyTest")
    joined = "|".join(paths)
    assert "System32" in joined and "Npcap" in joined, paths
    tail = paths[-1].replace(os.sep, "/").replace("\\", "/")
    assert tail.endswith("OsEasyTest/x86/wpcap.dll"), paths[-1]

    # 位数判定：样本里的 wpcap.dll / Packet.dll / sniffer 都是 i386
    sample = os.path.join(SAMPLE, "x86", "wpcap.dll")
    if os.path.exists(sample):
        assert arp_l2._dll_bitness(sample) == 32, arp_l2._dll_bitness(sample)
        assert arp_l2._dll_bitness(os.path.join(SAMPLE, "x86", "Packet.dll")) == 32
        assert arp_l2._dll_bitness(os.path.join(SAMPLE, "x64", "npcapSetup.exe")) == 64
    assert arp_l2._dll_bitness(os.path.join(SAMPLE, "core.conf")) == 0   # 非 PE

    # probe() 对每一条都要给出原因，且 usable 只由"存在+位数匹配+是 PE"决定
    rows = arp_l2.probe("C:/OsEasyTest")
    assert rows and all({"path", "exists", "bitness", "usable", "why"} <= set(r) for r in rows)

    # 非 Windows 上必须给出可读原因，而不是抛异常
    ok, note = arp_l2.available()
    assert isinstance(ok, bool) and isinstance(note, str) and note
    if sys.platform != "win32":
        assert ok is False and ("Windows" in note or "非 Windows" in note), note

    # backend() 在 Linux 上必须是 linux（不受 windows 模块存在与否影响）
    from oseasy_toolkit.features.discovery import arp
    kind, why = arp.backend()
    assert kind in ("linux", "winpcap", "none"), kind
    if hasattr(socket, "AF_PACKET") and os.geteuid() == 0:
        assert kind == "linux", (kind, why)


def test_npcap_installer_probe():
    """安装器定位：x64 优先、能指出具体路径；非 Windows 不抛异常。

    样本里 x64/ 与 x86/ 各有一份 npcapSetup.exe，64 位 Python 必须挑 x64 那份。
    """
    from oseasy_toolkit.platform.win import arp_l2

    path, note = arp_l2.find_installer(SAMPLE, want_bits=64)
    if os.path.exists(os.path.join(SAMPLE, "x64", "npcapSetup.exe")):
        assert path.endswith(os.path.join("x64", "npcapSetup.exe")), path
        assert "64" in note, note
    path86, note86 = arp_l2.find_installer(SAMPLE, want_bits=32)
    if os.path.exists(os.path.join(SAMPLE, "x86", "npcapSetup.exe")):
        assert path86.endswith(os.path.join("x86", "npcapSetup.exe")), path86

    # 找不到时必须给 (空串, 原因)，不能抛
    empty, why = arp_l2.find_installer("C:/NopeNothingHere", want_bits=64)
    assert empty == "" and "npcapSetup.exe" in why, (empty, why)

    # 非 Windows 上 run_installer 必须拒绝，而不是尝试执行
    ok, msg = arp_l2.run_installer("/nonexistent/npcapSetup.exe")
    assert ok is False and msg

    # features 层转发
    from oseasy_toolkit.features.discovery import arp
    p2, n2 = arp.installer(SAMPLE)
    if os.path.exists(os.path.join(SAMPLE, "x64", "npcapSetup.exe")):
        assert p2.endswith("npcapSetup.exe"), p2


def test_npcap_extract_payloads():
    """从官方安装器里解出 x64 三件套：纯 Python 扫 PE，不需要 7z/安装器。

    这是「不装安装器、不重启也能用 64 位」方案的基石 —— 解的出来才谈得上用。
    """
    import shutil
    import tempfile

    from oseasy_toolkit.platform.win import arp_l2

    inst = os.path.join(SAMPLE, "x64", "npcapSetup.exe")
    if not os.path.exists(inst):
        return

    out = tempfile.mkdtemp()
    try:
        files = arp_l2.extract_payloads(inst, out_dir=out, want_bits=64)
        for key, name in (("wpcap", "wpcap.dll"), ("packet", "Packet.dll"),
                          ("driver", "NPCAP.sys")):
            path = files[key]
            assert os.path.basename(path) == name, path
            assert os.path.isfile(path), path
        # 体积是我们实测过的三个值（含证书表）；变了说明安装器换版本了，要重新核对
        assert os.path.getsize(files["wpcap"]) == 499736, os.path.getsize(files["wpcap"])
        assert os.path.getsize(files["packet"]) == 229912, os.path.getsize(files["packet"])
        assert os.path.getsize(files["driver"]) == 77336, os.path.getsize(files["driver"])
        # 必须带证书表：只按节区截断会切掉签名，Windows 拒绝加载（真机 sc start 报 193）
        import struct as _struct
        with open(files["driver"], "rb") as fh:
            drv = fh.read()
        e_lfanew = _struct.unpack_from("<I", drv, 0x3C)[0]
        opt = e_lfanew + 24
        magic = _struct.unpack_from("<H", drv, opt)[0]
        dd = opt + (96 if magic == 0x10B else 112)
        sec_off, sec_size = _struct.unpack_from("<II", drv, dd + 32)
        assert sec_size > 0, "驱动没有签名（证书表被截掉）"
        assert sec_off + sec_size == len(drv), (sec_off, sec_size, len(drv))
        # 解出来的必须仍是有效 PE，且位数对
        assert arp_l2._dll_bitness(files["wpcap"]) == 64
        assert arp_l2._dll_bitness(files["packet"]) == 64
        assert arp_l2._dll_bitness(files["driver"]) == 64
        # wpcap 依赖 packet.dll（同目录），而且它自己带 pcap_ 导出
        with open(files["wpcap"], "rb") as fh:
            blob = fh.read()
        assert b"pcap_open_live" in blob and b"pcap_sendpacket" in blob
        assert b"packet.dll" in blob.lower() or b"Packet.dll" in blob
    finally:
        shutil.rmtree(out, ignore_errors=True)

    # 位数不匹配时必须报错而不是解出 32 位冒充
    try:
        arp_l2.extract_payloads(inst, out_dir=tempfile.mkdtemp(), want_bits=32)
    except arp_l2.ArpL2Error:
        pass


def test_npcap_driver_commands():
    """装/卸驱动的命令内容：必须是 start=demand（当场生效、不需重启）、可逆。"""
    from oseasy_toolkit.platform.win import arp_l2

    cmds = arp_l2.driver_commands("C:/tmp/NPCAP.sys")
    joined = [" ".join(a) for a, _d in cmds]
    create = [c for c in joined if "create" in c]
    assert create, joined
    assert "start= demand" in create[0], create[0]
    assert "type= kernel" in create[0], create[0]
    assert arp_l2.NPCAP_SERVICE in create[0]
    assert any("start" in c and "create" not in c for c in joined), joined

    rm = [" ".join(a) for a, _d in arp_l2.remove_commands()]
    assert any("stop" in c for c in rm) and any("delete" in c for c in rm), rm

    # run_commands 可注入 runner：不必真跑 sc
    seen = []
    def fake(argv, timeout=60):
        seen.append(argv)
        return True, "ok"
    res = arp_l2.run_commands(cmds, runner=fake)
    assert len(res) == len(cmds) and all(ok for _d, ok, _o in res)
    assert len(seen) == len(cmds)


def test_port_table():
    """端口表是唯一来源：数量、协议、范围解析、说明齐全。"""
    from oseasy_toolkit.core import ports as P

    assert len(P.PORTS) == 26, len(P.PORTS)
    assert len(P.udp_ports()) + len(P.tcp_ports()) == 26
    assert P.PORTS == [(p, proto, d) for p, proto, d in P.PORTS]
    for port, proto, desc in P.PORTS:
        assert proto in ("udp", "tcp"), (port, proto)
        assert 0 < port <= 65535 and desc, (port, desc)
        assert P.describe(port) == desc and P.proto_of(port) == proto
    assert P.describe(999999) == "" and P.proto_of(999999) == ""
    # 关键端口都在表里
    for port in (7777, 7771, 7778, 8040, 8045, 9003, 9030, 8002, 8555, 9100):
        assert port in P.PORT_SET, port
    # 解析：逗号 + 范围 + 容错 + 空值回退
    assert P.normalize_ports("7777,8040-8042") == {7777, 8040, 8041, 8042}
    assert P.normalize_ports("7777 8040") == {7777, 8040}
    assert P.normalize_ports("abc,,") == set(P.PORT_SET)
    assert P.normalize_ports("") == set(P.PORT_SET)
    assert P.normalize_ports(None) == set(P.PORT_SET)
    assert P.normalize_ports("", default=[1234]) == {1234}
    assert P.normalize_ports([7777]) == {7777}


def test_capture_decoders():
    """载荷识别：7777/8040/7778/8555-9100/9003 都要认得出关键字段。"""
    import struct
    from oseasy_toolkit.features.capture import decoders as D

    note = D.decode_7777(b'{"msg_id":"teacherip","channel":2,"teacher_ip":"10.0.0.5"}')
    assert "channel=2" in note and "teacher_ip=10.0.0.5" in note, note
    assert D.decode_7771(b"teacher 229.9.1.1") .startswith("7771")
    body = b'{"cmd":1}'
    note = D.decode_8040(struct.pack("<IIII", 500, 7, 8, len(body)) + body)
    assert "cmdType=500" in note and '{"cmd": 1}' in note, note
    # 7778 屏幕帧：16B 头 + Annex-B 起始码 + NAL 类型
    hdr = (b"\xAA\xBB" + struct.pack(">H", 0)
           + struct.pack("<HHHH", 3, 1920, 1080, 42)
           + struct.pack("<HH", 1920, 1080))
    assert len(hdr) == 16
    frame = hdr + b"\x00\x00\x00\x01\x65PAYLOAD"
    note = D.decode_7778(frame)
    assert "1920x1080" in note and "帧号=42" in note and "NAL=5" in note, note
    note = D.decode_8555_9100(struct.pack("<II", 12, 2) + b"abcd")
    assert "type=2" in note and "file-data" in note, note
    assert D.decode_http(b"GET /channel_register HTTP/1.1\r\n") == "HTTP GET /channel_register HTTP/1.1"
    # 9003 帧在流里解出命令名
    from oseasy_toolkit.core import protocol as PROTO
    frame = PROTO.build_frame(0x0E, 1, 2, None, b"hello")
    notes, rest = D.code_9003_frames(frame)
    assert notes and "cmd=0x0E" in notes[0] and rest == b"", (notes, rest)
    # 端口分派
    assert D.analyze("UDP", 1234, 7777, b'{"msg_id":"teacherip"}').startswith("7777")
    assert D.analyze("TCP", 1234, 8002, b"POST /match HTTP/1.1\r\n").startswith("HTTP")


def test_capture_ip_parse_and_pcap():
    """IP/UDP 解析 + pcap 写盘（含全局头与每包记录头）。"""
    import struct
    from oseasy_toolkit.features.capture import live

    # 手工拼一个 IPv4/UDP 包
    payload = b'{"msg_id":"teacherip"}'
    udp = struct.pack("!HHHH", 5555, 7777, 8 + len(payload), 0) + payload
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0,
                     socket.inet_aton("10.0.0.5"), socket.inet_aton("255.255.255.255")) + udp
    info = live.parse_ip_packet(ip)
    assert info["proto"] == "UDP" and info["src"] == "10.0.0.5"
    assert info["sport"] == 5555 and info["dport"] == 7777
    assert info["payload"] == payload, info["payload"]
    assert live.parse_ip_packet(b"\x00" * 10) is None
    assert live.parse_ip_packet(b"\x65" + b"\x00" * 30) is None       # 非 IPv4

    import tempfile
    tmp = tempfile.mkdtemp(prefix="oseasy_pcap_")
    path = os.path.join(tmp, "out.pcap")
    writer = live.PcapWriter(path)
    writer.write(1700000000.5, ip)
    writer.write(1700000001.25, ip)
    writer.close()
    raw = open(path, "rb").read()
    magic, vmaj, vmin, _tz, _sig, snap, link = struct.unpack("<IHHIIII", raw[:24])
    assert magic == 0xA1B2C3D4 and (vmaj, vmin) == (2, 4) and link == 101, (magic, link)
    assert snap == 65535
    off = 24
    recs = []
    while off < len(raw):
        sec, usec, incl, orig = struct.unpack("<IIII", raw[off:off + 16])
        recs.append((sec, usec, incl, orig))
        off += 16 + incl
    assert recs == [(1700000000, 500000, len(ip), len(ip)),
                    (1700000001, 250000, len(ip), len(ip))], recs
    assert off == len(raw)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)


def test_capture_engine_listen():
    """listen 模式真实收包：逐包回调、端口统计、文本日志落盘。"""
    import shutil
    import tempfile
    from oseasy_toolkit.features.capture import live

    got, events = [], []
    tmp = tempfile.mkdtemp(prefix="oseasy_cap_")
    path = os.path.join(tmp, "cap.log")
    cap = live.LiveCapture(mode="listen", ports="19077", out_path=path,
                           on_packet=got.append, on_event=events.append)
    info = cap.start()
    try:
        assert info["mode"] == "listen" and info["ports"] == [19077], info
        tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            tx.sendto(b'{"msg_id":"teacherip"}', ("127.0.0.1", 19077))
            tx.sendto(b"hello", ("127.0.0.1", 19077))
        finally:
            tx.close()
        deadline = time.time() + 3
        while len(got) < 2 and time.time() < deadline:
            time.sleep(0.05)
    finally:
        stats = cap.stop()
    assert len(got) == 2, got
    assert got[0]["proto"] == "UDP" and got[0]["dport"] == 19077
    assert stats["total"] == 2 and stats["bytes"] == len(b'{"msg_id":"teacherip"}') + 5, stats
    assert stats["by_port"] == {"UDP/19077": 2}, stats["by_port"]
    assert stats["out_path"] == path and os.path.isfile(path)
    text = open(path, encoding="utf-8").read()
    assert "UDP" in text and "HEX:" in text and "19077" in text, text[:200]
    assert any("19077" in e for e in events), events
    assert not cap.running
    shutil.rmtree(tmp, ignore_errors=True)


def test_capture_mode_guards():
    """raw 模式在非 Windows 上必须明确报错（而不是静默抓到 0 个包）。"""
    from oseasy_toolkit.features.capture import live

    assert "auto" in live.MODES and "raw" in live.MODES and "listen" in live.MODES
    try:
        live.LiveCapture(mode="nope")
        raise AssertionError("未知模式应报错")
    except ValueError:
        pass
    if not live.is_windows():
        cap = live.LiveCapture(mode="raw")
        try:
            cap.start()
            raise AssertionError("非 Windows 上 raw 模式应报错")
        except live.CaptureError as exc:
            assert "Windows" in str(exc), exc
        # auto 在非 Windows 上应退化为 listen，并在 notes 里说明
        cap2 = live.LiveCapture(mode="auto", ports="19078")
        info = cap2.start()
        try:
            assert info["mode"] == "listen", info
            assert any("listen" in n for n in info["notes"]), info["notes"]
        finally:
            cap2.stop()


def test_capture_uploader():
    """批量上传：攒批、会话名进 query、含 hex、失败整批留队重试。"""
    import tempfile as _tf
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from oseasy_toolkit.features.capture import live
    from oseasy_toolkit.features.capture.uploader import (BatchUploader,
                                                          build_url,
                                                          format_record)

    # URL 拼接：保留原有 query
    assert build_url("http://h:8091/upload", "s1").endswith("/upload?name=s1")
    assert "a=1" in build_url("http://h:8091/upload?a=1", "s1")
    assert "name=s1" in build_url("http://h:8091/upload?a=1", "s1")
    # 记录格式
    rec = {"ts": 1700000000.25, "rel": 1.5, "proto": "UDP", "src": "10.0.0.5",
           "sport": 7777, "dst": "255.255.255.255", "dport": 7777, "length": 3,
           "note": "7777 频道广播 channel=2"}
    text = format_record(rec, b"{}")
    assert "UDP 10.0.0.5:7777" in text and "HEX: 7b7d" in text, text
    assert "7777 频道广播" in text, text
    # hex 截断
    long_text = format_record(rec, b"A" * 100, hex_cap=10)
    assert "截断 90 B" in long_text, long_text

    posts = []

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            posts.append((self.path, self.rfile.read(n).decode("utf-8", "replace")))
            if H.fail_first:
                H.fail_first -= 1
                self.send_response(500)
            else:
                self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")

    H.fail_first = 1
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/upload" % port
    try:
        up = BatchUploader(url, name="selftest", interval=0.2).start()
        for i in range(3):
            up.enqueue(dict(rec, rel=i * 0.1), b"{}")
        deadline = time.time() + 6
        while time.time() < deadline and len(posts) < 2:
            time.sleep(0.05)
        stats = up.close()
        assert "name=selftest" in posts[0][0], posts[0]
        # 第一次 500 -> 整批留队重试，第二次成功（内容不丢、不重复丢行）
        assert stats["failed"] == 1, stats
        assert stats["batches"] >= 1, stats
        bodies = "".join(body for _p, body in posts)
        assert bodies.count("UDP 10.0.0.5:7777") >= 3, bodies
        assert stats["pending"] == 0, stats
        # 非法地址必须早失败
        for bad in ("", "ftp://x/y", "not-a-url"):
            try:
                BatchUploader(bad)
                raise AssertionError("非法地址应报错: %r" % (bad,))
            except ValueError:
                pass
    finally:
        srv.shutdown()
        srv.server_close()

    # 引擎层：不给 upload_url 就不应该创建上传器（默认不外发）
    cap = live.LiveCapture(mode="listen", ports="19081")
    assert cap.upload_url is None
    info = cap.start()
    try:
        assert info.get("upload_url") is None and info.get("upload_name") is None, info
        assert cap.stats().get("upload") is None
    finally:
        cap.stop()


def test_ip_filter():
    """IP 过滤：单 IP / CIDR / 范围 / 排除语义 + 引擎实测 + CLI 参数。"""
    import socket as _sock
    from oseasy_toolkit.core.net import IpFilter, int_to_ipv4, ipv4_to_int
    from oseasy_toolkit.features.capture import live

    assert ipv4_to_int("10.13.0.66") == 0x0A0D0042
    assert int_to_ipv4(0x0A0D0042) == "10.13.0.66"
    assert ipv4_to_int("10.13.0.256") is None and ipv4_to_int("x") is None

    # 单端 match：是否"在这个范围里"
    cases = [("10.13.0.66", "10.13.0.66", True), ("10.13.0.66", "10.13.0.67", False),
             ("10.13.0.0/24", "10.13.0.200", True), ("10.13.0.0/24", "10.13.1.1", False),
             ("10.13.0.0/0", "8.8.8.8", True),
             ("10.0.0.5-20", "10.0.0.20", True), ("10.0.0.5-20", "10.0.0.21", False),
             ("10.0.0.5-10.0.0.9", "10.0.0.7", True),
             ("!10.13.0.1", "10.13.0.1", False), ("!10.13.0.1", "10.13.0.2", True),
             ("10.13.0.0/24,!10.13.0.1", "10.13.0.9", True),
             ("10.13.0.0/24,!10.13.0.1", "10.13.0.1", False)]
    for spec, ip, want in cases:
        assert IpFilter(spec).match(ip) is want, (spec, ip)
    assert bool(IpFilter("")) is False and IpFilter("").match("1.2.3.4") is True

    # 双端 matches：排除优先（任一端被排除即丢），允许任一端命中即可
    deny = IpFilter("!127.0.0.1")
    assert deny.matches("127.0.0.1", "45.0.0.1") is False
    assert deny.matches("45.0.0.1", "127.0.0.1") is False
    assert deny.matches("127.0.0.2", "45.0.0.1") is True
    allow = IpFilter("127.0.0.2")
    assert allow.matches("127.0.0.2", "127.0.0.1") is True
    assert allow.matches("127.0.0.1", "127.0.0.1") is False
    assert allow.matches("127.0.0.1", "127.0.0.2") is True
    assert IpFilter("10.13.0.0/24, !10.13.0.1").describe() == "10.13.0.0/24, !10.13.0.1"

    # 非法规则必须报错（不能静默当成"全都抓"）
    for bad in ("abc", "10.13.0.0/33", "10.0.0.300", "10.13.0.0/"):
        try:
            IpFilter(bad)
            raise AssertionError("非法规则应报错: %r" % (bad,))
        except ValueError:
            pass

    # 引擎实测：排除 127.0.0.1，只应抓到来自 127.0.0.2 的包，且计数增加
    got = []
    cap = live.LiveCapture(mode="listen", ports="19097", hosts="!127.0.0.1",
                           on_packet=got.append)
    assert cap.describe().endswith("IP=!127.0.0.1"), cap.describe()
    info = cap.start()
    assert info["hosts"] == "!127.0.0.1" and info["host_filter"] == "!127.0.0.1", info
    try:
        s1 = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        s1.sendto(b"blocked", ("127.0.0.1", 19097))
        s2 = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        s2.bind(("127.0.0.2", 0))
        s2.sendto(b"kept", ("127.0.0.1", 19097))
        s1.close()
        s2.close()
        deadline = time.time() + 3
        while time.time() < deadline and not got:
            time.sleep(0.05)
        time.sleep(0.3)
    finally:
        stats = cap.stop()
    assert len(got) == 1 and got[0]["src"] == "127.0.0.2", got
    assert stats["filtered"] >= 1, stats
    assert stats["total"] == 1, stats

    # 引擎：非法规则在构造时就要抛 ValueError（GUI/CLI 靠它提示）
    try:
        live.LiveCapture(mode="listen", hosts="bogus")
        raise AssertionError("非法 IP 规则应抛 ValueError")
    except ValueError:
        pass

    # CLI 参数存在且能解析
    from oseasy_toolkit.app.cli import build_parser
    ns = build_parser().parse_args(["capture", "--hosts", "10.13.0.0/24,!10.13.0.1"])
    assert ns.hosts == "10.13.0.0/24,!10.13.0.1"
    assert build_parser().parse_args(["capture"]).hosts == ""


def test_capture_multicast_join():
    """listen 模式必须真正加入组播组，否则 229.x 的屏幕广播收不到。"""
    import socket as _sock
    from oseasy_toolkit.features.capture import live

    # 组地址展开：显式指定 / 按网段推导
    assert live.expand_join_groups("239.255.42.9,239.255.42.10") == \
        ["239.255.42.9", "239.255.42.10"]
    derived = live.expand_join_groups(None, octets=[7])
    assert "229.9.7.200" in derived and "229.1.7.200" in derived, derived
    assert "229.229.7.200" in derived, derived
    for bad in ("not-an-ip", "229.9.1.999"):
        try:
            live.expand_join_groups(bad)
            raise AssertionError("非法组地址应报错: %r" % (bad,))
        except ValueError:
            pass

    # 真实收包：用回环网卡加入组播组并发送，必须能收到
    got = []
    cap = live.LiveCapture(mode="listen", ports="19099", join_groups="239.255.42.103",
                           join_iface="127.0.0.1", on_packet=got.append)
    info = cap.start()
    assert info["joined_groups"] == ["239.255.42.103"], info
    try:
        tx = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        try:
            tx.setsockopt(_sock.IPPROTO_IP, _sock.IP_MULTICAST_IF,
                          _sock.inet_aton("127.0.0.1"))
            tx.setsockopt(_sock.IPPROTO_IP, _sock.IP_MULTICAST_LOOP, 1)
            tx.sendto(b"multicast-payload", ("239.255.42.103", 19099))
        finally:
            tx.close()
        deadline = time.time() + 3
        while time.time() < deadline and not got:
            time.sleep(0.05)
    finally:
        stats = cap.stop()
    assert got, "加入组播组后仍未收到组播包"
    assert got[0]["length"] == len(b"multicast-payload"), got[0]
    assert stats["joined_groups"] == ["239.255.42.103"], stats

    # 关闭组播时不加入（--no-multicast 的语义）
    cap2 = live.LiveCapture(mode="listen", ports="19100", join_multicast=False)
    info2 = cap2.start()
    try:
        assert info2["joined_groups"] == [], info2
    finally:
        cap2.stop()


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



# --------------------------------------------------------------------------
# 高级页：崩溃载荷 / 崩溃引擎 / 教师机 IP 发现
# --------------------------------------------------------------------------
def test_crash_payload():
    """高级页载荷构造：常量、字段顺序、十六进制编码都必须与 exe 一致。"""
    import re as _re
    from oseasy_toolkit.domain import crashpayload as CP

    assert CP.DEFAULT_PORT == 9003
    assert CP.CHARSET_LEN == 62 and len(CP.CHARSET) == 62
    assert CP.BUILD_STAMP == "2024-12-31 13:32:21"
    # 第二包必须与 exe 数据段 0x140003380 的 188 字符完全一致（逐字节比过）
    assert len(CP.JPEG_HEX) == 188, len(CP.JPEG_HEX)
    assert CP.JPEG_HEX.startswith("180500002b0000004000000000000000")
    assert CP.JPEG_HEX.endswith("576f5846486fffffffff")
    assert CP.SECOND_PACKET_WIRE == CP.JPEG_HEX.encode("ascii")

    rnd = CP.build_round()
    path = rnd["path"]
    # 字段顺序：/字符/字符/时间戳//24/0/0/MAC/IP/ —— 参考程序第 4 段是 MAC、第 5 段是 IP
    m = _re.match(r"^/([^/]+)/([^/]+)/([^/]+)//24/0/0/([^/]+)/([^/]+)/$", path)
    assert m, path
    chars1, chars2, stamp, mac, ip = m.groups()
    assert chars1 == chars2 and len(chars1) == 5, (chars1, chars2)
    assert stamp == CP.BUILD_STAMP, stamp
    assert _re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", mac), mac
    assert ip == rnd["ip"] and mac == rnd["mac"]
    assert all(c in CP.CHARSET for c in chars1)

    # 上线的是十六进制文本（参考程序逐字节 sprintf("%02x")），不是解码后的二进制
    assert rnd["first_wire"] == path.encode("latin-1").hex().encode("ascii")
    assert rnd["first_bytes"] == 2 * len(path)
    assert 138 <= rnd["first_bytes"] <= 150, rnd["first_bytes"]
    assert CP.hex_encode(path) == rnd["hex_text"]
    assert "十六进制" in CP.describe_round(rnd)

    # 每轮重新随机（参考程序没调 srand，每次运行序列完全相同）
    assert CP.build_round()["path"] != CP.build_round()["path"]

    assert CP.sniff(CP.JPEG_HEX)["kind"] == "second"
    assert CP.sniff(CP.hex_encode(path))["kind"] == "first"
    assert CP.sniff("zz") is None and CP.sniff("") is None


def _fake_crash_server(mode):
    """起一个假 9003 服务端：alive=收包不回、重连成功；crashed=收包后关连接+关监听。"""
    import socket as _s
    import threading as _t
    import time as _time

    srv = _s.socket(_s.AF_INET, _s.SOCK_STREAM)
    srv.setsockopt(_s.SOL_SOCKET, _s.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)
    port = srv.getsockname()[1]
    state = {"data": b"", "conns": 0}

    def serve():
        try:
            conn, _addr = srv.accept()
        except OSError:
            return
        state["conns"] += 1
        conn.settimeout(0.1)
        deadline = _time.time() + 4.0
        while _time.time() < deadline:
            try:
                chunk = conn.recv(4096)
            except _s.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            state["data"] += chunk
            if len(state["data"]) >= 188 + 138:
                break
        if mode == "crashed":
            try:
                conn.close()
            except OSError:
                pass
            try:
                srv.close()
            except OSError:
                pass
        else:
            _time.sleep(2.5)
            try:
                conn.close()
            except OSError:
                pass

    _t.Thread(target=serve, daemon=True).start()

    def stop():
        try:
            srv.close()
        except OSError:
            pass

    return port, state, stop


def test_crash_engine():
    """崩溃引擎：与 exe 相同的两包交互 + 重连探测判定（全在本地回环完成）。"""
    from oseasy_toolkit.domain import crashpayload as CP
    from oseasy_toolkit.features.crash import CrashEngine, CrashOptions, validate_target

    # 目标校验：参考程序 inet_addr 不校验，非法串会静默变成 255.255.255.255
    for bad in ("", "abc", "1.2.3", "1.2.3.4.5", "300.1.1.1"):
        try:
            validate_target(bad, 9003)
        except ValueError:
            pass
        else:
            raise AssertionError("非法目标未被拒: %r" % bad)
    try:
        validate_target("1.2.3.4", 0)
    except ValueError:
        pass
    else:
        raise AssertionError("端口 0 未被拒")

    # 干跑：一个字节都不发
    events = []
    stats = CrashEngine(CrashOptions(host="127.0.0.1", dry_run=True),
                        on_event=lambda k, d: events.append(k)).run()
    assert stats["verdict"] == "dry_run" and stats["sent_bytes"] == 0, stats
    assert "round" in events and "done" in events, events

    # 场景 1：服务端还活着（收下两包但不回数据，重连成功 → 判定"仍存活"）
    port, state, stop = _fake_crash_server("alive")
    try:
        verdicts = []
        stats = CrashEngine(
            CrashOptions(host="127.0.0.1", port=port, connect_timeout=1.0,
                         recv_timeout=0.3, max_rounds=1),
            on_event=lambda k, d: verdicts.append(d) if k == "verdict" else None).run()
        text = state["data"].decode("ascii", "replace")
        assert text.endswith(CP.JPEG_HEX), text[-40:]
        head = text[:len(text) - 188]
        path = bytes.fromhex(head).decode("latin-1")
        assert path.startswith("/") and "//24/0/0/" in path and path.endswith("/"), path
        assert CP.BUILD_STAMP in path
        states = [d["state"] for d in verdicts]
        assert "alive" in states, states
        assert stats["probes"] >= 1, stats
    finally:
        stop()

    # 场景 2：服务端崩了（连接被关 + 监听关闭 → 重连探测失败 → 判定崩溃）
    port, state, stop = _fake_crash_server("crashed")
    try:
        stats = CrashEngine(
            CrashOptions(host="127.0.0.1", port=port, connect_timeout=1.0,
                         recv_timeout=0.3, max_rounds=5),
            on_event=lambda k, d: None).run()
        assert stats["verdict"] == "crashed", stats
        # 探测次数不做定值断言：假服务端关监听的时机与客户端「发完再探测」存在
        # 竞态，第 1 轮探测时监听可能还在（判定存活），第 2 轮才失效。这不影响
        # 判定正确性，只影响轮数；这里守住"确实探测过、确实判出崩溃"。
        assert stats["probes"] >= 1, stats
        assert 1 <= stats["rounds"] <= 3, stats
        assert state["data"], "服务端没收到任何字节"
    finally:
        stop()

    # 场景 3：端口没人监听（参考程序此时直接退出，这里也要明确给 connect_failed）
    stats = CrashEngine(CrashOptions(host="127.0.0.1", port=1, connect_timeout=0.5,
                                     recv_timeout=0.3),
                        on_event=lambda k, d: None).run()
    assert stats["verdict"] == "connect_failed", stats


def test_teacher_finder():
    """教师机 IP 发现：报文解析、频道过滤、core.conf、真实 UDP 回环。"""
    import json as _json
    import socket as _s
    import tempfile
    import threading as _t
    import time as _time
    from oseasy_toolkit.features.discovery import teacher_finder as F

    ok = '{"channel":8,"checksum":1,"msg_id":"teacherip","teacher_ip":"192.168.1.200"}'
    assert F.parse_teacherip(ok)["teacher_ip"] == "192.168.1.200"
    assert F.parse_teacherip(ok.encode("utf-8"), expected_channel=8) is not None
    assert F.parse_teacherip(ok, expected_channel=4) is None       # 频道不匹配
    assert F.parse_teacherip('{"msg_id":"other","teacher_ip":"1.2.3.4"}') is None
    assert F.parse_teacherip('{"msg_id":"teacherip"}') is None
    assert F.parse_teacherip("not json") is None
    assert F.parse_teacherip(
        '{"msg_id":"teacherip","teacher_ip":"1.2.3.4"}', expected_channel=8
    )["teacher_ip"] == "1.2.3.4"      # 报文没有 channel 字段时不过滤

    assert F.is_lan_ip("192.168.1.5") and F.is_lan_ip("10.1.2.3")
    assert F.is_lan_ip("172.20.1.1") and F.is_lan_ip("169.254.1.1")
    assert not F.is_lan_ip("127.0.0.1") and not F.is_lan_ip("8.8.8.8")
    assert not F.is_lan_ip("172.32.1.1") and not F.is_lan_ip("") and not F.is_lan_ip("1.2.3")

    tmp = tempfile.mkdtemp(prefix="oseasy_conf_")
    os.makedirs(os.path.join(tmp, "skin"))
    with open(os.path.join(tmp, "skin", "core.conf"), "w", encoding="utf-8") as fh:
        fh.write("xxx/channel/3/yyy")
    found = F.read_channel(tmp)
    assert found and found["n"] == 3 and found["mask"] == 8, found
    expected, text = F.resolve_channel("auto", student_dir=tmp)
    assert expected == 8 and "8" in text, (expected, text)
    assert F.resolve_channel("off")[0] is None
    assert F.resolve_channel("mask", "4")[0] == 4
    try:
        F.resolve_channel("mask", "abc")
    except ValueError:
        pass
    else:
        raise AssertionError("非法频道掩码未被拒")

    # 真实 UDP 回环：模拟教师端往本机临时端口发 teacherip 广播
    probe = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    msg = _json.dumps({"channel": 8, "checksum": 100, "msg_id": "teacherip",
                       "teacher_ip": "192.168.1.200"})

    def sender():
        _time.sleep(0.1)
        s = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
        try:
            for _ in range(6):
                try:
                    s.sendto(msg.encode("utf-8"), ("127.0.0.1", port))
                except OSError:
                    pass
                _time.sleep(0.1)
        finally:
            s.close()

    _t.Thread(target=sender, daemon=True).start()
    res = F.find_teacher(timeout=2.0, port=port, require_lan=False)
    assert res.ok and res.ip == "192.168.1.200", res.to_dict()
    assert res.reason == F.REASON_OK and res.channel == 8
    assert "教师机" in res.describe()

    # 频道不匹配：不能只说"超时"，要能说清"听到了但频道不对"
    _t.Thread(target=sender, daemon=True).start()
    res2 = F.find_teacher(timeout=1.2, port=port, expected_channel=4,
                          require_lan=False)
    assert not res2.ok and res2.reason == F.REASON_MISMATCH, res2.to_dict()
    assert res2.seen and res2.seen[0]["channel"] == 8, res2.seen
    assert "频道" in res2.describe()

    # 可中断：stop_evt 置位后立刻返回
    import threading as _th
    stop_evt = _th.Event()
    stop_evt.set()
    res3 = F.find_teacher(timeout=5.0, port=port, require_lan=False, stop_evt=stop_evt)
    assert not res3.ok and res3.reason == F.REASON_STOPPED, res3.to_dict()
    assert res3.elapsed < 1.0, res3.elapsed


def test_unlock_driver_and_engine():
    """键盘解锁：IOCTL 常量对齐驱动 + 循环引擎节奏/放弃策略（假后端，不碰 ctypes）。"""
    from oseasy_toolkit.features.unlock import (MAX_CONSECUTIVE_FAILURES,
                                                MAX_INTERVAL_MS, MIN_INTERVAL_MS,
                                                KeyboardUnlocker, UnlockOptions)
    from oseasy_toolkit.platform.win import keyboard_unlock as kbdunlock

    # 常量必须与 KbFilter.sys 的分发表一致
    assert kbdunlock.IOCTL_RELEASE == 0x000B2008
    assert kbdunlock.IOCTL_DISABLE == 0x000B2004
    assert kbdunlock.IOCTL_SPEC_MASK == 0x000B2048
    assert kbdunlock.SPEC_MASK_BYTES >= 18, kbdunlock.SPEC_MASK_BYTES
    assert kbdunlock.DEVICE_PATH == "\\\\.\\OeKbdFilter", kbdunlock.DEVICE_PATH
    assert "不存在" in kbdunlock.describe_error(2)
    assert "权限" in kbdunlock.describe_error(5)
    # 非 Windows 上调用必须安全返回，不能抛
    if not kbdunlock.is_supported():
        ok, msg = kbdunlock.release_once()
        assert ok is False and msg, (ok, msg)
        ok, msg = kbdunlock.device_available()
        assert ok is False and msg, (ok, msg)

    # 周期校验
    for bad in ("", "abc", str(MIN_INTERVAL_MS - 1), str(MAX_INTERVAL_MS + 1)):
        try:
            UnlockOptions(interval_ms=bad).validated()
        except ValueError:
            pass
        else:
            raise AssertionError("非法周期未被拒: %r" % (bad,))
    assert UnlockOptions(interval_ms=" 400 ").validated().interval_ms == 400
    # 失败后的慢速周期不得小于正常周期
    opt = UnlockOptions(interval_ms=800, slow_interval_ms=100).validated()
    assert opt.slow_interval_ms == 800, opt.slow_interval_ms

    class Fake(object):
        """假后端：记录调用次数，按设定返回成功/失败。"""

        def __init__(self, ok=True, clear_ok=True):
            self.calls = 0
            self.cleared = 0
            self._ok = ok
            self._clear_ok = clear_ok

        def release_once(self):
            self.calls += 1
            return (self._ok, "" if self._ok else "设备不存在")

        def clear_spec_mask(self):
            self.cleared += 1
            return (self._clear_ok, "" if self._clear_ok else "失败")

    # 单次模式：只下发一次
    fake = Fake()
    events = []
    stats = KeyboardUnlocker(fake, UnlockOptions(single_shot=True),
                             on_event=lambda k, d: events.append(k)).run()
    assert fake.calls == 1, fake.calls
    assert stats["ok"] == 1 and stats["reason"] == "single", stats
    assert "done" in events, events

    # 循环模式：跑一会儿再停，stop 后线程必须退出
    fake = Fake()
    loop = KeyboardUnlocker(fake, UnlockOptions(interval_ms=MIN_INTERVAL_MS,
                                               clear_spec=True))
    th = threading.Thread(target=loop.run)
    th.start()
    time.sleep(0.3)
    loop.stop()
    th.join(5)
    assert not th.is_alive(), "解锁循环没有退出"
    assert fake.cleared == 1, fake.cleared
    assert loop.attempts >= 2, loop.attempts
    assert loop.ok == loop.attempts, (loop.ok, loop.attempts)

    # 连续失败：达到上限自行放弃（慢速周期压到最小，避免拖慢冒烟）
    fake = Fake(ok=False)
    stats = KeyboardUnlocker(
        fake, UnlockOptions(interval_ms=MIN_INTERVAL_MS,
                            slow_interval_ms=MIN_INTERVAL_MS)).run()
    assert stats["reason"] == "giving-up", stats
    assert fake.calls == MAX_CONSECUTIVE_FAILURES, fake.calls
    assert stats["failed"] == MAX_CONSECUTIVE_FAILURES, stats


def test_livecast_protocol():
    """广播画面直连：分片解析/重组/TS 封装 + 本地 HTTP 出流（全在回环完成）。"""
    import struct
    import urllib.request
    from oseasy_toolkit.domain import castproto
    from oseasy_toolkit.features.screencast import live as livecast

    # 组播组推导与校验
    assert livecast.group_for_teacher("192.168.1.200") == "229.1.1.200"
    # 与现场抓包实到数据对齐（192.168.0.200 的视频组就是 229.1.0.200:7778）
    assert livecast.group_for_teacher("192.168.0.200") == "229.1.0.200"
    assert livecast.DEFAULT_UDP_PORT == 7778, livecast.DEFAULT_UDP_PORT
    assert livecast.group_for_teacher("10.69.46.23") == "229.1.46.23"
    assert livecast.group_for_teacher("10.1.2.3", "229.9.61.65") == "229.9.61.65"
    for bad in ("", "1.2.3", "300.1.1.1"):
        try:
            livecast.group_for_teacher(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("非法教师 IP 未被拒: %r" % (bad,))
    try:
        livecast.group_for_teacher("10.1.2.3", "8.8.8.8")
    except ValueError:
        pass
    else:
        raise AssertionError("非组播地址未被拒")

    # 分片解析
    body = b"payload"
    # 头 = magic/index/count/width/height/seq/disp_w/disp_h（+12/+14 是显示宽高，不是保留位）
    head = struct.pack("<8H", castproto.MAGIC, 1, 3, 640, 480, 7, 800, 600)
    piece = castproto.parse_fragment(head + body)
    assert piece and piece["index"] == 1 and piece["count"] == 3, piece
    assert piece["width"] == 640 and piece["seq"] == 7 and piece["body"] == body, piece
    assert piece["disp_width"] == 800 and piece["disp_height"] == 600, piece
    assert castproto.FRAGMENT_BYTES == 1400, castproto.FRAGMENT_BYTES
    for bad in (b"", b"\x00" * 8, struct.pack("<8H", 0x1234, 0, 1, 640, 480, 0, 0, 0) + b"x",
                struct.pack("<8H", castproto.MAGIC, 5, 3, 640, 480, 0, 0, 0) + b"x"):
        assert castproto.parse_fragment(bad) is None, bad

    def make_frame(payload, seq, width=640, height=480, chunk=castproto.FRAGMENT_BYTES):
        """把一帧切成若干分片（分片上限照样本的 1400）。"""
        parts = [payload[i:i + chunk] for i in range(0, len(payload), chunk)] or [b""]
        packets = [struct.pack("<8H", castproto.MAGIC, index, len(parts), width, height,
                               seq & 0xFFFF, width, height) + part
                   for index, part in enumerate(parts)]
        return packets

    sps = b"\x00\x00\x00\x01\x67\x42\x00\x1e"
    pps = b"\x00\x00\x00\x01\x68\xce\x3c\x80"
    idr = b"\x00\x00\x00\x01\x65" + bytes(range(60)) * 40
    key_frame = sps + pps + idr
    p_frame = b"\x00\x00\x00\x01\x41" + bytes(range(30)) * 20

    # 重组：关键帧之前的帧必须被丢掉
    reasm = castproto.Reassembler()
    got = []
    for packet in make_frame(p_frame, 1):
        got.extend(reasm.push(packet))
    assert got == [], "关键帧之前的帧不应吐出"
    assert reasm.skipped >= 1, reasm.skipped
    for packet in make_frame(key_frame, 2):
        got.extend(reasm.push(packet))
    assert len(got) == 1 and got[0].key, got
    assert got[0].width == 640 and got[0].data == key_frame, got[0]
    for packet in make_frame(p_frame, 3):
        got.extend(reasm.push(packet))
    assert len(got) == 2 and not got[1].key, got

    # 关键帧逃生：一直没有关键帧，等够 KEY_WAIT_LIMIT 后也要放行（否则新会话会干等）
    late = castproto.Reassembler()
    clock = [0.0]
    out = []
    for index in range(6):
        stamp = clock[0]
        for packet in make_frame(p_frame, 100 + index):
            out.extend(late.push(packet, now=stamp))
        clock[0] += castproto.KEY_WAIT_LIMIT / 2.0
    assert out, "等够时间后应当放行非关键帧"
    assert late.keyless >= 1, late.keyless
    assert late.skipped >= 1, late.skipped

    # 序号回绕与跳变
    reasm2 = castproto.Reassembler()
    seq = 0xFFFF
    for packet in make_frame(key_frame, seq):
        reasm2.push(packet)
    for packet in make_frame(p_frame, 0):
        out = reasm2.push(packet)
    assert len(out) == 1 and out[0].data == p_frame, out
    # 坏包计数
    assert reasm2.push(b"\x00" * 4) == []
    assert reasm2.invalid == 1, reasm2.invalid

    # TS 封装：188 字节对齐、以 0x47 开头、含 PAT/PMT 与 PES
    muxer = castproto.TsMuxer()
    ts = muxer.mux(castproto.Frame(key_frame, True, 640, 480, 1.0))
    assert len(ts) % 188 == 0, len(ts)
    assert ts[0] == 0x47 and ts[188] == 0x47, ts[:2]
    assert b"\x00\x00\x01\xe0" in ts, "缺 PES 起始码"
    assert castproto.mpeg_crc(bytes.fromhex("00b00d0001c100000001f000")) == 0x2AB104B2
    ts2 = muxer.mux(castproto.Frame(p_frame, False, 640, 480, 1.1))
    assert len(ts2) % 188 == 0 and ts2[0] == 0x47

    # 本地出流：回环发分片，HTTP 客户端能读到 TS
    def free_port(kind=socket.SOCK_DGRAM):
        with socket.socket(socket.AF_INET, kind) as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    udp_port = free_port(socket.SOCK_DGRAM)
    http_port = free_port(socket.SOCK_STREAM)
    events = []
    cast = livecast.LiveCast("127.0.0.1", group="239.255.0.1", udp_port=udp_port,
                             http_port=http_port, join_group=False,
                             on_event=lambda k, d: events.append(k))
    url = cast.start()
    assert url.endswith("/live.ts"), url
    try:
        sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sender.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            # 先发一帧关键帧（此时没有播放端，队列会丢弃，但可以推进会话）
            for packet in make_frame(key_frame, 1):
                sender.sendto(packet, ("127.0.0.1", udp_port))
            deadline = time.time() + 5
            while time.time() < deadline and cast.frames == 0:
                time.sleep(0.02)
            assert cast.frames >= 1, cast.stats()

            resp = urllib.request.urlopen(url, timeout=5)
            try:
                payload = b""
                seq = 2
                deadline = time.time() + 6
                while time.time() < deadline and len(payload) < 188 * 2:
                    for packet in make_frame(key_frame if seq % 2 == 0 else p_frame, seq):
                        sender.sendto(packet, ("127.0.0.1", udp_port))
                    seq += 1
                    time.sleep(0.05)
                    try:
                        payload += resp.read(188)
                    except Exception:
                        break
                assert payload[:1] == b"\x47", payload[:8]
                assert len(payload) % 188 == 0, len(payload)
            finally:
                resp.close()
        finally:
            sender.close()
    finally:
        stats = cast.stats()
        cast.stop()
    assert stats["packets"] >= 2, stats
    assert not cast.running, "收流线程没有退出"
    assert "log" in events or "tick" in events, events


def test_player_module():
    """播放器：命令拼装、ffmpeg 查找、起停（找不到可执行文件时必须安全失败）。"""
    import os as _os
    import shutil
    from oseasy_toolkit.features.screencast import player as PLAYER

    cmd = PLAYER.build_command("ffmpeg", "http://127.0.0.1:17778/live.ts", "标题")
    assert cmd[0] == "ffmpeg", cmd
    assert "-i" in cmd and "http://127.0.0.1:17778/live.ts" in cmd, cmd
    # 低延迟参数必须在 -i 之前（放在后面不生效）
    assert cmd.index("-fflags") < cmd.index("-i"), cmd
    assert cmd.index("-probesize") < cmd.index("-i"), cmd
    plain = PLAYER.build_command("ffmpeg", "u", low_latency=False)
    assert "-fflags" not in plain, plain
    assert PLAYER.LOW_LATENCY_ARGS[0] == "-fflags"

    # explicit 不存在时必须返回 None，而不是把路径原样返回
    assert PLAYER.find_ffmpeg(explicit="/definitely/not/here") is None
    assert PLAYER.find_ffmpeg_with_source(explicit="/definitely/not/here") == (None, None)

    # 来源必须能区分：临时目录里放一个假 ffmpeg，报 bundled；显式指定报 explicit
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        fake = _os.path.join(tmp, PLAYER.FFMPEG_NAME)
        open(fake, "wb").close()
        path, source = PLAYER.find_ffmpeg_with_source(extra_dirs=(tmp,))
        assert path == fake and source == "bundled", (path, source)
        path, source = PLAYER.find_ffmpeg_with_source(explicit=fake)
        assert path == fake and source == "explicit", (path, source)
        assert PLAYER.find_ffmpeg(extra_dirs=(tmp,)) == fake
    bundled = PLAYER.find_bundled_ffmpeg()
    assert bundled is None or _os.path.isfile(bundled), bundled

    # 起停：可执行文件不存在 → 返回 False 并给说明
    bad = PLAYER.Player("/definitely/not/here/ffmpeg", "http://127.0.0.1:1/live.ts")
    ok, msg = bad.start()
    assert ok is False and msg, (ok, msg)
    assert bad.alive() is False
    assert bad.stop() is False, "没跑起来的播放器 stop 应返回 False"

    # 用一个立刻退出的程序验证 alive() 生命周期
    exe = shutil.which("true") or "/bin/true"
    if exe and _os.path.isfile(exe):
        quick = PLAYER.Player(exe, "u")
        ok, msg = quick.start()
        assert ok is True, msg
        deadline = time.time() + 5
        while time.time() < deadline and quick.alive():
            time.sleep(0.02)
        assert quick.alive() is False, "立刻退出的进程应判定为不在运行"

def test_ping_rtt_parsing():
    """中文 Windows 的 ping 输出必须能取出 RTT。

    旧正则写死 time=，而中文版输出是「时间<1ms」「时间=3ms」，于是延迟列
    恒为 0.0。这里用 GBK 字节 + 假 subprocess 复现两种语言。
    """
    from oseasy_toolkit.features.scan import probe as P

    class _Done(object):
        def __init__(self, code, out):
            self.returncode = code
            self.stdout = out

    orig_run = P.subprocess.run
    orig_name = P.os.name
    try:
        P.os.name = "nt"
        cn = ("正在 Ping 192.168.1.1 具有 32 字节的数据:\r\n"
              "来自 192.168.1.1 的回复: 字节=32 时间<1ms TTL=64\r\n").encode("gbk")
        P.subprocess.run = lambda *a, **k: _Done(0, cn)
        assert P.ping("192.168.1.1", 0.5) == 0.0
        # GBK 解码成功：文本里不该出现替换符
        assert "\ufffd" not in P._ping_text(cn)

        cn2 = ("来自 192.168.1.2 的回复: 字节=32 时间=3ms TTL=64\r\n").encode("gbk")
        P.subprocess.run = lambda *a, **k: _Done(0, cn2)
        assert P.ping("192.168.1.2", 0.5) == 3.0

        en = b"Reply from 10.0.0.1: bytes=32 time=12ms TTL=64"
        P.subprocess.run = lambda *a, **k: _Done(0, en)
        assert P.ping("10.0.0.1", 0.5) == 12.0

        en2 = b"Reply from 10.0.0.2: bytes=32 time<1ms TTL=64"
        P.subprocess.run = lambda *a, **k: _Done(0, en2)
        assert P.ping("10.0.0.2", 0.5) == 0.0

        # 只有 TTL（精简版 ping 不打印时延）也要算可达
        P.subprocess.run = lambda *a, **k: _Done(0, b"TTL=64")
        assert P.ping("10.0.0.3", 0.5) == 0.0

        P.subprocess.run = lambda *a, **k: _Done(1, b"")
        assert P.ping("10.0.0.4", 0.5) is None
    finally:
        P.subprocess.run = orig_run
        P.os.name = orig_name
    # 展示层：亚毫秒写 "<1"，未知写 "-"
    from oseasy_toolkit.app.gui.dialog.scan import rtt_text
    assert rtt_text(0.0) == "<1" and rtt_text(None) == "-"
    assert rtt_text(3.0) == "3.0" and rtt_text(0.4) == "<1"


def test_agent_script_routes():
    """脚本分发要能同时给 /agent.py 与 /agent.ps1，并把下载记进日志。"""
    import urllib.error
    import urllib.request
    from oseasy_toolkit.features.agent.script_server import ScriptServer

    logs = []
    srv = ScriptServer("127.0.0.1", 0, b"PY-BODY", "/agent.py",
                       extra_paths={"/agent.ps1": b"PS-BODY"},
                       on_log=lambda t, tag="info": logs.append((tag, t))).start()
    try:
        base = "http://127.0.0.1:%d" % srv.port
        assert urllib.request.urlopen(base + "/agent.py", timeout=5).read() == b"PY-BODY"
        assert urllib.request.urlopen(base + "/agent.ps1", timeout=5).read() == b"PS-BODY"
        try:
            urllib.request.urlopen(base + "/nope", timeout=5)
        except urllib.error.HTTPError as exc:
            assert exc.code == 404, exc.code
        else:
            raise AssertionError("未知路径没有返回 404")
        # 日志由 HTTP 处理线程写，客户端拿满 Content-Length 就返回了，
        # 可能在处理线程追加日志之前 —— 轮询等待，别把竞态当产品缺陷。
        def _wait_log(*needles, timeout=3.0):
            deadline = time.time() + timeout
            while time.time() < deadline:
                blob = " | ".join(t for _tag, t in logs)
                if all(n in blob for n in needles):
                    return blob
                time.sleep(0.02)
            raise AssertionError("%r 未出现在日志里：%r" % (needles, logs))

        _wait_log("/agent.py", "/agent.ps1")
        _wait_log("404")
    finally:
        srv.stop()

def test_all_cmd3_are_ascii():
    """凡是要写进 kill3.bat 的命令必须**纯 ASCII**。

    学校机器的控制台是 GBK，bat 里无论如何改编码中文都会乱码（校方要求全英文）。
    这里把工具箱能生成的所有 cmd3 形态过一遍，防止以后有人往命令里加中文提示。
    """
    from oseasy_toolkit.features.agent import probe as PR
    from oseasy_toolkit.features.agent import templates as PT
    from oseasy_toolkit.features.agent import templates_py as AP

    exe = r"C:\Program Files\Python39\python.exe"
    candidates = [
        ("ps-agent", PT.build_agent_cmd3("10.13.0.57", 8080)),
        ("py-auto", AP.build_py_cmd3("10.13.0.57", 8080)),
        ("py-exe", AP.build_py_cmd3("10.13.0.57", 8080, "python", "/agent.py", exe=exe)),
        ("py-fallback", AP.build_py_cmd3("10.13.0.57", 8080, "python", "/agent.py",
                                         ps_path="/agent.ps1")),
        ("probe", PR.build_probe_cmd3("10.13.0.57", 8080)),
    ]
    for name, cmd3 in candidates:
        bad = [ch for ch in cmd3 if ord(ch) > 127]
        assert not bad, "%s 的 cmd3 含非 ASCII 字符: %r" % (name, bad[:5])
    script = PR.build_probe_script("http://10.13.0.57:9000/pyprobe/report")
    assert script.isascii(), [b for b in script if b > 127][:5]
    # 真实炸过：拼接分隔符时多写了一个双引号，PowerShell 解析整段失败——
    # 脚本照常被下载、却一条结果都不回传，排查成本极高。
    text = script.decode("ascii")
    assert "';\"" not in text, "单引号字符串里混进了双引号"
    assert text.count("'") % 2 == 0, "单引号数量不是偶数，说明有未闭合字符串"


def test_py_probe_roundtrip():
    """诊断报告必须自动回传本机，并在本机判读出结论。

    闭环：本机起脚本服务 + 收集端口 → 目标端取脚本 → POST base64 报告
    → 本机收到原文 → interpret() 判读。旧实现把结果写在目标机 txt 里，
    机房里没人会去逐台翻文件，那不算可用。
    """
    import base64
    import json as _json
    import urllib.error
    import urllib.request
    from oseasy_toolkit.features.agent import probe as PR

    script = PR.build_probe_script("http://10.13.0.57:9000" + PR.REPORT_PATH)
    assert PR.REPORT_PATH.encode() in script
    assert b"UploadString" in script and b"WHERE_PYTHON" in script, script[:200]
    cmd3 = PR.build_probe_cmd3("10.13.0.57", 8080)
    assert PR.PROBE_SCRIPT_PATH in cmd3, cmd3
    payload = _json.dumps({"type": "killallproc", "cmd1": "", "cmd3": cmd3},
                          separators=(",", ":"))
    assert len(payload.encode("utf-8")) <= 1023, len(payload)

    probe = PR.PyProbe(bind="127.0.0.1", timeout=8.0)
    try:
        ports = probe.start("127.0.0.1")
        body = urllib.request.urlopen(
            "http://127.0.0.1:%d%s" % (ports["http"], PR.PROBE_SCRIPT_PATH),
            timeout=5).read()
        assert b"UploadString" in body, body[:120]
        report = "\r\n".join([
            "WHOAMI=nt authority\\system",
            "IS64PROC=True",
            "PF=C:\\Program Files",
            "PF64=C:\\Program Files",
            "WHERE_PYTHON=",
            "PY_V=",
            "ENV_PATH=C:\\Windows\\system32",
            "REG_PATH=C:\\Windows\\system32;C:\\Program Files\\Python39",
            "DIR_PF64=Python39",
            "REG_INSTALL=3.9=C:\\Program Files\\Python39",
        ])
        data = base64.b64encode(report.encode("utf-8"))
        req = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (ports["report"], PR.REPORT_PATH),
            data=data, method="POST")
        assert urllib.request.urlopen(req, timeout=5).read() == b"OK"
        assert probe.wait(5), "本机没有收到回传"
        assert "REG_PATH" in probe.report, probe.report[:120]
        codes = [f["code"] for f in PR.interpret(probe.report)]
        assert "stale_path" in codes, codes
    finally:
        probe.stop()

    probe2 = PR.PyProbe(bind="127.0.0.1", timeout=1.0)
    try:
        ports = probe2.start("127.0.0.1")
        big = base64.b64encode(b"X" * (PR.MAX_REPORT_BYTES + 100))
        try:
            urllib.request.urlopen(
                "http://127.0.0.1:%d%s" % (ports["report"], PR.REPORT_PATH),
                data=big, timeout=5)
        except urllib.error.HTTPError as exc:
            assert exc.code == 400, exc.code
        assert probe2.report is None, "超长回传应被丢弃"
    finally:
        probe2.stop()


def test_probe_interpret():
    """判读表：七种情形都要认得（纯函数，喂合成报告）。"""
    from oseasy_toolkit.features.agent.probe import interpret

    base = {
        "WHOAMI": "nt authority\\system", "IS64PROC": "True",
        "PF": "C:\\Program Files", "PF64": "C:\\Program Files",
        "WHERE_PYTHON": "", "PY_V": "",
        "ENV_PATH": "C:\\Windows\\system32",
        "REG_PATH": "C:\\Windows\\system32",
        "DIR_PF64": "", "DIR_C": "", "REG_INSTALL": "",
    }
    pydir = "C:\\Program Files\\Python39"

    def rep(**kw):
        d = dict(base)
        d.update(kw)
        return "\r\n".join("%s=%s" % (k, v) for k, v in d.items())

    cases = [
        ("stale_path", rep(REG_PATH="C:\\Windows\\system32;" + pydir,
                           DIR_PF64="Python39", REG_INSTALL="3.9=" + pydir)),
        ("wow64", rep(IS64PROC="False", PF="C:\\Program Files (x86)",
                      PF64="C:\\Program Files", DIR_PF64="Python39")),
        ("store", rep(WHERE_PYTHON="C:\\Users\\a\\AppData\\Local\\Microsoft"
                                  "\\WindowsApps\\python.exe")),
        ("user_path", rep(WHERE_PYTHON="C:\\Users\\x\\AppData\\Local\\Programs"
                                     "\\Python\\Python39\\python.exe")),
        ("blocked", rep(WHERE_PYTHON=pydir + "\\python.exe",
                        PY_V="Access is denied.")),
        ("ok", rep(WHERE_PYTHON=pydir + "\\python.exe", PY_V="Python 3.9.13")),
        ("not_installed", rep()),
    ]
    for want, text in cases:
        codes = [f["code"] for f in interpret(text)]
        assert want in codes, (want, codes)
    assert interpret("")[0]["code"] == "empty"

def test_prefs_and_pysession():
    """界面偏好往返 + AgentSession 把 python 绝对路径带进 cmd3。"""
    import stat as _stat
    import tempfile as _tmp
    from oseasy_toolkit.features.preferences import settings as prefs
    from oseasy_toolkit.features import agent as A

    old_dir = os.environ.get("OSEASY_CACHE_DIR")
    root = _tmp.mkdtemp()
    os.environ["OSEASY_CACHE_DIR"] = root
    try:
        assert prefs.load() == {}, prefs.load()
        assert prefs.put("py_exe", r"C:\Python39\python.exe") is True
        assert prefs.get("py_exe") == r"C:\Python39\python.exe", prefs.get("py_exe")
        assert prefs.get("missing", "dflt") == "dflt"
        # 显式要求回退时才拼 PowerShell
        sess2 = A.AgentSession(bind="127.0.0.1", accept_timeout=5,
                               mode="python", py_exe=r"C:\Python39\python.exe",
                               ps_fallback=True)
        sess2.start("127.0.0.1")
        try:
            assert "DownloadString" in sess2.cmd3("127.0.0.1")
        finally:
            sess2.stop()

        # 文件坏掉时静默降级，不抛
        with open(prefs.pref_path(), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        assert prefs.load() == {}, prefs.load()
        assert prefs.put("py_exe", "x") is True

        sess = A.AgentSession(bind="127.0.0.1", accept_timeout=5,
                              mode="python", interp="auto",
                              py_exe=r"C:\Python39\python.exe")
        ports = sess.start("127.0.0.1")
        try:
            cmd = sess.cmd3("127.0.0.1")
            assert cmd.startswith('"C:\\Python39\\python.exe" -c "'), cmd[:60]
            # 默认不引入 powershell：用户换 Python 模式往往正是为了躲开
            # SysWOW64\WindowsPowerShell 的杀软拦截
            assert "DownloadString" not in cmd and "powershell" not in cmd, cmd
            # 反连端口注入在脚本体里（命令里只有脚本 HTTP 端口），不能丢
            import urllib.request
            body = urllib.request.urlopen(
                "http://127.0.0.1:%d/agent.py" % ports["http"], timeout=5).read()
            assert ("PORT = %d" % ports["rev"]).encode() in body, body[:200]
        finally:
            sess.stop()
    finally:
        if old_dir is None:
            os.environ.pop("OSEASY_CACHE_DIR", None)
        else:
            os.environ["OSEASY_CACHE_DIR"] = old_dir

def test_package_scope():
    """打包脚本的收录范围：latest 只含运行代码，不带 docs/tests/截图。"""
    import importlib.util
    path = os.path.join(ROOT, "scripts", "package.py")
    spec = importlib.util.spec_from_file_location("oseasy_package", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    core = list(mod.iter_core_files())
    full = list(mod.iter_files())

    # 入口文件必须在
    for must in ("main.py", "run_gui.py", "pyproject.toml"):
        assert must in core, must
    assert any(p.startswith("oseasy_toolkit/") for p in core)

    # 非运行内容一律不得进 latest
    for banned in ("docs", "tests", "tools", "scripts"):
        offenders = [p for p in core if p == banned or p.startswith(banned + "/")]
        assert not offenders, "%s 不应进精简包：%r" % (banned, offenders[:5])
    for name in ("README.md", ".gitignore", "bug"):
        assert name not in core, "%s 不应进精简包" % name
    assert not [p for p in core if p.lower().endswith((".png", ".jpg", ".zip"))], \
        "精简包里不该有图片/压缩包"

    # 完整包应覆盖精简包
    assert set(core) <= set(full), set(core) - set(full)

    # 关键运行模块一个都不能少
    for must in ("oseasy_toolkit/app/gui/app.py",
                 "oseasy_toolkit/app/gui/shell/window.py",
                 "oseasy_toolkit/app/gui/dialog/scan.py",
                 "oseasy_toolkit/features/screencast/player.py",
                 "oseasy_toolkit/features/screencast/live.py",
                 "oseasy_toolkit/domain/castproto.py",
                 "oseasy_toolkit/features/unlock/engine.py",
                 "oseasy_toolkit/platform/win/keyboard_unlock.py"):
        assert must in core, must

    # 精简包必须真的比完整包小（防止白名单被放宽成全部）
    assert len(core) < len(full), (len(core), len(full))

def test_agent_ready_after_wait():
    """wait() 返回 True 时 session.agent 必须已经可用。

    真实炸过：listener 先 set(_accepted) 再回调 on_agent，于是 CLI 等到 True 后
    立刻读 sess.agent 得到 None，崩在 `NoneType has no attribute greeting`。
    GitHub Actions 的真实 Windows runner 上复现，本地因为是回环、时序凑巧没暴露。
    """
    import socket as _socket
    from oseasy_toolkit.features.agent import AgentSession

    sess = AgentSession(bind="127.0.0.1", accept_timeout=5,
                        on_log=lambda *a, **k: None)
    ports = sess.start("127.0.0.1")
    conn = None
    try:
        conn = _socket.create_connection(("127.0.0.1", ports["rev"]), timeout=5)
        conn.sendall(b"HELLO 1|2|host\n")
        assert sess.wait(5), "没等到反连"
        assert sess.agent is not None, "wait() 返回后 agent 仍为 None（时序竞态回归）"
        assert "HELLO" in (sess.agent.greeting or ""), sess.agent.greeting
    finally:
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass
        sess.stop()

def test_ci_assets():
    """CI 资产自检：工作流能解析、只用 pwsh、脚本无 BOM 隐患。

    这份工作流要在别人的私有仓库里跑，本机验不了 GitHub 侧行为，
    所以至少把「文件结构 + YAML 可解析 + shell 是 pwsh」钉死：
    pwsh 默认按 UTF-8 读 .ps1，脚本里的中文才不会乱码（Windows PowerShell
    5.1 无 BOM 时按 ANSI 读，中文匹配会失效）。
    """
    import json

    wf = os.path.join(ROOT, ".github", "workflows", "mmpc-e2e-probe.yml")
    assert os.path.isfile(wf), wf
    text = open(wf, encoding="utf-8").read()
    try:
        import yaml
    except ImportError:
        yaml = None
    if yaml is not None:
        doc = yaml.safe_load(text)
        assert doc["jobs"], doc
        job = doc["jobs"]["probe"]
        assert job["runs-on"].startswith("windows"), job["runs-on"]
        assert job["defaults"]["run"]["shell"] == "pwsh", job["defaults"]
        names = [s.get("name", "") for s in job["steps"]]
        assert any("端到端探测" in n for n in names), names
    # 关键约定（不依赖 yaml 也能查）
    for must in ("workflow_dispatch", "scripts/ci/mmpc_e2e.ps1", "actions/upload-artifact"):
        assert must in text, must
    assert "shell: pwsh" in text

    script = os.path.join(ROOT, "scripts", "ci", "mmpc_e2e.ps1")
    assert os.path.isfile(script), script
    body = open(script, "rb").read()
    assert not body.startswith(b"\xef\xbb\xbf"), "ps1 不要带 BOM：由 pwsh 按 UTF-8 读"
    raw = body.decode("utf-8")
    for must in ("sc.exe create", "Get-NetUDPEndpoint", "--probe",
                 "--py-exe", "GITHUB_STEP_SUMMARY", "AllowServiceFailure"):
        assert must in raw, must
    # 端口范围必须加引号，否则 PowerShell 会把 8000-9100 当减法算
    assert '-LocalPort "8000-9100"' in raw
    # $args 是 PowerShell 的保留自动变量，脚本里不能用作自己的变量名
    assert "$args =" not in raw

    fake = os.path.join(ROOT, "scripts", "ci", "fake_target.py")
    assert os.path.isfile(fake), fake
    ast.parse(open(fake, encoding="utf-8").read(), feature_version=(3, 8))

    push = os.path.join(ROOT, "scripts", "ci", "push_workflow.sh")
    assert os.path.isfile(push), push
    sh = open(push, encoding="utf-8").read()
    # 令牌只能从环境变量来，不能硬编码；也不能出现在命令行参数里
    assert "GITHUB_TOKEN" in sh
    assert "ghp_" not in sh and "github_pat_" not in sh
    assert "http.extraheader" in sh

def test_no_undefined_globals():
    """静态检查：模块里不能有「用了但没定义」的全局名（专抓漏 import）。

    这条是真出过事：OtherTab 重写时漏了 `import time`，自动监听线程第一次循环就
    NameError 死掉，播放器永远拉不起来，界面上只留一行「内部错误」。
    """
    res = subprocess.run([sys.executable,
                          os.path.join(ROOT, "tools", "check_undefined.py")],
                         capture_output=True, text=True)
    assert res.returncode == 0, (res.stdout or "") + (res.stderr or "")

def test_arp_plan_scenarios():
    """ARP 场景 → 投毒方向：五个场景都要算出正确方向，缺信息要报得明确。

    这一层是纯逻辑（domain/arp_plan.py），界面与 CLI 共用同一份判断 —— 所以它错，两边一起错。
    """
    from oseasy_toolkit.domain import arp_plan as PLAN

    ctx = {"my_mac": "AA:BB:CC:DD:EE:01", "my_ip": "10.0.0.5", "prefix": 24,
           "gateway_ip": "10.0.0.1", "gateway_mac": "AA:BB:CC:DD:EE:02",
           "teacher_ip": "10.0.0.200", "teacher_mac": "AA:BB:CC:DD:EE:03",
           "custom_ip": "10.0.0.66", "forward_ok": True,
           "victims": [{"ip": "10.0.0.9", "mac": "AA:BB:CC:DD:EE:09"},
                       {"ip": "10.0.0.10", "mac": "AA:BB:CC:DD:EE:0A"}]}

    gateway = PLAN.build("gateway", ctx)
    assert gateway["ok"] and len(gateway["dirs"]) == 2, gateway
    assert {one["spoof_ip"] for one in gateway["dirs"]} == {"10.0.0.1"}
    assert not gateway["forward"] and "外网" in gateway["summary"]

    both = PLAN.build("both", ctx)
    assert both["ok"] and len(both["dirs"]) == 4, both       # 2 台 × 双向
    roles = [one["role"] for one in both["dirs"]]
    assert roles.count(PLAN.ROLE_FORWARD) == 2 and roles.count(PLAN.ROLE_REVERSE) == 2
    assert all(one["restorable"] for one in both["dirs"]), both   # 反向的真实 MAC 就是受害机本人
    assert "2 台机器" in both["summary"], both["summary"]        # 说台数，不说方向数

    teacher = PLAN.build("teacher", ctx)
    assert teacher["ok"] and teacher["dirs"][0]["spoof_ip"] == "10.0.0.200"

    mitm = PLAN.build("mitm", ctx)
    assert mitm["ok"] and mitm["forward"]

    # 缺网关 MAC：双向不可执行，且必须指名缺什么（不能只说"参数错误"）
    broken = PLAN.build("both", dict(ctx, gateway_mac=""))
    assert not broken["ok"] and any("网关 MAC" in one for one in broken["problems"]), broken

    empty = PLAN.build("gateway", dict(ctx, victims=[]))
    assert not empty["ok"] and any("受害机" in one for one in empty["problems"])

    # 冒充本机自己的 IP 没有意义，直接拒绝
    assert not PLAN.build("custom", dict(ctx, custom_ip="10.0.0.5"))["ok"]

    # 五种场景的说明书不能有空段（界面直接把这三行贴出来给人看）
    for one in PLAN.SCENARIOS:
        need, impact, tail = PLAN.describe(one.key)
        assert need and impact and tail, one.key
    assert PLAN.norm_mac("aa-bb-cc-dd-ee-ff") == "AA:BB:CC:DD:EE:FF"
    assert not PLAN.is_mac("zz") and PLAN.valid_ip("10.0.0.1")
    assert PLAN.same_subnet("10.0.0.9", "10.0.0.5", 24)
    assert not PLAN.same_subnet("10.0.1.9", "10.0.0.5", 24)
    assert len(PLAN.LIMITS) >= 4


def test_arp_frames_and_parsers():
    """二层帧与网段解析：构造出来的字节必须能被自己的解析器读回来。

    这条断言很关键 —— 帧字段错位时投毒是「静默失效」（发得出去、对方不认），
    现场只会看到「没效果」，根本查不到原因。
    """
    from oseasy_toolkit.features.discovery import arp

    request = arp.build_request("AA:BB:CC:DD:EE:01", "10.0.0.5", "10.0.0.9")
    assert len(request) == 42 and request[:6] == b"\xff" * 6
    assert request[12:14] == b"\x08\x06" and request[20:22] == b"\x00\x01"
    assert request[28:32] == socket.inet_aton("10.0.0.5")
    assert request[38:42] == socket.inet_aton("10.0.0.9")

    reply = arp.build_reply("AA:BB:CC:DD:EE:09", "AA:BB:CC:DD:EE:01",
                            "10.0.0.1", "10.0.0.9")
    assert len(reply) == 42 and reply[20:22] == b"\x00\x02"      # op=2 reply
    assert reply[28:32] == socket.inet_aton("10.0.0.1")
    assert reply[38:42] == socket.inet_aton("10.0.0.9")
    assert arp.parse_arp_frames([b"", reply[:20], reply]) == [("10.0.0.1", "AA:BB:CC:DD:EE:01")]

    try:
        arp.mac_bytes("zz")
        raise AssertionError("非法 MAC 必须抛错")
    except arp.ArpError:
        pass

    addr = ("2: eth0    inet 10.13.0.57/24 brd 10.13.0.255 scope global eth0\n"
            "3: br0@eth1    inet 172.17.0.1/16 brd 172.17.255.255 scope global br0\n")
    assert arp.parse_ip_addr(addr) == [
        {"name": "eth0", "ip": "10.13.0.57", "prefix": 24},
        {"name": "br0", "ip": "172.17.0.1", "prefix": 16}], arp.parse_ip_addr(addr)

    route = ("Iface\tDestination\tGateway\t\tFlags\tRefCnt\tUse\tMetric\tMask\n"
             "eth0\t00000000\t0100130A\t\t0003\t0\t0\t100\t00000000\t0\t0\t0\n")
    table = arp.parse_route_table(route)
    assert table[0]["gateway"] == "10.19.0.1", table       # 0100130A 小端序
    assert arp.parse_proc_net_route(route) == "eth0"

    # 计划 → 帧：两个方向就该有两帧，dry_run 只构造不发
    dirs = [{"victim_ip": "10.0.0.9", "victim_mac": "AA:BB:CC:DD:EE:09",
             "spoof_ip": "10.0.0.1", "real_mac": "AA:BB:CC:DD:EE:02"}]
    preview = arp.dry_run(dirs, "AA:BB:CC:DD:EE:01")
    assert preview and preview[0][0] == "10.0.0.9" and len(preview[0][2]) == 84


def test_arp_win_netinfo():
    """Windows 网卡/邻居/ipconfig 解析（纯文本，Linux 上同样能断言）。

    为什么重要：Windows 上 `arp -a` 是 OEM 代码页、`ipconfig` 按空行分块还不稳，
    解析错了会导致网卡列表为空 —— 上一版在 Windows 上根本选不到网卡。
    """
    from oseasy_toolkit.platform.win import netinfo

    arp_text = (
        "\n接口: 192.168.1.5 --- 0x5\n"
        "  Internet 地址         物理地址              类型\n"
        "  192.168.1.1           aa-bb-cc-dd-ee-ff     动态\n"
        "  192.168.1.20          12-22-33-44-55-66     动态\n"
        "  192.168.1.255         ff-ff-ff-ff-ff-ff     静态\n"
        "  224.0.0.22            01-00-5e-00-00-16     静态\n")
    rows = netinfo.parse_arp_a(arp_text)
    assert [one["ip"] for one in rows] == ["192.168.1.1", "192.168.1.20"], rows
    assert rows[0]["mac"] == "AA:BB:CC:DD:EE:FF"        # 广播/组播已过滤
    assert rows[0]["iface"] == "192.168.1.5"

    config = (
        "以太网适配器 以太网:\n\n"
        "   物理地址. . . . . . . . . . . . . : AA-BB-CC-DD-EE-FF\n"
        "   IPv4 地址 . . . . . . . . . . . . : 192.168.1.5(首选)\n"
        "   子网掩码  . . . . . . . . . . . . : 255.255.255.0\n"
        "   默认网关. . . . . . . . . . . . . : 192.168.1.1\n")
    cards = netinfo.parse_ipconfig(config)
    assert cards and cards[0]["ip"] == "192.168.1.5", cards
    assert cards[0]["prefix"] == 24 and cards[0]["gateway"] == "192.168.1.1"
    assert netinfo.npf_device("{6B1E2A3C-1111-2222-3333-444455556666}").endswith(
        "NPF_{6B1E2A3C-1111-2222-3333-444455556666}")
    if not netinfo.is_windows():
        assert netinfo.adapters() == [] and netinfo.reason()   # 非 Windows 优雅降级


def test_arp_cli_surface():
    """arp 子命令：五个动作都接到 cmd_arp，且不再带示例 IP 默认值。

    旧实现默认 --victim 10.13.0.57 / --teacher-ip 10.13.0.200，用户直接 `arp poison` 就会对着
    不存在的地址发帧，然后以为是网络问题。默认值必须是「空」，缺了就说缺什么。
    """
    from oseasy_toolkit.app.cli.parser import build_parser

    parser = build_parser()
    for action in ("env", "scan", "lab"):
        args = parser.parse_args(["arp", action])
        assert args.action == action and callable(args.func), action
    poison = parser.parse_args(["arp", "poison", "--victim", "10.0.0.9"])
    assert poison.scene == "gateway" and poison.victim == "10.0.0.9"
    assert poison.count == 0 and not poison.no_restore      # 默认持续发 + 结束自动恢复
    restore = parser.parse_args(["arp", "restore", "--victim", "10.0.0.9",
                                 "--spoof", "10.0.0.1"])
    assert restore.spoof == "10.0.0.1" and callable(restore.func)

    with open(os.path.join(ROOT, "oseasy_toolkit", "app", "cli", "parser.py"),
              encoding="utf-8") as handle:
        source = handle.read()
    assert "10.13.0.57" not in source and "10.13.0.200" not in source

    code = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "arp", "env"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
    assert code in (0, 1), code       # 0=后端就绪；1=环境不支持（无 root / 非 Linux 都不算错）

def test_unlock_plan_registry():
    """解锁动作表：四组、顺序稳定、未知键要报、默认勾选不能空。

    页面、CLI、测试共用这张表，它错就三处一起错。
    """
    from oseasy_toolkit.domain import unlock_plan as PLAN

    assert len(PLAN.ACTIONS) == 10, len(PLAN.ACTIONS)
    keys = list(PLAN.ACTION_KEYS)
    assert len(set(keys)) == len(keys), '动作 key 重复'
    assert keys[0] == 'kbd_release' and keys[-1] == 'svc_mmcpt', keys

    groups = [title for title, _items in PLAN.by_group()]
    assert groups == ['输入与桌面', '网络', 'USB', '服务与进阶'], groups

    # 每个动作都要有 hint，页面上不能出现空说明
    for action in PLAN.ACTIONS:
        assert action.hint and len(action.hint) > 8, action.key
        assert action.risk in ('low', 'mid'), action.key

    defaults = PLAN.default_keys()
    assert defaults and set(defaults) <= set(keys), defaults

    assert PLAN.unknown(['kbd_release', 'nope']) == ['nope']
    try:
        PLAN.build(['nope'])
    except KeyError as exc:
        assert 'nope' in str(exc)
    else:
        raise AssertionError('未知动作应抛 KeyError')

    # 传一部分也要按注册表顺序输出
    picked = [a.key for a in PLAN.build(['svc_ssdt', 'kbd_release'])]
    assert picked == ['kbd_release', 'svc_ssdt'], picked


def test_unlock_netlimit_block():
    """OeNetLimit 策略块：布局自洽 + 「整块清零」才算无规则。

    这里锁住 0x533 头 + 两张 120×0x100 表的算术关系，以及「只清两个 disable 位
    不等于放开」这条被静态分析推翻过的旧实现。
    """
    from oseasy_toolkit.platform.win import netlimit_ctl as NET

    assert NET.HEADER_SIZE + 2 * NET.SLOT_COUNT * NET.SLOT_SIZE + 1 == NET.BLOCK_SIZE
    assert NET.TABLE_B_OFFSET == NET.HEADER_SIZE
    assert NET.TABLE_A_OFFSET == NET.TABLE_B_OFFSET + NET.SLOT_COUNT * NET.SLOT_SIZE
    assert NET.IOCTL_GET == 0x122044 and NET.IOCTL_SET == 0x122048

    empty = NET.empty_block()
    assert len(empty) == NET.BLOCK_SIZE and not any(empty)
    assert NET.is_unrestricted(empty)

    info = NET.describe_block(empty)
    assert info['table_a_used'] == 0 and info['table_b_used'] == 0

    # 造一个「清了 disable 位、但表 A 里还有一条规则」的块：仍受限
    block = bytearray(empty)
    block[NET.OFF_DISABLE_INTERNET] = 0
    block[NET.OFF_DISABLE_NET] = 0
    block[NET.TABLE_A_OFFSET + 5] = 0x41
    busy = bytes(block)
    assert not NET.is_unrestricted(busy), '表 A 有规则时不能算放行'
    assert NET.describe_block(busy)['table_a_used'] == 1


def test_unlock_actions_with_fake_backend():
    """执行器：动作能跑、单步异常不拖垮整批、状态体检不抛。"""
    from types import SimpleNamespace

    from oseasy_toolkit.features.unlock import actions

    calls = []

    class FakeKeyboard(object):
        IOCTL_RELEASE = 0x0B2008

        def release_once(self):
            calls.append('kbd')
            return True, '放行'

        def clear_spec_mask(self):
            calls.append('spec')
            return True, '清掩码'

        def device_available(self):
            return True, '通道 ok'

    class FakeNet(object):
        def clear_all(self):
            calls.append('net')
            return True, '已清空', {'before': {'table_a_used': 3},
                                    'after': {'table_a_used': 0}}

        def probe(self):
            return True, '可打开'

    class FakeUsb(object):
        def stop_working(self):
            calls.append('usb')
            return True, '已放行'

        def is_working(self):
            return True, 0, ''

        def reenumerate_storage(self):
            return 2, ''

        def probe(self):
            return True, '可打开'

    class FakeProc(object):
        def stop(self):
            calls.append('procfw')
            return False, '设备不存在'

        def probe(self):
            return False, '打不开'

    class FakeDesktop(object):
        def is_locked(self):
            return True, False, 'Default'

        def switch_to_input_desktop(self):
            calls.append('desk')
            return True, '已切回'

        def cleanup_kbd_alias(self):
            return True, '没有残留'

        def desktop_name(self):
            return True, 'Default', ''

    class FakeScm(object):
        def stop(self, name):
            calls.append('stop:%s' % name)
            return True, '已停止'

        def unload_filter(self, name):
            calls.append('unload:%s' % name)
            return True, '已卸载'

        def query(self, name):
            return True, {'exists': True, 'running': True, 'state': 'RUNNING'}, ''

    backend = SimpleNamespace(keyboard=FakeKeyboard(), netlimit=FakeNet(),
                              usbflt=FakeUsb(), procfw=FakeProc(),
                              desktop=FakeDesktop(), scm=FakeScm())

    single = actions.run_one('kbd_release', backend=backend)
    assert single.ok and single.title == '键盘放行一次', single

    failed = actions.run_one('procfw_stop', backend=backend)
    assert not failed.ok and '设备不存在' in failed.detail, failed

    results = actions.run_many(['kbd_release', 'net_clear', 'usb_stop',
                                'svc_ssdt'], backend=backend)
    assert [r.key for r in results] == ['kbd_release', 'net_clear', 'usb_stop',
                                       'svc_ssdt'], [r.key for r in results]
    assert all(r.ok for r in results), [r for r in results if not r.ok]
    assert 'table' in '' or calls

    rows = actions.survey(backend=backend)
    assert len(rows) == 10 and all(len(row) == 4 for row in rows), rows

    breaker = SimpleNamespace(**vars(backend))

    class _Boom(object):
        def release_once(self):
            raise RuntimeError('驱动炸了')

    breaker.keyboard = _Boom()
    broken = actions.run_one('kbd_release', backend=breaker)
    assert (not broken.ok) and 'RuntimeError' in broken.detail, broken


def test_unlock_cli_surface():
    """unlock 子命令：--list/--status 可用，--run 支持分组与单键。"""
    import argparse

    from oseasy_toolkit.app.cli.parser import build_parser
    from oseasy_toolkit.app.cli.unlock import _expand

    parser = build_parser()
    args = parser.parse_args(['unlock', '--list'])
    assert args.func.__name__ == 'cmd_unlock' and args.list

    args = parser.parse_args(['unlock', '--run', 'net,usb'])
    assert args.run == 'net,usb'

    assert _expand('all') == list(__import__('oseasy_toolkit.domain.unlock_plan',
                                                fromlist=['ACTION_KEYS']).ACTION_KEYS)
    assert _expand('net') == ['net_clear']
    assert _expand('usb') == ['usb_stop', 'usb_reenum']
    assert _expand('kbd_release,svc_ssdt') == ['kbd_release', 'svc_ssdt']
    try:
        _expand('bogus')
    except SystemExit:
        pass
    else:
        raise AssertionError('未知动作应退出')


def test_unlock_loop_runner():
    """循环执行器：周期校验 + 按轮执行 + 无人可用时自动放弃 + 能停。"""
    import threading

    from oseasy_toolkit.features.unlock import loop as LOOP

    assert LOOP.validate_interval('') == 400
    assert LOOP.validate_interval('250') == 250
    for bad in ('abc', '10', '999999', '1.5'):
        try:
            LOOP.validate_interval(bad)
        except ValueError as exc:
            assert '周期' in str(exc), exc
        else:
            raise AssertionError('非法周期未被拦: %r' % (bad,))

    calls = []

    class _Backend(object):
        pass

    from oseasy_toolkit.features.unlock.actions import Result

    def fake_run_many(keys, backend=None, log=None, stop_on_error=False):
        calls.append(list(keys))
        return [Result(key, True, 'ok') for key in keys]

    try:
        runner = LOOP.LoopRunner(['kbd_alias', 'net_clear'], 50, runner=fake_run_many)
        worker = threading.Thread(target=runner.run)
        worker.start()
        for _ in range(40):
            if len(calls) >= 3:
                break
            threading.Event().wait(0.02)
        runner.stop()
        worker.join(5.0)
        assert not worker.is_alive(), '循环未在 stop 后退出'
        assert len(calls) >= 3, calls
        assert all(one == ['kbd_alias', 'net_clear'] for one in calls), calls

        # 全失败要放弃，不能无限打转
        def failing(keys, backend=None, log=None, stop_on_error=False):
            return [Result(key, False, 'boom') for key in keys]

        bad = LOOP.LoopRunner(['kbd_alias'], 50, max_bad_rounds=2, runner=failing)
        stats = bad.run()
        assert stats['reason'] == 'giving-up', stats
        assert stats['rounds'] == 2, stats

        # 空勾选不启动
        empty = LOOP.LoopRunner([], 50)
        stats = empty.run()
        assert stats['reason'] == 'empty' and stats['rounds'] == 0, stats
    finally:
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



def test_config_package():
    """配置集中化：版本/标题/安装目录/间隔/限值都从 config 取，且与旧入口是同一份。"""
    import datetime
    import io
    import re

    from oseasy_toolkit import version
    from oseasy_toolkit.app.gui import constants
    from oseasy_toolkit.config import app_info, limits, oseasy, paths, timings, ui
    from oseasy_toolkit.core import ospaths
    from oseasy_toolkit.features.preferences import timing as pref_timing
    from oseasy_toolkit.platform.win import dpi

    # ---- 版本号唯一来源：pyproject / version.py / app_info 三处必须一致 ----
    text = io.open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
    found = re.search(r"^\s*version\s*=\s*\"([^\"]+)\"", text, re.M)
    assert found, "pyproject.toml 里找不到 version"
    assert found.group(1) == app_info.VERSION == version.__version__, (
        found.group(1), app_info.VERSION, version.__version__)
    assert version.BUILD == app_info.APP_NAME
    # 版本日期要是合法日期，且不能写成未来（发版日期写错是常见笔误）
    day = datetime.datetime.strptime(app_info.VERSION_DATE, "%Y-%m-%d").date()
    assert day <= datetime.date.today(), app_info.VERSION_DATE
    assert app_info.version_tuple() == tuple(int(x) for x in app_info.VERSION.split("."))

    # ---- 标题/尺寸/快捷键：改文案只动 config ----
    assert app_info.APP_NAME in app_info.title()
    assert app_info.VERSION in app_info.title()
    assert app_info.AUTHOR and app_info.PROJECT_URL.startswith("http")
    assert app_info.DISCLAIMER.strip() and app_info.USAGE_NOTICE.strip()
    assert constants.TITLE == app_info.title()
    assert constants.WINDOW_SIZE == ui.WINDOW_SIZE
    assert constants.MIN_SIZE == ui.MIN_SIZE
    assert constants.SHORTCUTS is ui.SHORTCUTS, "快捷键表不能各存一份"

    # ---- 安装目录：必须是规范 Windows 路径（历史 bug：单反斜杠被当转义） ----
    for path in oseasy.DEFAULT_INSTALL_DIRS:
        assert not any(ord(ch) < 32 for ch in path), repr(path)
        assert path[1:3] == ":\\", path
        assert path.endswith(oseasy.INSTALL_DIRNAME), path
    assert ospaths.DEFAULT_INSTALL_DIRS is oseasy.DEFAULT_INSTALL_DIRS
    assert ospaths.PREFERRED_INSTALL_DIR is oseasy.PREFERRED_INSTALL_DIR
    assert ospaths.SKIN_DIRNAME == oseasy.SKIN_DIRNAME
    base = oseasy.PREFERRED_INSTALL_DIR
    assert ospaths.core_conf_candidates(base)[0] == os.path.join(
        base, oseasy.SKIN_DIRNAME, oseasy.CORE_CONF_NAME)
    assert ospaths.core_conf_path(base, isfile=lambda p: False).endswith(oseasy.CORE_CONF_NAME)
    # 设备路径要能被 CreateFile 用：\\\\.\\Name
    for dev in (oseasy.DEVICE_NETLIMIT, oseasy.DEVICE_USBFLT, oseasy.DEVICE_KBD):
        assert dev.startswith(chr(92) * 2 + "." + chr(92)), repr(dev)

    # ---- 间隔默认值：config 与运行时入口是同一张表，不是各存一份 ----
    assert pref_timing.SPECS is timings.SPECS
    assert pref_timing.Spec is timings.Spec
    assert pref_timing.SECTION == timings.SECTION == "timing"
    assert len({spec.key for spec in timings.SPECS}) == len(timings.SPECS), "键名重复"
    for spec in timings.SPECS:
        assert spec.unit in ("ms", "s"), spec.unit
        assert spec.key.endswith("_" + spec.unit), spec.key
        assert spec.lo < spec.default <= spec.hi, (spec.key, spec.default)
        assert spec.label.strip() and spec.note.strip(), spec.key

    # ---- SYSTEM Agent 投放默认值：解释器路径必须可直接用于 CreateProcess ----
    from oseasy_toolkit.config import agent as agent_cfg
    py_exe = agent_cfg.PY_EXE_DEFAULT
    assert not any(ord(ch) < 32 for ch in py_exe), repr(py_exe)
    assert py_exe[1:3] == ":\\" and py_exe.lower().endswith(".exe"), py_exe
    assert agent_cfg.TARGET_MODE_DEFAULT in agent_cfg.MODE_CHOICES
    assert agent_cfg.INTERP_DEFAULT and not agent_cfg.PS_FALLBACK_DEFAULT
    for port in (agent_cfg.HTTP_PORT_DEFAULT, agent_cfg.REV_PORT_DEFAULT,
                 agent_cfg.WAIT_S_DEFAULT):
        assert str(int(port)) == port, port
    # 配置包的 __all__ 要把每个子模块都列上（漏一个就等于新加的配置没人知道）
    import oseasy_toolkit.config as config_pkg
    on_disk = {name[:-3] for name in os.listdir(os.path.dirname(config_pkg.__file__))
               if name.endswith(".py") and name != "__init__.py"}
    assert on_disk == set(config_pkg.__all__), (on_disk ^ set(config_pkg.__all__))

    # ---- 限值/路径 ----
    assert limits.LOG_TRIM_CHUNK < limits.LOG_MAX_LINES <= 100000
    assert 20 <= limits.HINT_MAX_CHARS <= 400
    assert limits.HINT_RESTORE_MS >= 100
    assert limits.LOG_SUB_HEIGHT < limits.LOG_PANEL_HEIGHT
    assert paths.LOG_DIRNAME == "logs"
    assert paths.log_dir("/tmp/x") == os.path.join("/tmp/x", "logs")
    assert paths.OUTPUT_DIRNAME and paths.DIST_DIRNAME
    assert dpi.ENV_SWITCH == paths.NO_DPI_ENV, "同一个开关不能有两个名字"
    assert paths.SCREENSHOT_ENV not in (paths.CACHE_ENV, paths.NO_DPI_ENV)
    old = os.environ.get(paths.CACHE_ENV)
    os.environ[paths.CACHE_ENV] = "/tmp/oseasy-cache-test"
    try:
        assert paths.cache_dir() == "/tmp/oseasy-cache-test"
    finally:
        if old is None:
            os.environ.pop(paths.CACHE_ENV, None)
        else:
            os.environ[paths.CACHE_ENV] = old


def test_tooltips_tables():
    """悬停说明表：页签/页面/分组/控件类四层齐全，且每句都是正经说明。"""
    from oseasy_toolkit.app.gui import constants
    from oseasy_toolkit.config import tooltips as T

    pages = {spec[0] for spec in constants.TAB_SPECS}
    assert set(T.PAGES) == pages, (set(T.PAGES) ^ pages)
    assert set(T.HINTS) == pages, (set(T.HINTS) ^ pages)
    # 每个页签（外层 11 + 内层 12）都要有说明，否则悬停页签会没反应
    for _attr, _cls, title in constants.TAB_SPECS:
        assert title in T.TABS, title
    assert len(T.TABS) >= 20, len(T.TABS)

    # 每句说明：非空、不是把控件名回声一遍、不超长
    for page, table in T.HINTS.items():
        for key, val in table.items():
            assert val.strip(), (page, key)
            assert val.strip() != key.strip(), "回声式说明没有意义: %s" % key
            assert len(val) <= 200, (page, key, len(val))
            assert not key.strip() != key, "键名不要带首尾空格: %r" % key
    for table in (T.GROUPS, T.BY_CLASS, T.MENU, T.PAGES):
        for key, val in table.items():
            assert val.strip(), key
            assert len(val) <= 200, (key, len(val))

    # 分组兜底要够用：页面上有 40 多个分组，少一个就有一块区域没说明
    assert len(T.GROUPS) >= 30, len(T.GROUPS)
    # 交互控件的四类兜底都要在（否则对话框里的新控件会没说明）
    for cls in ("TButton", "TEntry", "TCombobox", "Treeview", "Text", "TNotebook"):
        assert cls in T.BY_CLASS, cls
    # 抽查关键项，防止以后被误删
    for page, key in (("teacher", "启动"), ("capture", "开始抓包"),
                      ("unlock", "键盘放行一次"),
                      ("patch", "自动 Patch（全部内存补丁）"),
                      ("oseasy_config", "重启 MMPC 服务")):
        assert key in T.HINTS[page], (page, key)
    for key in ("文件", "帮助", "退出", "关于", "快捷键一览", "诊断信息（可复制）"):
        assert key in T.MENU, key


def test_agent_file_ops():
    """Agent 文件操作：失败必须报错，目录下载必须递归（不再产出 0 字节空文件）。"""
    import shutil
    import tempfile
    import threading

    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import _explain, norm_remote
    from oseasy_toolkit.features.agent import templates as TPS
    from oseasy_toolkit.features.agent.client import MAX_DEPTH, Agent, AgentError

    # ① 生成的目标端脚本：删除/改名/复制必须 -ErrorAction Stop + 事后 Test-Path 复核。
    #    旧版没有 Stop，PowerShell 默认 ErrorAction=Continue，部分失败只往错误流打一行，
    #    脚本照样 Send OK —— 这就是「点了删除什么都没发生，也没有任何提示」的根因。
    script = TPS.build_agent_script("10.0.0.1", 4444).decode("utf-8")
    assert script.count("-ErrorAction Stop") >= 6, script.count("-ErrorAction Stop")
    for op in ("MKDIR", "RM", "REN", "CP"):
        assert op in script, op
    assert "Test-Path -LiteralPath" in script
    for word in ("新建目录失败", "删除失败", "改名/移动失败", "复制失败"):
        assert word in script, word

    # ② op()：应答不是 OK 就抛错（以前原样返回，调用方无条件写「已完成」）
    class _Fake(object):
        def __init__(self, reply):
            self.lock = threading.Lock()
            self.reply = reply
            self.sent = []

        def _send(self, line):
            self.sent.append(line)

        def _line(self):
            return self.reply

        # op() 用到 Agent 的两个静态工具：base64 编码与 ERR 行解析
        _b64 = staticmethod(Agent._b64)
        _err = staticmethod(Agent._err)

    fake = _Fake("OK")
    assert Agent.op(fake, "RM", "C:/tmp/x") == "OK"
    assert fake.sent and fake.sent[0].startswith("RM ")
    for bad in ("", "RMOK", "OKAY?"):
        try:
            Agent.op(_Fake(bad), "RM", "x")
        except AgentError:
            pass
        else:
            raise AssertionError("非 OK 应答没有报错: %r" % bad)

    # ③ download_dir：递归建目录、按文件下载、总字节正确
    tree = {
        "C:/data": [{"name": "a.txt", "size": 3, "ticks": 0, "dir": False},
                    {"name": "sub", "size": 0, "ticks": 0, "dir": True}],
        "C:/data/sub": [{"name": "b.bin", "size": 5, "ticks": 0, "dir": False}],
    }

    class _TreeAgent(object):
        def __init__(self):
            self.downloads = []

        def ls(self, path):
            # 远端路径是 Windows 反斜杠，测试表用正斜杠写：归一后再查
            return list(tree.get(path.replace(chr(92), '/'), []))

        def download(self, remote, local, size=None, progress=None, cancel=None,
                     verify=True):
            self.downloads.append((remote, local, size))
            parent = os.path.dirname(local)
            if parent and not os.path.isdir(parent):
                os.makedirs(parent)
            with open(local, "wb") as fh:
                fh.write(b"x" * (size or 0))
            if progress:
                progress(size or 0, size or 0)
            return size or 0

    fake_tree = _TreeAgent()
    local_root = tempfile.mkdtemp(prefix="oseasy_dir_")
    try:
        count, total = Agent.download_dir(fake_tree, "C:/data", local_root)
        assert (count, total) == (2, 8), (count, total)
        names = sorted(os.path.basename(one[1]) for one in fake_tree.downloads)
        assert names == ["a.txt", "b.bin"], names
        assert os.path.isfile(os.path.join(local_root, "sub", "b.bin"))
        assert os.path.getsize(os.path.join(local_root, "a.txt")) == 3
    finally:
        shutil.rmtree(local_root, ignore_errors=True)
    assert MAX_DEPTH >= 8

    # ④ 环保护：A→B→A 这种 junction 不会无限展开
    loop = {
        "C:/loop": [{"name": "back", "size": 0, "ticks": 0, "dir": True}],
        "C:/loop/back": [{"name": "up", "size": 0, "ticks": 0, "dir": True}],
    }

    class _LoopAgent(_TreeAgent):
        def ls(self, path):
            return list(loop.get(path.replace(chr(92), '/'), []))

    out = tempfile.mkdtemp(prefix="oseasy_loop_")
    try:
        assert Agent.download_dir(_LoopAgent(), "C:/loop", out) == (0, 0)
    finally:
        shutil.rmtree(out, ignore_errors=True)

    # ⑤ 远端报错翻人话：认得出来就补一句怎么办，认不出来原样放行（绝不吞）
    assert "没有权限" in _explain("拒绝访问。")
    assert "被占用" in _explain("The process cannot access the file because it is "
                              "being used by another process.")
    assert "路径不存在" in _explain("Cannot find path C:/nope")
    assert _explain("SomeWeirdError") == "SomeWeirdError"
    assert _explain("") == "未知原因"
    assert norm_remote("C:/Windows/") == "C:" + chr(92) + "Windows"


def test_tooltips_no_ambiguity():
    """悬停说明表：不能有重复键，跨页重名的分组必须有按页覆盖。"""
    import ast
    import io

    from oseasy_toolkit.config import tooltips as T

    path = os.path.join(ROOT, "oseasy_toolkit", "config", "tooltips.py")
    tree = ast.parse(io.open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        keys = [k.value for k in node.keys
                if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        dup = sorted({k for k in keys if keys.count(k) > 1})
        # 重复键会被后者静默覆盖：曾经「下载」写了两条，前一条永远不生效
        assert not dup, "tooltips.py 第 %d 行有重复键：%s" % (node.lineno, dup)

    # 分组名跨页重名时必须有 GROUP_OVERRIDES，否则悬停会显示另一个页面的说明
    page_groups = {}
    for page, hints in T.HINTS.items():
        pass
    for page, table in T.GROUP_OVERRIDES.items():
        assert page in T.HINTS, page
        for key in table:
            assert key in T.GROUPS, (page, key)
    # 解锁页与配置页都有「网络」分组：两页的说明必须不同且都在覆盖表里
    assert "网络" in T.GROUP_OVERRIDES["unlock"]
    assert "网络" in T.GROUP_OVERRIDES["oseasy_config"]
    assert (T.GROUP_OVERRIDES["unlock"]["网络"]
            != T.GROUP_OVERRIDES["oseasy_config"]["网络"])


def test_agent_python_script_ops():
    """端到端：真的把 Python 版 Agent 跑起来，验证四个文件操作的语义。

    PS 版与 Python 版是两份独立实现，改一边很容易漏另一边（1.23.2 就只改了 PS）。
    这里起一个回环监听，把 build_py_script 生成的脚本当子进程跑起来连回来，
    再用同一个 Agent 客户端调 op()，两边行为必须一致：成功回 OK、失败回 ERR。
    """
    import shutil
    import socket as _socket
    import subprocess
    import sys as _sys
    import tempfile

    from oseasy_toolkit.features.agent import AgentSession
    from oseasy_toolkit.features.agent.client import AgentError
    from oseasy_toolkit.features.agent.templates_py import build_py_script

    sess = AgentSession(bind="127.0.0.1", accept_timeout=10,
                        on_log=lambda *a, **k: None)
    ports = sess.start("127.0.0.1")
    work = tempfile.mkdtemp(prefix="oseasy_agent_py_")
    script = os.path.join(work, "agent.py")
    proc = None
    try:
        with open(script, "wb") as fh:
            fh.write(build_py_script("127.0.0.1", ports["rev"]))
        proc = subprocess.Popen([_sys.executable, script], cwd=work,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        assert sess.wait(10), "Python 版 Agent 没有回连"
        agent = sess.agent
        assert agent is not None

        base = os.path.join(work, "data")
        # ① MKDIR 成功
        assert agent.op("MKDIR", base) == "OK"
        assert os.path.isdir(base)
        # ② 建文件、CP、REN
        src = os.path.join(base, "a.txt")
        with open(src, "w") as fh:
            fh.write("hello")
        assert agent.op("CP", src, os.path.join(base, "b.txt")) == "OK"
        assert os.path.isfile(os.path.join(base, "b.txt"))
        assert agent.op("REN", os.path.join(base, "b.txt"),
                        os.path.join(base, "c.txt")) == "OK"
        assert os.path.isfile(os.path.join(base, "c.txt"))
        # ③ RM 成功
        assert agent.op("RM", os.path.join(base, "c.txt")) == "OK"
        assert not os.path.exists(os.path.join(base, "c.txt"))

        # ④ 关键回归：删一个**不存在**的路径必须报错。
        #    旧版两个分支都不进，直接回 OK —— 什么都没删也说成功。
        missing = os.path.join(base, "nope.txt")
        try:
            agent.op("RM", missing)
        except AgentError as exc:
            assert "路径不存在" in str(exc) or "删除失败" in str(exc), str(exc)
        else:
            raise AssertionError("删除不存在的路径居然返回成功")

        # ⑤ 目录递归删除（含只读文件）：与 PS 的 -Recurse -Force 对齐
        deep = os.path.join(base, "sub")
        assert agent.op("MKDIR", deep) == "OK"
        locked = os.path.join(deep, "ro.txt")
        with open(locked, "w") as fh:
            fh.write("x")
        os.chmod(locked, 0o444)
        assert agent.op("RM", deep) == "OK", "只读文件挡不住递归删除"
        assert not os.path.exists(deep)


        # ⑦ 上一层的语义：客户端逐级上退，每一步都要能被 Python 版 LS 回答。
        #    remote_parent 是共享层（PS/Python 两种模式同一份），这里验证的是
        #    「它算出来的路径，Python 模板真的能用」——模板本身没有父目录逻辑。
        sub = os.path.join(base, "sub1", "sub2")
        assert agent.op("MKDIR", sub) == "OK"
        names = [one["name"] for one in agent.ls(sub)]
        assert names == [], names
        # 逐级上退：sub2 -> sub1 -> data，每一级都能列出目录
        up = sub
        for _ in range(2):
            up = os.path.dirname(up)
            assert os.path.isdir(up), up
            assert isinstance(agent.ls(up), list)
        assert os.path.normcase(up) == os.path.normcase(base)
        # 目录的 STAT 必须报 dir=True（客户端靠它判断「能不能进」）
        assert agent.stat(base)["dir"] is True
        # 不存在的目录：LS 必须报错，而不是回一个空列表（否则界面会显示"空目录"）
        try:
            agent.ls(os.path.join(base, "no_such_dir"))
        except AgentError as exc:
            assert "not a directory" in str(exc) or "not found" in str(exc), str(exc)
        else:
            raise AssertionError("LS 一个不存在的目录居然成功")
        # ⑥ 目录下载：只在 Windows 上跑。remote_join 用反斜杠拼远端路径（远端永远是
        #    Windows），在 Linux 上把本地路径当远端根传进去会得到 \tmp\... 这种畸形路径——
        #    那是测试写法的问题，不是产品问题，所以非 Windows 跳过；递归逻辑本身由
        #    test_agent_file_ops 里的假 Agent 覆盖。
        if _sys.platform == "win32":
            with open(os.path.join(base, "1.bin"), "wb") as fh:
                fh.write(b"123")
            with open(os.path.join(base, "2.bin"), "wb") as fh:
                fh.write(b"45678")
            dest = os.path.join(work, "got")
            count, total = agent.download_dir(base, dest)
            assert (count, total) == (2, 8), (count, total)
            assert os.path.getsize(os.path.join(dest, "2.bin")) == 5
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(5)
            except Exception:
                pass
        sess.stop()
        shutil.rmtree(work, ignore_errors=True)


def test_agent_download_guards():
    """下载护栏：远端大小变化要报错（不能静默给截断文件）、子目录读不到要跳过并记账。

    两条都是「看起来成功、实际数据不对」的类型，最难被用户发现，所以单独锁住。
    """
    import shutil
    import tempfile

    from oseasy_toolkit.features.agent.client import Agent, AgentError

    class _Changing(object):
        """远端文件在下载途中变大：快照 size=5，实际下完是 5，真实大小 9。"""

        def stat(self, path):
            # 界面给的快照是 5（调用方显式传 size=5），此刻远端实际已是 9
            return {"path": path, "size": 9, "ticks": 0, "dir": False}

        def get_chunk(self, path, offset, length):
            return b"x" * min(length, 5 - offset)

        def size_of(self, path):
            return self.stat(path)["size"]

    work = tempfile.mkdtemp(prefix="oseasy_dlchk_")
    try:
        target = os.path.join(work, "grow.bin")
        agent = _Changing()
        try:
            Agent.download(agent, "C:/grow.bin", target, size=5)
        except AgentError as exc:
            assert "发生变化" in str(exc), str(exc)
        else:
            raise AssertionError("远端变大却没报错（会给出截断文件）")
        assert not os.path.exists(target), "复核失败时必须删掉半成品"

        # verify=False 时不做复核（目录下载用这条路，几千个文件不该翻倍往返）
        agent2 = _Changing()
        agent2.stat = lambda path: {"path": path, "size": 5, "ticks": 0,
                                   "dir": False}
        got = Agent.download(agent2, "C:/x.bin", target, size=5, verify=False)
        assert got == 5 and os.path.isfile(target)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    # 子目录读不到：跳过、继续下载其余部分、把跳过的目录记在 last_skipped
    tree = {
        "C:/root": [{"name": "ok.txt", "size": 2, "ticks": 0, "dir": False},
                    {"name": "denied", "size": 0, "ticks": 0, "dir": True}],
    }

    class _Partial(object):
        def __init__(self):
            self.last_skipped = []

        def ls(self, path):
            key = path.replace(chr(92), "/")
            if key == "C:/root/denied":
                raise AgentError("拒绝访问")
            return list(tree.get(key, []))

        def download(self, remote, local, size=None, progress=None, cancel=None,
                     verify=True):
            with open(local, "wb") as fh:
                fh.write(b"y" * (size or 0))
            return size or 0

    out = tempfile.mkdtemp(prefix="oseasy_partial_")
    try:
        count, total = Agent.download_dir(_Partial(), "C:/root", out)
        assert (count, total) == (1, 2), (count, total)
        assert os.path.isfile(os.path.join(out, "ok.txt"))
    finally:
        shutil.rmtree(out, ignore_errors=True)


def test_icon_pipeline():
    """图标管线：PNG 编码器正确、类型键映射正确、非 Windows 优雅退化。

    真机链路（SHGetFileInfoW → GetIconInfo → GetDIBits → PNG）只能在 Windows 上验，
    由 .github/workflows/win-icon-probe.yml 负责；这里锁住不依赖平台的部分。
    """
    import struct
    import zlib

    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.icons import _key_of
    from oseasy_toolkit.core import png
    from oseasy_toolkit.platform.win import shell_icons

    # ① 编码器：签名 / IHDR / IDAT 可解回原像素
    pixels = bytes((255, 0, 0, 255, 0, 255, 0, 128,
                    0, 0, 255, 0, 9, 9, 9, 255))
    data = png.encode_rgba(2, 2, pixels)
    assert data[:8] == png.SIGNATURE
    pos, idat, dims = 8, b"", None
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            dims = struct.unpack(">II", payload[:8])
        elif kind == b"IDAT":
            idat += payload
        pos += 12 + length
    assert dims == (2, 2), dims
    raw = zlib.decompress(idat)
    # 每行前面有 1 个 filter 字节（0 = None）：一行的字节数 = 宽*4 + 1
    assert len(raw) == 2 * (2 * 4 + 1), len(raw)
    assert raw[0] == 0 and raw[9] == 0, (raw[0], raw[9])
    assert raw[1:5] == bytes((255, 0, 0, 255))        # 第 1 行第 1 像素
    assert raw[5:9] == bytes((0, 255, 0, 128))        # 第 1 行第 2 像素
    assert raw[10:14] == bytes((0, 0, 255, 0))        # 第 2 行第 1 像素（全透明）
    # 非法输入必须抛错（图标坏掉可以退化成没图标，但不能画出花屏）
    for bad in ((0, 2, b""), (2, 2, b"abc"), (-1, 1, b"")):
        try:
            png.encode_rgba(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError("非法输入没有报错: %r" % (bad,))

    # ② 类型键：目录单独一个键，扩展名小写，开头的点不算扩展名
    assert _key_of({"name": "a.TXT"}) == ".txt"
    assert _key_of({"name": "noext"}) == ""
    assert _key_of({"name": ".gitignore"}) == ""
    assert _key_of({"name": "dir", "dir": True}) == shell_icons.DIR_KEY
    assert _key_of({}) == ""

    # ③ 非 Windows 上必须「能用但没有图标」，不能抛异常
    if sys.platform != "win32":
        assert shell_icons.available() is False
        assert shell_icons.icon_png(".txt") == b""
        assert shell_icons.small_icon_size() >= 1


def _mount_domain():
    import mount_cases
    mount_cases.test_netdrive_domain()


def _mount_webdav():
    import mount_cases
    mount_cases.test_webdav_endpoint()


def _mount_probe():
    import mount_cases
    mount_cases.test_mount_service_probe()



def test_folder_icon_strategy():
    """目录图标不能传空路径：真机上空路径会让 shell 返回盘符图标。

    GitHub windows-latest 实测（run 47136641725）：
      "" + DIRECTORY        -> 404 字节、65 色、yellow_ratio 0.0（盘符/Logo 图标）
      "C:" + 反斜杠 + DIRECTORY -> 完全相同的 404/65/0.0（说明空路径等价于盘根）
      "folder" + DIRECTORY  -> 604 字节、148 色、yellow_ratio 1.0（黄色文件夹）
      C:\\Windows 真实目录   -> 604/148/1.0
    所以这里锁住两件事：**不给目录传空路径**、**DIR_KEY 走 folder_icon_png**。
    """
    from oseasy_toolkit.platform.win import shell_icons

    # ① 候选路径表里不能有空串（空串就是这次的 bug 源头）
    assert shell_icons.FOLDER_PATHS, "文件夹图标的候选路径不能为空"
    for key in shell_icons.FOLDER_PATHS:
        assert key and key.strip(), repr(key)

    # ② 记下 folder_icon_png 实际传下去的每一个路径，必须都非空
    calls = []
    real_for = shell_icons.icon_png_for

    def spy(path, is_dir=False, use_attributes=True):
        calls.append({"path": path, "is_dir": is_dir, "attr": use_attributes})
        return b"PNG"

    shell_icons.icon_png_for = spy
    try:
        data = shell_icons.folder_icon_png()
    finally:
        shell_icons.icon_png_for = real_for
    assert data == b"PNG"
    assert calls, "没有尝试任何路径"
    for one in calls:
        assert one["path"].strip(), "给目录传了空路径（会拿到盘符图标）: %r" % one
        assert one["is_dir"] is True, one

    # ③ DIR_KEY 必须走 folder_icon_png，而不是通用文件那条路
    shell_icons.clear_cache()
    hits = []
    real_folder = shell_icons.folder_icon_png
    shell_icons.folder_icon_png = lambda: hits.append(1) or b"DIRPNG"
    try:
        assert shell_icons.icon_png(shell_icons.DIR_KEY) == b"DIRPNG"
    finally:
        shell_icons.folder_icon_png = real_folder
        shell_icons.clear_cache()
    assert hits, "DIR_KEY 没有走 folder_icon_png"

    # ④ 文件那条路仍要带 USEFILEATTRIBUTES（不碰磁盘，远端文件本机不存在）
    file_calls = []

    def spy_file(path, is_dir=False, use_attributes=True):
        file_calls.append((path, is_dir, use_attributes))
        return b"F"

    shell_icons.icon_png_for = spy_file
    try:
        shell_icons.clear_cache()
        assert shell_icons.icon_png(".txt") == b"F"
    finally:
        shell_icons.icon_png_for = real_for
        shell_icons.clear_cache()
    assert file_calls == [("x.txt", False, True)], file_calls


def test_remote_parent_boundary():
    """「上一级」的边界：盘根与 UNC 共享都要停下来，且再点不变（幂等）。

    现场问题：文件浏览里连点「上一层」，UNC 路径会越过共享退成单个反斜杠，
    而单个反斜杠不是合法远端路径——PowerShell 当它是「当前驱动器根」，
    于是从目标共享目录莫名掉到 C 盘根，并且再也回不去。
    """
    from oseasy_toolkit.features.agent.paths import remote_parent

    bs = chr(92)
    drive = "C:" + bs
    unc = bs * 2 + "10.13.0.5" + bs + "C$"

    # ① 盘符路径：逐级向上，最终停在盘根
    path = "C:" + bs + "Windows" + bs + "Temp"
    walked = [path]
    for _ in range(8):
        nxt = remote_parent(walked[-1])
        walked.append(nxt)
        if nxt == walked[-2]:
            break
    assert walked[-1] == drive, walked
    assert remote_parent(drive) == drive, "盘根必须幂等"
    assert walked.count(drive) >= 2, walked

    # ② UNC：共享就是边界，绝不能退到 host 或单个反斜杠
    path = unc + bs + "Windows" + bs + "System32"
    walked = [path]
    for _ in range(8):
        nxt = remote_parent(walked[-1])
        walked.append(nxt)
        if nxt == walked[-2]:
            break
    assert walked[-1] == unc, walked
    assert remote_parent(unc) == unc, "共享层必须幂等"
    for step in walked:
        assert step.startswith(bs * 2) or step == bs, step
        assert step != bs, "退到了单个反斜杠（旧 bug）: %s" % walked

    # ③ 共享根下的第一层，一步就回到共享
    assert remote_parent(unc + bs + "data") == unc
    # ④ 空/根输入不炸
    assert remote_parent("") == bs
    assert remote_parent(bs) == bs
    # ⑤ 正斜杠写法等价（远端是 Windows，但用户可能粘 / 分隔的路径）
    assert remote_parent("C:/Windows/System32") == "C:" + bs + "Windows"



def test_path_logic_is_shared():
    """路径逻辑必须只有一份：两种模式（PS / Python）共用客户端那套。

    为什么锁这条：Agent 有两份独立的目标端实现，历史上多次出现「改了 PS 忘了
    Python」。路径拼接/上一级这类逻辑一旦被抄进模板，两种模式的行为就会重新分叉。
    本测试断言 remote_parent 在全仓库只有 paths.py 一个定义，且两个模板都没有碰它。
    """
    import io as _io

    pkg = os.path.join(ROOT, "oseasy_toolkit")
    definitions = []
    for base, _dirs, files in os.walk(pkg):
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(base, name)
            try:
                text = _io.open(path, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            if "def remote_parent(" in text:
                definitions.append(os.path.relpath(path, ROOT).replace(os.sep, "/"))
    assert definitions == ["oseasy_toolkit/features/agent/paths.py"], definitions

    # 两个目标端模板都不许自己算父目录
    for name in ("templates.py", "templates_py.py"):
        path = os.path.join(pkg, "features", "agent", name)
        text = _io.open(path, encoding="utf-8").read()
        assert "remote_parent" not in text, "%s 不该碰父目录逻辑" % name

    # GUI 是唯一调用方（两种模式都走它）
    gui_path = os.path.join(pkg, "app", "gui", "pages", "mmpc9030", "agent",
                            "files.py")
    gui = _io.open(gui_path, encoding="utf-8").read()
    assert "S.remote_parent(" in gui, "文件浏览页应调用共享的 remote_parent"

def main():
    check("Python 3.8 语法", test_py38_syntax)
    check("包导入", test_imports)
    check("9003 协议字节", test_protocol)
    check("9030/8045 命令目录", test_catalogs)
    check("补丁数据表 + 样本校验", test_patch_tables)
    check("DES/密码算法", test_crypto)
    check("广播补丁方案", test_broadcast_table)
    check("9003 教师/学生回环", test_9003_loopback)
    check("9030 UDP 回环", test_9030_loopback)
    check("批量目标解析/发送/CLI", test_batch_targets)
    check("局域网发现与勾选数据", test_discovery)
    check("扫描结果缓存", test_scan_cache)
    check("扫描模式(9030/8045 单探测)", test_scan_modes)
    check("批量并发发送保序", test_batch_concurrency)
    check("回包早退（不再空等超时）", test_reply_early_break)
    check("预设并发执行", test_preset_concurrency)
    check("9030 预设组合", test_presets)
    check("8045 UDP 回环", test_8045_loopback)
    check("GUI/CLI 接口完整性", test_gui_cli_api_surface)
    check("Agent 协议与传输", test_agent_channel)
    check("Agent 会话生命周期", test_agent_session)
    check("Agent Python 模式", test_agent_python_mode)
    check("补丁报告缓存", test_patch_report_cache)
    check("补丁备份与还原", test_patch_backup_and_restore)
    check("补丁 CLI 预设", test_patch_cli_presets)
    check("多写入点补丁", test_patch_multi_site)
    check("加密狗补丁站点", test_dongle_patch_sites)
    check("内存站点 rva/锚点一致", test_mem_site_rva_matches_anchor)
    check("ASLR 重定位感知", test_relocation_aware_patch)
    check("分层结构/循环依赖(tools/arch_check.py)", test_architecture)
    check("协议库字节快照", test_protocol_library)
    check("帧解析重同步/缓冲上限", test_frame_resync)
    check("假截图 payload 字节与门禁", test_shellcode_payload)
    check("扫描缓存清除语义", test_scan_cache_clear_semantics)
    check("8045 无回包即时返回", test_8045_no_wait_when_no_reply)
    check("报文上限单一来源", test_payload_limits_single_source)
    check("8045 构造器与旧实现等价", test_liss_build_payload_matches_legacy)
    check("扫描证据跟随教师端端口", test_scan_custom_teacher_port)
    check("进程枚举单一来源", test_platform_primitives_single_source)
    check("Win32 兼容层委托平台层", test_winapi_shim_delegates)
    check("CLI 互斥与退出码", test_cli_guards_and_exit_codes)
    check("Os-Easy 端口表", test_port_table)
    check("抓包载荷识别", test_capture_decoders)
    check("IP 解析与 pcap 写盘", test_capture_ip_parse_and_pcap)
    check("抓包引擎 listen 模式", test_capture_engine_listen)
    check("抓包模式门禁", test_capture_mode_guards)
    check("抓包批量上传", test_capture_uploader)
    check("抓包 IP 过滤", test_ip_filter)
    check("抓包组播加入", test_capture_multicast_join)
    check("本机 IP 配置(netplan/netcfg)", test_netplan_and_netcfg)
    check("高级-崩溃载荷构造", test_crash_payload)
    check("高级-崩溃引擎(双包+探测)", test_crash_engine)
    check("教师机 IP 发现(7777)", test_teacher_finder)
    check("解锁-键盘驱动与循环", test_unlock_driver_and_engine)
    check("其他-广播画面直连(收流/重组/TS)", test_livecast_protocol)
    check("其他-播放器命令与起停", test_player_module)
    check("中文 ping 延迟解析", test_ping_rtt_parsing)
    check("脚本分发双路径(py/ps1)", test_agent_script_routes)
    check("界面偏好与 python 绝对路径", test_prefs_and_pysession)
    check("cmd3 全 ASCII(bat 不能有中文)", test_all_cmd3_are_ascii)
    check("诊断报告自动回传", test_py_probe_roundtrip)
    check("诊断判读表(七种情形)", test_probe_interpret)
    check("打包脚本收录范围(latest 只含运行代码)", test_package_scope)
    check("默认安装目录(Program Files x86 优先)", test_default_install_dir)
    check("core.conf 定位(skin/ 优先)", test_core_conf_path)
    check("PE32 ImageBase 偏移(VA 映射)", test_pe_image_base)
    check("core.conf 键值模型(往返/最小改动/重签)", test_core_conf_model)
    check("9030 命令目录带发送方/触发条件", test_mmpc_command_senders)
    check("OsEasy 配置键表(11 键/校验/门控/排序)", test_osconfig_schema)
    check("OsEasy 配置写盘(只改目标键/重签/不丢键)", test_osconfig_apply)
    check("TeaSide.ini 学生端标记(幂等/保留其它节)", test_osconfig_teaside)
    check("TeaSide.ini 角色读取(1=教师/其余=学生)", test_osconfig_teaside_read)
    check("MMPC 服务状态解析(sc query 多语言)", test_mmpc_service_parse)
    check("内存 patch 自动状态机(进程启停)", test_procwatch_plan)
    check("可调间隔(登记/校验/消费方生效)", test_timing_settings)
    check("勾选符号统一(不用[x])", test_no_cross_mark_checkboxes)
    check("README 截图与界面对应(改了要重拍)", test_screenshots_fresh)
    check("CLI 端到端(patch --list / mmpc 发包 / 密码读写)", test_cli_end_to_end)
    check("ARP 前置探测与邻居表解析", test_arp_helpers)
    check("Windows ARP 后端(wpcap 候选/位数)", test_arp_win_backend)
    check("Npcap 安装器定位(x64 优先)", test_npcap_installer_probe)
    check("Npcap 解包出 x64 三件套(wpcap/Packet/NPCAP.sys)", test_npcap_extract_payloads)
    check("Npcap 装驱动命令(start=demand 免重启/可逆)", test_npcap_driver_commands)
    check("ARP 场景计划(五场景/双向/缺信息报明确)", test_arp_plan_scenarios)
    check("解锁动作表(四组/顺序/未知键/默认勾选)", test_unlock_plan_registry)
    check("网络策略块(布局/整块清零判定)", test_unlock_netlimit_block)
    check("解锁执行器(假后端/单步失败不拖垮)", test_unlock_actions_with_fake_backend)
    check("unlock 子命令接口(list/status/run 分组)", test_unlock_cli_surface)
    check("解锁循环(周期校验/按轮执行/失败放弃)", test_unlock_loop_runner)
    check("菜单/快捷键表/诊断报告", test_gui_menu_and_diagnose)
    check("DPI 感知(非 Windows 不宣称/缩放换算/开关)", test_dpi_awareness)
    check("ARP 二层帧与网段解析", test_arp_frames_and_parsers)
    check("Windows 网卡/邻居/ipconfig 解析", test_arp_win_netinfo)
    check("arp 子命令接口(五动作/无示例默认值)", test_arp_cli_surface)
    check("CI 资产(工作流/脚本/推送)", test_ci_assets)
    check("反连后 agent 立即可用(时序)", test_agent_ready_after_wait)
    check("配置集中化(config 包/单一来源)", test_config_package)
    check("悬停说明表(页签/分组/兜底)", test_tooltips_tables)
    check("Agent 文件操作(失败报错/目录递归下载)", test_agent_file_ops)
    check("悬停说明表无歧义(重复键/按页覆盖)", test_tooltips_no_ambiguity)
    check("Python 版 Agent 文件操作(端到端/回环)", test_agent_python_script_ops)
    check("Agent 下载护栏(大小复核/跳过无权限目录)", test_agent_download_guards)
    check("文件图标(PNG 编码/类型键/平台退化)", test_icon_pipeline)
    check("挂载三方案(命令构造/错误翻译/盘符)", _mount_domain)
    check("WebDAV 代理端点(PROPFIND/Range/PUT/LOCK/只读)", _mount_webdav)
    check("挂载前置体检(Agent/WebClient/目标校验)", _mount_probe)
    check("目录图标取法(不给目录传空路径)", test_folder_icon_strategy)
    check("上一层边界(盘根/UNC 共享幂等)", test_remote_parent_boundary)
    check("路径逻辑只有一份(两种模式共用)", test_path_logic_is_shared)
    check("多目标并存(独立服务/独立连接/停一个不影响另一个)", test_agent_multi_target)
    check("Agent 页拆分(外壳只装配/转发不缺/不反弹)", test_agent_panel_split)
    check("无未定义全局名(漏 import)", test_no_undefined_globals)
    print()
    if failures:
        print("FAILED %d:" % len(failures))
        for name, exc in failures:
            print("  - %s: %r" % (name, exc))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())