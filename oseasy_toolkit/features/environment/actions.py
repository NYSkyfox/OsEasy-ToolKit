# -*- coding: utf-8 -*-
"""环境页侧栏的 9030 快捷操作、自定义报文发送（复用 9030 命令目录与发送层）。"""
from __future__ import annotations

from oseasy_toolkit.domain.commands import mmpc9030 as M
from oseasy_toolkit.domain import crashpayload as CP
from oseasy_toolkit.features.crash import CrashEngine, CrashOptions, SourceAddress
from oseasy_toolkit.features.scan.probe import probe_mmpc
from oseasy_toolkit.features.udp import mmpc9030 as S

#: 停止并移除屏幕广播的 SYSTEM 命令。
#: 目标机可能被 Student.exe 重新拉起 MultiClient，所以循环杀并改名，
#: 直到源文件确实消失（改名成功）才退出；开头和结尾都杀 ScreenRender。
SCREEN_CAST_STOP_CMD = (
    "taskkill /F /IM ScreenRender.exe >nul 2>&1 & "
    "taskkill /F /IM MultiClient.exe >nul 2>&1 & "
    "for /L %%i in (1,1,10) do @("
    "taskkill /F /IM MultiClient.exe >nul 2>&1 & "
    "move /Y MultiClient.exe MultiClient.exe.bak >nul 2>&1 & "
    "if not exist MultiClient.exe exit /B 0 & "
    "ping -n 2 -w 100 127.0.0.1 >nul) & "
    "taskkill /F /IM ScreenRender.exe >nul 2>&1"
)

RESTART_STUDENT = {
    "key": "restart-student",
    "name": "重启学生端",
    "desc": "quit-daemon（关闭守护）→ kill-student（终止 Student.exe）→ daemon（重新拉起并保护）",
    "risk": "高",
    "gap": 0.8,
    "confirm": "将依次发送：\n  1) quit-daemon（关闭学生端守护）\n"
               "  2) kill-student（终止 Student.exe）\n"
               "  3) daemon（重新拉起并保护 Student.exe）\n\n确定重启学生端？",
    "steps": [{"type": "quit-daemon"}, {"type": "kill-student"},
              {"type": "daemon"}],
}

STOP_SCREEN_CAST = {
    "key": "stop-screen-cast",
    "name": "停止移除屏幕广播",
    "desc": "quit-daemon → killallproc 循环杀 MultiClient 并改名为 .bak，再杀 ScreenRender",
    "risk": "高",
    "gap": 0.8,
    "confirm": "将依次发送：\n  1) quit-daemon（关闭学生端守护/保护）\n"
               "  2) killallproc：循环杀 MultiClient.exe 并改名为 "
               "MultiClient.exe.bak，最多 10 次；同时杀死 ScreenRender.exe\n\n"
               "MultiClient 可能被 Student.exe 反复拉起，命令会在改名成功"
               "（MultiClient.exe 源文件消失）后才退出。\n\n确定停止并移除屏幕广播？",
    "steps": [{"type": "quit-daemon"},
              {"type": "killallproc", "cmd3": SCREEN_CAST_STOP_CMD}],
}

#: (key, 界面按钮文字)。顺序即侧栏显示顺序。
QUICK_ACTIONS = (
    ("exit-student", "退出学生端"),
    ("restart-student", "重启学生端"),
    ("stop-net-control", "停止网络管控"),
    ("stop-screen-cast", "停止移除屏幕广播"),
)

#: 教师机的两个快捷操作（不是 9030 预设：崩溃连接走 9003，关闭教师端走 9030 killallproc）
TEACHER_ACTIONS = (
    ("crash-teacher", "崩溃连接"),
    ("exit-teacher", "关闭教师端"),
)


def quick_actions():
    return list(QUICK_ACTIONS)


def teacher_actions():
    return list(TEACHER_ACTIONS)


def quick_preset(key):
    if key == "restart-student":
        return RESTART_STUDENT
    if key == "stop-screen-cast":
        return STOP_SCREEN_CAST
    return M.preset(key)


def run_quick(host, key, stop_event=None, on_step=None, timeout=1.5):
    """按快捷组合发 9030 报文；返回 [(step, result), ...]。"""
    preset = quick_preset(key)
    if preset is None:
        raise ValueError("未知快捷操作: %s" % key)
    return S.run_preset(preset, host, port=S.UDP_PORT, timeout=timeout,
                        stop_event=stop_event, on_step=on_step)


def command_types():
    return tuple(cmd["type"] for cmd in M.COMMANDS)


def get_command(type_name):
    return M.get(type_name)


def send_custom(host, type_name, values, timeout=1.5):
    """发送一条自定义 9030 报文（字段按目录定义校验/转换）。"""
    cmd = M.get(type_name)
    if cmd is None:
        raise ValueError("未知 9030 报文: %s" % type_name)
    obj = S.build_payload(cmd, values)
    ok, _size, msg = S.check_payload(obj)
    if not ok:
        raise ValueError(msg)
    return S.send_one(host, S.UDP_PORT, obj, timeout=timeout,
                      want_reply=bool(cmd.get("replies")), drain=False)


def _emit(on_event, kind, data):
    if on_event is None:
        return
    try:
        on_event(kind, data)
    except Exception:            # noqa: BLE001 - 回调失败不能中断崩溃流程
        pass


def run_crash_teacher(host, on_event=None, auto_source=True, source_factory=None):
    """崩溃教师端：与「高级」页「开始崩溃」同一套 CrashEngine 逻辑。"""
    opts = CrashOptions(host=host, port=CP.DEFAULT_PORT).validated()
    engine = CrashEngine(opts, on_event=on_event)
    source = None
    if auto_source:
        source = (source_factory or SourceAddress)(
            ip=opts.src_ip,
            on_log=lambda text, tag="info": _emit(on_event, "log", (text, tag)))
    try:
        if source is not None:
            ok, ip, reason = source.ensure()
            if ok:
                opts.src_ip = ip
                _emit(on_event, "log",
                      ("临时地址就绪：%s（%s）" % (ip, reason[:120]), "done"))
            else:
                opts.src_ip = ""
                _emit(on_event, "log",
                      ("临时地址不可用（%s），改用本机地址发送" % reason[:160],
                       "warn"))
        return engine.run()
    finally:
        if source is not None:
            ok, reason = source.release()
            _emit(on_event, "log",
                  ("临时地址清理：%s" % reason[:160],
                   "info" if ok else "err"))


def close_teacher(host, timeout=1.5):
    """9030 killallproc：以 SYSTEM 执行 taskkill /F /IM Teacher.exe。"""
    res = S.deploy_agent_cmd3(host, "taskkill /F /IM Teacher.exe", timeout=timeout)
    return res, S.deploy_blocker(host, res)


def probe_local(host, timeout=0.4):
    """本机 MMPC 9030 探测；无回包视为 MMPC 服务未启动。"""
    try:
        return probe_mmpc(host or "127.0.0.1", S.UDP_PORT, timeout=timeout)
    except Exception:            # noqa: BLE001 - 探测失败按不可达处理
        return None


__all__ = ["SCREEN_CAST_STOP_CMD", "RESTART_STUDENT", "STOP_SCREEN_CAST",
           "QUICK_ACTIONS", "TEACHER_ACTIONS", "quick_actions",
           "teacher_actions", "quick_preset", "run_quick", "run_crash_teacher",
           "close_teacher", "probe_local", "command_types", "get_command",
           "send_custom"]
