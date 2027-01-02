# -*- coding: utf-8 -*-
"""VOI 还原（xenthon Fluent 版）：概览、还原模式、补丁与日志。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace

from oseasy_toolkit.domain import voi_os as VOI_OS
from oseasy_toolkit.features.voi import logs as VLOGS
from oseasy_toolkit.features.voi import patch as VPATCH
from oseasy_toolkit.features.voi import restore as VRESTORE
from oseasy_toolkit.features.voi import state as VSTATE
from oseasy_toolkit.platform.win import voi_ctl

from .. import bridge, xent
from ..xent import get as get_xt
from .common import append_log, log_view

_SNAP = {}
TABS = ("概览", "还原模式", "策略与补丁", "组件与日志")
MODE_VALUES = tuple(value for value, _key, _text in VOI_OS.MODES)
MODE_TEXTS = tuple(text for _value, _key, text in VOI_OS.MODES)


def _default_base():
    try:
        return str(voi_ctl.client_dir() or "")
    except Exception:          # noqa: BLE001
        return ""


@dataclass(frozen=True)
class VoiState:
    base: str = field(default_factory=_default_base)
    subtab: int = 0
    loaded: bool = False
    disks: tuple = ()
    selected: tuple = ()
    mode: int = 1
    date: str = "1"
    plan_text: tuple = ()
    can_write: bool = False
    backups: tuple = ()
    log_tail_name: str = ""
    log_tail: tuple = ()
    busy: bool = False
    status: str = "未读取"
    log: tuple = ()


def init_state():
    return VoiState()


def _refresh_async(rt, base):
    def work():
        try:
            snap = VSTATE.snapshot(base)
        except Exception as exc:          # noqa: BLE001
            xent.post(("voi", "refresh_error", str(exc)))
            return
        backups = []
        try:
            for one in VRESTORE.list_backups():
                backups.append((str(one.get("bin") or ""),
                                str(one.get("created") or ""),
                                int(one.get("size") or 0),
                                str(one.get("note") or "")))
        except Exception:          # noqa: BLE001
            backups = []
        global _SNAP
        _SNAP = snap or {}
        info = (snap or {}).get("info") or {}
        disks = tuple((int(disk.get("index") or 0),
                       str(disk.get("text") or ""),
                       int(disk.get("type") or 0),
                       int(disk.get("date") or 0))
                      for disk in (info.get("disks") or []))
        xent.post(("voi", "snap_done", str((snap or {}).get("base") or base),
                   disks, tuple(backups)))
    rt.spawn(work, "voi-snapshot")


def _date_value(state):
    try:
        return max(0, min(31, int(state.date)))
    except (TypeError, ValueError):
        return VRESTORE.default_date(state.mode)


def handle(state, msg, rt, auth=False):
    global _SNAP
    action = msg[1] if len(msg) > 1 else ""
    if action == "base":
        return replace(state, base=str(msg[2]))
    if action == "tab":
        return replace(state, subtab=int(msg[2]) % len(TABS))
    if action == "refresh":
        base = state.base.strip()
        _refresh_async(rt, base)
        return replace(state, busy=True, status="正在读取 VOI 状态…",
                       log=append_log(state.log, "读取 VOI 状态：%s" % (base or "自动检测")))
    if action == "snap_done":
        base, disks, backups = str(msg[2]), tuple(msg[3] or ()), tuple(msg[4] or ())
        selected = tuple(disk[0] for disk in disks)
        mode = disks[0][2] if disks else state.mode
        date = str(VRESTORE.default_date(mode))
        snap = _SNAP
        restore_info = snap.get("restore") or {}
        if restore_info.get("ok"):
            text = "已读取：%s" % VOI_OS.describe(snap.get("info") or {})
        else:
            text = "未读到 OS 信息：%s" % (restore_info.get("error") or "驱动未就绪")
        log = append_log(state.log, text)
        patch_info = snap.get("patch") or {}
        if patch_info:
            log = append_log(log, "补丁状态：%s" % _patch_text(patch_info))
        policy = (snap.get("policy") or {}).get("addr") or {}
        if policy.get("ok"):
            log = append_log(log, "策略服务端：%s:%s" % (policy.get("host"), policy.get("port")))
        return replace(state, base=base or state.base, loaded=True, disks=disks,
                       selected=selected, mode=mode, date=date, backups=backups,
                       plan_text=(), can_write=False, busy=False, status=text, log=log)
    if action == "refresh_error":
        return replace(state, busy=False, status="读取失败",
                       log=append_log(state.log, "读取 VOI 状态失败：%s" % msg[2]))
    if action == "toggle_disk":
        index, checked = int(msg[2]), bool(msg[3])
        selected = list(state.selected)
        if checked and index not in selected:
            selected.append(index)
        if not checked and index in selected:
            selected.remove(index)
        return replace(state, selected=tuple(selected), can_write=False,
                       plan_text=("已更改作用范围，请重新预览。",))
    if action == "mode":
        mode = int(msg[2])
        if mode not in MODE_VALUES:
            mode = 1
        return replace(state, mode=mode, date=str(VRESTORE.default_date(mode)),
                       can_write=False, plan_text=("已更改还原方式，请重新预览。",))
    if action == "date":
        return replace(state, date=str(msg[2]), can_write=False,
                       plan_text=("已更改日期，请重新预览。",))
    if action == "preview":
        if state.busy:
            return state
        base = state.base.strip()
        indexes = list(state.selected)
        mode = state.mode
        date = _date_value(state)

        def work():
            info = VRESTORE.read(base)
            if not info["ok"]:
                xent.post(("voi", "plan_done", False,
                           ("读不到 OS 信息：%s" % (info.get("error") or "驱动未就绪"),), 0))
                return
            out = VRESTORE.plan(info["raw"], indexes, mode, date)
            lines = []
            for line in out.get("problems") or []:
                lines.append("[问题] " + str(line))
            for off, old, new in (out.get("diff") or [])[:120]:
                lines.append("偏移 0x%04X：0x%02X → 0x%02X" % (off, old, new))
            if out.get("ok"):
                lines.append("将写入 %d 个字节（%d 处差异）。" % (out.get("diff_count", 0),
                                                               out.get("diff_count", 0)))
            xent.post(("voi", "plan_done", bool(out.get("ok")), tuple(lines),
                       int(out.get("diff_count") or 0)))

        rt.spawn(work, "voi-preview")
        return replace(state, busy=True, status="正在预览改动…", can_write=False,
                       log=append_log(state.log, "预览还原模式改动（模式 %d，日期 %d）" % (mode, date)))
    if action == "plan_done":
        ok, lines, count = bool(msg[2]), tuple(msg[3] or ()), int(msg[4])
        status = ("可以写入：%d 处差异" % count) if ok else "预览未通过"
        return replace(state, busy=False, plan_text=lines, can_write=ok,
                       status=status, log=append_log(state.log, status))
    if action == "write":
        if state.busy or not state.can_write:
            return replace(state, log=append_log(state.log, "请先预览通过后再写入"))
        base = state.base.strip()
        indexes = list(state.selected)
        mode = state.mode
        date = _date_value(state)

        def work():
            info = VRESTORE.read(base)
            if not info["ok"]:
                xent.post(("voi", "action_done",
                           "读不到 OS 信息：%s" % (info.get("error") or ""), base))
                return
            out = VRESTORE.apply(info["raw"], indexes, mode, date, base=base)
            for line in out.get("steps") or []:
                xent.post(("voi", "log", str(line)))
            if out.get("ok"):
                text = "写入完成并回读一致"
            else:
                text = "写入失败：%s" % (out.get("error") or "未知")
            xent.post(("voi", "log", text))
            xent.post(("voi", "action_done", text, base))

        rt.spawn(work, "voi-write")
        return replace(state, busy=True, status="正在写入驱动…", can_write=False,
                       log=append_log(state.log, "开始写入还原模式…"))
    if action == "rollback":
        if state.busy:
            return state
        path = str(msg[2])
        base = state.base.strip()

        def work():
            out = VRESTORE.rollback(path, base=base)
            text = ("已回滚到备份：%s" % os.path.basename(path)) if out.get("ok") \
                else ("回滚失败：%s" % (out.get("error") or "未知"))
            xent.post(("voi", "log", text))
            xent.post(("voi", "action_done", text, base))

        rt.spawn(work, "voi-rollback")
        return replace(state, busy=True, status="正在回滚…",
                       log=append_log(state.log, "回滚到备份：%s" % path))
    if action in ("patch_apply", "patch_revert"):
        if state.busy:
            return state
        base = state.base.strip()

        def work():
            path = VPATCH.default_path(base)
            try:
                if action == "patch_apply":
                    out = VPATCH.apply(path)
                    text = ("补丁完成" if out.get("ok") else
                            "补丁失败：%s" % (out.get("error") or "未知"))
                    if out.get("ok") and out.get("error"):
                        text = "补丁状态：%s" % out.get("error")
                else:
                    out = VPATCH.revert(path)
                    text = ("已还原补丁" if out.get("ok") else
                            "还原失败：%s" % (out.get("error") or "未知"))
            except Exception as exc:          # noqa: BLE001
                text = "操作失败：%s" % exc
            xent.post(("voi", "log", text))
            xent.post(("voi", "action_done", text, base))

        rt.spawn(work, "voi-patch")
        return replace(state, busy=True, status="正在处理策略补丁…",
                       log=append_log(state.log, "策略补丁：%s" % action))
    if action == "action_done":
        text, base = str(msg[2]), str(msg[3])
        _refresh_async(rt, base)
        return replace(state, busy=True, status=text,
                       log=append_log(state.log, text))
    if action == "tail":
        if state.busy:
            return state
        name = str(msg[2])
        base = state.base.strip()

        def work():
            text, err = VLOGS.tail(name, base=base, limit=200)
            xent.post(("voi", "tail_done", name, text, err))

        rt.spawn(work, "voi-tail")
        return replace(state, busy=True, status="正在读取日志 %s …" % name)
    if action == "tail_done":
        name, text, err = str(msg[2]), str(msg[3] or ""), str(msg[4] or "")
        lines = tuple(text.splitlines()) if text else ((err or "（空日志）",),)
        return replace(state, busy=False, log_tail_name=name, log_tail=lines,
                       status="已读取 %s（%d 行）" % (name, len(lines)))
    if action == "open_backups":
        folder = VRESTORE.backup_dir()
        try:
            os.makedirs(folder, exist_ok=True)
            bridge.open_path(folder)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "打开备份目录失败：%s" % exc))
        return state
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def _patch_text(info):
    if not info:
        return "未读取"
    if not info.get("exists"):
        return "DLL 不存在：%s" % (info.get("error") or info.get("path") or "")
    total = len(info.get("sites") or [])
    if info.get("ok"):
        return "已打补丁（%d/%d）" % (info.get("patched", 0), total)
    if info.get("intact") == total:
        return "未打补丁（%d/%d 原字节）" % (total, total)
    return "版本不匹配/未知（原字节 %d，已补 %d，未知 %d）" % (
        info.get("intact", 0), info.get("patched", 0), info.get("unknown", 0))


def _overview(xt):
    snap = _SNAP or {}
    info = snap.get("info") or {}
    restore_info = snap.get("restore") or {}
    if restore_info.get("ok"):
        summary = VOI_OS.describe(info)
    else:
        summary = "未读到 OS 信息：%s" % (restore_info.get("error") or "驱动/客户端未就绪")
    device = snap.get("device") or {}
    policy = (snap.get("policy") or {}).get("addr") or {}
    patch_info = snap.get("patch") or {}
    services = snap.get("services") or []
    logs = snap.get("logs") or []
    service_lines = []
    for row in services:
        name, exists, running, msg = (list(row) + ["", False, False, ""])[:4]
        service_lines.append("%s：%s%s" % (name,
            "运行中" if running else ("已安装未运行" if exists else "未安装"),
            ("（%s）" % msg) if msg else ""))
    log_lines = ["%s  (%d B)" % (name, size) for name, _path, size in logs[:12]]
    return xt.column(
        xt.card(
            xt.text("VOI 概览", fontsize=15, fontweight="semi_bold"),
            xt.text(summary, fontsize=13, textwrap=True),
            xt.text("权限：%s" % (snap.get("privilege") or "未知"), fontsize=12),
            xt.text("设备：%s %s" % ("OK" if device.get("ok") else "不可用",
                                    device.get("msg") or ""), fontsize=12, textwrap=True),
            gap=6, items="stretch",
        ),
        xt.card(
            xt.text("策略与组件", fontsize=15, fontweight="semi_bold"),
            xt.text("策略服务端：%s" % (("%s:%s" % (policy.get("host"), policy.get("port")))
                                      if policy.get("ok") else (policy.get("error") or "未知")),
                    fontsize=12, textwrap=True),
            xt.text("ImageManageHelper.dll：%s" % _patch_text(patch_info),
                    fontsize=12, textwrap=True),
            xt.text("服务：" + ("；".join(service_lines) or "无"), fontsize=12, textwrap=True),
            xt.text("日志：" + ("；".join(log_lines) or "无"), fontsize=11, textwrap=True),
            gap=6, items="stretch",
        ),
        gap=10, items="stretch",
    )


def _mode_tab(xt, state):
    mode_labels = list(MODE_TEXTS)
    mode_index = MODE_VALUES.index(state.mode) if state.mode in MODE_VALUES else 1
    disk_boxes = []
    for index, text, disk_type, date in state.disks:
        disk_boxes.append(xt.checkbox("盘%d · %s · 类型=%d 日期=%d" % (
            index, text, disk_type, date), checked=index in state.selected,
            on_change=lambda v, i=index: ("voi", "toggle_disk", i, v)))
    disk_body = xt.scroll(xt.column(*disk_boxes, gap=2, items="stretch"),
                          h=100, grow=1, fill=True, items="stretch", vbar="auto") \
        if disk_boxes else xt.text("没有读到磁盘记录", fontsize=12)
    plan_lines = list(state.plan_text) or ["（尚未预览改动）"]
    bak_rows = []
    for bin_path, created, size, note in state.backups[:20]:
        bak_rows.append(xt.row(
            xt.text("%s  %s  %d B" % (os.path.basename(bin_path), created, size),
                    fontsize=11, grow=1, textwrap=True),
            xt.button("回滚", on_invoke=("voi", "rollback", bin_path)),
            gap=8, items="center", fill=True,
        ))
    bak_body = xt.column(*bak_rows, gap=2, items="stretch") if bak_rows \
        else xt.text("（暂无备份）", fontsize=12)
    return xt.column(
        xt.card(
            xt.text("还原方式", fontsize=15, fontweight="semi_bold"),
            xt.row(
                xt.combo(items=mode_labels, sel=mode_index, w=240,
                         on_select=lambda i: ("voi", "mode", MODE_VALUES[i])),
                xt.text("日期", fontsize=12, w=40),
                xt.textbox("0-31", text=state.date, w=70,
                           on_change=lambda t: ("voi", "date", t)),
                xt.text("完全开放/每次 用 0；每周 1-7 / 每月 1-31", fontsize=11),
                gap=8, items="center", wrap="wrap",
            ),
            disk_body,
            xt.row(
                xt.button("预览改动", style="accent", enabled=not state.busy,
                          on_invoke=("voi", "preview")),
                xt.button("写入驱动", style="accent",
                          enabled=state.can_write and not state.busy,
                          on_invoke=("voi", "write")),
                xt.progressring(w=18, h=18) if state.busy else None,
                xt.button("打开备份目录", on_invoke=("voi", "open_backups")),
                gap=8, items="center", wrap="wrap",
            ),
            gap=6, items="stretch",
        ),
        xt.card(
            xt.text("预览结果", fontsize=15, fontweight="semi_bold"),
            xt.scroll(
                xt.column(*[xt.text(line, fontsize=11, selectable=True, textwrap=True)
                             for line in plan_lines], gap=2, items="stretch"),
                h=120, grow=1, fill=True, items="stretch", hbar="auto",
            ),
            gap=6, items="stretch",
        ),
        xt.card(
            xt.text("备份与回滚", fontsize=15, fontweight="semi_bold"),
            xt.scroll(bak_body, h=120, grow=1, fill=True, items="stretch", vbar="auto"),
            gap=6, items="stretch",
        ),
        gap=10, items="stretch",
    )


def view(state):
    xt = get_xt()
    snap = _SNAP or {}
    tabs = [xt.button(name, style="accent" if i == state.subtab else "subtle",
                      on_invoke=("voi", "tab", i))
            for i, name in enumerate(TABS)]
    if state.busy:
        tabs.append(xt.progressring(w=18, h=18))
    if state.subtab == 0:
        body = _overview(xt)
    elif state.subtab == 1:
        body = _mode_tab(xt, state)
    elif state.subtab == 2:
        patch_info = snap.get("patch") or {}
        body = xt.card(
            xt.text("ImageManageHelper.dll 策略补丁", fontsize=15, fontweight="semi_bold"),
            xt.text("路径：%s" % (patch_info.get("path") or "（未定位）"), fontsize=12,
                    selectable=True, textwrap=True),
            xt.text("状态：%s" % _patch_text(patch_info), fontsize=12, textwrap=True),
            xt.text("让本机还原类型不被服务端策略覆盖；只对样本同版本 DLL 生效。",
                    fontsize=11, textwrap=True),
            xt.row(
                xt.button("应用补丁", style="accent", enabled=not state.busy,
                          on_invoke=("voi", "patch_apply")),
                xt.button("还原补丁", enabled=not state.busy,
                          on_invoke=("voi", "patch_revert")),
                xt.progressring(w=18, h=18) if state.busy else None,
                gap=8, items="center",
            ),
            gap=8, items="stretch",
        )
    else:
        logs = snap.get("logs") or []
        log_buttons = []
        for name, _path, size in logs[:20]:
            log_buttons.append(xt.button("%s (%d B)" % (name, size),
                                         on_invoke=("voi", "tail", name)))
        tail_lines = list(state.log_tail) or ["（选择日志文件查看尾部）"]
        services = snap.get("services") or []
        svc_text = "；".join(str(row[0]) + ("：运行中" if row[2] else "：未运行")
                             for row in services) or "无"
        body = xt.card(
            xt.text("组件与日志", fontsize=15, fontweight="semi_bold"),
            xt.text("服务：" + svc_text, fontsize=12, textwrap=True),
            xt.row(*log_buttons, gap=6, items="center", wrap="wrap") if log_buttons
            else xt.text("没有日志文件", fontsize=12),
            xt.text("日志尾部：%s" % (state.log_tail_name or "—"), fontsize=12),
            xt.scroll(
                xt.column(*[xt.text(line, fontsize=11, fontfamily="Consolas",
                                   selectable=True, textwrap=True)
                             for line in tail_lines], gap=1, items="stretch"),
                h=170, grow=1, fill=True, items="stretch", hbar="auto",
            ),
            gap=6, items="stretch",
        )
    return xt.column(
        xt.text("VOI 还原", fontsize=24, fontweight="semi_bold"),
        xt.text("VOI 客户端还原方式、策略补丁与日志（xenthon Fluent 版）。", fontsize=12),
        xt.card(
            xt.row(
                xt.text("客户端目录", fontsize=12, w=84),
                xt.textbox("VOI 客户端目录", text=state.base, grow=1,
                           on_change=lambda t: ("voi", "base", t)),
                xt.button("刷新", style="accent", enabled=not state.busy,
                          on_invoke=("voi", "refresh")),
                gap=8, items="center", fill=True,
            ),
            xt.row(*tabs, gap=6, items="center", wrap="wrap"),
            xt.text(state.status, fontsize=12, textwrap=True),
            gap=8, items="stretch",
        ),
        xt.scroll(body, h=360, grow=1, fill=True, items="stretch", vbar="auto"),
        log_view(state.log, height=140, key="voi-log"),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    pass


__all__ = ["VoiState", "init_state", "handle", "view", "shutdown"]
