import frida, json, sys, time, struct, os

ws = sys.argv[1] if len(sys.argv) > 1 else '.'
exe = os.path.join(ws, "os-easy multicast teaching system", "Student.exe")
if not os.path.exists(exe):
    exe = os.path.join(ws, "Student.exe")

data = open(exe, 'rb').read()
pe_off = struct.unpack_from('<I', data, 0x3c)[0]
opt_h = pe_off + 24
ib = struct.unpack_from('<I', data, opt_h + 28)[0]
print(f"[*] Student.exe ImageBase={ib:#x}")

print(f"[*] Spawning...")
pid = frida.spawn([exe])
session = frida.attach(pid)

results = []

def on_message(message, data_arg):
    if message['type'] == 'send':
        payload = dict(message['payload'])
        results.append(payload)
        t = payload.get('type', '?')
        if t == 'password':
            print(f"\n[*** PASSWORD: {payload.get('plaintext', '')!r} ({payload.get('length', 0)} chars)")
        else:
            print(f"[*] {t}: {json.dumps(payload, default=str)[:150]}")
    elif message['type'] == 'error':
        print(f"[!] {message}")

print("[*] Resuming...")
frida.resume(pid)
print("[*] Waiting 25s for full init...")
time.sleep(25)

js = """
var mod = Process.findModuleByName('Student.exe');
if (!mod) {
    send({type: 'error', msg: 'module not found'});
} else {
    var func_addr = mod.base.add(0x992f0);
    console.log('[+] Calling FUN_004992f0 at ' + func_addr + ' via Thread.spawn');
    
    var strObj = Memory.alloc(32);
    for (var i = 0; i < 32; i++) strObj.add(i).writeU8(0);
    
    var threadId = Thread.spawn(function() {
        var func = new NativeFunction(func_addr, 'void', ['pointer']);
        func(strObj);
    });
    
    Thread.start(threadId);
    console.log('[+] Thread started, polling for result...');
    
    var timeout = 0;
    var interval = setInterval(function() {
        timeout += 200;
        var cnt = strObj.add(4).readU32();
        if (cnt > 0 && cnt < 256) {
            clearInterval(interval);
            var bty = strObj.readPointer();
            var dataAddr;
            if (bty.isNull()) {
                dataAddr = strObj.add(12);
            } else if (bty.compare(strObj) >= 0 && bty.compare(strObj.add(24)) < 0) {
                dataAddr = strObj;
            } else {
                dataAddr = bty;
            }
            var hexstr = '';
            var pt = '';
            for (var i = 0; i < cnt; i++) {
                var c = dataAddr.add(i).readU8();
                hexstr += ('0' + c.toString(16)).slice(-2);
                pt += (c >= 32 && c < 127) ? String.fromCharCode(c) : '?';
            }
            send({type: 'password', plaintext: pt, hex: hexstr, length: cnt});
        } else if (timeout > 15000) {
            clearInterval(interval);
            var raw = '';
            for (var i = 0; i < 32; i++) raw += ('0' + strObj.add(i).readU8().toString(16)).slice(-2);
            send({type: 'timeout', strObj_hex: raw, cnt: cnt});
        }
    }, 200);
}
"""

script = session.create_script(js)
script.on('message', on_message)
script.load()
time.sleep(20)

try:
    frida.kill(pid)
except:
    pass

with open(os.path.join(ws, 'hook_output.txt'), 'w') as f:
    f.write(f"Student.exe ImageBase={ib:#x}\n")
    f.write(f"Messages: {len(results)}\n\n")
    for r in results:
        f.write(json.dumps(r, default=str) + '\n')

password = ""
for r in results:
    if r.get('type') == 'password':
        password = r.get('plaintext', '')
        break

with open(os.path.join(ws, 'decrypt_result.txt'), 'w') as f:
    f.write(f"Password: {password}\n")
    f.write(f"\nAll messages:\n")
    for r in results:
        f.write(json.dumps(r, default=str) + '\n')

if password:
    print(f"\n{'='*50}")
    print(f"[*** DECRYPTED PASSWORD: {password!r}")
    print(f"{'='*50}")
else:
    print("\n[!] No password extracted. Check hook_output.txt")
