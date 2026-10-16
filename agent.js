(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] module not found' }); return; }
    var base = mod.base;
    var target = base.add(0x992f0);
    var callCount = 0;

    function toHex(p, n) {
        try {
            var raw = p.readByteArray(n);
            var a = new Uint8Array(raw);
            var h = '';
            for (var i = 0; i < a.length; i++) h += ('0' + a[i].toString(16)).slice(-2);
            return h;
        } catch (e) { return 'ERR:' + e; }
    }
    function toAscii(p, n) {
        try {
            var raw = p.readByteArray(n);
            var a = new Uint8Array(raw);
            var t = '';
            for (var i = 0; i < a.length; i++) t += (a[i] >= 32 && a[i] < 127) ? String.fromCharCode(a[i]) : '.';
            return t;
        } catch (e) { return 'ERR'; }
    }

    Interceptor.attach(target, {
        onEnter: function (a) {
            callCount++;
            var idx = callCount;
            this.out = a[0];
            this.ecx = this.context.ecx;
            // Dump this object (ecx) - first 84 bytes
            var thisPtr = this.context.ecx;
            send({ type: 'log', msg: '[#' + idx + '] this(ecx)=' + thisPtr });
            send({ type: 'log', msg: '  this_hex=' + toHex(thisPtr, 84) });
            send({ type: 'log', msg: '  this_ascii=' + toAscii(thisPtr, 84) });
            // Dump output std::string pointer (arg1)
            send({ type: 'log', msg: '  arg1(out_str)=' + a[0] });
            send({ type: 'log', msg: '  arg1_hex=' + toHex(a[0], 32) });
        },
        onLeave: function (r) {
            var idx = callCount;
            if (this.out.isNull()) return;
            try {
                var size = this.out.add(16).readU32();
                if (size <= 0 || size > 128) return;
                var ptr = this.out.readPointer();
                var inlineBuf = this.out.add(4);
                var dataPtr = (ptr.isNull() || ptr.equals(inlineBuf)) ? inlineBuf : ptr;
                send({ type: 'log', msg: '[#' + idx + '] out: len=' + size + ' data=' + toAscii(dataPtr, size) + ' hex=' + toHex(dataPtr, size) });
            } catch (e) { send({ type: 'log', msg: '[#' + idx + '] out read err: ' + e }); }
        }
    });
    send({ type: 'log', msg: '[OK] dumping this objects, target=' + target });
})();
