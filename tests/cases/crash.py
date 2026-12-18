# -*- coding: utf-8 -*-
"""崩溃教师端：载荷、引擎与源地址（临时第二 IP）。

 from cases/channels.py 拆出（1.28.16）：该文件到 760 行，按主题再分一次。
"""
from __future__ import annotations

from cases._shared import *  # noqa: F401,F403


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




def test_crash_source_address():
    """临时第二 IP 的命令拼装与参数校验（只拼 argv，不执行）。"""
    from oseasy_toolkit.platform import alias as ALIAS

    assert ALIAS.add_argv("以太网", "10.13.0.250", 24, windows=True) == [
        "netsh", "interface", "ipv4", "add", "address",
        "name=以太网", "address=10.13.0.250", "mask=255.255.255.0"]
    assert ALIAS.del_argv("eth0", "10.13.0.250", 24, windows=False) == [
        "ip", "addr", "del", "10.13.0.250/24", "dev", "eth0"]
    assert ALIAS.add_argv("eth0", "10.13.0.250", 24, windows=False) == [
        "ip", "addr", "add", "10.13.0.250/24", "dev", "eth0"]
    assert ALIAS.coexistence_argv("以太网", True, windows=True) == [
        "netsh", "interface", "ipv4", "set", "interface",
        "interface=以太网", "dhcpstaticipcoexistence=enabled"]
    assert ALIAS.coexistence_argv("eth0", True, windows=False) == []
    assert ALIAS.dhcp_argv("以太网", windows=True) == [
        "netsh", "interface", "ipv4", "set", "address",
        "name=以太网", "source=dhcp"]
    for bad in ("0.0.0.0", "127.0.0.1", "224.0.0.1", "255.255.255.255",
                "10.13.0", "", "x.y.z.w"):
        try:
            ALIAS.add_argv("eth0", bad, 24, windows=False)
        except ValueError:
            continue
        raise AssertionError("应拒绝的地址：%r" % (bad,))
    for bad_prefix in (0, 33, "a"):
        try:
            ALIAS.add_argv("eth0", "10.13.0.250", bad_prefix, windows=False)
        except ValueError:
            continue
        raise AssertionError("应拒绝的前缀：%r" % (bad_prefix,))


def test_crash_source_lifecycle():
    """挑空闲 → 加 → 删，全程用注入的假 runner/prober（不碰真实网卡）。"""
    from oseasy_toolkit.features.crash import source as SRC

    assert SRC._hosts_window("10.13.0.0/24")[:3] == [
        "10.13.0.250", "10.13.0.249", "10.13.0.251"]
    assert SRC._hosts_window("10.13.0.0/31") == []          # 太小的网段不挑

    calls = []

    def runner(argv):
        calls.append(argv)
        return 0, "ok"

    iface = [{"name": "以太网", "ip": "10.13.0.66", "prefix": 24,
              "gateway": "10.13.0.1"}]
    src = SRC.SourceAddress(runner=runner, prober=lambda ip: "",
                            ifaces=lambda: iface)
    assert src.candidates()[0] == "10.13.0.250"
    assert src.pick() == "10.13.0.250"
    ok, ip, why = src.ensure()
    assert ok and ip == "10.13.0.250", (ok, ip, why)
    assert calls and calls[0][2:5] == ["ipv4", "add", "address"] or calls[0][1:3] == ["addr", "add"]
    ok2, why2 = src.release()
    assert ok2 and len(calls) == 2, (ok2, why2, calls)

    # 候选被占用时不许硬塞
    busy = SRC.SourceAddress(runner=runner, prober=lambda ip: "aa:bb:cc:dd:ee:ff",
                             ifaces=lambda: iface)
    ok3, ip3, why3 = busy.ensure()
    assert not ok3 and not ip3 and "占用" in why3, (ok3, ip3, why3)


