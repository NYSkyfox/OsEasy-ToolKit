import frida, json, sys, time, struct, os

ws = sys.argv[1] if len(sys.argv) > 1 else '.'
exe = os.path.join(ws, "os-easy multicast teaching system", "Teacher.exe")
if not os.path.exists(exe):
    exe = os.path.join(ws, "Teacher.exe")

data = open(exe, 'rb').read()
pe_off = struct.unpack_from('<I', data, 0x3c)[0]
nsec = struct.unpack_from('<H', data, pe_off + 6)[0]
opt_h = pe_off + 24
ib = struct.unpack_from('<I', data, opt_h + 28)[0]
opt_size = struct.unpack_from('<H', data, pe_off + 20)[0]
sec_off = opt_h + opt_size
data_rva = data_vsize = 0
for i in range(nsec):
    o = sec_off + i * 40
    name = data[o:o+8].rstrip(b'\x00').decode('latin1')
    vs, rva, rs = struct.unpack_from('<III', data, o + 8)
    if name == '.data':
        data_rva, data_vsize = rva, vs

print(f"[*] ImageBase={ib:#x} .data RVA={data_rva:#x} VSize={data_vsize:#x}")
print(f"[*] Spawning {exe} ...")

pid = frida.spawn([exe])
print(f"[*] Spawned PID {pid}, attaching...")
session = frida.attach(pid)

results = []
key_captures = []

def on_message(message, data_arg):
    if message['type'] == 'send':
        payload = dict(message['payload'])
        if data_arg:
            payload['_raw'] = data_arg
        results.append(payload)
        t = payload.get('type', '?')
        if t == 'key_capture':
            key_captures.append(payload)
            print(f"[+] KEY at off={payload.get('offset_in_data','?')}: {payload.get('hex','?')}")
        else:
            extra = f" count={payload['count']}" if 'count' in payload else ''
            print(f"[*] {t}{extra}")
    elif message['type'] == 'error':
        print(f"[!] {message}")

js = f"""
var mod = Process.findModuleByName('Teacher.exe');
if (!mod) {{
    send({{type: 'error', msg: 'module not found'}});
}} else {{
    var dataBase = mod.base.add({data_rva:#x});
    var dataEnd = dataBase.add({data_vsize:#x});
    console.log('[+] .data: ' + dataBase + ' size=' + {data_vsize:#x});

    var hooked = 0;
    var mods = Process.enumerateModules();
    for (var mi = 0; mi < mods.length; mi++) {{
        var m = mods[mi];
        if (m.name === 'kernel32.dll' || m.name === 'msvcrt.dll' || m.name.indexOf('api-ms-win-core') >= 0) {{
            var exp = m.findExportByName('memcpy');
            if (exp) {{
                try {{
                    Interceptor.attach(exp, {{
                        onEnter: function(args) {{
                            var len = args[2].toInt32();
                            if (len === 16) {{
                                try {{
                                    var dst = args[0];
                                    var inData = (dst.compare(dataBase) >= 0 && dst.compare(dataEnd) < 0);
                                    if (inData) {{
                                        var bytes = args[1].readByteArray(16);
                                        var arr = new Uint8Array(bytes);
                                        var hexstr = '';
                                        for (var i = 0; i < 16; i++) hexstr += ('0'+arr[i].toString(16)).slice(-2);
                                        send({{type: 'key_capture', dst: dst.toString(), offset_in_data: dst.sub(dataBase).toInt32(), hex: hexstr}});
                                    }}
                                }} catch(e) {{}}
                            }}
                        }}
                    }});
                    hooked++;
                }} catch(e) {{}}
            }}
        }}
    }}
    console.log('[+] Hooked memcpy in ' + hooked + ' modules');
}}
"""

script = session.create_script(js)
script.on('message', on_message)
script.load()

print("[*] Resuming process...")
frida.resume(pid)
print("[*] Waiting 15s for crypto init...")
time.sleep(15)

# Dump .data AFTER init
dump_js = f"""
var mod = Process.findModuleByName('Teacher.exe');
var dataBase = mod.base.add({data_rva:#x});
var dlen = {data_vsize:#x};
if (dlen > 131072) dlen = 131072;
send({{type: 'data_dump_after', addr: dataBase.toString(), len: dlen}}, dataBase.readByteArray(dlen));
"""
script2 = session.create_script(dump_js)
script2.on('message', on_message)
script2.load()
time.sleep(3)

scan_js = """
var mod = Process.findModuleByName('Teacher.exe');
var keyBin = '1e 7b 44 be ea 88 2d 13 63 6b c0 29 00 83 b2 4a';
var ranges = mod.enumerateRanges('r--');
var hits = [];
for (var i = 0; i < ranges.length; i++) {
    try {
        var f = Memory.scanSync(ranges[i].base, ranges[i].size, keyBin);
        for (var j = 0; j < f.length; j++) hits.push(f[j].address.toString(16));
    } catch(e) {}
}
send({type: 'binary_key_hits', count: hits.length, addrs: hits});
"""
script3 = session.create_script(scan_js)
script3.on('message', on_message)
script3.load()
time.sleep(3)

try:
    frida.kill(pid)
except:
    pass

with open(os.path.join(ws, 'hook_output.txt'), 'w') as f:
    f.write(f"ImageBase={ib:#x} data_rva={data_rva:#x} data_vsize={data_vsize:#x}\n")
    for r in results:
        raw = r.pop('_raw', None)
        f.write(json.dumps(r, default=str) + '\n')
        if raw:
            t = r.get('type', 'dump')
            fname = os.path.join(ws, f"{t}.bin")
            with open(fname, 'wb') as bf:
                bf.write(raw)
            f.write(f"  -> saved to {fname} ({len(raw)} bytes)\n")

with open(os.path.join(ws, 'key_hits.txt'), 'w') as f:
    for r in results:
        if r.get('type') in ('binary_key_hits', 'key_capture'):
            f.write(json.dumps(r, default=str) + '\n')

with open(os.path.join(ws, 'key_captures.txt'), 'w') as f:
    f.write(f"Total key captures: {len(key_captures)}\n")
    for kc in key_captures:
        f.write(f"  dst={kc['dst']} off={kc.get('offset_in_data','?')} key={kc['hex']}\n")

print(f"[*] Done. {len(results)} messages, {len(key_captures)} key captures.")
