import sys, struct, hashlib

kernel = sys.argv[1]
kd = bytearray(open(kernel, 'rb').read())

VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)

TRIG_VA   = 0xfffffff007533414   # movk x0, #0x793d  (last step before SCTLR write)
CAVE_VA   = 0xfffffff007531500
RESUME_VA = 0xfffffff007533418   # msr SCTLR_EL1, x0
FWD_B     = 0x17FFF83B
RET_B     = 0x140007B8

CAVE = [
    0xa9bf07e0,  # stp  x0, x1, [sp, #-16]!
    0xa9bf0fe2,  # stp  x2, x3, [sp, #-16]!
    0xd2b70001,  # movz x1, #0xb800, lsl #16
    0xd2a00082,  # movz x2, #0x0004, lsl #16
    0x8b020022,  # add  x2, x1, x2
    0x52801fe3,  # movz w3, #0x00ff
    0x72bfffe3,  # movk w3, #0xffff, lsl #16
    0x28810c23,  # stp  w3, w3, [x1], #8
    0xeb02003f,  # cmp  x1, x2
    0x54ffffc3,  # b.lo back
    0xd5033f9f,  # dsb  sy
    0xa8c10fe2,  # ldp  x2, x3, [sp], #16
    0xa8c107e0,  # ldp  x0, x1, [sp], #16
    0xf28f27a0,  # movk x0, #0x793d   (replay the displaced instruction)
    RET_B,       # b    RESUME_VA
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
print('V29 installed: cave 0x%x, trigger 0x%x -> 0x%08x' % (CAVE_VA, TRIG_VA, FWD_B))
print('new sha256:', hashlib.sha256(kd).hexdigest()[:16])
