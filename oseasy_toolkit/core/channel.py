# -*- coding: utf-8 -*-
"""7777 频道广播里 `channel` 字段的换算：掩码 ⇄ 频道号（纯函数，无 IO）。

7777 的 `teacherip` 报文里 `channel` 是**频道掩码**，不是频道号：
第 n 个频道对应掩码 `1 << n` —— 频道 1→2、2→4、3→8、4→16。

1.42.0 之前首页把掩码直接当频道显示，收到 `channel=4` 就在「听到的频道」里写 4，
实际那是频道 2；`resolve_channel` 的手动入口又要求用户填掩码，两边都不对味。
现在约定：**协议层与抓包预览保留原值（掩码），界面/CLI 一律用频道号说话**，
换算只放在这里一处，避免各处各写一遍 `1 << n`。

只做纯计算：不读 core.conf、不发包。读配置见
features/discovery/teacher_finder.read_channel()。
"""
from __future__ import annotations

CHANNEL_MIN = 0                  # 0 在 core.conf 里未使用，换算上仍给一个合法掩码
CHANNEL_OFFICIAL_MIN = 1         # 官方界面能填的频道号是 1–30
CHANNEL_MAX = 30


def mask_of(channel):
    """频道号 -> 掩码（1<<n）。非法频道号抛 ValueError。"""
    try:
        value = int(channel)
    except (TypeError, ValueError):
        raise ValueError("频道号必须是整数，当前是 %r" % (channel,))
    if value < CHANNEL_MIN or value > CHANNEL_MAX:
        raise ValueError("频道号必须在 %d–%d 之间，当前是 %d"
                         % (CHANNEL_OFFICIAL_MIN, CHANNEL_MAX, value))
    return 1 << value


def channels_of(mask):
    """掩码 -> 频道号列表（升序）。多位掩码（如 12）拆成 [2, 3]。

    None、0、负数、非数字都返回空列表；超出 CHANNEL_MAX 的高位直接丢弃
    （报文被改坏时才可能出现，调用方按「无频道」处理即可，不必抛异常）。
    """
    if mask is None or isinstance(mask, bool):
        return []
    try:
        value = int(mask)
    except (TypeError, ValueError):
        return []
    if value <= 0:
        return []
    out = []
    bit = 0
    while value and bit <= CHANNEL_MAX:
        if value & 1:
            out.append(bit)
        value >>= 1
        bit += 1
    return out


def channel_of(mask):
    """掩码恰好只有一位时返回频道号，否则 None（多位或为空都算"说不清"）。"""
    found = channels_of(mask)
    return found[0] if len(found) == 1 else None


def intersects(mask, expected):
    """广播掩码与本机掩码是否有交集（多选频道时教师端发的是按位或）。

    教师机同时勾选频道 1、2 时 `channel=6`（2|4），本机频道 1（掩码 2）或频道 2
    （掩码 4）都应命中；频道 3（掩码 8）不命中。expected 为 None 时不过滤。
    无法换算成整数时保守返回 True（与旧行为一致，不因坏字段丢掉广播）。
    """
    if expected is None:
        return True
    if isinstance(mask, bool) or isinstance(expected, bool):
        return True
    try:
        return bool(int(mask) & int(expected))
    except (TypeError, ValueError):
        return True


def describe(mask, with_mask=True):
    """掩码 -> 给人看的文本：默认 `频道 2（掩码 4）`。

    with_mask=False 时只给 `频道 2`（界面里已经标了"频道"就不必再重复掩码）。
    """
    if mask is None:
        return "未知频道"
    if isinstance(mask, bool):
        return "未知频道（%r）" % (mask,)
    try:
        value = int(mask)
    except (TypeError, ValueError):
        return "未知频道（%r）" % (mask,)
    if value <= 0:
        return "未指定频道（掩码 0）"
    found = channels_of(value)
    if not found:
        return "掩码 %d（超出频道范围）" % value
    label = "频道 " + "、".join(str(one) for one in found)
    overflow = value >> (CHANNEL_MAX + 1)
    if overflow:
        return "%s（掩码 %d，还有超出范围的位）" % (label, value)
    if with_mask:
        return "%s（掩码 %d）" % (label, value)
    return label


def parse_channel(text):
    """用户输入的频道号 -> int。容忍 `频道 3` / `channel=3` / 空白。"""
    raw = str(text or "").strip()
    for prefix in ("频道", "channel", "CHANNEL", "ch"):
        if raw.startswith(prefix):
            raw = raw[len(prefix):].lstrip(" =:：").strip()
            break
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError("频道号必须是整数（1–%d），当前是 %r"
                         % (CHANNEL_MAX, text))
    mask_of(value)                     # 复用范围校验
    return value


__all__ = ["CHANNEL_MIN", "CHANNEL_OFFICIAL_MIN", "CHANNEL_MAX", "mask_of",
           "channels_of", "channel_of", "intersects", "describe", "parse_channel"]
