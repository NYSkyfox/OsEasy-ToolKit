(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[ERR] module not found' }); return; }
    var base = mod.base;
    var target = base.add(0x992f0);
    var callCount = 0;

    function tryReadStr(p, max) {
        try {
            var s = '';
            for (var i = 0; i < max; i++) {
                var b = p.add(i).readU8();
                if (b === 0) break;
                if (b >= 32 && b < 127) s += String.fromCharCode(b); else s += '.';
            }
            return s.length ? s : null;
        } catch (e) { return null; }
    }

    Interceptor.attach(target, {
        onEnter: function (a) {
            callCount++;
            var idx = callCount;
            this.out = a[0];
            var esp = this.context.esp;
            send({ type: 'log', msg: '===== CALL #' + idx + ' esp=' + esp + ' ecx=' + this.context.ecx + ' =====' });
            for (var off = 4; off <= 0x1c; off += 4) {
                var val = null;
                try { val = esp.add(off).readU32(); } catch (e) {}
                var hexOff = off.toString(16);
                if (val === null) {
                    send({ type: 'log', msg: '  [esp+' + hexOff + '] = <unreadable>' });
                    continue;
                }
                var vs = '0x' + val.toString(16);
                var extra = '';
                if (val > 0x10000 && val < 0xffff0000) {
                    var str = tryReadStr(new NativePointer(val), 32);
                    if (str) { extra = '  STR="' + str + '"'; }
                }
                send({ type: 'log', msg: '  [esp+' + hexOff + '] = ' + vs + extra });
            }
        }
    });
    send({ type: 'log', msg: '[OK] dumping stack args, target=' + target });
})();
