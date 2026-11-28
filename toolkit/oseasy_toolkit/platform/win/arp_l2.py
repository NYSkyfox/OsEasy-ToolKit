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
import shutil
import struct
import subprocess
import sys
import time

#: pcap_open_live 的错误缓冲（PCAP_ERRBUF_SIZE）
ERRBUF = 256

_lib = None
_lib_path = ""
_load_error = ""
#: 解包目录（非空时 load() 优先从这里取 dll，完全不碰系统目录）
_portable_dir = ""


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


class _PcapPkthdr(ctypes.Structure):
    """pcap_pkthdr（Windows 是 LLP64：timeval 两个字段都是 32 位）。

    为什么不用 c_long 直接对应 C 的 long：Windows 上 long 恒为 32 位，而 Linux x64 上是 64 位。
    这里只在 Windows 用，写死 c_int32 反而不会错位。
    """
    _fields_ = [("ts_sec", ctypes.c_int32), ("ts_usec", ctypes.c_int32),
                ("caplen", ctypes.c_uint32), ("len", ctypes.c_uint32)]


#: 驱动服务名：官方安装器建 NPCAP；老 WinPcap 是 npf。driver_state() 两个都认。
DRIVER_SERVICES = ("NPCAP", "npf")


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
    """驱动/服务是否就绪：返回 (ok, 说明)。没有它 wpcap 也发不出帧。

    两个服务名都要认：官方安装器建的是 `NPCAP`（Npcap 1.71），老 WinPcap 才是 `npf`。
    只认 npf 的后果在真机上已经暴露过一次 —— 「解包并使用」把 NPCAP 装好了，这里仍报
    「npf.sys 不在」，界面继续显示 ✘，用户以为装失败。
    """
    if sys.platform != "win32":
        return False, "非 Windows"
    drv_dir = os.path.join(_system_dir(), "drivers")
    present = [name for name in DRIVER_SERVICES
               if os.path.isfile(os.path.join(drv_dir, name + ".sys"))]
    if not present:
        return False, "驱动文件不在：%s（跑一次 x64\\npcapSetup.exe，或用「解包并使用」）" % (
            os.path.join(drv_dir, NPCAP_SERVICE + ".sys"))
    notes = []
    for name in present:
        try:
            proc = subprocess.run(["sc", "query", name], capture_output=True,
                                  text=True, timeout=8, errors="replace")
        except Exception:                              # noqa: BLE001 - 探测性质
            notes.append("%s 查询失败" % name)
            continue
        out = ((proc.stdout or "") + (proc.stderr or "")).upper()
        if "RUNNING" in out:
            return True, "%s 驱动已加载" % name
        notes.append("%s 未运行" % name)
    return False, "%s（可能要先 sc start，或用「解包并使用」）" % "；".join(notes)


def set_portable_dir(path):
    """指定「解包目录」：之后 load() 优先从那里取 wpcap.dll/Packet.dll。

    这条路径不依赖系统目录里的任何 dll，也不依赖安装器 —— 与「解包免装」配套。
    传空字符串表示恢复默认探测。
    """
    global _portable_dir, _lib, _lib_path, _load_error
    _portable_dir = path or ""
    _lib, _lib_path, _load_error = None, "", ""


def portable_dir():
    return _portable_dir


def load(install_dir=None):
    """载入第一份位数匹配的 wpcap.dll 并声明原型。返回 (lib, 路径, 说明)。"""
    global _lib, _lib_path, _load_error
    if _lib is not None:
        return _lib, _lib_path, ""
    if sys.platform != "win32":
        _load_error = "仅 Windows 使用 Npcap 后端"
        return None, "", _load_error
    if _portable_dir:
        lib, note = load_from_dir(_portable_dir)
        if lib is not None:
            _lib = lib
            _lib_path = os.path.join(_portable_dir, "wpcap.dll")
            return _lib, _lib_path, ""
        _load_error = "解包目录不可用：%s" % note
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
        _declare(lib)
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


