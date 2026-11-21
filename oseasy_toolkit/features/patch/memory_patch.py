# -*- coding: utf-8 -*-
"""内存 patch 业务流程：写入点解析、锚点校验、重定位修正、写入/回读与逆序回滚。"""
from __future__ import annotations

import sys

from oseasy_toolkit.platform.win.process import (
    _PAGE_EXECUTE_READWRITE, _find_pids_by_name, _get_module_base, _last_err,
    _open_for_patch, close_handle, read_process_memory, virtual_protect_ex,
    write_process_memory)

# ---------------- 重定位 / 锚点几何 ----------------


def apply_relocs(blob, relocs, delta, shift=0):
    """把 blob 中指定偏移处的整数值加上 delta（模拟加载器重定位）。

    relocs: [(相对 orig 起点的偏移, 宽度)]；shift 是 blob 起点在 orig 坐标系里的偏移
    （校验 anchor 时传 anchor_off，校验 orig/new 时传 0）。"""
    if not relocs or not delta:
        return bytes(blob)
    buf = bytearray(blob)
    for roff, size in relocs:
        pos = roff + shift
        if pos < 0 or pos + size > len(buf):
            continue
        val = int.from_bytes(bytes(buf[pos:pos + size]), "little") + delta
        val &= (1 << (8 * size)) - 1
        buf[pos:pos + size] = val.to_bytes(size, "little")
    return bytes(buf)


def derive_delta(actual, anchor_off, orig, relocs):
    """用内存里的实际绝对地址反推重定位 delta。

    比读 PE 头更稳：某些构建/保护器会把头部 ImageBase 改成加载基址，
    而这里直接用"内存值 - 文件值"求差，不依赖头部。"""
    for roff, size in relocs:
        pos = anchor_off + roff
        if pos + size > len(actual) or roff + size > len(orig):
            continue
        mem_val = int.from_bytes(actual[pos:pos + size], "little")
        file_val = int.from_bytes(orig[roff:roff + size], "little")
        return mem_val - file_val
    return 0


def _anchor_geometry_error(anchor, anchor_off, orig, new):
    """R41：校验锚点几何关系。返回错误文本，None 表示正常。

    越界时 anchor[aoff + len(orig):] / anchor[aoff + len(new):] 会被切片静默截断，
    结果要么「真正要写的字节从未与原文比对」（版本不符时盲写指针），要么启用/还原
    两条路径的期望长度不一致。锚点定位与写入前都必须先过这一关。"""
    if anchor_off < 0:
        return "锚点内偏移为负数（anchor_off=%d）" % anchor_off
    if anchor_off + len(orig) > len(anchor):
        return ("锚点内偏移越界：anchor_off=%d + len(orig)=%d > len(anchor)=%d"
                % (anchor_off, len(orig), len(anchor)))
    if anchor_off + len(new) > len(anchor):
        return ("锚点内偏移越界：anchor_off=%d + len(new)=%d > len(anchor)=%d"
                % (anchor_off, len(new), len(anchor)))
    return None


def _rollback_patch(addr, pre, log_func, write_at, read_at):
    """把 patch 之前读到的字节写回并回读确认（R42：失败必须立刻回滚）。

    返回 True 表示已确认回到 patch 前状态。"""
    if not pre:
        log_func("  [回滚失败] 没有 patch 前的字节可用于回滚，进程可能处于半 patch 状态！", "err")
        return False
    if not write_at(addr, pre):
        log_func("  [回滚失败] 回写原字节失败，进程可能处于半 patch 状态！", "err")
        return False
    back = read_at(addr, len(pre))
    if back is None:
        log_func("  [回滚失败] 回滚后回读失败，无法确认进程状态！", "err")
        return False
    if back != pre:
        log_func("  [回滚失败] 回滚后字节仍不一致：期望 %s，实际 %s"
                 % (pre.hex(), back.hex()), "err")
        return False
    log_func("  [已回滚] 已写回 patch 前的 %d 字节，进程恢复原状态" % len(pre), "info")
    return True


