# -*- coding: utf-8 -*-
"""Windows 二层帧发送：走系统里已有的 Npcap/WinPcap（wpcap.dll），零 pip 依赖。

## 为什么必须借驱动

Windows 上 Python 标准库没有 AF_PACKET，`socket.socket(AF_PACKET, ...)` 根本不存在；
AF_INET/SOCK_RAW 只能发 IP 及以上，发不了 EtherType 0x0806（ARP）这种二层帧。
唯一不引第三方 Python 包的办法，就是用 ctypes 调一个**系统里已经装好的**驱动接口。

## 它藏在哪（Os-Easy 安装目录的实测结果）

* 用户态：`<安装目录>/x86/wpcap.dll`(418 KB, i386) + `x86/Packet.dll`(173 KB, i386)，
  与 `LISSNetInfoSniffer.exe` 同目录；sniffer 的导入表里直接有 `wpcap.dll`。
* 内核态：`npf.sys` 不在安装目录，在安装包的 `DriverInstall/$_12_/npf.sys`，
  由 `wpcapSetup.exe` 拷到 `C:\Windows\System32\drivers\` 并注册服务 `npf`。
* 安装包：`x86/npcapSetup.exe` 与 `x64/npcapSetup.exe`（官方 Npcap 安装器）。
* 落差：`x64/` 下没有任何 wpcap/Packet —— 64 位 Python 加载不了 x86 那份。

所以 `probe()` 会把这几处逐个探一遍并给出原因，界面直接显示结论，不让人猜。
"""
from __future__ import annotations

import ctypes
import os
import struct
import subprocess
import sys

#: pcap_open_live 的错误缓冲（PCAP_ERRBUF_SIZE）
ERRBUF = 256

_lib = None
_lib_path = ""
_load_error = ""


class ArpL2Error(RuntimeError):
    """二层发送不可用（驱动缺失 / 权限不足 / 设备打不开）。"""


class _PcapIf(ctypes.Structure):
    pass


_PcapIf._fields_ = [
    ("next", ctypes.POINTER(_PcapIf)),
    ("name", ctypes.c_char_p),
    ("description", ctypes.c_char_p),
    ("addresses", ctypes.c_void_p),
    ("flags", ctypes.c_uint),
]


def _system_dir():
    """System32 的真实路径（32 位进程在 WOW64 下会被重定向，这里要原始值）。"""
    root = os.environ.get("SystemRoot") or os.environ.get("windir") or "C:\\Windows"
    return os.path.join(root, "System32")


def candidates(install_dir=None, wow64=False):
    """按优先级列出所有可能的 wpcap.dll 位置。

    顺序：系统 Npcap 目录 → SysWOW64 的 Npcap → 系统根 → Os-Easy 的 x86 子目录。
    最后一个只在本进程也是 32 位时可用（位数必须匹配）。
    """
    sys32 = _system_dir()
    root = os.path.dirname(sys32)
    out = [
        os.path.join(sys32, "Npcap", "wpcap.dll"),
        os.path.join(root, "SysWOW64", "Npcap", "wpcap.dll"),
        os.path.join(sys32, "wpcap.dll"),
    ]
    if wow64:
        out.insert(2, os.path.join(root, "SysWOW64", "wpcap.dll"))
    for base in _guess_installs(install_dir):
        out.append(os.path.join(base, "x86", "wpcap.dll"))
    # 去重保序
    seen, uniq = set(), []
    for p in out:
        key = p.lower()
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def _guess_installs(install_dir=None):
    bases = []
    if install_dir:
        bases.append(install_dir)
    for env in ("ProgramFiles(x86)", "ProgramFiles"):
        root = os.environ.get(env)
        if root:
            for name in ("Os-Easy", "OsEasy", "os-easy"):
                bases.append(os.path.join(root, name))
    return bases


def _py_bitness():
    return struct.calcsize("P") * 8


def _dll_bitness(path):
    """读 PE 头判断 DLL 位数；读不出来返回 0。"""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return 0
    if head[:2] != b"MZ":
        return 0
    off = struct.unpack_from("<I", head, 0x3C)[0]
    if off + 6 > len(head):
        return 0
    mach = struct.unpack_from("<H", head, off + 4)[0]
    return {0x14C: 32, 0x8664: 64}.get(mach, 0)


def probe(install_dir=None):
    """逐个探测候选位置，返回 [{path, exists, bitness, usable, why}]。"""
    want = _py_bitness()
    rows = []
    for path in candidates(install_dir):
        exists = os.path.isfile(path)
        bits = _dll_bitness(path) if exists else 0
        if not exists:
            why = "不存在"
        elif bits and bits != want:
            why = "位数不符（%d 位 DLL vs %d 位 Python）" % (bits, want)
        elif not bits:
            why = "不是有效 PE"
        else:
            why = "可用"
        rows.append({"path": path, "exists": exists, "bitness": bits,
                     "usable": why == "可用", "why": why})
    return rows


