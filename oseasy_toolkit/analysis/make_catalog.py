#!/usr/bin/env python3
"""Generate a per-function markdown catalog from decompiled.jsonl + indexes.

Usage: make_catalog.py <outputs-dir> <out.md> <title> <binary-label>
"""
import json, os, sys, collections

def build(outdir, outpath, title, label):
    outdir, outpath, title, label = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    recs = [json.loads(l) for l in open(os.path.join(outdir, "decompiled.jsonl"))]
    f2s = json.load(open(os.path.join(outdir, "func_to_strings.json")))
    cg = json.load(open(os.path.join(outdir, "callgraph.json")))
    api = json.load(open(os.path.join(outdir, "api_usage.json")))

    fan_in = collections.Counter(b for a, b in cg["edges"])
    fan_out = collections.Counter(a for a, b in cg["edges"])
    rev_api = collections.defaultdict(list)
    for name, fns in api.items():
        for f in fns:
            rev_api[f].append(name)

    recs.sort(key=lambda r: int(r["address"], 16))

    def cat(name, addr):
        n = name or ""
        if n.startswith("DuiLib::"): return "DuiLib UI"
        if "CryptoPP" in n: return "CryptoPP"
        if "Concurrency" in n: return "ConcRT"
        if n.startswith("Catch_All"): return "SEH"
        if n.startswith(("std::", "_")): return "STL/CRT"
        if n.startswith("FUN_"): return "unnamed"
        return "named"

    counts = collections.Counter()
    lines = []
    lines.append(f"# {title}\n")
    lines.append(f"> 目标：`{label}`  ")
    lines.append(f"> 数据来源：REA `batch_decompile`（全部函数），`xrefs`（全部字符串）  ")
    lines.append(f"> 函数总数：**{len(recs)}**\n")
    lines.append("## 图例\n")
    lines.append("| 字段 | 含义 |")
    lines.append("|---|---|")
    lines.append("| `strs` | 该函数引用的字符串个数（REA `xrefs` 权威结果） |")
    lines.append("| `in` / `out` | 直接调用扇入 / 扇出（由 REA 伪代码 CALL 边统计） |")
    lines.append("| `size` | 反编译伪代码字节数 |")
    lines.append("| 类别 | 依符号名推断的归属库 |\n")

    # segment by 0x10000
    seg = None
    for r in recs:
        a = int(r["address"], 16)
        s = a >> 16
        if s != seg:
            seg = s
            lines.append(f"\n---\n\n## 段 `0x{seg:02x}0000` – `0x{seg:02x}ffff`\n")
            lines.append("| 地址 | 名称 | size | strs | in | out | 类别 | 引用字符串（截断） |")
            lines.append("|---|---|---:|---:|---:|---:|---|---|")
        n = r.get("name") or ""
        ss = [v for _, v in f2s.get(r["address"], [])]
        samp = " · ".join(x[:34].replace("|", "\\|") for x in ss[:4])
        nm = n[:70].replace("|", "\\|")
        c = cat(n, r["address"])
        sz = len(r.get('pseudocode') or '')
        fi = fan_in.get(r['address'], 0); fo = fan_out.get(r['address'], 0)
        lines.append("| `%s` | `%s` | %d | %d | %d | %d | %s | %s |" % (
            r['address'], nm, sz, len(ss), fi, fo, c, samp))
        counts[cat(n, r["address"])] += 1

    open(outpath, "w").write("\n".join(lines) + "\n")
    print("wrote", outpath, len(lines), "lines", dict(counts))


if __name__ == "__main__":
    build(*__import__("sys").argv[1:5])
