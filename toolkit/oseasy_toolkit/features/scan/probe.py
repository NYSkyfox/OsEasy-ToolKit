# -*- coding: utf-8 -*-
"""探测原语与证据分级：ICMP/TCP/9030/8045 单点探测、ARP 缓存读取、结果派生字段与中文说明。"""
from __future__ import annotations

import locale
import os
import re
import socket
import subprocess
import time

from oseasy_toolkit.features.udp import lisshelper as LISS
from oseasy_toolkit.features.udp import mmpc9030 as MMPC

DEFAULT_TIMEOUT = 0.7
DEFAULT_WORKERS = 64


# --------------------------------------------------------------------------
# 探测原语
# --------------------------------------------------------------------------
# RTT 取值：只认 "<数字>ms" 这个形状，不要求前面的英文单词。
# 中文 Windows 的 ping 输出是「时间<1ms」「时间=2ms」，旧正则写死了 time=，
# 于是永远匹配不到、延迟列恒为 0.0（用户报的「延迟不准」就是这个）。
_RTT_RE = re.compile(r"([=<])\s*(\d+(?:\.\d+)?)\s*ms", re.I)
_TTL_RE = re.compile(r"TTL[=:]\s*\d+", re.I)


def _ping_text(raw):
    """把 ping 的原始输出解成文本。

    中文 Windows 的控制台输出是 cp936(GBK)，照 utf-8 硬解会把「时间」这两个字
    变成替换符；虽然 rtt 取值已经不依赖中文，但留着乱码会误导排查，所以按
    当前首选编码解码，失败再退回 GBK。
    """
    for enc in (locale.getpreferredencoding(False), "gbk", "utf-8"):
        if not enc:
            continue
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def ping(host, timeout=DEFAULT_TIMEOUT):
    """系统 ping，返回 RTT 毫秒或 None。

    "<1ms"（本机同网段最常见）按 0.0 返回，展示层会写成 "<1"，
    不会伪造一个精确的亚毫秒数值。
    """
    if os.name == "nt":
        cmd = ["ping", "-n", "1", "-w", str(max(200, int(timeout * 1000))), host]
    else:
        cmd = ["ping", "-c", "1", "-W", str(max(1, int(round(timeout)))), host]
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=timeout + 1.5)
    except Exception:
        return None
    if p.returncode != 0:
        return None
    text = _ping_text(p.stdout or b"")
    m = _RTT_RE.search(text)
    if m:
        try:
            value = float(m.group(2))
        except ValueError:
            value = 0.0
        # 「<1ms」是"小于 1 毫秒"，不是一个测出来的 1.0：按 0.0 返回，
        # 展示层写成 "<1"，不要伪造位数。
        return 0.0 if m.group(1) == "<" else value
    # 拿不到具体数值：靠 TTL 判定确实有应答（部分精简版 ping 不打印时延）
    return 0.0 if _TTL_RE.search(text) else None


def tcp_open(host, port, timeout=0.4):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, int(port)))
        return True
    except Exception:
        return False
    finally:
        try:
            s.close()
        except OSError:
            pass


def probe_mmpc(host, port=9030, timeout=0.45, on_error=None):
    """9030 探 desktop-type；有回包返回文本，否则 None。

    on_error(str) 可选：发包失败（权限/网卡/广播未开等）时回调，
    让调用方能区分「发包失败」与「目标不在网」。
    """
    res = MMPC.send_one(host, port, {"type": "desktop-type"},
                        timeout=timeout, want_reply=True, drain=False)
    if res["replies"]:
        return res["replies"][0]["text"].strip()
    if res.get("error") and on_error is not None:
        try:
            on_error(res["error"])
        except Exception:                                     # noqa: BLE001
            pass
    return None


def probe_liss(host, port=8045, timeout=0.45, on_error=None):
    """8045 探 check-liss-sdk；语义同 probe_mmpc（含 on_error 回调）。"""
    res = LISS.send_one(host, port, {"type": "check-liss-sdk"},
                        timeout=timeout, want_reply=True, drain=False)
    if res["replies"]:
        return res["replies"][0]["text"].strip()
    if res.get("error") and on_error is not None:
        try:
            on_error(res["error"])
        except Exception:                                     # noqa: BLE001
            pass
    return None


# --------------------------------------------------------------------------
# ARP 缓存
# --------------------------------------------------------------------------
def arp_table():
    table = {}
    if os.name == "nt":
        try:
            txt = subprocess.check_output(["arp", "-a"], stderr=subprocess.DEVNULL).decode("gbk", "replace")
        except Exception:
            return table
        for line in txt.splitlines():
            m = re.search(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]{11,17})\s+\w+", line)
            if m:
                table[m.group(1)] = m.group(2).upper().replace("-", ":")
        return table
    path = "/proc/net/arp"
    if os.path.isfile(path):
        with open(path, "r", errors="replace") as f:
            next(f, None)
            for line in f:
                parts = line.split()
                if len(parts) >= 6 and parts[3] != "00:00:00:00:00:00":
                    table[parts[0]] = parts[3].upper()
        return table
    try:
        txt = subprocess.check_output(["arp", "-an"], stderr=subprocess.DEVNULL).decode("utf-8", "replace")
    except Exception:
        return table
    for line in txt.splitlines():
        m = re.search(r"\((\d+\.\d+\.\d+\.\d+)\) at ([0-9a-f:]{17})", line)
        if m:
            table[m.group(1)] = m.group(2).upper()
    return table


