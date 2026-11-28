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
                  on_reply=None):
    """发送一个 UDP 数据报，按需回收包。

    返回 dict（键固定）：host / port / payload(UTF-8 解码文本) / bytes(int) /
    sent(bool) / replies(list of {"from","text","hex"}) / error(str)。

    on_reply(entry, elapsed_ms) 为可选回调：每收到一条回包调用一次，
    elapsed_ms 是自本次发送起算的毫秒数（供 8045 记录首包时延）。
    """
    raw = _as_bytes(data)
    res = {"host": host, "port": int(port),
           "payload": raw.decode("utf-8", "replace"),
           "bytes": len(raw), "sent": False, "replies": [], "error": ""}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        if allow_broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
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
                res["error"] = "recv: %s" % exc
                break
            entry = {"from": "%s:%d" % (src[0], src[1]),
                     "text": blob.decode("utf-8", "replace"),
                     "hex": blob[:64].hex()}
            res["replies"].append(entry)
            if on_reply is not None:
                try:
                    on_reply(entry, (time.time() - t0) * 1000.0)
                except Exception:                                 # noqa: BLE001
                    pass
            if len(res["replies"]) >= limit:
                break
    except OSError as exc:
        res["error"] = "send: %s" % exc
    finally:
        try:
            sock.close()
        except OSError:
            pass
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
