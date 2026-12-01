
import sys, struct, hashlib, json, subprocess
MODE_FAT = False
if MODE_FAT:
    boot, report = sys.argv[1], sys.argv[2]
    r = json.load(open(report))
    d = open(boot, 'rb').read()
    assert d[:8] == b'ANDROID!'
    ks = int.from_bytes(d[8:12], 'little'); rs = int.from_bytes(d[16:20], 'little')
    pg = int.from_bytes(d[36:40], 'little')
    ro = pg + ((ks + pg - 1)//pg)*pg
    fat = d[ro:ro+rs]
    assert hashlib.sha256(fat).hexdigest() == r['payload_sha256'], 'FAT hash mismatch'
    open('/tmp/v31-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v31-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v31-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v31-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
tw, = struct.unpack_from('<I', kd, foff(0xfffffff0075332b4))
print('trigger: 0x%08x (want 0x17fff893)' % tw)
assert tw == 0x17fff893, 'trigger not replaced'
co = foff(0xfffffff007531500)
head, = struct.unpack_from('<I', kd, co)
tail, = struct.unpack_from('<I', kd, co+9*4)
print('cave[0]: 0x%08x' % head)
print('cave[9]: 0x%08x (want 0x14000000)' % tail)
assert head == 0xd2b70000 and tail == 0x14000000, 'cave wrong'
print('V31 BISECT MARKER OK IN STAGED KERNEL')
