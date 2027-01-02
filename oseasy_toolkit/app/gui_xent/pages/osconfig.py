# -*- coding: utf-8 -*-
"""OsEasy 配置子页（xenthon Fluent 版）：core.conf + MMPC 服务 + 学生端密码。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.oseasy_config import apply as APPLY
from oseasy_toolkit.features.oseasy_config import passwd
from oseasy_toolkit.features.oseasy_config import schema
from oseasy_toolkit.features.oseasy_config import service as MMPC_SVC
from oseasy_toolkit.features.oseasy_config.conf import CoreConf

from .. import xent
from ..xent import get as get_xt
from . import common as C
from .common import append_log, card, log_view

SERVICE_ACTIONS = ("start", "stop", "restart", "delete", "create")
SERVICE_LABELS = (("start", "启动"), ("stop", "停止"), ("restart", "重新启动"),
                  ("delete", "停止并删除"), ("create", "创建服务"))
CONFIRM_TEXT = {
    "stop": "停止 MMPC 服务会中断课堂并带走 MultiClient 等子进程，需要管理员权限。确定停止？",
    "restart": "重新启动 MMPC 会先停后启，使本机角色与 Limit 生效；会中断正在进行的课堂。确定重启？",
    "delete": "停止并删除 MMPC 服务后，可用「创建服务」重新注册。确定删除？",
}


@dataclass(frozen=True)
class ConfigState:
    dir: str = ""
    values: dict = field(default_factory=dict)
    loaded: bool = False
    tea_side: bool = True
    pending: str = ""
    busy: bool = False
    service: dict = field(default_factory=dict)
    summary: str = ""
    password: str = ""
    password_src: str = ""
    new_password: str = ""
    log: tuple = ()


def _conf_path(directory):
    return OSPATHS.core_conf_path(directory)


def _student_exe(directory):
    folder = str(directory or "").strip()
    return os.path.join(folder, "Student.exe") if folder else None


def _read_values(directory):
    """读取 core.conf，返回 (values, summary, error)。"""
    path = _conf_path(directory)
    try:
        conf = CoreConf.load(path)
    except Exception as exc:          # noqa: BLE001
        values = dict((one.key, one.default) for one in schema.FIELDS)
        return values, "", "读取失败：%s（%s）" % (exc, path)
    values = dict((one.key, conf.get(one.key, one.default)) for one in schema.FIELDS)
    summary = "/MD5/ = %s    LogLevel = %s    ChannelSwith = %s" % (
        conf.signature() or "-", conf.get("LogLevel", "-"),
        conf.get("ChannelSwith", "-"))
    return values, summary, ""


def _read_password(directory):
    path = _conf_path(directory)
    try:
        text, source = passwd.read_plain(path, _student_exe(directory))
        return text or "", source or ""
    except Exception:          # noqa: BLE001 - 读不到密码不影响配置页
        return "", ""


def init_state():
    directory = (OSPATHS.existing_install_dir() or
                 OSPATHS.default_install_dir() or "")
    values, summary, error = _read_values(directory)
    password, source = _read_password(directory)
    log = ("已读取 %s" % _conf_path(directory),) if not error else (error,)
    return ConfigState(dir=directory, values=values, loaded=not error,
                       summary=summary, password=password, password_src=source,
                       log=log)


def _groups():
    out = []
    for item in schema.FIELDS:
        if out and out[-1][0] == item.group:
            out[-1][1].append(item)
        else:
            out.append([item.group, [item]])
    return [(name, fields) for name, fields in out]


def _service_action(action, directory):
    if action == "start":
        return MMPC_SVC.start()
    if action == "stop":
        return MMPC_SVC.stop()
    if action == "restart":
        return MMPC_SVC.restart()
    if action == "delete":
        return MMPC_SVC.delete()
    if action == "create":
        return MMPC_SVC.create(directory)
    return False, "未知服务操作：%s" % action


def _run_service(state, rt, action):
    if action == "create" and not MMPC_SVC.find_mmpc_exe(state.dir):
        return replace(state, log=append_log(
            state.log, "安装目录里没找到 MMPC.exe，无法创建服务"))
    if state.busy:
        return replace(state, log=append_log(state.log, "上一操作仍在执行，请稍候"))
    state = replace(state, busy=True,
                    log=append_log(state.log, "MMPC 服务操作：%s…" % action))

    def work():
        try:
            ok, text = _service_action(action, state.dir)
        except Exception as exc:          # noqa: BLE001
            ok, text = False, str(exc)
        try:
            info = MMPC_SVC.query()
        except Exception:                 # noqa: BLE001
            info = {}
        xent.post(("osconfig", "service_done", action, bool(ok), str(text), info))

    rt.spawn(work, "osconfig-service")
    return state


def _service_info(state, rt):
    def work():
        try:
            info = MMPC_SVC.query()
        except Exception as exc:          # noqa: BLE001
            xent.post(("osconfig", "log", "查询 MMPC 服务失败：%s" % exc))
            return
        xent.post(("osconfig", "service_info", info))

    rt.spawn(work, "osconfig-query")
    return state


def handle(state, msg, rt, auth=False):
    action = msg[1] if len(msg) > 1 else ""
    if action == "dir":
        return replace(state, dir=str(msg[2]))
    if action == "reload":
        values, summary, error = _read_values(state.dir)
        password, source = _read_password(state.dir)
        log = append_log(state.log, error or ("已读取 %s" % _conf_path(state.dir)))
        return replace(state, values=values, summary=summary, loaded=not error,
                       password=password, password_src=source, log=log)
    if action == "field":
        values = dict(state.values)
        values[msg[2]] = msg[3]
        return replace(state, values=values)
    if action == "choice":
        name, index = msg[2], int(msg[3])
        item = schema.field(name)
        if item is None:
            return state
        choices = list(item.choices or ())
        if not 0 <= index < len(choices):
            return state
        values = dict(state.values)
        values[name] = str(choices[index][0])
        return replace(state, values=values)
    if action == "toggle_teaside":
        return replace(state, tea_side=bool(msg[2]))
    if action == "save":
        if not state.loaded:
            return replace(state, log=append_log(state.log, "没有可写的 core.conf，请先读取"))
        path = _conf_path(state.dir)
        try:
            conf = CoreConf.load(path)
            values = dict((one.key, state.values.get(one.key, one.default))
                          for one in schema.FIELDS)
            changes, errors = APPLY.apply_values(conf, values, sort_keys=True)
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "写入失败：%s" % exc))
        if errors:
            log = state.log
            for _key, text in errors:
                log = append_log(log, "校验失败：%s" % text)
            return replace(state, log=log)
        if not changes:
            return replace(state, log=append_log(state.log, "没有改动，未写盘"))
        try:
            sig = conf.save(path, resign=True, backup=True)
            note = ""
            if state.tea_side:
                try:
                    _wrote, note = APPLY.write_teaside(
                        os.path.dirname(os.path.abspath(path)))
                except Exception as exc:          # noqa: BLE001
                    note = "TeaSide.ini 写入失败：%s" % exc
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "写入失败：%s" % exc))
        log = state.log
        for key, value in changes:
            log = append_log(log, "已写 %s = %s" % (key, value))
        log = append_log(log, "已重算 /MD5/ = %s（备份 core.conf.bak）" % sig)
        if note:
            log = append_log(log, note)
        new_values, summary, error = _read_values(state.dir)
        return replace(state, values=new_values, summary=summary,
                       loaded=not error, log=log)
    if action == "service":
        name = str(msg[2] if len(msg) > 2 else "")
        if name in CONFIRM_TEXT:
            return replace(state, pending=name)
        return _run_service(state, rt, name)
    if action == "confirm":
        result = int(msg[2])
        name = state.pending
        state = replace(state, pending="")
        if result != 1 or not name:
            return replace(state, log=append_log(state.log, "已取消"))
        return _run_service(state, rt, name)
    if action == "refresh_service":
        return _service_info(state, rt)
    if action == "service_info":
        info = msg[2] if isinstance(msg[2], dict) else {}
        return replace(state, service=info)
    if action == "service_done":
        name, ok, text, info = msg[2], bool(msg[3]), str(msg[4]), msg[5]
        log = append_log(state.log, "MMPC %s：%s" % (name, text))
        return replace(state, busy=False, service=info if isinstance(info, dict) else {},
                       log=log)
    if action == "new_password":
        return replace(state, new_password=str(msg[2]))
    if action == "password_apply":
        new = state.new_password
        if not new.strip():
            return replace(state, log=append_log(state.log, "新密码不能为空"))
        path = _conf_path(state.dir)
        try:
            sig = passwd.write_plain(path, new, _student_exe(state.dir))
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "写入失败：%s" % exc))
        password, source = _read_password(state.dir)
        return replace(state, new_password="", password=password,
                       password_src=source,
                       log=append_log(state.log, "已更新学生端密码（签名 %s）" % sig))
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def _field_row(xt, state, item):
    control = None
    tip = item.note or None
    if item.kind == "choice":
        choices = list(item.choices or ())
        labels = [text for _value, text in choices]
        values = [str(value) for value, _text in choices]
        current = str(state.values.get(item.key, item.default))
        sel = values.index(current) if current in values else 0
        control = xt.combo(items=labels, sel=sel, w=220, grow=1, tip=tip,
                           on_select=lambda i, key=item.key:
                           ("osconfig", "choice", key, i))
    else:
        control = xt.textbox(text=str(state.values.get(item.key, "")), w=220, grow=1,
                             tip=tip,
                             on_change=lambda text, key=item.key:
                             ("osconfig", "field", key, text))
    return xt.row(
        xt.text(item.label, fontsize=12, w=140),
        control,
        gap=8, items="center", fill=True,
    )


def _service_card(xt, state):
    info = state.service or {}
    actions = MMPC_SVC.action_states(info.get("state"))
    buttons = [xt.button(label, enabled=bool(actions.get(key)),
                         on_invoke=("osconfig", "service", key))
               for key, label in SERVICE_LABELS]
    buttons.append(xt.button("刷新状态", on_invoke=("osconfig", "refresh_service")))
    if state.busy:
        buttons.append(xt.progressring(w=18, h=18))
    return xt.card(
        xt.text("MMPC 服务", fontsize=15, fontweight="semi_bold"),
        xt.text("当前状态：%s" % (info.get("text") or "未查询"), fontsize=12,
                textwrap=True),
        xt.row(*buttons, gap=6, items="center", wrap="wrap"),
        w=C.CARD_WIDTH, gap=8, items="stretch",
    )


def _password_card(xt, state):
    return xt.card(
        xt.text("学生端密码", fontsize=15, fontweight="semi_bold"),
        xt.row(
            xt.text("当前密码", fontsize=12, w=90),
            xt.textbox(text=state.password or "", readonly=True, grow=1),
            gap=8, items="center",
        ),
        xt.row(
            xt.text("新密码", fontsize=12, w=90),
            xt.password("输入新密码", text=state.new_password, grow=1,
                        on_change=lambda text: ("osconfig", "new_password", text)),
            xt.button("确认修改", style="accent",
                      on_invoke=("osconfig", "password_apply")),
            gap=8, items="center", wrap="wrap",
        ),
        xt.text("写入后自动重算 /MD5/ 并保留 core.conf.bak；"
                "密码在学生端退出、卸载、修改受保护设置时要求输入。",
                fontsize=11, textwrap=True),
        w=C.CARD_WIDTH, gap=8, items="stretch",
    )


def view(state, auth=False):
    xt = get_xt()
    top = xt.card(
        xt.row(
            xt.text("安装目录", fontsize=12, w=80),
            xt.textbox(text=state.dir, grow=1,
                       on_change=lambda text: ("osconfig", "dir", text)),
            gap=8, items="center", fill=True,
        ),
        xt.row(
            xt.button("读取", on_invoke=("osconfig", "reload")),
            xt.button("保存（重算 /MD5/）", style="accent",
                      on_invoke=("osconfig", "save")),
            xt.checkbox("写 TeaSide.ini", checked=state.tea_side,
                        on_change=lambda v: ("osconfig", "toggle_teaside", v)),
            gap=8, items="center", wrap="wrap",
        ),
        w=C.CARD_WIDTH, gap=8, items="stretch",
    )
    cards = []
    for name, fields in _groups():
        rows = [_field_row(xt, state, item) for item in fields]
        if name == "网络":
            rows.insert(0, xt.text("自动检测只写频道，手动设置只写教师机地址；",
                                   "官方按检测方式只写其中一半。",
                                   fontsize=11, textwrap=True))
        cards.append(xt.card(
            xt.text(name, fontsize=15, fontweight="semi_bold"),
            xt.column(*rows, gap=6, items="stretch"),
            w=C.CARD_WIDTH, gap=8, items="stretch",
        ))
    if state.summary:
        cards.append(xt.text(state.summary, fontsize=11, textwrap=True))
    cards.append(_service_card(xt, state))
    cards.append(_password_card(xt, state))
    content = xt.column(
        top,
        C.wrap_row(*cards),
        C.log_card(state.log, height=150, key="osconfig-log"),
        gap=10, items="stretch",
    )
    if state.pending:
        content = xt.column(
            content,
            xt.dialog(
                "确认操作",
                xt.text(CONFIRM_TEXT.get(state.pending, "确定执行该操作？"),
                        fontsize=13, textwrap=True),
                open=True, primary="确定", close="取消", default_button="close",
                on_close=lambda r: ("osconfig", "confirm", r),
            ),
            grow=1, items="stretch",
        )
    return content


__all__ = ["ConfigState", "init_state", "handle", "view"]
