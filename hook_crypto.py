# hook_crypto.py - v6b
import frida, sys, time, os

workspace = sys.argv[1]
student_dir = os.path.join(workspace, 'os-easy multicast teaching system')
student_exe = os.path.join(student_dir, 'Student.exe')
output_dir = os.path.join(workspace, 'decrypt_output')
os.makedirs(output_dir, exist_ok=True)

print('[*] Spawn:', student_exe)
pid = frida.spawn([student_exe])
session = frida.attach(pid)

FRIDA_JS = r'''
const base = Process.findModuleByName('Student.exe');
const target = base.add(0x992f0);
var callCount = 0;

Interceptor.attach(target, {
    onEnter: function(args) {
        this.out = args[0];
        callCount++;
    },
    onLeave: function(retval) {
        if (this.out.isNull()) return;
        try {
            var strObj = this.out;
            var len = strObj.add(4).readU32();
            if (len > 0 && len < 256) {
                var ptr = strObj.readPointer();
                var dataPtr;
                if (ptr.isNull() || ptr.equals(strObj.add(16))) {
                    dataPtr = strObj.add(16);
                } else {
                    dataPtr = ptr;
                }
                var raw = dataPtr.readByteArray(len);
                var arr = new Uint8Array(raw);
                var hex = '';
                var txt = '';
                for (var i = 0; i < arr.length; i++) {
                    var b = arr[i];
                    hex += ('0' + b.toString(16)).slice(-2);
                    if (b >= 32 && b < 127) txt += String.fromCharCode(b);
                    else txt += '.';
                }
                send({type: 'password', text: txt, hex: hex, len: len});
            }
        } catch(e) {}
    }
});

setTimeout(function() {
    send({type: 'done', count: callCount});
}, 30000);

send({type: 'status', msg: 'v6b armed'});
'''

messages = []

on_message = lambda m, d: (lambda: (
    print(f"[MSG] {m['payload']}") if m.get('type') == 'send' else None,
    messages.append(m) if m.get('type') == 'send' else None
)() if m else None)

def on_message(m, d):
    if m.get('type') == 'send':
        r = m['payload']
        print(f"[MSG] {r}")
        messages.append(r)

script = session.create_script(FRIDA_JS)
script.on('message', on_message)
script.load()
frida.resume(pid)

print('[*] Resumed. Waiting 35s...')
time.sleep(35)

script.unload()
session.detach()

# Write results
lines = []
lines.append(f"call_count: {len([m for m in messages if m.get('type')=='password'])}")
lines.append('')
lines.append('--- All messages ---')
for m in messages:
    lines.append(f"{m}")

with open(os.path.join(output_dir, 'hook_result.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))

print('[*] Done. Results:')
for m in messages:
    print(f"  {str(m)[:200]}")
