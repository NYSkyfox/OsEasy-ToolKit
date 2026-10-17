(function () {
    function hx(buf, n) {
        var s = '';
        try { for (var i = 0; i < n; i++) s += ('0' + buf[i].toString(16)).slice(-2); }
        catch (e) { s += '<err@' + i + '>'; }
        return s;
    }
    function readmem(p, n) {
        var a = [];
        try { for (var i = 0; i < n; i++) a.push(p.add(i).readU8()); return a; }
        catch (e) { return null; }
    }
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] no module' }); return; }
    var base = mod.base;

    Interceptor.attach(base.add(0x992f0), {
        onEnter: function (a) { this.out = a[0]; },
        onLeave: function () {
            try {
                var so = this.out;
                var len = so.add(16).readU32();
                if (len < 0 || len > 1024) return;
                var ptr = so.readU32();
                if (!ptr || ptr < 0x10000 || ptr > 0xffff0000) return;
                var b = readmem(new NativePointer(ptr), len);
                if (b) send({ type: 'log', msg: '[992f0] PT len=' + len + ' hex=' + hx(b, len) });
            } catch (e) {}
        }
    });

    var decCalls = 0;
    Interceptor.attach(base.add(0xd0290), {
        onEnter: function (a) {
            this.thisp = this.context.ecx;
            var esp = this.context.esp;
            var args = '';
            for (var k = 4; k <= 0x1c; k += 4) {
                var v = null;
                try { v = esp.add(k).readU32(); } catch (e) { v = -1; }
                args += (k === 4 ? '' : ' ') + (v < 0 ? '<x>' : '0x' + v.toString(16));
                if (v > 0x10000 && v < 0xffff0000) {
                    var dd = readmem(new NativePointer(v), 16);
                    if (dd) args += '([' + hx(dd, 16) + '])';
                }
            }
            send({ type: 'log', msg: '[dec-ENTER] this=' + this.thisp + ' args: ' + args });
        },
        onLeave: function () {
            decCalls++;
            var obj = this.thisp;
            if (!obj || obj.isNull()) return;
            var raw = readmem(obj, 256);
            if (!raw) { send({ type: 'log', msg: '[dec#' + decCalls + '] obj unreadable' }); return; }
            send({ type: 'log', msg: '===== DECRYPTOR#' + decCalls + ' obj@' + obj + ' =====' });
            for (var r = 0; r < 256; r += 32) {
                var off = r.toString(16);
                if (off.length < 2) off = '0' + off;
                send({ type: 'log', msg: '  +' + off + '  ' + hx(raw.slice(r), 32) });
            }
            for (var i = 0; i < 16; i++) {
                var v = null;
                try { v = obj.add(i * 4).readU32(); } catch (e) { continue; }
                if (v > 0x10000 && v < 0xffff0000) {
                    var d = readmem(new NativePointer(v), 32);
                    if (d) send({ type: 'log', msg: '  PTR[+' + (i * 4).toString(16) + ']@0x' + v.toString(16) + '->' + hx(d, 32) });
                }
            }
        }
    });
    send({ type: 'log', msg: '[OK] 0x992f0 + 0x4d0290(destructor obj dump) armed' });
})();
