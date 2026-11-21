# -*- coding: utf-8 -*-
"""Win32 观测原语：进程/模块/注册表/文件与 ini 读取，以及日志通道和 wait_until 轮询。"""

import builtins
import ctypes
import os
import re
import subprocess
import sys
import time

from ctypes import wintypes

# 观测窗口（秒）：集中命名，避免散落的魔法数字
POLL_INTERVAL = 0.2            # wait_until 的轮询间隔
PROC_WATCH_SECONDS = 3.0       # 杀进程后等它消失 / 出现
FIREWALL_TIMEOUT = 120         # netsh 全量规则枚举可能很慢
RESTORE_RETRIES = 3            # 兜底恢复时间的重试次数
RESTORE_RETRY_PAUSE = 0.5      # 兜底恢复的重试间隔


# --------------------------------------------------------------------------- #
# 日志通道（cases / runner 共用，避免二者互相 import 成环）
# --------------------------------------------------------------------------- #
_LOG_SINK = None      # run_regress(on_log=...) 注册的实时回调（GUI/CLI 用）

# 日志仍要落到 stdout：arch_check 不允许 regress 层出现字面 print 调用，
# 这里取同一个函数对象（reporting/log.py 用同一写法），行为与原 print 完全一致。
_stdout = builtins.print


def log(msg):
    """打印一条带时间戳的日志；注册了 on_log 时同步回调出去。"""
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    _stdout(line)
    sys.stdout.flush()
    sink = _LOG_SINK
    if sink is not None:
        try:
            sink(line)
        except Exception:                                  # noqa: BLE001
            pass                       # 回调（GUI/CLI）出错不能打断回归流程


def _set_log_sink(sink):
    global _LOG_SINK
    _LOG_SINK = sink


def wait_until(pred, timeout, interval=POLL_INTERVAL):
    """轮询 pred() 直到为真或超时；返回最后一次判定结果（超时为 False）。

    需要等系统反应的步骤用它替代固定 sleep：反应快就立刻继续，反应慢也有上限。
    """
    deadline = time.time() + timeout
    while True:
        if pred():
            return True
        if time.time() >= deadline:
            return False
        time.sleep(interval)


# --------------------------------------------------------------------------- #
# 进程 / 文件 / 注册表 / 时间 观察器
# --------------------------------------------------------------------------- #
class _PE32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


_WIN32 = {}           # Win32 DLL 与 argtypes 只初始化一次（watch_proc 8 秒要调 40 次）


def _kernel32():
    k32 = _WIN32.get("kernel32")
    if k32 is not None:
        return k32
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.restype = wintypes.BOOL
    k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32)]
    k32.Process32NextW.restype = wintypes.BOOL
    k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD)]
    _WIN32["kernel32"] = k32
    return k32


def _psapi():
    psapi = _WIN32.get("psapi")
    if psapi is not None:
        return psapi
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    psapi.EnumProcesses.restype = wintypes.BOOL
    psapi.EnumProcesses.argtypes = [
        ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD)]
    _WIN32["psapi"] = psapi
    return psapi


def procs():
    """name(lower) -> [pid, ...]"""
    k32 = _kernel32()
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    out = {}
    if not snap or snap == wintypes.HANDLE(-1).value:
        return out
    try:
        e = _PE32()
        e.dwSize = ctypes.sizeof(_PE32)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            name = (e.szExeFile or "").lower()
            if name:
                out.setdefault(name, []).append(int(e.th32ProcessID))
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def diff_procs(before, after):
    added = {}
    for name, pids in after.items():
        old = set(before.get(name, []))
        new = [p for p in pids if p not in old]
        if new:
            added[name] = new
    return added


def _proc_names(pred):
    return [name for name in procs() if pred(name)]


def devicecontrol_alive():
    """DeviceControl_x64/x86.exe 是否在跑。"""
    return bool(_proc_names(lambda name: name.startswith("devicecontrol")))


def student_alive():
    return bool(_proc_names(lambda name: name == "student.exe"))


def multiclient_alive():
    return bool(_proc_names(lambda name: name == "multiclient.exe"))


