# -*- coding: utf-8 -*-
"""在真实 Windows 上验证 ARP 二层能力（GitHub Actions 用，也可本地跑）。

为什么要有它：ARP 页最关键的几个结论（Windows 网卡枚举、Npcap 解包装驱动、发帧与收帧）
在开发机上一条都验证不了 —— 全是 Windows 专属路径。这个脚本把「能查的查、查不到的降级成警告」，
并把结果写成 Markdown 表放进 Job Summary，避免「跑绿了但什么也没证明」。

用法：

    python tools/ci_win_arp.py --installer samples/os-easy/x64/npcapSetup.exe --portable --scan

退出码：纯逻辑与「Windows 上必须成立」的检查失败 → 1；仅环境相关（收发帧/扫描）失败 → 仍是 0。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import traceback

def _force_utf8():
    """Windows 控制台默认是 cp936/cp1252，直接 print 中文会抛 UnicodeEncodeError。

    CI 里控制台没有交互，与其去猜代码页，不如把输出流固定成 UTF-8 —— 这一步失败就什么都不用谈了。
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_force_utf8()

ROWS = []      # [(检查项, 结论, 说明)]
DETAIL = []    # 明细行（网卡表、解包结果、驱动命令输出……）
CTX = {}       # 各检查之间共享的现场信息（选中的网卡等）


class Skip(Exception):
    """当前环境不适用（例如在 Linux 上验证 Windows 专属路径）。"""


def record(name, status, detail=""):
    ROWS.append((name, status, detail))
    print("[%-4s] %s%s" % (status, name, ("  —— " + detail) if detail else ""))


def check(name, fn, severity="fail"):
    """跑一项检查：Skip=跳过，异常=按 severity 记（warn 不影响退出码）。"""
    try:
        detail = fn()
        record(name, "PASS", detail or "")
    except Skip as exc:
        record(name, "SKIP", str(exc))
    except Exception as exc:
        record(name, severity.upper(), "%s: %s" % (type(exc).__name__, exc))
        DETAIL.append("  %s\n%s" % (name, traceback.format_exc().strip()))


# ------------------------------------------------------------------ 纯逻辑
def c_platform():
    if sys.platform != "win32":
        raise Skip("非 Windows（当前 %s）" % sys.platform)
    return "Python %s" % sys.version.split()[0]


def c_admin():
    if sys.platform != "win32":
        raise Skip("非 Windows")
    from oseasy_toolkit.platform.win import netcfg
    return "管理员=%s" % bool(netcfg.is_admin())


def c_plan():
    from oseasy_toolkit.domain import arp_plan as PLAN
    ctx = {"my_mac": "AA:BB:CC:DD:EE:01", "my_ip": "10.0.0.5", "prefix": 24,
           "gateway_ip": "10.0.0.1", "gateway_mac": "AA:BB:CC:DD:EE:02",
           "teacher_ip": "10.0.0.200", "teacher_mac": "AA:BB:CC:DD:EE:03",
           "custom_ip": "10.0.0.66", "forward_ok": False,
           "victims": [{"ip": "10.0.0.9", "mac": "AA:BB:CC:DD:EE:09"}]}
    counts = {}
    for item in PLAN.SCENARIOS:
        plan = PLAN.build(item.key, ctx)
        if not plan["ok"]:
            raise AssertionError("%s 场景算不出方向：%s" % (item.key, plan["problems"]))
        counts[item.key] = len(plan["dirs"])
        if not plan["summary"]:
            raise AssertionError("%s 场景没给出结论" % item.key)
    assert counts["both"] == 2 * counts["gateway"], counts
    return "五场景方向数 %s" % json.dumps(counts)


def c_frames():
    import socket
    from oseasy_toolkit.features.discovery import arp
    request = arp.build_request("AA:BB:CC:DD:EE:01", "10.0.0.5", "10.0.0.9")
    assert len(request) == 42 and request[12:14] == b"\x08\x06"
    assert request[38:42] == socket.inet_aton("10.0.0.9")
    reply = arp.build_reply("AA:BB:CC:DD:EE:09", "AA:BB:CC:DD:EE:01",
                            "10.0.0.1", "10.0.0.9")
    assert reply[20:22] == b"\x00\x02"
    assert arp.parse_arp_frames([reply]) == [("10.0.0.1", "AA:BB:CC:DD:EE:01")]
    return "42 字节帧构造/解析一致"


