# -*- coding: utf-8 -*-
"""网络辅助：主机/目标列表解析（纯标准库，不做网络 IO）。

UDP 收发统一走 core/transport.py；TCP 帧读取已随 R24 的重同步需求移除
（原 udp_request / FrameReader / tcp_connect / format_hostport 全项目零调用）。
"""
from __future__ import annotations

import re


def parse_hostport(text, default_port=0):
    """'host:port' -> (host, int port)；无端口时用 default_port。"""
    text = (text or "").strip()
    if not text:
        raise ValueError("empty address")
    if ":" in text:
        host, port = text.rsplit(":", 1)
        return host, int(port)
    return text, int(default_port)


def _valid_ipv4(text):
    parts = (text or "").split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        if not part.isdigit():
            return False
        if not 0 <= int(part) <= 255:
            return False
    return True


def _expand_token(token):
    """展开单个 token；支持 10.0.0.5-9 与 10.0.0.5-10.0.0.9 两种范围。"""
    if "-" in token and "." in token:
        head, _, tail = token.rpartition("-")
        if tail.isdigit() and _valid_ipv4(head):
            start, end = int(head.rsplit(".", 1)[1]), int(tail)
            if 0 <= end <= 255:
                if start > end:
                    start, end = end, start
                prefix = head.rsplit(".", 1)[0]
                return ["%s.%d" % (prefix, i) for i in range(start, end + 1)]
        if _valid_ipv4(head) and _valid_ipv4(tail):
            hp, tp = head.split("."), tail.split(".")
            if hp[:3] == tp[:3]:
                start, end = int(hp[3]), int(tp[3])
                if start > end:
                    start, end = end, start
                prefix = ".".join(hp[:3])
                return ["%s.%d" % (prefix, i) for i in range(start, end + 1)]
    return [token]


def parse_targets(text):
    """解析批量目标列表（保序去重）。

    规则：
      * 分隔符：逗号 / 分号 / 空白 / 换行
      * 范围：末段简写 192.168.1.10-20，或整段 192.168.1.10-192.168.1.20
      * 范围倒序自动翻转；重复目标只保留第一次
      * 只接受主机/IP，不含端口（端口由调用方的 port 参数统一指定）
    """
    if isinstance(text, (list, tuple)):
        tokens = [str(t) for t in text]
    else:
        tokens = [t for t in re.split(r"[,;\s]+", str(text or "")) if t]
    out, seen = [], set()
    for token in tokens:
        for host in _expand_token(token):
            if host not in seen:
                seen.add(host)
                out.append(host)
    return out

# ---------------------------------------------------------------------------
# IPv4 过滤（抓包用：单 IP / CIDR / 范围 / ! 排除）
# ---------------------------------------------------------------------------
def ipv4_to_int(text):
    """'1.2.3.4' -> int；非法返回 None。"""
    parts = (text or "").strip().split(".")
    if len(parts) != 4:
        return None
    value = 0
    for part in parts:
        if not part.isdigit() or (len(part) > 1 and part[0] == "0" and part != "0"):
            return None
        n = int(part)
        if n > 255:
            return None
        value = (value << 8) | n
    return value


def int_to_ipv4(value):
    """int -> '1.2.3.4'（越界按 32 位截断）。"""
    value = int(value) & 0xFFFFFFFF
    return "%d.%d.%d.%d" % ((value >> 24) & 255, (value >> 16) & 255,
                            (value >> 8) & 255, value & 255)


def _mask_of(bits):
    """CIDR 前缀长度 -> 掩码整数。"""
    if bits <= 0:
        return 0
    return (0xFFFFFFFF << (32 - bits)) & 0xFFFFFFFF


