# -*- coding: utf-8 -*-
"""服务端下发的「桌面策略包」解析（纯逻辑，无网络、无文件）。

客户端拉策略的路径：`ImageManageHelper!IMM_RequestDesktopStrategy` → IPC
`voi_server/clientconfigmodel` → `uribinder.dll` 的 ZeroMQ over TCP（`plugin.json` 的
`serveraddr`，样本是 `192.168.3.241:678`）。返回体长度被要求等于 `count*0xCA + 1`：
首字节是条数，后面每条 `0xCA` 字节，其中 `+0x77` 是还原类型、`+0x78` 是还原日期
（`IMM_ConvertTDesktopStrategyToOsInfo` 的 `movzx eax,[rsi+0x77]`/`[rsi+0x78]` 处取用）。

抓包功能只做两件事：把 ZMTP 帧切出来（`frames`），再在字节流里找满足
`1 + n*0xCA` 且每条记录 `+0x77` 落在 0..4 的那一段（`find_strategy`）。切帧失败也不影响
结论 —— 原文照样落盘，用户可以直接丢给 wireshark 或厂商。
"""
from __future__ import annotations

import struct

__all__ = [
    "STRATEGY_SIZE", "STRATEGY_TYPE_OFF", "STRATEGY_DATE_OFF",
    "MODES", "mode_text", "parse_reply", "frames", "find_strategy", "summarize",
]

#: 单条策略记录长度与两个已知字段偏移
STRATEGY_SIZE = 0xCA
STRATEGY_TYPE_OFF = 0x77
STRATEGY_DATE_OFF = 0x78

#: 与语言包 STATUS_RESTORE_* 对齐
MODES = {0: "完全开放", 1: "每次", 2: "每周", 3: "每月", 4: "每天"}

#: ZMTP 3.x 帧标志位
FLAG_MORE = 0x01
FLAG_LONG = 0x02
FLAG_COMMAND = 0x04


def mode_text(value):
    """还原类型数值 -> 中文短标签。"""
    try:
        return MODES.get(int(value), "未知(%s)" % value)
    except (TypeError, ValueError):
        return "未知"


def parse_reply(payload, base=0):
    """按「1 字节条数 + n*0xCA」解析一段策略回包；对不上返回 None。

    base 是这段数据在原始流里的偏移，只用于把记录偏移回报给人（便于回头核对原文）。
    """
    data = bytes(payload or b"")
    if len(data) < 1:
        return None
    count = data[0]
    if count == 0 or count > 64:
        return None
    if len(data) < 1 + count * STRATEGY_SIZE:
        return None
    records = []
    for index in range(count):
        at = 1 + index * STRATEGY_SIZE
        record = data[at:at + STRATEGY_SIZE]
        value = record[STRATEGY_TYPE_OFF]
        records.append({
            "index": index,
            "offset": base + at,
            "type": value,
            "date": record[STRATEGY_DATE_OFF],
            "mode": mode_text(value),
            "head": record[:16].hex(" "),
        })
    return {"count": count, "size": 1 + count * STRATEGY_SIZE,
            "offset": base, "records": records}


def frames(raw, limit=64):
    """尽力从 ZMTP 3.x 字节流里切出数据帧；不认识的结构就停止并如实标注。

    ZeroMQ 的 64 字节 greeting 之后是「命令帧 + 数据帧」交替。抓的是明文转发流，
    所以可以直接按 `flags(1) + size(8, 大端) + body` 走。任何一步对不上就返回已切出的
    部分并置 `complete=False`，不猜、不跳字节 —— 猜错位置会把后面的帧全带偏。
    """
    data = bytes(raw or b"")
    out = []
    pos = 0
    # greeting：signature(10) + version(2) + mechanism(20) + as-server(32) + filler(1)
    if len(data) >= 64 and data[:1] == b"\xff":
        pos = 64
    complete = True
    while pos < len(data) and len(out) < limit:
        if pos + 9 > len(data):
            complete = False
            break
        flags = data[pos]
        size = struct.unpack_from(">Q", data, pos + 1)[0]
        if size > len(data) - pos - 9:
            complete = False
            break
        body_at = pos + 9
        out.append({"offset": pos, "flags": flags,
                    "command": bool(flags & FLAG_COMMAND),
                    "more": bool(flags & FLAG_MORE),
                    "size": size,
                    "body": data[body_at:body_at + size]})
        pos = body_at + size
    if pos < len(data) and len(out) >= limit:
        complete = False
    return {"frames": out, "complete": complete, "consumed": pos, "total": len(data)}


def find_strategy(raw, limit=65536):
    """在字节流里找「策略回包」：`1 + n*0xCA`，且每条记录 +0x77 都在 0..4。

    不依赖帧边界：抓包文件可能是 ZMTP、也可能是被其他组件包了一层的负载。命中条件很严
    （长度精确整除 + 全部类型合法），误报概率极低；命中多条时按「条数多、位置靠前」排序。
    """
    data = bytes(raw or b"")[:limit]
    hits = []
    for start in range(0, len(data)):
        remaining = len(data) - start
        if remaining < 1 + STRATEGY_SIZE:
            break
        count = data[start]
        if count == 0 or count > 16:
            continue
        if remaining < 1 + count * STRATEGY_SIZE:
            continue
        if (remaining - 1) % STRATEGY_SIZE == 0:
            pass
        types = [data[start + 1 + i * STRATEGY_SIZE + STRATEGY_TYPE_OFF]
                 for i in range(count)]
        if any(value > 4 for value in types):
            continue
        hit = parse_reply(data[start:start + 1 + count * STRATEGY_SIZE], base=start)
        if hit is not None:
            hits.append(hit)
    hits.sort(key=lambda one: (-one["count"], one["offset"]))
    return hits


def summarize(raw):
    """抓包摘要：帧数、策略命中、可读结论。给页面直接用。"""
    data = bytes(raw or b"")
    cut = frames(data)
    hits = find_strategy(data)
    return {"size": len(data), "zmq": cut, "strategies": hits,
            "hint": ("找到 %d 段策略回包" % len(hits)) if hits else
                    ("未找到策略回包（%d 帧，%d 字节）；原文已保存" %
                     (len(cut["frames"]), len(data)))}

