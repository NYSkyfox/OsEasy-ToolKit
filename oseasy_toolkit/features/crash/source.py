# -*- coding: utf-8 -*-
"""发送源地址：临时第二 IP 的生命周期（挑空闲 → 加 → 用 → 删）。

背景见 docs/analysis/scan-drop-rootcause.md §2.5：教师端按「对端 IP:0」登记会话，
同一 IP 的新连接会把旧连接踢掉。所以「崩溃教师端」如果继续用本机 IP 新建连接，
本机那台学生就会在教师端屏幕上显示掉线。换一个同网段的临时地址发送，被踢的是那个
幻影地址，本机会话不受影响。

这里只做三件事：

1. **挑一个空闲地址**：从本机所在网段的候选末尾往前找，先用 ARP 判活（有人应答就跳过）；
2. **加地址 / 删地址**：调 platform/alias.py 的两个 argv，失败按原样返回原因，不吞异常；
3. **可回滚**：`release()` 一定与 `ensure()` 用同一组参数，重复调用无害。

不做的事：不修改主地址、不改路由、不动网关；失败一律退回「用本机 IP 发送」，
让上层自己决定是否继续。
"""
from __future__ import annotations

import ipaddress

from oseasy_toolkit.core import net as NET
from oseasy_toolkit.features.discovery import arp as ARP
from oseasy_toolkit.platform import alias as ALIAS

#: 候选地址从网段末尾往前取这几个（避开 .1/.2/.254 之类的常见设备位）
CANDIDATE_OFFSETS = (250, 249, 251, 248, 247)


def _hosts_window(subnet, offsets=CANDIDATE_OFFSETS):
    """从 CIDR 里按 offsets 取候选地址（越界/网络号/广播号一律跳过）。"""
    out = []
    try:
        net = ipaddress.ip_network(subnet, strict=False)
    except (ValueError, TypeError):
        return out
    if net.prefixlen > 30:
        return out
    base = int(net.network_address)
    size = net.num_addresses
    for off in offsets:
        value = base + off
        if 0 < off < size - 1:
            out.append(str(ipaddress.IPv4Address(value)))
    return out


class SourceAddress(object):
    """一个「临时第二 IP」的生命周期。可注入 runner/prober 便于测试。"""

    def __init__(self, adapter="", ip="", prefix=None, on_log=None,
                 runner=None, prober=None, ifaces=None):
        self.adapter = (adapter or "").strip()
        self.ip = (ip or "").strip()
        self.prefix = prefix
        self.on_log = on_log or (lambda text, tag="info": None)
        self._run = runner or ALIAS.run
        self._probe = prober or self._arp_probe
        self._ifaces = ifaces or ARP.ifaces
        self.added = False

    # ---- 本机现状 --------------------------------------------------
    def interfaces(self):
        try:
            return list(self._ifaces() or [])
        except Exception:
            return []

    def local_ips(self):
        return [row.get("ip", "") for row in self.interfaces() if row.get("ip")]

    def current(self):
        """当前选中的网卡行（未指定时取默认路由那块）。"""
        rows = self.interfaces()
        if not rows:
            return None
        if self.adapter:
            for row in rows:
                if row.get("name") == self.adapter:
                    return row
        for row in rows:
            if row.get("gateway"):
                return row
        return rows[0]

    def subnet(self):
        row = self.current() or {}
        ip = row.get("ip") or ""
        bits = row.get("prefix") or self.prefix or ALIAS.DEFAULT_PREFIX
        if not ip:
            return ""
        return "%s/%d" % (ip, int(bits))

    # ---- 判活 ------------------------------------------------------
    def _arp_probe(self, ip):
        """ARP 判活：邻居表/主动请求都查不到 MAC 才算「没人用」。"""
        try:
            return ARP.resolve_mac(ip, self.adapter or None, timeout=1.0, ping=False)
        except Exception:
            return ""

    def is_free(self, ip):
        host = (ip or "").strip()
        if not host or host in self.local_ips():
            return False
        row = self.current() or {}
        if host == (row.get("gateway") or ""):
            return False
        return not bool(self._probe(host))

    def candidates(self):
        return _hosts_window(self.subnet())

    def pick(self):
        """挑第一个空闲候选；都不可用返回空串。"""
        for ip in self.candidates():
            if self.is_free(ip):
                return ip
        return ""

    # ---- 加/删 -----------------------------------------------------
    def resolve(self):
        """补齐 adapter / ip / prefix：手工指定优先，否则现挑一个。"""
        row = self.current()
        if row and not self.adapter:
            self.adapter = row.get("name") or ""
        if row and self.prefix is None:
            self.prefix = int(row.get("prefix") or ALIAS.DEFAULT_PREFIX)
        if not self.ip:
            self.ip = self.pick()
        return self.adapter, self.ip

    def ensure(self):
        """把地址加上；返回 (ok, ip, 说明)。已经加过就直接成功。"""
        if self.added and self.ip:
            return True, self.ip, "已存在"
        adapter, ip = self.resolve()
        if not adapter or not ip:
            return False, "", "没能挑到空闲地址（网段不可识别或候选都被占用）"
        if ip not in self.local_ips() and not self.is_free(ip):
            return False, ip, "候选地址 %s 已被占用" % ip
        argv = ALIAS.add_argv(adapter, ip, self.prefix or ALIAS.DEFAULT_PREFIX)
        self.on_log("加临时地址：%s" % " ".join(argv), "info")
        code, text = self._run(argv)
        if code != 0:
            return False, ip, "添加失败（exit=%s）：%s" % (code, text[:200])
        self.added = True
        return True, ip, (text[:200] or "ok")

    def release(self):
        """删掉自己加的地址；没加过就什么也不做。"""
        if not self.added or not self.ip:
            return True, "未添加，无需删除"
        argv = ALIAS.del_argv(self.adapter, self.ip, self.prefix or ALIAS.DEFAULT_PREFIX)
        self.on_log("删临时地址：%s" % " ".join(argv), "info")
        code, text = self._run(argv)
        if code == 0:
            self.added = False
        return code == 0, (text[:200] or ("ok" if code == 0 else "exit=%s" % code))

    def describe(self):
        root = self.subnet() or "（网段未知）"
        return "%s @ %s，将用 %s" % (self.adapter or "?", root,
                                       self.ip or "（未选）")


def same_subnet(ip_a, ip_b, prefix=24):
    """两个地址是否同网段（故意做成纯函数，便于单测）。"""
    if not ip_a or not ip_b:
        return False
    return NET.same_subnet(ip_a, ip_b, prefix)


__all__ = ["CANDIDATE_OFFSETS", "SourceAddress", "same_subnet"]