# ------------------------------------------------------------------ 真实网卡
def c_adapters():
    """本机唯一没被验证过的关键点：GetAdaptersAddresses 解析是否对得上真机。"""
    if sys.platform != "win32":
        raise Skip("非 Windows")
    from oseasy_toolkit.platform.win import netinfo
    rows = netinfo.adapters()
    for row in rows:
        DETAIL.append("  网卡 %-22s mac=%s ip=%s/%s gw=%s virtual=%s" % (
            (row.get("name") or "-")[:22], row.get("mac") or "-",
            row.get("ip") or "-", row.get("prefix") or "-",
            row.get("gateway") or "-", bool(row.get("virtual"))))
        DETAIL.append("        npf=%s" % (row.get("npf_device") or "-"))
    if not rows:
        raise AssertionError("adapters() 返回 0 块：%s" % (netinfo.reason() or "无原因"))
    ips = [row for row in rows if row.get("ip")]
    if not ips:
        raise AssertionError("枚举到网卡但都没有 IPv4")
    return "%d 块（其中 %d 块有 IPv4）" % (len(rows), len(ips))


def c_ifaces():
    from oseasy_toolkit.features.discovery import arp
    rows = arp.ifaces()
    for row in rows:
        DETAIL.append("  arp.ifaces: %-20s %s ip=%s gw=%s device=%s" % (
            row["name"][:20], row["mac"], row["ip"] or "-",
            row["gateway"] or "-", row["device"]))
    if not rows:
        raise AssertionError("arp.ifaces() 为空")
    missing = [row["name"] for row in rows if not row.get("device")]
    if missing:
        raise AssertionError("这些网卡没有 Npcap 设备名：%s" % ", ".join(missing))
    # 托管 runner 上所有网卡都是虚拟的（Hyper-V），所以「非虚拟」只能作为偏好，不能作为条件
    usable = [row for row in rows if row.get("ip") and not row.get("virtual")]
    usable = usable or [row for row in rows if row.get("ip")]
    if not usable:
        raise AssertionError("没有带 IPv4 的网卡可供测试")
    CTX["iface"] = usable[0]
    return "%d 块；选中 %s" % (len(rows), usable[0]["name"])


def c_warmup():
    """先 ping 一次网关：ARP 缓存里有条目，后面查 MAC 与扫描才有意义。

    真实使用中这一步也是必须的 —— 客户机刚开机时邻居表是空的。
    """
    if sys.platform != "win32":
        raise Skip("非 Windows")
    row = CTX.get("iface") or {}
    gateway = row.get("gateway") or ""
    if not gateway:
        raise Skip("网卡没有默认网关")
    try:
        subprocess.run(["ping", "-n", "2", "-w", "800", gateway],
                       capture_output=True, timeout=25)
    except Exception:
        pass
    from oseasy_toolkit.features.discovery import arp
    # 把原始 arp -a 与解析结果一起打出来：托管 runner 的网关常常根本不回 ARP/ICMP，
    # 那时表里只有组播/广播条目 —— 这属于环境事实，不能据此判定解析器有 bug。
    try:
        raw = subprocess.run(["arp", "-a"], capture_output=True, timeout=15)
        text = (raw.stdout or b"").decode("mbcs", "replace")
    except Exception:
        text = ""
    parsed = arp.parse_win_arp(text)
    DETAIL.append("  arp -a 行数 %d；解析出 %d 条（已过滤广播/组播）"
                 % (len(text.splitlines()), len(parsed)))
    for item in parsed[:6]:
        DETAIL.append("    %s  %s  iface=%s" % (item["ip"], item["mac"], item["iface"]))
    mac = arp.mac_of(gateway, row.get("name"))
    return "网关 %s 的 MAC=%s（表内 %d 条）" % (gateway, mac or "未知", len(parsed))


def c_diag():
    from oseasy_toolkit.features.discovery import arp
    diag = arp.diag()
    DETAIL.append("  backend: %s" % diag["backend"]["note"])
    DETAIL.append("  gateway: %s" % json.dumps(diag["gateway"], ensure_ascii=False))
    DETAIL.append("  forward: %s" % json.dumps(diag["forward"], ensure_ascii=False))
    for note in diag["notes"]:
        DETAIL.append("  note: %s" % note)
    return "后端=%s" % diag["backend"]["kind"]


# ------------------------------------------------------------------ Npcap
def c_installer(install_dir):
    if sys.platform != "win32":
        raise Skip("非 Windows")
    from oseasy_toolkit.platform.win import arp_l2
    path, note = arp_l2.find_installer(install_dir)
    if not path:
        raise Skip(note)
    size = os.path.getsize(path)
    DETAIL.append("  安装器 %s（%d 字节）" % (path, size))
    CTX["installer"] = path
    return note


def c_probe(install_dir):
    if sys.platform != "win32":
        raise Skip("非 Windows")
    from oseasy_toolkit.platform.win import arp_l2
    for row in arp_l2.probe(install_dir):
        DETAIL.append("  候选 %s → %s" % (row["path"], row["why"]))
    ok_drv, drv_note = arp_l2.driver_state()
    DETAIL.append("  驱动：%s" % drv_note)
    return "驱动就绪=%s" % ok_drv


