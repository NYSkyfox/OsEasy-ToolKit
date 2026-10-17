(function () {
    function hx(buf, n) {
        var s = '';
        try { for (var i = 0; i < n; i++) s += ('0' + buf[i].toString(16)).slice(-2); }
        catch (e) { s += '<err>'; }
        return s;
    }
    function readmem(p, n) {
        var a = [];
        try { for (var i = 0; i < n; i++) a.push(p.add(i).readU8()); return a; }
        catch (e) { return null; }
    }
    try {
        var mod = Process.findModuleByName('Student.exe');
        if (mod) {
            Interceptor.attach(mod.base.add(0x992f0), {
                onEnter: function (a) { this.out = a[0]; },
                onLeave: function () {
                    try {
                        var so = this.out;
                        var len = so.add(16).readU32();
                        if (len < 0 || len > 1024) return;
                        var ptr = so.readU32();
                        if (!ptr || ptr < 0x10000 || ptr > 0xffff0000) return;
                        var b = readmem(new NativePointer(ptr), len);
                        if (b) send({ type: 'log', msg: '[992f0] OUT len=' + len + ' hex=' + hx(b, len) });
                    } catch (e) {}
                }
            });
            send({ type: 'log', msg: '[ok] 0x992f0 output hook' });
        }
    } catch (e) { send({ type: 'log', msg: '[err] 992f0 ' + e }); }

    var done = false;
    var names = ['CryptAcquireContext','CryptImportKey','CryptEncrypt','CryptDecrypt','CryptHashData'];
    function tryHook() {
        if (done) return true;
        var ok = 0;
        for (var i = 0; i < names.length; i++) {
            var name = names[i];
            var addr = null;
            try { addr = Module.getExportByName('advapi32.dll', name); } catch (e) {}
            if (!addr) continue;
            try {
                Interceptor.attach(addr, {
                    onEnter: function (a) {
                        var esp = this.context.esp;
                        try {
                            if (name === 'CryptImportKey') {
                                var pb = esp.add(8).readPointer();
                                var len = esp.add(12).readU32();
                                var flags = esp.add(24).readU32();
                                send({ type: 'log', msg: '>>> CryptImportKey len=' + len + ' flags=0x' + flags.toString(16) });
                                if (len > 0 && len <= 256) { var b = readmem(pb, len); if (b) send({ type: 'log', msg: '    KEY=' + hx(b, len) }); }
                            } else if (name === 'CryptDecrypt' || name === 'CryptEncrypt') {
                                var flags2 = esp.add(20).readU32();
                                var pb2 = esp.add(24).readPointer();
                                var pcb = esp.add(28).readPointer();
                                var cb = 0; try { cb = pcb.readU32(); } catch (e) {}
                                var d = null; if (cb > 0 && cb <= 2048) d = readmem(pb2, cb);
                                send({ type: 'log', msg: '>>> ' + name + ' flags=0x' + flags2.toString(16) + ' len=' + cb + ' data=' + (d ? hx(d, Math.min(cb, 64)) : '?') });
                            } else if (name === 'CryptHashData') {
                                var pb3 = esp.add(16).readPointer();
                                var len3 = esp.add(20).readU32();
                                var d3 = null; if (len3 > 0 && len3 <= 2048) d3 = readmem(pb3, len3);
                                send({ type: 'log', msg: '>>> CryptHashData len=' + len3 + ' data=' + (d3 ? hx(d3, Math.min(len3, 64)) : '?') });
                            }
                        } catch (e) { send({ type: 'log', msg: '[hook-err] ' + name + ': ' + e }); }
                    }
                });
                ok++;
            } catch (e) { send({ type: 'log', msg: '[attach-err] ' + name + ' ' + e }); }
        }
        if (ok >= names.length) { done = true; send({ type: 'log', msg: '[OK] all crypto hooks armed (' + ok + '/' + names.length + ')' }); }
        return done;
    }
    if (!tryHook()) {
        var tries = 0;
        var t = setInterval(function () {
            tries++;
            if (tryHook()) { clearInterval(t); }
            else if (tries > 300) { send({ type: 'log', msg: '[giveup] advapi32 crypto not found in 30s' }); clearInterval(t); }
        }, 100);
    }
})();
