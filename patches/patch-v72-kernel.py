import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,"rb").read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG = 0xfffffff0075331d4
CAVE = 0xfffffff007531500
FWD = 0x17fff8cb
W = [
    0xd53be021,
    0xd53be002,
    0xd2800143,
    0x9b030442,
    0xd5033fdf,
    0xd53be021,
    0xeb02003f,
    0x54ffffa3,
    0x52800120,
    0x72b08000,
    0xaa1f03e1,
    0xaa1f03e2,
    0xaa1f03e3,
    0xd4000003,
    0xd503205f,
    0x17ffffff,
]
t, = struct.unpack_from("<I", kd, foff(TRIG))
print("trig: 0x%08x (want 0xEB0600A5)" % t); assert t == 0xEB0600A5
struct.pack_into("<I", kd, foff(TRIG), FWD)
c = foff(CAVE); assert all(b==0 for b in kd[c:c+len(W)*4])
for i,x in enumerate(W): struct.pack_into("<I", kd, c+i*4, x)
open(kernel,"wb").write(bytes(kd))
print("V72 installed: timed-reset probe at 0x...531d4")
print("sha256:", hashlib.sha256(kd).hexdigest()[:16])