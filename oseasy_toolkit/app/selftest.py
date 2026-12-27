# -*- coding: utf-8 -*-
"""无显示环境下的结构自检：导入全部页签并校验命令目录/补丁数据表结构。"""
from __future__ import annotations

import importlib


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
    """只允许缺少 Tk 依赖时跳过；页面自身导入失败必须报错。"""
    try:
        importlib.import_module("tkinter")
    except ModuleNotFoundError as exc:
        if exc.name not in ("tkinter", "_tkinter"):
            raise
        print("未安装 Tk（%s）：跳过页签检查" % exc)
        return False
    from oseasy_toolkit.app.gui.shell import notebook

    for _attr, cls_name, _title in notebook.TAB_SPECS:
        cls = notebook.tab_class(cls_name)
        if not callable(getattr(cls, "shutdown", None)):
            raise RuntimeError("%s 缺少 shutdown()" % cls_name)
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
