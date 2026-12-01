import sys, struct, hashlib
kernel = sys.argv[1]
kd = bytearray(open(kernel,'rb').read())
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)
TRIG = 0xfffffff0075332b4
CAVE = 0xfffffff007531500
FWD = 0x17FFF893
W = [
    0xd291260a,
    0xf2b00a6a,
    0xf2c0010a,
    0xb940014b,
    0xd2b70000,
    0xd280d481,
    0xd282d009,
    0x9b097c21,
    0x8b010000,
    0x91064000,
    0x52801fe2,
    0x72bfffe2,
    0xd2800c08,
    0x29000802,
    0x29010802,
    0x29020802,
    0x29030802,
    0x29040802,
    0x29050802,
    0x29060802,
    0x29070802,
    0x29080802,
    0x29090802,
    0x290a0802,
    0x290b0802,
    0xd282d009,
    0x8b090000,
    0xf1000508,
    0x54fffe21,
    0xaa0b03ed,
    0xd350fdad,
    0x92403dad,
    0xd280ed8c,
    0x94000007,
    0xaa0b03ed,
    0x92403dad,
    0xd280ff0c,
    0x94000003,
    0xd5033f9f,
    0x14000000,
    0xd2b70000,
    0xd282d001,
    0x9b017d81,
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
]
t = foff(TRIG); o, = struct.unpack_from('<I', kd, t)
print('trigger: 0x%08x (want 0x9400159F = bl)' % o)
assert o == 0x9400159F, 'trigger changed'
c = foff(CAVE)
assert all(b==0 for b in kd[c:c+len(W)*4]), 'cave not empty'
for i,w in enumerate(W): struct.pack_into('<I', kd, c+i*4, w)
struct.pack_into('<I', kd, t, FWD)
open(kernel,'wb').write(bytes(kd))
print('V56 installed: runtime read-back of the helper word')
print('sha256:', hashlib.sha256(kd).hexdigest()[:16])
