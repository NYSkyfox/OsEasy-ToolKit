# -*- coding: utf-8 -*-
"""net.exe 原语：列映射、挂载、卸载、建删共享。只用 subprocess，不引第三方库。

为什么要封装而不是在界面里直接 subprocess：
  * 一致地隐藏控制台窗口（CREATE_NO_WINDOW），否则每点一次黑框闪一下；
  * 一致地处理编码：中文 Windows 的 net.exe 输出是 GBK，UTF-8 解会得到一堆问号，
    错误码就翻译不出来了；
  * 一致地把「失败」翻译成 domain/netdrive.py 的人话，界面只负责显示。
"""
from __future__ import annotations

import locale
import subprocess
import sys

from oseasy_toolkit.domain import netdrive

#: Windows 上不弹黑框；其它平台忽略
_CREATE_NO_WINDOW = 0x08000000


def _decode(raw):
    """net.exe 的输出解码：先按系统编码（中文是 GBK），再退 UTF-8。"""
    if not raw:
        return ""
    for enc in ("oem", locale.getpreferredencoding(False), "utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def run(args, timeout=30):
    """跑一条 net.exe 命令，返回 (ok, 输出文本, 退出码)。"""
    if sys.platform != "win32":
        return False, "非 Windows：net.exe 不可用", -1
    cmd = ["net"] + list(args)
    # stdin 一律接 DEVNULL：net.exe 在「有 /user: 但没口令」时会**交互式索要密码**，
    # 界面上表现成卡 30 秒然后报「超时」，与真实原因（缺口令）差得远。
    kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
              "stdin": subprocess.DEVNULL, "timeout": timeout}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = _CREATE_NO_WINDOW
    try:
        proc = subprocess.run(cmd, **kwargs)
    except FileNotFoundError:
        return False, "找不到 net.exe", -1
    except subprocess.TimeoutExpired:
        return False, "net 命令超时（%d 秒）：网络可能不通" % timeout, -1
    except OSError as exc:
        return False, "调用 net 失败：%s" % exc, -1
    text = _decode(proc.stdout or b"")
    return proc.returncode == 0, text, proc.returncode


def list_mappings():
    """当前已映射的网络驱动器：[{"name": "Z:", "remote": "\\\\h\\C$", "ok": bool}]。"""
    ok, text, _code = run(["use"])
    return netdrive.parse_net_use(text) if ok else []


def used_letters():
    """已被占用的盘符（含本地盘）：拿不到就返回空，界面会退化成不过滤。"""
    letters = [one["name"] for one in list_mappings()]
    if sys.platform != "win32":
        return letters
    try:
        import ctypes
        # GetLogicalDrives 的位图：bit0=A, bit1=B ...
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for index in range(26):
            if mask & (1 << index):
                name = chr(ord("A") + index) + ":"
                if name not in letters:
                    letters.append(name)
    except Exception:            # noqa: BLE001 - 拿不到就当没占用
        pass
    return letters


def free_letters():
    """可用的盘符列表（避开本地盘与已映射盘）。"""
    return netdrive.free_letters(used_letters())


def mount(method_key, target, drive, user="", password="", webdav_port=0,
          webdav_user="", webdav_password="", share="", persistent=False,
          webdav_path="/", target_drive=netdrive.DEFAULT_TARGET_DRIVE):
    """执行挂载，返回 (ok, 说明)。说明里始终带 net.exe 原文。

    失败分两类：
      * 「旧会话占着身份」（1219/225/64）——能自愈：自动断开与目标机的已有会话
        （含无盘符的 \\host\IPC$）再重试一次，成功就在说明里写清做过什么；
      * 其它（口令错、445 不通、拒绝访问……）——把人话、下一步与原文一起返回，
        用户复述问题时不会只剩一句「报错了」。
    """
    argv, note = netdrive.build_net_use(
        method_key, target, drive, user=user, password=password,
        persistent=persistent, webdav_port=webdav_port,
        webdav_user=webdav_user, webdav_password=webdav_password, share=share,
        webdav_path=webdav_path, target_drive=target_drive)
    if not argv:
        return False, note
    summary = netdrive.summary(method_key, note, netdrive.normal_drive(drive))
    ok, text, _code = run(argv)
    if ok:
        return True, summary
    verdict = netdrive.classify(text, method_key)
    if verdict["retry"] and target:
        killed = clear_sessions(target)
        if killed:
            ok, text2, _code = run(argv)
            if ok:
                return True, "%s（已自动断开旧会话 %d 条）" % (summary, len(killed))
            verdict = netdrive.classify(text2 or text, method_key)
    return False, netdrive.render(verdict)


def unmount(drive):
    """卸载一个盘符，返回 (ok, 说明)。"""
    letter = netdrive.normal_drive(drive)
    if not letter:
        return False, "盘符不合法"
    ok, text, _code = run(["use", letter, "/delete", "/y"])
    if ok:
        return True, "已卸载 %s" % letter
    return False, netdrive.explain_error(text)


