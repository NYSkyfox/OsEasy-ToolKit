# -*- coding: utf-8 -*-
"""GUI 交互冒烟：需 DISPLAY，配合 xvfb-run 使用。

1.28.2 起本文件只做调度：12 个场景各在自己的模块里（tests/gui/），这里按原先后
顺序依次执行。为什么顺序不能调：有些场景会替换 app.confirm / app._ask 这类全局
替身，后面的场景就靠它们；拆模块时只搬「连续的一段」，先后保持与拆分前一致。
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _path in (os.path.join(ROOT, "tests"), ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)

# 扫描缓存隔离：避免读到开发机上已有的缓存而影响断言
os.environ.setdefault("OSEASY_CACHE_DIR", tempfile.mkdtemp(prefix="oseasy_gui_cache_"))

from oseasy_toolkit.app.gui.app import ToolKitApp  # noqa: E402

from gui import (advanced, agent_batch, agent_connect, agent_files, agent_remote, arp,  # noqa: E402
                 basics, chat, teacher_dialogs, classroom, environment,
                 capture, dpi, home, menu, mount, other, startup, tooltips, unlock,
                 voi, theme, student_features)
from gui._util import SAMPLE, pump, pump_until  # noqa: E402,F401

#: 场景执行顺序 = 拆分前 main() 里的先后（勿调换，理由见模块说明）
SCENES = (
    startup.run,         # 页签按需构建（只建第一页）
    home.run,            # 首页：第一页签 / 后台回填 / 扫描教师机
    environment.run,     # 环境页：第二页签 / 设备列表 / 多网段与教师机缓存
    basics.run,          # 教师/学生、补丁树、9030 预览、内存 patch
    chat.run,            # 伪教师端右侧收发消息栏
    teacher_dialogs.run, # 伪教师端二级弹窗（远程命令/黑屏/行为管控/设置）
    classroom.run,       # 教师端课堂功能区：屏幕广播/演示/点名/考试/电源等
    agent_connect.run,   # Agent 连接 + 1.26.0 布局 + PY 探测
    agent_remote.run,    # 远端分流：页面动作发 CLI / 复杂参数走确认窗
    capture.run,         # 实时抓包
    advanced.run,        # 高级（崩溃载荷）
    dpi.run,             # DPI
    menu.run,            # 菜单与快捷键
    unlock.run,          # 解锁
    other.run,           # 其他页 + 广播直连 + 审查回归
    arp.run,             # ARP
    tooltips.run,        # 悬停说明
    agent_files.run,     # Agent 文件/终端/图标/多页签/多目标
    mount.run,           # 挂载
    voi.run,             # VOI 还原（四子页 + 写入/回滚 + 补丁）
    theme.run,           # 自绘/原生界面主题切换
    student_features.run, # 伪学生端：功能按钮/弹窗/协议交互
    agent_batch.run,     # Agent 批量连接：手工不限 8 台 + 分帧创建
)


def main():
    from contextlib import ExitStack
    from oseasy_toolkit.app.gui.shell.shutdown import shutdown_tabs

    errors = []
    with ExitStack() as cleanup:
        app = ToolKitApp()
        cleanup.callback(app.destroy)
        cleanup.callback(app.grab_watch.stop)
        cleanup.callback(app.bg.stop)
        cleanup.callback(shutdown_tabs, app)
        original = app.report_callback_exception

        def record(kind, exc, tb):
            errors.append(str(exc))
            original(kind, exc, tb)

        app.report_callback_exception = record
        for scene in SCENES:
            scene(app)
    if errors:
        raise RuntimeError("Tk 回调异常：" + "; ".join(errors))
    print("GUI interaction OK: %d scenes" % len(SCENES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
