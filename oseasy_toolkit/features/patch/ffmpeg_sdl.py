# -*- coding: utf-8 -*-
"""ffmpeg.exe 的 SDL 输出补丁：把「只刷画面矩形」改成「整窗刷」。

现场那份 ffmpeg（`FFmpeg version N-77953-gcc83177`）用的是 SDL 1.2 的 `sdl outdev`。
它的 `sdl_write_packet()` 末尾只有一句把内容推到屏幕：

    SDL_UpdateRect(surface, rect.x, rect.y, rect.w, rect.h);

而前面 `SDL_FillRect()` 刷黑的四周从此不会被推上去 —— 黑边那块保留上一帧，
表现为「把播放窗口拉大就花屏、画面偏出中心」。SDL 1.2 里 w/h 传 0 表示
「一直刷到窗口边缘」，所以把四个参数压成 0 就等于整窗刷：

    SDL_UpdateRect(surface, 0, 0, 0, 0);

四处「取 overlay_rect 字段」的指令各 4 字节，改成 `xor eax,eax; nop; nop`：
文件长度不变、不移动任何地址、不动任何 call。原指令（ebx = s->priv_data，
overlay_rect 在 +0x20）：

    0f b7 43 26   movzwl 0x26(%ebx),%eax    ; h
    0f b7 43 24   movzwl 0x24(%ebx),%eax    ; w
    0f bf 43 22   movswl 0x22(%ebx),%eax    ; y
    0f bf 43 20   movswl 0x20(%ebx),%eax    ; x

验证：wine 8.0 + Xvfb 跑厂商原版 exe，1400x420 窗口未打补丁是旧帧残留 + 画面偏左，
打好后画面 560x420 居中、四周干净黑边（见 docs/oseasy/analysis/ffmpeg-sdlrect-patch.md）。
"""
from __future__ import annotations

import hashlib
import os

#: 工作区那份样本的身份（不同 OsEasy 版本可能带别的 ffmpeg，故只作参考，不作硬门槛）
EXPECT_SHA256 = "89716813bbc82878fac316aa94253ccc9c6abba90fcd2c0e6f196d323abb2f70"
EXPECT_SIZE = 35506688

#: 补丁站点：名字 / 文件偏移 / 原字节 / 新字节
POINTS = [
    ("[1] overlay_rect.h 归零", 0x2D416,
     b"\x0f\xb7\x43\x26", b"\x31\xc0\x90\x90"),
    ("[2] overlay_rect.w 归零", 0x2D41E,
     b"\x0f\xb7\x43\x24", b"\x31\xc0\x90\x90"),
    ("[3] overlay_rect.y 归零", 0x2D426,
     b"\x0f\xbf\x43\x22", b"\x31\xc0\x90\x90"),
    ("[4] overlay_rect.x 归零", 0x2D42E,
     b"\x0f\xbf\x43\x20", b"\x31\xc0\x90\x90"),
]

#: 与补丁页其他子页保持同一套「方案」接口（这里只有一种）
SCHEMES = {"S": POINTS}
SCHEME_DESC = {
    "S": "SDL_UpdateRect 的 x/y/w/h 压成 0 = 每帧整窗刷（拉大窗口不再花屏）",
}

#: 打完补丁后这四处应当变成的字节（四个都一样）
NEW_BYTES = b"\x31\xc0\x90\x90"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_points(data, points=None):
    """返回错误列表；空列表表示可以打（已是目标态也算通过，幂等）。"""
    points = POINTS if points is None else points
    errs = []
    for name, off, orig, new in points:
        if off + len(orig) > len(data):
            errs.append("[%s] 偏移 %#x 越界（文件只有 %d 字节）" % (name, off, len(data)))
            continue
        actual = bytes(data[off:off + len(orig)])
        if actual == new:
            continue
        if actual != orig:
            errs.append("[%s] 字节不匹配 @FOff %#x：期望 %s，实际 %s"
                        % (name, off, orig.hex(" "), actual.hex(" ")))
    return errs


