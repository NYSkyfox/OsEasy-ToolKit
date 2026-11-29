# -*- coding: utf-8 -*-
'''解锁动作的执行器：把 domain 的动作表接到平台能力上。

设计要点：

- 每个动作是一个返回 Result 的小函数，不共享状态，出错只影响自己；
- 平台模块通过 backend 注入（默认是真实模块），测试用假后端，不需要 Windows；
- survey() 给出「本机现在是什么状况」，页面用它渲染可用性标记。
'''
from __future__ import annotations

from oseasy_toolkit.domain import unlock_plan

__all__ = ["Result", "default_backend", "run_one", "run_many", "survey"]


class Result(object):
    '''一个动作的执行结果。'''

    def __init__(self, key, ok, detail="", title=None, skipped=False):
        self.key = key
        self.ok = bool(ok)
        self.detail = detail
        self.skipped = skipped
        try:
            self.title = title or unlock_plan.get(key).title
        except KeyError:
            self.title = title or key

    def __repr__(self):
        return "<Result %s %s %s>" % (self.key, "ok" if self.ok else "fail",
                                       self.detail[:40])


def default_backend():
    '''真实平台后端。放在函数里 import，非 Windows 上也能 import 本模块。'''
    from types import SimpleNamespace

    from oseasy_toolkit.platform.win import (desktop_unlock, keyboard_unlock,
                                             netlimit_ctl, procfw_ctl, scm,
                                             usbflt_ctl)

    return SimpleNamespace(keyboard=keyboard_unlock, netlimit=netlimit_ctl,
                           usbflt=usbflt_ctl, procfw=procfw_ctl,
                           desktop=desktop_unlock, scm=scm)


# ---------------------------------------------------------------- 动作实现
def _kbd_release(be):
    ok, msg = be.keyboard.release_once()
    return ok, msg or "已下发键盘放行"


def _kbd_clear_spec(be):
    ok, msg = be.keyboard.clear_spec_mask()
    return ok, msg or "已清空特殊键掩码"


def _desk_unlock(be):
    ok, locked, name = be.desktop.is_locked()
    prefix = ""
    if ok and locked:
        prefix = "当前在锁定桌面「%s」，" % name
    elif ok and name:
        prefix = "当前桌面「%s」，" % name
    ok2, msg = be.desktop.switch_to_input_desktop()
    return (ok2 and ok), prefix + msg


def _kbd_alias(be):
    return be.desktop.cleanup_kbd_alias()


def _net_clear(be):
    ok, msg, detail = be.netlimit.clear_all()
    before = (detail or {}).get("before") or {}
    after = (detail or {}).get("after") or {}
    if before and after:
        msg = "%s（表A %d→%d 槽有规则）" % (msg, before.get("table_a_used", 0),
                                            after.get("table_a_used", 0))
    return ok, msg


def _usb_stop(be):
    ok, msg = be.usbflt.stop_working()
    if not ok:
        return False, msg
    ok2, value, msg2 = be.usbflt.is_working()
    if ok2 and value == 0:
        return True, "%s，回读状态=0（已放行）" % msg
    if ok2:
        return False, "%s，但回读状态=%s" % (msg, value)
    return True, "%s（回读失败：%s）" % (msg, msg2)


def _usb_reenum(be):
    count, msg = be.usbflt.reenumerate_storage()
    if msg:
        return False, msg
    if count == 0:
        return True, "没有需要重新枚举的 USB 存储设备"
    return True, "已重新枚举 %d 个设备节点" % count


def _procfw_stop(be):
    return be.procfw.stop()


def _svc_ssdt(be):
    return be.scm.stop("ssdtTookit")


def _svc_mmcpt(be):
    return be.scm.unload_filter("mmcprotect")


_HANDLERS = {
    "kbd_release": _kbd_release,
    "kbd_clear_spec": _kbd_clear_spec,
    "desk_unlock": _desk_unlock,
    "kbd_alias": _kbd_alias,
    "net_clear": _net_clear,
    "usb_stop": _usb_stop,
    "usb_reenum": _usb_reenum,
    "procfw_stop": _procfw_stop,
    "svc_ssdt": _svc_ssdt,
    "svc_mmcpt": _svc_mmcpt,
}


# ---------------------------------------------------------------- 对外
def run_one(key, backend=None, log=None):
    '''执行一个动作。返回 Result；不抛异常（异常折叠成失败结果）。'''
    handler = _HANDLERS.get(key)
    if handler is None:
        return Result(key, False, "没有对应的执行器")
    try:
        outcome = handler(backend or default_backend())
    except Exception as exc:                   # noqa: BLE001 - 单步失败不拖垮整批
        return Result(key, False, "%s: %s" % (type(exc).__name__, exc))
    if isinstance(outcome, tuple):
        ok = bool(outcome[0])
        detail = outcome[1] if len(outcome) > 1 else ""
    else:
        ok = bool(outcome)
        detail = ""
    result = Result(key, ok, detail)
    if log is not None:
        log("%s %s：%s" % ("OK" if ok else "FAIL", result.title,
                          detail or "无输出"), "done" if ok else "err")
    return result


def run_many(keys, backend=None, log=None, stop_on_error=False):
    '''按注册表顺序跑一批动作。返回 [Result]。'''
    backend = backend or default_backend()
    results = []
    for action in unlock_plan.build(list(keys)):
        result = run_one(action.key, backend=backend, log=log)
        results.append(result)
        if stop_on_error and not result.ok:
            break
    return results


def _probe_service(be, name):
    ok, info, msg = be.scm.query(name)
    if not ok:
        return False, msg or "服务不存在"
    if not info.get("exists"):
        return False, "服务 %s 未安装" % name
    return info.get("running", False), "当前 %s" % (info.get("state") or "未知")


def _probe_desktop(be):
    ok, name, msg = be.desktop.desktop_name()
    if not ok:
        return False, msg
    return True, "当前桌面 %s" % name


def _probes():
    return {
        "kbd_release": lambda b: b.keyboard.device_available(),
        "kbd_clear_spec": lambda b: b.keyboard.device_available(),
        "desk_unlock": _probe_desktop,
        "kbd_alias": lambda b: (True, "随时可清理"),
        "net_clear": lambda b: b.netlimit.probe(),
        "usb_stop": lambda b: b.usbflt.probe(),
        "usb_reenum": lambda b: (True, "随时可重枚举"),
        "procfw_stop": lambda b: b.procfw.probe(),
        "svc_ssdt": lambda b: _probe_service(b, "ssdtTookit"),
        "svc_mmcpt": lambda b: _probe_service(b, "mmcprotect"),
    }


def survey(backend=None):
    '''体检：每个动作现在是否可用。返回 [(key, title, ok, 说明)]。'''
    backend = backend or default_backend()
    probes = _probes()
    out = []
    for action in unlock_plan.build():
        probe = probes.get(action.key)
        if probe is None:
            out.append((action.key, action.title, False, "无探测方法"))
            continue
        try:
            outcome = probe(backend)
            ok = bool(outcome[0])
            detail = outcome[1] if len(outcome) > 1 else ""
        except Exception as exc:               # noqa: BLE001 - 探测失败也要显示
            ok, detail = False, "%s: %s" % (type(exc).__name__, exc)
        out.append((action.key, action.title, ok, detail))
    return out
