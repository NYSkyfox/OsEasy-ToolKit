# -*- coding: utf-8 -*-
"""x86 机器码发射器：字节拼接 + 短跳/长跳回填（纯字节操作，无业务语义）。"""
from __future__ import annotations

import struct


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
