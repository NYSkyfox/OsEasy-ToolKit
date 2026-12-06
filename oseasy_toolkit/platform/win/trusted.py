# -*- coding: utf-8 -*-
"""把本工具以 NT SERVICE\TrustedInstaller 身份拉起（Windows 专用）。

为什么还要比 SYSTEM 高一级：CBS / WinSxS / Windows\servicing / 部分受保护服务的 ACL
里写的是 NT SERVICE\TrustedInstaller，既不是 Administrators 也不是 LocalSystem。哪怕
已经是 SYSTEM，打开 C:\Windows\WinSxS\... 里的某些文件、改某些服务项照样被拒。

怎么拿到它的令牌：TrustedInstaller 是**手动启动**的服务，平时没在跑。流程是

    sc start TrustedInstaller → 取它的 pid → OpenProcessToken → DuplicateTokenEx(主令牌)

复制出来的令牌会话号是 0（服务都在会话 0），直接 CreateProcessAsUser 会得到一个「看不见
窗口」的进程。所以还要 SetTokenInformation(TokenSessionId=控制台会话) 把它搬过去，这两步
要 SYSTEM 才有的 SeTcbPrivilege。整条链路：

    管理员 → SYSTEM（计划任务，见 elevate.py）→ 复制 TI 令牌 → 可见桌面上的 TI 窗口

可验证性：窗口能不能出来受窗口站 ACL 影响，不好断言。所以另给一条 probe 路线 ——
用 TI 令牌跑一条 whoami /all 并把输出落盘，不需要窗口就能证明「令牌真的是 TI」。
"""
from __future__ import annotations

import os
import re
import subprocess
import time

from oseasy_toolkit.config import paths
from oseasy_toolkit.platform.win import token

__all__ = ["TI_SERVICE", "TI_ACCOUNT", "PROBE_OUT", "PRIVILEGES", "is_ti_identity",
           "parse_pid", "service_running", "sc_query_argv", "sc_start_argv",
           "sc_stop_argv", "probe_argv", "describe", "acquire", "relaunch",
           "run_probe", "probe_log_path"]

#: 服务名（sc 用的服务名，不是显示名）
TI_SERVICE = "TrustedInstaller"
#: 令牌所属账户（日志里给人看的写法）
TI_ACCOUNT = "NT SERVICE\\TrustedInstaller"
#: probe 的输出落点：Windows 临时目录（SYSTEM 与 TI 都能写）
PROBE_OUT = "C:\\Windows\\Temp\\oe_ti_probe.txt"
#: probe 等进程退出的上限
PROBE_WAIT_MS = 20000
#: 复制令牌与改会话要的特权
PRIVILEGES = ("SeDebugPrivilege", "SeTcbPrivilege", "SeAssignPrimaryTokenPrivilege",
              "SeIncreaseQuotaPrivilege")
#: sc 的输出是本地化的，但状态名固定是英文 RUNNING
_RUNNING = "RUNNING"
#: sc queryex 的行形如 "PID                : 1234"（全角冒号也认）
_PID_RE = re.compile(r"^\s*PID\s*[:\uff1a]\s*(\d+)", re.M)

_SLEEP = 0.5


# ---------------------------------------------------------------- 纯逻辑（可测）
def sc_query_argv():
    """查 TI 服务的状态与 PID。"""
    return ["sc.exe", "queryex", TI_SERVICE]


def sc_start_argv():
    """启动 TI 服务（手动启动型，按需拉起）。"""
    return ["sc.exe", "start", TI_SERVICE]


def sc_stop_argv():
    """用完想还原可以停掉它；不停也不影响已经拉起的进程。"""
    return ["sc.exe", "stop", TI_SERVICE]


def is_ti_identity(whoami_text):
    """whoami 的输出是否是 TrustedInstaller（中英文系统一致，只看后缀）。"""
    low = (whoami_text or "").strip().lower()
    return low.endswith("\\trustedinstaller") or low == "trustedinstaller"


def parse_pid(text):
    """从 sc queryex 的输出里取 PID；没在跑时是 0，取不到也返回 0。"""
    match = _PID_RE.search(text or "")
    return int(match.group(1)) if match else 0


