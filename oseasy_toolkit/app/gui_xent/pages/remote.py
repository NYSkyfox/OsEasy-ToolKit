# -*- coding: utf-8 -*-
"""远程控制（xenthon Fluent 版）：共享 AgentHub + 投放 + 当前 Agent 命令执行。"""
from __future__ import annotations

from dataclasses import dataclass, replace

from oseasy_toolkit.features.agent.hub import AgentHub
from oseasy_toolkit.features.home import status as HOME
from oseasy_toolkit.features.udp import mmpc9030 as M

from .. import session, xent
from ..xent import get as get_xt
from .common import append_log, log_view

_HUB = None

MODE_LABELS = ("PowerShell 版", "Python 版")
MODE_KEYS = ("powershell", "python")
INTERP_LABELS = ("auto", "powershell", "pwsh")


@dataclass(frozen=True)
class RemoteState:
    host: str = ""
    mode: int = 0
    interp: int = 0
    py_exe: str = ""
    ps_fallback: bool = True
    hub_running: bool = False
    local_ip: str = ""
    listening: str = ""
    agent_host: str = ""
    agent_greeting: str = ""
    agent_alive: bool = False
    command: str = ""
    output: tuple = ()
    busy: bool = False
    status: str = "未启动"
    log: tuple = ()


def init_state():
    return RemoteState()


def _on_agent(agent):
    session.set_agent(agent)
    try:
        host = agent.host or "?"
        greeting = agent.greeting or ""
    except Exception:          # noqa: BLE001
        host, greeting = "?", ""
    xent.post(("remote", "agent", host, greeting))


def _local_ip():
    try:
        ip = str(HOME.current_local_ip() or "").strip()
    except Exception:          # noqa: BLE001
        ip = ""
    return ip or "127.0.0.1"


def _lines(text, limit=120):
    lines = []
    for line in str(text or "").replace("\r\r\n", "\n").replace("\r\n", "\n").split("\n"):
        line = line.rstrip()
        if line:
            lines.append(line)
        if len(lines) >= limit:
            break
    return lines


