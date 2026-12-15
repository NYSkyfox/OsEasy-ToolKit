# -*- coding: utf-8 -*-
"""VOI 还原模式：偏移、结构改写、策略解析、DLL 补丁、备份回滚。

这些用例只干一件事：把「偏移算错」挡在做任何写盘动作之前。驱动侧写坏是蓝屏，所以纯逻辑
必须先在 Linux 上验证到位；真正调 SDK 的部分只在 Windows 上有意义，这里用环境变量
`OSEASY_VOI_OSINFO` 指向一份 dump 文件，把读写链路整条走通。
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import tempfile

#: VOI 客户端样本目录（没有就跳过依赖样本的用例）
VOI_SAMPLE = os.environ.get('OSEASY_VOI_SAMPLE',
                            '/opt/dockers/ghidra/samples/VOI/Platform/client')


def _buffer(types=(1, 0), dates=(1, 0), name='Student-3309', host='PC-TEST'):
    """合成一份 VP_OS_INFO：默认 2 条磁盘记录。"""
    from oseasy_toolkit.domain import voi_os as V

    buf = bytearray(V.OS_SIZE)
    buf[V.DISK_COUNT_OFF] = len(types)
    for index, value in enumerate(types):
        buf[V.type_offset(index)] = value
        buf[V.date_offset(index)] = dates[index]
    raw_name = name.encode('utf-16-le')
    buf[0:len(raw_name)] = raw_name
    raw_host = host.encode('utf-16-le')
    buf[V.COMPUTER_OFF:V.COMPUTER_OFF + len(raw_host)] = raw_host
    return bytes(buf)


def test_voi_layout_offsets():
    """偏移必须与驱动/客户端一致：类型 0xFD5、日期 0xFD6，步长 0xC91。"""
    from oseasy_toolkit.domain import voi_os as V

    assert V.OS_SIZE == 0x87D6
    assert (V.DISK_STRIDE, V.DISK_BASE, V.DISK_COUNT_OFF) == (0xC91, 0x34C, 0x80F6)
    assert V.type_offset(0) == 0xFD5
    assert V.date_offset(0) == 0xFD6
    assert V.type_offset(1) == 0xFD5 + 0xC91
    assert V.flag_offset(0) == 0xFD4
    assert (V.EDIT_MODE_OFF, V.DESKTOP_MODE_OFF) == (0xAF8, 0x8101)
    assert V.MAX_DISKS == 10


def test_voi_parse_and_apply():
    """解析、改写、校验：只动扩展位，其余字节必须原样。"""
    from oseasy_toolkit.domain import voi_os as V

    raw = _buffer()
    info = V.parse(raw)
    assert info['ok'] and info['count'] == 2
    assert [one['type'] for one in info['disks']] == [1, 0]
    assert info['computer'] == 'PC-TEST'
    assert info['disks'][0]['mode'] == 'everytime'

    new = V.apply(raw, [0, 1], 0, 0)
    changed = V.diff_offsets(raw, new)
    assert [one[0] for one in changed] == [0xFD5, 0xFD6]
    assert V.parse(new)['disks'][0]['type'] == 0
    for bad in ({'mode': 7}, {'mode': -1}, {'date': 40}):
        try:
            V.apply(raw, [0], bad.get('mode', 1), bad.get('date', 0))
        except ValueError:
            continue
        raise AssertionError('越界参数没有拒绝：%s' % bad)
    try:
        V.apply(raw[:0x100], [0], 1, 0)
    except ValueError:
        pass
    else:
        raise AssertionError('长度不足没有拒绝')

    empty = bytearray(raw)
    empty[V.DISK_COUNT_OFF] = 0
    assert not V.parse(bytes(empty))['ok']
    too_many = bytearray(raw)
    too_many[V.DISK_COUNT_OFF] = 11
    assert not V.parse(bytes(too_many))['ok']


def test_voi_mode_texts():
    """枚举与语言包一致，未知值按「每次」解释（与客户端 default 分支相同）。"""
    from oseasy_toolkit.domain import voi_os as V

    assert V.mode_text(0).endswith('完全开放）')
    assert V.mode_text(1).endswith('每次）')
    assert V.mode_text(2).endswith('每周）')
    assert V.mode_text(3).endswith('每月）')
    assert V.mode_text(4).endswith('每天）')
    assert V.mode_text(9) == V.mode_text(1)
    assert V.mode_key(2) == 'everyweek'


def test_voi_strategy_parse():
    """策略回包：1 字节条数 + n*0xCA，+0x77 类型、+0x78 日期。"""
    from oseasy_toolkit.domain import voi_policy as P

    record = bytearray(P.STRATEGY_SIZE)
    record[P.STRATEGY_TYPE_OFF] = 3
    record[P.STRATEGY_DATE_OFF] = 15
    payload = bytes([1]) + bytes(record)
    hit = P.parse_reply(payload)
    assert hit and hit['count'] == 1
    assert hit['records'][0]['type'] == 3
    assert hit['records'][0]['date'] == 15
    assert hit['records'][0]['mode'] == '每月'
    assert P.parse_reply(b'') is None
    assert P.parse_reply(bytes([0]) + bytes(record)) is None

    blob = b'\x00' * 5 + payload + b'\x00' * 3
    hits = P.find_strategy(blob)
    assert len(hits) == 1 and hits[0]['offset'] == 5
    bad = bytearray(payload)
    bad[1 + P.STRATEGY_TYPE_OFF] = 9
    assert not P.find_strategy(b'\x00' * 5 + bytes(bad))


def test_voi_zmq_frames():
    """ZMTP 3.x 帧切分：greeting + flags/size/body；坏结构要如实报 incomplete。"""
    from oseasy_toolkit.domain import voi_policy as P

    greeting = b'\xff' + b'\x00' * 63
    body = b'hello'
    frame = bytes([0]) + struct.pack('>Q', len(body)) + body
    cut = P.frames(greeting + frame)
    assert cut['complete'] is True
    assert len(cut['frames']) == 1 and cut['frames'][0]['body'] == body
    broken = P.frames(greeting + bytes([0]) + struct.pack('>Q', 999) + body)
    assert broken['complete'] is False


def test_voi_patch_sites():
    """6 个补丁站点（3 类型 + 3 日期）与原版 DLL 字节必须对得上。"""
    from oseasy_toolkit.features.voi import patch as P

    offsets = [one[1] for one in P.SITES]
    assert offsets == [0x4AFB9, 0x4AFDF, 0x4AE26, 0x4AE4C, 0x4ABF9, 0x4AC22]
    assert sum(1 for one in P.SITES if one[2] == P.PATTERN_TYPE) == 3
    assert len(P.NOP) == len(P.PATTERN_TYPE) == 7
    assert P.PATTERN_TYPE.hex() == '88843bd50f0000'
    assert P.PATTERN_DATE.hex() == '88843bd60f0000'


def test_voi_patch_apply_revert():
    """在真样本副本上打补丁/还原：幂等、拒绝错版本、字节级可逆。"""
    from oseasy_toolkit.features.voi import patch as P

    source = os.path.join(VOI_SAMPLE, 'plugin', 'ImageManageHelper.dll')
    if not os.path.isfile(source):
        print('    (跳过：没有 VOI 样本 %s)' % source)
        return
    tmp = tempfile.mkdtemp()
    target = os.path.join(tmp, 'ImageManageHelper.dll')
    shutil.copy2(source, target)
    original = open(source, 'rb').read()
    try:
        info = P.status(target)
        assert info['intact'] == 6 and info['unknown'] == 0
        assert info['known_version'] is True
        result = P.apply(target)
        assert result['ok'] and result['changed'] == 6
        patched = open(target, 'rb').read()
        for _key, offset, _pattern, _label in P.SITES:
            assert patched[offset:offset + 7] == P.NOP
        allowed = set()
        for _key, offset, _pattern, _label in P.SITES:
            allowed.update(range(offset, offset + 7))
        diff = [i for i in range(len(original)) if original[i] != patched[i]]
        assert set(diff) <= allowed
        again = P.apply(target)
        assert again['ok'] and '已经' in again['error']
        reverted = P.revert(target)
        assert reverted['ok']
        assert open(target, 'rb').read() == original
        broken = bytearray(original)
        broken[0x4AFB9] = 0xCC
        open(target, 'wb').write(bytes(broken))
        refused = P.apply(target)
        assert refused['ok'] is False and '不符' in refused['error']
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_voi_restore_roundtrip():
    """读 -> 计划 -> 写入 -> 回读校验 -> 回滚（走 OSEASY_VOI_OSINFO 文件钩子）。"""
    from oseasy_toolkit.features.voi import restore as R

    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, 'osinfo.bin')
    raw = _buffer()
    open(path, 'wb').write(raw)
    keep = os.environ.get('OSEASY_VOI_OSINFO')
    os.environ['OSEASY_VOI_OSINFO'] = path
    try:
        info = R.read('')
        assert info['ok'] and info['info']['count'] == 2
        plan = R.plan(info['raw'], [0], 0, 0)
        assert plan['ok'] and plan['diff_count'] == 2
        bad = R.plan(info['raw'], [5], 0, 0)
        assert not bad['ok'] and bad['problems']
        result = R.apply(info['raw'], [0], 0, 0, base='', allow_unprivileged=True)
        assert result['ok'], result
        assert result['verified'] is True
        assert os.path.isfile(result['backup'])
        after = open(path, 'rb').read()
        assert after[0xFD5] == 0 and after[0xFD6] == 0
        done = R.rollback(result['backup'], base='')
        assert done['ok'], done
        assert open(path, 'rb').read()[0xFD5] == 1
    finally:
        if keep is None:
            os.environ.pop('OSEASY_VOI_OSINFO', None)
        else:
            os.environ['OSEASY_VOI_OSINFO'] = keep
        shutil.rmtree(tmp, ignore_errors=True)


def test_voi_policy_config():
    """plugin.json 的 serveraddr 解析、临时改写、还原与未还原检测。"""
    from oseasy_toolkit.features.voi import policy as P

    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, 'plugin.json')
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump({'serveraddr': '10.0.0.9:678', 'master': []}, handle)
    try:
        addr = P.server_addr(tmp)
        assert addr['ok'] and addr['host'] == '10.0.0.9' and addr['port'] == 678
        assert P.pending_restore(tmp) is False
        ok, backup = P.set_server_addr('127.0.0.1:5555', tmp)
        assert ok and os.path.isfile(backup)
        assert P.server_addr(tmp)['host'] == '127.0.0.1'
        assert P.pending_restore(tmp) is True
        done, _msg = P.restore_server_addr(tmp)
        assert done and P.server_addr(tmp)['host'] == '10.0.0.9'
        assert P.pending_restore(tmp) is False
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump({'serveraddr': 'tcp://192.168.1.5'}, handle)
        addr = P.server_addr(tmp)
        assert addr['ok'] and addr['host'] == '192.168.1.5'
        assert addr['port'] == P.DEFAULT_PORT
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_voi_relay_forwards():
    """本地转发：把字节原样送到目标，同时落进抓包缓冲。"""
    import socket
    import threading
    import time

    from oseasy_toolkit.features.voi import policy as P

    received = []
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', 0))
    server.listen(1)
    target_port = server.getsockname()[1]

    def serve():
        try:
            conn, _addr = server.accept()
            data = conn.recv(64)
            received.append(data)
            conn.sendall(b'PONG' + data)
            time.sleep(0.2)
            conn.close()
        except OSError:
            pass
    threading.Thread(target=serve, daemon=True).start()
    relay = P.Relay('127.0.0.1', target_port)
    ok, msg = relay.start()
    assert ok, msg
    try:
        client = socket.create_connection(('127.0.0.1', relay.listen_port), timeout=5)
        client.sendall(b'PING')
        reply = client.recv(64)
        client.close()
        assert received and received[0] == b'PING'
        assert reply == b'PONGPING'
        deadline = time.time() + 3
        while time.time() < deadline and len(relay.captured()) < 8:
            time.sleep(0.05)
        blob = relay.captured()
        assert b'PING' in blob and b'PONGPING' in blob
    finally:
        relay.stop()
        server.close()


def test_voi_home_row():
    """首页那一行：读到就显示，读不到写原因；不抛异常。"""
    from oseasy_toolkit.features.home import status

    one = status.voi_of(reader=lambda: {'text': '每次', 'ok': True, 'mode': 'everytime'})
    assert one['ok'] and one['text'] == '每次'
    two = status.voi_of(reader=lambda: {'text': '未安装 VOI 客户端', 'ok': False})
    assert two['ok'] is False and '未安装' in two['text']

    def boom():
        raise RuntimeError('driver gone')
    three = status.voi_of(reader=boom)
    assert three['ok'] is False and 'driver gone' in three['text']


def test_voi_page_registered():
    """页签登记三处必须一致（少一处页面要么不显示、要么导入整包）。"""
    from oseasy_toolkit.app.gui import constants
    from oseasy_toolkit.app.gui import pages
    from oseasy_toolkit.app.gui.pages.home.tab import CARD_FIELDS
    from oseasy_toolkit.app.gui.shell import notebook

    attrs = [one[0] for one in constants.TAB_SPECS]
    assert 'voi' in attrs
    assert 'voi' in constants.TAB_ATTRS
    assert notebook.TAB_MODULES['VoiTab'] == 'oseasy_toolkit.app.gui.pages.voi'
    assert pages._MODULES['VoiTab'] == 'voi'
    assert 'VoiTab' in pages.__all__
    assert 'voi' in [field for field, _label in CARD_FIELDS['oseasy']]


def test_voi_logs_keys():
    """日志筛选关键词在三个模块间共用一份（改一处不会漏）。"""
    from oseasy_toolkit.features.voi import logs as L

    assert 'RestoreType' in L.RESTORE_KEYS
    assert any('strategy' in one.lower() for one in L.POLICY_KEYS)
    text = 'a RestoreType[1]\nb nothing\nc STRATEGY'
    assert L.grep(text, L.RESTORE_KEYS) == ['a RestoreType[1]']
    assert L.grep(text, L.POLICY_KEYS) == ['c STRATEGY']
    assert L.log_files('/nonexistent') == []


def test_voi_service_config():
    """`sc qc` 解析与启动类型设置：1058 的根因就藏在这行 START_TYPE 里。"""
    from oseasy_toolkit.platform.win import svc_cfg as C

    quote = chr(34)
    text = chr(10).join([
        'SERVICE_NAME: VoiClient',
        '        TYPE               : 10  WIN32_OWN_PROCESS',
        '        START_TYPE         : 4   DISABLED',
        '        BINARY_PATH_NAME   : ' + quote + 'C:' + chr(92) + 'voi' + chr(92)
        + 'VoiClient.exe' + quote + ' -service',
    ])
    info = C.parse_sc_qc(text)
    assert info['start_key'] == 'disabled', info
    assert info['start_type'] == 'DISABLED'
    assert 'VoiClient.exe' in info['binpath']
    assert C.start_label('disabled') == '已禁用'
    assert C.start_label('demand') == '手动'
    assert C.parse_sc_qc('FAILED 1060:')[ 'exists'] is False

    calls = []

    def run(argv):
        calls.append(argv)
        return 0, '[SC] ChangeServiceConfig SUCCESS'

    ok, msg = C.set_start_type('VoiClient', 'demand', run=run)
    assert ok and calls[0][:4] == ['sc', 'config', 'VoiClient', 'start=']
    assert calls[0][4] == 'demand'
    assert C.set_start_type('VoiClient', 'weird', run=run)[0] is False


def test_voi_process_helpers():
    """1061/1058 要翻成「下一步做什么」；命令行要点拆得开。"""
    from oseasy_toolkit.platform.win import voi_proc as P

    assert '服务被禁用' in P.explain('StartService 失败 1058:')
    assert '不接受停止控制' in P.explain('ControlService 失败 1061:')
    assert P.explain('随便什么输出') == '随便什么输出'
    quote = chr(34)
    argv = P._split(quote + 'C:' + chr(92) + 'Program Files' + chr(92)
                    + 'VOI' + chr(92) + 'VoiClient.exe' + quote + ' -service')
    assert argv[0].endswith('VoiClient.exe'), argv
    assert argv[1] == '-service'
    out = P.restart('none')
    assert out['ok'] and out['steps']
    assert P.restart('bogus')['ok'] is False
    state = P.state('')
    assert set(('service', 'pids', 'connections')) <= set(state)


def test_voi_grab_flows():
    """抓包文件格式：按流拼接 + 索引可回流，策略回包在拼接后仍能找到。"""
    from oseasy_toolkit.domain import voi_policy as VPP
    from oseasy_toolkit.features.voi import grab
    import tempfile as _tmp

    payload = bytes(range(64))
    blob, index = grab.flows_blob([('a', payload), ('b', b'')])
    assert len(blob) == 64 and len(index) == 1 and index[0]['offset'] == 0

    record = bytearray(VPP.STRATEGY_SIZE)
    record[VPP.STRATEGY_TYPE_OFF] = 2
    record[VPP.STRATEGY_DATE_OFF] = 3
    reply = bytes([1]) + bytes(record)
    framed, _idx = grab.flows_blob([('x', b'\x00' * 4 + reply)])
    hits = grab.hits_of(framed)
    assert hits and hits[0]['records'][0]['mode'] == '每周', hits

    folder = _tmp.mkdtemp()
    try:
        path, side = grab.save_flows(folder, [('k', reply)])
        assert os.path.isfile(path) and os.path.isfile(side)
        back, idx = grab.load_flows(path)
        assert back == reply and idx[0]['length'] == len(reply)
        assert grab.file_paths(path)[1] == side
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_voi_grab_modes():
    """体检文字要有四要素；非 Windows 上被动抓包必须明确拒绝。"""
    import sys as _sys

    from oseasy_toolkit.features.voi import grab

    info = grab.audit('')
    for word in ('策略地址', '服务', '进程', '连接'):
        assert word in info['text'], info['text']
    if not _sys.platform.startswith('win'):
        out = grab.capture_passive(5)
        assert out['ok'] is False
        assert 'Windows' in out['error'], out['error']
        relay = grab.capture_relay(5, base='')
        assert relay['ok'] is False


def test_voi_passive_direction():
    """被动抓包两个方向都要留：策略回包是 sport=678，只留 dport 会永远解析不出策略。"""
    from oseasy_toolkit.features.voi import grab

    request = {'proto': 'TCP', 'src': '10.0.0.2', 'sport': 51234,
               'dst': '10.0.0.9', 'dport': 678}
    reply = {'proto': 'TCP', 'src': '10.0.0.9', 'sport': 678,
             'dst': '10.0.0.2', 'dport': 51234}
    assert grab.keep_packet(request, 678)
    assert grab.keep_packet(reply, 678), '策略回包方向必须保留'
    assert not grab.keep_packet({'proto': 'TCP', 'sport': 5000, 'dport': 80}, 678)
    assert not grab.keep_packet({'proto': 'UDP', 'sport': 678, 'dport': 678}, 678)
    assert not grab.keep_packet(None, 678)
