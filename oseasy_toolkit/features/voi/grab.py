# -*- coding: utf-8 -*-
"""抓策略包的两种方式：被动抓包（优先）与本地转发（兜底）。

为什么默认被动：现场 `sc stop VoiClient` 返回 1061、`sc start` 返回 1058，客户端是 3 个进程的
树、杀掉不一定自己回来。既然「让它重连」这么难，就先别动它 —— 直接抓 678 端口现有的流量，
只在用户明确选择「重启客户端」时才走转发方案。

两种方式产出的文件同构：按流顺序拼接的原始字节 + 一份 `.json` 索引（偏移/长度/四元组），
解析仍然交给 `domain.voi_policy.find_strategy`，所以抓包、落盘、解析三条链路可以分别测。
"""
from __future__ import annotations

import json
import os
import threading
import time

from oseasy_toolkit.domain import voi_policy
from oseasy_toolkit.features.voi import policy
from oseasy_toolkit.platform.win import voi_proc

__all__ = ["DEFAULT_PORT", "audit", "capture_passive", "capture_relay", "keep_packet",
           "save_flows", "load_flows", "flows_blob", "hits_of", "file_paths"]

#: 管理端 ZMQ 端口（与 policy.DEFAULT_PORT 同源）
DEFAULT_PORT = policy.DEFAULT_PORT

#: 单条流最多缓存多少字节（够放下策略回包，又不至于把镜像流量吞进来）
FLOW_MAX = 1 << 20

#: 被动抓包的抓取上限（秒）
PASSIVE_MAX = 300.0


def audit(base=''):
    """抓包前体检：策略地址、服务状态/启动类型、进程、到 678 的连接。

    返回 dict(ok/text/addr/state)。text 是给人看的一句话结论 —— 界面直接显示它，
    比一堆字段更容易判断「到底该不该重启客户端」。
    """
    addr = policy.server_addr(base)
    port = addr.get('port') or DEFAULT_PORT
    state = voi_proc.state(base, host=addr.get("host") or "", port=port)
    conns = state.get("connections") or []
    pids = state.get("pids") or []
    parts = []
    if addr.get('ok'):
        parts.append('策略地址 %s' % addr.get('raw'))
    else:
        parts.append('策略地址未知（%s）' % (addr.get('error') or '未配置'))
    parts.append('服务 %s / 启动类型 %s' % (
        (state.get('service') or {}).get('state') or '未知',
        state.get('start_label') or '未知'))
    parts.append('进程 %s' % (('、'.join(str(p) for p in pids)) if pids else '未运行'))
    parts.append('到 %s 的连接 %d 条' % (addr.get('raw') or '管理端', len(conns)))
    return {'ok': bool(addr.get('ok')), 'text': '；'.join(parts), 'addr': addr,
            'state': state, 'port': port, 'connections': conns}


def flows_blob(flows):
    """[(key, bytes)] -> (blob, index)。index 记录每段的 {offset,length,key}。"""
    blob = bytearray()
    index = []
    for key, data in flows:
        piece = bytes(data or b'')
        if not piece:
            continue
        index.append({'offset': len(blob), 'length': len(piece), 'key': list(key)})
        blob.extend(piece)
    return bytes(blob), index


def save_flows(folder, flows, tag='VOI-policy'):
    """落盘：`<tag>-时间.bin` + 同名 `.json` 索引。返回 (bin_path, json_path)。"""
    blob, index = flows_blob(flows)
    os.makedirs(folder, exist_ok=True)
    stem = os.path.join(folder, '%s-%s' % (tag, time.strftime('%Y%m%d-%H%M%S')))
    bin_path = stem + '.bin'
    json_path = stem + '.json'
    with open(bin_path, 'wb') as handle:
        handle.write(blob)
    with open(json_path, 'w', encoding='utf-8') as handle:
        json.dump({'created': time.strftime('%Y-%m-%d %H:%M:%S'),
                   'size': len(blob), 'flows': index}, handle,
                  ensure_ascii=False, indent=2)
    return bin_path, json_path


def load_flows(bin_path):
    """读回 (blob, index)；没有索引就当整段一条流。"""
    with open(bin_path, 'rb') as handle:
        blob = handle.read()
    index = []
    side = os.path.splitext(bin_path)[0] + '.json'
    if os.path.isfile(side):
        try:
            with open(side, 'r', encoding='utf-8') as handle:
                index = (json.load(handle) or {}).get('flows') or []
        except (OSError, ValueError):
            index = []
    return blob, index


def hits_of(blob):
    """在拼接后的字节里找策略回包；按条数多、位置靠前排序。"""
    return voi_policy.find_strategy(blob)


