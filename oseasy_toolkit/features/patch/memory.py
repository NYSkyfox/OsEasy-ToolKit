# -*- coding: utf-8 -*-
"""运行时内存 patch 门面：平台原语在 platform/win/process.py，补丁流程在 memory_patch.py。

保留本模块路径（含全部旧名字）是为了让 gui/pages/patch、app/cli/patch、tools/
等既有调用点完全不用改。注意：平台层的 kernel32 缓存 _K32_DLL 是可变状态，
只存在于 platform/win/process.py，这里不再复制一份（复制会让人误以为改这里能重绑）。
"""
from __future__ import annotations

# ---- 平台原语（platform/win/process.py）----
from oseasy_toolkit.platform.win.process import (  # noqa: F401
    _ERROR_PARTIAL_COPY, _HANDLE_INVALID, _IS_WOW64_PY, _MODULEENTRY32A,
    _MODULEENTRY32W, _PAGE_EXECUTE_READWRITE, _PROCESSENTRY32,
    _PROCESSENTRY32W, _PROCESS_ALL_ACCESS, _TH32CS_SNAPMODULE,
    _TH32CS_SNAPMODULE32, _TH32CS_SNAPPROCESS, _ULONG_PTR, _bind_win_fn,
    _find_pid_by_name, _find_pids_by_name, _get_module_base, _k32, _last_err,
    _module_bases_psapi, _module_entries, _open_for_patch,
    _proc_is_32bit_on_64host)

# ---- 补丁业务流程（features/patch/memory_patch.py）----
from oseasy_toolkit.features.patch.memory_patch import (  # noqa: F401
    _REQUIRED_SPEC_KEYS, _anchor_geometry_error, _mem_patch, _rollback_patch,
    apply_relocs, derive_delta, mem_patch_all, mem_patch_full, sites_of)