def handle(state, msg, rt, auth=False):
    global _HUB
    action = msg[1] if len(msg) > 1 else ""
    if action in ("host", "py_exe", "command"):
        return replace(state, **{action: str(msg[2])})
    if action == "mode":
        return replace(state, mode=int(msg[2]))
    if action == "interp":
        return replace(state, interp=int(msg[2]))
    if action == "ps_fallback":
        return replace(state, ps_fallback=bool(msg[2]))
    if action == "start_hub":
        if state.hub_running:
            return replace(state, log=append_log(state.log, "共享通道已在运行"))
        ip = _local_ip()
        hub = AgentHub(
            bind="0.0.0.0", http_port=0, rev_port=0,
            on_agent=_on_agent,
            on_log=lambda text, tag="info": xent.post(("remote", "log", str(text))),
            on_error=lambda exc: xent.post(("remote", "log", "监听异常：%s" % exc)),
        )
        _HUB = hub
        session.set_hub(hub)
        state = replace(state, busy=True, local_ip=ip, status="正在启动共享通道…",
                        log=append_log(state.log, "正在启动共享通道（本机 %s）…" % ip))

        def work():
            try:
                ports = hub.start(ip)
            except Exception as exc:          # noqa: BLE001
                xent.post(("remote", "hub_error", str(exc)))
            else:
                xent.post(("remote", "hub_started", ip,
                           ports.get("http", 0), ports.get("rev", 0)))

        rt.spawn(work, "remote-hub-start")
        return state
    if action == "stop_hub":
        hub = _HUB
        _HUB = None
        session.set_hub(None)
        session.set_agent(None)
        if hub is not None:
            def work():
                try:
                    hub.stop()
                except Exception:          # noqa: BLE001
                    pass
                xent.post(("remote", "hub_stopped",))
            rt.spawn(work, "remote-hub-stop")
        else:
            xent.post(("remote", "hub_stopped",))
        return replace(state, hub_running=False, agent_host="", agent_greeting="",
                       agent_alive=False, listening="", status="未启动",
                       log=append_log(state.log, "正在停止共享通道…"))
    if action == "deploy":
        if not state.hub_running or _HUB is None:
            return replace(state, log=append_log(state.log, "请先启动共享通道"))
        host = state.host.strip()
        if not host:
            return replace(state, log=append_log(state.log, "请填写目标机 IP / 主机名"))
        mode = MODE_KEYS[state.mode % len(MODE_KEYS)]
        interp = INTERP_LABELS[state.interp % len(INTERP_LABELS)]
        hub = _HUB
        ip = state.local_ip or _local_ip()
        try:
            cmd3 = hub.cmd3(ip, mode=mode, interp=interp,
                            py_exe=state.py_exe.strip(),
                            ps_fallback=bool(state.ps_fallback))
        except Exception as exc:          # noqa: BLE001
            return replace(state, log=append_log(state.log, "生成投放命令失败：%s" % exc))

        def work():
            try:
                res = M.deploy_agent_cmd3(host, cmd3)
                blocker = M.deploy_blocker(host, res)
            except Exception as exc:          # noqa: BLE001
                xent.post(("remote", "deploy_done", "异常：%s" % exc, cmd3))
                return
            xent.post(("remote", "deploy_done", str(blocker or ""), cmd3))

        rt.spawn(work, "remote-deploy")
        return replace(state, busy=True, status="正在投放 Agent…",
                       log=append_log(state.log, "向 %s 投放 Agent（模式 %s / 解释器 %s）"
                                      % (host, mode, interp)))
    if action == "exec":
        command = state.command.strip()
        if not command:
            return replace(state, log=append_log(state.log, "命令为空"))
        agent = session.get_agent()
        if agent is None or not getattr(agent, "alive", False):
            return replace(state, agent_alive=False,
                           log=append_log(state.log, "当前没有在线的 Agent"))

        def work():
            try:
                out = agent.exec_cmd(command)
            except Exception as exc:          # noqa: BLE001
                xent.post(("remote", "exec_done", None, str(exc)))
            else:
                xent.post(("remote", "exec_done", out, ""))

        rt.spawn(work, "remote-exec")
        return replace(state, busy=True, status="正在执行命令…",
                       log=append_log(state.log, "$ " + command))
    if action == "hub_started":
        ip, http_port, rev_port = msg[2], msg[3], msg[4]
        return replace(state, hub_running=True, busy=False, local_ip=ip,
                       listening="脚本 HTTP %s / 反连 %s" % (http_port, rev_port),
                       status="共享通道已启动",
                       log=append_log(state.log, "共享通道就绪：%s" %
                                      ("脚本 HTTP %s / 反连 %s" % (http_port, rev_port))))
    if action == "hub_error":
        _HUB = None
        session.set_hub(None)
        return replace(state, hub_running=False, busy=False, status="共享通道启动失败",
                       log=append_log(state.log, "共享通道启动失败：%s" % msg[2]))
    if action == "hub_stopped":
        return replace(state, hub_running=False, agent_host="", agent_alive=False,
                       listening="", status="未启动",
                       log=append_log(state.log, "共享通道已停止"))
    if action == "agent":
        host, greeting = msg[2], msg[3]
        return replace(state, agent_host=host, agent_greeting=greeting,
                       agent_alive=True, status="Agent 已连接：%s" % host,
                       log=append_log(state.log, "Agent 已连接：%s%s" % (
                           host, ("（%s）" % greeting) if greeting else "")))
    if action == "deploy_done":
        blocker, cmd3 = msg[2], msg[3]
        log = append_log(state.log, "投放命令：%s" % cmd3)
        if blocker:
            log = append_log(log, blocker)
            status = "投放失败"
        else:
            log = append_log(log, "投放命令已发送，等待目标机回连…")
            status = "等待回连…"
        return replace(state, busy=False, status=status, log=log)
    if action == "exec_done":
        output, error = msg[2], msg[3]
        log = state.log
        lines = tuple(state.output)
        if error:
            log = append_log(log, "执行失败：%s" % error)
            lines = (lines + ("[错误] " + str(error),))[-200:]
            status = "命令执行失败"
        else:
            fresh = tuple(_lines(output))
            lines = (lines + fresh)[-200:]
            log = append_log(log, "命令执行完成（%d 行输出）" % len(fresh))
            status = "命令执行完成"
        return replace(state, busy=False, output=lines, status=status, log=log)
    if action == "log":
        return replace(state, log=append_log(state.log, msg[2]))
    return state


