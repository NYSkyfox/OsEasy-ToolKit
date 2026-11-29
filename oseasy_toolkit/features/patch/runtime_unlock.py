# -*- coding: utf-8 -*-
'''USB 与网络限制的运行时解除（薄封装，真正的实现在 platform.win）。

保留这两个函数名是因为 CLI 的 `patch --usb-unlock / --net-unlock` 与旧脚本还在用；
具体步骤已经搬到 `platform.win.usbflt_ctl` / `platform.win.netlimit_ctl`，
GUI 的解锁页也走同一套，避免同一件事有两套相反实现。

⚠️ 历史勘误：本文件早期版本把「网络解除」实现成「清 +0x3F/+0x40 两个字节」。
静态分析（reports/drivers/30_KERNEL_USB_NET_MISC.md）证明这两位是**选表开关**，
清 0 会切到表 A 并按表 A 做 DROP —— 等于继续受限。现在改为整块 0xF534 清零。
'''
from __future__ import annotations

import time

from oseasy_toolkit.platform.win import netlimit_ctl, usbflt_ctl
from oseasy_toolkit.platform.win import drv_ctl

#: 解锁步骤等待的兜底值（秒）；实际取「间隔设置」里的 patch.unlock_step_ms
_STEP_FALLBACK = 0.5


def _step_seconds(multiplier=1):
    '''一步之间的等待秒数：patch.unlock_step_ms / 1000 × multiplier。'''
    try:
        from oseasy_toolkit.features.preferences import timing
        return timing.get('patch.unlock_step_ms') / 1000.0 * multiplier
    except Exception:            # noqa: BLE001 - 配置坏了也要能解锁
        return _STEP_FALLBACK * multiplier


def usb_unlock_full(log_func):
    '''完整 USB 解锁：关管控 → 回读状态 → 需要时重枚举 USB 存储。'''
    log_func('===== USB 解锁开始 =====', 'head')

    if not drv_ctl.supported():
        log_func('  [错误] 非 Windows 平台，无法打开内核设备。', 'err')
        return False

    ok, msg = usbflt_ctl.stop_working()
    if not ok:
        log_func('  [失败] %s' % msg, 'err')
        return False
    log_func('  [OK] %s' % msg, 'done')

    time.sleep(_step_seconds())
    ok2, value, msg2 = usbflt_ctl.is_working()
    if not ok2:
        log_func('  [警告] 状态查询失败：%s（停管控可能已生效）' % msg2, 'warn')
    elif value == 0:
        log_func('  [OK] 驱动状态 = 0（已停止拦截）', 'done')
    else:
        log_func('  [异常] 驱动状态 = %d，重试一次…' % value, 'err')
        time.sleep(_step_seconds(2))
        ok3, msg3 = usbflt_ctl.stop_working()
        if ok3:
            log_func('  [OK] 重试成功', 'done')
        else:
            log_func('  [失败] %s' % msg3, 'err')

    log_func('  → 正在重新枚举 USB 存储设备…', 'info')
    time.sleep(_step_seconds(2))
    count, msg4 = usbflt_ctl.reenumerate_storage()
    if count > 0:
        log_func('  [OK] 已重新枚举 %d 个 USB 存储设备节点' % count, 'done')
    elif msg4:
        log_func('  [失败] USB 存储设备重枚举失败：%s' % msg4, 'err')
    else:
        log_func('  [信息] 未检测到 USBSTOR 设备（U 盘未插入？）', 'info')

    log_func('===== USB 解锁完成，请尝试使用 U 盘 =====', 'head')
    return True


def net_enable_full(log_func):
    '''完整网络解除：把 OeNetLimit 策略块整块清 0，然后回读验证。'''
    log_func('===== 网络解锁开始 =====', 'head')

    if not drv_ctl.supported():
        log_func('  [错误] 非 Windows 平台，无法打开内核设备。', 'err')
        return False

    ok, msg, detail = netlimit_ctl.clear_all()
    before = (detail or {}).get('before') or {}
    after = (detail or {}).get('after') or {}
    if before:
        log_func('  当前策略：disableInternet=%s, disableNet=%s, 表A %s 槽 / 表B %s 槽'
                 % (before.get('disable_internet'), before.get('disable_net'),
                    before.get('table_a_used'), before.get('table_b_used')), 'info')
    if not ok:
        log_func('  [失败] %s' % msg, 'err')
        return False
    log_func('  [OK] %s' % msg, 'done')
    if after:
        log_func('  回读：表A %s 槽 / 表B %s 槽（0 槽 = 没有任何规则）'
                 % (after.get('table_a_used'), after.get('table_b_used')), 'done')
    log_func('===== 网络解锁完成，请测试上网 =====', 'head')
    return True
