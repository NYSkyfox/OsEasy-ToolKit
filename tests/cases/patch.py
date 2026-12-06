# -*- coding: utf-8 -*-
"""补丁与内存改写：补丁站点、RVA 锚点、重定位、备份还原、shellcode 与广播表。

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





def _tables():
    from oseasy_toolkit.features.patch import tables
    return tables




def _patch_copy(names):
    """把样本里指定的文件复制到临时目录，供应用/还原测试使用。"""
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp()
    for name in names:
        src = os.path.join(SAMPLE, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(tmp, name))
    return tmp




def test_patch_tables():
    from oseasy_toolkit.features.patch import tables, verify
    assert len(tables.MEM_PATCHES) >= 9
    assert len(tables.EXTRA_TARGETS) >= 10
    if not os.path.isdir(SAMPLE):
        print("  (samples 缺失，跳过真实样本校验)")
        return
    rep = verify.report(SAMPLE)
    for row in rep["solutions"]:
        assert row["state"] != "文件缺失", row
        assert row.get("md5_match") is not False, row
    assert rep["mmpc"]["md5_match"] is True
    for row in rep["extra"]:
        assert row["state"] != "文件缺失", row




def test_procwatch_plan():
    """自动 Patch 状态机：进程退出/取消勾选/自动保持 三种意图的边界。"""
    from oseasy_toolkit.features.patch import procwatch

    procs_map = {"mmpc": "MMPC.exe", "stupwd": "Student.exe"}
    run = {"mmpc.exe": [7]}

    def lanes(intents, auto, applied, seen, procs):
        return procwatch.plan_tick(intents, auto, applied, seen, procs, procs_map)

    # 进程没跑、也勾了：什么都不做（等它启动）
    assert lanes({"mmpc"}, set(), set(), set(), {}) == ([], [], [], [])
    # 进程在跑、勾了未打：现在打
    assert lanes({"mmpc"}, set(), set(), set(), run)[0] == ["mmpc"]
    # 进程跑过又退出、没勾自动：丢已应用标记 + 撤销勾选
    apply_, restore, gone, drop = lanes({"mmpc"}, set(), {"mmpc"}, {"mmpc"}, {})
    assert (apply_, restore) == ([], [])
    assert gone == ["mmpc"] and drop == ["mmpc"], (gone, drop)
    # 勾了自动：退出只丢标记，勾选保留（下次启动仍会自动打）
    apply_, restore, gone, drop = lanes({"mmpc"}, {"mmpc"}, {"mmpc"}, {"mmpc"}, {})
    assert gone == ["mmpc"] and drop == [], (gone, drop)
    assert lanes({"mmpc"}, {"mmpc"}, set(), {"mmpc"}, run)[0] == ["mmpc"]
    # 取消勾选：还原
    assert lanes(set(), set(), {"mmpc"}, {"mmpc"}, run)[1] == ["mmpc"]
    # 进程状态：空快照给"未知"，不是"未运行"
    assert procwatch.status_of("MMPC.exe", {})[0] == procwatch.UNKNOWN
    assert procwatch.status_of("MMPC.exe", {"mmpc.exe": [1]}) == (procwatch.RUNNING, [1])
    # 模块 -> 进程反查（.dll 没有独立进程）
    assert procwatch.procs_for_names(["MainLogic.dll", "Teacher.exe", "example.xls"]) == ["Teacher.exe"]
    # 编号 -> 进程映射覆盖全部内存补丁
    assert set(procwatch.procs_by_num()) == set(s["num"] for s in _tables().MEM_PATCHES)




def test_broadcast_table():
    from oseasy_toolkit.features.patch import broadcast
    path = os.path.join(SAMPLE, "MultiClient.exe")
    if not os.path.isfile(path):
        print("  (MultiClient.exe 缺失，跳过)")
        return
    data = bytearray(open(path, "rb").read())
    for scheme in ("B", "C", "E"):
        errs = broadcast.verify_points(data, broadcast.SCHEMES[scheme])
        assert not errs, (scheme, errs)
    copy = bytearray(data)
    broadcast.apply_points(copy, broadcast.SCHEMES["E"])
    errs = broadcast.verify_points(copy, broadcast.SCHEMES["E"])
    assert not errs






def test_ffmpeg_sdl_patch():
    """ffmpeg 整窗刷补丁：站点校验/写入/幂等/回滚，以及坏字节必须被拦。"""
    from oseasy_toolkit.features.patch import ffmpeg_sdl as F

    assert len(F.POINTS) == 4, F.POINTS
    for name, off, orig, new in F.POINTS:
        assert len(orig) == len(new) == 4, (name, len(orig), len(new))
        assert orig != new, name

    # 合成一份只够放下站点的缓冲区（真样本 35 MB，测试不该依赖它）
    buf = bytearray(0x30000)
    for name, off, orig, new in F.POINTS:
        buf[off:off + len(orig)] = orig
    assert F.patch_state(buf) == "clean"
    assert F.verify_points(buf) == []

    # 写入：四处全改，再校验时既通过、又是幂等的
    applied = F.apply_points(buf)
    assert len(applied) == 4, applied
    assert F.patch_state(buf) == "patched"
    assert F.verify_points(buf) == []
    assert F.apply_points(buf) == [], "重复应用不应再改动"
    for name, off, orig, new in F.POINTS:
        assert bytes(buf[off:off + 4]) == F.NEW_BYTES, name

    # 回滚报告：打过 → PATCHED；原始 → ORIG
    clean = bytearray(0x30000)
    for name, off, orig, new in F.POINTS:
        clean[off:off + len(orig)] = orig
    rows = F.revert_report(F.POINTS, buf, clean)
    assert [s for _n, s in rows] == ["PATCHED"] * 4, rows
    rows = F.revert_report(F.POINTS, clean, clean)
    assert [s for _n, s in rows] == ["ORIG"] * 4, rows

    # 坏字节：既不打（verify 报错），也不静默算成已打
    bad = bytearray(buf)
    bad[F.POINTS[0][1]] = 0x99
    errs = F.verify_points(bad)
    assert errs and "字节不匹配" in errs[0], errs
    assert F.patch_state(bad) in ("unknown", "mixed"), F.patch_state(bad)

    # 越界：文件太短时必须给中文原因，而不是抛 IndexError
    tiny = bytearray(16)
    assert F.verify_points(tiny), "越界必须报错"

    # 原地打补丁：先留 .bak、再原子写回；可还原；认不出的字节必须拒绝
    import tempfile
    _d = tempfile.mkdtemp()
    _p = os.path.join(_d, "ffmpeg.exe")
    open(_p, "wb").write(bytes(clean))
    assert F.probe_state(_p) == "clean"
    ok, msg = F.patch_file(_p)
    assert ok and "4 处" in msg, msg
    assert F.probe_state(_p) == "patched"
    assert os.path.exists(_p + F.BAK_SUFFIX), "原地打补丁必须先留 .bak"
    ok, msg = F.patch_file(_p)
    assert ok and "无需改动" in msg, msg
    ok, msg = F.restore_bak(_p)
    assert ok, msg
    assert F.probe_state(_p) == "clean", F.probe_state(_p)
    _junk = bytearray(clean)
    _junk[F.POINTS[0][1]] = 0x99
    open(_p, "wb").write(bytes(_junk))
    ok, msg = F.patch_file(_p)
    assert not ok and "不认识" in msg, msg

    # 样本在场时用真 exe 复核一遍身份与站点（不在就跳过）
    path = os.path.join(SAMPLE, "ffmpeg.exe")
    if not os.path.isfile(path):
        print("  (ffmpeg.exe 缺失，跳过真样本复核)")
        return
    data = bytearray(open(path, "rb").read())
    assert len(data) == F.EXPECT_SIZE, len(data)
    assert F.verify_points(data) == [], "真样本的站点字节对不上"
    ok, digest, size = F.check_identity(path)
    assert ok and digest == F.EXPECT_SHA256 and size == F.EXPECT_SIZE, (digest, size)
def test_patch_report_cache():
    """verify 报告缓存：重复调用命中缓存，文件变化后自动重算。"""
    from oseasy_toolkit.features.patch import engine, tables, verify

    verify.invalidate()
    hits0 = verify.STATS["hits"]
    rep1 = verify.report(SAMPLE)
    rep2 = verify.report(SAMPLE)
    assert verify.STATS["hits"] > hits0, verify.STATS
    # 命中缓存时返回深拷贝：调用方改写返回值不得污染缓存（R63）
    assert rep1 == rep2 and rep1 is not rep2
    stat = verify.summary(rep1)
    assert len(rep1["solutions"]) == len(tables.SOLUTIONS)
    assert len(rep1["extra"]) == len(tables.EXTRA_TARGETS)
    assert len(rep1["mem"]) == len(tables.MEM_PATCHES)
    assert stat["total"] == len(tables.SOLUTIONS) + len(tables.EXTRA_TARGETS) + 1, stat
    assert rep1["solutions"][0]["desc"], "数据表说明未进入报告"
    assert "files" in rep1["solutions"][0]

    tmp = _patch_copy(["MainLogic.dll"])
    sol = next(s for s in tables.SOLUTIONS if s["key"] == "max_connect")
    rep = verify.report(tmp)
    row = [r for r in rep["solutions"] if r["key"] == "max_connect"][0]
    assert row["state"] == "未修改", row["state"]
    ok, msg = engine.apply_solution(tmp, sol)
    assert ok, msg
    rep_after = verify.report(tmp)
    row2 = [r for r in rep_after["solutions"] if r["key"] == "max_connect"][0]
    assert row2["state"].startswith("已修改"), row2["state"]
    assert row2["backup"] is True
    verify.invalidate(tmp)
    rep3 = verify.report(tmp)
    assert rep3 is not rep_after




def test_patch_backup_and_restore():
    """备份列举、从备份还原、回滚接口。"""
    from oseasy_toolkit.features.patch import engine, tables, verify

    tmp = _patch_copy(["MainLogic.dll"])
    sol = next(s for s in tables.SOLUTIONS if s["key"] == "max_connect")
    ok, msg = engine.apply_solution(tmp, sol)
    assert ok, msg
    baks = verify.backup_files(tmp)
    assert len(baks) == 1 and baks[0]["name"] == "MainLogic.dll.bak", baks
    assert baks[0]["original_exists"] is True
    ok, msg = engine.restore_solution(tmp, sol)
    assert ok, msg
    rep = verify.report(tmp)
    row = [r for r in rep["solutions"] if r["key"] == "max_connect"][0]
    assert row["state"] == "未修改", row["state"]
    bak = os.path.join(tmp, "MainLogic.dll.bak")
    target = os.path.join(tmp, "MainLogic.dll")
    ok, msg = verify.restore_backup(bak, target)
    assert ok, msg
    assert os.path.isfile(bak), "回滚不应删除备份"
    ok, msg = verify.restore_backup(os.path.join(tmp, "nope.bak"), target)
    assert not ok and "不存在" in msg




def test_patch_cli_presets():
    """CLI 对等：--apply-safe --dry-run / --apply / --backups / --export / --rollback-all。"""
    import subprocess as _sp
    from oseasy_toolkit.features.patch import tables, verify

    tmp = _patch_copy(["MainLogic.dll", "Student.exe"])
    base = [sys.executable, "-m", "oseasy_toolkit", "patch", "--dir", tmp]

    def run(*args):
        return _sp.run(base + list(args), cwd=ROOT, capture_output=True, text=True)

    r = run("--apply-safe", "--dry-run")
    assert r.returncode == 0, r.stderr
    assert "[dry]" in r.stdout, r.stdout
    assert "max_connect" in r.stdout
    assert not os.path.isfile(os.path.join(tmp, "MainLogic.dll.bak")), "dry-run 不应写文件"

    r = run("--apply", "max_connect")
    assert r.returncode == 0, r.stderr
    assert "OK" in r.stdout, r.stdout
    assert os.path.isfile(os.path.join(tmp, "MainLogic.dll.bak"))

    r = run("--backups")
    assert r.returncode == 0, r.stderr
    assert "MainLogic.dll.bak" in r.stdout, r.stdout

    r = run("--export", "-")
    assert r.returncode == 0, r.stderr
    assert "\"summary\"" in r.stdout and "\"solutions\"" in r.stdout

    r = run("--rollback-all")
    assert r.returncode == 0, r.stderr
    rep = verify.report(tmp)
    row = [x for x in rep["solutions"] if x["key"] == "max_connect"][0]
    assert row["state"] == "未修改", row["state"]




def test_patch_multi_site():
    """多写入点：⑦/⑨ 各两个站点，锚点在样本中唯一，报告与接口一致。"""
    from oseasy_toolkit.features.patch import memory, tables, verify

    expect = {
        "maxconnect": [(0x9F520, "0f8da6000000", "909090909090"),
                       (0x9E22B, "7560", "eb74")],
        "noshutdown": [(0xA9660, "558bec", "31c0c3"),
                       (0xA9784, "e847ddffff", "9090909090")],
    }
    sample_files = {"maxconnect": "MainLogic.dll", "noshutdown": "Student.exe"}
    for key, want in expect.items():
        spec = next(m for m in tables.MEM_PATCHES if m["key"] == key)
        sites = memory.sites_of(spec)
        assert len(sites) == len(want), (key, len(sites))
        data = open(os.path.join(SAMPLE, sample_files[key]), "rb").read()
        for site, (rva, orig, new) in zip(sites, want):
            assert site["rva"] == rva, (key, hex(site["rva"]))
            assert site["orig"].hex() == orig, (key, site["orig"].hex())
            assert site["new"].hex() == new, (key, site["new"].hex())
            assert data.count(site["anchor"]) == 1, (key, hex(rva), data.count(site["anchor"]))
            # 锚点偏移处应正好是 orig
            anchor_at = data.find(site["anchor"])
            off = site["anchor_off"]
            assert data[anchor_at + off:anchor_at + off + len(site["orig"])].hex() == orig

    # 单点旧规格仍然只有 1 个站点
    mmpc = next(m for m in tables.MEM_PATCHES if m["key"] == "mmpc")
    assert len(memory.sites_of(mmpc)) == 1

    # 报告里每个内存补丁都带 site_count
    rep = verify.report(SAMPLE)
    rows = dict((m["key"], m) for m in rep["mem"])
    assert rows["maxconnect"]["site_count"] == 2
    assert rows["noshutdown"]["site_count"] == 2
    assert rows["mmpc"]["site_count"] == 1
    for row in rep["mem"]:
        assert len(row["sites"]) == row["site_count"]

    # 文件 patch：⑨ 追加了 shutdown.exe 调用点
    tgt = next(t for t in tables.EXTRA_TARGETS if t["key"] == "noshutdown")
    points = tgt["files"][0]["points"]
    assert len(points) == 2, [p["label"] for p in points]
    second = [p for p in points if p["label"].startswith("shutdown.exe")][0]
    assert second["anchor"].hex() == "68c87c5800e847ddffff"
    assert second["orig"].hex() == "e847ddffff"
    assert second["new"].hex() == "9090909090"
    assert open(os.path.join(SAMPLE, "Student.exe"), "rb").read().count(second["anchor"]) == 1




def test_pe_image_base():
    """PE32 的 ImageBase 在可选头 +28（PE32+ 才在 +24）：算错会让 VA→偏移全错。"""
    import struct

    from oseasy_toolkit.features.patch import pe

    for name in ("MMPC.exe", "MultiClient.exe", "Student.exe"):
        path = os.path.join(SAMPLE, name)
        data = open(path, "rb").read()
        magic = struct.unpack_from("<H", data,
                                   struct.unpack_from("<I", data, 0x3C)[0] + 24)[0]
        assert magic == 0x10B, "%s 不是 PE32 样本" % name
        assert pe.image_base(data) == 0x400000, (name, hex(pe.image_base(data)))
    # VA 映射回归：已知命令字面量的 VA → 文件偏移
    mmpc = open(os.path.join(SAMPLE, "MMPC.exe"), "rb").read()
    assert pe.pe_va_to_offset(mmpc, 0x46B79C) == 0x6AB9C
    assert mmpc[0x6AB9C:0x6ABA0] == b"vdi\x00"




def test_dongle_patch_sites():
    """加密狗补丁：回调指针与自杀点的锚点、字节、桩地址。"""
    from oseasy_toolkit.features.patch import memory, tables, verify

    teacher = open(os.path.join(SAMPLE, "Teacher.exe"), "rb").read()

    # 文件补丁表里应包含两个新方案
    by_key = dict((s["key"], s) for s in tables.SOLUTIONS)
    assert "dog_callback_stub" in by_key, sorted(by_key)
    assert "dog_no_selfkill" in by_key, sorted(by_key)

    cb = by_key["dog_callback_stub"]
    assert cb["target"] == "Teacher.exe"
    assert teacher.count(cb["anchor"]) == 1, "回调锚点不唯一"
    at = teacher.find(cb["anchor"])
    off = cb["anchor_off"]
    assert teacher[at + off:at + off + len(cb["orig"])] == cb["orig"]
    # 新指针应指向文件里已有的 xor eax,eax; ret 桩
    import struct as _st
    new_ptr = _st.unpack("<I", cb["new"])[0]
    e = _st.unpack_from("<I", teacher, 0x3C)[0]
    nsec = _st.unpack_from("<H", teacher, e + 6)[0]
    optsz = _st.unpack_from("<H", teacher, e + 20)[0]
    base = 0x400000
    secs = []
    for i in range(nsec):
        o = e + 24 + optsz + i * 40
        vsize, va, rawsize, rawptr = _st.unpack_from("<IIII", teacher, o + 8)
        secs.append((va, vsize, rawptr, rawsize))
    rva = new_ptr - base
    stub_off = None
    for va, vsize, rawptr, rawsize in secs:
        if va <= rva < va + max(vsize, rawsize):
            stub_off = rawptr + (rva - va)
            break
    assert stub_off is not None, "桩地址未映射"
    assert teacher[stub_off:stub_off + 3] == b"\x33\xc0\xc3", teacher[stub_off:stub_off + 3].hex()

    sk = by_key["dog_no_selfkill"]
    assert teacher.count(sk["anchor"]) == 1, "自杀点锚点不唯一"
    at2 = teacher.find(sk["anchor"])
    assert teacher[at2 + sk["anchor_off"]:at2 + sk["anchor_off"] + len(sk["orig"])] == sk["orig"]

    # 内存补丁：⑱/⑲ 的 rva 与 orig 必须与文件偏移一致
    mem = dict((m["key"], m) for m in tables.MEM_PATCHES)
    for key, want_rva in (("dog_callback_stub", 0x18437B), ("dog_no_selfkill", 0x15AB4C)):
        spec = mem[key]
        sites = memory.sites_of(spec)
        assert len(sites) == 1, (key, len(sites))
        site = sites[0]
        assert site["rva"] == want_rva, (key, hex(site["rva"]))
        assert teacher.count(site["anchor"]) == 1, (key, "内存锚点不唯一")
        at3 = teacher.find(site["anchor"])
        o3 = site["anchor_off"]
        assert teacher[at3 + o3:at3 + o3 + len(site["orig"])] == site["orig"]

    # ⑮ 消除狗弹窗：内存方案必须和文件方案指向同一个函数头
    nodog = by_key["nodog_dialog"]
    memnodog = mem["nodog_dialog_mem"]
    file_at = teacher.find(nodog["anchor"])
    assert file_at >= 0, "文件方案的狗弹窗锚点找不到"
    assert teacher.count(nodog["anchor"]) == 1, "狗弹窗锚点在样本里不唯一"

    def off2rva(off):
        for va, vsize, rawptr, rawsize in secs:
            if rawptr <= off < rawptr + rawsize:
                return va + (off - rawptr)
        return None

    msite = memory.sites_of(memnodog)[0]
    assert msite["rva"] == off2rva(file_at), (hex(msite["rva"]), hex(off2rva(file_at) or 0))
    # 内存锚点必须避开 SEH 立即数（imm32 会被重定位改写），只取到 push 操作码
    assert msite["anchor"] == b"\x55\x8b\xec\x6a\xff\x68", msite["anchor"].hex()
    assert teacher[file_at:file_at + len(msite["anchor"])] == msite["anchor"]
    assert msite["orig"] == nodog["orig"] and msite["new"] == nodog["new"], \
        (msite["orig"], nodog["orig"], msite["new"], nodog["new"])

    rep = verify.report(SAMPLE)
    assert len(rep["mem"]) == len(tables.MEM_PATCHES)




def test_mem_site_rva_matches_anchor():
    """所有内存补丁站点：样本里 rva 处必须正好是 anchor，rva+anchor_off 处必须是 orig。

    这条测试专门防"锚点起点写成了锚点内部的地址"这类错误（曾导致 ⑨ 第 2 点锚点不匹配）。"""
    import struct
    from oseasy_toolkit.features.patch import memory, tables

    def sections(data):
        e = struct.unpack_from("<I", data, 0x3C)[0]
        n = struct.unpack_from("<H", data, e + 6)[0]
        osz = struct.unpack_from("<H", data, e + 20)[0]
        out = []
        for i in range(n):
            o = e + 24 + osz + i * 40
            vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
            out.append((va, vsize, rawptr, rawsize))
        return out

    def r2o(secs, rva):
        for va, vsize, rawptr, rawsize in secs:
            if va <= rva < va + max(vsize, rawsize):
                return rawptr + (rva - va)
        return None

    checked = 0
    for spec in tables.MEM_PATCHES:
        path = os.path.join(SAMPLE, spec["module"])
        if not os.path.isfile(path):
            continue
        data = open(path, "rb").read()
        secs = sections(data)
        for site in memory.sites_of(spec):
            off = r2o(secs, site["rva"])
            assert off is not None, (spec["key"], hex(site["rva"]), "rva 未映射")
            got = data[off:off + len(site["anchor"])]
            assert got == site["anchor"], (
                "%s site@0x%X: 该地址不是锚点起点，期望 %s 实际 %s"
                % (spec["key"], site["rva"], site["anchor"].hex(), got.hex()))
            o2 = off + site["anchor_off"]
            got2 = data[o2:o2 + len(site["orig"])]
            assert got2 == site["orig"], (
                "%s site@0x%X: anchor_off 处不是 orig，期望 %s 实际 %s"
                % (spec["key"], site["rva"], site["orig"].hex(), got2.hex()))
            checked += 1
    assert checked >= 10, checked




def test_relocation_aware_patch():
    """含绝对地址的写入点：按 delta 调整后必须与真实进程观察值一致。"""
    from oseasy_toolkit.features.patch import memory, tables

    # CI 实测：Teacher.exe 在 base=0xCA0000 加载时 imm 0x0055A900 -> 0x00DFA900
    delta = 0x8A0000
    orig = bytes.fromhex("00a95500")
    got = memory.apply_relocs(orig, [(0, 4)], delta)
    assert got == bytes.fromhex("00a9df00"), got.hex()
    # 新指针 0x005CDA40 同样需要加 delta
    new = memory.apply_relocs(bytes.fromhex("40da5c00"), [(0, 4)], delta)
    expect = (0x005CDA40 + delta).to_bytes(4, "little")
    assert new == expect, new.hex()
    # delta=0（未重定位）时原样返回
    assert memory.apply_relocs(orig, [(0, 4)], 0) == orig
    # shift：relocs 以 orig 为坐标时，anchor 内的同字段要减 shift
    anchor = bytes.fromhex("c785e4f7ffff00a95500")
    adj = memory.apply_relocs(anchor, [(0, 4)], delta, shift=6)
    assert adj == bytes.fromhex("c785e4f7ffff00a9df00"), adj.hex()

    # 反推 delta：内存值 - 文件值
    actual = bytes.fromhex("c785e4f7ffff00a9c700")
    assert memory.derive_delta(actual, 6, orig, [(0, 4)]) == 0x720000, "derive_delta"
    assert memory.derive_delta(orig, 0, orig, [(0, 4)]) == 0

    # 规格里必须标记该重定位字段
    spec = next(m for m in tables.MEM_PATCHES if m["key"] == "dog_callback_stub")
    site = memory.sites_of(spec)[0]
    assert site["relocs"] == [(0, 4)], site["relocs"]
    # 其它站点不应被误标
    assert not memory.sites_of(next(m for m in tables.MEM_PATCHES
                                    if m["key"] == "noshutdown"))[0]["relocs"]




def test_shellcode_payload():
    """R1/R2/R3：假截图 payload 可验证的字节性质。

    真实效果仍需 Windows 虚拟机验证（见 R71 记录），因此这里只守"已修的错不再回来"。
    """
    from oseasy_toolkit.features.patch import shellcode as SC

    blob = SC.build_fake_screen_shellcode("C:/x.bmp", 0x160)
    assert b"\x5d\xc9\xc3" not in blob, "epilogue 又出现 pop ebp;leave;ret（栈会错位）"
    assert b"\xc9\xc3" in blob, "epilogue 应保留 leave;ret"
    assert b"\xf3\xab" not in blob, "fail_black 仍用 rep stosd（会写 4 倍字节越界）"
    assert b"\xf3\xaa" in blob, "fail_black 应改成 rep stosb"

    # 未通过真机验证时默认拒绝写入（避免把未验证的代码注入学生端）
    logs = []
    tgt = {"name": "假截图", "files": [{"name": "StudentLogic.dll", "points": [{}]}]}
    ok = SC.apply_fake_screen("/nonexistent-dir", tgt, "x.bmp",
                              lambda text, tag="info": logs.append(text))
    assert ok is False, logs
    assert any("已禁用" in line for line in logs), logs
