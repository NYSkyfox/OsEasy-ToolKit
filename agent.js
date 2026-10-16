(function () {
    var startTime = Date.now();
    var phase = function () { return (Date.now() - startTime > 15000) ? 'INTERACTION' : 'startup'; };

    // read a wide string (UTF-16LE) at ptr, up to max chars, stop at null
    function readWStr(p, max) {
        try {
            var s = '';
            for (var i = 0; i < max; i++) {
                var u = p.add(i * 2).readU16();
                if (u === 0) break;
                if (u >= 32 && u < 0x7f) s += String.fromCharCode(u);
                else s += ('?');
            }
            return s;
        } catch (e) { return null; }
    }
    // read an ASCII string
    function readA(p, max) {
        try {
            var s = '';
            for (var i = 0; i < max; i++) {
                var b = p.add(i).readU8();
                if (b === 0) break;
                if (b >= 32 && b < 0x7f) s += String.fromCharCode(b); else break;
            }
            return s;
        } catch (e) { return null; }
    }

    function hookWide(name, module, fmt) {
        var fn = null;
        try { fn = new NativeFunction(new NativePointer(ptr('module'))); } catch (e) {}
        var addr = null;
        try { addr = Module.findExportByName(module, name); } catch (e) {}
        if (!addr) { send({ type: 'log', msg: '[hook] ' + module + '!' + name + ' NOT FOUND' }); return; }
        try {
            Interceptor.attach(addr, {
                onEnter: function (a) {
                    var ph = phase();
                    // wide compare funcs: (const wchar_t*, const wchar_t*)
                    var s1 = readWStr(a[0], 32);
                    var s2 = readWStr(a[1], 32);
                    // only log interaction-phase compares, or short interesting ones
                    if (ph === 'INTERACTION') {
                        send({ type: 'log', msg: '>>> ' + name + ' INTERACTION a1="' + s1 + '" a2="' + s2 + '"' });
                    }
                }
            });
            send({ type: 'log', msg: '[hook] ' + module + '!' + name + ' ok @ ' + addr });
        } catch (e) {
            send({ type: 'log', msg: '[hook] ' + module + '!' + name + ' attach err ' + e });
        }
    }

    // wide-string compare functions across modules
    hookWide('lstrcmpW', 'user32');
    hookWide('lstrcmpiW', 'user32');
    hookWide('CompareStringW', 'kernel32');
    hookWide('CompareStringExW', 'kernel32');
    hookWide('_wcsicmp', 'msvcrt');
    hookWide('wcsicmp', 'msvcrt');
    hookWide('wcscasecmp', 'msvcrt');
    hookWide('_wcsicoll', 'msvcrt');
    hookWide('_mbsicmp', 'msvcrt');
    hookWide('CompareStringOrdinal', 'kernel32');

    // Also keep the 0x992f0 hook as a phase reference marker
    try {
        var mod = Process.findModuleByName('Student.exe');
        if (mod) {
            Interceptor.attach(mod.base.add(0x992f0), {
                onEnter: function (a) {
                    send({ type: 'log', msg: '[992f0] ' + phase() });
                }
            });
            send({ type: 'log', msg: '[hook] 0x992f0 phase marker ok' });
        }
    } catch (e) { send({ type: 'log', msg: '[hook] 0x992f0 err ' + e }); }

    send({ type: 'log', msg: '[OK] compare-function hooks armed' });
})();