def test_crash_source_dhcp_coexistence():
    """DHCP 网卡先开共存再添加；清理后 DHCP 被关掉要恢复；不支持则不发。"""
    from oseasy_toolkit.features.crash import source as SRC
    from oseasy_toolkit.platform import alias as ALIAS

    iface = [{"name": "以太网", "ip": "10.13.0.66", "prefix": 24,
              "gateway": "10.13.0.1"}]
    calls = []
    confs = [{"dhcp": True}, {"dhcp": False}]

    def runner(argv):
        calls.append(argv)
        return 0, "ok"

    src = SRC.SourceAddress(runner=runner, prober=lambda ip: "",
                            ifaces=lambda: iface,
                            config_reader=lambda: confs.pop(0),
                            windows=True)
    ok, ip, why = src.ensure()
    assert ok and ip == "10.13.0.250", (ok, ip, why)
    assert calls[0] == ALIAS.coexistence_argv("以太网", True, windows=True)
    assert calls[1] == ALIAS.add_argv("以太网", "10.13.0.250", 24, windows=True)
    ok2, why2 = src.release()
    assert ok2, why2
    assert calls[2] == ALIAS.del_argv("以太网", "10.13.0.250", 24, windows=True)
    assert calls[3] == ALIAS.dhcp_argv("以太网", windows=True)
    assert len(calls) == 4, calls

    # 共存生效、DHCP 没掉：只删临时地址，不再改 DHCP
    calls2 = []
    confs2 = [{"dhcp": True}, {"dhcp": True}]
    src2 = SRC.SourceAddress(
        runner=lambda a: (calls2.append(a) or (0, "ok")),
        prober=lambda ip: "", ifaces=lambda: iface,
        config_reader=lambda: confs2.pop(0), windows=True)
    assert src2.ensure()[0] and src2.release()[0]
    assert calls2 == [ALIAS.coexistence_argv("以太网", True, windows=True),
                      ALIAS.add_argv("以太网", "10.13.0.250", 24, windows=True),
                      ALIAS.del_argv("以太网", "10.13.0.250", 24, windows=True)]

    # 共存命令不支持：不得继续加地址，直接失败让上层退回本机 IP
    calls3 = []

    def fail_first(argv):
        calls3.append(argv)
        return 1, "not supported"

    src3 = SRC.SourceAddress(runner=fail_first, prober=lambda ip: "",
                             ifaces=lambda: iface,
                             config_reader=lambda: {"dhcp": True}, windows=True)
    ok3, ip3, why3 = src3.ensure()
    assert not ok3 and ip3 == "10.13.0.250" and "共存" in why3, (ok3, ip3, why3)
    assert calls3 == [ALIAS.coexistence_argv("以太网", True, windows=True)]

    # 静态网卡不需要共存：直接添加
    calls4 = []
    src4 = SRC.SourceAddress(
        runner=lambda a: (calls4.append(a) or (0, "ok")),
        prober=lambda ip: "", ifaces=lambda: iface,
        config_reader=lambda: {"dhcp": False}, windows=True)
    assert src4.ensure()[0]
    assert calls4[0] == ALIAS.add_argv("以太网", "10.13.0.250", 24, windows=True)

    # 读不到 DHCP 状态：保守失败，避免误伤自动获取
    calls5 = []
    src5 = SRC.SourceAddress(
        runner=lambda a: (calls5.append(a) or (0, "ok")),
        prober=lambda ip: "", ifaces=lambda: iface,
        config_reader=lambda: None, windows=True)
    ok5, _ip5, why5 = src5.ensure()
    assert not ok5 and not calls5 and "DHCP" in why5, (ok5, why5)


def test_crash_src_ip_option():
    """源 IP 参数：留空 = 本机地址；非法值在 validated() 就被拒。"""
    from oseasy_toolkit.features.crash import CrashOptions

    assert CrashOptions(host="10.13.0.200", src_ip="").validated().src_ip == ""
    assert CrashOptions(host="10.13.0.200",
                        src_ip=" 10.13.0.250 ").validated().src_ip == "10.13.0.250"
    for bad in ("500.1.1.1", "abc", "10.13.0"):
        try:
            CrashOptions(host="10.13.0.200", src_ip=bad).validated()
        except ValueError:
            continue
        raise AssertionError("应拒绝的源 IP：%r" % (bad,))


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
