# -*- coding: utf-8 -*-
"""GUI 页面包（原 tabs）：主页面平铺在根，含子页面的页建同名子文件夹。

    根目录（主页面）    teacher / student（9003）· liss8045 · arp · capture
                        advanced · unlock · mount · other · base_udp（9030/8045 共用三栏基类）
    mmpc9030/           含子页面：pane（命令页）+ agent（Agent 页）+ tab（装配容器）
    patch/              含子页面：tab（外壳）+ files + memory + tools
"""
from oseasy_toolkit.app.gui.pages.teacher import TeacherTab
from oseasy_toolkit.app.gui.pages.student import StudentTab
from oseasy_toolkit.app.gui.pages.liss8045 import Liss8045Tab
from oseasy_toolkit.app.gui.pages.arp import ArpTab
from oseasy_toolkit.app.gui.pages.capture import CaptureTab
from oseasy_toolkit.app.gui.pages.advanced import AdvancedTab
from oseasy_toolkit.app.gui.pages.unlock import UnlockTab
from oseasy_toolkit.app.gui.pages.mount import MountTab
from oseasy_toolkit.app.gui.pages.other import OtherTab
from oseasy_toolkit.app.gui.pages.mmpc9030 import Mmpc9030Tab
from oseasy_toolkit.app.gui.pages.patch import PatchTab
from oseasy_toolkit.app.gui.pages.oseasy_config import OsConfigTab

__all__ = ["TeacherTab", "StudentTab", "Mmpc9030Tab", "Liss8045Tab", "ArpTab",
           "PatchTab", "OsConfigTab", "CaptureTab", "AdvancedTab", "UnlockTab",
           "MountTab", "OtherTab"]