def c_extract():
    if sys.platform != "win32":
        raise Skip("非 Windows")
    from oseasy_toolkit.platform.win import arp_l2
    installer = CTX.get("installer")
    if not installer:
        raise Skip("没有安装器")
    bits = 64 if sys.maxsize > 2 ** 32 else 32
    files = arp_l2.extract_payloads(installer, want_bits=bits)
    for key in ("wpcap", "packet", "driver"):
        path = files[key]
        DETAIL.append("  解出 %-8s %7d 字节  %s" % (key, os.path.getsize(path), path))
    got = arp_l2._dll_bitness(files["wpcap"])
    if got != bits:
        raise AssertionError("wpcap 位数 %s ≠ 期望 %s" % (got, bits))
    CTX["extracted"] = files
    return "三件套已解出（%d 位）" % bits


def c_portable(install_dir):
    """验证「只 sc create/start 能不能起来」—— 真机结论是**不能**。

    Npcap 是 NDIS LWF 驱动，必须经 INF 注册协议实例；只把 .sys 拷进 drivers 再 sc create/start，
    CreateService 会成功、StartService 报 error 31（设备无法工作）。所以这里把「失败」当作预期结果：
    万一哪天真能起来，反而说明我们的结论过时了，要重新核对。
    """
    if sys.platform != "win32":
        raise Skip("非 Windows")
    from oseasy_toolkit.features.discovery import arp
    ok, msg, results = arp.portable_install(install_dir=install_dir)
    for desc, good, out in results:
        DETAIL.append("  %s → %s  %s" % (desc, "成功" if good else "失败",
                                         (out or "").replace("\n", " ")[:200]))
    CTX["portable"] = ok
    if ok:
        raise AssertionError("意外成功：若真机能只靠 sc create/start 起来，本节结论需要更新")
    return "如预期失败（LWF 需 INF 注册，改用官方安装器）"


def c_run_installer():
    """跑官方安装器（/S 静默）：Npcap 是 NDIS LWF 驱动，必须经 INF 注册，
    只 sc create/start 会报 error 31 —— 所以这条路才是「不重启」的现实选项。
    """
    if sys.platform != "win32":
        raise Skip("非 Windows")
    from oseasy_toolkit.features.discovery import arp
    from oseasy_toolkit.platform.win import arp_l2
    path = CTX.get("installer")
    if not path:
        raise Skip("没有安装器")
    if not CTX.get("portable"):
        # 上一步 sc create 成功、sc start 失败时，会留下一个指向有效文件但起不来的服务；
        # 安装器再做 INF 注册就会撞上它，所以先清干净（可逆操作，无副作用）。
        for desc, good, out in arp_l2.run_commands(arp_l2.remove_commands()):
            DETAIL.append("  清理空壳服务：%s → %s" % (desc, "成功" if good else (out or "")[:80]))
    ok, note = arp.install(CTX.get("installer_dir"), silent=True, timeout=300)
    DETAIL.append("  提权运行（ShellExecuteEx runas）：%s → %s" % (ok, note))
    if not ok:
        # 已经是管理员时不必走 runas，直接起进程更可靠（CI 里没有交互桌面）
        try:
            proc = subprocess.run([path, "/S"], capture_output=True, timeout=300)
            DETAIL.append("  直接运行 /S：返回码 %s" % proc.returncode)
            ok = proc.returncode == 0
        except Exception as exc:
            DETAIL.append("  直接运行失败：%s" % exc)
    time.sleep(8)      # 给驱动绑定留点时间
    return "安装器%s" % ("完成" if ok else "未成功")


def c_backend():
    from oseasy_toolkit.features.discovery import arp
    kind, note = arp.backend()
    if kind == "none":
        raise AssertionError(note)
    CTX["backend"] = kind
    return "%s（%s）" % (kind, note)


def c_devices():
    from oseasy_toolkit.platform.win import arp_l2
    devices = arp_l2.devices()
    for item in devices[:6]:
        DETAIL.append("  设备 %s  %s" % (item["name"], item["label"]))
    if not devices:
        raise AssertionError("pcap_findalldevs 返回 0 个设备")
    return "%d 个 Npcap 设备" % len(devices)


def c_send():
    """真发一帧广播 ARP 请求：能返回 42 就说明 wpcap→Packet→驱动整条路通了。"""
    from oseasy_toolkit.features.discovery import arp
    row = CTX.get("iface")
    if not row:
        raise Skip("没有选中网卡")
    target = row.get("gateway") or "255.255.255.255"
    frame = arp.build_request(row["mac"], row["ip"], target)
    sent = arp.send_l2(row["device"], frame)
    return "向 %s 发出 %d 字节" % (target, sent)