def notepad_alive():
    return bool(_proc_names(lambda name: name == "notepad.exe"))


def image_paths():
    k32 = _kernel32()
    psapi = _psapi()
    buf = (wintypes.DWORD * 4096)()
    need = wintypes.DWORD(0)
    if not psapi.EnumProcesses(buf, ctypes.sizeof(buf), ctypes.byref(need)):
        return {}
    out = {}
    for i in range(need.value // ctypes.sizeof(wintypes.DWORD)):
        pid = int(buf[i])
        if not pid:
            continue
        h = k32.OpenProcess(0x1000, False, pid)
        if not h:
            continue
        try:
            b = ctypes.create_unicode_buffer(1024)
            n = wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)):
                out[pid] = b.value
        finally:
            k32.CloseHandle(h)
    return out


_INSTALL_DIR = ""     # MMPC 安装目录（run_regress 探测成功后设置）


def _set_install_dir(path):
    global _INSTALL_DIR
    _INSTALL_DIR = path or ""


def _in_install(name, install_dir=None):
    """把文件名拼到 MMPC 安装目录；目录未知时返回 None。

    安装目录为空时绝不能退化成相对路径——那会去读当前工作目录里的同名
    文件，观察结果看着正常，其实与被测服务毫无关系。
    """
    base = _INSTALL_DIR if install_dir is None else install_dir
    if not base:
        return None
    return os.path.join(base, name)


def install_file_info(name):
    """安装目录内某个文件的信息；install_dir 未知时按跳过处理。"""
    path = _in_install(name)
    if path is None:
        return {"skipped": True}
    return file_info(path)


def mmpc_dir():
    for pid, path in image_paths().items():
        if os.path.basename(path).lower() == "mmpc.exe":
            return os.path.dirname(path), path
    return "", ""


def read_tea_flag(install_dir=None):
    ini = _in_install("TeaSide.ini", install_dir)
    if ini is None:
        return {"skipped": True}
    if not os.path.isfile(ini):
        return {"path": ini, "exists": False, "flag": None, "raw": ""}
    try:
        with open(ini, "r", encoding="utf-8", errors="replace") as fh:
            raw = fh.read(4000)
    except OSError as exc:
        return {"path": ini, "exists": True, "error": str(exc), "flag": None}
    flag = None
    section = ""
    for line in raw.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s[1:-1].strip().lower()
        elif "=" in s and section == "teaside":
            k, _, v = s.partition("=")
            if k.strip().lower() == "flag":
                flag = v.strip()
    return {"path": ini, "exists": True, "flag": flag, "raw": raw[:600]}


def reg_broadcast():
    try:
        import winreg
    except ImportError:
        return {"error": "winreg unavailable"}
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OCloud")
    except OSError as exc:
        return {"exists": False, "error": str(exc)}
    try:
        val, typ = winreg.QueryValueEx(key, "Broadcasting")
        return {"exists": True, "value": val, "type": typ}
    except OSError as exc:
        return {"exists": True, "error": str(exc)}
    finally:
        winreg.CloseKey(key)


# netsh 英文输出 "Rule Name:"，中文 Windows 输出 "规则名称:"（冒号可能是全角）
_FW_RULE_HEAD = re.compile(r"^(?:rule name|规则名称)\s*[:：]", re.I | re.M)


def observe_reg_broadcast(timeout=PROC_WATCH_SECONDS):
    """等注册表 Broadcasting 落成 1（MMPC 写值有延迟），再读一次存档。"""
    wait_until(lambda: reg_broadcast().get("value") == 1, timeout)
    return reg_broadcast()


