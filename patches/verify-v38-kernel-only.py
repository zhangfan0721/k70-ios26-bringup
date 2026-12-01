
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
    open('/tmp/v38-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v38-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v38-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v38-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
tw, = struct.unpack_from('<I', kd, foff(0xfffffff00753318c))
print('trigger: 0x%08x (want 0x17fff8dd)' % tw)
assert tw == 0x17fff8dd, 'trigger not replaced'
co = foff(0xfffffff007531500)
words = struct.unpack_from('<16I', kd, co)
# verify the two tbz targets point back to their own stp
def tbz_target(w, va):
    imm14 = (w >>> 5) & 0x3FFF
    if imm14 & 0x2000: imm14 -= 0x4000
    return va + imm14*4
VA = 0xfffffff007531500
t1 = tbz_target(words[4], VA+16)
t2 = tbz_target(words[13], VA+52)
print('cave[4]  tbz -> 0x%x (want 0x%x)' % (t1, VA+12))
print('cave[13] tbz -> 0x%x (want 0x%x)' % (t2, VA+48))
assert t1 == VA+12, 'loop1 target wrong'
assert t2 == VA+48, 'loop2 target wrong'
print('cave[15]: 0x%08x (want 0x14000000 = b .)' % words[15])
assert words[15] == 0x14000000, 'final stop is not b .'
print('V38 PROBE OK IN STAGED KERNEL')
