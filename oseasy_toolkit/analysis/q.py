#!/usr/bin/env python3
"""Query helper over bulk decompiled JSONL outputs.
usage: q.py func <jsonl> <addr> [addr...]
       q.py grep <jsonl> <regex> [maxfuncs]
       q.py callers <callgraph.json> <addr>
       q.py str <string_xrefs.jsonl> <substr>
"""
import json, sys, re

def load(path):
    for line in open(path, encoding='utf-8', errors='replace'):
        line=line.strip()
        if not line: continue
        try: yield json.loads(line)
        except Exception: pass

def norm(a):
    a=a.lower()
    if a.startswith('0x'): a=a[2:]
    return a.lstrip('0') or '0'

def funcs(path, addrs):
    want={norm(a) for a in addrs}
    out={}
    for r in load(path):
        if norm(r.get('address','')) in want:
            out[norm(r['address'])]=r
    for a in addrs:
        k=norm(a)
        if k in out:
            r=out[k]
            print(f"===== {r['address']} {r.get('name')} status={r.get('status')} =====")
            print(r.get('pseudocode') or '(no pseudocode)')
        else:
            print(f"===== {a} NOT FOUND =====")

def grepc(path, rx, maxf=20):
    R=re.compile(rx, re.I)
    n=0
    for r in load(path):
        p=r.get('pseudocode') or ''
        if R.search(p):
            n+=1
            if n<=maxf:
                print(f"----- {r['address']} {r.get('name')} -----")
                for i,l in enumerate(p.splitlines()):
                    if R.search(l): print(f"   {i}: {l}")
    print(f"[grep] matched {n} functions (regex={rx})")

def callers(path, addr, direction="callers"):
    g=json.load(open(path)); k=norm(addr)
    nodes=g.get('nodes',{}); edges=g.get('edges',[])
    if direction=='callers':
        res=[(a,b) for a,b in edges if norm(b)==k]
        print(f"callers of {addr} ({nodes.get(addr,'?')}): {len(res)}")
        for a,b in res: print(f"  {a} {nodes.get(a,'?')}")
    else:
        res=[(a,b) for a,b in edges if norm(a)==k]
        print(f"callees of {addr} ({nodes.get(addr,'?')}): {len(res)}")
        for a,b in res: print(f"  {b} {nodes.get(b,'?')}")

def strs(path, sub):
    for r in load(path):
        s=json.dumps(r, ensure_ascii=False)
        if sub.lower() in s.lower():
            print(s[:900])

if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='func': funcs(sys.argv[2], sys.argv[3:])
    elif cmd=='grep': grepc(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv)>4 else 20)
    elif cmd=='callers': callers(sys.argv[2], sys.argv[3], 'callers')
    elif cmd=='callees': callers(sys.argv[2], sys.argv[3], 'callees')
    elif cmd=='str': strs(sys.argv[2], sys.argv[3])


def run(argv):
    import sys
    old = sys.argv
    sys.argv = ["q"] + list(argv)
    try:
        return main()
    finally:
        sys.argv = old
