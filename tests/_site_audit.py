import os, struct
from oseasy_toolkit.features.patch import memory, tables
SAMPLE = "/opt/dockers/ghidra/ghidra/samples/os-easy"

def sections(data):
    e = struct.unpack_from("<I", data, 0x3C)[0]
    n = struct.unpack_from("<H", data, e + 6)[0]
    osz = struct.unpack_from("<H", data, e + 20)[0]
    out = []
    for i in range(n):
        o = e + 24 + osz + i * 40
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        out.append((va, vsize, rawptr, rawsize))
    return out

def r2o(secs, rva):
    for va, vsize, rawptr, rawsize in secs:
        if va <= rva < va + max(vsize, rawsize):
            return rawptr + (rva - va)
    return None

def o2r(secs, off):
    for va, vsize, rawptr, rawsize in secs:
        if rawptr <= off < rawptr + rawsize:
            return va + (off - rawptr)
    return None

bad, good, missing = [], 0, []
for spec in tables.MEM_PATCHES:
    path = os.path.join(SAMPLE, spec["module"])
    if not os.path.isfile(path):
        missing.append(spec["key"]); continue
    data = open(path, "rb").read()
    secs = sections(data)
    for site in memory.sites_of(spec):
        off = r2o(secs, site["rva"])
        if off is None:
            bad.append((spec["key"], site["label"], hex(site["rva"]), "rva 未映射", None)); continue
        got = data[off:off + len(site["anchor"])]
        if got == site["anchor"]:
            o2 = off + site["anchor_off"]
            ok = data[o2:o2 + len(site["orig"])] == site["orig"]
            if ok:
                good += 1
            else:
                bad.append((spec["key"], site["label"], hex(site["rva"]), "anchor_off 处不是 orig",
                            data[o2:o2 + len(site["orig"])].hex()))
        else:
            pos = data.find(site["anchor"])
            where = []
            p = 0
            while p >= 0 and len(where) < 4:
                p = data.find(site["anchor"], p)
                if p < 0: break
                where.append("0x%X" % o2r(secs, p)); p += 1
            bad.append((spec["key"], site["label"], hex(site["rva"]), "rva 不是锚点起点", where))

print("OK 站点:", good)
print("问题站点:", len(bad))
for row in bad:
    print("   %-14s %-28s %-10s %-18s %s" % row)
print("模块缺失:", missing)
