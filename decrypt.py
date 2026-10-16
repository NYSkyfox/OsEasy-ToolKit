import hashlib, hmac, os, sys, struct, glob

try:
    from Crypto.Cipher import DES3
    def tdes_cbc_dec(key16, iv8, ct):
        c = DES3.new(key16, DES3.MODE_CBC, iv8)
        return c.decrypt(ct)
except ImportError:
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        def tdes_cbc_dec(key16, iv8, ct):
            d = Cipher(algorithms.TripleDES(key16), modes.CBC(iv8)).decryptor()
            return d.update(ct) + d.finalize()
    except ImportError:
        print("ERROR: need pycryptodome or cryptography")
        sys.exit(1)

# Find core.conf
conf_path = None
for p in ["os-easy multicast teaching system/skin/core.conf", "skin/core.conf"]:
    if os.path.exists(p):
        conf_path = p
        break
if not conf_path:
    cands = glob.glob("**/core.conf", recursive=True)
    if cands:
        conf_path = cands[0]

if not conf_path:
    print("ERROR: core.conf not found")
    sys.exit(1)

print(f"[*] Using core.conf: {conf_path}")
content = open(conf_path, 'rb').read().decode('latin1')
pwd_hex = ""
daas_hex = ""
for line in content.splitlines():
    line = line.strip()
    if line.startswith('/Password/'):
        parts = line.split('/')
        if len(parts) >= 3:
            pwd_hex = parts[2]
    elif line.startswith('/DaasShutdownPassword/'):
        parts = line.split('/')
        if len(parts) >= 3:
            daas_hex = parts[2]

print(f"[*] /Password/ = {pwd_hex[:20]}... ({len(pwd_hex)//2} bytes)")
print(f"[*] /DaasShutdownPassword/ = {daas_hex[:20]}... ({len(daas_hex)//2} bytes)")

def printable(b):
    if not b: return 0
    return sum(1 for c in b if 32 <= c < 127 or c in (9,10,13)) / len(b)

def unpad(x):
    if x and 1 <= x[-1] <= 8 and x[-x[-1]:] == bytes([x[-1]])*x[-1]:
        return x[:-x[-1]]
    return x

base_hex_str = "1e7b44beea882d13636bc0290083b24a"
base_bin = bytes.fromhex(base_hex_str)

# Load .data section dump for extra key candidates
extra_keys = {}
for data_bin in ["data_dump.bin", "os-easy multicast teaching system/data_dump.bin"]:
    if os.path.exists(data_bin):
        dd = open(data_bin, 'rb').read()
        print(f"[*] Loaded {data_bin} ({len(dd)} bytes)")
        for off in range(0, min(len(dd)-16, 4096), 4):
            cand = dd[off:off+16]
            if any(cand):
                extra_keys[f"data+{off:#05x}"] = cand
        break

# Also load rdata dump - the key string might be near it
for rdata_bin in ["rdata_dump.bin", "os-easy multicast teaching system/rdata_dump.bin"]:
    if os.path.exists(rdata_bin):
        rd = open(rdata_bin, 'rb').read()
        print(f"[*] Loaded {rdata_bin} ({len(rd)} bytes)")
        # Search for the 32-char hex string in rdata
        idx = rd.find(base_hex_str.encode())
        if idx >= 0:
            print(f"[+] Found key string in rdata at offset {idx:#x}")
            # The actual binary key might be stored right before/after
            for delta in range(-32, 33, 4):
                pos = idx + delta
                if 0 <= pos + 16 <= len(rd):
                    cand = rd[pos:pos+16]
                    if any(cand) and cand != base_bin:
                        extra_keys[f"rdata+{pos:#05x}"] = cand
        break

keys = {
    "hex16_bin": base_bin,
    "ascii_first16": base_hex_str.encode()[:16],
    "ascii_last16": base_hex_str.encode()[16:],
    "md5_bin": hashlib.md5(base_bin).digest()[:16],
    "md5_asc": hashlib.md5(base_hex_str.encode()).digest()[:16],
    "sha1_bin_16": hashlib.sha1(base_bin).digest()[:16],
    "sha1_asc_16": hashlib.sha1(base_hex_str.encode()).digest()[:16],
}
keys.update(extra_keys)
print(f"[*] Total keys to try: {len(keys)}")

