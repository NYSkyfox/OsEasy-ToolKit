# -*- coding: utf-8 -*-
"""CLI 补丁子命令：patch 的 15 个操作各对应一个 _patch_* 函数，cmd_patch 只做分派。"""
from __future__ import annotations

import json

from oseasy_toolkit.app.cli.shared import _log, _read_bytes, _write_bytes


def _patch_tables():
    from oseasy_toolkit.features.patch import tables
    sols = dict((s["key"], s) for s in tables.SOLUTIONS)
    mems_key = dict((m["key"], m) for m in tables.MEM_PATCHES)
    mems_num = dict((m["num"], m) for m in tables.MEM_PATCHES)
    return tables, sols, mems_key, mems_num


def _patch_list(d):
    from oseasy_toolkit.features.patch import verify
    rep = verify.report(d)
    _log("%-22s %-28s %s" % ("key", "state", "target"))
    for row in rep["solutions"] + rep["extra"]:
        _log("%-22s %-28s %s" % (row["key"], row.get("state", ""),
                                 ",".join(row.get("files") or [])))
    for row in rep["mem"]:
        _log("%-22s %-28s %s" % (row["key"], "运行时补丁",
                                 "%s@rva=0x%x" % (row["module"], row["rva"])))
    mmpc = rep["mmpc"] or {}
    if mmpc:
        _log("%-22s %-28s %s" % ("mmpc_file", mmpc.get("state", ""),
                                 ",".join(mmpc.get("files") or [])))
    stat = verify.summary(rep)
    _log("# 共 %d 项：可应用 %d / 已修改 %d / 缺失 %d / 异常 %d"
         % (stat["total"], stat["apply"], stat["applied"], stat["missing"], stat["bad"]))
    return 0


def _patch_verify(d):
    from oseasy_toolkit.features.patch import verify
    print(verify.format_report(verify.report(d)))
    return 0


def _patch_apply(args, d, tables, sols):
    from oseasy_toolkit.features.patch import engine, verify
    if args.apply:
        keys = [k.strip() for k in args.apply.split(",") if k.strip()]
    else:
        keys = ([s["key"] for s in tables.SOLUTIONS]
                + [t["key"] for t in tables.EXTRA_TARGETS])
    if args.dry_run:
        _log("dry-run：只报告将要改动的内容，不写文件")
    failed = 0
    for key in keys:
        sol = sols.get(key)
        if sol:
            if args.dry_run:
                state, _tag = engine.solution_state_for_dir(d, sol)
                _log("%s: [dry] 当前 %s → %s"
                     % (key, state, "将修改" if state == "未修改" else "跳过"))
                continue
            ok, msg = engine.apply_solution(d, sol)
            _log("%s: %s %s" % (key, "OK" if ok else "FAIL", msg), "info" if ok else "err")
            failed += 0 if ok else 1
            continue
        tgt = engine.target_for(key)
        if tgt:
            if args.dry_run:
                state, _tag = engine.target_state(d, tgt)
                _log("%s: [dry] 当前 %s" % (key, state))
                continue
            ok = bool(engine.apply_target(d, tgt, _log))
            _log("%s: %s" % (key, "OK" if ok else "FAIL"), "info" if ok else "err")
            failed += 0 if ok else 1
            continue
        if key == "mmpc_file":
            if args.dry_run:
                _log("mmpc_file: [dry] 跳过（需先停 MMPC 服务）")
                continue
            ok = bool(engine.mmpc_file_patch(d, _log))
            failed += 0 if ok else 1
            continue
        _log("未知目标: %s" % key, "err")
        failed += 1
    verify.invalidate(d)
    return 0 if not failed else 1


def _patch_restore(args, d, sols):
    from oseasy_toolkit.features.patch import engine, verify
    failed = 0
    for key in [k.strip() for k in args.restore.split(",") if k.strip()]:
        sol = sols.get(key)
        if sol:
            ok, msg = engine.restore_solution(d, sol)
            _log("%s: %s" % (key, msg), "info" if ok else "err")
            failed += 0 if ok else 1
            continue
        tgt = engine.target_for(key)
        if tgt:
            ok = bool(engine.restore_target(d, tgt, _log))
            failed += 0 if ok else 1
            continue
        if key == "mmpc_file":
            failed += 0 if engine.mmpc_file_restore(d, _log) else 1
            continue
        _log("未知目标: %s" % key, "err")
        failed += 1
    # 还原后必须失效校验缓存，否则下一次 report 还是旧状态
    verify.invalidate(d)
    return 0 if not failed else 1


def _patch_export(args, d):
    from oseasy_toolkit.features.patch import verify
    rep = verify.report(d)
    blob = json.dumps({"dir": d, "summary": verify.summary(rep), "report": rep},
                      ensure_ascii=False, indent=1, default=str)
    if args.export == "-":
        print(blob)
    else:
        with open(args.export, "w", encoding="utf-8") as fh:
            fh.write(blob)
        _log("报告已导出 %s" % args.export)
    return 0


