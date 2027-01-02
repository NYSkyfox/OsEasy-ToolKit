# -*- coding: utf-8 -*-
"""解锁页（xenthon Fluent 版）：动作勾选、体检、批量执行与循环。"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from oseasy_toolkit.domain import unlock_plan
from oseasy_toolkit.features.unlock import (DEFAULT_INTERVAL_MS, LoopRunner,
                                            actions, validate_interval)

from .. import xent
from ..xent import get as get_xt
from . import common as C
from .common import append_log, log_view

_LOOP = None


@dataclass(frozen=True)
class UnlockState:
    selected: tuple = ()
    available: dict = field(default_factory=dict)
    interval: str = str(DEFAULT_INTERVAL_MS)
    busy: bool = False
    running: bool = False
    status: str = ""
    loop_text: str = ""
    log: tuple = ()


def init_state():
    return UnlockState(selected=tuple(unlock_plan.default_keys()))


def _keys(keys):
    return tuple(key for key in unlock_plan.ACTION_KEYS if key in set(keys))


def _survey(state, rt):
    if state.busy:
        return replace(state, log=append_log(state.log, "上一批还在执行，请稍候"))
    state = replace(state, busy=True, status="正在检测设备与服务…")

    def work():
        try:
            rows = actions.survey()
        except Exception as exc:          # noqa: BLE001
            xent.post(("unlock", "survey_error", str(exc)))
            return
        xent.post(("unlock", "survey_done", rows))

    rt.spawn(work, "unlock-survey")
    return state


def _run_keys(state, rt, keys):
    keys = list(keys)
    if state.busy:
        return replace(state, log=append_log(state.log, "上一批还在执行，请等它结束"))
    if not keys:
        return replace(state, log=append_log(state.log, "没有勾选可用的动作"))
    state = replace(state, busy=True,
                    log=append_log(state.log, "开始执行 %d 个动作：%s" % (
                        len(keys), ", ".join(keys))))

    def work():
        for key in keys:
            try:
                result = actions.run_one(key)
                text = "%s %s：%s" % ("OK" if result.ok else "FAIL", result.title,
                                       result.detail or "无输出")
            except Exception as exc:          # noqa: BLE001
                text = "FAIL %s：%s" % (key, exc)
            xent.post(("unlock", "log", text))
        xent.post(("unlock", "run_done",))

    rt.spawn(work, "unlock-run")
    return state


def _start_loop(state, rt):
    global _LOOP
    if state.running:
        return state
    keys = list(state.selected)
    if not keys:
        return replace(state, log=append_log(state.log, "循环要先勾选可用动作"))
    try:
        interval = validate_interval(state.interval)
    except ValueError as exc:
        return replace(state, log=append_log(state.log, str(exc)))
    loop = LoopRunner(keys, interval_ms=interval,
                      on_event=lambda kind, data:
                      xent.post(("unlock", "event", kind, data)))
    _LOOP = loop
    state = replace(
        state, running=True,
        loop_text="循环：运行中（每 %d 毫秒一轮）" % interval,
        log=append_log(state.log, "循环开始，动作：%s" % ", ".join(keys)),
    )

    def work():
        try:
            stats = loop.run()
        except Exception as exc:          # noqa: BLE001
            xent.post(("unlock", "loop_error", str(exc)))
            return
        xent.post(("unlock", "loop_done", stats))

    rt.spawn(work, "unlock-loop")
    return state


def handle(state, msg, rt, auth=False):
    action = msg[1] if len(msg) > 1 else ""
    if action == "toggle":
        key, value = str(msg[2]), bool(msg[3])
        selected = list(state.selected)
        if value and key not in selected:
            selected.append(key)
        if not value and key in selected:
            selected.remove(key)
        return replace(state, selected=_keys(selected))
    if action == "interval":
        return replace(state, interval=str(msg[2]))
    if action == "refresh":
        return _survey(state, rt)
    if action == "run_selected":
        keys = [key for key in state.selected
                if state.available.get(key, True)]
        return _run_keys(state, rt, keys)
    if action == "run_all":
        keys = [key for key in unlock_plan.ACTION_KEYS
                if state.available.get(key, True)]
        return _run_keys(state, rt, keys)
    if action == "start_loop":
        return _start_loop(state, rt)
    if action == "stop_loop":
        if _LOOP is not None and state.running:
            _LOOP.stop()
            return replace(state, log=append_log(state.log, "正在停止循环…"))
        return state
    if action == "survey_done":
        rows = msg[2] if isinstance(msg[2], (list, tuple)) else []
        available = dict(state.available)
        good = 0
        log = state.log
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) < 3:
                continue
            key, title, ok = row[0], row[1], bool(row[2])
            note = row[3] if len(row) > 3 else ""
            available[key] = ok
            if ok:
                good += 1
            else:
                log = append_log(log, "不可用：%s（%s）" % (title, note or "原因未知"))
        selected = tuple(key for key in state.selected if available.get(key, True))
        return replace(state, busy=False, available=available, selected=selected,
                       status="状态：%d/%d 个动作当前可用" % (good, len(rows)),
                       log=log)
    if action == "survey_error":
        return replace(state, busy=False, status="状态：检测失败",
                       log=append_log(state.log, "状态检测异常：%s" % msg[2]))
    if action == "run_done":
        state = replace(state, busy=False, log=append_log(state.log, "执行结束"))
        return _survey(state, rt)
    if action == "event":
        kind, data = msg[2], msg[3]
        if kind == "log":
            text = data[0] if isinstance(data, (list, tuple)) and data else str(data)
            return replace(state, log=append_log(state.log, text))
        if kind == "tick" and isinstance(data, dict):
            return replace(state, loop_text="循环：第 %s 轮，成功 %s，失败 %s" % (
                           data.get("rounds", 0), data.get("ok", 0),
                           data.get("failed", 0)))
        return state
    if action == "loop_done":
        stats = msg[2] if isinstance(msg[2], dict) else {}
        reason = {"giving-up": "连续失败已放弃", "empty": "没有勾选"}.get(
            stats.get("reason"), "已停止")
        return replace(state, running=False,
                       loop_text="循环：%s · 共 %s 轮" % (reason, stats.get("rounds", 0)),
                       log=append_log(state.log, "循环结束（%s），耗时 %.1f 秒" % (
                           reason, stats.get("seconds", 0.0))))
    if action == "loop_error":
        return replace(state, running=False, loop_text="循环：内部错误",
                       log=append_log(state.log, "循环异常：%s" % msg[2]))
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def view(state):
    xt = get_xt()
    top = xt.row(
        xt.button("刷新状态", on_invoke=("unlock", "refresh")),
        xt.button("执行选中", style="accent", on_invoke=("unlock", "run_selected")),
        xt.button("一键解锁", on_invoke=("unlock", "run_all")),
        xt.text("循环周期(ms)", fontsize=12),
        xt.textbox("400", w=90, text=state.interval,
                   on_change=lambda t: ("unlock", "interval", t)),
        xt.button("开始循环", enabled=not state.running,
                  on_invoke=("unlock", "start_loop")),
        xt.button("停止循环", enabled=state.running,
                  on_invoke=("unlock", "stop_loop")),
        xt.progressring(w=18, h=18) if state.busy or state.running else None,
        gap=8, items="center", wrap="wrap", fill=True,
    )
    cards = []
    for title, group_actions in unlock_plan.by_group():
        rows = []
        for item in group_actions:
            avail = state.available.get(item.key)
            note = item.hint
            if avail is False:
                note += "（当前不可用）"
            rows.append(xt.column(
                xt.checkbox(item.title, checked=item.key in state.selected,
                            enabled=avail is not False,
                            on_change=lambda v, key=item.key:
                            ("unlock", "toggle", key, v)),
                xt.text(note, fontsize=11, textwrap=True),
                gap=2, items="start",
            ))
        cards.append(xt.card(
            xt.text(title, fontsize=15, fontweight="semi_bold"),
            xt.column(*rows, gap=8, items="stretch"),
            gap=8, items="stretch",
        ))
    left = xt.column(*cards, gap=10, items="stretch", grow=1)
    status = xt.column(
        xt.text(state.status or "点击「刷新状态」检测设备与服务", fontsize=12,
                textwrap=True),
        xt.text(state.loop_text, fontsize=12, textwrap=True),
        gap=4, items="stretch",
    )
    right = xt.column(
        status,
        log_view(state.log, height=300, key="unlock-log"),
        gap=8, items="stretch", w=440,
    )
    content = xt.column(
        xt.text("解锁", fontsize=24, fontweight="semi_bold"),
        xt.text("解除学生端的键盘锁、桌面锁定、网络/USB 管控与守护。", fontsize=12),
        top,
        xt.row(left, right, gap=12, items="stretch", grow=1, fill=True),
        gap=10, items="stretch", grow=1, p=20,
    )
    return xt.scroll(content, grow=1, fill=True, items="stretch",
                     vbar="auto", hbar="auto")


def shutdown():
    global _LOOP
    if _LOOP is not None:
        try:
            _LOOP.stop()
        except Exception:          # noqa: BLE001
            pass
        _LOOP = None


__all__ = ["UnlockState", "init_state", "handle", "view", "shutdown"]