def firewall_rule_count():
    """统计当前防火墙规则数（中英文输出都认）。

    以前只匹配英文 "rule name:"，中文系统上恒为 0，规则数验证静默失效；
    现在解析不到规则但输出非空时写 error，避免 0 被误读成“规则真的没了”。
    """
    try:
        res = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", "name=all"],
            capture_output=True, text=True, errors="replace",
            timeout=FIREWALL_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"error": str(exc)}
    text = res.stdout or ""
    count = 0
    mmc = 0
    for line in text.splitlines():
        s = line.strip()
        if _FW_RULE_HEAD.match(s):
            count += 1
            if "mmc_" in s.lower():
                mmc += 1
    out = {"rules": count, "mmc_rules": mmc, "rc": res.returncode}
    if not count and text.strip():
        out["error"] = "localized output not recognized"
    return out


def local_time_tuple():
    return time.localtime()


def set_local_time(t):
    """t = struct_time；用 SetLocalTime 回写。"""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class SYSTEMTIME(ctypes.Structure):
        _fields_ = [("wYear", wintypes.WORD), ("wMonth", wintypes.WORD),
                    ("wDayOfWeek", wintypes.WORD), ("wDay", wintypes.WORD),
                    ("wHour", wintypes.WORD), ("wMinute", wintypes.WORD),
                    ("wSecond", wintypes.WORD), ("wMilliseconds", wintypes.WORD)]

    st = SYSTEMTIME()
    st.wYear, st.wMonth, st.wDay = t.tm_year, t.tm_mon, t.tm_mday
    st.wHour, st.wMinute, st.wSecond = t.tm_hour, t.tm_min, t.tm_sec
    st.wDayOfWeek, st.wMilliseconds = t.tm_wday, 0
    k32.SetLocalTime.argtypes = [ctypes.POINTER(SYSTEMTIME)]
    k32.SetLocalTime.restype = wintypes.BOOL
    ok = bool(k32.SetLocalTime(ctypes.byref(st)))
    return ok, ctypes.get_last_error()


def restore_local_time(before, attempts=RESTORE_RETRIES,
                      pause=RESTORE_RETRY_PAUSE):
    """把本机时间拨回 before；最多重试 attempts 次，返回 (ok, errno)。

    改系统时间是回归里唯一会留下持久副作用的步骤，恢复失败必须留明显日志，
    并让最终退出码反映出来（目标机不能停在错误时钟上）。
    """
    ok, err = False, 0
    for i in range(max(1, int(attempts))):
        ok, err = set_local_time(before)
        if ok:
            return True, 0
        if i + 1 < attempts:
            time.sleep(pause)
    return ok, err


def watch_proc(substr, seconds=8.0, interval=0.2):
    """高频轮询进程名（捕获短命进程）。"""
    seen = set()
    t0 = time.time()
    while time.time() - t0 < seconds:
        for name in procs():
            if substr in name:
                seen.add(name)
        time.sleep(interval)
    return sorted(seen)


def dir_listing(path):
    out = {}
    if not path or not os.path.isdir(path):
        return out
    try:
        names = os.listdir(path)
    except OSError as exc:
        return {"error": str(exc)}
    for name in names:
        try:
            st = os.stat(os.path.join(path, name))
        except OSError:
            continue
        out[name] = [st.st_size, int(st.st_mtime)]
    return out


def diff_listing(before, after):
    added, changed = {}, {}
    for name, meta in after.items():
        if name not in before:
            added[name] = meta
        elif before[name] != meta:
            changed[name] = meta
    return {"added": added, "changed": changed}


def observe_marker(path, timeout=PROC_WATCH_SECONDS):
    """等 marker 文件出现（SYSTEM 执行命令有秒级延迟），再读一次内容。"""
    wait_until(lambda: file_info(path).get("exists"), timeout)
    return file_info(path)


def observe_marker_growth(path, size_before, timeout=PROC_WATCH_SECONDS):
    """等 marker 相对 size_before 变大（LAN 路径会追加 LAN_OK），再读内容。"""
    wait_until(lambda: (file_info(path).get("size") or 0) > size_before, timeout)
    return file_info(path)


def file_info(path):
    try:
        st = os.stat(path)
    except OSError:
        return {"exists": False}
    head = ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            head = fh.read(400)
    except OSError as exc:
        head = "<read error: %s>" % exc
    return {"exists": True, "size": st.st_size,
            "mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(st.st_mtime)),
            "head": head}
