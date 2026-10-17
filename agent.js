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
    function hookC(name) {
        var addr = null;
        try { addr = Module.getExportByName('advapi32.dll', name); } catch (e) {}
        if (!addr) { send({ type: 'log', msg: '[miss] advapi32!' + name }); return; }
        Interceptor.attach(addr, {
            onEnter: function (a) {
                var esp = this.context.esp;
                if (name === 'CryptImportKey') {
                    var pbData = esp.add(8).readPointer();
                    var len = esp.add(12).readU32();
                    send({ type: 'log', msg: '>>> CryptImportKey len=' + len });
                    if (len > 0 && len <= 256) {
                        var b = readmem(pbData, len);
                        if (b) send({ type: 'log', msg: '    KEY bytes=' + hx(b, len) });
                    }
                } else if (name === 'CryptDecrypt' || name === 'CryptEncrypt') {
                    var flags = esp.add(20).readU32();
                    var pb = esp.add(24).readPointer();
                    var pcb = esp.add(28).readPointer();
                    var cb = null;
                    try { cb = pcb.readU32(); } catch (e) {}
                    var d = null;
                    if (cb && cb > 0 && cb <= 2048) { d = readmem(pb, cb); }
                    send({ type: 'log', msg: '>>> ' + name + ' flags=0x' + flags.toString(16) + ' len=' + cb + ' data=' + (d ? hx(d, Math.min(cb, 64)) : '?') });
                } else if (name === 'CryptAcquireContext') {
                    var pt = esp.add(16).readU32();
                    send({ type: 'log', msg: '>>> CryptAcquireContext provType=0x' + pt.toString(16) });
                }
            }
        });
        send({ type: 'log', msg: '[ok] hooked advapi32!' + name + ' @ ' + addr });
    }
    function tryHookAll() {
        hookC('CryptAcquireContext');
        hookC('CryptImportKey');
        hookC('CryptEncrypt');
        hookC('CryptDecrypt');
        hookC('CryptHashData');
        hookC('CryptCreateHash');
    }
    try {
        tryHookAll();
        send({ type: 'log', msg: '[OK] crypto hook armed (sync)' });
    } catch (e) {
        send({ type: 'log', msg: '[retry] ' + e + ' -> polling' });
        var t = setInterval(function () {
            try { tryHookAll(); clearInterval(t); send({ type: 'log', msg: '[OK] crypto hook armed (async)' }); }
            catch (e2) { }
        }, 100);
    }
})();
