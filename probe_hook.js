const frida = require('frida');
const fs = require('fs');
const path = require('path');

const workspace = process.argv[2];
const studentExe = path.join(workspace, 'os-easy multicast teaching system', 'Student.exe');
const outputDir = path.join(workspace, 'decrypt_output');
if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });

function log(s) { console.log(s); }

const messages = [];
const errors = [];

function writeResult() {
    const pwMsgs = messages.filter(m => m && m.type === 'password');
    const out = [];
    out.push('password_capture_count: ' + pwMsgs.length);
    out.push('');
    out.push('--- all messages ---');
    messages.forEach(m => out.push(JSON.stringify(m)));
    out.push('--- errors ---');
    errors.forEach(e => out.push(e));
    fs.writeFileSync(path.join(outputDir, 'hook_result.txt'), out.join('\n'));
    log('=== SUMMARY: ' + pwMsgs.length + ' password msg(s) ===');
    pwMsgs.forEach(m => log('  ' + JSON.stringify(m)));
}

frida.spawn([studentExe]).then(pid => {
    log('[*] spawn pid=' + pid);
    return frida.attach(pid).then(session => {
        const js = `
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
                                        var raw = p.readByteArray(size);
                                        var a = new Uint8Array(raw);
                                        var hex = '', txt = '';
                                        for (var i=0;i<a.length;i++){
                                            var b=a[i];
                                            hex+=('0'+b.toString(16)).slice(-2);
                                            if(b>=32&&b<127)txt+=String.fromCharCode(b);else txt+='.';
                                        }
                                        send({type:'password', label:label, text:txt, hex:hex, len:size});
                                    };
                                    send2('sso', sso);
                                    if (!buf.isNull()) send2('heap', buf);
                                }
                            } catch(e) { send({type:'error', msg:'onLeave ' + e}); }
                        }
                    });
                    send({type:'status', msg:'hook armed target=' + target});
                } catch(e) { send({type:'error', msg:'attach ' + e}); }
                setTimeout(function(){ send({type:'done', count: callCount}); }, 40000);
            }
        `;
        const script = session.createScript(js);
        log('[*] script.on type=' + typeof script.on + ' script.load type=' + typeof script.load);
        script.on('message', (message, data) => {
            log('[MSG] ' + JSON.stringify(message));
            if (message.type === 'send') messages.push(message.payload);
            else if (message.type === 'error') { errors.push(message.description || ''); log('[ERR] ' + (message.description || '')); }
        });
        script.load();
        frida.resume(pid).then(() => {
            log('[*] Resumed, waiting 50s for natural calls...');
            setTimeout(() => {
                writeResult();
                try { script.unload(); } catch(e) {}
                try { session.detach(); } catch(e) {}
                process.exit(0);
            }, 50000);
        });
    });
}).catch(e => {
    log('[FATAL] ' + e);
    try { fs.writeFileSync(path.join(outputDir, 'hook_result.txt'), 'FATAL ' + e + '\n' + (e.stack||'')); } catch(_){}
    process.exit(1);
});
