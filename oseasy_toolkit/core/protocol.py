# -*- coding: utf-8 -*-
"""9003 教学协议编解码与载荷构造（纯标准库，Python 3.8+）。

帧格式（抓包逐帧验证）::

    wire = [u32 frameLen][u32 cmd][u32 f1][u32 f2][u32 f3][payload]
    frameLen = 16 + len(payload)   # 不含自身 4 字节

本模块只负责字节与对象之间的转换，不做网络 IO，便于单独测试。
"""
from __future__ import annotations

import json
import os
import re
import socket
import struct
import time
import uuid

FRAME_STRUCT = struct.Struct("<IIIII")
HEADER_LEN = FRAME_STRUCT.size  # 20

# 单帧上限：frameLen 字段本身超过它就判定为畸形（防止离谱长度撑爆判断）
MAX_FRAME_BYTES = 0x4000000
# 调用方缓冲区上限：未成帧的残余数据最多保留这么多（尾部优先）
MAX_BUFFER = 1 << 20

# 命令名：合并协议库与 StudentLogic 分派表两套命名（67 项）
CMD_NAMES = {
    6: "student-identity",
    10: "text-message",
    11: "name-list",
    12: "black-screen-quiet",
    13: "local-remote-command-bridge",
    16: "chat-message",
    17: "name-list",
    18: "short-data",
    19: "student-demo",
    21: "json-cmd",
    23: "mid-data-transfer",
    24: "enable-feature",
    25: "log/notify",
    26: "data-transfer-a",
    27: "data-transfer-b",
    28: "limit-file-size",
    31: "exam-related",
    33: "json-cmd-21",
    36: "enable-feature",
    39: "remote-command-type-a",
    40: "remote-command-type-b",
    41: "remote-command-type-c",
    43: "screen-jpeg",
    45: "config-apply(45)",
    47: "send-file",
    50: "exam-start",
    51: "exam-pause",
    52: "exam-continue",
    53: "exam-finish",
    54: "exam-standard",
    55: "exam-data-a",
    58: "exam-extend",
    59: "exam-resend-paper",
    67: "teacher-close",
    77: "time-server",
    78: "exam-file-transfer-start",
    79: "exam-file-transfer-end",
    81: "music-play",
    82: "electronic-answer",
    86: "batch-device-network",
    87: "file-path",
    89: "heartbeat",
    92: "single-call",
    95: "lock-after-net-broken",
    97: "accept-file-submit",
    103: "auto-submit-file",
    104: "group-assign",
    105: "audio-cmd",
    106: "audio-cmd-6a",
    109: "audio-talk-switch",
    110: "record-start",
    111: "autosign-info",
    112: "keyboard-lock",
    113: "open-whiteboard",
    114: "send-image-file",
    115: "publish-ranking",
    116: "reward-info",
    117: "record-stop",
    119: "exam-pause-toggle",
    120: "exam-end-toggle",
    121: "exam-related-79",
    122: "exam-related-7a",
    123: "remote-monitor",
    125: "unknown-7d",
    127: "screen-data-7f",
    128: "tspace-desktop-switch",
    500: "behaviour-control-policy(->8454)",
}


def cmd_name(cmd):
    return CMD_NAMES.get(cmd, "cmd-0x%x" % cmd)


def build_frame(cmd, f1=0, f2=0, f3=None, payload=b""):
    """构造一帧。f3 缺省为 payload 长度（与原程序多数命令一致）。"""
    payload = bytes(payload)
    if f3 is None:
        f3 = len(payload)
    return FRAME_STRUCT.pack(16 + len(payload), cmd, f1, f2, f3) + payload


def parse_frames(buf, resync=True):
    """从字节流解出完整帧，返回 ([(cmd, f1, f2, f3, payload)], rest)。

    resync=True（默认）时遇到畸形 frameLen 不再直接放弃：跳过 1 字节继续找下一个
    帧头，连续失配超过 MAX_BUFFER 才判定这段数据不是 9003 流并整段丢弃。
    rest 保证不超过 MAX_BUFFER 字节（超出时保留尾部），调用方缓冲区不会无界增长。
    """
    frames = []
    off = 0
    n = len(buf)
    skipped = 0
    while off + 4 <= n:
        frame_len = struct.unpack_from("<I", buf, off)[0]
        total = 4 + frame_len
        # 超过 MAX_BUFFER 的帧在调用方缓冲区内无法重组（缓冲上限就是 MAX_BUFFER），
        # 重同步模式下同样按失配处理，避免反复等待一个永远收不全的长度。
        if frame_len < 16 or frame_len > MAX_FRAME_BYTES or                 (resync and total > MAX_BUFFER):
            if not resync:
                break
            off += 1
            skipped += 1
            if skipped > MAX_BUFFER:
                # 连续 1 MiB 找不到帧头：已扫描部分全是垃圾，丢弃（不再逐字节空转）
                off = n
                break
            continue
        if off + total > n:
            if not resync:
                break
            # 长度看似合法但还没收全：可能是大帧未到齐（等），也可能是错位后凑出的
            # 假长度（必须跳过）。用一次小窗口前瞻 + 命令号合理性来区分。
            nxt = _find_frame_start(buf, off + 1, n)
            if nxt < 0:
                break
            off = nxt
            skipped = 0
            continue
        cmd, f1, f2, f3 = struct.unpack_from("<IIII", buf, off + 4)
        frames.append((cmd, f1, f2, f3, bytes(buf[off + 20:off + total])))
        off += total
        skipped = 0
    rest = bytes(buf[off:])
    if len(rest) > MAX_BUFFER:
        rest = rest[-MAX_BUFFER:]
    return frames, rest


