import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,"rb").read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG_A = 0xfffffff0075331d4
TRIG_B = 0xfffffff0075332c8
CAVE_A = 0xfffffff007531500
CAVE_B = 0xfffffff007531580
FWD_A = 0x17fff8cb
FWD_B = 0x17fff8ae
WA = [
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
    0xeb0600a5,
    0x14000001,
    0x14000723,
]
WB = [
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
t, = struct.unpack_from("<I", kd, foff(TRIG_A))
print("trig A: 0x%08x (want 0xEB0600A5)" % t); assert t == 0xEB0600A5
struct.pack_into("<I", kd, foff(TRIG_A), FWD_A)
t, = struct.unpack_from("<I", kd, foff(TRIG_B))
print("trig B: 0x%08x (want 0xAA1F03E0)" % t); assert t == 0xAA1F03E0
struct.pack_into("<I", kd, foff(TRIG_B), FWD_B)
t, = struct.unpack_from("<I", kd, foff(0xfffffff0075332b8))
print("0x...532b8 must stay native: 0x%08x (want 0xAA1303FE)" % t); assert t == 0xAA1303FE
c = foff(CAVE_A); assert all(b==0 for b in kd[c:c+len(WA)*4])
for i,w in enumerate(WA): struct.pack_into("<I", kd, c+i*4, w)
c = foff(CAVE_B); assert all(b==0 for b in kd[c:c+len(WB)*4])
for i,w in enumerate(WB): struct.pack_into("<I", kd, c+i*4, w)
open(kernel,"wb").write(bytes(kd))
print("V63 installed: A@0x531d4 magenta, B@0x532c8 green (after TTBR1 write)")
print("sha256:", hashlib.sha256(kd).hexdigest()[:16])