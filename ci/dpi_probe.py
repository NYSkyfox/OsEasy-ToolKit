# -*- coding: utf-8 -*-
'''Windows 真机探针：确认 DPI 感知三档 API 的实际可用性与本机 DPI。'''
from __future__ import annotations

import ctypes
import json
import sys

def main(argv=None):
    out_path = ''
    if argv and '--json-out' in argv:
        idx = argv.index('--json-out')
        if idx + 1 < len(argv):
            out_path = argv[idx + 1]
    out = {'python': sys.version.split()[0]}
    try:
        user32 = ctypes.windll.user32
    except Exception as exc:
        print(json.dumps({'error': str(exc)}))
        return 1

    # 未声明前先取一次系统 DPI（声明前后数值应一致，用来证明读的是真实值）
    def dpi_now():
        try:
            getter = getattr(user32, 'GetDpiForSystem', None)
            if getter is not None:
                return int(getter())
        except Exception:
            pass
        try:
            hdc = user32.GetDC(0)
            try:
                return int(ctypes.windll.gdi32.GetDeviceCaps(hdc, 88))
            finally:
                user32.ReleaseDC(0, hdc)
        except Exception:
            return -1

    out['dpi_before'] = dpi_now()

    from oseasy_toolkit.platform.win import dpi
    ok, note = dpi.enable()
    out['enable_ok'] = ok
    out['enable_note'] = note
    out['dpi_after'] = dpi.system_dpi()
    out['scaling'] = round(dpi.scaling_for(out['dpi_after']), 4)
    out['switch_env'] = dpi.ENV_SWITCH
    text = json.dumps(out, ensure_ascii=False, indent=2)
    print(text)
    if out_path:
        with open(out_path, 'w', encoding='utf-8') as handle:
            handle.write(text)
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
