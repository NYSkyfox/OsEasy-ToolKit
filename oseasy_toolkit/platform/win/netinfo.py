# -*- coding: utf-8 -*-
"""Windows 网卡枚举：GetAdaptersAddresses 主路径 + getmac/netsh 退路。

## 为什么要有这一层

上层（抓包选卡、ARP 欺骗的网卡选择、Npcap 设备名拼装）真正要的是「一块网卡叫什么、
GUID 是多少、MAC/IP/前缀/网关是什么、是不是虚拟卡」这一组**结构化事实**，
而不是 netsh 的中文表格文本。GetAdaptersAddresses 一次调用就把这些全给出来（含
网关），且不受系统语言影响，所以它是主路径；netsh 的 `show interfaces` / `show config`
只在拿不准的地方补一刀。

## 为什么要留退路

iphlpapi 在精简系统、被安全软件挂钩、或 WOW64 重定向异常时可能加载/调用失败。
此时退到 `getmac /v /fo csv`（名字 + MAC）+ `netsh interface ipv4 show interfaces`
（上下线状态）拼出一份**不完整但可用**的清单：IP 与网关留空。宁可缺字段，
也不要瞎猜一个错 IP —— 上层会用这些 IP 去选网段发包，猜错比没有更糟。

## 跨平台约定

本模块在 Linux 上 import 必须成功、调用要优雅降级（返回 [] + 中文原因），
这样开发机不装 Windows 也能跑通上层和解析函数的单测。因此 ctypes 结构体在模块加载时
只是纯 Python 声明，真正的 iphlpapi 绑定推迟到 is_windows() 为真时才做。
"""
from __future__ import annotations

import csv
import ctypes
import io
import re
import sys

from oseasy_toolkit.core import net as NET
from oseasy_toolkit.platform.win import netcfg

#: 地址族（ws2def.h）
AF_UNSPEC = 0
AF_INET = 2
AF_INET6 = 23

#: GetAdaptersAddresses 的 flags（iptypes.h）
GAA_FLAG_SKIP_ANYCAST = 0x0002
GAA_FLAG_SKIP_MULTICAST = 0x0004
GAA_FLAG_SKIP_DNS_SERVER = 0x0008
GAA_FLAG_INCLUDE_GATEWAYS = 0x0080

#: GetAdaptersAddresses 返回值：缓冲区不够时用它重试（winerror.h）
ERROR_BUFFER_OVERFLOW = 111

#: IfType：软件回环 / 隧道 —— 这两类不是我们要的「网卡」
IF_TYPE_SOFTWARE_LOOPBACK = 24
IF_TYPE_TUNNEL = 131

#: OperStatus：只有它就是「已连接」
IF_OPER_STATUS_UP = 1

#: DadState：3 = 地址重复（这种地址发出去会冲突，不能算数）
DAD_STATE_DUPLICATE = 3

#: 名字/描述里出现这些词就判定为虚拟网卡（虚拟网卡没有独立物理链路，抓包/发帧语义不同）
_VIRTUAL_WORDS = ("virtual", "vmware", "virtualbox", "hyper-v", "hyperv", "tap",
                  "loopback", "wsl", "vpn", "虚拟", "回环")

#: 最近一次 adapters() 为空的原因（正常返回时清空）
_reason = ""

_iphlpapi = None
_iphlpapi_error = ""


# ---------------------------------------------------------------- Win32 结构体
class _SOCKADDR_IN(ctypes.Structure):
    _fields_ = [
        ("sin_family", ctypes.c_uint16),
        ("sin_port", ctypes.c_uint16),
        ("sin_addr", ctypes.c_ubyte * 4),
        ("sin_zero", ctypes.c_ubyte * 8),
    ]


class _SOCKET_ADDRESS(ctypes.Structure):
    _fields_ = [
        ("lpSockaddr", ctypes.c_void_p),
        ("iSockaddrLength", ctypes.c_int),
    ]