def recv(device, seconds=1.5, install_dir=None, limit=4096):
    """在 device 上收 seconds 秒的帧，返回裸帧列表（bytes）。

    为什么要有它：投毒只要发，但**扫描网段**和「对方到底回没回帧」的诊断需要收。
    没有收包能力时，用户只能看到「发了 N 帧」，永远不知道有没有生效 —— 这正是
    界面最容易让人不知所措的地方。

    pcap_open_live 的 timeout 给 200ms：pcap_next_ex 返回 0 表示这一轮没包，
    继续等即可，不会把时间耗在一次阻塞调用里。
    """
    lib, _path, why = load(install_dir)
    if lib is None:
        raise ArpL2Error(why)
    errbuf = ctypes.create_string_buffer(ERRBUF)
    handle = lib.pcap_open_live(device.encode("utf-8"), 65536, 0, 200, errbuf)
    if not handle:
        raise ArpL2Error("打不开设备：%s"
                         % errbuf.value.decode("utf-8", "replace").strip())
    out = []
    try:
        end = time.time() + max(0.2, float(seconds or 0))
        while time.time() < end and len(out) < limit:
            header = ctypes.POINTER(_PcapPkthdr)()
            data = ctypes.POINTER(ctypes.c_ubyte)()
            rc = lib.pcap_next_ex(handle, ctypes.byref(header), ctypes.byref(data))
            if rc == 1:
                cap = header.contents.caplen
                out.append(bytes(bytearray(data[:cap])))
            elif rc == 0:
                continue
            else:
                break
    finally:
        lib.pcap_close(handle)
    return out


__all__ = ["ArpL2Error", "available", "candidates", "devices", "driver_state",
           "load", "probe", "recv", "send"]


# ---------------------------------------------------------------- 安装 Npcap
#
# 现场结论（样本实测）：
#   * x64/npcapSetup.exe 是官方 Npcap 的 NSIS-3 Unicode 安装器（$PLUGINSDIR 里是
#     nsExec.dll / System.dll，NPFInstall.exe 为 x86-64），所以标准静默参数 /S 成立；
#   * 它内部同时带 x86 与 AMD64 的 npcap.sys，且在 64 位系统上会一并装 32 位组件 ——
#     安装器自带的诊断脚本在 64 位分支里就检查 SysWOW64\wpcap.dll / Packet.dll /
#     NpcapHelper.exe / WlanHelper.exe；
#   * 因此装 x64 那份即可同时满足 64 位与 32 位 Python，不用装两遍。

#: ShellExecuteEx 的 fMask：要拿到进程句柄才能等它装完
SEE_MASK_NOCLOSEPROCESS = 0x00000040
#: 静默安装时不弹窗
SW_HIDE = 0


class _SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("fMask", ctypes.c_ulong),
        ("hwnd", ctypes.c_void_p),
        ("lpVerb", ctypes.c_wchar_p),
        ("lpFile", ctypes.c_wchar_p),
        ("lpParameters", ctypes.c_wchar_p),
        ("lpDirectory", ctypes.c_wchar_p),
        ("nShow", ctypes.c_int),
        ("hInstApp", ctypes.c_void_p),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", ctypes.c_wchar_p),
        ("hkeyClass", ctypes.c_void_p),
        ("dwHotKey", ctypes.c_ulong),
        ("hIcon", ctypes.c_void_p),
        ("hProcess", ctypes.c_void_p),
    ]


def find_installer(install_dir=None, want_bits=None):
    """在安装目录里找 Npcap 安装器，返回 (路径, 说明) 或 ("", 原因)。"""
    want = want_bits or _py_bitness()
    order = ["x64", "x86"] if want == 64 else ["x86", "x64"]
    for base in _guess_installs(install_dir):
        for sub in order:
            path = os.path.join(base, sub, "npcapSetup.exe")
            if os.path.isfile(path):
                note = "%d 位 Python，用 %s 目录下那份" % (want, sub)
                if sub == "x64":
                    note += "（它同时装 32 位组件，装一次就够）"
                return path, note
    return "", "安装目录里没找到 npcapSetup.exe（期望 x64 或 x86 子目录）"


def run_installer(path, silent=True, timeout=300):
    """以管理员身份运行 Npcap 安装器并等它结束。返回 (ok, 说明)。

    提权走 ShellExecuteExW 的 runas —— 必然弹 UAC，绕不过去也不该绕；
    静默用 NSIS 标准的 /S（本安装器确认为 NSIS-3 Unicode）。
    返回码只作参考：Npcap 有时以 0 结束但仍需重启，最终以 probe() 复检为准。
    """
    if not os.path.isfile(path):
        return False, "安装器不存在：%s" % path
    if sys.platform != "win32":
        return False, "仅 Windows 可运行该安装器"
    try:
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    except OSError as exc:
        return False, "载入系统 DLL 失败：%s" % exc
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(_SHELLEXECUTEINFOW)]
    shell32.ShellExecuteExW.restype = ctypes.c_int
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    kernel32.WaitForSingleObject.restype = ctypes.c_ulong
    kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p,
                                            ctypes.POINTER(ctypes.c_ulong)]
    kernel32.GetExitCodeProcess.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    info = _SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = path
    info.lpParameters = "/S" if silent else None
    info.lpDirectory = os.path.dirname(path)
    info.nShow = SW_HIDE if silent else 1
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        code = ctypes.get_last_error()
        if code == 1223:
            return False, "用户取消了 UAC 提权"
        return False, "无法启动安装器（GetLastError=%d）" % code
    if not info.hProcess:
        return False, "安装器已启动但拿不到进程句柄，无法等待其结束"
    try:
        rc = kernel32.WaitForSingleObject(info.hProcess, int(timeout * 1000))
        if rc == 0x102:
            return False, "安装器 %d 秒未结束（可能仍在装，稍后点「重新检查」）" % timeout
        exit_code = ctypes.c_ulong(0)
        kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(exit_code))
    finally:
        kernel32.CloseHandle(info.hProcess)
    ok = exit_code.value == 0
    return ok, ("安装器结束，返回码 %d" % exit_code.value) + ("" if ok else "（非 0）")


