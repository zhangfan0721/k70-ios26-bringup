
import sys, struct, hashlib, json, subprocess
MODE_FAT = False
if MODE_FAT:
    boot, report = sys.argv[1], sys.argv[2]
    r = json.load(open(report))
    d = open(boot, 'rb').read()
    ks = int.from_bytes(d[8:12],'little'); rs = int.from_bytes(d[16:20],'little')
    pg = int.from_bytes(d[36:40],'little')
    ro = pg + ((ks+pg-1)//pg)*pg
    fat = d[ro:ro+rs]
    assert hashlib.sha256(fat).hexdigest() == r['payload_sha256'], 'FAT hash mismatch'
    open('/tmp/v57-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v57-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v57-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v57-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
a, = struct.unpack_from('<I', kd, foff(0xfffffff0075332b0))
b, = struct.unpack_from('<I', kd, foff(0xfffffff0075332b4))
h, = struct.unpack_from('<I', kd, foff(0xfffffff007538930))
print('site A : 0x%08x -> 0x%x (want 0xfffffff007531500)' % (a, bt(a, 0xfffffff0075332b0)))
print('site BL: 0x%08x -> 0x%x (want 0xfffffff007538930)' % (b, bt(b, 0xfffffff0075332b4)))
print('site H : 0x%08x -> 0x%x (want 0xfffffff007531700)' % (h, bt(h, 0xfffffff007538930)))
assert a == 0x17fff894 and bt(a, 0xfffffff0075332b0) == 0xfffffff007531500
assert b == 0x1400159F and bt(b, 0xfffffff0075332b4) == 0xfffffff007538930
assert h == 0x17ffe374 and bt(h, 0xfffffff007538930) == 0xfffffff007531700
print('V57 TRIPLE PATCH OK IN STAGED KERNEL')
