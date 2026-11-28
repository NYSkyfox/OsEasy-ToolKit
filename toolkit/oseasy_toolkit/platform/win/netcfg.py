# -*- coding: utf-8 -*-
"""Windows 网卡 IP 配置（netsh 封装）：列网卡、读当前配置、设为静态 / 恢复 DHCP。

为什么用 netsh 而不是 PowerShell：netsh 从 XP 到 Win11 都在，中文系统也能直接用；
PowerShell 的 Set-NetIPAddress 在旧系统/受限策略下常不可用。

注意：本模块只有 Windows 才能真正执行；非 Windows 下 import 正常，调用抛 NetcfgError。
解析与命令构造都是纯函数（parse_* / static_commands / dhcp_commands），可在 Linux 上测。
"""
from __future__ import annotations

import re
import subprocess
import sys

from oseasy_toolkit.core import net as NET

IS_WINDOWS = sys.platform.startswith("win")

#: netsh 调用超时（秒）：改 IP 会短暂断网，读配置通常很快
TIMEOUT = 20


class NetcfgError(Exception):
    """无法读取或设置网络配置（非 Windows / 无权限 / netsh 不存在）。"""


def require_windows():
    if not IS_WINDOWS:
        raise NetcfgError("修改本机 IP 只支持 Windows（当前系统：%s）" % sys.platform)


def is_admin():
    """当前进程是否管理员（改 IP 必须）。"""
    try:
        if not IS_WINDOWS:
            import os
            return os.geteuid() == 0
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _decode(raw):
    """netsh 输出按系统 OEM 代码页解码（中文 Windows 是 cp936）。"""
    if isinstance(raw, str):
        return raw
    for enc in ("mbcs", "cp936", "cp1252", "utf-8"):
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", "replace")


def run(argv, timeout=TIMEOUT):
    """执行一条命令，返回 (返回码, 输出文本)。Windows 上隐藏控制台黑框。"""
    kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "timeout": timeout,
    }
    if IS_WINDOWS:
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        kwargs["startupinfo"] = info
        kwargs["creationflags"] = 0x08000000      # CREATE_NO_WINDOW
    try:
        proc = subprocess.run(argv, **kwargs)
    except FileNotFoundError:
        raise NetcfgError("找不到命令 %s（netsh 是否可用？）" % argv[0])
    except subprocess.TimeoutExpired:
        raise NetcfgError("命令超时：%s" % " ".join(str(a) for a in argv))
    return proc.returncode, _decode(proc.stdout or b"")


def netsh(*args):
    """跑一条 netsh 命令。"""
    return run(["netsh"] + [str(a) for a in args])


# ---------------------------------------------------------------- 纯解析
def parse_interfaces(text):
    """解析 netsh interface ipv4 show interfaces 的表格输出。

    形如：
        Idx     Met         MTU          状态           名称
        ---  ----------  ----------  ------------  ----------
          1          75  4294967295  connected     Loopback Pseudo-Interface 1
         12          25        1500  connected     以太网
    """
    rows = []
    for line in (text or "").splitlines():
        line = line.rstrip()
        if not line.strip() or line.strip().startswith("---"):
            continue
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+(\d+)\s+(\S+)\s+(.+?)\s*$", line)
        if not m:
            continue
        state_raw = m.group(4)
        connected = state_raw.lower() in ("connected", "已连接")
        rows.append({"idx": int(m.group(1)), "metric": int(m.group(2)),
                     "mtu": int(m.group(3)), "state": state_raw,
                     "name": m.group(5).strip(), "connected": connected})
    return rows


def parse_config(text):
    """解析 netsh interface ipv4 show config name=... ，返回当前配置 dict。

    兼容中文与英文系统；DHCP 开启时 IP 可能是「自动配置」而非具体地址。
    """
    out = {"dhcp": None, "ip": "", "mask": "", "prefix": None,
           "gateway": "", "dns": [], "raw": text or ""}
    for line in (text or "").splitlines():
        low = line.lower()
        if "dhcp" in low and ("启用" in line or "enabled" in low):
            out["dhcp"] = not bool(re.search(r"[:：]\s*(否|no)\b", line, re.I))
        m = re.search(r"(?:IP 地址|IP Address)\s*[:：]\s*(\d+\.\d+\.\d+\.\d+)", line, re.I)
        if m:
            out["ip"] = m.group(1)
        m = re.search(r"(?:掩码|mask)\s*[:：]?\s*(\d+\.\d+\.\d+\.\d+)", line, re.I)
        if m:
            out["mask"] = m.group(1)
        if out["prefix"] is None and ("子网前缀" in line or "Subnet" in line):
            m = re.search(r"/(\d{1,2})\b", line)
            if m:
                out["prefix"] = int(m.group(1))
        m = re.search(r"(?:默认网关|Default Gateway)\s*[:：]\s*(\d+\.\d+\.\d+\.\d+)",
                      line, re.I)
        if m:
            out["gateway"] = m.group(1)
    if not out["mask"] and out["prefix"] is not None:
        try:
            out["mask"] = NET.prefix_to_mask(out["prefix"])
        except ValueError:
            pass
    return out


def parse_dns(text):
    """解析 netsh interface ipv4 show dnsservers name=... ，返回 (dns 列表, 是否走 DHCP)。"""
    dns = []
    dhcp = None
    capture = False
    for line in (text or "").splitlines():
        low = line.lower()
        if "dhcp" in low and ("配置" in line or "configured" in low):
            dhcp = not bool(re.search(r"[:：]\s*(否|no)\b", line, re.I))
        if ("静态配置的 DNS" in line or "Statically Configured DNS" in line
                or "通过 DHCP 配置的 DNS" in line):
            capture = True
            for one in re.findall(r"(\d+\.\d+\.\d+\.\d+)", line):
                if one not in dns:
                    dns.append(one)
            continue
        if capture:
            found = re.findall(r"(\d+\.\d+\.\d+\.\d+)", line)
            if found:
                for one in found:
                    if one not in dns:
                        dns.append(one)
            elif line.strip():
                capture = False
    return dns, dhcp


