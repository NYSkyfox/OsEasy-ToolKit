(function () {
    function hx(buf, n) {
        var s = '';
        try { for (var i = 0; i < n; i++) s += ('0' + buf[i].toString(16)).slice(-2); }
        catch (e) { s += '<e>'; }
        return s;
    }
    function readmem(p, n) {
        var a = [];
        try { for (var i = 0; i < n; i++) a.push(p.add(i).readU8()); return a; }
        catch (e) { return null; }
    }
    function vp(v) { return v > 0x10000 && v < 0xffff0000; }
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] no module' }); return; }
    var base = mod.base;

    // PT output hook
    Interceptor.attach(base.add(0x992f0), {
        onEnter: function (a) { this.out = a[0]; },
        onLeave: function () {
            try {
                var so = this.out;
                var len = so.add(16).readU32();
                if (len < 0 || len > 1024) return;
                var ptr = so.readU32();
                if (!vp(ptr)) return;
                var b = readmem(new NativePointer(ptr), len);
                if (b) send({ type: 'log', msg: '[992f0] PT len=' + len + ' hex=' + hx(b, len) });
            } catch (e) {}
        }
    });

    // Constructor hook: dump passphrase (arg1) + all stack args
    var ct = 0;
    Interceptor.attach(base.add(0xd0290), {
        onEnter: function (a) {
            ct++;
            var esp = this.context.esp;
            var args = '';
            for (var k = 4; k <= 0x1c; k += 4) {
                var v = 0;
                try { v = esp.add(k).readU32(); } catch (e) { v = -1; }
                args += ' 0x' + (v < 0 ? 'x' : v.toString(16));
                if (vp(v)) {
                    var d = readmem(new NativePointer(v), 40);
                    if (d) args += '([' + hx(d, 40) + '])';
                }
            }
            send({ type: 'log', msg: '[CCTOR#' + ct + '] ' + args });
        }
    });
    send({ type: 'log', msg: '[OK] v7 armed: ctor args + PT output' });
})();
