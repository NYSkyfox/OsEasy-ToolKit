# -*- coding: utf-8 -*-
"""教师机 IP 发现（7777 教师端广播）——全局能力，供任意功能复用。

监听 7777 上的 `teacherip` 广播，按 `skin/core.conf` 的 `/channel/N/`（掩码 `1<<N`）过滤，
返回教师机 IP。调用方只关心三件事：谁、怎么过滤、怎么取消。

实现上要照顾的几点：

* **频道不匹配要说清楚**：多教室环境下容易收到别的班广播。所有听到的广播都记进
  `seen`，超时时区分"一条没收到"（timeout）与"收到了但频道不对"（channel_mismatch），
  并把实际频道列出来，不用靠猜。
* **绑定失败要带原因**：区分 bind 失败与超时，把 OSError 原文带回去。
* **可提前取消**：支持 `stop_evt`，界面关闭页签能立刻收工，不用等满超时。
* **只接受局域网源地址**：默认开启（避免把本机回环当教师端），做成参数便于自测。
* **SO_REUSEADDR**：Windows 上不设它就无法与正在运行的学生端同时绑定 7777，
  设了又可能"抢占"投递。默认开，并在描述里说明，同时允许关掉。

对外暴露：`parse_teacherip` / `read_channel` / `resolve_channel` 三个纯函数，
以及一个阻塞查询 `find_teacher`。
"""
from __future__ import annotations

import json
import os
import re
import socket
import time

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.core import channel as CHANNEL

PORT = 7777
MSG_ID = "teacherip"
RECV_BUFFER = 4096
_POLL = 0.4                      # 单次 recv 超时的兜底值（实际取「可调间隔」）


def _poll_timeout():
    """单次 recv 超时（秒），决定 stop_evt 的响应速度；可在「间隔设置」里改。"""
    try:
        from oseasy_toolkit.features.preferences import timing
        return timing.get("teacher_finder.poll_s")
    except Exception:            # noqa: BLE001 - 配置坏了也不该让监听起不来
        return _POLL

# 学生端默认安装位置（core.conf 在 <安装目录>/skin/ 下）
INSTALL_DIRS = OSPATHS.DEFAULT_INSTALL_DIRS
CHANNEL_RE = re.compile(r"/channel/(\d+)/")

# find_teacher 的 reason 取值
REASON_OK = "ok"
REASON_TIMEOUT = "timeout"
REASON_MISMATCH = "channel_mismatch"
REASON_BIND = "bind_error"
REASON_STOPPED = "stopped"

REASON_TEXT = {
    REASON_OK: "已获取",
    REASON_TIMEOUT: "超时，没有收到任何广播",
    REASON_MISMATCH: "收到了广播，但频道都不匹配",
    REASON_BIND: "无法监听端口",
    REASON_STOPPED: "已取消",
}


def is_lan_ip(ip):
    """私有/链路本地地址判断；回环与公网都返回 False。"""
    if not ip or not isinstance(ip, str):
        return False
    if ip.startswith("127.") or ip == "::1":
        return False
    parts = ip.split(".")
    if len(parts) != 4:
        return False
    try:
        a, b = int(parts[0]), int(parts[1])
    except ValueError:
        return False
    if a == 10 or (a == 192 and b == 168) or (a == 169 and b == 254):
        return True
    if a == 172 and 16 <= b <= 31:
        return True
    return False


def parse_teacherip(data, expected_channel=None):
    """解析一条 7777 报文；不是 teacherip 或频道不匹配时返回 None。

    expected_channel 是**掩码值**（core.conf 里 /channel/N/ 对应 1<<N）。
    报文里没有 channel 字段时不过滤。

    返回里的 `channel` 是报文原值（掩码），`channel_no` 是换算出的频道号
    （掩码不是单一一位时给 None），`channel_text` 是可直接显示的文本 ——
    界面别再把掩码当频道号念（1.42.0）。
    """
    if isinstance(data, bytes):
        try:
            text = data.decode("utf-8", "replace").strip()
        except Exception:
            return None
    else:
        text = (data or "").strip()
    if not text:
        return None
    try:
        obj = json.loads(text)
    except ValueError:
        return None
    if not isinstance(obj, dict) or obj.get("msg_id") != MSG_ID:
        return None
    tip = obj.get("teacher_ip")
    if not isinstance(tip, str) or not tip.strip():
        return None
    channel = obj.get("channel")
    matched = True
    if expected_channel is not None and channel is not None:
        try:
            matched = int(channel) == int(expected_channel)
        except (TypeError, ValueError):
            matched = True
    if not matched:
        return None
    return {"teacher_ip": tip.strip(),
            "channel": channel,
            "channel_no": CHANNEL.channel_of(channel),
            "channel_text": CHANNEL.describe(channel),
            "raw": obj}


