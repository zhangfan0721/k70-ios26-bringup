#!/usr/bin/env python3
"""Unwrap an IM4P kernelcache: DER header -> LZFSE payload -> Mach-O."""
import struct, sys, subprocess, ctypes, os
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2])
data = src.read_bytes()

# IM4P is DER: SEQUENCE { IA5String "IM4P", IA5String type, IA5String desc, OCTET STRING data }
# Rather than a full DER parser, locate the OCTET STRING (0x04) that holds the payload.
# The last top-level OCTET STRING is the payload.
def find_payload(b):
    # scan for 0x04 followed by a length that reaches near EOF
    n = len(b)
    best = None
    for i in range(0, 512):
        if b[i] != 0x04:
            continue
        j = i + 1
        l = b[j]
        if l & 0x80:
            k = l & 0x7f
            if k > 4:
                continue
            size = int.from_bytes(b[j+1:j+1+k], "big")
            start = j + 1 + k
        else:
            size = l
            start = j + 1
        if start + size <= n and size > n // 2:
            best = (start, size)
            break
    return best

p = find_payload(data)
if not p:
    sys.exit("no payload octet string found")
start, size = p
payload = data[start:start+size]
print(f"payload at {start:#x}, {size} bytes, magic {payload[:4].hex()}")

if payload[:4] in (b"bvx2", b"bvx-"):
    print("LZFSE compressed -> decompressing via liblzfse")
    lib_path = os.environ.get("AEA_LZFSE_LIB")
    lib = ctypes.CDLL(lib_path)
    lib.lzfse_decode_buffer.restype = ctypes.c_size_t
    lib.lzfse_decode_buffer.argtypes = [ctypes.c_char_p, ctypes.c_size_t,
                                        ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p]
    cap = size * 8
    out = ctypes.create_string_buffer(cap)
    n = lib.lzfse_decode_buffer(out, cap, payload, len(payload), None)
    print("decompressed:", n, "bytes")
    if n == 0:
        sys.exit("lzfse decode failed")
    blob = out.raw[:n]
else:
    blob = payload

dst.write_bytes(blob)
print("wrote", dst, len(blob), "bytes, magic", blob[:4].hex())
