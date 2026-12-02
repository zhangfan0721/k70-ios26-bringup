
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
    open('/tmp/v69-fat.img','wb').write(fat)
    o = subprocess.run(['mcopy','-i','/tmp/v69-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v69-kernel.macho'], capture_output=True, text=True)
    assert o.returncode == 0, 'mcopy failed'
    kd = open('/tmp/v69-kernel.macho','rb').read()
    assert hashlib.sha256(kd).hexdigest() == r['payload_kernel_sha256'], 'kernel hash mismatch'
else:
    kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000; FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm*4
t, = struct.unpack_from('<I', kd, foff(0xfffffff0075332c4))
print('trig: 0x%08x -> 0x%x' % (t, bt(t, 0xfffffff0075332c4)))
assert t == 0x17fff88f and bt(t, 0xfffffff0075332c4) == 0xfffffff007531500
# verify the clear size is 0x1194000
w2, = struct.unpack_from('<I', kd, foff(0xfffffff007531508))
w3, = struct.unpack_from('<I', kd, foff(0xfffffff00753150c))
def mov_val(w, base):
    opc=(w>>29)&3; hw=(w>>21)&3; imm=(w>>5)&0xFFFF
    v = imm << (hw*16)
    return ('or', v) if opc==3 else ('set', v)
o2, v2 = mov_val(w2, 0)
o3, v3 = mov_val(w3, 0)
val = (v2 | v3) if o3=='or' else v3
print('clear size: 0x%x (want 0x1194000)' % val)
assert val == 0x1194000, 'clear size wrong'
print('V69 OK IN STAGED KERNEL')
