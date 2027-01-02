# -*- coding: utf-8 -*-
"""首页：本机 / OsEasy / 运行状态 / 教师机 / 工具箱状态总览（xenthon Fluent 版）。"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field, replace

from oseasy_toolkit.features.discovery import arp as ARP
from oseasy_toolkit.features.home import status

from .. import xent
from ..bridge import open_path, set_clipboard_text
from . import common as C
from .common import append_log, card, kv_row, log_view

CARD_FIELDS = {
    "device": (("host", "计算机名"), ("user", "当前用户"),
               ("system", "系统"), ("arch", "架构"),
               ("cpu", "处理器"), ("mem", "内存"),
               ("ip", "本机地址"), ("mac", "网卡 MAC"),
               ("priv", "权限")),
    "oseasy": (("dir", "安装目录"), ("version", "OsEasy 版本"),
               ("mode", "本机角色"), ("voi", "VOI 还原模式"),
               ("channel", "当前频道"), ("core", "core.conf"),
               ("missing", "缺失文件"), ("disk", "安装盘")),
    "runtime": (("service", "MMPC 服务"), ("running", "在跑的进程"),
                ("stopped", "没在跑的进程"), ("broadcast", "屏幕广播"),
                ("note", "说明")),
    "teacher": (("channel", "本机频道"), ("count", "教师机数量"),
                ("ips", "教师机地址"), ("channels", "听到的频道"),
                ("scan", "上次扫描")),
    "toolkit": (("version", "工具箱版本"), ("python", "Python"),
                ("bits", "位数"), ("startup", "本次启动耗时"),
                ("tabs", "页签数量")),
}

CARD_TITLES = {
    "device": "本机",
    "oseasy": "OsEasy 安装与版本",
    "runtime": "OsEasy 运行状态",
    "teacher": "教师机（7777 广播）",
    "toolkit": "工具箱",
}

HINTS = (
    "角色与频道：TeaSide.ini 的 Flag（1=教师端 / 0=学生端）与 skin/core.conf 的 /channel/N/。",
    "角色只在 MMPC 服务启动时读一次 —— 改了 TeaSide.ini 不重启服务不生效。",
    "教师机：7777 的 teacherip 广播，频道不匹配的会被过滤。",
    "教师机列表启动时自动扫描一次；需要重扫请点「刷新教师机」。",
    "VOI 还原模式来自 VOI 内核驱动的 OS 记录；要看明细或修改，去「VOI 还原」页。",
    "服务/进程两项只在 Windows 上有效，其它平台会写明原因。",
)


@dataclass(frozen=True)
class HomeState:
    values: dict = field(default_factory=dict)
    loading: bool = False
    time_text: str = "尚未读取"
    state_text: str = ""
    log: tuple = ()


def init_state():
    return HomeState()


def _startup_text():
    try:
        from oseasy_toolkit.app.startup import get as _startup
        return "%.1f ms（到窗口可操作）" % _startup().elapsed_ms()
    except Exception:          # noqa: BLE001 - 启动日志模块不可用不影响首页
        return "-"


def _tab_count():
    try:
        from oseasy_toolkit.app.gui.constants import TAB_ATTRS
        return str(len(TAB_ATTRS))
    except Exception:          # noqa: BLE001
        return "-"


def _rows(state):
    """返回 [(卡片标题, [(标签, 值)])]；view 与「复制报告」共用同一份。"""
    vals = state.values or {}
    pending = "读取中…" if state.loading else "—"

    def one(key):
        value = vals.get(key)
        return value if isinstance(value, dict) else {}

    dev = one("device")
    ins = one("install")
    ver = one("version")
    mode = one("mode")
    voi = one("voi")
    channel = one("channel")
    disk = one("disk")
    services = one("services")
    processes = one("processes")
    bcast = one("broadcast")
    tea = one("teachers")
    toolkit = one("toolkit")

    if ins:
        if ins.get("exists"):
            install_text = (ins.get("dir") or "") + (
                "（%s）" % ins.get("source") if ins.get("source") else "")
        else:
            install_text = ins.get("dir") or "未知"
        missing = ins.get("missing") or []
        missing_text = "，".join(missing) if missing else "无"
        core_text = ins.get("core_conf") or "未找到"
    else:
        install_text = core_text = missing_text = pending

    if channel:
        channel_text = channel.get("text") or "-"
    else:
        channel_text = pending

    if mode:
        mode_text = "%s（Flag=%s）" % (mode.get("role"), mode.get("flag"))
    else:
        mode_text = pending

    if ver:
        version_text = ver.get("text") if ver.get("found") else "读不到 version 文件"
    else:
        version_text = pending

    if voi:
        voi_text = voi.get("text") or "-"
        if voi.get("ok") and voi.get("mode"):
            voi_text = "%s · %s" % (voi_text, voi.get("mode"))
    else:
        voi_text = pending

    if disk:
        disk_text = "剩余 %s / 共 %s" % (disk.get("free"), disk.get("total"))
    else:
        disk_text = pending

    if dev:
        cpu_text = "%s（%s 核）" % (dev.get("cpu") or pending,
                                     dev.get("cores") or "?")
    else:
        cpu_text = pending
    device_rows = [
        ("计算机名", dev.get("host") or pending),
        ("当前用户", dev.get("user") or pending),
        ("系统", dev.get("system") or pending),
        ("架构", dev.get("arch") or pending),
        ("处理器", cpu_text),
        ("内存", dev.get("mem") or pending),
        ("本机地址", dev.get("ip") or pending),
        ("网卡 MAC", dev.get("mac") or pending),
        ("权限", dev.get("priv") or pending),
    ]
    oseasy_rows = [
        ("安装目录", install_text),
        ("OsEasy 版本", version_text),
        ("本机角色", mode_text),
        ("VOI 还原模式", voi_text),
        ("当前频道", channel_text),
        ("core.conf", core_text),
        ("缺失文件", missing_text),
        ("安装盘", disk_text),
    ]

    if services:
        items = services.get("items") or []
        service_text = "；".join("%s %s" % (item.get("name"), item.get("state"))
                                 for item in items)
        service_text = service_text or services.get("text") or "（未取得）"
    else:
        service_text = pending
    if processes:
        running = "，".join(processes.get("running") or []) or "无"
        stopped = "，".join(processes.get("missing") or []) or "全部在跑"
        proc_note = processes.get("text") or ""
    else:
        running = stopped = proc_note = pending
    bcast_text = bcast.get("text") or pending if bcast else pending
    runtime_rows = [
        ("MMPC 服务", service_text),
        ("在跑的进程", running),
        ("没在跑的进程", stopped),
        ("屏幕广播", bcast_text),
        ("说明", proc_note or pending),
    ]

    if tea:
        count_text = "%d 台" % (tea.get("count") or 0)
        ips_text = "，".join(tea.get("ips") or []) or "-"
        channels = tea.get("channels") or []
        masks = tea.get("masks") or []
        if channels:
            chans_text = "，".join(str(one) for one in channels)
            if masks:
                chans_text += "（掩码 %s）" % "，".join(str(one) for one in masks)
        else:
            chans_text = "-"
        scan_text = tea.get("text") or "-"
    else:
        count_text = ips_text = chans_text = scan_text = pending
    teacher_rows = [
        ("本机频道", channel_text),
        ("教师机数量", count_text),
        ("教师机地址", ips_text),
        ("听到的频道", chans_text),
        ("上次扫描", scan_text),
    ]

    if toolkit:
        toolkit_rows = [
            ("工具箱版本", toolkit.get("version") or "-"),
            ("Python", toolkit.get("python") or "-"),
            ("位数", "%s 位" % (toolkit.get("bits") or "?")),
            ("本次启动耗时", _startup_text()),
            ("页签数量", _tab_count()),
        ]
    else:
        toolkit_rows = [(label, pending) for label, _field in CARD_FIELDS["toolkit"]]

    return [
        (CARD_TITLES["device"], device_rows),
        (CARD_TITLES["oseasy"], oseasy_rows),
        (CARD_TITLES["runtime"], runtime_rows),
        (CARD_TITLES["teacher"], teacher_rows),
        (CARD_TITLES["toolkit"], toolkit_rows),
    ]


def _card_for(title, rows):
    return card(title, [kv_row(label, value) for label, value in rows], width=470)


def _hint_card():
    xt = get_xt_local()
    return card("提示", [xt.text("· " + line, fontsize=12, textwrap=True)
                         for line in HINTS], width=470)


def get_xt_local():
    from ..xent import get as get_xt
    return get_xt()


def view(state):
    xt = get_xt_local()
    blocks = [_card_for(title, rows) for title, rows in _rows(state)]
    blocks.append(_hint_card())
    pairs = []
    for index in range(0, len(blocks), 2):
        if index + 1 < len(blocks):
            pairs.append(xt.row(blocks[index], blocks[index + 1], gap=12,
                                items="stretch", wrap="wrap", fill=True))
        else:
            pairs.append(xt.row(blocks[index], gap=12, items="stretch", fill=True))

    buttons = xt.row(
        xt.button("刷新", style="accent", on_invoke=("home", "refresh", False, False)),
        xt.button("刷新教师机", on_invoke=("home", "refresh", True, False)),
        xt.button("打开安装目录", on_invoke=("home", "open_dir",)),
        xt.button("复制报告", on_invoke=("home", "copy",)),
        xt.progressring(w=18, h=18) if state.loading else None,
        gap=8, items="center", wrap="wrap",
    )
    header = xt.row(
        xt.column(
            xt.text("本机与 OsEasy 状态总览", fontsize=24, fontweight="semi_bold"),
            xt.text("状态：%s · %s" % (state.state_text or "就绪", state.time_text),
                    fontsize=12),
            gap=2, items="start",
        ),
        buttons,
        gap=12, items="end", justify="space_between", fill=True, wrap="wrap",
    )
    content = xt.column(
        header,
        *pairs,
        log_view(state.log, height=150, key="home-log"),
        gap=12, items="stretch", p=20,
    )
    return xt.scroll(content, grow=1, fill=True, items="stretch",
                     vbar="auto", hbar="auto")


def _trigger_refresh(state, rt, teacher_scan=False, force=False):
    if state.loading:
        return replace(state, log=append_log(state.log, "正在读取中，请稍候…"))
    if force:
        status.cache_clear()
    state_text = "扫描教师机…" if teacher_scan else "读取中…"
    note = "开始扫描教师机（最多 3 秒）…" if teacher_scan else "开始读取状态…"
    state = replace(state, loading=True, state_text=state_text,
                    log=append_log(state.log, note))

    def work():
        def report(key, value, ms):
            xent.post(("home", "report", key, value, ms))
        try:
            status.collect(report, install_dir=None, teacher_scan=teacher_scan,
                           teacher_timeout=3.0, ifaces=ARP.ifaces)
        except Exception as exc:          # noqa: BLE001 - 界面线程不能崩
            xent.post(("home", "error", str(exc)))
        else:
            xent.post(("home", "done",))

    rt.spawn(work, "home-refresh")
    return state


def boot(state, rt):
    return _trigger_refresh(state, rt, teacher_scan=True, force=False)


def handle(state, msg, rt):
    action = msg[1] if len(msg) > 1 else ""
    if action == "refresh":
        teacher_scan = bool(msg[2]) if len(msg) > 2 else False
        force = bool(msg[3]) if len(msg) > 3 else False
        return _trigger_refresh(state, rt, teacher_scan=teacher_scan, force=force)
    if action == "report":
        key, value = msg[2], msg[3]
        values = dict(state.values)
        values[key] = value
        return replace(state, values=values)
    if action == "done":
        return replace(
            state, loading=False, state_text="完成",
            time_text="上次刷新 %s" % time.strftime("%H:%M:%S"),
            log=append_log(state.log, "状态读取完成"),
        )
    if action == "error":
        return replace(state, loading=False, state_text="读取失败",
                       log=append_log(state.log, "读取状态失败：%s" % msg[2]))
    if action == "open_dir":
        install = state.values.get("install") or {}
        path = install.get("dir") or ""
        if not path:
            return replace(state, log=append_log(state.log, "还不知道安装目录：先点「刷新」"))
        try:
            open_path(path)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "打开失败：%s" % exc))
        return replace(state, log=append_log(state.log, "已打开 %s" % path))
    if action == "copy":
        lines = []
        for title, rows in _rows(state):
            for label, value in rows:
                lines.append("%s / %s: %s" % (title, label, value))
        text = "\n".join(lines)
        if not set_clipboard_text(text):
            return replace(state, log=append_log(state.log, "复制失败：剪贴板不可用"))
        return replace(state, log=append_log(
            state.log, "已复制 %d 行状态" % (text.count("\n") + 1)))
    return state


__all__ = ["HomeState", "init_state", "boot", "handle", "view", "CARD_FIELDS", "CARD_TITLES"]
