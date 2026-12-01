
import sys, struct
kd = open(sys.argv[1], 'rb').read()
VMADDR = 0xfffffff0072c8000
FILEOFF = 0x2c4000
def foff(va): return FILEOFF + (va - VMADDR)

tw, = struct.unpack_from('<I', kd, foff(0xfffffff00753308c))
print('trigger word: 0x%08x (want 0x17fff91d)' % tw)
assert tw == 0x17fff91d, 'trigger was not replaced'

co = foff(0xfffffff007531500)
first, = struct.unpack_from('<I', kd, co)
last,  = struct.unpack_from('<I', kd, co+40)
print('cave first: 0x%08x (want 0xd2b70000)' % first)
print('cave last : 0x%08x (want 0x140006da)' % last)
assert first == 0xd2b70000, 'cave start wrong'
assert last == 0x140006da, 'cave return wrong'
print('V28 MARKER OK IN THE STAGED KERNEL')
