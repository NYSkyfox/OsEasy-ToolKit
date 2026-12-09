# -*- coding: utf-8 -*-
"""UDP 收发总线：9030（MMPC）与 8045（LissHelper）共用一套发送/收包实现。

设计要点
--------
* want_reply=False 时发完立即返回，绝不空等（原 8045 固定空等 min(0.35, timeout)）；
* want_reply=True 且 drain=False：收到首包后只再留 grace 窗口收重复包；
  drain=True：保持「收满 timeout」的旧行为（GUI/CLI 依赖这个语义）；
* allow_broadcast=True 时才设 SO_BROADCAST（发广播地址必须显式打开）；
* send_to_many 只并发「主机之间」，同一主机内的报文顺序由调用方保证。
"""
from __future__ import annotations

import concurrent.futures
import socket
import threading
import time

# 单次最多收几条回包（够识别重复包/多角色应答，避免长尾等待）
MAX_REPLIES = 8
BATCH_WORKERS = 16

# --------------------------------------------------------------------------
# 结果分类（结果 dict 的 "kind" 键）
# --------------------------------------------------------------------------
#: 收到回包
KIND_OK = "ok"
#: 调用方没要求回包：不参与判定
KIND_NONE = ""
#: 目标端口没有监听（ICMP 端口不可达）
KIND_REFUSED = "refused"
#: 目标主机/网络不可达
KIND_UNREACH = "unreach"
#: 本机发不出去（网卡/权限/地址非法）
KIND_SEND = "send"
#: 发出去了但没有任何回应（可能被防火墙丢弃）
KIND_SILENT = "silent"

#: 认「端口不可达」的片段。同一个 ICMP 端口不可达，各家表述完全不同：
#: Windows 10054「远程主机强迫关闭了一个现有的连接」、10061「由于目标计算机
#: 积极拒绝，无法连接」，Linux ECONNREFUSED / ECONNRESET，中文英文还不一样。
#: 只认片段，认不出就当"不知道"，交给上层继续等，不做过度推断。
_REFUSED_MARKS = ("10054", "10061", "econnrefused", "econnreset",
                  "积极拒绝", "强迫关闭", "forcibly closed",
                  "connection refused", "connection reset")
#: 认「不可达」的片段（Windows 10051/10064/10065，Linux EHOSTUNREACH 等）
_UNREACH_MARKS = ("10051", "10064", "10065", "ehostunreach", "enetunreach",
                  "ehostdown", "unreachable", "no route to host",
                  "host is down", "不可达", "到主机的路由", "无法访问网络")


def error_kind(error):
    """把 socket 错误文本归类；认不出返回空串（= 不做结论）。

    只用于「这次一定连不上」的快速判定（例如投放 Agent 时目标机 9030 没有
    监听）：认出来就能立刻报错，认不出仍按老规矩等超时。
    """
    text = str(error or "").strip().lower()
    if not text:
        return ""
    for mark in _REFUSED_MARKS:
        if mark in text:
            return KIND_REFUSED
    for mark in _UNREACH_MARKS:
        if mark in text:
            return KIND_UNREACH
    return ""

def is_broadcast_target(host):
    """广播目标判断（简化）：255.255.255.255 或以 .255 结尾。

    只用于决定要不要开 SO_BROADCAST：带掩码的子网广播（例如 10.0.0.255/22）
    也按 .255 结尾命中；对普通单播目标开 SO_BROADCAST 无副作用，不会误伤。
    """
    text = (host or "").strip()
    return text == "255.255.255.255" or text.endswith(".255")


def _as_bytes(data):
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    return str(data).encode("utf-8")


