# -*- coding: utf-8 -*-
"""实时抓包（纯标准库）：Windows raw socket + 免管理员 UDP 监听两种模式。

为什么不用 Npcap/tshark：工具箱要在没有装 Wireshark 的机房机器上直接跑，
所以只用 Python 标准库。代价与边界都写在下面的模式说明里。

模式
----
raw（Windows + 管理员）
    用 RawSocket + SIO_RCVALL 抓「本机进出」的全部 IP 包（UDP+TCP），
    直接写标准 pcap（linktype 101 = RAW IP），Wireshark 可打开复核。
    管理员权限是硬要求：没有权限时 socket 报 WinError 10013。

listen（任何平台，免管理员）
    对端口表里的 UDP 端口逐个 bind，只能收到「广播 / 组播 / 明确发给本机」的包。
    因为没有 IP 头，**产不出合法 pcap**：输出改为同名文本日志（含 hex）。
    好处是普通权限即可，能看到 7777/7771/7778/8040 这些广播与组播。

auto（默认）
    Windows + 管理员 → raw；否则 → listen，并在事件回调里说明原因。

# 能力边界（与历史脚本的实测结论一致，避免误判）
    * 任何单机方案都只能抓「到达本机网卡」的包；教师机发给别的学生机的单播，
      在没有交换机镜像口时抓不到。
    * 8045/9030 是本机回环 IPC：raw 模式能看到，listen 模式要绑定端口也能看到。
"""
from __future__ import annotations

import os
import re
import socket
import struct
import threading
import time

from oseasy_toolkit.core import net as NET
from oseasy_toolkit.core import ports as PORTS
from oseasy_toolkit.features.capture.decoders import analyze as decode_payload
from oseasy_toolkit.features.capture.decoders import code_9003_frames
from oseasy_toolkit.features.capture.uploader import MAX_BATCH_RECORDS, BatchUploader

