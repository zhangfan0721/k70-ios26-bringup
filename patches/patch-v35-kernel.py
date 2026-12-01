import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel, 'rb').read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG_VA = 0xfffffff00753318c
CAVE_VA = 0xfffffff007531500
FWD_B   = 0x17FFF8DD
CAVE = [
    0xd2b70007,
    0x914040e7,
    0xa90024e8,
    0xf90008e7,
    0xd2b70007,
    0xd2900008,
    0x8b0800e8,
    0x52801fe9,
    0x72bfffe9,
    0x288124e9,
    0xeb0800ff,
    0x54ffffc3,
    0xd5033f9f,
    0xaa0c016c,
    0xf900014c,
    0xd5033f9f,
    0xf9400147,
    0xeb0c00ff,
    0x54000080,
    0x52800009,
    0x72bfffe9,
    0x14000003,
    0x529fffe9,
    0x72bfe009,
    0xd2b70007,
    0xd2900008,
    0x8b0800e7,
    0x8b0800e8,
    0x288124e9,
    0xeb0800ff,
    0x54ffffc3,
    0xd5033f9f,
    0xd2b70007,
    0x914040e7,
    0xa94024e8,
    0xf94008e7,
    0x14000701,
]
to = foff(TRIG_VA)
orig, = struct.unpack_from('<I', kd, to)
print('trigger word: 0x%08x (want 0xAA0C016C)' % orig)
assert orig == 0xAA0C016C, 'trigger changed'
co = foff(CAVE_VA)
assert all(b == 0 for b in kd[co:co+len(CAVE)*4]), 'cave area not empty'
for i, w in enumerate(CAVE):
    struct.pack_into('<I', kd, co + i*4, w)
struct.pack_into('<I', kd, to, FWD_B)
open(kernel, 'wb').write(bytes(kd))
print('V35 installed: %d instructions (%d bytes)' % (len(CAVE), len(CAVE)*4))
print('new sha256:', hashlib.sha256(kd).hexdigest()[:16])
