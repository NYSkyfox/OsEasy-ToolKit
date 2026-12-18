# -*- coding: utf-8 -*-
from __future__ import annotations


def test_teacher_channel_intersection():
    """教师机多选频道：广播 channel 是所选频道掩码的按位或，按交集匹配。"""
    import json as _json
    import socket as _s
    import threading as _t
    import time as _time
    from oseasy_toolkit.core import channel as CH
    from oseasy_toolkit.features.discovery import teacher_finder as F

    # 教师机勾选频道 1+2 -> 2|4=6；本机频道 1（2）或 2（4）都应命中
    multi = '{"channel":6,"msg_id":"teacherip","teacher_ip":"192.168.1.200"}'
    assert F.parse_teacherip(multi, expected_channel=2)["teacher_ip"] == "192.168.1.200"
    assert F.parse_teacherip(multi, expected_channel=4) is not None
    assert F.parse_teacherip(multi, expected_channel=6) is not None
    assert F.parse_teacherip(multi, expected_channel=8) is None
    assert F.parse_teacherip(multi, expected_channel=0) is None
    mp = F.parse_teacherip(multi)
    assert mp["channel"] == 6 and mp["channel_no"] is None, mp
    assert "频道 1、2" in mp["channel_text"] and "掩码 6" in mp["channel_text"], mp
    # 掩码交集：无交集/0 掩码不命中；None 与坏值不过滤
    assert CH.intersects(6, 2) and CH.intersects(6, 4) and CH.intersects(6, 6)
    assert not CH.intersects(6, 8) and not CH.intersects(6, 0)
    assert CH.intersects(4, None) and CH.intersects("bad", 2)

    # 真实 UDP 回环：广播掩码 6，本机掩码 2 应命中，不再报频道不匹配
    probe = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    multi_msg = _json.dumps({"channel": 6, "checksum": 100, "msg_id": "teacherip",
                            "teacher_ip": "192.168.1.201"})

    def multi_sender():
        _time.sleep(0.1)
        s = _s.socket(_s.AF_INET, _s.SOCK_DGRAM)
        try:
            for _ in range(6):
                try:
                    s.sendto(multi_msg.encode("utf-8"), ("127.0.0.1", port))
                except OSError:
                    pass
                _time.sleep(0.1)
        finally:
            s.close()

    _t.Thread(target=multi_sender, daemon=True).start()
    res = F.find_teacher(timeout=2.0, port=port, expected_channel=2,
                         require_lan=False)
    assert res.ok and res.ip == "192.168.1.201", res.to_dict()
    assert res.channel == 6 and res.reason == F.REASON_OK
    assert "频道 1、2" in res.describe(), res.describe()
