# -*- coding: utf-8 -*-
"""补丁页的运行时工具子页包：一个页面对应一个文件。

    backup.py       备份管理（.bak 清单 / 回滚 / 删除）
    password.py     core.conf 密码（读取明文 / 设置新密码）
    fake_screen.py  假截图（文件模式 / 内存模式）
    broadcast.py    广播窗口化（MultiClient.exe 套用/校验/回滚）
    files_io.py     共用的整份读写（read_bytes）

USB/网络运行时解锁已移到「解锁」页（pages/unlock.py）。
"""
from oseasy_toolkit.app.gui.pages.patch.tools.backup import BackupPage
from oseasy_toolkit.app.gui.pages.patch.tools.broadcast import BroadcastPage
from oseasy_toolkit.app.gui.pages.patch.tools.fake_screen import FakeScreenPage
from oseasy_toolkit.app.gui.pages.patch.tools.password import PasswordPage

__all__ = ["BackupPage", "PasswordPage", "FakeScreenPage", "BroadcastPage"]