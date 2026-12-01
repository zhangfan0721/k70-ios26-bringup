import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel, 'rb').read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG_A = 0xfffffff00753318c
TRIG_B = 0xfffffff007533194
CAVE_A = 0xfffffff007531500
CAVE_B = 0xfffffff007531580
FWD_A = 0x17FFF8DD
FWD_B = 0x17FFF8FB
CAVE_A_W = [
    0xd2b70009,
    0x91410129,
    0xa9000520,
    0xf9000922,
    0xd2b70000,
    0xd2a00081,
    0x8b010001,
    0x52801fe2,
    0x72bfffe2,
    0x28810802,
    0xeb01001f,
    0x54ffffc3,
    0xd5033f9f,
    0xd2b70009,
    0x91410129,
    0xa9400520,
    0xf9400922,
    0xaa0c016c,
    0x14000712,
]
CAVE_B_W = [
    0xd2b70000,
    0xd2a00081,
    0x8b010001,
    0x529fe002,
    0x72bfe002,
    0x28810802,
    0xeb01001f,
    0x54ffffc3,
    0xd5033f9f,
    0x14000000,
]
tA = foff(TRIG_A)
oA, = struct.unpack_from('<I', kd, tA)
print('trigger A: 0x%08x (want 0xAA0C016C)' % oA)
assert oA == 0xAA0C016C, 'trigger A changed'
tB = foff(TRIG_B)
oB, = struct.unpack_from('<I', kd, tB)
print('trigger B: 0x%08x (want 0xEB0600BF)' % oB)
assert oB == 0xEB0600BF, 'trigger B changed'
cA = foff(CAVE_A)
assert all(b == 0 for b in kd[cA:cA+len(CAVE_A_W)*4]), 'cave A area not empty'
cB = foff(CAVE_B)
assert all(b == 0 for b in kd[cB:cB+len(CAVE_B_W)*4]), 'cave B area not empty'
for i, w in enumerate(CAVE_A_W):
    struct.pack_into('<I', kd, cA + i*4, w)
for i, w in enumerate(CAVE_B_W):
    struct.pack_into('<I', kd, cB + i*4, w)
struct.pack_into('<I', kd, tA, FWD_A)
struct.pack_into('<I', kd, tB, FWD_B)
open(kernel, 'wb').write(bytes(kd))
print('V44 installed: cave A %d instrs, cave B %d instrs' % (len(CAVE_A_W), len(CAVE_B_W)))
print('sha256:', hashlib.sha256(kd).hexdigest()[:16])