#: pcap 全局头：微秒精度、linktype 101(RAW IP)
PCAP_GLOBAL_HEADER = struct.pack("<IHHIIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 101)

#: 抓包模式
MODES = ("auto", "raw", "listen")

#: 每个 TCP 流最多缓存多少字节做 9003 帧重组（与 core.protocol 的缓冲上限一致）
FLOW_BUFFER_MAX = 1 << 20

#: listen 模式默认加入的组播组模板：%d 用本机网段的第 3 段填充。
#: 依据：历史抓包里 7771 的组地址是 229.9.<网段>.200（192.168.2.x → 229.9.2.200），
#: 7778 屏幕广播用 229.1.x.x；另有现场观察到 229.229.x.x。三者都加上，
#: 因为多加入几个组没有副作用（收不到的组不会产生流量），漏加入才会看不到。
DEFAULT_GROUP_TEMPLATES = ("229.9.%d.200", "229.1.%d.200", "229.229.%d.200")


def local_subnet_octets():
    """本机所有 IPv4 的网段第 3 段（去重、保序）；取不到时退回主用 IP。"""
    out = []
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        for info in infos:
            ip = info[4][0]
            parts = ip.split(".")
            if len(parts) == 4 and not ip.startswith("127."):
                octet = int(parts[2])
                if octet not in out:
                    out.append(octet)
    except Exception:
        pass
    if not out:
        parts = primary_ip().split(".")
        if len(parts) == 4:
            out.append(int(parts[2]))
    return out or [0]


def expand_join_groups(spec=None, octets=None, templates=DEFAULT_GROUP_TEMPLATES):
    """把「组播组」设置展开成具体地址列表。

    spec 为空 -> 按本机网段用模板推导（见 DEFAULT_GROUP_TEMPLATES）；
    spec 非空 -> 只用它（逗号/空格/分号分隔的具体组地址）。
    """
    text = (spec or "").strip()
    if text:
        groups = []
        for token in re.split(r"[,;s]+", text):
            token = token.strip()
            if not token:
                continue
            if not NET.ipv4_to_int(token):
                raise ValueError("无效的组播组地址：%r（示例：229.9.1.200）" % (token,))
            if token not in groups:
                groups.append(token)
        return groups
    groups = []
    for octet in (octets or local_subnet_octets()):
        for tpl in templates:
            ip = tpl % octet
            if ip not in groups:
                groups.append(ip)
    return groups


def join_multicast(sock, group, iface_ip="0.0.0.0"):
    """在一个 UDP socket 上加入组播组，返回 (ok, err)。

    Linux 必须 join 才能收到组播；Windows 上绑定 0.0.0.0 通常也能收到，
    但显式 join 更稳（并且能指定从哪个网卡收）。
    """
    try:
        mreq = socket.inet_aton(group) + socket.inet_aton(iface_ip)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        return True, ""
    except Exception as exc:
        return False, str(exc)


class CaptureError(Exception):
    """抓包无法启动（权限/平台/端口全被占用等）。"""


def is_windows():
    return os.name == "nt"


def is_admin():
    """当前进程是否有管理员/root 权限（raw 模式必需）。"""
    try:
        if is_windows():
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:
        return False


def primary_ip():
    """本机主用 IP（用于 raw socket 绑定）；取不到返回 127.0.0.1。"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))     # 不真的发包，只为让内核选路由/源地址
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        return "127.0.0.1"


def parse_ip_packet(buf):
    """解析一个 IP 包（raw socket 收到的是含 IP 头的原始包）。

    返回 {proto_no, proto, src, dst, sport, dport, payload}；非 IPv4/非 TCP/UDP 返回 None。
    """
    if len(buf) < 20:
        return None
    try:
        if (buf[0] >> 4) != 4:                       # 只处理 IPv4
            return None
        ihl = (buf[0] & 0x0F) * 4
        proto_no = buf[9]
        src = socket.inet_ntoa(buf[12:16])
        dst = socket.inet_ntoa(buf[16:20])
        if proto_no == 17:                            # UDP
            if len(buf) < ihl + 8:
                return None
            sport, dport, ulen, _cs = struct.unpack("!HHHH", buf[ihl:ihl + 8])
            end = ihl + ulen if 8 <= ulen <= len(buf) - ihl else len(buf)
            payload = buf[ihl + 8:end]
            return {"proto_no": 17, "proto": "UDP", "src": src, "dst": dst,
                    "sport": sport, "dport": dport, "payload": payload}
        if proto_no == 6:                             # TCP
            if len(buf) < ihl + 20:
                return None
            sport, dport = struct.unpack("!HH", buf[ihl:ihl + 4])
            doff = (buf[ihl + 12] >> 4) * 4
            if doff < 20:
                return None
            payload = buf[ihl + doff:]
            return {"proto_no": 6, "proto": "TCP", "src": src, "dst": dst,
                    "sport": sport, "dport": dport, "payload": payload}
        return None
    except (struct.error, ValueError, IndexError):
        return None


class PcapWriter(object):
    """写标准 pcap（linktype 101 = RAW IP）：全局头 + 每包 [秒, 微秒, 长度, 长度] + 原始 IP 包。"""

    def __init__(self, path):
        self.path = path
        self._fh = open(path, "wb")
        self._fh.write(PCAP_GLOBAL_HEADER)
        self.count = 0

    def write(self, ts, ip_bytes):
        sec = int(ts)
        usec = int((ts - sec) * 1000000)
        if usec > 999999:
            usec = 999999
        self._fh.write(struct.pack("<IIII", sec, usec, len(ip_bytes), len(ip_bytes)))
        self._fh.write(ip_bytes)
        self.count += 1

    def close(self):
        try:
            self._fh.flush()
            os.fsync(self._fh.fileno())
        except Exception:
            pass
        self._fh.close()


class TextLogWriter(object):
    """listen 模式的输出：一行一包 + hex（没有 IP 头，产不出合法 pcap）。"""

    def __init__(self, path):
        self.path = path
        self._fh = open(path, "w", encoding="utf-8")
        self.count = 0

    def write(self, rec):
        self._fh.write("[%s | t=%.3f] UDP %s:%s -> %s:%s len=%d  %s\n  HEX: %s\n" % (
            _fmt_ts(rec["ts"]), rec["rel"], rec["src"], rec["sport"], rec["dst"],
            rec["dport"], rec["length"], rec.get("note") or "",
            rec.get("hex") or ""))
        self.count += 1

    def close(self):
        try:
            self._fh.flush()
        except Exception:
            pass
        self._fh.close()


def _fmt_ts(epoch):
    lt = time.localtime(epoch)
    return time.strftime("%Y-%m-%d %H:%M:%S", lt) + ".%03d" % int((epoch - int(epoch)) * 1000)


class LiveCapture(object):
    """实时抓包会话。

    生命周期：start() 起后台线程 -> 线程周期性回调 on_packet(rec) -> stop() 收尾。
    on_packet/on_event 都在**抓包线程**里调用：GUI 侧必须用 Background.post 转回主线程，
    绝不能在回调里直接碰 Tk 控件（Tk 不是线程安全的）。
    """

    def __init__(self, mode="auto", ports=None, all_ports=False, out_path=None,
                 on_packet=None, on_event=None, capture_ip=None, max_bytes_per_flow=None,
                 upload_url=None, upload_name=None, upload_interval=5.0, hosts=None,
                 join_groups=None, join_multicast=True, join_iface=None):
        if mode not in MODES:
            raise ValueError("未知抓包模式 %r（可选：%s）" % (mode, "、".join(MODES)))
        self.mode = mode
        self.all_ports = bool(all_ports)
        self.ports = set() if all_ports else PORTS.normalize_ports(ports)
        # IP 过滤（任一端命中即抓）：空 = 不过滤。语法见 core.net.IpFilter
        try:
            self.ip_filter = NET.IpFilter(hosts) if (hosts or "").strip() else None
        except ValueError:
            raise
        self.hosts = (hosts or "").strip()
        self.join_multicast = bool(join_multicast)
        self.join_groups = (join_groups or "").strip()
        self.join_iface = (join_iface or "").strip() or None
        self.joined = []
        self.out_path = out_path
        self.on_packet = on_packet
        self.on_event = on_event
        self.capture_ip = capture_ip or None
        self.flow_max = int(max_bytes_per_flow or FLOW_BUFFER_MAX)
        # 上传（可选）：给了地址才启用，地址由调用方（CLI/GUI）交给使用者决定
        self.upload_url = upload_url or None
        self.upload_name = upload_name or None
        self.upload_interval = upload_interval
        self._uploader = None

        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._writer = None
        self._sock = None
        self._listen = []
        self._flows = {}
        self._stats = {"total": 0, "bytes": 0, "by_port": {}, "mode": mode,
                       "out_path": None, "started": None, "stopped": None,
                       "filtered": 0, "hosts": (hosts or "").strip(),
                       "joined_groups": [], "errors": []}
        self._notes = []

    # ---------------------------------------------------------------- 公共 API
    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def describe(self):
        """给界面/CLI 用的一行说明（未开始也能看）。"""
        port_txt = "全部端口" if self.all_ports else ("%d 个端口" % len(self.ports))
        host_txt = self.ip_filter.describe() if self.ip_filter is not None else "全部 IP"
        return "模式=%s，端口=%s，IP=%s" % (self.mode, port_txt, host_txt)

    def start(self):
        """启动抓包线程；返回实际生效的信息 dict（含 mode/ports/out_path/notes）。"""
        if self.running:
            raise CaptureError("抓包已在运行")
        self._stop.clear()
        with self._lock:
            self._stats.update({"total": 0, "bytes": 0, "by_port": {}, "mode": self.mode,
                                "out_path": None, "started": time.time(),
                                "stopped": None, "filtered": 0,
                                "joined_groups": [], "errors": []})
            self._notes = []
            self._flows = {}

        actual = self.mode
        if actual == "auto":
            if is_windows() and is_admin():
                actual = "raw"
            else:
                actual = "listen"
                self._note("自动选择 listen 模式：%s"
                           % ("raw 模式需要 Windows 管理员权限"
                              if is_windows() else "raw 模式仅支持 Windows"))
        if actual == "raw":
            if not is_windows():
                raise CaptureError("raw 模式仅支持 Windows（SIO_RCVALL）；"
                                   "其它平台请用 listen 模式")
            if not is_admin():
                raise CaptureError("raw 模式需要管理员权限（右键『以管理员身份运行』）；"
                                   "或改用 listen 模式（免管理员，但只能收广播/组播）")
        self._stats["mode"] = actual

        if actual == "raw":
            self._open_raw()
            self._thread = threading.Thread(target=self._loop_raw, daemon=True,
                                            name="oseasy-capture-raw")
        else:
            self._open_listen()
            self._thread = threading.Thread(target=self._loop_listen, daemon=True,
                                            name="oseasy-capture-listen")
        if self.upload_url:
            self._start_uploader()
        self._thread.start()
        return {"mode": actual, "ports": sorted(self.ports), "all_ports": self.all_ports,
                "out_path": self._stats.get("out_path"), "notes": list(self._notes),
                "upload_url": self.upload_url,
                "upload_name": self._uploader.name if self._uploader else None,
                "hosts": self.hosts,
                "host_filter": (self.ip_filter.describe()
                                if self.ip_filter is not None else None),
                "joined_groups": list(self.joined)}

    def stop(self, timeout=3.0):
        """停止抓包并收尾（关 socket / 关文件）。返回最终统计 dict。"""
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout)
        self._close_all()
        uploader = self._uploader
        if uploader is not None:
            self._stats["upload"] = uploader.close()
            self._uploader = None
        with self._lock:
            if self._stats.get("stopped") is None:
                self._stats["stopped"] = time.time()
            snapshot = dict(self._stats)
            snapshot["by_port"] = dict(self._stats["by_port"])
            snapshot["notes"] = list(self._notes)
            snapshot["elapsed"] = ((self._stats.get("stopped") or time.time())
                                   - (self._stats.get("started") or time.time()))
        self._thread = None
        return snapshot

    def stats(self):
        with self._lock:
            snapshot = dict(self._stats)
            snapshot["by_port"] = dict(self._stats["by_port"])
        snapshot["running"] = self.running
        snapshot["elapsed"] = ((self._stats.get("stopped") or time.time())
                               - (self._stats.get("started") or time.time()))
        snapshot["notes"] = list(self._notes)
        snapshot["upload"] = (self._uploader.stats() if self._uploader is not None
                              else self._stats.get("upload"))
        return snapshot

    # ---------------------------------------------------------------- 内部：准备
    def _note(self, text):
        self._notes.append(text)
        sink = self.on_event
        if sink is not None:
            try:
                sink(text)
            except Exception:
                pass

    def _start_uploader(self):
        """按需创建批量上传器（失败只记一条提示，不影响抓包本身）。"""
        try:
            self._uploader = BatchUploader(
                self.upload_url, name=self.upload_name,
                interval=self.upload_interval, on_event=self._note,
                local_ip=self.capture_ip).start()
        except Exception as exc:
            self._uploader = None
            self._note("上传未启用：%s" % exc)
            return
        self._note("上传已启用：%s（会话名 %s，每 %.0fs 或 %d 条一批）"
                   % (self.upload_url, self._uploader.name, self.upload_interval,
                      MAX_BATCH_RECORDS))

    def _open_raw(self):
        ip = self.capture_ip or primary_ip()
        self.capture_ip = ip
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_IP)
            sock.bind((ip, 0))
            sock.ioctl(socket.SIO_RCVALL, socket.RCVALL_ON)
            sock.settimeout(0.5)
        except Exception as exc:
            raise CaptureError("创建 raw socket 失败（%s）：常见原因是非管理员、"
                               "本机 IP 选择错误或安全软件拦截" % exc)
        self._sock = sock
        if self.out_path:
            self._writer = PcapWriter(self.out_path)
            self._stats["out_path"] = self.out_path
        self._note("raw 模式开始：绑定本机 IP %s%s"
                   % (ip, ("，写 pcap %s" % self.out_path) if self.out_path else ""))

    def _open_listen(self):
        want = set(self.ports) if not self.all_ports else set(PORTS.udp_ports())
        udp_known = set(PORTS.udp_ports())
        if self.all_ports:
            self._note("listen 模式无法监听『全部端口』，已退回到端口表里的 UDP 端口")
        socks = []
        for port in sorted(want):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("0.0.0.0", port))
                sock.settimeout(0.5)
            except Exception as exc:
                sock.close()
                self._note("端口 %d 无法监听（被占用或无权限）：%s" % (port, exc))
                continue
            socks.append((port, sock))
            if port not in udp_known:
                self._note("端口 %d 不在端口表里，按 UDP 监听" % port)
        if not socks:
            raise CaptureError("没有可用端口：端口表里的 UDP 端口全部被占用")
        self._listen = socks
        if not self.capture_ip:
            self.capture_ip = primary_ip()
        if self.out_path:
            path = self.out_path
            if path.lower().endswith((".pcap", ".pcapng")):
                path = os.path.splitext(path)[0] + ".log"
                self._note("listen 模式没有 IP 头，产不出合法 pcap；改写成文本日志 %s"
                           % os.path.basename(path))
            self._writer = TextLogWriter(path)
            self._stats["out_path"] = path
        self._note("listen 模式开始：监听 UDP 端口 %s"
                   % ", ".join(str(p) for p, _s in socks))
        if self.join_multicast:
            self._join_groups(socks)

    def _join_groups(self, socks):
        """给监听 socket 加入组播组（Linux 必须 join 才收得到 229.x 组播）。"""
        try:
            groups = expand_join_groups(self.join_groups)
        except ValueError as exc:
            self._note("组播组设置无效，已跳过加入：%s" % exc)
            return
        ok_groups = []
        errors = []
        # 依次尝试的网卡：显式指定 > 本机主用 IP > 任意 > 回环。
        # 组播是按网卡加入的，加错网卡就收不到（内核不报错，只是永远没包）。
        candidates = ([self.join_iface] if self.join_iface else
                      [ip for ip in (self.capture_ip, "0.0.0.0", "127.0.0.1") if ip])
        for group in groups:
            ok_any = False
            for iface in candidates:
                for _port, sock in socks:
                    ok, err = join_multicast(sock, group, iface)
                    if ok:
                        ok_any = True
                    elif err:
                        errors.append("%s@%s: %s" % (group, iface, err))
                if ok_any:
                    break
            if ok_any:
                ok_groups.append(group)
        self.joined = ok_groups
        with self._lock:
            self._stats["joined_groups"] = list(ok_groups)
        if ok_groups:
            self._note("已加入组播组 %d 个：%s" % (len(ok_groups), ", ".join(ok_groups)))
        else:
            self._note("未加入任何组播组（%s）；组播流量可能收不到，可手动填写组地址"
                       % (errors[0] if errors else "无可用组地址"))

    def _close_all(self):
        if self._sock is not None:
            try:
                self._sock.ioctl(socket.SIO_RCVALL, socket.RCVALL_OFF)
            except Exception:
                pass
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        for _port, sock in self._listen:
            try:
                sock.close()
            except Exception:
                pass
        self._listen = []
        if self._writer is not None:
            try:
                self._writer.close()
            except Exception:
                pass
            self._writer = None

    # ---------------------------------------------------------------- 内部：收包
    def _wanted_host(self, src, dst):
        """IP 过滤：任一端命中即算命中；没设规则恒真。"""
        filt = self.ip_filter
        if filt is None:
            return True
        return filt.matches(src, dst)

    def _count_filtered(self):
        with self._lock:
            self._stats["filtered"] += 1

    def _wanted(self, sport, dport):
        return self.all_ports or (sport in self.ports or dport in self.ports)

    def _emit(self, rec, payload=None):
        uploader = self._uploader
        if uploader is not None:
            try:
                uploader.enqueue(rec, payload)
            except Exception as exc:                       # 上传不能影响抓包
                self._note("上传入队失败：%s" % exc)
        with self._lock:
            self._stats["total"] += 1
            self._stats["bytes"] += rec["length"]
            key = "%s/%s" % (rec["proto"], rec["dport"] if rec["dport"] in self.ports
                             or self.all_ports else rec["sport"])
            self._stats["by_port"][key] = self._stats["by_port"].get(key, 0) + 1
        sink = self.on_packet
        if sink is not None:
            try:
                sink(rec)
            except Exception as exc:                      # 回调出错不能中断抓包
                self._note("包回调异常：%s" % exc)

    def _flow_notes(self, rec):
        """TCP 流重组：把 9003 帧级别的信息补进 note（抓包线程内调用）。"""
        if rec["proto"] != "TCP" or not rec["payload"]:
            return ""
        port = rec["dport"] if rec["dport"] in self.ports or self.all_ports else rec["sport"]
        if port not in (9003, 9002, 10118):
            return ""
        key = (rec["src"], rec["sport"], rec["dst"], rec["dport"])
        buf = self._flows.get(key, b"") + rec["payload"]
        if len(buf) > self.flow_max:
            buf = buf[-self.flow_max:]
        notes, rest = code_9003_frames(buf)
        self._flows[key] = rest
        return "; ".join(notes)

    def _loop_raw(self):
        sock = self._sock
        t0 = self._stats["started"] or time.time()
        while not self._stop.is_set():
            try:
                buf, _addr = sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                if self._stop.is_set():
                    break
                continue
            ts = time.time()
            info = parse_ip_packet(buf)
            if not info:
                continue
            if not self._wanted_host(info["src"], info["dst"]):
                self._count_filtered()
                continue
            if not self._wanted(info["sport"], info["dport"]):
                continue
            port = info["dport"] if (self.all_ports or info["dport"] in self.ports) else info["sport"]
            note = decode_payload(info["proto"], info["sport"], info["dport"],
                                    info["payload"], direction_port=port)
            rec = {"ts": ts, "rel": ts - t0, "proto": info["proto"], "src": info["src"],
                   "sport": info["sport"], "dst": info["dst"], "dport": info["dport"],
                   "length": len(info["payload"]), "note": note, "hex": ""}
            extra = self._flow_notes(dict(rec, payload=info["payload"]))
            if extra:
                rec["note"] = (note + "; " if note else "") + extra
            writer = self._writer
            if writer is not None:
                try:
                    writer.write(ts, buf)
                except Exception as exc:
                    self._note("写 pcap 失败：%s" % exc)
            self._emit(rec, info["payload"])

    def _loop_listen(self):
        import select
        t0 = self._stats["started"] or time.time()
        socks = [sock for _p, sock in self._listen]
        port_of = dict((sock.fileno(), port) for port, sock in self._listen)
        while not self._stop.is_set():
            try:
                ready, _w, _x = select.select(socks, [], [], 0.5)
            except (OSError, ValueError):
                break
            for sock in ready:
                try:
                    data, addr = sock.recvfrom(65535)
                except OSError:
                    continue
                ts = time.time()
                port = port_of.get(sock.fileno())
                if port is None:
                    try:
                        port = sock.getsockname()[1]
                    except OSError:
                        continue
                if not self._wanted_host(addr[0], self.capture_ip or addr[0]):
                    self._count_filtered()
                    continue
                if not self._wanted(addr[1], port):
                    continue
                note = decode_payload("UDP", addr[1], port, data, direction_port=port)
                rec = {"ts": ts, "rel": ts - t0, "proto": "UDP", "src": addr[0],
                       "sport": addr[1], "dst": self.capture_ip or "0.0.0.0",
                       "dport": port, "length": len(data), "note": note,
                       "hex": data.hex()}
                writer = self._writer
                if writer is not None:
                    try:
                        writer.write(rec)
                    except Exception as exc:
                        self._note("写日志失败：%s" % exc)
                self._emit(rec, data)


__all__ = ["MODES", "CaptureError", "LiveCapture", "PcapWriter", "TextLogWriter",
           "parse_ip_packet", "is_windows", "is_admin", "primary_ip",
           "PCAP_GLOBAL_HEADER"]
