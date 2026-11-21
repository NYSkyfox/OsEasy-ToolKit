#!/usr/bin/env python3
"""Query a bulk-decompiled jsonl: show/pseudocode/grep/stats.
Usage:
  pc2.py <jsonl> show <addr|name-substr>
  pc2.py <jsonl> grep <regex> [ctx]
  pc2.py <jsonl> stats
  pc2.py <jsonl> calls <addr>       # list FUN_ targets inside a body
"""
import json, sys, re

def load(p):
    out = []
    for line in open(p):
        try: out.append(json.loads(line))
        except Exception: pass
    return out

def main():
    path, cmd = sys.argv[1], sys.argv[2]
    recs = load(path)
    if cmd == 'stats':
        n = len(recs)
        sizes = [len(r.get('pseudocode') or '') for r in recs]
        empty = sum(1 for s in sizes if s == 0)
        sizes.sort()
        print(f"records {n}  empty {empty}")
        if n:
            print(f"bytes total {sum(sizes)}  median {sizes[n//2]}  max {sizes[-1]}")
        return
    if cmd == 'show':
        key = sys.argv[3]
        hits = [r for r in recs if r.get('address') == key]
        if not hits:
            hits = [r for r in recs if key.lower() in (r.get('name') or '').lower()]
        print(f"# {len(hits)} hit(s)")
        for r in hits[:8]:
            print('=' * 70)
            print('ADDR', r.get('address'), 'NAME', r.get('name'), 'STATUS', r.get('status'))
            print(r.get('pseudocode') or '(empty)')
        return
    if cmd == 'grep':
        pat = re.compile(sys.argv[3])
        ctx = int(sys.argv[4]) if len(sys.argv) > 4 else 0
        n = 0
        for r in recs:
            body = r.get('pseudocode') or ''
            if pat.search(body):
                n += 1
                print(f"--- {r.get('address')} {r.get('name')}")
                for i, line in enumerate(body.splitlines()):
                    if pat.search(line):
                        print(f"   {i:5d}: {line.strip()[:200]}")
        print(f"# {n} function(s) matched")
        return
    if cmd == 'calls':
        key = sys.argv[3]
        hits = [r for r in recs if r.get('address') == key]
        if not hits:
            hits = [r for r in recs if key.lower() in (r.get('name') or '').lower()]
        for r in hits[:4]:
            body = r.get('pseudocode') or ''
            tg = sorted(set(re.findall(r'\b(FUN_[0-9a-f]+)\s*\(', body)))
            names = sorted(set(re.findall(r'\b([A-Za-z_][A-Za-z0-9_:~<>]{4,})\s*\(', body)))
            print(f"# {r.get('address')} {r.get('name')}  FUN_ targets {len(tg)}")
            print('  ', ' '.join(tg))
            print('  named:', ' '.join(names[:60]))
        return
    print('unknown cmd')

if __name__ == "__main__":
    main()


def run(argv):
    import sys
    old = sys.argv
    sys.argv = ["pc2"] + list(argv)
    try:
        return main()
    finally:
        sys.argv = old
