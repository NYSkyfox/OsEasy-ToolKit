# -*- coding: utf-8 -*-
"""高级页（xenthon Fluent 版）：崩溃教师端与退出教师端。"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from oseasy_toolkit.domain import crashpayload as CP
from oseasy_toolkit.features.crash import CrashEngine, CrashOptions, validate_target
from oseasy_toolkit.features.crash.source import SourceAddress
from oseasy_toolkit.features.environment.actions import close_teacher
from oseasy_toolkit.features.home import status as HOME

from .. import xent
from ..xent import get as get_xt
from . import common as C
from .common import append_log, card, kv_row, log_view

_ENGINE = None

PARAM_FIELDS = (
    ("connect", "连接超时(秒)", "3", "连不上时最多等多久"),
    ("recv", "接收超时(秒)", "2", "等回包的时间，超时按无数据继续"),
    ("rounds", "轮次上限", "0", "0 = 不限，直到给出结论"),
    ("seconds", "时长上限(秒)", "0", "0 = 不限"),
    ("gap", "轮间隔(秒)", "0", "0 = 连打"),
)


def _default_host():
    try:
        cache = HOME.teachers_cached(HOME.TTL_DISPLAY)
        ips = (cache or {}).get("ips") or []
        return str(ips[0]) if ips else ""
    except Exception:          # noqa: BLE001
        return ""


@dataclass(frozen=True)
class AdvancedState:
    host: str = field(default_factory=_default_host)
    port: str = str(CP.DEFAULT_PORT)
    src_ip: str = ""
    auto_ip: bool = True
    connect: str = "3"
    recv: str = "2"
    rounds: str = "0"
    seconds: str = "0"
    gap: str = "0"
    second: bool = True
    running: bool = False
    round_text: str = "轮次 0"
    recv_text: str = "最近一轮：（未开始）"
    verdict_text: str = "判定：（未开始）"
    total_text: str = "累计：0 字节，耗时 0.0 秒"
    pending: str = ""
    log: tuple = ()


def init_state():
    return AdvancedState()


def _confirm_text(state, pending):
    if pending == "exit-teacher":
        host = state.host.strip()
        try:
            host, _port = validate_target(host, 9030)
        except ValueError:
            host = state.host or "?"
        return ("将向 %s:9030 发送退出教师端指令（killallproc → SYSTEM 执行 "
                "taskkill /F /IM Teacher.exe）。Teacher.exe 会被强制结束，"
                "学生端会掉线；请确认目标是你自有或已获授权的设备。确定继续？") % host
    return ("将向 %s:%s 连续发送崩溃载荷。判定成功意味着教师端进程已无响应，"
            "通常需要重启教师端。请确认目标是你自有或已获授权的设备。") % (
                state.host or "?", state.port or CP.DEFAULT_PORT)


def _crash_options(state):
    return CrashOptions(
        host=state.host.strip(),
        port=state.port.strip() or CP.DEFAULT_PORT,
        connect_timeout=state.connect.strip() or 3,
        recv_timeout=state.recv.strip() or 2,
        max_rounds=state.rounds.strip() or 0,
        max_seconds=state.seconds.strip() or 0,
        round_gap=state.gap.strip() or 0,
        second_packet=state.second,
        src_ip=state.src_ip.strip(),
    ).validated()


def _run_crash(state, rt):
    global _ENGINE
    try:
        opts = _crash_options(state)
    except ValueError as exc:
        return replace(state, log=append_log(state.log, str(exc)))
    state = replace(
        state, running=True, round_text="轮次 0", recv_text="最近一轮：（等待第一轮）",
        verdict_text="判定：（进行中）", total_text="累计：0 字节，耗时 0.0 秒",
        pending="",
        log=append_log(state.log, "开始 → %s:%d" % (opts.host, opts.port)),
    )
    engine = CrashEngine(opts, on_event=lambda kind, data:
                         xent.post(("advanced", "event", kind, data)))
    _ENGINE = engine
    source = None
    if state.auto_ip:
        source = SourceAddress(ip=opts.src_ip, on_log=lambda text, tag="info":
                               xent.post(("advanced", "log", text)))

    def work():
        try:
            if source is not None:
                ok, ip, reason = source.ensure()
                if ok:
                    engine.opts.src_ip = ip
                    xent.post(("advanced", "log",
                               "临时地址就绪：%s（%s）" % (ip, reason[:120])))
                else:
                    engine.opts.src_ip = ""
                    xent.post(("advanced", "log",
                               "临时地址不可用（%s），改用本机地址发送" % reason[:160]))
            stats = engine.run()
        except Exception as exc:          # noqa: BLE001
            xent.post(("advanced", "error", str(exc)))
        else:
            xent.post(("advanced", "done", stats))
        finally:
            if source is not None:
                ok, reason = source.release()
                xent.post(("advanced", "log",
                           "临时地址清理：%s" % reason[:160]))

    rt.spawn(work, "advanced-crash")
    return state


def _run_exit_teacher(state, rt):
    host = state.host.strip()
    try:
        host, _port = validate_target(host, 9030)
    except ValueError as exc:
        return replace(state, pending="", log=append_log(state.log, str(exc)))
    state = replace(state, pending="", log=append_log(
        state.log, "发送退出教师端指令 → %s:9030 …" % host))

    def work():
        try:
            result = close_teacher(host)
            xent.post(("advanced", "log", "退出教师端结果：%r" % (result,)))
        except Exception as exc:          # noqa: BLE001
            xent.post(("advanced", "log", "退出教师端失败：%s" % exc))
        xent.post(("advanced", "exit_done",))

    rt.spawn(work, "advanced-exit")
    return state


def handle(state, msg, rt, auth=False):
    action = msg[1] if len(msg) > 1 else ""
    if action in ("host", "port", "src_ip", "connect", "recv", "rounds",
                  "seconds", "gap"):
        return replace(state, **{action: str(msg[2])})
    if action == "auto_ip":
        return replace(state, auto_ip=bool(msg[2]))
    if action == "second":
        return replace(state, second=bool(msg[2]))
    if action == "pick_source":
        def work():
            try:
                src = SourceAddress()
                ip = src.pick()
                xent.post(("advanced", "src_ip", ip or ""))
                xent.post(("advanced", "log", "临时 IP：%s" % (ip or "没有空闲地址")))
            except Exception as exc:          # noqa: BLE001
                xent.post(("advanced", "log", "挑地址失败：%s" % exc))
        rt.spawn(work, "advanced-pick")
        return state
    if action == "start":
        try:
            opts = _crash_options(state)
        except ValueError as exc:
            return replace(state, log=append_log(state.log, str(exc)))
        if state.running:
            return state
        return replace(state, pending="start")
    if action == "exit_teacher":
        host = state.host.strip()
        try:
            validate_target(host, 9030)
        except ValueError as exc:
            return replace(state, log=append_log(state.log, str(exc)))
        return replace(state, pending="exit-teacher")
    if action == "confirm":
        result = int(msg[2])
        pending = state.pending
        state = replace(state, pending="")
        if result != 1:
            return replace(state, log=append_log(state.log, "已取消"))
        if pending == "start":
            return _run_crash(state, rt)
        if pending == "exit-teacher":
            return _run_exit_teacher(state, rt)
        return state
    if action == "stop":
        if _ENGINE is not None and state.running:
            _ENGINE.stop()
            return replace(state, log=append_log(state.log, "正在停止…"))
        return state
    if action == "event":
        kind, data = msg[2], msg[3]
        if kind == "log":
            text = data[0] if isinstance(data, (list, tuple)) and data else str(data)
            return replace(state, log=append_log(state.log, text))
        if kind == "round" and isinstance(data, dict):
            state = replace(
                state,
                round_text="轮次 %s" % data.get("index", 0),
                recv_text="最近一轮：r1=%s，r2=%s（%.2fs）" % (
                    data.get("r1_text"), data.get("r2_text"), data.get("cost", 0.0)),
                total_text="累计：%s 字节" % data.get("first_bytes", 0),
            )
            return replace(state, log=append_log(
                state.log, "#%s 路径 %s；r1=%s，r2=%s" % (
                    data.get("index", 0), data.get("path"), data.get("r1_text"),
                    data.get("r2_text"))))
        if kind == "verdict" and isinstance(data, dict):
            return replace(state, verdict_text="判定：%s" % data.get("text"),
                           log=append_log(state.log, "[判定] %s" % data.get("text")))
        if kind == "done" and isinstance(data, dict):
            return replace(
                state,
                total_text="累计：%s 字节，耗时 %.1f 秒，轮次 %s" % (
                    data.get("sent_bytes", 0), data.get("elapsed", 0.0),
                    data.get("rounds", 0)),
                log=append_log(state.log, "引擎结束：%s" % data.get("verdict")))
        return state
    if action == "done":
        stats = msg[2] if isinstance(msg[2], dict) else {}
        state = replace(state, running=False)
        if stats:
            state = replace(state,
                            total_text="累计：%s 字节，耗时 %.1f 秒，轮次 %s，探测 %s" % (
                                stats.get("sent_bytes", 0), stats.get("elapsed", 0.0),
                                stats.get("rounds", 0), stats.get("probes", 0)))
        return replace(state, log=append_log(state.log, "结束（%s）" %
                                             (stats or {}).get("verdict", "unknown")))
    if action == "error":
        return replace(state, running=False, verdict_text="判定：内部错误",
                       log=append_log(state.log, "引擎异常：%s" % msg[2]))
    if action == "exit_done":
        return state
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    if action == "src_ip":
        return replace(state, src_ip=str(msg[2]))
    return state


def _param_row(xt, state, key, label, hint):
    return xt.row(
        xt.text(label, fontsize=12, w=130),
        xt.textbox(text=str(getattr(state, key)), w=90,
                   on_change=lambda text, key=key: ("advanced", key, text)),
        xt.text(hint, fontsize=11, textwrap=True),
        gap=8, items="center", fill=True,
    )


def view(state):
    xt = get_xt()
    target = xt.card(
        xt.text("目标", fontsize=15, fontweight="semi_bold"),
        xt.row(
            xt.text("教师机 IP", fontsize=12, w=90),
            xt.textbox("127.0.0.1", text=state.host, grow=1,
                       on_change=lambda text: ("advanced", "host", text)),
            gap=8, items="center", fill=True,
        ),
        xt.row(
            xt.text("端口", fontsize=12, w=90),
            xt.textbox("9003", text=state.port, w=90,
                       on_change=lambda text: ("advanced", "port", text)),
            xt.text("默认 9003，可改", fontsize=11),
            gap=8, items="center",
        ),
        xt.row(
            xt.text("发送自", fontsize=12, w=90),
            xt.textbox("留空 = 本机地址", text=state.src_ip, w=180,
                       on_change=lambda text: ("advanced", "src_ip", text)),
            xt.button("挑空闲 IP", on_invoke=("advanced", "pick_source")),
            gap=8, items="center", wrap="wrap",
        ),
        xt.checkbox("临时 IP：开始前加、结束后删（需管理员）", checked=state.auto_ip,
                    on_change=lambda v: ("advanced", "auto_ip", v)),
        gap=8, items="stretch",
    )
    params = [xt.text("参数", fontsize=15, fontweight="semi_bold")]
    params += [_param_row(xt, state, key, label, hint)
               for key, label, _default, hint in PARAM_FIELDS]
    params.append(xt.checkbox("发送第二包（188 字节十六进制伪 JPEG 文本）",
                              checked=state.second,
                              on_change=lambda v: ("advanced", "second", v)))
    params_card = xt.card(*params, gap=8, items="stretch")
    actions = xt.card(
        xt.text("操作", fontsize=15, fontweight="semi_bold"),
        xt.row(
            xt.button("开始崩溃", style="accent", enabled=not state.running,
                      on_invoke=("advanced", "start")),
            xt.button("停止", enabled=state.running,
                      on_invoke=("advanced", "stop")),
            xt.button("退出教师端", on_invoke=("advanced", "exit_teacher")),
            xt.progressring(w=18, h=18) if state.running else None,
            gap=8, items="center", wrap="wrap",
        ),
        gap=8, items="stretch",
    )
    status_card = xt.card(
        xt.text("状态", fontsize=15, fontweight="semi_bold"),
        xt.text(state.round_text, fontsize=12),
        xt.text(state.recv_text, fontsize=12, textwrap=True),
        xt.text(state.verdict_text, fontsize=12, textwrap=True),
        xt.text(state.total_text, fontsize=12, textwrap=True),
        gap=6, items="stretch",
    )
    content = xt.column(
        xt.text("高级", fontsize=24, fontweight="semi_bold"),
        xt.text("9003 崩溃载荷与退出教师端。", fontsize=12),
        xt.row(xt.column(target, params_card, actions, gap=10, items="stretch", grow=1),
               xt.column(status_card, log_view(state.log, height=240, key="adv-log"),
                         gap=10, items="stretch", w=460),
               gap=12, items="stretch", fill=True),
        gap=12, items="stretch", grow=1, p=20,
    )
    if state.pending:
        content = xt.column(
            content,
            xt.dialog(
                "确认操作",
                xt.text(_confirm_text(state, state.pending), fontsize=13,
                        textwrap=True),
                open=True, primary="确定", close="取消", default_button="close",
                on_close=lambda r: ("advanced", "confirm", r),
            ),
            grow=1, items="stretch",
        )
    return xt.scroll(content, grow=1, fill=True, items="stretch",
                     vbar="auto", hbar="auto")


def shutdown():
    global _ENGINE
    if _ENGINE is not None:
        try:
            _ENGINE.stop()
        except Exception:          # noqa: BLE001
            pass
        _ENGINE = None


__all__ = ["AdvancedState", "init_state", "handle", "view", "shutdown"]
