import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,'rb').read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
CALLSITE = 0xfffffff0075332b4
HELPER   = 0xfffffff007538930
CAVE     = 0xfffffff007531500
FWD = 0x17FFE2F4
BL_B = 0x1400159F          # bl -> b, same imm26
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
# 1) call site: bl -> b
t = foff(CALLSITE); o, = struct.unpack_from('<I', kd, t)
print('call site: 0x%08x (want 0x9400159F)' % o)
assert o == 0x9400159F, 'call site changed'
struct.pack_into('<I', kd, t, BL_B)
# 2) helper entry -> cave
h = foff(HELPER); oh, = struct.unpack_from('<I', kd, h)
print('helper entry: 0x%08x (want 0xD5033B9F)' % oh)
assert oh == 0xD5033B9F, 'helper changed'
struct.pack_into('<I', kd, h, FWD)
# 3) cave
c = foff(CAVE)
assert all(b==0 for b in kd[c:c+len(W)*4]), 'cave not empty'
for i,w in enumerate(W): struct.pack_into('<I', kd, c+i*4, w)
open(kernel,'wb').write(bytes(kd))
print('V55 installed: bl->b at call site, probe at helper entry')
print('sha256:', hashlib.sha256(kd).hexdigest()[:16])