def send_datagram(host, port, data, timeout=1.5, want_reply=False, drain=True,
                  grace=0.05, max_replies=MAX_REPLIES, allow_broadcast=False,
                  on_reply=None, probe_refusal=False):
    """发送一个 UDP 数据报，按需回收包。

    返回 dict（键固定）：host / port / payload(UTF-8 解码文本) / bytes(int) /
    sent(bool) / replies(list of {"from","text","hex"}) / error(str)。

    on_reply(entry, elapsed_ms) 为可选回调：每收到一条回包调用一次，
    elapsed_ms 是自本次发送起算的毫秒数（供 8045 记录首包时延）。
    """
    raw = _as_bytes(data)
    res = {"host": host, "port": int(port),
           "payload": raw.decode("utf-8", "replace"),
           "bytes": len(raw), "sent": False, "replies": [], "error": "",
           # kind：这次发送的结论分类（见文件头 KIND_*；""=不要求回包，未判定）
           "kind": KIND_NONE}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        if allow_broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        if probe_refusal and not allow_broadcast:
            # connect() 只是给 socket 钉一个默认对端（不产生任何报文）。为什么要它：
            # 未连接的 UDP socket 在 Linux/BSD 上收不到 ICMP 端口不可达，连接过的
            # 才会以 ECONNREFUSED 报回来；Windows 两种情况都会在 recvfrom 上抛
            # 10054/10061，多这一步无副作用。广播目标不 connect。
            try:
                sock.connect((host, int(port)))
            except OSError:
                pass
        sock.settimeout(timeout)
        t0 = time.time()
        sock.sendto(raw, (host, int(port)))
        res["sent"] = True
        # 不想要回包：立即返回，绝不为「可能有的应答」空等
        if not want_reply:
            return res
        limit = max(1, int(max_replies or 1))
        deadline = t0 + timeout
        while True:
            remain = deadline - time.time()
            if remain <= 0:
                break
            if res["replies"] and not drain:
                # 已拿到首包：只留一个很短的窗口收重复包，不空等到超时
                remain = min(remain, grace)
                if remain <= 0.001:
                    break
            sock.settimeout(max(0.01, remain))
            try:
                blob, src = sock.recvfrom(4096)
            except socket.timeout:
                break
            except OSError as exc:
                # 收包阶段的错误才是「目标端口没监听」的出口：UDP 没有握手，
                # 目标机回的 ICMP 端口不可达要到下一次 socket 操作才抛出来。
                res["error"] = "recv: %s" % exc
                res["kind"] = error_kind(exc) or KIND_SEND
                break
            entry = {"from": "%s:%d" % (src[0], src[1]),
                     "text": blob.decode("utf-8", "replace"),
                     "hex": blob[:64].hex()}
            res["replies"].append(entry)
            res["kind"] = KIND_OK
            if on_reply is not None:
                try:
                    on_reply(entry, (time.time() - t0) * 1000.0)
                except Exception:                                 # noqa: BLE001
                    pass
            if len(res["replies"]) >= limit:
                break
    except OSError as exc:
        res["error"] = "send: %s" % exc
        res["kind"] = error_kind(exc) or KIND_SEND
    finally:
        try:
            sock.close()
        except OSError:
            pass
    # 发出去了、收也收完了还是没结论：want_reply 时就是"没有回应"
    if not res["kind"] and res["sent"] and want_reply:
        res["kind"] = KIND_SILENT
    return res


def send_to_many(targets, data, port, timeout=1.5, want_reply=False, drain=True,
                 workers=BATCH_WORKERS, stop_event=None, on_result=None,
                 on_progress=None, gap=0.0, allow_broadcast=False,
                 on_reply=None):
    """并发向多个目标发送同一报文。

    返回 [(host, res), ...]，顺序与 targets 一致；被 stop_event 打断时只含
    已完成项。on_result(host, res, index) 在工作线程里被调用（GUI 需自行切回
    主线程）；on_progress(done, total) 每次完成回调一次。
    """
    hosts = list(targets)
    total = len(hosts)
    if not total:
        return []
    want_workers = max(1, int(workers or 1))
    results = [None] * total
    done = {"n": 0}
    lock = threading.Lock()

    def work(index):
        if stop_event is not None and stop_event.is_set():
            return
        host = hosts[index]
        res = send_datagram(host, port, data, timeout=timeout,
                            want_reply=want_reply, drain=drain,
                            allow_broadcast=allow_broadcast, on_reply=on_reply)
        results[index] = (host, res)
        with lock:
            done["n"] += 1
            n = done["n"]
        if on_result is not None:
            try:
                on_result(host, res, index)
            except Exception:                                     # noqa: BLE001
                pass
        if on_progress is not None:
            try:
                on_progress(n, total)
            except Exception:                                     # noqa: BLE001
                pass
        if gap:
            time.sleep(gap)

    if want_workers == 1 or total == 1:
        for i in range(total):
            work(i)
    else:
        with concurrent.futures.ThreadPoolExecutor(
                max_workers=min(want_workers, total)) as pool:
            list(pool.map(work, range(total)))
    return [r for r in results if r is not None]
