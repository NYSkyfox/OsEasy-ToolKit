# -*- coding: utf-8 -*-
"""Agent 行协议客户端：HELLO/INFO/PWD/DRIVES/STAT/LS/GETB/PUTB/SHOT/EXEC 等与文件传输。"""
from __future__ import annotations

import base64
import os
import threading
import time

from oseasy_toolkit.features.agent.paths import remote_join, split_path
from oseasy_toolkit.features.agent.protocol import DRIVES_VERSION

CHUNK = 49152
UP_CHUNK = 3072

#: 单个 blob 的字符数上限（total 由服务端给，不能无脑信）。512 MB 远大于任何截图/文件分片，
#: 放在这里只是防止畸形应答把内存吃光。
MAX_BLOB_CHARS = 512 * 1024 * 1024

#: 递归下载的最大目录深度：给 junction / 符号链接兜底，避免远端配出环时无限展开
MAX_DEPTH = 64

#: 首次探测 STAT 的等待秒数：老脚本对未知命令一个字节都不回，
#: 用会话默认的 30 秒会让人「每次操作都像卡死」
STAT_PROBE_S = 2.0



def _remove_quiet(path):
    """删除本地半成品文件；失败静默（真正要报的是传输错误）。"""
    try:
        os.remove(path)
    except OSError:
        pass


def safe_local_name(name):
    """对端给的文件名 → 只取末段，杜绝「下载」变成在母机任意位置写文件。

    entry["name"] 来自目标机的 LS 应答（对端可控）：写成 C:/Windows/x.exe、
    ../../Startup/x.bat 或带盘符路径时，os.path.join 会把目标目录整个丢掉，
    于是递归下载变成 zip-slip 同类的任意写。这里只保留最后一段，
    "."、".." 与空名一律拒绝。
    """
    text = str(name or "").strip().replace(chr(92), "/")
    text = text.rsplit("/", 1)[-1]
    if text in ("", ".", ".."):
        raise AgentError("远端文件名不合法：%r" % (name,))
    return text


# --------------------------------------------------------------------------
# 客户端：行协议（HELLO/INFO/PWD/STAT/LS/GETB/PUTB/SHOT/EXEC/*/BYE）
# --------------------------------------------------------------------------
class AgentError(IOError):
    """Agent 侧返回的错误（远端语义），与本地 IO 错误区分开。"""


