# -*- coding: utf-8 -*-
"""补丁（xenthon Fluent 版）：文件方案、额外目标、MMPC 与内存补丁。"""
from __future__ import annotations

import os
from dataclasses import dataclass, replace

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.patch import engine, memory, tables, verify

from .. import bridge, xent
from ..xent import get as get_xt
from .common import append_log, log_view

_REPORT = {}
_REPORT_DIR = ""


@dataclass(frozen=True)
class PatchState:
    dirpath: str = ""
    loaded: bool = False
    summary: tuple = ()
    selected_solutions: tuple = ()
    selected_extra: tuple = ()
    mem_active: tuple = ()
    busy: bool = False
    status: str = "未体检"
    log: tuple = ()


def init_state():
    directory = ""
    try:
        directory = (OSPATHS.existing_install_dir() or
                     OSPATHS.default_install_dir() or "")
    except Exception:          # noqa: BLE001
        directory = ""
    return PatchState(dirpath=directory)


def _set_report(rep):
    global _REPORT, _REPORT_DIR
    _REPORT = rep or {}
    _REPORT_DIR = str((rep or {}).get("dir") or "")


def _report_for(state):
    if not state.loaded or not _REPORT:
        return {}
    return _REPORT


def _refresh(rt, dirpath):
    def work():
        try:
            rep = verify.report(dirpath, use_cache=False)
            stat = verify.summary(rep)
        except Exception as exc:          # noqa: BLE001
            xent.post(("patch", "refresh_error", str(exc)))
            return
        _set_report(rep)
        xent.post(("patch", "report_done", stat.get("total", 0),
                   stat.get("apply", 0), stat.get("applied", 0),
                   stat.get("missing", 0), stat.get("bad", 0)))
    rt.spawn(work, "patch-verify")


def _solutions_by_key():
    return dict((sol["key"], sol) for sol in tables.SOLUTIONS)


