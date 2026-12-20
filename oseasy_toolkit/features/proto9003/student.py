# -*- coding: utf-8 -*-
"""9003 伪学生客户端：身份、心跳、自动应答、屏幕 JPEG、策略接收、9100 文件接收。"""
from __future__ import annotations

import collections
import json
import os
import socket
import struct
import subprocess
import threading
import time

from oseasy_toolkit.core import protocol as P
from oseasy_toolkit.features import ffmpeg as FFMPEG
from oseasy_toolkit.features.proto9003.screen_win import capture_desktop_jpeg

# 9100 单条 TLV 记录长度上限（8 MiB）：畸形长度不能把内存拖爆
MAX_FRAME = 8 << 20
# 策略帧本地保留条数上限（GUI 只显示条数，不需要无限累积）
POLICY_KEEP = 200
#: 教师端缩略图：抓包版本为 64x64 方图（约 1 KB）与抓屏超时
THUMBNAIL_WIDTH = 64
THUMBNAIL_QUALITY = 60
FFMPEG_SHOT_TIMEOUT = 10.0


def find_ffmpeg(explicit=None):
    """兼容入口：统一走 features.ffmpeg 的查找（含启动时缓存的安装目录）。"""
    return FFMPEG.find_ffmpeg(explicit=explicit or "")


def capture_ffmpeg(exe, width=THUMBNAIL_WIDTH, timeout=FFMPEG_SHOT_TIMEOUT):
    """兼容入口：gdigrab 抓一帧桌面并压成 JPEG（实现已收敛到 features.ffmpeg）。"""
    return FFMPEG.capture_desktop_jpeg(exe=exe, width=width, timeout=timeout)


def capture_pil(width=THUMBNAIL_WIDTH, quality=THUMBNAIL_QUALITY):
    """无 ffmpeg 时用 Pillow 抓屏缩放成 JPEG；未安装或失败返回 None。"""
    try:
        import io
        from PIL import Image, ImageGrab
    except Exception:
        return None
    try:
        img = ImageGrab.grab()
        if img is None:
            return None
        if width:
            new_w = int(width)
            resampling = getattr(getattr(Image, "Resampling", Image), "BILINEAR",
                                 Image.BILINEAR)
            img = img.resize((new_w, new_w), resampling)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=int(quality))
        data = buf.getvalue()
        return data if data[:2] == b"\xff\xd8" else None
    except Exception:
        return None


class StudentOptions(object):
    def __init__(self, server="127.0.0.1:9003", ip=None, user=None, pc=None,
                 mac=None, seat=10, heartbeat=0.0, jpeg_path=None,
                 allow_exec=False, exec_timeout=30.0, send_identity=True,
                 forward_policy=False, policy_8454=("127.0.0.1", 8454),
                 file_dir=None, src_ip=None, ffmpeg_path=None,
                 thumbnail_width=THUMBNAIL_WIDTH, reconnect_ms=0):
        self.server = server
        self.ip = ip or P.local_ip()
        self.user = user or P.local_user()
        self.pc = pc or P.local_hostname()
        self.mac = mac or P.local_mac()
        self.seat = int(seat)
        self.heartbeat = float(heartbeat)
        self.jpeg_path = jpeg_path
        self.allow_exec = allow_exec
        self.exec_timeout = float(exec_timeout)
        self.send_identity = send_identity
        self.forward_policy = forward_policy
        self.policy_8454 = policy_8454
        self.file_dir = file_dir
        #: 本连接绑定的源地址（空 = 系统默认出口）。给一个临时第二 IP 时，教师端会把
        #: 这条会话记在那个 IP 上，本机原本的会话不会被「同 IP 再上线」踢掉
        self.src_ip = (src_ip or "").strip()
        self.ffmpeg_path = ffmpeg_path
        self.thumbnail_width = int(thumbnail_width or THUMBNAIL_WIDTH)
        #: 断开后自动重连的等待毫秒数；0 = 不重连（CLI 默认，GUI 传配置值）
        self.reconnect_ms = max(0, int(reconnect_ms or 0))


