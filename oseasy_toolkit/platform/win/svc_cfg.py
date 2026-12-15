# -*- coding: utf-8 -*-
"""服务启动类型：`sc qc` / `sc config` 的最小封装。

为什么单独一个文件：`scm.py` 已经在管状态查询、驱动 stop/start、过滤器卸载，再加启动类型会
把「一次查询」和「一次系统改动」混在一起。这里只做两件小事，而且解析函数是纯函数 —— 真机上
中英文输出的差别只在提示语，字段名一致，所以能离线测。

背景：`VoiClient` 在部分现场被设为 DISABLED，`sc start` 直接返回 1058，抓策略包前的重连
就永远等不到连接。要区分「被禁用」「被关联设备卡住」「没装」，必须先看到启动类型。
"""
from __future__ import annotations

import re

__all__ = ["START_TYPES", "START_ARGS", "start_label", "parse_sc_qc", "query",
           "set_start_type"]

#: `sc qc` 的 START_TYPE 文本 -> 稳定键名
START_TYPES = {
    'BOOT_START': 'boot',
    'SYSTEM_START': 'system',
    'AUTO_START': 'auto',
    'DEMAND_START': 'demand',
    'DISABLED': 'disabled',
}

#: 键名 -> `sc config` 的 start= 参数
START_ARGS = {'boot': 'boot', 'system': 'system', 'auto': 'auto',
              'demand': 'demand', 'disabled': 'disabled'}

#: 键名 -> 中文标签（界面直接用）
_LABELS = {'boot': '引导', 'system': '系统', 'auto': '自动', 'demand': '手动',
           'disabled': '已禁用'}


def start_label(key):
    """键名 -> 中文标签；未知一律「未知」，不猜。"""
    return _LABELS.get(key or '', '未知')


def parse_sc_qc(text):
    """从 `sc qc` 输出取启动类型与二进制路径；没有就留空。"""
    info = {'exists': True, 'start_type': '', 'start_key': '', 'binpath': ''}
    if not text:
        info['exists'] = False
        return info
    upper = text.upper()
    if 'FAILED 1060' in upper or 'DOES NOT EXIST' in upper or '指定的服务未安装' in text:
        info['exists'] = False
        return info
    match = re.search(r'START_TYPE\s*:\s*(\d+)\s+([A-Z_]+)', upper)
    if match:
        info['start_type'] = match.group(2)
        info['start_key'] = START_TYPES.get(match.group(2), '')
    match = re.search(r'BINARY_PATH_NAME\s*:\s*(.+)', text)
    if match:
        info['binpath'] = match.group(1).strip()
    return info


def _default_run():
    from oseasy_toolkit.platform.win import scm
    return scm._run


def query(name, run=None):
    """查启动类型。run 是注入的 (argv) -> (code, out)，默认走 scm._run。"""
    runner = run or _default_run()
    code, out = runner(['sc', 'qc', name])
    info = parse_sc_qc(out)
    if not info['exists']:
        return False, info, (out or '').strip() or '服务不存在'
    ok = code == 0 and bool(info['start_type'] or info['binpath'])
    return ok, info, '' if ok else ((out or '').strip() or 'sc qc 退出码 %d' % code)


def set_start_type(name, kind='demand', run=None):
    """改启动类型。返回 (ok, msg)。

    只在「服务被禁用、抓包前需要它跑起来」时用；调用方负责确认这是用户要的改动。
    """
    arg = START_ARGS.get(str(kind or '').lower())
    if arg is None:
        return False, '不支持的启动类型：%s' % kind
    runner = run or _default_run()
    code, out = runner(['sc', 'config', name, 'start=', arg])
    text = (out or '').strip()
    if code == 0 and 'FAILED' not in text.upper():
        return True, text or '已把 %s 的启动类型改为 %s' % (name, start_label(kind))
    return False, text or ('sc config 退出码 %d' % code)
