#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""截图：VOI 还原页（概览 / 还原模式）。

样本目录与 OS 信息 dump 都在脚本里准备好：`OSEASY_VOI_DIR` 指样本客户端目录，
`OSEASY_VOI_OSINFO` 指一份合成的 0x87D6 dump。这样截图里的磁盘表、还原方式、
策略地址都是**真实内容**，而不是一行「读不到」。
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

#: VOI 样本客户端目录
VOI_SAMPLE = os.environ.get('OSEASY_VOI_SAMPLE',
                            '/opt/dockers/ghidra/samples/VOI/Platform/client')


def _fixture():
    """合成 VP_OS_INFO：3 条磁盘记录（系统盘每次 + 两块数据盘），贴近现场形态。"""
    from oseasy_toolkit.domain import voi_os as V

    buf = bytearray(V.OS_SIZE)
    buf[V.DISK_COUNT_OFF] = 3
    for index, value in enumerate((1, 0, 0)):
        buf[V.type_offset(index)] = value
        buf[V.date_offset(index)] = 1 if value else 0
    name = 'Student-3309'.encode('utf-16-le')
    buf[0:len(name)] = name
    host = 'TEACH-ROOM-09'.encode('utf-16-le')
    buf[V.COMPUTER_OFF:V.COMPUTER_OFF + len(host)] = host
    folder = tempfile.mkdtemp(prefix='voi_shot_')
    path = os.path.join(folder, 'osinfo.bin')
    with open(path, 'wb') as handle:
        handle.write(bytes(buf))
    return path


def main():
    os.environ.setdefault('OSEASY_NO_DPI', '1')
    os.environ.setdefault('OSEASY_SCREENSHOT', '1')
    os.environ['OSEASY_VOI_DIR'] = VOI_SAMPLE
    os.environ['OSEASY_VOI_OSINFO'] = _fixture()

    from oseasy_toolkit.app.gui.app import ToolKitApp
    from PIL import ImageGrab
    from shot_util import grab

    app = ToolKitApp()
    try:
        app.nb.select(app.voi)
        tab = app.voi
        for _ in range(40):
            app.update()
        tab.log('客户端目录与 OS 信息都已读取（驱动 IOCTL 0x222030）', 'ok')
        tab.log('策略地址来自 plugin.json 的 serveraddr', 'info')
        app.update()
        for _ in range(15):
            app.update()
        out = os.path.join(ROOT, 'docs', 'assets', 'images', 'screenshot-voi.png')
        grab(app, out)
        print('saved', out)

        # 第二张：还原模式子页（预览结果要看得见）
        tab.nb.select(1)
        tab.mode.v_mode.set('还原模式（完全开放）')
        tab.mode.v_date.set('0')
        tab.mode.select_system()
        tab.mode.preview()
        app.update()
        for _ in range(15):
            app.update()
        out2 = os.path.join(ROOT, 'docs', 'assets', 'images', 'screenshot-voi-mode.png')
        grab(app, out2)
        print('saved', out2)
    finally:
        app.destroy()
    return 0


if __name__ == '__main__':
    sys.exit(main())
