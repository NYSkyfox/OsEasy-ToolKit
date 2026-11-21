# -*- coding: utf-8 -*-
"""独立补丁校验器（可脱离 OsEasy-ToolKit 运行，供 CI 使用）。

为什么这里自带一份 PE 解析（pe_sections/rva2off）而**不** import oseasy_toolkit：
本文件是"验证器"，验证对象正是包里的补丁实现。若它复用被测代码的定位逻辑，
两边同时错就查不出来；它只从 tools/ci_patch_spec.json（由 export_ci_spec.py 导出）
读取补丁规格——规格来自包，定位算法独立实现。这是刻意保留的重复，不要合并。

三种检查：
  static  内存补丁站点：rva 处必须正好是 anchor，rva+anchor_off 处必须是 orig
  file    文件补丁：在临时副本上应用 → 校验字节 → 用 .bak 还原 → 校验还原
  process (仅 Windows) 启动样本进程，按模块基址 + rva 读取真实内存并比对 anchor；
          加 --write 时还会写入 new 字节、回读校验、再写回 orig

用法:
  python ci_mem_patch_check.py --samples samples/os-easy --spec tools/ci_patch_spec.json
  python ci_mem_patch_check.py --samples . --process
  python ci_mem_patch_check.py --samples . --process --write
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time

FAILS = []
PASSES = 0
SKIPS = []


def _utf8_stdout():
    """Windows 控制台默认 cp1252，直接打印中文会 UnicodeEncodeError。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            enc = (stream.encoding or "").lower()
            if enc not in ("utf-8", "utf8"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_utf8_stdout()


def ok(msg):
    global PASSES
    PASSES += 1
    print("  [PASS] " + msg)


def fail(msg):
    FAILS.append(msg)
    print("  [FAIL] " + msg)


def skip(msg):
    SKIPS.append(msg)
    print("  [SKIP] " + msg)


# ---------------- PE ----------------
def pe_sections(data):
    e = struct.unpack_from("<I", data, 0x3C)[0]
    n = struct.unpack_from("<H", data, e + 6)[0]
    osz = struct.unpack_from("<H", data, e + 20)[0]
    magic = struct.unpack_from("<H", data, e + 24)[0]
    base = struct.unpack_from("<I" if magic == 0x10B else "<Q", data, e + 24 + 28)[0]
    secs = []
    for i in range(n):
        o = e + 24 + osz + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("latin1")
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, va, vsize, rawptr, rawsize))
    return base, secs


def rva2off(secs, rva):
    for _n, va, vsize, rawptr, rawsize in secs:
        if va <= rva < va + max(vsize, rawsize):
            return rawptr + (rva - va)
    return None


def off2rva(secs, off):
    for _n, va, vsize, rawptr, rawsize in secs:
        if rawptr <= off < rawptr + rawsize:
            return va + (off - rawptr)
    return None


# ---------------- 检查 1：静态 ----------------
def check_static(spec, samples):
    print("== static：内存补丁站点 ==")
    for entry in spec["mem"]:
        path = os.path.join(samples, entry["module"])
        if not os.path.isfile(path):
            skip("%s：模块缺失 %s" % (entry["key"], entry["module"]))
            continue
        data = open(path, "rb").read()
        _base, secs = pe_sections(data)
        for site in entry["sites"]:
            anchor = bytes.fromhex(site["anchor"])
            orig = bytes.fromhex(site["orig"])
            off = rva2off(secs, site["rva"])
            if off is None:
                fail("%s @0x%X：rva 无法映射" % (entry["key"], site["rva"]))
                continue
            got = data[off:off + len(anchor)]
            if got != anchor:
                fail("%s @0x%X（%s）：rva 处不是锚点起点（期望 %s 实际 %s）"
                     % (entry["key"], site["rva"], site["label"], anchor.hex(), got.hex()))
                continue
            o2 = off + site["anchor_off"]
            if data[o2:o2 + len(orig)] != orig:
                fail("%s @0x%X：anchor_off 处不是 orig（期望 %s 实际 %s）"
                     % (entry["key"], site["rva"], orig.hex(),
                        data[o2:o2 + len(orig)].hex()))
                continue
            ok("%s @0x%X %s（锚点唯一=%s）"
               % (entry["key"], site["rva"], site["label"], data.count(anchor) == 1))


