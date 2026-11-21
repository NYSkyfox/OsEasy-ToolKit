import struct
S = "/opt/dockers/ghidra/ghidra/samples/os-easy"

def secs(data):
    e = struct.unpack_from("<I", data, 0x3C)[0]
    n = struct.unpack_from("<H", data, e + 6)[0]
    osz = struct.unpack_from("<H", data, e + 20)[0]
    out = []
    for i in range(n):
        o = e + 24 + osz + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("latin1")
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        out.append((name, va, vsize, rawptr, rawsize))
    return out

def r2o(ss, rva):
    for name, va, vsize, rawptr, rawsize in ss:
        if va <= rva < va + max(vsize, rawsize):
            return rawptr + (rva - va)
    return None

print("=== Teacher.exe ===")
t = open(S + "/Teacher.exe", "rb").read()
ss = secs(t)
for rva, label in ((0x55A900, "FUN_0055a900 狗检测入口"), (0x55AB4C, "自杀调用点")):
    o = r2o(ss, rva)
    print("%-22s rva=0x%X off=0x%X bytes=%s" % (label, rva, o, t[o:o + 12].hex()))
o = r2o(ss, 0x55AB4C)
rel = struct.unpack_from("<i", t, o + 1)[0]
print("   call 目标 = 0x%X (报告称 0x5637b0)" % (0x55AB4C + 5 + rel))
for label, hx in (("nodog_dialog 锚点", "558bec6aff687f18"),
                  ("自杀点上下文", "e85f8c0000")):
    b = bytes.fromhex(hx)
    print("   %s 出现 %d 次" % (label, t.count(b)))

print()
print("=== EncryptImpLib.dll ===")
d = open(S + "/EncryptImpLib.dll", "rb").read()
ss2 = secs(d)
o = r2o(ss2, 0x228D0)
print("FUN_100228d0 rva=0x228D0 off=0x%X bytes=%s" % (o, d[o:o + 16].hex()))
for label, hx in (("锚点 558bec6aff68a86d0710", "558bec6aff68a86d0710"),
                  ("函数头 558bec", "558bec")):
    b = bytes.fromhex(hx)
    print("   %s 出现 %d 次" % (label, d.count(b)))
