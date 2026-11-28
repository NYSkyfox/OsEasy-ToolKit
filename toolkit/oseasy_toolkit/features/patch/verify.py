# -*- coding: utf-8 -*-
"""离线校验：拿安装目录与数据表逐点比对，输出可核验报告。

报告带进程内缓存：以每个目标文件的 (mtime, size) 作为签名，文件没变就复用上次结果，
这样 GUI 里勾选/筛选不会反复读盘；文件被改动（应用/还原/外部修改）后签名变化自动重算。
"""
from __future__ import annotations

import copy
import hashlib
import os

from oseasy_toolkit.features.patch import engine, tables
from oseasy_toolkit.features.patch.pe import rva2off

_CACHE = {}
STATS = {"hits": 0, "misses": 0}


def _load(dirpath, name):
    path = os.path.join(dirpath, name.replace("/", os.sep))
    if not os.path.isfile(path):
        return None
    return open(path, "rb").read()


def _file_names():
    """报告会涉及的全部文件名（用于缓存签名）。"""
    names = set()
    for sol in tables.SOLUTIONS:
        names.add(sol["target"])
    for spec in tables.MEM_PATCHES:
        names.add(spec["module"])
    for tgt in tables.EXTRA_TARGETS:
        for fs in tgt["files"]:
            names.add(fs["name"])
    names.add(tables.MMPC_FILE["target"])
    return sorted(names)


def _signature(dirpath):
    sig = []
    for name in _file_names():
        path = os.path.join(dirpath, name.replace("/", os.sep))
        try:
            st = os.stat(path)
            # 用 st_mtime_ns：int(st_mtime) 精度只到秒，同一秒内的改动会命中过期缓存
            sig.append((name, st.st_mtime_ns, st.st_size))
        except OSError:
            sig.append((name, None, None))
    return tuple(sig)


def _backup_state(dirpath, names):
    """返回 (是否存在任一备份, 备份列表)。"""
    found = []
    for name in names:
        for ext in (".bak", ".orig.bak"):
            path = os.path.join(dirpath, (name + ext).replace("/", os.sep))
            if os.path.isfile(path):
                try:
                    found.append({"path": path, "size": os.path.getsize(path)})
                except OSError:
                    found.append({"path": path, "size": None})
    return (len(found) > 0, found)


def invalidate(dirpath=None):
    """清除缓存；不传目录则全清。"""
    if dirpath is None:
        _CACHE.clear()
    else:
        _CACHE.pop(os.path.abspath(dirpath), None)


def report(dirpath, use_cache=True):
    """返回 {solutions, mem, extra, mmpc}，带缓存与展示用附加字段。

    缓存里存的是私有副本，命中时返回 copy.deepcopy：调用方改写返回值不会
    污染缓存（R63：旧实现直接返回缓存里的同一个 dict）。"""
    key = os.path.abspath(dirpath)
    sig = _signature(dirpath)
    cached = _CACHE.get(key) if use_cache else None
    if cached and cached[0] == sig:
        STATS["hits"] += 1
        return copy.deepcopy(cached[1])
    STATS["misses"] += 1
    rep = _build(dirpath)
    rep["dir"] = dirpath
    _CACHE[key] = (sig, copy.deepcopy(rep))
    return rep


def _build(dirpath):
    out = {"solutions": [], "mem": [], "extra": [], "mmpc": None}
    cache = {}

    def load(name):
        if name not in cache:
            cache[name] = _load(dirpath, name)
        return cache[name]

    for sol in tables.SOLUTIONS:
        data = load(sol["target"])
        has_bak, baks = _backup_state(dirpath, [sol["target"]])
        row = {"key": sol["key"], "name": sol["name"], "target": sol["target"],
               "tag_text": sol.get("tag", ""), "desc": sol.get("desc", ""),
               "files": [sol["target"]], "backup": has_bak, "backups": baks,
               "needs_stop": False}
        if data is None:
            row.update(state="文件缺失", tag="err", md5=None, size=None)
        else:
            state, tag = engine.sol_state(data, sol)
            md5 = hashlib.md5(data).hexdigest()
            row.update(state=state, tag=tag, md5=md5,
                       md5_match=(md5 == sol.get("md5")) if sol.get("md5") else None,
                       size=len(data),
                       size_match=(len(data) == sol.get("size")) if sol.get("size") else None)
        out["solutions"].append(row)

    for spec in tables.MEM_PATCHES:
        data = load(spec["module"])
        row = {"num": spec["num"], "title": spec["title"], "module": spec["module"],
               "key": spec["key"], "proc": spec.get("proc", ""),
               "rva": spec["rva"], "label": spec.get("label", ""),
               "effect": spec.get("effect", ""), "note": spec.get("note", ""),
               "miss": spec.get("miss", ""),
               "state": "运行时（不支持静态判定）", "tag": "info"}
        sites = spec.get("sites") or [spec]
        site_rows = []
        for site in sites:
            info = {"label": site.get("label", ""), "rva": site["rva"],
                    "file_offset": None, "section": None, "anchor_count": None}
            if data is not None:
                off, sec = rva2off(data, site["rva"])
                info.update(file_offset=off, section=sec,
                            anchor_count=data.count(site["anchor"]))
            site_rows.append(info)
        row.update(sites=site_rows, site_count=len(site_rows),
                   file_offset=site_rows[0]["file_offset"],
                   section=site_rows[0]["section"],
                   anchor_count=site_rows[0]["anchor_count"])
        out["mem"].append(row)

    for tgt in tables.EXTRA_TARGETS:
        ok_files = True
        for fs in tgt["files"]:
            if load(fs["name"]) is None:
                ok_files = False
        has_bak, baks = _backup_state(dirpath, [fs["name"] for fs in tgt["files"]])
        row = {"key": tgt["key"], "name": tgt["name"],
               "tag_text": tgt.get("tag", ""), "desc": tgt.get("desc", ""),
               "files": [fs["name"] for fs in tgt["files"]],
               "backup": has_bak, "backups": baks, "needs_stop": False}
        if not ok_files:
            row.update(state="文件缺失", tag="err")
        else:
            state, tag = engine.target_state(dirpath, tgt)
            row.update(state=state, tag=tag)
        out["extra"].append(row)

    data = load(tables.MMPC_FILE["target"])
    has_bak, baks = _backup_state(dirpath, [tables.MMPC_FILE["target"]])
    if data is None:
        out["mmpc"] = {"state": "文件缺失", "tag": "err", "backup": has_bak,
                       "backups": baks, "files": [tables.MMPC_FILE["target"]],
                       "needs_stop": True}
    else:
        md5 = hashlib.md5(data).hexdigest()
        changed = data.count(tables.MMPC_FILE["new"]
                             + tables.MMPC_FILE["anchor"][len(tables.MMPC_FILE["orig"]):]) == 1
        out["mmpc"] = {
            "state": "已修改" if changed else "未修改",
            "tag": "done" if changed else "ok",
            "md5": md5, "md5_match": md5 == tables.MMPC_FILE["md5"],
            "size": len(data),
            "size_match": len(data) == tables.MMPC_FILE["expected_size"],
            "anchor_count": data.count(tables.MMPC_FILE["anchor"]),
            "backup": has_bak, "backups": baks,
            "files": [tables.MMPC_FILE["target"]], "needs_stop": True,
        }
    return out


