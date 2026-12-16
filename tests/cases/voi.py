# -*- coding: utf-8 -*-
"""VOI 还原模式：偏移、结构改写、DLL 补丁、备份回滚、重启客户端。

这些用例只干一件事：把「偏移算错」挡在做任何写盘动作之前。驱动侧写坏是蓝屏，所以纯逻辑
必须先在 Linux 上验证到位；真正调 SDK 的部分只在 Windows 上有意义，这里用环境变量
`OSEASY_VOI_OSINFO` 指向一份 dump 文件，把读写链路整条走通。
"""
from __future__ import annotations

import os
import shutil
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
    keep_out = os.environ.get('OSEASY_OUTPUT_DIR')
    os.environ['OSEASY_VOI_OSINFO'] = path
    os.environ['OSEASY_OUTPUT_DIR'] = tmp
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
        if keep_out is None:
            os.environ.pop('OSEASY_OUTPUT_DIR', None)
        else:
            os.environ['OSEASY_OUTPUT_DIR'] = keep_out
        shutil.rmtree(tmp, ignore_errors=True)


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
    """1061/1058 要翻成「下一步做什么」；BINARY_PATH_NAME 要点拆得开。"""
    from oseasy_toolkit.platform.win import voi_proc as P

    assert '服务被禁用' in P.explain('StartService 失败 1058:')
    assert '不接受停止控制' in P.explain('ControlService 失败 1061:')
    assert P.explain('随便什么输出') == '随便什么输出'
    assert P.explain('') == ''
    quote = chr(34)
    argv = P._split(quote + 'C:' + chr(92) + 'Program Files' + chr(92)
                    + 'VOI' + chr(92) + 'VoiClient.exe' + quote + ' -service')
    assert argv[0].endswith('VoiClient.exe'), argv
    assert argv[1] == '-service'
    assert P._split('') == []


def test_voi_restart_client():
    """重启客户端：杀进程树 -> sc start -> 回查；被禁用时按登记命令行直接拉起。"""
    from oseasy_toolkit.platform.win import voi_proc as P

    state = {'pids': [11740, 3080, 11872], 'killed': [], 'started': [],
             'launched': [], 'set_start': [], 'start_key': 'auto'}

    def pids():
        return list(state['pids'])

    def kill():
        state['killed'].append(1)
        state['pids'] = []
        return True, '已结束 3 个进程'

    def cfg():
        return True, {'start_key': state['start_key'],
                      'binpath': 'C:/VOI/VoiClient.exe -service'}, ''

    def start():
        state['started'].append(1)
        state['pids'] = [5000]
        return True, '[SC] StartService: 成功'

    def launch():
        state['launched'].append(1)
        state['pids'] = [6000]
        return True, '已启动 PID 6000'

    def set_start(kind):
        state['set_start'].append(kind)
        state['start_key'] = 'demand'
        return True, '已把服务改成手动'

    common = {'pids': pids, 'kill': kill, 'cfg': cfg, 'sleep': lambda _s: None}

    # ① 正常路径：结束进程 -> sc start -> 看到新进程
    out = P.restart_client('', start=start, launch=launch, set_start=set_start,
                           **common)
    assert out['ok'] and out['pids'] == [5000]
    assert state['killed'] and state['started'] and not state['launched']
    assert any('结束进程' in one for one in out['steps'])

    # ② 服务被禁用：不调用 sc start，按登记命令行直接拉起
    state.update(pids=[1], killed=[], started=[], launched=[], set_start=[],
                 start_key='disabled')
    out = P.restart_client('', start=start, launch=launch, set_start=set_start,
                           **common)
    assert out['ok'] and out['pids'] == [6000]
    assert state['launched'] and not state['started'] and not state['set_start']
    assert any('被禁用' in one for one in out['steps'])

    # ③ 勾选 allow_config：先把被禁用的服务改成手动，再 sc start
    state.update(pids=[1], killed=[], started=[], launched=[], set_start=[],
                 start_key='disabled')
    out = P.restart_client('', allow_config=True, start=start, launch=launch,
                           set_start=set_start, **common)
    assert out['ok'] and out['pids'] == [5000]
    assert state['set_start'] == ['demand'] and state['started'] and not state['launched']

    # ④ sc start 失败：回落直接拉起
    state.update(pids=[1], killed=[], started=[], launched=[], start_key='manual')

    def bad_start():
        state['started'].append(1)
        return False, 'StartService 失败 1053: 服务没有及时响应'

    out = P.restart_client('', start=bad_start, launch=launch, set_start=set_start,
                           **common)
    assert out['ok'] and out['pids'] == [6000] and state['launched']

    # ⑤ 结束进程失败：直接报错，不继续启动
    state.update(pids=[1], killed=[], started=[], launched=[], start_key='auto')

    def bad_kill():
        return False, '拒绝访问'

    out = P.restart_client('', start=start, launch=launch, kill=bad_kill,
                           pids=pids, cfg=cfg, sleep=lambda _s: None)
    assert out['ok'] is False and '拒绝访问' in out['error']
    assert not state['started'] and not state['launched']

    # ⑥ 拉起后仍看不到进程：如实报错
    state.update(pids=[1], killed=[], started=[], launched=[], start_key='disabled')

    def dead_launch():
        state['launched'].append(1)
        return True, '已启动 PID 9999'

    out = P.restart_client('', start=start, launch=dead_launch, set_start=set_start,
                           **common)
    assert out['ok'] is False and '没有看到' in out['error']