def driver_state():
    """npf 驱动/服务是否就绪：返回 (ok, 说明)。没有它 wpcap 也发不出帧。"""
    if sys.platform != "win32":
        return False, "非 Windows"
    drv = os.path.join(_system_dir(), "drivers", "npf.sys")
    if not os.path.isfile(drv):
        return False, "驱动文件不在：%s（跑一次安装目录里的 x64\\npcapSetup.exe）" % drv
    try:
        p = subprocess.run(["sc", "query", "npf"], capture_output=True,
                           text=True, timeout=8, errors="replace")
    except Exception:                                  # noqa: BLE001 - 探测性质
        return False, "查询 npf 服务失败"
    out = (p.stdout or "") + (p.stderr or "")
    if "RUNNING" in out.upper():
        return True, "npf 驱动已加载"
    return False, "npf 服务存在但未运行（可能要先 sc start npf 或重启）"


def load(install_dir=None):
    """载入第一份位数匹配的 wpcap.dll 并声明原型。返回 (lib, 路径, 说明)。"""
    global _lib, _lib_path, _load_error
    if _lib is not None:
        return _lib, _lib_path, ""
    if sys.platform != "win32":
        _load_error = "仅 Windows 使用 Npcap 后端"
        return None, "", _load_error
    tried = []
    for row in probe(install_dir):
        if not row["usable"]:
            tried.append("%s：%s" % (row["path"], row["why"]))
            continue
        try:
            lib = ctypes.WinDLL(row["path"], use_last_error=True)
        except OSError as exc:
            tried.append("%s：载入失败 %s" % (row["path"], exc))
            continue
        lib.pcap_findalldevs.argtypes = [
            ctypes.POINTER(ctypes.POINTER(_PcapIf)), ctypes.c_char_p]
        lib.pcap_findalldevs.restype = ctypes.c_int
        lib.pcap_freealldevs.argtypes = [ctypes.POINTER(_PcapIf)]
        lib.pcap_freealldevs.restype = None
        lib.pcap_open_live.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_char_p]
        lib.pcap_open_live.restype = ctypes.c_void_p
        lib.pcap_sendpacket.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        lib.pcap_sendpacket.restype = ctypes.c_int
        lib.pcap_geterr.argtypes = [ctypes.c_void_p]
        lib.pcap_geterr.restype = ctypes.c_char_p
        lib.pcap_close.argtypes = [ctypes.c_void_p]
        lib.pcap_close.restype = None
        _lib, _lib_path, _load_error = lib, row["path"], ""
        return lib, _lib_path, ""
    _load_error = "；".join(tried) or "未找到任何 wpcap.dll"
    return None, "", _load_error


def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:                                  # noqa: BLE001 - 仅探测
        return False


def available(install_dir=None):
    """返回 (ok, 说明)。说明里带"用哪份 dll"，方便用户对账。"""
    if sys.platform != "win32":
        return False, "非 Windows：请用 Linux AF_PACKET 后端"
    lib, path, why = load(install_dir)
    if lib is None:
        return False, why
    ok_drv, drv_note = driver_state()
    if not ok_drv:
        return False, drv_note
    if not _is_admin():
        return False, "驱动就绪，但发原始帧需要管理员权限"
    return True, "Windows + Npcap（%s" % path + "，" + drv_note + "）"


def devices(install_dir=None):
    """枚举 Npcap 设备 [{"name", "label"}]。失败返回 []。"""
    lib, _p, _w = load(install_dir)
    if lib is None:
        return []
    errbuf = ctypes.create_string_buffer(ERRBUF)
    head = ctypes.POINTER(_PcapIf)()
    if lib.pcap_findalldevs(ctypes.byref(head), errbuf) != 0:
        return []
    out = []
    try:
        node = head
        while node:
            item = node.contents
            name = (item.name or b"").decode("utf-8", "replace")
            desc = (item.description or b"").decode("utf-8", "replace")
            if name and "Loopback" not in desc:
                out.append({"name": name, "label": desc or name})
            node = item.next
    finally:
        lib.pcap_freealldevs(head)
    return out


def send(device, frame, install_dir=None):
    """在 device 上发一帧；失败抛 ArpL2Error（带 pcap_geterr）。"""
    lib, _p, why = load(install_dir)
    if lib is None:
        raise ArpL2Error(why)
    errbuf = ctypes.create_string_buffer(ERRBUF)
    handle = lib.pcap_open_live(device.encode("utf-8"), 65536, 0, 1, errbuf)
    if not handle:
        raise ArpL2Error("打不开设备：%s"
                         % errbuf.value.decode("utf-8", "replace").strip())
    try:
        if lib.pcap_sendpacket(handle, bytes(frame), len(frame)) != 0:
            reason = lib.pcap_geterr(handle) or b""
            raise ArpL2Error("pcap_sendpacket 失败：%s"
                             % reason.decode("utf-8", "replace").strip())
    finally:
        lib.pcap_close(handle)
    return len(frame)


__all__ = ["ArpL2Error", "available", "candidates", "devices", "driver_state",
           "load", "probe", "send"]
