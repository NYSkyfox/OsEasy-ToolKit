# -*- coding: utf-8 -*-
"""MultiClient.exe 屏幕广播统一窗口化补丁（方案 B / C / E）。"""
from __future__ import annotations

import hashlib

EXPECT_SHA256 = "c04f76349cc95b92cea33d9ae3ed2a7a402b46004aa80a31c587a6e13c4c79a9"
EXPECT_SIZE = 1189376

SCHEME_B = [
    ("[1] +0x34 标记 1→2（与 qygb 一致）", 0x2C2B7, b"\x01", b"\x02"),
    ("[2] mode 1→2（切到区域/窗口分支）", 0x2C35C, b"\x01", b"\x02"),
    ("[3] 锁参数 1→0（加锁改为解锁）", 0x2C4C6, b"\x01", b"\x00"),
]
SCHEME_C = SCHEME_B + [
    ("[4] StartMulticast 全屏分支守卫 JNZ→JMP（兜底）", 0x19835, b"\x75\x1e", b"\xeb\x1e"),
]
SCHEME_E = [
    ("[E] 分发点：pmgb 块入口 JMP 到 qygb 块体", 0x2C085,
     b"\x83\xec\x18\x8b\xcc", b"\xe9\xe8\x07\x00\x00"),
]
SCHEMES = {"B": SCHEME_B, "C": SCHEME_C, "E": SCHEME_E}
SCHEME_DESC = {
    "B": "三个立即数：标记/mode/锁参数 → 窗口广播且不锁键鼠",
    "C": "方案 B + 全屏分支守卫兜底",
    "E": "最小改动：pmgb 帧整体复用 qygb 处理块（推荐）",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_points(data, points):
    """返回错误列表；空列表表示全部通过（允许已是目标态的幂等）。"""
    errs = []
    for name, off, orig, new in points:
        if off + len(orig) > len(data):
            errs.append("[%s] 偏移 %#x 越界" % (name, off))
            continue
        actual = bytes(data[off:off + len(orig)])
        if actual == new:
            continue
        if actual != orig:
            errs.append("[%s] 字节不匹配 @FOff %#x：期望 %s，实际 %s"
                        % (name, off, orig.hex(" "), actual.hex(" ")))
    return errs


def apply_points(data, points):
    applied = []
    for name, off, orig, new in points:
        if bytes(data[off:off + len(orig)]) == new:
            continue
        data[off:off + len(new)] = new
        applied.append((name, off, orig, new))
    return applied


def revert_report(points, data, original):
    """逐点比对当前文件与原始文件，返回 [(name, status)]。"""
    rows = []
    for name, off, orig, new in points:
        cur = bytes(data[off:off + len(new)])
        if cur == new:
            rows.append((name, "PATCHED"))
        elif bytes(original[off:off + len(orig)]) == orig or cur == orig:
            rows.append((name, "ORIG"))
        else:
            rows.append((name, "OTHER"))
    return rows


def check_identity(path, allow_other=False):
    digest = sha256(path)
    size = len(open(path, "rb").read())
    ok = (digest == EXPECT_SHA256 and size == EXPECT_SIZE)
    return ok or allow_other, digest, size
