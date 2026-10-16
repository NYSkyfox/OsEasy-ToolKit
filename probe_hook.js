const frida = require('frida');
const fs = require('fs');
const path = require('path');

const workspace = process.argv[2];
const studentExe = path.join(workspace, 'os-easy multicast teaching system', 'Student.exe');
const outputDir = path.join(workspace, 'decrypt_output');
if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });

const log = [];
function L(s) { console.log(s); log.push(s); }

async function main() {
    L('[probe] frida.version = ' + frida.version);
    L('[probe] typeof frida.spawn   = ' + typeof frida.spawn);
    L('[probe] typeof frida.attach  = ' + typeof frida.attach);
    L('[probe] typeof frida.resume  = ' + typeof frida.resume);

    L('[*] Spawn: ' + studentExe);
    const pid = await frida.spawn([studentExe]);
    L('[probe] pid=' + pid + ' (typeof ' + typeof pid + ')');

    const session = await frida.attach(pid);
    L('[probe] session keys = ' + Object.keys(session).join(','));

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

    const script = await session.createScript(js);
    L('[probe] script keys = ' + Object.keys(script).join(','));
    L('[probe] typeof script.messages       = ' + (typeof script.messages));
    L('[probe] typeof script.messages.on    = ' + (script.messages ? typeof script.messages.on : 'n/a'));
    L('[probe] typeof script.load           = ' + (typeof script.load));
    L('[probe] typeof script.unload         = ' + (typeof script.unload));

    const messages = [];
    const errors = [];
    script.messages.on('data', (message, data) => {
        L('[MSG] ' + JSON.stringify(message));
        if (message.type === 'send') messages.push(message.payload);
        else if (message.type === 'error') { errors.push(message.description || ''); L('[ERR] ' + (message.description || '')); }
    });

    await script.load();
    L('[probe] script loaded ok');
    await frida.resume(pid);
    L('[*] Resumed, waiting 50s for natural calls...');

    await new Promise(r => setTimeout(r, 50000));

    const pwMsgs = messages.filter(m => m && m.type === 'password');
    const out = [];
    out.push('password_capture_count: ' + pwMsgs.length);
    out.push('');
    out.push('--- probe log ---');
    out.push.apply(out, log);
    out.push('--- all messages ---');
    messages.forEach(m => out.push(JSON.stringify(m)));
    out.push('--- errors ---');
    errors.forEach(e => out.push(e));

    const result = out.join('\n');
    fs.writeFileSync(path.join(outputDir, 'hook_result.txt'), result);
    L('=== SUMMARY ===');
    L('password messages: ' + pwMsgs.length);
    pwMsgs.forEach(m => L('  ' + JSON.stringify(m)));

    try { await script.unload(); } catch(e) {}
    try { await session.detach(); } catch(e) {}
    process.exit(0);
}

main().catch(e => {
    L('[FATAL] ' + e);
    try { fs.writeFileSync(path.join(outputDir, 'hook_result.txt'), log.join('\n') + '\n[FATAL] ' + e); } catch(_){}
    process.exit(1);
});
