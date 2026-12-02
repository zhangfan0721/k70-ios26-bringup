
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
    open('/tmp/v62-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v62-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v62-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v62-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
a, = struct.unpack_from('<I', kd, foff(0xfffffff0075332b8))
b, = struct.unpack_from('<I', kd, foff(0xfffffff007533354))
print('trig A: 0x%08x -> 0x%x' % (a, bt(a, 0xfffffff0075332b8)))
print('trig B: 0x%08x -> 0x%x' % (b, bt(b, 0xfffffff007533354)))
assert a == 0x17fff892 and bt(a, 0xfffffff0075332b8) == 0xfffffff007531500
assert b == 0x17fff88b and bt(b, 0xfffffff007533354) == 0xfffffff007531580
# cave A must be staging-free: no stp to 0xB8040000
c = foff(0xfffffff007531500)
head, = struct.unpack_from('<I', kd, c)
print('cave A head: 0x%08x (want 0xd2b7000e = movz x14)' % head)
assert head == 0xD2B7000E
replay, = struct.unpack_from('<I', kd, c+6*4)
print('replay: 0x%08x (want 0xaa1303fe)' % replay)
assert replay == 0xAA1303FE
hand, = struct.unpack_from('<I', kd, c+8*4)
print('hand-off: 0x%08x -> 0x%x' % (hand, bt(hand, 0xfffffff007531500+8*4)))
assert bt(hand, 0xfffffff007531500+8*4) == 0xfffffff0075332bc
print('V62 OK IN STAGED KERNEL')
