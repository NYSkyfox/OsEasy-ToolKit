# -*- coding: utf-8 -*-
"""假截图 shellcode 构建与 BMP 处理（x86 机器码）。

本文件由既有实现机械迁移而来；R2/R3 修正了 epilogue 的栈还原与
fail_black 路径的 rep stos 计数（原实现会弹两次 ebp / 越界清零 4 倍字节）。
"""
from __future__ import annotations

import ctypes
import os
import shutil
import struct

from .memory import (_PAGE_EXECUTE_READWRITE, _PROCESS_ALL_ACCESS,
                     _find_pid_by_name, _get_module_base, _k32, _last_err)
from .winapi import wintypes

# 假截图内存 patch 的入口特征：未 patch 时函数头是 push ebp; mov ebp,esp；
# 入口若已是 3 字节 NOP，则视为「已处理」，不再重复写入。
_NOP3 = b"\x90\x90\x90"
_PROLOGUE3 = b"\x55\x8b\xec"

# ── 假截图 shellcode 生成（移植自 ManagerHelper va_patch） ──

class _CodeBuilder:
    """x86 机器码构建器（短跳/长跳回填）。"""

    def __init__(self):
        self.code = bytearray()
        self.labels = {}
        self.jumps = []

    def emit(self, *data):
        for d in data:
            if isinstance(d, int):
                self.code.append(d)
            else:
                self.code.extend(d)

    def d(self, val):
        self.emit(struct.pack("<I", val & 0xFFFFFFFF))

    def label(self, name):
        self.labels[name] = len(self.code)

    def push_imm32(self, val):
        self.emit(0x68)
        self.d(val)

    def push_imm8(self, val):
        self.emit(0x6A, val & 0xFF)

    def push_reg(self, reg):
        self.emit(0x50 | reg)

    def push_mem_ebp(self, disp):
        self.emit(0xFF, 0x75, disp & 0xFF)

    def call_iat(self, va):
        self.emit(0xFF, 0x15)
        self.d(va)

    def call_mem_ebp(self, disp):
        self.emit(0xFF, 0x55, disp & 0xFF)

    def jmp_short(self, target):
        self.emit(0xEB, 0x00)
        self.jumps.append((len(self.code) - 1, target, False))

    def je_short(self, target):
        self.emit(0x74, 0x00)
        self.jumps.append((len(self.code) - 1, target, False))

    def jne_short(self, target):
        self.emit(0x75, 0x00)
        self.jumps.append((len(self.code) - 1, target, False))

    def je_rel32(self, target):
        self.emit(0x0F, 0x84, 0, 0, 0, 0)
        self.jumps.append((len(self.code) - 4, target, True))

    def jne_rel32(self, target):
        self.emit(0x0F, 0x85, 0, 0, 0, 0)
        self.jumps.append((len(self.code) - 4, target, True))

    def jmp_rel32(self, target):
        self.emit(0xE9, 0, 0, 0, 0)
        self.jumps.append((len(self.code) - 4, target, True))

    def _patch_jumps(self):
        for off, target, is32 in self.jumps:
            tgt = self.labels[target]
            if is32:
                rel = tgt - (off + 4)
                struct.pack_into("<i", self.code, off, rel)
            else:
                rel = tgt - (off + 1)
                if not -128 <= rel <= 127:
                    raise ValueError("短跳超出范围：%s" % target)
                self.code[off] = rel & 0xFF

    def to_bytes(self):
        self._patch_jumps()
        return bytes(self.code)


# StudentLogic.dll FUN_1008CB70 的 shellcode 参数（固定版本样本）
_FAKE_IAT = {
    "_func_base": 0x1008CB70,
    "CreateFileA": 0x102340D8,
    "SetFilePointer": 0x102340F4,
    "CloseHandle": 0x102341E8,
    "GetModuleHandleA": 0x102341F8,
    "GetProcAddress": 0x1023411C,
}
_FAKE_FP_OFF = 0x130        # BMP 路径字符串在函数体内的偏移
_FAKE_RF_OFF = 0x148        # "ReadFile\0" 字符串偏移
_FAKE_MAX_FP = _FAKE_RF_OFF - _FAKE_FP_OFF - 1   # 23 字符