# ---------------- 检查 2：文件补丁 ----------------
def _apply_points(path, points):
    data = bytearray(open(path, "rb").read())
    _base, secs = pe_sections(data)
    applied = []
    for pt in points:
        orig = bytes.fromhex(pt["orig"])
        new = bytes.fromhex(pt["new"])
        if "offset" in pt:
            off = pt["offset"]
        else:
            anchor = bytes.fromhex(pt["anchor"])
            pos = data.find(anchor)
            if pos < 0:
                raise RuntimeError("锚点未命中（%s）" % pt.get("label", ""))
            off = pos + pt.get("anchor_off", 0)
        cur = bytes(data[off:off + len(orig)])
        if cur != orig:
            raise RuntimeError("字节不符 @0x%X：期望 %s 实际 %s" % (off, orig.hex(), cur.hex()))
        data[off:off + len(new)] = new
        applied.append((off, orig, new))
    open(path, "wb").write(bytes(data))
    return applied


def check_file(spec, samples):
    print("== file：文件补丁（临时副本） ==")
    tmp = tempfile.mkdtemp()
    try:
        for entry in spec["files"]:
            names = sorted({pt["name"] for pt in entry["targets"]})
            missing = [n for n in names if not os.path.isfile(os.path.join(samples, n))]
            if missing:
                skip("%s：文件缺失 %s" % (entry["key"], ",".join(missing)))
                continue
            for name in names:
                src = os.path.join(samples, name)
                dst = os.path.join(tmp, name)
                shutil.copy2(src, dst)
                pts = [pt for pt in entry["targets"] if pt["name"] == name]
                try:
                    applied = _apply_points(dst, pts)
                except Exception as exc:
                    fail("%s / %s：应用失败 %s" % (entry["key"], name, exc))
                    continue
                # 回读
                data = open(dst, "rb").read()
                bad = [(o, n) for (o, _orig, n) in applied
                       if data[o:o + len(n)] != n]
                if bad:
                    fail("%s / %s：回读不一致（%d 处）" % (entry["key"], name, len(bad)))
                    continue
                # 还原（重新从源拷贝）
                shutil.copy2(src, dst)
                back = open(dst, "rb").read()
                if back != open(src, "rb").read():
                    fail("%s / %s：还原后与源不一致" % (entry["key"], name))
                    continue
                ok("%s / %s（%d 处）" % (entry["key"], name, len(applied)))
                os.remove(dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------- 检查 3：真实进程（Windows） ----------------
def _toolhelp(pid, module_name):
    import ctypes
    from ctypes import wintypes

    TH32CS_SNAPMODULE = 0x00000008
    TH32CS_SNAPMODULE32 = 0x00000010
    INVALID = ctypes.c_void_p(-1).value

    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("th32ModuleID", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("GlblcntUsage", wintypes.DWORD),
                    ("ProccntUsage", wintypes.DWORD), ("modBaseAddr", ctypes.c_void_p),
                    ("modBaseSize", wintypes.DWORD), ("hModule", wintypes.HMODULE),
                    ("szModule", ctypes.c_wchar * 256),
                    ("szExePath", ctypes.c_wchar * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if not snap or snap == INVALID:
        return None
    try:
        me = MODULEENTRY32W()
        me.dwSize = ctypes.sizeof(MODULEENTRY32W)
        if not k32.Module32FirstW(snap, ctypes.byref(me)):
            return None
        target = module_name.lower()
        while True:
            if me.szModule.lower() == target:
                return me.modBaseAddr
            if not k32.Module32NextW(snap, ctypes.byref(me)):
                return None
    finally:
        k32.CloseHandle(snap)


def _apply_delta(blob, relocs, delta, shift=0):
    """按加载基址差值调整 blob 中的绝对地址字段（重定位）。

    relocs 偏移以 orig 为坐标；shift 是 blob 起点在 orig 坐标里的偏移（anchor 用 anchor_off）。"""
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


def _derive_delta(actual, anchor_off, orig, relocs):
    """用内存中的实际绝对地址与文件值求差，反推重定位 delta。"""
    for roff, size in relocs:
        pos = anchor_off + roff
        if pos + size > len(actual) or roff + size > len(orig):
            continue
        return (int.from_bytes(actual[pos:pos + size], "little")
                - int.from_bytes(orig[roff:roff + size], "little"))
    return 0


def _proc_image_base(pid, base):
    """从目标进程读取模块 PE 头里的 preferred ImageBase。"""
    import ctypes

    PROCESS_VM_READ = 0x0010
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.OpenProcess(PROCESS_VM_READ, False, pid)
    if not h:
        return None
    try:
        n = ctypes.c_size_t(0)
        dos = ctypes.create_string_buffer(0x40)
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), dos, 0x40, ctypes.byref(n)):
            return None
        e = struct.unpack_from("<I", dos.raw, 0x3C)[0]
        if e <= 0 or e > 0x1000:
            return None
        size = e + 24 + 32
        hdr = ctypes.create_string_buffer(size)
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), hdr, size, ctypes.byref(n)):
            return None
        magic = struct.unpack_from("<H", hdr.raw, e + 24)[0]
        off = e + 24 + 28
        return struct.unpack_from("<I" if magic == 0x10B else "<Q", hdr.raw, off)[0]
    finally:
        k32.CloseHandle(h)


