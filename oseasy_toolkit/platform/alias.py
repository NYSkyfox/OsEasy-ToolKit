# -*- coding: utf-8 -*-
"""网卡上的「临时第二 IP」：加一条地址 / 删一条地址（只拼命令，不执行）。

为什么需要它：教师端的 9003 会话表以「对端 IP:0」为键（见 docs/oseasy/analysis/
scan-drop-rootcause.md §2.5），同一 IP 再来一条 TCP 连接就会把旧连接踢掉。给本机
临时加一个同网段地址、把发送 socket 绑到它，教师端看到的是另一台「学生」，本机真实
会话不受影响。

约束写在这里，不靠调用方自觉：

1. 只接受单播 IPv4，回环/组播/广播/0.0.0.0/255.255.255.255 一律拒绝；
2. 只拼 argv，不执行——执行走 `run()`，预览与测试都只碰 argv 函数；
3. 删除用加地址的逆命令，参数（ip/前缀/网卡名）必须与加的时候一致，不做通配删除。
"""
from __future__ import annotations

import subprocess
import sys

from oseasy_toolkit.core import net as NET

WINDOWS = sys.platform.startswith("win")
DEFAULT_PREFIX = 24


def valid_host(ip):
    """只接受可用的单播 IPv4（拒绝 0/回环/组播/广播/全 1）。"""
    text = (ip or "").strip()
    value = NET.ipv4_to_int(text)
    if value is None:
        raise ValueError("无效的 IP：%r" % (ip,))
    if text.startswith("0.") or text == "0.0.0.0":
        raise ValueError("不能使用 0.0.0.0：%r" % (ip,))
    if text.startswith("127."):
        raise ValueError("不能使用回环地址：%r" % (ip,))
    if text == "255.255.255.255":
        raise ValueError("不能使用广播地址：%r" % (ip,))
    first = int(text.split(".")[0])
    if 224 <= first <= 239:
        raise ValueError("不能使用组播地址：%r" % (ip,))
    return text


def valid_prefix(prefix):
    try:
        bits = int(prefix)
    except (TypeError, ValueError):
        raise ValueError("前缀长度必须是数字：%r" % (prefix,))
    if not 1 <= bits <= 32:
        raise ValueError("前缀长度必须在 1-32 之间：%r" % (prefix,))
    return bits


def _adapter(name):
    text = (name or "").strip()
    if not text:
        raise ValueError("需要网卡名（netsh 的 name= / ip 的 dev）")
    return text


def add_argv(adapter, ip, prefix=DEFAULT_PREFIX, windows=None):
    """加一条地址的 argv。windows=None 时按当前平台选。"""
    host = valid_host(ip)
    bits = valid_prefix(prefix)
    name = _adapter(adapter)
    win = WINDOWS if windows is None else bool(windows)
    if win:
        return ["netsh", "interface", "ipv4", "add", "address",
                "name=%s" % name, "address=%s" % host,
                "mask=%s" % NET.prefix_to_mask(bits)]
    return ["ip", "addr", "add", "%s/%d" % (host, bits), "dev", name]


def del_argv(adapter, ip, prefix=DEFAULT_PREFIX, windows=None):
    """删一条地址的 argv（与 add_argv 参数一一对应）。"""
    host = valid_host(ip)
    bits = valid_prefix(prefix)
    name = _adapter(adapter)
    win = WINDOWS if windows is None else bool(windows)
    if win:
        return ["netsh", "interface", "ipv4", "delete", "address",
                "name=%s" % name, "address=%s" % host]
    return ["ip", "addr", "del", "%s/%d" % (host, bits), "dev", name]


def coexistence_argv(adapter, enabled=True, windows=None):
    """Windows：开关网卡的「DHCP 与静态 IP 共存」。

    Windows 默认关闭该选项；在 DHCP 网卡上直接 add address 会把网卡切成静态并
    关掉 DHCP（删掉临时地址后网络就断了）。添加临时地址前必须先打开它。
    """
    name = _adapter(adapter)
    win = WINDOWS if windows is None else bool(windows)
    if not win:
        return []
    state = "enabled" if enabled else "disabled"
    return ["netsh", "interface", "ipv4", "set", "interface",
            "interface=%s" % name, "dhcpstaticipcoexistence=%s" % state]


def dhcp_argv(adapter, windows=None):
    """Windows：把网卡 IPv4 恢复为自动获取（DHCP）。"""
    name = _adapter(adapter)
    win = WINDOWS if windows is None else bool(windows)
    if not win:
        return []
    return ["netsh", "interface", "ipv4", "set", "address",
            "name=%s" % name, "source=dhcp"]


def run(argv, timeout=15.0):
    """执行一条 argv，返回 (returncode, 合并输出)。异常也折算成 (code, 文本)。"""
    try:
        proc = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return -1, str(exc)
    raw = proc.stdout or b""
    for enc in ("utf-8", "mbcs", "gbk", "latin-1"):
        try:
            return proc.returncode, raw.decode(enc).strip()
        except (UnicodeDecodeError, LookupError):
            continue
    return proc.returncode, raw.decode("latin-1", "replace").strip()


__all__ = ["WINDOWS", "DEFAULT_PREFIX", "valid_host", "valid_prefix",
           "add_argv", "del_argv", "coexistence_argv", "dhcp_argv", "run"]