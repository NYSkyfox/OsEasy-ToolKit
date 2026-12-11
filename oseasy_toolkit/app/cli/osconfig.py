# -*- coding: utf-8 -*-
"""osconfig：读写 OsEasy 的 core.conf（远端配置落地端，1.33.0）。

界面在远端模式下把「改了哪些键」翻成 --set 键=值 下发到这里，于是"改配置"在目标机
上跑的是同一份实现：schema 校验、联动、重算 /MD5/、备份 core.conf.bak、可选写
TeaSide.ini。以前远端入口给的是一条 CLI 根本不认识的命令，用户点"执行"只会拿到
argparse 报错。
"""
from __future__ import annotations

import json
import os

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.oseasy_config import apply as APPLY
from oseasy_toolkit.features.oseasy_config.conf import CoreConf


def parse_pairs(items):
    """--set 键=值 列表 → dict；格式不对直接报错，不要静默丢掉。"""
    out = {}
    for one in items or []:
        if "=" not in one:
            raise ValueError("--set 要写成 键=值：%r" % (one,))
        key, val = one.split("=", 1)
        out[key.strip()] = val.strip()
    return out


def cmd_osconfig(args):
    folder = (getattr(args, "dir", "") or "").strip() or (
        OSPATHS.existing_install_dir() or OSPATHS.default_install_dir())
    path = OSPATHS.core_conf_path(folder)
    try:
        values = parse_pairs(args.set)
    except ValueError as exc:
        print(str(exc))
        return 2
    if not values:
        print("没有要写的键：用 --set 键=值（可重复）")
        return 2
    try:
        conf = CoreConf.load(path)
    except Exception as exc:            # noqa: BLE001 - 读不到就说清路径
        print("读取 core.conf 失败: %s（%s）" % (exc, path))
        return 2
    changes, errors = APPLY.apply_values(conf, values, sort_keys=True)
    if errors:
        for key, msg in errors:
            print("校验失败 %s: %s" % (key, msg))
        return 2
    if not changes:
        print("没有改动（值与原文件一致）: %s" % path)
        return 0
    if getattr(args, "dry_run", False):
        for key, val in changes:
            print("将写入 %s=%s" % (key, val))
        print("（--dry-run：未写盘）")
        return 0
    try:
        sig = conf.save(path, resign=True, backup=True)
    except Exception as exc:            # noqa: BLE001
        print("写盘失败: %s" % exc)
        return 1
    note = ""
    if getattr(args, "teaside", False):
        try:
            _wrote, note = APPLY.write_teaside(os.path.dirname(os.path.abspath(path)))
        except Exception as exc:        # noqa: BLE001
            note = "写 TeaSide.ini 失败：%s" % exc
    for key, val in changes:
        print("已写入 %s=%s" % (key, val))
    print("/MD5/ = %s（已备份 core.conf.bak）" % (sig or "-"))
    if note:
        print(note)
    if getattr(args, "json", False):
        print(json.dumps({"ok": True, "path": path, "changes": dict(changes),
                          "signature": sig}, ensure_ascii=False))
    return 0


__all__ = ["cmd_osconfig", "parse_pairs"]