def summary(rep):
    """统计：可应用 / 已修改 / 缺失 / 异常，供界面顶部徽章使用。"""
    rows = list(rep["solutions"]) + list(rep["extra"])
    mmpc = rep["mmpc"] or {}
    if mmpc:
        rows.append(mmpc)
    stat = {"total": len(rows), "apply": 0, "applied": 0, "missing": 0, "bad": 0}
    for row in rows:
        state = row.get("state", "")
        tag = row.get("tag", "")
        if state == "文件缺失":
            stat["missing"] += 1
        elif state == "未修改":
            stat["apply"] += 1
        elif state.startswith("已修改"):
            stat["applied"] += 1
        elif tag == "err":
            stat["bad"] += 1
    return stat


def backup_files(dirpath):
    """列出目录下的备份文件（*.bak / *.orig.bak），附带原文件是否存在。"""
    out = []
    try:
        names = sorted(os.listdir(dirpath))
    except OSError:
        return out
    for name in names:
        # .orig.bak 同样以 ".bak" 结尾，所以必须先判它：旧写法先判 ".bak" 会把
        # 原文件推成 "X.orig"，original_exists 恒为 False（影响备份页与 --rollback-all）。
        # 后缀长度用 len() 取，别手写数字（".orig.bak" 是 9 个字符，不是 8）。
        if name.endswith(".orig.bak"):
            base = name[:-len(".orig.bak")]
        elif name.endswith(".bak"):
            base = name[:-len(".bak")]
        else:
            continue
        path = os.path.join(dirpath, name)
        if not os.path.isfile(path):
            continue
        original = os.path.join(dirpath, base)
        try:
            size = os.path.getsize(path)
            mtime = os.path.getmtime(path)
        except OSError:
            size, mtime = None, None
        out.append({"name": name, "path": path, "size": size, "mtime": mtime,
                    "original": original, "original_exists": os.path.isfile(original)})
    return out


def restore_backup(backup_path, target_path=None):
    """用备份覆盖回原文件（保留备份本身）。"""
    import shutil
    if target_path is None:
        # 与 backup_files 同一口径：先判更长的 .orig.bak（9 字符），再判 .bak
        if backup_path.endswith(".orig.bak"):
            target_path = backup_path[:-len(".orig.bak")]
        elif backup_path.endswith(".bak"):
            target_path = backup_path[:-len(".bak")]
        else:
            target_path = backup_path
    if not os.path.isfile(backup_path):
        return False, "备份不存在: %s" % backup_path
    try:
        shutil.copy2(backup_path, target_path)
    except PermissionError:
        return False, "还原失败：文件被占用，请先关闭 Os-Easy"
    except OSError as exc:
        return False, "还原失败: %s" % exc
    return True, "已从备份还原 %s" % os.path.basename(target_path)


def format_report(rep):
    lines = []
    lines.append("== 文件方案 ==")
    for r in rep["solutions"]:
        lines.append("  %-14s %-20s %s%s" % (
            r["key"], r["state"], r.get("target", ""),
            "  [MD5不符]" if r.get("md5_match") is False else ""))
    lines.append("== 运行时内存 patch ==")
    for r in rep["mem"]:
        lines.append("  %s %-22s RVA=0x%X %s" % (
            r["num"], r["title"], r["rva"],
            ("anchor_count=%s" % r["anchor_count"]) if "anchor_count" in r else r["state"]))
    lines.append("== 扩展目标 ==")
    for r in rep["extra"]:
        lines.append("  %-18s %s" % (r["key"], r["state"]))
    lines.append("== MMPC 文件 ==")
    mmpc = rep["mmpc"] or {}
    lines.append("  %s" % mmpc.get("state", "-"))
    lines.append("== 汇总 ==")
    stat = summary(rep)
    lines.append("  可应用 %d / 已修改 %d / 文件缺失 %d / 异常 %d / 共 %d"
                 % (stat["apply"], stat["applied"], stat["missing"],
                    stat["bad"], stat["total"]))
    return "\n".join(lines)