def c_recv():
    from oseasy_toolkit.features.discovery import arp
    row = CTX.get("iface")
    if not row:
        raise Skip("没有选中网卡")
    frames = arp.recv_l2(row["device"], 1.5)
    parsed = arp.parse_arp_frames(frames)
    for spa, sha in parsed[:5]:
        DETAIL.append("  收到 ARP %s 在 %s" % (spa, sha))
    return "1.5 秒内收到 %d 帧（其中 ARP %d）" % (len(frames), len(parsed))


def c_scan():
    from oseasy_toolkit.features.discovery import arp
    row = CTX.get("iface")
    if not row:
        raise Skip("没有选中网卡")
    cidr = arp.subnet_of(row["name"])
    if not cidr:
        raise Skip("网卡没有 IPv4，算不出网段")
    scope = arp.scan_scope(cidr, row["ip"])
    rows = arp.scan_cidr(scope, row["name"], timeout=1.5)
    for item in rows[:10]:
        DETAIL.append("  %s  %s" % (item["ip"], item["mac"]))
    return "%s 扫到 %d 台" % (scope, len(rows))


def c_remove():
    if not CTX.get("portable"):
        raise Skip("没有装过（无需撤销）")
    from oseasy_toolkit.features.discovery import arp
    ok, msg, _results = arp.portable_remove()
    return ("已撤销：" if ok else "撤销有问题：") + msg


def write_summary():
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    lines = ["### ARP 二层 · Windows 验证", "", "| 检查项 | 结论 | 说明 |",
             "|---|---|---|"]
    for name, status, detail in ROWS:
        lines.append("| %s | %s | %s |" % (name, status,
                                            (detail or "").replace("|", "\\|")))
    if DETAIL:
        lines.extend(["", "```", ] + DETAIL + ["```"])
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Windows ARP 二层验证")
    parser.add_argument("--installer-dir", default="samples/os-easy",
                        help="含 x64/npcapSetup.exe 的安装目录")
    parser.add_argument("--installer", default="", help="直接指定安装器路径")
    parser.add_argument("--portable", action="store_true",
                        help="解包 + sc create/start（不跑安装器、不重启）")
    parser.add_argument("--run-installer", action="store_true",
                        help="跑官方安装器 /S（Npcap 必须经 INF 注册驱动）")
    parser.add_argument("--scan", action="store_true", help="扫描本机网段")
    parser.add_argument("--no-remove", action="store_true", help="验证完不撤销驱动服务")
    parser.add_argument("--json-out", default="", help="把结论写成 JSON")
    args = parser.parse_args(argv)

    if args.installer:
        args.installer_dir = os.path.dirname(os.path.dirname(
            os.path.abspath(args.installer)))
    CTX["installer_dir"] = args.installer_dir
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    print("== 环境 ==")
    check("平台", c_platform)
    check("权限", c_admin)
    print("== 纯逻辑（无环境依赖）==")
    check("场景计划", c_plan)
    check("二层帧", c_frames)
    print("== 真实网卡 ==")
    check("GetAdaptersAddresses 枚举", c_adapters)
    check("arp.ifaces（含 NPF 设备名）", c_ifaces)
    check("ping 网关预热 ARP", c_warmup, severity="warn")
    check("诊断 diag()", c_diag, severity="warn")
    print("== Npcap ==")
    check("定位安装器", lambda: c_installer(args.installer_dir), severity="warn")
    check("候选/驱动状态", lambda: c_probe(args.installer_dir), severity="warn")
    check("解包三件套", c_extract, severity="warn")
    if args.portable:
        check("解包并使用（sc create/start）", lambda: c_portable(args.installer_dir),
              severity="warn")
    if args.run_installer:
        check("官方安装器（/S 静默）", c_run_installer, severity="warn")
    check("后端可用", c_backend, severity="warn")
    check("Npcap 设备列表", c_devices, severity="warn")
    check("发帧", c_send, severity="warn")
    check("收帧", c_recv, severity="warn")
    if args.scan:
        check("扫描网段", c_scan, severity="warn")
    if not args.no_remove:
        check("撤销驱动服务", c_remove, severity="warn")

    if DETAIL:
        print("\n== 明细 ==")
        for line in DETAIL:
            print(line)

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as handle:
            json.dump([{"name": n, "status": s, "detail": d} for n, s, d in ROWS],
                      handle, ensure_ascii=False, indent=2)
    write_summary()

    hard = [(n, s, d) for n, s, d in ROWS if s == "FAIL"]
    print("\n共 %d 项：PASS %d / SKIP %d / WARN %d / FAIL %d" % (
        len(ROWS), sum(1 for _n, s, _d in ROWS if s == "PASS"),
        sum(1 for _n, s, _d in ROWS if s == "SKIP"),
        sum(1 for _n, s, _d in ROWS if s == "WARN"), len(hard)))
    if hard:
        for name, _status, detail in hard:
            print("FAIL: %s —— %s" % (name, detail))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