def read_channel(student_dir=None):
    """从 skin/core.conf 读频道：/channel/N/ -> {"n": N, "mask": 1 << N, "path": p}。"""
    candidates = []
    if student_dir:
        candidates.append(os.path.join(student_dir, "skin", "core.conf"))
    else:
        for base in INSTALL_DIRS:
            candidates.append(os.path.join(base, "skin", "core.conf"))
    for conf in candidates:
        if not os.path.isfile(conf):
            continue
        try:
            with open(conf, "r", encoding="utf-8", errors="replace") as fh:
                content = fh.read()
        except OSError:
            continue
        found = CHANNEL_RE.search(content)
        if found:
            n = int(found.group(1))
            return {"n": n, "mask": 1 << n, "path": conf}
    return None


class FindResult(object):
    """一次发现的结果。ip 为空时 reason 说明原因，seen 里是听到的所有广播。"""

    def __init__(self, ip=None, channel=None, source=None, reason=REASON_TIMEOUT,
                 elapsed=0.0, seen=None, raw=None, port=PORT, error=None):
        self.ip = ip
        self.channel = channel
        self.source = source
        self.reason = reason
        self.elapsed = elapsed
        self.seen = list(seen or [])
        self.raw = raw
        self.port = port
        self.error = error

    @property
    def ok(self):
        return bool(self.ip)

    @property
    def reason_text(self):
        return REASON_TEXT.get(self.reason, self.reason)

    def to_dict(self):
        return {"ok": self.ok, "ip": self.ip, "channel": self.channel,
                "source": self.source, "reason": self.reason,
                "reason_text": self.reason_text, "elapsed": round(self.elapsed, 2),
                "port": self.port, "seen": self.seen,
                "error": self.error}

    def describe(self):
        """中文说明；失败时把"听到了什么"一并交代清楚。"""
        if self.ok:
            text = "教师机 %s" % self.ip
            if self.channel is not None:
                text += "（%s）" % CHANNEL.describe(self.channel)
            if self.source:
                text += "，广播来自 %s" % self.source
            return "%s，耗时 %.1f 秒" % (text, self.elapsed)
        lines = ["未取到教师机 IP：%s（%.1f 秒）" % (self.reason_text, self.elapsed)]
        if self.error:
            lines.append("  错误：%s" % self.error)
        if self.seen:
            chans = []
            for item in self.seen:
                tag = CHANNEL.describe(item.get("channel"), with_mask=False)
                if tag not in chans:
                    chans.append(tag)
            lines.append("  共听到 %d 条广播，来自 %s；频道 %s"
                         % (len(self.seen),
                            ", ".join(sorted(set(i.get("src") or "" for i in self.seen))) or "?",
                            ", ".join(chans) or "未知"))
            lines.append("  提示：把「频道」设成实际频道值，或不勾选「只接受本机频道」再试")
        elif self.reason == REASON_TIMEOUT:
            lines.append("  提示：确认教师端在线、与本机同网段；教师端不发广播时此功能无效")
        return "\n".join(lines)


