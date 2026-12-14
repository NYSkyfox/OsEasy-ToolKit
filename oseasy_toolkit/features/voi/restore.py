# -*- coding: utf-8 -*-
"""还原模式的读、改、回滚。

分工：解析在 `domain.voi_os`，驱动调用在 `platform.win.voi_ctl`，本模块只决定
「什么时候允许写、写完怎么确认、确认失败怎么退回」。顺序不能省 —— 驱动对 OS 信息
一致性有硬校验（`VerifyOsInfo`），写坏不是报错而是开机蓝屏，所以：

1. 写前必须落一份原始二进制备份（备份失败就不写）；
2. 写后回读，逐盘比对还原类型/日期；
3. 对不上就用备份原样写回，并把两次结果都报出来。

校验只看目标字节，不比整块：驱动会把 `+0x7DFA` 等字段按记录自身值回填，整块比对
必然不等，那样回滚会误触发。
"""
from __future__ import annotations

import json
import os
import time

from oseasy_toolkit.config import paths
from oseasy_toolkit.domain import voi_os
from oseasy_toolkit.platform.win import elevate
from oseasy_toolkit.platform.win import voi_ctl

__all__ = ["read", "plan", "apply", "rollback", "backup_dir", "list_backups",
           "default_date", "needs_admin"]

#: 类型不是「完全开放/每次」时，日期默认写 1：现场日志里 RestoreType[1] 配的就是
#: RestoreDate[1]，而 0 只出现在完全开放的那几条记录上。
DEFAULT_DATE = 1


def needs_admin():
    """写入是否需要管理员。返回 (需要, 当前权限文本)。

    `\\.\VOiKernel` 的 ACL 未在静态分析中确认（报告第 11.6 节列为未验证），保守按
    「需要管理员」处理：真机上提权后再试一定不亏，普通用户写坏才是灾难。
    """
    if not voi_ctl.IS_WINDOWS:
        # 非 Windows 上写的是样本文件（见 voi_ctl.FIXTURE_ENV），不涉及驱动 ACL
        return False, '非 Windows（样本文件）'
    try:
        text = elevate.privilege()
    except Exception as exc:                          # noqa: BLE001 - 探测性质
        return True, "%s: %s" % (type(exc).__name__, exc)
    return text not in (elevate.PRIV_ADMIN, elevate.PRIV_SYSTEM, elevate.PRIV_TI), text


def default_date(mode):
    """给定还原类型的建议日期：完全开放/每次 -> 0，其余 -> 1。"""
    return 0 if int(mode) in (0, 1) else DEFAULT_DATE


def backup_dir():
    """备份目录 <程序目录>/outputs/voi。"""
    return os.path.join(paths.output_dir(), "voi")


def _stamp():
    return time.strftime("%Y%m%d-%H%M%S")


def read(base=""):
    """读当前系统的 OS 信息。返回 dict（ok/raw/info/error）。"""
    ok, raw, err = voi_ctl.get_os_info(base)
    out = {"ok": False, "raw": b"", "info": {"ok": False}, "error": err or ""}
    if not ok:
        return out
    out["raw"] = raw
    out["info"] = voi_os.parse(raw)
    out["ok"] = bool(out["info"].get("ok"))
    if not out["ok"]:
        out["error"] = out["info"].get("reason") or "OS 信息不可解析"
    return out


def _write_backup(raw, note=""):
    """原始 OS 信息落盘：同名 .bin 存二进制，.json 存解析结果与说明。"""
    folder = backup_dir()
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as exc:
        return "", "建备份目录失败：%s: %s" % (type(exc).__name__, exc)
    stem = os.path.join(folder, "VoiOsInfo-%s" % _stamp())
    try:
        with open(stem + ".bin", "wb") as handle:
            handle.write(raw)
        with open(stem + ".json", "w", encoding="utf-8") as handle:
            json.dump({"created": time.strftime("%Y-%m-%d %H:%M:%S"),
                       "size": len(raw), "note": note,
                       "info": voi_os.parse(raw)}, handle,
                      ensure_ascii=False, indent=2)
    except OSError as exc:
        return "", "写备份失败：%s: %s" % (type(exc).__name__, exc)
    return stem + ".bin", ""


