(function () {
    var mod = Process.findModuleByName('Student.exe');
    if (!mod) { send({ type: 'log', msg: '[错误] 未找到 Student.exe 模块' }); return; }
    var base = mod.base;
    var target = base.add(0x992f0);
    var callCount = 0;

    function classify(bytes) {
        // returns 'ascii' if all printable ascii, else 'other'
        for (var i = 0; i < bytes.length; i++) {
            var b = bytes[i];
            if (b < 32 || b > 126) return 'other';
        }
        return 'ascii';
    }

    function toText(bytes) {
        var t = '';
        for (var i = 0; i < bytes.length; i++) {
            var b = bytes[i];
            if (b >= 32 && b < 127) t += String.fromCharCode(b); else t += '.';
        }
        return t;
    }

    function toHex(bytes) {
        var h = '';
        for (var i = 0; i < bytes.length; i++) h += ('0' + bytes[i].toString(16)).slice(-2);
        return h;
    }

    Interceptor.attach(target, {
        onEnter: function (a) { this.out = a[0]; callCount++; this.idx = callCount; },
        onLeave: function (r) {
            var idx = this.idx;
            if (this.out.isNull()) { send({ type: 'log', msg: '[#' + idx + '] 输出指针为空，跳过' }); return; }
            var so = this.out;
            try {
                var size = so.add(16).readU32();   // 长度在 offset 16
                var cap  = so.add(20).readU32();   // 容量在 offset 20
                var ptr  = so.readPointer();       // 数据指针在 offset 0
                var inlineBuf = so.add(4);         // SSO 内联区
                var dataPtr = (ptr.isNull() || ptr.equals(inlineBuf)) ? inlineBuf : ptr;

                if (size <= 0 || size > 128) {
                    send({ type: 'log', msg: '[#' + idx + '] 长度异常 size=' + size + ' cap=' + cap + ' ptr=' + ptr });
                    return;
                }

                var raw = dataPtr.readByteArray(size);
                var a = new Uint8Array(raw);
                var kind = classify(a);
                var txt = toText(a);
                var hex = toHex(a);

                if (kind === 'ascii' && size >= 1 && size <= 64) {
                    send({ type: 'log', msg: '[#' + idx + '] ★★★ 候选密码(纯ASCII) 长度=' + size + '  值=' + txt + '  hex=' + hex });
                } else {
                    send({ type: 'log', msg: '[#' + idx + '] 明文(非ASCII/其他) 长度=' + size + '  值=' + txt + '  hex=' + hex });
                }
            } catch (e) {
                send({ type: 'log', msg: '[#' + idx + '] 读取异常: ' + e });
            }
        }
    });

    send({ type: 'log', msg: '[就绪] 已挂上解密函数 hook，target=' + target });
    send({ type: 'log', msg: '[提示] 现在请在学生端触发一次“退出/解锁”（随便输入任意密码，点确定）。' });
    send({ type: 'log', msg: '[提示] 程序解密 core.conf 里 /Password/ 时会打印 ★候选密码，那就是原密码明文。' });
})();
