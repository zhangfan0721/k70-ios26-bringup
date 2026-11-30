
import sys, subprocess, hashlib, json
boot, report = sys.argv[1], sys.argv[2]
r = json.load(open(report))
data = open(boot,'rb').read()
assert data[:8] == b'ANDROID!'
ksize = int.from_bytes(data[8:12],'little')
rsize = int.from_bytes(data[16:20],'little')
page  = int.from_bytes(data[36:40],'little')
roff = page + ((ksize + page - 1)//page)*page
fat = data[roff:roff+rsize]
# 1) ramdisk image hash must match report.payload_sha256
fh = hashlib.sha256(fat).hexdigest()
assert fh == r['payload_sha256'], f'FAT image hash {fh} != {r["payload_sha256"]}'
print('FAT image SHA OK:', fh[:16])
# 2) mcopy the kernel out of the FAT
fatfile='/tmp/payload-fat.img'; open(fatfile,'wb').write(fat)
out = subprocess.run(['mcopy','-i',fatfile,'::EFI/UniXNU/Payloads/kernel.macho','/tmp/readback-kernel.macho'],capture_output=True,text=True)
if out.returncode != 0:
    print('mcopy failed:',(out.stderr or out.stdout)[:300]); sys.exit(2)
kh = hashlib.sha256(open('/tmp/readback-kernel.macho','rb').read()).hexdigest()
print('FAT kernel SHA:', kh)
print('expected      :', r['payload_kernel_sha256'])
assert kh == r['payload_kernel_sha256'], 'FAT kernel mismatch'
print('FAT READBACK OK')
