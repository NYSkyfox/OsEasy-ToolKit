# -*- coding: utf-8 -*-
"""CLI 公共工具：统一日志出口、文件读写、--field 解析、目标展开与批量发送。"""
from __future__ import annotations

import sys


def _log(text, tag="info"):
    """统一日志出口：tag 为 err/warn 时写 stderr，其余写 stdout。

    GUI 侧有自己的日志面板，这里只服务 CLI；保留 tag 形参是为了调用点统一。
    """
    if tag in ("err", "warn"):
        print(text, file=sys.stderr)
    else:
        print(text)


def _read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def _write_bytes(path, data):
    with open(path, "wb") as fh:
        fh.write(data)


def _parse_fields(items):
    """把 --field name=value 列表转成 dict，非法写法直接报错而不是静默丢弃。"""
    values = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError("--field 需要 name=value 形式，得到 %r" % item)
        name, _, value = item.partition("=")
        name = name.strip()
        if not name:
            raise ValueError("--field 的字段名不能为空：%r" % item)
        values[name] = value
    return values


def _targets_of(args, net):
    targets = net.parse_targets(args.targets) if args.targets else [args.host]
    if not targets:
        _log("没有有效目标", "err")
    return targets


def _send_to_targets(send_one, targets, obj, port, timeout, want_reply, label,
                     workers=1):
    """批量发送同一报文并打印结果；mmpc 与 liss 共用（原先两处逐行重复）。

    workers 大于 1 时按主机并发（同一主机内仍严格串行）。此前这里是纯串行循环，
    界面与 --workers 参数一路传下来都被丢掉了：100 台目标每台等满 timeout，最坏
    要几百秒（1.33.0 修）。
    """
    targets = list(targets)
    total = len(targets)
    workers = max(1, int(workers or 1))
    results = [None] * total

    def one(index):
        host = targets[index]
        return index, send_one(host, port, obj, timeout=timeout,
                               want_reply=want_reply)

    if workers > 1 and total > 1:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for index, res in pool.map(one, range(total)):
                results[index] = res
    else:
        for index in range(total):
            results[index] = one(index)[1]

    sent = failed = replies = 0
    for idx, host in enumerate(targets, 1):
        prefix = "[%d/%d] " % (idx, total) if total > 1 else ""
        res = results[idx - 1]
        if res["error"]:
            failed += 1
            _log("%s%s 失败: %s" % (prefix, host, res["error"]), "err")
            continue
        sent += 1
        _log("%s%s → %s (%d B)" % (prefix, host, label, res["bytes"]))
        for rep in res["replies"]:
            source = rep.get("from")
            replies += 1
            _log("    <- %s %r" % (source, rep["text"]) if source
                 else "    <- %r" % rep["text"])
        if want_reply and not res["replies"]:
            _log("    <- 无回包（超时）", "warn")
    if total > 1:
        _log("汇总: %d 个目标，成功 %d，失败 %d，回包 %d"
             % (total, sent, failed, replies))
    return 0 if sent else 1
