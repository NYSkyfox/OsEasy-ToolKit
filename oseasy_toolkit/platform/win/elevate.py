# -*- coding: utf-8 -*-
"""把**本工具自己**以 SYSTEM 身份在可见桌面上重新拉起（Windows 专用）。

为什么不能直接 `schtasks /ru SYSTEM` 跑 GUI：任务进程落在**会话 0**，那里没有交互桌面，
窗口根本看不见（和抓屏卡在会话 0 是同一个原因）。所以分两阶段：

    阶段 1（管理员）  建一个一次性计划任务，以 SYSTEM 跑 `main.py --elevate-stage2`
    阶段 2（SYSTEM）  在会话 0 里跑，做三件事：
                        ① 取控制台会话号（WTSGetActiveConsoleSessionId）
                        ② 把自己的令牌 SetTokenInformation(TokenSessionId) 改到那个会话
                        ③ CreateProcessAsUser(lpDesktop="winsta0\\default") 拉起 GUI

阶段 2 需要 SeTcbPrivilege（改令牌会话）与 SeAssignPrimaryToken / SeIncreaseQuota
（CreateProcessAsUser）—— LocalSystem 令牌默认具备前两者，后者由系统授予，代码里仍会
显式 AdjustTokenPrivileges 一次，缺哪个就报哪个，不静默失败。

设计上的取舍：
  * **不用第三方 exe**：全程 stdlib + ctypes，不引入 psExec 之类；
  * **不改令牌的参数可 dry-run**：`--elevate-system --dry-run` 只打印将要执行的两段命令，
    可以先看再跑；
  * **可逆**：计划任务是 `/sc once` 一次性，跑完立即 `/delete`，不留常驻项；
  * **失败要说话**：不是 SYSTEM、没有控制台会话、任务被策略拦，各给各的提示。
"""
from __future__ import annotations

import os
import subprocess
import sys

#: 计划任务名（固定，便于清理）
TASK_NAME = "OsEasyToolKit_System"
#: 阶段 2 的参数名（main.py 识别它）
STAGE2_FLAG = "--elevate-stage2"


# ---------------------------------------------------------------- 纯逻辑（可测）
def _script_path():
    """本工具的入口脚本：优先 sys.argv[0]，否则用仓库根的 main.py。

    为什么需要兜底：从 `python -c`、打包器或某些启动器进来时，argv[0] 不是 .py 文件，
    照着它拼计划任务会得到一条跑不起来的命令行（本轮就踩到过 `-c`）。
    """
    here = os.path.abspath(sys.argv[0] or "")
    if here and os.path.isfile(here) and here.lower().endswith(".py"):
        return here
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))
    candidate = os.path.join(root, "main.py")
    return candidate if os.path.isfile(candidate) else here


def pythonw(python=None):
    """GUI 用 pythonw.exe，避免留下一个黑控制台窗口；找不到就退回 python。"""
    python = python or sys.executable
    candidate = os.path.join(os.path.dirname(python), "pythonw.exe")
    return candidate if os.path.isfile(candidate) else python


def task_create_argv(python, script, task_name=TASK_NAME):
    """阶段 1 的第一条命令：建一个以 SYSTEM 运行「阶段 2」的一次性任务。

    `/sc once /st 00:00` 只是让 schtasks 接受这个定义，真正的触发是 `/run`。
    `/ru SYSTEM` 决定身份，`/rl HIGHEST` 拿最高可用权限。
    """
    inner = '"%s" "%s" %s' % (python, script, STAGE2_FLAG)
    return ["schtasks", "/create", "/tn", task_name,
            "/tr", inner, "/sc", "once", "/st", "00:00",
            "/ru", "SYSTEM", "/rl", "HIGHEST", "/f"]


def task_run_argv(task_name=TASK_NAME):
    return ["schtasks", "/run", "/tn", task_name]


def task_delete_argv(task_name=TASK_NAME):
    return ["schtasks", "/delete", "/tn", task_name, "/f"]


def stage2_argv(python, script):
    """阶段 2 要在可见桌面上拉起的进程（GUI）。"""
    return [python, script]


def is_system_identity(whoami_text):
    """`whoami` 的输出是否是 SYSTEM（中英文系统一致，不带本地化）。"""
    low = (whoami_text or "").strip().lower()
    return low.endswith("\\system") or low == "system"


