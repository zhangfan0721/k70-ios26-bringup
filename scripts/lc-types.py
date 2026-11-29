#!/usr/bin/env python3
"""List every LC command type in the 23G90 kernelcache header."""
import struct
from pathlib import Path
blob = Path("/mnt/d/DeepSeek Harness/XUNiosK70/ios26/ipsw-out/kernel.macho").read_bytes()
ncmds, = struct.unpack_from("<I", blob, 16)
off = 32
from collections import Counter
c = Counter()
names = {0x1:"LC_SEGMENT",0x2:"LC_SYMTAB",0x3:"LC_SYMSEG",0x4:"LC_THREAD",0x5:"LC_UNIXTHREAD",
 0xb:"LC_DYSYMTAB",0xc:"LC_LOAD_DYLIB",0x19:"LC_SEGMENT_64",0x1b:"LC_UUID",
 0x1d:"LC_CODE_SIGNATURE",0x1e:"LC_SEGMENT_SPLIT_INFO",0x20:"LC_ENCRYPTION_INFO",
 0x21:"LC_DYLD_INFO",0x22:"LC_DYLD_INFO_ONLY",0x26:"LC_FUNCTION_STARTS",
 0x29:"LC_DATA_IN_CODE",0x2b:"LC_DYLIB_CODE_SIGN_DRS",0x2c:"LC_ENCRYPTION_INFO_64",
 0x2d:"LC_LINKER_OPTION",0x2e:"LC_LINKER_OPTIMIZATION_HINT",0x33:"LC_BUILD_VERSION",
 0x80000022:"LC_DYLD_EXPORTS_TRIE",0x80000023:"LC_DYLD_CHAINED_FIXUPS",
 0x80000028:"LC_ATOM_INFO",0x1f:"LC_FILESET_ENTRY",0x24:"LC_VERSION_MIN_IPHONEOS",
 0x80000034:"LC_FILESET_ENTRY_ALT"}
for _ in range(ncmds):
    cmd, size = struct.unpack_from("<II", blob, off)
    c[cmd] += 1
    off += size
for cmd, n in c.most_common():
    print(f"  {cmd:#010x}  {names.get(cmd, '?'):28s} x{n}")
