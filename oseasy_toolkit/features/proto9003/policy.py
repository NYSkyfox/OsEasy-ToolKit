# -*- coding: utf-8 -*-
"""9003 行为管控策略（cmd 0x1F4）的业务字段 → CtrlCode 映射。"""
from __future__ import annotations

#: 策略类型位：官方学生端要求 (CtrlCode & 0xBC000000) == 0xBC000000
POLICY_TYPE_BITS = 0xBC000000
BIT_NET_DISABLE = 0x1
BIT_USB_DISABLE = 0x4
BIT_APP_STOP = 0x8
BIT_APP_BLACK = 0x10
BIT_APP_LIMIT_ENABLE = 0x100
BIT_USB_ENABLE = 0x1000
BIT_FBD_ASSETS = 0x10000
BIT_APP_WHITE = 0x100000

NET_MODES = ("不限制", "禁止外网")
APP_MODES = ("不启用", "黑名单模式", "白名单模式", "停止管控")
APP_ACTIONS = ("阻止运行", "允许运行")
USB_MODES = ("不启用", "开启 USB 管控", "停止 USB 管控")
FBD_MODES = ("不启用", "开启外设开关")
PRESETS = ("自定义", "禁止外网", "解除网络限制", "程序黑名单管控",
           "程序白名单管控", "停止应用管控", "开启 USB 管控",
           "停止 USB 管控", "全部解除")
DEFAULT_TIP = "网页已经被拦截，请不要搜索限制内容!"
DEFAULT_APP = r"C:\Windows\System32\notepad.exe"


def signed32(value):
    """把 0xBC... 这样的无符号位模式转成 JSON 里使用的有符号 32 位整数。"""
    value = int(value) & 0xFFFFFFFF
    return value - 0x100000000 if value >= 0x80000000 else value


def compose(net_mode="不限制", app_mode="不启用", usb_mode="不启用",
            fbd_mode="不启用"):
    """业务选项 → (CtrlCode, 中文动作列表)。"""
    ctrl = POLICY_TYPE_BITS
    acts = []
    if net_mode == "禁止外网":
        ctrl |= BIT_NET_DISABLE
        acts.append("禁止外网")
    if app_mode == "黑名单模式":
        ctrl |= BIT_APP_LIMIT_ENABLE | BIT_APP_BLACK
        acts.append("程序黑名单")
    elif app_mode == "白名单模式":
        ctrl |= BIT_APP_LIMIT_ENABLE | BIT_APP_WHITE
        acts.append("程序白名单")
    elif app_mode == "停止管控":
        ctrl |= BIT_APP_STOP
        acts.append("停止应用管控")
    if usb_mode == "开启 USB 管控":
        ctrl |= BIT_USB_ENABLE
        acts.append("开启 USB 管控")
    elif usb_mode == "停止 USB 管控":
        ctrl |= BIT_USB_DISABLE
        acts.append("停止 USB 管控")
    if fbd_mode == "开启外设开关":
        ctrl |= BIT_FBD_ASSETS
        acts.append("外设开关")
    return ctrl, acts


def preset_values(name):
    """常用方案 → 需要回填的业务字段；未知方案返回空字典。"""
    if name == "禁止外网":
        return {"net_mode": "禁止外网"}
    if name == "解除网络限制":
        return {"net_mode": "不限制"}
    if name == "程序黑名单管控":
        return {"app_mode": "黑名单模式"}
    if name == "程序白名单管控":
        return {"app_mode": "白名单模式"}
    if name == "停止应用管控":
        return {"app_mode": "停止管控"}
    if name == "开启 USB 管控":
        return {"usb_mode": "开启 USB 管控"}
    if name == "停止 USB 管控":
        return {"usb_mode": "停止 USB 管控"}
    if name == "全部解除":
        return {"net_mode": "不限制", "app_mode": "不启用",
                "usb_mode": "不启用", "fbd_mode": "不启用"}
    return {}


def apps_from_text(text, action="阻止运行"):
    """每行一个程序路径 → policy_payload 的 apps 数组。"""
    act = "1" if action == "阻止运行" else "0"
    out = []
    for line in (text or "").splitlines():
        line = line.strip().strip('"')
        if line:
            out.append({"app": line, "act": act})
    return out


__all__ = ["POLICY_TYPE_BITS", "NET_MODES", "APP_MODES", "APP_ACTIONS",
           "USB_MODES", "FBD_MODES", "PRESETS", "DEFAULT_TIP",
           "DEFAULT_APP", "signed32", "compose", "preset_values",
           "apps_from_text"]
