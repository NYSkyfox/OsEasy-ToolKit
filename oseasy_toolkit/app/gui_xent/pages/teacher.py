# -*- coding: utf-8 -*-
"""伪教师端（xenthon Fluent 版）。"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from oseasy_toolkit.features.proto9003 import teacher as T

from .. import xent
from ..xent import get as get_xt
from .common import append_log, card, log_view

_SERVER = None


@dataclass(frozen=True)
class TeacherState:
    listen: str = "0.0.0.0:9003"
    teacher_ip: str = ""
    student_ip: str = "0.0.0.0"
    student_name: str = "student"
    heartbeat: str = "5"
    duration: str = "0"
    broadcast_channel: str = "0"
    running: bool = False
    status: str = "未启动"
    log: tuple = ()


def init_state():
    return TeacherState()


def handle(state, msg, rt, auth=False):
    global _SERVER
    action = msg[1] if len(msg) > 1 else ""
    if action in ("listen", "teacher_ip", "student_ip", "student_name",
                  "heartbeat", "duration", "broadcast_channel"):
        return replace(state, **{action: str(msg[2])})
    if action == "start":
        if state.running:
            return replace(state, log=append_log(state.log, "已在运行"))
        try:
            opts = T.TeacherOptions(
                listen=state.listen.strip() or "0.0.0.0:9003",
                handshake=True,
                teacher_ip=state.teacher_ip.strip() or None,
                student_ip=state.student_ip.strip() or None,
                student_name=state.student_name.strip() or None,
                heartbeat=float(state.heartbeat or "5"),
                duration=float(state.duration or "0"),
                broadcast_channel=int(state.broadcast_channel or "0"),
            )
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "参数错误：%s" % exc))
        server = T.TeacherServer(
            opts,
            on_log=lambda text, tag="info": xent.post(("teacher", "log", text)),
            on_session=lambda peer, up: xent.post(
                ("teacher", "log", "学生%s：%s" % ("上线" if up else "下线", peer))),
            on_student=lambda info, peer: xent.post(
                ("teacher", "log", "学生信息 %s：%s" % (peer, info))),
            on_message=lambda peer, text: xent.post(
                ("teacher", "log", "消息 %s：%s" % (peer, text))),
        )
        _SERVER = server
        state = replace(state, running=True, status="启动中…",
                        log=append_log(state.log, "正在启动 %s …" % opts.listen))

        def work():
            try:
                server.start()
            except Exception as exc:          # noqa: BLE001
                xent.post(("teacher", "error", str(exc)))
            else:
                bound = getattr(server, "bound", None)
                label = ("%s:%s" % bound) if isinstance(bound, tuple) else str(opts.listen)
                xent.post(("teacher", "started", label))

        rt.spawn(work, "teacher-start")
        return state
    if action == "stop":
        server = _SERVER
        _SERVER = None
        if server is not None:
            def work():
                try:
                    server.stop()
                except Exception:          # noqa: BLE001
                    pass
            rt.spawn(work, "teacher-stop")
        return replace(state, running=False, status="未启动",
                       log=append_log(state.log, "已停止"))
    if action == "handshake":
        if _SERVER is None:
            return replace(state, log=append_log(state.log, "服务未启动"))
        server = _SERVER

        def work():
            try:
                server.send_handshake()
                xent.post(("teacher", "log", "已发送握手"))
            except Exception as exc:          # noqa: BLE001
                xent.post(("teacher", "log", "发送握手失败：%s" % exc))

        rt.spawn(work, "teacher-handshake")
        return state
    if action == "started":
        return replace(state, running=True, status="监听中 %s" % msg[2],
                       log=append_log(state.log, "教师端已启动 %s" % msg[2]))
    if action == "error":
        return replace(state, running=False, status="启动失败",
                       log=append_log(state.log, "启动失败：%s" % msg[2]))
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def _field_row(xt, label, key, value, width=0):
    box = xt.textbox(text=str(value), w=width or None,
                     on_change=lambda t, k=key: ("teacher", k, t))
    return xt.row(xt.text(label, fontsize=12, w=110), box,
                  gap=8, items="center", fill=True)


def view(state):
    xt = get_xt()
    form = xt.card(
        xt.text("服务设置", fontsize=15, fontweight="semi_bold"),
        _field_row(xt, "监听地址", "listen", state.listen),
        _field_row(xt, "教师机 IP", "teacher_ip", state.teacher_ip),
        _field_row(xt, "学生机 IP", "student_ip", state.student_ip),
        _field_row(xt, "学生名", "student_name", state.student_name),
        _field_row(xt, "心跳(秒)", "heartbeat", state.heartbeat),
        _field_row(xt, "持续(0=不限)", "duration", state.duration),
        _field_row(xt, "广播掩码", "broadcast_channel", state.broadcast_channel),
        xt.row(
            xt.button("启动", style="accent", enabled=not state.running,
                      on_invoke=("teacher", "start")),
            xt.button("停止", enabled=state.running, on_invoke=("teacher", "stop")),
            xt.button("发送握手", enabled=state.running,
                      on_invoke=("teacher", "handshake")),
            xt.progressring(w=18, h=18) if state.running else None,
            xt.text(state.status, fontsize=12),
            gap=8, items="center", wrap="wrap",
        ),
        gap=8, items="stretch",
    )
    return xt.column(
        xt.text("伪教师端", fontsize=24, fontweight="semi_bold"),
        xt.text("9003 教师端（xenthon Fluent 版）。", fontsize=12),
        xt.row(form, log_view(state.log, height=360, key="teacher-log"),
               gap=12, items="stretch", grow=1, fill=True),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    global _SERVER
    if _SERVER is not None:
        try:
            _SERVER.stop()
        except Exception:          # noqa: BLE001
            pass
        _SERVER = None


__all__ = ["TeacherState", "init_state", "handle", "view", "shutdown"]
