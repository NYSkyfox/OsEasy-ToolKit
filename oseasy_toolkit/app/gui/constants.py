# -*- coding: utf-8 -*-
"""GUI 常量：窗口标题与退出契约（页签属性表）。

标题/尺寸/快捷键这些「值」住在 config/ui.py 与 config/app_info.py，这里只是把
它们接到 GUI 上，并保留 TAB_SPECS / TAB_ATTRS 这两张与 GUI 类强耦合的表。
"""
from __future__ import annotations

from oseasy_toolkit.config import app_info, ui

#: 主窗口标题（由 config/app_info.py 的模板拼出）
TITLE = app_info.title()

#: 窗口初始尺寸与最小尺寸
WINDOW_SIZE = ui.WINDOW_SIZE
MIN_SIZE = ui.MIN_SIZE

#: 退出契约（R36）：页签属性名 → 每个页签都必须实现 shutdown()，停掉自己持有的
#: 服务/线程/定时器。新增页签时同步加进这个元组即可，不要再写 hasattr 探测。
TAB_ATTRS = ("home", "teacher", "student", "mmpc", "remote", "liss", "arp", "patch",
             "oseasy_config", "voi", "capture", "advanced", "unlock", "mount", "other")

#: 页签构造顺序与标题：属性名 → (类, 显示名)
TAB_SPECS = (
    ("home", "HomeTab", "首页"),
    ("teacher", "TeacherTab", "9003 教师"),
    ("student", "StudentTab", "9003 学生"),
    ("mmpc", "Mmpc9030Tab", "9030 命令"),
    ("remote", "RemoteTab", "远程控制"),
    ("liss", "Liss8045Tab", "8045 命令"),
    ("arp", "ArpTab", "ARP 二层"),
    ("patch", "PatchTab", "补丁"),
    ("oseasy_config", "OsConfigTab", "OsEasy 配置"),
    ("voi", "VoiTab", "VOI 还原"),
    ("capture", "CaptureTab", "抓包"),
    ("advanced", "AdvancedTab", "高级"),
    ("unlock", "UnlockTab", "解锁"),
    ("mount", "MountTab", "挂载"),
    ("other", "OtherTab", "投屏 / 本机 IP"),
)

#: 快捷键一览（「帮助 → 快捷键一览」直接读这张表，别再另写一份）
SHORTCUTS = ui.SHORTCUTS


__all__ = ["TITLE", "WINDOW_SIZE", "MIN_SIZE", "TAB_ATTRS", "TAB_SPECS", "SHORTCUTS"]
