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
    function validPtr(v) { return v > 0x10000 && v < 0xffff0000; }
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] no module' }); return; }
    var base = mod.base;

    // plaintext reference (generic decryptor output)
    Interceptor.attach(base.add(0x992f0), {
        onEnter: function (a) { this.out = a[0]; },
        onLeave: function () {
            try {
                var so = this.out;
                var len = so.add(16).readU32();
                if (len < 0 || len > 1024) return;
                var ptr = so.readU32();
                if (!validPtr(ptr)) return;
                var b = readmem(new NativePointer(ptr), len);
                if (b) send({ type: 'log', msg: '[992f0] PT len=' + len + ' hex=' + hx(b, len) });
            } catch (e) {}
        }
    });

    var decCalls = 0;
    Interceptor.attach(base.add(0xd0290), {
        onEnter: function (a) {
            this.thisp = this.context.ecx;
        },
        onLeave: function () {
            decCalls++;
            var obj = this.thisp;
            if (!obj || obj.isNull()) return;
            // dump +0x40 .. +0x60 (24 bytes) of the decryptor object
            var slot = readmem(obj.add(0x40), 0x28);
            if (slot) send({ type: 'log', msg: '===== DEC#' + decCalls + ' obj@' + obj + ' slot+40..68: ' + hx(slot, 0x28) + ' =====' });
            // deref sub-object slots: +0x44 (0x4c cipher?), +0x48 (key), +0x4c (cipher)
            var offs = [0x44, 0x48, 0x4c, 0x50];
            for (var s = 0; s < offs.length; s++) {
                var off = offs[s];
                var v = 0;
                try { v = obj.add(off).readU32(); } catch (e) { continue; }
                if (!validPtr(v)) { send({ type: 'log', msg: '  [' + off.toString(16) + '] = ' + v.toString(16) + ' (not ptr)' }); continue; }
                var d = readmem(new NativePointer(v), 96);
                if (d) send({ type: 'log', msg: '  SUB[+' + off.toString(16) + ']@0x' + v.toString(16) + ' -> ' + hx(d, 96) });
            }
        }
    });
    send({ type: 'log', msg: '[OK] v5 armed: 0x992f0 PT + 0x4d0290 sub-object dump' });
})();