def decode_command_json(payload):
    """解码 cmd 0x0D 的 JSON：抓包版本为 UTF-16LE，也兼容旧版 UTF-8。"""
    text = None
    for encoding in ("utf-16-le", "utf-8"):
        try:
            decode = payload.decode(encoding)
        except (UnicodeDecodeError, AttributeError):
            continue
        decode = decode.lstrip("\ufeff").strip("\x00")
        if not decode.strip():
            continue
        text = decode
        break
    if text is None:
        raise ValueError("空载荷或无法解码")
    try:
        return json.loads(text)
    except ValueError as exc:
        raise ValueError("JSON 解析失败: %s" % exc)


def _decode_event_text(payload):
    """解码事件载荷：有 NUL 字节按 UTF-16LE，否则先按 UTF-8。"""
    raw = bytes(payload or b"")
    if not raw:
        return ""
    head = raw[:min(24, len(raw))]
    encodings = (("utf-16-le", "utf-8") if (b"\x00" in head or raw[:2] == b"\xff\xfe")
                 else ("utf-8", "utf-16-le"))
    for enc in encodings:
        try:
            text = raw.decode(enc).lstrip("\ufeff").rstrip("\x00")
        except (UnicodeDecodeError, ValueError):
            continue
        if text.strip():
            return text
    return raw.decode("utf-8", "replace")


def _event_json(text):
    """尽力把事件文本解析成 JSON 对象；失败返回 None。"""
    if not text:
        return None
    raw = text.strip()
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except ValueError:
        pass
    left, right = raw.find("{"), raw.rfind("}")
    if 0 <= left < right:
        try:
            data = json.loads(raw[left:right + 1])
            return data if isinstance(data, dict) else None
        except ValueError:
            return None
    return None


