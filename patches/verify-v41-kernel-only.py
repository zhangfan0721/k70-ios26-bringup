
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
    open('/tmp/v41-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v41-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v41-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v41-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
tw, = struct.unpack_from('<I', kd, foff(0xfffffff00753318c))
print('trigger: 0x%08x (want 0x17fff8dd)' % tw)
assert tw == 0x17fff8dd, 'trigger not replaced'
co = foff(0xfffffff007531500)
words = struct.unpack_from('<22I', kd, co)
print('cave[0] : 0x%08x (magenta painter head)' % words[0])
print('cave[9] : 0x%08x (want 0xaa0c016c = orr replay)' % words[9])
print('cave[10]: 0x%08x (want 0xf900014c = real store)' % words[10])
print('cave[15]: 0x%08x (cyan low half)' % words[15])
print('cave[21]: 0x%08x (want 0x14000000 = b .)' % words[21])
assert words[0] == 0xd2b70000, 'cave head wrong'
assert words[9] == 0xaa0c016c, 'orr replay missing'
assert words[10] == 0xf900014c, 'store missing'
assert words[21] == 0x14000000, 'final stop is not b .'
print('V41 PROBE OK IN STAGED KERNEL')
