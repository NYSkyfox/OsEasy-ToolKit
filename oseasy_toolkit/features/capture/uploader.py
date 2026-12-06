# -*- coding: utf-8 -*-
"""抓包数据批量上传（纯标准库 urllib）。

背景：抓完包先落本机、再人工拷贝太麻烦，所以提供一个可选的上传通道——把抓到的
每一条记录按批（默认 5 秒或 200 条先到者）POST 到指定接收端。接收端接口约定：

    POST <url>?name=<会话名>      正文 = 若干条记录的纯文本
    2xx = 接收成功；其它 = 失败，整批保留重试

与历史脚本（oseasy_pure_capture.py）的区别：
  * 历史脚本是**一包一 POST**，请求量极大、接收端日志很碎；这里默认攒批。
  * 失败不再无限重试：批保留在内存队列里，下次一起发；队列有上限，超出丢最旧并计数。
  * 上传是可关闭的（LiveCapture 只在给了 upload_url 时才创建上传器）。

注意：上传会把抓到的报文（含 hex）发到目标地址，属于数据外发；
调用方（GUI/CLI）必须把地址和开关交给使用者决定，不要在多处硬编码。
"""
from __future__ import annotations

import threading
import time
import urllib.error
import urllib.parse
import urllib.request

#: 不内置任何接收端地址：上传目标只能由使用者显式给出（CLI --upload-url / 界面「地址」框）。
#: 空串表示「未配置」——这种情况下不会创建上传器，抓到的内容只落本地。
DEFAULT_UPLOAD_URL = ""

#: 单条记录最多把多少字节载荷转成 hex（避免一条大包把整批发爆）
HEX_CAP = 2048

#: 一批最多多少条 / 多少字节（接收端单次 POST 上限 1 MiB，留 10% 余量）
MAX_BATCH_RECORDS = 200
MAX_BATCH_BYTES = 900 * 1024

#: 失败时队列最多保留多少条（超出丢最旧的，避免断网时内存无界增长）
MAX_QUEUE = 5000


def _fmt_ts(epoch):
    lt = time.localtime(epoch)
    return time.strftime("%Y-%m-%d %H:%M:%S", lt) + ".%03d" % int((epoch - int(epoch)) * 1000)


def default_name(local_ip=None):
    """会话名：<本机IP>_<启动时间>_<4位随机>（接收端会按这个名字写同一个日志文件）。"""
    ip = (local_ip or "host").replace(":", "_")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    rand = "%04d" % (int(time.time() * 1000) % 10000)
    return "%s_%s_%s" % (ip, stamp, rand)


def format_record(rec, payload=None, hex_cap=HEX_CAP):
    """把一条抓包记录格式化成上传文本（与历史脚本的可读格式保持一致）。"""
    lines = [
        "[%s | t=%.3f] %s %s:%s -> %s:%s len=%d%s" % (
            _fmt_ts(rec.get("ts") or time.time()), rec.get("rel") or 0.0,
            rec.get("proto") or "?", rec.get("src"), rec.get("sport"),
            rec.get("dst"), rec.get("dport"), rec.get("length") or 0,
            ("  解析: " + rec["note"]) if rec.get("note") else ""),
    ]
    if payload:
        shown = payload[:hex_cap]
        lines.append("HEX: " + shown.hex() + ("…(截断 %d B)" % (len(payload) - hex_cap)
                                             if len(payload) > hex_cap else ""))
    return "\n".join(lines)


def build_url(url, name):
    """把会话名拼进 URL（保留原有 query）。"""
    parts = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    query.append(("name", name))
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path,
                                    urllib.parse.urlencode(query), parts.fragment))