# ---------------------------------------------------------------- 解包（免安装）
#
# 结论来自对 x64/npcapSetup.exe 的实测：它是 Npcap 1.71 的 NSIS 安装器，里面**直接
# 躺着三个可用文件**（都在 .rsrc 之后的数据区，可被按 PE 头扫出来）：
#
#   wpcap.dll   x64 478,208 B  119 个导出（pcap_open_live/pcap_sendpacket…）
#   Packet.dll  x64 208,384 B   39 个导出（PacketSendPacket…），wpcap 是它的壳
#   NPCAP.sys   x64  55,808 B   native 子系统，导入 ntoskrnl/NDIS/fwpkclnt → 内核驱动
#
# 三个都带证书表（21,528 B），驱动是签过名的，所以能直接加载。
# 因此不必跑安装器：解出这三个 + sc create/start 一次，就能用 —— 而且**不需要重启**
# （start= demand 的驱动 sc start 即生效），也完全可逆（sc stop + sc delete）。
#
# 注意 Os-Easy 自带的 npf.sys 是 **i386**（32 位），在 64 位系统上装不了 —— 这也解释了
# 为什么它的 sniffer 是 32 位的：整套东西只服务 32 位。

#: Npcap 1.71 的服务名（Packet.dll 里写死的字符串就是 NPCAP）
NPCAP_SERVICE = "NPCAP"

#: 解包后要落到的位置（Packet.dll 内部按这个相对路径找驱动）
DRIVER_REL = os.path.join("System32", "drivers", "NPCAP.sys")


def _scan_pes(blob, min_size=8192, max_size=8 * 1024 * 1024):
    """扫描内存镜像里所有有效的 PE，返回 [{offset,size,machine,dll,subsys,exports,imports}]。

    只做够用的解析：PE 头 + 节表 + 导出名表 + 导入 DLL 名表。
    """
    out = []
    pos = 0
    n = len(blob)
    while True:
        pos = blob.find(b"MZ", pos)
        if pos < 0:
            break
        info = _pe_at(blob, pos, min_size, max_size)
        if info:
            out.append(info)
        pos += 2
        if pos >= n:
            break
    return out


def _cert_end(blob, dd):
    """安全目录的结束偏移（相对 PE 头）；没有证书表返回 0。"""
    try:
        sec_off, sec_size = struct.unpack_from("<II", blob, dd + 8 * 4)
    except Exception:                                  # noqa: BLE001 - 尽力而为
        return 0
    if not sec_size:
        return 0
    return sec_off + sec_size


