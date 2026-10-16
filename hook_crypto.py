import frida, json, sys, time, struct

pid = int(sys.argv[1]) if len(sys.argv) > 1 else None
if not pid:
    print("Usage: python hook_crypto.py <pid>")
    sys.exit(1)

# Read PE headers to find .data and .rdata sections
exe = "os-easy multicast teaching system/Teacher.exe"
if not __import__('os').path.exists(exe):
    exe = "Teacher.exe"
data = open(exe, 'rb').read()

pe_off = struct.unpack_from('<I', data, 0x3c)[0]
nsec = struct.unpack_from('<H', data, pe_off + 6)[0]
opt_h = pe_off + 24
ib = struct.unpack_from('<I', data, opt_h + 28)[0]
opt_size = struct.unpack_from('<H', data, pe_off + 20)[0]
sec_off = opt_h + opt_size
data_rva = data_vsize = rdata_rva = rdata_vsize = 0
for i in range(nsec):
    o = sec_off + i * 40
    name = data[o:o+8].rstrip(b'\x00').decode('latin1')
    vs, rva, rs = struct.unpack_from('<III', data, o + 8)
    if name == '.data':
        data_rva, data_vsize = rva, vs
    elif name == '.rdata':
        rdata_rva, rdata_vsize = rva, vs

print(f"[*] ImageBase={ib:#x} .data RVA={data_rva:#x} VSize={data_vsize:#x} .rdata RVA={rdata_rva:#x} VSize={rdata_vsize:#x}")

session = frida.attach(pid)
results = []

def on_message(message, data_arg):
    if message['type'] == 'send':
        payload = dict(message['payload'])
        if data_arg:
            payload['_raw'] = data_arg
        results.append(payload)
        t = payload.get('type', '?')
        extra = ''
        if 'count' in payload:
            extra = f" count={payload['count']}"
        print(f"[*] {t}{extra}")
    elif message['type'] == 'error':
        print(f"[!] {message}")

js = f"""
var mod = Process.findModuleByName('Teacher.exe');
if (!mod) {{
    send({{type: 'error', msg: 'Teacher.exe module not found'}});
}} else {{
    var dataAddr = mod.base.add({data_rva:#x});
    var rdataAddr = mod.base.add({rdata_rva:#x});
    console.log('[+] .data at ' + dataAddr);

    var dlen = Math.min({data_vsize:#x}, 8192);
    send({{type: 'data_dump', addr: dataAddr.toString(), len: dlen}}, dataAddr.readByteArray(dlen));

    var rlen = Math.min({rdata_vsize:#x}, 8192);
    send({{type: 'rdata_dump', addr: rdataAddr.toString(), len: rlen}}, rdataAddr.readByteArray(rlen));

    var keyBin = '1e 7b 44 be ea 88 2d 13 63 6b c0 29 00 83 b2 4a';
    var ranges = mod.enumerateRanges('r--');
    var hits = [];
    for (var i = 0; i < ranges.length; i++) {{
        try {{
            var f = Memory.scanSync(ranges[i].base, ranges[i].size, keyBin);
            for (var j = 0; j < f.length; j++) hits.push(f[j].address.toString(16));
        }} catch(e) {{}}
    }}
    send({{type: 'binary_key_hits', count: hits.length, addrs: hits}});

    var keyAscii = '31 65 37 62 34 34 62 65 65 61 38 38 32 64 31 33 36 33 36 62 63 30 32 39 30 30 38 33 62 32 34 61';
    var ahits = [];
    for (var i = 0; i < ranges.length; i++) {{
        try {{
            var f2 = Memory.scanSync(ranges[i].base, ranges[i].size, keyAscii);
            for (var j = 0; j < f2.length; j++) ahits.push(f2[j].address.toString(16));
        }} catch(e) {{}}
    }}
    send({{type: 'ascii_key_hits', count: ahits.length, addrs: ahits}});
}}
"""

script = session.create_script(js)
script.on('message', on_message)
script.load()
time.sleep(10)

# Save results
with open('hook_output.txt', 'w') as f:
    f.write(f"ImageBase={ib:#x} data_rva={data_rva:#x} data_vsize={data_vsize:#x} rdata_rva={rdata_rva:#x} rdata_vsize={rdata_vsize:#x}\n")
    for r in results:
        raw = r.pop('_raw', None)
        f.write(json.dumps(r, default=str) + '\n')
        if raw:
            t = r.get('type', 'dump')
            fname = f"{t}.bin"
            with open(fname, 'wb') as bf:
                bf.write(raw)
            f.write(f"  -> saved to {fname} ({len(raw)} bytes)\n")

with open('key_hits.txt', 'w') as f:
    for r in results:
        if r.get('type') in ('binary_key_hits', 'ascii_key_hits'):
            f.write(f"{r['type']}: count={r['count']}\n")
            for a in r.get('addrs', []):
                f.write(f"  0x{a}\n")

print(f"[*] Done. {len(results)} messages received.")
