# -*- coding: utf-8 -*-
"""屏幕广播 UDP 分片协议（纯逻辑）：解析分片、重组整帧、封装 MPEG-TS。

线上形态（x86 样本 + 第三方实现互相印证）：一个 UDP 负载 = 16 字节头 + 分片数据。
头是 8 个小端 u16：

    magic(0xFFFF)  index  count  width  height  seq  disp_w  disp_h

样本核对（ScreenSender!UdpImagePacker::pack @0x42f440）：+12/+14 不是保留位，而是每一帧
都写进去的「显示/目标宽高」；分片大小是 1400（0x578），整报文 1416；发送端缓冲区 1472
只是栈容量，不是 MTU 上限。接收端（0x41ee90）收齐即解码，**没有关键帧门槛**，所以这里的
门槛只是给播放器兜底：等太久仍没有关键帧就放行，由播放端自己处理。

本模块不碰 socket、不解码像素，只做「分片 → 整帧 H.264 → 188 字节 TS」，
这样能单测、也能被 GUI 与 CLI 共用。
"""
from __future__ import annotations

import re
import struct
import time
from dataclasses import dataclass, field

MAGIC = 0xFFFF
HEADER_SIZE = 16
MAX_COUNT = 4096
MAX_DIMENSION = 8192
FRAGMENT_BYTES = 1400          # 样本里每片负载上限 0x578
MAX_FRAME_BYTES = 8 * 1024 * 1024
REORDER_WINDOW = 32
GAP_TIMEOUT = 0.4
IDLE_RESET = 2.0
KEY_WAIT_LIMIT = 3.0
#: 首帧 PTS 基准（90 kHz）：留 0.1 s 给 PCR/PTS 关系的初始余量
PTS_BASE = 9000           # 等不到关键帧也放行，避免新会话干等

_START_CODE = re.compile(b"\x00\x00\x01")


def nal_types(data):
    """帧里出现过的 NAL 类型集合（Annex-B 起始码后那个字节的低 5 位）。"""
    types = set()
    for match in _START_CODE.finditer(data):
        pos = match.end()
        if pos < len(data):
            types.add(data[pos] & 31)
    return types


def is_keyframe(data):
    """SPS(7) + PPS(8) + IDR(5) 三者齐备才算关键帧。"""
    return {5, 7, 8} <= nal_types(data)


@dataclass
class Frame:
    data: bytes
    key: bool
    width: int
    height: int
    received: float


@dataclass
class _Parts:
    count: int
    width: int
    height: int
    received: float
    pieces: dict = field(default_factory=dict)
    size: int = 0


def parse_fragment(packet):
    """解析一个 UDP 负载。合法返回字段字典（body 为分片数据），否则返回 None。"""
    if len(packet) <= HEADER_SIZE or len(packet) > 65507:
        return None
    magic, index, count, width, height, seq, disp_w, disp_h = struct.unpack_from(
        "<8H", packet)
    if magic != MAGIC:
        return None
    if not 0 <= index < count <= MAX_COUNT:
        return None
    if not (16 <= width <= MAX_DIMENSION and 16 <= height <= MAX_DIMENSION):
        return None
    return {"index": index, "count": count, "width": width, "height": height,
            "seq": seq, "disp_width": disp_w, "disp_height": disp_h,
            "body": packet[HEADER_SIZE:]}


