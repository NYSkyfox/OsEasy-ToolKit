# -*- coding: utf-8 -*-
"""文件补丁引擎：锚点定位、状态判定、应用/回滚、多文件目标。

设计：所有函数通过 log_func(text, tag) 回报，GUI 与 CLI 共用同一套逻辑。
"""
from __future__ import annotations

import hashlib
import os
import shutil

from oseasy_toolkit.features.patch import tables
from oseasy_toolkit.features.patch.pe import pe_va_to_offset


def _atomic_write(path, data):
    """原子写盘：同目录 .tmp → flush + fsync → os.replace 覆盖目标。

    R43：直接 open(path, "wb").write() 会先把目标截断，写一半断电/磁盘满/进程被杀
    时目标 exe 就变成半截文件（用户看到的是「学生端起不来」而不是「patch 失败」）。
    os.replace 在同一分区上是原子的：结果要么是旧内容，要么是新内容。
    写失败时清掉 .tmp 并把异常抛给调用方（PermissionError 由各入口转成提示）。"""
    tmp = path + ".tmp"
    try:
        with open(tmp, "wb") as fp:
            fp.write(data)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------
# 单方案
# --------------------------------------------------------------------------
def anchor_status(data, sol):
    aoff = sol["anchor_off"]
    prefix = sol["anchor"][:aoff]
    suffix = sol["anchor"][aoff + len(sol["orig"]):]
    patched = prefix + sol["new"] + suffix
    if data.count(patched) == 1:
        return data.find(patched) + aoff, "patched"
    if data.count(sol["anchor"]) == 1:
        return data.find(sol["anchor"]) + aoff, "orig"
    return None, "missing"


def subpatch_status(data, p):
    prefix = p["anchor"][:p["anchor_off"]]
    suffix = p["anchor"][p["anchor_off"] + len(p["orig"]):]
    patched = prefix + p["new"] + suffix
    if data.count(patched) == 1:
        return data.find(patched) + p["anchor_off"], "patched"
    if data.count(p["anchor"]) == 1:
        return data.find(p["anchor"]) + p["anchor_off"], "orig"
    return None, "missing"


def locate(data, sol):
    if sol["loc_type"] == "anchor":
        off, st = anchor_status(data, sol)
        if st == "missing":
            return None, "锚点未命中（原始/已修改态均非唯一），版本可能不符"
        return off, ""
    if sol["loc_type"] == "va":
        off = pe_va_to_offset(data, sol["va"])
        if off is None:
            return None, "VA 0x%X 无法映射到文件" % sol["va"]
        return off, ""
    return None, "未知定位类型"


def sol_state(data, sol):
    """返回 (状态文本, 颜色 tag: ok/done/err/info)。"""
    if sol["loc_type"] == "multi":
        states = [subpatch_status(data, p)[1] for p in sol["patches"]]
        if any(s == "missing" for s in states):
            return "锚点未命中(版本差异?)", "err"
        if all(s == "patched" for s in states):
            return "已修改(%d/%d)" % (len(states), len(states)), "done"
        if all(s == "orig" for s in states):
            return "未修改", "ok"
        return "部分修改(%d/%d)" % (sum(1 for s in states if s == "patched"), len(states)), "done"
    off, err = locate(data, sol)
    if off is None:
        return err, "err"
    cur = data[off:off + len(sol["orig"])]
    if cur == sol["new"]:
        return "已修改", "done"
    if cur == sol["orig"]:
        return "未修改", "ok"
    return "字节不符(版本差异?)", "err"


