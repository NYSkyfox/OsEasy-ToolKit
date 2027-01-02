# -*- coding: utf-8 -*-
"""抓包（xenthon Fluent 版）：LiveCapture + 实时统计/包摘要/日志。"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field, replace

from oseasy_toolkit.features.capture import live as CAP

from .. import bridge, xent
from ..xent import get as get_xt
from .common import append_log, log_view

MODE_LABELS = (("自动（推荐）", "auto"), ("raw（需管理员）", "raw"),
               ("listen（免管理员）", "listen"))

_CAP = None
_PENDING = []
_LOCK = threading.Lock()


def _default_out():
    name = time.strftime("capture-%Y%m%d-%H%M%S.pcap")
    return os.path.abspath(os.path.join("captures", name))


@dataclass(frozen=True)
class CaptureState:
    mode: int = 0
    ports: str = ""
    hosts: str = ""
    groups: str = ""
    all_ports: bool = False
    out_path: str = field(default_factory=_default_out)
    upload_url: str = ""
    upload_name: str = ""
    upload_interval: str = "5"
    running: bool = False
    status: str = "未开始"
    count: int = 0
    byte_count: int = 0
    filtered: int = 0
    packets: tuple = ()
    log: tuple = ()


def init_state():
    return CaptureState()


def _on_packet(rec):
    """抓包线程回调：只入队摘要，由 UI 线程取走。"""
    try:
        line = "%.3f  %s  %s:%s → %s:%s  %s B  %s" % (
            float(rec.get("rel") or 0), rec.get("proto") or "?",
            rec.get("src") or "?", rec.get("sport") or "",
            rec.get("dst") or "?", rec.get("dport") or "",
            rec.get("length") or 0, rec.get("note") or "")
    except Exception:          # noqa: BLE001
        return
    with _LOCK:
        if len(_PENDING) < 300:
            _PENDING.append(line)


def _human(size):
    size = float(size or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return ("%.0f %s" % (size, unit)) if unit == "B" else ("%.1f %s" % (size, unit))
        size /= 1024.0
    return "%.1f GB" % size


def handle(state, msg, rt, auth=False):
    global _CAP
    action = msg[1] if len(msg) > 1 else ""
    if action in ("ports", "hosts", "groups", "out_path", "upload_url",
                  "upload_name", "upload_interval"):
        return replace(state, **{action: str(msg[2])})
    if action == "mode":
        return replace(state, mode=int(msg[2]))
    if action == "all_ports":
        return replace(state, all_ports=bool(msg[2]))
    if action == "start":
        if state.running:
            return replace(state, log=append_log(state.log, "抓包已在运行"))
        mode = MODE_LABELS[state.mode % len(MODE_LABELS)][1]
        try:
            cap = CAP.LiveCapture(
                mode=mode,
                ports=state.ports.strip() or None,
                all_ports=bool(state.all_ports),
                out_path=state.out_path.strip() or None,
                on_packet=_on_packet,
                on_event=lambda text: xent.post(("capture", "log", str(text))),
                hosts=state.hosts.strip() or None,
                join_groups=state.groups.strip() or None,
                upload_url=state.upload_url.strip() or None,
                upload_name=state.upload_name.strip() or None,
                upload_interval=float(state.upload_interval or "5"),
            )
            cap.describe()
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "启动失败：%s" % exc))
        with _LOCK:
            _PENDING.clear()
        _CAP = cap
        state = replace(state, running=True, status="启动中…", packets=(),
                        count=0, byte_count=0, filtered=0,
                        log=append_log(state.log, "正在启动抓包：" + cap.describe()))

        def work():
            try:
                info = cap.start()
            except Exception as exc:          # noqa: BLE001
                xent.post(("capture", "error", str(exc)))
            else:
                xent.post(("capture", "started", info.get("mode") or mode,
                           info.get("out_path") or ""))

        rt.spawn(work, "capture-start")

        def pump():
            while True:
                time.sleep(0.4)
                if _CAP is not cap:
                    break
                xent.post(("capture", "tick",))
                if not cap.running:
                    time.sleep(0.2)
                    if not cap.running and _CAP is cap:
                        xent.post(("capture", "tick",))
                    break

        rt.spawn(pump, "capture-pump")
        return state
    if action == "stop":
        cap = _CAP
        if cap is None:
            return replace(state, running=False, log=append_log(state.log, "当前没有抓包"))

        def work():
            try:
                stats = cap.stop()
            except Exception as exc:          # noqa: BLE001
                xent.post(("capture", "log", "停止失败：%s" % exc))
            else:
                xent.post(("capture", "stopped", stats.get("total", 0),
                           stats.get("bytes", 0), stats.get("out_path") or ""))

        rt.spawn(work, "capture-stop")
        return replace(state, status="正在停止…",
                       log=append_log(state.log, "正在停止抓包…"))
    if action == "started":
        mode, out_path = msg[2], msg[3]
        text = "开始抓包：模式 %s" % mode
        if out_path:
            text += "，输出 %s" % out_path
        return replace(state, running=True, status="抓包中（%s）" % mode,
                       log=append_log(state.log, text))
    if action == "tick":
        cap = _CAP
        if cap is None:
            return state
        try:
            stats = cap.stats()
        except Exception:          # noqa: BLE001
            stats = {}
        with _LOCK:
            fresh = _PENDING[:80]
            del _PENDING[:80]
        packets = (tuple(state.packets) + tuple(fresh))[-200:]
        running = bool(stats.get("running"))
        log = state.log
        if state.running and not running:
            log = append_log(log, "抓包已停止：共 %d 包 / %d 字节" % (
                stats.get("total", state.count), stats.get("bytes", state.byte_count)))
        status = ("抓包中（%s）" % (stats.get("mode") or "?")) if running else "已停止"
        return replace(state, running=running, status=status,
                       count=int(stats.get("total", state.count) or 0),
                       byte_count=int(stats.get("bytes", state.byte_count) or 0),
                       filtered=int(stats.get("filtered", state.filtered) or 0),
                       packets=packets, log=log)
    if action == "stopped":
        total, byte_count, out_path = msg[2], msg[3], msg[4]
        _CAP = None
        log = append_log(state.log, "抓包结束：共 %s 包 / %s" % (total, _human(byte_count)))
        if out_path:
            log = append_log(log, "输出：%s" % out_path)
        return replace(state, running=False, status="已停止",
                       count=int(total or state.count),
                       byte_count=int(byte_count or state.byte_count),
                       log=log)
    if action == "error":
        _CAP = None
        return replace(state, running=False, status="启动失败",
                       log=append_log(state.log, "抓包失败：%s" % msg[2]))
    if action == "open_dir":
        path = (state.out_path or "").strip()
        folder = os.path.dirname(os.path.abspath(path)) if path else ""
        if not folder or not os.path.isdir(folder):
            return replace(state, log=append_log(state.log, "还没有输出目录"))
        try:
            bridge.open_path(folder)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "打开目录失败：%s" % exc))
        return replace(state, log=append_log(state.log, "已打开：%s" % folder))
    if action == "clear":
        return replace(state, packets=())
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def view(state):
    xt = get_xt()
    def row(label, widget, hint=None):
        items = [xt.text(label, fontsize=12, w=96), widget]
        if hint:
            items.append(xt.text(hint, fontsize=11, w=170))
        return xt.row(*items, gap=8, items="center", fill=True)

    choices = [one[0] for one in MODE_LABELS]
    form = xt.card(
        xt.text("抓包设置", fontsize=15, fontweight="semi_bold"),
        row("模式", xt.combo(items=choices, sel=state.mode, w=180,
                           on_select=lambda i: ("capture", "mode", i))),
        row("端口过滤", xt.textbox("空=端口表默认，如 7777,8040-8045",
                                 text=state.ports,
                                 on_change=lambda t: ("capture", "ports", t))),
        row("IP 过滤", xt.textbox("空=全部 IP，如 10.13.0.0/24",
                                text=state.hosts,
                                on_change=lambda t: ("capture", "hosts", t))),
        row("组播组", xt.textbox("listen 用，空=自动", text=state.groups,
                               on_change=lambda t: ("capture", "groups", t))),
        xt.checkbox("不过滤端口（严格全抓，需 raw）", checked=state.all_ports,
                    on_change=lambda v: ("capture", "all_ports", v)),
        row("输出文件", xt.textbox("capture.pcap", text=state.out_path, grow=1,
                                 on_change=lambda t: ("capture", "out_path", t))),
        row("上传地址", xt.textbox("留空=只存本地", text=state.upload_url,
                                 on_change=lambda t: ("capture", "upload_url", t))),
        row("会话名", xt.textbox("空=自动命名", text=state.upload_name,
                              on_change=lambda t: ("capture", "upload_name", t))),
        row("上传间隔", xt.textbox("秒", w=70, text=state.upload_interval,
                                on_change=lambda t: ("capture", "upload_interval", t))),
        xt.row(
            xt.button("开始抓包", style="accent", enabled=not state.running,
                      on_invoke=("capture", "start")),
            xt.button("停止", enabled=state.running,
                      on_invoke=("capture", "stop")),
            xt.button("打开输出目录", on_invoke=("capture", "open_dir")),
            xt.button("清空表格", on_invoke=("capture", "clear")),
            gap=8, items="center", wrap="wrap",
        ),
        xt.text(state.status, fontsize=12),
        gap=8, items="stretch",
    )
    stats = xt.card(
        xt.text("实时统计", fontsize=15, fontweight="semi_bold"),
        xt.row(
            xt.text("已抓 %d 包" % state.count, fontsize=14, fontweight="semi_bold"),
            xt.text("/ %s" % _human(state.byte_count), fontsize=14),
            xt.text("过滤掉 %d 包" % state.filtered, fontsize=12),
            gap=12, items="center", wrap="wrap",
        ),
        gap=4, items="stretch",
    )
    packet_lines = list(state.packets[-80:]) or ["（暂无数据包）"]
    packet_box = xt.card(
        xt.text("实时数据包", fontsize=15, fontweight="semi_bold"),
        xt.scroll(
            xt.column(*[xt.text(line, fontsize=11, fontfamily="Consolas",
                               selectable=True, textwrap=True)
                         for line in packet_lines],
                      gap=1, items="stretch"),
            h=150, grow=1, fill=True, items="stretch", hbar="auto",
        ),
        gap=6, items="stretch",
    )
    return xt.column(
        xt.text("抓包", fontsize=24, fontweight="semi_bold"),
        xt.text("Windows raw 抓包 / 跨平台 UDP 监听，实时统计并生成 pcap 或文本日志。",
                fontsize=12),
        xt.row(
            xt.column(form, gap=10, items="stretch", w=520),
            xt.column(stats, packet_box,
                      log_view(state.log, height=180, key="capture-log"),
                      gap=10, items="stretch", grow=1, fill=True),
            gap=12, items="stretch", grow=1, fill=True,
        ),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    global _CAP
    cap = _CAP
    _CAP = None
    if cap is not None:
        try:
            cap.stop(1.5)
        except Exception:          # noqa: BLE001
            pass


__all__ = ["CaptureState", "init_state", "handle", "view", "shutdown"]
