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
    0xaa0003f4,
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
    0xd2800003,
    0xd28003e4,
    0xcb030084,
    0x9ac42685,
    0x924000a5,
    0xd29fffe6,
    0xf2bfffe6,
    0xf10004bf,
    0x54000040,
    0xd2800006,
    0xd2801688,
    0x9b087c67,
    0x8b070007,
    0xd2801408,
    0x290018e6,
    0x290118e6,
    0x290218e6,
    0x290318e6,
    0x290418e6,
    0x290518e6,
    0x290618e6,
    0x290718e6,
    0x290818e6,
    0x290918e6,
    0x290a18e6,
    0x290b18e6,
    0x290c18e6,
    0x290d18e6,
    0x290e18e6,
    0x290f18e6,
    0x291018e6,
    0x291118e6,
    0x291218e6,
    0x291318e6,
    0x291418e6,
    0x291518e6,
    0x291618e6,
    0xd282d009,
    0x8b0900e7,
    0xf1000508,
    0x54fffcc1,
    0x91000463,
    0xf100807f,
    0x54fffac3,
    0xd5033f9f,
    0x14000000,
]
t, = struct.unpack_from("<I", kd, foff(TRIG))
print("trig: 0x%08x (want 0xD5182020)" % t); assert t == 0xD5182020
struct.pack_into("<I", kd, foff(TRIG), FWD)
c = foff(CAVE); assert all(b==0 for b in kd[c:c+len(W)*4])
for i,x in enumerate(W): struct.pack_into("<I", kd, c+i*4, x)
open(kernel,"wb").write(bytes(kd))
print("V69 installed: clear screen then full-width barcode")
print("sha256:", hashlib.sha256(kd).hexdigest()[:16])