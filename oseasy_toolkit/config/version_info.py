# -*- coding: utf-8 -*-
"""版本三件套：号、日期、代号（从 app_info 里分出来，好让截图指纹忽略它）。

为什么要单独一个文件：改版本号会让「界面源码指纹」变化，于是 23 张截图全部作废、要重拍
四分钟 —— 可版本号在任何一张截图里都看不见（无窗口管理器的 xvfb 不画标题栏，「关于」框
也不在截图清单里）。分开之后 scripts/shots.py 把本文件排除在指纹外，改版本号不再触发重拍。

注意：文案类常量（USAGE_NOTICE / DISCLAIMER / APP_NAME / 标题模板）仍然留在 app_info.py，
它们会显示在状态栏与关于框里，必须继续参与指纹。
"""

VERSION = "1.49.16"

VERSION_DATE = "2026-12-26"

VERSION_CODENAME = "主 Notebook 自绘页签与切页提速"

__all__ = ["VERSION", "VERSION_DATE", "VERSION_CODENAME"]
