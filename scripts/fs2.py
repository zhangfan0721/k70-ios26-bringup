#!/usr/bin/env python3
"""Parse LC_FILESET_ENTRY (0x80000035) entries and locate AMFI."""
import struct, sys
from pathlib import Path

blob = Path("/mnt/d/DeepSeek Harness/XUNiosK70/ios26/ipsw-out/kernel.macho").read_bytes()
ncmds, = struct.unpack_from("<I", blob, 16)
FS = 0x80000035
LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2

def cstr(buf, off):
    e = buf.find(b"\0", off)
    return buf[off:e].decode("latin1", "replace")

entries = []
off = 32
for _ in range(ncmds):
    cmd, size = struct.unpack_from("<II", blob, off)
    if cmd == FS:
        # struct: cmd, cmdsize, vmaddr(8), fileoff(8), entry_id(offset from cmd start, u32), reserved(4)
        vmaddr, = struct.unpack_from("<Q", blob, off + 8)
        fileoff, = struct.unpack_from("<Q", blob, off + 16)
        entry_id_off, = struct.unpack_from("<I", blob, off + 24)
        eid = cstr(blob, off + entry_id_off)
        entries.append((eid, vmaddr, fileoff))
    off += size
print("fileset entries:", len(entries))

tgt = None
for eid, va, fo in entries:
    if "AppleMobileFileIntegrity" in eid:
        tgt = (eid, va, fo)
        print(f"FOUND {eid}\n  vmaddr={va:#x}  fileoff={fo:#x}")
        break
if not tgt:
    print("AMFI not found; sample ids:")
    for eid, va, fo in entries[:8]:
        print("  ", eid, hex(va), hex(fo))
    sys.exit(1)

eid, va, fo = tgt
m2, ct, cs, ft, nc, soc, fl, r2 = struct.unpack_from("<IiiIIIII", blob, fo)
print(f"  child: magic={m2:#x} filetype={ft} ncmds={nc}")

coff = fo + 32
segs, symtab = {}, None
for _ in range(nc):
    cmd, size = struct.unpack_from("<II", blob, coff)
    if cmd == LC_SEGMENT_64:
        name = cstr(blob, coff + 8)[:16]
        sa, ss, so, sf = struct.unpack_from("<QQQQ", blob, coff + 24)
        segs[name] = (sa, ss, so, sf)
    elif cmd == LC_SYMTAB:
        symtab = struct.unpack_from("<IIII", blob, coff + 8)
    coff += size

print("  segments:")
for name, (sa, ss, so, sf) in segs.items():
    print(f"    {name:16s} vmaddr={sa:#x} vmsize={ss:#x} fileoff={so:#x}")

if symtab:
    symoff, nsyms, stroff, strsize = symtab
    print(f"  symtab: nsyms={nsyms}")
    tex = segs.get("__TEXT_EXEC")
    if tex:
        base, size = tex[0], tex[1]
        print(f"  __TEXT_EXEC {base:#x}..{base+size:#x}")
        found = []
        for i in range(nsyms):
            o = symoff + i*16
            n_strx, n_type, n_sect, n_desc, n_value = struct.unpack_from("<IBBHQ", blob, o)
            if n_strx == 0 or n_strx >= strsize: continue
            nm = cstr(blob, stroff + n_strx)
            if base <= n_value < base + size:
                found.append((n_value, nm))
        found.sort()
        for v, nm in found[:30]:
            print(f"    {v:#x}  {nm}")
        print(f"    ... {len(found)} total")