def _pe_at(blob, off, min_size, max_size):
    try:
        if blob[off:off + 2] != b"MZ":
            return None
        e = struct.unpack_from("<I", blob, off + 0x3C)[0]
        if blob[off + e:off + e + 4] != b"PE\x00\x00":
            return None
        machine = struct.unpack_from("<H", blob, off + e + 4)[0]
        if machine not in (0x14C, 0x8664, 0xAA64):
            return None
        nsec = struct.unpack_from("<H", blob, off + e + 6)[0]
        optsize = struct.unpack_from("<H", blob, off + e + 20)[0]
        chars = struct.unpack_from("<H", blob, off + e + 22)[0]
        opt = off + e + 24
        magic = struct.unpack_from("<H", blob, opt)[0]
        if magic not in (0x10B, 0x20B):
            return None
        dd = opt + (96 if magic == 0x10B else 112)
        subsys = struct.unpack_from("<H", blob, opt + 68)[0]
        sec = opt + optsize
        secs, end = [], 0
        for i in range(min(nsec, 96)):
            base = sec + i * 40
            if base + 40 > len(blob):
                break
            vs = struct.unpack_from("<I", blob, base + 8)[0]
            va = struct.unpack_from("<I", blob, base + 12)[0]
            rs = struct.unpack_from("<I", blob, base + 16)[0]
            rp = struct.unpack_from("<I", blob, base + 20)[0]
            secs.append((va, max(vs, rs), rp))
            end = max(end, rp + rs)
        # 证书表（IMAGE_DIRECTORY_ENTRY_SECURITY，索引 4）用的是**文件偏移**，通常落在最后一个
        # 节区之后。只按节区算长度会把它整段截掉 —— 截出来的驱动没有签名，Windows 会
        # 直接拒绝加载（真机上 sc start 报 error 193）。真机跑过一次才发现的。
        end = max(end, _cert_end(blob, dd))
        if not secs or not (min_size <= end <= max_size) or off + end > len(blob):
            return None

        def r2o(rva):
            for va, size, rp in secs:
                if va <= rva < va + max(size, 1):
                    return off + rp + (rva - va)
            return None

        exports = []
        try:
            exp_rva = struct.unpack_from("<I", blob, dd)[0]
            if exp_rva:
                eo = r2o(exp_rva)
                cnt = struct.unpack_from("<I", blob, eo + 24)[0]
                names_rva = struct.unpack_from("<I", blob, eo + 32)[0]
                no = r2o(names_rva)
                for i in range(min(cnt, 512)):
                    srva = struct.unpack_from("<I", blob, no + i * 4)[0]
                    so = r2o(srva)
                    if so is None:
                        break
                    exports.append(blob[so:blob.index(b"\x00", so)].decode("ascii", "replace"))
        except Exception:                              # noqa: BLE001 - 尽力而为
            pass

        imports = []
        try:
            imp_rva = struct.unpack_from("<I", blob, dd + 8)[0]
            if imp_rva:
                io = r2o(imp_rva)
                while True:
                    ent = blob[io:io + 20]
                    if len(ent) < 20 or ent == b"\x00" * 20:
                        break
                    nrva = struct.unpack_from("<I", ent, 12)[0]
                    if not nrva:
                        break
                    no = r2o(nrva)
                    if no is None:
                        break
                    imports.append(blob[no:blob.index(b"\x00", no)].decode("ascii", "replace"))
                    io += 20
        except Exception:                              # noqa: BLE001
            pass

        return {"offset": off, "size": end, "machine": machine,
                "dll": bool(chars & 0x2000), "subsys": subsys,
                "exports": exports, "imports": imports}
    except Exception:                                  # noqa: BLE001 - 不是 PE 就算了
        return None


def _classify(pe, want_bits):
    """把一个 PE 归类成 wpcap / packet / driver / None（并核对位数）。"""
    if pe["machine"] != (0x14C if want_bits == 32 else 0x8664):
        return None
    names = set(pe["exports"])
    if pe["dll"] and {"pcap_open_live", "pcap_sendpacket"} <= names:
        return "wpcap"
    if pe["dll"] and "PacketSendPacket" in names:
        return "packet"
    if not pe["dll"] and pe["subsys"] == 1 and any(
            d.lower() == "ntoskrnl.exe" for d in pe["imports"]):
        return "driver"
    return None


def extract_payloads(installer_path, out_dir=None, want_bits=None):
    """从 Npcap 安装器里解出 wpcap / packet / 驱动三个文件。

    返回 {"wpcap": path, "packet": path, "driver": path, "dir": out_dir, "bits": n}；
    解不全时抛 ArpL2Error（说明缺哪个）。这是纯 Python 解析，不需要 7z。
    """
    bits = want_bits or _py_bitness()
    if not os.path.isfile(installer_path):
        raise ArpL2Error("安装器不存在：%s" % installer_path)
    with open(installer_path, "rb") as fh:
        blob = fh.read()
    found = {}
    for pe in _scan_pes(blob):
        kind = _classify(pe, bits)
        if kind and kind not in found:
            found[kind] = pe
    missing = [k for k in ("wpcap", "packet", "driver") if k not in found]
    if missing:
        raise ArpL2Error("安装器里没找到：%s（位数 %d）" % (", ".join(missing), bits))
    target = out_dir or os.path.join(_temp_root(), "oseasy-npcap-%d" % bits)
    os.makedirs(target, exist_ok=True)
    names = {"wpcap": "wpcap.dll", "packet": "Packet.dll", "driver": "NPCAP.sys"}
    paths = {"dir": target, "bits": bits}
    for kind, pe in found.items():
        path = os.path.join(target, names[kind])
        with open(path, "wb") as fh:
            fh.write(blob[pe["offset"]:pe["offset"] + pe["size"]])
        paths[kind] = path
    return paths


