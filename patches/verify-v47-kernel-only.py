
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
    open('/tmp/v47-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v47-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v47-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v47-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
tA, = struct.unpack_from('<I', kd, foff(0xfffffff0075332b0))
tB, = struct.unpack_from('<I', kd, foff(0xfffffff007533414))
print('trigger A: 0x%08x -> 0x%x' % (tA, bt(tA, 0xfffffff0075332b0)))
assert tA == 0x17fff894 and bt(tA, 0xfffffff0075332b0) == 0xfffffff007531500
print('trigger B: 0x%08x -> 0x%x' % (tB, bt(tB, 0xfffffff007533414)))
assert tB == 0x17fff85b and bt(tB, 0xfffffff007533414) == 0xfffffff007531580
ho, = struct.unpack_from('<I', kd, foff(0xfffffff007531548))
print('A hand-off: 0x%08x -> 0x%x' % (ho, bt(ho, 0xfffffff007531548)))
assert ho == 0x1400075b and bt(ho, 0xfffffff007531548) == 0xfffffff0075332b4
mv, = struct.unpack_from('<I', kd, foff(0xfffffff007531544))
print('replayed mov: 0x%08x (want 0xaa1e03f3)' % mv)
assert mv == 0xaa1e03f3
print('V47 DUAL PROBE OK IN STAGED KERNEL')