def apply_points(data, points=None):
    """就地写入，返回真正改动过的 [(名字, 偏移, 原字节, 新字节)]。"""
    points = POINTS if points is None else points
    applied = []
    for name, off, orig, new in points:
        if bytes(data[off:off + len(orig)]) == new:
            continue
        data[off:off + len(new)] = new
        applied.append((name, off, orig, new))
    return applied


def revert_report(points, data, original):
    """逐点比对当前文件与原始文件，返回 [(名字, PATCHED/ORIG/OTHER)]。"""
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


def patch_state(data):
    """整份文件的状态：patched / clean / mixed / unknown。"""
    states = []
    for name, off, orig, new in POINTS:
        cur = bytes(data[off:off + len(new)])
        if cur == new:
            states.append("new")
        elif cur == orig:
            states.append("old")
        else:
            states.append("other")
    if all(s == "new" for s in states):
        return "patched"
    if all(s == "old" for s in states):
        return "clean"
    if "other" in states:
        return "unknown"
    return "mixed"


def check_identity(path, allow_other=False):
    """返回 (是否可信, sha256, 大小)。allow_other=True 时仅作参考，不拦未知样本。"""
    digest = sha256(path)
    size = 0
    try:
        import os
        size = os.path.getsize(path)
    except OSError:
        size = 0
    ok = (digest == EXPECT_SHA256 and size == EXPECT_SIZE)
    return ok or allow_other, digest, size


# ---------------------------------------------------------------- 原地打补丁
#: 备份后缀与补丁页其他条目一致（.bak），备份管理页能识别并回滚
BAK_SUFFIX = ".bak"


def _state_of(states):
    if all(s == "new" for s in states):
        return "patched"
    if all(s == "old" for s in states):
        return "clean"
    if "other" in states:
        return "unknown"
    return "mixed"


def probe_state(path):
    """只看四个站点判断状态，不整份读文件（35 MB 也很快）。"""
    states = []
    with open(path, "rb") as f:
        for name, off, orig, new in POINTS:
            f.seek(off)
            cur = f.read(len(new))
            if cur == new:
                states.append("new")
            elif cur == orig:
                states.append("old")
            else:
                states.append("other")
    return _state_of(states)


def patch_file(path, log=None):
    """原地打补丁：先留 .bak（已存在则不覆盖），再原子写回。

    返回 (ok, 说明)。站点字节对不上就拒绝，不动文件 —— 换版本时只会报错，不会乱改。
    """
    from oseasy_toolkit.features.patch.engine import _atomic_write

    log = log or (lambda text, tag="info": None)
    if not os.path.isfile(path):
        return False, "输入不存在：%s" % path
    state = probe_state(path)
    if state == "patched":
        return True, "四处站点已是补丁态，无需改动"
    if state in ("unknown", "mixed"):
        return False, "站点字节不认识（%s），可能不是同版本 ffmpeg，已拒绝" % state
    with open(path, "rb") as fh:
        data = bytearray(fh.read())
    errs = verify_points(data)
    if errs:
        return False, "；".join(errs)
    bak = path + BAK_SUFFIX
    if not os.path.exists(bak):
        import shutil
        shutil.copy2(path, bak)
        log("已备份 → %s" % os.path.basename(bak), "info")
    applied = apply_points(data)
    try:
        _atomic_write(path, bytes(data))
    except OSError as exc:
        return False, "写入失败：%s（文件可能被占用，先关掉正在播放的窗口）" % exc
    return True, "已原地打补丁（%d 处，备份 %s）" % (len(applied), os.path.basename(bak))


def restore_bak(path):
    """从 .bak 还原；返回 (ok, 说明)。"""
    import shutil

    bak = path + BAK_SUFFIX
    if not os.path.isfile(bak):
        return False, "没有备份：%s" % os.path.basename(bak)
    try:
        shutil.copy2(bak, path)
    except OSError as exc:
        return False, "还原失败：%s" % exc
    return True, "已从 %s 还原" % os.path.basename(bak)
