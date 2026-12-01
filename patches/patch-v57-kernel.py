import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,"rb").read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
SITE_A  = 0xfffffff0075332b0
SITE_BL = 0xfffffff0075332b4
SITE_H  = 0xfffffff007538930
CAVE_A  = 0xfffffff007531500
CAVE_H  = 0xfffffff007531700
FWD_A = 0x17fff894
FWD_H = 0x17ffe374
WA = [
    0xd286568a,
    0xf2b00a6a,
    0xf2c0010a,
    0xb940014b,
    0xd291260a,
    0xf2b00a6a,
    0xf2c0010a,
    0xb940014c,
    0xaa0b03ed,
    0xd350fdad,
    0xd280d48e,
    0x94000010,
    0xaa0b03ed,
    0x92403dad,
    0xd280e60e,
    0x9400000c,
    0xaa0c03ed,
    0xd350fdad,
    0xd280f78e,
    0x94000008,
    0xaa0c03ed,
    0x92403dad,
    0xd281090e,
    0x94000004,
    0xd5033f9f,
    0xaa1e03f3,
    0x14000022,
    0xd2b70000,
    0xd282d001,
    0x9b017dc1,
    0x8b010000,
    0x91064000,
    0xd2800003,
    0xd28001e4,
    0xcb030084,
    0x9ac425a5,
    0x924000a5,
    0xd29fffe6,
    0xf2bfffe6,
    0xf10004bf,
    0x54000040,
    0xd2800006,
    0xd2800608,
    0x9b087c67,
    0x8b070007,
    0xd2800c08,
    0x290018e6,
    0x290118e6,
    0x290218e6,
    0x290318e6,
    0x290418e6,
    0x290518e6,
    0xd282d009,
    0x8b0900e7,
    0xf1000508,
    0x54fffee1,
    0x91000463,
    0xf100407f,
    0x54fffce3,
    0xd65f03c0,
    0x14000731,
]
WH = [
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
t, = struct.unpack_from("<I", kd, foff(SITE_A))
print("site A: 0x%08x (want 0xAA1E03F3)" % t); assert t == 0xAA1E03F3
struct.pack_into("<I", kd, foff(SITE_A), FWD_A)
t, = struct.unpack_from("<I", kd, foff(SITE_BL))
print("site BL: 0x%08x (want 0x9400159F)" % t); assert t == 0x9400159F
struct.pack_into("<I", kd, foff(SITE_BL), 0x1400159F)
t, = struct.unpack_from("<I", kd, foff(SITE_H))
print("site H: 0x%08x (want 0xD5033B9F)" % t); assert t == 0xD5033B9F
struct.pack_into("<I", kd, foff(SITE_H), FWD_H)
c = foff(CAVE_A)
assert all(b==0 for b in kd[c:c+len(WA)*4])
for i,w in enumerate(WA): struct.pack_into("<I", kd, c+i*4, w)
c = foff(CAVE_H)
assert all(b==0 for b in kd[c:c+len(WH)*4])
for i,w in enumerate(WH): struct.pack_into("<I", kd, c+i*4, w)
open(kernel,"wb").write(bytes(kd))
print("V57 installed: 3 patches + 2 caves")
print("sha256:", hashlib.sha256(kd).hexdigest()[:16])