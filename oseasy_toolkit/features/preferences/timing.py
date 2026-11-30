# -*- coding: utf-8 -*-
"""可调间隔：所有「自动 / 周期」行为的时间参数的**运行时**入口。

登记表（键 / 标签 / 默认值 / 范围 / 说明）住在 config/timings.py —— 那是出厂默认值，
任何层都能安全引用；本模块负责「读出来、校验、存盘、改完立刻生效」这层逻辑：

  * 值存在 prefs.json 的 timing 段，界面在「间隔设置」里改；
  * 读失败 / 越界 / 类型不对 -> 一律回退登记表里的默认值，绝不抛异常；
  * 消费方一律用 get(key) / get_int(key) 取值，能动态生效的每轮重新读。

为什么默认值要搬去第 0 层：写文档、跑测试、打包校验都想在不起 GUI、不碰偏好文件
的前提下拿到这些数字；放在 config 之后任何层都能引用，也不会把偏好读写逻辑拖进去。
"""
from __future__ import annotations

import math

from oseasy_toolkit.config.timings import SECTION, Spec, SPECS  # noqa: F401 - 兼容旧导入
from oseasy_toolkit.features.preferences import settings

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