class _IP_ADAPTER_UNICAST_ADDRESS(ctypes.Structure):
    pass


_IP_ADAPTER_UNICAST_ADDRESS._fields_ = [
    ("length", ctypes.c_uint32),
    ("flags", ctypes.c_uint32),
    ("next", ctypes.POINTER(_IP_ADAPTER_UNICAST_ADDRESS)),
    ("address", _SOCKET_ADDRESS),
    ("prefix_origin", ctypes.c_uint32),
    ("suffix_origin", ctypes.c_uint32),
    ("dad_state", ctypes.c_uint32),
    ("valid_lifetime", ctypes.c_uint32),
    ("preferred_lifetime", ctypes.c_uint32),
    ("lease_lifetime", ctypes.c_uint32),
    ("on_link_prefix_length", ctypes.c_uint8),
]


class _IP_ADAPTER_GATEWAY_ADDRESS(ctypes.Structure):
    pass


_IP_ADAPTER_GATEWAY_ADDRESS._fields_ = [
    ("length", ctypes.c_uint32),
    ("reserved", ctypes.c_uint32),
    ("next", ctypes.POINTER(_IP_ADAPTER_GATEWAY_ADDRESS)),
    ("address", _SOCKET_ADDRESS),
]


class _IP_ADAPTER_ADDRESSES(ctypes.Structure):
    """IP_ADAPTER_ADDRESSES_LH（Win Vista 及以后的布局），只声明到网关字段。

    宽度为什么全写成 c_uint32 / c_void_p：ctypes.c_ulong 在 Linux 上是 8 字节、
    Windows 上是 4 字节，DWORD 字段一旦跟着平台漂移，x64 上整张表就会错位——
    FriendlyName 和 PhysicalAddress 会读成乱码或空串，比直接失败更难查。
    所以这里把 32 位宽度写死，指针用具体 POINTER / c_void_p，让 LLP64 的对齐自然成立。
    """


_IP_ADAPTER_ADDRESSES._fields_ = [
    # union { ULONGLONG Alignment; struct { ULONG Length; IF_INDEX IfIndex; } }
    ("length", ctypes.c_uint32),
    ("if_index", ctypes.c_uint32),
    ("next", ctypes.POINTER(_IP_ADAPTER_ADDRESSES)),
    ("adapter_name", ctypes.c_char_p),          # PCHAR，形如 "{GUID}"
    ("first_unicast", ctypes.POINTER(_IP_ADAPTER_UNICAST_ADDRESS)),
    ("first_anycast", ctypes.c_void_p),
    ("first_multicast", ctypes.c_void_p),
    ("first_dns_server", ctypes.c_void_p),
    ("dns_suffix", ctypes.c_wchar_p),
    ("description", ctypes.c_wchar_p),          # 驱动描述，virtual 判定要它
    ("friendly_name", ctypes.c_wchar_p),        # 「以太网」「WLAN」
    ("physical_address", ctypes.c_ubyte * 8),   # MAX_ADAPTER_ADDRESS_LENGTH
    ("physical_address_length", ctypes.c_uint32),
    ("flags", ctypes.c_uint32),
    ("mtu", ctypes.c_uint32),
    ("if_type", ctypes.c_uint32),
    ("oper_status", ctypes.c_uint32),
    ("ipv6_if_index", ctypes.c_uint32),
    ("zone_indices", ctypes.c_uint32 * 16),
    ("first_prefix", ctypes.c_void_p),
    ("transmit_link_speed", ctypes.c_uint64),
    ("receive_link_speed", ctypes.c_uint64),
    ("first_wins_server", ctypes.c_void_p),
    ("first_gateway", ctypes.POINTER(_IP_ADAPTER_GATEWAY_ADDRESS)),
]


# ---------------------------------------------------------------- 平台与库加载
def is_windows() -> bool:
    """是否真的能调 Win32：既要平台名，也要 ctypes 有 windll（有些裁剪版没有）。"""
    return sys.platform.startswith("win") and hasattr(ctypes, "windll")


