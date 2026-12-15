# -*- coding: utf-8 -*-
"""VOI 客户端的进程与连接：查 PID、结束、拉起、看 678 连接。

现场事实（2026-12-15 真机）：`sc stop VoiClient` 返回 1061「服务无法在此时接受控制信息」，
`sc start VoiClient` 返回 1058「服务被禁用」，而 `taskkill /f /t /im VoiClient.exe` 能一次结束
3 个 PID（11740 / 3080 / 11872，父进程 1668）。也就是说：

  * 这个服务不响应停止控制，别指望 `sc stop` 让它重连；
  * 它常被设为禁用，`sc start` 会直接失败；
  * 真正干活的是同名进程树，结束它只能靠杀进程，且不保证自己回来。

所以这里只做「如实呈现 + 可控动作」：谁要重启、用什么方式，由界面上的显式选择决定。
"""
from __future__ import annotations

import re
import subprocess
import sys

from oseasy_toolkit.platform import psapi
from oseasy_toolkit.platform.win import scm
from oseasy_toolkit.platform.win import svc_cfg

__all__ = ["CLIENT_EXE", "SERVICE", "client_pids", "kill_client", "launch_client",
           "connections", "explain", "state", "restart"]

IS_WINDOWS = sys.platform == 'win32'

#: 客户端进程名与服务名（服务名就是进程名）
CLIENT_EXE = 'VoiClient.exe'
SERVICE = 'VoiClient'

#: `sc` 失败码 -> 人话 + 建议（只收现场真会遇到的）
_ERR = {
    '1058': '服务被禁用（DISABLED），sc start 不会成功；先把启动类型改成「手动」',
    '1061': '服务不接受停止控制（VoiClient 就是这样），sc stop 无效，只能结束进程或等它自己重连',
    '1053': '服务没有及时响应停止/启动请求',
    '1054': '服务不接受控制命令',
    '1060': '服务未安装',
    '1062': '服务没有在运行',
    '5': '权限不足，需要管理员',
}


def explain(text):
    """把 sc / taskkill 的输出翻成「原因 + 下一步」；认不出就原样返回。"""
    raw = str(text or '').strip()
    if not raw:
        return ''
    for code, tip in _ERR.items():
        if re.search(r'(^|\D)%s(\D|$)' % code, raw):
            return '%s：%s' % (raw, tip)
    return raw


def client_pids(name=CLIENT_EXE):
    """同名进程的全部 PID（VoiClient 现场通常有 3 个）。"""
    try:
        table = psapi.process_map()
    except Exception:                                 # noqa: BLE001 - 探测性质
        return []
    return list(table.get(str(name).lower()) or [])


def kill_client(name=CLIENT_EXE, timeout=8.0):
    """结束同名进程树。返回 (ok, 说明)。

    先走 psutil 批量结束；不行再退回 `taskkill /F /T /IM`（现场验证过一次结束 3 个）。
    结束之后不保证它自己回来：启动类型被禁用时得手动拉起。
    """
    pids = client_pids(name)
    if not pids:
        return False, '没有找到 %s 进程' % name
    try:
        done = psapi.terminate(name)
    except Exception:                                 # noqa: BLE001
        done = None
    if done and done[0]:
        return True, '已结束 %d 个进程（PID %s）' % (len(pids), '、'.join(str(p) for p in pids))
    if not IS_WINDOWS:
        return False, '非 Windows'
    try:
        proc = subprocess.run(['taskkill', '/F', '/T', '/IM', name],
                              capture_output=True, timeout=timeout)
    except Exception as exc:                          # noqa: BLE001
        return False, '%s: %s' % (type(exc).__name__, exc)
    out = proc.stdout or b''
    err = proc.stderr or b''
    text = (out.decode('gbk', 'replace') + err.decode('gbk', 'replace')).strip()
    return proc.returncode == 0, text or ('taskkill 退出码 %d' % proc.returncode)


def _binpath(base=''):
    """服务登记的命令行（含参数）；拿不到就退回 <目录> 下的 VoiClient.exe。"""
    try:
        ok, info, _msg = svc_cfg.query(SERVICE)
    except Exception:                                 # noqa: BLE001
        ok, info = False, {}
    path = (info or {}).get('binpath') or ''
    if not path and base:
        sep = '\\'
        path = base.rstrip(sep + '/') + sep + CLIENT_EXE
    return path


def _split(command):
    """把 BINARY_PATH_NAME 拆成 argv（处理成对引号）。"""
    text = str(command or '').strip()
    if not text:
        return []
    quote = chr(34)
    out = []
    buf = ''
    quoted = False
    for ch in text:
        if ch == quote:
            quoted = not quoted
            continue
        if ch == ' ' and not quoted:
            if buf:
                out.append(buf)
                buf = ''
            continue
        buf += ch
    if buf:
        out.append(buf)
    return out


