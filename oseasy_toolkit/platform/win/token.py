# -*- coding: utf-8 -*-
"""Win32 令牌原语：开进程令牌、复制主令牌、改令牌会话、以令牌创造进程。

为什么单独一层：「以 SYSTEM 重启」和「以 TrustedInstaller 重启」的最后一步是同一件事 ——
拿一个令牌 → 改到控制台会话 → CreateProcessAsUser。差别只在令牌从哪来（自己的，还是从
TrustedInstaller.exe 复制的）。把这层抽出来，两条路线各自只关心令牌来源。

约定：
  * **模块级不加载任何 DLL**（Linux 上要能 import，测试也跑在那里），DLL 一律进函数再取；
  * 结构体用 platform/win 的 wintypes 兼容层，非 Windows 也能定义；
  * 所有 HANDLE 显式声明 restype：不声明会被当成 c_int，64 位下会被截断。
"""
from __future__ import annotations

import ctypes
import subprocess

from oseasy_toolkit.platform.win import wintypes

__all__ = ["TOKEN_ALL_ACCESS", "SecurityImpersonation", "TokenPrimary",
           "TokenSessionId", "CREATE_NEW_CONSOLE", "SW_SHOWNORMAL", "MAXIMUM_ALLOWED",
           "STARTUPINFOW", "PROCESS_INFORMATION", "advapi32", "kernel32",
           "last_error", "enable_privileges", "open_process_token",
           "duplicate_primary", "set_session", "launch", "wait", "close",
           "session_id"]

#: OpenProcessToken/DuplicateTokenEx 的通用权限
TOKEN_ALL_ACCESS = 0xF01FF
#: 只查信息（提权到 SeDebug 之后也能开 SYSTEM 的进程）
PROCESS_QUERY = 0x0400
PROCESS_QUERY_LIMITED = 0x1000
#: DuplicateTokenEx 的 SECURITY_IMPERSONATION_LEVEL 与 TOKEN_TYPE
SecurityImpersonation = 2
TokenPrimary = 1
#: SetTokenInformation 的信息类
TokenSessionId = 12
#: CreateProcessAsUser 的创建标志/窗口状态
CREATE_NEW_CONSOLE = 0x00000010
STARTF_USESHOWWINDOW = 0x00000001
SW_SHOWNORMAL = 1
MAXIMUM_ALLOWED = 0x02000000
#: AdjustTokenPrivileges 在有特权没拿到时的 GetLastError
ERROR_NOT_ALL_ASSIGNED = 1300
SE_PRIVILEGE_ENABLED = 0x00000002

_LIBS = {}


def _lib(name):
    """按需加载并缓存 DLL；非 Windows 上会抛 OSError（调用方在 Windows 分支里）。"""
    lib = _LIBS.get(name)
    if lib is None:
        lib = ctypes.WinDLL(name, use_last_error=True)
        _LIBS[name] = lib
    return lib


def advapi32():
    return _lib("advapi32")


def kernel32():
    return _lib("kernel32")


def last_error():
    """最近一次 Win32 错误码（配合 use_last_error=True）。"""
    try:
        return ctypes.get_last_error()
    except Exception:            # noqa: BLE001 - 非 Windows
        return 0


# ------------------------------------------------------------------ 结构体
class LUID(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", ctypes.c_long)]


class LUID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]


class TOKEN_PRIVILEGES(ctypes.Structure):
    _fields_ = [("PrivilegeCount", wintypes.DWORD),
                ("Privileges", LUID_AND_ATTRIBUTES * 1)]


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR),
                ("lpDesktop", wintypes.LPWSTR), ("lpTitle", wintypes.LPWSTR),
                ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
                ("dwXCountChars", wintypes.DWORD),
                ("dwYCountChars", wintypes.DWORD),
                ("dwFillAttribute", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD),
                ("lpReserved2", ctypes.POINTER(wintypes.BYTE)),
                ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE),
                ("hStdError", wintypes.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]


# ------------------------------------------------------------------ 令牌操作
def enable_privileges(token, names):
    """在令牌上逐个启用特权，返回**没能启用**的名字列表。

    逐个调而不是一次调全部：AdjustTokenPrivileges 在有特权没持有时只回一个
    ERROR_NOT_ALL_ASSIGNED，分不清是哪一个；逐个来才能报到名字。
    """
    adv = advapi32()
    adv.LookupPrivilegeValueW.restype = wintypes.BOOL
    adv.AdjustTokenPrivileges.restype = wintypes.BOOL
    failed = []
    for name in names:
        luid = LUID()
        if not adv.LookupPrivilegeValueW(None, name, ctypes.byref(luid)):
            failed.append(name)
            continue
        tp = TOKEN_PRIVILEGES()
        tp.PrivilegeCount = 1
        tp.Privileges[0].Luid = luid
        tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED
        ctypes.set_last_error(0)
        ok = adv.AdjustTokenPrivileges(wintypes.HANDLE(token), False,
                                       ctypes.byref(tp), 0, None, None)
        if not ok or last_error() == ERROR_NOT_ALL_ASSIGNED:
            failed.append(name)
    return failed


