#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fake_teacher_9003_gui.py — 9003 伪教师端图形控制台（授权教学测试专用）

依赖：Python 3.8+ 标准库（tkinter/ttk）。可选依赖 argparse 之外无第三方库。
帧编解码与预设载荷复用同目录的 fake_teacher_9003.py，保证与抓包逐字节一致。

用法：
    python3 fake_teacher_9003_gui.py                 # 打开图形界面
    python3 fake_teacher_9003_gui.py --selftest      # 无窗口自检（CI 可用）
    python3 fake_teacher_9003_gui.py --shot out.png  # 启动后自动截图（需 DISPLAY）

界面分三块：
    左侧上：监听/连接控制 + 一键握手 + 快捷命令
    左侧下：策略(500)/配置(45)/自定义帧/7777 广播/心跳
    右侧  ：收发日志（带 cmd 预览与 payload 解码）

安全说明：该工具仅用于对自有 Os-Easy 教学环境做授权安全验证；
不要用于未授权的网络。
"""

import argparse
import json
import os
import queue
import socket
import struct
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    import fake_teacher_9003 as core
except Exception as exc:  # pragma: no cover - 仅缺文件时触发
    sys.stderr.write("无法导入 fake_teacher_9003.py: %s\n" % exc)
    core = None

APP_TITLE = "9003 伪教师端控制台 — 授权测试专用"

# ---------------------------------------------------------------- tkinter 容错导入
TK_OK = True
TK_ERR = ""
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
except Exception as exc:  # pragma: no cover
    TK_OK = False
    TK_ERR = str(exc)


def build_gui_frame(cmd, f1, f2, f3, blob, mode):
    """把界面上的 payload 输入转换成 bytes（mode 决定编码方式）。"""
    if core is None:
        raise RuntimeError("fake_teacher_9003 模块未加载")
    if mode == "hex":
        raw = bytes.fromhex(blob.strip())
    elif mode == "utf16":
        raw = blob.encode("utf-16-le")
    elif mode == "json":
        raw = blob.encode("utf-8")
    else:
        raw = blob.encode("gbk", "replace")
    return core.build_frame(cmd, f1, f2, f3, raw)


class TeacherServer(object):
    """最小 9003 服务端：accept → 每连接一个读线程 → 事件进 queue。"""

    def __init__(self, events):
        self.events = events
        self.lock = threading.Lock()
        self.sock = None
        self.threads = []
        self.conns = []              # list of (sock, addr)
        self.running = False
        self.port = 9003

    def start(self, bind_ip, port):
        if self.running:
            return False, "已在监听"
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((bind_ip, port))
            s.listen(8)
            s.settimeout(0.5)
        except OSError as exc:
            s.close()
            return False, "bind 失败: %s" % exc
        self.sock = s
        self.port = port
        self.running = True
        t = threading.Thread(target=self._accept_loop, daemon=True)
        t.start()
        self.threads.append(t)
        self.events.put(("status", "监听中 %s:%d" % (bind_ip, port)))
        return True, "ok"

    def _accept_loop(self):
        while self.running and self.sock is not None:
            try:
                c, addr = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self.conns.append((c, addr))
            self.events.put(("log", "客户端接入 %s:%d" % (addr[0], addr[1])))
            t = threading.Thread(target=self._reader, args=(c, addr), daemon=True)
            t.start()
            self.threads.append(t)

    def _reader(self, c, addr):
        buf = b""
        while self.running:
            try:
                chunk = c.recv(65536)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            try:
                frames, buf = core.parse_frames(buf)
            except Exception as exc:
                self.events.put(("log", "解析错误: %s" % exc))
                buf = b""
                continue
            for cmd, f1, f2, f3, payload in frames:
                self.events.put(("frame", ("rx", cmd, f1, f2, f3, payload)))
        self.events.put(("log", "客户端断开 %s:%d" % (addr[0], addr[1])))
        try:
            c.close()
        except OSError:
            pass

    def broadcast_frame(self, frame):
        """向所有已连接客户端发送一帧；返回成功数。"""
        if not self.running:
            return 0, "未启动监听"
        sent = 0
        with self.lock:
            for c, _addr in list(self.conns):
                try:
                    c.sendall(frame)
                    sent += 1
                except OSError:
                    try:
                        c.close()
                    except OSError:
                        pass
                    if (c, _addr) in self.conns:
                        self.conns.remove((c, _addr))
        return sent, "ok"

    def stop(self):
        self.running = False
        s = self.sock
        self.sock = None
        if s is not None:
            try:
                s.close()
            except OSError:
                pass
        with self.lock:
            for c, _addr in list(self.conns):
                try:
                    c.close()
                except OSError:
                    pass
            self.conns = []
        self.events.put(("status", "已停止"))


class Broadcast(object):
    """7777 频道广播（教师端发现通道，3 s 周期）。"""

    def __init__(self, events):
        self.events = events
        self.thread = None
        self.stop_flag = threading.Event()

    def start(self, channel, ip, interval, port=7777):
        if self.thread and self.thread.is_alive():
            return False, "广播已在运行"
        self.stop_flag.clear()
        self.thread = threading.Thread(
            target=self._loop, args=(channel, ip, interval, port), daemon=True)
        self.thread.start()
        return True, "ok"

    def _loop(self, channel, ip, interval, port):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            while not self.stop_flag.is_set():
                payload = core.teacher_broadcast_payload(channel, ip)
                try:
                    s.sendto(payload, ("255.255.255.255", port))
                    self.events.put(("log", "7777 广播 channel=%d ip=%s" % (channel, ip)))
                except OSError as exc:
                    self.events.put(("log", "7777 广播失败: %s" % exc))
                self.stop_flag.wait(interval)
        finally:
            s.close()

    def stop(self):
        self.stop_flag.set()


class Heartbeat(object):
    def __init__(self, events):
        self.events = events
        self.thread = None
        self.stop_flag = threading.Event()

    def start(self, interval):
        if self.thread and self.thread.is_alive():
            return False, "心跳已在运行"
        self.stop_flag.clear()
        self.thread = threading.Thread(target=self._loop, args=(interval,), daemon=True)
        self.thread.start()
        return True, "ok"

    def _loop(self, interval):
        while not self.stop_flag.is_set():
            yield_frame = core.build_frame(0x59, 64, 0, 0, b"")
            if self.on_send is not None:
                self.on_send(yield_frame)
            self.stop_flag.wait(interval)

    def stop(self):
        self.stop_flag.set()


class App(object):
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.server = TeacherServer(self.events)
        self.broadcast = Broadcast(self.events)
        self.heartbeat = Heartbeat(self.events)
        self.heartbeat.on_send = self._send_frame
        self._build()
        self.root.after(100, self._drain)

    # ------------------------------------------------------------ UI 构建
    def _build(self):
        self.root.title(APP_TITLE)
        self.root.geometry("1180x760")
        self.root.minsize(980, 640)
        style = ttk.Style(self.root)
        for theme in ("vista", "winnative", "clam", "alt", "default"):
            if theme in style.theme_names():
                try:
                    style.theme_use(theme)
                    break
                except tk.TclError:
                    continue
        paned = ttk.Panedwindow(self.root, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=6, pady=4)

        left = ttk.Frame(paned)
        paned.add(left, weight=3)
        right = ttk.Frame(paned)
        paned.add(right, weight=4)

        self._build_server(left)
        self._build_quick(left)
        self._build_policy(left)
        self._build_custom(left)
        self._build_aux(left)
        self._build_log(right)

        self.status = tk.StringVar(value="就绪（未监听）")
        bar = ttk.Label(self.root, textvariable=self.status, anchor="w",
                        relief="sunken")
        bar.pack(fill="x", side="bottom")

    def _build_server(self, parent):
        f = ttk.LabelFrame(parent, text="监听 / 连接")
        f.pack(fill="x", padx=4, pady=3)
        row = ttk.Frame(f)
        row.pack(fill="x", padx=4, pady=3)
        ttk.Label(row, text="绑定 IP").pack(side="left")
        self.bind_ip = tk.StringVar(value="0.0.0.0")
        ttk.Entry(row, textvariable=self.bind_ip, width=14).pack(side="left", padx=3)
        ttk.Label(row, text="端口").pack(side="left")
        self.port = tk.StringVar(value="9003")
        ttk.Entry(row, textvariable=self.port, width=7).pack(side="left", padx=3)
        self.btn_start = ttk.Button(row, text="启动监听", command=self.on_start)
        self.btn_start.pack(side="left", padx=4)
        self.btn_stop = ttk.Button(row, text="停止", command=self.on_stop,
                                   state="disabled")
        self.btn_stop.pack(side="left")
        self.auto_handshake = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="客户端接入后自动发握手序列 (24/116/11/111/28/45)",
                        variable=self.auto_handshake).pack(anchor="w", padx=6)
        row2 = ttk.Frame(f)
        row2.pack(fill="x", padx=4, pady=3)
        ttk.Label(row2, text="学生名").pack(side="left")
        self.student_name = tk.StringVar(value="student")
        ttk.Entry(row2, textvariable=self.student_name, width=10).pack(side="left", padx=3)
        ttk.Label(row2, text="学生 IP").pack(side="left")
        self.student_ip = tk.StringVar(value="192.168.1.57")
        ttk.Entry(row2, textvariable=self.student_ip, width=14).pack(side="left", padx=3)
        ttk.Label(row2, text="教师 IP").pack(side="left")
        self.teacher_ip = tk.StringVar(value="192.168.1.200")
        ttk.Entry(row2, textvariable=self.teacher_ip, width=14).pack(side="left", padx=3)

    def _build_quick(self, parent):
        f = ttk.LabelFrame(parent, text="快捷命令（发送给所有已连接学生）")
        f.pack(fill="x", padx=4, pady=3)
        grid = ttk.Frame(f)
        grid.pack(fill="x", padx=4, pady=3)
        buttons = [
            ("握手序列 24/116/11/111/28/45", self.on_handshake),
            ("策略 500(网页拦截)", self.on_policy),
            ("配置 45", self.on_config),
            ("键盘锁 70 (f1=0 开/1 关)", self.on_keyboard_lock),
            ("黑屏肃静 0c", self.on_black_screen),
            ("结束考试 35(收取试卷)", self.on_exam_end),
            ("心跳 89", lambda: self.on_single_heartbeat()),
        ]
        for i, (text, cb) in enumerate(buttons):
            ttk.Button(grid, text=text, command=cb).grid(
                row=i // 4, column=i % 4, sticky="ew", padx=2, pady=2)
        for c in range(4):
            grid.columnconfigure(c, weight=1)

    def _build_policy(self, parent):
        f = ttk.LabelFrame(parent, text="行为管控策略 (cmd 500)")
        f.pack(fill="x", padx=4, pady=3)
        row = ttk.Frame(f)
        row.pack(fill="x", padx=4, pady=2)
        ttk.Label(row, text="CtrlCode").pack(side="left")
        self.ctrlcode = tk.StringVar(value=str(core.POLICY_DEFAULT_CTRLCODE
                                               if core and hasattr(core, "POLICY_DEFAULT_CTRLCODE")
                                               else -1140850671))
        ttk.Entry(row, textvariable=self.ctrlcode, width=13).pack(side="left", padx=3)
        ttk.Label(row, text="sendState").pack(side="left")
        self.send_state = tk.StringVar(value="1")
        ttk.Entry(row, textvariable=self.send_state, width=5).pack(side="left", padx=3)
        ttk.Label(row, text="serverIp").pack(side="left")
        self.policy_server = tk.StringVar(value="192.168.1.200")
        ttk.Entry(row, textvariable=self.policy_server, width=14).pack(side="left", padx=3)
        ttk.Label(f, text="tipInfo（GBK 编码）").pack(anchor="w", padx=6)
        self.tip_info = tk.Text(f, height=2, wrap="word")
        self.tip_info.insert("1.0", "网页已经被拦截，请不要搜索限制内容!")
        self.tip_info.pack(fill="x", padx=6, pady=(0, 4))

    def _build_custom(self, parent):
        f = ttk.LabelFrame(parent, text="自定义帧（cmd / f1 / f2 / f3 / payload）")
        f.pack(fill="x", padx=4, pady=3)
        row = ttk.Frame(f)
        row.pack(fill="x", padx=4, pady=2)
        self.c_cmd = tk.StringVar(value="89")
        self.c_f1 = tk.StringVar(value="0")
        self.c_f2 = tk.StringVar(value="0")
        self.c_f3 = tk.StringVar(value="0")
        for label, var, width in (("cmd", self.c_cmd, 6), ("f1", self.c_f1, 5),
                                  ("f2", self.c_f2, 5), ("f3", self.c_f3, 6)):
            ttk.Label(row, text=label).pack(side="left")
            ttk.Entry(row, textvariable=var, width=width).pack(side="left", padx=2)
        self.payload_mode = tk.StringVar(value="gbk")
        mode = ttk.Combobox(row, textvariable=self.payload_mode, width=7,
                            state="readonly",
                            values=("gbk", "json", "utf16", "hex", "text"))
        mode.pack(side="left", padx=6)
        self.c_payload = tk.Text(f, height=3, wrap="none")
        self.c_payload.insert("1.0", "")
        self.c_payload.pack(fill="x", padx=6, pady=2)
        ttk.Button(f, text="发送自定义帧", command=self.on_custom).pack(
            anchor="e", padx=6, pady=3)

    def _build_aux(self, parent):
        f = ttk.LabelFrame(parent, text="辅助通道")
        f.pack(fill="x", padx=4, pady=3)
        row = ttk.Frame(f)
        row.pack(fill="x", padx=4, pady=2)
        ttk.Label(row, text="7777 频道").pack(side="left")
        self.chan = tk.StringVar(value="2")
        ttk.Entry(row, textvariable=self.chan, width=5).pack(side="left", padx=2)
        ttk.Label(row, text="广播 IP").pack(side="left")
        self.bip = tk.StringVar(value="192.168.1.200")
        ttk.Entry(row, textvariable=self.bip, width=14).pack(side="left", padx=2)
        ttk.Label(row, text="间隔 s").pack(side="left")
        self.bint = tk.StringVar(value="3")
        ttk.Entry(row, textvariable=self.bint, width=4).pack(side="left", padx=2)
        self.btn_bc = ttk.Button(row, text="开始广播", command=self.on_broadcast)
        self.btn_bc.pack(side="left", padx=4)
        self.btn_bc_stop = ttk.Button(row, text="停止", command=self.on_broadcast_stop,
                                      state="disabled")
        self.btn_bc_stop.pack(side="left")
        row2 = ttk.Frame(f)
        row2.pack(fill="x", padx=4, pady=2)
        ttk.Label(row2, text="心跳间隔 s").pack(side="left")
        self.hb_interval = tk.StringVar(value="5")
        ttk.Entry(row2, textvariable=self.hb_interval, width=4).pack(side="left", padx=2)
        self.btn_hb = ttk.Button(row2, text="开始心跳", command=self.on_heartbeat)
        self.btn_hb.pack(side="left", padx=4)
        self.btn_hb_stop = ttk.Button(row2, text="停止", command=self.on_heartbeat_stop,
                                      state="disabled")
        self.btn_hb_stop.pack(side="left")

    def _build_log(self, parent):
        f = ttk.LabelFrame(parent, text="收发日志")
        f.pack(fill="both", expand=True, padx=4)
        self.log = tk.Text(f, wrap="none", state="disabled")
        self.log.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(f, orient="vertical", command=self.log.yview)
        sb.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=sb.set)
        bar = ttk.Frame(f)
        bar.pack(fill="x", side="bottom")
        ttk.Button(bar, text="清空日志", command=self.on_clear).pack(side="right", padx=2)
        ttk.Button(bar, text="导出日志", command=self.on_export).pack(side="right", padx=2)

    # ------------------------------------------------------------ 事件循环
    def _drain(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "log":
                    self._append(payload)
                elif kind == "status":
                    self.status.set(payload)
                elif kind == "frame":
                    direction, cmd, f1, f2, f3, data = payload
                    arrow = "->" if direction == "tx" else "<-"
                    self._append("%s cmd=%d(%s) f1=%d f2=%d f3=%d len=%d %s" % (
                        arrow, cmd, core.cmd_name(cmd), f1, f2, f3, len(data),
                        core.preview(data)))
                elif kind == "autohs":
                    self.on_handshake()
        except queue.Empty:
            pass
        self.root.after(80, self._drain)

    def _append(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", "[%s] %s\n" % (time.strftime("%H:%M:%S"), text))
        self.log.see("end")
        self.log.configure(state="disabled")

    # ------------------------------------------------------------ 动作
    def on_start(self):
        ok, msg = self.server.start(self.bind_ip.get().strip(),
                                    int(self.port.get() or 9003))
        if ok:
            self.btn_start.configure(state="disabled")
            self.btn_stop.configure(state="normal")
        else:
            messagebox.showerror("启动失败", msg)

    def on_stop(self):
        self.server.stop()
        self.heartbeat.stop()
        self.broadcast.stop()
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        self.btn_hb.configure(state="normal")
        self.btn_hb_stop.configure(state="disabled")
        self.btn_bc.configure(state="normal")
        self.btn_bc_stop.configure(state="disabled")

    def _send_frame(self, frame):
        n, msg = self.server.broadcast_frame(frame)
        if n == 0:
            self._append("无客户端连接，帧未发送")
        else:
            cmd = struct.unpack_from("<I", frame, 4)[0]
            self.events.put(("frame", ("tx", cmd, 0, 0, 0, frame[20:])))
        return n

    def _ns(self, **kw):
        class NS(object):
            pass
        o = NS()
        o.student_name = self.student_name.get() or "student"
        o.student_ip = self.student_ip.get() or "0.0.0.0"
        o.teacher_ip = self.teacher_ip.get() or "192.168.1.200"
        o.controller_port = 8040
        for k, v in kw.items():
            setattr(o, k, v)
        return o

    def on_handshake(self):
        if core is None:
            return
        for frame in core.handshake_frames(self._ns()):
            self._send_frame(frame)
        self._append("已发送握手序列")

    def on_policy(self):
        if core is None:
            return
        tip = self.tip_info.get("1.0", "end").strip()
        payload = core.policy_payload(int(self.ctrlcode.get() or 0),
                                      int(self.send_state.get() or 1),
                                      self.policy_server.get().strip(), tip)
        self._send_frame(core.build_frame(500, 0, 0, len(payload) - 1, payload))
        self._append("已发送策略 500 (%d B, f3=%d)" % (len(payload), len(payload) - 1))

    def on_config(self):
        if core is None:
            return
        payload = core.config_payload(assist_ip=self.teacher_ip.get() or "192.168.1.200")
        self._send_frame(core.build_frame(0x2D, 0, 0, len(payload), payload))
        self._append("已发送配置 45 (%d B)" % len(payload))

    def on_keyboard_lock(self):
        self._send_frame(core.build_frame(0x70, 0, 0, 0, b""))
        self._append("已发送键盘锁 0x70 (f1=0 启用)")

    def on_black_screen(self):
        self._send_frame(core.build_frame(0x0C, 0, 0, 0, b""))
        self._append("已发送黑屏肃静 0x0c")

    def on_exam_end(self):
        self._send_frame(core.build_frame(0x35, 0, 0, 0, b""))
        self._append("已发送结束考试 0x35")

    def on_single_heartbeat(self):
        self._send_frame(core.build_frame(0x59, 64, 0, 0, b""))
        self._append("已发送心跳 0x59")

    def on_custom(self):
        if core is None:
            return
        try:
            cmd = int(self.c_cmd.get(), 0)
            f1 = int(self.c_f1.get() or 0, 0)
            f2 = int(self.c_f2.get() or 0, 0)
            f3 = int(self.c_f3.get() or 0, 0)
            frame = build_gui_frame(cmd, f1, f2, f3,
                                    self.c_payload.get("1.0", "end").rstrip("\n"),
                                    self.payload_mode.get())
        except Exception as exc:
            messagebox.showerror("构造帧失败", str(exc))
            return
        self._send_frame(frame)
        self._append("已发送自定义帧 cmd=%d len=%d" % (cmd, len(frame) - 20))

    def on_broadcast(self):
        try:
            ch = int(self.chan.get() or 2)
            interval = float(self.bint.get() or 3)
        except ValueError:
            messagebox.showerror("参数错误", "频道/间隔必须是数字")
            return
        ok, msg = self.broadcast.start(ch, self.bip.get().strip(), interval)
        if ok:
            self.btn_bc.configure(state="disabled")
            self.btn_bc_stop.configure(state="normal")

    def on_broadcast_stop(self):
        self.broadcast.stop()
        self.btn_bc.configure(state="normal")
        self.btn_bc_stop.configure(state="disabled")

    def on_heartbeat(self):
        try:
            interval = float(self.hb_interval.get() or 5)
        except ValueError:
            messagebox.showerror("参数错误", "心跳间隔必须是数字")
            return
        ok, _ = self.heartbeat.start(interval)
        if ok:
            self.btn_hb.configure(state="disabled")
            self.btn_hb_stop.configure(state="normal")

    def on_heartbeat_stop(self):
        self.heartbeat.stop()
        self.btn_hb.configure(state="normal")
        self.btn_hb_stop.configure(state="disabled")

    def on_clear(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def on_export(self):
        path = filedialog.asksaveasfilename(defaultextension=".log",
                                            filetypes=[("log", "*.log"), ("all", "*.*")])
        if path:
            with open(path, "w") as f:
                f.write(self.log.get("1.0", "end"))
            self._append("日志已导出: %s" % path)


def selftest():
    if core is None:
        print("SELFTEST FAIL: core module missing")
        return 1
    core.selftest()
    f = build_gui_frame(0x2D, 0, 0, 5, "hello", "json")
    flen, cmd = struct.unpack_from("<II", f, 0)
    assert flen == 21 and cmd == 45, (flen, cmd)
    p = core.policy_payload()
    assert p.endswith(b"\x00") and len(p) == 140
    assert core.teacher_broadcast_payload(2, "192.168.1.200")
    print("GUI selftest OK: frame builder, policy preset, 7777 broadcast payload")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--shot", metavar="PNG", help="启动后自动截图并退出")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not TK_OK:
        print("tkinter 不可用: %s" % TK_ERR)
        return 2
    root = tk.Tk()
    app = App(root)
    if args.shot:
        def _shot():
            try:
                from PIL import ImageGrab  # type: ignore
                ImageGrab.grab().save(args.shot)
            except Exception:
                try:
                    os.system("import -window root '%s'" % args.shot)
                except Exception:
                    pass
            root.after(200, root.destroy)
        root.after(1200, _shot)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())