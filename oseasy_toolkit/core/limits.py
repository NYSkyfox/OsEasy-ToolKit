# -*- coding: utf-8 -*-
"""协议上限常量：UDP 单包 payload 的字节上限（唯一来源）。

历史实现里这个数散落在 4 处裸字面量（features/mmpc9030.py、features/lisshelper.py、
regress/runner.py、GUI 预览），且 9030 与 8045 的值本来就不同，很容易被误改成"统一值"
而改变发包行为。这里按协议分开命名，调用方只 import 别名，不再各自写数字。

两个值为什么不同（不要合并）：
  * MMPC 9030：服务端一次性 recv 的缓冲区是 1023 字节，超长报文被静默丢弃，
    所以上限 1023（见 README「9030 的 1023 字节上限」）。
  * LissHelper 8045：规范里报文长度字段上限 1024 字节（含结尾），所以上限 1024。
"""
from __future__ import annotations

#: MMPC UDP 9030 单包 payload 上限（字节）。
MMPC9030_MAX_PAYLOAD = 1023

#: LissHelper UDP 8045 单包 payload 上限（字节）。
LISSHELPER8045_MAX_PAYLOAD = 1024

__all__ = ["MMPC9030_MAX_PAYLOAD", "LISSHELPER8045_MAX_PAYLOAD"]
