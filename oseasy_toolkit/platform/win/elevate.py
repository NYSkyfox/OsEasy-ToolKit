# -*- coding: utf-8 -*-
"""把**本工具自己**换个身份，在可见桌面上重新拉起（Windows 专用）。

两个目标：

  * system  —— NT AUTHORITY\SYSTEM（1.28.8 起）
  * ti      —— NT SERVICE\TrustedInstaller（1.28.9 起，见 trusted.py）

为什么要两阶段：计划任务/服务拉起的进程落在**会话 0**，那里没有交互桌面，窗口根本看不见
（和抓屏卡在会话 0 是同一个原因）。所以：

    阶段 1（管理员）  建一个一次性计划任务，以 SYSTEM 跑 main.py --elevate-stage2 [--as ti]
    阶段 2（SYSTEM）  在会话 0 里跑：
                        system  → 把自己的令牌改会话 → CreateProcessAsUser 拉起 GUI
                        ti      → 启动 TI 服务 → 复制它的令牌 → 改会话 → 拉起 GUI

阶段 2 需要 SeTcbPrivilege（改令牌会话）与 SeAssignPrimaryToken / SeIncreaseQuota
（CreateProcessAsUser）—— LocalSystem 令牌默认具备，代码里仍会显式 AdjustTokenPrivileges
一次，缺哪个就报哪个，不静默失败。令牌那段 Win32 细节在 platform/win/token.py。

设计上的取舍：
  * **不用第三方 exe**：全程 stdlib + ctypes，不引入 psExec / NSudo 之类；
  * **不改令牌的参数可 dry-run**：--dry-run 只打印将要执行的两段命令，可以先看再跑；
  * **可逆**：计划任务是 /sc once 一次性，跑完立即 /delete；TI 服务可 sc stop 还原；
  * **失败要说话**：不是 SYSTEM、没有控制台会话、任务被策略拦，各给各的提示；
  * **两种身份用两个任务名**：SYSTEM 与 TI 的任务互不覆盖，可以先后各跑一次。
"""
from __future__ import annotations

import os
import subprocess
import sys

from oseasy_toolkit.platform.win import token, trusted

#: SYSTEM 用的计划任务名（固定，便于清理）
TASK_NAME = "OsEasyToolKit_System"
#: TrustedInstaller 用的计划任务名（与 SYSTEM 分开，两者可并存）
TASK_NAME_TI = "OsEasyToolKit_Trusted"
#: 阶段 2 的参数名（main.py 识别它）
STAGE2_FLAG = "--elevate-stage2"
#: 目标身份（main.py 用 --as 传进来）
TARGET_SYSTEM = "system"
TARGET_TI = "ti"
#: 阶段 2 在自身上启用的特权
STAGE2_PRIVILEGES = ("SeTcbPrivilege", "SeAssignPrimaryTokenPrivilege",
                     "SeIncreaseQuotaPrivilege")


# ---------------------------------------------------------------- 纯逻辑（可测）
def normalize_target(value):
    """把命令行/界面传来的目标身份归一成 TARGET_*；认不出的一律当 SYSTEM。"""
    low = (value or "").strip().lower()
    if low in ("ti", "trusted", "trustedinstaller", "trusted-installer"):
        return TARGET_TI
    return TARGET_SYSTEM


def target_label(target):
    """给人看的身份名（日志与确认框里用）。"""
    return "TrustedInstaller" if normalize_target(target) == TARGET_TI else "SYSTEM"


def task_name_for(target):
    """目标身份对应的计划任务名。"""
    return TASK_NAME_TI if normalize_target(target) == TARGET_TI else TASK_NAME