def open_process_token(pid, access=TOKEN_ALL_ACCESS):
    """打开某个进程的令牌，返回句柄值（失败 None）。"""
    k32 = kernel32()
    adv = advapi32()
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    proc = k32.OpenProcess(PROCESS_QUERY | PROCESS_QUERY_LIMITED, False, int(pid))
    if not proc:
        return None
    try:
        token = wintypes.HANDLE()
        adv.OpenProcessToken.restype = wintypes.BOOL
        adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                         ctypes.POINTER(wintypes.HANDLE)]
        if not adv.OpenProcessToken(proc, access, ctypes.byref(token)):
            return None
        return token.value or None
    finally:
        k32.CloseHandle(proc)


def duplicate_primary(token, access=TOKEN_ALL_ACCESS):
    """复制成一个主令牌（CreateProcessAsUser 只吃主令牌，不吃模拟令牌）。"""
    adv = advapi32()
    adv.DuplicateTokenEx.restype = wintypes.BOOL
    adv.DuplicateTokenEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID,
                                     ctypes.c_int, ctypes.c_int,
                                     ctypes.POINTER(wintypes.HANDLE)]
    new = wintypes.HANDLE()
    ok = adv.DuplicateTokenEx(wintypes.HANDLE(token), access, None,
                              SecurityImpersonation, TokenPrimary,
                              ctypes.byref(new))
    return (new.value or None) if ok else None


def set_session(token, session):
    """把令牌的会话号改到 session（需要 SeTcbPrivilege）。"""
    adv = advapi32()
    adv.SetTokenInformation.restype = wintypes.BOOL
    adv.SetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                        wintypes.LPVOID, wintypes.DWORD]
    value = wintypes.DWORD(int(session))
    return bool(adv.SetTokenInformation(wintypes.HANDLE(token), TokenSessionId,
                                        ctypes.byref(value), ctypes.sizeof(value)))


def launch(token, argv, cwd=None, desktop="winsta0\\default",
           flags=CREATE_NEW_CONSOLE):
    """用给定令牌在 desktop 上创造进程，返回 (pid, 进程句柄)；失败 (0, None)。"""
    k32 = kernel32()
    adv = advapi32()
    adv.CreateProcessAsUserW.restype = wintypes.BOOL
    adv.CreateProcessAsUserW.argtypes = [
        wintypes.HANDLE, wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.LPVOID,
        wintypes.LPVOID, wintypes.BOOL, wintypes.DWORD, wintypes.LPVOID,
        wintypes.LPCWSTR, ctypes.POINTER(STARTUPINFOW),
        ctypes.POINTER(PROCESS_INFORMATION)]
    si = STARTUPINFOW()
    si.cb = ctypes.sizeof(si)
    si.lpDesktop = wintypes.LPWSTR(desktop)
    si.dwFlags = STARTF_USESHOWWINDOW
    si.wShowWindow = SW_SHOWNORMAL
    pi = PROCESS_INFORMATION()
    cmdline = wintypes.LPWSTR(subprocess.list2cmdline(list(argv)))
    ok = adv.CreateProcessAsUserW(wintypes.HANDLE(token), None, cmdline,
                                  None, None, False, flags, None,
                                  wintypes.LPCWSTR(cwd) if cwd else None,
                                  ctypes.byref(si), ctypes.byref(pi))
    if not ok:
        return 0, None
    k32.CloseHandle(pi.hThread)
    return int(pi.dwProcessId), pi.hProcess


def wait(hprocess, ms=20000):
    """等进程结束，返回退出码；超时或取不到返回 None。"""
    if not hprocess:
        return None
    k32 = kernel32()
    k32.WaitForSingleObject.restype = wintypes.DWORD
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    code = wintypes.DWORD()
    k32.GetExitCodeProcess.restype = wintypes.BOOL
    k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE,
                                       ctypes.POINTER(wintypes.DWORD)]
    if k32.WaitForSingleObject(hprocess, int(ms)) != 0:      # WAIT_OBJECT_0
        return None
    if not k32.GetExitCodeProcess(hprocess, ctypes.byref(code)):
        return None
    return int(code.value)


def close(handle):
    """关句柄；传 0/None 时什么都不做。"""
    if not handle:
        return False
    k32 = kernel32()
    k32.CloseHandle.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    return bool(k32.CloseHandle(wintypes.HANDLE(handle)))


def session_id():
    """当前活动的物理控制台会话号；没有登录会话时为 0xFFFFFFFF。"""
    k32 = kernel32()
    k32.WTSGetActiveConsoleSessionId.restype = wintypes.DWORD
    try:
        return int(k32.WTSGetActiveConsoleSessionId())
    except Exception:            # noqa: BLE001
        return 0xFFFFFFFF