def _mem_patch(pid, base, rva, anchor, anchor_off, orig, new, label, log_func,
               sanity=None, enable=True, relocs=None):
    """通用内存 patch（双向，游戏修改器式）。
    enable=True  应用：期望内存为 anchor（原始态），在 anchor_off 处写 new。
    enable=False 还原：期望内存为 patched（new 已写入），写回 patch 覆盖过的整段原字节
                  （new 比 orig 宽时要连尾巴一起写回）。
    幂等：已处于目标态时跳过。返回 True/False。"""
    aoff = anchor_off
    geo_err = _anchor_geometry_error(anchor, aoff, orig, new)
    if geo_err:
        log_func("  [失败] 写入点定义无效（%s）：%s" % (label, geo_err), "err")
        return False
    target = base + rva
    h, full, oerr = _open_for_patch(pid)
    if not h:
        log_func("  [失败] OpenProcess 失败 (error=0x%08X)，需管理员" % oerr, "err")
        return False
    if not full:
        log_func("  [提示] 未拿到 ALL_ACCESS，已用最小权限集打开（内存读写仍可工作）", "info")
    try:
        # 0. 读当前内存态（重定位站点需要多读 orig 区域来反推 delta）
        #    读取长度必须覆盖 anchor 与 patched 两个期望态，否则「还原」路径会因
        #    读得比期望值短而恒定报「读取长度不足」（⑧ 曾因此永远无法还原）。
        read_len = max(len(anchor), anchor_off + max(len(orig), len(new)))
        lead = read_process_memory(h, target, read_len)
        if lead is None:
            log_func("  [失败] ReadProcessMemory 失败 (error=0x%08X)" % _last_err(), "err")
            return False

        # 0.1 重定位感知：用内存中实际的绝对地址与文件值求差，再调整锚点/原字节/写入值
        if relocs:
            delta = derive_delta(lead, anchor_off, orig, relocs)
            if delta:
                log_func("  [提示] 重定位 delta=0x%X，锚点/写入值按实际地址调整"
                         % delta, "info")
            anchor = apply_relocs(anchor, relocs, delta, shift=anchor_off)
            orig = apply_relocs(orig, relocs, delta)
            new = apply_relocs(new, relocs, delta)

        # 1. 校验当前内存态（按重定位调整后的字节计算期望值）
        #    patched 用 anchor[aoff+len(new):] 作后缀，patched 长度恒等于 anchor 长度，
        #    启用/还原两条路径比较的窗口随之一致；若用 len(orig) 作后缀，在
        #    len(new) != len(orig) 时会算出错误期望（⑧ orig 4 字节 / new 5 字节）。
        patched = anchor[:aoff] + new + anchor[aoff + len(new):]
        expect = anchor if enable else patched
        # 还原要覆盖 patch 写过的整段（new 可能比 orig 宽），否则会留下 new 的尾巴
        write = new if enable else anchor[aoff:aoff + max(len(orig), len(new))]
        actual = lead[:len(expect)]
        if len(actual) != len(expect):
            log_func("  [失败] 读取长度不足（%d < %d）" % (len(actual), len(expect)), "err")
            return False

        if enable:
            if actual == patched:
                log_func("  [跳过] 已是启用状态，无需重复 patch", "info")
                return True
            if actual != anchor:
                log_func("  [失败] 锚点不匹配！", "err")
                log_func("    期望: %s" % anchor.hex(), "err")
                log_func("    实际: %s" % actual.hex(), "err")
                return False
            log_func("  [OK] 锚点匹配 (0x%08X)" % target, "done")
            # sanity：仅在应用时校验入口附近特征
            if sanity:
                win, pat = sanity
                sbuf = read_process_memory(h, target, win)
                if sbuf is not None:
                    if pat not in sbuf:
                        log_func("  [失败] sanity 校验失败（入口后 0x%X 内未见 %s）"
                                 % (win, pat.hex()), "err")
                        return False
                    log_func("  [OK] sanity 校验通过（附近含 %s）" % pat.hex(), "done")
        else:
            if actual == anchor:
                log_func("  [跳过] 已是原始状态，无需还原", "info")
                return True
            if actual != patched:
                log_func("  [失败] 未检测到已 patch 状态，无法还原", "err")
                log_func("    期望(已patch): %s" % patched.hex(), "err")
                log_func("    实际: %s" % actual.hex(), "err")
                return False
            log_func("  [OK] 检测到已 patch 状态 (0x%08X)" % target, "done")

        # 2. 定位 patch 位置（预计算的锚点内偏移）
        patch_addr = target + aoff

        # 3~5. VirtualProtectEx → WriteProcessMemory → 恢复页保护
        def _write_at(addr, data):
            """写目标进程内存（临时放开页保护，写完立即恢复）。返回是否成功。"""
            prot_old, perr = virtual_protect_ex(h, addr, len(data),
                                                _PAGE_EXECUTE_READWRITE)
            if prot_old is None:
                log_func("  [失败] VirtualProtectEx 失败 (error=0x%08X)"
                         % perr, "err")
                return False
            ok, werr = write_process_memory(h, addr, data)
            virtual_protect_ex(h, addr, len(data), prot_old)
            if not ok:
                log_func("  [失败] WriteProcessMemory 失败 (error=0x%08X)"
                         % werr, "err")
            return ok

        def _read_at(addr, size):
            """读目标进程内存。成功返回 bytes，失败返回 None。

            I/O 失败必须与「值不一致」分开报告：读失败时缓冲区可能是全 0，
            混成一条日志会让人误判成「内存值不对」。"""
            return read_process_memory(h, addr, size)

        if not _write_at(patch_addr, write):
            return False

        # 6. 回读验证：读失败与值不一致分开处理，两者都立即回滚
        pre = lead[aoff:aoff + len(write)]
        back = _read_at(patch_addr, len(write))
        if back is None:
            log_func("  [失败] 回读 ReadProcessMemory 失败 (error=0x%08X)，"
                     "无法确认写入结果" % _last_err(), "err")
            _rollback_patch(patch_addr, pre, log_func, _write_at, _read_at)
            return False
        if back != write:
            log_func("  [失败] 回读验证不一致！期望 %s，实际 %s"
                     % (write.hex(), back.hex()), "err")
            _rollback_patch(patch_addr, pre, log_func, _write_at, _read_at)
            return False

        src_hex = (orig.hex() if enable else patched.hex())
        log_func("  [OK] %s: %s → %s @ 0x%08X" % (label, src_hex, write.hex(), patch_addr), "done")
        return True
    finally:
        close_handle(h)