def _load_iphlpapi():
    """惰性绑定 iphlpapi.GetAdaptersAddresses；失败时记下原因并返回 None。

    为什么要惰性：Linux 上根本不存在 windll，模块加载期就去 WinDLL 会直接抛异常，
    整个包都会 import 不进去。
    """
    global _iphlpapi, _iphlpapi_error
    if _iphlpapi is not None:
        return _iphlpapi
    if _iphlpapi_error:
        return None
    if not is_windows():
        _iphlpapi_error = "非 Windows 系统（%s），没有 iphlpapi" % sys.platform
        return None
    try:
        lib = ctypes.WinDLL("iphlpapi.dll")
    except Exception as exc:                      # noqa: BLE001 - 任何加载失败都只能退路
        _iphlpapi_error = "加载 iphlpapi.dll 失败：%s" % exc
        return None
    try:
        func = lib.GetAdaptersAddresses
        func.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                         ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        func.restype = ctypes.c_uint32
    except Exception as exc:                      # noqa: BLE001
        _iphlpapi_error = "iphlpapi.GetAdaptersAddresses 签名绑定失败：%s" % exc
        return None
    _iphlpapi = lib
    return _iphlpapi


# ---------------------------------------------------------------- 小工具
def _norm_mac(text):
    """把任意写法的 MAC（aa-bb-.. / AA:BB:.. / aabb.ccdd.eeff）统一成 AA:BB:CC:DD:EE:FF。

    组播位（首字节最低位）和全 FF 由调用方判断是否过滤；这里只管格式。
    """
    raw = (text or "").strip()
    m = re.search(r"(?<![0-9A-Fa-f])([0-9A-Fa-f]{2}(?:[-:][0-9A-Fa-f]{2}){5})(?![0-9A-Fa-f])", raw)
    if not m:
        m = re.search(r"(?<![0-9A-Fa-f])([0-9A-Fa-f]{4}(?:\.[0-9A-Fa-f]{4}){2})(?![0-9A-Fa-f])", raw)
    if not m:
        return ""
    digits = re.sub(r"[^0-9A-Fa-f]", "", m.group(1)).upper()
    if len(digits) != 12:
        return ""
    return ":".join(digits[i:i + 2] for i in range(0, 12, 2))


def _is_group_mac(mac):
    """全 FF 广播或组播 MAC（01-00-5E / 01-80-C2 / 33-33 都属此类）。

    直接看首字节最低位：单播网卡永远是 0，比逐个前缀枚举更彻底，也不会漏新前缀。
    """
    if not mac:
        return True
    if mac == "FF:FF:FF:FF:FF:FF":
        return True
    try:
        return bool(int(mac.split(":")[0], 16) & 0x01)
    except (IndexError, ValueError):
        return True


def _is_virtual(*texts):
    """名字/描述里带虚拟化关键词就当虚拟卡（虚拟卡通常没有独立物理链路）。"""
    blob = " ".join([t or "" for t in texts]).lower()
    return any(word in blob for word in _VIRTUAL_WORDS)


def npf_device(guid: str) -> str:
    r"""由适配器 GUID 拼 Npcap 设备名 `\Device\NPF_{...}`。空输入给空串，便于上层判断。"""
    core = (guid or "").strip().strip("{}").strip().upper()
    if not core:
        return ""
    return "\\Device\\NPF_{%s}" % core


def reason() -> str:
    """最近一次 adapters() 返回空列表的中文原因；有结果时是空串。"""
    return _reason


# ---------------------------------------------------------------- ipconfig / arp 解析
_ADAPTER_WORDS = ("适配器", "adapter")
_TITLE_PREFIXES = ("无线局域网适配器", "以太网适配器", "未知适配器", "隧道适配器",
                   "wireless lan adapter", "ethernet adapter", "unknown adapter",
                   "tunnel adapter")