def handle(state, msg, rt, auth=False):
    action = msg[1] if len(msg) > 1 else ""
    if action == "dir":
        return replace(state, dirpath=str(msg[2]))
    if action == "refresh":
        if state.busy:
            return state
        directory = state.dirpath.strip()
        if not directory or not os.path.isdir(directory):
            return replace(state, log=append_log(state.log, "目录不存在：%s" % (directory or "（空）")))
        verify.invalidate()
        _refresh(rt, directory)
        return replace(state, busy=True, status="正在体检…",
                       log=append_log(state.log, "开始体检：%s" % directory))
    if action == "report_done":
        total, apply_n, applied, missing, bad = (int(msg[2]), int(msg[3]),
                                                  int(msg[4]), int(msg[5]), int(msg[6]))
        summary = (total, apply_n, applied, missing, bad)
        text = "体检完成：共 %d 项，可应用 %d，已修改 %d，缺失 %d，异常 %d" % summary
        return replace(state, loaded=True, summary=summary, busy=False,
                       status="体检完成", log=append_log(state.log, text))
    if action == "refresh_error":
        return replace(state, busy=False, status="体检失败",
                       log=append_log(state.log, "体检失败：%s" % msg[2]))
    if action == "select_solution":
        key, checked = str(msg[2]), bool(msg[3])
        selected = list(state.selected_solutions)
        if checked and key not in selected:
            selected.append(key)
        if not checked and key in selected:
            selected.remove(key)
        return replace(state, selected_solutions=tuple(selected))
    if action == "select_extra":
        key, checked = str(msg[2]), bool(msg[3])
        selected = list(state.selected_extra)
        if checked and key not in selected:
            selected.append(key)
        if not checked and key in selected:
            selected.remove(key)
        return replace(state, selected_extra=tuple(selected))
    if action in ("apply_solutions", "restore_solutions",
                  "apply_extra", "restore_extra", "mmpc_apply", "mmpc_restore"):
        if state.busy:
            return state
        directory = state.dirpath.strip()
        if not directory or not os.path.isdir(directory):
            return replace(state, log=append_log(state.log, "目录不存在：%s" % (directory or "（空）")))
        if action in ("apply_solutions", "restore_solutions") and not state.selected_solutions:
            return replace(state, log=append_log(state.log, "请先勾选文件方案"))
        if action in ("apply_extra", "restore_extra") and not state.selected_extra:
            return replace(state, log=append_log(state.log, "请先勾选额外目标"))
        keys = tuple(state.selected_solutions if "solutions" in action else state.selected_extra)
        mode = action.split("_", 1)[0]
        kind = action.split("_", 1)[1]

        def post_log(text, tag="info"):
            xent.post(("patch", "log", str(text)))

        def work():
            if kind == "solutions":
                table = _solutions_by_key()
                for key in keys:
                    sol = table.get(key)
                    if sol is None:
                        xent.post(("patch", "log", "未知方案：%s" % key))
                        continue
                    try:
                        ok, note = (engine.apply_solution(directory, sol)
                                    if mode == "apply" else
                                    engine.restore_solution(directory, sol))
                    except Exception as exc:          # noqa: BLE001
                        ok, note = False, str(exc)
                    xent.post(("patch", "log", "%s %s：%s" % (
                        "[OK]" if ok else "[失败]", sol["name"], note)))
            elif kind == "extra":
                for key in keys:
                    tgt = engine.target_for(key)
                    if tgt is None:
                        xent.post(("patch", "log", "未知额外目标：%s" % key))
                        continue
                    try:
                        if mode == "apply":
                            result = engine.apply_target(directory, tgt, post_log)
                        else:
                            result = engine.restore_target(directory, tgt, post_log)
                    except Exception as exc:          # noqa: BLE001
                        result = False
                        post_log("异常：%s" % exc, "err")
                    xent.post(("patch", "log", "%s %s" % (
                        "额外目标完成" if result else "额外目标失败", tgt["name"])))
            else:
                try:
                    if action == "mmpc_apply":
                        result = engine.mmpc_file_patch(directory, post_log)
                    else:
                        result = engine.mmpc_file_restore(directory, post_log)
                except Exception as exc:          # noqa: BLE001
                    result = False
                    post_log("异常：%s" % exc, "err")
                xent.post(("patch", "log", "MMPC 文件补丁%s" % ("完成" if result else "失败")))
            verify.invalidate()
            try:
                rep = verify.report(directory, use_cache=False)
                stat = verify.summary(rep)
            except Exception as exc:          # noqa: BLE001
                xent.post(("patch", "refresh_error", str(exc)))
                return
            _set_report(rep)
            xent.post(("patch", "report_done", stat.get("total", 0),
                       stat.get("apply", 0), stat.get("applied", 0),
                       stat.get("missing", 0), stat.get("bad", 0)))

        rt.spawn(work, "patch-" + action)
        labels = {"apply_solutions": "应用文件方案", "restore_solutions": "还原文件方案",
                  "apply_extra": "应用额外目标", "restore_extra": "还原额外目标",
                  "mmpc_apply": "应用 MMPC 补丁", "mmpc_restore": "还原 MMPC 补丁"}
        return replace(state, busy=True, status=labels.get(action, "处理中…"),
                       log=append_log(state.log, labels.get(action, action)))
    if action == "mem":
        key, enable = str(msg[2]), bool(msg[3])
        spec = None
        for one in tables.MEM_PATCHES:
            if one["key"] == key:
                spec = one
                break
        if spec is None:
            return replace(state, log=append_log(state.log, "未知内存补丁：%s" % key))
        active = list(state.mem_active)
        if enable and key not in active:
            active.append(key)
        if not enable and key in active:
            active.remove(key)
        state = replace(state, mem_active=tuple(active))

        def log_cb(text, tag="info"):
            xent.post(("patch", "log", str(text)))

        def work():
            try:
                ok = memory.mem_patch_full(spec, log_cb, enable=enable)
            except Exception as exc:          # noqa: BLE001
                xent.post(("patch", "log", "内存补丁异常：%s" % exc))
                ok = False
            xent.post(("patch", "mem_done", key, enable, bool(ok)))

        rt.spawn(work, "patch-mem")
        return replace(state, log=append_log(state.log, "内存补丁 %s → %s" % (
            spec["title"], "启用" if enable else "还原")))
    if action == "mem_done":
        key, enable, ok = str(msg[2]), bool(msg[3]), bool(msg[4])
        active = list(state.mem_active)
        if not ok:
            if enable and key in active:
                active.remove(key)
            if not enable and key not in active:
                active.append(key)
        text = "内存补丁 %s %s" % (key, ("已启用" if enable else "已还原") if ok else "失败")
        return replace(state, mem_active=tuple(active),
                       status=text, log=append_log(state.log, text))
    if action == "open_dir":
        directory = state.dirpath.strip()
        if not directory or not os.path.isdir(directory):
            return replace(state, log=append_log(state.log, "目录不存在"))
        try:
            bridge.open_path(directory)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "打开失败：%s" % exc))
        return state
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def _state_text(row):
    tag = row.get("tag") or "info"
    return "[%s] %s" % (row.get("state") or "?", tag)


