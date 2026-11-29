# -*- coding: utf-8 -*-
"""解锁动作注册表（纯逻辑，不碰 IO/ctypes）。

页面、CLI、测试都从这里取「有哪些解锁动作、顺序、分组、风险、需要什么权限」，
避免把这份清单重复写在三处。真正的执行在 features.unlock.actions。
"""
from __future__ import annotations

__all__ = ["GROUPS", "ACTION_KEYS", "ACTIONS", "get", "build",
           "default_keys", "unknown", "by_group"]

#: 分组顺序即页面展示顺序
GROUPS = (
    ("input", "输入与桌面"),
    ("net", "网络"),
    ("usb", "USB"),
    ("service", "服务与进阶"),
)


class Action(object):
    """一个解锁动作的静态描述。"""

    def __init__(self, key, group, title, hint, order=0, admin=True,
                 risk="low", also=None):
        self.key = key
        self.group = group
        self.title = title
        self.hint = hint
        self.order = order
        self.admin = bool(admin)
        self.risk = risk
        #: 默认勾选
        self.also = bool(also)

    def __repr__(self):
        return "<Action %s %s>" % (self.key, self.title)


_RAW = [
    Action("kbd_release", "input", "键盘放行一次",
           "向键盘类设备下发 0xB2008（与客户端加锁 0xB2004 同一个码，方向相反）",
           order=10, also=True),
    Action("kbd_clear_spec", "input", "清特殊键掩码",
           "键盘能打字但个别键没反应时用：下发 0xB2048 并送 32 字节零填充",
           order=20),
    Action("desk_unlock", "input", "切回默认桌面（解黑屏/锁屏）",
           "锁屏是切到了空桌面 MCLOCK Desktop：OpenInputDesktop → SwitchDesktop",
           order=30, also=True),
    Action("kbd_alias", "input", "清理残留 Kbd 别名",
           "LockKeyboard 用 DefineDosDevice 建了 Kbd 映射却从不删除，这里清掉",
           order=40),
    Action("net_clear", "net", "网络限制整块清零",
           "OeNetLimit 0x122048：整个 0xF534 策略块写 0（不是只清两个 disable 位）",
           order=10, also=True),
    Action("usb_stop", "usb", "USB 管控关闭",
           "easyusbflt 0x9C412410：把内部开关置 0，放行全部设备（不卸驱动）",
           order=10, also=True),
    Action("usb_reenum", "usb", "USB 存储重新枚举",
           "管控期间设备可能被 PnP 标成 offline，重新枚举一次才能用",
           order=20),
    Action("procfw_stop", "service", "停止应用管控 ProcFireWall",
           "0x222008 停止进程事件推送；进程不再被冻结或终止",
           order=10, risk="mid"),
    Action("svc_ssdt", "service", "停止反杀进程保护 ssdtTookit",
           "sc stop ssdtTookit；MMPC 重启后会被重新装上，属于临时解除",
           order=20, risk="mid"),
    Action("svc_mmcpt", "service", "卸载反杀目录保护 mmcprotect",
           "fltmc unload mmcprotect：让过滤器失活，镜像仍驻留，需重启才彻底释放",
           order=30, risk="mid"),
]

_GROUP_ORDER = [name for name, _title in GROUPS]

ACTIONS = tuple(sorted(_RAW, key=lambda a: (_GROUP_ORDER.index(a.group),
                                           a.order, a.key)))

ACTION_KEYS = tuple(a.key for a in ACTIONS)

_BY_KEY = dict((a.key, a) for a in ACTIONS)


def get(key):
    """按 key 取动作；不存在抛 KeyError。"""
    return _BY_KEY[key]


def unknown(keys):
    """挑出不认识的 key。"""
    return [k for k in keys if k not in _BY_KEY]


def build(keys=None):
    """按注册表顺序生成待执行动作序列；keys 为空表示全部。"""
    if not keys:
        picked = list(ACTION_KEYS)
    else:
        bad = unknown(list(keys))
        if bad:
            raise KeyError("未知解锁动作：%s" % ",".join(bad))
        picked = [k for k in ACTION_KEYS if k in set(keys)]
    return [get(k) for k in picked]


def default_keys():
    """默认勾选的动作（低风险、见效快的那几个）。"""
    return [a.key for a in ACTIONS if a.also]


def by_group():
    """[(组名, [动作...]), ...]，按 GROUPS 顺序，空组不返回。"""
    out = []
    for key, title in GROUPS:
        items = [a for a in ACTIONS if a.group == key]
        if items:
            out.append((title, items))
    return out