def apply_solution(dirpath, sol):
    fp = os.path.join(dirpath, sol["target"].replace("/", os.sep))
    if not os.path.exists(fp):
        return False, "找不到目标文件 %s" % sol["target"]
    data = open(fp, "rb").read()
    md5 = hashlib.md5(data).hexdigest()

    if sol["loc_type"] == "multi":
        results = []
        for p in sol["patches"]:
            off, st = subpatch_status(data, p)
            if st == "missing":
                return False, "子补丁 %s 锚点未命中（MD5=%s，版本可能不符）" % (p["label"], md5)
            results.append((off, st))
        if all(st == "patched" for _, st in results):
            return True, "全部已修改，跳过"
        bak = fp + ".bak"
        if not os.path.exists(bak):
            shutil.copy2(fp, bak)
        buf = bytearray(data)
        msgs = []
        for (off, st), p in zip(results, sol["patches"]):
            if st == "patched":
                msgs.append("%s 已修改" % p["label"])
                continue
            cur = data[off:off + len(p["orig"])]
            if cur != p["orig"]:
                return False, "子补丁 %s 字节不符：实际 %s，期望 %s（MD5=%s）" % (
                    p["label"], cur.hex(" "), p["orig"].hex(" "), md5)
            buf[off:off + len(p["new"])] = p["new"]
            msgs.append("%s 已修改 (0x%X: %s→%s)" % (
                p["label"], off, p["orig"].hex(" "), p["new"].hex(" ")))
        try:
            _atomic_write(fp, bytes(buf))
        except PermissionError:
            return False, "写入失败：文件被占用，请先关闭 Os-Easy"
        return True, "；".join(msgs)

    off, err = locate(data, sol)
    if off is None:
        return False, err
    cur = data[off:off + len(sol["orig"])]
    if cur == sol["new"]:
        return True, "已是修改状态，跳过"
    if cur != sol["orig"]:
        return False, "字节不匹配：实际 %s，期望 %s（MD5=%s，版本可能不符）" % (
            cur.hex(" "), sol["orig"].hex(" "), md5)
    bak = fp + ".bak"
    if not os.path.exists(bak):
        shutil.copy2(fp, bak)
    buf = bytearray(data)
    buf[off:off + len(sol["new"])] = sol["new"]
    try:
        _atomic_write(fp, bytes(buf))
    except PermissionError:
        return False, "写入失败：文件可能被教师端进程占用，请先关闭 Os-Easy 再试"
    return True, "已修改（文件偏移 0x%X：%s -> %s）" % (
        off, sol["orig"].hex(" "), sol["new"].hex(" "))


def restore_solution(dirpath, sol):
    fp = os.path.join(dirpath, sol["target"].replace("/", os.sep))
    bak = fp + ".bak"
    if not os.path.exists(bak):
        return False, "无备份 %s" % os.path.basename(bak)
    try:
        shutil.copy2(bak, fp)
    except PermissionError:
        return False, "还原失败：文件被占用，请先关闭 Os-Easy"
    return True, "已还原 %s" % os.path.basename(fp)


def solution_state_for_dir(dirpath, sol):
    fp = os.path.join(dirpath, sol["target"].replace("/", os.sep))
    if not os.path.isfile(fp):
        return "文件缺失", "err"
    return sol_state(open(fp, "rb").read(), sol)


# --------------------------------------------------------------------------
# 多文件扩展目标
# --------------------------------------------------------------------------
def _point_offset(data, file_spec, pt):
    lt = file_spec["loc_type"]
    if lt == "offset":
        return pt["offset"], ""
    if lt == "va":
        off = pe_va_to_offset(data, pt["va"])
        return (off, "") if off is not None else (None, "VA 0x%X 无法映射到文件" % pt["va"])
    if lt == "anchor":
        anchor = pt["anchor"]
        aoff = pt.get("anchor_off", 0)
        if data.count(anchor) == 1:
            return data.find(anchor) + aoff, ""
        orig, new = pt["orig"], pt["new"]
        patched_anchor = anchor[:aoff] + new + anchor[aoff + len(orig):]
        if len(patched_anchor) > len(anchor):
            patched_anchor = patched_anchor[:len(anchor)]
        if data.count(patched_anchor) == 1:
            return data.find(patched_anchor) + aoff, ""
        return None, "锚点未命中（原始/已修改态均非唯一），版本可能不符"
    return None, "未知文件定位类型 %s" % lt


def _bak_path(fp, file_spec):
    return fp + file_spec.get("backup_ext", ".bak")


