(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] module not found' }); return; }
    var base = mod.base;
    var target = base.add(0x992f0);
    var callCount = 0;
    var startTime = Date.now();

    function hexdump(buf, max) {
        var s = '';
        for (var i = 0; i < max; i++) s += ('0' + buf[i].toString(16)).slice(-2);
        return s;
    }
    function ascii(buf, max) {
        var s = '';
        for (var i = 0; i < max; i++) {
            var b = buf[i];
            s += (b >= 32 && b < 127) ? String.fromCharCode(b) : '.';
        }
        return s;
    }

    function readOutStr(so) {
        // MSVC x86 std::string confirmed layout: data ptr @ +0, length @ +16 (SSO inline @ +4)
        try {
            var len = so.add(16).readU32();
            if (len < 0 || len > 4096) return null;
            var ptr = so.readU32();
            if (!ptr || ptr < 0x10000 || ptr > 0xffff0000) return null;
            var p = new NativePointer(ptr);
            var bytes = [];
            for (var i = 0; i < len; i++) bytes.push(p.add(i).readU8());
            return { len: len, bytes: bytes };
        } catch (e) { return null; }
    }

    Interceptor.attach(target, {
        onEnter: function (a) {
            this.outPtr = a[0];
        },
        onLeave: function (rv) {
            callCount++;
            var idx = callCount;
            var elapsed = Date.now() - startTime;
            var phase = (elapsed > 15000) ? 'INTERACTION' : 'startup';
            var res = readOutStr(this.outPtr);
            if (res) {
                var b = res.bytes;
                var n = Math.min(res.len, 64);
                send({ type: 'log', msg: '[#' + idx + '] ' + phase + ' len=' + res.len + ' hex=' + hexdump(b, n) });
                send({ type: 'log', msg: '[#' + idx + '] ' + phase + ' str="' + ascii(b, n) + '"' });
            } else {
                send({ type: 'log', msg: '[#' + idx + '] ' + phase + ' <could not read output string>' });
            }
        }
    });
    send({ type: 'log', msg: '[OK] hook armed target=' + target });
})();
