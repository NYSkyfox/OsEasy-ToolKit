#!/usr/bin/env python3
"""Reachability over FUN_ edges extracted from bulk-decompiled pseudocode."""
import json, re, sys
from collections import deque, defaultdict

def load(p):
    recs = {}
    for line in open(p):
        try:
            r = json.loads(line)
        except Exception:
            continue
        recs[r['address']] = r
    return recs

def build(recs):
    edges = defaultdict(set)
    for a, r in recs.items():
        b = r.get('pseudocode') or ''
        for t in re.findall(r'\bFUN_([0-9a-fA-F]{6,8})\b', b):
            edges[a].add('0x' + t.lower())
    return edges

def main():
    path = sys.argv[1]
    roots = sys.argv[2].split(',')
    recs = load(path)
    edges = build(recs)
    seen = set()
    q = deque(roots)
    depth = {r: 0 for r in roots}
    while q:
        a = q.popleft()
        if a in seen:
            continue
        seen.add(a)
        for t in edges.get(a, ()):
            if t not in depth:
                depth[t] = depth[a] + 1
            if t not in seen:
                q.append(t)
    print(f'reachable {len(seen)} of {len(recs)} functions')
    from collections import Counter
    print('depth histogram:', sorted(Counter(depth.values()).items())[:14])
    json.dump(sorted(seen), open(path + '.reach.json', 'w'))
    # print functions with biggest pseudocode among reachable
    big = sorted((a for a in seen if a in recs), key=lambda a: -len(recs[a].get('pseudocode') or ''))
    for a in big[:60]:
        print(f'{a} d={depth.get(a)} {len(recs[a].get("pseudocode") or ""):6d}B {recs[a].get("name")}')

if __name__ == "__main__":
    main()


def run(argv):
    import sys
    old = sys.argv
    sys.argv = ["reach"] + list(argv)
    try:
        return main()
    finally:
        sys.argv = old
