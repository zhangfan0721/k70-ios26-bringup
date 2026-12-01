
import sys, struct, hashlib

kernel = sys.argv[1]
kd = bytearray(open(kernel, 'rb').read())

VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)

TRIG_VA   = 0xfffffff00753308c
CAVE_VA   = 0xfffffff007531500
RESUME_VA = 0xfffffff007533090
FWD_B     = 0x17FFF91D
RET_B     = 0x140006DA

# Cave machine code (44 bytes), with the final b patched to RET_B.
cave_bytes = bytes.fromhex(
    '0000b7d2'   # movz x0, #0xb800, lsl #16
    '8100a0d2'   # movz x1, #0x0004, lsl #16   (256 KiB)
    '0100018b'   # add  x1, x0, x1
    'e21f8052'   # movz w2, #0x00ff
    'e2ffbf72'   # movk w2, #0xffff, lsl #16
    '02088128'   # stp  w2, w2, [x0], #8
    '1f0001eb'   # cmp  x0, x1
    'c3ffff54'   # b.lo back
    '9f3f03d5'   # dsb  sy
    '7fd01bd5'   # msr  tpidrro_el0, xzr   <- displaced instruction
    '00000014'   # b .    (placeholder, patched below)
)
cave_bytes = cave_bytes[:-4] + struct.pack('<I', RET_B)
assert len(cave_bytes) == 44, len(cave_bytes)

# 1) verify the trigger still holds the original instruction
to = foff(TRIG_VA)
orig = struct.unpack_from('<I', kd, to)[0]
print('trigger word: 0x%08x (want 0xD51BD07F)' % orig)
assert orig == 0xD51BD07F, 'trigger no longer holds msr tpidrro_el0, xzr'

# 2) verify the cave area is all zero
co = foff(CAVE_VA)
assert all(b == 0 for b in kd[co:co+44]), 'cave area is not empty'
print('cave area at 0x%x is empty' % co)

# 3) install
kd[co:co+44] = cave_bytes
struct.pack_into('<I', kd, to, FWD_B)
print('installed: cave at VA 0x%x, trigger 0x%x -> 0x%08x' % (CAVE_VA, TRIG_VA, FWD_B))

open(kernel, 'wb').write(bytes(kd))
print('patched, new sha256:', hashlib.sha256(kd).hexdigest()[:16])
