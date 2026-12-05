# -*- coding: utf-8 -*-
"""解锁：解锁动作表、网络策略块、执行器、循环与 CLI 分组。

从 tests/smoke.py 拆出（1.28.2）：原文件 5027 行塞了 109 个用例，改一处断言
要翻半屏。按主题分开之后单文件只装一个领域的用例，跳转与 review 都变短。
"""
from __future__ import annotations

from __future__ import annotations
import ast
import os
import socket
import subprocess
import sys
import threading
import time

from cases._shared import *  # noqa: F401,F403





def test_unlock_driver_and_engine():
    """键盘解锁：IOCTL 常量对齐驱动 + 循环引擎节奏/放弃策略（假后端，不碰 ctypes）。"""
    from oseasy_toolkit.features.unlock import (MAX_CONSECUTIVE_FAILURES,
                                                MAX_INTERVAL_MS, MIN_INTERVAL_MS,
                                                KeyboardUnlocker, UnlockOptions)
    from oseasy_toolkit.platform.win import keyboard_unlock as kbdunlock

    # 常量必须与 KbFilter.sys 的分发表一致
    assert kbdunlock.IOCTL_RELEASE == 0x000B2008
    assert kbdunlock.IOCTL_DISABLE == 0x000B2004
    assert kbdunlock.IOCTL_SPEC_MASK == 0x000B2048
    assert kbdunlock.SPEC_MASK_BYTES >= 18, kbdunlock.SPEC_MASK_BYTES
    assert kbdunlock.DEVICE_PATH == "\\\\.\\OeKbdFilter", kbdunlock.DEVICE_PATH
    assert "不存在" in kbdunlock.describe_error(2)
    assert "权限" in kbdunlock.describe_error(5)
    # 非 Windows 上调用必须安全返回，不能抛
    if not kbdunlock.is_supported():
        ok, msg = kbdunlock.release_once()
        assert ok is False and msg, (ok, msg)
        ok, msg = kbdunlock.device_available()
        assert ok is False and msg, (ok, msg)

    # 周期校验
    for bad in ("", "abc", str(MIN_INTERVAL_MS - 1), str(MAX_INTERVAL_MS + 1)):
        try:
            UnlockOptions(interval_ms=bad).validated()
        except ValueError:
            pass
        else:
            raise AssertionError("非法周期未被拒: %r" % (bad,))
    assert UnlockOptions(interval_ms=" 400 ").validated().interval_ms == 400
    # 失败后的慢速周期不得小于正常周期
    opt = UnlockOptions(interval_ms=800, slow_interval_ms=100).validated()
    assert opt.slow_interval_ms == 800, opt.slow_interval_ms

    class Fake(object):
        """假后端：记录调用次数，按设定返回成功/失败。"""

        def __init__(self, ok=True, clear_ok=True):
            self.calls = 0
            self.cleared = 0
            self._ok = ok
            self._clear_ok = clear_ok

        def release_once(self):
            self.calls += 1
            return (self._ok, "" if self._ok else "设备不存在")

        def clear_spec_mask(self):
            self.cleared += 1
            return (self._clear_ok, "" if self._clear_ok else "失败")

    # 单次模式：只下发一次
    fake = Fake()
    events = []
    stats = KeyboardUnlocker(fake, UnlockOptions(single_shot=True),
                             on_event=lambda k, d: events.append(k)).run()
    assert fake.calls == 1, fake.calls
    assert stats["ok"] == 1 and stats["reason"] == "single", stats
    assert "done" in events, events

    # 循环模式：跑一会儿再停，stop 后线程必须退出
    fake = Fake()
    loop = KeyboardUnlocker(fake, UnlockOptions(interval_ms=MIN_INTERVAL_MS,
                                               clear_spec=True))
    th = threading.Thread(target=loop.run)
    th.start()
    time.sleep(0.3)
    loop.stop()
    th.join(5)
    assert not th.is_alive(), "解锁循环没有退出"
    assert fake.cleared == 1, fake.cleared
    assert loop.attempts >= 2, loop.attempts
    assert loop.ok == loop.attempts, (loop.ok, loop.attempts)

    # 连续失败：达到上限自行放弃（慢速周期压到最小，避免拖慢冒烟）
    fake = Fake(ok=False)
    stats = KeyboardUnlocker(
        fake, UnlockOptions(interval_ms=MIN_INTERVAL_MS,
                            slow_interval_ms=MIN_INTERVAL_MS)).run()
    assert stats["reason"] == "giving-up", stats
    assert fake.calls == MAX_CONSECUTIVE_FAILURES, fake.calls
    assert stats["failed"] == MAX_CONSECUTIVE_FAILURES, stats



