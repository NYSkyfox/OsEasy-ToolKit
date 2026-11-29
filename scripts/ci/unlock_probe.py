# -*- coding: utf-8 -*-
"""Windows 实测：我方方案（直连 IOCTL）vs 原厂方案（OeNetlimit.dll / easyusbctrl.dll）。

在 GitHub Actions 的 windows-latest 上跑，两条路各自完成：

    装卸驱动 → 打开控制设备 → 关网 → 探测外网 → 开网 → 探测外网 → 清理

判断「关网是否生效」不看返回值，只看真实网络能不能通 —— 返回值两套实现都会说成功。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

NET_DEV = r'\\.\OeNetLimit'
USB_DEV = r'\\.\EasyUsbflt'
IOCTL_GET = 0x122044
IOCTL_SET = 0x122048
BLOCK_SIZE = 0xF534
OFF_IS_DOWN_LIMIT = 0x02
OFF_DISABLE_INTERNET = 0x3F
OFF_DISABLE_NET = 0x40
USB_STOP = 0x9C412410
USB_IS_WORKING = 0x9C41241C

GENERIC_READ_WRITE = 0xC0000000
OPEN_EXISTING = 3
FILE_ATTRIBUTE_NORMAL = 0x80
INVALID_HANDLE = ctypes.c_void_p(-1).value


def _utf8_stdout():
    '''Windows 控制台默认 cp1252，写中文会 UnicodeEncodeError；统一成 utf-8。'''
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            try:
                stream.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass


def log(text=''):
    line = str(text)
    try:
        sys.stdout.write(line + '\n')
    except UnicodeEncodeError:
        buf = getattr(sys.stdout, 'buffer', None)
        if buf is not None:
            buf.write((line + '\n').encode('utf-8', 'replace'))
        else:
            sys.stdout.write(line.encode('ascii', 'replace').decode('ascii') + '\n')
    sys.stdout.flush()


def run(cmd, timeout=90):
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout)
    except Exception as exc:
        return -1, '%s: %s' % (type(exc).__name__, exc)
    raw = proc.stdout or b''
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        try:
            text = raw.decode('gbk')
        except UnicodeDecodeError:
            text = raw.decode('utf-8', 'replace')
    return proc.returncode, text


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def probe_internet():
    '''真实外网探测：返回 (ok, 说明)。'''
    start = time.time()
    try:
        req = urllib.request.Request('http://www.msftconnecttest.com/connecttest.txt',
                                     headers={'User-Agent': 'oseasy-probe'})
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = resp.read(80).decode('utf-8', 'replace').strip()
        return True, 'HTTP %s %r %.1fs' % (resp.status, body[:32], time.time() - start)
    except Exception as exc:
        first = str(exc)[:80]
        rc, out = run(['curl.exe', '-sS', '-m', '8',
                       'http://www.msftconnecttest.com/connecttest.txt'], timeout=20)
        if rc == 0 and out.strip():
            return True, 'curl ok %r' % out.strip()[:32]
        return False, '%s / curl rc=%s %s' % (first, rc, out.strip()[:60])


def open_device(path, access=GENERIC_READ_WRITE):
    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    handle = k32.CreateFileW(path, access, 3, None, OPEN_EXISTING,
                             FILE_ATTRIBUTE_NORMAL, None)
    if not handle or handle == INVALID_HANDLE:
        return None, k32.GetLastError()
    return handle, 0


def close_device(handle):
    try:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(handle))
    except Exception:
        pass


def dev_ioctl(handle, code, in_bytes=None, out_size=0):
    k32 = ctypes.windll.kernel32
    out = ctypes.create_string_buffer(max(out_size, 1))
    returned = ctypes.c_ulong(0)
    ok = k32.DeviceIoControl(handle, ctypes.c_ulong(code), in_bytes,
                             len(in_bytes) if in_bytes else 0,
                             out if out_size else None, out_size,
                             ctypes.byref(returned), None)
    if not ok:
        return False, b'', k32.GetLastError()
    return True, (out.raw[:returned.value] if out_size else b''), 0


def read_block():
    handle, err = open_device(NET_DEV)
    if handle is None:
        return False, b'', 'open err=%d' % err
    try:
        ok, data, err = dev_ioctl(handle, IOCTL_GET, None, BLOCK_SIZE)
    finally:
        close_device(handle)
    if not ok:
        return False, b'', 'GET err=%d' % err
    return True, data, ''


def write_block(data):
    payload = bytes(data)[:BLOCK_SIZE].ljust(BLOCK_SIZE, b'\x00')
    handle, err = open_device(NET_DEV)
    if handle is None:
        return False, 'open err=%d' % err
    try:
        ok, _out, err = dev_ioctl(handle, IOCTL_SET, payload, 0)
    finally:
        close_device(handle)
    return ok, '' if ok else 'SET err=%d' % err


def describe(block):
    if not block:
        return {}
    used = 0
    base = 0x7D33
    for index in range(120):
        chunk = block[base + index * 0x100: base + (index + 1) * 0x100]
        if chunk and any(chunk):
            used += 1
    return {'size': len(block),
            'is_down_limit': block[OFF_IS_DOWN_LIMIT],
            'disable_internet': block[OFF_DISABLE_INTERNET],
            'disable_net': block[OFF_DISABLE_NET],
            'table_a_used': used,
            'nonzero_bytes': sum(1 for one in block if one)}


def nonzero_offsets(block, limit=48):
    '''列出非零字节的偏移（最多 limit 个），用来对比两边到底写了什么。'''
    out = []
    for index, value in enumerate(block or b''):
        if value:
            out.append('%#x=%#x' % (index, value))
            if len(out) >= limit:
                break
    return out


def drivers_dir():
    return os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32',
                        'drivers')


def install_driver(name, sysfile):
    if not os.path.isfile(sysfile):
        return False, '缺文件 %s' % sysfile
    target = os.path.join(drivers_dir(), os.path.basename(sysfile))
    shutil.copyfile(sysfile, target)
    run(['sc.exe', 'stop', name])
    run(['sc.exe', 'delete', name])
    binpath = 'System32' + chr(92) + 'drivers' + chr(92) + os.path.basename(sysfile)
    rc, out = run(['sc.exe', 'create', name, 'type=', 'kernel', 'start=', 'demand',
                   'binPath=', binpath])
    rc, out = run(['sc.exe', 'start', name])
    log('  sc start  %s -> rc=%s %s' % (name, rc, out.strip()[:120]))
    time.sleep(1.0)
    _rc2, qout = run(['sc.exe', 'query', name])
    running = 'RUNNING' in qout.upper()
    return running, (out.strip() + ' | ' + qout.strip())[:300]


def uninstall_driver(name, sysfile):
    run(['sc.exe', 'stop', name])
    run(['sc.exe', 'delete', name])
    try:
        os.remove(os.path.join(drivers_dir(), os.path.basename(sysfile)))
    except OSError:
        pass


def plan_ioctl(payload):
    result = {'plan': 'ioctl', 'steps': []}
    steps = result['steps']

    def step(name, ok, detail):
        steps.append({'step': name, 'ok': bool(ok), 'detail': str(detail)[:300]})
        log('  [%s] %s: %s' % ('OK' if ok else 'FAIL', name, str(detail)[:200]))

    ok, note = install_driver('OeNetLimit', os.path.join(payload, 'OeNetLimit.sys'))
    step('装并起 OeNetLimit 驱动', ok, note)
    if not ok:
        return result

    handle, err = open_device(NET_DEV)
    step('打开 OeNetLimit 控制设备', handle is not None,
         'ok' if handle is not None else 'err=%d' % err)
    if handle is None:
        uninstall_driver('OeNetLimit', 'OeNetLimit.sys')
        return result
    close_device(handle)

    ok, before, msg = read_block()
    step('GET 0x122044 读策略块', ok, msg or describe(before))
    if ok:
        result['block_before'] = describe(before)

    base_ok, base_note = probe_internet()
    step('基线：外网可达', base_ok, base_note)

    variants = [
        ('disableInternet=1', {OFF_DISABLE_INTERNET: 1}),
        ('disableNet=1', {OFF_DISABLE_NET: 1}),
        ('both=1', {OFF_DISABLE_INTERNET: 1, OFF_DISABLE_NET: 1}),
        ('isDownLimit=1', {OFF_IS_DOWN_LIMIT: 1}),
    ]
    blocked_by = None
    for label, fields in variants:
        block = bytearray(BLOCK_SIZE)
        for offset, value in fields.items():
            block[offset] = value
        ok, msg = write_block(bytes(block))
        if not ok:
            step('SET 变体 %s' % label, False, msg)
            continue
        time.sleep(1.5)
        net_ok, net_note = probe_internet()
        step('变体 %s 之后探测外网' % label, net_ok, net_note)
        if not net_ok:
            blocked_by = label
            ok_mid, mid, msg_mid = read_block()
            if ok_mid:
                result['block_when_blocked'] = describe(mid)
                result['block_when_blocked_offsets'] = nonzero_offsets(mid)
                step('断网瞬间的策略块', True, nonzero_offsets(mid))
            break
        write_block(bytes(BLOCK_SIZE))

    result['blocked_by'] = blocked_by

    ok, msg = write_block(bytes(BLOCK_SIZE))
    step('SET 全 0（恢复）', ok, msg or 'ok')
    if ok:
        time.sleep(1.5)
        ok2, after, msg2 = read_block()
        empty = ok2 and not any(after)
        step('GET 回读：全 0', empty, describe(after) if ok2 else msg2)
        result['block_after'] = describe(after) if ok2 else {}
        net_ok, net_note = probe_internet()
        step('恢复后外网可达', net_ok, net_note)

    uninstall_driver('OeNetLimit', 'OeNetLimit.sys')
    return result


def call_child(dll_path, fn_name, argc, server_ip='192.168.1.200'):
    '''在子进程里调一次导出，崩溃不牵连父进程。'''
    call = 'fn()' if argc == 0 else 'fn(ctypes.c_char_p(b"%s"))' % server_ip
    script = '\n'.join([
        'import ctypes',
        'dll=ctypes.WinDLL(r"%s")' % dll_path,
        'fn=getattr(dll,"%s")' % fn_name,
        'fn.restype=ctypes.c_longlong',
        'try:',
        '    rc=%s' % call,
        'except Exception as exc:',
        '    print("EXC",type(exc).__name__,exc);sys.exit(3)',
        'print("RC",rc)',
        'print("GLE",ctypes.get_last_error())',
    ])
    return run([sys.executable, '-c', script], timeout=60)


def dll_exports(dll_path, names):
    script = '\n'.join([
        'import ctypes',
        'dll=ctypes.WinDLL(r"%s")' % dll_path,
        'print(",".join([n for n in %r if hasattr(dll,n)]))' % (names,),
    ])
    rc, out = run([sys.executable, '-c', script], timeout=60)
    if rc != 0:
        return [], out.strip()
    return [one.strip() for one in out.strip().split(',') if one.strip()], ''


def plan_vendor(payload):
    result = {'plan': 'vendor', 'steps': []}
    steps = result['steps']

    def step(name, ok, detail):
        steps.append({'step': name, 'ok': bool(ok), 'detail': str(detail)[:300]})
        log('  [%s] %s: %s' % ('OK' if ok else 'FAIL', name, str(detail)[:200]))

    ok, note = install_driver('OeNetLimit', os.path.join(payload, 'OeNetLimit.sys'))
    step('装并起 OeNetLimit 驱动', ok, note)
    if not ok:
        return result

    dll_path = os.path.join(payload, 'OeNetlimit.dll')
    wanted = ['EnableNet', 'DisableNet', 'DisableInternet', 'SetSpeed', 'GetSpeed',
              'GetLimitSpeed', 'SetWhiteIP', 'SetBlackIP']
    found, err = dll_exports(dll_path, wanted)
    step('加载 OeNetlimit.dll 并解析导出', bool(found), found or err)
    if not found:
        uninstall_driver('OeNetLimit', 'OeNetLimit.sys')
        return result
    result['exports'] = found

    ok, before, msg = read_block()
    step('（旁证）驱动 GET 读策略块', ok, msg or describe(before))
    if ok:
        result['block_before'] = describe(before)

    base_ok, base_note = probe_internet()
    step('基线：外网可达', base_ok, base_note)

    blocked = None
    for fn_name in [name for name in ('DisableInternet', 'DisableNet') if name in found]:
        for argc in (0, 1):
            rc, out = call_child(dll_path, fn_name, argc)
            if rc != 0:
                step('%s(argc=%d)' % (fn_name, argc), False, out.strip())
                continue
            step('%s(argc=%d) 调用成功' % (fn_name, argc), True, out.strip())
            time.sleep(1.5)
            net_ok, net_note = probe_internet()
            step('%s 之后探测外网' % fn_name, net_ok, net_note)
            if not net_ok:
                blocked = fn_name
                ok_mid, mid, msg_mid = read_block()
                if ok_mid:
                    result['block_when_blocked'] = describe(mid)
                    result['block_when_blocked_offsets'] = nonzero_offsets(mid)
                    step('断网瞬间的策略块', True, nonzero_offsets(mid))
                break
        if blocked:
            break
    result['blocked_by'] = blocked

    if 'EnableNet' in found:
        for argc in (0, 1):
            rc, out = call_child(dll_path, 'EnableNet', argc)
            if rc != 0:
                continue
            step('EnableNet(argc=%d) 调用成功' % argc, True, out.strip())
            break
        time.sleep(1.5)
        net_ok, net_note = probe_internet()
        step('EnableNet 之后外网可达', net_ok, net_note)

    ok, after, msg = read_block()
    if ok:
        result['block_after'] = describe(after)
        result['block_after_offsets'] = nonzero_offsets(after)
        step('（旁证）驱动 GET 读回', True, nonzero_offsets(after) or describe(after))

    uninstall_driver('OeNetLimit', 'OeNetLimit.sys')
    return result


def plan_usb(payload):
    result = {'plan': 'usb', 'steps': []}
    steps = result['steps']

    def step(name, ok, detail):
        steps.append({'step': name, 'ok': bool(ok), 'detail': str(detail)[:300]})
        log('  [%s] %s: %s' % ('OK' if ok else 'FAIL', name, str(detail)[:200]))

    ok, note = install_driver('easyusbflt', os.path.join(payload, 'easyusbflt.sys'))
    step('装并起 easyusbflt 驱动', ok, note)
    result['driver_running'] = ok

    handle, err = open_device(USB_DEV)
    result['device_openable'] = handle is not None
    step('打开 EasyUsbflt 控制设备', handle is not None,
         'ok' if handle is not None else 'err=%d（没有受管 USB 设备时属正常）' % err)
    if handle is not None:
        ok2, data, err2 = dev_ioctl(handle, USB_IS_WORKING, None, 4)
        step('IOCTL 0x9C41241C 回读状态', ok2,
             data[:4].hex() if ok2 else 'err=%d' % err2)
        ok3, _d, err3 = dev_ioctl(handle, USB_STOP, None, 4)
        step('IOCTL 0x9C412410 关闭管控', ok3, 'ok' if ok3 else 'err=%d' % err3)
        close_device(handle)

    dll_path = os.path.join(payload, 'easyusbctrl.dll')
    names = ['EasyUsb_StopWorking', 'EasyUsb_StartWorking', 'EasyUsb_IsWorking',
             'EasyUsb_IsIntall', 'EasyUsb_IsDriverLoading']
    found, err = dll_exports(dll_path, names)
    step('加载 easyusbctrl.dll 并解析导出', bool(found), found or err)
    result['dll_exports'] = found

    rc, out = call_child(dll_path, 'EasyUsb_StopWorking', 0)
    step('DLL EasyUsb_StopWorking()', rc == 0, out.strip())

    _rc, out1 = run(['sc.exe', 'stop', 'easyusbflt'])
    _rc2, out2 = run(['sc.exe', 'delete', 'easyusbflt'])
    step('sc stop / delete easyusbflt', True,
         (out1.strip()[:80] + ' | ' + out2.strip()[:80]))
    return result


def main(argv=None):
    _utf8_stdout()
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', default='ioctl', choices=('ioctl', 'vendor', 'usb'))
    parser.add_argument('--payload', default='ci/payload')
    parser.add_argument('--json-out', default='')
    args = parser.parse_args(argv)

    log('=' * 66)
    log('Python %s | admin=%s | mode=%s' % (sys.version.split()[0],
                                            is_admin(), args.mode))
    log('payload=%s' % os.path.abspath(args.payload))
    log('=' * 66)

    payload = os.path.abspath(args.payload)
    if args.mode == 'ioctl':
        result = plan_ioctl(payload)
    elif args.mode == 'vendor':
        result = plan_vendor(payload)
    else:
        result = plan_usb(payload)

    log('-' * 66)
    dumped = json.dumps(result, ensure_ascii=False, indent=2, default=str)
    log(dumped)
    if args.json_out:
        with open(args.json_out, 'w', encoding='utf-8') as handle:
            handle.write(dumped)
    failed = [s for s in result.get('steps', []) if not s['ok']]
    log('失败步骤 %d / %d' % (len(failed), len(result.get('steps', []))))
    return 0


if __name__ == '__main__':
    sys.exit(main())
