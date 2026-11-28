# -*- coding: utf-8 -*-
"""「OsEasy 配置」页包：学生端配置（按官方配置工具的逻辑）+ 学生端密码。

    tab.py       页面装配：安装目录 + 两个子页（配置 / 服务）+ 共用日志
    network.py   「网络」分组：自动检测 / 手动设置 两行互斥单选
    form.py      其余分组：按 schema 的字段表生成控件
    password.py  学生端密码：读 / 写 core.conf 的 /Password/（原补丁页子页搬来）
"""
from oseasy_toolkit.app.gui.pages.oseasy_config.tab import OsConfigTab

__all__ = ["OsConfigTab"]