def test_unlock_plan_registry():
    """解锁动作表：四组、顺序稳定、未知键要报、默认勾选不能空。

    页面、CLI、测试共用这张表，它错就三处一起错。
    """
    from oseasy_toolkit.domain import unlock_plan as PLAN

    assert len(PLAN.ACTIONS) == 10, len(PLAN.ACTIONS)
    keys = list(PLAN.ACTION_KEYS)
    assert len(set(keys)) == len(keys), '动作 key 重复'
    assert keys[0] == 'kbd_release' and keys[-1] == 'svc_mmcpt', keys

    groups = [title for title, _items in PLAN.by_group()]
    assert groups == ['输入与桌面', '网络', 'USB', '服务与进阶'], groups

    # 每个动作都要有 hint，页面上不能出现空说明
    for action in PLAN.ACTIONS:
        assert action.hint and len(action.hint) > 8, action.key
        assert action.risk in ('low', 'mid'), action.key

    defaults = PLAN.default_keys()
    assert defaults and set(defaults) <= set(keys), defaults

    assert PLAN.unknown(['kbd_release', 'nope']) == ['nope']
    try:
        PLAN.build(['nope'])
    except KeyError as exc:
        assert 'nope' in str(exc)
    else:
        raise AssertionError('未知动作应抛 KeyError')

    # 传一部分也要按注册表顺序输出
    picked = [a.key for a in PLAN.build(['svc_ssdt', 'kbd_release'])]
    assert picked == ['kbd_release', 'svc_ssdt'], picked




def test_unlock_netlimit_block():
    """OeNetLimit 策略块：布局自洽 + 「整块清零」才算无规则。

    这里锁住 0x533 头 + 两张 120×0x100 表的算术关系，以及「只清两个 disable 位
    不等于放开」这条被静态分析推翻过的旧实现。
    """
    from oseasy_toolkit.platform.win import netlimit_ctl as NET

    assert NET.HEADER_SIZE + 2 * NET.SLOT_COUNT * NET.SLOT_SIZE + 1 == NET.BLOCK_SIZE
    assert NET.TABLE_B_OFFSET == NET.HEADER_SIZE
    assert NET.TABLE_A_OFFSET == NET.TABLE_B_OFFSET + NET.SLOT_COUNT * NET.SLOT_SIZE
    assert NET.IOCTL_GET == 0x122044 and NET.IOCTL_SET == 0x122048

    empty = NET.empty_block()
    assert len(empty) == NET.BLOCK_SIZE and not any(empty)
    assert NET.is_unrestricted(empty)

    info = NET.describe_block(empty)
    assert info['table_a_used'] == 0 and info['table_b_used'] == 0

    # 造一个「清了 disable 位、但表 A 里还有一条规则」的块：仍受限
    block = bytearray(empty)
    block[NET.OFF_DISABLE_INTERNET] = 0
    block[NET.OFF_DISABLE_NET] = 0
    block[NET.TABLE_A_OFFSET + 5] = 0x41
    busy = bytes(block)
    assert not NET.is_unrestricted(busy), '表 A 有规则时不能算放行'
    assert NET.describe_block(busy)['table_a_used'] == 1




