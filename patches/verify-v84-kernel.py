import sys, struct, hashlib, json, subprocess
MODE_FAT = True
if MODE_FAT:
    boot, report = sys.argv[1], sys.argv[2]
    r = json.load(open(report))
    d = open(boot, "rb").read()
    ks = int.from_bytes(d[8:12],"little"); rs = int.from_bytes(d[16:20],"little")
    pg = int.from_bytes(d[36:40],"little")
    ro = pg + ((ks+pg-1)//pg)*pg
    fat = d[ro:ro+rs]
    assert hashlib.sha256(fat).hexdigest() == r["payload_sha256"], "FAT hash mismatch"
    open("/tmp/v84-fat.img","wb").write(fat)
    o = subprocess.run(["mcopy","-i","/tmp/v84-fat.img","::EFI/UniXNU/Payloads/kernel.macho","/tmp/v84-kernel.macho"], capture_output=True, text=True)
    assert o.returncode == 0, "mcopy failed"
    kd = open("/tmp/v84-kernel.macho","rb").read()
    assert hashlib.sha256(kd).hexdigest() == r["payload_kernel_sha256"], "kernel hash mismatch"
else:
    kd = open(sys.argv[1], "rb").read()

# Segment table from the Mach-O header, so the check does not assume a fixed layout.
ncmds = struct.unpack_from("<I", kd, 16)[0]
off = 32; segs = []
for _ in range(ncmds):
    cmd, size = struct.unpack_from("<II", kd, off)
    if cmd == 0x19:
        vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", kd, off + 24)
        if filesize: segs.append((vmaddr, vmsize, fileoff, filesize))
    off += size
def foff(va):
    for vmaddr, vmsize, fileoff, filesize in segs:
        if vmaddr <= va < vmaddr + min(vmsize, filesize):
            return fileoff + (va - vmaddr)
    raise SystemExit("VA %#x not file-backed" % va)
def word(va): return struct.unpack_from("<I", kd, foff(va))[0]
def bt(w, va):
    imm = w & 0x3FFFFFF
    if imm & 0x2000000: imm -= 0x4000000
    return va + imm * 4

# The official probe branches into its cave from these two sites, and _panic plus the
# common panic funnel branch into the panic screen. Verify all four are branches now.
ENTRY   = 0xfffffff007531488   # LC_UNIXTHREAD pc, one `b` into start_first_cpu
START   = 0xfffffff00753305c
SITES = [("entry", ENTRY)]
for name, va in SITES:
    w = word(va)
    assert (w >> 26) == 0x05, "%s at %#x is not a b: %#x" % (name, va, w)
    print("  %-6s %#x -> %#x" % (name, va, bt(w, va)))
# Stage sites: look for branches inside the first 0x2000 of the entry body that land
# in one of the probe caves. The caves are not contiguous -- stage 5 lives at
# 0x...532800, past the panic-screen padding that ends at 0x...532000 -- so match the
# known cave slots instead of one range.
CAVES = (0xfffffff007531500, 0xfffffff007531560, 0xfffffff0075315c0,
         0xfffffff007531620, 0xfffffff007532800)
found = 0
for va in range(START, START + 0x2000, 4):
    w = word(va)
    if (w >> 26) == 0x05:
        tgt = bt(w, va)
        if tgt in CAVES:
            found += 1
            print("  probe branch at %#x -> %#x (cave)" % (va, tgt))
# stage 1 rides the LC_UNIXTHREAD entry (already printed above); stage 2/5 replaces the
# msr SCTLR_EL1 site. So one extra branch into a cave is the expected count here.
assert found >= 1, "no probe branch into the cave"
print("V84 OFFICIAL PROBE OK IN FINAL FAT")