# ---------------- 公开入口：单条内存 patch 全流程 ----------------

_REQUIRED_SPEC_KEYS = ("num", "title", "proc", "module", "rva", "anchor",
                       "anchor_off", "orig", "new", "label")


def sites_of(spec):
    """返回一条内存 patch 的全部写入点。

    新规格可用 "sites" 描述多点（例如"状态型"限制需要同时改接受链与拒绝泵）；
    没有 sites 时按单点旧规格处理，保持向后兼容。"""
    raw = spec.get("sites")
    if raw:
        out = []
        for item in raw:
            for key in ("rva", "anchor", "orig", "new"):
                if key not in item:
                    raise ValueError("site 缺少字段 %s: %r" % (key, item))
            site = {"label": item.get("label", spec.get("label", "")),
                    "rva": int(item["rva"]),
                    "anchor": bytes(item["anchor"]),
                    "anchor_off": int(item.get("anchor_off", 0)),
                    "orig": bytes(item["orig"]),
                    "new": bytes(item["new"]),
                    "sanity": item.get("sanity"),
                    "relocs": [tuple(x) for x in
                               (item.get("relocs") or spec.get("relocs") or [])]}
            err = _anchor_geometry_error(site["anchor"], site["anchor_off"],
                                         site["orig"], site["new"])
            if err:
                raise ValueError("写入点「%s」定义无效：%s" % (site["label"], err))
            out.append(site)
        return out
    site = {"label": spec.get("label", ""),
            "rva": int(spec["rva"]),
            "anchor": bytes(spec["anchor"]),
            "anchor_off": int(spec["anchor_off"]),
            "orig": bytes(spec["orig"]),
            "new": bytes(spec["new"]),
            "sanity": spec.get("sanity"),
            "relocs": [tuple(x) for x in (spec.get("relocs") or [])]}
    err = _anchor_geometry_error(site["anchor"], site["anchor_off"],
                                 site["orig"], site["new"])
    if err:
        raise ValueError("补丁「%s」定义无效：%s" % (site["label"], err))
    return [site]


