# -*- coding: utf-8 -*-
"""9030 / 8045 共用的 UDP 命令页（xenthon Fluent 版）。"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field, replace

from oseasy_toolkit.core import net as NET
from oseasy_toolkit.domain.commands import lisshelper8045 as LISS_CAT
from oseasy_toolkit.domain.commands import mmpc9030 as MMPC_CAT
from oseasy_toolkit.features.udp import lisshelper as LISS_API
from oseasy_toolkit.features.udp import mmpc9030 as MMPC_API

from .. import xent
from ..xent import get as get_xt
from . import common as C
from .common import append_log, card, log_view

MPPC_PRESETS = (
    ("probe", "安全探测"),
    ("exit-student", "学生端退出"),
    ("restore", "恢复守护"),
    ("verify-system", "SYSTEM 验证"),
    ("stop-net-control", "停止网络管控"),
)


class UdpConfig(object):
    def __init__(self, prefix, title, subtitle, port, catalog, api, kind_label,
                 timeout, presets=(), probe=None):
        self.prefix = prefix
        self.title = title
        self.subtitle = subtitle
        self.port = int(port)
        self.catalog = catalog
        self.api = api
        self.kind_label = str(kind_label)
        self.timeout = float(timeout)
        self.presets = tuple(presets)
        self.probe = probe


MMPC = UdpConfig("mmpc", "9030 命令",
                 "MMPC UDP 9030：按命令目录构造并发送报文，支持批量与预设组合。",
                 9030, MMPC_CAT, MMPC_API, "9030", 1.5, presets=MPPC_PRESETS)
LISS = UdpConfig("liss", "8045 命令",
                 "LissHelper UDP 8045：定长命令发送与本机探针。",
                 8045, LISS_CAT, LISS_API, "8045", 1.2, probe=LISS_API.probe)


@dataclass(frozen=True)
class UdpState:
    selected: int = 0
    target: str = "127.0.0.1"
    workers: str = "16"
    wait_reply: bool = True
    values: dict = field(default_factory=dict)
    busy: bool = False
    pending: str = ""
    log: tuple = ()


def _commands(cfg):
    return list(getattr(cfg.catalog, "COMMANDS", ()) or ())


def _defaults(cmd):
    values = {}
    for item in (cmd.get("fields") or []):
        if "default" in item:
            values[item["name"]] = item.get("default")
        elif item.get("type") == "bool":
            values[item["name"]] = False
        else:
            values[item["name"]] = ""
    return values


def init_state(cfg):
    commands = _commands(cfg)
    values = _defaults(commands[0]) if commands else {}
    return UdpState(values=values)


def _field(cfg, state, name):
    commands = _commands(cfg)
    if not 0 <= state.selected < len(commands):
        return None
    for item in (commands[state.selected].get("fields") or []):
        if item.get("name") == name:
            return item
    return None


def _current(cfg, state):
    commands = _commands(cfg)
    if 0 <= state.selected < len(commands):
        return commands[state.selected]
    return None


def _preview(cfg, state):
    cmd = _current(cfg, state)
    if cmd is None:
        return "", "未选择命令"
    try:
        obj = cfg.api.build_payload(cmd, state.values)
        text = cfg.api.serialize(obj)
        ok, size, msg = cfg.api.check_payload(obj)
        limit = getattr(cfg.api, "MAX_PAYLOAD", None)
        head = ("%d / %d 字节" % (size, limit)) if limit else ("%d 字节" % size)
        return text, "报文大小：%s %s" % (head, "" if ok else msg)
    except Exception as exc:              # noqa: BLE001 - 表单尚未填完
        return "", "参数错误：%s" % exc


def _send_once(cfg, host, obj, want):
    if hasattr(cfg.api, "send_one"):
        return cfg.api.send_one(host, cfg.port, obj, timeout=cfg.timeout,
                                want_reply=want, drain=False)
    return cfg.api.send_cmd(host, cfg.port, obj, cfg.timeout, want, drain=False)


def _reply_lines(host, label, res, want, timeout):
    if res.get("error"):
        return ["%s %s: %s" % (host, label, res.get("error"))]
    lines = ["→ %s %s (%d B)" % (host, label, int(res.get("bytes") or 0))]
    replies = res.get("replies") or []
    for reply in replies:
        lines.append("   ← %s %r" % (reply.get("from"), reply.get("text")))
    if want and not replies:
        lines.append("   ← %s 无回包（超时 %.1f 秒）" % (host, timeout))
    return lines


def _guard(state, cfg, auth):
    cmd = _current(cfg, state)
    if cmd is None:
        return "未选择命令"
    if cmd.get("risk") in ("高", "极高") and not auth:
        return "高危命令需勾选「已获授权」"
    return ""


def _targets(state):
    return NET.parse_targets(state.target)


def _work_send(state, cfg, rt):
    cmd = _current(cfg, state)
    try:
        obj = cfg.api.build_payload(cmd, state.values)
        ok, _size, msg = cfg.api.check_payload(obj)
    except Exception as exc:              # noqa: BLE001
        return replace(state, log=append_log(state.log, "参数错误：%s" % exc))
    if not ok:
        return replace(state, log=append_log(state.log, msg))
    targets = _targets(state)
    if not targets:
        return replace(state, log=append_log(state.log, "没有目标"))
    host = targets[0]
    want = bool(state.wait_reply) and bool(cmd.get("replies"))
    label = cmd.get("type") or "?"
    if state.busy:
        return replace(state, log=append_log(state.log, "上一操作仍在执行，请稍候"))
    state = replace(state, busy=True,
                    log=append_log(state.log, "发送 %s → %s …" % (label, host)))

    def work():
        try:
            res = _send_once(cfg, host, obj, want)
            lines = _reply_lines(host, label, res, want, cfg.timeout)
        except Exception as exc:          # noqa: BLE001
            lines = ["发送失败：%s" % exc]
        for line in lines:
            xent.post((cfg.prefix, "log", line))
        xent.post((cfg.prefix, "busy", False))

    rt.spawn(work, "%s-send" % cfg.prefix)
    return state


def _work_batch(state, cfg, rt):
    cmd = _current(cfg, state)
    try:
        obj = cfg.api.build_payload(cmd, state.values)
        ok, _size, msg = cfg.api.check_payload(obj)
    except Exception as exc:              # noqa: BLE001
        return replace(state, log=append_log(state.log, "参数错误：%s" % exc))
    if not ok:
        return replace(state, log=append_log(state.log, msg))
    targets = _targets(state)
    if not targets:
        return replace(state, log=append_log(state.log, "没有目标"))
    if state.busy:
        return replace(state, log=append_log(state.log, "上一操作仍在执行，请稍候"))
    try:
        workers = max(1, min(128, int(str(state.workers))))
    except (TypeError, ValueError):
        workers = 16
    want = bool(state.wait_reply) and bool(cmd.get("replies"))
    label = cmd.get("type") or "?"
    state = replace(state, busy=True, log=append_log(
        state.log, "批量发送 %s → %d 个目标，并发 %d" % (label, len(targets), workers)))

    def work():
        started = time.time()
        try:
            rows = cfg.api.send_many(targets=targets, obj=obj, port=cfg.port,
                                     timeout=cfg.timeout, want_reply=want,
                                     workers=workers, drain=False)
            ok_count = fail = replies = 0
            for host, res in rows:
                if res.get("error"):
                    fail += 1
                else:
                    ok_count += 1
                replies += len(res.get("replies") or [])
                for line in _reply_lines(host, label, res, want, cfg.timeout):
                    xent.post((cfg.prefix, "log", line))
            xent.post((cfg.prefix, "log",
                       "批量完成：%d 个目标，成功 %d，失败 %d，回包 %d，耗时 %.1f 秒" % (
                           len(rows), ok_count, fail, replies, time.time() - started)))
        except Exception as exc:          # noqa: BLE001
            xent.post((cfg.prefix, "log", "批量发送失败：%s" % exc))
        xent.post((cfg.prefix, "busy", False))

    rt.spawn(work, "%s-batch" % cfg.prefix)
    return state


def _run_preset(state, cfg, rt, key, auth):
    preset = None
    try:
        preset = cfg.catalog.preset(key)
    except Exception:          # noqa: BLE001
        preset = None
    if preset is None:
        return replace(state, log=append_log(state.log, "未知预设：%s" % key))
    if preset.get("risk") in ("高", "极高") and not auth:
        return replace(state, log=append_log(state.log, "高危预设需勾选「已获授权」"))
    targets = _targets(state)
    if not targets:
        return replace(state, log=append_log(state.log, "没有目标"))
    if state.busy:
        return replace(state, log=append_log(state.log, "上一操作仍在执行，请稍候"))
    host = targets[0]
    event = rt.new_udp_stop(cfg.prefix)
    state = replace(state, busy=True, log=append_log(
        state.log, "预设「%s」开始：%s" % (preset.get("name") or key, host)))

    def work():
        def on_step(index, step, res):
            for line in _reply_lines(host, step.get("type") or "?", res,
                                     bool(res.get("replies")), cfg.timeout):
                xent.post((cfg.prefix, "log", "步骤 %d %s" % (index + 1, line)))
        try:
            cfg.api.run_preset(preset, host, port=cfg.port, timeout=cfg.timeout,
                               stop_event=event, on_step=on_step)
            xent.post((cfg.prefix, "log", "预设结束：%s" % (preset.get("name") or key)))
        except Exception as exc:          # noqa: BLE001
            xent.post((cfg.prefix, "log", "预设失败：%s" % exc))
        xent.post((cfg.prefix, "busy", False))

    rt.spawn(work, "%s-preset" % cfg.prefix)
    return state


def _run_probe(state, cfg, rt):
    if cfg.probe is None:
        return state
    targets = _targets(state)
    if not targets:
        return replace(state, log=append_log(state.log, "没有目标"))
    if state.busy:
        return replace(state, log=append_log(state.log, "上一操作仍在执行，请稍候"))
    host = targets[0]
    state = replace(state, busy=True,
                    log=append_log(state.log, "本机探针 → %s" % host))

    def work():
        try:
            result = cfg.probe(out_dir=os.path.abspath("probe8045_output"),
                               host=host, on_log=None)
            if isinstance(result, dict):
                text = "探针完成：%s" % (result.get("status") or "未知")
                violations = result.get("violations")
                if violations is not None:
                    text += "，违规 %d 项" % violations
            else:
                text = "探针完成：%r" % (result,)
        except Exception as exc:          # noqa: BLE001
            text = "探针失败：%s" % exc
        xent.post((cfg.prefix, "log", text))
        xent.post((cfg.prefix, "busy", False))

    rt.spawn(work, "%s-probe" % cfg.prefix)
    return state


def handle(state, msg, rt, auth=False, cfg=MMPC):
    action = msg[1] if len(msg) > 1 else ""
    prefix = cfg.prefix
    if action == "select":
        commands = _commands(cfg)
        index = int(msg[2])
        if not 0 <= index < len(commands):
            return state
        return replace(state, selected=index, values=_defaults(commands[index]))
    if action == "target":
        return replace(state, target=str(msg[2]))
    if action == "workers":
        return replace(state, workers=str(msg[2]))
    if action == "reply":
        return replace(state, wait_reply=bool(msg[2]))
    if action == "field":
        name, value = msg[2], msg[3]
        values = dict(state.values)
        values[name] = value
        return replace(state, values=values)
    if action == "choice":
        name, index = msg[2], int(msg[3])
        item = _field(cfg, state, name)
        if item is None:
            return state
        choices = item.get("choices") or []
        if not 0 <= index < len(choices):
            return state
        values = dict(state.values)
        values[name] = str(choices[index])
        return replace(state, values=values)
    if action == "send":
        error = _guard(state, cfg, auth)
        if error:
            return replace(state, log=append_log(state.log, error))
        return _work_send(state, cfg, rt)
    if action == "send_batch":
        error = _guard(state, cfg, auth)
        if error:
            return replace(state, log=append_log(state.log, error))
        return _work_batch(state, cfg, rt)
    if action == "preset":
        key = str(msg[2])
        preset = None
        try:
            preset = cfg.catalog.preset(key)
        except Exception:          # noqa: BLE001
            preset = None
        if preset is not None and preset.get("confirm"):
            return replace(state, pending=key)
        return _run_preset(state, cfg, rt, key, auth)
    if action == "stop":
        rt.stop_udp(prefix)
        return replace(state, log=append_log(state.log, "已请求停止"))
    if action == "confirm":
        result = int(msg[2])
        key = state.pending
        state = replace(state, pending="")
        if result != 1:
            return replace(state, log=append_log(state.log, "已取消"))
        if not key:
            return state
        return _run_preset(state, cfg, rt, key, auth)
    if action == "probe":
        return _run_probe(state, cfg, rt)
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    if action == "busy":
        return replace(state, busy=bool(msg[2]))
    return state


def _cmd_row(cmd):
    xt = get_xt()
    return xt.column(
        xt.text(cmd.get("type") or "?", fontsize=12, fontweight="semi_bold"),
        xt.text(cmd.get("desc") or "", fontsize=11, textwrap=True),
        gap=2, items="start",
    )


def _field_row(cfg, state, item):
    xt = get_xt()
    name = item.get("name") or ""
    kind = item.get("type") or "str"
    label = item.get("hint") or name
    if item.get("required"):
        label += " *"
    value = state.values.get(name, "")
    if kind == "bool":
        control = xt.checkbox(label, checked=bool(value),
                              on_change=lambda v, n=name: (cfg.prefix, "field", n, v))
        return xt.row(control, gap=8, items="start", fill=True)
    if kind == "choice":
        choices = [str(one) for one in (item.get("choices") or [])]
        current = str(value)
        sel = choices.index(current) if current in choices else 0
        control = xt.combo(items=choices, sel=sel,
                           on_select=lambda i, n=name: (cfg.prefix, "choice", n, i))
    else:
        control = xt.textbox(text=str(value),
                             on_change=lambda t, n=name: (cfg.prefix, "field", n, t))
    return xt.row(
        xt.text(label, fontsize=12, w=190),
        control,
        gap=8, items="center", fill=True,
    )


def _left_view(cfg, state, auth):
    xt = get_xt()
    commands = _commands(cfg)
    auth_box = xt.checkbox("已获授权（全局）", checked=auth,
                           on_change=lambda v: ("auth", v))
    items = xt.items(len(commands), lambda i: _cmd_row(commands[i]))
    body = xt.column(
        xt.text("目标/批量", fontsize=12),
        xt.textbox("IP、列表或范围；端口固定 %d" % cfg.port,
                  text=state.target,
                  on_change=lambda t: (cfg.prefix, "target", t)),
        xt.row(
            xt.text("批量并发", fontsize=12),
            xt.textbox("16", w=80, text=state.workers,
                       on_change=lambda t: (cfg.prefix, "workers", t)),
            gap=8, items="center",
        ),
        auth_box,
        xt.text("命令列表", fontsize=12),
        xt.listbox(h=300, grow=1, sel=state.selected, itemh=52,
                   virtual=items,
                   on_select=lambda i: (cfg.prefix, "select", i)),
        gap=8, items="stretch", w=380,
    )
    return body


def _middle_view(cfg, state, auth):
    xt = get_xt()
    cmd = _current(cfg, state)
    if cmd is None:
        return xt.text("未选择命令")
    children = []
    if cmd.get("warn"):
        children.append(xt.infobar("注意", message=cmd.get("warn"), severity="warning",
                                   open=True, closable=False))
    children.append(xt.text("命令：%s" % (cmd.get("type") or "?"), fontsize=16,
                            fontweight="semi_bold"))
    children.append(xt.text(cmd.get("desc") or "", fontsize=12, textwrap=True))
    risk = cmd.get("risk") or "低"
    children.append(xt.text("风险：%s" % risk, fontsize=12))
    fields = cmd.get("fields") or []
    if fields:
        children.append(xt.column(*[_field_row(cfg, state, item) for item in fields],
                                  gap=6, items="stretch"))
    else:
        children.append(xt.text("该命令无参数，直接发送。", fontsize=12))
    if cmd.get("trigger"):
        children.append(xt.text("触发：%s" % cmd.get("trigger"), fontsize=11,
                                textwrap=True))
    if cmd.get("senders"):
        children.append(xt.text("发送方：%s" % " / ".join(cmd.get("senders") or []),
                                fontsize=11, textwrap=True))
    preview_text, preview_status = _preview(cfg, state)
    children.append(xt.text("报文正文", fontsize=12))
    children.append(xt.textbox(text=preview_text, multiline=True, readonly=True,
                               h=100, w=360))
    children.append(xt.text(preview_status, fontsize=11, textwrap=True))
    children.append(xt.row(
        xt.button("发送", style="accent", on_invoke=(cfg.prefix, "send")),
        xt.button("发送到批量", on_invoke=(cfg.prefix, "send_batch")),
        xt.checkbox("等待回包", checked=state.wait_reply,
                    on_change=lambda v: (cfg.prefix, "reply", v)),
        xt.progressring(w=18, h=18) if state.busy else None,
        gap=8, items="center", wrap="wrap",
    ))
    if cfg.probe is not None:
        children.append(xt.button("一键探测回包", on_invoke=(cfg.prefix, "probe")))
    return xt.scroll(
        xt.column(*children, gap=8, items="stretch", p=4),
        grow=1, fill=True, items="stretch", vbar="auto", hbar="auto",
    )


def _preset_card(cfg, state):
    if not cfg.presets:
        return None
    xt = get_xt()
    buttons = [xt.button(label, on_invoke=(cfg.prefix, "preset", key))
               for key, label in cfg.presets]
    buttons.append(xt.button("停止预设", on_invoke=(cfg.prefix, "stop")))
    return card("预设组合", [xt.row(*buttons, gap=6, items="center", wrap="wrap")],
                width=360)


def view(cfg, state, auth=False):
    xt = get_xt()
    left = _left_view(cfg, state, auth)
    middle = _middle_view(cfg, state, auth)
    columns = []
    for item in (left, middle):
        if item is not None:
            columns.append(xt.column(item, gap=8, items="stretch", w=C.CARD_WIDTH))
    columns.append(xt.column(
        _preset_card(cfg, state),
        log_view(state.log, height=280, key=cfg.prefix + "-log"),
        gap=8, items="stretch", w=C.CARD_WIDTH,
    ))
    header = xt.column(
        xt.text(cfg.title, fontsize=24, fontweight="semi_bold"),
        xt.text(cfg.subtitle, fontsize=12, textwrap=True),
        gap=2, items="start",
    )
    blocks = [header, xt.row(*columns, gap=12, items="start", wrap="wrap", fill=True)]
    content = xt.column(*blocks, gap=10, items="stretch", p=20)
    scrolled = xt.scroll(content, grow=1, fill=True, items="stretch",
                         vbar="auto", hbar="auto")
    if state.pending:
        preset = None
        try:
            preset = cfg.catalog.preset(state.pending)
        except Exception:          # noqa: BLE001
            preset = None
        text = (preset or {}).get("confirm") or "确定执行预设「%s」？" % state.pending
        return xt.column(
            scrolled,
            xt.dialog(
                "确认操作",
                xt.text(text, fontsize=13, textwrap=True),
                open=True, primary="执行", close="取消", default_button="close",
                on_close=lambda r: (cfg.prefix, "confirm", r),
            ),
            gap=8, items="stretch", grow=1,
        )
    return scrolled

__all__ = ["UdpConfig", "UdpState", "MMPC", "LISS", "init_state", "handle", "view"]
