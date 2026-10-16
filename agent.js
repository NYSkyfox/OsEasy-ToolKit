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
    // read a printable string at ptr up to max bytes
    function readStrAt(p, max) {
        try {
            var s = '';
            for (var i = 0; i < max; i++) {
                var b = p.add(i).readU8();
                if (b === 0) break;
                if (b >= 32 && b < 127) s += String.fromCharCode(b); else break;
            }
            return s;
        } catch (e) { return null; }
    }

    Interceptor.attach(target, {
        onEnter: function (a) { this.outPtr = a[0]; },
        onLeave: function (rv) {
            callCount++;
            var idx = callCount;
            var elapsed = Date.now() - startTime;
            var phase = (elapsed > 15000) ? 'INTERACTION' : 'startup';
            var outObj = this.outPtr;

            // 1) raw dump of output object (48 bytes)
            var raw = [];
            var rawOk = true;
            try { for (var i = 0; i < 48; i++) raw.push(outObj.add(i).readU8()); }
            catch (e) { rawOk = false; }
            if (rawOk) {
                send({ type: 'log', msg: '[#' + idx + '] ' + phase + ' OUTOBJ@' + outObj + ' raw48=' + hexdump(raw, 48) });
                send({ type: 'log', msg: '[#' + idx + '] ' + phase + ' raw48ascii=' + ascii(raw, 48) });
            }

            // 2) scan first 12 dwords for heap pointers -> read string
            for (var d = 0; d < 12; d++) {
                var val = null;
                try { val = outObj.add(d * 4).readU32(); } catch (e) { continue; }
                if (val > 0x10000 && val < 0xffff0000) {
                    var str = readStrAt(new NativePointer(val), 48);
                    if (str && str.length >= 2) {
                        send({ type: 'log', msg: '[#' + idx + '] ' + phase + ' DWORD[' + d + ']@0x' + val.toString(16) + ' STR="' + str + '"' });
                    }
                }
            }
        }
    });
    send({ type: 'log', msg: '[OK] hook armed target=' + target });
})();