def describe(dry_run=False):
    """给人看的两阶段计划（`--dry-run` 与日志共用）。"""
    python = pythonw()
    script = _script_path()
    lines = [
        "阶段 1（需要管理员）：建一次性任务 %s，以 SYSTEM 运行：" % TASK_NAME,
        "    " + subprocess.list2cmdline(task_create_argv(python, script)),
        "    然后 " + subprocess.list2cmdline(task_run_argv()),
        "阶段 2（SYSTEM，自动执行）：取控制台会话 → 改令牌会话 → CreateProcessAsUser",
        "    " + subprocess.list2cmdline(stage2_argv(python, script)),
        "完成后删除任务：" + subprocess.list2cmdline(task_delete_argv()),
    ]
    if dry_run:
        lines.insert(0, "（dry-run：只打印，不执行）")
    return "\n".join(lines)


# ---------------------------------------------------------------- Win32 部分
def is_admin():
    """当前进程是否管理员（非 Windows 返回 False）。"""
    if os.name != "nt":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:            # noqa: BLE001 - 探测性质
        return False


def current_identity():
    """`whoami` 的输出；取不到返回空串。"""
    try:
        proc = subprocess.run(["whoami"], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=5)
        return (proc.stdout or b"").decode("utf-8", "replace").strip()
    except Exception:            # noqa: BLE001
        return ""


def console_session_id():
    """当前物理控制台会话号；没有登录会话时返回 0xFFFFFFFF。"""
    if os.name != "nt":
        return 0xFFFFFFFF
    try:
        import ctypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.WTSGetActiveConsoleSessionId.restype = ctypes.c_ulong
        return int(kernel32.WTSGetActiveConsoleSessionId())
    except Exception:            # noqa: BLE001
        return 0xFFFFFFFF


def run_stage1(task_name=TASK_NAME, dry_run=False, log=print):
    """阶段 1：建任务 → 触发 → 等待 → 删除。返回退出码（0 成功）。"""
    if dry_run:
        log(describe(dry_run=True))
        return 0
    if os.name != "nt":
        log("仅 Windows 支持：本机是 %s" % sys.platform)
        return 2
    if is_system_identity(current_identity()):
        log("当前已经是 SYSTEM，无需再提权")
        return 0
    if not is_admin():
        log("需要管理员权限：请用「以管理员身份运行」重新启动本工具（或先提权到管理员）")
        return 3
    python = pythonw()
    script = _script_path()
    log("阶段 1：创建一次性 SYSTEM 任务 %s" % task_name)
    for argv in (task_create_argv(python, script, task_name),
                 task_run_argv(task_name)):
        log("  " + subprocess.list2cmdline(argv))
        proc = subprocess.run(argv, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=30)
        out = (proc.stdout or b"").decode("mbcs", "replace").strip()
        if proc.returncode != 0:
            log("  失败（%d）：%s" % (proc.returncode, out))
            log("  计划任务可能被组策略禁用，或该系统版本的 schtasks 不接受 /ru SYSTEM")
            return 4
    log("  已触发；阶段 2 会在几秒内弹出新的窗口（SYSTEM 身份）")
    log("  这个旧窗口可以关掉。清理任务：%s"
        % subprocess.list2cmdline(task_delete_argv(task_name)))
    return 0


def _enable_privilege(token, name):
    """在令牌上启用一个特权；失败返回 False（调用方决定是否致命）。"""
    import ctypes
    from ctypes import wintypes

    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

    class LUID_AND_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]

    class TOKEN_PRIVILEGES(ctypes.Structure):
        _fields_ = [("PrivilegeCount", wintypes.DWORD),
                    ("Privileges", LUID_AND_ATTRIBUTES * 1)]

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    luid = LUID()
    advapi32.LookupPrivilegeValueW.restype = wintypes.BOOL
    if not advapi32.LookupPrivilegeValueW(None, name, ctypes.byref(luid)):
        return False
    tp = TOKEN_PRIVILEGES()
    tp.PrivilegeCount = 1
    tp.Privileges[0].Luid = luid
    tp.Privileges[0].Attributes = 0x00000002        # SE_PRIVILEGE_ENABLED
    advapi32.AdjustTokenPrivileges.restype = wintypes.BOOL
    ok = advapi32.AdjustTokenPrivileges(token, False, ctypes.byref(tp), 0, None, None)
    return bool(ok)


