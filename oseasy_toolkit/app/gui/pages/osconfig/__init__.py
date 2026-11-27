# -*- coding: utf-8 -*-
"""「OsEasy 配置」页包：学生端配置（按官方配置工具的逻辑）+ 退出密码。

    tab.py       页面装配：安装目录、学生端配置分组、退出密码、日志
    password.py  退出密码：读 / 写 core.conf 的 /Password/（原补丁页子页搬来）
"""
from oseasy_toolkit.app.gui.pages.osconfig.tab import OsConfigTab

__all__ = ["OsConfigTab"]