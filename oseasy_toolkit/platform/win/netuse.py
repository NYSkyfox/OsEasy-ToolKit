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
    kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
              "timeout": timeout}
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
          webdav_user="", webdav_password="", share="", persistent=False):
    """执行挂载，返回 (ok, 人话说明)。"""
    argv, note = netdrive.build_net_use(
        method_key, target, drive, user=user, password=password,
        persistent=persistent, webdav_port=webdav_port,
        webdav_user=webdav_user, webdav_password=webdav_password, share=share)
    if not argv:
        return False, note
    ok, text, _code = run(argv)
    if ok:
        return True, netdrive.summary(method_key, note, netdrive.normal_drive(drive))
    return False, netdrive.explain_error(text, method_key)


def unmount(drive):
    """卸载一个盘符，返回 (ok, 说明)。"""
    letter = netdrive.normal_drive(drive)
    if not letter:
        return False, "盘符不合法"
    ok, text, _code = run(["use", letter, "/delete", "/y"])
    if ok:
        return True, "已卸载 %s" % letter
    return False, netdrive.explain_error(text)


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


def create_share(agent, share, path=""):
    """让 Agent 在目标机建临时共享。返回 (ok, 说明)。"""
    cmd = netdrive.build_smb_share_create(share, path)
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
           "delete_share"]

