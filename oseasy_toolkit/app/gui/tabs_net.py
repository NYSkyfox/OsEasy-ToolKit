# -*- coding: utf-8 -*-
"""网络页签聚合出口：9030（命令 + Agent）、8045、ARP。

实现已按职责拆到 app/gui/tabs/ 下（base_udp / mmpc9030 / agent / liss8045 / arp），
本模块只保留 import，供 app.py 与外部脚本按旧路径导入。
"""
from __future__ import annotations

# gui_smoke 会替换本模块上的 filedialog（TN.filedialog.xxx = ...）：它拿到的是
# tkinter.filedialog 模块对象本身，替换对所有引用方生效，所以这个导出必须保留。
from tkinter import filedialog

from oseasy_toolkit.app.gui.tabs import (ArpTab, Liss8045Tab, Mmpc9030Tab,
                                         UdpBatchTab)

__all__ = ["UdpBatchTab", "Mmpc9030Tab", "Liss8045Tab", "ArpTab", "filedialog"]