class Reassembler(object):
    """按 seq 归并分片；只吐关键帧之后的完整帧，乱序/丢包有界。"""

    def __init__(self):
        self.pending = {}
        self.next = None
        self.last_packet = None
        self.need_key = True
        self.lost = 0
        self.invalid = 0
        self.duplicates = 0
        self.skipped = 0
        self.keyless = 0
        self.waiting_since = None

    def reset(self):
        self.pending.clear()
        self.next = None
        self.need_key = True
        self.waiting_since = None

    def push(self, packet, now=None):
        """喂一个 UDP 负载，返回本轮凑齐的帧列表（可能为空）。"""
        now = time.monotonic() if now is None else now
        piece = parse_fragment(packet)
        if piece is None:
            self.invalid += 1
            return []
        if self.last_packet is not None and now - self.last_packet > IDLE_RESET:
            self.reset()
        self.last_packet = now
        seq = piece["seq"]
        if self.next is None:
            self.next = seq
        ahead = (seq - self.next) & 0xFFFF
        if ahead >= 0x8000:                      # 落后于窗口：当重复包丢掉
            self.duplicates += 1
            return []
        if ahead > REORDER_WINDOW or len(self.pending) > REORDER_WINDOW:
            self.lost += max(1, ahead)
            self.pending.clear()
            self.next = seq
            self.need_key = True
        frame = self.pending.get(seq)
        if frame is None:
            frame = _Parts(piece["count"], piece["width"], piece["height"], now)
            self.pending[seq] = frame
        elif (frame.count, frame.width, frame.height) != (piece["count"],
                                                          piece["width"], piece["height"]):
            self.invalid += 1
            return []
        if piece["index"] in frame.pieces:
            self.duplicates += 1
            return []
        body = piece["body"]
        if frame.size + len(body) > MAX_FRAME_BYTES:
            del self.pending[seq]
            self.invalid += 1
            self.need_key = True
            return []
        frame.pieces[piece["index"]] = body
        frame.size += len(body)
        return self.drain(now)

    def drain(self, now=None):
        now = time.monotonic() if now is None else now
        complete = []
        while self.pending:
            frame = self.pending.get(self.next)
            if frame is not None and len(frame.pieces) == frame.count:
                del self.pending[self.next]
                self.next = (self.next + 1) & 0xFFFF
                data = b"".join(frame.pieces[i] for i in range(frame.count))
                key = is_keyframe(data)
                if self.need_key:
                    if self.waiting_since is None:
                        self.waiting_since = now
                    if not key and now - self.waiting_since < KEY_WAIT_LIMIT:
                        self.skipped += 1
                        continue
                    if not key:
                        self.keyless += 1
                self.need_key = False
                self.waiting_since = None
                complete.append(Frame(data, key, frame.width, frame.height, frame.received))
                continue
            if not self.pending:
                break
            oldest = min(f.received for f in self.pending.values())
            if now - oldest < GAP_TIMEOUT:
                break
            self.need_key = True
            nearest = min(self.pending, key=lambda s: (s - self.next) & 0xFFFF)
            distance = (nearest - self.next) & 0xFFFF
            if distance == 0:
                del self.pending[self.next]
                self.next = (self.next + 1) & 0xFFFF
                self.lost += 1
            else:
                self.next = nearest
                self.lost += distance
        return complete


def mpeg_crc(data):
    """MPEG-2 的 CRC32（多项式 0x04C11DB7，初值全 1，不取反）。"""
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C11DB7 if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


class TsMuxer(object):
    """把整帧 H.264 封成 188 字节 TS：PAT + PMT + 单路 PES，PTS 用到达时钟。"""

    PMT_SECTION = bytes.fromhex("02b0120001c10000e100f0001be100f000")
    PAT_SECTION = bytes.fromhex("00b00d0001c100000001f000")

    def __init__(self):
        self.counters = {0: 0, 0x1000: 0, 0x100: 0}
        self.origin = None
        self.last_pts = -1

    def reset(self):
        self.__init__()

    def _counter(self, pid):
        value = self.counters[pid]
        self.counters[pid] = (value + 1) & 0xF
        return value

    def psi(self, pid, section):
        payload = b"\x00" + section + struct.pack(">I", mpeg_crc(section))
        header = bytes((0x47, 0x40 | (pid >> 8), pid & 0xFF, 0x10 | self._counter(pid)))
        return header + payload.ljust(184, b"\xff")

    def mux(self, frame):
        if self.origin is None:
            self.origin = frame.received
        # 首帧 PTS 只留 0.1 s 余量：以前是 +90000（整整 1 秒）。播放器一般会锁定
        # 首帧 PTS 当作自己的起点，所以这 1 秒不一定表现为延迟；但 VLC 等会按 PTS
        # 与 PCR 的关系做初始等待，1 秒余量纯属白给。
        pts = max(self.last_pts + 1,
                  round((frame.received - self.origin) * 90000) + PTS_BASE)
        self.last_pts = pts
        pcr = max(0, pts - 4500)
        out = bytearray(self.psi(0, self.PAT_SECTION))
        out.extend(self.psi(0x1000, self.PMT_SECTION))
        stamp = bytes((0x21 | (((pts >> 30) & 7) << 1), (pts >> 22) & 0xFF,
                       (((pts >> 15) & 127) << 1) | 1, (pts >> 7) & 0xFF,
                       ((pts & 127) << 1) | 1))
        aud = b"" if 9 in nal_types(frame.data) else b"\x00\x00\x00\x01\x09\xf0"
        pes = b"\x00\x00\x01\xe0\x00\x00\x80\x80\x05" + stamp + aud + frame.data
        offset, first = 0, True
        while offset < len(pes):
            size = min(len(pes) - offset, 176 if first else 184)
            padding = 184 - size
            packet = bytearray((0x47, 0x41 if first else 0x01, 0,
                                (0x30 if padding else 0x10) | self._counter(0x100)))
            if padding:
                packet.append(padding - 1)
                if padding > 1:
                    packet.append((0x10 | (0x40 if frame.key else 0)) if first else 0)
                if first:
                    packet.extend(bytes(((pcr >> 25) & 0xFF, (pcr >> 17) & 0xFF,
                                         (pcr >> 9) & 0xFF, (pcr >> 1) & 0xFF,
                                         ((pcr & 1) << 7) | 0x7E, 0)))
                packet.extend(b"\xff" * (4 + padding - len(packet)))
            packet.extend(pes[offset:offset + size])
            out.extend(packet)
            offset += size
            first = False
        return bytes(out)