class BatchUploader(object):
    """攒批上传器：enqueue() 只入队，后台线程按间隔把整批 POST 出去。"""

    def __init__(self, url, name=None, interval=None, max_records=MAX_BATCH_RECORDS,
                 max_bytes=MAX_BATCH_BYTES, timeout=8.0, on_event=None,
                 local_ip=None):
        if not url:
            raise ValueError("上传地址不能为空")
        if not url.lower().startswith(("http://", "https://")):
            raise ValueError("上传地址必须是 http(s):// 开头：%r" % (url,))
        self.url = url
        self.name = name or default_name(local_ip)
        # 未显式指定时取「间隔设置」里的 capture.upload_s
        if interval is None:
            try:
                from oseasy_toolkit.features.preferences import timing
                interval = timing.get("capture.upload_s")
            except Exception:            # noqa: BLE001
                interval = 5.0
        self.interval = max(0.2, float(interval))
        self.max_records = max(1, int(max_records))
        self.max_bytes = max(1024, int(max_bytes))
        self.timeout = float(timeout)
        self.on_event = on_event

        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._pending = []
        self._thread = None
        self._stats = {"records": 0, "batches": 0, "failed": 0, "dropped": 0,
                       "last_error": "", "last_ok": None, "name": self.name,
                       "url": self.url}

    # ---------------------------------------------------------------- 公共 API
    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return self
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True,
                                        name="oseasy-upload")
        self._thread.start()
        return self

    def enqueue(self, rec, payload=None):
        """入队一条记录（任意线程可调）。"""
        text = format_record(rec, payload)
        with self._lock:
            self._pending.append(text)
            self._stats["records"] += 1
            if len(self._pending) > MAX_QUEUE:
                drop = len(self._pending) - MAX_QUEUE
                del self._pending[:drop]
                self._stats["dropped"] += drop
            full = len(self._pending) >= self.max_records
        if full:
            self._wake.set()

    def flush(self, timeout=8.0):
        """立即发一批（阻塞到发完或失败），返回是否发送成功。"""
        return self._send_batch(self._take_batch(), timeout=timeout)

    def close(self, timeout=5.0):
        """停线程并尽力把剩下的记录发出去。返回最终统计。"""
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout)
        self._thread = None
        # 收尾：把剩余记录分批尽量发完（断网时不阻塞退出）
        guard = 0
        while guard < 20:
            batch = self._take_batch()
            if not batch:
                break
            self._send_batch(batch, timeout=min(3.0, timeout))
            guard += 1
        return self.stats()

    def stats(self):
        with self._lock:
            out = dict(self._stats)
            out["pending"] = len(self._pending)
        out["running"] = bool(self._thread is not None and self._thread.is_alive())
        return out

    # ---------------------------------------------------------------- 内部
    def _note(self, text):
        sink = self.on_event
        if sink is not None:
            try:
                sink(text)
            except Exception:
                pass

    def _take_batch(self):
        """按条数/字节上限取出一批（不阻塞）。"""
        with self._lock:
            if not self._pending:
                return []
            batch, size = [], 0
            while self._pending and len(batch) < self.max_records:
                item = self._pending[0]
                cost = len(item.encode("utf-8")) + 2
                if batch and size + cost > self.max_bytes:
                    break
                batch.append(item)
                size += cost
                self._pending.pop(0)
            return batch

    def _send_batch(self, batch, timeout=None):
        if not batch:
            return True
        body = ("\n".join(batch) + "\n").encode("utf-8")
        req = urllib.request.Request(
            build_url(self.url, self.name), data=body, method="POST",
            headers={"Content-Type": "text/plain; charset=utf-8",
                     "Content-Length": str(len(body))})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                code = getattr(resp, "status", 0) or resp.getcode()
                resp.read(64)
            if not (200 <= int(code) < 300):
                raise urllib.error.HTTPError(self.url, code, "bad status", None, None)
        except Exception as exc:                                   # noqa: BLE001
            with self._lock:
                self._stats["failed"] += 1
                self._stats["last_error"] = "%s" % (exc,)
                # 失败整批放回队头，下轮再试（保持顺序）
                self._pending[:0] = batch
                if len(self._pending) > MAX_QUEUE:
                    drop = len(self._pending) - MAX_QUEUE
                    del self._pending[:drop]
                    self._stats["dropped"] += drop
            # 失败只在首次和每 10 次时提示，避免断网时刷屏
            failed = self._stats["failed"]
            if failed == 1 or failed % 10 == 0:
                self._note("上传失败（第 %d 次）：%s" % (failed, exc))
            return False
        with self._lock:
            self._stats["batches"] += 1
            self._stats["last_ok"] = time.time()
        return True

    def _loop(self):
        while not self._stop.is_set():
            self._wake.wait(self.interval)
            self._wake.clear()
            if self._stop.is_set():
                break
            batch = self._take_batch()
            if batch:
                self._send_batch(batch)


__all__ = ["DEFAULT_UPLOAD_URL", "HEX_CAP", "MAX_BATCH_RECORDS", "MAX_BATCH_BYTES",
           "BatchUploader", "build_url", "default_name", "format_record"]
