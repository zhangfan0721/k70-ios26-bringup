import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,'rb').read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG = 0xfffffff007538930
CAVE = 0xfffffff007531500
FWD = 0x17FFE2F4
W = [
    0xaa0003f4,
    0xaa1e03f5,
    0xd5381016,
    0xd28b4b4d,
    0xf2a0002d,
    0xd280140c,
    0x9400000c,
    0xaa1403ed,
    0xd280230c,
    0x94000009,
    0xaa1503ed,
    0xd280320c,
    0x94000006,
    0xaa1603ed,
    0xd280410c,
    0x94000003,
    0xd5033f9f,
    0x14000000,
    0xd2b70000,
    0xd282d001,
    0x9b017d81,
    0x8b010000,
    0x91168000,
    0xd2800003,
    0xd28003e4,
    0xcb030084,
    0x9ac425a5,
    0x924000a5,
    0xd29fffe6,
    0xf2bfffe6,
    0xf10004bf,
    0x54000040,
    0xd2800006,
    0xd2800c08,
    0x9b087c67,
    0x8b070007,
    0xd2800c08,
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
    0xd282d009,
    0x8b0900e7,
    0xf1000508,
    0x54fffe21,
    0x91000463,
    0xf100807f,
    0x54fffc23,
    0xd65f03c0,
]
t = foff(TRIG); o, = struct.unpack_from('<I', kd, t)
print('trigger: 0x%08x (want 0xD5033B9F)' % o)
assert o == 0xD5033B9F
c = foff(CAVE)
assert all(b==0 for b in kd[c:c+len(W)*4]), 'cave not empty'
for i,w in enumerate(W): struct.pack_into('<I', kd, c+i*4, w)
struct.pack_into('<I', kd, t, FWD)
open(kernel,'wb').write(bytes(kd))
print('V53 installed: %d instrs' % len(W))
print('sha256:', hashlib.sha256(kd).hexdigest()[:16])
