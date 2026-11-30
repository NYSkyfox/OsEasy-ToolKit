# -*- coding: utf-8 -*-
"""GUI 常量：窗口标题与退出契约（页签属性表）。"""
from __future__ import annotations

from oseasy_toolkit.version import __version__

#: 主窗口标题
TITLE = "OsEasy-ToolKit %s — 授权测试专用" % __version__

#: 窗口初始尺寸与最小尺寸
WINDOW_SIZE = "1360x860"
MIN_SIZE = (1180, 720)

#: 退出契约（R36）：页签属性名 → 每个页签都必须实现 shutdown()，停掉自己持有的
#: 服务/线程/定时器。新增页签时同步加进这个元组即可，不要再写 hasattr 探测。
TAB_ATTRS = ("teacher", "student", "mmpc", "liss", "arp", "patch", "oseasy_config",
             "capture", "advanced", "unlock", "other")

#: 页签构造顺序与标题：属性名 → (类, 显示名)
TAB_SPECS = (
    ("teacher", "TeacherTab", "9003 教师"),
    ("student", "StudentTab", "9003 学生"),
    ("mmpc", "Mmpc9030Tab", "9030 命令/Agent"),
    ("liss", "Liss8045Tab", "8045 LissHelper"),
    ("arp", "ArpTab", "ARP 二层"),
    ("patch", "PatchTab", "补丁"),
    ("oseasy_config", "OsConfigTab", "OsEasy 配置"),
    ("capture", "CaptureTab", "抓包"),
    ("advanced", "AdvancedTab", "高级"),
    ("unlock", "UnlockTab", "解锁"),
    ("other", "OtherTab", "其他"),
)

#: 快捷键一览（「帮助 → 快捷键一览」直接读这张表，别再另写一份）
SHORTCUTS = (
    ('Ctrl+S', '保存当前页日志'),
    ('Ctrl+Q', '退出'),
    ('F5', '刷新当前页状态（解锁 / 补丁 / ARP 等页支持）'),
    ('回车', '9030 命令输入框执行；文件树打开选中项'),
    ('↑ / ↓', '9030 命令输入框翻历史'),
    ('Ctrl+A', '扫描对话框全选'),
    ('双击', '扫描列表切换勾选；文件树进入目录'),
)


__all__ = ["TITLE", "WINDOW_SIZE", "MIN_SIZE", "TAB_ATTRS", "TAB_SPECS"]
