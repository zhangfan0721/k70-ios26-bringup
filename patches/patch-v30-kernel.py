import sys, struct, hashlib

kernel = sys.argv[1]
kd = bytearray(open(kernel, 'rb').read())

VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)

TRIG_VA = 0xfffffff007533414   # movk x0, #0x793d  (immediately before SCTLR write)
CAVE_VA = 0xfffffff007531500
FWD_B   = 0x17FFF83B

CAVE = [
    0xd2b70000,  # movz x0, #0xb800, lsl #16
    0xd2a00081,  # movz x1, #0x0004, lsl #16   (256 KiB)
    0x8b010001,  # add  x1, x0, x1
    0x52801fe2,  # movz w2, #0x00ff
    0x72bfffe2,  # movk w2, #0xffff, lsl #16   (magenta)
    0x28810802,  # stp  w2, w2, [x0], #8
    0xeb01001f,  # cmp  x0, x1
    0x54ffffc3,  # b.lo back
    0xd5033f9f,  # dsb  sy
    0x14000000,  # b .    (stop: keeps the frame on screen)
]

to = foff(TRIG_VA)
orig, = struct.unpack_from('<I', kd, to)
print('trigger word: 0x%08x (want 0xF28F27A0)' % orig)
assert orig == 0xF28F27A0, 'trigger changed'

co = foff(CAVE_VA)
assert all(b == 0 for b in kd[co:co+len(CAVE)*4]), 'cave area not empty'
print('cave area at 0x%x is empty (%d bytes)' % (co, len(CAVE)*4))

for i, w in enumerate(CAVE):
    struct.pack_into('<I', kd, co + i*4, w)
struct.pack_into('<I', kd, to, FWD_B)

open(kernel, 'wb').write(bytes(kd))
print('V30 installed (no stack, paint then stop)')
print('new sha256:', hashlib.sha256(kd).hexdigest()[:16])