def service_running(text):
    """sc queryex 输出里是否处于 RUNNING（状态名不随语言变）。"""
    return _RUNNING in (text or "").upper()


def probe_argv(out=PROBE_OUT, exe="cmd.exe"):
    """以 TI 身份要跑的命令：whoami /all 一次打出账户、组、特权。

    重定向交给 cmd.exe —— CreateProcessAsUser 不接管道，输出先落盘再由本工具读回。
    落点故意不加引号：cmd.exe 对 /c 后面的引号有自己的一套剥离规则，路径里没有空格时
    加引号反而容易把转义弄坏（PROBE_OUT 是固定常量，不含空格）。
    """
    return [exe, "/c", "whoami /all > %s 2>&1" % out]


def describe(dry_run=False, probe=False):
    """阶段 2 的 TI 部分（--dry-run 与确认框共用）。"""
    lines = [
        "阶段 2（SYSTEM，自动执行）：",
        "    " + subprocess.list2cmdline(sc_query_argv())
        + "    # 没在跑就先 " + subprocess.list2cmdline(sc_start_argv()),
        "    OpenProcess(TrustedInstaller.exe) → OpenProcessToken → DuplicateTokenEx(主令牌)",
        "    在自身上启用 " + " / ".join(PRIVILEGES),
    ]
    if probe:
        lines += [
            "    以 TI 令牌执行：" + subprocess.list2cmdline(probe_argv()),
            "    读回 %s 并另存一份到 logs/（不需要窗口，单独用来验证身份）" % PROBE_OUT,
        ]
    else:
        lines += [
            '    SetTokenInformation(TokenSessionId=控制台会话) → '
            'CreateProcessAsUser(lpDesktop="winsta0\\default")',
            "    最终窗口身份：" + TI_ACCOUNT,
        ]
    lines.append("清理（可选）：" + subprocess.list2cmdline(sc_stop_argv()))
    if dry_run:
        lines.insert(0, "（dry-run：只打印，不执行）")
    return "\n".join(lines)


def probe_log_path(base=None):
    """probe 结果在本工具 logs/ 下的落点（带时间戳，便于对比多次运行）。"""
    name = "trusted_probe-%s.log" % time.strftime("%Y%m%d-%H%M%S")
    return os.path.join(paths.log_dir(base), name)


