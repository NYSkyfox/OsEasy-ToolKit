(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'error', msg: 'module not found' }); return; }
    var base = mod.base;
    send({ type: 'status', msg: 'base=' + base + ' size=' + mod.size });
    var target = base.add(0x992f0);
    var callCount = 0;
    Interceptor.attach(target, {
        onEnter: function (a) { this.out = a[0]; callCount++; },
        onLeave: function (r) {
            if (this.out.isNull()) return;
            try {
                var so = this.out;
                var size = so.add(4).readU32();
                if (size > 0 && size < 256) {
                    var buf = so.readPointer();
                    var sso = so.add(12);
                    var rd = function (label, p) {
                        try {
                            var raw = p.readByteArray(size);
                            var a = new Uint8Array(raw);
                            var hex = '';
                            var txt = '';
                            for (var i = 0; i < a.length; i++) {
                                var b = a[i];
                                hex += ('0' + b.toString(16)).slice(-2);
                                if (b >= 32 && b < 127) txt += String.fromCharCode(b); else txt += '.';
                            }
                            send({ type: 'password', label: label, text: txt, hex: hex, len: size });
                        } catch (e) {}
                    };
                    rd('sso', sso);
                    if (!buf.isNull() && !buf.equals(sso)) rd('heap', buf);
                }
            } catch (e) { send({ type: 'error', msg: 'onLeave ' + e }); }
        }
    });
    send({ type: 'status', msg: 'hook armed target=' + target });
    setTimeout(function () { send({ type: 'done', count: callCount }); }, 40000);
})();
