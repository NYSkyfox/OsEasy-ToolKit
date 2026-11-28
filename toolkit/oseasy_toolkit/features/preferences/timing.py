# -*- coding: utf-8 -*-
"""可调间隔：所有「自动 / 周期」行为的时间参数都在这里登记。

为什么集中管理：以前这些数字散落在十几个模块里（补丁页 2 秒轮询、假教师 3 秒广播、
抓包 5 秒批量上传、解锁 400 毫秒重试……），用户想调一个就得改代码。现在统一成
「名字 -> 默认值 / 单位 / 取值范围 / 说明」的登记表，值存在 prefs.json 的 timing 段，
消费方一律用 get(key) 取值，界面上改完立刻生效（能动态生效的每轮重新读）。

约定：
  * 读失败 / 越界 / 类型不对 -> 一律回退默认值，绝不抛异常（间隔错了不该让功能崩）；
  * 以毫秒为单位的键名以 _ms 结尾，以秒为单位的以 _s 结尾，单位写死在登记表里；
  * 只登记「会反复发生」的间隔，一次性超时不进来（那些是一次调用的参数，不是间隔）。
"""
from __future__ import annotations

import math
from collections import namedtuple

from oseasy_toolkit.features.preferences import settings

#: prefs.json 里的段名
SECTION = "timing"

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
    Spec("unlock.interval_ms", "解锁：按键重试间隔", 400, "ms", 50, 60000,
         "解锁页的默认间隔（页面里仍可临时改）"),
)

_BY_KEY = dict((spec.key, spec) for spec in SPECS)


def all_specs():
    """登记表（界面按这个顺序渲染）。"""
    return SPECS


def spec(key):
    return _BY_KEY.get(key)


def _coerce(spec_obj, value):
    """把任意输入收敛成该键的合法数值；不合法返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    if num < spec_obj.lo or num > spec_obj.hi:
        return None
    return num


def load_section():
    """读取持久化的 timing 段；坏数据当成没有。"""
    raw = settings.get(SECTION, {})
    return dict(raw) if isinstance(raw, dict) else {}


def get(key, default=None):
    """取间隔数值（float）。未配置 / 越界 / 类型不对 -> 用登记表默认值。"""
    spec_obj = _BY_KEY.get(key)
    if spec_obj is None:
        raise KeyError("未登记的间隔: %s" % key)
    stored = load_section().get(key)
    num = _coerce(spec_obj, stored)
    if num is None:
        num = _coerce(spec_obj, spec_obj.default)
    if num is None:
        num = float(default if default is not None else 0)
    return num


def get_int(key):
    """取毫秒类间隔（整数毫秒），四舍五入。"""
    return int(round(get(key)))


def get_ms_seconds(key):
    """取毫秒类间隔并换算成秒（给 time.sleep / socket 超时用）。"""
    return get(key) / 1000.0


def set_value(key, value):
    """写入并持久化。返回 (ok, 说明)；ok=False 时说明是为什么没接受。"""
    spec_obj = _BY_KEY.get(key)
    if spec_obj is None:
        return False, "未登记的间隔: %s" % key
    num = _coerce(spec_obj, value)
    if num is None:
        return False, ("%s 需要 %s 到 %s 之间的数值（当前填的是 %r）"
                       % (spec_obj.label, spec_obj.lo, spec_obj.hi, value))
    data = load_section()
    data[key] = num
    ok = settings.put(SECTION, data)
    return (True, "ok") if ok else (False, "保存失败（偏好文件不可写？）")


def reset(key):
    """恢复单个间隔的默认值（从持久化里删掉）。"""
    data = load_section()
    if key in data:
        del data[key]
        settings.put(SECTION, data)
    return get(key)


def reset_all():
    """恢复全部默认值。"""
    settings.put(SECTION, {})


def snapshot():
    """{key: 当前生效值}，给日志/诊断用。"""
    return dict((spec_obj.key, get(spec_obj.key)) for spec_obj in SPECS)


__all__ = ["SECTION", "Spec", "SPECS", "all_specs", "spec", "get", "get_int",
           "get_ms_seconds", "set_value", "reset", "reset_all", "snapshot"]