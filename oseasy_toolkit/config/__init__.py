# -*- coding: utf-8 -*-
"""工具箱的全部可配置项：一处改，处处生效。

为什么单独开这个包：此前版本号在 version.py、窗口标题在 app/gui/constants.py、
安装目录在 core/ospaths.py、可调间隔在 features/preferences/timing.py、日志配色散在
common/widgets.py —— 想改一句文案得翻四五个文件，而这些文件在分层里高低不同，
改一个值很容易顺手 import 到不该 import 的层。现在把「值」和「逻辑」拆开：值全部
住在本包，逻辑照旧留在原来的层里，只是改成从本包取数。

包结构（每类配置一个文件，新增配置就往对应文件里加）：

    app_info.py   程序基本信息：名称 / 标题 / 作者 / 声明文案（版本号转出到 version_info）
    version_info.py  版本三件套：号 / 日期 / 代号（单独成文件，好让截图指纹忽略它）
    oseasy.py     Os-Easy 教学系统的固有事实：安装目录候选、文件名、服务名、设备路径
    ui.py         界面外观：窗口尺寸、日志配色、字体、主题优先级、状态栏与快捷键文案
    tooltips.py   全部控件的悬停说明（底部提示条显示的就是这里的文字）
    agent.py      SYSTEM Agent 投放默认值：目标端解释器路径、端口、等待、回退策略
    timings.py    可调间隔的「出厂默认值」（运行时可改的值存在 prefs.json）
    limits.py     一次性动作的超时 / 上限 / 阈值（不进偏好设置界面）
    paths.py      本工具自己的输出位置：日志目录、输出目录、缓存目录

使用方式一律写明子模块，不要写 from oseasy_toolkit.config import TITLE 这种扁平写法：

    from oseasy_toolkit.config import app_info
    app_info.title()

这里**不** eager import 子模块：配置是各层都会引用的叶子，谁用谁取，包导入不该
顺手把 7 个模块全拉起来（也让 arch_check 的循环检测保持干净）。

分层约束：本包是第 0 层（见 tools/arch_check.py 的 LAYERS），只允许 import 标准库
与自身的子模块；任何「配置要读环境 / 读注册表」的需求都属于消费方，不属于这里。
"""

__all__ = ["app_info", "version_info", "oseasy", "ui", "tooltips", "timings",
           "limits", "paths", "agent"]
