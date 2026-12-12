# -*- coding: utf-8 -*-
"""一次性动作的超时与上限（不进偏好设置界面，改这里即可）。

与另外两处数字的分工：
  * config/timings.py —— 会反复发生的间隔，用户可在「间隔设置」里改；
  * core/limits.py    —— 协议层的报文上限（9030 的 1023、8045 的 1024），是逆向结论；
  * 本文件            —— 界面与 IO 的护栏：超时、行数上限、截断长度。
"""

#: 日志面板最多保留行数；超过后从顶部整块裁掉 LOG_TRIM_CHUNK 行
LOG_MAX_LINES = 5000
LOG_TRIM_CHUNK = 500

#: 日志面板默认高度（文本行数）
LOG_PANEL_HEIGHT = 14
#: 子页日志格默认高度（补丁/备份/广播等页里的小日志格）
LOG_SUB_HEIGHT = 8

#: 悬停提示的显示上限；超长说明截断，避免把状态栏挤爆
HINT_MAX_CHARS = 120
#: 鼠标移开后多久把提示条还原成「就绪」（毫秒）
HINT_RESTORE_MS = 1200

#: --shot 截图前的等待（毫秒，等界面画完）与截图后退出的延迟
SHOT_DELAY_MS = 1200
SHOT_EXIT_MS = 200

#: 命令历史保留条数（9030 命令输入框）
CMD_HISTORY_MAX = 200

#: 诊断信息文本里每列的目标宽度（字符宽，CJK 记 2）
DIAGNOSE_LABEL_WIDTH = 22

#: SYSTEM Agent 同时保持的目标数上限。
#: **只管「手工一台台加」这条路**：1.30.2 起「批量连接 / 一键连接全部」不受它约束
#: （共享通道只有一个监听 + 一个脚本服务，每台只多一条连接和一条心跳线程）。
#: 留着它是为了拦住"手抖连了十几台"这种误操作，不是通道容量限制。
AGENT_MAX_TARGETS = 8

#: 退出时并发关目标的**总**等待预算（秒）：每台的 shutdown() 内部要等 BYE 回执
#: （上限 2s），串行关 100 台就是 200 秒冻结；并发后只等这一个总预算。
SHUTDOWN_BUDGET_S = 3.0

__all__ = ["LOG_MAX_LINES", "LOG_TRIM_CHUNK", "LOG_PANEL_HEIGHT", "LOG_SUB_HEIGHT",
           "HINT_MAX_CHARS", "HINT_RESTORE_MS", "SHOT_DELAY_MS", "SHOT_EXIT_MS",
           "CMD_HISTORY_MAX", "DIAGNOSE_LABEL_WIDTH", "AGENT_MAX_TARGETS",
           "SHUTDOWN_BUDGET_S"]
