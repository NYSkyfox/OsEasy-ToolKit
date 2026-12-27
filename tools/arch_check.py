#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""架构守卫：分层依赖、tkinter/print 越界、模块级循环依赖。

用法::

    python3 tools/arch_check.py            # 报告违规；有"新增"违规时返回 1
    python3 tools/arch_check.py --strict   # 连存量违规也一并失败（清理完成后使用）
    python3 tools/arch_check.py --list     # 只列出模块所在层

设计：分层只允许"向下依赖"（数字越大越靠上）。存量违规记录在 KNOWN_OFFENDERS，
清理一条就从清单里删一条；新增违规会直接失败，防止结构再次腐化。
"""
from __future__ import annotations

import ast
from importlib.util import resolve_name
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "oseasy_toolkit")

# 层号：数值越大越靠上，只允许 import 相同或更低的层
LAYERS = {
    "config": 0,          # 纯配置：只允许 import 标准库与自身
    "core": 0,
    "domain": 1,
    "platform": 2,
    "reporting": 2,
    "features": 3,
    "regress": 3,
    "app": 4,
}

# 额外约束：某层不得依赖的层（比"只允许向下"更严的地方）
EXTRA_FORBID = {
    "config": {"core", "domain", "platform", "reporting", "features", "regress", "app"},
    "core": {"domain", "platform", "reporting", "features", "regress", "app"},
    "domain": {"platform", "features", "regress", "app"},
    "platform": {"reporting", "app"},
    "reporting": {"platform", "features", "regress", "app"},
}

# 允许出现 tkinter 的层
TK_LAYERS = {"app"}
# 允许直接 print 的层（表现层与开发工具）
PRINT_LAYERS = {"app"}

# 存量违规基线：(相对路径片段, 规则)。每清理一条就删一行；--strict 时为空才通过。
KNOWN_OFFENDERS = set()   # 存量违规已清零（结构重排后）。新增违规一律失败。


def py_files(base=PKG):
    for dp, dns, fns in os.walk(base):
        # vendor 是原样第三方代码（psutil），不按本仓库的分层规则评判
        dns[:] = [d for d in dns if d not in ("__pycache__", "vendor")]
        for fn in sorted(fns):
            if fn.endswith(".py"):
                yield os.path.join(dp, fn)


def layer_of(rel_parts):
    """rel_parts 是相对 oseasy_toolkit/ 的路径分段；第一段即层名。"""
    if len(rel_parts) <= 1:
        return None                       # 包根的 __init__ / version 等
    name = rel_parts[0]
    return name if name in LAYERS else None


def module_name(path):
    rel = os.path.relpath(path, PKG)[:-3].replace(os.sep, ".")
    if rel == "__init__":
        return "oseasy_toolkit"
    if rel.endswith(".__init__"):
        rel = rel[:-9]
    return "oseasy_toolkit" + ("." + rel if rel else "")


def project_targets(node, mod, is_package=False, modules=()):
    """把 import 语句解析成项目内模块名列表。"""
    out = []
    if isinstance(node, ast.Import):
        out = [a.name for a in node.names if a.name.startswith("oseasy_toolkit")]
    elif isinstance(node, ast.ImportFrom):
        if node.level:
            package = mod if is_package else mod.rpartition(".")[0]
            base = resolve_name("." * node.level + (node.module or ""), package)
        else:
            base = node.module or ""
        if base.startswith("oseasy_toolkit"):
            # from pkg import child 指向已知子模块；包导出的普通符号才指向包。
            for alias in node.names:
                child = base + "." + alias.name
                out.append(child if child in modules else base)
    return out


def main(argv):
    strict = "--strict" in argv
    list_only = "--list" in argv
    violations = []          # (rel_path, rule, detail)
    edges = {}               # module -> set(module)

    paths = sorted(py_files())
    modules = {module_name(path) for path in paths}
    for path in paths:
        rel = os.path.relpath(path, PKG)
        parts = rel.split(os.sep)
        src_layer = layer_of(parts)
        with open(path, encoding="utf-8") as handle:
            src = handle.read()
        try:
            tree = ast.parse(src)
        except SyntaxError as exc:
            violations.append((rel, "syntax", str(exc)))
            continue
        mod = module_name(path)
        edges[mod] = set()

        if list_only:
            print("%-46s %s" % (mod.replace("oseasy_toolkit.", ""), src_layer or "-"))
            continue

        # tkinter / print 越层
        if src_layer not in TK_LAYERS and ("tkinter" in src):
            if any(isinstance(n, (ast.Import, ast.ImportFrom))
                   and "tkinter" in ast.dump(n) for n in ast.walk(tree)):
                violations.append((rel, "tkinter", "第 %s 层不应 import tkinter" % src_layer))
        if src_layer not in PRINT_LAYERS:
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == "print"):
                    violations.append((rel, "print", "第 %s 层不应直接 print（用回调日志）" % src_layer))
                    break

        # 分层依赖
        for node in ast.walk(tree):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            try:
                targets = project_targets(node, mod, parts[-1] == "__init__.py", modules)
            except ImportError as exc:
                violations.append((rel, "import", "第 %d 行：%s" % (node.lineno, exc)))
                continue
            for target in targets:
                seg = target.split(".")
                if len(seg) < 2:
                    continue
                dst_layer = seg[1] if seg[1] in LAYERS else None
                if dst_layer is None or src_layer is None:
                    continue
                edges.setdefault(mod, set()).add(target)
                forbidden = EXTRA_FORBID.get(src_layer, set())
                if dst_layer in forbidden:
                    violations.append((rel, "layer",
                                       "%s -> %s（%s 层不得依赖 %s 层）"
                                       % (src_layer, dst_layer, src_layer, dst_layer)))
                elif LAYERS[dst_layer] > LAYERS[src_layer]:
                    violations.append((rel, "layer",
                                       "%s -> %s（只允许向下依赖）" % (src_layer, dst_layer)))

    if list_only:
        return 0

    # 循环依赖（模块级）
    cycles = []
    seen = set()

    def dfs(start, node, stack):
        for nxt in edges.get(node, ()):
            if nxt == node:
                # 自环：包的 __init__ import 自己的子模块（config -> config.app_info 会
                # 归一成同名的 base），这不是循环，不要报。
                continue
            if nxt == start:
                key = tuple(sorted(set(stack)))
                if key not in seen:
                    seen.add(key)
                    cycles.append(stack + [start])
            elif nxt not in stack and nxt in edges:
                dfs(start, nxt, stack + [nxt])

    for m in list(edges):
        dfs(m, m, [m])
    for cyc in cycles:
        violations.append((cyc[0].replace("oseasy_toolkit.", ""), "cycle",
                           " -> ".join(c.replace("oseasy_toolkit.", "") for c in cyc)))

    new, known = [], []
    for rel, rule, detail in violations:
        hit = None
        for path_frag, base_rule in KNOWN_OFFENDERS:
            if rel.replace(os.sep, "/").endswith(path_frag) and rule == base_rule:
                hit = (path_frag, base_rule)
                break
        (known if hit else new).append((rel, rule, detail))

    for rel, rule, detail in known:
        print("[已知] %-40s %-7s %s" % (rel, rule, detail))
    for rel, rule, detail in new:
        print("[新增] %-40s %-7s %s" % (rel, rule, detail))

    print()
    print("模块 %d 个；违规 %d 项（存量 %d，新增 %d）"
          % (len(edges), len(violations), len(known), len(new)))
    if new:
        return 1
    if strict and known:
        print("--strict：仍有存量违规未清理")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