def _block_name(head):
    """从块首行「以太网适配器 以太网:」/「Ethernet adapter Ethernet:」取出网卡名。

    取名字而不是整行，是因为上层要拿它去拼 `netsh ... name=`，带「适配器」前缀会找不到卡。
    """
    text = (head or "").strip().rstrip(":：").strip()
    if not text:
        return ""
    low = text.lower()
    if not any(word in low for word in _ADAPTER_WORDS):
        return ""
    for prefix in _TITLE_PREFIXES:
        if low.startswith(prefix.lower()):
            return text[len(prefix):].strip()
    return text


def _split_label(line):
    """把 `   物理地址. . . . . . . . : AA-BB-...` 拆成 (标签, 值)。

    ipconfig 用点号做对齐填充，所以标签要去点、压空白后才能跟中英文字面量比对。
    """
    m = re.match(r"^\s*(.*?)\s*[:：]\s*(.*)$", line or "")
    if not m:
        return "", ""
    label = re.sub(r"\s+", " ", m.group(1).replace(".", " ")).strip()
    return label, m.group(2).strip()


_IPV4_RE = re.compile(r"(?<!\d)(\d{1,3}(?:\.\d{1,3}){3})(?!\d)")


def _first_ipv4(text):
    """取文本里第一个合法的点分 IPv4，没有就给空串。"""
    for m in _IPV4_RE.finditer(text or ""):
        parts = m.group(1).split(".")
        if all(0 <= int(p) <= 255 for p in parts):
            return m.group(1)
    return ""


def _mask_prefix(mask):
    """点分掩码转前缀长度；非连续掩码或空值返回 0（宁可 0 也不给个假前缀）。"""
    if not mask:
        return 0
    try:
        return int(NET.mask_to_prefix(mask))
    except (ValueError, TypeError):
        return 0