def build_fake_screen_shellcode(filepath, func_size=0x160, iat_delta=0):
    """生成假截图 shellcode（替换 StudentLogic.dll FUN_1008CB70 的 352 字节函数体）。

    原型：void __fastcall FUN_1008cb70(int *p)
        p[0]=宽  p[1]=高  p[2]=调用方已分配的 32bpp top-down 输出缓冲（大小=宽*高*4）
    本 shellcode 把「截屏」替换为「从本地 BMP 文件读像素写进 p[2]」：
      - 校验 BMP：BM 魔数 / 32bpp / 无压缩 / 宽==p[0] / |高|==p[1]
      - 命中 → 按 offBits 定位，把像素直接读进 p[2]（不落地临时大缓冲）
      - 任一校验失败 → 把 p[2] 安全清零（全黑），不越界、不崩溃
    """
    if len(filepath) > _FAKE_MAX_FP:
        raise ValueError("BMP 路径过长：%d > %d 字符" % (len(filepath), _FAKE_MAX_FP))
    va_fp = _FAKE_IAT["_func_base"] + _FAKE_FP_OFF + iat_delta
    va_rf = _FAKE_IAT["_func_base"] + _FAKE_RF_OFF + iat_delta

    cb = _CodeBuilder()
    # ---- prologue：存 param_1(ECX) 到栈，后续一律从 [ebp-0x10] 取，勿依赖 ECX ----
    cb.emit(0x55)                 # push ebp
    cb.emit(0x8B, 0xEC)           # mov ebp,esp
    cb.emit(0x83, 0xEC, 0x48)     # sub esp,0x48        (header 54B 需 ≥0x40)
    cb.emit(0x89, 0x4D, 0xF0)     # mov [ebp-0x10],ecx   ; param_1
    # 局部：[ebp-0x10]=param_1  [ebp-0x14]=pReadFile
    #       [ebp-0x18]=hFile    [ebp-0x1C]=bytesRead    [ebp-0x40..]=BMP 头

    # ---- 解析 ReadFile 地址 ----
    cb.push_imm32(0)                              # push NULL
    cb.call_iat(_FAKE_IAT["GetModuleHandleA"] + iat_delta)
    cb.push_imm32(va_rf)                           # push "ReadFile"
    cb.push_reg(0)                                 # push hKernel32 (eax)
    cb.call_iat(_FAKE_IAT["GetProcAddress"] + iat_delta)
    cb.emit(0x89, 0x45, 0xEC)                      # mov [ebp-0x14],eax

    # ---- CreateFileA(fp) ----
    cb.push_imm32(0)                               # hTemplate=NULL
    cb.push_imm32(0)                               # attributes=NULL
    cb.push_imm8(3)                                # OPEN_EXISTING
    cb.push_imm32(0)                               # lpSecurityAttributes=NULL
    cb.push_imm32(0)                               # share=FILE_SHARE_READ
    cb.push_imm32(0x80000000)                      # GENERIC_READ
    cb.push_imm32(va_fp)                           # push fp
    cb.call_iat(_FAKE_IAT["CreateFileA"] + iat_delta)
    cb.emit(0x83, 0xC4, 0x1C)                      # add esp,0x1C  (CreateFileA 7 参数 = 0x1C)
    cb.emit(0x3D, 0xFF, 0xFF, 0xFF, 0xFF)          # cmp eax,INVALID_HANDLE_VALUE
    cb.je_rel32("fail_black")
    cb.emit(0x89, 0x45, 0xE8)                      # mov [ebp-0x18],eax ; hFile

    # ---- ReadFile 头 54 字节 ----
    cb.emit(0x8D, 0x45, 0xC0)                      # lea eax,[ebp-0x40]
    cb.emit(0x8D, 0x4D, 0xE4)                      # lea ecx,[ebp-0x1C]
    cb.push_imm32(0)
    cb.push_reg(1)                                 # push &bytesRead
    cb.push_imm32(54)
    cb.push_reg(0)                                 # push 头缓冲
    cb.push_mem_ebp(-0x18)                         # push hFile
    cb.call_mem_ebp(-0x14)                         # call pReadFile
    cb.emit(0x83, 0xC4, 0x14)                      # add esp,0x14
    cb.emit(0x85, 0xC0)                            # test eax,eax
    cb.je_rel32("close_fail")

    # ---- 校验：BM / 32bpp / 宽 / 高 ----
    cb.emit(0x8B, 0x45, 0xC0)                      # mov eax,[ebp-0x40]  ('BM\0\0')
    cb.emit(0x3D, 0x42, 0x4D, 0x00, 0x00)          # cmp eax,0x00004D42
    cb.jne_rel32("close_fail")
    cb.emit(0x66, 0x81, 0x7D, 0xDC, 0x20, 0x00)    # cmp word [ebp-0x24],0x20 ; biBitCount
    cb.jne_rel32("close_fail")
    cb.emit(0x8B, 0x55, 0xD2)                      # mov edx,[ebp-0x2E]  ; biWidth
    cb.emit(0x3B, 0x55, 0xF0)                      # cmp edx,[ebp-0x10]  ; param 宽
    cb.jne_rel32("close_fail")
    cb.emit(0x8B, 0x55, 0xD6)                      # mov edx,[ebp-0x2A]  ; |biHeight|
    cb.emit(0x3B, 0x55, 0xF4)                      # cmp edx,[ebp-0x0C]  ; param 高
    cb.jne_rel32("close_fail")

    # ---- SetFilePointer → offBits (FILE_BEGIN) ----
    cb.emit(0x8B, 0x45, 0xCA)                      # mov eax,[ebp-0x36]  ; offBits
    cb.push_imm32(0)                               # dwMoveHigh=0
    cb.push_reg(0)                                 # push offBits
    cb.push_mem_ebp(-0x18)                         # push hFile
    cb.push_imm8(0)                                # FILE_BEGIN
    cb.call_iat(_FAKE_IAT["SetFilePointer"] + iat_delta)
    cb.emit(0x83, 0xC4, 0x10)                      # add esp,0x10

    # ---- n = 宽*高*4；把像素直接读进 param 输出缓冲 p[2] ----
    cb.emit(0x8B, 0x45, 0xF0)                      # mov eax,[ebp-0x10]  ; 宽
    cb.emit(0x0F, 0xAF, 0x45, 0xF4)                # imul eax,[ebp-0x0C] ; *高
    cb.emit(0xC1, 0xE0, 0x02)                      # shl eax,2           ; *4
    cb.emit(0x8D, 0x4D, 0xE4)                      # lea ecx,[ebp-0x1C]
    cb.push_reg(1)                                 # push &bytesRead
    cb.push_reg(0)                                 # push n
    cb.emit(0x8B, 0x45, 0xF8)                      # mov eax,[ebp-8]     ; p[2] 缓冲
    cb.push_reg(0)                                 # push 缓冲
    cb.push_mem_ebp(-0x18)                         # push hFile
    cb.call_mem_ebp(-0x14)                         # call pReadFile
    cb.emit(0x83, 0xC4, 0x14)                      # add esp,0x14
    cb.jmp_rel32("close_handle")

    cb.label("close_fail")
    cb.push_mem_ebp(-0x18)                         # push hFile
    cb.call_iat(_FAKE_IAT["CloseHandle"] + iat_delta)
    cb.emit(0x83, 0xC4, 0x04)                      # add esp,4
    cb.jmp_rel32("fail_black")                     # 已关句柄 → 复用清零路径

    cb.label("fail_black")                          # 打开失败 → 全黑（安全）
    cb.emit(0x8B, 0x45, 0xF0)                      # mov eax,[ebp-0x10]  ; 宽
    cb.emit(0x0F, 0xAF, 0x45, 0xF4)                # imul eax,[ebp-0x0C] ; *高
    cb.emit(0xC1, 0xE0, 0x02)                      # shl eax,2           ; 字节数
    cb.emit(0x89, 0xC1)                            # mov ecx,eax         ; 字节计数
    cb.emit(0x8B, 0x7D, 0xF8)                      # mov edi,[ebp-8]     ; p[2]
    cb.emit(0x31, 0xC0)                            # xor eax,eax         ; 存 0
    cb.emit(0xF3, 0xAA)                            # rep stosb           ; 按字节清零
    cb.jmp_rel32("epilogue")                       # 未成功打开句柄，直接收尾

    cb.label("close_handle")
    cb.push_mem_ebp(-0x18)                         # push hFile
    cb.call_iat(_FAKE_IAT["CloseHandle"] + iat_delta)
    cb.emit(0x83, 0xC4, 0x04)                      # add esp,4
    cb.jmp_rel32("epilogue")

    cb.label("epilogue")
    # leave = mov esp,ebp; pop ebp，已经同时还原 ebp 与调用者的 esp。
    # 这里再 pop ebp 会弹两次：ebp 变成调用者的 ebp，ret 取到错误的返回地址。
    cb.emit(0xC9)                                  # leave
    cb.emit(0xC3)                                  # ret

    code = cb.to_bytes()
    if len(code) > _FAKE_FP_OFF:
        raise ValueError("shellcode 过大：%d > %d" % (len(code), _FAKE_FP_OFF))
    blob = bytearray(code)
    blob.extend(b"\xCC" * (_FAKE_FP_OFF - len(code)))
    fp = filepath.encode("ascii") + b"\x00"
    blob.extend(fp)
    blob.extend(b"\xCC" * (_FAKE_RF_OFF - _FAKE_FP_OFF - len(fp)))
    blob.extend(b"ReadFile\x00")
    blob.extend(b"\xCC" * (func_size - len(blob)))
    if len(blob) != func_size:
        raise ValueError("shellcode 长度异常：%d ≠ %d" % (len(blob), func_size))
    return bytes(blob)


