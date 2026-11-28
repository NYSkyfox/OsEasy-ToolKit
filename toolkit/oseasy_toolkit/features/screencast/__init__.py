# -*- coding: utf-8 -*-
"""屏幕广播：把教师画面拉成本地 http 流，再交给外部播放器显示。

    live.py     组播接收 + H.264 分片重组 + 本地 HTTP 服务
    player.py   外部播放器（ffmpeg）的查找与起停

注意：
    这两个模块原先放在 platform/ 下，但它们用的是纯标准库
    （socket / http.server / subprocess），与操作系统无关，
    真正与平台相关的部分在 platform/win/。
"""
