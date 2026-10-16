import frida, json, sys, time, struct, os

ws = sys.argv[1] if len(sys.argv) > 1 else '.'
# Use Student.exe (has the decrypt function FUN_004992f0)
exe = os.path.join(ws, "os-easy multicast teaching system", "Student.exe")
if not os.path.exists(exe):
    exe = os.path.join(ws, "Student.exe")
if not os.path.exists(exe):
    print(f"[!] Student.exe not found at {exe}")
    sys.exit(1)

# Read PE headers to get ImageBase
data = open(exe, 'rb').read()
pe_off = struct.unpack_from('<I', data, 0x3c)[0]
opt_h = pe_off + 24
ib = struct.unpack_from('<I', data, opt_h + 28)[0]
print(f"[*] Student.exe ImageBase={ib:#x} size={len(data)}")

print(f"[*] Spawning {exe} ...")
pid = frida.spawn([exe])
print(f"[*] Spawned PID {pid}")
session = frida.attach(pid)

results = []

def on_message(message, data_arg):
    if message['type'] == 'send':
        payload = dict(message['payload'])
        if data_arg:
            payload['_raw'] = data_arg
        results.append(payload)
        print(f"[*] {json.dumps(payload, default=str)[:200]}")
    elif message['type'] == 'error':
        print(f"[!] {message}")

# Resume and wait for initialization
print("[*] Resuming...")
frida.resume(pid)
print("[*] Waiting 20s for init (core.conf load + crypto setup)...")
time.sleep(20)

# Now try to call FUN_004992f0 directly
# VA = 0x4992f0 (relative to image base 0x400000)
# This function: decrypts /Password/ from core.conf and stores result in a std::string*
# Calling convention: cdecl, one arg (pointer to output std::string)

js = f"""
var mod = Process.findModuleByName('Student.exe');
if (!mod) {{
    send({{type: 'error', msg: 'Student.exe module not found'}});
}} else {{
    console.log('[+] Student.exe base: ' + mod.base);
    
    // FUN_004992f0 is at VA 0x4992f0, so offset from base = 0x4992f0 - 0x400000 = 0x992f0
    var func_va = 0x4992f0;
    var func_addr = mod.base.add(func_va - 0x400000);
    console.log('[+] FUN_004992f0 at: ' + func_addr);
    
    // Method 1: Allocate a std::string (24 bytes on MSVC x86) and pass it
    // MSVC x86 std::string layout: [ptr:4][size:4][capacity:4][SSO_buffer:12]
    var strObj = Memory.alloc(32);
    strObj.writeU32(0);      // _Bty = null
    strObj.add(4).writeU32(0);   // _Cnt = 0
    strObj.add(8).writeU32(0);   // _Cpy = 0
    // Zero out SSO buffer
    for (var i = 12; i < 24; i++) strObj.add(i).writeU8(0);
    
    try {{
        var func = new NativeFunction(func_addr, 'pointer', ['pointer']);
        var result = func(strObj);
        console.log('[+] FUN_004992f0 returned: ' + result);
        
        var cnt = strObj.add(4).readU32();
        var bty = strObj.readPointer();
        console.log('[+] string: _Bty=' + bty + ' _Cnt=' + cnt);
        
        if (cnt > 0 && cnt < 256) {{
            // Check if SSO (pointer points within the object)
            var dataAddr;
            if (bty.compare(strObj) >= 0 && bty.compare(strObj.add(24)) < 0) {{
                dataAddr = strObj;  // SSO: data starts at offset 0
            }} else {{
                dataAddr = bty;
            }}
            var plaintext = dataAddr.readUtf8String(cnt);
            var hexstr = '';
            for (var i = 0; i < cnt; i++) {{
                hexstr += ('0' + dataAddr.add(i).readU8().toString(16)).slice(-2);
            }}
            send({{type: 'password', plaintext: plaintext, hex: hexstr, length: cnt}});
        }} else {{
            send({{type: 'password_empty', cnt: cnt, raw: hexdump(strObj, {{length: 32}})}});
        }}
    }} catch(e) {{
        send({{type: 'call_error', msg: e.toString()}});
    }}
    
    // Method 2: Try with a larger buffer (in case it expects a different structure)
    try {{
        var buf2 = Memory.alloc(128);
        for (var i = 0; i < 128; i++) buf2.add(i).writeU8(0);
        var func2 = new NativeFunction(func_addr, 'pointer', ['pointer']);
        var result2 = func2(buf2);
        // First 4 bytes might be length, then data
        var len2 = buf2.readU32();
        if (len2 > 0 && len2 < 120) {{
            var pt2 = buf2.add(4).readUtf8String(len2);
            send({{type: 'password_buf2', plaintext: pt2, length: len2}});
        }}
    }} catch(e) {{
        // ignore
    }}
}}
"""

script = session.create_script(js)
script.on('message', on_message)
script.load()
time.sleep(5)

try:
    frida.kill(pid)
except:
    pass

# Save results
with open(os.path.join(ws, 'hook_output.txt'), 'w') as f:
    f.write(f"Student.exe ImageBase={ib:#x}\n")
    f.write(f"Total messages: {len(results)}\n\n")
    for r in results:
        raw = r.pop('_raw', None)
        f.write(json.dumps(r, default=str) + '\n')
        if raw:
            t = r.get('type', 'dump')
            fname = os.path.join(ws, f"{t}.bin")
            with open(fname, 'wb') as bf:
                bf.write(raw)
            f.write(f"  -> saved to {fname}\n")

# Extract password
password = ""
for r in results:
    if r.get('type') == 'password':
        password = r.get('plaintext', '')
        print(f"\n{'='*50}")
        print(f"[*** DECRYPTED PASSWORD: {password!r}")
        print(f"{'='*50}")
        break
    elif r.get('type') == 'password_buf2':
        password = r.get('plaintext', '')
        print(f"\n{'='*50}")
        print(f"[*** DECRYPTED PASSWORD (buf2): {password!r}")
        print(f"{'='*50}")
        break

if not password:
    print("\n[!] No password extracted. Check hook_output.txt for details.")

with open(os.path.join(ws, 'decrypt_result.txt'), 'w') as f:
    f.write(f"Password: {password}\n")
    f.write(f"\nAll messages:\n")
    for r in results:
        f.write(json.dumps(r, default=str) + '\n')
