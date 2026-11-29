#!/usr/bin/env python3
"""Dump the instructions of a named symbol from a linked arm64 Mach-O."""
import struct, subprocess, sys
from pathlib import Path

def symtab(path):
    data = path.read_bytes()
    magic, cpu, sub, ft, ncmds, sizeofcmds, flags, res = struct.unpack_from("<IiiIIIII", data, 0)
    off = 32; out = {}
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x2:  # LC_SYMTAB
            symoff, nsyms, stroff, strsize = struct.unpack_from("<4I", data, off+8)
            for i in range(nsyms):
                strx, kind, sect, desc, value = struct.unpack_from("<IBBHQ", data, symoff+16*i)
                if kind & 0xe0 or (kind & 0x0e) != 0x0e: continue
                end = data.index(b"\0", stroff+strx)
                out.setdefault(data[stroff+strx:end].decode(), []).append((value, sect, desc))
        off += size
    return data, out

def main():
    path = Path(sys.argv[1]); want = sys.argv[2]
    data, syms = symtab(path)
    ent = syms.get(want)
    if not ent:
        print(f"  {want}: not a defined external symbol")
        return
    for value, sect, desc in ent:
        print(f"  {want} = 0x{value:x} (n_sect {sect}, n_desc {desc:#x})")
        # disassemble 24 instructions with llvm-objdump if present, else raw words
        r = subprocess.run(["xcrun", "llvm-objdump", "--disassemble", f"--start-address=0x{value:x}",
                            f"--stop-address=0x{value+96:x}", str(path)], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            for line in r.stdout.splitlines()[-26:]: print("   ", line.strip()[:140])
        else:
            print("    (llvm-objdump unavailable; dumping 24 raw words needs the segment map)")

if __name__ == "__main__": main()