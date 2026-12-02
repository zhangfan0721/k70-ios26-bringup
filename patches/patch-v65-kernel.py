import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,"rb").read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG = 0xfffffff0075332c8
CAVE = 0xfffffff007531500
FWD = 0x17fff88e
W = [
    0xd2b70000,
    0xd2a00081,
    0x8b010001,
    0x52801fe2,
    0x72bfffe2,
    0x28810802,
    0xeb01001f,
    0x54ffffc3,
    0xd5033f9f,
    0x14000000,
]
t, = struct.unpack_from("<I", kd, foff(TRIG))
print("trig: 0x%08x (want 0xAA1F03E0)" % t); assert t == 0xAA1F03E0
struct.pack_into("<I", kd, foff(TRIG), FWD)
c = foff(CAVE); assert all(b==0 for b in kd[c:c+len(W)*4])
for i,x in enumerate(W): struct.pack_into("<I", kd, c+i*4, x)
open(kernel,"wb").write(bytes(kd))
print("V65 installed: single stop probe at 0x...532c8")
print("sha256:", hashlib.sha256(kd).hexdigest()[:16])