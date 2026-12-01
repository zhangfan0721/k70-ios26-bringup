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
t = foff(TRIG); o, = struct.unpack_from('<I', kd, t)
print('trigger: 0x%08x (want 0xD5033B9F = dsb ish)' % o)
assert o == 0xD5033B9F, 'trigger wrong'
c = foff(CAVE)
assert all(b==0 for b in kd[c:c+len(W)*4]), 'cave not empty'
for i,w in enumerate(W): struct.pack_into('<I', kd, c+i*4, w)
struct.pack_into('<I', kd, t, FWD)
open(kernel,'wb').write(bytes(kd))
print('V50 installed: %d instrs' % len(W))
print('sha256:', hashlib.sha256(kd).hexdigest()[:16])
