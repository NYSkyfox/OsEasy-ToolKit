# -*- coding: utf-8 -*-
"""学生端配置键表：官方 MultiMediaConfigForTradition.exe 会写的那 11 个键。

事实来源：reports/others/09_MULTIMEDIACONFIG_REVERSE.md（完整逆向）与
docs/oseasy/analysis/os-easy-config-tool.md（落地规格）。本模块只描述数据与规则，不碰界面/文件。

为什么只列 11 个：官方工具只改这些；其余 79 个键（/ConnectPort/、/Password/、
/MultiCastPort/ 等）它原样透传。我们不擅自扩权。
"""
from __future__ import annotations

import re

IPV4_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")

#: 官方频道步进/夹紧边界（`up1`/`down1` 与失焦纠正都用 1–30）
CHANNEL_MIN = 1
CHANNEL_MAX = 30

#: 官方 /MD5/ 的字符集（hex 0..f → 字符），与 features/patch/pe.py 的 ALPHA 同一张表
MD5_ALPHABET = "NPQR6STU7VWX8YZ9"


class Field(object):
    """一个配置项：键、界面标签、控件类型、取值域、分组、说明。"""

    __slots__ = ("key", "label", "kind", "group", "choices", "default", "note",
                 "lo", "hi", "writable")

    def __init__(self, key, label, kind="text", group="", choices=(), default="",
                 note="", lo=None, hi=None, writable=True):
        self.key = key
        self.label = label
        self.kind = kind                 # text / int / choice
        self.group = group
        self.choices = tuple(choices)     # [(值, 界面文字)]
        self.default = default
        self.note = note
        self.lo = lo
        self.hi = hi
        self.writable = writable

    def label_of(self, value):
        for val, text in self.choices:
            if val == value:
                return text
        return self.choices[0][1] if self.choices else value

    def value_of(self, label):
        for val, text in self.choices:
            if text == label:
                return val
        return label

    def validate(self, value):
        """单字段格式校验；返回错误文本或 None。空值放行（写空字符串由官方语义决定）。"""
        v = "" if value is None else str(value).strip()
        if self.kind == "int" and v != "":
            try:
                n = int(v, 10)
            except ValueError:
                return "%s 需要整数" % self.label
            if self.lo is not None and n < self.lo:
                return "%s 不能小于 %d" % (self.label, self.lo)
            if self.hi is not None and n > self.hi:
                return "%s 不能大于 %d" % (self.label, self.hi)
        if self.kind == "choice" and self.choices and v != "":
            if v not in [val for val, _t in self.choices]:
                return "%s 取值非法：%s" % (self.label, v)
        return None


GROUP_NET = "网络"                 # 由 GUI 的 NetworkSection 渲染（两行互斥单选），不进 ConfigForm
GROUP_PROTO = "IP 协议"            # 恒写、与检测模式无关，单独一组
GROUP_SCENE = "场景与筛选"
GROUP_LIMIT = "行为管控"
GROUP_UI = "学生机界面"

#: 官方会写的 11 个键（顺序按官方界面分组，便于摆控件）
FIELDS = (
    Field("SearchType", "检测方式", "choice", GROUP_NET,
          [("1", "自动检测"), ("0", "手动设置")], "1",
          "自动检测：靠频道匹配找教师机；手动设置：直接连指定 IP。"),
    Field("channel", "网络频道", "int", GROUP_NET, (), "5",
          "靠 7777 频道广播自动获取教师机地址；仅自动检测时写入，1–30。", lo=1, hi=30),
    Field("RemoteIp", "教师机地址", "text", GROUP_NET, (), "0.0.0.0",
          "仅手动设置时写入；IPv6 最长 39 字符。"),
    Field("IpProto", "IP 协议", "choice", GROUP_PROTO,
          [("0", "IPv4"), ("6", "IPv6")], "0",
          "注意取值是 0 / 6（不是 0 / 1）；两端协议必须一致。"),
    Field("GeneralEducation", "教学场景", "choice", GROUP_SCENE,
          [("0", "高教场景"), ("1", "普教场景")], "0", ""),
    Field("IpAddressFilter", "本机 IP 匹配项", "text", GROUP_SCENE, (), "",
          "多网卡时绑哪块网卡；官方仅 ≥2 个 IP 时写。"),
    Field("Limit", "安装行为管控", "choice", GROUP_LIMIT,
          [("0", "不安装"), ("1", "安装")], "0",
          "只写键；装组件只在安装流程带参数 0 时。"),
    Field("ShowStuMainDlg", "学生端显示主面板", "choice", GROUP_UI,
          [("1", "是"), ("0", "否")], "1",
          "设为「否」会把开机自启强制为否。"),
    Field("StuAutoStart", "开机自动启动", "choice", GROUP_UI,
          [("1", "是"), ("0", "否")], "1", "受上一项门控。"),
    Field("StuNavPos", "自助栏位置", "choice", GROUP_UI,
          [("0", "顶部"), ("1", "右侧"), ("2", "隐藏")], "0", ""),
    Field("StuNavShow", "自助栏显示方式", "choice", GROUP_UI,
          [("0", "触碰弹出"), ("1", "按压拖出")], "0", ""),
)

