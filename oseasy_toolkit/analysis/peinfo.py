#!/usr/bin/env python3
"""Minimal PE32/PE32+ parser: exports, imports, delay-imports, debug dir (PDB path)."""
import struct, sys

def u16(b,o): return struct.unpack_from('<H',b,o)[0]
def u32(b,o): return struct.unpack_from('<I',b,o)[0]

def parse(path):
    d=open(path,'rb').read()
    pe=u32(d,0x3c)
    assert d[pe:pe+4]==b'PE\0\0', 'not PE'
    nsec=u16(d,pe+6); optsz=u16(d,pe+20); opt=pe+24
    magic=u16(d,opt)
    pe64 = magic==0x20b
    ib = struct.unpack_from('<Q' if pe64 else '<I', d, opt+24 if pe64 else opt+28)[0]
    nrva_off = opt+(108 if pe64 else 92)
    nrva=u32(d,nrva_off)
    dd = nrva_off+4
    secs=[]
    so = opt+optsz
    for i in range(nsec):
        o=so+i*40
        name=d[o:o+8].rstrip(b'\0').decode('latin1')
        vsz,va,rsz,raw=u32(d,o+8),u32(d,o+12),u32(d,o+16),u32(d,o+20)
        secs.append((name,va,vsz,raw,rsz))
    def r2o(rva):
        for name,va,vsz,raw,rsz in secs:
            if va<=rva<va+max(vsz,rsz): return raw+(rva-va)
        return None
    def cstr(off):
        e=d.index(b'\0',off); return d[off:e].decode('latin1')
    def ddir(i):
        o=dd+i*8
        if o+8>len(d): return (0,0)
        return (u32(d,o),u32(d,o+4))
    out={'image_base':ib,'pe64':pe64,'sections':secs,'exports':[],'imports':{},'delay':{},'pdb':None,'dllname':None,'entry':u32(d,opt+16),'subsystem':u16(d,opt+(68 if pe64 else 68)),'dllchars':u16(d,opt+(70 if pe64 else 70))}
    # export
    erva,esz=ddir(0)
    if erva:
        o=r2o(erva)
        if o is not None:
            nfun=u32(d,o+20); nnames=u32(d,o+24)
            afun=u32(d,o+28); anam=u32(d,o+32); aord=u32(d,o+36)
            out['dllname']=cstr(r2o(u32(d,o+12)))
            fo=r2o(afun); no=r2o(anam); oo=r2o(aord)
            names={}
            for i in range(nnames):
                nm=cstr(r2o(u32(d,no+i*4)))
                names[u16(d,oo+i*2)]=nm
            obase=u32(d,o+16)
            out['ordinal_base']=obase
            for i in range(nfun):
                rva=u32(d,fo+i*4)
                out['exports'].append({'ord':i+obase,'rva':rva,'va':rva+ib,'name':names.get(i)})
    # imports
    irva,isz=ddir(1)
    if irva:
        o=r2o(irva); k=0
        while True:
            ilt=u32(d,o+k*20); ts=u32(d,o+k*20+12); fthunk=u32(d,o+k*20+16)
            if ilt==0 and ts==0 and fthunk==0: break
            dll=cstr(r2o(ts)); fns=[]
            t=r2o(ilt or fthunk)
            if t is not None:
                j=0
                while True:
                    v=u32(d,t+j*4)
                    if v==0: break
                    if v&0x80000000: fns.append('#%d'%(v&0xffff))
                    else:
                        hn=r2o(v&0x7fffffff)
                        fns.append(cstr(hn+2))
                    j+=1
            out['imports'][dll]=fns
            k+=1
    # delay imports
    drva,dsz=ddir(13)
    if drva:
        o=r2o(drva); k=0
        while True:
            if o+k*32+32>len(d): break
            attrs=u32(d,o+k*32); nm=u32(d,o+k*32+4); iat=u32(d,o+k*32+16)
            if nm==0 and iat==0: break
            dll=cstr(r2o(nm)); fns=[]
            t=r2o(iat)
            if t is not None:
                j=0
                while True:
                    v=u32(d,t+j*4)
                    if v==0: break
                    if v&0x80000000: fns.append('#%d'%(v&0xffff))
                    else: fns.append(cstr(r2o(v&0x7fffffff)+2))
                    j+=1
            out['delay'][dll]=fns; k+=1
    # debug dir
    brva,bsz=ddir(6)
    if brva:
        o=r2o(brva)
        if o is not None and bsz>=28:
            cv=u32(d,o+4)
            if cv:
                _o=r2o(cv)
                if _o is not None: out["pdb"]=cstr(_o+24)
    return out

if __name__=='__main__':
    for p in sys.argv[1:]:
        r=parse(p)
        print('='*70); print(p)
        print('image_base=0x%x pe64=%s entry=0x%x subsystem=%d dllchars=0x%x'%(r['image_base'],r['pe64'],r['entry'],r['subsystem'],r['dllchars']))
        print('dllname=%s pdb=%s'%(r['dllname'],r['pdb']))
        print('sections:', [(s[0],hex(s[1]),hex(s[2])) for s in r['sections']])
        print('EXPORTS (%d):'%len(r['exports']))
        for e in r['exports']:
            print('  ord=%d rva=0x%x va=0x%x name=%s'%(e['ord'],e['rva'],e['va'],e['name']))
        for grp in ('imports','delay'):
            print('%s (%d dlls):'%(grp.upper(),len(r[grp])))
            for dll,fns in r[grp].items():
                print('  %s (%d): %s'%(dll,len(fns),' '.join(fns)))


def run(paths):
    import json
    return [parse(p) for p in paths]
