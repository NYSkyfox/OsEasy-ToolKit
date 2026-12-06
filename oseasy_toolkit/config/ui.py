# -*- coding: utf-8 -*-
"""界面外观与固定文案：窗口尺寸、配色、字体、主题优先级、状态栏文案。

只放「值」。怎么用这些值（ttk.Style 怎么配、Label 怎么摆）留在 app/gui 里，
这样改颜色/改尺寸不用碰逻辑代码，也不会把 tkinter 拖进低层。
"""

#: 主窗口初始尺寸与最小尺寸
WINDOW_SIZE = "1360x860"
MIN_SIZE = (1180, 720)

#: ttk 主题优先级（从前往后取第一个存在的）
THEME_PRIORITY = ("vista", "winnative", "clam", "alt", "default")

#: Windows 原生主题下优先使用的中文字体族
UI_FAMILY_WINDOWS = "Microsoft YaHei UI"

#: 基础字号（pt）
BASE_FONT_SIZE = 9

#: 等宽字体候选（日志/终端用；逐个探测，取第一个存在的）
MONO_FAMILIES = ("Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Courier New")

#: 日志面板背景（浅灰，比纯白柔和）
LOG_BACKGROUND = "#fbfbfb"

#: 日志分级配色：tag -> 文本选项（font 由 LogPanel 运行时按真实族名补）
LOG_TAGS = {
    "info": {"foreground": "#1f4e79"},
    "done": {"foreground": "#1e7b34"},
    "warn": {"foreground": "#b26a00"},
    "err": {"foreground": "#b00020"},
    "head": {"foreground": "#333333"},
    "dim": {"foreground": "#666666"},
}

#: 通用前景色（说明文字 / 次要信息 / 警示）
COLOR_MUTED = "#666666"
COLOR_NOTICE = "#b26a00"
COLOR_STRONG = "#333333"

#: 底部提示条：空闲时的文字（环境信息单独占中段，别在这里重复一遍）
STATUS_IDLE_TEXT = "就绪"

#: 底部提示条中段：运行环境（主题 / Python 版本）
STATUS_ENV_TEMPLATE = "主题 {theme} · Python {python}"

#: 底部提示条在悬停时的前缀（让人一眼分清这是「说明」不是状态）
HINT_PREFIX = "提示："

#: 快捷键一览（帮助菜单直接读这张表，别在别处再写一份）
SHORTCUTS = (
    ("Ctrl+S", "保存全部日志（各页日志打成一个 zip）"),
    ("Ctrl+Q", "退出"),
    ("F5", "刷新当前页状态（解锁 / 补丁 / ARP 等页支持）"),
    ("回车", "9030 命令输入框执行；文件树打开选中项"),
    ("↑ / ↓", "9030 命令输入框翻历史"),
    ("Ctrl+A", "扫描对话框全选"),
    ("双击", "扫描列表切换勾选；文件树进入目录"),
)

__all__ = ["WINDOW_SIZE", "MIN_SIZE", "THEME_PRIORITY", "UI_FAMILY_WINDOWS",
           "BASE_FONT_SIZE", "MONO_FAMILIES", "LOG_BACKGROUND", "LOG_TAGS",
           "COLOR_MUTED", "COLOR_NOTICE", "COLOR_STRONG", "STATUS_IDLE_TEXT",
           "STATUS_ENV_TEMPLATE", "HINT_PREFIX", "SHORTCUTS"]