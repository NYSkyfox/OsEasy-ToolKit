# hook_crypto.py - v7c
import frida, sys, time, os, threading

workspace = sys.argv[1]
student_exe = os.path.join(workspace, 'os-easy multicast teaching system', 'Student.exe')
output_dir = os.path.join(workspace, 'decrypt_output')
os.makedirs(output_dir, exist_ok=True)

messages = []
errors = []

print('[*] Spawn:', student_exe, flush=True)
pid = frida.spawn([student_exe])
session = frida.attach(pid)

FRIDA_JS = r'''
const mod = Process.findModuleByName('Student.exe');
if (!mod) { send({type:'error', msg:'module not found'}); }
else {
  const base = mod.base;
  send({type:'status', msg:'base=' + base + ' size=' + mod.size});
  var target = base.add(0x992f0);
  var callCount = 0;
  try {
    Interceptor.attach(target, {
      onEnter: function(args) { this.out = args[0]; callCount++; },
      onLeave: function(retval) {
        if (this.out.isNull()) return;
        try {
          var strObj = this.out;
          var size = strObj.add(4).readU32();
          if (size > 0 && size < 256) {
            var buf = strObj.readPointer();
            var sso = strObj.add(12);
            var send2 = function(label, p) {
              try {
                var raw = p.readByteArray(size);
                var a = new Uint8Array(raw);
                var hex = '', txt = '';
                for (var i=0;i<a.length;i++){var b=a[i];hex+=('0'+b.toString(16)).slice(-2);if(b>=32&&b<127)txt+=String.fromCharCode(b);else txt+='.';}
                send({type:'password', label:label, text:txt, hex:hex, len:size});
              } catch(e) {}
            };
            send2('sso', sso);
            if (!buf.isNull()) send2('heap', buf);
          }
        } catch(e) { send({type:'error', msg:'onLeave ' + e}); }
      }
    });
    send({type:'status', msg:'hook armed'});
  } catch(e) { send({type:'error', msg:'attach ' + e}); }

  setTimeout(function() { send({type:'done', count: callCount}); }, 40000);
}
'''

def on_message(m, d):
    if m.get('type') == 'send':
        r = m['payload']
        print('[MSG]', r, flush=True)
        messages.append(r)
    elif m.get('type') == 'error':
        desc = m.get('description', '')
        print('[ERR]', desc, flush=True)
        errors.append(desc)

script = session.create_script(FRIDA_JS)
script.on('message', on_message)
script.load()
frida.resume(pid)
print('[*] Resumed, pumping loop for 48s...', flush=True)

loop = frida.get_main_loop()

def stopper():
    time.sleep(48)
    loop.quit()

t = threading.Thread(target=stopper, daemon=True)
t.start()
loop.run()

print('[*] Loop done.', flush=True)
try:
    script.unload()
    session.detach()
except Exception as e:
    print('[*] detach:', e, flush=True)

lines = ['call_count: %d' % len([m for m in messages if isinstance(m, dict) and m.get('type') == 'password']), '', '--- messages ---']
for m in messages:
    lines.append(str(m))
lines += ['', '--- errors ---']
for e in errors:
    lines.append(str(e))

with open(os.path.join(output_dir, 'hook_result.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))

print('[*] Total messages: %d, errors: %d' % (len(messages), len(errors)), flush=True)
for m in messages:
    print('  ', str(m)[:200], flush=True)
