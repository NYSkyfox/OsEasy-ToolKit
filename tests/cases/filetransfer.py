# -*- coding: utf-8 -*-
"""8555 文件控制 / 9100 文件数据：TLV、控制握手、真实文件回环。"""
from __future__ import annotations

import os
import socket
import struct
import tempfile
import time


def test_filetransfer_protocol():
    from oseasy_toolkit.core import protocol as P
    from oseasy_toolkit.features.proto9003 import filetransfer as FT

    recs, rest = FT.parse_records(P.tlv_record(6) + P.tlv_record(7) + b"\x01")
    assert [(t, p) for t, p in recs] == [(6, b""), (7, b"")], recs
    assert rest == b"\x01"
    assert FT.parse_records(b"\x04\x00\x00\x00\x06\x00\x00\x00")[0] == [(6, b"")]
    assert FT.response_status(struct.pack("<I", 3) + b"\x00" * 8) == 3
    assert FT.response_status(b"") is None
    hdr = P.file_data_header_record(3, name="a.txt", encoding="utf-8")
    assert hdr[:8] == struct.pack("<II", 4 + 12 + 5, 0)
    assert hdr[8:] == struct.pack("<III", 3, 0, 5) + b"a.txt"
    body = P.file_data_record(b"abc")
    assert body[:8] == struct.pack("<II", 4 + 4 + 3, 2) and body[12:] == b"abc"


def test_filetransfer_roundtrip():
    from oseasy_toolkit.core import protocol as P
    from oseasy_toolkit.features.proto9003 import filetransfer as FT
    from oseasy_toolkit.features.proto9003 import student as S

    tmp = tempfile.mkdtemp(prefix="oseasy_ft_")
    src = os.path.join(tmp, "作业样例.txt")
    data = ("OsEasy 文件下发测试\n" * 500).encode("utf-8")
    with open(src, "wb") as fh:
        fh.write(data)
    out_dir = os.path.join(tmp, "received")
    rx = S.FileReceiver(port=19100, out_dir=out_dir)
    rx.start()
    srv = FT.FileTransferServer(port=18555)
    srv.start()
    ctrl = None
    try:
        ctrl = socket.create_connection(("127.0.0.1", 18555), timeout=2)
        ctrl.sendall(P.tlv_record(6) + P.tlv_record(7))
        assert srv.wait_for_client("127.0.0.1", 2.0)
        result = srv.send_file("127.0.0.1", src, remote_dir=r"C:\Temp",
                               data_port=19100, wait_control=1.0)
        assert result["ok"] and result["sent"] == len(data), result
        assert result["control"] is True and result["ready"] is True
        assert result["done"] is True, result
        # 8555 控制连接先收到 file-offer(type=3)，含 UTF-16 文件名与目标目录
        ctrl.settimeout(2.0)
        raw = ctrl.recv(4096)
        recs, _ = FT.parse_records(raw)
        assert recs and recs[0][0] == FT.TYPE_FILE_OFFER_CTRL, recs
        offer = recs[0][1]
        assert P.utf16("作业样例.txt") in offer
        assert P.utf16(r"C:\Temp") in offer
        # 9100 落盘
        dest = os.path.join(out_dir, "作业样例.txt")
        deadline = time.time() + 2
        while time.time() < deadline and not os.path.isfile(dest):
            time.sleep(0.02)
        assert os.path.isfile(dest), os.listdir(out_dir)
        with open(dest, "rb") as fh:
            assert fh.read() == data
        # 没有 8555 连接时仍可直推 9100
        rx2 = S.FileReceiver(port=19101, out_dir=os.path.join(tmp, "direct"))
        rx2.start()
        try:
            direct = FT.send_data_file("127.0.0.1", src, data_port=19101)
            assert direct["ok"] and direct["ready"] is True, direct
            assert os.path.isfile(os.path.join(tmp, "direct", "作业样例.txt"))
        finally:
            rx2.stop()
        # 8555 学生控制客户端：ready/ack → 收 file-offer(3) → 回 response(5)
        srv2 = FT.FileTransferServer(port=18556)
        srv2.start()
        offers = []
        cli2 = S.FileControlClient(
            "127.0.0.1", port=18556,
            on_offer=lambda name, _payload: offers.append(name))
        cli2.start()
        try:
            assert srv2.wait_for_client("127.0.0.1", 2.0)
            assert srv2.send_offer("127.0.0.1", src, remote_dir=r"C:\Temp")
            deadline = time.time() + 2
            while time.time() < deadline and not offers:
                time.sleep(0.02)
            assert offers and offers[0] == "作业样例.txt", offers
            deadline = time.time() + 2
            sent = False
            while time.time() < deadline and not sent:
                sent = cli2.send_response(3)
                time.sleep(0.02)
            assert sent, "8555 response 未发出"
            deadline = time.time() + 2
            resp = []
            while time.time() < deadline:
                resp = [rec for rec in srv2.records if rec[1] == FT.TYPE_RESPONSE]
                if resp:
                    break
                time.sleep(0.02)
            assert resp and FT.response_status(resp[0][2]) == 3, resp
            assert len(resp[0][2]) == 1312, len(resp[0][2])
        finally:
            cli2.stop()
            srv2.stop()
    finally:
        if ctrl is not None:
            ctrl.close()
        srv.stop()
        rx.stop()
