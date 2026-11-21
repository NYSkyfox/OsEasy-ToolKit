# -*- coding: utf-8 -*-
"""Windows 运行时内存 patch：进程/模块枚举 + WriteProcessMemory。

本文件由既有实现机械迁移而来，保持行为一致；仅补充依赖导入。
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import time

from .winapi import wintypes

# ---------------- 运行时内存 Patch ----------------

_PROCESS_ALL_ACCESS = 0x001F0FFF
_PAGE_EXECUTE_READWRITE = 0x40
_TH32CS_SNAPPROCESS = 0x00000002
_TH32CS_SNAPMODULE = 0x00000008
# ★ 关键：64 位进程枚举「32 位目标进程」的模块时必须叠加该标志，
#   否则模块枚举函数直接失败并返回 ERROR_PARTIAL_COPY(299)，
#   导致 _get_module_base 恒为 None → 所有内存 patch 在第一步就失败。
_TH32CS_SNAPMODULE32 = 0x00000010
_ERROR_PARTIAL_COPY = 299

# 判断「本进程是否 32 位」，用于决定是否需要 SNAPMODULE32
_IS_WOW64_PY = ctypes.sizeof(ctypes.c_void_p) == 4

# ULONG_PTR 的宽度随 Python/宿主位数变化；Toolhelp32 结构里必须按指针宽度声明，
# 否则 64 位 Python 下结构错位，枚举结果不可信。
_ULONG_PTR = (ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8
              else ctypes.c_ulong)

_K32_DLL = None


def _bind_win_fn(k, names, argtypes, restype):
    """从候选导出名里绑定第一个真实存在的 Win32 函数。

    kernel32 的 Toolhelp32 导出并没有 Process32FirstA / Process32NextA：
    ANSI 版本是无后缀的 Process32First / Process32Next，Unicode 版本是
    Process32FirstW / Process32NextW。直接给不存在的名字设 .argtypes 会在
    ctypes.__getattr__ 阶段抛 AttributeError（本次日志即此问题）。"""
    last = None
    for name in names:
        try:
            fn = getattr(k, name)
            fn.argtypes = argtypes
            fn.restype = restype
            return fn, name
        except Exception as exc:
            last = exc
            continue
    raise RuntimeError("kernel32 导出均未找到: %s (%r)"
                       % (", ".join(names), last))


def _k32():
    """返回已声明好原型的 kernel32，避免 64 位下 HANDLE 被截断成 int。

    用 WinDLL(..., use_last_error=True) 载入，这样 GetLastError 由 ctypes
    自己按线程保存，取值可靠（直接调 kernel32.GetLastError 常拿到过期值）。"""
    global _K32_DLL
    if _K32_DLL is not None:
        return _K32_DLL
    if not hasattr(ctypes, "WinDLL") and not hasattr(ctypes, "windll"):
        raise RuntimeError("仅支持 Windows：当前 ctypes 没有 WinDLL/windll")
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
    except Exception:
        k = ctypes.windll.kernel32

    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    k.CloseHandle.restype = wintypes.BOOL
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenProcess.restype = ctypes.c_void_p
    k.ReadProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.POINTER(ctypes.c_size_t)]
    k.ReadProcessMemory.restype = wintypes.BOOL
    k.WriteProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                     ctypes.c_void_p, ctypes.c_size_t,
                                     ctypes.POINTER(ctypes.c_size_t)]
    k.WriteProcessMemory.restype = wintypes.BOOL
    k.VirtualProtectEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                   wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    k.VirtualProtectEx.restype = wintypes.BOOL

    fn_first, name_first = _bind_win_fn(
        k, ("Process32FirstW", "Process32First"),
        [ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL)
    fn_next, _ = _bind_win_fn(
        k, ("Process32NextW", "Process32Next"),
        [ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL)
    mod_first, mod_name = _bind_win_fn(
        k, ("Module32FirstW", "Module32First"),
        [ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL)
    mod_next, _ = _bind_win_fn(
        k, ("Module32NextW", "Module32Next"),
        [ctypes.c_void_p, ctypes.c_void_p], wintypes.BOOL)

    k._oe_p32_first = fn_first
    k._oe_p32_next = fn_next
    k._oe_p32_wide = name_first.endswith("W")
    k._oe_p32_cls = _PROCESSENTRY32W if k._oe_p32_wide else _PROCESSENTRY32
    k._oe_m32_first = mod_first
    k._oe_m32_next = mod_next
    k._oe_m32_wide = mod_name.endswith("W")
    k._oe_m32_cls = _MODULEENTRY32W if k._oe_m32_wide else _MODULEENTRY32A

    try:
        k.IsWow64Process.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL)]
        k.IsWow64Process.restype = wintypes.BOOL
        k._oe_is_wow64 = k.IsWow64Process
    except Exception:
        k._oe_is_wow64 = None
    _K32_DLL = k
    return k


def _last_err():
    """可靠的 GetLastError（依赖 _k32() 的 use_last_error=True）。"""
    try:
        e = ctypes.get_last_error()
        if e:
            return e
    except Exception:
        pass
    try:
        return ctypes.windll.kernel32.GetLastError()
    except Exception:
        return 0


def _open_for_patch(pid, rights=None):
    """带权限回退地打开目标进程。

    很多教学/管控进程会拒绝 PROCESS_ALL_ACCESS（尤其是被保护时），
    但只需要读写内存时，PROCESS_VM_* 组合通常仍可用。返回 (handle, ok, err)。
    rights 可指定优先尝试的权限（psapi 通道需要 QUERY|VM_READ）。"""
    k = _k32()
    base_rights = [
        _PROCESS_ALL_ACCESS,
        0x0008 | 0x0020 | 0x0400,   # VM_OPERATION | VM_WRITE | QUERY_INFORMATION
        0x0008 | 0x0020 | 0x0010,   # VM_OPERATION | VM_WRITE | VM_READ
        0x0400 | 0x0010,            # QUERY_INFORMATION | VM_READ
        0x0008 | 0x0020 | 0x0004,   # 最小写集
    ]
    seq = (list(rights) + base_rights) if rights else base_rights
    seen = set()
    last = 0
    for r in seq:
        if r in seen:
            continue
        seen.add(r)
        h = k.OpenProcess(r, False, pid)
        if h and h != _HANDLE_INVALID:
            return h, (r == _PROCESS_ALL_ACCESS), last
        last = _last_err()
    return None, False, last


_HANDLE_INVALID = ctypes.c_void_p(-1).value


def _proc_is_32bit_on_64host(pid):
    """目标进程是否是 32 位（运行在 64 位系统上）。返回 True/False/None(未知)。"""
    if _IS_WOW64_PY:
        return True          # 本进程就是 32 位，目标必然同为 32 位视角
    try:
        k = _k32()
        is_wow64 = getattr(k, "_oe_is_wow64", None)
        if is_wow64 is None:
            return None
        h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h or h == _HANDLE_INVALID:
            h = k.OpenProcess(0x0400, False, pid)  # PROCESS_QUERY_INFORMATION
        if not h or h == _HANDLE_INVALID:
            return None
        try:
            wow = wintypes.BOOL(0)
            if not is_wow64(h, ctypes.byref(wow)):
                return None
            return bool(wow.value)
        finally:
            k.CloseHandle(h)
    except Exception:
        return None


class _PROCESSENTRY32(ctypes.Structure):
    """PROCESSENTRY32（ANSI / 无后缀导出）。"""
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", _ULONG_PTR),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_char * 260),
    ]


class _PROCESSENTRY32W(ctypes.Structure):
    """PROCESSENTRY32W（Unicode / Process32FirstW）。"""
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", _ULONG_PTR),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


class _MODULEENTRY32W(ctypes.Structure):
    """MODULEENTRY32W（Unicode / Module32FirstW）。"""
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.c_void_p),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", wintypes.HMODULE),
        ("szModule", ctypes.c_wchar * 256),
        ("szExePath", ctypes.c_wchar * 260),
    ]


class _MODULEENTRY32A(ctypes.Structure):
    """MODULEENTRY32（ANSI / 无后缀导出）。"""
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.c_void_p),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", wintypes.HMODULE),
        ("szModule", ctypes.c_char * 256),
        ("szExePath", ctypes.c_char * 260),
    ]


def _find_pids_by_name(proc_name):
    """按进程名(不区分大小写)找全部 PID。

    同名多实例（含多开）时逐个 patch，避免只改到其中一个进程而"看似成功、实际无效"。"""
    k = _k32()
    pids = []
    snap = k.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snap or snap == _HANDLE_INVALID:
        return pids
    try:
        cls = k._oe_p32_cls
        pe = cls()
        pe.dwSize = ctypes.sizeof(cls)
        if not k._oe_p32_first(snap, ctypes.byref(pe)):
            return pids
        wide = k._oe_p32_wide
        target = (proc_name.upper() if wide
                  else proc_name.upper().encode("ascii", "ignore"))
        while True:
            if wide:
                name = pe.szExeFile.split("\x00", 1)[0].upper()
            else:
                name = pe.szExeFile.split(b"\x00", 1)[0].upper()
            if name == target:
                pids.append(pe.th32ProcessID)
            if not k._oe_p32_next(snap, ctypes.byref(pe)):
                break
        return pids
    finally:
        k.CloseHandle(snap)


def _find_pid_by_name(proc_name):
    """兼容旧调用：返回第一个 PID 或 None。"""
    pids = _find_pids_by_name(proc_name)
    return pids[0] if pids else None


def _module_entries(pid, module_name, flags):
    """用给定 flags 枚举一次模块。返回 (基址 或 None, 最后 GetLastError)。

    错误码在关闭快照句柄之前取，否则会被 CloseHandle 污染。"""
    k = _k32()
    snap = k.CreateToolhelp32Snapshot(flags, pid)
    if not snap or snap == _HANDLE_INVALID:
        return None, _last_err()
    err = 0
    try:
        cls = k._oe_m32_cls
        me = cls()
        me.dwSize = ctypes.sizeof(cls)
        if not k._oe_m32_first(snap, ctypes.byref(me)):
            return None, _last_err()
        wide = k._oe_m32_wide
        target = (module_name.upper() if wide
                  else module_name.upper().encode("ascii", "ignore"))
        while True:
            if wide:
                name = me.szModule.split("\x00", 1)[0].upper()
            else:
                name = me.szModule.split(b"\x00", 1)[0].upper()
            if name == target:
                return (int(me.modBaseAddr or 0) or None), 0
            if not k._oe_m32_next(snap, ctypes.byref(me)):
                err = _last_err()
                break
        return None, err
    finally:
        k.CloseHandle(snap)


def _module_bases_psapi(pid):
    """备用通道：用 psapi!EnumProcessModulesEx 枚举模块，返回 {模块名大写: 基址}。

    某些安全软件/保护进程会拦截 Toolhelp32 快照（CreateToolhelp32Snapshot 返回
    INVALID_HANDLE_VALUE 或模块枚举函数恒 False），此时 psapi 往往仍可用。
    纯 ctypes 实现，不引入任何第三方依赖。失败返回 None。"""
    try:
        ps = ctypes.WinDLL("psapi.dll", use_last_error=True)
        ps.EnumProcessModulesEx
        ps.GetModuleBaseNameW
    except Exception:
        return None
    try:
        ps.EnumProcessModulesEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                            wintypes.DWORD,
                                            ctypes.POINTER(wintypes.DWORD),
                                            wintypes.DWORD]
        ps.EnumProcessModulesEx.restype = wintypes.BOOL
        ps.GetModuleBaseNameW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                          ctypes.c_wchar_p, wintypes.DWORD]
        ps.GetModuleBaseNameW.restype = wintypes.DWORD
    except Exception:
        return None
    h, _full, _err = _open_for_patch(pid, rights=[0x0400 | 0x0010])
    if not h:
        return None
    try:
        n_max = 1024
        arr = (ctypes.c_void_p * n_max)()
        need = wintypes.DWORD(0)
        # LIST_MODULES_ALL = 0x03
        if not ps.EnumProcessModulesEx(h, ctypes.byref(arr),
                                       ctypes.sizeof(arr), ctypes.byref(need), 0x03):
            return None
        unit = ctypes.sizeof(ctypes.c_void_p)
        count = max(1, min(n_max, need.value // unit))
        out = {}
        buf = ctypes.create_unicode_buffer(260)
        for i in range(count):
            hm = arr[i]
            if not hm:
                continue
            if ps.GetModuleBaseNameW(h, ctypes.c_void_p(hm), buf, 260):
                out.setdefault(buf.value.upper(), int(hm))
        return out
    finally:
        _k32().CloseHandle(h)


def _get_module_base(pid, module_name, log_func=None):
    """枚举进程模块，返回指定模块基址(int)，找不到返回 None。

    兼容性要点：64 位宿主枚举 32 位目标进程（本工具几乎所有目标都是 x86）
    必须叠加 TH32CS_SNAPMODULE32，否则模块枚举函数恒失败
    （GetLastError=299 ERROR_PARTIAL_COPY），模块基址永远是 None。"""
    combos = [_TH32CS_SNAPMODULE | _TH32CS_SNAPMODULE32, _TH32CS_SNAPMODULE]
    last_err = 0
    for flags in combos:
        base, err = _module_entries(pid, module_name, flags)
        if base:
            if log_func and flags != combos[0]:
                log_func("  [提示] 已用兼容模式(TH32CS_SNAPMODULE)取到模块基址", "info")
            return base
        last_err = err or last_err
    # 备用通道 1：psapi EnumProcessModulesEx（Toolhelp 被拦截时仍可用）
    mods = _module_bases_psapi(pid)
    if mods:
        base = mods.get(module_name.upper())
        if base:
            if log_func:
                log_func("  [提示] Toolhelp 不可用，已改用 psapi 备用通道取到模块基址", "info")
            return base
        if log_func:
            log_func("  [诊断] psapi 枚举到 %d 个模块，但未含 %s：%s"
                     % (len(mods), module_name,
                        ", ".join(sorted(mods.keys())[:12])), "info")
    elif log_func:
        log_func("  [诊断] psapi 备用通道也不可用（EnumProcessModulesEx 调用失败）", "info")
    if log_func:
        bits = _proc_is_32bit_on_64host(pid)
        log_func("  [诊断] 宿主 Python: %d 位；目标进程: %s；"
                 "CreateToolhelp32Snapshot 最后一次 GetLastError=%d"
                 % (ctypes.sizeof(ctypes.c_void_p) * 8,
                    {True: "32 位", False: "64 位", None: "未知"}[bits], last_err), "info")
    return None


def _read_image_base(h, base, k32):
    """从目标进程的模块 PE 头读取 preferred ImageBase（用于 ASLR 重定位感知）。"""
    n = ctypes.c_size_t(0)
    dos = ctypes.create_string_buffer(0x40)
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), ctypes.cast(dos, ctypes.c_void_p),
                                 0x40, ctypes.byref(n)):
        return None
    e = struct.unpack_from("<I", dos.raw, 0x3C)[0]
    if e <= 0 or e > 0x1000:
        return None
    size = e + 24 + 32
    hdr = ctypes.create_string_buffer(size)
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(base), ctypes.cast(hdr, ctypes.c_void_p),
                                 size, ctypes.byref(n)):
        return None
    magic = struct.unpack_from("<H", hdr.raw, e + 24)[0]
    off = e + 24 + 28
    return struct.unpack_from("<I" if magic == 0x10B else "<Q", hdr.raw, off)[0]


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


def _mem_patch(pid, base, rva, anchor, anchor_off, orig, new, label, log_func,
               sanity=None, enable=True, relocs=None):
    """通用内存 patch（双向，游戏修改器式）。
    enable=True  应用：期望内存为 anchor（原始态），在 anchor_off 处写 new。
    enable=False 还原：期望内存为 patched（new 已写入），写回 orig。
    幂等：已处于目标态时跳过。返回 True/False。"""
    k32 = _k32()
    target = base + rva
    aoff = anchor_off
    h, full, oerr = _open_for_patch(pid)
    if not h:
        log_func("  [失败] OpenProcess 失败 (error=0x%08X)，需管理员" % oerr, "err")
        return False
    if not full:
        log_func("  [提示] 未拿到 ALL_ACCESS，已用最小权限集打开（内存读写仍可工作）", "info")
    try:
        # 0. 读当前内存态（重定位站点需要多读 orig 区域来反推 delta）
        read_len = max(len(anchor), anchor_off + len(orig), anchor_off + len(new))
        rbuf = ctypes.create_string_buffer(read_len)
        rn = ctypes.c_size_t(0)
        if not k32.ReadProcessMemory(h, ctypes.c_void_p(target),
                                     ctypes.cast(rbuf, ctypes.c_void_p),
                                     read_len, ctypes.byref(rn)):
            log_func("  [失败] ReadProcessMemory 失败 (error=0x%08X)" % _last_err(), "err")
            return False
        lead = rbuf.raw[:read_len]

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
        patched = anchor[:aoff] + new + anchor[aoff + len(orig):]
        expect = anchor if enable else patched
        write = new if enable else orig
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
                sbuf = ctypes.create_string_buffer(win)
                sn = ctypes.c_size_t(0)
                if k32.ReadProcessMemory(h, ctypes.c_void_p(target), ctypes.cast(sbuf, ctypes.c_void_p), win, ctypes.byref(sn)):
                    if pat not in sbuf.raw[:win]:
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

        # 3. VirtualProtectEx
        old = wintypes.DWORD(0)
        if not k32.VirtualProtectEx(h, ctypes.c_void_p(patch_addr), len(write),
                                    _PAGE_EXECUTE_READWRITE, ctypes.byref(old)):
            log_func("  [失败] VirtualProtectEx 失败 (error=0x%08X)" % _last_err(), "err")
            return False

        # 4. WriteProcessMemory
        wbuf = ctypes.create_string_buffer(write, len(write))
        n2 = ctypes.c_size_t(0)
        if not k32.WriteProcessMemory(h, ctypes.c_void_p(patch_addr), ctypes.cast(wbuf, ctypes.c_void_p), len(write), ctypes.byref(n2)):
            k32.VirtualProtectEx(h, ctypes.c_void_p(patch_addr), len(write), old, ctypes.byref(old))
            log_func("  [失败] WriteProcessMemory 失败 (error=0x%08X)" % _last_err(), "err")
            return False

        # 5. 还原保护
        k32.VirtualProtectEx(h, ctypes.c_void_p(patch_addr), len(write), old, ctypes.byref(old))

        # 6. 回读验证
        vbuf = ctypes.create_string_buffer(len(write))
        n3 = ctypes.c_size_t(0)
        k32.ReadProcessMemory(h, ctypes.c_void_p(patch_addr), ctypes.cast(vbuf, ctypes.c_void_p), len(write), ctypes.byref(n3))
        if vbuf.raw[:len(write)] != write:
            log_func("  [失败] 回读验证不一致！", "err")
            return False

        src_hex = (orig.hex() if enable else patched.hex())
        log_func("  [OK] %s: %s → %s @ 0x%08X" % (label, src_hex, write.hex(), patch_addr), "done")
        return True
    finally:
        k32.CloseHandle(h)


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
            out.append({"label": item.get("label", spec.get("label", "")),
                        "rva": int(item["rva"]),
                        "anchor": bytes(item["anchor"]),
                        "anchor_off": int(item.get("anchor_off", 0)),
                        "orig": bytes(item["orig"]),
                        "new": bytes(item["new"]),
                        "sanity": item.get("sanity"),
                        "relocs": [tuple(x) for x in
                                   (item.get("relocs") or spec.get("relocs") or [])]})
        return out
    return [{"label": spec.get("label", ""),
             "rva": int(spec["rva"]),
             "anchor": bytes(spec["anchor"]),
             "anchor_off": int(spec["anchor_off"]),
             "orig": bytes(spec["orig"]),
             "new": bytes(spec["new"]),
             "sanity": spec.get("sanity"),
             "relocs": [tuple(x) for x in (spec.get("relocs") or [])]}]


def mem_patch_full(spec, log_func, enable=True):
    """单条内存 patch 的完整流程：找进程 → 找模块基址 → 校验锚点并写入/还原。

    spec 直接来自 catalog/patch/tables.MEM_PATCHES；enable=True 应用补丁，
    enable=False 还原。返回 True/False，失败原因通过 log_func 输出。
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
            all_ok = all_ok and ok

    if all_ok:
        if enable:
            log_func("  效果: %s" % spec.get("effect", "-"), "info")
            log_func("  注意: %s" % spec.get("note", "-"), "info")
        else:
            log_func("  已还原为原始状态（取消启用）。", "info")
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