# --------------------------------------------------------------------------
# 证据分级与中文说明
# --------------------------------------------------------------------------
MMPC_MEANING = {
    "vdi": "VDI 虚拟桌面",
    "non-vdi": "本地桌面（非 VDI）",
}

LISS_MEANING = {
    "success": "LissHelper 在运行，且能加载 LISS SDK",
    "failed": "LissHelper 在运行，但未加载 LISS SDK",
}


def explain_mmpc(text):
    """把 9030 回包内容翻成一句人话。"""
    text = (text or "").strip()
    if not text:
        return "9030 有应答"
    meaning = MMPC_MEANING.get(text.lower())
    if meaning:
        return "9030 应答 %s（%s）" % (text, meaning)
    return "9030 应答 %s（未收录的含义，原样保留）" % text


def explain_liss(text):
    """把 8045 回包内容翻成一句人话。"""
    text = (text or "").strip()
    if not text:
        return "8045 有应答"
    meaning = LISS_MEANING.get(text.lower())
    if meaning:
        return "8045 应答 %s（%s）" % (text, meaning)
    return "8045 应答 %s（未收录的含义，原样保留）" % text


TEACHER_EVIDENCE = "teacher"     # 证据键固定，端口号由 rec["ports"] 决定


def teacher_ports(rec):
    """返回已探测到开放的教师端端口号列表（升序）。

    历史上这里直接判断 ports 里有没有 "9003"，教师端端口一改（--teacher-port）
    证据链和说明文字就全部失效；端口号是探测参数、不是协议常量，所以按键判断
    改成按 ports 字典里的实际端口取值。
    """
    out = []
    for key in (rec.get("ports") or {}):
        try:
            out.append(int(key))
        except (TypeError, ValueError):
            continue
    return sorted(out)


def build_detail(rec):
    """把一条结果翻成可直接展示的中文说明。"""
    bits = []
    ev = rec.get("evidence") or []
    if "icmp" in ev:
        rtt = rec.get("rtt_ms")
        bits.append("ICMP 可达 %.1f ms" % rtt if rtt else "ICMP 可达")
    if rec.get("mmpc"):
        bits.append(explain_mmpc(rec["mmpc"]))
    if rec.get("liss"):
        bits.append(explain_liss(rec["liss"]))
    for port in teacher_ports(rec):
        bits.append("%d 可连接（该端口有服务在监听：教师端主通道）" % port)
    if not bits and "arp" in ev:
        bits.append("仅出现在本机 ARP 缓存里（目标可能屏蔽了 ICMP 与 UDP 探测）")
    if rec.get("probe_error"):
        # 部分探测发包失败：必须显式说明，别让人误判成「目标不在网」
        bits.append(rec["probe_error"])
    return " ｜ ".join(bits)


def label_of(rec):
    """人话类型标签。"""
    if rec.get("mmpc") or rec.get("liss") or (rec.get("ports") or {}):
        return "Os-Easy 终端"
    if "arp" in (rec.get("evidence") or []) and not (
            rec.get("mmpc") or rec.get("liss") or ("icmp" in (rec.get("evidence") or []))):
        return "仅 ARP"
    return "在线（未识别）"


def confidence_of(rec):
    if rec.get("mmpc") or rec.get("liss") or (rec.get("ports") or {}):
        return "高"
    if "icmp" in (rec.get("evidence") or []):
        return "中"
    return "低"


def derive_evidence(rec):
    """依据字段缺失时，从已有结果反推证据链（兼容旧缓存/外部构造的记录）。"""
    ev = []
    if rec.get("kind") == "arp":
        return ["arp"]
    if rec.get("mmpc"):
        ev.append("mmpc")
    if rec.get("liss"):
        ev.append("liss")
    if rec.get("ports"):
        ev.append(TEACHER_EVIDENCE)
    if rec.get("rtt_ms") is not None:
        ev.append("icmp")
    if not ev and (rec.get("detail") or "").strip():
        ev.append("icmp")
    return ev


def finalize(rec):
    """补齐 label / confidence / evidence / detail 派生字段。"""
    rec["evidence"] = list(rec.get("evidence") or derive_evidence(rec))
    rec["label"] = label_of(rec)
    rec["confidence"] = confidence_of(rec)
    rec["detail"] = build_detail(rec)
    return rec