def _find_frame_start(buf, start, n, lookahead=512):
    """从 start 起向后找一帧能完整放下的帧头偏移；找不到返回 -1（等更多数据）。

    只在前瞻窗口里做，且要求命令号合理（1..0xFFFF）：大帧 payload 里全是
    0/UTF-16 字节，不加这层会把 payload 中间凑出的"短帧长"当成帧头。
    """
    pos = start
    limit = min(start + lookahead, n - 20)
    while pos <= limit:
        frame_len = struct.unpack_from("<I", buf, pos)[0]
        if 16 <= frame_len <= MAX_FRAME_BYTES and pos + 4 + frame_len <= n:
            cmd = struct.unpack_from("<I", buf, pos + 4)[0]
            if 0 < cmd <= 0xFFFF:
                return pos
        pos += 1
    return -1


def utf16(text):
    return text.encode("utf-16-le")


# 行首键段：<缩进>"key": —— 只在这里补空格，字符串值内部不动
_KEY_LINE_RE = re.compile(r'^(\s*)"((?:[^"\\]|\\.)*)": ')


def pretty_json(obj):
    """jsoncpp StyledWriter 风格：3 空格缩进、冒号两侧各一个空格。

    逐行只处理行首的 "key" 段：字符串值内部即便含 '": ' 也不会被改动
    （旧实现用全局 replace 会把值里的内容一起改坏，产出非法 JSON）。
    """
    lines = json.dumps(obj, indent=3, ensure_ascii=False).split("\n")
    out = []
    for line in lines:
        m = _KEY_LINE_RE.match(line)
        if m:
            out.append('%s"%s" : %s' % (m.group(1), m.group(2), line[m.end():]))
        else:
            out.append(line)
    return "\n".join(out)


def json_text(obj, trailing_newline=True):
    return pretty_json(obj) + ("\n" if trailing_newline else "")


# --------------------------------------------------------------------------
# 主机信息
# --------------------------------------------------------------------------
def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"
    finally:
        s.close()


def local_mac():
    text = "%012x" % uuid.getnode()
    return ":".join(text[i:i + 2] for i in range(0, 12, 2)).upper()


def local_user():
    for name in ("USERNAME", "USER", "LOGNAME"):
        if os.environ.get(name):
            return os.environ[name]
    try:
        import getpass
        return getpass.getuser()
    except Exception:
        return "Administrator"


def local_hostname():
    try:
        return socket.gethostname()
    except Exception:
        return "PC"


# --------------------------------------------------------------------------
# 教师端 payload
# --------------------------------------------------------------------------
def enable_payload():
    return utf16('{\n   "enable" : 1\n}\n')


def config_payload(assist_ip=None, controller_port=8040,
                   file_transfer_port=8555, screen_udp_verity_port=7788,
                   transfer_type="multicast", waitseconds=80, local_time=None):
    if assist_ip is None:
        assist_ip = local_ip()
    if local_time is None:
        now = time.localtime()
        local_time = "/%d/%d/%d/%d/%d/%d/%d/%d/" % (
            now.tm_year, now.tm_mon, now.tm_mday, now.tm_hour,
            now.tm_min, now.tm_sec, int((time.time() % 1) * 1000),
            int(time.time() * 1000) % 1000)
    text = ('{\n   "assist_ip" : "%s",\n   "controller_port" : %d,\n'
            '   "fileTransferPort" : %d,\n   "general_education" : 0,\n'
            '   "home_work_server_ip" : "0.0.0.0",\n   "ioControlLevel" : 0,\n'
            '   "local_time" : "%s",\n   "lockedAfterNetBroken" : 0,\n'
            '   "screenUdpVerityPort" : %d,\n   "transferType" : "%s",\n'
            '   "waitseconds" : %d\n}\n'
            % (assist_ip, controller_port, file_transfer_port, local_time,
               screen_udp_verity_port, transfer_type, waitseconds))
    return text.encode("utf-8")


