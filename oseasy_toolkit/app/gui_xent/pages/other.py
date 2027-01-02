# -*- coding: utf-8 -*-
"""其他（xenthon Fluent 版）：屏幕广播收流与本机 IP 配置。"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from oseasy_toolkit.domain import netplan
from oseasy_toolkit.features.screencast import live as CAST
from oseasy_toolkit.platform.win import netcfg

from .. import bridge, xent
from ..xent import get as get_xt
from .common import append_log, log_view

TABS = ("屏幕广播", "本机 IP")
_CAST = None
_NETPLAN = {}
_NET_CMDS = ()


@dataclass(frozen=True)
class OtherState:
    subtab: int = 0
    teacher_ip: str = ""
    group: str = ""
    udp_port: str = str(CAST.DEFAULT_UDP_PORT)
    http_port: str = str(CAST.DEFAULT_HTTP_PORT)
    local_ip: str = ""
    join_group: bool = True
    cast_kind: int = 0
    casting: bool = False
    cast_url: str = ""
    cast_status: str = "未开始"
    cast_stats: tuple = ()
    adapters: tuple = ()
    adapter_index: int = 0
    seat: str = "1"
    base: str = "192.168.1"
    ip: str = ""
    mask: str = ""
    gateway: str = ""
    dns: str = ""
    use_dhcp: bool = False
    plan_text: tuple = ()
    cmd_text: tuple = ()
    net_status: str = "未读取"
    busy: bool = False
    log: tuple = ()


def init_state():
    return OtherState()


def _adapter_name(state):
    if not state.adapters:
        return ""
    index = state.adapter_index % len(state.adapters)
    return state.adapters[index][0]


def _load_adapter_config(rt, name):
    def work():
        try:
            conf = netcfg.show_config(name)
        except Exception as exc:          # noqa: BLE001
            xent.post(("other", "log", "读取网卡配置失败：%s" % exc))
            return
        xent.post(("other", "adapter_config", str(conf.get("ip") or ""),
                   str(conf.get("mask") or ""), str(conf.get("gateway") or ""),
                   ", ".join(conf.get("dns") or [])))
    rt.spawn(work, "other-adapter-config")


def _cast_tick(rt):
    def work():
        while True:
            if _CAST is None:
                break
            xent.post(("other", "cast_tick",))
            import time
            time.sleep(1.0)
            if _CAST is None:
                break
    rt.spawn(work, "other-cast-tick")


def handle(state, msg, rt, auth=False):
    global _CAST, _NETPLAN, _NET_CMDS
    action = msg[1] if len(msg) > 1 else ""
    if action in ("teacher_ip", "group", "udp_port", "http_port", "local_ip",
                  "seat", "base", "ip", "mask", "gateway", "dns"):
        return replace(state, **{action: str(msg[2])})
    if action == "subtab":
        return replace(state, subtab=int(msg[2]) % len(TABS))
    if action == "join_group":
        return replace(state, join_group=bool(msg[2]))
    if action == "cast_kind":
        return replace(state, cast_kind=int(msg[2]) % 2)
    if action == "cast_start":
        if state.casting:
            return replace(state, log=append_log(state.log, "广播接收已在运行"))
        teacher = state.teacher_ip.strip()
        if not teacher:
            return replace(state, log=append_log(state.log, "请填写教师机 IP"))
        try:
            udp_port = int(state.udp_port or CAST.DEFAULT_UDP_PORT)
            http_port = int(state.http_port or CAST.DEFAULT_HTTP_PORT)
        except ValueError as exc:
            return replace(state, log=append_log(state.log, "端口无效：%s" % exc))
        on_event = lambda kind, data: xent.post(("other", "cast_event", str(kind), str(data)))
        try:
            if state.cast_kind == 0:
                cast = CAST.LiveCast(teacher, group=state.group.strip() or None,
                                     udp_port=udp_port, http_port=http_port,
                                     local=state.local_ip.strip(),
                                     join_group=bool(state.join_group),
                                     on_event=on_event)
            else:
                cast = CAST.DirectCast(teacher, group=state.group.strip() or None,
                                       udp_port=udp_port, local=state.local_ip.strip(),
                                       join_group=bool(state.join_group),
                                       on_event=on_event)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "广播参数错误：%s" % exc))
        _CAST = cast
        state = replace(state, casting=True, cast_status="正在启动广播接收…",
                        cast_url="", cast_stats=(),
                        log=append_log(state.log, "启动广播：教师机 %s%s" % (
                            teacher, "，直连模式" if state.cast_kind else "，TS+HTTP 模式")))

        def work():
            try:
                url = cast.start() or ""
            except Exception as exc:          # noqa: BLE001
                xent.post(("other", "cast_error", str(exc)))
            else:
                xent.post(("other", "cast_started", str(url or "")))

        rt.spawn(work, "other-cast-start")
        _cast_tick(rt)
        return state
    if action == "cast_stop":
        cast = _CAST
        if cast is None:
            return replace(state, casting=False, cast_status="未开始",
                           log=append_log(state.log, "当前没有广播接收"))

        def work():
            try:
                cast.stop()
            except Exception as exc:          # noqa: BLE001
                xent.post(("other", "log", "停止广播失败：%s" % exc))
            xent.post(("other", "cast_stopped",))

        rt.spawn(work, "other-cast-stop")
        return replace(state, cast_status="正在停止…",
                       log=append_log(state.log, "正在停止广播接收…"))
    if action == "cast_copy":
        if not state.cast_url:
            return replace(state, log=append_log(state.log, "当前没有可复制的地址"))
        try:
            ok = bridge.set_clipboard_text(state.cast_url)
        except Exception as exc:          # noqa: BLE001
            ok = False
            return replace(state, log=append_log(state.log, "复制失败：%s" % exc))
        return replace(state, log=append_log(state.log,
                       ("已复制：%s" % state.cast_url) if ok else "当前平台不支持写剪贴板"))
    if action == "cast_started":
        url = str(msg[2] or "")
        text = "广播接收已启动" + (("，URL：" + url) if url else "（直连模式）")
        return replace(state, casting=True, cast_url=url, cast_status="收流中",
                       log=append_log(state.log, text))
    if action == "cast_error":
        _CAST = None
        return replace(state, casting=False, cast_status="启动失败",
                       log=append_log(state.log, "启动广播失败：%s" % msg[2]))
    if action == "cast_stopped":
        _CAST = None
        return replace(state, casting=False, cast_status="已停止", cast_stats=(),
                       log=append_log(state.log, "广播接收已停止"))
    if action == "cast_event":
        return replace(state, log=append_log(state.log, "[%s] %s" % (msg[2], msg[3])))
    if action == "cast_tick":
        cast = _CAST
        if cast is None:
            return state
        try:
            stats = cast.stats()
            running = bool(cast.running)
        except Exception:          # noqa: BLE001
            return state
        data = (int(stats.get("packets") or 0), int(stats.get("frames") or 0),
                int(stats.get("keyframes") or 0), int(stats.get("lost") or 0),
                int(stats.get("clients") or 0), str(stats.get("url") or ""))
        if not running and state.casting:
            _CAST = None
            return replace(state, casting=False, cast_status="已停止",
                           cast_stats=data, log=append_log(state.log, "广播接收线程已结束"))
        return replace(state, cast_stats=data,
                       cast_status=("收流中" if running else "已停止"))
    if action == "adapters_refresh":
        if not netcfg.IS_WINDOWS:
            return replace(state, log=append_log(
                state.log, "非 Windows：只能生成配置预览，不能枚举/应用网卡"))
        if state.busy:
            return state

        def work():
            try:
                rows = netcfg.list_adapters()
            except Exception as exc:          # noqa: BLE001
                xent.post(("other", "net_error", str(exc)))
                return
            data = tuple((str(row.get("name") or ""), bool(row.get("connected")))
                         for row in rows)
            xent.post(("other", "adapters", data))

        rt.spawn(work, "other-adapters")
        return replace(state, busy=True, net_status="正在读取网卡…")
    if action == "adapters":
        rows = tuple(msg[2] or ())
        index = 0
        for i, row in enumerate(rows):
            if row[1]:
                index = i
                break
        name = rows[index][0] if rows else ""
        if name:
            _load_adapter_config(rt, name)
        return replace(state, adapters=rows, adapter_index=index, busy=False,
                       net_status=("已找到 %d 块网卡" % len(rows)) if rows else "没有网卡",
                       log=append_log(state.log, "网卡列表：%d 块" % len(rows)))
    if action == "adapter":
        index = int(msg[2]) % max(1, len(state.adapters))
        name = state.adapters[index][0] if state.adapters else ""
        if name:
            _load_adapter_config(rt, name)
        return replace(state, adapter_index=index)
    if action == "adapter_config":
        ip, mask, gateway, dns = str(msg[2] or ""), str(msg[3] or ""), str(msg[4] or ""), str(msg[5] or "")
        return replace(state,
                       ip=ip or state.ip, mask=mask or state.mask,
                       gateway=gateway or state.gateway, dns=dns or state.dns)
    if action == "use_dhcp":
        return replace(state, use_dhcp=bool(msg[2]), plan_text=(), cmd_text=())
    if action == "from_seat":
        try:
            ip = netplan.ip_for_seat(state.seat, state.base)
            gateway = netplan.suggest_gateway(ip)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "座位号推导失败：%s" % exc))
        return replace(state, ip=ip, gateway=gateway, mask="255.255.255.0",
                       log=append_log(state.log, "座位号 %s → %s（网关建议 %s）" % (
                           state.seat, ip, gateway)))
    if action == "net_plan":
        if state.busy:
            return state
        name = _adapter_name(state)
        if state.use_dhcp:
            if not name:
                return replace(state, log=append_log(state.log, "恢复 DHCP 需要先选择网卡（仅 Windows）"))
            try:
                cmds = netcfg.dhcp_commands(name)
            except Exception as exc:          # noqa: BLE001
                return replace(state, log=append_log(state.log, "生成命令失败：%s" % exc))
            _NETPLAN = {}
            _NET_CMDS = tuple(cmds)
            lines = ("恢复自动获取（DHCP）", "网卡：%s" % name)
            return replace(state, plan_text=lines,
                           cmd_text=tuple(netcfg.format_commands(cmds)),
                           net_status="DHCP 命令已生成")
        try:
            p = netplan.plan(state.ip, state.mask or None,
                             state.gateway or None, state.dns or None)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "配置校验失败：%s" % exc))
        lines = list(netplan.describe(p).splitlines())
        cmds = []
        if p.get("ready"):
            if name:
                try:
                    cmds = netcfg.static_commands(name, p["ip"], p["mask"],
                                                  p.get("gateway") or None,
                                                  p.get("dns") or [])
                except Exception as exc:          # noqa: BLE001
                    lines.append("错误: 生成命令失败：%s" % exc)
            else:
                lines.append("说明: 未选择网卡，仅生成配置预览（应用需要 Windows 网卡）")
        _NETPLAN = p
        _NET_CMDS = tuple(cmds)
        return replace(state, plan_text=tuple(lines),
                       cmd_text=tuple(netcfg.format_commands(cmds)),
                       net_status=("配置可用" if p.get("ready") else "配置有问题"),
                       log=append_log(state.log, "本机 IP 配置预览：%s" %
                                      ("可用" if p.get("ready") else "不可用")))
    if action == "net_apply":
        if state.busy:
            return state
        if not _NET_CMDS:
            return replace(state, log=append_log(state.log, "请先生成可用命令（并选择网卡）"))

        def work():
            try:
                results = netcfg.apply_commands(list(_NET_CMDS))
            except Exception as exc:          # noqa: BLE001
                xent.post(("other", "net_error", str(exc)))
                return
            lines = []
            for row in results:
                code = row.get("code")
                lines.append("[%s] %s" % ("OK" if code == 0 else "失败(%s)" % code,
                                          row.get("cmd") or ""))
            xent.post(("other", "net_done", tuple(lines)))

        rt.spawn(work, "other-net-apply")
        return replace(state, busy=True, net_status="正在应用 IP 配置…",
                       log=append_log(state.log, "开始应用本机 IP 配置…"))
    if action == "net_done":
        lines = tuple(msg[2] or ())
        return replace(state, busy=False, net_status="应用完成",
                       log=append_log(state.log, "网卡配置命令执行完成"))
    if action == "net_error":
        return replace(state, busy=False, net_status="操作失败",
                       log=append_log(state.log, "网卡操作失败：%s" % msg[2]))
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def _cast_tab(xt, state):
    stats = state.cast_stats
    stat_text = ("包 %d / 帧 %d / 关键帧 %d / 丢 %d / 客户端 %d" % stats[:5]) if stats else "（暂无统计）"
    return xt.card(
        xt.text("广播接收", fontsize=15, fontweight="semi_bold"),
        xt.row(
            xt.text("教师机 IP", fontsize=12, w=80),
            xt.textbox("如 192.168.1.1", text=state.teacher_ip,
                       on_change=lambda t: ("other", "teacher_ip", t)),
            xt.text("组播组（可空）", fontsize=12, w=110),
            xt.textbox("229.1.x.x", text=state.group,
                       on_change=lambda t: ("other", "group", t)),
            gap=8, items="center", wrap="wrap", fill=True,
        ),
        xt.row(
            xt.text("UDP 端口", fontsize=12, w=80),
            xt.textbox("7778", w=80, text=state.udp_port,
                       on_change=lambda t: ("other", "udp_port", t)),
            xt.text("HTTP 端口", fontsize=12, w=76),
            xt.textbox("17778", w=80, text=state.http_port,
                       on_change=lambda t: ("other", "http_port", t)),
            xt.text("本机地址", fontsize=12, w=70),
            xt.textbox("0.0.0.0", w=120, text=state.local_ip,
                       on_change=lambda t: ("other", "local_ip", t)),
            gap=8, items="center", wrap="wrap", fill=True,
        ),
        xt.row(
            xt.combo(items=["TS + HTTP（LiveCast）", "直连帧（DirectCast）"],
                     sel=state.cast_kind, w=190,
                     on_select=lambda i: ("other", "cast_kind", i)),
            xt.checkbox("加入组播", checked=state.join_group,
                        on_change=lambda v: ("other", "join_group", v)),
            gap=10, items="center", wrap="wrap",
        ),
        xt.row(
            xt.button("开始接收", style="accent", enabled=not state.casting,
                      on_invoke=("other", "cast_start")),
            xt.button("停止", enabled=state.casting,
                      on_invoke=("other", "cast_stop")),
            xt.button("复制 URL", enabled=bool(state.cast_url),
                      on_invoke=("other", "cast_copy")),
            xt.text(state.cast_status, fontsize=12),
            gap=8, items="center", wrap="wrap",
        ),
        xt.text(state.cast_url or "（LiveCast 启动后显示 http://127.0.0.1:.../live.ts）",
                fontsize=12, selectable=True, textwrap=True),
        xt.text(stat_text, fontsize=12),
        gap=8, items="stretch",
    )


def _net_tab(xt, state):
    adapter_labels = [("%s%s" % (name, "（已连接）" if connected else ""))
                      for name, connected in state.adapters] or ["（Windows 上刷新网卡）"]
    plan_lines = list(state.plan_text) or ["（尚未生成配置预览）"]
    cmd_lines = list(state.cmd_text) or ["（选择网卡并生成可用配置后显示命令）"]
    return xt.column(
        xt.card(
            xt.text("本机 IP 配置", fontsize=15, fontweight="semi_bold"),
            xt.row(
                xt.text("网卡", fontsize=12, w=64),
                xt.combo(items=adapter_labels, sel=state.adapter_index, w=300,
                         on_select=lambda i: ("other", "adapter", i)),
                xt.button("刷新网卡", enabled=not state.busy,
                          on_invoke=("other", "adapters_refresh")),
                gap=8, items="center", wrap="wrap", fill=True,
            ),
            xt.row(
                xt.text("座位号", fontsize=12, w=64),
                xt.textbox("1", w=60, text=state.seat,
                           on_change=lambda t: ("other", "seat", t)),
                xt.text("网段前缀", fontsize=12, w=70),
                xt.textbox("192.168.1", w=140, text=state.base,
                           on_change=lambda t: ("other", "base", t)),
                xt.button("按座位号生成 IP", on_invoke=("other", "from_seat")),
                gap=8, items="center", wrap="wrap", fill=True,
            ),
            xt.row(
                xt.text("IP 地址", fontsize=12, w=64),
                xt.textbox("如 192.168.1.1", text=state.ip, w=150,
                           on_change=lambda t: ("other", "ip", t)),
                xt.text("掩码", fontsize=12, w=44),
                xt.textbox("255.255.255.0", text=state.mask, w=120,
                           on_change=lambda t: ("other", "mask", t)),
                gap=8, items="center", wrap="wrap", fill=True,
            ),
            xt.row(
                xt.text("默认网关", fontsize=12, w=64),
                xt.textbox("如 192.168.1.254", text=state.gateway, w=150,
                           on_change=lambda t: ("other", "gateway", t)),
                xt.text("DNS", fontsize=12, w=44),
                xt.textbox("逗号分隔", text=state.dns, w=200,
                           on_change=lambda t: ("other", "dns", t)),
                gap=8, items="center", wrap="wrap", fill=True,
            ),
            xt.row(
                xt.checkbox("恢复自动获取（DHCP）", checked=state.use_dhcp,
                            on_change=lambda v: ("other", "use_dhcp", v)),
                xt.button("生成配置", style="accent", enabled=not state.busy,
                          on_invoke=("other", "net_plan")),
                xt.button("应用配置", style="accent",
                          enabled=not state.busy and not state.use_dhcp,
                          on_invoke=("other", "net_apply")),
                xt.progressring(w=18, h=18) if state.busy else None,
                xt.text(state.net_status, fontsize=12),
                gap=8, items="center", wrap="wrap",
            ),
            gap=8, items="stretch",
        ),
        xt.card(
            xt.text("配置说明", fontsize=15, fontweight="semi_bold"),
            xt.scroll(
                xt.column(*[xt.text(line, fontsize=11, selectable=True, textwrap=True)
                             for line in plan_lines], gap=2, items="stretch"),
                h=120, grow=1, fill=True, items="stretch", hbar="auto",
            ),
            gap=6, items="stretch",
        ),
        xt.card(
            xt.text("命令预览", fontsize=15, fontweight="semi_bold"),
            xt.scroll(
                xt.column(*[xt.text(line, fontsize=11, fontfamily="Consolas",
                                   selectable=True, textwrap=True)
                             for line in cmd_lines], gap=1, items="stretch"),
                h=110, grow=1, fill=True, items="stretch", hbar="auto",
            ),
            gap=6, items="stretch",
        ),
        gap=10, items="stretch",
    )


def view(state):
    xt = get_xt()
    tabs = [xt.button(name, style="accent" if i == state.subtab else "subtle",
                      on_invoke=("other", "subtab", i))
            for i, name in enumerate(TABS)]
    body = _cast_tab(xt, state) if state.subtab == 0 else _net_tab(xt, state)
    return xt.column(
        xt.text("其他", fontsize=24, fontweight="semi_bold"),
        xt.text("屏幕广播接收与本机 IP 配置（xenthon Fluent 版）。", fontsize=12),
        xt.card(xt.row(*tabs, gap=6, items="center", wrap="wrap"),
                gap=6, items="stretch"),
        xt.scroll(body, h=340, grow=1, fill=True, items="stretch", vbar="auto"),
        log_view(state.log, height=150, key="other-log"),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    global _CAST
    cast = _CAST
    _CAST = None
    if cast is not None:
        try:
            cast.stop()
        except Exception:          # noqa: BLE001
            pass


__all__ = ["OtherState", "init_state", "handle", "view", "shutdown"]