def view(state):
    xt = get_xt()
    rep = _report_for(state)
    def row(label, widget):
        return xt.row(xt.text(label, fontsize=12, w=64), widget,
                      gap=8, items="center", fill=True)
    top = xt.card(
        xt.text("安装目录", fontsize=15, fontweight="semi_bold"),
        xt.row(
            xt.textbox("Os-Easy 安装目录（含 Student.exe / Teacher.exe）",
                       text=state.dirpath, grow=1,
                       on_change=lambda t: ("patch", "dir", t)),
            xt.button("体检", style="accent", enabled=not state.busy,
                      on_invoke=("patch", "refresh")),
            xt.button("打开", on_invoke=("patch", "open_dir")),
            gap=8, items="center", fill=True,
        ),
        xt.row(
            xt.text(state.status, fontsize=12),
            xt.progressring(w=18, h=18) if state.busy else None,
            xt.text(" ".join("%s %d" % (label, n) for label, n in zip(
                ("总", "可应用", "已修改", "缺失", "异常"), state.summary)).strip(),
                fontsize=12) if state.summary else None,
            gap=12, items="center", wrap="wrap",
        ),
        gap=8, items="stretch",
    )
    sol_rows = list(rep.get("solutions") or [])
    if sol_rows:
        items = []
        for one in sol_rows:
            key = one["key"]
            items.append(xt.checkbox("%s  %s  %s" % (one["name"], _state_text(one),
                                                     one.get("tag_text") or ""),
                                     checked=key in state.selected_solutions,
                                     on_change=lambda v, k=key: ("patch", "select_solution", k, v)))
        sol_body = xt.scroll(xt.column(*items, gap=2, items="stretch"),
                             h=210, grow=1, fill=True, items="stretch", vbar="auto")
    else:
        sol_body = xt.text("先点「体检」读取解决方案状态。", fontsize=12)
    sol_card = xt.card(
        xt.text("文件方案", fontsize=15, fontweight="semi_bold"),
        sol_body,
        xt.row(
            xt.button("应用所选", style="accent", enabled=not state.busy,
                      on_invoke=("patch", "apply_solutions")),
            xt.button("还原所选", enabled=not state.busy,
                      on_invoke=("patch", "restore_solutions")),
            gap=8, items="center",
        ),
        gap=6, items="stretch",
    )
    extra_rows = list(rep.get("extra") or [])
    if extra_rows:
        items = []
        for one in extra_rows:
            key = one["key"]
            items.append(xt.checkbox("%s  %s" % (one["name"], _state_text(one)),
                                     checked=key in state.selected_extra,
                                     on_change=lambda v, k=key: ("patch", "select_extra", k, v)))
        extra_body = xt.scroll(xt.column(*items, gap=2, items="stretch"),
                               h=130, grow=1, fill=True, items="stretch", vbar="auto")
    else:
        extra_body = xt.text("额外目标需体检后显示。", fontsize=12)
    extra_card = xt.card(
        xt.text("额外目标", fontsize=15, fontweight="semi_bold"),
        extra_body,
        xt.row(
            xt.button("应用所选", enabled=not state.busy,
                      on_invoke=("patch", "apply_extra")),
            xt.button("还原所选", enabled=not state.busy,
                      on_invoke=("patch", "restore_extra")),
            gap=8, items="center",
        ),
        gap=6, items="stretch",
    )
    mem_rows = list(rep.get("mem") or [])
    if mem_rows:
        items = []
        for one in mem_rows:
            key = one["key"]
            items.append(xt.checkbox("%s %s  %s" % (one.get("num", ""), one["title"],
                                                     one.get("proc", "")),
                                     checked=key in state.mem_active,
                                     on_change=lambda v, k=key: ("patch", "mem", k, v)))
        mem_body = xt.scroll(xt.column(*items, gap=2, items="stretch"),
                             h=200, grow=1, fill=True, items="stretch", vbar="auto")
    else:
        mem_body = xt.text("内存补丁需体检后显示（仅 Windows 可应用）。", fontsize=12)
    mem_card = xt.card(
        xt.text("内存补丁（勾选即启用 / 取消即还原）", fontsize=15, fontweight="semi_bold"),
        mem_body,
        gap=6, items="stretch",
    )
    mmpc = rep.get("mmpc") or {}
    mmpc_card = xt.card(
        xt.text("MMPC 文件补丁", fontsize=15, fontweight="semi_bold"),
        xt.text("状态：%s" % (mmpc.get("state") or "未知"), fontsize=12),
        xt.text("写 MMPC.exe 前请先停止 MMPC 服务；恢复时同样需要先停服务。",
                fontsize=11, textwrap=True),
        xt.row(
            xt.button("应用 MMPC 补丁", style="accent", enabled=not state.busy,
                      on_invoke=("patch", "mmpc_apply")),
            xt.button("还原 MMPC", enabled=not state.busy,
                      on_invoke=("patch", "mmpc_restore")),
            gap=8, items="center", wrap="wrap",
        ),
        gap=6, items="stretch",
    )
    return xt.column(
        xt.text("补丁", fontsize=24, fontweight="semi_bold"),
        xt.text("Os-Easy 文件补丁、额外目标与运行时内存补丁（xenthon Fluent 版）。", fontsize=12),
        top,
        xt.row(
            xt.column(sol_card, extra_card, gap=10, items="stretch", w=660),
            xt.column(mem_card, mmpc_card,
                      log_view(state.log, height=170, key="patch-log"),
                      gap=10, items="stretch", grow=1, fill=True),
            gap=12, items="stretch", grow=1, fill=True,
        ),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    pass


__all__ = ["PatchState", "init_state", "handle", "view", "shutdown"]