def find_teacher(timeout=8.0, port=PORT, expected_channel=None, stop_evt=None,
                 require_lan=True, reuse=True, on_event=None, match_first=True):
    """阻塞监听 7777，返回 FindResult。

    timeout 秒内持续收。expected_channel 为掩码值或 None（不过滤）。
    match_first=True（默认）命中即返回 —— 「快速拿到教师机 IP」用这个；
    match_first=False 收满整段窗口再返回，seen 里是这段时间听到的全部广播 ——
    「一共有几台教师机」这种统计必须用它，否则永远只数到 1。
    stop_evt（threading.Event）置位后可提前结束，返回 reason=stopped。
    on_event(kind, payload) 可选，用于把"听到了 X"实时喂给界面。
    """
    emit = on_event or (lambda kind, data: None)
    start = time.time()
    deadline = start + float(timeout or 0)
    seen = []
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        if reuse:
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            except OSError:
                pass
        try:
            sock.bind(("0.0.0.0", int(port)))
        except OSError as exc:
            return FindResult(reason=REASON_BIND, elapsed=time.time() - start,
                              port=port, error="%s（端口可能被学生端占用）" % exc)
        emit("bind", {"port": port})
        while True:
            if stop_evt is not None and stop_evt.is_set():
                return FindResult(reason=REASON_STOPPED, elapsed=time.time() - start,
                                  seen=seen, port=port)
            left = deadline - time.time()
            if left <= 0:
                break
            sock.settimeout(min(_poll_timeout(), max(0.05, left)))
            try:
                data, addr = sock.recvfrom(RECV_BUFFER)
            except socket.timeout:
                continue
            except OSError as exc:
                return FindResult(reason=REASON_BIND, elapsed=time.time() - start,
                                  seen=seen, port=port, error=str(exc))
            src = addr[0] if addr else ""
            if require_lan and not is_lan_ip(src):
                emit("skip", {"src": src, "why": "非局域网源地址"})
                continue
            parsed = parse_teacherip(data)
            if parsed is None:
                emit("skip", {"src": src, "why": "不是 teacherip 报文"})
                continue
            item = {"src": src, "channel": parsed["channel"],
                    "teacher_ip": parsed["teacher_ip"],
                    "t": round(time.time() - start, 3)}
            seen.append(item)
            emit("heard", item)
            matched = parse_teacherip(data, expected_channel=expected_channel)
            if matched is not None and match_first:
                return FindResult(ip=matched["teacher_ip"],
                                  channel=matched["channel"], source=src,
                                  reason=REASON_OK, elapsed=time.time() - start,
                                  seen=seen, raw=matched["raw"], port=port)
        # 收满窗口模式：听到过就报 ok（具体几台看 seen），没听到再区分
        # 「一条都没有」与「有广播但频道不匹配」——后者对现场排查很重要
        if seen and not match_first:
            first = seen[0]
            return FindResult(ip=first.get("teacher_ip") or first.get("src"),
                              channel=first.get("channel"), source=first.get("src"),
                              reason=REASON_OK, elapsed=time.time() - start,
                              seen=seen, port=port)
        reason = REASON_MISMATCH if seen else REASON_TIMEOUT
        return FindResult(reason=reason, elapsed=time.time() - start,
                          seen=seen, port=port)
    finally:
        try:
            sock.close()
        except OSError:
            pass


def resolve_channel(mode="auto", manual=None, student_dir=None):
    """把界面上的"频道选择"翻译成 expected_channel（**一律是掩码**）。

    mode: auto=读 core.conf；off=不过滤；channel=manual 是**频道号**；
          mask=manual 是掩码原值（只给调试、对抓包用）。
    返回 (expected_channel|None, 说明文本)。

    1.42.0 起界面入口改成填频道号：用户面对的是「频道 2」，不是「掩码 4」。
    """
    if mode == "off":
        return None, "不按频道过滤（接受任意频道的广播）"
    if mode == "channel":
        channel = CHANNEL.parse_channel(manual)
        mask = CHANNEL.mask_of(channel)
        return mask, "只接受频道 %d（掩码 %d）的广播（手动指定）" % (channel, mask)
    if mode == "mask":
        try:
            value = int(manual)
        except (TypeError, ValueError):
            raise ValueError("频道掩码必须是整数（如 8 对应频道 3）")
        if value <= 0:
            raise ValueError("频道掩码必须大于 0")
        return value, "只接受掩码 %d 的广播（%s，手动指定）" % (
            value, CHANNEL.describe(value, with_mask=False))
    found = read_channel(student_dir)
    if found is None:
        return None, "没读到 core.conf，不按频道过滤"
    return found["mask"], "本机频道 %d（掩码 %d），只接受它的广播" % (
        found["n"], found["mask"])
