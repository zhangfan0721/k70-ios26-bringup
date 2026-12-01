
import sys, struct, hashlib, json, subprocess

boot, report = sys.argv[1], sys.argv[2]
r = json.load(open(report))
d = open(boot, 'rb').read()
assert d[:8] == b'ANDROID!'
ksize = int.from_bytes(d[8:12], 'little')
rsize = int.from_bytes(d[16:20], 'little')
page  = int.from_bytes(d[36:40], 'little')
roff = page + ((ksize + page - 1)//page)*page
fat = d[roff:roff+rsize]
assert hashlib.sha256(fat).hexdigest() == r['payload_sha256'], 'FAT image hash mismatch'
print('FAT image SHA OK')

open('/tmp/v27-fat.img','wb').write(fat)
o = subprocess.run(['mcopy','-i','/tmp/v27-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v27-kernel.macho'],
                   capture_output=True, text=True)
assert o.returncode == 0, 'mcopy failed: ' + (o.stderr or o.stdout)
kd = open('/tmp/v27-kernel.macho','rb').read()
kh = hashlib.sha256(kd).hexdigest()
assert kh == r['payload_kernel_sha256'], 'kernel hash mismatch vs report'
print('kernel hash matches report:', kh[:16])

VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)

# entry word must still be the pristine 0x140006f5
ncmds, = struct.unpack_from('<I', kd, 16)
off = 32
entry_va = None
for _ in range(ncmds):
    cmd, size = struct.unpack_from('<II', kd, off)
    if cmd == 5:
        entry_va = struct.unpack_from('<Q', kd, off + 272)[0]
    off += size
def segs(data):
    n, = struct.unpack_from('<I', data, 16)
    o2 = 32; out = []
    for _ in range(n):
        c, s = struct.unpack_from('<II', data, o2)
        if c == 0x19:
            va, vs = struct.unpack_from('<QQ', data, o2+24)
            fo, fs = struct.unpack_from('<QQ', data, o2+40)
            out.append((va, vs, fo, fs))
        o2 += s
    return out
def foff_any(va):
    for va2, vs2, fo2, fs2 in segs(kd):
        if va2 <= va < va2 + min(vs2, fs2):
            return fo2 + (va - va2)
    return None
eo = foff_any(entry_va)
ew, = struct.unpack_from('<I', kd, eo)
print('entry word: 0x%08x (want 0x140006f5)' % ew)
assert ew == 0x140006f5, 'entry word changed'

# trigger must now be the branch to the cave
tw, = struct.unpack_from('<I', kd, foff(0xfffffff00753308c))
print('trigger word: 0x%08x (want 0x17fff91d)' % tw)
assert tw == 0x17fff91d, 'trigger was not replaced'

# cave must start with the movz and end with the return branch
co = foff(0xfffffff007531500)
first, = struct.unpack_from('<I', kd, co)
last, = struct.unpack_from('<I', kd, co+40)
print('cave first: 0x%08x (want 0xd2b70000)' % first)
print('cave last : 0x%08x (want 0x140006da)' % last)
assert first == 0xd2b70000, 'cave start wrong'
assert last == 0x140006da, 'cave return wrong'
print('V27 MARKER INSTALLED CORRECTLY')