def _blocks(text):
    """把 ipconfig 输出切成「一个适配器一段」，每段第一行是标题。

    为什么不能只按空行切：真实 `ipconfig /all` 在**标题与字段之间也有空行**
    （「以太网适配器 以太网:」后面紧跟一个空行），纯空行切会把标题和字段拆成两段，
    结果每段都拿不到网卡名。所以先按空行粗切，再让「以冒号结尾且含适配器/adapter」
    的行开启新段，其余行并入当前段。
    """
    out = []
    cur = []
    for block in re.split(r"(?:\r?\n)\s*(?:\r?\n)+", text or ""):
        lines = [ln.rstrip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        head = lines[0].strip()
        is_title = bool(_block_name(head)) and head.endswith((":", "："))
        if is_title:
            if cur:
                out.append(cur)
            cur = list(lines)
        elif cur:
            cur.extend(lines)
        else:
            cur = list(lines)
    if cur:
        out.append(cur)
    return out


def parse_ipconfig(text: str) -> list[dict]:
    """解析 `ipconfig /all` → [{"name","mac","ip","prefix","gateway"}]。

    分块规则见 _blocks（标题行 + 其字段，标题与字段之间那个空行不能当段尾）。
    兼容中文（物理地址 / IPv4 地址 / 子网掩码 / 默认网关）与英文（Physical Address /
    IPv4 Address / Subnet Mask / Default Gateway）。

    两个坑：中文系统会把 APIPA 地址写成「自动配置 IPv4 地址」，那不是人工配置的地址，
    不能当成网卡 IP；地址值后面常跟「(首选)/(Preferred)」后缀，取 IP 必须靠正则而不是整值。
    """
    rows = []
    for lines in _blocks(text):
        name = _block_name(lines[0])
        mac = ip = gateway = mask = ""
        for line in lines[1:]:
            label, value = _split_label(line)
            if not label:
                continue
            low = label.lower()
            if "物理地址" in label or low.startswith("physical address"):
                if not mac:
                    mac = _norm_mac(value)
                continue
            if "子网掩码" in label or low.startswith("subnet mask"):
                if not mask:
                    mask = _first_ipv4(value)
                continue
            if "默认网关" in label or low.startswith("default gateway"):
                if not gateway:
                    gateway = _first_ipv4(value)
                continue
            # 「自动配置 IPv4 地址」(APIPA) 不是真实配置，跳过
            if "自动配置" in label or "autoconfiguration" in low:
                continue
            if "ipv4" in low and ("地址" in label or "address" in low):
                if not ip:
                    ip = _first_ipv4(value)
                continue
            if low in ("ip 地址", "ip address"):
                if not ip:
                    ip = _first_ipv4(value)
                continue
        if not (mac or ip):
            continue
        rows.append({"name": name, "mac": mac, "ip": ip,
                     "prefix": _mask_prefix(mask) if mask else 0,
                     "gateway": gateway})
    return rows


def parse_arp_a(text: str) -> list[dict]:
    """解析 Windows `arp -a` → [{"ip","mac","iface"}]。

    输出是「区块」结构：每个接口一行头（`接口: 192.168.1.5 --- 0x5` / `Interface: ...`），
    下面若干条表项，所以 iface 必须按出现顺序继承，不能全局取第一个。
    中英文都要吃：`接口:`/`Interface:`、`动态`/`dynamic`、`静态`/`static`。
    广播（全 FF）和组播（01-00-5E 等）不是主机，交给上层只会多算一个假设备，直接丢。
    """
    rows = []
    iface = ""
    for line in (text or "").splitlines():
        line = line.rstrip()
        if not line.strip():
            continue
        head = re.search(r"(?:接口|Interface)\s*[:：]\s*(\d{1,3}(?:\.\d{1,3}){3})",
                         line, re.I)
        if head:
            iface = head.group(1)
            continue
        m = re.match(r"^\s*(\d{1,3}(?:\.\d{1,3}){3})\s+(\S+)", line)
        if not m:
            continue
        mac = _norm_mac(m.group(2))
        if not mac or _is_group_mac(mac):
            continue
        rows.append({"ip": m.group(1), "mac": mac, "iface": iface})
    return rows


# ---------------------------------------------------------------- 主路径：iphlpapi
def _sockaddr_ipv4(sockaddr):
    """从 SOCKET_ADDRESS 取出 (family, IPv4 字符串)；非 IPv4 时字符串为空。"""
    if not sockaddr.lpSockaddr or sockaddr.iSockaddrLength < 8:
        return 0, ""
    family = ctypes.cast(sockaddr.lpSockaddr,
                         ctypes.POINTER(ctypes.c_uint16)).contents.value
    if family != AF_INET:
        return family, ""
    raw = ctypes.cast(sockaddr.lpSockaddr, ctypes.POINTER(_SOCKADDR_IN)).contents
    return family, "%d.%d.%d.%d" % tuple(raw.sin_addr)


def _pick_ipv4(node):
    """在一块网卡的 IPv4 地址里挑一个可用的，返回 (ip, prefix)。

    优先非 169.254（APIPA 说明没拿到 DHCP，用它算网段会扫空），其次跳过重复地址；
    全都没有就给 ("", 0)。
    """
    fallback = ("", 0)
    ptr = node.first_unicast
    guard = 0
    while ptr and guard < 64:
        guard += 1
        item = ptr.contents
        family, ip = _sockaddr_ipv4(item.address)
        if family == AF_INET and ip and ip != "0.0.0.0" and item.dad_state != DAD_STATE_DUPLICATE:
            prefix = int(item.on_link_prefix_length)
            if not ip.startswith("169.254."):
                return ip, prefix
            if not fallback[0]:
                fallback = (ip, prefix)
        ptr = item.next
    return fallback


def _struct_gateway(node):
    """取 FirstGatewayAddress 链上的第一个 IPv4 网关；没有给空串。"""
    ptr = node.first_gateway
    guard = 0
    while ptr and guard < 64:
        guard += 1
        item = ptr.contents
        family, ip = _sockaddr_ipv4(item.address)
        if family == AF_INET and ip:
            return ip
        ptr = item.next
    return ""


def _row_from_struct(node):
    """把一条 IP_ADAPTER_ADDRESSES 转成对外字典；不是「带 MAC 的非回环网卡」就返回 None。"""
    name = (node.friendly_name or "").strip()
    desc = (node.description or "").strip()
    guid_raw = node.adapter_name or b""
    if isinstance(guid_raw, bytes):
        guid = guid_raw.decode("ascii", "replace").strip()
    else:
        guid = str(guid_raw).strip()
    mac = ""
    length = int(node.physical_address_length)
    if 0 < length <= 8:
        mac = ":".join("%02X" % b for b in bytes(node.physical_address)[:length])
    loopback = (int(node.if_type) == IF_TYPE_SOFTWARE_LOOPBACK
                or "loopback" in (name + " " + desc).lower()
                or "回环" in (name + desc))
    # 没有 MAC 的卡（隧道 / 未启用 / 纯软件接口）对二层操作毫无意义，直接不要
    if not mac or mac == "00:00:00:00:00:00" or loopback:
        return None
    if int(node.if_type) == IF_TYPE_TUNNEL:
        return None
    ip, prefix = _pick_ipv4(node)
    return {
        "name": name,
        "guid": guid,
        "npf_device": npf_device(guid),
        "mac": mac,
        "ip": ip,
        "prefix": prefix,
        "gateway": _struct_gateway(node),
        "up": int(node.oper_status) == IF_OPER_STATUS_UP,
        "loopback": False,
        "virtual": _is_virtual(name, desc),
    }


def _adapters_iphlpapi():
    """主路径：一次 GetAdaptersAddresses 拿全部网卡（失败抛 RuntimeError）。"""
    lib = _load_iphlpapi()
    if lib is None:
        raise RuntimeError(_iphlpapi_error or "iphlpapi 不可用")
    flags = (GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST
             | GAA_FLAG_SKIP_DNS_SERVER | GAA_FLAG_INCLUDE_GATEWAYS)
    size = ctypes.c_uint32(0)
    code = lib.GetAdaptersAddresses(AF_UNSPEC, flags, None, None, ctypes.byref(size))
    if code not in (0, ERROR_BUFFER_OVERFLOW):
        raise RuntimeError("GetAdaptersAddresses 取缓冲长度失败（错误码 %d）" % code)
    buf = None
    for _ in range(3):                            # 两次探测之间可能插拔网卡，留两次重试
        need = max(int(size.value), 4096)
        buf = ctypes.create_string_buffer(need)
        size.value = need
        code = lib.GetAdaptersAddresses(AF_UNSPEC, flags, None, buf, ctypes.byref(size))
        if code == 0:
            break
        if code != ERROR_BUFFER_OVERFLOW:
            raise RuntimeError("GetAdaptersAddresses 调用失败（错误码 %d）" % code)
    else:
        raise RuntimeError("GetAdaptersAddresses 缓冲区反复不足")
    rows = []
    node = ctypes.cast(buf, ctypes.POINTER(_IP_ADAPTER_ADDRESSES))
    guard = 0
    while node:
        guard += 1
        if guard > 512:                           # 链表异常时不至于死循环
            break
        item = _row_from_struct(node.contents)
        if item is not None:
            rows.append(item)
        node = node.contents.next
    return rows


def _fill_from_netsh(rows):
    """结构体里缺 IP 或网关的卡，再问一次 netsh（这是权威的当前配置，含 DHCP 结果）。

    为什么按卡去问而不是全表扫：netsh 的 `show config` 必须带 name=，且中文系统的
    多网卡表格容易串行；逐卡单问虽慢一点，但结果一定归到对的卡上。
    """
    for row in rows:
        if row["gateway"] and row["ip"]:
            continue                              # 结构体已经给全了，不必再起进程
        try:
            code, text = netcfg.netsh("interface", "ipv4", "show", "config",
                                      "name=%s" % row["name"])
        except netcfg.NetcfgError:
            continue
        if code != 0:
            continue
        conf = netcfg.parse_config(text)
        if not row["gateway"] and conf.get("gateway"):
            row["gateway"] = conf["gateway"]
        if not row["ip"] and conf.get("ip"):
            row["ip"] = conf["ip"]
        if not row["prefix"]:
            if conf.get("prefix"):
                row["prefix"] = int(conf["prefix"])
            elif conf.get("mask"):
                row["prefix"] = _mask_prefix(conf["mask"])
    return rows


# ---------------------------------------------------------------- 退路：getmac + netsh
def _adapters_fallback():
    """iphlpapi 不可用时的退路：getmac 给名字/MAC，netsh 给在线状态。

    只填 name/mac/up：getmac 拿不到 IP，硬凑一个只能靠 ipconfig 文本猜，
    猜错的代价比空着大（上层会拿 IP 选网段）。
    返回 (rows, 退路说明)。
    """
    code, text = netcfg.run(["getmac", "/v", "/fo", "csv"], timeout=10)
    if code != 0 and not (text or "").strip():
        raise RuntimeError("getmac 返回码 %d 且无输出" % code)
    up_by_name = {}
    try:
        code_i, text_i = netcfg.netsh("interface", "ipv4", "show", "interfaces")
        if code_i == 0:
            for item in netcfg.parse_interfaces(text_i):
                up_by_name[item["name"]] = bool(item["connected"])
    except netcfg.NetcfgError:
        pass                                       # 拿不到状态就当未知（False），不阻断清单
    rows = []
    seen = set()
    reader = csv.reader(io.StringIO(text or ""))
    for rec in reader:
        if len(rec) < 3:
            continue
        mac = ""
        for cell in rec:
            mac = _norm_mac(cell)
            if mac:
                break
        if not mac or _is_group_mac(mac):
            continue
        name = (rec[0] or "").strip()
        if "loopback" in name.lower() or "回环" in name:
            continue
        key = (name, mac)
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "name": name,
            "guid": "",
            "npf_device": "",
            "mac": mac,
            "ip": "",
            "prefix": 0,
            "gateway": "",
            "up": up_by_name.get(name, False),
            "loopback": False,
            "virtual": _is_virtual(name),
        })
    return rows, "getmac /v /fo csv + netsh interface ipv4 show interfaces"