def view(state):
    xt = get_xt()
    def row(label, widget):
        return xt.row(xt.text(label, fontsize=12, w=96), widget,
                      gap=8, items="center", fill=True)
    form = xt.card(
        xt.text("投放设置", fontsize=15, fontweight="semi_bold"),
        row("目标机", xt.textbox("目标 IP / 主机名", text=state.host,
                               on_change=lambda t: ("remote", "host", t))),
        row("Agent 模式", xt.combo(items=list(MODE_LABELS), sel=state.mode, w=150,
                                 on_select=lambda i: ("remote", "mode", i))),
        row("Python 解释器", xt.combo(items=list(INTERP_LABELS), sel=state.interp,
                                    w=150,
                                    on_select=lambda i: ("remote", "interp", i))),
        row("Python 路径", xt.textbox("留空=按解释器自动查找", text=state.py_exe,
                                    on_change=lambda t: ("remote", "py_exe", t))),
        xt.checkbox("Python 版失败时回退 PowerShell", checked=state.ps_fallback,
                    on_change=lambda v: ("remote", "ps_fallback", v)),
        xt.row(
            xt.button("启动共享通道", style="accent", enabled=not state.hub_running,
                      on_invoke=("remote", "start_hub")),
            xt.button("停止通道", enabled=state.hub_running,
                      on_invoke=("remote", "stop_hub")),
            gap=8, items="center", wrap="wrap",
        ),
        xt.row(
            xt.button("投放 Agent", style="accent",
                      enabled=state.hub_running and not state.busy,
                      on_invoke=("remote", "deploy")),
            xt.progressring(w=18, h=18) if state.busy else None,
            xt.text(state.status, fontsize=12),
            gap=8, items="center", wrap="wrap",
        ),
        gap=8, items="stretch",
    )
    link = xt.card(
        xt.text("连接状态", fontsize=15, fontweight="semi_bold"),
        xt.row(
            xt.text("本机：" + (state.local_ip or "—"), fontsize=12),
            xt.text("监听：" + (state.listening or "—"), fontsize=12),
            gap=16, items="center", wrap="wrap",
        ),
        xt.row(
            xt.text("Agent：" + (state.agent_host or "未连接"), fontsize=12),
            xt.text(state.agent_greeting or "", fontsize=11, textwrap=True, grow=1),
            gap=10, items="center", wrap="wrap",
        ),
        gap=4, items="stretch",
    )
    cmd = xt.card(
        xt.text("远端命令", fontsize=15, fontweight="semi_bold"),
        xt.textbox("在当前 Agent 上执行的命令（PowerShell）",
                   text=state.command, multiline=True, h=90, grow=1,
                   on_change=lambda t: ("remote", "command", t)),
        xt.row(
            xt.button("执行", style="accent", enabled=state.agent_alive and not state.busy,
                      on_invoke=("remote", "exec")),
            xt.text("当前 Agent：%s" % (state.agent_host or "无"), fontsize=12),
            gap=10, items="center",
        ),
        gap=8, items="stretch",
    )
    out_lines = list(state.output[-80:]) or ["（暂无输出）"]
    output = xt.card(
        xt.text("命令输出", fontsize=15, fontweight="semi_bold"),
        xt.scroll(
            xt.column(*[xt.text(line, fontsize=11, fontfamily="Consolas",
                               selectable=True, textwrap=True)
                         for line in out_lines],
                      gap=1, items="stretch"),
            h=150, grow=1, fill=True, items="stretch", hbar="auto",
        ),
        gap=6, items="stretch",
    )
    return xt.column(
        xt.text("远程控制", fontsize=24, fontweight="semi_bold"),
        xt.text("共享投放通道、Agent 回连与远端命令（xenthon Fluent 版）。", fontsize=12),
        xt.row(
            xt.column(form, link, gap=10, items="stretch", w=480),
            xt.column(cmd, output,
                      log_view(state.log, height=170, key="remote-log"),
                      gap=10, items="stretch", grow=1, fill=True),
            gap=12, items="stretch", grow=1, fill=True,
        ),
        gap=10, items="stretch", grow=1, p=20,
    )


def shutdown():
    global _HUB
    hub = _HUB
    _HUB = None
    session.set_hub(None)
    session.set_agent(None)
    if hub is not None:
        try:
            hub.stop()
        except Exception:          # noqa: BLE001
            pass


__all__ = ["RemoteState", "init_state", "handle", "view", "shutdown"]
