# -*- coding: utf-8 -*-
"""假截图 shellcode 门面：字节发射器在 core/x86/emitter.py，流程在 fake_screen.py。

保留本模块路径（含全部旧名字）是为了让 gui/pages/patch、app/cli/patch、tests 等
既有调用点完全不用改。
"""
from __future__ import annotations

# ---- x86 机器码发射器（core/x86/emitter.py）----
from oseasy_toolkit.core.x86.emitter import _CodeBuilder  # noqa: F401

# ---- 假截图业务流程（features/patch/fake_screen.py）----
from oseasy_toolkit.features.patch.fake_screen import (  # noqa: F401
    FAKE_SCREEN_VERIFIED, _FAKE_FP_OFF, _FAKE_IAT, _FAKE_MAX_FP, _FAKE_RF_OFF,
    _NOP3, _PROLOGUE3, _fake_screen_gate, apply_fake_screen,
    apply_fake_screen_mem, build_fake_screen_shellcode, convert_bmp_topdown,
    parse_bmp_header, validate_bmp)

# ---- 平台原语（历史上经 shellcode 名字空间可见，保留兼容）----
from oseasy_toolkit.platform.win.process import (  # noqa: F401
    _PAGE_EXECUTE_READWRITE, _PROCESS_ALL_ACCESS, _find_pid_by_name,
    _get_module_base, _k32, _last_err)