def apply_target(dirpath, tgt, log_func, skips=None):
    skips = skips or set()
    log_func("=" * 60, "head")
    log_func("目标：%s" % tgt["name"], "head")
    all_msgs = []
    ok_all = True
    for fs in tgt["files"]:
        fp = os.path.join(dirpath, fs["name"].replace("/", os.sep))
        if not os.path.isfile(fp):
            log_func("  [失败] 文件不存在：%s" % fs["name"], "err")
            ok_all = False
            continue
        data = open(fp, "rb").read()
        md5 = hashlib.md5(data).hexdigest()
        if fs.get("md5"):
            log_func("  %s  MD5=%s%s" % (fs["name"], md5,
                     "" if md5 == fs["md5"] else "  [与样本不同]"), "info")
        plans = []
        for pt in fs["points"]:
            if pt.get("toggle_key") and pt["toggle_key"] in skips:
                log_func("  ○ %-16s 已跳过（未启用）" % pt["label"], "info")
                continue
            off, err = _point_offset(data, fs, pt)
            if off is None:
                log_func("  ✗ %-16s %s" % (pt["label"], err), "err")
                ok_all = False
                plans = None
                break
            cur = data[off:off + len(pt["orig"])]
            if cur == pt["new"]:
                log_func("  ○ %-16s 已 patch，跳过" % pt["label"], "info")
                continue
            if cur != pt["orig"]:
                log_func("  ✗ %-16s 原字节不符：%s ≠ %s" % (
                    pt["label"], cur.hex(" "), pt["orig"].hex(" ")), "err")
                ok_all = False
                plans = None
                break
            if pt.get("check"):
                coff, cbytes = pt["check"]
                ccur = data[coff:coff + len(cbytes)]
                if ccur != cbytes:
                    log_func("  ✗ %-16s 语义校验失败：%s ≠ %s" % (
                        pt["label"], ccur.hex(" "), cbytes.hex(" ")), "err")
                    ok_all = False
                    plans = None
                    break
            if pt.get("sanity"):
                window, pat = pt["sanity"]
                if pat not in data[off:off + window]:
                    log_func("  ✗ %-16s sanity 校验失败" % pt["label"], "err")
                    ok_all = False
                    plans = None
                    break
            plans.append((off, pt))
        if plans is None:
            continue
        if not plans:
            log_func("  （无可执行的点，全部已 patch 或跳过）", "info")
            continue
        bak = _bak_path(fp, fs)
        if not os.path.exists(bak):
            shutil.copy2(fp, bak)
            log_func("  备份 → %s" % os.path.basename(bak), "info")
        buf = bytearray(data)
        for off, pt in plans:
            buf[off:off + len(pt["new"])] = pt["new"]
            log_func("  ✓ %-16s off=0x%06X  %s → %s" % (
                pt["label"], off, pt["orig"].hex(" "), pt["new"].hex(" ")), "done")
        try:
            _atomic_write(fp, bytes(buf))
        except PermissionError:
            log_func("  [失败] 写入被拒绝（文件被占用？请先退出 Os-Easy）", "err")
            ok_all = False
            continue
        back = open(fp, "rb").read()
        for off, pt in plans:
            if back[off:off + len(pt["new"])] != pt["new"]:
                log_func("  [失败] %s 回读验证不一致！" % pt["label"], "err")
                ok_all = False
                break
        else:
            all_msgs.append(fs["name"])
    if all_msgs:
        log_func("完成：%s" % "、".join(all_msgs), "done" if ok_all else "err")
    log_func("=" * 60, "head")
    return ok_all


def restore_target(dirpath, tgt, log_func):
    log_func("=" * 60, "head")
    log_func("还原：%s" % tgt["name"], "head")
    done = 0
    failed = []
    for fs in tgt["files"]:
        fp = os.path.join(dirpath, fs["name"].replace("/", os.sep))
        bak = _bak_path(fp, fs)
        if not os.path.exists(bak):
            log_func("  ○ %s：无备份，跳过" % fs["name"], "info")
            continue
        try:
            shutil.copy2(bak, fp)
        except (PermissionError, OSError) as exc:
            log_func("  [失败] %s 还原失败：%s（文件被占用？请先退出 Os-Easy）"
                     % (fs["name"], exc), "err")
            failed.append(fs["name"])
            continue
        log_func("  ✓ %s 已还原（%s）" % (fs["name"], os.path.basename(bak)), "done")
        done += 1
    if not done and not failed:
        log_func("  没有可还原的文件", "info")
    log_func("=" * 60, "head")
    # 只有「至少还原了一个文件、且没有任何失败」才算成功；
    # 旧实现 return done > 0 会把「部分失败」当成功，GUI/CLI 看不到问题。
    return done > 0 and not failed