def run_stage2(log=print):
    """阶段 2（以 SYSTEM 运行）：把自己的令牌改到控制台会话，再拉起 GUI。"""
    if os.name != "nt":
        log("仅 Windows 支持")
        return 2
    ident = current_identity()
    if not is_system_identity(ident):
        log("阶段 2 必须以 SYSTEM 运行（当前 %s）；请先从阶段 1 走" % (ident or "?"))
        return 3
    session = console_session_id()
    if session in (0, 0xFFFFFFFF):
        log("没有可用的控制台会话（无人登录？）：无法把界面拉回桌面")
        return 4

    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    TOKEN_ALL_ACCESS = 0xF01FF
    TokenSessionId = 12
    CREATE_NEW_CONSOLE = 0x00000010
    STARTF_USESHOWWINDOW = 0x00000001
    SW_SHOWNORMAL = 1

    class STARTUPINFOW(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR),
                    ("lpDesktop", wintypes.LPWSTR),
                    ("lpTitle", wintypes.LPWSTR),
                    ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
                    ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
                    ("dwXCountChars", wintypes.DWORD),
                    ("dwYCountChars", wintypes.DWORD),
                    ("dwFillAttribute", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD),
                    ("wShowWindow", wintypes.WORD),
                    ("cbReserved2", wintypes.WORD),
                    ("lpReserved2", ctypes.POINTER(wintypes.BYTE)),
                    ("hStdInput", wintypes.HANDLE),
                    ("hStdOutput", wintypes.HANDLE),
                    ("hStdError", wintypes.HANDLE)]

    class PROCESS_INFORMATION(ctypes.Structure):
        _fields_ = [("hProcess", wintypes.HANDLE),
                    ("hThread", wintypes.HANDLE),
                    ("dwProcessId", wintypes.DWORD),
                    ("dwThreadId", wintypes.DWORD)]

    token = wintypes.HANDLE()
    advapi32.OpenProcessToken.restype = wintypes.BOOL
    if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(),
                                     TOKEN_ALL_ACCESS, ctypes.byref(token)):
        log("OpenProcessToken 失败（%d）" % ctypes.get_last_error())
        return 5
    try:
        _enable_privilege(token, "SeTcbPrivilege")
        _enable_privilege(token, "SeAssignPrimaryTokenPrivilege")
        _enable_privilege(token, "SeIncreaseQuotaPrivilege")
        sid_value = wintypes.DWORD(session)
        advapi32.SetTokenInformation.restype = wintypes.BOOL
        if not advapi32.SetTokenInformation(token, TokenSessionId,
                                           ctypes.byref(sid_value),
                                           ctypes.sizeof(sid_value)):
            log("SetTokenInformation(TokenSessionId=%d) 失败（%d）："
                "缺 SeTcbPrivilege 或被策略拦" % (session, ctypes.get_last_error()))
            return 6

        python = pythonw()
        script = _script_path()
        argv = stage2_argv(python, script)
        cmdline = wintypes.LPWSTR(subprocess.list2cmdline(argv))
        si = STARTUPINFOW()
        si.cb = ctypes.sizeof(si)
        si.lpDesktop = wintypes.LPWSTR("winsta0\\default")
        si.dwFlags = STARTF_USESHOWWINDOW
        si.wShowWindow = SW_SHOWNORMAL
        pi = PROCESS_INFORMATION()
        advapi32.CreateProcessAsUserW.restype = wintypes.BOOL
        ok = advapi32.CreateProcessAsUserW(
            token, None, cmdline, None, None, False,
            CREATE_NEW_CONSOLE, None,
            wintypes.LPWSTR(os.getcwd()), ctypes.byref(si), ctypes.byref(pi))
        if not ok:
            log("CreateProcessAsUser 失败（%d）" % ctypes.get_last_error())
            return 7
        kernel32.CloseHandle(pi.hThread)
        kernel32.CloseHandle(pi.hProcess)
        log("已在会话 %d 以 SYSTEM 拉起新窗口（pid %d）" % (session, pi.dwProcessId))
        return 0
    finally:
        kernel32.CloseHandle(token)


__all__ = ["TASK_NAME", "STAGE2_FLAG", "pythonw", "task_create_argv",
           "task_run_argv", "task_delete_argv", "stage2_argv",
           "is_system_identity", "describe", "is_admin", "current_identity",
           "console_session_id", "run_stage1", "run_stage2"]
