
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
    open('/tmp/v35-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v35-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v35-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v35-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
tw, = struct.unpack_from('<I', kd, foff(0xfffffff00753318c))
print('trigger: 0x%08x (want 0x17fff8dd)' % tw)
assert tw == 0x17fff8dd, 'trigger not replaced'
co = foff(0xfffffff007531500)
head, = struct.unpack_from('<I', kd, co)
tail, = struct.unpack_from('<I', kd, co+36*4)
print('cave[0] : 0x%08x' % head)
print('cave[36]: 0x%08x (want 0x14000701)' % tail)
assert head == 0xd2b70007, 'cave head wrong'
assert tail == 0x14000701, 'cave tail wrong'
print('V35 PROBE OK IN STAGED KERNEL')
