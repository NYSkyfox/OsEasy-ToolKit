# -*- coding: utf-8 -*-
"""内置的第三方依赖（vendored），原样保留、不放业务代码。

当前内容：psutil 5.9.8（BSD-3-Clause，见 `psutil/LICENSE`）。

为什么能内置：Windows 轮子从 5.9 起是 cp37-abi3，一个二进制覆盖 Python 3.7 以上，
体积约 255 KB，随仓库分发不会明显增大安装包，用户也不必再 pip install。

取不到的场合（非 Windows、32 位解释器与 64 位 pyd 位数不符、文件缺失）导入会失败，
由 `platform/psapi.py` 回落到本仓库既有的 ctypes 实现 —— 这是预期分支，不是错误。
"""

__all__ = []
