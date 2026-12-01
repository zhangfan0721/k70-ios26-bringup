
import sys, struct, hashlib, json, subprocess

boot, report = sys.argv[1], sys.argv[2]
r = json.load(open(report))
d = open(boot, 'rb').read()
assert d[:8] == b'ANDROID!', 'not an Android boot image'
ksize = int.from_bytes(d[8:12], 'little')
rsize = int.from_bytes(d[16:20], 'little')
page  = int.from_bytes(d[36:40], 'little')
roff = page + ((ksize + page - 1)//page)*page
fat = d[roff:roff+rsize]
assert hashlib.sha256(fat).hexdigest() == r['payload_sha256'], 'FAT image hash mismatch'
print('FAT image SHA OK')

open('/tmp/v26-fat.img','wb').write(fat)
o = subprocess.run(['mcopy','-i','/tmp/v26-fat.img','::EFI/UniXNU/Payloads/kernel.macho','/tmp/v26-kernel.macho'],
                   capture_output=True, text=True)
assert o.returncode == 0, 'mcopy failed: ' + (o.stderr or o.stdout)
kd = open('/tmp/v26-kernel.macho','rb').read()
kh = hashlib.sha256(kd).hexdigest()
print('kernel sha256:', kh[:16])
print('report expects:', r['payload_kernel_sha256'][:16])
assert kh == r['payload_kernel_sha256'], 'kernel hash mismatch vs report'

def segments(data):
    ncmds, = struct.unpack_from('<I', data, 16)
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', data, off)
        if cmd == 0x19:
            name = data[off+8:off+24].rstrip(b'\0').decode('latin1')
            va, vs = struct.unpack_from('<QQ', data, off+24)
            fo, fs = struct.unpack_from('<QQ', data, off+40)
            out.append((name, va, vs, fo, fs))
        off += size
    return out

def entry_va(data):
    ncmds, = struct.unpack_from('<I', data, 16)
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from('<II', data, off)
        if cmd == 5:  # LC_UNIXTHREAD
            return struct.unpack_from('<Q', data, off + 272)[0]
        off += size
    return None

def file_offset(segs, va):
    for name, sva, svs, sfo, sfs in segs:
        if sva <= va < sva + min(svs, sfs):
            return sfo + (va - sva)
    return None

segs = segments(kd)
eva = entry_va(kd)
print('entry VA: 0x%x' % eva)
eo = file_offset(segs, eva)
assert eo is not None, 'entry VA not in a file-backed segment'
ew, = struct.unpack_from('<I', kd, eo)
print('entry word: 0x%08x' % ew)
assert ew != 0x1400001e, 'entry is still the probe branch; the cave patch was not removed'
print('V26 KERNEL IS PRISTINE (entry is not the probe branch)')
