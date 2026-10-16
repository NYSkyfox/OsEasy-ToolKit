const frida = require('frida');
const fs = require('fs');
const path = require('path');

const workspace = process.argv[2];
const studentDir = path.join(workspace, 'os-easy multicast teaching system');
const studentExe = path.join(studentDir, 'Student.exe');
const outputDir = path.join(workspace, 'decrypt_output');

if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });

console.log('[*] Spawn:', studentExe);

frida.spawn([studentExe]).then(pid => {
    return frida.attach(pid).then(session => {
        const messages = [];
        const errors = [];
        
        const script = session.createScript(`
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
                                            for (var i=0;i<a.length;i++){
                                                var b=a[i];
                                                hex+=('0'+b.toString(16)).slice(-2);
                                                if(b>=32&&b<127)txt+=String.fromCharCode(b);else txt+='.';
                                            }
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
        `);
        
        script.on('message', (msg, data) => {
            console.log('[MSG]', JSON.stringify(msg));
            if (msg.type === 'send') {
                messages.push(msg.payload);
            } else if (msg.type === 'error') {
                errors.push(msg.description || '');
                console.log('[ERR]', msg.description || '');
            }
        });
        
        script.load();
        frida.resume(pid);
        console.log('[*] Resumed, waiting 50s...');
        
        setTimeout(() => {
            const pwMsgs = messages.filter(m => m && m.type === 'password');
            const lines = [
                'call_count: ' + pwMsgs.length,
                '',
                '--- all messages ---'
            ];
            messages.forEach(m => lines.push(JSON.stringify(m)));
            lines.push('', '--- errors ---');
            errors.forEach(e => lines.push(e));
            
            const result = lines.join('\n');
            fs.writeFileSync(path.join(outputDir, 'hook_result.txt'), result);
            console.log('\n=== RESULTS ===');
            console.log(result);
            console.log('================\n');
            
            try { script.unload(); } catch(e) {}
            try { session.detach(); } catch(e) {}
            process.exit(0);
        }, 50000);
    });
}).catch(e => {
    console.error('[FATAL]', e);
    process.exit(1);
});
