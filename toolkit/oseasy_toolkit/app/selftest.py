# -*- coding: utf-8 -*-
"""无显示环境下的结构自检：导入全部页签并校验命令目录/补丁数据表结构。"""
from __future__ import annotations

import importlib

# 页签模块 → 必须存在且实现 shutdown() 的类（R36 退出契约）
TAB_CLASSES = (
    ("pages.teacher", ("TeacherTab",)),
    ("pages.student", ("StudentTab",)),
    ("pages.mmpc9030", ("Mmpc9030Tab",)),
    ("pages.liss8045", ("Liss8045Tab",)),
    ("pages.arp", ("ArpTab",)),
    ("pages.patch", ("PatchTab",)),
    ("pages.capture", ("CaptureTab",)),
    ("pages.advanced", ("AdvancedTab",)),
    ("pages.unlock", ("UnlockTab",)),
    ("pages.other", ("OtherTab",)),
)


def _check_catalog(name, module):
    """目录结构自检（R67）：不再断言写死条数，只要求结构上的硬约束成立。"""
    commands = list(module.COMMANDS)
    types = [c["type"] for c in commands]
    assert types, "%s 目录为空" % name
    assert len(types) == len(set(types)), "%s 的 type 有重复: %s" % (name, types)
    for cmd in commands:
        for key in ("type", "desc", "risk", "fields"):
            assert key in cmd, "%s 的 %r 缺字段 %s" % (name, cmd.get("type"), key)
        assert module.get(cmd["type"]) is cmd, "%s.get(%r) 取不回该命令" % (name, cmd["type"])
        fields = cmd["fields"]
        assert isinstance(fields, (list, tuple)), \
            "%s 的 %r fields 不是列表" % (name, cmd["type"])
        for field in fields:
            if isinstance(field, dict):
                assert field.get("name"), \
                    "%s 的 %r 有字段缺 name" % (name, cmd["type"])
                kind = field.get("type") or field.get("kind") or "str"
                assert kind in ("str", "int", "bool", "choice"), \
                    "%s 的 %r 字段 %s 类型未知: %r" % (name, cmd["type"],
                                                      field["name"], kind)
                if kind == "choice":
                    assert field.get("choices"), \
                        "%s 的 %r 字段 %s 是 choice 但没有 choices" % (
                            name, cmd["type"], field["name"])
            else:
                assert len(field) == 4, \
                    "%s 的 %r 旧式字段必须是四元组: %r" % (name, cmd["type"], field)
                assert field[0], \
                    "%s 的 %r 有四元组缺字段名" % (name, cmd["type"])


def _check_tables(tables):
    """补丁数据表结构自检（R67）：key/num 唯一 + 必要字段存在。"""
    sol_keys = [s["key"] for s in tables.SOLUTIONS]
    assert len(sol_keys) == len(set(sol_keys)), "SOLUTIONS 的 key 有重复"
    for sol in tables.SOLUTIONS:
        for key in ("key", "name", "target"):
            assert key in sol, "SOLUTIONS 项 %r 缺字段 %s" % (sol.get("key"), key)

    extra_keys = [t["key"] for t in tables.EXTRA_TARGETS]
    assert len(extra_keys) == len(set(extra_keys)), "EXTRA_TARGETS 的 key 有重复"
    for tgt in tables.EXTRA_TARGETS:
        for key in ("key", "name", "files"):
            assert key in tgt, "EXTRA_TARGETS 项 %r 缺字段 %s" % (tgt.get("key"), key)

    nums = [m["num"] for m in tables.MEM_PATCHES]
    assert len(nums) == len(set(nums)), "MEM_PATCHES 的 num 有重复: %s" % nums
    for spec in tables.MEM_PATCHES:
        for key in ("key", "num", "title", "module"):
            assert key in spec, "MEM_PATCHES 项 %r 缺字段 %s" % (spec.get("num"), key)


def _check_tabs():
    """页签自检：importlib 导入 app.gui.pages.*，无 GUI 环境时只提示并跳过。

    这里不直接 import tkinter，也不从 app.gui.app 取类，避免自检本身依赖 GUI。
    """
    mods = {}
    try:
        for name, _classes in TAB_CLASSES:
            mods[name] = importlib.import_module("oseasy_toolkit.app.gui." + name)
    except ImportError as exc:
        print("无 GUI 环境（%s）：跳过页签检查" % exc)
        return False
    for name, classes in TAB_CLASSES:
        mod = mods[name]
        for cls_name in classes:
            cls = getattr(mod, cls_name, None)
            assert cls is not None, "%s 里找不到 %s" % (name, cls_name)
            # 退出契约：每个页签都必须有 shutdown()（R36），build 时也不用 hasattr 探测
            assert callable(getattr(cls, "shutdown", None)), \
                "%s 缺少 shutdown()" % cls.__name__
    return True


def run_selftest():
    """无显示环境下的结构自检：导入全部页签并校验目录/数据表结构。"""
    from oseasy_toolkit.domain.commands import lisshelper8045, mmpc9030
    from oseasy_toolkit.features.patch import tables

    _check_catalog("mmpc9030", mmpc9030)
    _check_catalog("lisshelper8045", lisshelper8045)
    _check_tables(tables)
    if _check_tabs():
        print("selftest OK: tabs importable, catalogs structurally valid")
    else:
        # 无 tkinter 时页签检查已跳过，不能声称「tabs importable」
        print("selftest OK: catalogs structurally valid（无 GUI 环境，页签检查已跳过）")
    return 0


# 同名别名：main.py 的历史调用点与 GUI 侧迁移期都按 selftest() 引用
selftest = run_selftest


if __name__ == "__main__":
    raise SystemExit(run_selftest())
