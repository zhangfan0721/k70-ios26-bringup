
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
    open('/tmp/v37-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v37-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v37-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v37-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
tw, = struct.unpack_from('<I', kd, foff(0xfffffff00753318c))
print('trigger: 0x%08x (want 0x17fff8dd)' % tw)
assert tw == 0x17fff8dd, 'trigger not replaced'
co = foff(0xfffffff007531500)
words = struct.unpack_from('<17I', kd, co)
print('cave[0] : 0x%08x (want 0xd2b70009)' % words[0])
print('cave[4] : 0x%08x (want 0x367fffe9 = tbz x9,#15)' % words[4])
print('cave[14]: 0x%08x (want 0x3687ffe9 = tbz x9,#16)' % words[14])
print('cave[16]: 0x%08x (want 0x14000701 = b resume)' % words[16])
assert words[0] == 0xd2b70009 and words[4] == 0x367fffe9
assert words[14] == 0x3687ffe9 and words[16] == 0x14000701
print('V37 PROBE OK IN STAGED KERNEL')
