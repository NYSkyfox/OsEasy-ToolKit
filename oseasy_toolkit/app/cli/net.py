# -*- coding: utf-8 -*-
"""CLI 网络类子命令：mmpc（9030 命令/预设）、liss（8045 命令/探针）、scan（网段发现）。"""
from __future__ import annotations

import json
import sys

from oseasy_toolkit.app.cli.shared import (_log, _parse_fields, _send_to_targets,
                                           _targets_of)


def cmd_mmpc(args):
    from oseasy_toolkit.domain.commands import mmpc9030 as M
    from oseasy_toolkit.core import net as NET
    from oseasy_toolkit.features.udp import mmpc9030 as S

    if args.list_presets:
        _log("key                风险   步骤  名称")
        for preset in M.PRESETS:
            _log("%-18s %-5s %-5d %s" % (preset["key"], preset["risk"],
                                         len(preset["steps"]), preset["name"]))
        return 0

    targets = _targets_of(args, NET)
    if not targets:
        return 2

    if args.preset:
        preset = M.preset(args.preset)
        if preset is None:
            _log("未知预设: %s（可用: %s）"
                 % (args.preset, ", ".join(p["key"] for p in M.PRESETS)), "err")
            return 2
        if preset["risk"] in ("高", "极高") and not args.yes:
            _log("预设「%s」风险为 %s，需加 --yes 确认已获授权。"
                 % (preset["name"], preset["risk"]), "err")
            return 2
        workers = max(1, int(args.workers or 16))
        _log("预设「%s」→ %d 个目标，%d 个步骤，并发 %d（同一目标内步骤仍严格按序）"
             % (preset["name"], len(targets), len(preset["steps"]), workers))
        try:
            out = S.run_preset_many(preset, targets, port=args.port,
                                    timeout=args.timeout, workers=workers)
        except Exception as exc:                                  # noqa: BLE001
            _log("执行失败: %s" % exc, "err")
            return 1
        total_fail = 0
        for host, rows in out:
            _log("[%s]" % host)
            for step, res in rows:
                if res["error"]:
                    total_fail += 1
                    _log("  %-18s 失败: %s" % (step["type"], res["error"]), "err")
                    continue
                _log("  %-18s 已发送 (%d B)" % (step["type"], res["bytes"]))
                for rep in res["replies"]:
                    _log("      <- %r" % rep["text"])
        return 0 if not total_fail else 1

    if not args.type:
        _log("需要 --type，或使用 --preset / --list-presets", "err")
        return 2
    cmd = M.get(args.type)
    if cmd is None:
        _log("未知命令: %s" % args.type, "err")
        return 2
    try:
        values = json.loads(args.json) if args.json else _parse_fields(args.field)
    except ValueError as exc:
        _log("参数解析失败: %s" % exc, "err")
        return 2
    try:
        obj = S.build_payload(cmd, values)
    except ValueError as exc:
        _log("字段不合法: %s" % exc, "err")
        return 2
    ok, _size, msg = S.check_payload(obj)
    _log(S.serialize(obj))
    if not ok:
        _log(msg, "err")
        return 2
    return _send_to_targets(S.send_one, targets, obj, args.port, args.timeout,
                            bool(args.reply), cmd["type"])


def cmd_liss(args):
    from oseasy_toolkit.domain.commands import lisshelper8045 as L
    from oseasy_toolkit.core import net as NET
    from oseasy_toolkit.features.udp import lisshelper as LS

    if args.probe:
        if args.targets:
            _log("探针按单个目标运行，--targets 已忽略（当前 --host=%s）" % args.host, "warn")
        summary = LS.probe(args.outdir, host=args.host, on_log=_log)
        status = summary.get("status") if isinstance(summary, dict) else str(summary)
        _log("探针状态: %s（详见 %s/summary.md）" % (status, args.outdir))
        return 0 if status in ("PASS", "BLOCKED") else 1

    cmd = L.get(args.type)
    if cmd is None:
        _log("未知命令: %s" % args.type, "err")
        return 2
    try:
        values = json.loads(args.json) if args.json else {}
    except ValueError as exc:
        _log("--json 解析失败: %s" % exc, "err")
        return 2
    obj = LS.build_payload(cmd, values)
    targets = _targets_of(args, NET)
    if not targets:
        return 2
    return _send_to_targets(LS.send_one, targets, obj, args.port, args.timeout,
                            bool(cmd.get("replies")), cmd["type"],
                            workers=getattr(args, "workers", 1))


def cmd_scan(args):
    from oseasy_toolkit.core import net as NET
    from oseasy_toolkit.features.discovery import facade as D

    if not args.yes:
        if sys.stdin.isatty():
            ans = input("将扫描本机所在网段（仅限已授权网络）。继续? [y/N] ")
            if ans.strip().lower() not in ("y", "yes"):
                return 1
        else:
            _log("非交互运行需加 --yes 确认仅扫描已授权网段。", "err")
            return 2
    try:
        targets = D.scan_targets(
            cidr=args.cidr or None,
            targets=NET.parse_targets(args.targets) if args.targets else None)
    except Exception as exc:                                      # noqa: BLE001
        _log("目标错误: %s" % exc, "err")
        return 2
    rows = D.scan(targets=targets, mode=args.mode, timeout=args.timeout,
                  workers=args.workers, mmpc_port=args.mmpc_port,
                  liss_port=args.liss_port, teacher_port=args.teacher_port,
                  on_error=lambda host, msg: _log("探测告警 %s: %s" % (host, msg), "warn"))
    if args.os_easy_only:
        rows = [r for r in rows if r["kind"] == "os-easy"]
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=1)
    if args.print_hosts:
        for row in rows:
            print(row["ip"])
        _log("共 %d 台" % len(rows))
    else:
        print(D.format_table(rows))
    return 0
