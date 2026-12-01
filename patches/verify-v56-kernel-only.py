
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
    open('/tmp/v56-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v56-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v56-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v56-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
t, = struct.unpack_from('<I', kd, foff(0xfffffff0075332b4))
print('trigger: 0x%08x -> 0x%x' % (t, bt(t, 0xfffffff0075332b4)))
assert t == 0x17fff893 and bt(t, 0xfffffff0075332b4) == 0xfffffff007531500
# verify PA build
c = foff(0xfffffff007531500)
val = 0
for i in range(3):
    w, = struct.unpack_from('<I', kd, c+i*4)
    hw = (w>>21)&3; imm = (w>>5)&0xFFFF
    is_movk = ((w>>29)&3) == 3
    v = imm << (hw*16)
    val = (val | v) if is_movk else v
print('helper PA built in cave: 0x%x (want 0x880538930)' % val)
assert val == 0x880538930
ldr_w, = struct.unpack_from('<I', kd, c+3*4)
print('ldr word: 0x%08x (want 0xb940014b)' % ldr_w)
assert ldr_w == 0xB940014B
print('V56 READBACK OK IN STAGED KERNEL')
