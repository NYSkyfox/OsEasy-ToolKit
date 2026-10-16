(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'error', msg: 'module not found' }); return; }
    var base = mod.base;
    send({ type: 'status', msg: 'base=' + base + ' size=' + mod.size });
    var target = base.add(0x992f0);
    var callCount = 0;

    function dump(label, p, n) {
        try {
            var raw = p.readByteArray(n);
            var a = new Uint8Array(raw);
            var hex = '';
            var txt = '';
            for (var i = 0; i < a.length; i++) {
                var b = a[i];
                hex += ('0' + b.toString(16)).slice(-2);
                if (b >= 32 && b < 127) txt += String.fromCharCode(b); else txt += '.';
            }
            send({ type: 'data', label: label, hex: hex, text: txt });
        } catch (e) { send({ type: 'data_err', label: label, msg: '' + e }); }
    }

    Interceptor.attach(target, {
        onEnter: function (a) {
            this.out = a[0];
            callCount++;
            var idx = callCount;
            this.idx = idx;
            send({ type: 'enter', idx: idx, out: '' + a[0] });
            dump('in_head_' + idx, a[0], 16);
        },
        onLeave: function (r) {
            var idx = this.idx;
            if (this.out.isNull()) { send({ type: 'diag', idx: idx, msg: 'out=NULL' }); return; }
            try {
                var so = this.out;
                var ptr = so.readPointer();
                var size = so.add(4).readU32();
                var cap = so.add(8).readU32();
                var sso = so.add(12);
                send({ type: 'diag', idx: idx, out: '' + so, ptr: '' + ptr, size: size, cap: cap });
                dump('sso12_' + idx, sso, 16);
                if (ptr.isNull() || ptr.equals(sso)) {
                    // SSO: data at offset 12
                    if (size > 0 && size < 256) dump('sso_data_' + idx, sso, size);
                } else {
                    var n = (size > 0 && size < 256) ? size : 16;
                    dump('heap_' + idx, ptr, n);
                }
            } catch (e) { send({ type: 'error', idx: idx, msg: 'onLeave ' + e }); }
        }
    });
    send({ type: 'status', msg: 'hook armed target=' + target });
    setTimeout(function () { send({ type: 'done', count: callCount }); }, 40000);
})();
