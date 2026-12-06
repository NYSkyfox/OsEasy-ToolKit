# -*- coding: utf-8 -*-
"""可调间隔的出厂默认值：一张登记表，界面与所有消费方都从这里读顺序与默认值。

分工（重要，别看错文件）：
  * **本文件**是默认值 —— 用户没改过时生效的那份，只在发版时动；
  * features/preferences/timing.py 是运行时那一层 —— 读写 prefs.json、收敛非法值、
    提供 get/get_int/set_value；它 import 本文件，反过来不行（本文件是第 0 层）。

为什么把默认值搬下来：间隔默认值以前住在第 3 层（features），而写文档、写测试、
做打包校验时都想在不起 GUI、不碰偏好文件的前提下拿到这些数字；放在第 0 层后，
任何层都能安全地引用它，也不会把偏好读写逻辑拖进去。

约定：
  * 以毫秒为单位的键名以 _ms 结尾，以秒为单位以 _s 结尾，单位写死在登记表里；
  * 只登记会**反复发生**的间隔，一次性超时去 config/limits.py；
  * 键名一旦发布就不要改名（它同时是 prefs.json 里的键）。
"""

from collections import namedtuple

#: prefs.json 里的段名
SECTION = "timing"

#: (键, 界面标签, 默认值, 单位, 下限, 上限, 说明)
Spec = namedtuple("Spec", "key label default unit lo hi note")

#: 间隔登记表（顺序即界面顺序）
SPECS = (
    Spec("patch.watch_ms", "补丁页：进程状态刷新间隔", 2000, "ms", 200, 60000,
         "勾「自动 Patch」时多久看一次进程，越小越及时、越费 CPU"),
    Spec("patch.progress_hide_ms", "补丁页：进度条自动隐藏", 2500, "ms", 300, 60000,
         "批量任务结束后多久收起进度条"),
    Spec("patch.unlock_step_ms", "补丁页：解锁步骤等待", 500, "ms", 50, 30000,
         "解锁流程里每一步之间的等待（键盘驱动/引擎启停）"),
    Spec("pump.tick_ms", "后台任务泵：回调检查间隔", 120, "ms", 30, 2000,
         "后台线程结果回到界面的节奏，影响所有页面的响应感"),
    Spec("scan.ui_poll_ms", "扫描页：进度刷新间隔", 120, "ms", 50, 5000,
         "扫描跑起来后进度条的刷新频率"),
    Spec("capture.ui_flush_ms", "抓包页：界面刷新间隔", 200, "ms", 50, 5000,
         "抓包时包列表滚动刷新的频率"),
    Spec("student.reconnect_ms", "学生端：接收端重连延迟", 600, "ms", 100, 60000,
         "接收端启动失败后隔多久自动重试"),
    Spec("cast.watch_s", "广播直连：监听轮询间隔", 1.0, "s", 0.1, 30,
         "自动监听广播时多久取一次画面状态"),
    Spec("cast.stall_s", "广播直连：判定广播结束的空档", 8.0, "s", 1, 120,
         "画面停多久算广播结束"),
    Spec("teacher_finder.poll_s", "找教师：recv 轮询粒度", 0.4, "s", 0.05, 5,
         "单次 recv 超时，越小越能及时响应取消"),
    Spec("fake9003.broadcast_s", "假教师：7777 广播周期", 3.0, "s", 0.2, 60,
         "教师端 7777 频道广播的发送间隔（真实客户端约 3 秒）"),
    Spec("fake9003.replay_s", "假教师：帧回放间隔", 0.5, "s", 0.01, 10,
         "夹具帧逐帧重放的间隔"),
    Spec("fake9003.handshake_s", "假教师：握手间隔", 0.05, "s", 0.01, 5,
         "逐个会话握手之间的间隔"),
    Spec("fake9003.heartbeat_s", "假教师：心跳间隔", 5.0, "s", 0.2, 120,
         "9003 控制连接的心跳发送间隔"),
    Spec("capture.upload_s", "抓包上传：批量提交间隔", 5.0, "s", 0.2, 300,
         "远程留证时多久把缓冲的包提交一次"),
    Spec("arp.send_s", "ARP 实验：发送间隔", 2.0, "s", 0.05, 60,
         "二层实验每轮之间的等待"),
    Spec("agent.shot_s", "Agent 概览：远程桌面自动截图间隔", 3.0, "s", 0.5, 120,
         "概览页「远程桌面」多久抓一次；只有当前显示的那台目标在抓，切走就停"),
    Spec("unlock.interval_ms", "解锁：按键重试间隔", 400, "ms", 50, 60000,
         "解锁页的默认间隔（页面里仍可临时改）"),
    Spec("hint.restore_ms", "底部提示条：悬停说明还原延迟", 1200, "ms", 100, 30000,
         "鼠标移开控件后，底部提示条多久变回「就绪」"),
)

#: 键 -> Spec
BY_KEY = dict((spec.key, spec) for spec in SPECS)

__all__ = ["SECTION", "Spec", "SPECS", "BY_KEY"]
