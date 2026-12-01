
import sys, struct, hashlib, json, subprocess

boot, report = sys.argv[1], sys.argv[2]
r = json.load(open(report))
d = open(boot, 'rb').read()
assert d[:8] == b'ANDROID!'
ksize = int.from_bytes(d[8:12], 'little')
rsize = int.from_bytes(d[16:20], 'little')
page  = int.from_bytes(d[36:40], 'little')
roff = page + ((ksize + page - 1)//page)*page
fat = d[roff:roff+rsize]

fh = hashlib.sha256(fat).hexdigest()
assert fh == r['payload_sha256'], 'FAT image hash mismatch'
print('FAT image SHA OK')

open('/tmp/v19-fat.img','wb').write(fat)
out = subprocess.run(['mcopy','-i','/tmp/v19-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v19-kernel.macho'],
                     capture_output=True, text=True)
assert out.returncode == 0, 'mcopy failed: ' + (out.stderr or out.stdout)
kh = hashlib.sha256(open('/tmp/v19-kernel.macho','rb').read()).hexdigest()
assert kh == r['payload_kernel_sha256'], 'kernel hash mismatch'
print('kernel SHA OK:', kh[:16])

# Locate the entry and cave inside the Mach-O by VA.
data = open('/tmp/v19-kernel.macho','rb').read()
def file_offset(va):
    ncmds, = struct.unpack_from('<I', data, 16)
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', data, off)
        if cmd == 0x19:
            name = data[off+8:off+24].rstrip(b'\0').decode('latin1')
            vaddr, vmsize = struct.unpack_from('<QQ', data, off+24)
            fileoff, filesize = struct.unpack_from('<QQ', data, off+40)
            if vaddr <= va < vaddr + min(vmsize, filesize):
                return fileoff + (va - vaddr), name
        off += size
    return None, None

ENTRY_VA = 0xfffffff007531488
CAVE_VA  = 0xfffffff007531500
eo, ename = file_offset(ENTRY_VA)
co, cname = file_offset(CAVE_VA)
assert eo is not None, 'entry VA not in a file-backed segment'
assert co is not None, 'cave VA not in a file-backed segment'
ew, = struct.unpack_from('<I', data, eo)
cw, = struct.unpack_from('<I', data, co)
print('entry %s @0x%x = 0x%08x (want 0x1400001e)' % (ename, eo, ew))
print('cave  %s @0x%x = 0x%08x' % (cname, co, cw))
assert ew == 0x1400001e, 'entry is not b +0x78'
# cave first instruction must be stp w17,w17,[x14],#8  -> encode check
# STP (post-index, 32-bit) opcode family: 0x28800000 masks. Verify by disassembly instead.
# Decode the cave head numerically.
words = struct.unpack_from('<24I', data, co)
print('--- cave words ---')
for i, w in enumerate(words[:10]):
    print('   [%d] 0x%08x' % (i, w))
# expect: mov x9, x14  then  stp w17,w17,[x9],#8  ...  ldr w11,[x23,#0x28]
first = words[0]
is_mov = (first & 0xFFE0FFE0) == 0xAA0003E0 and (first & 0x1F) == 9 and ((first >> 16) & 0x1F) == 14
print('cave[0] mov x9,x14? %s' % is_mov)
stp = words[1]
is_stp = (stp & 0xFFC00000) == 0x28800000
rt = stp & 0x1F; rt2 = (stp >> 10) & 0x1F; rn = (stp >> 5) & 0x1F
print('cave[1] stp? %s Rt=%d Rt2=%d Rn=%d (want 17/17/9)' % (is_stp, rt, rt2, rn))
# find the boot_args load anywhere in the head
has_ldr = any((w & 0xFFC00000) == 0xB9400000 and ((w >> 5) & 0x1F) == 23 for w in words[:24])
print('cave has ldr from x23? %s' % has_ldr)
assert is_mov and is_stp and rt == 17 and rt2 == 17 and rn == 9, 'cave head is not the V20 sequence'
assert has_ldr, 'cave does not attempt the x23 boot_args read'
print('V20 KERNEL LAYOUT OK')