def file_paths(bin_path):
    """(bin, json) 两个路径。"""
    stem = os.path.splitext(bin_path)[0]
    return bin_path, stem + '.json'


def keep_packet(rec, port):
    """这条记录要不要留：678 的两个方向都留。

    请求是 dport=678（客户端 → 管理端），策略回包是 sport=678（管理端 → 客户端）。
    只留 dport 方向曾导致「抓到数据但永远解析不出策略」，所以两个方向都收，
    再按四元组分成不同的流分别扫。
    """
    if not rec:
        return False
    if rec.get('proto') != 'TCP':
        return False
    want = int(port or 0)
    return rec.get('dport') == want or rec.get('sport') == want

def capture_passive(seconds=60.0, base='', port=0, stop_when_found=True,
                    own_only=True, join_multicast=False):
    """被动抓 678 端口（Npcap/raw socket），不动客户端。返回 dict。

    own_only=True 时只保留本机发出的方向（客户端 → 管理端），因为策略回包在下行方向；
    两个方向都留会把文件撑大，却没有额外信息。
    """
    from oseasy_toolkit.features.capture import live

    out = {'ok': False, 'mode': 'passive', 'error': '', 'steps': [], 'bytes': 0,
           'packets': 0, 'flows': 0, 'file': '', 'summary': None}
    info = policy.server_addr(base)
    want_port = int(port or info.get('port') or DEFAULT_PORT)
    host = info.get('host') or ''
    if not live.is_windows():
        out['error'] = '被动抓包需要 Windows（raw socket）'
        return out
    if not live.is_admin():
        out['error'] = '被动抓包需要管理员权限（raw socket）'
        return out
    holder = {'lock': threading.Lock(), 'flows': {}, 'order': [], 'packets': 0,
              'bytes': 0}

    def on_packet(rec):
        if not rec:
            return
        payload = rec.get('payload') or b''
        if not payload:
            return
        if rec.get('proto') != 'TCP':
            return
        if not keep_packet(rec, want_port):
            return
        key = (rec.get('src'), rec.get('sport'), rec.get('dst'), rec.get('dport'))
        with holder['lock']:
            flows = holder['flows']
            if key not in flows:
                flows[key] = bytearray()
                holder['order'].append(key)
            buf = flows[key]
            buf.extend(payload)
            if len(buf) > FLOW_MAX:
                del buf[:len(buf) - FLOW_MAX]
            holder['packets'] += 1
            holder['bytes'] += len(payload)

    cap = live.LiveCapture(mode='auto', ports=[want_port], on_packet=on_packet,
                           hosts=host, join_multicast=join_multicast)
    try:
        cap.start()
    except Exception as exc:                          # noqa: BLE001 - 权限/Npcap 缺失
        out['error'] = '%s: %s' % (type(exc).__name__, exc)
        return out
    out['steps'].append('被动抓包：端口 %d%s' % (want_port, ('，主机 %s' % host) if host else ''))
    deadline = time.time() + max(5.0, min(PASSIVE_MAX, float(seconds or 60.0)))
    found = None
    try:
        while time.time() < deadline:
            time.sleep(0.2)
            if not stop_when_found:
                continue
            with holder['lock']:
                snapshot = [(k, bytes(v)) for k, v in holder['flows'].items()]
            blob, _index = flows_blob(snapshot)
            hits = hits_of(blob)
            if hits:
                found = hits
                out['steps'].append('已抓到策略回包，提前结束')
                break
    finally:
        try:
            cap.stop()
        except Exception:                             # noqa: BLE001 - 收尾
            pass
    stats = cap.describe()
    with holder['lock']:
        snapshot = [(k, bytes(v)) for k, v in holder['flows'].items()]
    out['packets'] = holder['packets']
    out['bytes'] = holder['bytes']
    out['flows'] = len(snapshot)
    if stats.get('notes'):
        out['steps'].extend(str(n) for n in stats['notes'])
    if not snapshot:
        out['error'] = ('没有抓到 %d 端口的 TCP 载荷：客户端可能没连管理端，或抓包需要管理员/'
                        'Npcap。先用「检查状态」看到 %d 端口的连接再抓。' % (want_port, want_port))
        return out
    folder = policy.captures_dir()
    try:
        bin_path, json_path = save_flows(folder, snapshot, tag='VOI-passive')
    except OSError as exc:
        out['error'] = '写抓包文件失败：%s: %s' % (type(exc).__name__, exc)
        return out
    out['file'] = bin_path
    blob, _index = flows_blob(snapshot)
    if not out['summary']['strategies']:
        out['steps'].append(
            '没有找到策略回包：客户端只在登录、切换桌面或收到推送时请求一次，'
            '请在抓取期间触发一次（重登桌面 / 管理台改一次策略）后再抓。')
    out['summary'] = {'size': len(blob), 'flows': len(snapshot),
                      'strategies': found if found is not None else hits_of(blob),
                      'sidecar': json_path}
    out['ok'] = True
    return out