#: 只读展示项：官方不写，但看配置时有用
READONLY_FIELDS = (
    Field("LogLevel", "日志级别", "text", "只读", (), "info", "官方启动期读一次。",
          writable=False),
    Field("ChannelSwith", "频道开关", "choice", "只读",
          [("1", "1"), ("0", "0")], "1", "为 1 时官方在频道项旁提示「频道在当前环境，设置将不生效」。",
          writable=False),
)

#: 这三个键由 GUI 的 NetworkSection 单独渲染：官方把它们做成「自动检测 / 手动设置」二选一，
#: 保存时只写被选中那一半（见 plan()），平铺成两个都能填的输入框会骗人。
NETWORK_KEYS = ("SearchType", "channel", "RemoteIp")

_BY_KEY = {f.key: f for f in FIELDS}
_READONLY_BY_KEY = {f.key: f for f in READONLY_FIELDS}


def field(key):
    """按 key 取字段定义（含只读项）。"""
    return _BY_KEY.get(key) or _READONLY_BY_KEY.get(key)


def groups():
    """[(分组名, [Field])]，保持登记顺序；网络三键已剔除（由 NetworkSection 渲染）。"""
    out = []
    for f in FIELDS:
        if f.key in NETWORK_KEYS:
            continue
        if out and out[-1][0] == f.group:
            out[-1][1].append(f)
        else:
            out.append((f.group, [f]))
    return out


def normalize_mode(value):
    """检测方式归一：`"1"` 是自动检测，其余一律手动（官方只认 1/0）。

    放在这里而不是界面里：它是一条**数据规则**（`SearchType` 的取值语义），
    CLI、批量脚本、测试都该用同一份判断。
    """
    return "1" if str(value if value is not None else "").strip() == "1" else "0"


def clamp_channel(value):
    """把手输的频道夹到 1–30（官方：失焦时 >30→30、<1→1，静默纠正）。

    空串与非数字**原样返回**：交给 validate 报「需要整数」，比默默改成 1 更诚实。
    """
    text = "" if value is None else str(value).strip()
    if not text:
        return text
    try:
        n = int(text, 10)
    except ValueError:
        return text
    if n < CHANNEL_MIN:
        return str(CHANNEL_MIN)
    if n > CHANNEL_MAX:
        return str(CHANNEL_MAX)
    return text


def validate(values):
    """整组校验（含跨字段规则）。返回 [(key, 错误)]；空列表表示通过。"""
    errs = []
    for f in FIELDS:
        msg = f.validate(values.get(f.key))
        if msg:
            errs.append((f.key, msg))
    # 跨字段：IP 格式取决于协议；频道只在自动模式有意义
    proto = (values.get("IpProto") or "0").strip()
    ip = (values.get("RemoteIp") or "").strip()
    if ip and ip != "0.0.0.0":
        if proto == "6":
            if len(ip) > 39:
                errs.append(("RemoteIp", "IPv6 地址不能超过 39 个字符"))
        else:
            m = IPV4_RE.match(ip)
            if not m or any(int(g) > 255 for g in m.groups()):
                errs.append(("RemoteIp", "教师机地址不是合法的 IPv4"))
    return errs


def plan(values, current):
    """按官方语义算出「真正要写」的键值对，返回 [(key, value)]。

    官方门控：手动模式不写 channel、自动模式不写 RemoteIp；
    且 ShowStuMainDlg=0 时把 StuAutoStart 一起压成 0。
    """
    out = []
    search = (values.get("SearchType") or current.get("SearchType") or "1").strip()
    for f in FIELDS:
        val = values.get(f.key)
        val = "" if val is None else str(val).strip()
        if f.key == "channel" and search == "0":
            continue                      # 手动模式：保留原频道
        if f.key == "RemoteIp" and search != "0":
            continue                      # 自动模式：保留原地址
        out.append((f.key, val))
    # 主面板关闭 → 开机自启强制关闭（官方同款联动）
    d = dict(out)
    if d.get("ShowStuMainDlg") == "0":
        d["StuAutoStart"] = "0"
        out = [(k, d[k]) for k, _v in out]
    return out


__all__ = ["Field", "FIELDS", "READONLY_FIELDS", "NETWORK_KEYS", "MD5_ALPHABET",
           "CHANNEL_MIN", "CHANNEL_MAX", "field", "groups", "clamp_channel",
           "normalize_mode", "validate", "plan"]