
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
    open('/tmp/v42-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v42-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v42-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v42-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
tw, = struct.unpack_from('<I', kd, foff(0xfffffff007533194))
print('trigger: 0x%08x (want 0x17fff8db)' % tw)
assert tw == 0x17fff8db, 'trigger not replaced'
co = foff(0xfffffff007531500)
words = struct.unpack_from('<10I', kd, co)
print('cave[0]: 0x%08x' % words[0])
print('cave[3]: 0x%08x (green low)' % words[3])
print('cave[4]: 0x%08x (green high)' % words[4])
print('cave[9]: 0x%08x (b .)' % words[9])
assert words[3] == 0x52800002 and words[4] == 0x72bfe002, 'green colour wrong'
assert words[9] == 0x14000000, 'final stop wrong'
print('V42 PROBE OK IN STAGED KERNEL')