class IpFilter(object):
    """IPv4 过滤器：任意一端命中即算匹配（抓包要的是"这台机器的流量"）。

    语法（逗号 / 分号 / 空白分隔，可混用）：
      10.13.0.66                单个 IP
      10.13.0.0/24              CIDR 网段
      10.13.0.5-20              末段范围
      10.13.0.5-10.13.0.20      整段范围
      !10.13.0.1                排除（可与其他规则共存）

    语义（matches(src, dst) 是抓包用的判断）：
      * 排除规则优先：**任一端**命中排除规则就丢弃（不能因为另一端没被排除就放行）；
      * 允许规则：有允许规则时，**任一端**命中任一允许规则才放行；
      * 只有排除规则 -> 除排除的其余都放行；空规则 -> 全部放行。
    """

    def __init__(self, spec=None):
        self._allow = []
        self._deny = []
        self._raw = []
        if spec:
            self.extend(spec)

    # ---- 构造
    def extend(self, spec):
        """解析并追加规则（非法 token 抛 ValueError，提示带原文）。"""
        if spec is None:
            return self
        if isinstance(spec, (list, tuple)):
            tokens = [str(t) for t in spec]
        else:
            tokens = [t for t in re.split(r"[,;\s]+", str(spec)) if t]
        for token in tokens:
            self.add(token)
        return self

    def add(self, token):
        token = (token or "").strip()
        if not token:
            return self
        deny = token.startswith("!")
        body = token[1:].strip() if deny else token
        rule = self._parse_rule(body)
        (self._deny if deny else self._allow).append(rule)
        self._raw.append(("!" if deny else "") + body)
        return self

    @staticmethod
    def _parse_rule(body):
        if "/" in body:
            net, _, bits = body.partition("/")
            base = ipv4_to_int(net)
            if base is None or not bits.strip().isdigit():
                raise ValueError("无效的 CIDR 规则：%r" % body)
            prefix = int(bits)
            if not 0 <= prefix <= 32:
                raise ValueError("CIDR 前缀需在 0..32：%r" % body)
            mask = _mask_of(prefix)
            return base & mask, mask
        if "-" in body:
            head, _, tail = body.rpartition("-")
            start = ipv4_to_int(head)
            if start is None:
                raise ValueError("无效的 IP 范围：%r" % body)
            if tail.strip().isdigit():
                last = int(tail)
                if not 0 <= last <= 255:
                    raise ValueError("范围末段需在 0..255：%r" % body)
                end = (start & 0xFFFFFF00) | last
            else:
                end = ipv4_to_int(tail)
                if end is None:
                    raise ValueError("无效的 IP 范围：%r" % body)
            if start > end:
                start, end = end, start
            span = end - start + 1
            if bin(start ^ end).count("1") or (span & (span - 1)):
                # 不是 2 的幂对齐块：拆成单 IP 列表（最多 4096 个，避免误输大范围卡死）
                if span > 4096:
                    raise ValueError("IP 范围过大（%d 个），请改用 CIDR：%r" % (span, body))
                return ("range", start, end)
            bits = 32 - (span.bit_length() - 1)
            mask = _mask_of(bits)
            return start & mask, mask
        value = ipv4_to_int(body)
        if value is None:
            raise ValueError("无效的 IP / 网段规则：%r（示例：10.13.0.66 / "
                             "10.13.0.0/24 / 10.13.0.5-20 / !10.13.0.1）" % body)
        return value, 0xFFFFFFFF

    # ---- 查询
    def __bool__(self):
        return bool(self._allow or self._deny)

    __nonzero__ = __bool__

    @property
    def allow_count(self):
        return len(self._allow)

    @property
    def deny_count(self):
        return len(self._deny)

    def describe(self):
        """给界面/日志用的一行说明。"""
        if not self:
            return "全部 IP"
        return ", ".join(self._raw)

    @staticmethod
    def _hit(rule, value):
        if rule[0] == "range":
            return rule[1] <= value <= rule[2]
        base, mask = rule
        return (value & mask) == base

    def denied(self, ip):
        """该 IP 是否被排除规则命中。"""
        if not self._deny:
            return False
        value = ipv4_to_int(ip)
        if value is None:
            return True                     # 解析不出的地址一律当"被排除"
        for rule in self._deny:
            if self._hit(rule, value):
                return True
        return False

    def allowed(self, ip):
        """该 IP 是否落在允许集合里（没有允许规则时恒真）。"""
        if not self._allow:
            return True
        value = ipv4_to_int(ip)
        if value is None:
            return False
        for rule in self._allow:
            if self._hit(rule, value):
                return True
        return False

    def match(self, ip):
        """单个 IP 是否在范围内（无规则恒真；被排除的恒假）。"""
        if not self:
            return True
        return self.allowed(ip) and not self.denied(ip)

    def matches(self, src, dst):
        """一条连接是否放行：排除优先（任一端被排除即丢），其次允许（任一端命中即抓）。"""
        if not self:
            return True
        if self.denied(src) or self.denied(dst):
            return False
        return self.allowed(src) or self.allowed(dst)

