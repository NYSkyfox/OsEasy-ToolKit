const frida = require('frida');
const fs = require('fs');
const path = require('path');
const outDir = path.join(process.argv[2] || '.', 'decrypt_output');
if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });

function dump(name, obj) {
    let s = name + ' : ' + typeof obj;
    if (obj && typeof obj === 'object') {
        s += ' [ctor=' + (obj.constructor && obj.constructor.name) + ']';
        try { s += ' keys=[' + Object.keys(obj).join(',') + ']'; } catch(e) {}
        try { s += ' ownProps=[' + Object.getOwnPropertyNames(obj).join(',') + ']'; } catch(e) {}
    }
    console.log(s);
}

async function main() {
    console.log('frida version = ' + frida.version);
    console.log('frida top-level ownProps = ' + Object.getOwnPropertyNames(frida).join(','));

    // attach to our own node process - safe, no GUI
    const session = await frida.attach(process.pid);
    console.log('\n=== session ===');
    dump('session', session);
    console.log('session ownProps = ' + Object.getOwnPropertyNames(session).join(','));

    const script = await session.createScript('send(1+1)');
    console.log('\n=== script ===');
    dump('script', script);
    console.log('script ownProps = ' + Object.getOwnPropertyNames(script).join(','));

    ['message', '__message', 'logHandler', 'messages', 'on', 'off', 'load', 'unload'].forEach(k => {
        dump('script.' + k, script[k]);
    });

    // if script.message is object, drill in
    if (script.message && typeof script.message === 'object') {
        Object.keys(script.message).forEach(k => dump('  script.message.' + k, script.message[k]));
    }
    if (script.__message && typeof script.__message === 'object') {
        console.log('--- drill __message ---');
        Object.getOwnPropertyNames(script.__message).forEach(k => dump('  script.__message.' + k, script.__message[k]));
    }

    // Try to actually receive a message via each candidate API to find the working one
    console.log('\n=== message reception test ===');
    try {
        const results = {};
        // candidate A: script.message as emitter
        if (typeof script.message.on === 'function') { results['script.message.on'] = 'available'; }
        // candidate B: script.on
        if (typeof script.on === 'function') { results['script.on'] = 'available'; }
        // candidate C: script.message is an event emitter-like with different method
        if (script.message && typeof script.message.emit === 'function') { results['script.message.emit'] = 'emitter'; }
        console.log('candidates: ' + JSON.stringify(results));
    } catch(e) { console.log('candidate check err: ' + e); }

    await script.unload();
    await session.detach();
    console.log('\nDONE');
}

main().catch(e => {
    console.log('FATAL ' + e);
    try { fs.writeFileSync(path.join(outDir, 'probe.txt'), String(e) + '\n' + (e.stack||'')); } catch(_){}
    process.exit(1);
});