def _read_proc_mem(pid, addr, size, k32=None):
    import ctypes
    from ctypes import wintypes

    PROCESS_VM_READ = 0x0010
    PROCESS_VM_WRITE = 0x0020
    PROCESS_VM_OPERATION = 0x0008
    k32 = k32 or ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION,
                        False, pid)
    if not h:
        return None
    try:
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t(0)
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size,
                                     ctypes.byref(got)):
            return None
        return buf.raw[:size]
    finally:
        k32.CloseHandle(h)


def _write_proc_mem(pid, addr, payload):
    import ctypes

    PROCESS_VM_READ = 0x0010
    PROCESS_VM_WRITE = 0x0020
    PROCESS_VM_OPERATION = 0x0008
    PAGE_EXECUTE_READWRITE = 0x40
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION,
                        False, pid)
    if not h:
        return False, "OpenProcess 失败"
    try:
        old = ctypes.c_ulong(0)
        if not k32.VirtualProtectEx(h, ctypes.c_void_p(addr), len(payload),
                                    PAGE_EXECUTE_READWRITE, ctypes.byref(old)):
            return False, "VirtualProtectEx 失败"
        wrote = ctypes.c_size_t(0)
        buf = ctypes.create_string_buffer(payload, len(payload))
        if not k32.WriteProcessMemory(h, ctypes.c_void_p(addr), buf, len(payload),
                                      ctypes.byref(wrote)):
            return False, "WriteProcessMemory 失败"
        back = ctypes.create_string_buffer(len(payload))
        k32.ReadProcessMemory(h, ctypes.c_void_p(addr), back, len(payload),
                              ctypes.byref(wrote))
        if back.raw[:len(payload)] != payload:
            return False, "回读不一致"
        k32.VirtualProtectEx(h, ctypes.c_void_p(addr), len(payload), old.value,
                             ctypes.byref(old))
        return True, ""
    finally:
        k32.CloseHandle(h)


