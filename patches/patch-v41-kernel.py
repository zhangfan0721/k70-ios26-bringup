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
    0xd2b70000,
    0xd2a00081,
    0x8b010001,
    0x52801fe2,
    0x72bfffe2,
    0x28810802,
    0xeb01001f,
    0x54ffffc3,
    0xd5033f9f,
    0xaa0c016c,
    0xf900014c,
    0xd5033f9f,
    0xd2b70000,
    0xd2a00081,
    0x8b010001,
    0x529fffe2,
    0x72bfe002,
    0x28810802,
    0xeb01001f,
    0x54ffffc3,
    0xd5033f9f,
    0x14000000,
]
to = foff(TRIG_VA)
orig, = struct.unpack_from('<I', kd, to)
assert orig == 0xAA0C016C, 'trigger changed: 0x%08x' % orig
co = foff(CAVE_VA)
assert all(b == 0 for b in kd[co:co+len(CAVE)*4]), 'cave area not empty'
for i, w in enumerate(CAVE):
    struct.pack_into('<I', kd, co + i*4, w)
struct.pack_into('<I', kd, to, FWD_B)
open(kernel, 'wb').write(bytes(kd))
print('V41 installed: %d instructions (%d bytes)' % (len(CAVE), len(CAVE)*4))
print('sha256:', hashlib.sha256(kd).hexdigest()[:16])
