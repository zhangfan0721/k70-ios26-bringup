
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
    open('/tmp/v72-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v72-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v72-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v72-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
t, = struct.unpack_from('<I', kd, foff(0xfffffff0075331d4))
print('trig: 0x%08x -> 0x%x' % (t, bt(t, 0xfffffff0075331d4)))
assert t == 0x17fff8cb and bt(t, 0xfffffff0075331d4) == 0xfffffff007531500
# verify the cave really is the timed reset (mrs cntpct_el0 = 0xd53be041)
c, = struct.unpack_from('<I', kd, foff(0xfffffff007531500))
print('cave[0]: 0x%08x (want 0xd53be041 = mrs x1, cntpct_el0)' % c)
assert c == 0xD53BE041
print('V72 OK IN STAGED KERNEL')