def limit_file_size_payload(size=0):
    return utf16('{\n   "LimitFileSize" : %d\n}\n' % size)


def policy_payload(ctrlcode=-1140850671, send_state=1, server_ip=None,
                   tip="网页已经被拦截，请不要搜索限制内容!", apps=None):
    """cmd 500 策略载荷（GBK tipInfo 正确拼接）。

    默认参数与真实抓包 140 B 逐字节一致；apps 非空时附加程序限制数组。
    """
    if server_ip is None:
        server_ip = local_ip()
    if not apps:
        return (b'{\n   "CtrlCode" : %d,\n   "sendState" : %d,\n'
                b'   "serverIp" : "%s",\n   "tipInfo" : "'
                % (ctrlcode, send_state, server_ip.encode("utf-8"))
                + tip.encode("gbk") + b'"\n}\n\x00')
    cval = ctrlcode - 0x100000000 if ctrlcode > 0x7FFFFFFF else ctrlcode
    head = ('{\n   "CtrlCode" : %d,\n   "sendState" : %d,\n'
            '   "serverIp" : "%s",\n   "apps" : [\n' % (cval, send_state, server_ip))
    lines = []
    for item in apps:
        app = item.get("app", "")
        act = str(item.get("act", "1"))
        lines.append('      {"app" : %s, "act" : "%s"}'
                     % (json.dumps(app, ensure_ascii=False), act))
    tail = '\n   ],\n   "tipInfo" : "'
    return (head + ",\n".join(lines) + tail).encode("utf-8") + tip.encode("gbk") + b'"\n}\n\x00'


def black_screen_payload(enable=True, unlock_text="手动解锁", message="黑屏肃静"):
    if enable:
        return utf16("/1/%s，解锁方式：%s/" % (message, unlock_text))
    return utf16("/0//")


def remote_command_payload(path=r"C:\Windows\System32\cmd.exe", para="echo test", tag=0):
    return utf16(pretty_json({"Para": para, "Path": path, "Tag": tag}) + "\n")


def text_message_payload(text):
    return utf16(text)


def decode_text_message(payload):
    """解析 cmd 0x10/0x0A 的文本消息载荷（UTF-16LE，去掉结尾 NUL）。"""
    if not payload:
        return ""
    return bytes(payload).decode("utf-16-le", "replace").rstrip("\x00")


def path_request_payload(path):
    return utf16(path)



PATH_RESPONSE_SIZE = 0x285B0          # 165296：官方 cmd 88 目录应答体长度
PATH_RESPONSE_PATH_OFFSET = 0x283A8   # 520 字节 UTF-16LE 当前路径的起始偏移
PATH_RESPONSE_PATH_BYTES = 0x208      # 520 字节（含结尾 NUL）


def path_response_payload(path, head=0):
    """cmd 88 目录应答体：完整 0x285b0 字节，路径在 0x283a8 偏移处。

    目录项数与盘符数默认清零（只提供当前目录，不伪造子项/盘符）；head 仅保留
    给调试调用方写第一个 u32（目录项数量）。"""
    body = bytearray(PATH_RESPONSE_SIZE)
    if head:
        struct.pack_into("<I", body, 0, int(head))
    encoded = ((path or "") + "\0").encode("utf-16-le")
    if len(encoded) > PATH_RESPONSE_PATH_BYTES:
        encoded = encoded[:PATH_RESPONSE_PATH_BYTES - 2] + b"\0\0"
    body[PATH_RESPONSE_PATH_OFFSET:PATH_RESPONSE_PATH_OFFSET + len(encoded)] = encoded
    return bytes(body)
def student_identity_payload(pc=None, user=None, ip=None, mac=None, seat=10):
    pc = pc or local_hostname()
    user = user or local_user()
    ip = ip or local_ip()
    mac = mac or local_mac()
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    return utf16("/%s/%s/%s//%d/0/0/%s/%s/" % (pc, user, ts, int(seat), mac, ip))


def parse_student_identity(payload):
    """解析学生 cmd 0x06 登录帧：`/主机名/用户/时间//座位/0/0/MAC/IP/`。

    失败返回 None（非 UTF-16 或段数不足）；成功返回字段字典，供教师页展示。
    """
    if isinstance(payload, bytes):
        try:
            text = payload.decode("utf-16-le").rstrip("\x00")
        except UnicodeDecodeError:
            return None
    elif isinstance(payload, str):
        text = payload.rstrip("\x00")
    else:
        return None
    if not text.startswith("/"):
        return None
    parts = text.split("/")
    if len(parts) < 10:
        return None
    return {"pc": parts[1], "user": parts[2], "time": parts[3],
            "seat": parts[5], "mac": parts[8], "ip": parts[9],
            "raw": text}


