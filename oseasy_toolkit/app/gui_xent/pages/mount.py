# -*- coding: utf-8 -*-
"""挂载（xenthon Fluent 版）：三种方案 + probe/diagnose/mount/unmount。"""
from __future__ import annotations

from dataclasses import dataclass, replace

from oseasy_toolkit.domain import netdrive
from oseasy_toolkit.features.mount.service import MountService

from .. import bridge, session, xent
from ..xent import get as get_xt
from . import common as C
from .common import append_log, log_view

_SERVICE = None


@dataclass(frozen=True)
class MountState:
    method: int = 0
    target: str = ""
    target_drive: str = "C:"
    drive: str = "Z:"
    user: str = ""
    password: str = ""
    share_path: str = ""
    read_only: bool = False
    persistent: bool = False
    mounted: bool = False
    busy: bool = False
    status: str = "未挂载"
    log: tuple = ()


def init_state():
    return MountState()


def _service():
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = MountService(
            agent=session.get_agent(),
            on_log=lambda text, tag="info": xent.post(("mount", "log", str(text))),
        )
    _SERVICE.agent = session.get_agent()
    return _SERVICE


def _method_key(state):
    index = state.method % len(netdrive.METHODS)
    return netdrive.METHODS[index]["key"]


def handle(state, msg, rt, auth=False):
    action = msg[1] if len(msg) > 1 else ""
    if action in ("target", "target_drive", "drive", "user", "password", "share_path"):
        return replace(state, **{action: str(msg[2])})
    if action == "method":
        return replace(state, method=int(msg[2]))
    if action == "read_only":
        return replace(state, read_only=bool(msg[2]))
    if action == "persistent":
        return replace(state, persistent=bool(msg[2]))
    if action == "probe":
        if state.busy:
            return state
        key = _method_key(state)
        svc = _service()

        def work():
            try:
                out = svc.probe(key, state.target.strip(), state.target_drive.strip() or "C:")
            except Exception as exc:          # noqa: BLE001
                xent.post(("mount", "log", "前置检查失败：%s" % exc))
                xent.post(("mount", "done", "前置检查失败"))
                return
            for line in out.get("problems") or []:
                xent.post(("mount", "log", "问题：" + str(line)))
            for line in out.get("notes") or []:
                xent.post(("mount", "log", "说明：" + str(line)))
            ok = bool(out.get("ok"))
            xent.post(("mount", "log", "前置检查" + ("通过" if ok else "未通过")))
            xent.post(("mount", "busy", False, "前置检查" + ("通过" if ok else "未通过")))

        rt.spawn(work, "mount-probe")
        return replace(state, busy=True, status="正在前置检查…",
                       log=append_log(state.log, "检查方案 %s 的前置条件…" % key))
    if action == "diagnose":
        if state.busy:
            return state
        key = _method_key(state)
        svc = _service()

        def work():
            try:
                rows = svc.diagnose(state.target.strip(), key)
            except Exception as exc:          # noqa: BLE001
                xent.post(("mount", "log", "诊断失败：%s" % exc))
                xent.post(("mount", "busy", False, "诊断失败"))
                return
            for item, value, ok in rows:
                xent.post(("mount", "log", "%s %s：%s" % ("[OK]" if ok else "[!]",
                                                 item, value)))
            xent.post(("mount", "busy", False, "诊断完成（%d 项）" % len(rows)))

        rt.spawn(work, "mount-diagnose")
        return replace(state, busy=True, status="正在诊断…",
                       log=append_log(state.log, "开始诊断挂载环境…"))
    if action == "mount":
        if state.busy:
            return state
        key = _method_key(state)
        svc = _service()
        if key in ("smb_share", "webdav") and svc.agent is None:
            return replace(state, log=append_log(
                state.log, "方案 %s 需要 Agent：先在「远程控制」页投放并选中目标机" % key))
        args = (key, state.target.strip(), state.drive.strip(), state.user.strip(),
                state.password, state.share_path.strip(), bool(state.read_only),
                bool(state.persistent), state.target_drive.strip() or "C:")

        def work():
            try:
                ok, note = svc.mount(*args)
            except Exception as exc:          # noqa: BLE001
                xent.post(("mount", "log", "挂载失败：%s" % exc))
                xent.post(("mount", "result", False, str(exc)))
                return
            xent.post(("mount", "log", str(note)))
            xent.post(("mount", "result", bool(ok), str(note)))

        rt.spawn(work, "mount-go")
        return replace(state, busy=True, status="挂载中…",
                       log=append_log(state.log, "正在挂载 %s → %s" % (state.target, state.drive)))
    if action == "unmount":
        if state.busy:
            return state
        svc = _service()

        def work():
            try:
                ok, note = svc.unmount()
            except Exception as exc:          # noqa: BLE001
                xent.post(("mount", "log", "卸载失败：%s" % exc))
                xent.post(("mount", "result", False, str(exc)))
                return
            xent.post(("mount", "log", str(note)))
            xent.post(("mount", "result", bool(ok), str(note)))

        rt.spawn(work, "mount-unmount")
        return replace(state, busy=True, status="卸载中…",
                       log=append_log(state.log, "正在卸载…"))
    if action == "open":
        if not state.mounted:
            return replace(state, log=append_log(state.log, "还没有挂载"))
        try:
            bridge.open_path(state.drive.strip())
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "打开失败：%s" % exc))
        return state
    if action == "result":
        ok, note = bool(msg[2]), str(msg[3] or "")
        status = ("已挂载 %s" % state.drive) if ok else "操作失败"
        if "卸载" in note or "已卸载" in note:
            status = "已卸载" if ok else "卸载失败"
        mounted = state.mounted
        if ok and ("已挂载" in note):
            mounted = True
        if ok and ("已卸载" in note or "当前没有挂载" in note):
            mounted = False
        return replace(state, busy=False, mounted=mounted, status=status,
                       log=append_log(state.log, note) if note else state.log)
    if action == "busy":
        return replace(state, busy=bool(msg[2]), status=str(msg[3] or state.status))
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def view(state):
    xt = get_xt()
    one = netdrive.METHODS[state.method % len(netdrive.METHODS)]
    def row(label, widget):
        return xt.row(xt.text(label, fontsize=12, w=90), widget,
                      gap=8, items="center", fill=True)
    labels = ["%d. %s" % (i + 1, m["label"]) for i, m in enumerate(netdrive.METHODS)]
    form = xt.card(
        xt.text("挂载设置", fontsize=15, fontweight="semi_bold"),
        row("方案", xt.combo(items=labels, sel=state.method, w=280,
                            on_select=lambda i: ("mount", "method", i))),
        row("目标机", xt.textbox("目标 IP / 主机名", text=state.target,
                               on_change=lambda t: ("mount", "target", t))),
        row("目标盘", xt.textbox("C:", w=70, text=state.target_drive,
                               on_change=lambda t: ("mount", "target_drive", t))),
        row("本机盘符", xt.textbox("Z:", w=70, text=state.drive,
                                 on_change=lambda t: ("mount", "drive", t))),
        row("账号", xt.textbox("用户名", text=state.user,
                              on_change=lambda t: ("mount", "user", t))),
        row("口令", xt.password("口令", text=state.password,
                              on_change=lambda t: ("mount", "password", t))),
        row("共享目录", xt.textbox("如 C:\\ 或子目录", text=state.share_path,
                                on_change=lambda t: ("mount", "share_path", t))),
        xt.row(
            xt.checkbox("只读（WebDAV 拒绝写入）", checked=state.read_only,
                        on_change=lambda v: ("mount", "read_only", v)),
            xt.checkbox("持久化（重启后保留）", checked=state.persistent,
                        on_change=lambda v: ("mount", "persistent", v)),
            gap=12, items="center", wrap="wrap",
        ),
        xt.row(
            xt.button("前置检查", enabled=not state.busy,
                      on_invoke=("mount", "probe")),
            xt.button("诊断", enabled=not state.busy,
                      on_invoke=("mount", "diagnose")),
            xt.button("挂载", style="accent", enabled=not state.busy,
                      on_invoke=("mount", "mount")),
            xt.button("卸载", enabled=not state.busy,
                      on_invoke=("mount", "unmount")),
            xt.button("打开盘符", enabled=state.mounted,
                      on_invoke=("mount", "open")),
            xt.progressring(w=18, h=18) if state.busy else None,
            gap=8, items="center", wrap="wrap",
        ),
        xt.text(state.status, fontsize=12),
        gap=8, items="stretch",
    )
    desc = xt.card(
        xt.text(one["label"], fontsize=15, fontweight="semi_bold"),
        xt.text(one["desc"], fontsize=12, textwrap=True),
        xt.text("需要：" + "、".join(one["needs"]), fontsize=12),
        gap=6, items="stretch",
    )
    return xt.column(
        xt.text("挂载", fontsize=24, fontweight="semi_bold"),
        xt.text("把目标机目录挂成本机网络驱动器（xenthon Fluent 版）。", fontsize=12),
        xt.row(
            form,
            xt.column(desc, log_view(state.log, height=320, key="mount-log"),
                      gap=10, items="stretch", grow=1, fill=True),
            gap=12, items="stretch", grow=1, fill=True,
        ),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    global _SERVICE
    svc = _SERVICE
    _SERVICE = None
    if svc is not None:
        try:
            svc.unmount(silent=True)
        except Exception:          # noqa: BLE001
            pass


__all__ = ["MountState", "init_state", "handle", "view", "shutdown"]