def _script_path():
    """本工具的入口脚本：优先 sys.argv[0]，否则用仓库根的 main.py。

    为什么需要兜底：从 python -c、打包器或某些启动器进来时，argv[0] 不是 .py 文件，
    照着它拼计划任务会得到一条跑不起来的命令行（1.28.8 就踩到过 -c）。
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


def task_create_argv(python, script, task_name=None, target=TARGET_SYSTEM):
    """阶段 1 的第一条命令：建一个以 SYSTEM 运行「阶段 2」的一次性任务。

    /sc once /st 00:00 只是让 schtasks 接受这个定义，真正的触发是 /run。
    /ru SYSTEM 决定身份，/rl HIGHEST 拿最高可用权限。要 TI 时多带一个 --as ti，
    由阶段 2 自己去做「复制令牌」那一步 —— 阶段 1 永远只以 SYSTEM 跑。
    """
    target = normalize_target(target)
    inner = '"%s" "%s" %s' % (python, script, STAGE2_FLAG)
    if target != TARGET_SYSTEM:
        inner += " --as " + target
    return ["schtasks", "/create", "/tn", task_name or task_name_for(target),
            "/tr", inner, "/sc", "once", "/st", "00:00",
            "/ru", "SYSTEM", "/rl", "HIGHEST", "/f"]


def task_run_argv(task_name=TASK_NAME):
    return ["schtasks", "/run", "/tn", task_name]


def task_delete_argv(task_name=TASK_NAME):
    return ["schtasks", "/delete", "/tn", task_name, "/f"]


def stage2_argv(python, script):
    """阶段 2 要在可见桌面上拉起的进程（GUI）；不能再带阶段参数，否则自我循环。"""
    return [python, script]


def is_system_identity(whoami_text):
    """whoami 的输出是否是 SYSTEM（中英文系统一致，不带本地化）。"""
    low = (whoami_text or "").strip().lower()
    return low.endswith("\\system") or low == "system"


def describe(target=TARGET_SYSTEM, dry_run=False, probe=False):
    """给人看的两阶段计划（--dry-run 与确认框共用）。"""
    target = normalize_target(target)
    python = pythonw()
    script = _script_path()
    task = task_name_for(target)
    lines = [
        "阶段 1（需要管理员）：建一次性任务 %s，以 SYSTEM 运行：" % task,
        "    " + subprocess.list2cmdline(task_create_argv(python, script, task, target)),
        "    然后 " + subprocess.list2cmdline(task_run_argv(task)),
    ]
    if target == TARGET_TI:
        lines.append(trusted.describe(probe=probe))
        if not probe:
            lines.append("    要在桌面上拉起的进程："
                         + subprocess.list2cmdline(stage2_argv(python, script)))
    else:
        lines += [
            "阶段 2（SYSTEM，自动执行）：取控制台会话 → 改令牌会话 → CreateProcessAsUser",
            "    " + subprocess.list2cmdline(stage2_argv(python, script)),
        ]
    lines.append("完成后删除任务：" + subprocess.list2cmdline(task_delete_argv(task)))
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


#: 权限标签（由弱到强）；非 Windows 上只可能出现「普通用户」与「root」
PRIV_PLAIN = "普通用户"
PRIV_ADMIN = "管理员"
PRIV_SYSTEM = "SYSTEM"
PRIV_TI = "TrustedInstaller"


def privilege(whoami=None, admin=None, windows=None):
    """当前进程的权限标签：普通用户 / 管理员 / SYSTEM / TrustedInstaller。

    为什么不看启动参数而看身份：同一个 exe 可能是用户双击、可能是计划任务以 SYSTEM
    拉起、也可能是 TrustedInstaller 令牌 —— 只有 whoami 的输出能区分后两者。
    `whoami` 与 `IsUserAnAdmin` 都可注入，便于非 Windows 上做确定性测试。
    """
    win = (os.name == "nt") if windows is None else bool(windows)
    if not win:
        try:
            return "root" if os.geteuid() == 0 else PRIV_PLAIN
        except AttributeError:          # 没有 geteuid 的平台（理论上不会到这）
            return PRIV_PLAIN
    text = current_identity() if whoami is None else whoami
    low = (text or "").lower()
    if "trustedinstaller" in low:
        return PRIV_TI
    if is_system_identity(text):
        return PRIV_SYSTEM
    is_admin_flag = is_admin() if admin is None else admin
    return PRIV_ADMIN if is_admin_flag else PRIV_PLAIN


def current_identity():
    """whoami 的输出；取不到返回空串。"""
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
        return token.session_id()
    except Exception:            # noqa: BLE001
        return 0xFFFFFFFF


def _enable_privilege(token_handle, name):
    """在令牌上启用一个特权（保留老名字；实现搬到 token.py）。"""
    return not token.enable_privileges(token_handle, (name,))


def already_there(target, ident=None):
    """当前身份是否已经是目标身份。"""
    ident = current_identity() if ident is None else ident
    if normalize_target(target) == TARGET_TI:
        return trusted.is_ti_identity(ident)
    return is_system_identity(ident)


def run_stage1(task_name=None, dry_run=False, target=TARGET_SYSTEM, probe=False,
               log=print):
    """阶段 1：建任务 → 触发 → 提示清理。返回退出码（0 成功）。"""
    target = normalize_target(target)
    if dry_run:
        log(describe(target, dry_run=True, probe=probe))
        return 0
    if os.name != "nt":
        log("仅 Windows 支持：本机是 %s" % sys.platform)
        return 2
    if already_there(target):
        log("当前已经是 %s，无需再提权" % target_label(target))
        return 0
    if not is_admin():
        log("需要管理员权限：请用「以管理员身份运行」重新启动本工具（或先提权到管理员）")
        return 3
    task = task_name or task_name_for(target)
    python = pythonw()
    script = _script_path()
    log("阶段 1：创建一次性 SYSTEM 任务 %s（目标身份 %s）"
        % (task, target_label(target)))
    for argv in (task_create_argv(python, script, task, target),
                 task_run_argv(task)):
        log("  " + subprocess.list2cmdline(argv))
        proc = subprocess.run(argv, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=30)
        out = (proc.stdout or b"").decode("mbcs", "replace").strip()
        if proc.returncode != 0:
            log("  失败（%d）：%s" % (proc.returncode, out))
            log("  计划任务可能被组策略禁用，或该系统版本的 schtasks 不接受 /ru SYSTEM")
            return 4
    if target == TARGET_TI:
        log("  中间会先以 SYSTEM 跑一段：复制 TrustedInstaller 的令牌、改令牌会话都要 SYSTEM 的特权")
    log("  已触发；阶段 2 会在几秒内弹出新的窗口（%s 身份）" % target_label(target))
    log("  这个旧窗口可以关掉。清理任务：%s"
        % subprocess.list2cmdline(task_delete_argv(task)))
    return 0


def run_stage2(target=TARGET_SYSTEM, probe=False, log=print):
    """阶段 2（以 SYSTEM 运行）：换到目标身份的令牌，再在控制台会话拉起。"""
    target = normalize_target(target)
    if os.name != "nt":
        log("仅 Windows 支持")
        return 2
    ident = current_identity()
    if not is_system_identity(ident):
        log("阶段 2 必须以 SYSTEM 运行（当前 %s）；请先从阶段 1 走" % (ident or "?"))
        return 3
    if target == TARGET_TI:
        # probe 只验证令牌，不需要窗口，也就不需要控制台会话
        if probe:
            return trusted.run_probe(log=log)
        return trusted.relaunch(stage2_argv(pythonw(), _script_path()),
                                console_session_id(), log=log)

    session = console_session_id()
    if session in (0, 0xFFFFFFFF):
        log("没有可用的控制台会话（无人登录？）：无法把界面拉回桌面")
        return 4
    handle = token.open_process_token(os.getpid())
    if handle is None:
        log("OpenProcessToken 失败（%d）" % token.last_error())
        return 5
    try:
        missing = token.enable_privileges(handle, STAGE2_PRIVILEGES)
        if missing:
            log("以下特权未能启用：%s（继续尝试）" % "、".join(missing))
        if not token.set_session(handle, session):
            log("SetTokenInformation(TokenSessionId=%d) 失败（%d）："
                "缺 SeTcbPrivilege 或被策略拦" % (session, token.last_error()))
            return 6
        pid, hproc = token.launch(handle, stage2_argv(pythonw(), _script_path()))
        if not pid:
            log("CreateProcessAsUser 失败（%d）" % token.last_error())
            return 7
        token.close(hproc)
        log("已在会话 %d 以 SYSTEM 拉起新窗口（pid %d）" % (session, pid))
        return 0
    finally:
        token.close(handle)


__all__ = ["PRIV_PLAIN", "PRIV_ADMIN", "PRIV_SYSTEM", "PRIV_TI", "privilege",
           "TASK_NAME", "TASK_NAME_TI", "STAGE2_FLAG", "TARGET_SYSTEM", "TARGET_TI",
           "normalize_target", "target_label", "task_name_for", "pythonw",
           "task_create_argv", "task_run_argv", "task_delete_argv", "stage2_argv",
           "is_system_identity", "describe", "is_admin", "current_identity",
           "console_session_id", "already_there", "run_stage1", "run_stage2"]