def capture_relay(seconds=30.0, base='', restart='none', wait_connect=30.0,
                  allow_config=False, hold_idle=5.0):
    """本地转发抓包：把 serveraddr 临时指向本机，转发到真服务端并落盘。

    与旧实现的三处差别（对应 2026-12-15 现场）：

      1. 重启方式由调用方指定（service/process/none），失败原因用 `voi_proc.explain` 翻成人话；
      2. 先等**第一条连接**出现再计时 —— 之前固定 20 秒，客户端根本没重连也照样等到超时；
      3. 抓到策略回包就提前收工，不必等满。
    """
    out = {'ok': False, 'mode': 'relay', 'error': '', 'steps': [], 'bytes': 0,
           'packets': 0, 'connections': 0, 'file': '', 'summary': None}
    info = policy.server_addr(base)
    if not info.get('ok'):
        out['error'] = info.get('error') or '读不到 serveraddr'
        return out
    relay = policy.Relay(info['host'], info['port'])
    started, msg = relay.start()
    if not started:
        out['error'] = '起转发失败：%s' % msg
        return out
    out['steps'].append('转发 %s -> %s:%s' % (relay.address, info['host'], info['port']))
    changed, backup = policy.set_server_addr(relay.address, base)
    if not changed:
        relay.stop()
        out['error'] = '改 plugin.json 失败：%s' % backup
        return out
    out['steps'].append('plugin.json 已指向本机（备份 %s）' % os.path.basename(backup))
    if str(restart or 'none').lower() == 'none':
        # 不重启就只能靠用户在这段时间内手工重连（重登桌面 / 托盘重新登录）
        wait_connect = max(float(wait_connect or 0.0), 60.0)
        out['steps'].append(
            '请在这 %d 秒内手工让客户端重连（重登桌面或重启客户端）' % int(wait_connect))

    try:
        outcome = voi_proc.restart(restart, base=base, allow_config=allow_config)
        out['steps'].extend(outcome.get('steps') or [])
        if not outcome.get('ok'):
            out['error'] = outcome.get('error') or '重启客户端失败'
            out['steps'].append('重启失败，未进入抓取：%s' % out['error'])
            return out
        deadline = time.time() + max(5.0, float(wait_connect or 30.0))
        while time.time() < deadline and relay.connections == 0:
            time.sleep(0.2)
        out['connections'] = relay.connections
        if relay.connections == 0:
            out['error'] = ('等了 %d 秒没有客户端连上来：它没有重连，或 678 连接不在本机'
                            '（先点「检查状态」看连接与进程）' % int(wait_connect or 30))
            return out
        out['steps'].append('客户端已连上转发端口，开始计时')
        deadline = time.time() + max(3.0, float(seconds or 30.0))
        last_size = 0
        last_change = time.time()
        while time.time() < deadline:
            time.sleep(0.2)
            blob = relay.captured()
            if len(blob) != last_size:
                last_size = len(blob)
                last_change = time.time()
            elif time.time() - last_change > float(hold_idle or 5.0):
                out['steps'].append('%.0f 秒没有新数据，提前结束' % (hold_idle or 5.0))
                break
            if hits_of(blob):
                out['steps'].append('已抓到策略回包，提前结束')
                break
    finally:
        done, why = policy.restore_server_addr(base)
        out['steps'].append('还原 plugin.json：%s' % ('成功' if done else why))
        relay.stop()
    blob = relay.captured()
    out['bytes'] = len(blob)
    out['connections'] = relay.connections
    if not blob:
        out['error'] = relay.error or '连接建立了但没有数据'
        return out
    folder = policy.captures_dir()
    try:
        bin_path, json_path = save_flows(folder, [('relay', blob)], tag='VOI-relay')
    except OSError as exc:
        out['error'] = '写抓包文件失败：%s: %s' % (type(exc).__name__, exc)
        return out
    out['file'] = bin_path
    if not out['summary']['strategies']:
        out['steps'].append(
            '连接建立了但没找到策略回包：客户端只在登录、切换桌面或收到推送时请求一次。')
    out['summary'] = {'size': len(blob), 'flows': 1, 'strategies': hits_of(blob),
                      'sidecar': json_path}
    out['ok'] = True
    return out