class Agent(object):
    def __init__(self, sock, timeout=30.0):
        self.sock = sock
        self.sock.settimeout(timeout)
        self.reader = sock.makefile("rb")
        self.lock = threading.RLock()
        self.greeting = ""
        #: greeting 的结构化版本（listener.parse_greeting 填；单独 new 出来时为空）
        self.greeting_info = {}
        #: 目标机主机名（从 greeting 里取；路由与恢复提示都靠它）
        self.host = ""
        #: 协议版本：3 = 带版本握手；1 = 老脚本（只保证最早那批命令）
        self.version = 0
        self.peer = None
        self.alive = True
        self.last_ping = 0.0
        #: 最后一次收发时刻（monotonic）：心跳据此只探测真正空闲的会话（1.44.3）
        self.last_io = time.monotonic()
        self.stat_supported = True
        self._stat_probed = False      # STAT 能力是否已探测过（只降级一次）
        #: DRIVES 是否可用（协议版本 4 起支持；老脚本不发这条命令）
        self.drives_supported = True
        #: 上一次 download_dir 因权限/占用而跳过的目录 [(远端路径, 原因)]
        self.last_skipped = []

    # ---- 基础 IO -----------------------------------------------------
    def close(self):
        """关闭会话；可重复调用（心跳线程与 UI 线程都可能触发 close）。"""
        self.alive = False
        reader, sock = self.reader, self.sock
        self.reader = None
        try:
            if reader is not None:
                reader.close()
        except Exception:
            pass
        try:
            if sock is not None:
                sock.close()
        except Exception:
            pass

    def _send(self, text):
        if not self.alive or self.sock is None:
            raise AgentError("agent 已断开")
        self.sock.sendall((text + "\n").encode("ascii"))
        self.last_io = time.monotonic()

    def _line(self):
        reader = self.reader
        if reader is None:
            # 连接已关闭：抛语义错误，而不是让 AttributeError 漏出去
            raise AgentError("agent 已断开")
        try:
            data = reader.readline()
            self.last_io = time.monotonic()
        except ValueError as exc:      # 另一个线程刚 close() 掉这个 reader
            self.alive = False
            raise AgentError("连接已关闭：%s" % exc)
        except OSError as exc:
            self.alive = False
            raise AgentError("读取失败：%s" % exc)
        if not data:
            self.alive = False
            raise AgentError("agent 已断开")
        return data.decode("utf-8", "replace").rstrip("\r\n")

    def _blob(self, tag, head=None):
        if head is None:
            head = self._line()
        head = self._err(head)
        parts = head.split(" ")
        if len(parts) < 2 or parts[0] != tag + "B":
            raise AgentError("非预期应答: %r" % head)
        total = int(parts[1])
        if total < 0 or total > MAX_BLOB_CHARS:
            # 畸形/恶意应答：宁可断开，也不要把内存交给对方决定
            self.close()
            raise AgentError("应答长度异常: %r" % head)
        buf, got = [], 0
        while got < total:
            chunk = self._line()
            buf.append(chunk)
            got += len(chunk)
        end = self._line()
        if end != tag + "E":
            raise AgentError("blob 结束标记异常: %r" % end)
        return base64.b64decode("".join(buf)[:total])

    @staticmethod
    def _err(line):
        if line.startswith("ERR "):
            raise AgentError(base64.b64decode(line[4:]).decode("utf-8", "replace"))
        return line

    # ---- 会话状态 -----------------------------------------------------
    def ping(self, timeout=5.0):
        """心跳探测；失败即关闭整条流并返回 False。

        超时切换必须在锁内：GUI 心跳线程每 5 秒调一次 ping(3.0)，若在锁外改
        socket 超时，正持锁做 30s 超时 readline 的上传/下载会被一起降成 3 秒，
        慢链路传输中途失败。读超时/读异常后 makefile 缓冲里可能残留半行，
        行协议已不可恢复，直接 close() 而不是只把 alive 置 False。
        """
        with self.lock:
            if not self.alive or self.sock is None:
                self.close()
                return False
            try:
                old = self.sock.gettimeout()
            except OSError:
                self.close()
                return False
            try:
                self.sock.settimeout(timeout)
                self._send("PING")
                line = self._line()
            except Exception:
                self.close()
                return False
            finally:
                try:
                    self.sock.settimeout(old)
                except Exception:
                    pass
        ok = line.startswith("PONG")
        if not ok:
            # 非 PONG 说明流已错位，同样不可再用
            self.close()
            return False
        self.last_ping = time.time()
        return True

    # ---- 信息 ---------------------------------------------------------
    def info(self):
        with self.lock:
            self._send("INFO")
            line = self._err(self._line())
        if not line.startswith("INFO "):
            raise AgentError("INFO 失败: %r" % line)
        return base64.b64decode(line[5:]).decode("utf-8", "replace").split("|")

    def pwd(self):
        with self.lock:
            self._send("PWD")
            line = self._err(self._line())
        if not line.startswith("PWD "):
            raise AgentError("PWD 失败: %r" % line)
        return base64.b64decode(line[4:]).decode("utf-8", "replace")

    def drives(self):
        """目标机可用磁盘根（如 ['C:\\', 'D:\\']）。

        DRIVES 是协议版本 4 新增的。老脚本对未知命令不回任何字节（PS 版 if 链
        没有 else），硬发会阻塞到会话超时，而且 socket.makefile 读超时后整条流
        不能再读 —— 那会连带弄坏老 Agent 的 LS/PWD。所以这里按握手版本门控：
        老 Agent 直接抛 AgentError，由调用方退回当前目录所在盘。
        """
        if not self.drives_supported or self.version < DRIVES_VERSION:
            raise AgentError("当前 Agent 版本不支持列出磁盘（需要协议版本 %d）"
                             % DRIVES_VERSION)
        with self.lock:
            self._send("DRIVES")
            line = self._line()
        if line.startswith("ERR "):
            self.drives_supported = False
            self._err(line)
        if not line.startswith("DRIVES "):
            raise AgentError("DRIVES 失败: %r" % line)
        return self._parse_drives(line)

    @staticmethod
    def _parse_drives(line):
        try:
            text = base64.b64decode(line[7:]).decode("utf-8", "replace")
        except Exception as exc:
            raise AgentError("DRIVES 应答异常: %r（%s）" % (line, exc))
        roots = []
        for one in text.split("|"):
            one = one.strip()
            if one and one not in roots:
                roots.append(one)
        roots.sort(key=lambda p: p.upper())
        return roots

    def stat(self, path):
        """远端 stat：{'path','size','ticks','dir'}。

        老版本 Agent 没有 STAT 命令时自动回退到父目录 LS 查找同名项；降级
        （stat_supported=False）只允许发生在首次探测，之后拿到非 STAT 应答
        一律按协议异常处理，避免一次偶发应答把 STAT 永久关掉。"""
        if self.stat_supported:
            if not self._stat_probed:
                line = self._probe_stat(path)
                self._stat_probed = True
                if line is None:
                    # 老脚本（PS 版对未知命令不回字节）或明确 ERR：静默降级一次
                    self.stat_supported = False
                elif line.startswith("STAT "):
                    return self._parse_stat(line)
                else:
                    self.stat_supported = False
                    self._err(line)
            else:
                with self.lock:
                    self._send("STAT " + self._b64(path))
                    line = self._err(self._line())
                if not line.startswith("STAT "):
                    raise AgentError("STAT 应答异常: %r" % line)
                return self._parse_stat(line)
        parent, name = split_path(path)
        for entry in self.ls(parent or "\\"):
            if entry["name"].lower() == (name or "").lower():
                return {"path": remote_join(parent, entry["name"]),
                        "size": entry["size"], "ticks": entry["ticks"],
                        "dir": entry["dir"]}
        raise AgentError("not found: %s" % path)

    def _probe_stat(self, path):
        """首次探测 STAT：短超时 + 宽异常。

        老脚本收到未知命令要么什么都不回（PS 版 if 链没有 else），要么回 ERR
        （PY 版）。什么都不回时原来会阻塞满会话超时（30s）再抛 socket.timeout，
        调用方把这次超时当成"目标机缺 python"，诊断全错。
        """
        if self.sock is None:
            return None
        saved = None
        with self.lock:
            try:
                saved = self.sock.gettimeout()
                self.sock.settimeout(STAT_PROBE_S)
                self._send("STAT " + self._b64(path))
                return self._line()
            except (OSError, AgentError):
                return None
            finally:
                try:
                    if self.sock is not None:
                        self.sock.settimeout(saved)
                except OSError:
                    pass

    @staticmethod
    def _parse_stat(line):
        full, size, ticks, typ = line[5:].split("|")
        return {"path": base64.b64decode(full).decode("utf-8", "replace"),
                "size": int(size or 0), "ticks": int(ticks or 0),
                "dir": typ == "D"}

    def size_of(self, path):
        return self.stat(path)["size"]

    def ls(self, path):
        with self.lock:
            self._send("LS " + self._b64(path))
            line = self._err(self._line())
            if not line.startswith("LSB "):
                raise AgentError("LS 失败: %r" % line)
            count = int(line.split(" ", 1)[1])
            entries = []
            for _ in range(count):
                row = self._line()
                if not row.startswith("E "):
                    raise AgentError("LS 行异常: %r" % row)
                name_b64, size, ticks, typ = row[2:].split("|")
                entries.append({"name": base64.b64decode(name_b64).decode("utf-8", "replace"),
                                "size": int(size or 0), "ticks": int(ticks or 0),
                                "dir": typ == "D"})
            end = self._line()
            if end != "LSE":
                raise AgentError("LS 结束异常: %r" % end)
        entries.sort(key=lambda e: (not e["dir"], e["name"].lower()))
        return entries

    # ---- 传输 ---------------------------------------------------------
    def get_chunk(self, path, offset, length):
        with self.lock:
            self._send("GETB %s %d %d" % (self._b64(path), offset, length))
            return self._blob("DB", self._line())

    def download(self, remote_path, local_path, size=None, progress=None,
                 cancel=None, verify=True):
        """下载远端文件；size=None 时自动 stat（不再要求用户手填）。

        字节数对不上（短读）或用户取消时删除本地半成品再抛错，绝不返回
        “成功”让上层把截断的文件当完整文件用。

        verify：显式传了 size（界面拿的是 LS 时的快照）时，结束时再 stat 一次复核。
        不做这一步的话，下载一个**正在被写入**的文件会停在快照大小、done == size，
        于是「成功」返回一个被截断的文件——日志文件、正在录制的视频都会踩到。
        代价是一次额外往返，单文件下载值得；目录下载由调用方关掉（几千个文件翻倍太贵）。
        """
        snap = size
        if size is None:
            size = self.size_of(remote_path)
        done = 0
        parent = os.path.dirname(os.path.abspath(local_path))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        # 两阶段写：先写 .oe_part，全部校验通过再 os.replace。
        # 直接 open(local_path,"wb") 会先把用户已有的文件截断，失败时再删掉它
        # ——覆盖下载失败 = 原文件永久丢失。
        part = local_path + ".oe_part"
        try:
            with open(part, "wb") as fh:
                while done < size:
                    if cancel is not None and cancel.is_set():
                        raise AgentError("已取消")
                    want = min(CHUNK, size - done)
                    data = self.get_chunk(remote_path, done, want)
                    if not data:
                        break
                    fh.write(data)
                    done += len(data)
                    if progress:
                        progress(done, size)
        except BaseException:
            _remove_quiet(part)
            raise
        if done != size:
            _remove_quiet(part)
            raise AgentError("下载不完整：%d / %d 字节" % (done, size))
        if verify and snap is not None:
            real = self.size_of(remote_path)
            if real != done:
                _remove_quiet(part)
                raise AgentError("远端文件在下载期间发生变化（%d → %d 字节），"
                                 "已丢弃这份不完整的副本，请重试" % (done, real))
        try:
            os.replace(part, local_path)
        except OSError as exc:
            _remove_quiet(part)
            raise AgentError("无法写入 %s：%s" % (local_path, exc))
        return done

    def put_file(self, local_path, remote_path, progress=None, cancel=None):
        size = os.path.getsize(local_path)
        with self.lock:
            self._send("PUTB %s %d" % (self._b64(remote_path), size))
            line = self._line()
            if line != "READY":
                self._err(line)                     # ERR：抛出远端原因
                raise AgentError("PUTB 未就绪: %r" % line)
            sent = 0
            with open(local_path, "rb") as fh:
                while True:
                    if cancel is not None and cancel.is_set():
                        self._send("DONE")
                        try:
                            self._line()
                        except Exception:
                            pass
                        # 取消也要收尾：否则目标机留一个截断的上传文件
                        self._cleanup_remote(remote_path)
                        raise AgentError("已取消")
                    chunk = fh.read(UP_CHUNK)
                    if not chunk:
                        break
                    self._send(base64.b64encode(chunk).decode("ascii"))
                    sent += len(chunk)
                    if progress:
                        progress(sent, size)
            self._send("DONE")
            line = self._line()
        if not line.startswith("PUTOK "):
            raise AgentError("上传失败: %r" % line)
        try:
            got = int(line.split(" ", 1)[1])
        except (IndexError, ValueError):
            got = -1
        if got != size:
            # 1.29.0：目标端在分片损坏时会自己删半成品；字节数对不上（服务端提前收尾）
            # 时客户端再补一次 RM，尽力不把残文件留在别人机器上。
            self._cleanup_remote(remote_path)
            raise AgentError("上传不完整：远端 %d / 本地 %d 字节（远端路径 %s，已尝试清理）"
                             % (got, size, remote_path))
        return got

    # ---- 其它 ---------------------------------------------------------
    def shot(self):
        """抓屏：与 GETB 一样走 blob 读取，别再手抄一份 _blob 的逻辑。"""
        with self.lock:
            self._send("SHOT")
            return self._blob("SHOT", self._line())

    def elev(self):
        """身份与提权判定：{ident, admin, system, version}。

        老版本 Agent 没有这条命令，服务端会回 ERR unknown command → 抛 AgentError，
        调用方据此提示「Agent 版本较旧」。
        """
        with self.lock:
            self._send("ELEV")
            line = self._err(self._line())
        if not line.startswith("ELEV "):
            raise AgentError("ELEV 失败: %r" % (line,))
        parts = base64.b64decode(line[5:]).decode("utf-8", "replace").split("|")
        return {"ident": parts[0] if parts else "",
                "admin": (parts[1] == "1") if len(parts) > 1 else False,
                "system": (parts[2] == "1") if len(parts) > 2 else False,
                "version": parts[3] if len(parts) > 3 else ""}

    def exec_cmd(self, cmd, timeout=None):
        """执行远端命令。timeout 给出时临时放宽 socket 读超时（长任务如 remote-run）。"""
        with self.lock:
            old = None
            if timeout is not None and self.sock is not None:
                try:
                    old = self.sock.gettimeout()
                    self.sock.settimeout(max(1.0, float(timeout)))
                except OSError:
                    old = None
            try:
                self._send("EXEC " + self._b64(cmd))
                return self._blob("XB").decode("utf-8", "replace")
            finally:
                if old is not None and self.sock is not None:
                    try:
                        self.sock.settimeout(old)
                    except OSError:
                        pass

    def op(self, name, *paths):
        """执行远端文件操作（MKDIR / RM / REN / CP），失败抛 AgentError。"""
        args = " ".join(self._b64(p) for p in paths)
        with self.lock:
            self._send(name + (" " + args if args else ""))
            line = self._err(self._line())
        # 成功应答必须是 OK：老版本脚本出错时可能回半句别的（或者回空行），
        # 以前这里原样返回、调用方无条件写「已完成」，界面上就成了「静默失败」。
        if line.strip().split(" ")[0] != "OK":
            raise AgentError("%s 未确认成功：%r" % (name, line))
        return line

    def download_dir(self, remote_dir, local_dir, progress=None, cancel=None):
        """递归下载整个远端目录，返回 (文件数, 总字节)。

        为什么先遍历再下载：界面的进度条是按字节算比例的，不先算总数就只能
        显示一个假的 100%。多一轮 LS 换来的是真实进度，值得。
        目录深度上限与 visited 保护是给 junction/符号链接用的：远端可能配出环。
        """
        plan = []
        total = 0
        skipped = []
        stack = [(remote_dir, local_dir, 0)]
        visited = set()
        while stack:
            rdir, ldir, depth = stack.pop()
            key = rdir.lower()
            if key in visited or depth > MAX_DEPTH:
                continue
            visited.add(key)
            try:
                entries = self.ls(rdir)
            except AgentError as exc:
                # 单个子目录读不到（ACL 拒绝/被占用）不该让整次下载作废：
                # 记下来继续，最后统一报告哪些目录被跳过。
                if not getattr(self, "alive", True):
                    # 连接已经断了：这不是「某个目录没权限」，必须整体失败
                    raise
                skipped.append((rdir, str(exc)))
                continue
            for entry in entries:
                rpath = remote_join(rdir, entry["name"])
                lpath = os.path.join(ldir, safe_local_name(entry["name"]))
                if entry["dir"]:
                    stack.append((rpath, lpath, depth + 1))
                else:
                    plan.append((rpath, lpath, entry["size"]))
                    total += entry["size"]
        os.makedirs(local_dir, exist_ok=True)
        done = 0
        count = 0
        for rpath, lpath, size in plan:
            if cancel is not None and cancel.is_set():
                raise AgentError("已取消")
            parent = os.path.dirname(lpath)
            if parent and not os.path.isdir(parent):
                os.makedirs(parent, exist_ok=True)

            def sub(got, _whole, _base=done):
                if progress:
                    progress(_base + got, total)

            # verify=False：目录下载的文件数可能成千上万，每个都多一次 stat 不值得；
            # 真要严格校验就单独下载那一个文件（那里会复核）。
            self.download(rpath, lpath, size=size, progress=sub, cancel=cancel,
                          verify=False)
            done += size
            count += 1
        if progress:
            progress(total, total)
        self.last_skipped = skipped
        return count, done

    def bye(self, wait=1.5):
        """主动断开：发 BYE，等目标端回 BYEOK 再关连接。

        为什么一定要等确认：**只有 BYE 才算「主动断开」**，目标端凭它清理痕迹
        （内存执行没有文件可删）并退出；收不到 BYE 的连接断开属于异常断开（断网、
        目标关机、工具箱被结束），脚本会继续保活重连。等不到 BYEOK 时按老版本处理，
        直接关掉即可，不要卡住调用方。
        """
        ok = False
        try:
            with self.lock:
                self._send("BYE")
                if wait and self.sock is not None:
                    old = self.sock.gettimeout()
                    try:
                        self.sock.settimeout(float(wait))
                        ok = self._line().startswith("BYEOK")
                    except Exception:
                        ok = False
                    finally:
                        try:
                            self.sock.settimeout(old)
                        except Exception:
                            pass
        except Exception:
            ok = False
        self.close()
        return ok

    def _cleanup_remote(self, path):
        """尽力删掉远端半成品（上传失败/取消时用）。删不掉静默：真正要报的是传输错误。"""
        try:
            self.op("RM", path)
        except Exception:
            pass

    @staticmethod
    def _b64(text):
        return base64.b64encode(text.encode("utf-8")).decode("ascii")