def launch_client(base=''):
    """按服务登记的路径把客户端拉起来。返回 (ok, 说明)。

    只做 CreateProcess：不注入、不改参数。SESSION 0 起的进程未必能出托盘，但策略连接是
    客户端主进程在做，先把连接建起来就够抓包用。
    """
    if not IS_WINDOWS:
        return False, '非 Windows'
    path = _binpath(base)
    if not path:
        return False, '不知道 VoiClient.exe 在哪（服务未登记、也没指定客户端目录）'
    argv = _split(path)
    if not argv:
        return False, '服务登记的命令行为空'
    try:
        flags = 0x00000008 | 0x00000200          # DETACHED_PROCESS | NEW_PROCESS_GROUP
        proc = subprocess.Popen(argv, close_fds=True, creationflags=flags)
    except Exception as exc:                          # noqa: BLE001
        return False, '%s: %s' % (type(exc).__name__, exc)
    return True, '已启动 PID %d（%s）' % (proc.pid, argv[0])


def connections(host='', port=0):
    """当前到 (host, port) 的 TCP 连接：[{pid, name, laddr, raddr, status}]。

    抓包前先看这个，能直接回答「客户端到底连没连管理端」—— 没连就不用抓、也不用重启。
    """
    module = psapi.psutil()
    if module is None:
        return []
    want_port = int(port or 0)
    want_host = str(host or '').strip()
    out = []
    try:
        rows = module.net_connections(kind='tcp')
    except Exception:                                 # noqa: BLE001 - 权限不足会抛
        return []
    for row in rows:
        raddr = getattr(row, 'raddr', None)
        if not raddr:
            continue
        try:
            ip, rport = raddr[0], int(raddr[1])
        except (TypeError, ValueError, IndexError):
            continue
        if want_port and rport != want_port:
            continue
        if want_host and ip != want_host:
            continue
        laddr = getattr(row, 'laddr', None) or ('', 0)
        pid = getattr(row, 'pid', None) or 0
        out.append({'pid': pid, 'name': _pname(module, pid),
                    'laddr': '%s:%s' % (laddr[0], laddr[1]),
                    'raddr': '%s:%d' % (ip, rport),
                    'status': getattr(row, 'status', '')})
    return out


def _pname(module, pid):
    """PID -> 进程名；取不到返回空串。"""
    if not pid:
        return ''
    try:
        return module.Process(pid).name()
    except Exception:                                 # noqa: BLE001
        return ''


def state(base='', host='', port=0):
    """一眼看清「服务 / 启动类型 / 进程 / 连接」四件事。"""
    out = {'service': {}, 'start_type': '', 'start_label': '', 'binpath': '',
           'pids': [], 'connections': []}
    try:
        ok, info, msg = scm.query(SERVICE)
    except Exception as exc:                          # noqa: BLE001
        ok, info, msg = False, {}, '%s: %s' % (type(exc).__name__, exc)
    out['service'] = {'ok': bool(ok), 'state': (info or {}).get('state', ''),
                      'running': bool((info or {}).get('running')), 'msg': msg}
    try:
        _ok, cfg, _msg = svc_cfg.query(SERVICE)
    except Exception:                                 # noqa: BLE001
        cfg = {}
    out['start_type'] = (cfg or {}).get('start_key', '')
    out['start_label'] = svc_cfg.start_label(out['start_type'])
    out['binpath'] = (cfg or {}).get('binpath', '')
    out['pids'] = client_pids()
    out['connections'] = connections(host, port)
    return out


def restart(kind='service', base='', allow_config=False):
    """按指定方式重启客户端。返回 dict(ok/steps/error)。

    kind 取值：

      * `service` —— 走 SCM；会碰到 1058（禁用）与 1061（不接受停止）；
      * `process` —— 结束同名进程树后再按服务登记的命令行拉起；
      * `none` —— 只体检，不重启（由用户自己重连）。

    `allow_config=True` 时才允许把被禁用的服务改成手动启动（这是一次系统改动）。
    """
    out = {'ok': False, 'steps': [], 'error': ''}
    mode = str(kind or 'none').lower()
    if mode == 'none':
        out['ok'] = True
        out['steps'].append('按选择不重启客户端')
        return out
    if mode == 'service':
        try:
            _ok, cfg, _msg = svc_cfg.query(SERVICE)
        except Exception:                             # noqa: BLE001
            cfg = {}
        start_key = (cfg or {}).get('start_key', '')
        out['steps'].append('服务启动类型：%s' % svc_cfg.start_label(start_key))
        if start_key == 'disabled':
            if not allow_config:
                out['error'] = explain('1058')
                return out
            changed, why = svc_cfg.set_start_type(SERVICE, 'demand')
            out['steps'].append('改启动类型：%s' % why)
            if not changed:
                out['error'] = why
                return out
        done, msg = scm.stop(SERVICE)
        out['steps'].append('停止：%s' % explain(msg))
        if not done and '1061' in str(msg):
            out['steps'].append('服务不接受停止控制（1061），继续尝试启动')
        done, msg = scm.start(SERVICE)
        out['steps'].append('启动：%s' % explain(msg))
        out['ok'] = bool(done)
        if not done:
            out['error'] = explain(msg)
        return out
    if mode == 'process':
        done, msg = kill_client()
        out['steps'].append('结束进程：%s' % msg)
        if not done:
            out['error'] = msg
            return out
        done, msg = launch_client(base)
        out['steps'].append('拉起进程：%s' % msg)
        out['ok'] = bool(done)
        if not done:
            out['error'] = msg
        return out
    out['error'] = '未知的重启方式：%s' % kind
    return out
