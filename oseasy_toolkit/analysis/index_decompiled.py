#!/usr/bin/env python3
"""Build call graph, string-xref map and API-usage map from REA pseudocode.

Usage: index_decompiled.py <decompiled.jsonl> <strings.txt> <outdir> <label>

Outputs into <outdir>:
  callgraph.json     {"nodes":{addr:name}, "edges":[[caller,callee],...]}
  strings_xref.json  {string_addr: [func_addr,...]}
  api_usage.json     {api_name: [func_addr,...]}
  stats.json
"""
import json, os, re, sys, collections

def build(src, strfile, outdir, label):
    src, strfile, outdir, label = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    os.makedirs(outdir, exist_ok=True)

    recs = [json.loads(l) for l in open(src)]
    names = {r["address"]: r["name"] for r in recs}
    byaddr = {r["address"]: r for r in recs}
    name2addr = {}
    for a, n in names.items():
        if n:
            name2addr[n] = a
            name2addr[n.replace("thunk_", "")] = a

    # string table: address -> value
    strs = {}
    for line in open(strfile):
        parts = line.rstrip("\n").split("\t", 1)
        if len(parts) == 2:
            strs[parts[0]] = parts[1]

    CALL = re.compile(r'\b(FUN_[0-9a-f]{8}|thunk_FUN_[0-9a-f]{8}|LAB_[0-9a-f]{8})\s*\(')
    # named calls: identifiers followed by ( that are not keywords
    NAMED = re.compile(r'\b([A-Za-z_][A-Za-z0-9_:<>~$@?,\- \*&]{2,120}?)\s*\(')
    KW = set("""if else for while do switch case return sizeof void int char short long float double
    unsigned signed struct union enum const static extern volatile goto break continue default
    typedef inline register auto true false NULL __int8 __int16 __int32 __int64 undefined1
    undefined2 undefined4 undefined8 undefined byte word dword uint ulong ushort uchar bool
    __thiscall __cdecl __stdcall __fastcall __noreturn __inline operator new delete this
    catch try throw""".split())

    edges = set()
    api = collections.defaultdict(set)
    for r in recs:
        src_addr, pc = r["address"], (r.get("pseudocode") or "")
        for m in CALL.finditer(pc):
            tgt = m.group(1).replace("thunk_", "")
            ta = name2addr.get(tgt)
            if ta and ta != src_addr:
                edges.add((src_addr, ta))
        # API / named callees
        for m in NAMED.finditer(pc):
            n = m.group(1).strip()
            if n in KW or not n:
                continue
            # keep only things that look like API or qualified names
            if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', n) and (n[0].isupper() or '_' in n):
                api[n].add(src_addr)
            elif '::' in n:
                api[n].add(src_addr)

    # string xrefs: match literal content occurrences
    sxref = collections.defaultdict(set)
    # build lookup of distinctive strings (>=6 chars, not pure xml fragments)
    cands = [(a, v) for a, v in strs.items() if len(v) >= 6 and v.isprintable()]
    # sort by length desc so longer match first; but we do plain substring search per function
    # For speed, bucket by first 8 chars
    buckets = collections.defaultdict(list)
    for a, v in cands:
        buckets[v[:8]].append((a, v))

    for r in recs:
        pc = r.get("pseudocode") or ""
        if not pc:
            continue
        seen = set()
        for i in range(0, max(1, len(pc) - 8)):
            key = pc[i:i+8]
            for a, v in buckets.get(key, ()):
                if v in pc and a not in seen:
                    seen.add(a)
                    sxref[a].add(r["address"])

    out = {
     "callgraph": {"label": label,
                   "nodes": names,
                   "edges": sorted([list(e) for e in edges])},
     "strings_xref": {k: sorted(v) for k, v in sxref.items()},
     "api_usage": {k: sorted(v) for k, v in api.items()},
     "stats": {"functions": len(recs),
               "edges": len(edges),
               "strings_total": len(strs),
               "strings_with_xref": len(sxref),
               "api_symbols": len(api)},
    }
    for name, key in (("callgraph", "callgraph"), ("strings_xref", "strings_xref"),
                      ("api_usage", "api_usage"), ("stats", "stats")):
        json.dump(out[key], open(os.path.join(outdir, name + ".json"), "w"),
                  ensure_ascii=False)
    print(json.dumps(out["stats"], indent=1))


if __name__ == "__main__":
    build(*__import__("sys").argv[1:5])
