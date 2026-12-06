# -*- coding: utf-8 -*-
"""程序基本信息：名称、标题、版本、日期、作者、声明文案。

单一来源约定：
  * 版本号只写在本文件的 VERSION 里，oseasy_toolkit/version.py 反向 re-export，
    保持 `from oseasy_toolkit.version import __version__` 这类老写法继续可用；
  * 窗口标题由 TITLE_TEMPLATE 拼出，占位符 {name}/{version}；
  * 面向用户的法律/免责文案也在这里，避免同一句话在关于框与 README 里各写一份。
"""

# 版本三件套住在 version_info.py：改了它不该让 23 张截图全作废（理由见那个文件）
from oseasy_toolkit.config.version_info import (VERSION, VERSION_CODENAME,
                                               VERSION_DATE)

#: 产品名（英文，程序识别名；不要带空格）
APP_NAME = "OsEasy-ToolKit"

#: 中文名（界面/文档里给人看）
APP_NAME_CN = "OsEasy 教学系统工具箱"

#: 作者 / 维护者
AUTHOR = "NYskyfox"

#: 项目主页（诊断信息与关于框里展示）
PROJECT_URL = "https://github.com/NYskyfox/Os-Easy"

#: 最低 Python 版本（README 与自检提示都要用）
PYTHON_MIN = (3, 8)

#: 窗口标题模板：{name} {version}
TITLE_TEMPLATE = "{name} {version} — 授权测试专用"

#: 关于框署名行模板
CREDIT_TEMPLATE = "{name} {version}（{date}）· {author}"

#: 用途声明：只允许对自有或已获授权的资产使用（状态栏右侧、关于框、README 同一句）
USAGE_NOTICE = "仅限自有/授权资产"

#: 免责声明全文（关于框的说明文字）
DISCLAIMER = (
    "本工具用于 Os-Easy 教学系统的运维诊断与授权测试。"
    "请仅对自有或已获书面授权的设备与网络使用；"
    "在他人资产上使用可能造成教学中断与数据损坏，后果由使用者自负。"
)


def title():
    """主窗口标题。"""
    return TITLE_TEMPLATE.format(name=APP_NAME, version=VERSION)


def credit():
    """关于框的署名行。"""
    return CREDIT_TEMPLATE.format(name=APP_NAME, version=VERSION,
                                  date=VERSION_DATE, author=AUTHOR)


def version_tuple():
    """(1, 22, 4) 形式，便于比较。非数字后缀忽略。"""
    parts = []
    for chunk in VERSION.split("."):
        digits = "".join(ch for ch in chunk if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


__all__ = ["APP_NAME", "APP_NAME_CN", "VERSION", "VERSION_DATE", "VERSION_CODENAME",
           "AUTHOR", "PROJECT_URL", "PYTHON_MIN", "TITLE_TEMPLATE", "CREDIT_TEMPLATE",
           "USAGE_NOTICE", "DISCLAIMER", "title", "credit", "version_tuple"]