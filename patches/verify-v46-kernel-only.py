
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
    open('/tmp/v46-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v46-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v46-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v46-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def btarget(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
tA, = struct.unpack_from('<I', kd, foff(0xfffffff0075331d4))
tB, = struct.unpack_from('<I', kd, foff(0xfffffff0075332b4))
print('trigger A: 0x%08x -> 0x%x' % (tA, btarget(tA, 0xfffffff0075331d4)))
assert tA == 0x17fff8cb and btarget(tA, 0xfffffff0075331d4) == 0xfffffff007531500
print('trigger B: 0x%08x -> 0x%x' % (tB, btarget(tB, 0xfffffff0075332b4)))
assert tB == 0x17fff8b3 and btarget(tB, 0xfffffff0075332b4) == 0xfffffff007531580
ho, = struct.unpack_from('<I', kd, foff(0xfffffff007531548))
print('A hand-off: 0x%08x -> 0x%x' % (ho, btarget(ho, 0xfffffff007531548)))
assert ho == 0x14000724 and btarget(ho, 0xfffffff007531548) == 0xfffffff0075331d8
subs, = struct.unpack_from('<I', kd, foff(0xfffffff007531544))
print('replayed subs: 0x%08x (want 0xeb0600a5)' % subs)
assert subs == 0xeb0600a5
print('V46 DUAL PROBE OK IN STAGED KERNEL')
