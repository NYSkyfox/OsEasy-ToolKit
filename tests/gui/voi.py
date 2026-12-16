# -*- coding: utf-8 -*-
"""VOI 还原页：四个子页、逐盘表、预览/写入链路、补丁开关、服务与日志。

这一场景自带一套最小 VOI 客户端目录（plugin.json + ImageManageHelper.dll + 一份日志），
并用 `OSEASY_VOI_OSINFO` 指向合成的 OS 信息 dump —— 于是在没有 VOI 驱动的 Linux 上也能
把「读 -> 预览 -> 写入 -> 回读校验 -> 回滚」整条链路跑一遍。样本缺失时退化成「只验界面」。

环境变量必须在**导入本模块时**设好（gui_smoke 在 main() 之前 import 全部场景），否则首页
第一次采集就已经缓存了「未安装」。
"""
from __future__ import annotations

import os
import shutil
import tempfile

from gui._util import ROOT, SAMPLE, pump, pump_until  # noqa: F401

#: 真 VOI 样本（用于拷 DLL 与日志）
VOI_SAMPLE = os.environ.get('OSEASY_VOI_SAMPLE',
                            '/opt/dockers/ghidra/samples/VOI/Platform/client')

#: 本场景自建的最小客户端目录与 OS 信息 dump
VOI_DIR = tempfile.mkdtemp(prefix='voi_client_')
VOI_OSINFO = os.path.join(VOI_DIR, 'osinfo.bin')


def _prepare():
    """建最小客户端目录：plugin.json + plugin/ImageManageHelper.dll + log/VoiClient.log。"""
    os.makedirs(os.path.join(VOI_DIR, 'plugin'), exist_ok=True)
    os.makedirs(os.path.join(VOI_DIR, 'log'), exist_ok=True)
    with open(os.path.join(VOI_DIR, 'plugin.json'), 'w', encoding='utf-8') as handle:
        handle.write('{"serveraddr":"192.168.3.241:678","master":[]}')
    with open(os.path.join(VOI_DIR, 'ports.json'), 'w', encoding='utf-8') as handle:
        handle.write('{"port_core":"567","port_http":"60000"}')
    dll = os.path.join(VOI_SAMPLE, 'plugin', 'ImageManageHelper.dll')
    if os.path.isfile(dll):
        shutil.copy2(dll, os.path.join(VOI_DIR, 'plugin', 'ImageManageHelper.dll'))
    log = os.path.join(VOI_SAMPLE, 'log', 'VoiClient.log')
    if os.path.isfile(log):
        shutil.copy2(log, os.path.join(VOI_DIR, 'log', 'VoiClient.log'))
    else:
        with open(os.path.join(VOI_DIR, 'log', 'VoiClient.log'), 'w', encoding='utf-8') as f:
            f.write('[ComFuncHelper.cpp,CFH_PrintOsInfo,0403]Image[0]: uuid[x] '
                    'ImgType[0:SYS_IMG] RestoreType[1] RestoreDate[1]\n')
    # 合成 VP_OS_INFO：2 条磁盘记录，盘0=每次(1)，盘1=完全开放(0)
    from oseasy_toolkit.domain import voi_os as V
    buf = bytearray(V.OS_SIZE)
    buf[V.DISK_COUNT_OFF] = 2
    buf[V.type_offset(0)] = 1
    buf[V.date_offset(0)] = 1
    name = 'Student-3309'.encode('utf-16-le')
    buf[0:len(name)] = name
    host = 'PC-VOI-TEST'.encode('utf-16-le')
    buf[V.COMPUTER_OFF:V.COMPUTER_OFF + len(host)] = host
    with open(VOI_OSINFO, 'wb') as handle:
        handle.write(bytes(buf))


_prepare()
os.environ['OSEASY_VOI_DIR'] = VOI_DIR
os.environ['OSEASY_VOI_OSINFO'] = VOI_OSINFO
# 备份/dump 写临时目录，不污染仓库根的 outputs/
os.environ['OSEASY_OUTPUT_DIR'] = tempfile.mkdtemp(prefix='voi_out_')


def _dump_byte(offset):
    """读 dump 文件某个偏移的字节；文件正在被后台重写（wb 截断瞬间）时返回 -1。"""
    try:
        with open(VOI_OSINFO, 'rb') as fh:
            data = fh.read()
    except OSError:
        return -1
    return data[offset] if len(data) > offset else -1


def _yes(*_args, **_kwargs):
    """把确认框替换成「是」（GUI 冒烟里不能弹模态）。"""
    return True