structures = [
    ("[MAC16][IV8][CT24]", 0, 16, 16, 8, 24, 24),
    ("[IV8][MAC16][CT24]", 0, 8, 0, 8, 24, 24),
    ("[IV8][CT40]", 0, 0, 0, 8, 8, 40),
    ("[CT48]iv0", 0, 0, None, 0, 0, 48),
    ("[MAC16][CT32]iv0", 0, 16, None, 0, 16, 32),
    ("[MAC20][CT28]iv0", 0, 20, None, 0, 20, 28),
    ("[CT40][MAC8]", 0, 0, 0, 0, 0, 40),
]

results = []
for hex_val, label in [(pwd_hex, "Password"), (daas_hex, "DaasShutdownPassword")]:
    if not hex_val:
        continue
    try:
        blob = bytes.fromhex(hex_val)
    except:
        print(f"[!] {label}: invalid hex")
        continue
    n = len(blob)
    if n != 48:
        print(f"[!] {label}: unexpected length {n}")
        continue
    
    print(f"\n{'='*60}")
    print(f"[==] Decoding {label} ({n} bytes)")
    
    for sn, mo, ml, io, il, co, cl in structures:
        if cl % 8 != 0 or co + cl > n:
            continue
        iv = blob[io:io+il] if il else bytes(8)
        ct = blob[co:co+cl]
        mac = blob[mo:mo+ml] if ml else b""
        
        for kn, key in keys.items():
            if len(key) != 16:
                continue
            try:
                pt = tdes_cbc_dec(key, iv, ct)
            except:
                continue
            ptu = unpad(pt)
            r = printable(ptu)
            entry = {"label": label, "key": kn, "struct": sn, "ratio": r, "pt": ptu.hex()}
            
            if len(mac) >= 16:
                for mn, mv in [("IV+CT", iv+ct), ("CT", ct), ("IV+CT+MAC", iv+ct+mac), ("CT+IV", ct+iv)]:
                    h = hmac.new(key, mv, hashlib.sha1).digest()
                    if h[:len(mac)] == mac:
                        entry["hmac"] = f"OK over {mn}"
                        entry["verified"] = True
            
            results.append(entry)
            if r > 0.6 or entry.get('verified'):
                try:
                    decoded = ptu.decode('ascii')
                except:
                    decoded = repr(ptu)
                print(f"  *** POSSIBLE: key={kn:20s} {sn:25s} r={r:.2f} pt={decoded}")

with open('decrypt_result.txt', 'w') as f:
    f.write(f"Total combos tried: {len(results)}\n")
    f.write(f"Keys tried: {len(keys)}\n\n")
    results.sort(key=lambda x: x['ratio'], reverse=True)
    f.write("Top 50 by printability:\n")
    for r in results[:50]:
        line = f"  {r['label']:25s} key={r['key']:25s} {r['struct']:25s} ratio={r['ratio']:.2f}"
        if r.get('hmac'):
            line += f" HMAC={r['hmac']}"
        line += f" pt={r['pt']}"
        f.write(line + "\n")
    
    verified = [r for r in results if r.get('verified')]
    if verified:
        f.write("\n*** VERIFIED (HMAC OK): ***\n")
        for r in verified:
            f.write(f"  {r['label']} key={r['key']} struct={r['struct']} pt={r['pt']}\n")

print(f"\n[*] Total {len(results)} combos. Results in decrypt_result.txt")
verified = [r for r in results if r.get('verified')]
if verified:
    print(f"\n*** {len(verified)} HMAC-VERIFIED results! ***")
    for r in verified:
        print(f"  {r['label']}: key={r['key']} struct={r['struct']} pt={r['pt']}")
else:
    print("\n[*] No HMAC-verified result. Check top 50 in decrypt_result.txt")
