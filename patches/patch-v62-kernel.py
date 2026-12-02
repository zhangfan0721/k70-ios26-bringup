import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,"rb").read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG_A = 0xfffffff0075332b8
TRIG_B = 0xfffffff007533354
CAVE_A = 0xfffffff007531500
CAVE_B = 0xfffffff007531580
FWD_A = 0x17fff892
FWD_B = 0x17fff88b
WA = [
    0xd2b7000e,
    0x52801ffa,
    0x72bffffa,
    0x288169da,
    0x3697ffee,
    0xd5033f9f,
    0xaa1303fe,
    0x14000001,
    0x14000767,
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
print("trig A: 0x%08x (want 0xAA1303FE)" % t); assert t == 0xAA1303FE
struct.pack_into("<I", kd, foff(TRIG_A), FWD_A)
t, = struct.unpack_from("<I", kd, foff(TRIG_B))
print("trig B: 0x%08x (want 0xF9402801)" % t); assert t == 0xF9402801
struct.pack_into("<I", kd, foff(TRIG_B), FWD_B)
c = foff(CAVE_A); assert all(b==0 for b in kd[c:c+len(WA)*4])
for i,w in enumerate(WA): struct.pack_into("<I", kd, c+i*4, w)
c = foff(CAVE_B); assert all(b==0 for b in kd[c:c+len(WB)*4])
for i,w in enumerate(WB): struct.pack_into("<I", kd, c+i*4, w)
open(kernel,"wb").write(bytes(kd))
print("V62 installed: A@0x532b8 (no staging) B@0x53354")
print("sha256:", hashlib.sha256(kd).hexdigest()[:16])
