# -*- coding: utf-8 -*-
"""「OsEasy 配置」页包：学生端配置（按官方配置工具的逻辑）+ 学生端密码。

    tab.py         外层页：安装目录 + Notebook + 共用日志（只做容器）
    core_config.py 子页「配置」：11 个键 + 学生端密码
    service.py     子页「服务」：MMPC 服务状态/重启 + 结束学生端进程 + 本机角色
    network.py     「网络」分组：自动检测 / 手动设置 两行互斥单选
    form.py        其余分组：按 schema 的字段表生成控件
    password.py    学生端密码：读 / 写 core.conf 的 /Password/（原补丁页子页搬来）
"""
from oseasy_toolkit.app.gui.pages.oseasy_config.tab import OsConfigTab

__all__ = ["OsConfigTab"]