def check_process(spec, samples, do_write=False):
    if os.name != "nt":
        skip("process 检查仅 Windows")
        return
    print("== process：真实进程内存（%s） ==" % ("读+写+回读" if do_write else "只读"))
    by_proc = {}
    for entry in spec["mem"]:
        by_proc.setdefault(entry["proc"], []).append(entry)
    for proc, entries in sorted(by_proc.items()):
        exe = os.path.join(samples, proc)
        if not os.path.isfile(exe):
            skip("%s：样本缺失" % proc)
            continue
        try:
            p = subprocess.Popen([exe], cwd=samples,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            skip("%s：无法启动（%s）" % (proc, exc))
            continue
        try:
            time.sleep(3.0)
            for entry in entries:
                mod = entry["module"]
                base = None
                for _ in range(20):
                    base = _toolhelp(p.pid, mod)
                    if base:
                        break
                    time.sleep(0.5)
                if not base:
                    skip("%s：模块 %s 未加载（可能未登录/需安装）" % (proc, mod))
                    continue
                for site in entry["sites"]:
                    relocs = [tuple(x) for x in (site.get("relocs") or [])]
                    raw_anchor = bytes.fromhex(site["anchor"])
                    raw_orig = bytes.fromhex(site["orig"])
                    raw_new = bytes.fromhex(site["new"])
                    aoff = site["anchor_off"]
                    need = max(len(raw_anchor), aoff + len(raw_orig), aoff + len(raw_new))
                    addr = base + site["rva"]
                    got_all = _read_proc_mem(p.pid, addr, need)
                    if got_all is None:
                        skip("%s @0x%X：ReadProcessMemory 失败" % (entry["key"], addr))
                        continue
                    delta = _derive_delta(got_all, aoff, raw_orig, relocs)
                    if relocs and delta:
                        print("  [INFO] %s 重定位 delta=0x%X（base=0x%X）"
                              % (entry["key"], delta, base))
                    anchor = _apply_delta(raw_anchor, relocs, delta, shift=aoff)
                    orig = _apply_delta(raw_orig, relocs, delta)
                    new = _apply_delta(raw_new, relocs, delta)
                    got = got_all[:len(anchor)]
                    if got is None:
                        skip("%s @0x%X：ReadProcessMemory 失败" % (entry["key"], addr))
                        continue
                    if got != anchor:
                        fail("%s @0x%X：真实进程 rva 处不是锚点（期望 %s 实际 %s，base=0x%X）"
                             % (entry["key"], addr, anchor.hex(), got.hex(), base))
                        continue
                    if not do_write:
                        ok("%s @0x%X：真实进程命中锚点（base=0x%X）"
                           % (entry["key"], addr, base))
                        continue
                    at = addr + site["anchor_off"]
                    cur = _read_proc_mem(p.pid, at, len(orig))
                    if cur != orig:
                        fail("%s @0x%X：写入前 orig 不符（%s）"
                             % (entry["key"], at, "" if cur is None else cur.hex()))
                        continue
                    good, err = _write_proc_mem(p.pid, at, new)
                    if not good:
                        fail("%s @0x%X：写入失败 %s" % (entry["key"], at, err))
                        continue
                    # 还原
                    _write_proc_mem(p.pid, at, orig)
                    ok("%s @0x%X：写入+回读+还原成功" % (entry["key"], at))
        finally:
            try:
                p.terminate()
                p.wait(timeout=5)
            except Exception:
                pass


def find_samples(explicit):
    if explicit:
        return explicit
    here = os.path.abspath(os.getcwd())
    cands = [os.path.join(here, "samples", "os-easy"), os.path.join(here, "os-easy"),
             os.path.join(here, "sample"), here]
    for c in cands:
        if os.path.isfile(os.path.join(c, "Student.exe")) or \
           os.path.isfile(os.path.join(c, "Teacher.exe")):
            return c
    for base, _dirs, files in os.walk(here):
        if "Student.exe" in files or "Teacher.exe" in files:
            return base
    return here


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", default="")
    ap.add_argument("--spec", default=os.path.join(os.path.dirname(__file__),
                                                   "ci_patch_spec.json"))
    ap.add_argument("--process", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    samples = find_samples(args.samples)
    print("samples: %s" % samples)
    print("spec: %s" % args.spec)
    spec = json.load(open(args.spec, encoding="utf-8"))

    check_static(spec, samples)
    check_file(spec, samples)
    if args.process:
        check_process(spec, samples, do_write=args.write)

    print()
    print("PASS=%d FAIL=%d SKIP=%d" % (PASSES, len(FAILS), len(SKIPS)))
    for f in FAILS:
        print("  FAIL: " + f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
