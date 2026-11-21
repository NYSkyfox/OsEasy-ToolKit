# -*- coding: utf-8 -*-
"""Windows 平台原语：Win32 绑定、进程/模块枚举与内存读写包装（无补丁业务逻辑）。"""
from __future__ import annotations

import ctypes

from oseasy_toolkit.platform.win import wintypes

# ---------------- Win32 常量 ----------------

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

_HANDLE_INVALID = ctypes.c_void_p(-1).value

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
    try:                       # 观测用：取进程完整镜像路径（XP 之后才有）
        k.QueryFullProcessImageNameW.argtypes = [
            ctypes.c_void_p, wintypes.DWORD, wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD)]
        k.QueryFullProcessImageNameW.restype = wintypes.BOOL
        k._oe_qfpi = k.QueryFullProcessImageNameW
    except Exception:
        k._oe_qfpi = None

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


# ---------------- 内存读写 / 页保护包装 ----------------
# 只做「调用 + 错误码」的机械包装：任何 patch 语义（锚点校验、回滚、日志文案）
# 都留在 features/patch/memory_patch.py，避免平台层出现业务判断。

def read_process_memory(handle, address, size):
    """读目标进程内存；成功返回 bytes（长度 == size），失败返回 None。

    I/O 失败与「值不一致」必须由调用方分开报告：失败时缓冲区可能是全 0，
    混成一条日志会让人误判成「内存值不对」。"""
    buf = ctypes.create_string_buffer(size)
    n = ctypes.c_size_t(0)
    if not _k32().ReadProcessMemory(handle, ctypes.c_void_p(address),
                                    ctypes.cast(buf, ctypes.c_void_p),
                                    size, ctypes.byref(n)):
        return None
    return buf.raw[:size]


def write_process_memory(handle, address, data):
    """直接写目标进程内存（不改页保护）；返回 (是否成功, 错误码)。"""
    k = _k32()
    buf = ctypes.create_string_buffer(data, len(data))
    n = ctypes.c_size_t(0)
    ok = bool(k.WriteProcessMemory(handle, ctypes.c_void_p(address),
                                   ctypes.cast(buf, ctypes.c_void_p),
                                   len(data), ctypes.byref(n)))
    return ok, (0 if ok else _last_err())


def close_handle(handle):
    """关闭进程/快照句柄（失败无副作用，返回值按 Win32 惯例忽略）。"""
    return _k32().CloseHandle(handle)


# ---------------- 进程表 / 镜像路径（回归观测与补丁定位共用） ----------------
# 这两个函数原来是 regress/observers.py 里自己写的一份 Toolhelp32 + psapi 绑定，
# 与这里的 _k32() 完全重复；统一到平台层后只保留一份绑定与一份结构体。
def list_processes():
    """枚举进程表：返回 {进程名小写: [pid, ...]}；快照失败返回空 dict。

    返回结构沿用历史观测器的形状（name -> [pid]），多实例同名进程会有多个 pid。
    """
    k = _k32()
    snap = k.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    out = {}
    if not snap or snap == _HANDLE_INVALID:
        return out
    try:
        cls = k._oe_p32_cls
        pe = cls()
        pe.dwSize = ctypes.sizeof(cls)
        if not k._oe_p32_first(snap, ctypes.byref(pe)):
            return out
        wide = k._oe_p32_wide
        while True:
            if wide:
                name = pe.szExeFile.split("\x00", 1)[0].lower()
            else:
                raw = pe.szExeFile.split(b"\x00", 1)[0]
                name = raw.decode("mbcs", "replace").lower()
            if name:
                out.setdefault(name, []).append(int(pe.th32ProcessID))
            if not k._oe_p32_next(snap, ctypes.byref(pe)):
                break
        return out
    finally:
        k.CloseHandle(snap)


def process_image_paths():
    """枚举所有进程的完整镜像路径：返回 {pid: path}；无权访问的进程被跳过。"""
    k = _k32()
    qfpi = getattr(k, "_oe_qfpi", None)
    if qfpi is None:
        return {}
    ps = _psapi()
    if ps is None:
        return {}
    n_max = 4096
    buf = (wintypes.DWORD * n_max)()
    need = wintypes.DWORD(0)
    if not ps.EnumProcesses(buf, ctypes.sizeof(buf), ctypes.byref(need)):
        return {}
    out = {}
    unit = ctypes.sizeof(wintypes.DWORD)
    for i in range(min(n_max, need.value // unit)):
        pid = int(buf[i])
        if not pid:
            continue
        h = k.OpenProcess(0x1000, False, pid)    # PROCESS_QUERY_LIMITED_INFORMATION
        if not h or h == _HANDLE_INVALID:
            continue
        try:
            path_buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if qfpi(h, 0, path_buf, ctypes.byref(size)):
                out[pid] = path_buf.value
        finally:
            k.CloseHandle(h)
    return out


_PSAPI_DLL = None


def _psapi():
    """psapi 绑定（失败返回 None）：只在本机枚举进程时用，非 Windows 下不可用。"""
    global _PSAPI_DLL
    if _PSAPI_DLL is not None:
        return _PSAPI_DLL if _PSAPI_DLL is not False else None
    try:
        ps = ctypes.WinDLL("psapi", use_last_error=True)
        ps.EnumProcesses.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]
        ps.EnumProcesses.restype = wintypes.BOOL
    except Exception:
        _PSAPI_DLL = False
        return None
    _PSAPI_DLL = ps
    return ps


def virtual_protect_ex(handle, address, size, new_protect):
    """修改目标进程页保护；成功返回 (旧保护值, 0)，失败返回 (None, 错误码)。

    旧保护值可能为 0，因此失败判定必须用 "old is None"，不要用 "not old"。"""
    prot_old = wintypes.DWORD(0)
    if not _k32().VirtualProtectEx(handle, ctypes.c_void_p(address), size,
                                   new_protect, ctypes.byref(prot_old)):
        return None, _last_err()
    return prot_old.value, 0
