# -*- coding: utf-8 -*-
"""伪学生端（xenthon Fluent 版）。"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from oseasy_toolkit.features.home import status as HOME
from oseasy_toolkit.features.proto9003 import student as S

from .. import xent
from ..xent import get as get_xt
from .common import append_log, card, log_view, kv_row

_CLIENT = None


def _default_server():
    try:
        cache = HOME.teachers_cached(HOME.TTL_DISPLAY)
        ips = (cache or {}).get("ips") or []
        return (str(ips[0]) + ":9003") if ips else "127.0.0.1:9003"
    except Exception:          # noqa: BLE001
        return "127.0.0.1:9003"


@dataclass(frozen=True)
class StudentState:
    server: str = field(default_factory=_default_server)
    seat: str = "10"
    user: str = ""
    pc: str = ""
    allow_exec: bool = False
    message: str = ""
    connected: bool = False
    connecting: bool = False
    status: str = "未连接"
    log: tuple = ()


def init_state():
    return StudentState()


def handle(state, msg, rt, auth=False):
    global _CLIENT
    action = msg[1] if len(msg) > 1 else ""
    if action in ("server", "seat", "user", "pc", "message"):
        return replace(state, **{action: str(msg[2])})
    if action == "allow_exec":
        return replace(state, allow_exec=bool(msg[2]))
    if action == "connect":
        if state.connected or state.connecting:
            return replace(state, log=append_log(state.log, "已连接或正在连接中"))
        try:
            opts = S.StudentOptions(
                server=state.server.strip() or "127.0.0.1:9003",
                seat=int(state.seat or "10"),
                user=state.user.strip() or None,
                pc=state.pc.strip() or None,
                allow_exec=bool(state.allow_exec),
            )
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "无法连接：%s" % exc))

        def post_log(text, tag="info"):
            xent.post(("student", "log", text))

        def post_state(**kw):
            xent.post(("student", "state", kw))

        client = S.StudentClient(
            opts,
            on_log=post_log,
            on_state=post_state,
            on_message=lambda cmd, text: xent.post(("student", "log", "收到教师消息：%s" % text)),
            on_event=lambda kind, data=None: xent.post(("student", "log", "[%s] %s" % (kind, data))),
        )
        _CLIENT = client
        state = replace(state, connecting=True, status="连接中…",
                        log=append_log(state.log, "正在连接 %s …" % opts.server))

        def work():
            try:
                client.start()
            except Exception as exc:          # noqa: BLE001
                xent.post(("student", "error", str(exc)))

        rt.spawn(work, "student-connect")
        return state
    if action == "disconnect":
        client = _CLIENT
        _CLIENT = None
        if client is not None:
            def work():
                try:
                    client.stop()
                except Exception:          # noqa: BLE001
                    pass
            rt.spawn(work, "student-stop")
        return replace(state, connected=False, connecting=False, status="未连接",
                       log=append_log(state.log, "已断开"))
    if action == "send":
        text = state.message.strip()
        if not text:
            return replace(state, log=append_log(state.log, "消息内容为空"))
        if _CLIENT is None or not state.connected:
            return replace(state, log=append_log(state.log, "未连接，无法发送消息"))
        client = _CLIENT

        def work():
            try:
                client.send_message(text)
            except Exception as exc:          # noqa: BLE001
                xent.post(("student", "log", "发送失败：%s" % exc))

        rt.spawn(work, "student-send")
        return replace(state, message="",
                       log=append_log(state.log, "→ 教师：%s" % text))
    if action == "state":
        kw = msg[2] if isinstance(msg[2], dict) else {}
        connected = bool(kw.get("connected"))
        server = str(kw.get("server") or state.server)
        status = ("已连接 %s" % server) if connected else "未连接"
        return replace(state, connected=connected, connecting=False, status=status)
    if action == "error":
        return replace(state, connected=False, connecting=False, status="连接失败",
                       log=append_log(state.log, "连接失败：%s" % msg[2]))
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def view(state):
    xt = get_xt()
    def row(label, widget):
        return xt.row(xt.text(label, fontsize=12, w=100), widget,
                      gap=8, items="center", fill=True)
    form = xt.card(
        xt.text("连接设置", fontsize=15, fontweight="semi_bold"),
        row("教师机地址", xt.textbox("127.0.0.1:9003", text=state.server,
                                   on_change=lambda t: ("student", "server", t))),
        row("座位号", xt.textbox("10", w=80, text=state.seat,
                               on_change=lambda t: ("student", "seat", t))),
        row("用户名", xt.textbox("留空使用本机用户", text=state.user,
                               on_change=lambda t: ("student", "user", t))),
        row("主机名", xt.textbox("留空使用本机主机名", text=state.pc,
                               on_change=lambda t: ("student", "pc", t))),
        xt.checkbox("允许教师端执行远程命令", checked=state.allow_exec,
                    on_change=lambda v: ("student", "allow_exec", v)),
        xt.row(
            xt.button("连接", style="accent", enabled=not state.connected and not state.connecting,
                      on_invoke=("student", "connect")),
            xt.button("断开", enabled=state.connected or state.connecting,
                      on_invoke=("student", "disconnect")),
            xt.progressring(w=18, h=18) if state.connecting else None,
            xt.text(state.status, fontsize=12),
            gap=8, items="center", wrap="wrap",
        ),
        gap=8, items="stretch",
    )
    chat = xt.card(
        xt.text("向教师发送消息", fontsize=15, fontweight="semi_bold"),
        xt.textbox("输入消息内容", text=state.message,
                   on_change=lambda t: ("student", "message", t)),
        xt.button("发送", style="accent", enabled=state.connected,
                  on_invoke=("student", "send")),
        gap=8, items="stretch",
    )
    return xt.column(
        xt.text("伪学生端", fontsize=24, fontweight="semi_bold"),
        xt.text("9003 学生端（xenthon Fluent 版）。", fontsize=12),
        xt.row(xt.column(form, chat, gap=10, items="stretch", grow=1),
               xt.column(log_view(state.log, height=320, key="student-log"),
                         gap=8, items="stretch", w=460),
               gap=12, items="stretch", grow=1, fill=True),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    global _CLIENT
    if _CLIENT is not None:
        try:
            _CLIENT.stop()
        except Exception:          # noqa: BLE001
            pass
        _CLIENT = None


__all__ = ["StudentState", "init_state", "handle", "view", "shutdown"]
