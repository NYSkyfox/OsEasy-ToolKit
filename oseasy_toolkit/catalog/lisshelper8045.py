# -*- coding: utf-8 -*-
"""LissHelper UDP 8045 命令目录（6 条，定长精确匹配，无认证）。

字段: type/desc/risk/fields/replies；fields 为 dict 列表
{"name", "type", "default", "hint", "required"}，
type ∈ str/int/bool/choice（choice 另带 "choices"）。
"""
from __future__ import annotations

COMMANDS = [
    {
        "type": "check-liss-sdk",
        "desc": "探测 LISSClientSDK.dll 是否可加载（回包 success / failed）",
        "risk": "低",
        "replies": True,
        "fields": []
    },
    {
        "type": "can-broadcast",
        "desc": "询问当前是否允许屏幕广播（无 SDK 时恒 success）",
        "risk": "低",
        "replies": True,
        "fields": []
    },
    {
        "type": "support-use-device-control",
        "desc": "上报/查询四个维度（网络流量/网络/设备/进程）的管控支持位",
        "risk": "低",
        "replies": True,
        "fields": [
            {
                "name": "networktraffic",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "网络流量管控维度"
            },
            {
                "name": "network",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "网络管控维度"
            },
            {
                "name": "device",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "设备（USB 等）维度"
            },
            {
                "name": "process",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "进程/应用维度"
            }
        ]
    },
    {
        "type": "stop-device-control",
        "desc": "请求 LISS 停止对应维度管控（回包恒 success，不代表真的停了）",
        "risk": "中",
        "replies": True,
        "fields": [
            {
                "name": "stopnetworktraffic",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "停止网络流量管控"
            },
            {
                "name": "stopnetwork",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "停止网络管控"
            },
            {
                "name": "stopdevice",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "停止设备管控"
            },
            {
                "name": "stopprocess",
                "type": "bool",
                "default": True,
                "required": False,
                "hint": "停止进程/应用管控"
            }
        ]
    },
    {
        "type": "send-broadcast-type",
        "desc": "通知 SDK 广播类型/起停（无回包；无 SDK 时仅记日志）",
        "risk": "中",
        "replies": False,
        "fields": [
            {
                "name": "broadcasttype",
                "type": "choice",
                "default": "closeall",
                "required": False,
                "hint": "广播类型（未知类型会复用上一次的码）",
                "choices": [
                    "closeall",
                    "pmgb-full",
                    "pmgb-rect",
                    "pmgb-window",
                    "yygb",
                    "xsys",
                    "hpsj"
                ]
            },
            {
                "name": "start",
                "type": "bool",
                "default": False,
                "required": False,
                "hint": "true=开始 / false=结束"
            }
        ]
    },
    {
        "type": "start-lissNet",
        "desc": "启动 LISS 网络监控/嗅探器（无回包；无 SDK 时会拉起本机进程）",
        "risk": "中",
        "replies": False,
        "fields": [
            {
                "name": "ip",
                "type": "str",
                "default": "127.0.0.1",
                "required": True,
                "hint": "传给 SDK / 嗅探器命令行的 IP"
            },
            {
                "name": "mac",
                "type": "str",
                "default": "",
                "required": False,
                "hint": "MAC（可空）"
            },
            {
                "name": "filepath",
                "type": "str",
                "default": "",
                "required": False,
                "hint": "关键词库/输出路径（可空）"
            }
        ]
    }
]

CMD_BY_TYPE = {c["type"]: c for c in COMMANDS}
REPLY_COMMANDS = [c["type"] for c in COMMANDS if c.get("replies")]


def get(type_name):
    return CMD_BY_TYPE.get(type_name)
