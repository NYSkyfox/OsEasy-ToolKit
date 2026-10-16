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

pid = frida.spawn([exe])
print(f"[*] Spawned PID {pid}, attaching...")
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
            print(f"[*] {t}: {json.dumps(payload, default=str)[:200]}")
    elif message['type'] == 'error':
        print(f"[!] {message}")

# Hook FUN_004992f0 - it will be called during Student.exe startup
# On exit, the std::string output (arg1) will be populated
js = """
var mod = Process.findModuleByName('Student.exe');
if (!mod) {
    send({type: 'error', msg: 'module not found'});
} else {
    var func_addr = mod.base.add(0x992f0);  // VA 0x4992f0
    console.log('[+] Hooking FUN_004992f0 at ' + func_addr);
    
    var callCount = 0;
    Interceptor.attach(func_addr, {
        onEnter: function(args) {
            callCount++;
            // args[0] = pointer to output std::string (thiscall: this in ecx, arg1 on stack)
            // But this is a free function (not method), so arg1 is the first stack arg
            this.arg1 = args[0];
            console.log('[*] FUN_004992f0 called #' + callCount + ', arg1=' + this.arg1);
        },
        onLeave: function(retval) {
            try {
                var strObj = this.arg1;
                var cnt = strObj.add(4).readU32();
                if (cnt > 0 && cnt < 256) {
                    var bty = strObj.readPointer();
                    var dataAddr;
                    if (bty.isNull()) {
                        dataAddr = strObj.add(12);  // SSO buffer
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
                        pt += (c >= 32 && c < 127) ? String.fromCharCode(c) : ('\\x' + c.toString(16));
                    }
                    console.log('[+] RESULT: len=' + cnt + ' pt=' + pt);
                    send({type: 'password', plaintext: pt, hex: hexstr, length: cnt, call: callCount});
                } else {
                    console.log('[*] FUN_004992f0 #' + callCount + ': empty result (cnt=' + cnt + ')');
                    send({type: 'empty', call: callCount, cnt: cnt});
                }
            } catch(e) {
                console.log('[!] onLeave error: ' + e);
                send({type: 'onLeave_error', msg: e.toString(), call: callCount});
            }
        }
    });
    console.log('[+] Hook installed, resuming...');
}
"""

script = session.create_script(js)
script.on('message', on_message)
script.load()

print("[*] Resuming process...")
frida.resume(pid)

# Wait for the function to be called during init
print("[*] Waiting 30s for natural call...")
time.sleep(30)

# Check if we got the password
password = ""
for r in results:
    if r.get('type') == 'password' and r.get('length', 0) > 0:
        password = r.get('plaintext', '')
        break

# If still no password, the function might not have been called yet
# Try to trigger it by waiting longer or sending a signal
if not password:
    print("[!] No natural call captured in 30s. Waiting 15 more seconds...")
    time.sleep(15)
    for r in results:
        if r.get('type') == 'password' and r.get('length', 0) > 0:
            password = r.get('plaintext', '')
            break

try:
    frida.kill(pid)
except:
    pass

with open(os.path.join(ws, 'hook_output.txt'), 'w') as f:
    f.write(f"Student.exe ImageBase={ib:#x}\n")
    f.write(f"Messages: {len(results)}\n\n")
    for r in results:
        f.write(json.dumps(r, default=str) + '\n')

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
    print("\n[!] No password captured. Check hook_output.txt")
    # Show what we did capture
    for r in results:
        print(f"  {r.get('type','?')}: {str(r)[:100]}")