def run(app):
    """见模块说明。"""
    from oseasy_toolkit.app.gui.common import notice

    app.nb.select(app.voi)
    tab = app.voi
    pump(app, 0.4)

    # ---- 容器与四个子页 ----
    assert tab.nb.index('end') == 4, tab.nb.index('end')
    titles = [tab.nb.tab(index, 'text') for index in range(4)]
    assert titles == ['概览', '还原模式', '策略与补丁', '组件与日志'], titles
    assert tab.base(), '客户端目录没有被识别'

    # ---- 概览：读到 2 条磁盘记录、策略地址、补丁状态 ----
    read_text = tab.state._labels['read'].cget('text')
    assert '2 条磁盘记录' in read_text, read_text
    assert 'PC-VOI-TEST' in read_text, read_text
    assert len(tab.state.tree.get_children()) == 2
    assert '192.168.3.241' in tab.state._labels['addr'].cget('text')
    assert tab.state._labels['patch'].cget('text').startswith('未打'), \
        tab.state._labels['patch'].cget('text')
    assert '每次' in tab.lbl_state.cget('text'), tab.lbl_state.cget('text')

    # 导出 dump 落盘
    dump = tab.state.dump()
    assert dump and os.path.isfile(dump), dump

    # ---- 还原模式：预览 -> 写入 -> 回读一致 ----
    assert tab.mode.lst.size() == 2
    tab.mode.v_mode.set('还原模式（完全开放）')
    tab.mode.v_date.set('0')
    tab.mode.lst.selection_clear(0, 'end')
    tab.mode.lst.selection_set(0)
    plan = tab.mode.preview()
    assert plan and plan['ok'], plan
    assert str(tab.mode.btn_apply.cget('state')) == 'normal'
    assert '2 个字节' in tab.mode.txt.get('1.0', 'end'), tab.mode.txt.get('1.0', 'end')
    keep = notice.ask_yes_no
    notice.ask_yes_no = _yes
    try:
        assert tab.mode.write() is True
        pump_until(app, lambda: _dump_byte(0xFD5) == 0, timeout=6.0)
    finally:
        notice.ask_yes_no = keep
    raw = open(VOI_OSINFO, 'rb').read()
    assert raw[0xFD5] == 0, '写入没有落到 dump：%d' % raw[0xFD5]
    assert raw[0xFD6] == 0
    assert raw[0xFD5 + 0xC91] == 0
    pump(app, 0.3)
    assert '完全开放' in tab.lbl_state.cget('text'), tab.lbl_state.cget('text')
    assert tab.mode.lst_bak.size() >= 1, '写入前应当生成备份'

    # 回滚回原始值
    tab.mode.lst_bak.selection_set(0)
    notice.ask_yes_no = _yes
    try:
        assert tab.mode.rollback() is True
        pump_until(app, lambda: _dump_byte(0xFD5) == 1, timeout=6.0)
    finally:
        notice.ask_yes_no = keep
    assert open(VOI_OSINFO, 'rb').read()[0xFD5] == 1

    # ---- 策略与补丁：6 站点 -> 打 -> 还原 ----
    assert len(tab.policy.tree.get_children()) == 6
    assert '192.168.3.241' in tab.policy.lbl_addr.cget('text')
    dll = os.path.join(VOI_DIR, 'plugin', 'ImageManageHelper.dll')
    if os.path.isfile(dll):
        notice.ask_yes_no = _yes
        try:
            assert tab.policy.apply_patch() is True
            pump_until(app, lambda: '已打补丁' in tab.policy.lbl_patch.cget('text'),
                       timeout=6.0)
            assert '已打补丁' in tab.policy.lbl_patch.cget('text'), \
                tab.policy.lbl_patch.cget('text')
            assert tab.policy.revert_patch() is True
            pump_until(app, lambda: tab.policy.lbl_patch.cget('text').startswith('未打'),
                       timeout=6.0)
            assert tab.policy.lbl_patch.cget('text').startswith('未打')
        finally:
            notice.ask_yes_no = keep

    # ---- 组件与日志 ----
    assert len(tab.tools.tree.get_children()) >= 1
    assert 'VoiClient.log' in tab.tools.cb_file.cget('values')
    tab.tools.v_filter.set('还原相关')
    text = tab.tools.load_log()
    assert 'RestoreType' in text, text[:200]
    tab.tools.v_filter.set('全部')
    assert tab.tools.load_log()


    # ---- 重启 VOI 客户端：按钮和确认契约（不在冒烟里真的杀进程）----
    assert tab.state.btn_restart.cget("text") == "重启 VOI 客户端"
    assert tab.tools.btn_restart.cget("text") == "重启 VOI 客户端"
    assert hasattr(tab, "restart_client")
    assert str(tab.tools.chk_config.cget("state")) == "normal"
    assert tab.tools.v_config.get() is False
    saved = notice.ask_yes_no
    notice.ask_yes_no = lambda *a, **k: False
    try:
        assert tab.restart_client() is False
        assert tab.tools.restart_client() is False
    finally:
        notice.ask_yes_no = saved
    # 抓策略包控件已移除
    assert not hasattr(tab.policy, "btn_capture")
    assert not hasattr(tab.policy, "v_mode")

    # ---- 退出契约 ----
    tab.shutdown()
    assert tab._closing is True
