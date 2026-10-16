(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] module not found' }); return; }
    var base = mod.base;
    var target = base.add(0x992f0);
    var callCount = 0;

    function hex(p, n) {
        var s = '';
        try {
            for (var i = 0; i < n; i++) s += ('0' + p.add(i).readU8().toString(16)).slice(-2);
        } catch (e) { s += '<err@' + i + '>'; }
        return s;
    }

    Interceptor.attach(target, {
        onEnter: function (a) {
            callCount++;
            var idx = callCount;
            this.out = a[0];
            var ecx = this.context.ecx;
            send({ type: 'log', msg: '===== CALL#' + idx + ' this(ecx)=' + ecx + ' out=' + a[0] + ' =====' });
            send({ type: 'log', msg: '  THIS128=' + hex(ecx, 128) });
            for (var i = 0; i < 128; i += 4) {
                var v = null;
                try { v = ecx.add(i).readU32(); } catch (e) { continue; }
                if (v > 0x10000 && v < 0xffff0000) {
                    send({ type: 'log', msg: '  THIS[0x' + i.toString(16) + ']@0x' + v.toString(16) + '->' + hex(new NativePointer(v), 48) });
                }
            }
        },
        onLeave: function (rv) {
            try {
                var so = this.out;
                var len = so.add(16).readU32();
                if (len < 0 || len > 1024) return;
                var ptr = so.readU32();
                if (!ptr || ptr < 0x10000 || ptr > 0xffff0000) return;
                send({ type: 'log', msg: '  OUT len=' + len + ' hex=' + hex(new NativePointer(ptr), len) });
            } catch (e) { send({ type: 'log', msg: '  OUT read err ' + e }); }
        }
    });
    send({ type: 'log', msg: '[OK] key-hunt agent armed target=' + target });
})();