# ---------------------------------------------------------------- 对外主函数
def adapters() -> list[dict]:
    """列出带 MAC 的非回环网卡（物理卡与虚拟卡都给，虚拟卡带 virtual=True 标记）。

    字段见模块文档；未配置 IP 的卡 ip="" / prefix=0，不要当成 0.0.0.0/0。
    返回空列表时用 reason() 取中文原因 —— 上层直接把这句话显示出来，不让人猜。
    """
    global _reason
    if not is_windows():
        _reason = "网卡枚举只支持 Windows（当前系统：%s），本机没有 iphlpapi" % sys.platform
        return []
    try:
        rows = _adapters_iphlpapi()
    except Exception as exc:                      # noqa: BLE001 - 主路径任何失败都走退路
        primary_error = str(exc)
    else:
        if not rows:
            _reason = "GetAdaptersAddresses 调用成功，但没有带 MAC 的非回环网卡"
            return []
        _reason = ""
        return _fill_from_netsh(rows)
    try:
        rows, how = _adapters_fallback()
    except Exception as exc:                      # noqa: BLE001
        rows, how = [], "getmac/netsh 退路也失败：%s" % exc
    if rows:
        _reason = "GetAdaptersAddresses 不可用（%s），已退回 %s，IP 与网关为空" % (
            primary_error, how)
        return rows
    _reason = "GetAdaptersAddresses 不可用（%s）；%s" % (primary_error, how)
    return []


__all__ = ["is_windows", "adapters", "reason", "npf_device",
           "parse_arp_a", "parse_ipconfig"]