def _patch_backups(d):
    from oseasy_toolkit.features.patch import verify
    rows = verify.backup_files(d)
    for row in rows:
        _log("%-34s %10s  %s" % (row["name"], row["size"],
                                 "原文件存在" if row["original_exists"] else "原文件缺失"))
    _log("# %d 个备份文件" % len(rows))
    return 0


def _patch_rollback(d):
    from oseasy_toolkit.features.patch import verify
    rows = verify.backup_files(d)
    if not rows:
        _log("该目录没有备份文件（.bak）", "err")
        return 1
    ok_all = True
    for row in rows:
        ok, msg = verify.restore_backup(row["path"], row["original"])
        _log(msg, "info" if ok else "err")
        ok_all = ok_all and ok
    verify.invalidate(d)
    return 0 if ok_all else 1


def _patch_mem(args, key, enable, mems_key, mems_num):
    from oseasy_toolkit.features.patch import memory
    spec = mems_key.get(key) or mems_num.get(key)
    if not spec:
        _log("未知编号: %s（可用 key 或编号，如 maxconnect / ⑥）" % key, "err")
        return 2
    return 0 if memory.mem_patch_full(spec, _log, enable=enable) else 1


def _patch_crypto(args):
    from oseasy_toolkit.features.patch import crypto
    passphrase, src = crypto.passphrase(args.student_exe or None, args.conf)
    if args.crypto_read:
        _log("passphrase: %s" % src)
        blob = bytes.fromhex(crypto.conf_field(_read_bytes(args.conf)))
        _log("password: %r" % crypto.decrypt(blob, passphrase).decode("utf-8", "replace"))
        return 0
    blob = crypto.encrypt(args.crypto_set.encode("utf-8"), passphrase)
    sig = crypto.conf_write(args.conf, blob, resign=True)
    _log("written, sig=%s" % sig)
    return 0


def _patch_broadcast(args):
    from oseasy_toolkit.features.patch import broadcast
    src, dst = args.broadcast
    data = bytearray(_read_bytes(src))
    points = broadcast.SCHEMES[args.scheme]
    errs = broadcast.verify_points(data, points)
    if errs:
        for item in errs:
            _log(item, "err")
        return 1
    applied = broadcast.apply_points(data, points)
    if args.dry_run:
        _log("dry-run: %d points" % len(applied))
        return 0
    _write_bytes(dst, bytes(data))
    _log("written %s (%d points)" % (dst, len(applied)))
    return 0


def _patch_mmpc_file(d):
    from oseasy_toolkit.features.patch import engine, verify
    ok = bool(engine.mmpc_file_patch(d, _log))
    verify.invalidate(d)
    return 0 if ok else 1


def _patch_fake_screen(args, d):
    from oseasy_toolkit.features.patch import engine, shellcode
    tgt = engine.target_for("screencap_fake")
    ok = shellcode.apply_fake_screen(d, tgt, args.fake_screen, _log,
                                     allow_unverified=args.allow_unverified)
    return 0 if ok else 1


def _patch_usb_unlock(_args):
    from oseasy_toolkit.features.patch import runtime_unlock
    return 0 if runtime_unlock.usb_unlock_full(_log) else 1


def _patch_net_unlock(_args):
    from oseasy_toolkit.features.patch import runtime_unlock
    return 0 if runtime_unlock.net_enable_full(_log) else 1


def cmd_patch(args):
    d = args.dir
    if args.verify:
        return _patch_verify(d)
    if args.list:
        return _patch_list(d)
    if args.apply is not None or args.apply_safe:
        tables, sols, _mems_key, _mems_num = _patch_tables()
        return _patch_apply(args, d, tables, sols)
    if args.restore:
        _tables, sols, _mems_key, _mems_num = _patch_tables()
        return _patch_restore(args, d, sols)
    if args.export:
        return _patch_export(args, d)
    if args.backups:
        return _patch_backups(d)
    if args.rollback_all:
        return _patch_rollback(d)
    if args.mem:
        _tables, _sols, mems_key, mems_num = _patch_tables()
        return _patch_mem(args, args.mem, True, mems_key, mems_num)
    if args.mem_restore:
        _tables, _sols, mems_key, mems_num = _patch_tables()
        return _patch_mem(args, args.mem_restore, False, mems_key, mems_num)
    if args.mmpc_file:
        return _patch_mmpc_file(d)
    if args.fake_screen:
        return _patch_fake_screen(args, d)
    if args.usb_unlock:
        return _patch_usb_unlock(args)
    if args.net_unlock:
        return _patch_net_unlock(args)
    if args.crypto_read or args.crypto_set:
        return _patch_crypto(args)
    if args.broadcast:
        return _patch_broadcast(args)
    _log("没有指定操作，使用 --list / --verify 先看状态")
    return 0
