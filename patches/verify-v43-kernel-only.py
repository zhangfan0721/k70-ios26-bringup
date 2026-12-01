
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
    open('/tmp/v43-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v43-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v43-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v43-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
tw, = struct.unpack_from('<I', kd, foff(0xfffffff007533194))
print('trigger: 0x%08x (want 0x17fff8db)' % tw)
assert tw == 0x17fff8db, 'trigger not replaced'
co = foff(0xfffffff007531500)
w3, = struct.unpack_from('<I', kd, co+12)
w4, = struct.unpack_from('<I', kd, co+16)
imm3=(w3>>5)&0xFFFF; hw3=(w3>>21)&3
imm4=(w4>>5)&0xFFFF; hw4=(w4>>21)&3
val = (imm3 << (hw3*16)) | (imm4 << (hw4*16))
print('colour: 0x%08x (want 0xff00ff00)' % val)
assert val == 0xFF00FF00, 'green colour wrong'
w9, = struct.unpack_from('<I', kd, co+36)
print('cave[9]: 0x%08x (want 0x14000000)' % w9)
assert w9 == 0x14000000, 'final stop wrong'
print('V43 PROBE OK IN STAGED KERNEL')
