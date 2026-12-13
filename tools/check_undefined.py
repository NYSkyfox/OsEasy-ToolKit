# -*- coding: utf-8 -*-
"""静态检查：模块里用到的全局名是否都有定义（抓「漏 import」这类错）。

原理：编译源码后遍历代码对象，取 LOAD_GLOBAL 的名字，与「模块顶层绑定 + 内置名」
对照；名字两者都没有就是未定义。只看 LOAD_GLOBAL（不看 LOAD_NAME），避免类体里
同命名空间引用造成的误报。

用法: python3 tools/check_undefined.py [--verbose]
"""
from __future__ import annotations

import ast
import builtins
import dis
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(ROOT, "oseasy_toolkit")

ALLOWED = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__package__",
                                 "__spec__", "__loader__", "__builtins__",
                                 "__annotations__", "__class__"}


def top_level_bindings(tree):
    """收集模块顶层会绑定的名字（含 if/try/for 里的顶层赋值）。"""
    names = set()

    def visit(node):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "*":
                    names.add("*")
                else:
                    names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                visit_target(target)
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            visit_target(node.target)
        elif isinstance(node, ast.Global):
            names.update(node.names)
        elif isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.With,
                               ast.AsyncWith, ast.Try)):
            for field in ("body", "orelse", "finalbody"):
                for child in getattr(node, field, []) or []:
                    visit(child)
            for handler in getattr(node, "handlers", []) or []:
                for child in handler.body:
                    visit(child)

    def visit_target(target):
        if isinstance(target, ast.Name):
            names.add(target.id)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for item in target.elts:
                visit_target(item)
        elif isinstance(target, ast.Starred):
            visit_target(target.value)

    for node in tree.body:
        visit(node)
    return names


def global_loads(code, out):
    """递归收集 LOAD_GLOBAL 的名字。"""
    for ins in dis.get_instructions(code):
        if ins.opname in ("LOAD_GLOBAL", "LOAD_NAME") and isinstance(ins.argval, str):
            if ins.opname == "LOAD_NAME":
                continue
            out.add(ins.argval)
    for const in code.co_consts:
        if hasattr(const, "co_code"):
            global_loads(const, out)
    return out


def scan(path):
    """返回 (相对路径, 未定义名字列表)。"""
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src, feature_level=0) if False else ast.parse(src)
    defined = top_level_bindings(tree)
    if "*" in defined:
        return os.path.relpath(path, ROOT), []
    names = global_loads(compile(src, path, "exec"), set())
    missing = sorted(n for n in names if n not in defined and n not in ALLOWED)
    return os.path.relpath(path, ROOT), missing


def main(argv=None):
    verbose = "--verbose" in (argv or sys.argv[1:])
    bad = 0
    checked = 0
    for base, dirs, files in os.walk(PACKAGE):
        # 内置第三方（vendor）不参与本仓库的未定义名检查
        dirs[:] = sorted(d for d in dirs if d not in ("__pycache__", "vendor"))
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            rel, missing = scan(os.path.join(base, name))
            checked += 1
            if missing:
                bad += 1
                print("未定义: %s -> %s" % (rel, ", ".join(missing)))
            elif verbose:
                print("ok: %s" % rel)
    print("检查 %d 个模块，%d 个有问题" % (checked, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
