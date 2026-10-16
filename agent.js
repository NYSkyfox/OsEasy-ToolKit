(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] Student.exe module not found' }); return; }
    var base = mod.base;
    var target = base.add(0x992f0);
    var callCount = 0;
    var t0 = Date.now();
    var STARTUP_MS = 6000;   // calls within 6s of start = startup noise

    function toHex(a) {
        var h = '';
        for (var i = 0; i < a.length; i++) h += ('0' + a[i].toString(16)).slice(-2);
        return h;
    }
    function toAscii(a) {
        var t = '';
        for (var i = 0; i < a.length; i++) {
            var b = a[i];
            t += (b >= 32 && b < 127) ? String.fromCharCode(b) : '.';
        }
        return t;
    }
    function allAscii(a) {
        for (var i = 0; i < a.length; i++) { var b = a[i]; if (b < 32 || b > 126) return false; }
        return true;
    }

    send({ type: 'log', msg: '[OK] hook armed on core.conf decryptor, target=' + target });
    send({ type: 'log', msg: '[READY] Now on the Student screen, trigger EXIT / UNLOCK (type ANY password, press OK).' });
    send({ type: 'log', msg: '[READY] After you click it, a NEW line tagged [INTERACT] will appear. Watch for [INTERACT] *** PASSWORD ***.' });

    Interceptor.attach(target, {
        onEnter: function (a) { this.out = a[0]; callCount++; this.idx = callCount; this.isStartup = (Date.now() - t0) < STARTUP_MS; },
        onLeave: function (r) {
            var idx = this.idx;
            if (this.out.isNull()) return;
            var so = this.out;
            try {
                var size = so.add(16).readU32();
                var ptr  = so.readPointer();
                var inlineBuf = so.add(4);
                var dataPtr = (ptr.isNull() || ptr.equals(inlineBuf)) ? inlineBuf : ptr;
                if (size <= 0 || size > 128) { send({ type: 'log', msg: '[#' + idx + '] size=' + size }); return; }
                var a = new Uint8Array(dataPtr.readByteArray(size));
                var hex = toHex(a);
                var txt = toAscii(a);
                var isAscii = allAscii(a);
                var tag = this.isStartup ? '[STARTUP]' : '[INTERACT]';
                var kind = (isAscii && size >= 1 && size <= 64) ? '*** PASSWORD ***' : 'plaintext';
                send({ type: 'log', msg: tag + ' [#' + idx + '] ' + kind + ' len=' + size + '  [' + txt + ']  hex=' + hex });
            } catch (e) { send({ type: 'log', msg: '[#' + idx + '] read error: ' + e }); }
        }
    });
})();
