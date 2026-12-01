
import sys, struct, hashlib, json, subprocess

MODE_FAT = False
if MODE_FAT:
    boot, report = sys.argv[1], sys.argv[2]
    r = json.load(open(report))
    d = open(boot, 'rb').read()
    assert d[:8] == b'ANDROID!'
    ksize = int.from_bytes(d[8:12], 'little')
    rsize = int.from_bytes(d[16:20], 'little')
    page  = int.from_bytes(d[36:40], 'little')
    roff = page + ((ksize + page - 1)//page)*page
    fat = d[roff:roff+rsize]
    assert hashlib.sha256(fat).hexdigest() == r['payload_sha256'], 'FAT hash mismatch'
    open('/tmp/v29-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v29-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v29-kernel.macho'],
                       capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v29-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()

VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)

tw, = struct.unpack_from('<I', kd, foff(0xfffffff007533414))
print('trigger word: 0x%08x (want 0x17fff83b)' % tw)
assert tw == 0x17fff83b, 'trigger not replaced'

co = foff(0xfffffff007531500)
first, = struct.unpack_from('<I', kd, co)
replay, = struct.unpack_from('<I', kd, co+13*4)
last, = struct.unpack_from('<I', kd, co+14*4)
print('cave[0]  : 0x%08x (want 0xa9bf07e0)' % first)
print('cave[13] : 0x%08x (want 0xf28f27a0)' % replay)
print('cave[14] : 0x%08x (want 0x140007b8)' % last)
assert first == 0xa9bf07e0, 'cave start wrong'
assert replay == 0xf28f27a0, 'replayed instruction wrong'
assert last == 0x140007b8, 'return branch wrong'
print('V29 MARKER OK IN STAGED KERNEL')