def mem_patch_full(spec, log_func, enable=True):
    """单条内存 patch 的完整流程：找进程 → 找模块基址 → 校验锚点并写入/还原。

    spec 直接来自 catalog/patch/tables.MEM_PATCHES；enable=True 应用补丁，
    enable=False 还原。返回 True 表示全部写入点成功；False 表示失败——日志里会
    区分「已全部回滚（进程保持原状态）」与「回滚失败（可能半 patch）」两种情况。
    GUI「启用/还原」与 CLI --mem/--mem-restore 共用此入口。"""
    log_func = log_func or (lambda *a, **kw: None)
    verb = "启用" if enable else "还原"

    if not isinstance(spec, dict):
        log_func("  [失败] patch 规格无效: %r" % (spec,), "err")
        return False
    missing = [k for k in _REQUIRED_SPEC_KEYS if k not in spec]
    if missing:
        log_func("  [失败] patch 规格缺少字段: %s" % ", ".join(missing), "err")
        return False
    for k in ("anchor", "orig", "new"):
        if not isinstance(spec[k], (bytes, bytearray)):
            log_func("  [失败] 字段 %s 不是字节串" % k, "err")
            return False

    log_func("===== %s %s · 内存 patch（%s） =====" % (spec["num"], spec["title"], verb), "head")
    log_func("目标: %s → %s @ RVA 0x%X"
             % (spec["proc"], spec["module"], spec["rva"]), "info")

    if sys.platform != "win32":
        log_func("  [失败] 内存 patch 仅支持 Windows（当前平台: %s）" % sys.platform, "err")
        log_func("===== 完成 =====", "head")
        return False

    try:
        sites = sites_of(spec)
    except Exception as exc:
        log_func("  [失败] 写入点定义无效: %s" % exc, "err")
        log_func("===== 完成 =====", "head")
        return False
    if len(sites) > 1:
        log_func("  写入点 %d 处：%s" % (len(sites),
                                        ", ".join("0x%X %s" % (s["rva"], s["label"])
                                                  for s in sites)), "info")

    try:
        pids = _find_pids_by_name(spec["proc"])
    except Exception as exc:
        log_func("  [失败] 进程枚举失败: %s" % exc, "err")
        log_func("===== 完成 =====", "head")
        return False
    if not pids:
        log_func("  [失败] 未找到 %s 进程（%s）"
                 % (spec["proc"], spec.get("miss", "是否已启动？")), "err")
        log_func("===== 完成 =====", "head")
        return False
    log_func("  PID: %s%s" % (", ".join(str(p) for p in pids),
                             "（多实例，逐个处理）" if len(pids) > 1 else ""), "info")

    all_ok = True
    for pid in pids:
        try:
            base = _get_module_base(pid, spec["module"], log_func)
        except Exception as exc:
            log_func("  [失败] 模块枚举失败: %s" % exc, "err")
            all_ok = False
            continue
        if base is None:
            log_func("  [失败] 未找到模块 %s（是否已加载？）" % spec["module"], "err")
            all_ok = False
            continue
        log_func("  模块基址: 0x%08X%s" % (base,
                                          "（PID %d）" % pid if len(pids) > 1 else ""), "info")

        applied = []          # 本 PID 内已成功写入的站点，任一失败即逆序回滚
        for idx, site in enumerate(sites):
            label = site["label"]
            if len(sites) > 1:
                label = "[%d/%d] %s" % (idx + 1, len(sites), label)
            try:
                ok = _mem_patch(pid, base, site["rva"], site["anchor"],
                                site["anchor_off"], site["orig"], site["new"],
                                label, log_func, site.get("sanity"), enable=enable,
                                relocs=site.get("relocs"))
            except Exception as exc:
                log_func("  [失败] 写入过程异常(%s): %s: %s"
                         % (label, type(exc).__name__, exc), "err")
                ok = False
            if ok:
                applied.append((site, label))
                continue
            # ⑦/⑨ 这类状态型限制必须成对修改：任一站点失败就回滚已生效的站点，
            # 否则进程停在「半 patch」状态，比完全没改更难排查。
            all_ok = False
            if applied:
                log_func("  [回滚] 写入点 %s 失败，正在逆序回滚本进程已生效的 %d 个写入点…"
                         % (label, len(applied)), "err")
                bad = []
                for back_site, back_label in reversed(applied):
                    try:
                        rok = _mem_patch(pid, base, back_site["rva"],
                                         back_site["anchor"], back_site["anchor_off"],
                                         back_site["orig"], back_site["new"],
                                         "回滚·" + back_label, log_func,
                                         back_site.get("sanity"),
                                         enable=not enable,
                                         relocs=back_site.get("relocs"))
                    except Exception as exc:
                        log_func("  [回滚失败] %s 异常: %s: %s"
                                 % (back_label, type(exc).__name__, exc), "err")
                        rok = False
                    if not rok:
                        bad.append(back_label)
                if bad:
                    log_func("  [回滚失败] %s 未能回滚：进程可能处于「半 patch」状态，"
                             "请重启该进程后重试！" % "、".join(bad), "err")
                else:
                    log_func("  [OK] 已回滚全部 %d 个写入点，本进程保持原始状态"
                             % len(applied), "done")
            else:
                log_func("  [回滚] 本进程尚无已生效的写入点，无需回滚", "info")
            break

    if all_ok:
        if enable:
            log_func("  效果: %s" % spec.get("effect", "-"), "info")
            log_func("  注意: %s" % spec.get("note", "-"), "info")
        else:
            log_func("  已还原为原始状态（取消启用）。", "info")
    else:
        log_func("  [失败] 本次未全部生效；已生效的写入点已按上方日志回滚。", "err")
    log_func("===== 完成 =====", "head")
    return all_ok


def mem_patch_all(specs, log_func, enable=True):
    """批量执行内存 patch，返回 [(num, ok), ...]；单条失败不影响后续。"""
    rows = []
    for spec in specs:
        try:
            ok = mem_patch_full(spec, log_func, enable=enable)
        except Exception as exc:
            if log_func:
                log_func("  [失败] %s: %s" % (spec.get("num", "?"), exc), "err")
            ok = False
        rows.append((spec.get("num", "?"), ok))
    return rows