def parse_bmp_header(data):
    """解析 BMP 头，失败抛 ValueError。"""
    if len(data) < 54:
        raise ValueError("文件太小，不是有效 BMP")
    if data[0:2] != b"BM":
        raise ValueError("不是 BMP（缺 BM 魔数）")
    fsize = struct.unpack_from("<I", data, 2)[0]
    off_bits = struct.unpack_from("<I", data, 10)[0]
    bi_width = struct.unpack_from("<i", data, 18)[0]
    bi_height = struct.unpack_from("<i", data, 22)[0]
    bi_bitcount = struct.unpack_from("<H", data, 28)[0]
    bi_compression = struct.unpack_from("<I", data, 30)[0]
    return dict(fsize=fsize, off_bits=off_bits, bi_width=bi_width,
                bi_height=bi_height, bi_bitcount=bi_bitcount,
                bi_compression=bi_compression,
                is_bottom_up=bi_height > 0,
                abs_height=abs(bi_height),
                pixel_size=abs(bi_width) * abs(bi_height) * (bi_bitcount // 8))


def validate_bmp(path):
    """校验 BMP：必须 32bpp 无压缩。返回 header。"""
    data = open(path, "rb").read()
    hdr = parse_bmp_header(data)
    if hdr["bi_bitcount"] != 32:
        raise ValueError("BMP 须为 32bpp（实际 %d）" % hdr["bi_bitcount"])
    if hdr["bi_compression"] != 0:
        raise ValueError("BMP 须无压缩 BI_RGB（实际 %d）" % hdr["bi_compression"])
    if len(data) < hdr["off_bits"] + hdr["pixel_size"]:
        raise ValueError("BMP 像素数据不完整")
    return hdr


def convert_bmp_topdown(path, log_func):
    """bottom-up → top-down（shellcode 要求负 biHeight）。返回新路径。"""
    data = bytearray(open(path, "rb").read())
    hdr = parse_bmp_header(data)
    if not hdr["is_bottom_up"]:
        log_func("  BMP 已是 top-down，无需转换", "info")
        return path
    w, h = hdr["bi_width"], hdr["abs_height"]
    row = w * 4
    off = hdr["off_bits"]
    for i in range(h // 2):
        a = off + i * row
        b = off + (h - 1 - i) * row
        data[a:a + row], data[b:b + row] = data[b:b + row], data[a:a + row]
    struct.pack_into("<i", data, 22, -h)
    base, ext = os.path.splitext(path)
    out = base + "_topdown" + ext
    with open(out, "wb") as fp:
        fp.write(bytes(data))
    log_func("  已转换 bottom-up → top-down：%s" % os.path.basename(out), "info")
    return out


# 假截图 payload 的"是否已被真机验证"开关。
#
# 现状（2026-11 代码审查发现，见 docs/code-review-20261121.md 的 R71）：
# 本 shellcode 的栈帧布局仍有硬缺陷，即使 R1-R3 的字节级错误已修，注入后仍会
# 破坏学生端内存，因此**默认禁用**，必须在 Windows 虚拟机里重写并验证后才可打开：
#   1. 54 字节 BMP 头写在 [ebp-0x40..ebp-0x0B]，把 hFile(-0x18)、pReadFile(-0x14)、
#      bytesRead(-0x1C) 全部覆盖；ReadFile 还会把"已读字节数"写进它刚填好的头缓冲区中部。
#   2. [ebp-0x0C]（高）与 [ebp-8]（调用方输出缓冲 p[2]）从未被赋值，读到的是栈垃圾。
#   3. 每个 Win32 调用后的 add esp,X 与 stdcall 自带的清栈叠加，esp 逐次上漂，
#      几次调用后会压到局部区。
# 重写方向：把 BMP 头缓冲挪到局部区之外（或干脆不缓存头、用 SetFilePointer 跳读），
# 参数改用 [ebp+8]/[ebp+0xC]/[ebp+0x10] 直接取，并按 stdcall 去掉多余的 add esp。
FAKE_SCREEN_VERIFIED = False


def _fake_screen_gate(log_func, allow_unverified):
    """未通过真机验证时拒绝写入；返回 True 表示可以继续。"""
    if FAKE_SCREEN_VERIFIED or allow_unverified:
        return True
    log_func("  [已禁用] 假截图 payload 的栈帧布局存在已知缺陷（R71），注入会破坏学生端内存。", "err")
    log_func("  当前仅建议在 Windows 虚拟机里重写验证后再使用；确需实验可加 allow_unverified=True。", "err")
    return False


def apply_fake_screen(dirpath, tgt, bmp_path, log_func, allow_unverified=False):
    """假截图专用流程：准备 BMP → 生成 shellcode → 替换 352B 函数体。

    注意：payload 尚未通过真机验证（见 FAKE_SCREEN_VERIFIED 注释），默认拒绝执行。
    """
    # 局部导入：engine 目前只 import tables/pe，不会与 shellcode 成环；
    # 放在函数内是为了将来 engine 反向引用 shellcode 时不会把包导入变成循环导入。
    from .engine import _atomic_write, _bak_path, _point_offset
    log_func("=" * 60, "head")
    log_func("目标：%s" % tgt["name"], "head")
    if not _fake_screen_gate(log_func, allow_unverified):
        log_func("=" * 60, "head")
        return False
    fs = tgt["files"][0]
    pt = fs["points"][0]
    fp = os.path.join(dirpath, fs["name"].replace('/', os.sep))
    if not os.path.isfile(fp):
        log_func("  [失败] 文件不存在：%s" % fp, "err")
        log_func("=" * 60, "head")
        return False
    # 1. BMP 校验/转换/路径长度
    try:
        validate_bmp(bmp_path)
        bmp_path = convert_bmp_topdown(bmp_path, log_func)
    except Exception as e:
        log_func("  [失败] BMP 校验失败：%s" % e, "err")
        log_func("=" * 60, "head")
        return False
    if len(bmp_path) > _FAKE_MAX_FP:
        log_func("  [失败] BMP 路径 %d 字符 > %d，请放到短路径（如 C:\\os_fake.bmp）"
                 % (len(bmp_path), _FAKE_MAX_FP), "err")
        log_func("=" * 60, "head")
        return False
    # 2. shellcode
    try:
        blob = build_fake_screen_shellcode(bmp_path, pt["func_size"])
    except Exception as e:
        log_func("  [失败] shellcode 生成失败：%s" % e, "err")
        log_func("=" * 60, "head")
        return False
    # 3. 定位 + 校验
    data = open(fp, "rb").read()
    off, err = _point_offset(data, fs, pt)
    if off is None:
        log_func("  [失败] %s" % err, "err")
        log_func("=" * 60, "head")
        return False
    if data[off:off + len(pt["orig"])] != pt["orig"]:
        log_func("  [失败] 入口字节不符（可能已 patch 或版本不同）", "err")
        log_func("=" * 60, "head")
        return False
    # 4. 备份 + 写入 + 回读
    bak = _bak_path(fp, fs)
    if not os.path.exists(bak):
        shutil.copy2(fp, bak)
        log_func("  备份 → %s" % os.path.basename(bak), "info")
    buf = bytearray(data)
    buf[off:off + pt["func_size"]] = blob
    # 与 engine 的 4 处文件 patch 一致：原子替换，避免写一半留下半截 DLL
    _atomic_write(fp, bytes(buf))
    back = open(fp, "rb").read()
    if back[off:off + pt["func_size"]] != blob:
        log_func("  [失败] 回读验证不一致！", "err")
        log_func("=" * 60, "head")
        return False
    log_func("  ✓ FUN_1008CB70 函数体已替换（%d 字节，off=0x%06X）"
             % (pt["func_size"], off), "done")
    log_func("  效果：教师端看到 BMP 固定假画面", "info")
    log_func("=" * 60, "head")
    return True


def apply_fake_screen_mem(log_func, bmp_path, allow_unverified=False):
    """假截图 · 内存版：把 shellcode 直接写进运行中的 StudentLogic.dll。
    无需重启学生端；按实际模块基址修正全部绝对地址（抗 ASLR）。

    注意：payload 尚未通过真机验证（见 FAKE_SCREEN_VERIFIED 注释），默认拒绝执行。
    """
    log_func("=" * 60, "head")
    log_func("目标：假截图（内存版，立即生效）", "head")
    if not _fake_screen_gate(log_func, allow_unverified):
        log_func("=" * 60, "head")
        return False
    pid = _find_pid_by_name("Student.exe")
    if pid is None:
        log_func("  [失败] 未找到 Student.exe（学生端未运行？）", "err")
        log_func("=" * 60, "head")
        return False
    log_func("  PID: %d" % pid, "info")
    base = _get_module_base(pid, "StudentLogic.dll", log_func)
    if base is None:
        log_func("  [失败] 未找到模块 StudentLogic.dll", "err")
        log_func("=" * 60, "head")
        return False
    delta = base - 0x10000000
    log_func("  StudentLogic.dll 基址 = 0x%08X（IAT 修正 delta = 0x%X）"
             % (base, delta), "info")

    # 1. BMP 校验 / 转换 / 路径长度
    try:
        validate_bmp(bmp_path)
        bmp_path = convert_bmp_topdown(bmp_path, log_func)
    except Exception as e:
        log_func("  [失败] BMP 校验失败：%s" % e, "err")
        log_func("=" * 60, "head")
        return False
    if len(bmp_path) > _FAKE_MAX_FP:
        log_func("  [失败] BMP 路径 %d 字符 > %d，请放到短路径（如 C:\\os_fake.bmp）"
                 % (len(bmp_path), _FAKE_MAX_FP), "err")
        log_func("=" * 60, "head")
        return False

    # 2. 生成 shellcode（按实际基址修正绝对地址）
    func_size = 0x160
    try:
        blob = build_fake_screen_shellcode(bmp_path, func_size, delta)
    except Exception as e:
        log_func("  [失败] shellcode 生成失败：%s" % e, "err")
        log_func("=" * 60, "head")
        return False

    # 3. 写内存
    k32 = _k32()
    target = base + 0x0008CB70          # FUN_1008CB70 的 RVA
    h = k32.OpenProcess(_PROCESS_ALL_ACCESS, False, pid)
    if not h:
        log_func("  [失败] OpenProcess 失败 (error=0x%08X)，需管理员"
                 % _last_err(), "err")
        log_func("=" * 60, "head")
        return False
    try:
        # 入口校验：未 patch 时必为 55 8b ec
        ebuf = ctypes.create_string_buffer(3)
        en = wintypes.DWORD(0)
        k32.ReadProcessMemory(h, ctypes.c_void_p(target), ebuf, 3, ctypes.byref(en))
        cur = ebuf.raw[:3]
        if cur == _NOP3:
            log_func("  [跳过] 已是 NOP 状态", "info")
            log_func("=" * 60, "head")
            return True
        if cur != _PROLOGUE3:
            log_func("  [失败] 入口字节不符：%s（版本不同或已改）" % cur.hex(), "err")
            log_func("=" * 60, "head")
            return False
        old = wintypes.DWORD(0)
        if not k32.VirtualProtectEx(h, ctypes.c_void_p(target), func_size,
                                    _PAGE_EXECUTE_READWRITE, ctypes.byref(old)):
            log_func("  [失败] VirtualProtectEx 失败 (error=0x%08X)"
                     % _last_err(), "err")
            log_func("=" * 60, "head")
            return False
        wbuf = ctypes.create_string_buffer(blob, func_size)
        wn = ctypes.c_size_t(0)
        ok = k32.WriteProcessMemory(h, ctypes.c_void_p(target), ctypes.cast(wbuf, ctypes.c_void_p),
                                    func_size, ctypes.byref(wn))
        k32.VirtualProtectEx(h, ctypes.c_void_p(target), func_size,
                             old, ctypes.byref(old))
        if not ok:
            log_func("  [失败] WriteProcessMemory 失败 (error=0x%08X)"
                     % _last_err(), "err")
            log_func("=" * 60, "head")
            return False
        # 回读验证
        vbuf = ctypes.create_string_buffer(func_size)
        vn = ctypes.c_size_t(0)
        k32.ReadProcessMemory(h, ctypes.c_void_p(target), ctypes.cast(vbuf, ctypes.c_void_p),
                              func_size, ctypes.byref(vn))
        if vbuf.raw[:func_size] != blob:
            log_func("  [失败] 回读验证不一致！", "err")
            log_func("=" * 60, "head")
            return False
        log_func("  [OK] 已写入 %d 字节 @ 0x%08X" % (func_size, target), "done")
    finally:
        k32.CloseHandle(h)

    log_func("  效果：教师端看到 BMP 固定假画面（无需重启学生端）", "info")
    log_func("  注意：学生端重启后 patch 丢失，需重新执行", "info")
    log_func("=" * 60, "head")
    return True