def sessions_of(host):
    """与 host 之间的所有会话（含无盘符的 IPC$）。拿不到输出就当没有。"""
    ok, text, _code = run(["use"])
    return netdrive.parse_sessions(text, host) if ok else []


def clear_sessions(host):
    """断开与 host 的所有会话，返回真的断开的 UNC 列表。

    1219 的成因就是其中某一条（通常是无盘符的 IPC$），先清掉再重连即可；
    清不掉的会在返回值里缺席，调用方据此决定要不要重试。
    """
    killed = []
    for unc in sessions_of(host):
        ok, _text, _code = run(["use", unc, "/delete", "/y"])
        if ok:
            killed.append(unc)
    return killed


def probe_session(host, user="", password="", share="IPC$"):
    """只建一条不占盘符的会话，单独验证「凭据到底对不对」。

    为什么值得单独做：net use 失败时，「口令错(1326)」与「445 不通(53)」在提示里
    都只是「失败」。先连 IPC$（不需要管理员共享存在）能把这二者分开。
    成功后会立刻断开，不留下会话。返回 (ok, 说明)。
    """
    argv, _note = netdrive.build_share_probe(host, share, user=user, password=password)
    if not argv:
        return False, "目标机不合法"
    ok, text, _code = run(argv)
    unc = netdrive.unc_path(host, share)
    if ok:
        run(["use", unc, "/delete", "/y"])
        return True, "凭据有效：%s 可以连上（测完已断开）" % unc
    return False, netdrive.render(netdrive.classify(text))


def raw_mappings():
    """net use 的原始输出（诊断用，一字不改地给人看）。"""
    ok, text, _code = run(["use"])
    return text if ok else ""


def mounted_target(drive):
    """这个盘符当前挂着什么（没挂返回空串）。"""
    letter = netdrive.normal_drive(drive)
    for one in list_mappings():
        if one["name"] == letter:
            return one["remote"]
    return ""


def open_in_explorer(path):
    """在资源管理器里打开盘符或路径（不阻塞）。"""
    if sys.platform != "win32":
        return False
    try:
        subprocess.Popen(["explorer", path],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except OSError:
        return False


def create_share(agent, share, path="", target_drive=netdrive.DEFAULT_TARGET_DRIVE):
    """让 Agent 在目标机建临时共享。返回 (ok, 说明)。"""
    cmd = netdrive.build_smb_share_create(share, path, target_drive=target_drive)
    if not cmd:
        return False, "目标盘不合法（应为 C: 到 Z:）"
    try:
        out = agent.exec_cmd(cmd) or ""
    except Exception as exc:     # noqa: BLE001 - 连接断/远端报错都归到这里
        return False, "创建共享失败：%s" % exc
    low = out.lower()
    if "拒绝访问" in out or "access is denied" in low or "错误 5" in out:
        return False, "创建共享被拒绝：Agent 不是 SYSTEM，或目标机禁用了共享"
    if "成功" in out or "success" in low or not out.strip():
        return True, "已创建共享 %s" % share
    return False, "创建共享未确认：%s" % out.strip()[:160]


def fix_blank_password(agent, enable=True):
    """经 Agent（SYSTEM）放开/恢复「限制空密码帐户仅控制台登录」。

    1327 的成因就是这条策略：目标机账号没有口令，Windows 默认禁止它做网络登录。
    走 Agent 执行，不改口令、不需要另外的凭据；enable=False 时恢复默认（禁止）。
    返回 (ok, 说明)。
    """
    cmd = netdrive.build_blank_password_policy(enable)
    try:
        out = agent.exec_cmd(cmd) or ""
    except Exception as exc:     # noqa: BLE001 - 连接断/远端报错都归到这里
        return False, "修改空口令策略失败：%s" % exc
    low = out.lower()
    if "拒绝访问" in out or "access is denied" in low or "错误 5" in out:
        return False, "修改空口令策略被拒绝：Agent 不是 SYSTEM"
    if "成功" in out or "success" in low or not out.strip():
        return True, ("已放开空口令网络登录（LimitBlankPasswordUse=0）" if enable
                      else "已恢复限制（LimitBlankPasswordUse=1）")
    return False, "修改空口令策略未确认：%s" % out.strip()[:160]


def delete_share(agent, share):
    """删除目标机上的临时共享。返回 (ok, 说明)。"""
    cmd = netdrive.build_smb_share_delete(share)
    try:
        out = agent.exec_cmd(cmd) or ""
    except Exception as exc:     # noqa: BLE001
        return False, "删除共享失败：%s" % exc
    if "成功" in out or "success" in out.lower() or not out.strip():
        return True, "已删除共享 %s" % share
    return False, "删除共享未确认：%s" % out.strip()[:160]


__all__ = ["run", "list_mappings", "used_letters", "free_letters", "mount",
           "unmount", "mounted_target", "open_in_explorer", "create_share",
           "delete_share", "sessions_of", "clear_sessions", "probe_session",
           "raw_mappings", "fix_blank_password"]
