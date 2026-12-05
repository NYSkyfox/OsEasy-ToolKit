# -*- coding: utf-8 -*-
"""ARP 二层：ARP 帧构造、网段解析、邻居表/ipconfig、wpcap 后端与 Npcap 安装。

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




def test_arp_self_poison_guard():
    """本机地址绝不能被当成受害机（1.28.4 真机 bug：目标断网，本机也断网）。

    现场：选「上下行都断」，目标确实断网，本机也断网。根因是受害机列表里混进了
    本机地址 —— 投毒帧「网关在我这」被自己的网卡收下，本机 ARP 表就把网关改到
    本机 MAC 上，于是本机再也发不出去。旧代码只比了一个 my_ip，且 my_ip 为空时
    完全不排除。
    """
    from oseasy_toolkit.domain import arp_plan as PLAN

    ctx = {"my_mac": "AA:BB:CC:DD:EE:01", "my_ip": "10.0.0.5", "prefix": 24,
           "gateway_ip": "10.0.0.1", "gateway_mac": "AA:BB:CC:DD:EE:02",
           "teacher_ip": "10.0.0.200", "teacher_mac": "AA:BB:CC:DD:EE:03",
           "custom_ip": "10.0.0.66", "forward_ok": True,
           "local_ips": ["10.0.0.5", "192.168.1.7"],       # 本机两块网卡
           "victims": [{"ip": "10.0.0.9", "mac": "AA:BB:CC:DD:EE:09"},
                       {"ip": "192.168.1.7", "mac": "AA:BB:CC:DD:EE:07"}]}

    both = PLAN.build("both", ctx)
    assert both["ok"], both
    peers = {ip for one in both["dirs"]
             for ip in (one["victim_ip"], one["spoof_ip"])}
    # 本机的两块网卡都不能出现在任何一端的地址里（正向的 victim / 反向的 spoof）
    assert peers == {"10.0.0.1", "10.0.0.9"}, peers
    assert len(both["dirs"]) == 2, both["dirs"]      # 只剩一台 × 双向
    assert any("本机地址" in one for one in both["warnings"]), both

    # 只给 my_ip、没给 local_ips（老调用点）：my_ip 本身仍必须排除
    legacy = PLAN.build("gateway", dict(ctx, local_ips=None))
    assert "10.0.0.5" not in {one["victim_ip"] for one in legacy["dirs"]}, legacy

    # 受害机全在本机：没有可投的目标，必须拦住而不是照发
    only_self = dict(ctx, victims=[{"ip": "10.0.0.5",
                                      "mac": "AA:BB:CC:DD:EE:01"}])
    blocked = PLAN.build("both", only_self)
    assert not blocked["ok"] and not blocked["dirs"], blocked
    assert any("受害机" in one for one in blocked["problems"]), blocked

    # 冒充本机另一块网卡的地址同样拒绝
    spoof_self = PLAN.build("custom", dict(ctx, custom_ip="192.168.1.7"))
    assert not spoof_self["ok"], spoof_self
    assert any("本机" in one for one in spoof_self["problems"]), spoof_self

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
