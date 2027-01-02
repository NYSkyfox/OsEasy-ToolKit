# -*- coding: utf-8 -*-
"""环境页侧栏的 9030 快捷操作、自定义报文发送（复用 9030 命令目录与发送层）。"""
from __future__ import annotations

from oseasy_toolkit.domain.commands import mmpc9030 as M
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


def quick_actions():
    return list(QUICK_ACTIONS)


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


__all__ = ["SCREEN_CAST_STOP_CMD", "RESTART_STUDENT", "STOP_SCREEN_CAST",
           "QUICK_ACTIONS", "quick_actions", "quick_preset", "run_quick",
           "command_types", "get_command", "send_custom"]
