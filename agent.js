(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] Student.exe module not found' }); return; }
    var base = mod.base;
    var target = base.add(0x992f0);
    var callCount = 0;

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
        for (var i = 0; i < a.length; i++) {
            var b = a[i];
            if (b < 32 || b > 126) return false;
        }
        return true;
    }

    Interceptor.attach(target, {
        onEnter: function (a) { this.out = a[0]; callCount++; this.idx = callCount; },
        onLeave: function (r) {
            var idx = this.idx;
            if (this.out.isNull()) { send({ type: 'log', msg: '[#' + idx + '] out=NULL' }); return; }
            var so = this.out;
            try {
                var size = so.add(16).readU32();
                var ptr  = so.readPointer();
                var inlineBuf = so.add(4);
                var dataPtr = (ptr.isNull() || ptr.equals(inlineBuf)) ? inlineBuf : ptr;
                if (size <= 0 || size > 128) {
                    send({ type: 'log', msg: '[#' + idx + '] size=' + size + ' ptr=' + ptr });
                    return;
                }
                var raw = dataPtr.readByteArray(size);
                var a = new Uint8Array(raw);
                var hex = toHex(a);
                var txt = toAscii(a);
                var isAscii = allAscii(a);
                var tag = (isAscii && size >= 1 && size <= 64) ? '*** PASSWORD CANDIDATE ***' : 'plaintext';
                send({ type: 'log', msg: '[#' + idx + '] ' + tag + ' len=' + size + '  [' + txt + ']  hex=' + hex });
            } catch (e) {
                send({ type: 'log', msg: '[#' + idx + '] read error: ' + e });
            }
        }
    });

    send({ type: 'log', msg: '[OK] hook armed, target=' + target });
    send({ type: 'log', msg: '[HINT] Trigger exit/lock on Student.exe (enter any password and click OK).' });
    send({ type: 'log', msg: '[HINT] Look for *** PASSWORD CANDIDATE *** in output -- that is the original password.' });
})();