def prefix_to_mask(bits):
    """CIDR 前缀 -> 点分掩码字符串（24 -> '255.255.255.0'）。"""
    bits = int(bits)
    if not 0 <= bits <= 32:
        raise ValueError("前缀长度需在 0..32：%r" % (bits,))
    return int_to_ipv4(_mask_of(bits))


def mask_to_prefix(mask):
    """点分掩码 -> CIDR 前缀（'255.255.255.0' -> 24）；非法掩码抛 ValueError。

    掩码的 1 必须连续，否则 Windows/Linux 语义不一致，直接拒绝。
    """
    value = ipv4_to_int(mask)
    if value is None:
        raise ValueError("无效的子网掩码：%r" % (mask,))
    prefix = bin(value).count("1")
    if value != _mask_of(prefix):
        raise ValueError("子网掩码必须是连续的 1（如 255.255.255.0）：%r" % (mask,))
    return prefix


def network_address(ip, prefix):
    """ip/prefix 所在的网络地址（主机位清零）。"""
    value = ipv4_to_int(ip)
    if value is None:
        raise ValueError("无效的 IP：%r" % (ip,))
    return int_to_ipv4(value & _mask_of(int(prefix)))


def broadcast_address(ip, prefix):
    """ip/prefix 的广播地址（主机位全 1）。"""
    value = ipv4_to_int(ip)
    if value is None:
        raise ValueError("无效的 IP：%r" % (ip,))
    mask = _mask_of(int(prefix))
    return int_to_ipv4((value & mask) | (~mask & 0xFFFFFFFF))


def usable_hosts(prefix):
    """/prefix 下可分配的主机数（传统子网减 2；/31 与 /32 例外）。"""
    prefix = int(prefix)
    if prefix == 32:
        return 1
    if prefix == 31:
        return 2
    return max(0, (1 << (32 - prefix)) - 2)


def same_subnet(ip_a, ip_b, prefix):
    """两个 IP 是否在同一 /prefix 内。"""
    a = ipv4_to_int(ip_a)
    b = ipv4_to_int(ip_b)
    if a is None or b is None:
        return False
    mask = _mask_of(int(prefix))
    return (a & mask) == (b & mask)


def is_private_ipv4(ip):
    """是否私网地址（10/8、172.16/12、192.168/16）或链路本地 169.254/16。"""
    value = ipv4_to_int(ip)
    if value is None:
        return False
    first = (value >> 24) & 0xFF
    if first == 10:
        return True
    if first == 172 and 16 <= ((value >> 16) & 0xFF) <= 31:
        return True
    if first == 192 and ((value >> 16) & 0xFF) == 168:
        return True
    if first == 169 and ((value >> 16) & 0xFF) == 254:
        return True
    return False


def is_multicast_ipv4(ip):
    """是否组播地址（224.0.0.0/4，首段 224..239）。"""
    value = ipv4_to_int(ip)
    if value is None:
        return False
    return 224 <= ((value >> 24) & 0xFF) <= 239