def _decode(raw):
    """whoami 的输出编码随控制台代码页变（中文系统常是 936），逐个试。"""
    for enc in ("utf-8", "mbcs", "utf-16"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("latin-1", "replace")


# ---------------------------------------------------------------- Win32 部分
def _sc(argv):
    """跑一条 sc 命令，返回 (退出码, 解码后的输出)。"""
    try:
        proc = subprocess.run(argv, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=30)
    except Exception as exc:            # noqa: BLE001 - 起不来要说清
        return -1, str(exc)
    return proc.returncode, _decode(proc.stdout or b"")


def _wait_running(log=print, tries=12):
    """sc start 之后再查几次状态，等它真到 RUNNING。"""
    text = ""
    for _ in range(tries):
        code, text = _sc(sc_query_argv())
        if service_running(text):
            return text
        time.sleep(_SLEEP)
    log("等了 %d 次仍没到 RUNNING；sc queryex 原文：\n%s"
        % (tries, (text or "").strip()[:400]))
    return text


def _enable_own(names=PRIVILEGES):
    """在自己的进程令牌上启用特权，返回没拿到的名字列表（失败不抛）。"""
    me = token.open_process_token(os.getpid())
    if me is None:
        return list(names)
    try:
        return token.enable_privileges(me, names)
    finally:
        token.close(me)


def acquire(log=print):
    """拿到 TrustedInstaller 的主令牌句柄；失败返回 None。"""
    if os.name != "nt":
        log("仅 Windows 支持")
        return None
    if "SeDebugPrivilege" in _enable_own(("SeDebugPrivilege",)):
        log("SeDebugPrivilege 没拿到：打开 TI 进程会被拒（需要 SYSTEM 身份）")
    code, text = _sc(sc_query_argv())
    if not service_running(text):
        log("TrustedInstaller 服务没在跑（手动启动型），正在 %s"
            % subprocess.list2cmdline(sc_start_argv()))
        start_code, start_out = _sc(sc_start_argv())
        if start_code != 0:
            log("  启动返回 %d：%s" % (start_code, (start_out or "").strip()[:300]))
        text = _wait_running(log)
    pid = parse_pid(text)
    if not pid:
        log("取不到 TrustedInstaller.exe 的 PID；sc queryex 原文：\n%s"
            % (text or "").strip()[:400])
        return None
    log("TrustedInstaller.exe pid=%d，复制它的主令牌" % pid)
    handle = token.open_process_token(pid)
    if handle is None:
        log("打开 TI 进程令牌失败（%d）：多半是 SeDebugPrivilege 没生效" % token.last_error())
        return None
    try:
        dup = token.duplicate_primary(handle)
    finally:
        token.close(handle)
    if dup is None:
        log("DuplicateTokenEx 失败（%d）" % token.last_error())
        return None
    return dup


def relaunch(argv, session, log=print):
    """以 TI 令牌在控制台会话里拉起 argv（GUI）。返回退出码（0 成功）。"""
    if session in (0, 0xFFFFFFFF):
        log("没有可用的控制台会话（无人登录？）：无法把界面拉回桌面")
        return 4
    ti = acquire(log)
    if ti is None:
        return 5
    try:
        missing = _enable_own()
        if missing:
            log("以下特权未能启用：%s（继续尝试，失败时看下面错误码）" % "、".join(missing))
        if not token.set_session(ti, session):
            log("SetTokenInformation(TokenSessionId=%d) 失败（%d）：缺 SeTcbPrivilege 或被策略拦"
                % (session, token.last_error()))
            return 7
        pid, hproc = token.launch(ti, argv)
        if not pid:
            log('CreateProcessAsUser 失败（%d）：令牌不是主令牌，或窗口站 winsta0\\default 的 '
                'ACL 不接受 TI' % token.last_error())
            log("  可以先跑 probe 路线确认令牌本身没问题：--elevate-system --as ti --probe")
            return 8
        token.close(hproc)
        log("已在会话 %d 以 %s 拉起：%s（pid %d）"
            % (session, TI_ACCOUNT, subprocess.list2cmdline(list(argv)), pid))
        log("  核对：新窗口里执行 whoami，应显示 %s" % TI_ACCOUNT)
        return 0
    finally:
        token.close(ti)


def run_probe(log=print):
    """以 TI 身份跑 whoami /all，把输出写进 logs/ —— 不需要窗口的身份验证。"""
    ti = acquire(log)
    if ti is None:
        return 5
    try:
        pid, hproc = token.launch(ti, probe_argv())
        if not pid:
            log("CreateProcessAsUser 失败（%d）" % token.last_error())
            return 8
        code = token.wait(hproc, PROBE_WAIT_MS)
        token.close(hproc)
        log("已用 TI 令牌执行 whoami /all（pid %d，退出码 %s）" % (pid, code))
        try:
            with open(PROBE_OUT, "rb") as handle:
                text = _decode(handle.read())
        except OSError as exc:
            log("读不到 %s：%s" % (PROBE_OUT, exc))
            return 9
        text = text.strip()
        verdict = "是" if is_ti_identity(_whoami_line(text)) else "否"
        saved = probe_log_path()
        try:
            os.makedirs(os.path.dirname(saved), exist_ok=True)
            with open(saved, "w", encoding="utf-8") as handle:
                handle.write(text + "\n")
        except OSError as exc:            # 存不下不影响结论
            log("另存失败：%s" % exc)
            saved = ""
        log(text[:2000])
        log("判定：输出里的账户是否 TrustedInstaller → %s" % verdict)
        log("完整输出已另存：%s" % (saved or PROBE_OUT))
        return 0
    finally:
        token.close(ti)


def _whoami_line(text):
    """whoami /all 的输出里找账户那一行（用户信息段之后的那一行）。"""
    for line in (text or "").splitlines():
        low = line.strip().lower()
        if low.endswith("\\trustedinstaller") or low.endswith("\\system"):
            return line.strip()
    return ""