def _temp_root():
    return os.environ.get("TEMP") or os.environ.get("TMP") or "C:\\Windows\\Temp"


def driver_commands(driver_src, driver_dst=None, service=NPCAP_SERVICE):
    """生成「装驱动 → 启动」的 sc 命令序列 [(argv, 说明)]。

    刻意做成纯函数：能在任何平台断言命令内容，不必真的执行。
    start= demand 是关键 —— 它让 sc start 当场生效，**不需要重启**。
    """
    dst = driver_dst or os.path.join(_system_dir(), "drivers", "%s.sys" % service)
    return [
        (["copy", "/Y", driver_src, dst], "复制驱动到 %s" % dst),
        (["sc", "create", service, "type=", "kernel", "start=", "demand",
          "error=", "normal", "binPath=", dst,
          "DisplayName=", "Npcap Packet Driver (%s)" % service], "注册驱动服务 %s" % service),
        (["sc", "start", service], "启动驱动 %s（当场生效，无需重启）" % service),
    ]


def remove_commands(service=NPCAP_SERVICE):
    """卸载序列（可逆：随时 sc stop + sc delete 撤掉）。"""
    return [
        (["sc", "stop", service], "停止驱动"),
        (["sc", "delete", service], "删除驱动服务"),
    ]


def run_commands(cmds, timeout=60, runner=None):
    """依次执行命令列表，返回 [(说明, ok, 输出)]。runner 可注入以便测试。"""
    results = []
    run = runner or _run_cmd
    for argv, desc in cmds:
        ok, out = run(argv, timeout)
        results.append((desc, ok, out))
    return results


def _copy_file(argv):
    """`copy /Y 源 目标` 的 Python 实现。"""
    # 只丢已知开关：路径本身可能以 / 开头（测试夹具、WSL 挂载），不能一律过滤
    switches = ("/y", "/-y", "/v", "/b", "/a", "/d")
    args = [one for one in argv[1:] if one.lower() not in switches]
    if len(args) < 2:
        return False, "copy 参数不完整：%s" % " ".join(argv)
    src, dst = args[0], args[-1]
    try:
        folder = os.path.dirname(dst)
        if folder:
            os.makedirs(folder, exist_ok=True)
        shutil.copyfile(src, dst)
    except OSError as exc:
        return False, "复制失败：%s" % exc
    return True, "已复制到 %s" % dst


def _run_cmd(argv, timeout=60):
    # copy / move / del 是 cmd.exe 的**内建命令**，不是可执行文件：
    # subprocess 直接调会抛 WinError 2。真机上就是这么把复制驱动静默失败的 ——
    # 服务建了、文件没到、sc start 报 1302/2，看起来像「驱动装不上」。
    head = (argv[0] if argv else "").lower()
    if head == "copy":
        return _copy_file(argv)
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                           errors="replace")
    except FileNotFoundError:
        return False, "找不到命令 %s" % head
    except Exception as exc:                           # noqa: BLE001
        return False, str(exc)
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    return p.returncode == 0, out


def load_from_dir(dll_dir):
    """从指定目录载入 wpcap.dll（连同同目录的 Packet.dll）。返回 (lib, 说明)。"""
    if sys.platform != "win32":
        return None, "非 Windows"
    path = os.path.join(dll_dir, "wpcap.dll")
    if not os.path.isfile(path):
        return None, "目录里没有 wpcap.dll：%s" % dll_dir
    added = None
    try:
        if hasattr(os, "add_dll_directory"):           # Py3.8+：优先用它
            added = os.add_dll_directory(dll_dir)
        lib = ctypes.WinDLL(path, use_last_error=True)
    except OSError as exc:
        if added is not None:
            added.close()
        return None, "载入失败：%s" % exc
    # 复用 load() 里的原型声明
    _declare(lib)
    return (lib, "已从 %s 载入" % dll_dir) if added is None else (lib, "已从 %s 载入" % dll_dir)


def _declare(lib):
    """给一个已载入的 wpcap 句柄声明原型（load() 与 load_from_dir() 共用）。"""
    lib.pcap_findalldevs.argtypes = [ctypes.POINTER(ctypes.POINTER(_PcapIf)),
                                     ctypes.c_char_p]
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
    # 收包：扫描网段与「能不能收到对方回帧」的诊断都要它
    lib.pcap_next_ex.argtypes = [ctypes.c_void_p,
                                 ctypes.POINTER(ctypes.POINTER(_PcapPkthdr)),
                                 ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte))]
    lib.pcap_next_ex.restype = ctypes.c_int
    return lib
