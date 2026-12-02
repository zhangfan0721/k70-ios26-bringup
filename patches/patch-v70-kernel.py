import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,"rb").read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG = 0xfffffff0075332c4
CAVE = 0xfffffff007531500
FWD = 0x17fff88f
W = [
    0xd2b70000,
    0xd2880001,
    0xf2a02321,
    0xd2b70002,
    0x8b010042,
    0x52800003,
    0x28810c03,
    0xeb02001f,
    0x54ffffc3,
    0xd5033f9f,
    0xd2b70000,
    0xd282d001,
    0xd280af09,
    0x9b017d21,
    0x8b010000,
    0x529fffe2,
    0x72bfffe2,
    0xd2801908,
    0xaa0003e7,
    0xd2805a09,
    0x288108e2,
    0xf1000529,
    0x54ffffc1,
    0xd282d009,
    0x8b090000,
    0xf1000508,
    0x54ffff01,
    0xd5033f9f,
    0x14000000,
]
t, = struct.unpack_from("<I", kd, foff(TRIG))
print("trig: 0x%08x (want 0xD5182020)" % t); assert t == 0xD5182020
struct.pack_into("<I", kd, foff(TRIG), FWD)
c = foff(CAVE); assert all(b==0 for b in kd[c:c+len(W)*4])
for i,x in enumerate(W): struct.pack_into("<I", kd, c+i*4, x)
open(kernel,"wb").write(bytes(kd))
print("V70 installed: clear then one white band")
print("sha256:", hashlib.sha256(kd).hexdigest()[:16])