# ---------------------------------------------------------------- 命令构造
def require_name(adapter):
    """网卡名必填且不能带引号/换行（netsh 的 name= 参数）。"""
    text = (adapter or "").strip()
    if not text:
        raise ValueError("请先选择网卡")
    if any(ch in text for ch in "\r\n\""):
        raise ValueError("网卡名不合法：%r" % (adapter,))
    return text


def static_commands(adapter, ip, mask, gateway=None, dns=None):
    """构造「设为手动 IP」要跑的命令列表（纯函数，便于预览/测试）。

    adapter 用网卡名（netsh 的 name= 参数），IP/掩码必填，网关可为空（gateway=none），
    dns 可以是列表或逗号分隔字符串；第一个用 set，其余用 add index=N。
    """
    name = require_name(adapter)
    if NET.ipv4_to_int(ip) is None:
        raise ValueError("无效的 IP：%r" % (ip,))
    bits = NET.mask_to_prefix(mask)
    gw = (gateway or "").strip()
    if gw and NET.ipv4_to_int(gw) is None:
        raise ValueError("无效的网关：%r" % (gateway,))
    if isinstance(dns, (list, tuple)):
        dns_list = [str(d).strip() for d in dns if str(d).strip()]
    else:
        dns_list = [d.strip() for d in str(dns or "").replace(";", ",").split(",")
                    if d.strip()]
    for one in dns_list:
        if NET.ipv4_to_int(one) is None:
            raise ValueError("无效的 DNS：%r" % (one,))

    set_addr = ["netsh", "interface", "ipv4", "set", "address",
                "name=%s" % name, "source=static",
                "address=%s" % ip, "mask=%s" % NET.prefix_to_mask(bits)]
    if gw:
        set_addr += ["gateway=%s" % gw, "gwmetric=1"]
    else:
        set_addr += ["gateway=none"]
    cmds = [set_addr]

    if dns_list:
        cmds.append(["netsh", "interface", "ipv4", "set", "dnsservers",
                     "name=%s" % name, "source=static",
                     "address=%s" % dns_list[0], "register=primary"])
        for index, one in enumerate(dns_list[1:], start=2):
            cmds.append(["netsh", "interface", "ipv4", "add", "dnsservers",
                         "name=%s" % name, "address=%s" % one,
                         "index=%d" % index])
    else:
        cmds.append(["netsh", "interface", "ipv4", "set", "dnsservers",
                     "name=%s" % name, "source=dhcp"])
    return cmds


def dhcp_commands(adapter):
    """构造「恢复自动获取」要跑的命令列表。"""
    name = require_name(adapter)
    return [
        ["netsh", "interface", "ipv4", "set", "address",
         "name=%s" % name, "source=dhcp"],
        ["netsh", "interface", "ipv4", "set", "dnsservers",
         "name=%s" % name, "source=dhcp"],
    ]


def format_commands(cmds):
    """把命令列表渲染成可直接粘到 cmd 里的一行行文本（预览用）。"""
    out = []
    for cmd in cmds:
        parts = []
        for arg in cmd:
            if arg.startswith("name=") and " " in arg:
                parts.append('name="%s"' % arg.split("=", 1)[1])
            elif " " in arg:
                parts.append('"%s"' % arg)
            else:
                parts.append(arg)
        out.append(" ".join(parts))
    return out


# ---------------------------------------------------------------- 实际 IO
def list_adapters():
    """列出 IPv4 网卡（含是否 connected）。"""
    require_windows()
    code, text = netsh("interface", "ipv4", "show", "interfaces")
    if code != 0 and not text.strip():
        raise NetcfgError("读取网卡列表失败（返回码 %d）" % code)
    return parse_interfaces(text)


def show_config(adapter):
    """读某个网卡的当前 IPv4 配置（含 DNS）。"""
    require_windows()
    name = require_name(adapter)
    code, text = netsh("interface", "ipv4", "show", "config", "name=%s" % name)
    if code != 0:
        raise NetcfgError("读取网卡 %r 的配置失败：%s" % (name, text.strip()[:200]))
    conf = parse_config(text)
    code2, dns_text = netsh("interface", "ipv4", "show", "dnsservers", "name=%s" % name)
    if code2 == 0:
        dns, dns_dhcp = parse_dns(dns_text)
        if dns:
            conf["dns"] = dns
        if conf.get("dhcp") is None and dns_dhcp is not None:
            conf["dhcp"] = dns_dhcp
    conf["adapter"] = name
    return conf


def apply_commands(cmds, dry_run=False):
    """依次执行命令；返回 [{cmd, code, out}]（dry_run 只预览不执行）。"""
    results = []
    for cmd in cmds:
        if dry_run:
            results.append({"cmd": format_commands([cmd])[0], "code": None,
                            "out": "(未执行)"})
            continue
        require_windows()
        code, out = run(cmd)
        results.append({"cmd": format_commands([cmd])[0], "code": code,
                        "out": out.strip()})
        if code != 0:
            break
    return results


__all__ = ["NetcfgError", "IS_WINDOWS", "is_admin", "parse_interfaces",
           "parse_config", "parse_dns", "static_commands", "dhcp_commands",
           "format_commands", "list_adapters", "show_config", "apply_commands",
           "run", "netsh", "require_windows", "require_name"]
