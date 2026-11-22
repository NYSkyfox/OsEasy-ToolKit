# -*- coding: utf-8 -*-
"""CLI：改本机 IP（netsh）。--dry-run 只打印命令，任何系统都能用。"""
from __future__ import annotations

from oseasy_toolkit.app.cli.shared import _log


def _show(adapter):
    from oseasy_toolkit.platform.win import netcfg as NETCFG
    conf = NETCFG.show_config(adapter)
    mode = {True: "自动获取 (DHCP)", False: "手动", None: "未知"}[conf.get("dhcp")]
    print("网卡    : %s" % conf.get("adapter"))
    print("模式    : %s" % mode)
    print("IP      : %s" % (conf.get("ip") or "（无）"))
    print("掩码    : %s" % (conf.get("mask") or "（无）"))
    print("网关    : %s" % (conf.get("gateway") or "（无）"))
    print("DNS     : %s" % (", ".join(conf.get("dns") or []) or "（无）"))
    return 0


def _resolve_adapter(args):
    """确定要改哪块网卡：显式指定 > 唯一在连接的那块。失败抛 ValueError。"""
    from oseasy_toolkit.platform.win import netcfg as NETCFG
    name = (args.adapter or "").strip()
    if name:
        return name
    rows = []
    if NETCFG.IS_WINDOWS:
        rows = [r for r in NETCFG.list_adapters() if r["connected"]]
    if len(rows) == 1:
        _log("自动选中唯一在连接的网卡：%s" % rows[0]["name"], "info")
        return rows[0]["name"]
    raise ValueError("请用 --adapter <网卡名> 指定要改的网卡（--list 可查）")


def cmd_netcfg(args):
    from oseasy_toolkit.domain import netplan as NETPLAN
    from oseasy_toolkit.platform.win import netcfg as NETCFG

    try:
        if args.list:
            rows = NETCFG.list_adapters()
            if not rows:
                _log("没有找到网卡", "warn")
                return 0
            print("%-4s %-9s %-14s %s" % ("Idx", "状态", "MTU", "网卡名"))
            for row in rows:
                print("%-4d %-9s %-14d %s" % (row["idx"],
                                              "已连接" if row["connected"] else "未连接",
                                              row["mtu"], row["name"]))
            return 0

        if args.show:
            return _show(args.show)

        # ---- 决定要改哪块网卡，再决定改成什么
        adapter = _resolve_adapter(args)

        if args.dhcp:
            cmds = NETCFG.dhcp_commands(adapter)
            print("将把「%s」恢复为自动获取 (DHCP)" % adapter)
        else:
            ip = args.set_ip
            if not ip and args.seat is not None:
                ip = NETPLAN.ip_for_seat(args.seat, args.base)
            if not ip:
                _log("请用 --set <IP> 或 --seat <座位号> 指定目标地址，"
                     "或用 --dhcp 恢复自动获取", "err")
                return 2
            plan = NETPLAN.plan(ip, mask=args.mask, gateway=args.gateway,
                                dns=args.dns, prefix=args.prefix)
            print(NETPLAN.describe(plan))
            print("")
            if plan["problems"]:
                for prob in plan["problems"]:
                    _log("错误：%s" % prob, "err")
                return 2
            cmds = NETCFG.static_commands(adapter, plan["ip"], plan["mask"],
                                          gateway=plan["gateway"] or None,
                                          dns=plan["dns"])

        print("将执行：")
        for line in NETCFG.format_commands(cmds):
            print("  " + line)

        if args.dry_run:
            _log("--dry-run：只预览，未执行", "info")
            return 0
        if not args.yes:
            _log("真正应用请再加 --yes（应用后网络会短暂中断）", "err")
            return 2

        results = NETCFG.apply_commands(cmds)
        bad = 0
        for item in results:
            ok = item.get("code") == 0
            if not ok:
                bad += 1
            print("%s %s" % ("[OK]  " if ok else "[FAIL]", item.get("cmd")))
            if not ok and (item.get("out") or "").strip():
                print("      " + item["out"].splitlines()[0][:200])
        if bad:
            _log("%d 条命令失败：请用管理员身份运行，并确认网卡名正确" % bad, "err")
            return 1
        _log("已应用，建议用 netcfg --show <网卡名> 复核", "done")
        return 0
    except NETCFG.NetcfgError as exc:
        _log(str(exc), "err")
        return 2
    except ValueError as exc:
        _log(str(exc), "err")
        return 2
