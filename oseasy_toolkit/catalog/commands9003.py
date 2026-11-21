# -*- coding: utf-8 -*-
"""9003 快捷命令目录：GUI/CLI 的默认下拉项与载荷构造映射。"""
from __future__ import annotations

# (key, label, cmd, f1, f2, payload_builder)
# payload_builder 名称在 services.teacher.build_payload 中解析。
QUICK_COMMANDS = [
    ("enable", "启用功能 (0x18)", 0x18, 0, 0, "enable"),
    ("identity", "学生身份 (0x06)", 0x06, 0, 0, "identity"),
    ("name-list", "名单 (0x0B)", 0x0B, 1, 0, "name_list"),
    ("reward", "奖励信息 (0x74)", 0x74, 0, 0, "reward"),
    ("autosign", "签到信息 (0x6F)", 0x6F, 0, 0, "autosign"),
    ("config", "会话配置 (0x2D)", 0x2D, 0, 0, "config"),
    ("limit-file", "限制文件大小 (0x1C)", 0x1C, 0, 0, "limit_file"),
    ("policy", "行为管控策略 (0x1F4)", 0x1F4, 0, 0, "policy"),
    ("black-screen", "黑屏肃静 (0x0C)", 0x0C, 0, 0, "black_screen"),
    ("text-message", "文本消息 (0x10)", 0x10, 0, 0, "text"),
    ("remote-cmd", "远程命令 (0x0D)", 0x0D, 0, 0, "remote_cmd"),
    ("keyboard-lock", "键盘锁 (0x70)", 0x70, 0, 0, "keyboard_lock"),
    ("path-request", "路径查询 (0x57)", 0x57, 0, 1, "path_request"),
    ("heartbeat", "心跳 (0x59)", 0x59, 64, 0, "heartbeat"),
    ("screen-jpeg", "屏幕 JPEG (0x2B)", 0x2B, 0, 0, "raw"),
]

QUICK_BY_KEY = {q[0]: q for q in QUICK_COMMANDS}