def list_backups():
    """已有备份，按时间倒序：[{bin, json, created, size}]。"""
    folder = backup_dir()
    if not os.path.isdir(folder):
        return []
    out = []
    for name in sorted(os.listdir(folder), reverse=True):
        if not name.endswith(".bin"):
            continue
        path = os.path.join(folder, name)
        meta_path = path[:-4] + ".json"
        meta = {}
        if os.path.isfile(meta_path):
            try:
                with open(meta_path, "r", encoding="utf-8") as handle:
                    meta = json.load(handle)
            except (OSError, ValueError):
                meta = {}
        out.append({"bin": path, "json": meta_path,
                    "created": meta.get("created", ""),
                    "size": meta.get("size", 0),
                    "note": meta.get("note", ""),
                    "info": meta.get("info") or {}})
    return out


def plan(raw, indexes, mode, date=None):
    """算出「写什么」但不写。返回 dict（ok/problems/new/diff/diff_count）。

    `indexes` 为空表示按当前磁盘条数全改 —— 多盘/3V 环境下只改第一条往往只对系统盘
    生效，剩下一半还按旧策略走，所以默认全改。
    """
    info = voi_os.parse(raw)
    out = {"ok": False, "problems": [], "new": b"", "diff": [], "diff_count": 0}
    if not info.get("ok"):
        out["problems"].append(info.get("reason") or "OS 信息不可用")
        return out
    target = list(indexes) if indexes is not None else list(range(info["count"]))
    if not target:
        out["problems"].append("没有选中任何磁盘记录")
        return out
    value = int(mode)
    value_date = default_date(value) if date is None else int(date)
    problems = voi_os.validate(raw, target, value, value_date)
    if problems:
        out["problems"] = problems
        return out
    out["new"] = voi_os.apply(raw, target, value, value_date)
    out["diff"] = voi_os.diff_offsets(raw, out["new"])
    out["diff_count"] = len(out["diff"])
    out["indexes"] = target
    out["mode"] = value
    out["date"] = value_date
    out["ok"] = True
    return out


def _verify(base, indexes, mode, date):
    """回读并逐盘比对。返回 (ok, 说明)。"""
    ok, raw, err = voi_ctl.get_os_info(base)
    if not ok:
        return False, "回读失败：%s" % err
    info = voi_os.parse(raw)
    if not info.get("ok"):
        return False, "回读不可解析：%s" % (info.get("reason") or "")
    bad = []
    for index in indexes:
        if index >= info["count"]:
            bad.append("盘%d 不存在" % index)
            continue
        disk = info["disks"][index]
        if disk["type"] != int(mode) or disk["date"] != int(date):
            bad.append("盘%d 读到 %d/%d" % (index, disk["type"], disk["date"]))
    if bad:
        return False, "；".join(bad)
    return True, "回读一致"


def apply(raw, indexes, mode, date=None, base="", allow_unprivileged=False):
    """执行写入。返回 dict（ok/steps/backup/verified/rolled_back/error）。

    没有管理员权限时直接拒绝 —— 驱动侧的失败码会被 SDK 折叠成 1，真跑下去只能得到
    「失败」两个字，不如提前说清。
    """
    out = {"ok": False, "steps": [], "backup": "", "verified": False,
           "rolled_back": False, "error": ""}
    prepared = plan(raw, indexes, mode, date)
    if not prepared["ok"]:
        out["error"] = "；".join(prepared["problems"]) or "参数不合法"
        return out
    denied, priv_text = needs_admin()
    if denied and not allow_unprivileged:
        out["error"] = "需要管理员权限（当前 %s）；未提权时驱动会拒绝写入" % priv_text
        return out
    bin_path, err = _write_backup(raw, "写入前的原始 OS 信息")
    if err:
        out["error"] = err
        return out
    out["backup"] = bin_path
    ok, code, err = voi_ctl.update_os_info(prepared["new"], base)
    if not ok:
        out["error"] = err or "VH_UpdateOsInfo 返回 %d" % code
        return out
    verified, why = _verify(base, prepared["indexes"], prepared["mode"], prepared["date"])
    out["verified"] = verified
    if verified:
        out["ok"] = True
        return out
    out["error"] = "写入后 %s，已回滚" % why
    done = rollback(bin_path, base=base)
    out["rolled_back"] = bool(done.get("ok"))
    return out


def rollback(bin_path, base=""):
    """把某个备份原样写回。返回 dict（ok/error/code）。"""
    out = {"ok": False, "error": "", "code": -1}
    path = bin_path or ""
    if not path or not os.path.isfile(path):
        out["error"] = "备份文件不存在：%s" % (path or "（空）")
        return out
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        out["error"] = "读备份失败：%s: %s" % (type(exc).__name__, exc)
        return out
    ok, code, err = voi_ctl.update_os_info(raw, base)
    out["code"] = code
    out["ok"] = bool(ok)
    out["error"] = "" if ok else (err or "VH_UpdateOsInfo 返回 %d" % code)
    return out