def run_remote_command(para, timeout=30.0):
    """按真实学生端行为执行 cmd 0x0D 的 Para。"""
    t0 = time.time()
    if os.name == "nt":
        argv = ["cmd.exe", "/d", "/c", para]
        p = subprocess.Popen(para, shell=True, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
    else:
        argv = ["sh", "-c", para]
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        try:
            out, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            out, _ = p.communicate()
            return {"argv": argv, "rc": None, "out": out.decode("utf-8", "replace"),
                    "timeout": True, "seconds": round(time.time() - t0, 3)}
        return {"argv": argv, "rc": p.returncode,
                "out": out.decode("utf-8", "replace"), "timeout": False,
                "seconds": round(time.time() - t0, 3)}
    except OSError as exc:
        return {"argv": argv, "rc": None, "out": "", "error": str(exc), "seconds": 0.0}


class StudentClient(object):
    def __init__(self, opts, on_log=None, on_frame=None, on_state=None,
                 on_message=None, on_profile=None, on_event=None):
        self.opts = opts
        self.on_log = on_log or (lambda text, tag="info": None)
        self.on_frame = on_frame or (lambda *a, **k: None)
        self.on_state = on_state or (lambda **k: None)
        #: 收到教师文本消息（cmd 0x10 / 0x0A）：on_message(cmd, text)
        self.on_message = on_message or (lambda *a, **k: None)
        #: 教师 0x74 学生信息/红花：on_profile(profile_dict)
        self.on_profile = on_profile or (lambda *a, **k: None)
        #: 其它教师事件：on_event(kind, data)（白板/排行/答题/录制/黑屏等）
        self.on_event = on_event or (lambda *a, **k: None)
        self.messages = []
        self.profile = {}
        self.ranking = ""
        self.notices = []
        self.pending_submit = ""
        self.hand_up_count = 0
        self.signed_in = False
        self.sock = None
        self.stop_evt = threading.Event()
        self.seen = {}
        # 策略帧按时间保留最近若干条，避免长时间运行无界增长
        self.policies = collections.deque(maxlen=POLICY_KEEP)
        self.exec_results = []
        # 8454 转发复用同一个 socket（构造时建、stop 时关），不每帧新建
        self._policy_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._thread = None
        self.thumb_count = 0
        self._thumb_fail = 0
        self._ffmpeg = find_ffmpeg(getattr(opts, "ffmpeg_path", None))
        self._identity_sent = False
        self._reconnect_delay_s = None

    # ---- 连接 ------------------------------------------------------------
    def _open_socket(self):
        host, port = self.opts.server.rsplit(":", 1)
        if self.opts.src_ip:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                sock.bind((self.opts.src_ip, 0))
                sock.settimeout(5.0)
                sock.connect((host, int(port)))
            except OSError:
                sock.close()
                raise
        else:
            sock = socket.create_connection((host, int(port)), timeout=5.0)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except OSError:
            pass
        sock.settimeout(0.5)
        self.sock = sock
        return sock

    def start(self):
        self._open_socket()
        host, port = self.opts.server.rsplit(":", 1)
        self.on_log("connected to %s:%s" % (host, port), "done")
        self.on_state(connected=True, server=self.opts.server)
        self._thread = threading.Thread(target=self._loop, name="student", daemon=True)
        self._thread.start()
        return self

    def _close_sock(self):
        """关闭主连接（幂等；_loop 的 finally 与 stop() 都会调用）。"""
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def stop(self):
        self.stop_evt.set()
        self._close_sock()
        try:
            self._policy_sock.close()
        except OSError:
            pass
        self.on_state(connected=False)

    def send(self, cmd, f1=0, f2=0, f3=None, payload=b""):
        wire = P.build_frame(cmd, f1, f2, f3, payload)
        sock = self.sock
        if sock is not None:
            try:
                sock.sendall(wire)
            except OSError as exc:
                # 发送失败只记日志，不把异常抛给调用方（心跳/应答线程不应因此死掉）
                self.on_log("发送失败: %s" % exc, "err")
                return wire
        self.on_frame("out", cmd, f1, f2, f3, bytes(payload), "local")
        return wire

    # ---- 主循环 ----------------------------------------------------------
    def _loop(self):
        delay = max(0.0, self.opts.reconnect_ms / 1000.0)
        while not self.stop_evt.is_set():
            if self.sock is None:
                try:
                    self._open_socket()
                except OSError as exc:
                    if self.opts.reconnect_ms <= 0:
                        self.on_log("重连失败: %s" % exc, "err")
                        break
                    self.on_log("重连失败，%.1f 秒后重试: %s" % (delay, exc), "warn")
                    if self.stop_evt.wait(delay):
                        break
                    continue
                self.on_log("已重新连接 %s" % self.opts.server, "done")
                self.on_state(connected=True, server=self.opts.server)
            try:
                self._session()
            except Exception as exc:            # noqa: BLE001 - 会话异常不杀重连循环
                if not self.stop_evt.is_set():
                    self.on_log("会话异常: %s" % exc, "err")
            self._close_sock()
            if self.stop_evt.is_set() or self.opts.reconnect_ms <= 0:
                break
            self.on_state(connected=False)
            wait_s = self._reconnect_delay_s if self._reconnect_delay_s else delay
            self._reconnect_delay_s = None
            self.on_log("连接断开，%.1f 秒后自动重连…" % wait_s, "warn")
            if self.stop_evt.wait(wait_s):
                break
        self.on_state(connected=False)
        self._close_sock()

    def _send_identity(self):
        identity = P.student_identity_payload(
            pc=self.opts.pc, user=self.opts.user, ip=self.opts.ip,
            mac=self.opts.mac, seat=self.opts.seat)
        self.send(0x06, 0, 0, len(identity), identity)
        self._identity_sent = True
        self.on_log("identity frame sent", "info")

    def _session(self):
        # 官方流程：教师下发 cmd 0x5C 后学生才回 cmd 0x06；旧伪教师不发 0x5C 时
        # 短暂等待后兜底发送一次，兼容两种实现。
        self._identity_sent = not self.opts.send_identity
        identity_due = time.time() + 0.8
        if self.opts.heartbeat > 0:
            self.on_log("官方学生端无应用层心跳（cmd 0x59 是教师缩略图请求），忽略心跳设置",
                        "warn")
        buf = b""
        while not self.stop_evt.is_set():
            sock = self.sock
            if sock is None:
                break
            if not self._identity_sent and time.time() >= identity_due:
                self._send_identity()
            try:
                chunk = sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                self.on_log("teacher closed the connection", "err")
                break
            buf += chunk
            frames, buf = P.parse_frames(buf)
            if len(buf) > P.MAX_BUFFER:
                self.on_log("接收缓冲超过 %d 字节，截断保留尾部" % P.MAX_BUFFER, "warn")
                buf = buf[-P.MAX_BUFFER:]
            for cmd, f1, f2, f3, payload in frames:
                self.seen[cmd] = self.seen.get(cmd, 0) + 1
                self.on_frame("in", cmd, f1, f2, f3, payload, "teacher")
                self._handle(cmd, f1, f2, f3, payload)

    def _handle(self, cmd, f1, f2, f3, payload):
        if cmd == 0x5C:                     # 教师请求身份 -> 回 cmd 0x06
            if self.opts.send_identity:
                self._send_identity()
        elif cmd == 0x56:                   # 教师踢线/告别：0x56 f1=0 后按官方延迟重连
            if f1 == 0:
                self._reconnect_delay_s = 3.0
        elif cmd == 0x0B:                   # 教师请求名单 -> 旧抓包固定应答
            self.respond_sign_in()
        elif cmd == 0x59:                   # 教师请求缩略图 -> cmd 0x2B（f1=边长）
            if f1 <= 0:
                self.on_log("收到缩略图请求但 f1<=0，忽略", "warn")
                return
            jpeg = self.screen_jpeg(f1)
            if jpeg:
                try:
                    self.send(0x2B, f1, 0, len(jpeg), jpeg)
                    self.thumb_count += 1
                    self._thumb_fail = 0
                except OSError:
                    pass
            else:
                self._thumb_fail += 1
                if self._thumb_fail == 1 or self._thumb_fail % 12 == 0:
                    self.on_log("缩略图抓取失败：桌面不可见，且内置 GDI/GDI+、"
                                 "ffmpeg、Pillow 均不可用（可在高级设置启用固定 JPEG）",
                                 "err")
        elif cmd in (0x10, 0x0A):           # 官方收发消息：cmd 0x10（UTF-16LE）
            text = P.decode_text_message(payload)
            self.messages.append({"cmd": cmd, "text": text, "time": time.time()})
            self.on_message(cmd, text)
            self.on_log("收到教师消息(0x%X): %s" % (cmd, text), "info")
        elif cmd == 0x57:                   # 路径查询 -> 定长响应
            if f2 != 1:
                self.on_log("忽略 0x57 目录请求（f2=%s，仅支持 f2=1 目录枚举）" % f2,
                            "info")
                return
            try:
                path = payload.decode("utf-16-le", "replace").strip("\x00")
            except Exception:
                path = r"C:\Windows"
            if not path:
                path = self.opts.file_dir or r"C:\Windows"
            try:
                body = P.path_response_payload(path)
                self.send(0x58, 0, 0, len(body), body)
            except OSError:
                pass
        elif cmd == 0x1F4:                  # 策略
            self.policies.append({"f1": f1, "f2": f2, "f3": f3,
                                  "len": len(payload), "payload": payload})
            if self.opts.forward_policy:
                # 复用 self._policy_sock（stop() 统一关闭），不再每帧新建 socket
                try:
                    self._policy_sock.sendto(payload, self.opts.policy_8454)
                except OSError as exc:
                    self.on_log("8454 forward failed: %s" % exc, "err")
        elif cmd == 0x0D:                   # 远程命令
            if not self.opts.allow_exec:
                self.on_log("收到 0x0D 远程命令（未启用执行；用 --allow-exec 打开）", "warn")
                return
            try:
                obj = decode_command_json(payload)
                if not isinstance(obj, dict):
                    raise ValueError("不是 JSON 对象")
                para = obj.get("Para", "")
                self.on_log("执行 Para=%r" % para, "warn")
                r = run_remote_command(para, self.opts.exec_timeout)
                r["Tag"] = obj.get("Tag")
                r["Path"] = obj.get("Path")
                self.exec_results.append(r)
                self.on_log("rc=%s out=%s" % (r.get("rc"), (r.get("out") or "")[:400]), "info")
                # 现场抓包：官方对一次 0x0D 回两条 0x0D(UTF-16LE "1") 回执
                for _ in range(2):
                    try:
                        self.send(0x0D, 0, 0, 2, P.utf16("1"))
                    except OSError:
                        break
            except Exception as exc:
                self.on_log("0x0D parse/exec failed: %s" % exc, "err")
        elif cmd == 0x74:                   # 学生信息 / 奖励红花 JSON
            text = _decode_event_text(payload)
            data = _event_json(text)
            if isinstance(data, dict):
                self.profile.update(data)
            self.profile.setdefault("text", text)
            self.on_profile(dict(self.profile))
            self.on_event("flower", text)
            self.on_log("收到学生信息/红花(0x74): %s" % text[:200], "info")
        elif cmd == 0x73:                   # 发布排行榜
            text = _decode_event_text(payload)
            self.ranking = text
            self.on_event("ranking", text)
            self.on_log("收到奖励排行榜(0x73)", "info")
        elif cmd == 0x71:                   # 电子白板开/关
            self.on_event("whiteboard", {"open": bool(f1), "f1": f1,
                                         "text": _decode_event_text(payload)})
            self.on_log("电子白板：%s" % ("打开" if f1 else "关闭"), "info")
        elif cmd == 0x52:                   # 电子答题
            text = _decode_event_text(payload)
            self.on_event("answer", text)
            self.on_log("收到电子答题(0x52): %s" % text[:200], "info")
        elif cmd == 0x51:                   # 音乐播放
            text = _decode_event_text(payload)
            self.on_event("music", text)
            self.on_log("音乐播放(0x51): %s" % text[:120], "info")
        elif cmd == 0x6E:                   # 屏幕录制开始
            self.on_event("record_start", _decode_event_text(payload))
        elif cmd == 0x75:                   # 屏幕录制停止
            self.on_event("record_stop", _decode_event_text(payload))
        elif cmd == 0x0C:                   # 黑屏肃静
            text = _decode_event_text(payload)
            self.on_event("black_screen", text)
            self.on_log("收到黑屏肃静(0x0C): %s" % text[:120], "warn")
        elif cmd == 0x70:                   # 键盘锁
            self.on_event("keyboard_lock", f1)
        elif cmd in (0x61, 0x67):           # 接受提交请求 / 自动提交
            self.on_event("submit_accept" if cmd == 0x61 else "submit_auto",
                          _decode_event_text(payload))
        elif cmd == 0x68:
            self.on_event("exam_notice", _decode_event_text(payload))

    # ---- 屏幕源 ----------------------------------------------------------
    def send_text(self, text):
        """回发文本消息给教师端：官方学生端用 cmd 0x10，f3=载荷长度。"""
        data = P.text_message_payload(text)
        return self.send(0x10, 0, 0, len(data), data)

    # ---- 学生主动功能（导出函数对应） ----------------------------------
    def send_message(self, text):
        return self.send_text(text)

    def send_hand_up(self):
        """电子举手：StudentLogic!RequestHandUp → cmd 0x11，空载荷。"""
        wire = self.send(0x11, 0, 0, 0, b"")
        self.hand_up_count += 1
        self.on_log("已向教师端举手(0x11)", "done")
        return wire

    def respond_sign_in(self, info=None):
        """签到/点名应答：StudentLogic!RespondSignIn → cmd 0x0B。"""
        data = P.utf16(info or "$1234$1244$$$AUTO$")
        try:
            wire = self.send(0x0B, 0, 0, len(data), data)
            self.signed_in = True
            self.on_log("已发送签到应答(0x0B)", "done")
            self.on_event("signin", True)
            return wire
        except OSError:
            return b""

    def request_submit_file(self, path=""):
        """提交作业请求：StudentLogic!RequestSubmitFile → cmd 0x60。

        抓包未包含该命令；按导出函数语义发送 0x60，并把选中的本地路径以
        UTF-16LE 附带在载荷中，方便对端记录/回显（无路径时为空载荷）。
        """
        self.pending_submit = str(path or "")
        data = P.utf16(self.pending_submit) if self.pending_submit else b""
        wire = self.send(0x60, 0, 0, len(data), data)
        self.on_log("已发送提交作业请求(0x60)：%s" % (self.pending_submit or "（未附路径）"),
                    "done")
        return wire

    def send_file_bytes(self, payload):
        """发送文件数据（StudentLogic!SendFile → cmd 0x2f）。"""
        data = bytes(payload or b"")
        return self.send(0x2F, 0, 0, len(data), data)

    def screen_jpeg(self, size=None):
        if self.opts.jpeg_path and os.path.isfile(self.opts.jpeg_path):
            # 每次请求都要读：必须 with 打开，否则 Windows 上句柄泄漏还会锁文件
            with open(self.opts.jpeg_path, "rb") as fh:
                return fh.read()
        try:
            width = int(size or self.opts.thumbnail_width or THUMBNAIL_WIDTH)
        except (TypeError, ValueError):
            width = THUMBNAIL_WIDTH
        width = max(16, min(512, width))
        # Windows 默认走系统自带 GDI/GDI+（标准库 ctypes），不依赖外部程序
        data = capture_desktop_jpeg(width)
        if data:
            return data
        if self._ffmpeg:
            data = capture_ffmpeg(self._ffmpeg, width)
            if data:
                return data
        return capture_pil(width)


# --------------------------------------------------------------------------
# 9100 文件接收（TLV: [u32 len][u32 type][payload]）
# --------------------------------------------------------------------------
def _decode_name(raw):
    """文件名解码：先试 UTF-8，失败回退 GBK。

    折中方案：协议本身没带编码标记，GBK 中文名按 latin1 解会乱码，
    因此两种都试一次；都不行时用 latin1 兜底保证不出异常。
    """
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin1", "replace")


class FileReceiver(object):
    def __init__(self, port=9100, out_dir="received", on_log=None, on_done=None):
        self.port = int(port)
        self.out_dir = out_dir
        self.on_log = on_log or (lambda text, tag="info": None)
        self.on_done = on_done or (lambda *a, **k: None)
        self.stop_evt = threading.Event()
        self._srv = None
        self.files = []

    def start(self):
        os.makedirs(self.out_dir, exist_ok=True)
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", self.port))
        srv.listen(2)
        srv.settimeout(0.5)
        self._srv = srv
        threading.Thread(target=self._accept, name="file-rx", daemon=True).start()
        self.on_log("文件接收端监听 0.0.0.0:%d -> %s" % (self.port, self.out_dir), "info")
        return self

    def stop(self):
        self.stop_evt.set()
        if self._srv is not None:
            try:
                self._srv.close()
            except OSError:
                pass

    def _accept(self):
        while not self.stop_evt.is_set():
            try:
                conn, peer = self._srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self.on_log("file peer %s:%d" % peer, "done")
            threading.Thread(target=self._session, args=(conn,), daemon=True).start()

    def _session(self, conn):
        buf = b""
        name = None
        fh = None
        expect = 0        # 文件头里声明的总长度
        written = 0       # 实际写入的字节数（用于和 expected 比对）
        sent_ready = False
        sent_done = False

        def send_word(value):
            """官方 9100 流内确认：4 字节小端 u32（1=数据就绪，2=完成）。"""
            try:
                conn.sendall(struct.pack("<I", int(value)))
                return True
            except OSError:
                return False

        conn.settimeout(0.5)
        while not self.stop_evt.is_set():
            try:
                chunk = conn.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            if len(buf) > P.MAX_BUFFER:
                # 记录长度异常时缓冲会只增不减：截断保留尾部，避免内存无界增长
                self.on_log("接收缓冲超过 %d 字节，截断保留尾部" % P.MAX_BUFFER, "warn")
                buf = buf[-P.MAX_BUFFER:]
            while len(buf) >= 8:
                rlen, rtype = struct.unpack_from("<II", buf, 0)
                if rlen < 4:
                    break
                if rlen > MAX_FRAME:
                    # 畸形记录长度：后续字节已无法定位，丢弃整段缓冲等新数据
                    self.on_log("记录长度 %d 超过上限 %d，丢弃接收缓冲"
                                % (rlen, MAX_FRAME), "err")
                    buf = b""
                    break
                if len(buf) < 4 + rlen:
                    break
                payload = buf[8:4 + rlen]
                buf = buf[4 + rlen:]
                if rtype == 0 and len(payload) >= 12:
                    size, _zero, nlen = struct.unpack_from("<III", payload, 0)
                    name = _decode_name(payload[12:12 + nlen])
                    if fh is not None:
                        # 新文件头到来时上一个文件还没收到结束帧：先关掉，别泄漏句柄
                        fh.close()
                        fh = None
                        self.on_log("上一个文件未收到结束帧，已按已收字节关闭", "warn")
                    safe = "".join(c for c in os.path.basename(name) if c not in '\\/:*?"<>|')
                    path = os.path.join(self.out_dir, safe or "received.bin")
                    fh = open(path, "wb")
                    expect = size
                    written = 0
                    sent_ready = False
                    self.files.append(path)
                    self.on_log("接收文件 %s (%d B)" % (name, size), "info")
                    if expect == 0 and not sent_ready:
                        sent_ready = send_word(1)
                elif rtype == 2 and fh is not None and len(payload) >= 4:
                    size = struct.unpack_from("<I", payload, 0)[0]
                    data = payload[4:4 + size]
                    fh.write(data)
                    written += len(data)
                    if expect and written >= expect and not sent_ready:
                        sent_ready = send_word(1)
                elif rtype == 4:
                    if fh:
                        if sent_ready and not sent_done:
                            sent_done = send_word(2)
                        fh.close()
                        fh = None
                        if written != expect:
                            self.on_log("文件结束但字节数不符：期望 %d，实际 %d"
                                        % (expect, written), "err")
                        else:
                            self.on_log("文件接收完成（%d B）" % written, "done")
                            try:
                                self.on_done(path)
                            except Exception:      # noqa: BLE001 - 回调失败不毁接收
                                pass
                    elif not sent_done:
                        sent_done = send_word(2)
        if fh:
            fh.close()
        try:
            conn.close()
        except OSError:
            pass


class FileControlClient(object):
    """8555 文件控制客户端：连教师 8555 发 ready/ack，收 file-offer(3)，
    文件收完后回 response(5)（抓包：首 u32=3）。"""

    def __init__(self, host, port=8555, on_offer=None, on_log=None):
        self.host = str(host)
        self.port = int(port)
        self.on_offer = on_offer or (lambda *a, **k: None)
        self.on_log = on_log or (lambda text, tag="info": None)
        self.stop_evt = threading.Event()
        self.sock = None
        self.offers = []
        self._thread = None
        self._warned = False

    def start(self):
        self._thread = threading.Thread(target=self._loop, name="ft-8555-cli",
                                        daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self.stop_evt.set()
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    @staticmethod
    def _offer_name(payload):
        try:
            text = payload.decode("utf-16-le", "ignore").split("\x00")[0].strip()
            if text:
                return os.path.basename(text.replace("\\", "/"))
        except Exception:              # noqa: BLE001
            pass
        return ""

    def _loop(self):
        from oseasy_toolkit.features.proto9003 import filetransfer as FT
        while not self.stop_evt.is_set():
            try:
                sock = socket.create_connection((self.host, self.port), timeout=3.0)
            except OSError as exc:
                if not self._warned:
                    self._warned = True
                    self.on_log("文件控制端 %s:%d 暂不可连：%s" % (
                        self.host, self.port, exc), "warn")
                if self.stop_evt.wait(1.5):
                    break
                continue
            self._warned = False
            self.sock = sock
            sock.settimeout(0.5)
            try:
                sock.sendall(P.tlv_record(FT.TYPE_READY, b""))
                sock.sendall(P.tlv_record(FT.TYPE_ACK, b""))
                self.on_log("文件控制已连接 %s:%d（8555 ready/ack）" % (
                    self.host, self.port), "info")
                buf = b""
                while not self.stop_evt.is_set():
                    try:
                        chunk = sock.recv(65536)
                    except socket.timeout:
                        continue
                    except OSError:
                        break
                    if not chunk:
                        break
                    buf += chunk
                    recs, buf = FT.parse_records(buf)
                    for rtype, payload in recs:
                        if rtype == FT.TYPE_FILE_OFFER_CTRL:
                            name = self._offer_name(payload)
                            self.offers.append({"name": name,
                                                "len": len(payload)})
                            self.on_offer(name, payload)
                            self.on_log("收到教师文件清单：%s" % (name or "未知文件"),
                                        "info")
            except OSError:
                pass
            finally:
                self.sock = None
                try:
                    sock.close()
                except OSError:
                    pass
            if self.stop_evt.wait(1.0):
                break

    def send_response(self, status=3, total=1320):
        """回执 response(type=5)：抓包总长 1320B，首 u32=3（成功）。"""
        sock = self.sock
        if sock is None:
            return False
        size = max(4, int(total) - 8)
        payload = struct.pack("<I", int(status)) + b"\x00" * (size - 4)
        try:
            sock.sendall(P.tlv_record(5, payload))
            return True
        except OSError:
            return False