def test_unlock_actions_with_fake_backend():
    """执行器：动作能跑、单步异常不拖垮整批、状态体检不抛。"""
    from types import SimpleNamespace

    from oseasy_toolkit.features.unlock import actions

    calls = []

    class FakeKeyboard(object):
        IOCTL_RELEASE = 0x0B2008

        def release_once(self):
            calls.append('kbd')
            return True, '放行'

        def clear_spec_mask(self):
            calls.append('spec')
            return True, '清掩码'

        def device_available(self):
            return True, '通道 ok'

    class FakeNet(object):
        def clear_all(self):
            calls.append('net')
            return True, '已清空', {'before': {'table_a_used': 3},
                                    'after': {'table_a_used': 0}}

        def probe(self):
            return True, '可打开'

    class FakeUsb(object):
        def stop_working(self):
            calls.append('usb')
            return True, '已放行'

        def is_working(self):
            return True, 0, ''

        def reenumerate_storage(self):
            return 2, ''

        def probe(self):
            return True, '可打开'

    class FakeProc(object):
        def stop(self):
            calls.append('procfw')
            return False, '设备不存在'

        def probe(self):
            return False, '打不开'

    class FakeDesktop(object):
        def is_locked(self):
            return True, False, 'Default'

        def switch_to_input_desktop(self):
            calls.append('desk')
            return True, '已切回'

        def cleanup_kbd_alias(self):
            return True, '没有残留'

        def desktop_name(self):
            return True, 'Default', ''

    class FakeScm(object):
        def stop(self, name):
            calls.append('stop:%s' % name)
            return True, '已停止'

        def unload_filter(self, name):
            calls.append('unload:%s' % name)
            return True, '已卸载'

        def query(self, name):
            return True, {'exists': True, 'running': True, 'state': 'RUNNING'}, ''

    backend = SimpleNamespace(keyboard=FakeKeyboard(), netlimit=FakeNet(),
                              usbflt=FakeUsb(), procfw=FakeProc(),
                              desktop=FakeDesktop(), scm=FakeScm())

    single = actions.run_one('kbd_release', backend=backend)
    assert single.ok and single.title == '键盘放行一次', single

    failed = actions.run_one('procfw_stop', backend=backend)
    assert not failed.ok and '设备不存在' in failed.detail, failed

    results = actions.run_many(['kbd_release', 'net_clear', 'usb_stop',
                                'svc_ssdt'], backend=backend)
    assert [r.key for r in results] == ['kbd_release', 'net_clear', 'usb_stop',
                                       'svc_ssdt'], [r.key for r in results]
    assert all(r.ok for r in results), [r for r in results if not r.ok]
    assert 'table' in '' or calls

    rows = actions.survey(backend=backend)
    assert len(rows) == 10 and all(len(row) == 4 for row in rows), rows

    breaker = SimpleNamespace(**vars(backend))

    class _Boom(object):
        def release_once(self):
            raise RuntimeError('驱动炸了')

    breaker.keyboard = _Boom()
    broken = actions.run_one('kbd_release', backend=breaker)
    assert (not broken.ok) and 'RuntimeError' in broken.detail, broken




def test_unlock_cli_surface():
    """unlock 子命令：--list/--status 可用，--run 支持分组与单键。"""
    import argparse

    from oseasy_toolkit.app.cli.parser import build_parser
    from oseasy_toolkit.app.cli.unlock import _expand

    parser = build_parser()
    args = parser.parse_args(['unlock', '--list'])
    assert args.func.__name__ == 'cmd_unlock' and args.list

    args = parser.parse_args(['unlock', '--run', 'net,usb'])
    assert args.run == 'net,usb'

    assert _expand('all') == list(__import__('oseasy_toolkit.domain.unlock_plan',
                                                fromlist=['ACTION_KEYS']).ACTION_KEYS)
    assert _expand('net') == ['net_clear']
    assert _expand('usb') == ['usb_stop', 'usb_reenum']
    assert _expand('kbd_release,svc_ssdt') == ['kbd_release', 'svc_ssdt']
    try:
        _expand('bogus')
    except SystemExit:
        pass
    else:
        raise AssertionError('未知动作应退出')




def test_unlock_loop_runner():
    """循环执行器：周期校验 + 按轮执行 + 无人可用时自动放弃 + 能停。"""
    import threading

    from oseasy_toolkit.features.unlock import loop as LOOP

    assert LOOP.validate_interval('') == 400
    assert LOOP.validate_interval('250') == 250
    for bad in ('abc', '10', '999999', '1.5'):
        try:
            LOOP.validate_interval(bad)
        except ValueError as exc:
            assert '周期' in str(exc), exc
        else:
            raise AssertionError('非法周期未被拦: %r' % (bad,))

    calls = []

    class _Backend(object):
        pass

    from oseasy_toolkit.features.unlock.actions import Result

    def fake_run_many(keys, backend=None, log=None, stop_on_error=False):
        calls.append(list(keys))
        return [Result(key, True, 'ok') for key in keys]

    try:
        runner = LOOP.LoopRunner(['kbd_alias', 'net_clear'], 50, runner=fake_run_many)
        worker = threading.Thread(target=runner.run)
        worker.start()
        for _ in range(40):
            if len(calls) >= 3:
                break
            threading.Event().wait(0.02)
        runner.stop()
        worker.join(5.0)
        assert not worker.is_alive(), '循环未在 stop 后退出'
        assert len(calls) >= 3, calls
        assert all(one == ['kbd_alias', 'net_clear'] for one in calls), calls

        # 全失败要放弃，不能无限打转
        def failing(keys, backend=None, log=None, stop_on_error=False):
            return [Result(key, False, 'boom') for key in keys]

        bad = LOOP.LoopRunner(['kbd_alias'], 50, max_bad_rounds=2, runner=failing)
        stats = bad.run()
        assert stats['reason'] == 'giving-up', stats
        assert stats['rounds'] == 2, stats

        # 空勾选不启动
        empty = LOOP.LoopRunner([], 50)
        stats = empty.run()
        assert stats['reason'] == 'empty' and stats['rounds'] == 0, stats
    finally:
        pass