# --------------------------------------------------------------------------
# 7777 教师发现广播
# --------------------------------------------------------------------------
def channel_checksum():
    """6 位十进制，从最高位起奇偶交替（偶位 {0,2,4,6}，奇位 {1,3,5,7}）。"""
    digits = []
    for index in range(6):
        stamp = int(time.time() * 1000 + index)   # 毫秒时基（逐位取一次，保持与抓包一致）
        slot = stamp % 4                          # 每位的基准值 0..3
        if index % 2 == 0:
            digit = slot * 2                      # 偶位：0/2/4/6
        else:
            digit = slot * 2 + 1                  # 奇位：1/3/5/7
        digits.append(str(digit))
    return int("".join(digits))


# --------------------------------------------------------------------------
# 文件分发 TLV（8555 控制 / 9100 数据）
# --------------------------------------------------------------------------
FILE_TYPES = {0: "file-offer", 2: "file-data", 3: "file-offer", 4: "file-end",
              5: "response", 6: "ready", 7: "ack"}


def tlv_record(record_type, payload=b""):
    return struct.pack("<II", 4 + len(payload), record_type) + payload


# --------------------------------------------------------------------------
# 日志/展示
# --------------------------------------------------------------------------
def payload_preview(payload, limit=120):
    if not payload:
        return ""
    if payload[:3] == b"\xff\xd8\xff":
        return "<JPEG %d B>" % len(payload)
    if len(payload) >= 4 and len(payload) % 2 == 0 and \
            payload[1::2].count(0) >= len(payload) // 4:
        try:
            text = payload.decode("utf-16-le")
            if text.isprintable() or "\n" in text:
                return text.replace("\n", " | ")[:limit]
        except Exception:
            pass
    try:
        text = payload.decode("utf-8")
        if text.isprintable() or "\n" in text:
            return text.replace("\n", " | ")[:limit]
    except Exception:
        pass
    return payload[:limit].hex()


def frame_line(direction, cmd, f1, f2, f3, payload):
    return ("%s cmd=0x%x(%-24s) f1=%d f2=%d f3=%d len=%d %s"
            % (direction, cmd, cmd_name(cmd), f1, f2, f3, len(payload),
               payload_preview(payload)))


def jpeg_size(payload):
    try:
        i = 2
        while i + 9 < len(payload):
            if payload[i] != 0xFF:
                i += 1
                continue
            marker = payload[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                return (struct.unpack_from(">H", payload, i + 7)[0],
                        struct.unpack_from(">H", payload, i + 5)[0])
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            i += 2 + struct.unpack_from(">H", payload, i + 2)[0]
    except Exception:
        pass
    return 0, 0

# --------------------------------------------------------------------------
# 协议库——工具当前未调用，保留抓包验证值，由 tests/smoke.py 的字节快照用例覆盖，
# 删除前请先确认无需再构造这些帧。
# --------------------------------------------------------------------------
def student_info_payload(student_ip="0.0.0.0", name="student"):
    obj = {"curflowernum": 0, "ip": student_ip, "name": name, "totalflowernum": 0}
    return json_text(obj).encode("utf-8")


def heartbeat_frame(f1=64):
    return build_frame(0x59, f1, 0, 0, b"")


def broadcast_payload(channel=2, teacher_ip=None, checksum=None):
    if teacher_ip is None:
        teacher_ip = local_ip()
    if checksum is None:
        checksum = channel_checksum()
    return ('{\n "channel" : %d,\n "checksum" : %d,\n "msg_id" : "teacherip",\n'
            ' "teacher_ip" : "%s"\n}' % (channel, checksum, teacher_ip)).encode("utf-8")


def file_offer_payload(name="OsEasyPatchTool.py",
                       path=r"C:\Users\Administrator\Desktop"):
    name16 = utf16(name)
    fields = bytes.fromhex("000000000f00000000000000020000000000000006000000"
                           "0000000030ffffff010300000000000000000000000100cbd3"
                           "5b0000c0003001b0933201ffffffffffffff7f010000002061"
                           "63630100000000300000")
    return name16 + b"\x00\x00" + fields + utf16(path) + b"\x00\x00"


def file_data_header_record(filesize, name="OsEasyPatchTool.py", encoding="latin1"):
    name_raw = name.encode(encoding, "replace")
    return tlv_record(0, struct.pack("<III", filesize, 0, len(name_raw)) + name_raw)


def file_data_record(data):
    return tlv_record(2, struct.pack("<I", len(data)) + data)


def file_end_record():
    return tlv_record(4, b"")


def file_response_payload(size=1320):
    body = bytearray(size)
    struct.pack_into("<I", body, 0, 3)
    return bytes(body)
