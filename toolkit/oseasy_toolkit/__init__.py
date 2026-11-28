# -*- coding: utf-8 -*-
"""OsEasy-ToolKit：Os-Easy 教学系统协议研究 / 资产自检工具箱。

分层（只允许自上而下依赖，见 tools/arch_check.py）::

    app/        装配层：CLI 与 GUI（唯一允许 print / tkinter 的层）
    features/   功能域：会话对象与业务流程（日志走回调，不打印）
    domain/     业务模型：命令元数据与纯逻辑（无 IO）
    core/       纯函数与传输：协议编解码、TLV、地址解析、UDP 总线
    platform/   平台能力（Windows API / Linux netns）
    reporting/  表现辅助：日志适配、表格、JSON 输出
    regress/    回归编排（脚本性质）
"""

from .version import __version__  # noqa: F401
