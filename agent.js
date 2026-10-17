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

    var ec = 0, lc = 0;
    Interceptor.attach(base.add(0x452e0), {
        onEnter: function (a) {
            this.thisp = this.context.ecx;
            if (ec >= 8) return;
            ec++;
            var esp = this.context.esp;
            var line = '[KEY-ENTER#' + ec + '] this=' + this.thisp + ' args:';
            for (var k = 4; k <= 0x24; k += 4) {
                var v = 0;
                try { v = esp.add(k).readU32(); } catch (e) { v = -1; }
                line += ' 0x' + (v < 0 ? 'x' : v.toString(16));
                if (vp(v)) {
                    var d = readmem(new NativePointer(v), 32);
                    if (d) line += '([' + hx(d, 32) + '])';
                }
            }
            send({ type: 'log', msg: line });
        },
        onLeave: function () {
            if (lc >= 8) return;
            lc++;
            var obj = this.thisp;
            if (!obj || obj.isNull()) return;
            var raw = readmem(obj, 0x60);
            if (!raw) { send({ type: 'log', msg: '[KEY-LEAVE#' + lc + '] obj unreadable' }); return; }
            send({ type: 'log', msg: '===== KEY-LEAVE#' + lc + ' obj@' + obj + ' =====' });
            for (var r = 0; r < 0x60; r += 32) {
                var off = r.toString(16); if (off.length < 2) off = '0' + off;
                send({ type: 'log', msg: '  +' + off + '  ' + hx(raw.slice(r), 32) });
            }
            for (var i = 0; i < 0x60 / 4; i++) {
                var v = 0;
                try { v = obj.add(i * 4).readU32(); } catch (e) { continue; }
                if (vp(v)) {
                    var d = readmem(new NativePointer(v), 32);
                    if (d) send({ type: 'log', msg: '  PTR[+' + (i * 4).toString(16) + ']@0x' + v.toString(16) + '->' + hx(d, 32) });
                }
            }
        }
    });
    send({ type: 'log', msg: '[OK] v6 armed: 0x452e0(DES-EDE2 cipher ctor/key) + 0x992f0 PT' });
})();
