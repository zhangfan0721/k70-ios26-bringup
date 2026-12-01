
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
    open('/tmp/v51-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v51-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v51-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v51-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
t, = struct.unpack_from('<I', kd, foff(0xfffffff00753318c))
print('trigger: 0x%08x -> 0x%x' % (t, bt(t, 0xfffffff00753318c)))
assert t == 0x17fff8dd and bt(t, 0xfffffff00753318c) == 0xfffffff007531500
# verify the test value in the cave
c = foff(0xfffffff007531500)
w5, = struct.unpack_from('<I', kd, c+5*4)
w6, = struct.unpack_from('<I', kd, c+6*4)
imm5 = (w5>>5)&0xFFFF; hw5 = (w5>>21)&3
imm6 = (w6>>5)&0xFFFF; hw6 = (w6>>21)&3
val = (imm5 << (hw5*16)) | (imm6 << (hw6*16))
print('test value in cave: 0x%08x (want 0xa55a5aa5)' % val)
assert val == 0xA55A5AA5, 'test value wrong'
print('V51 BARCODE OK IN STAGED KERNEL')
