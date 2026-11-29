#!/usr/bin/env python3
"""Decode AMFI LC_FUNCTION_STARTS and locate the function covering the
23F84 pinned offset, so the 23G90 equivalent can be pinned precisely."""
import struct
from pathlib import Path

blob = Path("/mnt/d/DeepSeek Harness/XUNiosK70/ios26/ipsw-out/kernel.macho").read_bytes()
FO = 0x56c420
nc, = struct.unpack_from("<I", blob, FO + 16)
off = FO + 32
segs, fstarts = {}, None
for _ in range(nc):
    cmd, size = struct.unpack_from("<II", blob, off)
    if cmd == 0x19:
        sn = blob[off+8:off+24].rstrip(b"\x00").decode("latin1")
        sa, ss, so, sf = struct.unpack_from("<QQQQ", blob, off+24)
        segs[sn] = (sa, ss, so, sf)
    elif cmd == 0x26:
        fstarts = struct.unpack_from("<II", blob, off+8)
    off += size

dataoff, datasize = fstarts
buf = blob[dataoff:dataoff+datasize]
base = segs["__TEXT"][0]
addrs, addr, i = [], base, 0
while i < len(buf):
    v = 0; shift = 0
    while True:
        b = buf[i]; i += 1
        v |= (b & 0x7f) << shift
        shift += 7
        if not (b & 0x80): break
    if v == 0: break
    addr += v
    addrs.append(addr)

print("function starts:", len(addrs))
PIN = 0xfffffe0008f13c80
print("pinned VA (23F84):", hex(PIN))
print("is a function start in 23G90:", PIN in addrs)

# find the function that contains PIN
prev = None
for a in addrs:
    if a > PIN: break
    prev = a
print("containing function starts at:", hex(prev) if prev else "none")
if prev:
    print("offset from that start:", hex(PIN - prev))

print()
print("=== functions in __TEXT_EXEC whose size looks like a stub (<0x40) ===")
texec_va = segs["__TEXT_EXEC"][0]
texec_end = texec_va + segs["__TEXT_EXEC"][1]
starts = [a for a in addrs if texec_va <= a < texec_end]
print("functions in __TEXT_EXEC:", len(starts))
for idx, a in enumerate(starts):
    nxt = starts[idx+1] if idx+1 < len(starts) else texec_end
    if nxt - a < 0x40:
        print("  %#x  size %#x" % (a, nxt - a))