def target_state(dirpath, tgt, skips=None):
    skips = skips or set()
    total = patched = 0
    missing = False
    for fs in tgt["files"]:
        fp = os.path.join(dirpath, fs["name"].replace("/", os.sep))
        if not os.path.isfile(fp):
            return "文件缺失（%s）" % fs["name"], "err"
        data = open(fp, "rb").read()
        for pt in fs["points"]:
            if pt.get("toggle_key") and pt["toggle_key"] in skips:
                continue
            off, err = _point_offset(data, fs, pt)
            total += 1
            if off is None:
                missing = True
                continue
            cur = data[off:off + len(pt["orig"])]
            if pt.get("func_size"):
                seg = data[off:off + pt["func_size"]]
                if b"ReadFile\x00" in seg:
                    patched += 1
                elif cur != pt["orig"]:
                    missing = True
                continue
            if cur == pt["new"]:
                patched += 1
            elif cur != pt["orig"]:
                missing = True
    if missing:
        return "字节不符/定位失败(版本差异?)", "err"
    if total == 0:
        return "无可执行点", "info"
    if patched == total:
        return "已修改", "done"
    if patched == 0:
        return "未修改", "ok"
    return "部分修改(%d/%d)" % (patched, total), "done"


def target_for(key):
    for tgt in tables.EXTRA_TARGETS:
        if tgt["key"] == key:
            return tgt
    return None


# --------------------------------------------------------------------------
# MMPC 文件 patch
# --------------------------------------------------------------------------
def mmpc_file_patch(dirpath, log_func):
    """禁用 MMPC 行为管控（文件 patch，需先停服务）。返回是否成功。"""
    log_func("===== MMPC 行为管控 · 文件 patch =====", "head")
    fp = os.path.join(dirpath, tables.MMPC_FILE["target"])
    if not os.path.isfile(fp):
        log_func("  [失败] 未找到 %s" % fp, "err")
        log_func("  提示: 确保安装目录指向学生端（含 MMPC.exe）", "info")
        return False
    data = open(fp, "rb").read()
    log_func("  文件: %s (%d 字节)" % (os.path.basename(fp), len(data)), "info")
    if len(data) != tables.MMPC_FILE["expected_size"]:
        log_func("  [警告] 大小与样本不同（期望 %d），继续锚点定位" % tables.MMPC_FILE["expected_size"], "err")
    md5 = hashlib.md5(data).hexdigest()
    if md5 != tables.MMPC_FILE["md5"]:
        log_func("  [警告] MD5 与样本不同（期望 %s）" % tables.MMPC_FILE["md5"], "err")
    anchor = tables.MMPC_FILE["anchor"]
    orig = tables.MMPC_FILE["orig"]
    new = tables.MMPC_FILE["new"]
    if data.count(anchor) == 1:
        pos = data.find(anchor)
    else:
        patched_anchor = new + anchor[len(orig):]
        if data.count(patched_anchor) == 1:
            log_func("  [跳过] 已经是 patch 后的字节", "info")
            return True
        log_func("  [失败] 锚点未命中（出现 %d 次），版本可能不符" % data.count(anchor), "err")
        return False
    if data[pos:pos + len(new)] == new:
        log_func("  [跳过] 已经是 patch 后的字节", "info")
        return True
    if data[pos:pos + len(orig)] != orig:
        log_func("  [失败] 原始字节不匹配: %s" % data[pos:pos + len(orig)].hex(), "err")
        return False
    bak = fp + ".bak"
    if not os.path.exists(bak):
        shutil.copy2(fp, bak)
        log_func("  已备份: %s.bak" % os.path.basename(fp), "info")
    buf = bytearray(data)
    buf[pos:pos + len(orig)] = new
    try:
        _atomic_write(fp, bytes(buf))
    except PermissionError:
        log_func("  [失败] 无写入权限！请先停 MMPC 服务: sc stop MMPC", "err")
        return False
    if open(fp, "rb").read()[pos:pos + len(new)] == new:
        log_func("  [OK] 文件 patch 成功 @ 0x%06X" % pos, "done")
        log_func("  下一步: sc start MMPC（重启服务后生效）", "info")
        return True
    log_func("  [失败] 回读验证不通过！", "err")
    return False


def mmpc_file_restore(dirpath, log_func):
    fp = os.path.join(dirpath, tables.MMPC_FILE["target"])
    bak = fp + ".bak"
    if not os.path.exists(bak):
        log_func("  无备份，无法还原", "err")
        return False
    try:
        shutil.copy2(bak, fp)
    except (PermissionError, OSError) as exc:
        log_func("  [失败] %s 还原失败：%s（请先停 MMPC 服务: sc stop MMPC）"
                 % (os.path.basename(fp), exc), "err")
        return False
    log_func("  已还原 %s" % os.path.basename(fp), "done")
    return True
