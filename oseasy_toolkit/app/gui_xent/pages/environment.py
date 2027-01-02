# -*- coding: utf-8 -*-
"""环境页（xenthon Fluent 版）：设备列表 + OsEasy 配置子页。"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from oseasy_toolkit.features.environment import actions as ACT
from oseasy_toolkit.features.environment import devices as ENV

from .. import xent
from ..xent import get as get_xt
from . import common as C
from . import osconfig as OSCONFIG
from .common import append_log, card, kv_row, log_view


@dataclass(frozen=True)
class EnvState:
    subnets: tuple = ()
    selected_subnets: tuple = ()
    groups: tuple = ()
    scanning: bool = False
    status: str = ""
    selected_ip: str = ""
    subtab: int = 0
    pending: str = ""
    busy: bool = False
    log: tuple = ()


def init_state():
    try:
        subnets = tuple(ENV.detect_subnets())
    except Exception:          # noqa: BLE001 - 网卡枚举失败时仍可手动填网段
        subnets = ()
    return EnvState(subnets=subnets, selected_subnets=subnets)


def _merge_group(groups, cidr, devices, teacher_text, error):
    rows = list(groups)
    item = (cidr, tuple(devices or ()), teacher_text or "", error or "")
    for index, old in enumerate(rows):
        if old[0] == cidr:
            rows[index] = item
            return tuple(rows)
    rows.append(item)
    return tuple(rows)


def _find_selected(state):
    ip = state.selected_ip
    if not ip:
        return None, None
    for cidr, devices, _text, _error in state.groups:
        for rec in devices:
            if rec.get("ip") == ip:
                return rec, cidr
    return None, None


def _is_teacher(ip):
    return bool(ENV.teacher_for_ip(ip, ENV.cached_teachers()))


def _confirm_text(state, key):
    rec, _cidr = _find_selected(state)
    ip = state.selected_ip
    teacher = _is_teacher(ip) if ip else False
    if teacher and key == "crash-teacher":
        return "将向教师机 %s 发送 9003 崩溃载荷，确定崩溃连接？" % ip
    if teacher and key == "exit-teacher":
        return ("将通过 MMPC 9030 以 SYSTEM 执行 taskkill /F /IM Teacher.exe，"
                "关闭教师机 %s。确定执行？" % ip)
    preset = ACT.quick_preset(key) if key else None
    if preset and preset.get("confirm"):
        return preset["confirm"]
    if preset:
        return "确定执行快捷操作「%s」？" % (preset.get("name") or key)
    return "确定执行「%s」？" % key


def _launch_action(state, rt, key, auth):
    if not key:
        return state
    if not auth:
        return replace(state, log=append_log(state.log, "高危操作需勾选「已获授权」"))
    rec, _cidr = _find_selected(state)
    if rec is None:
        return replace(state, log=append_log(state.log, "请先选择设备"))
    ip = str(rec.get("ip") or "")
    if not ip:
        return replace(state, log=append_log(state.log, "选中的设备没有 IP"))
    teacher = _is_teacher(ip)
    mmpc = rec.get("mmpc")
    if teacher and key == "exit-teacher" and not mmpc:
        return replace(state, log=append_log(state.log, "MMPC 服务未启动，无法关闭教师端"))
    if not teacher and not mmpc:
        return replace(state, log=append_log(state.log, "9030 不可达，无法执行快捷操作"))
    if state.busy:
        return replace(state, log=append_log(state.log, "上一操作仍在执行，请稍候"))
    state = replace(state, busy=True,
                    log=append_log(state.log, "执行快捷操作：%s → %s" % (key, ip)))

    if teacher and key == "crash-teacher":
        def work():
            def on_event(kind, data):
                xent.post(("env", "log", "[%s] %s" % (kind, data)))
            try:
                result = ACT.run_crash_teacher(ip, on_event=on_event)
                xent.post(("env", "log", "崩溃连接结束：%r" % (result,)))
            except Exception as exc:          # noqa: BLE001
                xent.post(("env", "log", "崩溃连接失败：%s" % exc))
            xent.post(("env", "action_done",))
        rt.spawn(work, "env-crash-teacher")
        return state
    if teacher and key == "exit-teacher":
        def work():
            try:
                result, blocker = ACT.close_teacher(ip)
                xent.post(("env", "log", "关闭教师端结果：%r / %r" % (result, blocker)))
            except Exception as exc:          # noqa: BLE001
                xent.post(("env", "log", "关闭教师端失败：%s" % exc))
            xent.post(("env", "action_done",))
        rt.spawn(work, "env-exit-teacher")
        return state

    def work():
        def on_step(index, step, result):
            xent.post(("env", "log", "步骤 %d %s：%r" % (
                index + 1, step.get("type") or "?", result)))
        try:
            ACT.run_quick(ip, key, on_step=on_step)
        except Exception as exc:          # noqa: BLE001
            xent.post(("env", "log", "快捷操作失败：%s" % exc))
        xent.post(("env", "action_done",))

    rt.spawn(work, "env-quick")
    return state


def handle(state, msg, rt, auth=False):
    action = msg[1] if len(msg) > 1 else ""
    if action == "toggle_subnet":
        cidr, value = msg[2], bool(msg[3])
        selected = list(state.selected_subnets)
        if value and cidr not in selected:
            selected.append(cidr)
        if not value and cidr in selected:
            selected.remove(cidr)
        return replace(state, selected_subnets=tuple(selected))
    if action == "refresh_subnets":
        try:
            subnets = tuple(ENV.detect_subnets())
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "刷新网段失败：%s" % exc))
        return replace(state, subnets=subnets, selected_subnets=subnets,
                       log=append_log(state.log, "已刷新网段：%d 个" % len(subnets)))
    if action == "scan":
        if state.scanning:
            return state
        targets = list(state.selected_subnets)
        if not targets:
            return replace(state, log=append_log(state.log, "未勾选任何网段"))
        stop = rt.new_scan_stop()
        state = replace(state, scanning=True, status="扫描中…", groups=(),
                        selected_ip="",
                        log=append_log(state.log, "开始扫描：%d 个网段" % len(targets)))

        def on_group(group):
            cidr = group.get("cidr") or ""
            devices = group.get("devices") or []
            error = group.get("error") or ""
            try:
                cache = ENV.cached_teachers()
                sorted_devices = ENV.sort_devices(cidr, devices, cache)
                text = ENV.describe_teachers(cidr, cache)
            except Exception:          # noqa: BLE001
                sorted_devices, text = list(devices), ""
            xent.post(("env", "group", cidr, sorted_devices, text, error))

        def work():
            try:
                ENV.scan_groups(targets, stop_event=stop, on_group=on_group)
            except Exception as exc:          # noqa: BLE001
                xent.post(("env", "log", "扫描失败：%s" % exc))
            xent.post(("env", "scan_done", bool(stop.is_set())))

        rt.spawn(work, "env-scan")
        return state
    if action == "stop":
        rt.stop_scan()
        return replace(state, status="正在停止扫描…",
                       log=append_log(state.log, "已请求停止扫描"))
    if action == "group":
        cidr, devices, text, error = msg[2], msg[3], msg[4], msg[5]
        return replace(state, groups=_merge_group(state.groups, cidr, devices,
                                                 text, error))
    if action == "scan_done":
        stopped = bool(msg[2]) if len(msg) > 2 else False
        total = sum(len(group[1]) for group in state.groups)
        status = "%s，共 %d 台" % ("已停止扫描" if stopped else "扫描完成", total)
        return replace(state, scanning=False, status=status,
                       log=append_log(state.log, status))
    if action == "select":
        return replace(state, selected_ip=str(msg[2]))
    if action == "quick":
        key = str(msg[2])
        rec, _cidr = _find_selected(state)
        if rec is None:
            return replace(state, log=append_log(state.log, "请先选择设备"))
        if not auth:
            return replace(state, log=append_log(state.log, "高危操作需勾选「已获授权」"))
        return replace(state, pending=key)
    if action == "confirm":
        result = int(msg[2])
        key = state.pending
        state = replace(state, pending="")
        if result != 1:
            return replace(state, log=append_log(state.log, "已取消"))
        return _launch_action(state, rt, key, auth)
    if action == "action_done":
        return replace(state, busy=False)
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    if action == "subtab":
        return replace(state, subtab=int(msg[2]))
    return state


def _subnet_card(state):
    xt = get_xt()
    boxes = [xt.checkbox(cidr, checked=cidr in state.selected_subnets,
                         on_change=lambda v, cidr=cidr:
                         ("env", "toggle_subnet", cidr, v))
             for cidr in state.subnets] or [xt.text("未识别到可扫描的 IPv4 网段")]
    buttons = xt.row(
        xt.button("刷新网段", on_invoke=("env", "refresh_subnets")),
        xt.button("开始扫描", style="accent", enabled=not state.scanning,
                  on_invoke=("env", "scan")),
        xt.button("停止扫描", enabled=state.scanning, on_invoke=("env", "stop")),
        xt.progressring(w=18, h=18) if state.scanning else None,
        xt.text(state.status or "就绪", fontsize=12),
        gap=8, items="center", wrap="wrap",
    )
    return xt.card(
        xt.text("扫描范围", fontsize=15, fontweight="semi_bold"),
        xt.row(*boxes, gap=10, items="center", wrap="wrap"),
        buttons,
        w=C.CARD_WIDTH, gap=8, items="stretch",
    )


def _detail_card(state, auth, cache):
    xt = get_xt()
    rec, cidr = _find_selected(state)
    if rec is None:
        return card("设备详情", [xt.text("在左侧设备列表中选择一台设备查看详情与快捷操作。",
                                         fontsize=12, textwrap=True)],
                    width=C.CARD_WIDTH)
    ip = str(rec.get("ip") or "-")
    teacher = bool(ENV.teacher_for_ip(ip, cache))
    role = "教师机" if teacher else "终端设备"
    mmpc = rec.get("mmpc")
    reachable = mmpc is not None
    rows = [
        ("IP", ip),
        ("MAC", rec.get("mac") or "-"),
        ("所属网段", cidr or "-"),
        ("角色", role),
        ("9030 端口", "可达" if reachable else "不可达"),
        ("MMPC 服务", "运行中" if reachable else "未启动"),
    ]
    children = [xt.column(*[kv_row(label, value) for label, value in rows],
                          gap=4, items="stretch"),
                xt.checkbox("已获授权（全局）", checked=auth,
                            on_change=lambda v: ("auth", v))]
    actions = ACT.teacher_actions() if teacher else ACT.quick_actions()
    buttons = []
    for key, label in actions:
        enabled = not state.busy
        if teacher:
            if key == "exit-teacher":
                enabled = enabled and reachable
        else:
            enabled = enabled and reachable
        buttons.append(xt.button(label, enabled=enabled,
                                 on_invoke=("env", "quick", key)))
    children.append(xt.row(*buttons, gap=6, items="center", wrap="wrap"))
    if teacher:
        note = "教师机快捷操作：崩溃连接走 9003；关闭教师端需 MMPC 运行，未启动时置灰。"
    elif not reachable:
        note = "9030 不可达：MMPC 未启动，快捷操作已置灰。"
    else:
        note = "快捷操作均为 9030 报文；高危操作需勾选「已获授权」并确认。"
    children.append(xt.text(note, fontsize=11, textwrap=True))
    return card("设备详情", children, width=C.CARD_WIDTH)


def _devices_view(state, auth):
    xt = get_xt()
    try:
        cache = ENV.cached_teachers()
    except Exception:          # noqa: BLE001
        cache = None
    group_blocks = []
    for cidr, devices, _old_text, error in state.groups:
        try:
            teacher_text = ENV.describe_teachers(cidr, cache)
        except Exception:          # noqa: BLE001
            teacher_text = _old_text
        lines = [xt.text(cidr, fontsize=14, fontweight="semi_bold"),
                 xt.text(teacher_text, fontsize=11, textwrap=True)]
        if error:
            lines.append(xt.text("扫描失败：%s" % error, fontsize=11, textwrap=True))
        if not devices and not error:
            lines.append(xt.text("未发现在线设备", fontsize=11))
        for rec in devices:
            ip = str(rec.get("ip") or "?")
            mac = str(rec.get("mac") or "-")
            is_teacher = bool(ENV.teacher_for_ip(ip, cache))
            role = "教师机" if is_teacher else (rec.get("label") or "设备")
            text = "%s    %s    %s" % (ip, mac, role)
            lines.append(xt.button(text,
                                   style="accent" if ip == state.selected_ip else "subtle",
                                   on_invoke=("env", "select", ip)))
        group_blocks.append(xt.card(*lines, w=C.CARD_WIDTH, gap=6, items="stretch"))
    if not group_blocks:
        group_blocks = [xt.card(xt.text(
            "尚未扫描：勾选网段后点击「开始扫描」。", fontsize=12, textwrap=True),
            w=C.CARD_WIDTH)]
    left = xt.column(
        _subnet_card(state),
        xt.scroll(xt.column(*group_blocks, gap=8, items="stretch"),
                  grow=1, fill=True, items="stretch", vbar="auto", hbar="auto"),
        gap=8, items="stretch", w=C.CARD_WIDTH,
    )
    right = xt.column(
        _detail_card(state, auth, cache),
        log_view(state.log, height=170, key="env-log"),
        gap=8, items="stretch", w=C.CARD_WIDTH,
    )
    return xt.row(left, right, gap=12, items="start", wrap="wrap", fill=True)


def view(state, os_state, auth=False):
    xt = get_xt()
    header = xt.column(
        xt.text("环境", fontsize=24, fontweight="semi_bold"),
        xt.text("局域网网段与设备的扫描，以及 OsEasy 配置。", fontsize=12),
        gap=2, items="start",
    )
    tab_row = xt.row(
        xt.button("设备列表",
                  style="accent" if state.subtab == 0 else "subtle",
                  on_invoke=("env", "subtab", 0)),
        xt.button("OsEasy 配置",
                  style="accent" if state.subtab == 1 else "subtle",
                  on_invoke=("env", "subtab", 1)),
        gap=6, items="center",
    )
    if state.subtab == 1:
        content = OSCONFIG.view(os_state, auth)
    else:
        content = _devices_view(state, auth)
    body = [header, tab_row, content]
    scrolled = xt.scroll(xt.column(*body, gap=8, items="stretch", p=16),
                         grow=1, fill=True, items="stretch",
                         vbar="auto", hbar="auto")
    if state.pending:
        return xt.column(
            scrolled,
            xt.dialog(
                "确认操作",
                xt.text(_confirm_text(state, state.pending), fontsize=13, textwrap=True),
                open=True, primary="确定", close="取消", default_button="close",
                on_close=lambda r: ("env", "confirm", r),
            ),
            gap=8, items="stretch", grow=1,
        )
    return scrolled


__all__ = ["EnvState", "init_state", "handle", "view"]
